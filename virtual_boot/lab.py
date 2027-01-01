"""QEMU-only integration test. All drives and UEFI variables are private files."""

import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import front_image as g
import maintenance_uki as uki
from front_layout import MIB

assets = ROOT / "build/virtual785"
ovmf = ROOT / "build/usr/share/OVMF"
esp_type = UUID("c12a7328-f81f-11d2-ba4b-00a0c93ec93b")
windows = r"\EFI\Microsoft\Boot\bootmgfw.efi"
start = r"\EFI\NVSTUDIO\BRIDGE.EFI"


def sha(data):
    return hashlib.sha256(data).digest()


def option(row, index, path, title):
    _, guid, first, last, *_ = row
    name = (path + "\0").encode("utf-16le")
    nodes = struct.pack("<BBHIQQ16sBB", 4, 1, 42, index, first, last - first + 1, guid, 2, 2)
    nodes += struct.pack("<BBH", 4, 4, 4 + len(name)) + name + b"\x7f\xff\x04\x00"
    return struct.pack("<IH", 1, len(nodes)) + (title + "\0").encode("utf-16le") + nodes


def firmware(folder, rows, direct=False):
    # This is a fresh OVMF template file, never host firmware.
    data = bytearray((ovmf / "OVMF_VARS_4M.fd").read_bytes())
    pos = 100
    variables = [
        ("Boot0045", option(rows[0], 1, windows, "Windows Test")),
        (
            "Boot0046",
            option(rows[1], 2, r"\EFI\NVUNLOCK\BOOTX64.EFI", "NVUNLOCK FAT32 VM")
            if direct
            else option(rows[2], 3, start, "NVUNLOCK Studio VM"),
        ),
        ("BootOrder", struct.pack("<HH", 0x46, 0x45)),
    ]
    if direct or "--rc7" in sys.argv:
        variables = [variables[1], ("BootOrder", struct.pack("<H", 0x46))]
    for key, value in variables:
        name = (key + "\0").encode("utf-16le")
        header = struct.pack(
            "<HBBIQ16sIII16s",
            0x55AA,
            0x3F,
            0,
            7,
            0,
            bytes(16),
            0,
            len(name),
            len(value),
            UUID("8be4df61-93ca-11d2-aa0d-00e098032b8c").bytes_le,
        )
        record = header + name + value
        assert data[pos : pos + len(record)] == b"\xff" * len(record)
        data[pos : pos + len(record)] = record
        pos = (pos + len(record) + 3) & ~3
    (folder / "vars.fd").write_bytes(data)


def fat(folder, name, files, offset):
    # Reuse the normal GPT/FAT writer, extract only the partition for the test disk.
    path = folder / name
    uki.disk_image(path, {"EFI/BOOT/BOOTX64.EFI": b"unused", **files}, compact=True)
    with path.open("rb") as f:
        f.seek(MIB)
        data = bytearray(f.read(64 * MIB))
    for sector in (0, 6):
        struct.pack_into("<I", data, sector * 512 + 28, offset * 2048)
    return data


def ntfs(folder, empty=False):
    tools = os.environ.get("NV_LAB_NTFS", "/tmp/nv785/pkg")
    script = r"""
set -eu
p="$1"
export LD_LIBRARY_PATH="$p/lib/x86_64-linux-gnu"
"$p/sbin/mkntfs" -F -Q -p 133120 -s 512 -L WINDOWS_C c.ntfs >/dev/null
"$p/sbin/ntfscp" c.ntfs NVUNLOCK.IMG /NVUNLOCK.IMG
"$p/bin/ntfscat" c.ntfs /NVUNLOCK.IMG | sha256sum
"""
    if empty:
        script = script.split('"$p/sbin/ntfscp"')[0]
    with (folder / "c.ntfs").open("xb") as f:
        f.truncate(160 * MIB)
    cmd = ["bash", "-s", "--", tools]
    if os.name == "nt":
        cmd = ["wsl.exe", "-d", os.environ["NV_LAB_WSL"], "-e", *cmd]
    out = subprocess.check_output(cmd, cwd=folder, input=script.encode(), timeout=90)
    if not empty:
        assert out.decode().split()[0] == sha((folder / "NVUNLOCK.IMG").read_bytes()).hex()


