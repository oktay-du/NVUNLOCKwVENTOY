"""Debian entry point. Only refresh a known loader on an existing USB installation."""

import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import select
import stat
import subprocess
import sys
import tempfile
import urllib.request
import uuid
import zipfile

if __name__ == "__main__":
    # The installed wrapper uses python3 -I, so the caller's cwd is never on sys.path.
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import cli
import mcp_server as server
import rc7_assets as rc
from profiles import MARK
from studio_control import tool, validate_args

EFI = "BOOTX64.EFI"
TOOLS = ("usb_audit", "usb_update")
LIMIT = 4 * 1024**2
MOUNTS = ("/media/", "/run/media/", "/mnt/")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def location(path):
    need(
        path.startswith(MOUNTS)
        and str(Path(path).resolve(strict=True)) == path
        and not any(ord(c) < 32 or ord(c) == 127 for c in path),
        "Use the exact USB mount under /media, /run/media or /mnt. Links are refused.",
    )
    return Path(path)


def select_disk(rows, mount):
    candidates = []
    for drive in rows:
        if drive.get("type") != "disk":
            continue
        if any(mount in (p.get("mountpoints") or []) for p in drive.get("children", [])):
            candidates.append(drive)
    need(len(candidates) == 1, "Expected one USB partition mounted at that path.")
    d = candidates[0]
    name = d["kname"]
    need(
        re.fullmatch("sd[a-z]+", name)
        and d.get("tran") == "usb"
        and d.get("rm") in (True, 1)
        and d.get("ro") in (False, 0)
        and d.get("pttype") == "gpt"
        and d.get("serial", "")
        and not any(d.get("mountpoints") or []),
        "A unique writable removable GPT USB drive with a serial number is required.",
    )
    need(sum(x.get("serial") == d["serial"] for x in rows) == 1, "Ambiguous USB serial.")
    children = d["children"]
    need(
        len(children) in (3, 4)
        and all(
            p["type"] == "part"
            and not p.get("children")
            and all(not m or str(m).startswith(MOUNTS) for m in p.get("mountpoints", []))
            for p in children
        ),
        "Refusing a system disk, nested device or unexpected layout.",
    )
    parts = {p["kname"]: p for p in children}
    need(
        set(parts) == {name + str(i + 1) for i in range(len(children))},
        "Unexpected partition names.",
    )
    a, b, c = (parts[name + str(i)] for i in (1, 2, 3))
    need(
        a["label"] in ("Ventoy", "VENTOY")
        and a["fstype"] == "exfat"
        and len(a["mountpoints"]) == 1
        and a["mountpoints"][0],
        "Mount the same stick's exFAT Ventoy partition 1 first.",
    )
    need(
        b["label"] == "VTOYEFI"
        and b["fstype"] == "vfat"
        and c["label"] == "NVUNLOCK"
        and c["fstype"] == "vfat"
        and c["fsver"] == "FAT32"
        and c["ro"] in (False, 0)
        and c["mountpoints"] == [mount],
        "Expected VTOYEFI P2 and a writable FAT32 NVUNLOCK P3.",
    )
    ids = [uuid.UUID(p["partuuid"]) for p in children]
    need(
        len(set(ids)) == len(ids) and all(u.int for u in ids), "Invalid GPT partition identifiers."
    )
    return dict(
        disk="/dev/" + name,
        serial=d["serial"],
        partuuid=str(uuid.UUID(c["partuuid"])),
        partitions=sorted(str(u) for u in ids),
        mount=mount,
        ventoy=a["mountpoints"][0],
        p1=a["maj:min"],
        p3=c["maj:min"],
    )


def inventory(mount):
    args = [
        "/usr/bin/lsblk",
        "--json",
        "--tree",
        "--output",
        "KNAME,MAJ:MIN,TYPE,TRAN,RM,RO,SERIAL,PTTYPE,FSTYPE,FSVER,LABEL,PARTUUID,MOUNTPOINTS",
    ]
    data = json.loads(subprocess.check_output(args, timeout=15))
    return select_disk(data["blockdevices"], mount)


def number(path):
    dev = path.stat().st_dev
    return f"{os.major(dev)}:{os.minor(dev)}"


def regular(root, name, limit):
    path = root / name
    need(
        path.resolve(strict=True) == path
        and path.is_file()
        and number(path) == number(root)
        and 0 < path.stat().st_size <= limit,
        "Missing or unsafe media file: " + name,
    )
    return path


