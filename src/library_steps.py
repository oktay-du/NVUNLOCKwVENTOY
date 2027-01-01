"""Reviewed workflows for the external catalog. Never interpret a reference as code."""

from library_bios import GUIDES

WORK = {}
REFERENCE = {}


def ids(tokens):
    for token in tokens.split():
        yield (
            {"n": "nv", "a": "amd", "i": "intel", "b": "bios"}[token[0]]
            + "-"
            + f"{int(token[1:]):03d}"
        )


def add(tokens, guide="", action="", manual=True, editor=""):
    for key in ids(tokens):
        if key in WORK or key in REFERENCE:
            raise ValueError("Duplicate workflow " + key)
        WORK[key] = dict(
            guide=guide or GUIDES.get(key, ""), action=action, manual=manual, editor=editor
        )


def defer(tokens, reason):
    for key in ids(tokens):
        if key in WORK or key in REFERENCE:
            raise ValueError("Duplicate reference " + key)
        REFERENCE[key] = reason


def run(tokens, action, guide):
    add(tokens, guide, action, False)


# Editor steps are independent of tool installation, even for a shared executable.
add("a8 a9 b1 b2 b3", editor="polaris-editor")
add("b4", editor="hawaii-reader")
add("b5", editor="external")
add("b6 b8", editor="editor")
add("b7", action="memory", manual=False)
add(
    "n13 n14",
    "Open the working copy with the matching generation's editor. Record the original boost table and fan limits. Change only the intended setting within this board's specifications. Use Save As to write a separate candidate and close the editor.",
    editor="external",
)
add(
    "a2 a4",
    "Use the exact Navi board and memory revision. Open the working copy, compare the firmware and memory tables with the unmodified backup and save a separate image. Leave unknown tables untouched. Exit the editor before selecting the output.",
    editor="external",
)
add(
    "a14",
    "Open the working copy. Record the exact memory type and compare the timing rows only with the original for the same card. Save the reviewed changes to a new file. Close the editor before selecting that file.",
    editor="polaris-editor",
)
add(
    "a1 a3 a5",
    "Open MorePowerTool, select this adapter and load the original ROM copy. Compare Feature Control and Power and Voltage with stock. Save a separate MPT profile for review. Do not write an SPPT during this step.",
    editor="mpt",
)
add(
    "a12 a13",
    "Compare the stock image for this exact card with the proposed one. Check subsystem, chip revision, memory vendor and capacity. Reject mismatches. This comparison cannot certify a conversion.",
    "compare",
    False,
)
add(
    "n10 a16 n188",
    "Choose an original and a candidate. Compare the PCI header and byte differences. Keep originals separate. No cross-flash or VM changes.",
    "compare",
    False,
)
run(
    "n8 a15",
    "backup",
    "Save and validate the current VBIOS with the registered vendor tool. Only one unambiguous adapter is supported. No firmware write.",
)
add(
    "n3 n17",
    "Open the Studio boot review for an existing NVUNLOCK medium. Check the Ventoy first menu, P3 loader and Windows handoff in order. Use a virtual copy before changing real media.",
)
add(
    "n11",
    "Check the exact board and monitor with the vendor's DisplayPort support tool. Read its result before deciding whether a separate firmware update is necessary.",
)
add(
    "n12 n20 i5 i6",
    "Record current BIOS settings and the system recovery key location. In the board manual verify UEFI boot, Above 4G Decoding and Resizable BAR support. Check the actual BAR size in the GPU control panel after a separate maintenance boot. Never change CSM on an unverified legacy installation.",
    "bar",
)
add(
    "n24",
    "In NVIDIA Profile Inspector export the current game profile, select the game executable and check the documented per-game BAR and DLSS entries. Apply only supported options. Reopen the profile to verify the saved values.",
)
add(
    "n25 n172",
    "Open the NVIDIA app, check Settings and enable the in-game overlay if supported. Open the overlay and record a short sample. Check the saved recording. Leave automatic overclocking unchanged.",
)
add(
    "n31",
    "Export the display modes first. Select only the intended monitor and a supported scaled resolution. Keep the native mode and verify that the desktop can revert.",
)
add(
    "n33",
    "Open NVIDIA Control Panel, select Set up G-SYNC, then the supported display. Choose the desired fullscreen policy. Check variable refresh with a test application and compare frame pacing.",
)
add(
    "n34",
    "In Change resolution select the target display and the native PC resolution. Select RGB and Full only when the display accepts full range. Apply and inspect black and white clipping.",
)
add(
    "n35",
    "In Manage 3D Settings choose DSR Factors and one supported DL scaling mode. Apply it, select the new resolution in the game and compare frame times against native.",
)
add(
    "n36",
    "Open Adjust video image settings and select RTX video enhancement on a supported GPU. Play a low resolution clip in a supported browser and check the active indicator.",
)
add(
    "n37",
    "Choose the actual microphone in Broadcast. Enable one audio effect. Select the Broadcast microphone in the calling app and record a short local test.",
)
add(
    "n48 n87 n88 a21",
    "Save the stock profile and record idle and load temperatures. Use the tool's monitoring view and inspect the frequency curve. Test a single reviewed setting and return to stock if artifacts or errors appear.",
)
add(
    "n50",
    "Launch the game in windowed mode. Choose its window in Lossless Scaling, set scaling and compare the result against the native picture.",
)
add(
    "n169",
    "Enable supported HDR for the selected display. In the NVIDIA app open the game profile, select RTX HDR or Dynamic Vibrance and compare the same scene with the setting off.",
)
add(
    "n170",
    "In a supported game select the Reflex setting, enable it and compare the latency indicator with the baseline. Leave boost disabled for the first test.",
)
add(
    "n171",
    "Open the NVIDIA overlay in a supported game. Select a filter slot, add one filter and save a comparison screenshot.",
)
add(
    "n179",
    "Record the current display order. Select the monitor group in the NVIDIA display panel. Check common refresh rates and test the layout before keeping it.",
)
add(
    "n180",
    "In Configure Surround and PhysX record the current selection. Choose the intended PhysX processor for a supported program, apply and check the diagram.",
)
add(
    "n81 a65 i48 n176",
    "In Steam open the game's Properties and Compatibility. Choose an installed Proton version. Run the game once and verify that the correct prefix and GPU are used. The generated launch-options.txt can be pasted into the game’s launch options. Keep a copy of previous options.",
    "steam",
)
add(
    "n161 a96 i53 n163 n164 a97 a107 a108 a109",
    "Check the supported game build, API and offline mod policy. Back up the game's current configuration. Use the project's matching game-specific installer. Start the game offline, check the upscaling menu and keep a rollback copy.",
)
add(
    "n119 n122",
    "Duplicate an encoding preset. Select the hardware encoder and a short sample. Compare the resulting stream information with the requested codec and retain the previous preset.",
)
add(
    "n120 n121 a118 i77",
    "Open the media server dashboard. Select the supported hardware acceleration backend for this device. Transcode a short sample and confirm the active hardware encoder in the playback details. Studio first tests the encoder using eight generated frames.",
    "media-test",
)
add(
    "n117 a113",
    "Duplicate the current OBS profile. In Settings and Output select the supported hardware encoder. Record a short sample and inspect the encoder and skipped frames in the log. Studio first tests the encoder using eight generated frames.",
    "media-test",
)
add(
    "n118 a114 i80",
    "Choose a short source in HandBrake, then a supported hardware encoder in the Video tab. Encode a preview and check the activity log for the chosen encoder.",
)
run(
    "n115 a115 a116 i78 i79",
    "encode",
    "Encode eight synthetic test frames with the requested hardware backend and verify that a nonempty output was written.",
)
run(
    "n123",
    "frigate",
    "Write a Frigate NVDEC configuration fragment in the job folder. Merge it into the intended camera configuration and validate before restarting Frigate.",
)
run(
    "n129",
    "codecs",
    "List encoders and decoders compiled into FFmpeg. Hardware support requires a successful encode test.",
)
run(
    "n52",
    "offload",
    "Test the NVIDIA PRIME variables in an isolated glxinfo process and verify the renderer.",
)
run(
    "a197",
    "offload",
    "Test DRI_PRIME in an isolated glxinfo process and record the actual renderer.",
)
run("n131", "cuda", "Verify the CUDA compiler and query the driver after toolkit installation.")
run(
    "n132 n136",
    "smi",
    "Read GPU identity, driver version and memory through nvidia-smi. Check CUDA support in the relevant OS, including inside WSL when applicable.",
)
run(
    "n133",
    "cuda-env",
    "Choose a GPU by UUID and create a CUDA_VISIBLE_DEVICES environment file scoped to this job.",
)
run(
    "n135",
    "docker",
    "Choose a GPU by UUID and generate a Docker Compose GPU reservation. No containers are launched.",
)
run(
    "n108 n196 n197",
    "health",
    "Record clocks, power, ECC and retirement information for review. No reset or limit changes.",
)
run(
    "n109",
    "persistence",
    "Check the persistence service status without changing the system service policy.",
)
run("n138", "mig", "Report the currently exposed MIG devices without repartitioning GPU memory.")
run("n144", "xid", "Collect NVIDIA Xid kernel messages for this boot for local diagnosis.")
run(
    "n199",
    "nvml",
    "Run the installed NVML bindings in the isolated environment and record the detected device count.",
)
run("n193", "device-query", "Run a locally available CUDA deviceQuery and check its result.")
run(
    "n155 i70",
    "tensor",
    "Create a small tensor on the requested accelerator and check its result. CPU fallback is rejected.",
)
run(
    "a140",
    "hip-tensor",
    "Use the active target Python environment to verify a ROCm build and run a small tensor calculation on the GPU.",
)
run(
    "a184 i99",
    "blender",
    "Use a factory scene to perform a small Cycles render with HIP or oneAPI in a separate Blender process.",
)
run("i21", "intel-top", "List Intel GPU monitoring devices and save a device report.")
run(
    "i63 a135 n147",
    "llama",
    "Ask the installed llama.cpp CLI for its actual devices. No models are downloaded.",
)
run("i69", "sycl", "Run the installed SYCL device discovery sample and save its device list.")
run("i96 a187", "vaapi", "Probe video acceleration profiles and save supported entry points.")
run(
    "a188 a59 a60",
    "vulkan",
    "Enumerate Vulkan devices and driver names with vulkaninfo. Check the reported driver before switching ICDs.",
)
run("a189", "opencl", "List the available OpenCL platforms and devices using clinfo.")
run(
    "a120 a121 a52 a199",
    "rocm",
    "Query ROCm agents and verify that a GPU agent is present. No unsupported architecture override is used.",
)
run("a198", "amd-smi", "Save management output for the installed ROCm SMI implementation.")
run(
    "a159",
    "monitors",
    "Read connected outputs and the current monitor layout with xrandr. No display mode is changed.",
)
add(
    "a160",
    "Check connected outputs, native resolution and refresh rates. Select only a supported mode in display settings and confirm it on the monitor before saving.",
    "monitors",
)
add(
    "a34",
    "Create a CoreCtrl application profile for the selected program. Leave all hardware settings at defaults first. Check the driver and power state in the report and save one reviewed change.",
    "amd-state",
)
run(
    "a10 a11 a37 a38 a39 a152",
    "amd-state",
    "Read the current AMD driver, memory and core states, temperatures, fan and power sensors. No memory timings or clocks are written.",
)
add(
    "a178",
    "Use the same scene and resolution for both benchmark runs. Record GPU load, frame time and memory use. Change one rendering option and compare the report.",
    "adapter",
)
run(
    "n51 a46 a47 a50 a51 a53 a54 i30 i32 i33 i97",
    "driver",
    "Read the loaded PCI graphics driver, DRM device nodes and driver version. Compare with the expected driver for the selected adapter.",
)
run(
    "n66 n67 n68 n69 n75",
    "nvidia-kms",
    "Record NVIDIA DRM modeset, framebuffer and memory-preservation settings with the loaded driver.",
)
run(
    "n73 n74",
    "wayland",
    "Check Wayland session availability, NVIDIA DRM settings and compositor environment. SSH sessions may not see the graphical session.",
)
run(
    "n159 n160",
    "jetson",
    "Read the L4T release and installed JetPack packages. Keep board flashing separate.",
)
run(
    "n177 n178",
    "egpu",
    "Inspect external graphics and PCIe driver bindings. Confirm the recognized GPU before configuring displays.",
)
run(
    "n181 n182 a49 a73 a76 a77 a200 i31 i36 i37",
    "iommu",
    "List display devices, their IOMMU group membership and bound drivers. Never detach a live display adapter.",
)
run(
    "i2 i3",
    "intel-state",
    "Read available Intel GPU frequency and sensor attributes without changing clock or cooling limits.",
)
run(
    "i40",
    "render",
    "Map DRM render devices to PCI adapters. Report the actual node rather than assuming renderD128.",
)
run("i76", "fwupd", "List firmware devices detected by fwupd. No update is installed.")
run(
    "n46 n198 i41 i42 i43 a6 a7",
    "adapter",
    "Capture installed driver identity, PCI device and subsystem for comparison. No modified drivers are loaded.",
)
run(
    "n54 n55 n56 n58 n59",
    "hybrid",
    "Check the active GPU switching service and attached display adapters before selecting a laptop graphics mode.",
)
run(
    "a133",
    "operator",
    "Read the installed AMD GPU Operator resources in the currently selected Kubernetes context. No cluster resources are changed.",
)
add(
    "a19",
    "Save the current AMD driver version. Download the cleanup utility from AMD, review its warnings, and schedule a local maintenance window. Do not remove the active remote display driver.",
    "adapter",
)
add(
    "a35 n62 a36",
    "Read current driver and cooling information. Open the tuning application, select this GPU and save an unchanged baseline. Apply one reviewed per-device profile and verify stability.",
    "driver",
)
add(
    "a81",
    "Export the current APU settings, select the recognized processor and compare its default power limits before choosing a supported profile.",
)
add(
    "a83 a84 a85 a86 a87",
    "Open the supported handheld interface. Save the factory performance profile and change only the intended game's profile. Compare frame pacing and temperature before saving.",
)
add(
    "a156",
    "In SteamTinkerLaunch select the game and open Game Menu. Save the existing launch options, choose one compatibility tool and run the game to confirm the profile.",
)
add(
    "a158",
    "Create a separate Wine prefix for the application. Select a supported staging build in the launcher and test it without changing the system Wine installation.",
)
add(
    "n103 n104 n105 n106",
    "Duplicate the miner profile without credentials. Select the card by its local identifier, leave clocks at stock and verify temperature and rejected shares before applying a per-device setting.",
)
add(
    "n110 n142 n143 n192 n194 n195",
    "Verify deployment requirements against the installed NVIDIA driver and device names. Use the provider's matching package and check the service or benchmark output on this host.",
    "smi",
)
add(
    "n148 n149 n152 n153 a137 a139 a141 a142 a169 a170 a171 a173 i61 i62 i73",
    "Use an isolated runtime for this backend. Check the supported accelerator and driver matrix, start a small example with an existing local model and confirm device placement. Keep the previous environment until validation succeeds.",
    "adapter",
)
add(
    "a123 a124 a129 a161 a163 a168",
    "Verify the matching ROCm release and GPU agent. Use the component for that exact ROCm release and run its smallest documented validation case.",
    "rocm",
)
add(
    "n7 n130 n165 n166 n167 n168 a61 a99 a100 a104 a106 a144 a145 a146 a148 a174 a176 a177 a182 a183 i18 i55 i65 i67",
    "Use a clean project branch. Select the SDK or plugin for the project's architecture and engine version. Build the supplied example first. Integrate only the required component and verify the resulting frame or build log.",
)
add(
    "n137 a130 a131 a132 i75",
    "Check the intended cluster context and node labels. Review the provider manifest for this cluster version. Verify resource requests in a separate test namespace. No cluster deployment is automatic.",
)
add(
    "n157 n158",
    "Check the board and installed L4T version. Choose the matching Jetson package or container tag, then check its device list.",
    "jetson",
)
add(
    "n145 n146",
    "Compare the driver and toolkit report with the TensorRT support matrix. Use a separate environment for the matching runtime. Verify one small inference engine.",
    "smi",
)
add(
    "n139 n140 a134",
    "Review the GPU model and supported virtualization mode. Confirm the host, guest and licensing requirements before scheduling changes during downtime.",
    "adapter",
)
add(
    "i74",
    "Use the installed XPU management tool to identify the selected adapter and check its device health report.",
    "driver",
)

