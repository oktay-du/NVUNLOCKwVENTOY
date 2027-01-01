"""Per-application GPU profiles. No installer, shell, hardware or network access."""

import io
import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

SYSTEMS = (
    "Windows",
    "Linux",
    "SteamOS",
    "macOS",
    "FreeBSD",
    "Android",
    "ChromeOS",
    "iOS",
    "iPadOS",
    "tvOS",
    "Other",
)
# Architecture labels are for targeting application settings, never PCI or EFI identities.
FAMILIES = {
    "NVIDIA": "NV1x NV2x NV3x NV4x G7x Tesla Fermi Kepler Maxwell Pascal Volta Turing Ampere Ada Hopper Blackwell",
    "AMD": "TeraScale GCN1 GCN2 GCN3 Polaris Vega RDNA1 RDNA2 RDNA3 RDNA3.5 RDNA4 CDNA1 CDNA2 CDNA3 CDNA4",
    "Intel": "Gen4 Gen5 Gen6 Gen7 Gen7.5 Gen8 Gen9 Gen9.5 Gen11 Xe-LP Xe-HPG Xe-LPG Xe2 Xe3",
    "Apple": "A-series M1 M2 M3 M4 M5",
    "Qualcomm": "Adreno-2xx Adreno-3xx Adreno-4xx Adreno-5xx Adreno-6xx Adreno-7xx Adreno-8xx",
    "Arm": "Mali-Utgard Mali-Midgard Mali-Bifrost Mali-Valhall Immortalis",
    "Imagination": "PowerVR-SGX PowerVR-Rogue PowerVR-Furian PowerVR-B-Series",
    "Broadcom": "VideoCore-IV VideoCore-VI VideoCore-VII",
    "Samsung": "Xclipse",
    "Vivante": "GC",
    "Huawei": "Maleoon",
    "Other": "",
}
GENERATIONS = {k: ["Unknown", *v.split()] for k, v in FAMILIES.items()}
LINUX = ("Linux", "SteamOS")
DESKTOP = ("Windows", *LINUX)
VIDEO = (*DESKTOP, "macOS", "FreeBSD", "Android")
AMD_MODERN = ("RDNA1", "RDNA2", "RDNA3", "RDNA3.5", "RDNA4")
NV_MODERN = ("Maxwell", "Pascal", "Turing", "Ampere", "Ada", "Blackwell")


def identify(name):
    """Infer only unambiguous consumer families. The user can correct the selection."""
    name = str(name).upper()
    for pattern, vendor, generation in (
        (r"\bGEFORCE\s*FX\b", "NVIDIA", "NV3x"),
        (r"\bGEFORCE\s*6\d{3}\b", "NVIDIA", "NV4x"),
        (r"\bGEFORCE\s*7\d{3}\b", "NVIDIA", "G7x"),
        (r"\bGEFORCE\s*[89]\d{3}\b", "NVIDIA", "Tesla"),
        (r"\b(?:GTX\s*16|RTX\s*20)\d\d\b", "NVIDIA", "Turing"),
        (r"\bGTX\s*9\d\d\b", "NVIDIA", "Maxwell"),
        (r"\bGTX\s*10\d\d\b", "NVIDIA", "Pascal"),
        (r"\bRTX\s*30\d\d\b", "NVIDIA", "Ampere"),
        (r"\bRTX\s*40\d\d\b", "NVIDIA", "Ada"),
        (r"\bRTX\s*50\d\d\b", "NVIDIA", "Blackwell"),
        (r"\bRX\s*(?:4|5)\d\d\b", "AMD", "Polaris"),
        (r"\bRX\s*VEGA\b", "AMD", "Vega"),
        (r"\bRX\s*5\d{3}\b", "AMD", "RDNA1"),
        (r"\bRX\s*6\d{3}\b", "AMD", "RDNA2"),
        (r"\bRX\s*7\d{3}\b", "AMD", "RDNA3"),
        (r"\bRX\s*9\d{3}\b", "AMD", "RDNA4"),
        (r"\bARC\s+A(?:-SERIES|\d{3})", "Intel", "Xe-HPG"),
        (r"\bARC\s+B(?:-SERIES|\d{3})", "Intel", "Xe2"),
        (r"\b(?:NVIDIA|GTX|RTX|GEFORCE|CMP)\b", "NVIDIA", "Unknown"),
        (r"\b(?:AMD|RADEON)\b|1002:", "AMD", "Unknown"),
        (r"\b(?:INTEL|ARC)\b|8086:", "Intel", "Unknown"),
    ):
        if re.search(pattern, name):
            return vendor, generation
    return "Other", "Unknown"


