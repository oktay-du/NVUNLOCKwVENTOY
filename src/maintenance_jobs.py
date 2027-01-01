"""Prepare an offline migration on the Windows host. Never select a disk implicitly."""

import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from catalog import APP_DIR, ROOT
import front_image
import front_wizard
from front_layout import calculate, GIB, MIB, BASIC, MSR
from host_diagnostics import HOME
import local_boot
import maintenance_uki as uki
import next_start
import profiles
import rc7_assets as rc

BASE = (
    Path(sys.executable).parent if getattr(sys, "frozen", False) else ROOT.parent / "build"
) / "Maintenance.zip"


def label(d):
    return f"Disk {d['number']} · {d['root']} {d['model']} · {d['bytes'] / GIB:g} GiB · {d['bus']}"


def required(d):
    return d["bytes"] + d["bytes"] // 500 + 256 * MIB


def checked(layout, selected):
    disk = front_wizard.collect(selected, layout)
    guid = UUID(disk["diskGuid"])
    if (
        not guid.int
        or guid != UUID(selected["diskGuid"])
        or sum(UUID(d["diskGuid"]) == guid for d in layout["front"]) != 1
        or disk["safe"] is not True
        or disk["sector"] != 512
        or disk["fs"] != "NTFS"
        or disk["bus"] not in ("USB", "NVMe", "SATA", "ATA")
        or [p["type"] for p in disk["parts"]] not in ([BASIC], [MSR, BASIC])
        or any(
            p["safe"] is not True
            or UUID(p["guid"]) in (UUID(layout["esp"]), UUID(layout["osGuid"]))
            for p in disk["parts"]
        )
    ):
        raise ValueError("Drive inconclusive or protected.")
    return disk


def plan(layout, target, archive, gib):
    if layout.get("miniTool") != "clear":
        raise ValueError(
            "MiniTool job present or start queue not readable. Check before Linux maintenance."
        )
    if not layout.get("esp") or not layout.get("osGuid"):
        raise ValueError("Windows startup partition inconclusive.")
    target, archive = checked(layout, target), checked(layout, archive)
    geometry = calculate(target, layout["number"], gib, offline=True)
    if (
        archive["number"] == target["number"]
        or archive["uid"] == target["uid"]
        or archive["free"] <= required(target)
    ):
        raise ValueError(
            f"Other NTFS drive with more than {required(target) / GIB:.2f} GiB free to choose for full backup."
        )
    job = dict(
        target=target,
        archive=archive,
        system=layout["number"],
        gib=gib,
        esp=str(UUID(layout["esp"])),
        osGuid=str(UUID(layout["osGuid"])),
    )
    return job, geometry


def assemble(job, cfg, state):
    if not BASE.is_file():
        raise ValueError("Maintenance.zip Missing next to the Studio-EXE.")
    with TemporaryDirectory() as folder:
        bundle = Path(folder)
        front_wizard.stage(bundle, cfg, state, job["esp"])
        files = {
            "work/" + p.relative_to(bundle).as_posix().replace("/", "@"): p.read_bytes()
            for p in bundle.rglob("*")
            if p.is_file()
        }
    for rel in ("front_layout.py", "front_image.py", "maintenance/maintain.py"):
        folder = ROOT.parent if ROOT.name == "src" and rel.startswith("maintenance/") else ROOT
        files["work/" + Path(rel).name] = (folder / rel).read_bytes()
    files["work/" + front_image.ARCHIVE] = profiles.safe(
        APP_DIR, "VentoyInstaller/" + front_image.ARCHIVE
    ).read_bytes()
    return uki.make(BASE, files, job)


def folder_for_job():
    dest = profiles.safe(HOME, "Maintenance/" + uuid4().hex[:12])
    dest.mkdir(parents=True, exist_ok=False)
    return dest


def export_direct(cfg, state, layout):
    files = next_start.payload(cfg, state, layout["esp"])
    files[rc.DIRECT] = files.pop(rc.VENTOY)
    return uki.disk_image(folder_for_job() / "NVUNLOCK.img", files)


def build(layout, target, archive, gib, cfg, state, schedule, progress):
    live = local_boot.inventory()
    if any(live[k] != layout[k] for k in ("osGuid", "esp", "number", "once")):
        raise ValueError("System layout changed. Reopen selection.")
    job, _ = plan(live, target, archive, gib)
    if schedule:
        next_start.check_layout(live)
        if next_start.RECEIPT.exists():
            raise ValueError("Check and clean one-time start in option 5.")
    dest = folder_for_job()
    if shutil.disk_usage(dest).free < 1024 * MIB:
        raise ValueError("Keep at least 1 GiB free for maintenance files.")
    progress("Combining Linux, Ventoy and GPU Profile")
    image = assemble(job, cfg, state)
    progress("Save and read back maintenance image")
    path = dest / "LINUX.EFI"
    profiles.write(path, image)
    profiles.write(
        dest / "Job.json", json.dumps(dict(job=job, sha256=rc.sha(image)), indent=2).encode()
    )
    if schedule:
        now = local_boot.inventory()
        plan(now, target, archive, gib)
        if any(now[k] != live[k] for k in ("osGuid", "esp", "once", "number")):
            raise ValueError("Objective modified.")
        key, _ = next_start.prepare(live, None, None, progress, linux=image)
        return f"{key} · Linux once noted. Take back via option 5.\n{path}\n\nStudio Do not restart Windows. Leave backup drive connected."
    return f"{path}\n\nNur Saved as a file. No start noted. The job is bound to the selected GPT identifiers."
