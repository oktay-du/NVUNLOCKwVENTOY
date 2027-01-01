"""Fix/Status/Partitions: Check everything before the first start, when again
Opening shows what is already on and what needs to be done again.

Honest Ventoy Facts (Docu/Forum): Ventoy creates P1 data (exFAT
Standard, NTFS/FAT32 possible, >4GB only exFAT/NTFS) + P2 VTOYEFI 32MiB FAT.
Automatically scanned ONLY P1 recursively. ISOs on further partitions
Do NOT appear automatically in the menu, only manually via F2 browser.
"""
import hashlib, os, re, subprocess, sys
import settings_model as sm

# Great honesty,: Unlocker EFI ~1,5MB + Payloads, Ventoy ~32MB,
# ssdiag small, all OS-Mod packages together about 2-5GB per selection.
SYSTEM_ESTIMATE = {"vtoyefi_mib": 32, "nvunlock_mib": 512,
                   "mods_min_gib": 2, "mods_max_gib": 5,
                   "recommended_system_gib": 6}

WINDOWS_FEATURES = [
    ("game_mode", "Windows Game Mode", "Registry AllowAutoGameMode/AutoGameModeEnabled=1"),
    ("game_bar", "Xbox Game Bar / Captures", "HKCU GameDVR, optional"),
    ("hags", "Hardware-Accelerated GPU Scheduling", "HwSchMode=2, New start needed"),
    ("mmcss", "MMCSS Games + CPU-Affinity", "SystemResponsiveness=10"),
    ("rtd3", "RTD3-Fix nv-unlocker", "EnableRuntimePowerManagement=0, Must with Unlocker"),
    ("rebar_check", "ReBAR only read test", "BIOS/Unlocker, not a registry placebo"),
]

def parse_ssdiag(text):
    t = (text or "").upper()
    verdicts = re.findall(r"(?m)^[ \t]*VERDICT(?:[ \t]*\[[^\]\n]+\])?[ \t]*:?[ \t]*(NOT[_ -]+UNLOCKED|LOCKED|UNLOCKED)\b", t)
    if re.search(r"(?m)^[ \t]*VERDICT\b",t):
        if not verdicts or len(verdicts)!=len(re.findall(r"(?m)^[ \t]*VERDICT\b",t)):
            return {"unlock":None,"verdict":"unknown"}
        if len(set(v == "UNLOCKED" for v in verdicts)) > 1:
            return {"unlock":None,"verdict":"mixed"}
        t = verdicts[0]
    if re.search(r"\b(?:NOT[_ -]+UNLOCKED|LOCKED)\b", t):
        return {"unlock": False, "verdict": "LOCKED"}
    if re.search(r"\bUNLOCKED\b", t):
        return {"unlock": True, "verdict": "UNLOCKED"}
    return {"unlock": None, "verdict": "Unknown - ssdiag edition test"}

def registry_status(state, actual):
    """actual: {mod_key: worth or none}. Delivered ok/missing/incorrect with the active mod."""
    out = []
    for key, path, name, value_type, want in sm.registry_plan(state):
        got = actual.get(key, None)
        status = "ok" if got == want else ("missing" if got is None else "incorrect")
        if key == "reg_rebar_profile": status = "check-only"
        out.append({"key": key, "path": path, "name": name, "want": want,
                    "got": got, "status": status,
                    "action": "none" if status in ("ok", "check-only")
                              else "Install again/Applications"})
    return out

def preflight_steps(state):
    """Execution before first start, in order."""
    steps = ["1. Backup E:/D: Config + Registry in app data",
             "2. Windows-Features/Applying Registry Mods (Game Mode, HAGS, MMCSS, RTD3)",
             "3. Download OS-Mod packages/check (Green Curve, Profile Inspector, LACT...)",
             "4. Check stick partitions according to plan, format only with warnings+Confirmations",
             "5. Ventoy → NVUNLOCK on P3 → Windows with mods",
             "6. execute ssdiag test command, prove UNLOCKED, otherwise offer Fix"]
    return steps

def format_warnings(size_gib, bus="USB", removable=True, is_ssd=False):
    """Multiple security warnings; Large/SSD drives more severe."""
    if not removable or bus.upper() not in ("USB", "SD", "MMC"):
        return {"allowed": False, "confirmations": 0,
                "warnings": ["STOP: No removable USB drive. formatting blocked."]}
    warns = [f"WARNING: Drive {size_gib} GiB is formatted, ALL data on it is lost.",
             "Check backup in app data beforehand. Wrong drive = Data loss."]
    n = 2
    if size_gib >= 64:
        n = 3; warns.append("GREAT drive (>=64 GiB): Is this really the stick and not an SSD/Disk?")
    if size_gib >= 200 or is_ssd:
        n = 4; warns.append("Very large / SSD per USB: Serial number and size re-match, "
                            "Last Chance to Quit.")
    return {"allowed": True, "confirmations": n, "warnings": warns}

