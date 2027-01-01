"""Preflight: OS/Mainboard/BIOS/UEFI values before the USB boot + Config comparison.

Sources (2026-12-31 Tested): physicsdolphin/nv-uefi-unlocker
docs/tx-ini.md, docs/faq.en.md, Releases v2.3.0-rc4..rc7 (No RC8,
latest is rc7 from 2026-12-30, ssdiag 0.9.14).
"""
# rc4-Backup-tx.ini (180 Bytes, 2026-12-24): Only these two values are set.
LEGACY_DEFAULTS = {"chain_target": r"\EFI\Microsoft\Boot\bootmgfw.efi",
                "i_know_what_i_am_doing": "0"}
# Everything else was missing = Upstream standard took hold. New standards since rc4:
# rc6: quadro Default ON (Before opt-in), 40er OVR, ACPI guard (L2).
# rc7: Turing GPC+TPC all-off as standard pair, two PCIe FLR.
# Changelog rc4 -> rc7 (docs/tx-ini.md Compared on the tags):
CHANGELOG = [
 ("rc5", "tpc_unlock=all-off (Turing, only [OFF], [DEF] Protected), "
         "gpc_unlock requires explicit GPCx, acpi_patch_method=guard, cmp_gen3"),
 ("rc6", "quadro Default ON (Before opt-in), console=auto new "
         "(no_console is now an alias), GTX16 mainline, Ada payload new "
         "(tx-ada-feat-only.txt retired, old stick NOT to recycle)"),
 ("rc7", "gpc_unlock=All-off new (Only GPCx), Turing-GPC+TPC pair, "
         "two PCIe-FLR, ssdiag 0.9.14"),
 ("all", "output=normal Standard; ultrafast can lose without iGPU GOP "
          "(#425), log_commit=S3 releases topology unlock"),
]
HARDWARE = [
 ("E: RTX 4060 Laptop 28A0 AD107", "Ada profile example. Verify the session separately."),
 ("D: RTX 2080 Max-Q 1E90 TU104", "Turing profile example, no direct proof for the boot operation."),
]
# Judgment for rc4-Config: Values remain valid, but layout new.
VERDICT = ("Fresh rc7 installation required. Keep the configured Windows target and "
           "i_know_what_i_am_doing = 0. Use the verified EFI loader, the matching GPU files "
           "and SSDiag. Do not restore an rc4 loader or overwrite the new profile with an old tx.ini.")
RC7_DEFAULTS = {
    "chain_target": LEGACY_DEFAULTS["chain_target"],
    "i_know_what_i_am_doing": "0 (automatic boot)",
    "quadro": "true (default since rc6)",
    "reconnect": "on (native GOP rebuild)",
    "output": "normal (see upstream issue 425)",
    "console": "auto",
    "console_auto_ms": "100",
    "chain_target_disk": "Optional GPT partition GUID. A blank value enables scanning.",
    "log_commit": "off (see upstream issue 349)",
    "acpi_patch": "off",
    "rebar": "off (check motherboard settings)",
    "gpc_unlock/tpc_unlock": "all-off for the Turing template only",
    "early_pcie_reconnect": "built into the loader",
}

EARLY_PCIE = ("Early PCIe reconnection, input reset and CSM checks run inside the loader. "
              "There is no corresponding tx.ini switch. Look for 'EARLY: reconnect pass done' in loader.log.")

