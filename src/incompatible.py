"""GPU-Kompatibilitaet: Mark incompatible mods red, never load.

Mods that are not executable on the selected GPU
are marked in red as INCOMPATIBLE
USB stick installed/Location (For example, for another PC), but in
of the boot order it is DISABLED and will not load.

Cause of error in screenshot: Catalogue entries with empty
Familienliste (z. B. Pascal-PRs GP106M/GP102/GP104/GP107) were considered as
"Compatible with everything" and were on the RTX 4060 green ACTIVE.
Here is the GPU series from assessment[0] (GPU area) and name
Read when families is empty.
"""
import re

# Locket with known close GPU binding (From catalogue/Investigation).
SPECIAL_FAMILIES = {
    "usb": {"16", "20", "30", "40"},        # nv-uefi-unlocker, no 10/50
    "tray": {"16", "20", "30", "40"},
    "zag": {"20", "30"},                     # Zagitta Linux, 20 exp
    "ada": {"40"}, "zihao": {"40"}, "ad103": {"40"},
    "mix": {"30", "40"}, "tur": {"16", "20"}, "koh": {"16", "20"},
    "ginza": {"30"},                         # only RTX 3090 FE
    "universal": {"16", "20", "30", "40"},
    "aar": {"20", "30", "40"},
    "vixwin": {"16", "20", "30", "40", "50"},
    "vixlinux": {"16", "20", "30", "40", "50"},
    "enc": {"10", "16", "20", "30", "40", "50"},
    "rebar": {"16", "20"},                   # NvStrapsReBar GTX16/RTX20
    "rebaruefi": {"10", "16", "20"},         # Only without native ReBAR
    "nvoc": {"50"},                          # Blackwell
    "rtx2060": {"20"},
    "cmp": set(), "cmp170": set(), "vgpu": {"10", "16", "20"},
    "winrs": {"50"},
    "editor": {"16", "20", "30", "40", "50"},
    "openkernel": {"16", "20", "30", "40", "50"},
}
# rc7 covers GTX16/RTX20/30/40 Then, make Rebar himself (Turing:
# rebar=Auto, Ampere/Ada nativ). The separate
# ReBAR-Thinger (NvStrapsReBar/ReBarUEFI/ReBarState-Port) are for
# all rc7 GPUs disabled - red INCOMPATIBLE, boot disabled, not
# loaded independently of the unlocker switch7
# (z. B. GTX10) ReBarUEFI remains the way.
RC7_FAMILIES = {"16", "20", "30", "40"}
REBAR_ALTERNATIVE_KEYS = {"rebar", "rebaruefi", "rebar138"}
# MOD-PRIORITAET 0.63.0 (2026-12-31): Highest priority has been
# nv-uefi-unlocker rc7. all mods whose function is already in rc7 (or
# in another, more comprehensive mod) are contained in red
# Incompatibility deactivated: Boot disabled, not loaded, package may be
# I’m going to put another PC on the stick
# rc7 series independent of the Unlocker switch.
# key -> (contained in, function)
SUPERSEDED_BY_RC7 = {
    # Alternative Unlocker / Tensor-/GPC-/TPC-Unlocks: RC7 does that
    # themselves (Tensor, Turing GPC+TPC all-off, Quadro, Reconnect).
    "zag": ("nv-uefi-unlocker rc7", "Tensor-Unlock (Even before Linux)"),
    "ada": ("nv-uefi-unlocker rc7", "Ada-Unlock"),
    "mix": ("nv-uefi-unlocker rc7", "Ampere/Ada-Unlock"),
    "tur": ("nv-uefi-unlocker rc7", "Turing GPC/TPC-Unlock"),
    "universal": ("nv-uefi-unlocker rc7", "Tensor-Unlock"),
    "ginza": ("nv-uefi-unlocker rc7", "RTX-3090-Unlock"),
    "zihao": ("nv-uefi-unlocker rc7", "Ada-Unlock"),
    "aar": ("nv-uefi-unlocker rc7", "Filter driver unlock"),
    "koh": ("nv-uefi-unlocker rc7", "Unlock research"),
    "ad103": ("nv-uefi-unlocker rc7", "AD103-ROM-Unlock"),
    "tray": ("nv-uefi-unlocker rc7 + ssdiag", "Unlock-Status"),
    # rc7 Own Issue Entry: Included in rc7, no extra mod.
    "usb477": ("nv-uefi-unlocker rc7", "ACPI patch installed"),
    "usb408": ("nv-uefi-unlocker rc7", "GOP/Indicators fitted on board"),
    "usb405": ("nv-uefi-unlocker rc7", "Diagnosis of ssdiag"),
    # ReBAR-Thinger: rc7 makes ReBAR itself.
    "rebar": ("nv-uefi-unlocker rc7", "ReBAR"),
    "rebaruefi": ("nv-uefi-unlocker rc7", "ReBAR"),
    "rebar138": ("nv-uefi-unlocker rc7", "ReBAR"),
    # Issue-/Research doublets of more comprehensive mods.
    "curve25": ("Green Curve", "Luefter/Simulation"),
    "editor47": ("Vix Offline-Editor", "Turing-Speicherinventar"),
}
# Settings (Tab 4 / Matrix), The function is in rc7.
SUPERSEDED_SETTINGS = {
    "alt_unlocker": ("nv-uefi-unlocker rc7", "Alternative Unlocker"),
    "zagitta_linux": ("nv-uefi-unlocker rc7", "Tensor-Unlock"),
    "nvstraps_rebar": ("nv-uefi-unlocker rc7", "ReBAR"),
    "rebaruefi": ("nv-uefi-unlocker rc7", "ReBAR"),
    "early_pcie_reconnect": ("nv-uefi-unlocker rc7",
                             "includes early PCIe reconnection"),
    "reg_rebar_profile": ("nv-uefi-unlocker rc7", "ReBAR"),
    "lpp_unlocker_active": ("nv-uefi-unlocker rc7 + ssdiag",
                            "Unlocker-active indication"),
}


