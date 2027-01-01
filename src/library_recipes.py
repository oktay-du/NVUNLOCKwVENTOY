"""Fixed installation components, independent of untrusted reference URLs.

Only the named tool, SDK or settings are installed. A package never implies
that a tutorial was performed or that firmware or a driver was modified.
"""

from collections import defaultdict

RECIPES = defaultdict(lambda: defaultdict(list))


def register(system, method, mappings):
    for component, targets in mappings.items():
        for target in targets.split():
            prefix = {"n": "nv", "a": "amd", "i": "intel"}[target[0]]
            key = f"{prefix}-{int(target[1:]):03d}"
            RECIPES[key][system].append((method, component))


register(
    "Windows",
    "winget",
    {
        "LongSoft.UEFITool": "n6 a151",
        "TechPowerUp.GPU-Z": "n9 a17 i87",
        "TechPowerUp.NVCleanstall": "n21",
        "Wagnardsoft.DisplayDriverUninstaller": "n22 a18 i90",
        "Orbmu2k.nvidiaProfileInspector": "n23 n24",
        "ToastyX.CustomResolutionUtility": "n30 a22 i100",
        "SpecialK.SpecialK": "n38 a111",
        "Reshade.Setup": "n39 a110",
        "Guru3D.RTSS": "n40",
        "CXWorld.CapFrameX": "n41 a27",
        "Intel.PresentMon": "n42 a28 i57",
        "BitSum.ProcessLasso": "n43",
        "seerge.g-helper": "n44",
        "LenovoLegionToolkitTeam.LenovoLegionToolkit": "n45",
        "Blinue.Magpie": "n49 a98",
        "Guru3D.Afterburner": "n86 a20",
        "REALiX.HWiNFO": "n89 a24",
        "OCBase.OCCT.Personal": "n96 a194",
        "Geeks3D.FurMark.2": "n97 a193",
        "MSI.Kombustor.4": "n98",
        "Unigine.SuperpositionBenchmark": "n99 a195",
        "Gyan.FFmpeg": "n115 a116 i79",
        "OBSProject.OBSStudio": "n117 a113",
        "HandBrake.HandBrake": "n118 a114 i80",
        "Jellyfin.Server": "n120 a118 i77",
        "Plex.PlexMediaServer": "n121",
        "mpv-player.mpv": "n125 a117",
        "LizardByte.Sunshine": "n126 a119 i81",
        "ClassicOldSong.Apollo": "n127",
        "MoonlightGameStreamingProject.Moonlight": "n128",
        "ggml.llamacpp": "n147 a135 i63",
        "Comfy.ComfyUI-Desktop": "n150 a138",
        "beeradmoore.dlss-swapper": "n162",
        "HeroicGamesLauncher.HeroicGamesLauncher": "n174",
        "gnif.LookingGlass": "n183 n184 a72",
        "Nvidia.Nsight.Compute": "n191",
        "LibreHardwareMonitor.LibreHardwareMonitor": "a25 i88",
        "Rem0o.FanControl": "a26 i89",
        "AMD.OCAT": "a29",
        "JamesCJ60.Universalx86TuningUtility": "a80",
        "RyzenControllerTeam.RyzenController": "a82",
        "BlenderFoundation.Blender": "a184 i99",
        "Intel.OneAPI.BaseToolkit": "i64",
        "Intel.oneMKL": "i68",
        "TechPowerUp.ThrottleStop": "i86",
    },
)
register("Windows", "registry", {"Hags": "n26", "Tdr": "n27", "Mpo": "n28"})
register(
    "Linux",
    "apt",
    {
        "uefitool": "n6 a151",
        "flashrom": "n15 a149",
        "switcheroo-control": "n57",
        "nvidia-settings": "n64 n65",
        "libnvidia-egl-wayland1": "n70",
        "libnvidia-egl-gbm1": "n71",
        "nvidia-vaapi-driver": "n72",
        "libgl1-mesa-dri": "n78 a56 a58 i23 i25 i26 i27",
        "mesa-vulkan-drivers": "n77 a56 a57 a188 i23 i24",
        "gamescope": "n83 a45 i50",
        "vkbasalt": "n84 a44 i52",
        "mangohud": "n85 a42 i51",
        "nvtop": "n90 i22",
        "nvitop": "n91",
        "gpustat": "n92",
        "btop": "n94",
        "goverlay": "n95 a43",
        "gpu-burn": "n101",
        "ffmpeg": "n115 a115 i78 i79",
        "obs-studio": "n117 a113",
        "handbrake": "n118 a114 i80",
        "gstreamer1.0-plugins-bad": "n124",
        "mpv": "n125 a117",
        "nvidia-cuda-toolkit": "n131",
        "nvidia-container-toolkit": "n134",
        "lutris": "n173 a68",
        "steam-installer": "n176",
        "looking-glass-client": "n183 n184 a72",
        "nsight-systems": "n190",
        "nsight-compute": "n191",
        "corectrl": "a33 a34",
        "radeontop": "a41",
        "hipcc": "a122",
        "librocblas-dev": "a125",
        "librocfft-dev": "a126",
        "librccl-dev": "a127",
        "rocm-smi": "a128",
        "libhipblas-dev": "a136",
        "vkmark": "a153",
        "glmark2-x11": "a154",
        "lm-sensors": "a155",
        "fancontrol": "a155",
        "x11-xserver-utils": "a159 a160",
        "librocthrust-dev": "a164",
        "librocrand-dev": "a165",
        "librocsolver-dev": "a166",
        "librocsparse-dev": "a167",
        "libvulkan-memory-allocator-dev": "a181",
        "blender": "a184 i99",
        "kdenlive": "a185",
        "gstreamer1.0-vaapi": "a186 i82",
        "mesa-va-drivers": "a187",
        "mesa-opencl-icd": "a190 i28",
        "clinfo": "a191 i98",
        "vulkan-tools": "a188 a192",
        "intel-opencl-icd": "i8",
        "libze-intel-gpu1": "i8",
        "intel-media-va-driver": "i9",
        "i965-va-driver": "i10",
        "libva2": "i11",
        "vainfo": "i12 a187 i96",
        "libvpl2": "i13",
        "libmfx-gen1.2": "i14",
        "libmfx-dev": "i15",
        "libigdgmm12": "i16",
        "libigc-tools": "i17",
        "libze1": "i19",
        "intel-gpu-tools": "i20 i21",
        "libdnnl-dev": "i66",
        "powertop": "i85",
    },
)
register(
    "Linux",
    "flathub",
    {
        "io.github.ilya_zlobintsev.LACT": "a31 a32 n60",
        "com.leinardi.gwe": "n61",
        "com.heroicgameslauncher.hgl": "n174 a69",
        "com.usebottles.bottles": "n175 a70",
        "com.moonlight_stream.Moonlight": "n128",
        "dev.lizardbyte.app.Sunshine": "n126 a119 i81",
        "com.valvesoftware.Steam.CompatibilityTool.Proton-GE": "n82 a66 i49",
        "net.davidotek.pupgui2": "a157",
    },
)
register(
    "Linux",
    "portable",
    {
        "amdgpu": "a40",
        "memtest": "n100 a30",
        "dxvk": "n79 a63 i45",
        "vkd3d": "n80 a64 i47",
        "ryzenadj": "a79",
        "amf": "a112",
        "compressonator": "a147",
    },
)
register(
    "Windows",
    "portable",
    {
        "memtest": "n100 a30",
        "ryzenadj": "a79",
        "amf": "a112",
        "compressonator": "a147",
        "radeon-slimmer": "a196",
        "arc-power": "i1",
        "xess": "i54",
        "xess-inspector": "i56",
    },
)
for system in ("Windows", "Linux"):
    register(
        system,
        "profile",
        {
            "decode-nvidia": "n125",
            "decode-amd" if system == "Linux" else "decode-win": "a117",
            "dxvk-hud": "n79 a63 i45",
        },
    )
    register(
        system,
        "python",
        {
            "nvitop": "n91" if system == "Windows" else "",
            "bitsandbytes": "n154",
            "torch": "n155",
            "onnxruntime-gpu": "n156",
            "openvino": "i58",
            "openvino-genai": "i59",
            "optimum-intel": "i60",
            "onnxruntime-openvino": "i71",
            "neural-compressor": "i72",
        },
    )
