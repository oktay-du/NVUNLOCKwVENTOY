"""Interactive, opt-in scheduling. Does not reboot, alter BCD or mount the Windows ESP."""

from ui_language import tr
import json
import re
import shutil
from pathlib import Path
from uuid import UUID

import local_boot
import profiles
import rc7_assets as rc
import settings_model
import uefi_once as uefi
from host_diagnostics import HOME

RECEIPT = HOME / "Private" / "next-start.json"
MARKER = "NVONCE.json"
SUMMARY = """One-time start   →   NVUNLOCK   →   Windows Boot Manager   →   Windows

NVUNLOCK hands control to the original bootmgfw.efi in the same boot session. Windows Boot Manager reads its own BCD. This option leaves the Windows EFI files intact.

BootNext selects one attempt. After that the usual firmware order applies, including any connected USB drives. Use this screen to remove the temporary entry.

After signing in, check SSDiag to see which changes are active. Drivers, a GPU reset or power management can affect the result."""

def check_layout(layout):
    if layout.get("miniTool") == "pending":
        raise ValueError(
            "MiniTool has a startup job. Check in MiniTool first, and then re-read the drives."
        )
    d = layout.get("once")
    if not d:
        raise ValueError(
            "There is no suitable own NVONCE partition or 512 MiB of free, contiguous space behind Windows."
        )
    if layout["secure"] != "off" or layout["encrypted"] != "off":
        raise ValueError(
            "Secure boot or device encryption active or status unknown. No settings changed."
        )
    if (
        not layout["esp"]
        or not UUID(layout["esp"]).int
        or d["number"] != layout["number"]
        or d["size"] != 512 * 1024**2
    ):
        raise ValueError("Windows launch destination or target size unclear.")
    if d["kind"] == "managed":
        if (
            UUID(d["guid"]) in (UUID(layout["esp"]), UUID(d["osGuid"]))
            or not re.fullmatch(r"[A-Z]:\\", d["root"])
            or d["root"][0] == layout["os"]
        ):
            raise ValueError("Windows partitions are excluded.")
    elif d["kind"] != "free":
        raise ValueError("Unknown partition type.")
    return d


def check_live(layout):
    now = local_boot.inventory()
    if check_layout(now) != layout["once"] or now["esp"] != layout["esp"]:
        raise ValueError("Target or Windows startup partition changed.")


def owned(root, d, new=False):
    marker = profiles.safe(root, MARKER)
    expected = {}
    if not new:
        if not marker.is_file() or marker.stat().st_size > 16384:
            raise ValueError("No studio-created NVONCE partition.")
        doc = json.loads(marker.read_bytes(), object_pairs_hook=profiles.once)
        expected = doc["files"]
        if (
            doc["guid"] != d["guid"]
            or not expected
            or (
                set(expected) != {uefi.LINUX}
                and (expected.get(rc.VENTOY) != rc.EFI_SHA or "tx.ini" not in expected)
            )
        ):
            raise ValueError("Unknown NVONCE installation.")
        for name, checksum in expected.items():
            if name not in (rc.VENTOY, "tx.ini", uefi.LINUX) and not re.fullmatch(
                r"[\w.-]+\.bin", name
            ):
                raise ValueError("Unexpected NVONCE file.")
            if not rc.verified(
                profiles.safe(root, name), checksum, (400 if name == uefi.LINUX else 128) * 1024**2
            ):
                raise ValueError("File on NVONCE has been modified.")
    allowed = {MARKER, *expected} if not new else set()

    def verify(folder):
        for f in folder.iterdir():
            rel = f.relative_to(root).as_posix()
            if rel.casefold() in ("system volume information", "$recycle.bin"):
                continue
            profiles.safe(root, rel)
            if rel in ("EFI", "EFI/NVUNLOCK") and f.is_dir():
                verify(f)
            elif rel not in allowed and (new or rel != "loader.log" or not f.is_file()):
                raise ValueError("More files on NVONCE. No change.")

    verify(root)
    return expected


def payload(cfg, state, esp):
    if not cfg.get("device_exact") or not cfg.get("rc7"):
        raise ValueError("Local GPU with confirmed device identifier required.")
    normalized = rc.single_state(state, esp)
    letter = "D" if cfg["route"] == "tu10x" else "E"
    config = settings_model.render_tx_ini(letter, normalized, 2, device=cfg)
    for key, value in (("chain_target", rc.WINDOWS), ("chain_target_disk", str(UUID(esp)))):
        if re.findall(r"(?im)^\s*" + key + r"\s*=\s*([^\r\n]+)", config) != [value]:
            raise ValueError("Windows references not clear.")
    assets = rc.stage(cfg["maker_family"])
    assets[rc.VENTOY] = assets.pop(rc.DIRECT)
    if rc.sha(assets[rc.VENTOY]) != rc.EFI_SHA:
        raise ValueError("rc7 file unchecked.")
    return {**assets, "tx.ini": config.encode()}


