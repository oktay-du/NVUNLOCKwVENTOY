# Review of 278 previously unassigned GPU library entries

Baseline f1ecca8. The 500 original entries and eight BIOS guides previously had 230 package or settings recipes. Of the remaining 278 entries, 224 now have a queue step. Fourteen of those also gained a component recipe. See [target workflow](Remote-maintenance.md) for usage.

An operation can be a read-only report, test, backup, comparison or configuration file. A completed report describes only that operation. It does not establish that a mod works or that hardware is compatible. Guided steps wait for user input. Provider instructions, supported versions and licensing still apply.

## Studio operation (64)

| ID | Entry | Target | Operation or limitation | New package |
| --- | --- | --- | --- | --- |
| nv-008 | NVFlash | Windows, Linux | backup | — |
| nv-010 | TechPowerUp VGA BIOS Collection | Windows, Linux | compare | — |
| nv-046 | Error 43 Fixer (eGPU/VM) | Windows | adapter | — |
| nv-054 | EnvyControl | Linux | hybrid | — |
| nv-055 | optimus-manager | Linux | hybrid | — |
| nv-056 | supergfxctl | Linux | hybrid | — |
| nv-058 | Bumblebee / bbswitch | Linux | hybrid | — |
| nv-059 | system76-power Graphics Switching | Linux | hybrid | — |
| nv-066 | PreserveVideoMemoryAllocations | Linux | nvidia-kms | — |
| nv-067 | nvidia-drm modeset/fbdev | Linux | nvidia-kms | — |
| nv-068 | Early KMS (mkinitcpio MODULES) | Linux | nvidia-kms | — |
| nv-069 | NVIDIA Open Kernel Modules | Linux | nvidia-kms | — |
| nv-075 | Nouveau PowerManagement / Reclocking | Linux | nvidia-kms | — |
| nv-093 | GPUUtil | Windows, Linux | smi | — |
| nv-108 | nvidia-smi Power-/Clock-Lock | Windows, Linux | health | — |
| nv-109 | NVIDIA Persistence Daemon | Linux | persistence | — |
| nv-123 | Frigate NVDEC-Config | Linux | frigate | — |
| nv-129 | Video Encode/Decode GPU Support Matrix | Windows, Linux | codecs | — |
| nv-132 | CUDA Compatibility / Forward-Compat | Linux | smi | — |
| nv-133 | CUDA_VISIBLE_DEVICES / Env-Vars | Windows, Linux | cuda-env | — |
| nv-135 | Docker GPU Resource Constraints | Windows, Linux | docker | — |
| nv-136 | WSL CUDA User Guide | Windows | smi | — |
| nv-138 | MIG User Guide | Linux | mig | — |
| nv-144 | Xid Errors documentation | Linux | xid | — |
| nv-177 | External GPU (eGPU) ArchWiki | Linux | egpu | — |
| nv-178 | eGPU.io Builds-Forum | Windows, Linux | egpu | — |
| nv-188 | ROM-File / VBIOS-Dump for Passthrough | Linux | compare | — |
| nv-193 | cuda-samples deviceQuery | Windows, Linux | device-query | nvidia-cuda-samples |
| nv-196 | ECC on/off with nvidia-smi | Windows, Linux | health | — |
| nv-197 | GPU Reset / Row Remapping | Linux | health | — |
| nv-199 | NVML API documentation | Windows, Linux | nvml | nvidia-ml-py |
| amd-006 | R.ID / Radeon-ID Community Driver | Windows | adapter | — |
| amd-007 | NimeZ Noise Suppression Mod | Windows | adapter | — |
| amd-010 | AMD Memory Tweak (amdmemtweak) | Windows, Linux | amd-state | — |
| amd-011 | amdmemtweak Polaris/Vega Settings | Linux | amd-state | — |
| amd-012 | RX 480/580 Conversion BIOS Mod | Windows | compare | — |
| amd-013 | RX 580 2048SP to RX 580 Mod | Windows | compare | — |
| amd-015 | AMDVBFlash / ATIFlash | Windows | backup | — |
| amd-016 | TechPowerUp VGA BIOS Collection | Windows, Linux | compare | — |
| amd-037 | amdgpu-clocks | Linux | amd-state | — |
| amd-038 | amdctl | Linux | amd-state | — |
| amd-039 | radeon-profile | Linux | amd-state | — |
| amd-059 | Mesa ACO documentation | Linux | vulkan | vulkan-tools |
| amd-060 | AMDVLK Open Vulkan Driver | Linux | vulkan | vulkan-tools |
| amd-120 | ROCm Meta-Repo | Linux | rocm | rocminfo |
| amd-121 | ROCm installation guide | Linux | rocm | rocminfo |
| amd-133 | Instinct GPU Operator documentation | Linux | operator | — |
| amd-140 | PyTorch ROCm | Linux | hip-tensor | — |
| amd-152 | TeamRedMiner Vega Tuning | Windows, Linux | amd-state | — |
| amd-162 | ROCm Device Libs | Linux | device-libs | rocm-device-libs-17 |
| amd-172 | AMD Quark Quantization | Windows, Linux | quark | amd-quark |
| amd-189 | Arch GPGPU AMD | Linux | opencl | clinfo |
| amd-198 | ROCm amd-smi documentation | Linux | amd-smi | rocm-smi |
| amd-199 | ROCm Compatibility Matrix | Linux | rocm | rocminfo |
| intel-002 | Intel Arc Pro Fan Control (xe-gpu-gui) | Linux | intel-state | — |
| intel-032 | Kernel documentation drm/i915 | Linux | driver | — |
| intel-033 | Kernel documentation drm/xe | Linux | driver | — |
| intel-040 | Arc A310 Proxmox renderD128-Fix | Linux | render | — |
| intel-041 | PHDGD Modded Driver Guide | Windows | adapter | — |
| intel-042 | Intel iGPU Modded Drivers overview | Windows | adapter | — |
| intel-043 | save-legacy-intel-graphics | Windows | adapter | — |
| intel-069 | oneAPI Samples | Windows, Linux | sycl | — |
| intel-070 | PyTorch XPU Get Started | Windows, Linux | tensor | torch-xpu |
| intel-076 | fwupd Intel GSC Plugin | Linux | fwupd | — |