def superseded_reason(key, gpu):
    """Reason if Mod is refurbished on this GPU of rc7, otherwise ''."""
    fam = gpu_family(gpu)
    table = {**SUPERSEDED_BY_RC7, **SUPERSEDED_SETTINGS}
    if key in table and fam in RC7_FAMILIES:
        winner, feature = table[key]
        return (f"Deactivated: {feature} is already in {winner} "
                f"Containing (Highest priority), Series {fam} shall be "
                "covered by rc7, red INCOMPATIBLE, boot disabled, "
                "Not loaded")
    return ""

AMD_KEYS = set("ags rga rgp rmv rgd amdprofile fsr amdgpu radeontop".split())
INTEL_KEYS = set("intelgpu intelcompute igcl xpu xess appleefi".split())
# Universal tools: run independently from the GPU series.
UNIVERSAL_KEYS = set(
    "uefitool fancontrol renderdoc reshade ddu ff memtest present mango "
    "lhm caps dxvk vkd3d basalt gamescope magpie vk clinfo btop cpux "
    "nvtop lact guide diag".split())

_ARCH = [
    (r"\bpascal\b|\bgp10[0-9]\b|\bgp106m\b|\bgtx ?10[0-9]0\b", {"10"}),
    (r"\bmaxwell\b|\bgm[12]0[0-9]\b|\bgtx ?9[0-9]0\b", {"9"}),
    (r"\bturing\b|\btu10[0-9]\b|\bgtx ?16[0-9]0\b|\brtx ?20[0-9]0\b", {"16", "20"}),
    (r"\bampere\b|\bga10[0-9]\b|\brtx ?30[0-9]0\b", {"30"}),
    (r"\bada\b|\bad10[0-9]\b|\brtx ?40[0-9]0\b", {"40"}),
    (r"\bblackwell\b|\bgb[12]0[0-9]\b|\brtx ?50[0-9]0\b", {"50"}),
]


def gpu_family(gpu):
    """'RTX 4060'/'28A0 | RTX 4060'/'40' -> '40'; AMD/Intel -> Vendor."""
    s = str(gpu or "")
    if re.search(r"\b(?:AMD|Radeon)\b|(?:^|\s)1002:",s,re.I):
        return "AMD"
    if re.search(r"\bIntel\b|(?:^|\s)8086:",s,re.I):
        return "Intel"
    if s.strip() in {"9", "10", "16", "20", "30", "40", "50"}:
        return s.strip()
    m = re.search(r"\b(?:RTX|GTX)\s*([1-5][0-9])[0-9]{2}\b", s, re.I)
    if m:
        return m.group(1)
    for pat, fams in _ARCH:
        if re.search(pat, s, re.I):
            return sorted(fams)[-1]
    return "?"


def _range_families(text):
    """'GTX 10/16 · RTX 20-50' -> {'10','16','20','30','40','50'}."""
    t = str(text or "")
    fams = set()
    for lo, hi in re.findall(r"(\d{2})\s*[-\u2013]\s*(\d{2})", t):
        order = ["10", "16", "20", "30", "40", "50"]
        if lo in order and hi in order:
            fams.update(order[order.index(lo):order.index(hi) + 1])
    for n in re.findall(r"(?:GTX|RTX)?\s*\b(10|16|20|30|40|50)\b", t):
        fams.add(n)
    return fams


def item_families(item):
    """Allowed NVIDIA series of a catalog entry, None = universal."""
    key = item.get("key", "")
    if key in UNIVERSAL_KEYS:
        return None
    if key in SPECIAL_FAMILIES:
        return set(SPECIAL_FAMILIES[key])
    fams = {str(f) for f in (item.get("families") or [])}
    if fams:
        return fams
    # Empty families list. Infer from the GPU range and name (Pascal PRs, etc.)
    text = " ".join([str((item.get("assessment") or [""])[0]),
                     str(item.get("name", ""))])
    for pat, arch in _ARCH:
        if re.search(pat, text, re.I):
            return set(arch)
    fams = _range_families(text)
    return fams or None