register("Linux", "python", {"vllm": "n151"})
register(
    "Linux",
    "profile",
    {
        "nv-offload": "n52 n53",
        "mesa-prime": "a48 a197",
        "hud-time": "n85 a42 i51",
        "hud-gpu": "n85 a42 i51",
        "cas": "n84 a44 i52",
        "scope-60": "n83 a45 i50",
    },
)

# Only one controller may own a given device function in a batch.
EXCLUSIVE = {
    "io.github.ilya_zlobintsev.LACT": "clock control",
    "com.leinardi.gwe": "clock control",
    "corectrl": "clock control",
    "JamesCJ60.Universalx86TuningUtility": "APU control",
    "RyzenControllerTeam.RyzenController": "APU control",
    "LizardByte.Sunshine": "streaming host",
    "ClassicOldSong.Apollo": "streaming host",
    "intel-media-va-driver": "Intel VA driver",
    "i965-va-driver": "Intel VA driver",
}

ASSETS = {
    ("Linux", "amf"): {
        "digest": "sha256:0f521ad98041f8001147cded4a660127f18b1c27a801a5cd691bda1fa48381be",
        "name": "AMF-headers-v1.5.3.tar.gz",
        "repo": "GPUOpen-LibrariesAndSDKs/AMF",
        "size": 88584,
        "tag": "v1.5.3",
    },
    ("Linux", "compressonator"): {
        "digest": "sha256:b5e6b9d30c7beceba2c4c18517fa89c087274443fdd33488eef068433422d093",
        "name": "compressonatorcli_linux_x86_64_4.6.0.tar.gz",
        "repo": "GPUOpen-Tools/Compressonator",
        "size": 20269081,
        "tag": "V4.6.0",
    },
    ("Linux", "ryzenadj"): {
        "digest": "sha256:5acbcbbadf3db2b48e7904e4ae13e0924b53ae45564a4cf4f4b0b939d25ce1a5",
        "name": "ryzenadj-linux-musl-static-x86_64.tar.gz",
        "repo": "FlyGoat/RyzenAdj",
        "size": 449146,
        "tag": "v0.19.0",
    },
    ("Windows", "amf"): {
        "digest": "sha256:0f521ad98041f8001147cded4a660127f18b1c27a801a5cd691bda1fa48381be",
        "name": "AMF-headers-v1.5.3.tar.gz",
        "repo": "GPUOpen-LibrariesAndSDKs/AMF",
        "size": 88584,
        "tag": "v1.5.3",
    },
    ("Windows", "arc-power"): {
        "digest": "sha256:7bcf57b8679f10a1b2b040121c95c36098eb9b12b45898a8c53b3eead1605f2b",
        "name": "Arc-Power_Portable.exe",
        "repo": "YamsSE/Arc-Power",
        "size": 39734878,
        "tag": "1.4.2",
    },
    ("Windows", "compressonator"): {
        "digest": "sha256:6fb42c9b7de0bd0f626bea8a17975a343f3cde7a5ef57a754582eb59b18543d5",
        "name": "compressonatorcli-4.6.0-win64.zip",
        "repo": "GPUOpen-Tools/Compressonator",
        "size": 76277221,
        "tag": "V4.6.0",
    },
    ("Windows", "radeon-slimmer"): {
        "digest": "sha256:f97a68120d53b5eb6290b08aceb18c4246551604bcbc233a6840143c37ce1a07",
        "name": "RadeonSoftwareSlimmer_1.13.0_net48.zip",
        "repo": "GSDragoon/RadeonSoftwareSlimmer",
        "size": 3809210,
        "tag": "1.13.0",
    },
    ("Windows", "ryzenadj"): {
        "digest": "sha256:871734a2322ea61a0d83ea8373162d3e1ecf0411ba4eb7e6aec423f4b6b95b4f",
        "name": "ryzenadj-win64.zip",
        "repo": "FlyGoat/RyzenAdj",
        "size": 140566,
        "tag": "v0.19.0",
    },
    ("Windows", "xess"): {
        "digest": "sha256:88b8a373f30e33f3558a77a93e634f11b8132fc3047ea1a8edeead32b8471990",
        "name": "XeSS_SDK_3.0.2.zip",
        "repo": "intel/xess",
        "size": 76839749,
        "tag": "v3.0.2",
    },
    ("Windows", "xess-inspector"): {
        "digest": "sha256:042afd26995b88d7e22f41f1bcbe62036715bfd9cf4e44a4e192be984e8079cd",
        "name": "XeSS_Inspector-2.5.1-win64.zip",
        "repo": "GameTechDev/XeSSInspector",
        "size": 25150585,
        "tag": "release/v2.5.1",
    },
}
HEADERS = {
    "amd-101": [
        "GPUOpen-Effects/FidelityFX-CAS",
        "9fabcc9a2c45f958aff55ddfda337e74ef894b7f",
        [
            [
                "LICENSE.txt",
                1094,
                "e008031a95f6f655def9eaf914118531c9e1055b8ea201eb98b9f95f1af9bec4",
            ],
            [
                "ffx-cas/ffx_a.h",
                130445,
                "ab5d9fbcda3399e3793a67e92ccebe510a671e9913a7e3ec74bf00d489162c5f",
            ],
            [
                "ffx-cas/ffx_cas.h",
                60828,
                "3224935584202390ca9bc0149a45973ad2269f4d874abb2ff13625263fc036e0",
            ],
        ],
    ],
    "amd-102": [
        "GPUOpen-Effects/FidelityFX-SSSR",
        "34dcacd1feefcfab2855b82e76c7d711f2020a75",
        [
            [
                "ffx-sssr/ffx_sssr.h",
                8214,
                "fcd4a0ffa5b96391a306e0896ca56d46a13131abe52d837bd50d655cce36f904",
            ],
            [
                "license.txt",
                1094,
                "db089274ce766da70f5b7d791029c3486f9f9e27c8c79c652689603d3192e802",
            ],
        ],
    ],
    "amd-103": [
        "GPUOpen-Effects/FidelityFX-Denoiser",
        "d7dfecbabe7b9523b14e7b067216e06b86e8d189",
        [
            [
                "LICENSE.txt",
                1093,
                "6cee007fbc50223fdd43e2b0a8d7db7297d9232ade1272c25cb0c60341285070",
            ],
            [
                "ffx-reflection-dnsr/ffx_denoiser_reflections_common.h",
                6431,
                "9060e721f620ec798e4724342263d4880153af3268141a74fe7f7ab6c5fa8c3a",
            ],
            [
                "ffx-reflection-dnsr/ffx_denoiser_reflections_config.h",
                2203,
                "2831b3d4f49a0f5dfd0f856dfcf892427847530f7beb756c595cf349fc8d8005",
            ],
            [
                "ffx-reflection-dnsr/ffx_denoiser_reflections_prefilter.h",
                8886,
                "5e558310ef9484ab1ff82bc016b0c004d49b81e23848f33afeffc51b6833f98d",
            ],
            [
                "ffx-reflection-dnsr/ffx_denoiser_reflections_reproject.h",
                22868,
                "4ff6a4410033379f8b17320ba3a164afdd719219bdc3b3b74fce913130c78e40",
            ],
            [
                "ffx-reflection-dnsr/ffx_denoiser_reflections_resolve_temporal.h",
                8121,
                "7b5b1c36f7227316d00923775ef02dba79a7dd348cc3aaaf3018517327910909",
            ],
            [
                "ffx-shadows-dnsr/ffx_denoiser_shadows_filter.h",
                9964,
                "0e121878d3b6b88e2ae55eebd0119bb6cff98dbfcd0ec3025d3ccba77edecb9c",
            ],
            [
                "ffx-shadows-dnsr/ffx_denoiser_shadows_prepare.h",
                2307,
                "7e4d81fcab2ece1ba102b89be434e4a28c818ec4fa6c21231427ef1576306d0d",
            ],
            [
                "ffx-shadows-dnsr/ffx_denoiser_shadows_tileclassification.h",
                18211,
                "aeb98c27ac443e21e0592b4d1c5c0e2bc4378b519a83d5440d8c83b2e5b2ae21",
            ],
            [
                "ffx-shadows-dnsr/ffx_denoiser_shadows_util.h",
                2870,
                "d9d1772a7caa6f6b695fd5f640dec1bb93f28768f7559810ba5b7dabbb848c07",
            ],
        ],
    ],
    "amd-105": [
        "GPUOpen-Effects/FidelityFX-LPM",
        "ed6ecd5b8963d2ec24603809b90ecfa00a1c3614",
        [
            [
                "ffx-lpm/ffx_a.h",
                156522,
                "1a25c6fe1b6278b8f8ec34f11ba280d93fc8ad6b025ce4703fa50a61a9126daa",
            ],
            [
                "ffx-lpm/ffx_lpm.h",
                65908,
                "7a7c0f376c89bcecd51fe8a5d8ba3b34ec59841e9915cb5b3e16ee87e9448c4d",
            ],
        ],
    ],
    "amd-175": [
        "GPUOpen-Effects/FidelityFX-SPD",
        "7c796c6d9fa6a9439e3610478148cfd742d97daf",
        [
            ["LICENSE", 1093, "09a7c3fbc0b4ae6a9ccc4ffdcbfa511c14b8647a24f24783838862cf6c226d4e"],
            [
                "ffx-spd/ffx_a.h",
                130445,
                "ab5d9fbcda3399e3793a67e92ccebe510a671e9913a7e3ec74bf00d489162c5f",
            ],
            [
                "ffx-spd/ffx_spd.h",
                49662,
                "fccc4625bc13976cf15069e860904fb9309b5d042805ab55ac4b185e901c4564",
            ],
        ],
    ],
    "amd-179": [
        "GPUOpen-LibrariesAndSDKs/AGS_SDK",
        "086c47ed8e427199510887230718cd7c086f9702",
        [
            [
                "LICENSE.txt",
                1094,
                "23a6e8fc35de67d8c703134a6539736317438a5d9f90ab9ca9d04236ebf6ac81",
            ],
            [
                "ags_lib/hlsl/ags_shader_intrinsics_dx11.hlsl",
                167174,
                "28103d1f17b3ff6d69f2fb47ac89c3307e910519c95c89fa53da2e6594a447fa",
            ],
            [
                "ags_lib/hlsl/ags_shader_intrinsics_dx12.hlsl",
                188356,
                "308cda10fc877be08321e2b55f67790bb2be7b840decb32aba6557df22421037",
            ],
            [
                "ags_lib/inc/amd_ags.h",
                91283,
                "9cadb847d7828dc42555daea7fdb2e4b773339c81b738441a1f35e0af1f45f70",
            ],
        ],
    ],
    "amd-180": [
        "GPUOpen-LibrariesAndSDKs/D3D12MemoryAllocator",
        "effc7adce42a12b4fec956826baaff19d7e26b19",
        [
            [
                "LICENSE.txt",
                1099,
                "5478a2f36b736e13dd3250b9c71a4ab521bc327fb9d112a92c647bf3e69ddb68",
            ],
            [
                "include/D3D12MemAlloc.h",
                177241,
                "d4bf75f22285e2977f8ba73a2a6dbb8600a28ef9322f4e17c0b30eb38ac9209b",
            ],
            [
                "src/D3D12MemAlloc.cpp",
                368748,
                "19ec739bd0cbe41d1c555d7279ddee1fa75fd3afdb47a4525a94cd69e7d31309",
            ],
        ],
    ],
    "amd-181": [
        "GPUOpen-LibrariesAndSDKs/VulkanMemoryAllocator",
        "0f1a757da579831283413295cc7f3b47eb521c77",
        [
            [
                "LICENSE.txt",
                1099,
                "52df2c03d6cfc9ffec13c9d3626c530fc9ce0cbe41d5ea3d10cd46edeb1aeb38",
            ],
            [
                "include/vk_mem_alloc.h",
                776662,
                "41a5897caee36a46d636873a1f6a2518371d4d419cd299d40457e63bde64ecea",
            ],
        ],
    ],
}