def audit(mount):
    p3 = location(mount)
    disk = inventory(mount)
    p1 = location(disk["ventoy"])
    need(
        p1.is_mount()
        and p3.is_mount()
        and disk["p1"] == number(p1)
        and disk["p3"] == number(p3)
        and disk["p1"] != disk["p3"],
        "Unexpected mount identity.",
    )
    need(not (os.statvfs(p3).f_flag & os.ST_RDONLY), "Mount is read-only.")
    for file in (rc.DIRECT, "chain-target.txt", "chain-target-disk.txt"):
        need(not os.path.lexists(p3 / file), "Conflicting boot path on P3.")
    grub = regular(p1, "ventoy/ventoy_grub.cfg", 262144).read_text(encoding="utf-8-sig")
    need(
        grub.startswith((MARK, "# NVUNLOCKwVENTOY "))
        and "chainloader ($vtoydev,3)/" + rc.VENTOY in grub,
        "Expected managed Ventoy menu.",
    )
    cfg = regular(p3, "tx.ini", 262144).read_text(encoding="utf-8-sig")
    targets = re.findall(r"(?im)^[ \t]*chain_target[ \t]*=[ \t]*([^\r\n]*)", cfg)
    need(
        len(targets) == 1 and targets[0].strip().casefold() == rc.WINDOWS.casefold(),
        "Check Windows chain target.",
    )
    ids = re.findall(r"(?im)^[ \t]*chain_target_disk[ \t]*=[ \t]*([^\r\n]*)", cfg)
    if ids:
        target = uuid.UUID(ids[0].strip())
        need(
            len(ids) == 1 and target.int and str(target) not in disk["partitions"],
            "Conflicting Windows partition ID.",
        )
    required = ("fwimage", "fwsignature", "booter_load", "gsp_boot", "gsp_boot_desc")
    routes = [
        r
        for r in ("tu10x", "tu11x", "ga102", "ad102")
        if all((p3 / f"{prefix}_{r}.bin").is_file() for prefix in required)
    ]
    need(len(routes) == 1, "Expected a complete, unambiguous existing GPU payload.")
    for prefix in required:
        regular(p3, f"{prefix}_{routes[0]}.bin", 128 * 1024**2)
    loader = regular(p3, rc.VENTOY, LIMIT).read_bytes()
    version = rc.loader_version(loader)
    need(bool(version), "Unknown loader. No changes made.")
    return {
        **disk,
        "installed": version,
        "target": rc.VERSION,
        "file": rc.VENTOY,
        "sha256": rc.sha(loader),
        "gpu": routes[0],
        "change": version != rc.VERSION,
        "config_hash": rc.sha(cfg.encode()),
        "menu_hash": rc.sha(grub.encode()),
    }


def extract_loader(archive):
    need(rc.sha(archive) == rc.ZIP_SHA, "Release archive checksum mismatch.")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        need(
            z.namelist().count(rc.DIRECT) == 1 and 0 < z.getinfo(rc.DIRECT).file_size <= LIMIT,
            "Invalid release contents.",
        )
        data = z.read(rc.DIRECT)
    need(rc.sha(data) == rc.EFI_SHA, "Loader checksum mismatch.")
    return data


def fetch():
    with urllib.request.urlopen(rc.BASE + rc.ZIP, timeout=45) as response:
        data = response.read(8 * 1024**2 + 1)
    return extract_loader(data)


def approve(plan):
    prompt = "UPDATE " + plan["partuuid"] + " " + secrets.token_hex(3).upper()
    try:
        with open("/dev/tty", "r+b", buffering=0) as terminal:
            fd = terminal.fileno()
            need(os.isatty(fd) and os.tcgetpgrp(fd) == os.getpgrp(), "Use a foreground terminal.")
            terminal.write(
                (
                    "NVUNLOCK EFI loader update only. Check the selected USB and your backup.\n"
                    + json.dumps(plan, indent=2, ensure_ascii=True)
                    + "\nType "
                    + prompt
                    + " to continue: "
                ).encode()
            )
            need(
                select.select([fd], [], [], 90)[0] and os.read(fd, 256) == (prompt + "\n").encode(),
                "Cancelled or expired.",
            )
    except OSError as exc:
        raise ValueError("A local foreground terminal is required. No changes made.") from exc


