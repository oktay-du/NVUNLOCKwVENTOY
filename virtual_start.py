"""Option 6. File-only export and two boots with isolated, disposable OVMF variables."""

import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import UUID
from zipfile import ZipFile

from catalog import ROOT
import front_image as g
from front_layout import MIB
from host_diagnostics import HOME
import maintenance_jobs as jobs
import maintenance_uki as uki
import next_start
import profiles
import rc7_assets as rc

PACKAGE = (
    Path(sys.executable).parent if getattr(sys, "frozen", False) else ROOT / "build"
) / "VirtualBoot.zip"
PACKAGE_SHA = "1ab08d04ace41077a89ff5f5ed83af3d84041aa4804906fd566228983852fa3e"
BRIDGE_SHA = "e7b0443d184b83c1fad1d0848b5cd068d855589b3082fbc9db3a2431d87ab0fc"
NTFS_SHA = "202aeb2cc078693e9c03f3c0a64e8c6c44f2c75eded8a32ada5e1589753b3317"
FORMAT = struct.Struct("<8s16s16s32sQ")
REPORT = HOME / "Maintenance" / "VM-Test.json"


def bundle(path):
    if not path.is_file() or path.stat().st_size > 16 * MIB:
        raise ValueError("VirtualBoot.zip Missing or is too large.")
    data = path.read_bytes()
    if rc.sha(data) != PACKAGE_SHA:
        raise ValueError("VirtualBoot.zip Doesn’t fit this studio build.")
    return ZipFile(io.BytesIO(data))


def manifest(image, source, windows):
    source, windows = UUID(source), UUID(windows)
    if not source.int or not windows.int or source == windows:
        raise ValueError("Windows and EFI partition require different GPT identifiers.")
    size = image.stat().st_size
    with image.open("rb") as f:
        table = g.load(f, size)
        if len(table.entries) != 1 or size not in {(n + 2) * MIB for n in (64, 128, 256, 512)}:
            raise ValueError("Unknown image.")
        inner = table.entries[0][1]
        if inner in (source.bytes_le, windows.bytes_le):
            raise ValueError("Double partition identifier.")
        f.seek(0)
        checksum = hashlib.file_digest(f, "sha256").digest()
    return FORMAT.pack(b"NVIMG001", source.bytes_le, inner, checksum, size)


def export_direct(cfg, state, layout, progress):
    """Export rc7 and its root files into an isolated directory, no host installation."""
    windows = layout.get("esp")
    if not windows or not UUID(windows).int:
        raise ValueError("Windows EFI not clearly recognized.")
    progress("Check rc7 and GPU files for FAT32 …")
    files = next_start.payload(cfg, state, windows)
    if rc.sha(files[rc.VENTOY]) != rc.EFI_SHA:
        raise ValueError("Unknown rc7 loader.")
    dest = jobs.folder_for_job()
    total = sum(map(len, files.values()))
    if shutil.disk_usage(dest).free < total + 16 * MIB:
        raise ValueError("Too little free memory for the FAT32 package.")
    progress("Create FAT32 start folders and read back files …")
    with tempfile.TemporaryDirectory(dir=dest) as temp:
        base = Path(temp)
        root = base / "Startvolume"
        root.mkdir()
        for name, data in files.items():
            profiles.write(profiles.safe(root, name), data)
        record = dict(
            status="export-only",
            method="fat32",
            entry=rc.VENTOY,
            windows=str(UUID(windows)),
            loader=rc.VERSION,
            bytes=total,
            secureBoot=layout.get("secure"),
            encryption=layout.get("encrypted"),
            files={name: rc.sha(data) for name, data in files.items()},
        )
        profiles.write(base / "Package.json", json.dumps(record, indent=2).encode())
        final = dest / "FAT32 Directly"
        base.rename(final)
    return final


def export(cfg, state, layout, progress):
    """Create files in a new directory only. Never target the live ESP or firmware."""
    source = layout.get("osGuid")
    windows = layout.get("esp")
    if (
        not source
        or not windows
        or not UUID(source).int
        or not UUID(windows).int
        or UUID(source) == UUID(windows)
    ):
        raise ValueError("Windows and EFI identifiers are not clearly available.")
    progress("Check EFI starters and NTFS read drivers …")
    with bundle(PACKAGE) as z:
        bridge, ntfs = z.read("bridge.efi"), z.read("ntfs_x64.efi")
    if rc.sha(bridge) != BRIDGE_SHA or rc.sha(ntfs) != NTFS_SHA:
        raise ValueError("EFI components are not correct.")
    progress("Prepare rc7 and GPU profile for the virtual drive …")
    files = next_start.payload(cfg, state, windows)
    files[rc.DIRECT] = files.pop(rc.VENTOY)
    dest = jobs.folder_for_job()
    progress("Create NTFS image and separate FAT32 launch folders …")
    with tempfile.TemporaryDirectory(dir=dest) as temp:
        base = Path(temp)
        image = uki.disk_image(base / "NVUNLOCK.IMG", files, compact=True)
        header = manifest(image, source, windows)
        for name, data in [("BRIDGE.EFI", bridge), ("NTFS.EFI", ntfs), ("IMAGE.DAT", header)]:
            profiles.write(base / "Startvolume" / "EFI" / "NVSTUDIO" / name, data)
        if manifest(image, source, windows) != header:
            raise ValueError("Image has changed when created.")
        record = dict(
            status="export-only",
            image=image.name,
            source=str(UUID(source)),
            windows=str(UUID(windows)),
            sha256=FORMAT.unpack(header)[3].hex(),
            bytes=image.stat().st_size,
            loader=rc.VERSION,
            secureBoot=layout.get("secure"),
            encryption=layout.get("encrypted"),
        )
        profiles.write(base / "Package.json", json.dumps(record, indent=2).encode())
        final = dest / "Virtual drive"
        base.rename(final)
    return final