def partition_plan(total_gib, reserve_ntfs_gib=0, data_fs="exFAT", ntfs_enabled=None, ntfs_rest=False):
    if ntfs_enabled is not None or ntfs_rest:
        import partitions as _p
        return _p.plan(total_gib, {"enabled": bool(ntfs_enabled or ntfs_rest), "gib": 0 if ntfs_rest else reserve_ntfs_gib}, data_fs)
    """Tree: P1 Ventoy data (auto-scan), P2 VTOYEFI, P3 NVUNLOCK, P4 optional.
    reserve_ntfs = Own balance; ISOs there only via F2, not automatically."""
    if data_fs not in ("exFAT", "NTFS", "FAT32"):
        raise ValueError("data_fs exFAT/NTFS/FAT32")
    if total_gib < 16: raise ValueError("Stick too small, at least 16 GiB")
    if reserve_ntfs_gib < 0 or reserve_ntfs_gib >= total_gib - 8:
        raise ValueError("Reserve zu gross")
    system = SYSTEM_ESTIMATE["recommended_system_gib"]
    p1 = round(total_gib - reserve_ntfs_gib - 0.032 - 0.5, 2)
    parts = [
        {"number": 1, "label": "Ventoy", "fs": data_fs, "gib": p1,
         "contents": "ISO/VHD/WIM in folders ISO\\ VHD\\, ventoy\\ventoy.json, Mod packages; "
                   "Ventoy ONLY scans this partition automatically"},
        {"number": 2, "label": "VTOYEFI", "fs": "FAT16", "gib": 0.032,
         "contents": "Ventoy EFI/GRUB, not touching"},
        {"number": 3, "label": "NVUNLOCK", "fs": "FAT32", "gib": 0.5,
         "contents": "EFI\\NVUNLOCK\\BOOTX64.EFI, "
                   "tx.ini, Payloads, ssdiag, loader.log"},
    ]
    if reserve_ntfs_gib:
        parts.append({"number": 4, "label": "DATA", "fs": "NTFS", "gib": reserve_ntfs_gib,
                      "contents": "own files/ISOs; Ventoy will NOT find ISOs here "
                                "Automatic, F2 browser only"})
    return {"total_gib": total_gib, "system_estimate_gib": system,
            "efi_partitions": 2, "partitions": parts,
            "note": "2 EFI/FAT partitions required (VTOYEFI + NVUNLOCK), Because both "
                       "BOOTX64.EFI FAT32 no file >4GB, therefore data exFAT/NTFS. "
                       "NTFS goes as P1, exFAT is more compatible (Win/Linux/Mac). "
                       "User is allowed to create further partitions freely, auto-scan remains P1."}

def find_iso_folders(roots):
    """On all partitions ISO/Search for VHD folders (Installer display).
    Ventoy boot autoscan remains P1, rest F2."""
    found = []
    for root in roots:
        for name in ("ISO", "VHD", "ventoy", "YUMI"):
            p = os.path.join(root, name)
            if os.path.isdir(p): found.append(p)
    return found

def run_ssdiag(candidates=None):
    from catalog import APP_DIR
    asset = "ssdiag-x86_64-windows-0.9.14.exe"
    digest = "28173cceedc35a68b2794d0096aad07b82b058e2dc90e999d8de49c0429a7c0c"
    if candidates is None:
        candidates = [APP_DIR / "SSDiag" / asset, APP_DIR / "UnlockerInstaller" / asset,
                      APP_DIR / "ssdiag.exe"]
    for path in candidates:
        c = os.path.abspath(path)
        if os.path.isfile(c):
            try:
                with open(c, "rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                        continue
                r = subprocess.run([c], cwd=os.path.dirname(c), capture_output=True, text=True, errors="replace", timeout=60)
                if r.returncode:
                    return {"path": c, "unlock": None, "verdict": f"ssdiag exit {r.returncode}", "output":r.stdout+"\n"+r.stderr}
                output = r.stdout + "\n" + r.stderr
                return {"path": c, **parse_ssdiag(output), "output": output}
            except (OSError, subprocess.SubprocessError) as exc:
                return {"path": c, "unlock": None, "verdict": str(exc)}
    return {"path": None, "unlock": None, "verdict": "Verified local ssdiag 0.9.14 missing"}

def fix_report(state, actual_registry=None, ssdiag_text=None, roots=()):
    reg = registry_status(state, actual_registry or {})
    missing = [r for r in reg if r["status"] in ("missing", "incorrect")]
    ss = parse_ssdiag(ssdiag_text) if ssdiag_text is not None else run_ssdiag()
    return {"registry": reg, "missing": missing, "ssdiag": ss,
            "iso_folders": find_iso_folders(roots),
            "available_fixes": [f"{r['key']}: {r['action']}" for r in missing] +
                            ([] if ss["unlock"] else ["Unlock unverified. "
                             "Review RTD3 and the boot path, then run SSDiag again."])}

def render_report(rep, plan=None):
    lines = ["FIX / STATUS", f"ssdiag: {rep['ssdiag']['verdict']}"]
    for r in rep["registry"]:
        lines.append(f"  {r['key']}: {r['status']} (expected_value {r['want']}, actual_value {r['got']})")
    lines.append("Missing/Doing it again: " + (", ".join(rep["available_fixes"]) or "Nothing, everything"))
    if plan:
        lines.append(f"Total PARTITIONS {plan['total_gib']} GiB, system ca. "
                     f"{plan['system_estimate_gib']} GiB, EFI partitions {plan['efi_partitions']}")
        for p in plan["partitions"]:
            lines.append(f"  P{p['number']} {p['label']} {p['fs']} {p['gib']} GiB - {p['contents']}")
        lines.append(plan["note"])
    return "\n".join(lines)
