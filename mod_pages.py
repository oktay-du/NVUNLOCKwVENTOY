"""Own main menu pages: Nahimic/Windows, Software, CPU/Mainboard.

Unlocking Nahimic and Windows mods individually
on your own side like the GPU mods, software on your own side,
Other hardware (CPU/Mainboard etc.) Also own side.
Each line: Group, ACTIVE (green) / OFF (grey) / INCOMPATIBLE
(red, boot disabled, not loaded), Detail/Reason.
Nahimic remains enabled by default without double certification.
"""
import settings_model as sm
from active_badge import badge_state
from categories import TOOL_KEYS
from incompatible import compatibility, boot_module_compatibility, superseded_reason

PAGES = [
    ("nahimic_windows", "Nahimic / Windows Mods"),
    ("software", "Software"),
    ("hardware", "CPU / Mainboard / Other hardware"),
]

# No installer options here: Green Curve/Inspector/LACT, etc. are
# already as a catalog program on this page, driver mods only on the
# Driver side, ssdiag/Diagnosis only in Tab 4.
SOFTWARE_OPTION_KEYS = set()
# These settings belong to the hardware side, not Nahimic/Windows.
HARDWARE_OWNED_SETTINGS = {
    "reg_mmcss_cpu_affinity", "reg_cpu_priority",
    "lpp_profile_gaming", "lpp_profile_background", "lpp_build_fast_ac",
    "lpp_storage_check", "lpp_retrim", "lpp_nvidia_ssd_write_fix",
    "lpp_nekodrop", "lpp_intel_telemetry_off",
}
# Catalogue programmes/Tools (No GPU boot mods)
SOFTWARE_CATALOG_KEYS = TOOL_KEYS | {
    "curve", "inspector", "lact", "mango", "basalt", "gamescope",
    "slimit", "slimitd", "smi", "diag", "guide", "editor",
}
HARDWARE_GROUPS = {
    # Only hardware own settings here; Programs (CPU-X, btop,
    # FanControl, LHM, UEFITool) are only on the software side,
    # Nahimic only on the Nahimic side.
    "CPU": {"reg_mmcss_cpu_affinity", "reg_cpu_priority",
            "lpp_profile_gaming", "lpp_profile_background",
            "lpp_build_fast_ac"},
    "Mainboard / Firmware": {"nvstraps_rebar", "rebaruefi", "rebar",
                             "appleefi"},
    "SSD / Storage": {"lpp_storage_check", "lpp_retrim",
                      "lpp_nvidia_ssd_write_fix"},
    "Network / Bluetooth / Intel": {"lpp_nekodrop",
                                     "lpp_intel_telemetry_off"},
}


def _row(group, key, label, detail, on, compatible=True, source="settings"):
    state = badge_state(on, compatible)
    return dict(group=group, key=key, label=label, detail=detail,
                on=bool(on), compatible=compatible, source=source,
                state=("INCOMPATIBLE" if not compatible
                       else "ACTIVE" if on else "OFF"),
                badge=state["text"])


def _option_row(group, opt, enabled, compatible=True):
    detail = opt["description"]
    if "nahimic" in opt["key"]:
        detail += " Nahimic: Default ON, no double confirmation."
    elif opt["category"] == sm.RISKY:
        detail += " Risky: Standard OFF, ON only double confirmed."
    return _row(group, opt["key"], opt["label"], detail,
                enabled.get(opt["key"], opt["default_on"]), compatible)


def nahimic_windows_rows(enabled=None, gpu="RTX 4060"):
    """All Nahimic- (5) and Windows mods individually unlocked."""
    enabled = enabled or {}
    rows = []
    for opt in sm.OPTIONS:
        key = opt["key"]
        if key in HARDWARE_OWNED_SETTINGS:
            continue  # Only on the hardware side
        reason = superseded_reason(key, gpu)
        compat = not reason
        if "nahimic" in key:
            rows.append(_option_row("Nahimic [Windows]", opt, enabled))
        elif key.startswith("reg_"):
            row = _option_row("Windows Registry", opt, enabled, compat)
            if reason:
                row["detail"] = reason + " Red INCOMPATIBLE, not loaded."
            rows.append(row)
        elif key.startswith("lpp_"):
            row = _option_row(
                "Windows / Laptop Performance Plus", opt, enabled, compat)
            if reason:
                row["detail"] = reason + " Red INCOMPATIBLE, not loaded."
            rows.append(row)
    return rows


