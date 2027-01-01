"""Offline editing guides. Installer actions only deploy the named editor."""

PBE = "https://github.com/IndeedMiners/PolarisBiosEditor"
VIX = "https://github.com/Panchovix/nvidia-vbios-vix-editor"
BASE = "Save the exact card's original and keep a second copy off the target. Check board revision, PCI subsystem, VRAM type and capacity. Work on a copy only. Never replace the original. "
END = " Reopen the output and compare the intended section against the saved original. Stop on unexpected changes. This workflow does not flash the card."
PBE_START = "On Linux, open a graphical session in the installed folder and run mono PolarisBiosEditor.exe. In Polaris BIOS Editor choose OPEN BIOS. Check the ROM and VRAM entries against the physical memory chips. "
PBE_TIMING = (
    PBE_START
    + "Record the timing rows for each memory vendor. Use ONE CLICK TIMING PATCH only on a recognized memory type. Inspect every changed strap. Use SAVE AS to create a separate timing-test.rom. The preset can be unstable. Do not copy straps between cards."
)
VIX_END = " The editor works offline. An edited NVIDIA image is not a signed replacement for the factory VBIOS. Do not write it to the card."
EXTRA = [
    (
        "bios-001",
        "AMD",
        "Polaris timing test",
        "Windows/Linux, RX 470 / 480 / 570 / 580, Polaris",
        PBE,
        "Compare the memory straps before and after a preset.",
        PBE_TIMING,
    ),
    (
        "bios-002",
        "AMD",
        "Polaris fan profile",
        "Windows/Linux, RX 470 / 480 / 570 / 580, Polaris",
        PBE,
        "Prepare a fan-only derivative with stock clocks.",
        PBE_START
        + "Record the FAN table and its units. Select a supported fan entry and change only that entry within the board's documented limits. Keep the thermal limit, power and voltage tables unchanged. Use APPLY CHG, then SAVE AS fan-test.rom.",
    ),
    (
        "bios-003",
        "AMD",
        "Polaris stock memory restoration",
        "Windows/Linux, RX 470 / 480 / 570 / 580, Polaris",
        PBE,
        "Remove an old mining timing change using an exact stock backup.",
        PBE_START
        + "Open the matching original separately. Compare the same vendor, memory index and MHz row. Restore only the altered Timing Strap values from this board's original, using APPLY CHG for each row. Choose SAVE AS restored-timings.rom. If the original is missing, stop.",
    ),
    (
        "bios-004",
        "AMD",
        "Hawaii and Bonaire BIOS Reader",
        "Windows, GCN2 Hawaii / Bonaire, R9 290 / 390",
        "https://github.com/OneB1t/HawaiiBiosReader",
        "Inspect a legacy GCN2 firmware profile.",
        "Open a copy in HawaiiBiosReader. Confirm the chip family. Compare the clock and voltage tables against a known original from this board. Record differences before editing. Save a separate file after changing only the intended table. Reset software overclocking before any separate recovery procedure.",
    ),
    (
        "bios-005",
        "AMD",
        "YAABE AtomBIOS table inspection",
        "Windows/Linux, AMD AtomBIOS",
        "https://github.com/netblock/yaabe",
        "Inspect AtomBIOS structures and PowerPlay table revisions.",
        "Open the copy in YAABE. Expand the AtomBIOS data tables. Compare the PowerPlay table revision and memory layout to the original. Verify any field against the project's matching atom header. Leave unknown revisions untouched.",
    ),
    (
        "bios-006",
        "NVIDIA",
        "Vix editor · fan-only profile",
        "Windows/Linux, Turing / Ampere / Ada / Blackwell",
        VIX,
        "Prepare an offline fan profile while retaining factory power limits.",
        "Open the original copy in the editor. Inspect the fan channels and zero RPM threshold. Edit one supported curve, keeping endpoints and temperature protection intact. Save as fans-test.rom."
        + VIX_END,
    ),
    (
        "bios-007",
        "NVIDIA",
        "Vix editor · memory table report",
        "Windows/Linux, Turing / Ampere / Ada / Blackwell",
        VIX,
        "Compare memory configurations and timing bands.",
        "Open the Memory view for each ROM. Compare memory configurations and clock bands. On Linux the standalone tool can print a report with nvbios memory card.rom. Keep unknown fields unchanged."
        + VIX_END,
    ),
    (
        "bios-008",
        "NVIDIA",
        "Vix editor · selective import",
        "Windows/Linux, Turing / Ampere / Ada / Blackwell",
        VIX,
        "Carry one previously reviewed section into an offline test copy.",
        "Start from this board's own original. Use Import from ROM with a previous copy for the same board and select just the fan section. Review the pending changes, especially zero RPM, before saving a new copy. Leave power, current protection and voltage settings untouched."
        + VIX_END,
    ),
]
GUIDES = {"amd-008": BASE + PBE_TIMING + END, "amd-009": BASE + PBE_TIMING + END}
EXTRA_ROWS = []
for key, vendor, title, scope, url, effect, guide in EXTRA:
    GUIDES[key] = BASE + guide + END
    EXTRA_ROWS.append(
        dict(
            id=key,
            vendor=vendor,
            title=title,
            scope=scope,
            url=url,
            effect=effect,
            kind="Tutorial",
            risk="high",
        )
    )