def prepare(layout, cfg, state, progress, *, linux=None):
    d = check_layout(layout)
    if RECEIPT.exists():
        raise ValueError("Take back or clean one-time start first.")
    with uefi.firmware() as fw:
        uefi.preflight(fw, layout["esp"])
    if linux is None:
        progress("Check rc7 and enter Windows target")
        files = payload(cfg, state, layout["esp"])
    else:
        if not linux.startswith(b"MZ") or len(linux) > 400 * 1024**2:
            raise ValueError("Maintenance image invalid.")
        files = {uefi.LINUX: linux}
    check_live(layout)
    new = d["kind"] == "free"
    if new:
        progress("512 Create MiB exclusively in the confirmed free area")
        updated = local_boot.inventory(create_once=layout)
        created = check_layout(updated)
        if (
            created["kind"] != "managed"
            or updated["esp"] != layout["esp"]
            or any(
                created[k] != d[k]
                for k in ("uid", "number", "offset", "bytes", "size", "osGuid", "sector")
            )
        ):
            raise ValueError("Checking new partition. No starting reservation.")
        layout, d = updated, created
    root = Path(d["root"])
    progress("Write and read back NVONCE files")
    check_live(layout)
    before = owned(root, d, new)
    if linux is None and rc.VENTOY in before and set(before) - {uefi.LINUX} != set(files):
        raise ValueError("GPU files do not fit the previous installation.")
    if shutil.disk_usage(root).free < sum(map(len, files.values())) + 16 * 1024**2:
        raise ValueError("Too little space on NVONCE.")
    hashes = before | {k: rc.sha(v) for k, v in files.items()}
    files[MARKER] = json.dumps(dict(guid=d["guid"], files=hashes)).encode()
    for name, data in files.items():
        profiles.write(profiles.safe(root, name), data)
    if owned(root, d) != hashes:
        raise ValueError("Deviating installation status.")
    progress("Set and check a one-time UEFI start")
    check_live(layout)
    with uefi.firmware() as fw:
        key = uefi.schedule(fw, RECEIPT, d, layout["esp"], maintenance=linux is not None)
    return key, root


def show(parent, layout, get_cfg, get_state, progress, close, diagnostics):
    from tkinter import messagebox, simpledialog

    from scroll_dialog import ask_scroll, show_scroll

    if RECEIPT.exists():
        slot, entry = uefi.record(RECEIPT)
        with uefi.firmware() as fw:
            pending = fw.read("BootNext") == uefi.WORD.pack(slot)
            match = fw.read(f"Boot{slot:04X}") == entry
            current = fw.read("BootCurrent") == uefi.WORD.pack(slot)
        status = (
            "Not yet earmarked"
            if pending and match
            else "No confirmed open order, so a successful start is not proven."
        )
        if current and match:
            status = "BootCurrent refers to the studio target. Please check the GPU effect separately under diagnosis."
        if ("\\" + uefi.LINUX.replace("/", "\\")).encode("utf-16le") in entry:
            status = "Linux maintenance · " + (
                "Not yet earmarked"
                if pending and match
                else "No open start confirmed. Check completion in backup protocol."
            )
        if messagebox.askyesno(
            tr("One-time boot · Undo"),
            status
            + f"\nBoot{slot:04X}\n\nNur Take back your own order or clean up the used entry? The FAT32 partition remains.",
            default="no",
            parent=parent,
        ):
            with uefi.firmware() as fw:
                result = uefi.cancel(fw, RECEIPT)
            show_scroll(parent, "One-time boot", result)
        return
    try:
        d = check_layout(layout)
        with uefi.firmware() as fw:
            uefi.preflight(fw, layout["esp"])
    except (ValueError, OSError) as exc:
        show_scroll(parent, "One-time boot · Check", str(exc) + "\n\n" + SUMMARY)
        return
    disk = str(d["number"])
    what = (
        "Create new 512-MiB partition and format only these"
        if d["kind"] == "free"
        else "Check and update existing NVONCE partition"
    )
    warning = (
        f"{what}\nDisk {disk} · {d['model']} · Start at {d['offset'] // 1048576} MiB\n"
        "Provide an external, tested backup and a Windows rescue route beforehand. "
        "The firmware must be able to start a FAT32 data partition.\n\n"
        + SUMMARY
        + "\n\nStudio does not restart the PC. Until restart, the job can be taken back here."
    )
    if not ask_scroll(parent, "One-time boot · Without Ventoy", warning, yes="Next", no="Cancel"):
        return
    token = "SINGLE " + disk
    if (
        simpledialog.askstring(
            tr("Confirming a one-time start"),
            what + "\n" + token + " Enter and record order.",
            parent=parent,
        )
        != token
    ):
        return
    try:
        key, root = prepare(layout, get_cfg(), get_state(), lambda msg: progress(50, msg))
    finally:
        close()
    show_scroll(parent, "One-time start noted", key + " · " + str(root) + "\n\n" + SUMMARY)
    diagnostics.prepared(root)