def software_rows(items=None, selected=None, gpu="RTX 4060",
                  enabled=None):
    """Software/Programs own site, GPU boot mods stay outside."""
    selected, enabled = set(selected or ()), enabled or {}
    rows, seen = [], set()
    for item in items or []:
        if item.get("key") not in SOFTWARE_CATALOG_KEYS or item.get("key") in seen:
            continue
        ok, reason = compatibility(item, gpu)
        rows.append(_row(
            "Software / Programs", item["key"],
            item.get("name", item["key"]),
            reason or "Program on USB/PC, not a GPU boot mod. "
                      "Installations = Package on stick, active in OS.",
            item["key"] in selected, ok, source="catalog"))
        seen.add(item["key"])
    return rows


def hardware_rows(items=None, selected=None, gpu="RTX 4060",
                  enabled=None, unlocker_active=True):
    """CPU/Mainboard/Other hardware, separate from GPU mods."""
    selected, enabled = set(selected or ()), enabled or {}
    by_key = {o["key"]: o for o in sm.OPTIONS}
    catalog = {i.get("key"): i for i in items or []}
    rows = []
    for group, keys in HARDWARE_GROUPS.items():
        for key in sorted(keys):
            if key in by_key:
                compat = True
                if key in ("nvstraps_rebar", "rebaruefi"):
                    compat, reason = boot_module_compatibility(
                        "rebar" if key == "nvstraps_rebar" else "rebaruefi",
                        gpu, unlocker_active)
                    row = _option_row(group, by_key[key], enabled, compat)
                    if not compat:
                        row["detail"] = (reason + " Red INCOMPATIBLE, "
                                         "boot disabled, not loaded.")
                    rows.append(row)
                else:
                    rows.append(_option_row(group, by_key[key], enabled))
            elif key in catalog:
                item = catalog[key]
                ok, reason = compatibility(item, gpu)
                if key in ("rebar", "rebaruefi"):
                    ok, reason = boot_module_compatibility(
                        key, gpu, unlocker_active)
                rows.append(_row(
                    group, key, item.get("name", key),
                    reason or "Other hardware, not a GPU mod.",
                    key in selected, ok, source="catalog"))
    return rows


def page_rows(page, items=None, selected=None, gpu="RTX 4060",
              enabled=None, unlocker_active=True):
    if page == "nahimic_windows":
        return nahimic_windows_rows(enabled, gpu)
    if page == "software":
        return software_rows(items, selected, gpu, enabled)
    if page == "hardware":
        return hardware_rows(items, selected, gpu, enabled,
                             unlocker_active)
    raise ValueError(f"Unknown page: {page}")


def counts(rows):
    return {
        "total": len(rows),
        "active": sum(r["state"] == "ACTIVE" for r in rows),
        "off": sum(r["state"] == "OFF" for r in rows),
        "incompatible": sum(r["state"] == "INCOMPATIBLE" for r in rows),
    }


def render_page(page, rows):
    title = dict(PAGES)[page]
    c = counts(rows)
    lines = [f"{title}: {c['active']} ACTIVE, {c['off']} OFF, "
             f"{c['incompatible']} Red INCOMPATIBLE "
             "(boot disabled, not loaded)"]
    group = None
    for row in rows:
        if row["group"] != group:
            group = row["group"]
            lines.append(f"\n[{group}]")
        lines.append(f"  {row['badge']} {row['label']} - {row['detail']}")
    return "\n".join(lines)