## Studio operation and manual checkpoint (75)

| ID | Entry | Target | Operation or limitation | New package |
| --- | --- | --- | --- | --- |
| nv-012 | Resizable BAR RTX 30 activation | Windows | bar | — |
| nv-020 | Above 4G Decoding / CSM off | Windows, Linux | bar | — |
| nv-051 | ArchWiki NVIDIA (main configuration) | Linux | driver | — |
| nv-062 | TuxClocker | Linux | driver | — |
| nv-073 | Hyprland NVIDIA-Config | Linux | wayland | — |
| nv-074 | KDE Plasma Wayland NVIDIA | Linux | wayland | — |
| nv-081 | Proton (Valve) | Linux | steam | — |
| nv-110 | DCGM (Data Center GPU Manager) | Linux | smi | — |
| nv-116 | NVEncC (rigaya) | Windows, Linux | codecs | — |
| nv-139 | CUDA MPS | Linux | adapter | — |
| nv-140 | vGPU User Guide | Windows, Linux | adapter | — |
| nv-142 | Fabric Manager (NVSwitch) | Linux | smi | — |
| nv-143 | GPUDirect Storage | Linux | smi | — |
| nv-145 | TensorRT | Windows, Linux | smi | — |
| nv-146 | TensorRT-LLM | Linux | smi | — |
| nv-148 | whisper.cpp CUDA | Windows, Linux | adapter | — |
| nv-149 | stable-diffusion.cpp CUDA | Windows, Linux | adapter | — |
| nv-152 | ExLlamaV2 | Windows, Linux | adapter | — |
| nv-153 | FlashAttention | Linux | adapter | — |
| nv-157 | jetson-containers | Linux | jetson | — |
| nv-158 | jetson_stats (jtop) | Linux | jetson | — |
| nv-159 | jetson-inference | Linux | jetson | — |
| nv-160 | JetPack Install Guide | Linux | jetson | — |
| nv-181 | PCI Passthrough via OVMF (ArchWiki) | Linux | iommu | — |
| nv-182 | Proxmox PCI Passthrough | Linux | iommu | — |
| nv-192 | nvbandwidth | Linux | smi | — |
| nv-194 | DCGM Exporter / Prometheus | Linux | smi | — |
| nv-195 | gpu-monitoring-tools (dcgm/dcgmi Legacy) | Linux | smi | — |
| nv-198 | Tesla/Quadro driver branch configuration | Windows, Linux | adapter | — |
| amd-019 | AMD Cleanup Utility | Windows | adapter | — |
| amd-035 | TuxClocker | Linux | driver | — |
| amd-036 | WattmanGTK | Linux | driver | — |
| amd-046 | Arch Wiki AMDGPU | Linux | driver | — |
| amd-047 | Arch Wiki ATI/Radeon | Linux | driver | — |
| amd-049 | Arch Wiki PCI Passthrough OVMF | Linux | iommu | — |
| amd-050 | Gentoo Wiki AMDGPU | Linux | driver | — |
| amd-051 | Gentoo Wiki Radeon | Linux | driver | — |
| amd-052 | Gentoo Wiki ROCm | Linux | rocm | — |
| amd-053 | Debian AtiHowTo | Linux | driver | — |
| amd-054 | openSUSE AMD Graphics Drivers | Linux | driver | — |
| amd-065 | Proton | Linux | steam | — |
| amd-073 | Ryzen APU Passthrough Proxmox | Linux | iommu | — |
| amd-076 | Proxmox 780M Passthrough Thread | Linux | iommu | — |
| amd-077 | Single GPU Passthrough | Linux | iommu | — |
| amd-123 | AMDMIGraphX | Linux | rocm | — |
| amd-124 | MIOpen | Linux | rocm | — |
| amd-129 | ROCm Validation Suite | Linux | rocm | — |
| amd-134 | MxGPU Virtualization (GIM) | Linux | adapter | — |
| amd-137 | vLLM ROCm | Linux | adapter | — |
| amd-139 | Stable Diffusion WebUI ROCm | Linux | adapter | — |
| amd-141 | ONNX Runtime MIGraphX EP | Windows, Linux | adapter | — |
| amd-142 | Ryzen AI Software | Windows, Linux | adapter | — |
| amd-161 | ROCm HIPIFY | Linux | rocm | — |
| amd-163 | AOMP LLVM OpenMP Offload | Linux | rocm | — |
| amd-168 | Composable Kernel | Linux | rocm | — |
| amd-169 | Triton AMD Backend | Linux | adapter | — |
| amd-170 | IREE AMD GPU Backend | Linux | adapter | — |
| amd-171 | SHARK / nod.ai AMD AI | Windows, Linux | adapter | — |
| amd-173 | GAIA Ryzen AI Agents | Windows | adapter | — |
| amd-178 | RDNA Performance Guide | Windows, Linux | adapter | — |
| amd-200 | MxGPU Virtualization Wiki | Linux | iommu | — |
| intel-003 | Arc Pro Overclocking documentation (xe_gt_oc) | Linux | intel-state | — |
| intel-004 | ArcTune | Linux | intel-state | — |
| intel-005 | Resizable BAR activation (Intel guide) | Windows | bar | — |
| intel-006 | Resizable BAR Check/Fix (Board vendor) | Windows | bar | — |
| intel-030 | ArchWiki Intel Graphics (GuC/HuC/FBC) | Linux | driver | — |
| intel-031 | ArchWiki Intel GVT-g | Linux | iommu | — |
| intel-036 | i915 SR-IOV on 13th Gen (Level1Techs) | Linux | iommu | — |
| intel-037 | Arc SR-IOV Plex-Transcoding Proxmox | Linux | iommu | — |
| intel-048 | Proton | Linux | steam | — |
| intel-061 | Intel Extension for PyTorch (IPEX) | Windows, Linux | adapter | — |
| intel-062 | IPEX-LLM | Windows, Linux | adapter | — |
| intel-073 | Intel B70 AI Toolboxes | Linux | adapter | — |
| intel-074 | Intel XPU Manager / xpu-smi | Windows, Linux | driver | — |
| intel-097 | Gentoo Intel graphics-Wiki | Linux | driver | — |