for key in HEADERS:
    RECIPES[key]["Windows"].append(("sdk", key))
    if key == "amd-101":
        RECIPES[key]["Linux"].append(("sdk", key))

# The two older assets have local fingerprints of the original releases.
ASSETS["Windows", "polaris-editor"] = dict(
    repo="IndeedMiners/PolarisBiosEditor",
    tag="1.7.6",
    name="PolarisBiosEditor1.7.6.zip",
    size=24759,
    digest="sha256:1b1f5387259a5da0076aaf5236dfd26ef91339177e3f21dd0cb40cf50c19336e",
)
ASSETS["Linux", "polaris-editor"] = ASSETS["Windows", "polaris-editor"]
for key in ("amd-008", "bios-001", "bios-002", "bios-003"):
    RECIPES[key]["Linux"].extend(
        [
            ("apt", "mono-runtime"),
            ("apt", "libmono-system-windows-forms4.0-cil"),
            ("portable", "polaris-editor"),
        ]
    )
ASSETS["Windows", "hawaii-reader"] = dict(
    repo="OneB1t/HawaiiBiosReader",
    tag="v1.0",
    name="HawaiiBiosReader.exe",
    size=97792,
    digest="sha256:2a029eb96625086033d38265e1dd2fdb8dcdb0ebb34b543a7eeb551fc4b975a5",
)
for key in ("amd-008", "amd-009", "bios-001", "bios-002", "bios-003"):
    RECIPES[key]["Windows"].append(("portable", "polaris-editor"))
