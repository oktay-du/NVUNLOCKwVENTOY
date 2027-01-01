"""Interactive VBIOS backup and restore for one unambiguously identified adapter."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

import catalog
import flash_tools
import headless as op
import profiles
import rescue_store

PCI = {"10DE": "NVIDIA", "1002": "AMD"}


def board(cards):
    # Never guess a vendor tool's index from OS enumeration order.
    cards = list(cards)
    if any(not isinstance(dev, str) or not isinstance(sub, str) for dev, sub, *_ in cards):
        raise ValueError("Missing GPU identity")
    candidates = [(dev, sub) for dev, sub, *_ in cards if not dev.startswith("8086:")]
    if len(candidates) != 1:
        raise ValueError(
            "Exactly one AMD or NVIDIA display adapter is required. No index was guessed."
        )
    dev, sub = candidates[0]
    vendor, device = dev.split(":", 1) if ":" in dev else ("10DE", dev)
    if (
        vendor not in PCI
        or not re.fullmatch("[0-9A-F]{4}", device)
        or not re.fullmatch("[0-9A-F]{8}", sub)
        or sub in ("00000000", "FFFFFFFF")
    ):
        raise ValueError("Incomplete GPU identity")
    return f"{vendor}-{device}-{sub}"


def identity():
    if not op.WIN:
        devices = Path("/sys/bus/pci/devices")
        cards = list(catalog.linux_cards(devices))
        count = sum(
            (d / "class").read_text(encoding="utf-8").strip().lower().startswith("0x03")
            for d in devices.iterdir()
        )
        if len(cards) != count:
            raise ValueError("Unknown PCI display adapter detected")
        return board(cards)
    cmd = (
        "$ErrorActionPreference='Stop';"
        "$list=@(Get-CimInstance Win32_PnPEntity | Where-Object {"
        "$_.PNPClass -eq 'Display' -or ($_.CompatibleID -match '^PCI\\\\CC_03')} |"
        "Select-Object PNPDeviceID);ConvertTo-Json -InputObject $list -Compress"
    )
    devices = json.loads(
        subprocess.check_output(
            [catalog.pwsh_exe(), "-NoProfile", "-NonInteractive", "-Command", cmd], timeout=30
        )
    )
    cards = list(catalog.windows_cards(devices))
    if any(not d.get("PNPDeviceID") for d in devices) or len(cards) != sum(
        d["PNPDeviceID"].upper().startswith("PCI\\") for d in devices
    ):
        raise ValueError("Unknown PCI display adapter detected")
    return board(cards)


def image(path, key):
    before = op.file_hash(path)
    data = path.read_bytes()
    offset = int.from_bytes(data[24:26], "little")
    if (
        len(data) < 512
        or data[:2] != b"\x55\xaa"
        or offset < 26
        or offset + 8 > len(data)
        or data[offset : offset + 4] != b"PCIR"
        or int.from_bytes(data[offset + 4 : offset + 6], "little") != int(key[:4], 16)
        or int.from_bytes(data[offset + 6 : offset + 8], "little") != int(key[5:9], 16)
        or hashlib.sha256(data).hexdigest() != before
    ):
        raise ValueError("Unexpected ROM or PCI identity. No further action.")
    return before


def pinned(root, name):
    path = op.inside(root, name)
    sidecar = op.inside(root, Path(name).with_suffix(".sha256"))
    if not path.is_file() or not sidecar.is_file() or sidecar.stat().st_size > 256:
        raise ValueError(f"Expected {path} and a reviewed SHA-256 in {sidecar}")
    expected = sidecar.read_text(encoding="ascii").strip().lower()
    if not re.fullmatch(r"[a-f0-9]{64}", expected) or op.file_hash(path, 64 * 1024**2) != expected:
        raise ValueError("Fingerprint mismatch for " + name)
    return path, expected


def utility(vendor):
    if op.WIN:
        path = flash_tools.standard(vendor)
        return path, flash_tools.TOOLS[vendor][3]
    name = "nvflash" if vendor == "NVIDIA" else "amdvbflash"
    path, digest = pinned(op.inside(op.HOME, "tools"), name)
    if not os.access(path, os.X_OK) or path.read_bytes()[:4] != b"\x7fELF":
        raise ValueError("Expected the reviewed Linux vendor utility")
    return path, digest


def ensure_same(key, path, digest):
    if identity() != key or op.file_hash(path, 64 * 1024**2) != digest:
        raise ValueError("Adapter or vendor utility changed")


def backup(folder, key, path, digest, name):
    ensure_same(key, path, digest)
    dest = folder / name
    if dest.exists():
        raise FileExistsError(dest)
    vendor = PCI[key[:4]]
    op.run([path, *flash_tools.arguments(vendor, "read", name)], cwd=folder)
    value = image(dest, key)
    profiles.write(dest.with_suffix(".sha256"), value.encode("ascii"))
    print("Readback:", dest, value)
    return value


def menu():
    op.require_admin()
    key = identity()
    vendor = PCI[key[:4]]
    print("Target GPU:", vendor, key)
    task = op.pick(
        "GPU firmware",
        ["Save current VBIOS", "Restore registered original", "Flash reviewed local image"],
    )
    path, digest = utility(vendor)
    source = expected = None
    if task.startswith("Restore"):
        source, expected = pinned(rescue_store.ORIGINALS, key + ".rom")
    elif task.startswith("Flash"):
        source, expected = pinned(op.inside(op.HOME, "images"), key + ".rom")
    if source and image(source, key) != expected:
        raise ValueError("The approved image has changed")
    details = {
        "board": key,
        "operation": task,
        "tool": str(path),
        "tool_sha256": digest,
        "backup": "Read and check the current VBIOS before any write",
    }
    if source:
        details.update(image=str(source), image_sha256=expected)
    with op.approved("bios", details, confirm="BACKUP") as job:
        saved = backup(job, key, path, digest, "before.rom")
        if not source:
            return
        if saved == expected:
            print("This image is already present. No flash needed.")
            return
        target = job / "candidate.rom"
        rescue_store.stage(source, target, expected)
        args = flash_tools.arguments(vendor, "flash", target.name)
        print("Backup verified:", saved)
        print("Vendor command:", op.clean(subprocess.list2cmdline([str(path), *args])))
        print(
            "Confirm the exact board revision, memory, stable power and local recovery. "
            "A PCI ID alone cannot establish compatibility. A disconnect may interrupt the utility. "
            "Only proceed when you have a reliable session and an independent recovery path."
        )
        phrase = "FLASH " + key + " " + expected[:12]
        start = time.monotonic()
        if (
            input("Type " + phrase + " or Enter to cancel: ") != phrase
            or time.monotonic() - start > 180
        ):
            print("Saved the backup only. No flash started.")
            return
        ensure_same(key, path, digest)
        if image(job / "before.rom", key) != saved or image(target, key) != expected:
            raise ValueError("Firmware changed since review")
        op.audit(job, "bios", "write starting - check the board before any retry")
        op.run([path, *args], cwd=job)
        after = backup(job, key, path, digest, "after.rom")
        if after != expected:
            raise ValueError("Readback differs from the approved file. Do not retry automatically.")
        print("Readback matches. Check physical video output separately. No restart requested.")
