"""Define Studio options, defaults, validation and boot file previews.

Mutually exclusive mods are checked within overlapping operating systems.
Changes to recommended or risky options require two confirmations. This
module does not write to drives or the registry.
"""
import copy

STANDARD = "standard"    # Proper setting, pre-selected ON
OPTIONAL = "optional"    # Useful/Optional, enabled by default
RISKY = "risky"          # does not work / Risky, OFF, ON only double confirmed

DISABLE_WARNING = ("This option is part of the recommended settings. "
                   "Leave this option enabled unless you have a specific reason to change it. Disable it?")
DISABLE_CONFIRMATION = ("Disabling this option can prevent other mods from working. "
                        "Confirm that you want to disable it.")
ENABLE_CONFIRMATION = ("This option may be unsafe or incompatible with your hardware or operating system. "
                       "Confirm that you want to enable it.")


UNIVERSAL = "universal"
WINDOWS = "windows"
LINUX = "linux"
OS_LABELS = {UNIVERSAL: "Universal", WINDOWS: "Windows", LINUX: "Linux",
             "windows+linux": "Windows + Linux"}


def _opt(key, label, category, description, enable_warning="", config=None,
         os_scope=UNIVERSAL, default_on=None):
    return dict(key=key, label=label, category=category,
                default_on=(category in (STANDARD, OPTIONAL)
                            if default_on is None else default_on),
                description=description, enable_warning=enable_warning,
                config=config or {}, os_scope=os_scope)