defer(
    "n1 n2 n4 n5 n16 n18 n19 n200 a150 i94",
    "Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue.",
)
defer(
    "n29 n32 n47 n102 n111 n112 n113 n114 n141 n185 n186 n187 n189 a23 a71 a74 a75 i7 i35 i38",
    "Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow.",
)
defer(
    "n63 n76 n107 a62 a78 a143 i34 i83 i84",
    "Direct hardware or platform-specific driver changes need separate board validation.",
)
defer(
    "a55 a88 a89 a90 a91 a92 a93 a94 a95 i29 i39 i91 i92 i93 i95",
    "Separate OS image, unsupported platform or archived driver stack.",
)

run(
    "n93",
    "smi",
    "Collect GPU utilization, memory use and temperature with the installed NVIDIA driver utilities.",
)
add(
    "n116",
    "Use the listed hardware encoding support to choose a codec in NVEncC. Test a short local sample and inspect the resulting video stream.",
    "codecs",
)
add(
    "a67",
    "In the portable launcher directory, use a new Wine prefix and select an existing local game executable. Verify the launcher log and keep your previous prefix until the game works.",
)
run(
    "a162",
    "device-libs",
    "Verify that the installed ROCm device library package contains GPU bitcode files.",
)
run(
    "a172",
    "quark",
    "Check the installed AMD Quark distribution in its isolated Python environment.",
)
add(
    "i4",
    "Record the reported Xe frequency range, then use the matching ArcTune release for the supported board. Keep stock limits until device support is confirmed.",
    "intel-state",
)
add(
    "i44",
    "Use a separate test directory. Check the matching Mesa architecture and application API. Test with the target application before changing any global loader.",
)
add(
    "i46",
    "Use the game's own configuration folder. Back up dxvk.conf and check the vendor-specific compatibility notes for the exact game build. Keep the change local to the game.",
)


