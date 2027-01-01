"""Pure UI decisions, server-testable without Tk."""
ISO_HELP=("Optional: normal ISO file that is already on the stick "
 "(folder YUMI or ISO). No special YUMI-ISO required. "
 "Empty = Timer starts 'Windows with mods'.")
def stick_decision(stick_gpu, local_gpu):
    if not stick_gpu or not local_gpu or stick_gpu==local_gpu: return "load"
    return "ask"  # Yes=old PC/Stick, No=This PC is new, cancel=leave unchanged
def default_keys(items, family, matches, pin, compatible=None):
    """Select compatible packages by default. Exclude research entries and unsupported hardware."""
    out=set()
    for x in items:
        k=x["key"]
        if compatible is not None and not compatible(x,family):
            continue  # Red INCOMPATIBLE, non-standard
        stage=" ".join(x.get("assessment") or []).lower()
        if "research" in stage or "special_hardware" in stage:
            continue
        if compatible is not None:
            out.add(k)  # Compatibility = Default ON, package/Pin no matter what
        elif any(matches(k,oscode,family) and pin(k,oscode,True)
                 for oscode in ("W","L")):
            out.add(k)
    return out
def status_label(raw, item_os, current_os, compatible=True):
    if not compatible:
        return "INCOMPATIBLE · boot disabled, not loaded"
    if raw=="Other OS / GPU" and current_os not in item_os:
        return "Dual-boot package (Other OS)"
    return raw

def merge_profile_selection(items, family, selected, disabled=None,
                            complete=False, matches=None, pin=None,
                            compatible=None):
    """Combine profile selection with defaults (0.60.0).

    Old profiles (selection.json / Default) Only store them
    Selected projects, not explicit OFF entries.
    When Loading, This Lucky List Replaced the Defaults
    Complete: Boot/Unlocker, Linux, drivers etc. were OFF,
    without NVUNLOCKwVENTOY having expressed anything (Screenshot page 2,
    RTX 2080; The same way also with the MSI/RTX 4060-Stick).
    Missing entries therefore charge to (All compatible
    Defaults). New profiles set selection_complete=True
    plus disabled=[EXPRESSIVE OFF]; Then there remains a
    Expressed also from.
    """
    chosen = set(selected or ())
    if complete:
        return chosen - set(disabled or ())
    return chosen | default_keys(items, family, matches, pin,
                                 compatible=compatible)
