"""Fixed tutorial operations. No commands, URLs or arguments are loaded from web pages."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import headless as op
import profiles

COMMANDS = {
    "intel-top": ["intel_gpu_top", "-L"],
    "operator": ["kubectl", "get", "deviceconfigs.amd.com", "-o", "name"],
    "cuda": ["nvcc", "--version"],
    "persistence": ["systemctl", "is-active", "nvidia-persistenced"],
    "mig": ["nvidia-smi", "-L"],
    "xid": ["journalctl", "-k", "-b", "--no-pager", "--grep=NVRM: Xid"],
    "device-query": ["deviceQuery"],
    "vaapi": ["vainfo"],
    "vulkan": ["vulkaninfo", "--summary"],
    "opencl": ["clinfo", "-l"],
    "rocm": ["rocminfo"],
    "amd-smi": ["rocm-smi", "--showproductname", "--showuse"],
    "monitors": ["xrandr", "--query"],
    "fwupd": ["fwupdmgr", "get-devices"],
    "llama": ["llama-cli", "--list-devices"],
    "sycl": ["sycl-ls"],
    "device-libs": ["dpkg-query", "-L", "rocm-device-libs-17"],
    "smi": [
        "nvidia-smi",
        "--query-gpu=name,driver_version,memory.total,utilization.gpu,temperature.gpu",
        "--format=csv",
    ],
    "health": ["nvidia-smi", "-q", "-d", "CLOCK,POWER,ECC,PAGE_RETIREMENT"],
}
PROBES = {
    "driver",
    "render",
    "amd-state",
    "iommu",
    "hybrid",
    "nvidia-kms",
    "egpu",
    "wayland",
    "jetson",
}
PYTHON = {
    "tensor": (
        "torch",
        "import torch; device='cuda'; print(torch.ones(1,device=device).add(1).item()); assert torch.cuda.is_available()",
    ),
    "hip-tensor": (
        None,
        "import torch; assert torch.version.hip and torch.cuda.is_available(); print(torch.ones(1,device='cuda').add(1).item())",
    ),
    "nvml": (
        "nvidia-ml-py",
        "import pynvml as n; n.nvmlInit(); count=n.nvmlDeviceGetCount(); print(count); n.nvmlShutdown(); assert count>0",
    ),
    "quark": ("amd-quark", "import importlib.metadata as m; print(m.version('amd-quark'))"),
}


def capture(cmd, folder, *, env=None, timeout=90):
    exe = shutil.which(str(cmd[0]))
    if not exe:
        raise ValueError("Install or expose the required executable on PATH: " + str(cmd[0]))
    result = subprocess.run(
        [exe, *cmd[1:]],
        cwd=folder,
        capture_output=True,
        timeout=timeout,
        env=env,
        stdin=subprocess.DEVNULL,
    )
    text = (result.stdout + b"\n" + result.stderr)[: 2**20].decode("utf-8", "replace").strip()
    if result.returncode:
        raise RuntimeError(
            Path(exe).name + " returned " + str(result.returncode) + " " + op.clean(text[-500:])
        )
    return text


def video_args(key, output, node=None):
    encoder = {
        "nv-115": "h264_nvenc",
        "amd-115": "h264_vaapi",
        "amd-116": "h264_amf",
        "intel-078": "h264_vaapi",
        "intel-079": "h264_qsv",
    }[key]
    args = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-n"]
    if encoder == "h264_vaapi":
        if not node or not re.fullmatch(r"/dev/dri/renderD[0-9]+", node):
            raise ValueError("Select a matching VA-API render node")
        args += ["-vaapi_device", node]
    args += ["-f", "lavfi", "-i", "testsrc2=size=320x240:rate=8", "-frames:v", "8"]
    if node:
        args += ["-vf", "format=nv12,hwupload"]
    return [*args, "-c:v", encoder, "-f", "h264", str(output)]


def read(path):
    try:
        return path.read_text(encoding="utf-8").strip()[:4000]
    except (OSError, UnicodeError):
        return ""


def graphics(card, base=Path("/sys/bus/pci/devices")):
    result = []
    raw = card[0]
    vendor, device = raw.split(":") if ":" in raw else ("10DE", raw)
    for d in base.iterdir():
        if not read(d / "class").startswith("0x03"):
            continue

        def pci(name, d=d):
            return read(d / name).upper().removeprefix("0X")

        if (pci("vendor"), pci("device")) != (vendor, device):
            continue
        if card[1] != "Unknown" and pci("subsystem_device") + pci("subsystem_vendor") != card[1]:
            continue
        driver = (d / "driver").resolve().name if (d / "driver").exists() else ""
        group = d / "iommu_group"
        row = {
            "address": d.name,
            "driver": driver,
            "driver_version": read(d / "driver/module/version"),
            "drm": sorted(x.name for x in (d / "drm").glob("*")),
            "iommu_group": group.resolve().name if group.exists() else None,
            "members": sorted(x.name for x in (group / "devices").glob("*")),
            "attributes": {},
        }
        for pattern in [
            "current_link_speed",
            "current_link_width",
            "power/runtime_status",
            "sriov_totalvfs",
            "sriov_numvfs",
            "pp_dpm_sclk",
            "pp_dpm_mclk",
            "hwmon/hwmon*/temp*_input",
            "hwmon/hwmon*/power*_average",
            "hwmon/hwmon*/fan*_input",
            "drm/card*/gt_*freq_mhz",
            "tile*/gt*/freq*/cur_freq",
        ]:
            for attr in d.glob(pattern):
                value = read(attr)
                if value:
                    row["attributes"][str(attr.relative_to(d))] = value
        result.append(row)
    if not result:
        raise ValueError("No matching display device in sysfs")
    return result


def report(action, card, folder):
    result = {"devices": graphics(card)}
    if action in ("nvidia-kms", "wayland"):
        result["parameters"] = {
            s: read(Path("/sys/module") / s)
            for s in (
                "nvidia_drm/parameters/modeset",
                "nvidia_drm/parameters/fbdev",
                "nvidia/parameters/NVreg_PreserveVideoMemoryAllocations",
            )
        }
        result["session"] = {key: bool(os.getenv(key)) for key in ("WAYLAND_DISPLAY", "DISPLAY")}
    if action == "hybrid":
        result["services"] = capture(
            [
                "systemctl",
                "list-units",
                "--all",
                "--no-pager",
                "--no-legend",
                "switcheroo-control.service",
                "supergfxd.service",
                "optimus-manager.service",
                "bumblebeed.service",
                "system76-power.service",
            ],
            folder,
        )
    if action == "jetson":
        result["l4t"] = read(Path("/etc/nv_tegra_release"))
        if not result["l4t"]:
            raise ValueError("No Jetson L4T release detected")
        result["packages"] = capture(
            ["dpkg-query", "-W", "nvidia-jetpack*", "nvidia-l4t-core"], folder
        )
    return result


def compute(action, key, folder, job):
    name, code = PYTHON[action]
    if key == "intel-070":
        name = "torch-xpu"
        code = "import torch; assert torch.xpu.is_available(); print(torch.ones(1,device='xpu').add(1).item())"
    if name:
        path = job / ("python-" + name) / ("Scripts/python.exe" if op.WIN else "bin/python")
        if not path.is_file():
            # Steps-only runs may target the active external Python environment.
            path = "python.exe" if op.WIN else "python3"
    else:
        path = "python.exe" if op.WIN else "python3"
    return capture([str(path), "-I", "-c", code], folder, timeout=120)


def gpu_env(action, folder):
    output = capture(["nvidia-smi", "--query-gpu=uuid,name", "--format=csv,noheader"], folder)
    selected = op.pick("Compute device for this configuration", output.splitlines())
    uuid = selected.partition(",")[0].strip()
    if not re.fullmatch("GPU-[a-fA-F0-9-]{36}", uuid):
        raise ValueError("Invalid compute device UUID")
    if action == "cuda-env":
        profiles.write(folder / "cuda.env", f"CUDA_VISIBLE_DEVICES={uuid}\n".encode())
    else:
        config = {
            "services": {
                "gpu-app": {
                    "deploy": {
                        "resources": {
                            "reservations": {
                                "devices": [
                                    {
                                        "driver": "nvidia",
                                        "device_ids": [uuid],
                                        "capabilities": ["gpu"],
                                    }
                                ]
                            }
                        }
                    }
                }
            }
        }
        profiles.write(folder / "compose.gpu.json", json.dumps(config, indent=2).encode())
    return {"uuid": uuid, "application": "Use with the selected project only"}


def execute(step, card, folder, job):
    key, action = step["value"], step["action"]
    if (action in PROBES or action == "intel-state") and not op.WIN:
        data = report(action, card, folder)
    elif action == "adapter" or action in PROBES:
        data = {"adapter": card}
        if op.WIN:
            import catalog

            data["controllers"] = capture(
                [
                    catalog.pwsh_exe(),
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,Status,ConfigManagerErrorCode | ConvertTo-Json",
                ],
                folder,
            )
        else:
            data["devices"] = graphics(card)
    elif action == "bar":
        if op.WIN:
            from catalog import pwsh_exe

            data = capture(
                [
                    pwsh_exe(),
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    "Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,PNPDeviceID | ConvertTo-Json",
                ],
                folder,
            )
        else:
            data = capture(["lspci", "-v", "-d", "::0300"], folder)
    elif action in PYTHON:
        data = compute(action, key, folder, job)
    elif action in ("cuda-env", "docker"):
        data = gpu_env(action, folder)
    elif action == "frigate":
        profiles.write(folder / "frigate-nvidia.yml", b"ffmpeg:\n  hwaccel_args: preset-nvidia\n")
        data = "Frigate configuration fragment created"
    elif action == "offload":
        env = dict(os.environ)
        if key == "nv-052":
            env.update(__NV_PRIME_RENDER_OFFLOAD="1", __GLX_VENDOR_LIBRARY_NAME="nvidia")
        else:
            env.update(DRI_PRIME="1")
        data = capture(["glxinfo", "-B"], folder, env=env)
        if "OpenGL renderer" not in data or (key == "nv-052" and "NVIDIA" not in data):
            raise ValueError("No matching OpenGL renderer reported")
    elif action == "codecs":
        data = {
            k: capture(["ffmpeg", "-hide_banner", "-" + k], folder)
            for k in ("encoders", "decoders")
        }
    elif action == "steam":
        devices = graphics(card)
        if key.startswith("nv-"):
            line = "__NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia %command%"
        else:
            addresses = [d["address"] for d in devices]
            address = (
                addresses[0] if len(addresses) == 1 else op.pick("Steam render adapter", addresses)
            )
            if not re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]", address):
                raise ValueError("Invalid PCI device")
            line = "DRI_PRIME=pci-" + re.sub("[:.]", "_", address) + " %command%"
        profiles.write(folder / "launch-options.txt", (line + "\n").encode())
        data = {"launch_options": line}
    elif action in ("encode", "media-test"):
        if action == "media-test":
            key = {
                "nv": "nv-115",
                "amd": "amd-116" if op.WIN else "amd-115",
                "intel": "intel-079" if op.WIN else "intel-078",
            }[key.partition("-")[0]]
        node = None
        if key in ("amd-115", "intel-078"):
            nodes = [
                "/dev/dri/" + n for d in graphics(card) for n in d["drm"] if n.startswith("renderD")
            ]
            node = op.pick("VA-API render device", nodes) if len(nodes) != 1 else nodes[0]
        output = folder / "test.h264"
        capture(video_args(key, output, node), folder)
        data = {
            "test": "8 synthetic frames",
            "sha256": op.file_hash(output),
            "size": output.stat().st_size,
        }
    elif action == "blender":
        device = "HIP" if key == "amd-184" else "ONEAPI"
        capture(
            [
                "blender",
                "--background",
                "--factory-startup",
                "--disable-autoexec",
                "-E",
                "CYCLES",
                "--python-expr",
                "import bpy; s=bpy.context.scene; s.render.resolution_percentage=10; s.cycles.samples=1",
                "-o",
                str(folder / "render-####"),
                "-F",
                "PNG",
                "-f",
                "1",
                "--",
                "--cycles-device",
                device,
            ],
            folder,
            timeout=240,
        )
        data = {"image": op.file_hash(folder / "render-0001.png", 64 * 1024**2)}
    elif action == "backup":
        import headless_bios as bios

        op.require_admin()
        board = bios.board([card])
        if board != bios.identity():
            raise ValueError("Ambiguous target")
        path, digest = bios.utility(bios.PCI[board[:4]])
        data = {"original": bios.backup(folder, board, path, digest, "original.rom")}
    elif action in COMMANDS:
        cmd = COMMANDS[action]
        if key == "nv-136":
            cmd = ["wsl.exe", "--exec", "nvidia-smi", "-L"]
        data = capture(cmd, folder)
        if action == "cuda":
            data += "\n" + capture(COMMANDS["smi"], folder)
        if action == "rocm" and not re.search(r"(?i)gfx[0-9]+", data):
            raise ValueError("No GPU agent detected by ROCm")
        if action == "device-libs" and ".bc" not in data:
            raise ValueError("No ROCm bitcode libraries detected")
        if action == "device-query" and "PASS" not in data:
            raise ValueError("CUDA deviceQuery did not pass")
        if action == "xid" and not data:
            data = "No readable Xid messages"
    else:
        raise ValueError("Unknown tutorial operation")
    path = folder / "result.json"
    profiles.write(path, json.dumps({"entry": key, "result": data}, indent=2).encode())
    print("Result", path, op.clean(data)[:500])
    return str(path)