@dataclass(frozen=True)
class Mod:
    key: str
    label: str
    group: str
    settings: dict
    systems: tuple
    vendor: str = ""
    generations: tuple = ()


MODS = {}


def add(key, label, group, settings, systems=SYSTEMS, vendor="", generations=()):
    if key in MODS:
        raise ValueError(key)
    MODS[key] = Mod(key, label, group, settings, systems, vendor, generations)


# Every group emits real settings in the target application's own format.
for rate in (30, 40, 60, 90, 120, 144):
    add(
        f"dxvk-{rate}",
        f"Frame limit · {rate} FPS",
        "DXVK",
        {"dxgi.maxFrameRate": rate, "d3d9.maxFrameRate": rate},
        DESKTOP,
    )
add(
    "dxvk-latency",
    "Limit queued frames to one",
    "DXVK",
    {"dxgi.maxFrameLatency": 1, "d3d9.maxFrameLatency": 1},
    DESKTOP,
)
add(
    "dxvk-sync",
    "Vertical sync",
    "DXVK",
    {"dxgi.syncInterval": 1, "d3d9.presentInterval": 1},
    DESKTOP,
)
add(
    "dxvk-af",
    "16x anisotropic filtering",
    "DXVK",
    {"d3d11.samplerAnisotropy": 16, "d3d9.samplerAnisotropy": 16},
    DESKTOP,
)
add(
    "dxvk-hud",
    "FPS, frame times and shader compilation",
    "DXVK",
    {"dxvk.hud": "fps,frametimes,compiler"},
    DESKTOP,
)
add(
    "dxvk-gpu",
    "GPU load, memory and adapter name",
    "DXVK",
    {"dxvk.hud": "devinfo,gpuload,memory"},
    DESKTOP,
)
add(
    "dxvk-quiet",
    "Limit shader compilation to two threads",
    "DXVK",
    {"dxvk.numCompilerThreads": 2},
    DESKTOP,
)
for name, filter_name in (("fsr", "AMD FSR 1"), ("nis", "NVIDIA Image Scaling")):
    add(
        "scale-" + name,
        filter_name + " · 720p to 1080p",
        "Gamescope",
        {"scale": filter_name, "height": 720, "output": 1080},
        LINUX,
    )
add(
    "scale-deck",
    "Handheld · 540p to 800p with FSR",
    "Gamescope",
    {"scale": "fsr", "height": 540, "output": 800},
    LINUX,
)
add("scope-40", "Handheld frame limit · 40 FPS", "Gamescope", {"rate": 40}, LINUX)
add("scope-60", "Frame limit · 60 FPS", "Gamescope", {"rate": 60}, LINUX)
add("hud-time", "Frame pacing and FPS", "MangoHud", {"fps": 1, "frame_timing": 1}, LINUX)
add(
    "hud-gpu",
    "Device, GPU utilization and VRAM",
    "MangoHud",
    {"gpu_name": 1, "gpu_stats": 1, "vram": 1},
    LINUX,
)
add("hud-heat", "GPU temperature and watts", "MangoHud", {"gpu_temp": 1, "gpu_power": 1}, LINUX)
add("hud-battery", "Handheld battery", "MangoHud", {"battery": 1}, LINUX)
add(
    "cas",
    "Contrast adaptive sharpening",
    "vkBasalt",
    {"effects": "cas", "casSharpness": "0.4"},
    LINUX,
)
add("fxaa", "Smooth edges with FXAA", "vkBasalt", {"effects": "fxaa"}, LINUX)
add(
    "nv-offload",
    "PRIME offload on hybrid systems",
    "NVIDIA GL",
    {"__NV_PRIME_RENDER_OFFLOAD": 1, "__GLX_VENDOR_LIBRARY_NAME": "nvidia"},
    LINUX,
    "NVIDIA",
    NV_MODERN,
)
add(
    "nv-sync",
    "OpenGL vertical sync",
    "NVIDIA GL",
    {"__GL_SYNC_TO_VBLANK": 1},
    LINUX,
    "NVIDIA",
    NV_MODERN,
)
add(
    "nv-af",
    "OpenGL 16x anisotropic filtering",
    "NVIDIA GL",
    {"__GL_LOG_MAX_ANISO": 4},
    LINUX,
    "NVIDIA",
    NV_MODERN,
)
add(
    "nv-threads",
    "Threaded OpenGL optimizations",
    "NVIDIA GL",
    {"__GL_THREADED_OPTIMIZATIONS": 1},
    LINUX,
    "NVIDIA",
    NV_MODERN,
)
for key, label, settings in (
    ("mesa-prime", "Use the first non-default GPU", {"DRI_PRIME": 1}),
    ("mesa-cache", "Allow up to 2 GiB of shader cache", {"MESA_SHADER_CACHE_MAX_SIZE": "2G"}),
    ("mesa-stats", "Print shader cache statistics on exit", {"MESA_SHADER_CACHE_SHOW_STATS": 1}),
    ("mesa-fifo", "FIFO presentation on Vulkan", {"MESA_VK_WSI_PRESENT_MODE": "fifo"}),
    ("mesa-mailbox", "Mailbox presentation on Vulkan", {"MESA_VK_WSI_PRESENT_MODE": "mailbox"}),
):
    add(key, label, "Mesa", settings, (*LINUX, "FreeBSD"))