def add_direct(z, folder, efi):
    """Add a second isolated QEMU disk, with no NTFS or image-mount bridge."""
    import rc7_assets as rc

    if rc.sha(efi) != rc.EFI_SHA:
        raise ValueError("Unexpected rc7 loader")
    ids = [uuid4(), uuid4()]
    win = fat(
        folder,
        "direct-win.img",
        {
            windows[1:].replace("\\", "/"): (assets / "win_marker.efi").read_bytes(),
            "EFI/Microsoft/Boot/BCD": b"READ-ONLY-TEST",
        },
        1,
    )
    config = f"i_know_what_i_am_doing = 0\nchain_target = {windows}\nchain_target_disk = {ids[0]}\n"
    boot = fat(folder, "direct-rc7.img", {rc.VENTOY: efi, "tx.ini": config.encode()}, 65)
    rows = []
    size = 130 * MIB
    with (folder / "direct.raw").open("xb+") as f:
        f.truncate(size)
        g.put(f, 450, b"\xee")
        g.put(f, 454, struct.pack("<II", 1, size // 512 - 1))
        g.put(f, 510, b"\x55\xaa")
        for i, block in enumerate((win, boot)):
            start_mib = 1 + i * 64
            g.put(f, start_mib * MIB, block)
            kind = esp_type if i == 0 else UUID(g.BASIC)
            rows.append(
                (
                    kind.bytes_le,
                    ids[i].bytes_le,
                    start_mib * 2048,
                    (start_mib + 64) * 2048 - 1,
                    0,
                    bytes(72),
                )
            )
        g.Table(uuid4().bytes_le, tuple(rows), size).write(f)
    firmware(folder, rows, direct=True)
    z.write(folder / "direct.raw", "direct.raw")
    z.write(folder / "vars.fd", "direct.fd")


def make(folder):
    ids = [uuid4() for _ in range(3)]
    diskid = uuid4()
    image = folder / "NVUNLOCK.IMG"
    payload = {
        "EFI/BOOT/BOOTX64.EFI": (assets / "probe.efi").read_bytes(),
        "tx.ini": b"VIRTUAL-PROFILE\n",
        "nv-test-profile.bin": b"ASSET-OK",
        "esp.bin": ids[0].bytes_le,
    }
    if "--rc7" in sys.argv:
        import rc7_assets as rc, zipfile

        archive = Path(os.environ["NV_LAB_RC7"])
        assert rc.sha(archive.read_bytes()) == rc.ZIP_SHA
        with zipfile.ZipFile(archive) as z:
            efi = z.read(rc.DIRECT)
        assert rc.sha(efi) == rc.EFI_SHA
        payload = {
            rc.DIRECT: efi,
            "tx.ini": (
                "i_know_what_i_am_doing = 0\nchain_target = "
                + rc.WINDOWS
                + "\nchain_target_disk = "
                + str(ids[0])
                + "\n"
            ).encode(),
        }
        print("RC7", rc.sha(efi), str(ids[0]))
    uki.disk_image(image, payload, compact=True)
    with image.open("rb") as f:
        inner = g.load(f, image.stat().st_size).entries[0][1]
    conf = struct.pack(
        "<8s16s16s32sQ",
        b"NVIMG001",
        ids[1].bytes_le,
        inner,
        sha(image.read_bytes()),
        image.stat().st_size,
    )
    ntfs(folder)
    win = fat(
        folder,
        "win.img",
        {
            windows[1:].replace("\\", "/"): (assets / "win_marker.efi").read_bytes(),
            "EFI/Microsoft/Boot/BCD": b"READ-ONLY-TEST",
        },
        1,
    )
    boot = fat(
        folder,
        "boot.img",
        {
            "EFI/NVSTUDIO/BRIDGE.EFI": (assets / "bridge.efi").read_bytes(),
            "EFI/NVSTUDIO/NTFS.EFI": (assets / "ntfs_x64.efi").read_bytes(),
            "EFI/NVSTUDIO/IMAGE.DAT": conf,
        },
        225,
    )
    size = 290 * MIB
    rows = []
    with (folder / "system.raw").open("xb+") as f:
        f.truncate(size)
        g.put(f, 450, b"\xee")
        g.put(f, 454, struct.pack("<II", 1, size // 512 - 1))
        g.put(f, 510, b"\x55\xaa")
        for i, (offset, length) in enumerate(((1, 64), (65, 160), (225, 64))):
            kind = esp_type if i == 0 else UUID(g.BASIC)
            rows.append(
                (
                    kind.bytes_le,
                    ids[i].bytes_le,
                    offset * 2048,
                    (offset + length) * 2048 - 1,
                    0,
                    bytes(72),
                )
            )
        g.Table(diskid.bytes_le, tuple(rows), size).write(f)
        g.put(f, MIB, win)
        g.put(f, 225 * MIB, boot)
        f.seek(65 * MIB)
        with (folder / "c.ntfs").open("rb") as src:
            shutil.copyfileobj(src, f)
    firmware(folder, rows)
    if "--bundle" in sys.argv:
        if "--rc7" not in sys.argv:
            raise ValueError("Bundle requires rc7")
        import zipfile

        with zipfile.ZipFile(
            ROOT / "build/VirtualBoot.zip", "w", compression=zipfile.ZIP_DEFLATED
        ) as z:
            for name in (
                "ntfs_x64.efi",
                "bridge.efi",
                "GNU-EFI.txt",
                "libmd.txt",
                "EfiFs.txt",
                "ovmf.txt",
                "rc7-license.txt",
            ):
                z.write(assets / name, name)
            z.write(ovmf / "OVMF_CODE_4M.fd", "code.fd")
            z.write(folder / "vars.fd", "vars.fd")
            z.write(folder / "system.raw", "system.raw")
            with tempfile.TemporaryDirectory(dir=folder) as direct:
                add_direct(z, Path(direct), efi)
        print("Bundle", sha((ROOT / "build/VirtualBoot.zip").read_bytes()).hex())
    print("WIN-ESP SHA256", sha(win).hex(), flush=True)
    return sha(win)


def boot(folder, label):
    log = folder / (label + ".log")
    serial = folder / (label + ".serial")
    cmd = [
        shutil.which("qemu-system-x86_64"),
        "-machine",
        "q35,accel=tcg",
        "-m",
        "768",
        "-nic",
        "none",
        "-display",
        "none",
        "-monitor",
        "stdio",
        "-no-reboot",
        "-drive",
        "if=pflash,format=raw,unit=0,readonly=on,file=" + str(ovmf / "OVMF_CODE_4M.fd"),
        "-drive",
        "if=pflash,format=raw,unit=1,file=vars.fd",
        "-drive",
        "file=system.raw,format=raw,if=ide",
        "-serial",
        "file:" + serial.name,
        "-debugcon",
        "file:" + log.name,
    ]
    proc = subprocess.Popen(
        cmd,
        cwd=folder,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        for _ in range(120):
            if proc.poll() is not None:
                break
            if log.exists() and b"WINDOWS-TEST-ENTRY" in log.read_bytes():
                break
            time.sleep(0.5)
    finally:
        if proc.poll() is None:
            proc.stdin.write(b"quit\n")
            proc.stdin.flush()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    (assets / (label + ".txt")).write_bytes(serial.read_bytes())
    print(label, log.read_bytes()[:160], flush=True)
    if label.startswith("rc7"):
        assert b"CHAIN-BOUNDARY: StartImage enter" in serial.read_bytes()
        assert b"Image SHA-256 OK" in serial.read_bytes()
        assert b"present and honored" in serial.read_bytes()
    if label == "damaged":
        assert b"Security Violation" in serial.read_bytes()
    return log.read_bytes()


def main():
    if shutil.disk_usage(assets).free < 1600 * MIB:
        raise ValueError("Insufficient free space")
    with tempfile.TemporaryDirectory(dir=assets) as tmp:
        folder = Path(tmp)
        expected = make(folder)
        disk = folder / "system.raw"
        for label in (
            ("rc7-first", "rc7-second")
            if "--rc7" in sys.argv
            else ("first", "second", "damaged", "missing")
        ):
            if label == "damaged":
                with disk.open("r+b") as f:
                    f.seek(65 * MIB)
                    loc = f.read(160 * MIB).index(b"VIRTUAL-PROFILE\n")
                    g.put(f, 65 * MIB + loc, b"!")
            if label == "missing":
                empty = folder / "blank"
                empty.mkdir()
                ntfs(empty, True)
                with disk.open("r+b") as f, (empty / "c.ntfs").open("rb") as src:
                    f.seek(65 * MIB)
                    shutil.copyfileobj(src, f)
            got = boot(folder, label)
            if label in ("damaged", "missing"):
                assert b"starting Boot0045" in (folder / (label + ".serial")).read_bytes()
            with disk.open("rb") as f:
                assert sha(g.read_at(f, MIB, 64 * MIB)) == expected
            prefix = (
                b"IMAGE-ENTRY\nFAT-CONFIG-AND-ASSET-OK\nHANDOFF\n"
                if label in ("first", "second")
                else b""
            )
            assert got == prefix + b"WINDOWS-TEST-ENTRY\n"
            print(label, "ESP unchanged", flush=True)


if __name__ == "__main__":
    main()
