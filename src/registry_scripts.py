"""Review local Windows registry values and prepare scripts independently of USB creation."""
import os, sys
import settings_model as sm

APPLY_CMD = r"pwsh -NoProfile -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1"
FIXCHECK_CMD = r"pwsh -NoProfile -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Fix-Check.ps1"

# Primary value per mod for reading (hive, subkey, name, shall)
READ_MAP = {
    "reg_game_mode": ("HKCU", r"Software\Microsoft\GameBar", "AllowAutoGameMode", 1),
    "reg_hags": ("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode", 2),
    "reg_mmcss_cpu_affinity": ("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile", "SystemResponsiveness", 10),
    "reg_cpu_priority": ("HKLM", r"SYSTEM\CurrentControlSet\Control\PriorityControl", "Win32PrioritySeparation", 38),
    "reg_power_throttling_off": ("HKLM", r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling", "PowerThrottlingOff", 1),
    "reg_nvidia_sharpen_legacy": ("HKLM", r"SYSTEM\CurrentControlSet\Services\nvlddmkm\FTS", "EnableGR535", 0),
    "reg_cache_large_system": ("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management", "LargeSystemCache", 1),
    "reg_tdr_delay": ("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "TdrDelay", 10),
    "reg_mpo_off": ("HKLM", r"SOFTWARE\Microsoft\Windows\Dwm", "OverlayTestMode", 5),
    # reg_rtd3: per NVIDIA adapter, see read_rtd3()
    # reg_rebar_profile: No key, just check
}

SCRIPTS = [
    ("Apply-RegistryMods.ps1", "Applying Registry Mods (Admin, Backup in local app data, -Restore rueckgaengig)", APPLY_CMD),
    ("Fix-Check.ps1", "ssdiag + Registry + Check partitions read only", FIXCHECK_CMD),
    (r"LaptopPerformancePlus\Performance.ps1", "Laptop Performance Plus Profile", r"pwsh -NoProfile -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1"),
    (r"LaptopPerformancePlus\Windows.ps1", "Windows optimizations (long paths, explorer, mouse, advertising ID)", r"pwsh -NoProfile -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Windows.ps1"),
    (r"LaptopPerformancePlus\Nahimic.ps1", "Nahimic Adjustment Default ON", r"pwsh -NoProfile -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Nahimic.ps1"),
    (r"LaptopPerformancePlus\ReBAR.ps1", "Rebar tests", r"pwsh -NoProfile -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\ReBAR.ps1"),
    (r"LaptopPerformancePlus\CPU.ps1", "CPU/Affinity", r"pwsh -NoProfile -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\CPU.ps1"),
]

def read_actual():
    """Real Values from Windows Registry; Except for windows (unknown)."""
    actual = {}
    if sys.platform != "win32":
        return actual
    import winreg
    hives = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}
    for key, (hive, sub, name, _want) in READ_MAP.items():
        try:
            with winreg.OpenKey(hives[hive], sub) as k:
                actual[key] = winreg.QueryValueEx(k, name)[0]
        except OSError:
            actual[key] = None
    actual["reg_rtd3"] = read_rtd3()
    return actual

def rtd3_from_adapters(adapters):
    """RTD3 status from adapter list [{desc, provider, value}].

    Just count real NVIDIA adapters 'Properties'-Submersible
    The display class (No driverdesc) CANNOT be an adapter without
    Count value - that’s exactly what the app always is=Report nons,
    EnableRuntimePowerManagement=0 It was set (0.57-Fix).
    """
    vals = []
    for a in adapters:
        text = (str(a.get("desc") or "") + " " + str(a.get("provider") or "")).upper()
        if not any(x in text for x in ("NVIDIA", "GEFORCE", "RTX", "GTX", "QUADRO")):
            continue
        vals.append(a.get("value"))  # None = Value missing from the NVIDIA adapter
    if not vals:
        return None
    return 0 if all(v == 0 for v in vals) else next(v for v in vals if v != 0)

def read_rtd3():
    """0 When all NVIDIA adapters EnableRuntimePowerManagement=0, Other value/None."""
    if sys.platform != "win32":
        return None
    import winreg
    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    adapters = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as root:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, i); i += 1
                except OSError:
                    break
                if not sub.isdigit():
                    continue  # z. B. 'Properties': No adapter
                entry = {"desc": None, "provider": None, "value": None}
                try:
                    with winreg.OpenKey(root, sub) as k:
                        for field, name in (("desc", "DriverDesc"),
                                            ("provider", "ProviderName"),
                                            ("value", "EnableRuntimePowerManagement")):
                            try:
                                entry[field] = winreg.QueryValueEx(k, name)[0]
                            except OSError:
                                pass
                except OSError:
                    continue
                adapters.append(entry)
    except OSError:
        return None
    return rtd3_from_adapters(adapters)

def status_rows(state, actual=None):
    """OK/missing/incorrect per active registry mod, with target/Is and Action."""
    provided = actual is not None
    if actual is None:
        actual = read_actual()
    rows = []
    for key, path, name, value_type, want in sm.registry_plan(state):
        got = actual.get(key, None)
        if key == "reg_rebar_profile":
            status = "check-only"
        elif not provided and sys.platform != "win32" and key not in actual:
            status = "unknown (No Windows)"
        elif got == want:
            status = "OK"
        elif got is None:
            status = "missing"
        else:
            status = "incorrect"
        rows.append({"key": key, "label": sm.BY_KEY[key]["label"], "path": path,
                     "name": name, "want": want, "got": got, "status": status,
                     "action": "none" if status in ("OK", "check-only")
                               else "Apply before stick creation"})
    return rows

def summary(rows):
    ok = [r for r in rows if r["status"] == "OK"]
    todo = [r for r in rows if r["status"] in ("missing", "incorrect")]
    return {"ok": len(ok), "todo": len(todo), "todo_keys": [r["key"] for r in todo],
            "all_ok": not todo}

def before_usb_decision(rows, user_yes):
    """Before stick creation: Apply missing values or consciously jump over."""
    s = summary(rows)
    if s["all_ok"]:
        return "no_action_needed"
    return "apply_before_usb" if user_yes else "skip_confirmed"

def render_page(state, actual=None):
    rows = status_rows(state, actual)
    s = summary(rows)
    lines = ["Registry and Scripts [Windows]",
             f"OK: {s['ok']}  Missing or incorrect: {s['todo']}"
             + (f" ({', '.join(s['todo_keys'])})" if s["todo_keys"] else ""),
             ""]
    for r in rows:
        lines.append(f"[{r['status']}] {r['label']}")
        lines.append(f"    {r['path']}  {r['name']}  expected_value={r['want']} actual_value={r['got']}")
    lines += ["", "Scripts:"]
    for name, desc, cmd in SCRIPTS:
        lines.append(f"- {name}: {desc}")
        lines.append(f"    {cmd}")
    lines += ["",
              "This view only affects this PC. The USB assistant does not change its registry."]
    return "\n".join(lines)
