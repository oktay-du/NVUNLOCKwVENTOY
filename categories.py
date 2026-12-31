"""Categories: Page 2 = Categories of/From, side 3 = Unlocked.

"On page 2, there must be categories that
And in the third page, the categories are opened up
and all their files, which are supposed to be pure, with the incompatible."

Therefore, page 2 shows only the categories as switches
(Green ACTIVE / Gray / Red INCOMPATIBLE, if in the category
nothing can be executed on this GPU or exclusion applies).
Page 3 shows the same categories as foldable groups with
All files/Packages under, incompatible red INCOMPATIBLE,
boot disabled, not loaded - but installable on the stick.
"""
from incompatible import compatibility, boot_module_compatibility

# Order = advertisement on page 2 and 3.
CATEGORIES = [
    ("boot", "Boot / Unlocker · Ventoy → NVUNLOCK → Windows"),
    ("ventoy", "Ventoy/YUMI menu + Diagnostics + Key 9 WinPE"),
    ("rebar", "Resizable BAR · Disabled when covered by rc7"),
    ("windows", "Windows: Mods in the OS"),
    ("linux", "Linux: Mods in the OS (Dual-Boot)"),
    ("registry", "Registry / Scripts [Windows]"),
    ("laptop", "Laptop Performance Plus [Windows]"),
    ("bios", "BIOS / Firmware-Tools"),
    ("driver", "Driver / NVCleanstall / NVENC"),
    ("tools", "Monitoring / Diagnostics / Tools"),
    ("research", "Research and special hardware · No package"),
]
CATEGORY_LABEL = dict(CATEGORIES)
# Virtual installer mods per category (Tab 4 / Boot menu):
# Ventoy: Win with/Without, Linux with/without, button 9, diagnosis = 6
# Registry: reg_* Mods in settings_model = 11, Laptop: lpp_* = 37
VIRTUAL = {"ventoy": 6, "registry": 11, "laptop": 37}

BOOT_KEYS = set("usb tray zag ada mix tur universal ginza zihao aar koh "
                "ad103".split())
REBAR_KEYS = {"rebar", "rebaruefi", "appleefi"}
BIOS_KEYS = set("uefitool editor guide".split())
DRIVER_KEYS = set("vixwin vixlinux enc openkernel nvdriver winrs "
                  "nvclean".split())
TOOL_KEYS = set("fancontrol renderdoc reshade ddu ff nvtop vk clinfo "
                "btop cpux memtest present mango lhm caps dxvk vkd3d "
                "basalt gamescope magpie lact slimit slimitd smi "
                "inspector curve nvitop ns diag radeontop".split())
RESEARCH_KEYS = set("vgpu cmp cmp170".split())


def category_of(item):
    """Catalogue entry -> Category locks."""
    key = item.get("key", "")
    if key in BOOT_KEYS:
        return "boot"
    if key in REBAR_KEYS:
        return "rebar"
    if key in BIOS_KEYS:
        return "bios"
    if key in DRIVER_KEYS:
        return "driver"
    if key in RESEARCH_KEYS:
        return "research"
    stage = " ".join(item.get("assessment") or []).lower()
    if "research" in stage or "issue" in stage or "special_hardware" in stage:
        return "research"
    # Group by operating system before assigning generic tools.
    # All compatible entries (Green Curve, Inspector, LACT ...),
    # Remained in "windows" only AMD/Intel -> Category red
    # INCOMPATIBLE 0/5, Linux/Drivers off. Now: W->windows,
    # L->linux, only WL/universal -> tools.
    oscode = item.get("os", "")
    if oscode == "L":
        return "linux"
    if oscode == "W":
        return "windows"
    return "tools"  # WL / universal tools


def group_items(items):
    """{Category: [items]} in CATEGORIES order, nothing is lost."""
    groups = {key: [] for key, _ in CATEGORIES}
    for item in items:
        groups[category_of(item)].append(item)
    return groups


def category_state(items, selected, gpu, unlocker_active=True, virtual_on=None):
    """Condition by category for side 2.

    Reversing: {key: dict(label,total,selected,compatible,incompatible,
    state)} with state in ACTIVE/OFF/INCOMPATIBLE.
    INCOMPATIBLE (red) only if not a single compatible element in
    the category is; ReBAR Category Additional
    boot_module_compatibility (Exclusion if ReBAR already goes).
    Ventoy/Registry/Laptop are installer categories without catalog-
    Files: They are standard active.
    """
    groups = group_items(items)
    out = {}
    for key, label in CATEGORIES:
        members = groups.get(key, [])
        compat = [x for x in members if compatibility(x, gpu)[0]]
        if key == "rebar":
            ok = any(boot_module_compatibility(k, gpu, unlocker_active)[0]
                     for k in ("rebar", "rebaruefi"))
            compat = compat if ok else []
        chosen = [x for x in members if x["key"] in selected]
        total, sel = len(members), len(chosen)
        if key in VIRTUAL:
            # Installer categories without catalog files: Real Mod-
            # Numbers instead 0/0 (Ventoy, Registry Mods,
            # Laptop Performance Plus), Default ON. virtual_on
            # (z. B. Ventoy/button 9 off) Make them honest,
            # Keep the checkbox and active count in sync.
            total = VIRTUAL[key]
            on = True if virtual_on is None else virtual_on.get(key, True)
            sel = total if on else 0
            state = "ACTIVE" if on else "OFF"
        elif members and not compat:
            state = "INCOMPATIBLE"  # Only genuine: Nothing executable
        elif chosen:
            state = "ACTIVE"
        else:
            state = "OFF"
        out[key] = dict(label=label, total=total,
                        selected=sel, compatible=len(compat),
                        incompatible=len(members) - len(compat),
                        state=state)
    return out


def toggle_category(items, selected, category, on, gpu):
    """Enable or disable compatible files in a category.

    Incompatible remains red INCOMPATIBLE: They will turn on when they are turned on
    Not activated (boot disabled, not loaded), However,
    be selected individually on page 3 as a package for another PC.
    """
    selected = set(selected)
    if category in VIRTUAL:
        return selected  # Installer category: No catalogue files, nothing to delete
    for item in group_items(items).get(category, []):
        if on and compatibility(item, gpu)[0]:
            selected.add(item["key"])
        elif not on:
            selected.discard(item["key"])
    return selected


def render_categories(states):
    lines = []
    for key, _ in CATEGORIES:
        s = states[key]
        lines.append(f"[{s['state']}] {s['label']}: {s['selected']}/"
                     f"{s['total']} selected, {s['incompatible']} marked "
                     "INCOMPATIBLE (boot disabled, not loaded)")
    return "\n".join(lines)


def apply_category_toggle(active, items, category, on, gpu):
    """Apply category click in-place, other categories remain.

    Regression 0.59.0: Studio made active.clear() BEFORE
    toggle_category(items, active, ...) Read the old selection.
    This eliminated every category click (z. B. Boot/Unlocker
    an) the selection of all other categories - they closed
    They’re not going to have to do the same thing, they’re just doing the math,
    Then replace it with.
    """
    new = toggle_category(items, set(active), category, on, gpu)
    active.clear()
    active.update(new)
    return active