# Key, group, expected state, reason, suggested review.
CHECKS = [
    ("uefi_mode", "UEFI", "UEFI boot and GPT system disk",
     "The loader requires UEFI services", "Check firmware mode before preparing media"),
    ("csm_off", "UEFI", "CSM off", "Legacy mode can change PCI resource mapping",
     "Verify that the installed OS can boot in UEFI mode"),
    ("secure_boot", "UEFI", "Firmware accepts the selected loader",
     "Secure Boot can reject unsigned images", "Use a trusted compatible loader and keep platform protections enabled"),
    ("above4g", "PCIe", "Above 4G Decoding enabled", "Large BARs require address space",
     "Check the motherboard documentation"),
    ("rebar_bios", "PCIe", "Resizable BAR enabled or automatic", "Compare BAR1 with VRAM",
     "Check firmware support before changing any settings"),
    ("fast_boot_off", "UEFI", "USB devices detected at startup",
     "Firmware Fast Boot can skip USB discovery", "Check the one-time boot menu"),
    ("boot_order", "UEFI", "One-time USB boot", "Keep the normal boot order",
     "Confirm that Windows Boot Manager remains available"),
    ("mux_dgpu", "GPU", "Check the graphics mode", "Hybrid graphics may power down the GPU",
     "Review the device power state in Windows"),
    ("iommu_vtd", "PCIe", "DMA protection enabled", "IOMMU errors require investigation",
     "Check platform diagnostics and firmware documentation"),
    ("bitlocker", "OS security", "Recovery key available offline",
     "Boot changes can trigger recovery", "Verify recovery access before making changes"),
    ("rtd3_off", "Windows", "Check runtime power management",
     "A GPU power cycle can reset changes", "Review the RTD3 preset and its effect on battery life"),
    ("fast_startup_off", "Windows", "Check Fast Startup", "A hybrid shutdown can reuse a saved session",
     "Use a full restart for a fresh boot test"),
    ("sleep_s3", "Windows", "Record the last sleep state", "Resume may skip UEFI initialization",
     "Compare a fresh boot with a resumed session"),
    ("hvci_blocklist", "OS security", "Check diagnostic driver compatibility",
     "Windows may block a driver", "Keep protections enabled and use a supported diagnostic tool"),
    ("turing_gsp", "Driver", "Check GSP firmware on Turing", "Driver mode affects the result",
     "Confirm support for the selected GPU"),
    ("driver", "Driver", "Supported NVIDIA driver", "The boot loader runs before the OS driver",
     "Record the installed driver version for comparison"),
    ("ac_power", "Hardware", "Stable power and a charged battery", "Loss of power can interrupt writes",
     "Use the power supply recommended for your device"),
    ("ssdiag_verify", "Verify", "Review the SSDiag verdict in Windows",
     "A successful file check does not confirm the runtime state",
     "Review the boot log and the diagnostic output locally"),
]

def compare_configs():
    """rc4-Backup vs. rc7-Standard: what was different, what becomes standard."""
    rows = []
    for k, v in LEGACY_DEFAULTS.items():
        rows.append((k, v, RC7_DEFAULTS.get(k, "-"),
                     "rc4 value becomes standard for all"))
    for k, v in RC7_DEFAULTS.items():
        if k not in LEGACY_DEFAULTS:
            rows.append((k, "(Missing = Upstream-Standard)", v,
                         "Review the rc7 default"))
    return rows

def render_compare():
    out = ["CONFIGURATION COMPARISON RC4 backup (rc4) vs rc7-Standard "
           "(No RC8 Upstream, Latest RC7 2026-12-30)"]
    for k, alt, new_value, effect in compare_configs():
        out.append(f"- {k}: rc4={alt} | rc7={new_value} | {effect}")
    for v, txt in CHANGELOG: out.append(f"- {v}: {txt}")
    out.append("Recommendation: " + VERDICT)
    for hw, txt in HARDWARE: out.append(f"- {hw}: {txt}")
    out.append(EARLY_PCIE)
    return "\n".join(out) + "\n"

def render_checks(actual=None):
    actual = actual or {}
    out = ["Preflight checks before USB boot"]
    for key, area, expected_value, reason, action in CHECKS:
        actual_value = actual.get(key, "unknown - check manually")
        out.append(f"[{area}] {key}: Expected={expected_value} | Current={actual_value} | {reason} | {action}")
    return "\n".join(out) + "\n"

if __name__ == "__main__":
    print(render_compare()); print(render_checks())
