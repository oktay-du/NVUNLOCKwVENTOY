"""Mod-File-Matrix: which mod changes which file/Registry/Service.

Overlapping mods should be merged instead of
exclude - from this mod this file, from that mod that file,
Only if two mods have exactly the same goal
write different value, wins the higher priority and the
The other part remains active. Incompatible mods (GPU) shall be in
boot order disabled and not loaded.
"""
import settings_model

# Target = (Type, path/Key). Value = what is written (Merge comparison).
# Enter only targets that the mod really touches.
TOUCHES = {
    "unlocker_pass1": [("boot", "NVUNLOCK:EFI/NVUNLOCK/BOOTX64.EFI", "rc7"),
                       ("file", "NVUNLOCK:tx.ini [GPU]", "settings")],
    "unlocker_pass2": [("boot", "NVUNLOCK:EFI/NVUNLOCK/BOOTX64.EFI", "rc7"),
                       ("file", "NVUNLOCK:tx.ini [Windows]", "chain windows")],
    "alt_unlocker": [("boot", "NVUNLOCK:EFI/NVUNLOCK/BOOTX64.EFI", "alt")],
    "ssdiag_verify": [("file", "NVUNLOCK:ssdiag.exe", "verify only")],
    "green_curve": [("file", "Programs:GreenCurve/config.json", "clocks/fans")],
    "profile_inspector": [("registry", r"HKCU\...\nvtweak profile flags", "inspector")],
    "fan_control": [("file", "Programs:FanControl/config.json", "fan curves")],
    "lact": [("file", "Linux:~/.config/lact/config.yaml", "gpu profile")],
    "mangohud_vkbasalt": [("file", "Linux:~/.config/MangoHud/MangoHud.conf", "overlay"),
                          ("file", "Linux:~/.config/vkBasalt/vkBasalt.conf", "effects")],
    "diagnostics": [("file", "P1:Diagnostics/", "lspci/videoinfo log")],
    "nvclean_preset": [("driver", "Windows:NVIDIA driver package", "telemetry off")],
    "bios_library_copy": [("file", "P1:BIOS-Library/", "all GPUs original+modded")],
    "driver_generation_copy": [("file", "P1:Drivers/", "generated driver")],
    "reg_rtd3": [("registry", r"HKLM\...\Class\{4d36e968}\<adapter>\EnableRuntimePowerManagement", "0")],
    "reg_game_mode": [("registry", r"HKCU\Software\Microsoft\GameBar\AllowAutoGameMode", "1")],
    "reg_hags": [("registry", r"HKLM\SYSTEM\...\GraphicsDrivers\HwSchMode", "2")],
    "reg_mmcss_cpu_affinity": [("registry", r"HKLM\...\Multimedia\SystemProfile\SystemResponsiveness", "10"),
                               ("registry", r"HKLM\...\Tasks\Games\Affinity", "0")],
    "reg_cpu_priority": [("registry", r"HKLM\...\PriorityControl\Win32PrioritySeparation", "38")],
    "reg_rebar_profile": [("registry", r"HKCU\...\nvtweak ReBAR flags", "check/set")],
    "reg_power_throttling_off": [("registry", r"HKLM\...\Power\PowerThrottling\PowerThrottlingOff", "1")],
    "reg_nvidia_sharpen_legacy": [("registry", r"HKLM\SYSTEM\...\nvlddmkm\FTS\EnableGR535", "0")],
    "reg_cache_large_system": [("registry", r"HKLM\...\Memory Management\LargeSystemCache", "1")],
    "reg_tdr_delay": [("registry", r"HKLM\...\GraphicsDrivers\TdrDelay", "10")],
    "reg_mpo_off": [("registry", r"HKLM\SOFTWARE\Microsoft\Windows\Dwm\OverlayTestMode", "5")],
    "vix_loader": [("driver", "Windows:Vix loader service", "tgp override"),
                   ("file", "Programs:Vix/vbios.rom", "loaded at boot")],
    "vix_flash": [("firmware", "GPU:VBIOS flash", "modded vbios")],
    "nvidia_patch": [("driver", "Linux:libnvidia-encode.so", "nvenc unlock")],
    "zagitta_linux": [("driver", "Linux:kernel module gpu-unlock", "tensor unlock")],
    "nvstraps_rebar": [("firmware", "Mainboard:UEFI DXE ReBAR driver", "nvstraps")],
    "rebaruefi": [("firmware", "Mainboard:UEFI DXE ReBAR driver", "rebaruefi")],
}
# Priority for exactly the same goal+Other value: Previously wins.
PRIORITY = ["unlocker_pass1", "unlocker_pass2", "reg_rtd3",
            "nvclean_preset", "alt_unlocker", "zagitta_linux",
            "rebaruefi", "nvstraps_rebar", "vix_loader", "vix_flash"]