# config: Feldname -> (Type, standard, explanation)
# Types: bool, int:min:max, text, command (Complete start command, changeable)
OPTIONS = [
    _opt("unlocker_pass1", "nv-uefi-unlocker rc7 · GPU settings", STANDARD,
         'Ventoy starts rc7 once before Windows. Direct Windows and ISO entries skip it.',
         config={
             "countdown_seconds": ("int:0:30", 0,
                 'Delay in seconds before the loader continues. Set zero to boot immediately.'),
             "wait_for_enter": ("bool", False,
                 'Pause until Enter is pressed.'),
             "chain_target": ("text", r"\EFI\BOOT\grubx64.efi",
                 'Preview the EFI loader path. The installer checks the destination when writing.'),
             "gpc_unlock": ("text", "all-off",
                 'Use off to omit this setting. Studio omits it on unsupported GPUs.'),
             "tpc_unlock": ("text", "all-off",
                 'Use off to omit this setting. Studio omits it on unsupported GPUs.'),
             "quadro": ("bool", True,
                 'Request the Quadro override on supported devices.'),
             "reconnect": ("bool", True,
                 "Reconnect the native GOP after TX. Enabled by default. "
                 "Disabling this may leave the display blank."),
             "output": ("text", "normal", 'Choose normal, quiet or ultrafast output.'),
             "console": ("text", "auto", 'Console mode. Choose auto, on or off.'),
             "console_auto_ms": ("int:20:5000", 100,
                 'Time threshold in milliseconds per row for automatic console mode.'),
             "chain_target_disk": ("text", "", 'Target EFI partition GUID. Leave blank to scan.'),
             "log_commit": ("text", "off", "Log mode. Choose off, lines or full."),
             "preserve_log": ("bool", True, "Retain the previous loader log."),
             "acpi_patch_method": ("text", "guard", "ACPI method. Used only when an ACPI mode is enabled."),
             "acpi_patch": ("text", "off", "ACPI mode. The default is off."),
             "rebar_arm": ("text", "auto", "ReBAR mode for supported Turing devices. Studio omits this entry for Ada."),
             "start_command": ("command",
                 r"EFI\BOOT\BOOTX64.EFI  (tx.ini, i_know_what_i_am_doing = 0)",
                 'Review the command or manual action for this selection. Reset restores the default.'),
         }),
    _opt("unlocker_pass2", "NVUNLOCK · Windows boot target", STANDARD,
         'Select the Windows Boot Manager that rc7 should start in the same boot session. This is the handoff target, not a second unlock attempt.',
         config={
             "countdown_seconds": ("int:0:30", 0,
                 'Delay in seconds before the loader continues. Set zero to boot immediately.'),
             "wait_for_enter": ("bool", False,
                 'Pause until Enter is pressed.'),
             "chain_target": ("text", r"\EFI\Microsoft\Boot\bootmgfw.efi",
                 'Preview the EFI loader path. The installer checks the destination when writing.'),
             "chain_target_disk": ("text", "",
                 'Target EFI partition GUID. Leave blank to scan.'),
             "start_command": ("command",
                 r"EFI\NVUNLOCK\BOOTX64.EFI  (tx.ini)",
                 'Review the command or manual action for this selection. Reset restores the default.'),
         }),
    _opt("preflight_bios", "Check BIOS and UEFI settings before booting from USB", STANDARD,
         'Review the firmware boot mode, GPU address space and recovery options before trying a new boot path.',
         config={
             "csm_off": ("bool", True, 'Check that the firmware uses native UEFI mode.'),
             "secure_boot_off_or_signed": ("bool", True,
                 'Check whether the firmware trusts the selected EFI files.'),
             "above4g_on": ("bool", True, 'Review Above 4G Decoding in the firmware settings.'),
             "rebar_bios_on": ("bool", True, 'Check firmware support for Resizable BAR.'),
             "fast_boot_off": ("bool", True, 'Review firmware fast boot if external drives are missing.'),
             "start_command": ("command",
                 r"pwsh -NoProfile -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Fix-Check.ps1",
                 'Review the command or manual action for this selection. Reset restores the default.'),
         }),
    _opt("preflight_os", "Check the operating system and hardware before USB boot", STANDARD,
         'Check Windows power settings and recovery access. Keep your BitLocker recovery key offline and private.',
         config={
             "fast_startup_off": ("bool", True, 'Check whether Windows Fast Startup affects shutdown tests.'),
             "bitlocker_key_saved": ("bool", True,
                 'Confirm that you have access to the recovery key.'),
             "ac_power": ("bool", True, 'Connect the laptop to AC power.'),
             "start_command": ("command", "ssdiag.exe --inventory",
                 'Review the command or manual action for this selection. Reset restores the default.'),
         }),
    _opt("early_pcie_reconnect", "PCIe-EARLY-Reconnect (Installed, rc4)", STANDARD,
         'Early PCIe reconnection is part of the upstream loader. This entry does not install a separate driver.',
         config={"start_command": ("command",
                 "loader.log: EARLY: reconnect pass done",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("ssdiag_verify", "Run SSDiag after startup", STANDARD,
         'Compare the observed GPU state after a confirmed boot with the profile you selected. A saved profile alone does not prove that it ran.',
         config={"start_command": ("command", "ssdiag.exe",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("green_curve", "Green Curve (Windows/Linux, after OS launch)", OPTIONAL,
         'Use Green Curve after the operating system starts. Review the GPU and its supported controls before changing a curve.',
         config={"start_command": ("command", "GreenCurve.exe",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("profile_inspector", "NVIDIA Profile Inspector (Windows)", OPTIONAL,
         'Review NVIDIA application profiles in Windows. Export your existing profile before changing it.',
         config={"start_command": ("command", "nvidiaProfileInspector.exe",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("fan_control", "Fan Control (Windows)", OPTIONAL,
         'Inspect supported temperature sensors and fan controllers in Windows.',
         config={"start_command": ("command", "FanControl.exe",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lact", "LACT (Linux)", OPTIONAL,
         'Use LACT to inspect and manage supported GPUs on Linux.',
         config={"start_command": ("command", "lact gui",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("mangohud_vkbasalt", "MangoHud / vkBasalt (Linux, Vulkan)", OPTIONAL,
         'Review the Vulkan overlay and post-processing settings on Linux.',
         config={"start_command": ("command", "mangohud %command%",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("diagnostics", "Boot diagnostics lspci / videoinfo", OPTIONAL,
         'Add PCI and display diagnostics to the boot menu.',
         config={
             "show_pci": ("bool", True, 'Include the PCI device list.'),
             "show_display": ("bool", True, 'Include the display information page.'),
             "start_command": ("command", "lspci; videoinfo; sleep 4",
                 'Review the command or manual action for this selection. Reset restores the default.'),
         }),
    _opt("nvclean_preset", "NVCleanstall-Preset Online-Gaming", OPTIONAL,
         'Prepare a Windows driver installation preset. Review the selected components before installing.',
         config={
             "telemetry_off": ("bool", True, 'Exclude optional telemetry components.'),
             "keep_nvidia_container": ("bool", True,
                 'Keep the NVIDIA container services.'),
             "msi_interrupts": ("bool", True,
                 'Review message-signaled interrupt support.'),
             "audio_keepalive": ("bool", True,
                 'Review the audio keep-alive option.'),
             "start_command": ("command", "NVCleanstall.exe",
                 'Review the command or manual action for this selection. Reset restores the default.'),
         }),

    _opt("bios_library_copy", "Copy BIOS library to every USB stick", STANDARD,
         'Copy registered firmware backups and their manifest to the drive. This does not flash a GPU.',
         config={"start_command": ("command", "BIOS Mod (Main menu)",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("driver_generation_copy", "Copy NVIDIA driver build files to USB", OPTIONAL,
         'Stage the generated NVIDIA driver package for use on the target PC.',
         config={"start_command": ("command", "Driver Mod (Main menu)",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("reg_rtd3", "Registry: Disable RTD3 (EnableRuntimePowerManagement=0)", STANDARD,
         'Set EnableRuntimePowerManagement to 0 for the applicable NVIDIA adapter. The loader profile requires this setting to avoid a runtime power transition.',
         config={
             "only_nvidia_adapters": ("bool", True,
                 'Limit changes to NVIDIA display adapter registry keys.'),
             "start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only Rtd3",
                 'Review the command or manual action for this selection. Reset restores the default.'),
         }),
    _opt("reg_game_mode", "Registry: Enable Windows Game Mode", STANDARD,
         'Enable Game Mode for the current Windows user. An administrator policy can override the user setting.',
         config={"start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only GameMode",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("reg_hags", "Registry: Enable hardware-accelerated GPU scheduling (HAGS)", STANDARD,
         'Request hardware-accelerated GPU scheduling. Availability depends on the GPU, Windows build and driver.',
         config={"start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only Hags",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("reg_mmcss_cpu_affinity", "Registry: MMCSS Games + CPU-Affinity", STANDARD,
         'Configure the Games multimedia scheduling profile and CPU affinity. A zero affinity mask leaves all cores available.',
         config={
             "system_responsiveness": ("int:10:100", 10,
                 'Windows multimedia scheduling preference.'),
             "affinity_mask": ("int:0:4294967295", 0,
                 'CPU affinity mask. Zero leaves all cores available.'),
             "start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only Mmcss",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("reg_cpu_priority", "Registry: CPU foreground priority (Programs)", STANDARD,
         'Adjust Windows foreground scheduling for interactive applications.',
         config={"start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only CpuPriority",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("reg_rebar_profile", "ReBAR Windows page: Checking profile flags", STANDARD,
         'Review ReBAR support and profile flags. Registry settings alone cannot enable firmware support.',
         config={"start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only RebarCheck",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("reg_power_throttling_off", "Registry: Disable power throttling", OPTIONAL,
         'Disable Windows power throttling. This can increase power consumption on a laptop.',
         config={"start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only PowerThrottling",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("reg_nvidia_sharpen_legacy", "Registry: NVIDIA Legacy-Sharpen (EnableGR535=0)", OPTIONAL,
         'Request legacy NVIDIA image sharpening. Driver versions differ in how they handle this setting.',
         config={"start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only Sharpen",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("reg_cache_large_system", "Registry: LargeSystemCache / Paging-Executive", RISKY,
         'Change Windows system cache and paging preferences. This can reduce memory available to applications.',
         enable_warning='Change Windows system cache and paging preferences. This can reduce memory available to applications. Continue only if you have verified a recovery path.',
         config={"start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only CacheRisky",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("reg_tdr_delay", "Registry: Increased TDR delay", RISKY,
         'Increase the time Windows allows a GPU operation to finish before attempting driver recovery.',
         enable_warning='Increase the time Windows allows a GPU operation to finish before attempting driver recovery. Continue only if you have verified a recovery path.',
         config={"start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only Tdr",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("reg_mpo_off", "Registry: Disable MPO (OverlayTestMode=5)", RISKY,
         'Disable multiplane overlays to investigate display issues. Test with the default setting first.',
         enable_warning='Disable multiplane overlays to investigate display issues. Test with the default setting first. Continue only if you have verified a recovery path.',
         config={"start_command": ("command",
                 r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1 -Only Mpo",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_windowed_games", "Laptop Performance: Optimize windowed games", STANDARD,
         'Change the Windows optimization preference for compatible windowed games.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_cuda_jit_cache", "Laptop Performance: CUDA-JIT-Cache", STANDARD,
         'Review the CUDA compiler cache location and size.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_unlocker_active", "Laptop Performance: Unlocker already active (Indication)", STANDARD,
         'Record whether the loader is already active for the selected profile.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_profile_gaming", "Profile: Gaming", STANDARD,
         'Apply the gaming process preset on the target PC.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_profile_background", "Profile: Background applications", STANDARD,
         'Apply the background process preset on the target PC.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_profile_mining", "Profile: Mining", STANDARD,
         'Select the process settings for a mining workload.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_profile_ai", "Profile: AI process", STANDARD,
         'Select the process settings for a local AI workload.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_profile_ai_console", "Profile: AI console", STANDARD,
         'Open a console with the AI workload settings.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_nekodrop", "NekoDrop Bluetooth beacon", STANDARD,
         'Review Bluetooth beacon support for NekoDrop.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_intel_telemetry_off", "Disable Intel telemetry services", STANDARD,
         'Review which Intel telemetry services the selected preset changes.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_nvidia_ssd_write_fix", "Reduce NVIDIA log writes to SSD", STANDARD,
         'Review the proposed changes to NVIDIA logging and check disk writes afterward.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_build_profile", "Development/Compile Profile", STANDARD,
         'Select the development and compilation process preset.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_build_fast_ac", "Fast builds on AC power", STANDARD,
         'Use the build preset intended for a laptop connected to AC power.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_tools_check", "Check build tools CMake/Ninja/Cargo", STANDARD,
         'Check whether CMake, Ninja and Cargo are available.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_mining_console", "Mining console", STANDARD,
         'Open a console with the mining workload settings.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_ai_work_llama", "AI console and llama.cpp", STANDARD,
         'Prepare the AI workspace and check the local llama.cpp tools.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_long_paths", "Long Windows file paths + Git Long Paths", STANDARD,
         'Enable long paths for compatible Windows applications and Git.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_file_extensions", "Show file extensions", STANDARD,
         'Show known file extensions in File Explorer.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_hidden_files", "Show hidden files", STANDARD,
         'Show hidden items in File Explorer.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_explorer_thispc", "Open File Explorer at This PC", STANDARD,
         'Open File Explorer at This PC.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_shake_off", "Disable title bar shake", STANDARD,
         'Disable the gesture that minimizes other windows when you shake a title bar.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_transparency_off", "Deactivating transparency effects", STANDARD,
         'Turn off Windows transparency effects.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_menu_delay", "Reduce menu delays", STANDARD,
         'Adjust the delay before a submenu appears.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_mouse_accel_off", "Deactivating mouse acceleration", STANDARD,
         'Disable enhanced pointer precision.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_preview_handlers", "Enable File Explorer preview handlers", STANDARD,
         'Allow supported preview handlers in File Explorer.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_explorer_tips_off", "Turn off File Explorer suggestions", STANDARD,
         'Hide sync provider notifications in File Explorer.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_advertising_id_off", "Deactivate Windows Advertising ID", STANDARD,
         'Turn off use of the Windows advertising ID for this user.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_no_recent", "Hide recent files", STANDARD,
         'Hide recent files in File Explorer.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_no_frequent", "Hide frequently used folders", STANDARD,
         'Hide frequently used folders in File Explorer.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_explorer_separate", "Run folder windows in a separate process", STANDARD,
         'Run folder windows in a separate Explorer process.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_storage_check", "SSD state/Wear/TRIM/NTFS test", STANDARD,
         'Review storage health, wear information and TRIM availability.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_retrim", "One-time ReTrim", STANDARD,
         'Request a one-time ReTrim for the selected supported volume.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_nahimic_preview", "Nahimic Preview (Show only)", STANDARD,
         'List matching Nahimic components without removing them.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_nahimic_restore", "Nahimic driver recovery", STANDARD,
         'Restore backed-up Nahimic drivers from the local backup.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Performance.ps1", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_nahimic_blocklist", "Nahimic blocked list (Hardware-ID)", STANDARD,
         'Review the hardware IDs blocked from automatic driver installation.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Nahimic.ps1 -Preview", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_nahimic_remove_driver", "Remove Nahimic drivers", STANDARD,
         'Remove selected Nahimic driver packages after verifying the backup.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Nahimic.ps1 -Preview", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("lpp_nahimic_full_cleanup", "Complete Nahimic clean-up", STANDARD,
         'Review Nahimic cleanup and recovery options before removing components.',
         config={"start_command": ("command", r"pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\LaptopPerformancePlus\Nahimic.ps1 -Preview", 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("vix_loader", "Vix Windows Loader (TGP-Override)", RISKY,
         'Review the Vix driver override. Its effect depends on the installed driver.',
         enable_warning='Review the Vix driver override. Its effect depends on the installed driver. Continue only if you have verified a recovery path.',
         config={"start_command": ("command",
                 "Vix-Loader-Registry-Override (No boot command)",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("nvidia_patch", "keylase nvidia-patch (NVENC, Linux)", RISKY,
         'Review the optional NVIDIA driver modification for Linux. It changes installed driver files.',
         enable_warning='Review the optional NVIDIA driver modification for Linux. It changes installed driver files. Continue only if you have verified a recovery path.',
         config={"start_command": ("command", "bash patch.sh",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("zagitta_linux", "Zagitta gpu-unlock (Linux kernel module)", RISKY,
         'Review the Linux GPU module separately from the Windows boot profile.',
         enable_warning='Review the Linux GPU module separately from the Windows boot profile. Continue only if you have verified a recovery path.',
         config={"start_command": ("command",
                 "modprobe gpu_unlock  (Linux, autoload on boot)",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("alt_unlocker", "Alternative Unlocker instead of RC7 (A/B-Test)", RISKY,
         'Select a different loader for a controlled comparison. Only one loader may own a boot path.',
         enable_warning='Select a different loader for a controlled comparison. Only one loader may own a boot path. Continue only if you have verified a recovery path.',
         config={"start_command": ("command", "(Alternative choice)",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("nvstraps_rebar", "NvStrapsReBar (Mainboard-Firmware)", RISKY,
         'Review the motherboard firmware option separately. It is not a Windows registry preset.',
         enable_warning='Review the motherboard firmware option separately. It is not a Windows registry preset. Continue only if you have verified a recovery path.',
         config={"start_command": ("command", "(Firmware flash, no command)",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("rebaruefi", "ReBarUEFI (Mainboard-Firmware)", RISKY,
         'Review firmware support for ReBAR before considering a motherboard modification.',
         enable_warning='Review firmware support for ReBAR before considering a motherboard modification. Continue only if you have verified a recovery path.',
         config={"start_command": ("command", "(Firmware flash, no command)",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
    _opt("vix_flash", "Vix editor VBIOS flash", RISKY,
         'Review the original firmware backup, board identity and flash utility before starting.',
         enable_warning='Review the original firmware backup, board identity and flash utility before starting. Continue only if you have verified a recovery path.',
         config={"start_command": ("command", "(No flash command)",
                 'Review the command or manual action for this selection. Reset restores the default.')}),
]
# OS specification per mod (Only mention in the installer, no lock):
# nv-uefi-unlocker runs before the OS, is here the Windows path
# assigned to; Zagitta the Linux path, so no conflict between the two.
_OS_SCOPES = {
    "unlocker_pass1": WINDOWS, "unlocker_pass2": WINDOWS,
"ssdiag_verify": WINDOWS, "preflight_bios": UNIVERSAL,
    "preflight_os": "windows+linux", "early_pcie_reconnect": UNIVERSAL,
    "green_curve": "windows+linux", "profile_inspector": WINDOWS,
    "fan_control": WINDOWS, "lact": LINUX, "mangohud_vkbasalt": LINUX,
    "diagnostics": UNIVERSAL, "nvclean_preset": WINDOWS,
    "bios_library_copy": UNIVERSAL, "driver_generation_copy": WINDOWS,
    "reg_rtd3": WINDOWS, "reg_game_mode": WINDOWS, "reg_hags": WINDOWS,
    "reg_mmcss_cpu_affinity": WINDOWS, "reg_cpu_priority": WINDOWS,
    "reg_rebar_profile": WINDOWS, "reg_power_throttling_off": WINDOWS,
    "reg_nvidia_sharpen_legacy": WINDOWS, "reg_cache_large_system": WINDOWS,
    "reg_tdr_delay": WINDOWS, "reg_mpo_off": WINDOWS,
    "lpp_windowed_games": WINDOWS,
    "lpp_cuda_jit_cache": WINDOWS,
    "lpp_unlocker_active": WINDOWS,
    "lpp_profile_gaming": WINDOWS,
    "lpp_profile_background": WINDOWS,
    "lpp_profile_mining": WINDOWS,
    "lpp_profile_ai": WINDOWS,
    "lpp_profile_ai_console": WINDOWS,
    "lpp_nekodrop": WINDOWS,
    "lpp_intel_telemetry_off": WINDOWS,
    "lpp_nvidia_ssd_write_fix": WINDOWS,
    "lpp_build_profile": WINDOWS,
    "lpp_build_fast_ac": WINDOWS,
    "lpp_tools_check": WINDOWS,
    "lpp_mining_console": WINDOWS,
    "lpp_ai_work_llama": WINDOWS,
    "lpp_long_paths": WINDOWS,
    "lpp_file_extensions": WINDOWS,
    "lpp_hidden_files": WINDOWS,
    "lpp_explorer_thispc": WINDOWS,
    "lpp_shake_off": WINDOWS,
    "lpp_transparency_off": WINDOWS,
    "lpp_menu_delay": WINDOWS,
    "lpp_mouse_accel_off": WINDOWS,
    "lpp_preview_handlers": WINDOWS,
    "lpp_explorer_tips_off": WINDOWS,
    "lpp_advertising_id_off": WINDOWS,
    "lpp_no_recent": WINDOWS,
    "lpp_no_frequent": WINDOWS,
    "lpp_explorer_separate": WINDOWS,
    "lpp_storage_check": WINDOWS,
    "lpp_retrim": WINDOWS,
    "lpp_nahimic_preview": WINDOWS,
    "lpp_nahimic_restore": WINDOWS,
    "lpp_nahimic_blocklist": WINDOWS,
    "lpp_nahimic_remove_driver": WINDOWS,
    "lpp_nahimic_full_cleanup": WINDOWS,
    "vix_loader": WINDOWS, "nvidia_patch": LINUX,
    "zagitta_linux": LINUX, "alt_unlocker": UNIVERSAL,
    "nvstraps_rebar": UNIVERSAL, "rebaruefi": UNIVERSAL,
    "vix_flash": UNIVERSAL,
}
for _o in OPTIONS:
    _o["os_scope"] = _OS_SCOPES[_o["key"]]
# MOD-PRIORITAET 0.63.0: Included in RC7 -> Standard OFF, red
# INCOMPATIBLE in matrix/Pages (incompatible.SUPERSEDED_SETTINGS).
for _o in OPTIONS:
    if _o["key"] in ("early_pcie_reconnect", "reg_rebar_profile",
                     "lpp_unlocker_active"):
        _o["default_on"] = False
        _o["description"] += (" DISABLED: already in nv-uefi-unlocker "
                             "rc7 included (highest priority), "
                             "INCOMPATIBLE, is not loaded.")
BY_KEY = {o["key"]: o for o in OPTIONS}


def os_label(key):
    """Only the ODR: 'Windows', 'Linux', 'Universal', ..."""
    return OS_LABELS[BY_KEY[key]["os_scope"]]


def _scopes_overlap(a, b):
    if UNIVERSAL in (a, b):
        return True
    return bool(set(a.split("+")) & set(b.split("+")))


# Exclusions: (Mod A, Mod B, Reason). Effect only in the case of OS overlap,
# This is why Zagitta (Linux) NOT against nv-uefi (Windows path):
# both simultaneously = Windows with nv-unlocker, Linux with Zagitta.
CONFLICTS = [
    ("alt_unlocker", "unlocker_pass1",
     "Never two unlockers for the same boot path at once."),
    ("alt_unlocker", "unlocker_pass2",
     "Never two unlockers for the same boot path at once."),
    ("alt_unlocker", "zagitta_linux",
     "Alternative Unlocker and Zagitta are both the Linux unlockers."),
    ("nvstraps_rebar", "rebaruefi",
     "Both are motherboard firmware reBARs, only one can go into the firmware."),
    ("vix_flash", "vix_loader",
     "Vix either as a loader in Windows or not at all; Never flash."),
]


def conflicts_for(state, key):
    """Activated mods that `key` Exclude in the same OS."""
    out = []
    for a, b, reason in CONFLICTS:
        other = b if a == key else a if b == key else None
        if other and state["enabled"].get(other) and _scopes_overlap(
                BY_KEY[key]["os_scope"], BY_KEY[other]["os_scope"]):
            out.append((other, reason))
    return out


def conflict_message(key, conflicts):
    names = ", ".join(BY_KEY[o]["label"] for o, _g in conflicts)
    reasons = " ".join(g for _o, g in conflicts)
    return (f"{BY_KEY[key]['label']} [{os_label(key)}] excludes: "
            f"{names}. {reasons} Deactivate other mods? "
            f"Yes = Immediately change, No = Leave everything unchanged.")


def defaults():
    """Standard condition: Default+Optional ON, Risky OFF, timer as specified."""
    return {
        "enabled": {o["key"]: o["default_on"] for o in OPTIONS},
        "config": {o["key"]: {f: spec[1] for f, spec in o["config"].items()}
                   for o in OPTIONS if o["config"]},
    }


def required_confirmations(key, new_value):
    """0 = immediately allowed, 2 = Warning + Necessary double determination."""
    opt = BY_KEY[key]
    if new_value and opt["category"] == RISKY:
        return 2
    if not new_value and opt["category"] in (STANDARD, OPTIONAL):
        return 2
    return 0


def toggle_warnings(key, new_value):
    """Warning texts in order of the two assignments (empty means none)."""
    opt = BY_KEY[key]
    if required_confirmations(key, new_value) == 0:
        return []
    if new_value:  # Risky ON
        return [opt["enable_warning"] or opt["description"], ENABLE_CONFIRMATION]
    return [f"{opt['label']}: {DISABLE_WARNING}", DISABLE_CONFIRMATION]


def apply_toggle(state, key, new_value, confirmations=0,
                 resolve_conflicts=None):
    """Switch only with enough confirmations. Gives new state.

    Conflict in the same OS: Without decision (resolve_conflicts=None)
    ValueError with Yes/No notification; True = Deactivate other mods and
    Modification; False = Not changing anything (State unchanged).
    No conflict with separate OS (Zagitta Linux + nv-uefi Windows).
    """
    need = required_confirmations(key, new_value)
    if confirmations < need:
        raise ValueError(
            f"{BY_KEY[key]['label']}: {need} Necessary verification, "
            f"{confirmations} obtained. " + " ".join(toggle_warnings(key, new_value)))
    # Must-rule: RTD3-Fix is mandatory with active nv-unlocker.
    if key == "reg_rtd3" and not new_value and (
            state["enabled"].get("unlocker_pass1")
            or state["enabled"].get("unlocker_pass2")):
        raise ValueError(
            "Registry RTD3-Fix is with active nv-unlocker must and can "
            "not switched off: without EnableRuntimePowerManagement=0 "
            "Windows can turn off the GPU via Runtime-D3 and unlock "
            "Turn off unlocker, then RTD3 fix.")
    conflicts = conflicts_for(state, key) if new_value else []
    if conflicts and resolve_conflicts is None:
        raise ValueError(conflict_message(key, conflicts))
    if conflicts and not resolve_conflicts:
        return copy.deepcopy(state)  # No: Everything undeclared
    out = copy.deepcopy(state)
    for other, _reason in conflicts:  # Yes: Simply switch over
        out["enabled"][other] = False
    out["enabled"][key] = bool(new_value)
    if key in ("unlocker_pass1", "unlocker_pass2") and new_value:
        out["enabled"]["reg_rtd3"] = True  # Must with nv-unlocker
    return out


def default_config(key):
    return {f: spec[1] for f, spec in BY_KEY[key]["config"].items()}


def reset_config(state, key):
    """Standard-Button: Reset a mod to standard."""
    out = copy.deepcopy(state)
    out["config"][key] = default_config(key)
    return out


def validate_config(key, cfg):
    spec = BY_KEY[key]["config"]
    cfg = cfg if isinstance(cfg, dict) else {}
    # Migrating Old Profiles: Removed fields are removed, missing
    # get standard - never none in the UI.
    cfg = {f: cfg.get(f, spec[f][1]) for f in spec}
    for field, (value_type, _default, _description) in spec.items():
        value = cfg[field]
        if value_type == "bool":
            if type(value) is not bool:
                raise ValueError(f"{key}.{field}: bool required")
        elif value_type.startswith("int:"):
            _t, lo, hi = value_type.split(":")
            if type(value) is not int or not int(lo) <= value <= int(hi):
                raise ValueError(f"{key}.{field}: {lo}..{hi} required")
        else:  # text / command
            if not isinstance(value, str) or (not value.strip()
                    and field != "chain_target_disk"):
                raise ValueError(f"{key}.{field}: Text/Start command must not be empty")
            if any(c in value for c in "\r\n"):
                raise ValueError(f"{key}.{field}: No rows around")
    return dict(cfg)


def validate(state):
    """Migrating old profiles instead of breaking them.

    Removed mods and unknown keys fall away, get missing
    So an old profile can never be none/str error in
    Remove USB write path.
    """
    if not isinstance(state, dict):
        raise ValueError("Settings: enabled+Config Needs")
    enabled_in = state.get("enabled") if isinstance(state.get("enabled"), dict) else {}
    config_in = state.get("config") if isinstance(state.get("config"), dict) else {}
    enabled = {}
    for o in OPTIONS:
        v = enabled_in.get(o["key"], o["default_on"])
        enabled[o["key"]] = v if type(v) is bool else o["default_on"]
    config = {}
    for o in OPTIONS:
        if o["config"]:
            config[o["key"]] = validate_config(o["key"], config_in.get(o["key"], {}))
    return {"enabled": enabled, "config": config}


def deviations(state):
    """Deviations from the standard for preview/Warning before writing."""
    state = validate(state)
    base = defaults()
    out = []
    for o in OPTIONS:
        key = o["key"]
        if state["enabled"][key] != base["enabled"][key]:
            out.append(f"{o['label']}: {'ON (Risky!)' if state['enabled'][key] else 'OFF (on by default)'}")
    return out


def render_tx_ini(letter, state, pass_no=1, device=None):
    """tx.ini from settings; Unlocker-Timer Standard 0, no enter.

    device: gpu_config.resolve() dict for the exact PCI device ID.
    Without it, legacy letters map E=28A0 RTX 4060 Laptop and
    D=1E90 RTX 2080 Max-Q (the only two hard-coded profiles before
    0.65.0).  Device-incompatible lines are never written, whatever
    Tab 4 says: gpc only tu10x, tpc only Turing, rebar arm only
    Turing, quadro=false on TU116/117.
    """
    import bootchain, gpu_config
    validate(state)
    if device is None:
        device = gpu_config.resolve(
            dev="1E90" if str(letter).upper() == "D" else "28A0")
    if not device.get("rc7"):
        raise ValueError(
            "rc7 is not supported for this GPU: "
            + gpu_config.render(device))
    key = "unlocker_pass1" if pass_no == 1 else "unlocker_pass2"
    cfg = state["config"][key]
    lines = bootchain.tx_ini_pass(letter, pass_no, cfg["chain_target"]).splitlines()
    out = []
    for line in lines:
        if line.startswith(("gpc_unlock", "tpc_unlock")):
            continue  # Below from the visible config (Tab 4) set
        if line.startswith("i_know_what_i_am_doing"):
            line = f"i_know_what_i_am_doing = {cfg['countdown_seconds']}"
        if line.startswith("chain_target"):
            line = f"chain_target = {cfg['chain_target']}"
        out.append(line)
    cfg1 = state["config"].get("unlocker_pass1", {})
    if cfg1:
        # rc7-Config rewritten: Both of them are complete, none
        # rc4 residues/Values whitelist, otherwise INI-REFUSED upstream.
        import re as _re
        guid = str(cfg.get("chain_target_disk", "") or "").strip()
        if _re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                         r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", guid):
            out.append(f"chain_target_disk = {guid.lower()}")
        # GPC/TPC frame specific (gpu_config): GPC only tu10x,
        # tpc tu10x+tu11x, Ampere/Never Ada. Visible in Tab 4 under
        # Unlocker 1st Run, applies to both tx.ini-Runs.
        for _k in ("gpc_unlock", "tpc_unlock"):
            if device.get(_k):
                _v = str(cfg1.get(_k, "all-off") or "").strip().lower()
                if _v in ("", "off", "none", "no"):
                    continue
                if _v == "all-off" or _re.fullmatch(r"(gpc|tpc)[0-9]+", _v):
                    out.append(f"{_k} = {_v}")
                else:
                    out.append(f"{_k} = all-off")
        _quadro = bool(cfg1.get('quadro', True)) and bool(device.get('quadro'))
        out.append(f"quadro = {str(_quadro).lower()}")
        out.append("reconnect = " + ("on" if cfg1.get("reconnect", True) else "off"))
        out.append("output = " + (cfg1.get("output") if cfg1.get("output")
                                  in ("normal", "quiet", "ultrafast") else "normal"))
        out.append("console = " + (cfg1.get("console") if cfg1.get("console")
                                   in ("on", "auto", "off") else "auto"))
        out.append(f"console_auto_ms = {cfg1.get('console_auto_ms', 100)}")
        out.append("log_commit = " + (cfg1.get("log_commit") if cfg1.get("log_commit")
                                      in ("off", "lines", "full") else "off"))
        out.append("preserve_log = "
                   + str(bool(cfg1.get("preserve_log", True))).lower())
        if cfg1.get("acpi_patch", "off") != "off":
            out.append(f"acpi_patch = {cfg1['acpi_patch']}")
            meth = cfg1.get("acpi_patch_method", "guard")
            if meth in ("guard", "full_nop", "arm_seg"):
                out.append(f"acpi_patch_method = {meth}")
        # ReBAR arm only Turing (tu10x+tu11x, BAR1 otherwise 256 MiB):
        # rc7 does this from USB, not NvStrapsReBar BIOS flash.
        # Ampere/Ada never, ReBAR there natively.
        if device.get("rebar_arm"):
            _rb = str(cfg1.get("rebar_arm", "auto") or "").strip().lower()
            if _rb not in ("", "off", "none", "no"):
                if _rb not in ("auto", "13", "7"):
                    _rb = "auto"
                out.append(f"rebar = {_rb}")
                out.append("rebar_realloc = best-effort")
    out.append("# Unlocker-Timer/Enter: "
               + ("Enter Waiting" if cfg["wait_for_enter"]
                  else "off, continue booting immediately"))
    return "\n".join(out) + "\n"


def render_ventoy_cfg(letter, state, linux_detected=None, linux_bootloader=None):
    """Ventoy-GRUB; Linux inserts only when the Linux installation is detected.
    linux_detected=None recognizes on PC (ESP/EFI bootloaders, partitions)."""
    import bootchain
    validate(state)
    # Ventoy is standard of procedure, not setting/Config more.
    timeout = 10
    if linux_detected is None:
        det = bootchain.detect_linux_installation()
        linux_detected, linux_bootloader = det["detected"], det["bootloader"]
    _letter = letter if str(letter).upper() in ("D", "E") else "E"
    text = bootchain.ventoy_grub_cfg(_letter, linux_detected, linux_bootloader)
    text = text.replace("set timeout=10", f"set timeout={timeout}")
    return text


# Registry-Plan: Exact keys per mod (Display + Apply-RegistryMods.ps1).
REGISTRY_PLAN = [
    ("reg_rtd3", r"HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\00xx (NVIDIA adapter only)",
     "EnableRuntimePowerManagement", "DWORD", 0),
    ("reg_game_mode", r"HKCU\Software\Microsoft\GameBar",
     "AllowAutoGameMode + AutoGameModeEnabled", "DWORD", 1),
    ("reg_hags", r"HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
     "HwSchMode", "DWORD", 2),
    ("reg_mmcss_cpu_affinity",
     r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile (+ Tasks\Games)",
     "SystemResponsiveness=10, Scheduling Category=High, Priority=2, Affinity=Mask(0=all)",
     "DWORD/String", 10),
    ("reg_cpu_priority",
     r"HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl",
     "Win32PrioritySeparation", "DWORD", 38),
    ("reg_rebar_profile", "(no key - only read check, ReBAR from BIOS/Unlocker)",
     "-", "-", "-"),
    ("reg_power_throttling_off",
     r"HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
     "PowerThrottlingOff", "DWORD", 1),
    ("reg_nvidia_sharpen_legacy",
     r"HKLM\SYSTEM\CurrentControlSet\Services\nvlddmkm\FTS (+ Parameters\FTS)",
     "EnableGR535", "DWORD", 0),
    ("reg_cache_large_system",
     r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
     "LargeSystemCache + DisablePagingExecutive", "DWORD", 1),
    ("reg_tdr_delay", r"HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
     "TdrDelay", "DWORD", 10),
    ("reg_mpo_off", r"HKLM\SOFTWARE\Microsoft\Windows\Dwm",
     "OverlayTestMode", "DWORD", 5),
]


def registry_plan(state):
    """Active registry mods with exact keys, for preview/Installer."""
    validate(state)
    return [row for row in REGISTRY_PLAN if state["enabled"][row[0]]]