add("decode-auto", "Auto-select a hardware decoder", "mpv", {"hwdec": "auto"}, VIDEO)
add("decode-cpu", "Software decoding fallback", "mpv", {"hwdec": "no"}, VIDEO)
add("decode-win", "D3D11 video acceleration", "mpv", {"hwdec": "d3d11va"}, ("Windows",))
add("decode-nvidia", "NVIDIA NVDEC", "mpv", {"hwdec": "nvdec"}, DESKTOP, "NVIDIA", NV_MODERN)
add(
    "decode-amd",
    "Radeon VA-API",
    "mpv",
    {"hwdec": "vaapi"},
    LINUX,
    "AMD",
    ("Polaris", "Vega", *AMD_MODERN),
)
add(
    "decode-intel",
    "Intel VA-API",
    "mpv",
    {"hwdec": "vaapi"},
    LINUX,
    "Intel",
    ("Gen8", "Gen9", "Gen9.5", "Gen11", "Xe-LP", "Xe-HPG", "Xe-LPG", "Xe2", "Xe3"),
)
add("decode-mac", "Apple VideoToolbox", "mpv", {"hwdec": "videotoolbox"}, ("macOS",))
add(
    "decode-android",
    "Android MediaCodec copy mode",
    "mpv",
    {"hwdec": "mediacodec-copy"},
    ("Android",),
)
add(
    "video-light",
    "Bilinear scaling for lower GPU load",
    "mpv",
    {"scale": "bilinear", "cscale": "bilinear", "deband": "no"},
    VIDEO,
)
add(
    "video-detail",
    "Lanczos scaling and debanding",
    "mpv",
    {"scale": "lanczos", "cscale": "spline36", "deband": "yes"},
    VIDEO,
)
add(
    "video-smooth",
    "Display refresh synchronization and interpolation",
    "mpv",
    {"video-sync": "display-resample", "interpolation": "yes"},
    VIDEO,
)
add("video-deband", "Reduce color banding", "mpv", {"deband": "yes"}, VIDEO)
add(
    "retro-pixel",
    "Integer scaling with crisp pixels",
    "RetroArch",
    {"video_scale_integer": "true", "video_smooth": "false"},
)
add("retro-soft", "Bilinear texture filtering", "RetroArch", {"video_smooth": "true"})
add(
    "retro-sync",
    "VSync at every refresh",
    "RetroArch",
    {"video_vsync": "true", "video_swap_interval": 1},
)
add("retro-thread", "Threaded rendering", "RetroArch", {"video_threaded": "true"})
add(
    "retro-latency",
    "Disable threaded video to reduce buffering",
    "RetroArch",
    {"video_threaded": "false"},
)
add(
    "retro-light",
    "Disable shaders and filtering",
    "RetroArch",
    {"video_shader_enable": "false", "video_smooth": "false"},
)
add("retro-capture", "Capture the GPU output", "RetroArch", {"video_gpu_screenshot": "true"})

