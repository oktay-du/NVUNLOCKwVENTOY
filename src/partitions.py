"""NVUNLOCKwVENTOY partition layout.

P1 exFAT Ventoy data (only partition Ventoy auto-scans), P2 VTOYEFI
FAT16 32 MiB, P3 NVUNLOCK FAT32 512 MiB (own EFI, BOOTX64.EFI rc7),
optional P4 NTFS data at the very end. Other mods need no partition.
NTFS option default OFF: partitioning/formatting is destructive and
takes space from P1, so it is asked on Tab 1 and shown again Tab 5.
Size 0 GiB = Rest: P1 keeps the 6 GiB system share, NTFS gets rest.
"""
import math

APP_NAME = "NVUNLOCKwVENTOY"
OLD_NAME = "NVMODwVentoy"
SYSTEM_GIB = 6
# 32 MiB VTOYEFI, 514 MiB tail reservation (512 MiB P3), 4 MiB alignment/GPT.
OVERHEAD_MIB = 550
MINIMAL_P1_MIB = 512
DEFAULT_SETUP = "minimal"
VTOYEFI_GIB = 32 / 1024
NVUNLOCK_GIB = 0.5

def default_option():
    return {"enabled": False, "gib": 0}  # gib 0 = Rest

def validate_option(value):
    if value is None:
        return default_option()
    if not isinstance(value, dict) or set(value) - {"enabled", "gib"}:
        raise ValueError("NTFS-Partition Option")
    enabled = value.get("enabled", False)
    gib = value.get("gib", 0)
    if type(enabled) is not bool or type(gib) not in (int, float) or not math.isfinite(gib) or gib < 0 or (enabled and 0 < gib < 0.0625):
        raise ValueError("NTFS-Partition Option")
    return {"enabled": enabled, "gib": gib}

def question_text(option=None):
    option = validate_option(option)
    if not option["enabled"]:
        return "Optional NTFS data partition disabled. Ventoy uses the remaining space on P1."
    size = "remaining space after reserving 6 GiB for P1" if not option["gib"] else f"{option['gib']:g} GiB"
    return (f"Create DATA as P4 after NVUNLOCK using {size}. "
            "Use F2 in Ventoy to browse images on P4. Only a new installation creates this partition.")


def plan(total_gib, option=None, data_fs="exFAT", *, setup=None):
    o = validate_option(option)
    if data_fs not in ("exFAT", "NTFS", "FAT32"):
        raise ValueError("data_fs exFAT/NTFS/FAT32")
    if setup is None:
        setup = "standard" if o["enabled"] else DEFAULT_SETUP
    if setup not in ("minimal", "standard") or (setup == "minimal" and o["enabled"]):
        raise ValueError("Use Standard setup for an extra DATA partition.")
    minimum = MINIMAL_P1_MIB if setup == "minimal" else SYSTEM_GIB * 1024
    if not math.isfinite(total_gib) or total_gib < (minimum + OVERHEAD_MIB) / 1024:
        raise ValueError(f"{setup.title()} setup needs at least {minimum + OVERHEAD_MIB} MiB including boot partitions.")
    available_mib = math.floor(total_gib * 1024) - OVERHEAD_MIB
    p4_mib = 0
    if o["enabled"]:
        p4_mib = math.ceil(o["gib"] * 1024) if o["gib"] else available_mib - minimum
        if not 64 <= p4_mib <= available_mib - minimum:
            raise ValueError("DATA needs at least 64 MiB and Ventoy needs 6 GiB on P1.")
    p1, p4 = (available_mib - p4_mib) / 1024, p4_mib / 1024
    parts = [
        {"number": 1, "label": "Ventoy", "fs": data_fs, "gib": p1,
         "contents": "ISO files in /YUMI." if setup == "minimal" else "Images, profiles and mods. Ventoy scans this partition automatically."},
        {"number": 2, "label": "VTOYEFI", "fs": "FAT16", "gib": VTOYEFI_GIB,
         "contents": "Ventoy EFI system partition"},
        {"number": 3, "label": "NVUNLOCK", "fs": "FAT32", "gib": NVUNLOCK_GIB,
         "contents": "EFI\\NVUNLOCK\\BOOTX64.EFI, tx.ini, GPU files and diagnostics"},
    ]
    if o["enabled"]:
        parts.append({"number": 4, "label": "DATA", "fs": "NTFS", "gib": p4,
                      "contents": "Optional NTFS data volume. Browse ISO files with F2."})
    return {"app": APP_NAME, "total_gib": total_gib, "ntfs": o,
            "setup": setup, "system_estimate_gib": minimum / 1024, "efi_partitions": 2,
            "partitions": parts, "question": question_text(o),
            "note": "NVUNLOCK runs from P3. "
                       "Other packages run from P1 or the target operating system."}

def render(total_gib, option=None, *, setup=None):
    p = plan(total_gib, option, setup=setup)
    lines = [f"{APP_NAME} {p['setup'].title()} setup partition plan for {p['total_gib']:g} GiB", p["question"]]
    lines += [f"  P{x['number']} {x['label']} {x['fs']} {x['gib']:.3f} GiB - {x['contents']}"
              for x in p["partitions"]]
    lines.append(p["note"])
    return "\n".join(lines)