## Manual checkpoint (85)

| ID | Entry | Target | Operation or limitation | New package |
| --- | --- | --- | --- | --- |
| nv-003 | nv-uefi-unlocker | Windows | Instructions and confirmation | — |
| nv-007 | EDK II | Windows, Linux | Instructions and confirmation | — |
| nv-011 | NVIDIA DisplayPort Firmware Update | Windows | Instructions and confirmation | — |
| nv-013 | Kepler BIOS Tweaker | Windows | external | — |
| nv-014 | Maxwell II BIOS Tweaker | Windows | external | — |
| nv-017 | Ventoy Boot-Chain | Windows | Instructions and confirmation | — |
| nv-025 | NVIDIA App Auto-OC/Overlay | Windows | Instructions and confirmation | — |
| nv-031 | Scaled Resolution Editor (SRE) | Windows | Instructions and confirmation | — |
| nv-033 | Blur Busters G-SYNC Settings Guide | Windows | Instructions and confirmation | — |
| nv-034 | Full-RGB-Range Fix | Windows | Instructions and confirmation | — |
| nv-035 | DLDSR configuration | Windows | Instructions and confirmation | — |
| nv-036 | RTX Video Super Resolution | Windows | Instructions and confirmation | — |
| nv-037 | NVIDIA Broadcast | Windows | Instructions and confirmation | — |
| nv-048 | NVIDIA Inspector (Legacy) | Windows | Instructions and confirmation | — |
| nv-050 | Lossless Scaling | Windows | Instructions and confirmation | — |
| nv-087 | NvidiaOverclocking Guide (LunarPSD) | Windows | Instructions and confirmation | — |
| nv-088 | vfctl V/F curve CLI | Windows | Instructions and confirmation | — |
| nv-103 | T-Rex Miner OC-Config | Windows, Linux | Instructions and confirmation | — |
| nv-104 | lolMiner Config | Windows, Linux | Instructions and confirmation | — |
| nv-105 | GMiner Config | Windows, Linux | Instructions and confirmation | — |
| nv-106 | NBMiner Config | Windows, Linux | Instructions and confirmation | — |
| nv-119 | StaxRip NVEnc | Windows | Instructions and confirmation | — |
| nv-122 | Tdarr GPU-Transcoding | Windows, Linux | Instructions and confirmation | — |
| nv-130 | MAXINE VFX SDK | Windows, Linux | Instructions and confirmation | — |
| nv-137 | Kubernetes GPU Operator | Linux | Instructions and confirmation | — |
| nv-161 | OptiScaler | Windows | Instructions and confirmation | — |
| nv-163 | DLSSTweaks | Windows | Instructions and confirmation | — |
| nv-164 | dlssg-to-fsr3 (Nukem) | Windows | Instructions and confirmation | — |
| nv-165 | DLSS SDK | Windows, Linux | Instructions and confirmation | — |
| nv-166 | NVIDIA Image Scaling SDK (NIS) | Windows, Linux | Instructions and confirmation | — |
| nv-167 | Streamline SDK | Windows | Instructions and confirmation | — |
| nv-168 | RTX Remix | Windows | Instructions and confirmation | — |
| nv-169 | RTX HDR / Dynamic Vibrance Config | Windows | Instructions and confirmation | — |
| nv-170 | Reflex Low Latency Config | Windows | Instructions and confirmation | — |
| nv-171 | Ansel / Freestyle Filter | Windows | Instructions and confirmation | — |
| nv-172 | ShadowPlay / NVIDIA Overlay recording | Windows | Instructions and confirmation | — |
| nv-179 | Mosaic / Surround Multi-Display | Windows, Linux | Instructions and confirmation | — |
| nv-180 | PhysX Dedicated GPU | Windows | Instructions and confirmation | — |
| amd-001 | MorePowerTool (MPT) | Windows | mpt | — |
| amd-002 | Red BIOS Editor (RBE) | Windows | external | — |
| amd-003 | MorePowerTool Guide | Windows | mpt | — |
| amd-004 | RX 5700 XT BIOS-Mod Manual | Windows | external | — |
| amd-005 | RX 5700 Unlock via MPT | Windows | mpt | — |
| amd-014 | VBIOS Mod Guide GCN4 | Windows | polaris-editor | polaris-editor |
| amd-021 | OverdriveNTool | Windows | Instructions and confirmation | — |
| amd-061 | AMD PAL Platform Abstraction | Windows, Linux | Instructions and confirmation | — |
| amd-067 | umu-launcher | Linux | Instructions and confirmation | umu |
| amd-081 | AMD APU Tuning Utility | Windows | Instructions and confirmation | — |
| amd-083 | Handheld Daemon (HHD) | Linux | Instructions and confirmation | — |
| amd-084 | Decky Loader | Linux | Instructions and confirmation | — |
| amd-085 | PowerTools Decky Plugin | Linux | Instructions and confirmation | — |
| amd-086 | SimpleDeckyTDP | Linux | Instructions and confirmation | — |
| amd-087 | Bazzite AMD Config | Linux | Instructions and confirmation | — |
| amd-096 | OptiScaler | Windows | Instructions and confirmation | — |
| amd-097 | dlssg-to-fsr3 | Windows | Instructions and confirmation | — |
| amd-099 | FidelityFX SDK | Windows, Linux | Instructions and confirmation | — |
| amd-100 | FidelityFX FSR2 | Windows | Instructions and confirmation | — |
| amd-104 | FidelityFX SSAO | Windows | Instructions and confirmation | — |
| amd-106 | OpenFSR3 Unity URP | Windows | Instructions and confirmation | — |
| amd-107 | Granblue Relink FSR Upscaler | Windows | Instructions and confirmation | — |
| amd-108 | EDPE Elite Dangerous FSR Mod | Windows | Instructions and confirmation | — |
| amd-109 | DynamicShaderFrameGen Skyrim | Windows | Instructions and confirmation | — |
| amd-130 | AMD GPU Operator | Linux | Instructions and confirmation | — |
| amd-131 | K8s Device Plugin AMD | Linux | Instructions and confirmation | — |
| amd-132 | Device Metrics Exporter | Linux | Instructions and confirmation | — |
| amd-144 | Radeon Developer Tool Suite | Windows, Linux | Instructions and confirmation | — |
| amd-145 | Radeon GPU Analyzer | Windows, Linux | Instructions and confirmation | — |
| amd-146 | Radeon Memory Visualizer | Windows | Instructions and confirmation | — |
| amd-148 | Cauldron Framework | Windows | Instructions and confirmation | — |
| amd-156 | steamtinkerlaunch | Linux | Instructions and confirmation | — |
| amd-158 | Wine Staging | Linux | Instructions and confirmation | — |
| amd-174 | FidelityFX Brixelizer | Windows | Instructions and confirmation | — |
| amd-176 | FidelityFX Blur | Windows | Instructions and confirmation | — |
| amd-177 | FidelityFX Depth of Field | Windows | Instructions and confirmation | — |
| amd-182 | Radeon Rays | Windows, Linux | Instructions and confirmation | — |
| amd-183 | Radeon ProRender | Windows, Linux | Instructions and confirmation | — |
| intel-018 | VC Intel Graphics Compiler | Linux | Instructions and confirmation | — |
| intel-044 | mesa-dist-win | Windows | Instructions and confirmation | — |
| intel-046 | DXVK Fallout-3 Arc PCI-Override | Linux | Instructions and confirmation | — |
| intel-053 | OptiScaler | Windows | Instructions and confirmation | — |
| intel-055 | XeSS Unreal Plugin | Windows | Instructions and confirmation | — |
| intel-065 | SYCLomatic | Windows, Linux | Instructions and confirmation | — |
| intel-067 | oneCCL | Linux | Instructions and confirmation | — |
| intel-075 | Intel Device Plugins for Kubernetes | Linux | Instructions and confirmation | — |
| bios-005 | YAABE AtomBIOS table inspection | Windows, Linux | external | — |

