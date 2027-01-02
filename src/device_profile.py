"""Device selection in the main menu loads its profile (0.66.0).

"So if you choose the range in
Main menu should have the right settings already as a profile
loaded."

Before, picking a GPU in Tab 1 (family/variant/VRAM/DEV/SUBSYS,
local adapter, this one/Another PC) only redrew the lists: the mod
selection and the Tab-4 settings kept whatever the previous device
had, so e.g. gpc/tpc/rebar fields, RTD3 and the category defaults
were those of the wrong GPU until "Default values" was pressed.

Now every explicit device selection loads the profile for exactly
that device:

  1. a saved local profile whose gpu field matches the exact
     DEV+SUBSYS (then DEV alone) wins and is restored as-is;
  2. otherwise the built-in device profile is loaded: compatible
     defaults for this GPU family (green ACTIVE / red
     INCOMPATIBLE / grey OFF from the Start), Tab-4 settings from
     gpu_config for this exact device (gpc/tpc/rebar/quadro),
     rc7 highest priority (alternatives/ReBAR tools off), RTD3 on
     when rc7/mobile needs it, Unlocker 0 s, Ventoy 10 s, button 9
     on, Preview on.

Loading a stick profile or resetting must not be overridden, so
Studio only calls this on explicit user selection, never from
display()/restore()/reset().
"""
import copy
import re

import gpu_config
import settings_model

# Already contained in rc7 / superseded by it: never on in the
# built-in profile of an rc7 GPU (red INCOMPATIBLE in the UI).
RC7_SUPERSEDED = (
    "alt_unlocker", "zagitta_linux", "nvstraps_rebar",
    "rebaruefi", "early_pcie_reconnect", "reg_rebar_profile",
    "lpp_unlocker_active",
)


def minimal_settings(cfg):
    """USB boot only. SSDiag is bundled, no OS tweaks are scheduled."""
    state = settings_for(cfg)
    for key in state["enabled"]:
        state["enabled"][key] = bool(cfg.get("rc7")) and key in ("unlocker_pass1", "unlocker_pass2")
    return state


def settings_for(cfg):
    """Tab-4 settings state of the built-in profile for cfg."""
    state = settings_model.defaults()
    en = state["enabled"]
    rc7 = bool(cfg.get("rc7"))
    en["unlocker_pass1"] = rc7
    en["unlocker_pass2"] = rc7
    for key in RC7_SUPERSEDED:
        if rc7 and key in en:
            en[key] = False
    # RTD3=0 is mandatory with rc7 on mobile/hybrid; the standing
    # rule keeps it on with an active unlocker in general.
    if "reg_rtd3" in en:
        en["reg_rtd3"] = bool(rc7 or cfg.get("rtd3_required"))
    cfg1 = state["config"].setdefault("unlocker_pass1", {})
    cfg1["gpc_unlock"] = cfg.get("gpc_unlock") or "off"
    cfg1["tpc_unlock"] = cfg.get("tpc_unlock") or "off"
    cfg1["rebar_arm"] = cfg.get("rebar_arm") or "off"
    if cfg.get("quadro") is not None:
        cfg1["quadro"] = bool(cfg["quadro"])
    cfg1["countdown_seconds"] = 0
    cfg1["wait_for_enter"] = False
    cfg2 = state["config"].setdefault("unlocker_pass2", {})
    cfg2["countdown_seconds"] = 0
    cfg2["wait_for_enter"] = False
    return settings_model.validate(state)


def profile_name(cfg):
    ident = cfg.get("dev") or "no-device-id"
    sub = cfg.get("sub") or ""
    return ("Geaete profile " + ident + " " + str(cfg.get("name") or "")
            + (" " + sub if sub else "")).strip()


def _gpu_parts(data):
    """(dev, sub) from a saved profile's gpu field, or ('','')."""
    gpu = str((data or {}).get("gpu") or "")
    parts = [p.strip().upper() for p in gpu.split("|")]
    dev = parts[0] if parts else ""
    dev = dev.split(":")[-1]  # tolerate VEN:DEV
    if not re.fullmatch(r"[0-9A-F]{4}", dev):
        dev = ""
    sub = parts[2] if len(parts) > 2 else ""
    if not re.fullmatch(r"[0-9A-F]{8}", sub):
        sub = ""
    return dev, sub


def find_saved(cfg, profiles):
    """Best saved profile for this device from {name: data}.

    Exact DEV+SUBSYS beats DEV alone; a profile for another DEV
    never matches.  Returns (name, data) or (None, None)."""
    dev, sub = cfg.get("dev") or "", cfg.get("sub") or ""
    if not dev:
        return None, None
    dev_only = None
    for name in sorted(profiles or {}):
        pdev, psub = _gpu_parts(profiles[name])
        if pdev != dev:
            continue
        if sub and psub == sub:
            return name, copy.deepcopy(profiles[name])
        if not psub and dev_only is None:
            dev_only = (name, copy.deepcopy(profiles[name]))
    return dev_only if dev_only else (None, None)


def render_loaded(cfg, saved_name=None):
    if saved_name:
        return (f'Profile "{saved_name}" Loaded for this device · '
                + gpu_config.render(cfg))
    return ("Loaded device profile: " + profile_name(cfg) + " · "
            + gpu_config.render(cfg))