RECIPES["bios-004"]["Windows"].append(("portable", "hawaii-reader"))
for key in ("bios-006", "bios-007", "bios-008"):
    for system in ("Windows", "Linux"):
        RECIPES[key][system].append(("portable", "editor"))

# Components used by the guided and verified actions.
register("Windows", "portable", {"polaris-editor": "a14"})
register(
    "Linux",
    "apt",
    {
        "rocminfo": "a120 a121 a199",
        "clinfo": "a189",
        "rocm-device-libs-17": "a162",
        "nvidia-cuda-samples": "n193",
        "mesa-utils": "n52 a197",
        "ffmpeg": "n120 n121 a118 i77 n117 a113",
        "rocm-smi": "a198",
        "vulkan-tools": "a59 a60",
    },
)
register("Windows", "winget", {"Gyan.FFmpeg": "n120 n121 n117 a113 a118 i77"})
for system in ("Linux", "Windows"):
    register(system, "python", {"amd-quark": "a172", "nvidia-ml-py": "n199", "torch-xpu": "i70"})
register("Linux", "portable", {"umu": "a67"})
ASSETS["Linux", "umu"] = {
    "repo": "Open-Wine-Components/umu-launcher",
    "tag": "1.4.4",
    "name": "umu-launcher-1.4.4-zipapp.tar",
    "size": 430080,
    "digest": "sha256:eb590691841f7fad3fc3ad8fd5db4ccb87849fe7948e62b28ece7a4ee48cc851",
}