add("legacy-video", "Software decoding with bilinear scaling", "mpv",
    {"hwdec": "no", "scale": "bilinear", "cscale": "bilinear", "interpolation": "no"}, DESKTOP)
add("legacy-retro", "Low overhead video without shaders", "RetroArch",
    {"video_shader_enable":"false","video_smooth":"false","video_threaded":"false"})
GUIDES = {
    "DXVK": "Requires an installed, supported DXVK build and Vulkan driver. Place dxvk.conf in the game working directory or set DXVK_CONFIG_FILE. Native Direct3D ignores it.",
    "Gamescope": "Requires gamescope, Vulkan and a supported compositor. Use the launch line for a single game. FSR and NIS are scaling filters, not GPU vendor requirements.",
    "MangoHud": "Requires MangoHud for Vulkan. Merge MangoHud.conf into the per-game config or set MANGOHUD_CONFIGFILE to its absolute path. Sensors vary.",
    "vkBasalt": "Requires vkBasalt for Vulkan. Set VKBASALT_CONFIG_FILE to the absolute path of vkBasalt.conf. Do not use overlays or layers in games that prohibit them.",
    "NVIDIA GL": "Requires a compatible proprietary NVIDIA driver. Offload requires a configured PRIME hybrid system. GL options apply to OpenGL games only.",
    "Mesa": "Requires the Mesa driver. PRIME needs another GPU. Presentation modes require surface support. Cache size changes affect the shared cache.",
    "mpv": "Test with mpv --no-config --include=mpv.conf VIDEO in this directory. For mpv-android, use the app config editor. Decoder support depends on codec, GPU, build and driver.",
    "RetroArch": "Requires RetroArch with an accessible config and supported video driver. Merge the selected lines into a game or core override. On sandboxed devices use the app's own settings and save a game override.",
}


def reason(m, vendor, generation, system):
    if system not in m.systems:
        return "Requires " + ", ".join(m.systems)
    if m.vendor and vendor != m.vendor:
        return "Requires " + m.vendor
    if m.generations and generation not in m.generations:
        return "Select a supported generation: " + ", ".join(m.generations)
    if m.group in ("Gamescope", "vkBasalt", "MangoHud") and (
        generation in ("TeraScale", "NV1x", "NV2x", "NV3x", "NV4x", "G7x", "Tesla", "Fermi", "Gen4", "Gen5", "Gen6", "Mali-Utgard")
        or vendor == "Other"
        or generation.startswith("CDNA")
    ):
        return "No confirmed Vulkan profile for this generation"
    if m.group == "Mesa" and vendor in ("Apple", "Other"):
        return "Select a GPU with a known Mesa driver"
    if m.group == "DXVK" and (
        (vendor == "NVIDIA" and generation not in NV_MODERN)
        or (vendor == "AMD" and generation not in ("Polaris", "Vega", *AMD_MODERN))
        or (vendor == "Intel" and generation not in ("Xe-LP", "Xe-HPG", "Xe-LPG", "Xe2", "Xe3"))
        or vendor not in ("NVIDIA", "AMD", "Intel")
    ):
        return "No DXVK preset for this generation. Check the driver support list."
    return ""


def catalog(vendor="Other", generation="Unknown", system="Windows"):
    if vendor not in GENERATIONS or generation not in GENERATIONS[vendor] or system not in SYSTEMS:
        raise ValueError("Unknown GPU, generation or operating system combination")
    return [
        {
            "key": m.key,
            "label": m.label,
            "group": m.group,
            "blocked": reason(m, vendor, generation, system),
            "requires": GUIDES[m.group],
        }
        for m in MODS.values()
    ]


def _files(groups):
    files = {}
    env = {}
    for group, options in groups.items():
        if group == "RetroArch":
            files["game-override.cfg"] = "".join(
                f'{key} = "{value}"\n' for key, value in options.items()
            )
        elif group == "DXVK":
            files["dxvk.conf"] = "".join(f"{key} = {value}\n" for key, value in options.items())
        elif group == "mpv":
            files["mpv.conf"] = "".join(f"{key}={value}\n" for key, value in options.items())
        elif group == "vkBasalt":
            files["vkBasalt.conf"] = "".join(f"{key} = {value}\n" for key, value in options.items())
            env["ENABLE_VKBASALT"] = 1
        elif group == "MangoHud":
            files["MangoHud.conf"] = "".join(f"{key}\n" for key in options)
            env.update(MANGOHUD=1, MANGOHUD_CONFIG=",".join(options))
        elif group in ("Mesa", "NVIDIA GL"):
            env.update(options)
    scope = groups.get("Gamescope", {})
    if env or scope:
        args = []
        if scope:
            args.append("gamescope")
            if "scale" in scope:
                args.extend(["-h", scope["height"], "-H", scope["output"], "-F", scope["scale"]])
            if "rate" in scope:
                args.extend(["-r", scope["rate"]])
            args.append("--")
        if env:
            args.append("env")
            args.extend(f"{k}={v}" for k, v in env.items())
        files["launch-options.txt"] = " ".join(map(str, [*args, "%command%"])) + "\n"
    return files