## Reference only (54)

| ID | Entry | Target | Operation or limitation | New package |
| --- | --- | --- | --- | --- |
| nv-001 | NvStrapsReBar | — | Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue. | — |
| nv-002 | ReBarUEFI | — | Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue. | — |
| nv-004 | NV_30_DXE (RTX 3080 20GB ReBarFix) | — | Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue. | — |
| nv-005 | ada-unlock-uefi | — | Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue. | — |
| nv-016 | rEFInd Boot Manager | — | Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue. | — |
| nv-018 | systemd-boot entries | — | Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue. | — |
| nv-019 | GRUB Kernel-Parameter | — | Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue. | — |
| nv-029 | MSI Utility v3 | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-032 | NVIDIA Pixel Clock Patcher | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-047 | DifferentSLIAuto | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-063 | nvoclock | — | Direct hardware or platform-specific driver changes need separate board validation. | — |
| nv-076 | envytools | — | Direct hardware or platform-specific driver changes need separate board validation. | — |
| nv-102 | hashcat GPU-Tuning | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-107 | ElmorLabs EVC2 | — | Direct hardware or platform-specific driver changes need separate board validation. | — |
| nv-111 | keylase NVENC-Patch | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-112 | keylase NvFBC-Patch | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-113 | dartraiden NVIDIA-patcher (Windows) | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-114 | dartraiden NVIDIA-patcher (Linux) | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-141 | vgpu_unlock-rs | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-185 | vfio-pci Binding / Driver Override | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-186 | KVM Hidden State / Hypervisor-Flag | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-187 | ACS Override Patch (reference) | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-189 | Single-GPU Passthrough Hooks | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| nv-200 | Secure Boot MOK-Signing for DKMS | — | Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue. | — |
| amd-023 | AMD/ATI Pixel Clock Patcher | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| amd-055 | FreeBSD AMD GPU Matrix | — | Separate OS image, unsupported platform or archived driver stack. | — |
| amd-062 | linux-firmware AMDGPU Blobs | — | Direct hardware or platform-specific driver changes need separate board validation. | — |
| amd-071 | vendor-reset | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| amd-074 | Raphael iGPU Reset Hook | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| amd-075 | RDNA4 VFIO Dynamic Binding | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| amd-078 | GPU Passthrough Manager | — | Direct hardware or platform-specific driver changes need separate board validation. | — |
| amd-088 | ChimeraOS | — | Separate OS image, unsupported platform or archived driver stack. | — |
| amd-089 | HoloISO | — | Separate OS image, unsupported platform or archived driver stack. | — |
| amd-090 | NootedRed | — | Separate OS image, unsupported platform or archived driver stack. | — |
| amd-091 | NootRX | — | Separate OS image, unsupported platform or archived driver stack. | — |
| amd-092 | WhateverGreen | — | Separate OS image, unsupported platform or archived driver stack. | — |
| amd-093 | AMD Vanilla Kernel Patches | — | Separate OS image, unsupported platform or archived driver stack. | — |
| amd-094 | Dortania AMD GPU Guide | — | Separate OS image, unsupported platform or archived driver stack. | — |
| amd-095 | OpenCorePkg | — | Separate OS image, unsupported platform or archived driver stack. | — |
| amd-143 | AMD XDNA Driver | — | Direct hardware or platform-specific driver changes need separate board validation. | — |
| amd-150 | GOPupd UEFI GOP Update | — | Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue. | — |
| intel-007 | Arc B70 eGPU Thunderbolt-5 ReBAR-Patches | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| intel-029 | mesa-git NixOS (Bleeding Edge) | — | Separate OS image, unsupported platform or archived driver stack. | — |
| intel-034 | linux-firmware i915/xe Blobs | — | Direct hardware or platform-specific driver changes need separate board validation. | — |
| intel-035 | i915-sriov-dkms | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| intel-038 | i915ovmfPkg (VBIOS for VFIO) | — | Reference only. No protection bypass, password recovery, kernel patching or driver rebinding in this workflow. | — |
| intel-039 | Intel GVT-linux (archived) | — | Separate OS image, unsupported platform or archived driver stack. | — |
| intel-083 | intel-undervolt | — | Direct hardware or platform-specific driver changes need separate board validation. | — |
| intel-084 | undervolt (georgewhewell) | — | Direct hardware or platform-specific driver changes need separate board validation. | — |
| intel-091 | WhateverGreen | — | Separate OS image, unsupported platform or archived driver stack. | — |
| intel-092 | WhateverGreen Iris-Xe-Fork | — | Separate OS image, unsupported platform or archived driver stack. | — |
| intel-093 | OpenCore Intel GPU Patching | — | Separate OS image, unsupported platform or archived driver stack. | — |
| intel-094 | coreboot libgfxinit | — | Requires separate firmware or boot recovery procedures. No boot or signing changes in this queue. | — |
| intel-095 | Intel GPU macOS Driver (Arc B580) | — | Separate OS image, unsupported platform or archived driver stack. | — |
