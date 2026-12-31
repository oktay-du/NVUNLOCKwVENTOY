"""Runs exclusively in Studio's network-free initramfs. No disk fallback by position."""

import fcntl
import gzip
import hashlib
import json
import os
import re
import stat
import subprocess as sp
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID
import front_image as g
from front_layout import GIB, MIB, calculate

ROOT = Path("/work")
SAVE = Path("/save")
SYS = Path("/sys/block")
MOUNT = Path("/media")


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def command(*args, reply=None):
    print(">", *args)
    sp.run(list(map(str, args)), input=reply, check=True)


def parts(block):
    return sorted(
        (p for p in block.iterdir() if (p / "partition").exists()),
        key=lambda p: int((p / "partition").read_text()),
    )


def partdev(block, index):
    found = [p for p in parts(block) if int((p / "partition").read_text()) == index]
    require(len(found) == 1, "Partition missing")
    return Path("/dev") / found[0].name


def mounted(block):
    nodes = {(p / "dev").read_text().strip() for p in [block, *parts(block)]}
    return any(
        row.split()[2] in nodes for row in Path("/proc/self/mountinfo").read_text().splitlines()
    )


def identify(spec, job):
    found = []
    lab = job.get("lab") is True
    for block in SYS.iterdir():
        hw = str(block.resolve())
        if lab:
            if not re.fullmatch("vd[a-z]+", block.name) or "/virtio" not in hw:
                continue
        elif not re.fullmatch(r"sd[a-z]+|nvme\d+n\d+", block.name) or ("/usb" in hw) != (
            spec["bus"] == "USB"
        ):
            continue
        if int((block / "size").read_text()) * 512 != spec["bytes"]:
            continue
        if int((block / "queue/logical_block_size").read_text()) != 512:
            continue
        dev = Path("/dev") / block.name
        with dev.open("rb", buffering=0) as f:
            try:
                t = g.load(f, spec["bytes"])
            except ValueError:
                continue
        if t.disk_id != UUID(spec["diskGuid"]).bytes_le:
            continue
        found.append((block, t))
    require(len(found) == 1, "Disk identity absent or ambiguous")
    block, t = found[0]
    require(
        not mounted(block) and (block / "ro").read_text().strip() == "0", "Busy or read-only disk"
    )
    require(
        all(not list((x / "holders").iterdir()) for x in [block, *parts(block)]), "Volume in use"
    )
    expected = spec["parts"]
    require(len(expected) == len(t.entries) == len(parts(block)), "Partition count changed")
    for p, reg, node in zip(expected, t.regions(), parts(block)):
        require(
            reg == (p["type"], str(UUID(p["guid"])), p["offset"], p["size"]),
            "Partition identity changed",
        )
        require(reg[1] not in (job["osGuid"], job["esp"]), "Protected Windows partition")
        require(
            int((node / "start").read_text()) * 512 == reg[2]
            and int((node / "size").read_text()) * 512 == reg[3],
            "Kernel map differs",
        )
    require(not t.entries[-1][4], "Protected flags")
    return block, t


@contextmanager
def mount(dev, folder, ntfs=False, readonly=False):
    options = ("ro" if readonly else "rw") + ",nodev,nosuid,noexec"
    if ntfs:
        command("ntfs-3g", "-o", options + ",norecover", dev, folder)
    else:
        command("mount", "-t", "vfat", "-o", options, dev, folder)
    try:
        yield
    finally:
        os.sync()
        command("umount", folder)