def read_at(fd):
    raw = os.open(EFI, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(raw, "rb") as f:
        need(stat.S_ISREG(os.fstat(raw).st_mode), "Invalid loader file.")
        return f.read(LIMIT + 1)


def replace(fd, data, guard):
    tmp = ".nv-" + secrets.token_hex(8) + ".tmp"
    out = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
    try:
        with os.fdopen(out, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        guard()
        os.replace(tmp, EFI, src_dir_fd=fd, dst_dir_fd=fd)
        os.fsync(fd)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp, dir_fd=fd)


def backup(old, plan):
    root = Path.home() / ".nvunlock" / "backups"
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    need(
        root.resolve(strict=True) == root and number(root) not in (plan["p1"], plan["p3"]),
        "Backup must be stored outside the USB media.",
    )
    folder = Path(tempfile.mkdtemp(prefix="loader-", dir=root))
    (folder / "plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    dest = folder / EFI
    with dest.open("xb") as f:
        f.write(old)
        f.flush()
        os.fsync(f.fileno())
    need(dest.read_bytes() == old, "Local backup verification failed.")
    return str(dest)


def apply(plan, data):
    mount = plan["mount"]
    need(
        rc.sha(data) == rc.EFI_SHA and audit(mount) == plan, "USB or payload changed during review."
    )
    directory = (Path(mount) / rc.VENTOY).parent
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with contextlib.ExitStack() as stack:
        fd = None
        for part in [mount, "EFI", "NVUNLOCK"]:
            fd = os.open(part, flags, dir_fd=fd)
            stack.callback(os.close, fd)

        def identity():
            need(
                inventory(mount)
                == {
                    k: plan[k]
                    for k in (
                        "disk",
                        "serial",
                        "partuuid",
                        "partitions",
                        "mount",
                        "ventoy",
                        "p1",
                        "p3",
                    )
                }
                and number(directory) == plan["p3"]
                and os.path.samestat(directory.stat(), os.fstat(fd)),
                "Mount changed. Check the backup before retrying.",
            )

        def guard():
            identity()
            need(
                audit(mount) == plan and rc.sha(read_at(fd)) == plan["sha256"],
                "Media changed before commit.",
            )

        guard()
        old = read_at(fd)
        need(rc.sha(old) == plan["sha256"], "Changed loader.")
        saved = backup(old, plan)
        try:
            replace(fd, data, guard)
            identity()
            need(read_at(fd) == data, "Read-back failed.")
        except Exception as exc:
            raise RuntimeError(
                f"Stopped. Check the USB before booting. Original saved at {saved}. {exc}"
            ) from exc
        return {"updated": True, "version": rc.VERSION, "backup": saved, "file": rc.VENTOY}


def run(action, mount):
    plan = audit(mount)
    if action == "audit" or not plan["change"]:
        return plan
    need(action == "update", "Choose audit or update.")
    approve(plan)
    return apply(plan, fetch())


def register():
    original = server.call

    def dispatch(name, args):
        if name in TOOLS:
            validate_args(server.BY_NAME[name], args)
            return run(name[4:], args["mount"])
        result = original(name, args)
        if name == "capabilities":
            result["usb_write"] = (
                "Linux: existing mounted P3 loader only, with local terminal approval"
            )
        return result

    for name in TOOLS:
        spec = tool(
            name,
            "Check a mounted NVUNLOCK USB installation."
            if name == "usb_audit"
            else "Update only a recognized P3 loader to the pinned rc7 release. Requires local terminal consent.",
            {"mount": {"type": "string", "minLength": 6, "maxLength": 1024}},
            ["mount"],
            write=name == "usb_update",
            destructive=name == "usb_update",
        )
        spec["annotations"]["openWorldHint"] = name == "usb_update"
        server.TOOLS.append(spec)
        server.BY_NAME[name] = spec
    server.call = dispatch


def main(args):
    register()
    if args and args[0] == "usb":
        parser = argparse.ArgumentParser(
            prog="nvunlock usb",
            description="Check a mounted installation or update only its NVUNLOCK EFI loader. No installation or formatting.",
        )
        parser.add_argument("action", choices=("audit", "update"))
        parser.add_argument(
            "mount",
            help="Mounted NVUNLOCK partition 3. Also mount the same stick's exFAT Ventoy partition 1.",
        )
        a = parser.parse_args(args[1:])
        try:
            print(json.dumps(run(a.action, a.mount), indent=2))
        except Exception as exc:
            print("Stopped:", str(exc), file=sys.stderr)
            return 1
        return 0
    if args == ["mcp-config"]:
        print(
            json.dumps(
                {"mcpServers": {"nvunlock": {"command": "/usr/bin/nvunlock-mcp", "args": []}}},
                indent=2,
            )
        )
        return 0
    if args in (["--help"], ["-h"], []):
        parser = cli.parser()
        parser.description = (
            "Audit or update a mounted NVUNLOCK loader, manage packages and run MCP."
        )
        text = parser.format_help()
        print(
            re.sub(
                r"Windows\s+administrator\s+terminal\.\s+Install\s+or\s+update\s+NVUNLOCK\s+on\s+a\s+USB\s+drive\.",
                "Audit or update a mounted EFI loader. See usb --help.",
                text,
            ),
            end="",
        )
        return 0
    return cli.main(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
