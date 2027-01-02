"""Explicit media choices. A failed preservation plan never implies permission to erase."""
import json
import re
import subprocess

MODES = ("update", "preserve", "recreate")
LABELS = {
    "update": "Update files only",
    "preserve": "Keep Data · Move partitions",
    "recreate": "Delete and recreate all partitions",
}


def validate(mode):
    if mode not in MODES:
        raise ValueError("Invalid USB mode")
    return mode


def confirmations(gib):
    gib = float(gib or 0)
    return 4 if gib >= 200 else 3 if gib >= 64 else 2


def warnings(letter, gib, mode):
    if validate(mode) == "update":
        return ["Update files only. There is no formatting or change to the partition layout."]
    if mode == "preserve":
        return ["Experimental. Verify an independent backup first. Ventoy changes the boot code and partition table. "
                "Close open files and keep the drive connected. Interruptions can cause data loss. "
                "Studio stops on error and never switches to erase mode automatically."]
    n = confirmations(gib)
    return [f"WARNING {i+1}/{n}. Erase {letter}: ({gib} GiB)? This deletes every partition and all files on the drive." for i in range(n)]


def render(letter, gib, mode):
    return LABELS[validate(mode)] + "\n" + "\n".join(warnings(letter, gib, mode))


def preserve_report(identity, need=0, *, minimal=False):
    from catalog import pwsh_exe, script_path
    root, uid, size, disk, state, *_ = identity.split("|")
    if state != "plain" or not re.fullmatch(r"[A-Z]:\\", root) or not uid.strip() or not size.isdigit() or not disk.isdigit():
        raise ValueError("Select a drive with one data partition and an assigned drive letter. Use Update for an existing installation.")
    cmd = [pwsh_exe(), "-NoProfile", "-NonInteractive", "-File", str(script_path("Create-USB.ps1")),
           "-PlanOnly", "-DiskNumber", disk, "-ExpectedId", uid, "-ExpectedSize", size, "-NeedBytes", str(need)]
    if minimal: cmd.append("-Minimal")
    if identity.endswith("|internal"): cmd.append("-SeparateDisk")
    result = subprocess.run(cmd, capture_output=True, timeout=90)
    if result.returncode:
        error = re.sub(r"\x1b\[[0-9;]*m", "", result.stderr.decode("utf-8", "replace"))
        raise ValueError("Cannot preserve data with this layout.\n" + error.strip()[-900:])
    plan = json.loads(result.stdout)
    if (plan["DiskNumber"] != int(disk) or plan["DiskSize"] != int(size) or plan["Letter"] != root[0]
            or plan["SizeAfter"] > plan["SizeBefore"] or plan["Shrink"] != plan["SizeBefore"] - plan["SizeAfter"]):
        raise ValueError("Drive or size changed.")
    return plan


def describe_plan(plan):
    mib = 1024**2
    amount = plan["Shrink"] / mib
    method = (f"Windows will shrink NTFS by {amount:.2f} MiB." if amount else
              "There’s already enough space behind P1. No reduction needed.")
    return (f"Disk {plan['DiskNumber']}  ·  {plan['Letter']}:  {plan['Label']}  ·  {plan['FileSystem']}\n"
            f"P1  {plan['SizeBefore']/mib:.2f} → {plan['SizeAfter']/mib:.2f} MiB. Start stays at 1 MiB.\n"
            f"{method}\nP2  VTOYEFI 32 MiB    ·    P3  NVUNLOCK 512 MiB\n"
            "All normal files are checked before and after setup with SHA-256. "
            "This can take a long time depending on the stick.")