def backup(dev, size, token):
    # Concatenated standard gzip members. Reuse compressed zero blocks.
    name = SAVE / ("NV-" + token + ".img.gz")
    stat = os.statvfs(SAVE)
    require(
        stat.f_bavail * stat.f_frsize > size + size // 500 + 256 * MIB, "Insufficient backup space"
    )
    zero = bytes(g.BLOCK)
    compressed = gzip.compress(zero, compresslevel=1, mtime=0)
    h = hashlib.sha256()
    with name.open("xb") as out, dev.open("rb", buffering=0) as src:
        for pos in range(0, size, g.BLOCK):
            b = g.read_at(src, pos, min(g.BLOCK, size - pos))
            chunk = compressed if b == zero else gzip.compress(b, compresslevel=1, mtime=0)
            require(out.write(chunk) == len(chunk), "Short backup")
            h.update(chunk)
            if pos % GIB == 0:
                print("Backup", pos // GIB, "GiB")
        out.flush()
        os.fsync(out.fileno())
    return name, h.hexdigest()


def check_backup(name, checksum):
    with name.open("rb") as src:
        require(
            hashlib.file_digest(src, "sha256").hexdigest() == checksum, "Backup verification failed"
        )
    with name.with_suffix(".gz.sha256").open("x") as out:
        out.write(checksum + "  " + name.name + "\n")
    print("BACKUP READBACK OK")


def payload(job):
    files = {f.name.replace("@", "/"): f.read_bytes() for f in ROOT.glob("P[13]@*")}
    for rel in files:
        require(
            rel
            in (
                "P1/ventoy/ventoy.json",
                "P1/ventoy/ventoy_grub.cfg",
                "P1/ssdiag.exe",
                "P3/EFI/NVUNLOCK/BOOTX64.EFI",
                "P3/tx.ini",
                "P3/ssdiag.exe",
            )
            or re.fullmatch(r"P3/[\w.-]+\.bin", rel),
            "Unknown payload",
        )
    if job.get("lab") is not True:
        config = files["P3/tx.ini"].decode()
        require(
            re.findall(r"(?im)^\s*chain_target_disk\s*=\s*([^\r\n]+)", config) == [job["esp"]],
            "Wrong Windows disk",
        )
        require(any(n.endswith(".bin") for n in files), "Missing GPU assets")
        for name in ("P1/ssdiag.exe", "P3/ssdiag.exe"):
            require(
                hashlib.sha256(files[name]).hexdigest()
                == "28173cceedc35a68b2794d0096aad07b82b058e2dc90e999d8de49c0429a7c0c",
                "Unknown SSDiag",
            )
        require(
            hashlib.sha256(files["P3/EFI/NVUNLOCK/BOOTX64.EFI"]).hexdigest()
            == "c1530ce3368bf8eaeed102b04a52ae08f01097d2f79943904ad3bbeed1af3f47",
            "Unknown EFI loader",
        )
    require(
        b"\\EFI\\Microsoft\\Boot\\bootmgfw.efi" in files["P3/tx.ini"], "Unexpected Windows target"
    )
    require(
        b"($vtoydev,3)/EFI/NVUNLOCK/BOOTX64.EFI" in files["P1/ventoy/ventoy_grub.cfg"],
        "Invalid menu",
    )
    require(
        {"VTOY_DEFAULT_IMAGE": "F6>0"} in json.loads(files["P1/ventoy/ventoy.json"])["control"],
        "Invalid Ventoy control",
    )
    return files, g.ventoy(ROOT / g.ARCHIVE)


def diskseq(block):
    return (block / "diskseq").read_text().strip()


def postflight(block, table, files, lab, seq):
    dev = Path("/dev") / block.name
    with dev.open("rb", buffering=0) as f:
        require(g.load(f, table.size) == table, "GPT changed")
        fcntl.ioctl(f, 0x125F)  # BLKRRPART
    time.sleep(1)
    nodes = parts(block)
    require(len(nodes) == len(table.entries), "Reread failed")
    for n, reg in zip(nodes, table.regions()):
        require(
            (int((n / "start").read_text()) * 512, int((n / "size").read_text()) * 512) == reg[2:],
            "Partition mismatch",
        )
    with mount(partdev(block, 2), MOUNT, readonly=True):
        require((MOUNT / "EFI/BOOT/BOOTX64.EFI").is_file(), "VTOYEFI absent")
    for i in (1, 3):
        require(diskseq(block) == seq and not mounted(block), "Device replaced or mounted")
        with dev.open("rb", buffering=0) as f:
            require(g.load(f, table.size) == table, "Partition table changed before format")
        d = partdev(block, i)
        require(stat.S_ISBLK(d.stat().st_mode) and diskseq(block) == seq, "Unexpected device")
        if i == 1:
            command("mkntfs", "-Q", "-L", "Ventoy", d)
        else:
            command("mkfs.fat", "-F", "32", "-n", "NVUNLOCK", d)
        for readback in (False, True):
            with mount(d, MOUNT, ntfs=i == 1, readonly=readback):
                if not readback and i == 1:
                    (MOUNT / "YUMI").mkdir()
                for key, data in files.items():
                    if not key.startswith(f"P{i}/"):
                        continue
                    path = MOUNT / key[3:]
                    if not readback:
                        path.parent.mkdir(exist_ok=True, parents=True)
                        with path.open("xb") as out:
                            out.write(data)
                    else:
                        require(path.read_bytes() == data, "Payload readback failed")
    kept = partdev(block, len(nodes))
    with mount(kept, MOUNT, ntfs=True, readonly=True):
        if lab:
            require(
                (MOUNT / "KEEP.TXT").read_bytes() == b"KEEP-NVUNLOCK-LINUX-784\n" * 1024,
                "Original content mismatch",
            )
            print("SENTINEL OK")
    with dev.open("rb", buffering=0) as f:
        require(g.load(f, table.size) == table, "Final GPT mismatch")


def main(job):
    require(
        os.getppid() == 1 and Path("/proc/1/cmdline").read_bytes().find(b"/init") >= 0,
        "Dedicated initramfs only",
    )
    target, external = job["target"], job["archive"]
    plan = calculate(target, job["system"], job["gib"], offline=True)
    calculate_backup = external["parts"]
    require(
        external["number"] not in (job["system"], target["number"])
        and external["fs"] == "NTFS"
        and len(calculate_backup) in (1, 2)
        and calculate_backup[-1]["type"] == g.BASIC,
        "Invalid backup disk",
    )
    require(UUID(target["diskGuid"]) != UUID(external["diskGuid"]), "Duplicate disk GUID")
    block, table = identify(target, job)
    seq = diskseq(block)
    other, _ = identify(external, job)
    backup_seq = diskseq(other)
    require(block != other, "Backup must be independent")
    g.check_source(table, plan, target["parts"])
    files, stock = payload(job)
    print(plan.report())
    dev = Path("/dev") / block.name
    volume = partdev(block, len(table.entries))
    savevol = partdev(other, len(calculate_backup))
    for path in (volume, savevol):
        command("ntfsresize", "-P", "--check", path)
        with mount(path, MOUNT, ntfs=True, readonly=True):
            require(
                not (
                    {
                        "windows",
                        "bootmgr",
                        "efi",
                        "hiberfil.sys",
                        "pagefile.sys",
                        "swapfile.sys",
                        "boot",
                    }
                    & {p.name.casefold() for p in MOUNT.iterdir()}
                ),
                "System or hibernated volume detected",
            )
    with dev.open("rb", buffering=0) as disk:
        first = g.read_at(disk, plan.original.offset, 512)
        require(
            first[3:11] == b"NTFS    "
            and first[11:13] == b"\x00\x02"
            and first[510:] == b"\x55\xaa"
            and first == g.read_at(disk, plan.original.end - 512, 512)
            and int.from_bytes(first[28:32], "little") == plan.original.offset // 512,
            "NTFS boot sectors differ or hidden sector count mismatch",
        )
    args = ["-P", "--size", str(plan.data.size), str(volume)]
    if plan.shrink:
        command("ntfsresize", "--no-action", *args)
    token = table.disk_id.hex()[:10]
    print("Target:", dev, target["model"], target["diskGuid"])
    print("Backup:", savevol, external["model"], external["diskGuid"])
    print("After completion or error, the computer automatically restarts.")
    if job.get("lab") is not True:
        require(
            input("Continue with backup only. Code " + token + " Enter: ").strip() == token,
            "Canceled",
        )
    require(diskseq(block) == seq and diskseq(other) == backup_seq, "Media changed")
    require(identify(external, job)[0] == other, "Backup disk changed")
    name_token = token + "-" + str(int(time.time()))
    with mount(savevol, SAVE, ntfs=True):
        name, h = backup(dev, plan.disk_size, name_token)
    with mount(savevol, SAVE, ntfs=True):
        require(diskseq(other) == backup_seq, "Backup disk changed")
        check_backup(name, h)
        log = name.with_suffix(".state")
        with log.open("x") as f:

            def note(text):
                print(text)
                f.write(text + "\n")
                f.flush()
                os.fsync(f.fileno())

            require(
                diskseq(block) == seq
                and diskseq(other) == backup_seq
                and identify(target, job) == (block, table),
                "Reconnected target",
            )
            note("BACKUP OK " + h)
            if plan.shrink:
                note("NTFS RESIZE")
                command("ntfsresize", *args, reply=b"y\n")
                os.sync()
            note("MOVE AND VERIFY")
            require(
                diskseq(block) == seq
                and diskseq(other) == backup_seq
                and identify(target, job) == (block, table),
                "Changed target",
            )
            with dev.open("r+b", buffering=0) as disk:
                updated, hashes = g.rewrite_copy(
                    disk, plan, target["parts"], stock, resized_ntfs=True
                )
                os.fsync(disk.fileno())
            note("GPT READY " + " ".join(hashes))
            postflight(block, updated, files, job.get("lab") is True, seq)
            note("NV-MIGRATION-OK")


if __name__ == "__main__":
    main(json.loads((ROOT / "job.json").read_bytes()))