def plan(vendor="Other", generation="Unknown", system="Windows", mods=""):
    """First explicit selection wins per field. Report partial and complete overrides."""
    rows = catalog(vendor, generation, system)
    if not isinstance(mods, str) or len(mods) > 2048:
        raise ValueError("Expected a comma-separated mod list")
    keys = [key.strip() for key in mods.split(",")] if mods else []
    if len(set(keys)) != len(keys) or any(key not in MODS for key in keys):
        raise ValueError("Duplicate or unknown mod identifier")
    target = {"vendor": vendor, "generation": generation, "system": system}
    if not keys:
        return {
            "target": target,
            "catalog": rows,
            "generations": GENERATIONS,
            "systems": list(SYSTEMS),
        }
    blocked = {r["key"]: r["blocked"] for r in rows if r["blocked"] and r["key"] in keys}
    if blocked:
        raise ValueError(" | ".join(k + ": " + v for k, v in blocked.items()))
    owners = {}
    groups = {}
    report = []
    for key in keys:
        m = MODS[key]
        kept = []
        skipped = {}
        for field, value in m.settings.items():
            slot = (m.group, field)
            if field in ("dxgi.maxFrameRate", "d3d9.maxFrameRate", "rate"):
                slot = ("game", "frame-rate limit")
            if field in ("DRI_PRIME", "__NV_PRIME_RENDER_OFFLOAD", "__GLX_VENDOR_LIBRARY_NAME"):
                slot = ("game", "offload")
            if slot in owners and owners[slot] != key:
                if field == "dxvk.hud":
                    old = groups[m.group][field]
                    value = ",".join(dict.fromkeys((old + "," + value).split(",")))
                elif field == "effects":
                    value = "fxaa:cas"
                else:
                    skipped[field] = owners[slot]
                    continue
            kept.append(field)
            owners[slot] = key
            groups.setdefault(m.group, {})[field] = value
        report.append({"key": key, "applied": kept, "skipped": skipped})
    files = _files(groups)
    guides = [GUIDES[group] for group in groups]
    if "launch-options.txt" in files:
        guides.append(
            "Steam: copy the line from launch-options.txt. For a terminal, replace %command% with the program. Place any separate config files first."
        )
    return {"target": target, "order": keys, "changes": report, "files": files, "guides": guides}


def instructions(result):
    lines = [
        "NVUNLOCKwVENTOY | GPU app mods",
        " / ".join(result["target"].values()),
        "These are optional application settings. No boot, BIOS or system changes.",
        "Back up each existing configuration first. Merge only the chosen lines.",
        "To undo, restore your backups and remove the launch options.",
        "",
    ]
    for row in result["changes"]:
        lines.append(row["key"] + "  " + (", ".join(row["applied"]) or "covered"))
        for field, winner in row["skipped"].items():
            lines.append(f"  Skipped {field}. {winner} takes priority.")
    lines.extend(["", *result["guides"]])
    return "\n".join(lines) + "\n"


def export(path, **selection):
    """Recompute from allowlisted identifiers. Never overwrite an existing profile."""
    path = Path(path)
    if path.suffix.lower() != ".zip":
        raise ValueError("Choose a new .zip file")
    result = plan(**selection)
    if not result.get("files"):
        raise ValueError("Select at least one mod")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as pack:
        for name, content in result["files"].items():
            pack.writestr(name, content)
        pack.writestr("README.txt", instructions(result))
        pack.writestr(
            "selection.json",
            json.dumps(dict(result["target"], mods=",".join(result["order"])), indent=2),
        )
    with path.open("xb") as out:
        out.write(stream.getvalue())
    return result
