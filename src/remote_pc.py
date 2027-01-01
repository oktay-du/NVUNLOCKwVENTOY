"""Explicit host selection. No network scan, stored credentials or remote shell input."""
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys

WIN = sys.platform == "win32"
HOST = r"[A-Za-z0-9][A-Za-z0-9._-]{0,252}"
DEST = rf"(?:[A-Za-z0-9_][A-Za-z0-9_.-]{{0,62}}@)?{HOST}"
WINDOWS_QUERY = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$cards=@(Get-CimInstance Win32_VideoController|Select-Object Name,DriverVersion,VideoProcessor)
$disks=@(Get-Disk|Select-Object Number,FriendlyName,BusType,Size,IsBoot,IsSystem,IsOffline,IsReadOnly,PartitionStyle)
$parts=@(Get-Partition|Select-Object DiskNumber,PartitionNumber,DriveLetter,Size,Type,IsBoot,IsSystem)
@{gpus=$cards;disks=$disks;partitions=$parts}|ConvertTo-Json -Depth 4 -Compress
"""
LINUX_QUERY = r"""
set -e
lsblk -bJ -o NAME,TYPE,TRAN,SIZE,FSTYPE,MOUNTPOINT,RO,MODEL
echo NV_GPU_LIST
if command -v lspci >/dev/null; then lspci -Dnn | grep -Ei 'VGA|3D controller|Display controller' || true; fi
for card in /sys/class/drm/card[0-9]*/device; do
    [ -r "$card/vendor" ] || continue
    printf '%s ' "$(basename "$(readlink -f "$card")")"
    for item in vendor device subsystem_vendor subsystem_device mem_info_vram_total vbios_version; do
        if [ -r "$card/$item" ]; then printf '%s=%s ' "$item" "$(cat "$card/$item")"; fi
    done
    for sensor in "$card"/hwmon/hwmon*/temp1_input "$card"/hwmon/hwmon*/power1_average; do
        if [ -r "$sensor" ]; then printf '%s=%s ' "$(basename "$sensor")" "$(cat "$sensor")"; fi
    done
    echo
done
"""


def system(name):
    if WIN:
        return str(Path(os.environ["SystemRoot"]) / "System32" / name)
    return "/usr/bin/" + name


def config(fleet):
    return Path.home() / (".mining-suite/ssh.conf" if fleet else ".ssh/config")


def hosts(fleet=False):
    path = config(fleet)
    names = set()
    if path.is_file():
        with path.open(encoding="utf-8-sig", errors="replace") as f:
            for line in f.read(256000).splitlines():
                fields = line.partition("#")[0].split()
                if fields and fields[0].lower() == "host":
                    names.update(n for n in fields[1:] if re.fullmatch(HOST, n))
    return sorted(names)


def neighbors():
    args = [system("arp.exe"), "-a"] if WIN else ["/usr/sbin/ip", "-4", "neigh", "show"]
    data = subprocess.run(args, capture_output=True, timeout=4, check=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    result = set()
    for line in data.decode(errors="replace").splitlines():
        match = re.match(r"^\s*([\d.]+)\s+", line)
        if match:
            address = ipaddress.IPv4Address(match[1])
            if address.is_private and not (address.is_loopback or address.is_link_local
                                            or address.is_reserved or address.is_unspecified):
                result.add(str(address))
    return sorted(result)


def ssh(host, fleet=False, enroll=False, interactive=False):
    if not re.fullmatch(DEST, host):
        raise ValueError("Use an SSH alias or user@hostname")
    args = [system("OpenSSH/ssh.exe" if WIN else "ssh"), "-t" if interactive else "-T",
            "-o", "ForwardAgent=no", "-o", "ClearAllForwardings=yes",
            "-o", "PermitLocalCommand=no", "-o", "ConnectTimeout=8",
            "-o", "StrictHostKeyChecking=" + ("ask" if enroll else "yes"),
            "-o", "BatchMode=" + ("no" if enroll or interactive else "yes")]
    if fleet:
        if host.split("@")[-1] not in hosts(True):
            raise ValueError("Choose an existing Mining Fleet SSH alias")
        args.extend(["-F", str(config(True))])
    return [*args, host]


def endpoint(host, platform, fleet=False, service=False):
    if platform not in ("Windows", "Linux"):
        raise ValueError("Choose Windows or Linux")
    client = "nvunlock-cli.exe" if platform == "Windows" else "nvunlock"
    return [*ssh(host, fleet), client, "mcp" if service else "diagnose"]


def manage_command(host, platform, fleet=False, action=None, persist=False, selection=None, mode="fill"):
    from headless import ACTIONS
    if platform not in ("Windows", "Linux") or (action is not None and action not in ACTIONS):
        raise ValueError("Use a fixed maintenance action and platform")
    if persist and (platform != "Linux" or action):
        raise ValueError("Persistent sessions require the Linux main menu and tmux")
    target = ["nvunlock-cli.exe" if platform == "Windows" else "nvunlock","manage"]
    if action:
        target += ["--action",action]
    if selection is not None:
        from library_plan import parse,MODES
        if action!="install" or mode not in MODES:
            raise ValueError("Use the interactive install action")
        parse(selection)
        target+=["--selection",selection,"--mode",mode]
    if persist:
        target = ["tmux","new-session","-A","-s","nvunlock-maintenance",*target]
    return [*ssh(host,fleet,interactive=True),*target]


def inspect(host, platform, fleet=False, diagnose=False):
    if diagnose:
        if platform != "Windows":
            raise ValueError("SSDiag requires the Windows CLI on the target")
        cmd, script = endpoint(host, platform, fleet), ""
    elif platform == "Windows":
        cmd = [*ssh(host, fleet), "powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "-"]
        script = WINDOWS_QUERY
    elif platform == "Linux":
        cmd, script = [*ssh(host, fleet), "sh", "-s"], LINUX_QUERY
    else:
        raise ValueError("Choose Windows or Linux")
    proc = subprocess.run(cmd, input=script.encode(), capture_output=True, timeout=60,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proc.returncode or len(proc.stdout) > 1048576:
        raise ValueError("SSH request failed. Verify the host key, login, target OS and installed tools.")
    data = proc.stdout.decode("utf8", errors="replace")
    if platform == "Linux":
        data, sep, cards = data.partition("NV_GPU_LIST")
        if not sep:
            raise ValueError("Incomplete Linux inventory")
    body = json.loads(data)
    if not isinstance(body, dict):
        raise ValueError("Unexpected inventory")
    if platform == "Linux":
        body["gpus"] = cards.strip().splitlines()
    return {"target": host, "platform": platform, "read_only": True, "observations":body}