# For these tutorials a device report is only the first checkpoint.
def followup(tokens, instruction):
    for key in ids(tokens):
        WORK[key]["manual"] = True
        WORK[key]["guide"] += "\n\n" + instruction


followup(
    "n51 a46 a47 a50 a51 a53 a54 i30 i97",
    "Match the listed PCI address to the display card. Check the active module against the distribution guide. In the desktop session open the system graphics information and compare the renderer. If it shows software rendering, save the driver and kernel versions before reviewing the matching distribution package.",
)
followup(
    "n73",
    "In the Hyprland session open the compositor log and check the detected DRM device. Back up the user session configuration before editing it. Test a single monitor and a windowed application before keeping any changes.",
)
followup(
    "n74",
    "Open System Settings, then Display & Monitor. Record the current refresh rate, check one display at a time and use the timed revert if output fails. Compare the session and graphics platform in Info Center.",
)
followup(
    "n159",
    "Open the installed jetson-inference samples for this L4T version. Run the image classification sample on a local sample image and check the reported backend, label and latency.",
)
followup(
    "n160",
    "In SDK Manager select the detected board and its current JetPack branch. Choose the target software components only. Review free storage and verify the installed package versions after installation. Skip OS flashing.",
)
followup(
    "n198",
    "Use the PCI ID and OS build to find the supported workstation driver branch. Compare its supported-products list with every installed display adapter and save the previous driver package for rollback.",
)
followup(
    "n181 n182 a49 a73 a76 a77 a200 i31 i36 i37",
    "Compare every listed group member with the devices the host needs. Stop if a storage controller or the only active display shares the group. With the VM powered off, inspect its PCI device list and firmware mode. Record the host address and guest assignment before scheduling any device handoff separately.",
)
followup(
    "a52",
    "Compare the GPU agent name with the supported ROCm targets. In the distribution package configuration review the selected AMD GPU targets and the proposed dependency changes. Recheck the GPU agent after any separately approved installation.",
)
followup(
    "i3",
    "Open the supported Xe monitoring utility. Compare its idle frequency with the report and check the active frequency during a small render. Save this baseline before adjusting any individual performance setting.",
)


def systems(row):
    key = row["id"]
    scope = row["scope"].split(",")[0]
    if key in ("nv-010", "nv-020", "nv-129", "amd-016"):
        return ["Windows", "Linux"]
    if key in ("nv-003", "nv-017"):
        return ["Windows"]
    if key == "amd-076" or scope.startswith(("Proxmox", "Jetson", "SteamOS")):
        return ["Linux"]
    return [s for s in ("Windows", "Linux") if s in scope]


def describe(row):
    key = row["id"]
    if key in REFERENCE:
        return {"type": "reference", "reason": REFERENCE[key]}
    if key not in WORK:
        return {"type": "component"}
    work = WORK[key]
    kind = "guided" if work["manual"] else "action"
    return {**work, "type": kind, "systems": systems(row)}