def compatibility(item, gpu):
    """(compatible, reason). gpu = Family ('40') or name ('RTX 4060')."""
    fam = gpu_family(gpu)
    key = item.get("key", "")
    name = item.get("name", key)
    if fam == "?":
        if key in UNIVERSAL_KEYS:
            return True, ""
        return False, "Unknown GPU. Select a supported family before enabling device-specific mods."
    reason = superseded_reason(key, gpu)
    if reason:
        return False, f"{name} {reason}"
    if key in AMD_KEYS:
        ok = fam == "AMD"
        return ok, "" if ok else f"{name} is AMD-only, GPU is {gpu}"
    if key in INTEL_KEYS:
        ok = fam == "Intel"
        return ok, "" if ok else f"{name} is Intel-only, GPU is {gpu}"
    if fam in ("AMD", "Intel"):
        # NVIDIA mods on AMD/Intel red, universal tools remain ok.
        if key in UNIVERSAL_KEYS or key == "lact":
            return True, ""
        return False, f"{name} is NVIDIA, GPU {fam}"
    fams = item_families(item)
    if fams is None:
        return True, ""
    if fam in fams:
        return True, ""
    area = (item.get("assessment") or [""])[0]
    return False, (f"{name} Need {area or '/'.join(sorted(fams))}, "
                   f"The GPU series is {fam}")


def is_compatible(item, gpu):
    return compatibility(item, gpu)[0]


# Series with native ReBAR (RTX 30/40/50): ReBAR mods are there
# Exclusion, not only "off". Screenshot page 2 (RTX 4060):
# NvStrapsReBar/Rebaruefi were grey out instead of red incompatibility.
NATIVE_REBAR = {"30", "40", "50"}


def boot_module_compatibility(key, gpu, unlocker_active=True, *args):
    """Tab 2 GPU-Boot-Module: (compatible, reason).

    usb        nv-uefi-unlocker: Series 16/20/30/40.
    rebar      NvStrapsReBar: Deactivated on all rc7 GPUs
               (16/20/30/40), Whether unlocker on or off.
    rebaruefi  ReBarUEFI: also deactivated on rc7 GPUs, only
               Outside RC7 (GTX10) The Rebar Path.
    Incompatible means red INCOMPATIBLE, boot disabled, not
    Loaded - not gray off.
    """
    fam = gpu_family(gpu)
    if fam == "?":
        return False, "Unknown GPU. A compatible device is required for a boot module."
    if key == "usb":
        ok = fam in SPECIAL_FAMILIES["usb"]
        return ok, "" if ok else (
            f"nv-uefi-unlocker needs series 16/20/30/40, GPU is {gpu}")
    reason = superseded_reason(key, gpu)
    if reason and key not in ("rebar", "rebaruefi"):
        return False, reason
    if key in ("rebar", "rebaruefi"):
        label = "NvStrapsReBar" if key == "rebar" else "ReBarUEFI"
        if fam in RC7_FAMILIES:
            return False, (f"{label} Deactivated: rc7 covers the row {fam} "
                           "and makes ReBAR himself, boot disabled, "
                           "Not loaded")
        if fam in NATIVE_REBAR:
            return False, (f"{label} excluded because {gpu} has "
                           "native ReBAR support. Boot disabled")
        if fam not in SPECIAL_FAMILIES[key]:
            return False, (f"{label} Needs a series "
                           f"{'/'.join(sorted(SPECIAL_FAMILIES[key]))}, "
                           f"GPU is {gpu}, Boot disabled")
        return True, ""
    return True, ""


def boot_order(items, selected_keys, gpu):
    """Boot order: Installed != Loaded.

    Reversing: dict with installed (All of them were elected, and they were allowed to
    Drive), loaded (compatible, are loaded), disabled (rot,
    Incompatible, disabled in boot order, not loaded).
    """
    by_key = {x["key"]: x for x in items}
    installed, loaded, disabled = [], [], []
    for key in sorted(selected_keys):
        item = by_key.get(key)
        if item is None:
            continue
        installed.append(key)
        ok, reason = compatibility(item, gpu)
        if ok:
            loaded.append(key)
        else:
            disabled.append({"key": key, "name": item.get("name", key),
                             "reason": reason, "state": "disabled",
                             "installed": True, "loaded": False})
    return {"installed": installed, "loaded": loaded, "disabled": disabled}


def render_disabled(plan):
    """Text for preview/boot order, red marked thought."""
    if not plan["disabled"]:
        return "No incompatible boot modules selected."
    lines = ["INCOMPATIBLE / DISABLED in boot order "
             "(installed on the stick, is NOT loaded):"]
    for d in plan["disabled"]:
        lines.append(f"  [INCOMPATIBLE] {d['name']} - {d['reason']}")
    return "\n".join(lines)