def verify_run(serial, marker, esp, *, direct=False):
    events = (
        b"Reading NVUNLOCK.IMG from NTFS",
        b"Image SHA-256 OK",
        b"Starting NVUNLOCK from virtual FAT32",
        b"nv-uefi-unlocker v2.3.0-rc7",
        b"tx.ini present and honored",
        f"chain_target_disk '{esp}' narrowed the scan to 1".encode(),
        b"pinned loader found",
        b"\\EFI\\Microsoft\\Boot\\bootmgfw.efi",
        b"CHAIN-BOUNDARY: StartImage enter",
    )
    if direct:
        if any(event in serial for event in events[:3]):
            raise ValueError("Image recognized instead of FAT32 direct start.")
        events = (b"starting Boot0046", rb"\EFI\NVUNLOCK\BOOTX64.EFI", *events[3:])
    cursor = 0
    for event in events:
        pos = serial.find(event, cursor)
        if pos < 0:
            raise ValueError("Start not occupied. VM protocol is missing " + event.decode())
        cursor = pos + len(event)
    if marker != b"WINDOWS-TEST-ENTRY\n":
        raise ValueError("Windows test entry was not reached.")


def run_vm(exe, progress, *, direct=False):
    """Only use pinned fixture files. No host disk, network adapter, shared folder or GPU passthrough."""
    exe = Path(exe).resolve(strict=True)
    if (
        exe.name.lower() not in ("qemu-system-x86_64.exe", "qemu-system-x86_64")
        or not exe.is_file()
    ):
        raise ValueError("Select QEMU x86_64.")
    required = 200 if direct else 400
    method = "FAT32 Directly" if direct else "NTFS image"
    if shutil.disk_usage(tempfile.gettempdir()).free < required * MIB:
        raise ValueError(f"At least {required} Keep MiB temporary memory free.")
    with tempfile.TemporaryDirectory(prefix="nv-vm-") as tmp:
        work = Path(tmp)
        progress("Prepare tested virtual test disks …")
        with bundle(PACKAGE) as z:
            names = {
                "code.fd": "code.fd",
                "system.raw": "direct.raw" if direct else "system.raw",
                "vars.fd": "direct.fd" if direct else "vars.fd",
            }
            for name, member in names.items():
                with z.open(member) as src, (work / name).open("xb") as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
        disk = work / "system.raw"
        with disk.open("rb") as f:
            table = g.load(f, disk.stat().st_size)
            if len(table.entries) != (2 if direct else 3):
                raise ValueError("VM layout does not fit the selected starting path.")
            _, esp, start, size = table.regions()[0]
            expected = g.digest(f, start, size)
        result = []
        for n in (1, 2):
            progress(f"Boot {n} of 2 · {method} → NVUNLOCK → Windows test entry …")
            marker = work / f"boot{n}.log"
            serial = work / f"boot{n}.serial"
            args = [
                str(exe),
                "-no-user-config",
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
                "if=pflash,format=raw,unit=0,readonly=on,file=code.fd",
                "-drive",
                "if=pflash,format=raw,unit=1,file=vars.fd",
                "-drive",
                "file=system.raw,format=raw,if=ide",
                "-serial",
                "file:" + serial.name,
                "-debugcon",
                "file:" + marker.name,
            ]
            with (work / "qemu.log").open("wb") as err:
                proc = subprocess.Popen(
                    args,
                    cwd=work,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=err,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                try:
                    deadline = time.monotonic() + 120
                    while time.monotonic() < deadline and proc.poll() is None:
                        if marker.exists() and marker.stat().st_size >= len(
                            b"WINDOWS-TEST-ENTRY\n"
                        ):
                            break
                        time.sleep(0.25)
                finally:
                    if proc.poll() is None:
                        try:
                            proc.communicate(input=b"quit\n", timeout=5)
                        except (OSError, subprocess.TimeoutExpired):
                            proc.kill()
                            proc.wait()
            if not serial.exists() or not marker.exists():
                raise ValueError(
                    "QEMU could not start. "
                    + (work / "qemu.log").read_text(errors="replace")[-450:]
                )
            log = serial.read_bytes()
            verify_run(log, marker.read_bytes(), esp, direct=direct)
            with disk.open("rb") as f:
                if g.load(f, disk.stat().st_size) != table or g.digest(f, start, size) != expected:
                    raise ValueError(
                        "Test failed. Virtual Windows EFI or GPT changed."
                    )
            result.append(
                dict(boot=n, espSHA256=expected.hex(), serial=log.decode("utf8", "replace"))
            )
        report = REPORT.with_name(REPORT.stem + "-FAT32.json") if direct else REPORT
        profiles.write(
            report,
            json.dumps(
                dict(method=method, initialEspSHA256=expected.hex(), boots=result), indent=2
            ).encode(),
        )
        return (
            f"2 of 2 starts successfully · QEMU / UEFI · {method}\n\nrc7 read tx.ini and launched the Windows test entry on the correct EFI partition.\n\nWindows itself and the GPU effect are not part of the test.\n\nProtokoll\n"
            + str(report)
        )