# GPU incompatible per family (boot disabled, not loaded).
INCOMPATIBLE_FAMILIES = {
    # rc7-GPUs (16/20/30/40): ReBAR things deactivated, rc7 makes
    # ReBAR itself. 50 natively. Only GTX10 remains ReBarUEFI way.
    "nvstraps_rebar": {"10", "16", "20", "30", "40", "50"},
    "rebaruefi": {"16", "20", "30", "40", "50"},
    # MOD-PRIORITAET 0.63.0: rc7 highest priority, all in it
    # Red deactivated (see incompatible.SUPERSEDED_*).
    "zagitta_linux": {"10", "16", "20", "30", "40", "50"},
    "alt_unlocker": {"16", "20", "30", "40"},  # Without RC7 (10/50) Then, again, it will be a choice
    "early_pcie_reconnect": {"16", "20", "30", "40"},
    "reg_rebar_profile": {"16", "20", "30", "40"},
    "lpp_unlocker_active": {"16", "20", "30", "40"},
    "unlocker_pass1": {"9", "10", "50"},
    "unlocker_pass2": {"9", "10", "50"},
}


def touches(key):
    if key in TOUCHES:
        return list(TOUCHES[key])
    if key.startswith("lpp_"):  # Laptop Performance: Own goals per mod
        return [("registry", f"HKCU/HKLM:LaptopPerformancePlus/{key}", "standard")]
    return [("file", f"Programs:{key}/", "own files")]


def _prio(key):
    return PRIORITY.index(key) if key in PRIORITY else 100


def merge_plan(enabled, gpu_family="40"):
    """Optimally Activate: merging instead of excluding.

    Reversing: active (Running mods), disabled (incompatible, boot
    disabled), targets {target: (mod, value)}, merged (objectives with >1 Mod,
    equal value or disjoint sub-targets), conflicts (Same objective,
    Other value -> Winners + Loser sub-target).
    """
    from incompatible import gpu_family as family_of
    fam = family_of(gpu_family)
    active, disabled = [], []
    # 2026-12-31 Addition: What another (Activated, higher
    # Prioritized) Mod deactivated, is red INCOMPATIBLE, not gray
    # OFF. Without available nv-uefi unlocker (GTX10/RTX50) They are the
    # Other unlockers/ReBAR mods, on the other hand, can be selected again (See also
    # INCOMPATIBLE_FAMILIES: Priority Red only on rc7 rows).
    # Optional green mods remain allowed alongside rc7.
    conflict_loser = {}
    candidates = {k for k in enabled if fam not in INCOMPATIBLE_FAMILIES.get(k, set())}
    for a, b, reason in settings_model.CONFLICTS:
        if a in candidates and b in candidates:
            winner, loser = (a, b) if _prio(a) <= _prio(b) else (b, a)
            conflict_loser[loser] = (
                f"deactivated by {winner}: {reason} "
                "INCOMPATIBLE, boot disabled, not loaded")
    for key in sorted(set(enabled), key=lambda key: (_prio(key), key)):
        if key in conflict_loser and fam not in INCOMPATIBLE_FAMILIES.get(key, set()):
            disabled.append((key, conflict_loser[key]))
        elif fam in INCOMPATIBLE_FAMILIES.get(key, set()):
            from incompatible import superseded_reason
            reason = superseded_reason(key, fam)
            disabled.append((key, reason or
                             f"incompatible with GPU series {fam}, boot disabled, not loaded"))
        else:
            active.append(key)
    targets, merged, conflicts = {}, [], []
    for key in active:
        for kind, target, value in touches(key):
            slot = (kind, target)
            if slot not in targets:
                targets[slot] = (key, value)
            elif targets[slot][1] == value:
                merged.append((target, targets[slot][0], key, "Same value, merged"))
            else:
                winner = targets[slot][0]
                conflicts.append((target, winner, key,
                                  f"{winner} wins this goal, {key} remains active for its other goals"))
    return {"active": active, "disabled": disabled, "targets": targets,
            "merged": merged, "conflicts": conflicts}


def optimal_state(state, gpu_family="40"):
    """State copy, incompatible from, rest merged on leave."""
    enabled = {k for k, v in state["enabled"].items() if v}
    plan = merge_plan(enabled, gpu_family)
    out = {"enabled": dict(state["enabled"]), "config": state["config"]}
    for key, _reason in plan["disabled"]:
        out["enabled"][key] = False
    return out, plan


def render_matrix(plan):
    lines = ["Mod-File-Matrix (which mod changes what, merge instead of exclusion):"]
    by_mod = {}
    for (kind, target), (mod, value) in sorted(plan["targets"].items()):
        by_mod.setdefault(mod, []).append(f"{kind} {target} = {value}")
    for mod in plan["active"]:
        label = settings_model.BY_KEY.get(mod, {}).get("label", mod)
        lines.append(f"  ACTIVE {label}")
        for t in by_mod.get(mod, []):
            lines.append(f"      {t}")
    for target, a, b, note in plan["merged"]:
        lines.append(f"  MERGE {target}: {a} + {b} ({note})")
    for target, winner, loser, note in plan["conflicts"]:
        lines.append(f"  CONFLICT {target}: {note}")
    for key, reason in plan["disabled"]:
        lines.append(f"  INCOMPATIBLE {key}: {reason}")
    if not plan["conflicts"]:
        lines.append("  No target conflicts: All active mods write disjunct targets or the same value.")
    return "\n".join(lines)
