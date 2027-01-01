"""Bind each Windows write to the live P1, P2 and P3 on one physical disk."""

import json
import re
import subprocess
from uuid import UUID

from catalog import pwsh_exe, script_path

VENTOY_PATHS = {r"\efi\boot\grubx64.efi", r"\efi\boot\bootx64.efi"}


def read_target(identity, *, inspect=False):
    fields = identity.split("|")
    disk = int(fields[3])
    result = subprocess.run(
        [pwsh_exe(), "-NoProfile", "-NonInteractive", "-File",
         str(script_path("Test-USB.ps1")), "-DiskNumber", str(disk), "-Json", *(["-SeparateDisk"] if len(fields)==7 and fields[-1]=="internal" else []), *(["-Inspect"] if inspect else [])],
        check=True, capture_output=True, text=True, timeout=30,
    )
    live = json.loads(result.stdout)
    validate_target(live, disk, fields[0])
    return live


def validate_target(live, disk, root, created=None):
    p1, p3 = live["p1Letter"], live["nvLetter"]
    if (live["diskNumber"] != disk or disk < 0 or not re.fullmatch("[A-Z]{2}", p1 + p3)
            or len(p1) != 1 or p1 == p3 or root.upper() != p1 + ":\\"
            or live["target"].lower() not in VENTOY_PATHS or not UUID(live["guid"]).int):
        raise ValueError("Invalid or changed USB target")
    if created is not None:
        for key in ("diskNumber", "p1Letter", "nvLetter", "guid"):
            if live[key] != created[key]:
                raise ValueError("USB creation result belongs to a different device")
        if not created["bins"] or any(
            not re.fullmatch(r"[\w.-]+\.bin", name, re.I) for name in created["bins"]
        ):
            raise ValueError("Invalid USB payload list")


def bind_pass_one(state, live):
    config = state["config"]["unlocker_pass1"]
    if config["chain_target"].lower() not in VENTOY_PATHS:
        raise ValueError("Custom Pass 1 target. Verify the Ventoy path before writing.")
    config["chain_target"] = live["target"]
    config["chain_target_disk"] = str(UUID(live["guid"]))
