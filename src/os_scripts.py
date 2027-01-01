"""OS changes as scripts on the USB stick (First boot on the target PC).

Windows changes (Registry) Do not run on Linux and vice versa.
This is why they always come as files on the stick:
  Scripts/Windows/FirstBoot-Windows.ps1  (Execution as admin)
  Scripts/Windows/Registry-Mods.reg      (Double Click, Admin)
  Scripts/Linux/first-boot-linux.sh      (sudo bash ...)
Writing creates files. Local actions are a separate menu item.
"""
from pathlib import Path

import mod_steps
import settings_model as sm


def windows_reg(state, options=None):
    """Only real, concrete value names. Dynamic adapter addresses stay in PowerShell."""
    lines = ["Windows Registry Editor Version 5.00", "", "; Subset: complete selection via FirstBoot-Windows.ps1"]
    for _, slot, name in mod_steps.registry(state, options)[0]:
        key = mod_steps.OPS[slot][0]
        _, path, _, value_type, value = next(r for r in sm.REGISTRY_PLAN if r[0] == key)
        if slot in ("Rtd3", "RebarCheck"):
            lines.append("; " + slot + " Only from PowerShell")
            continue
        path = path.split(" (+")[0]
        if slot.startswith("Mmcss.") and slot != "Mmcss.1":
            path += r"\Tasks\Games"
            value = {"Mmcss.2": "High", "Mmcss.3": 2, "Mmcss.4": 0}[slot]
        if slot.startswith("Sharpen."):
            if slot == "Sharpen.2":
                path = path[:-3] + r"Parameters\FTS"
            name = "EnableGR535"
        path = path.replace("HKLM\\", "HKEY_LOCAL_MACHINE\\").replace("HKCU\\", "HKEY_CURRENT_USER\\")
        data = f"dword:{value:08x}" if type(value) is int else f'"{value}"'
        lines.extend(["", f"[{path}]", f'"{name}"={data}'])
    return "\r\n".join(lines) + "\r\n"


def windows_ps1(state, options=None):
    keys = mod_steps.tokens(state, options)
    if not keys:
        return "Write-Host 'No registry steps selected.'\n"
    lines = ["# NVUNLOCKwVENTOY · Start only on the target PC",
             "$ErrorActionPreference='Stop'",
             "$sh=(Get-Command pwsh -ErrorAction SilentlyContinue).Source",
             "if(-not $sh){$sh=(Get-Process -Id $PID).Path; Write-Host 'WARNING: pwsh unavailable, using Windows PowerShell 5.1.'}",
             "$apply=Join-Path $PSScriptRoot 'Apply-RegistryMods.ps1'",
             "if(!(Test-Path -LiteralPath $apply -PathType Leaf)){throw 'Apply-RegistryMods.ps1 is missing'}",
             "Write-Host 'Selection for this Windows PC: " + ", ".join(keys) + "'"]
    risky = any(k.split(".")[0] in mod_steps.RISK for k in keys)
    if risky:
        lines.append("if((Read-Host 'Active risky values') -cne 'RISK'){return}")
    lines.append("& $sh -NoProfile -File $apply -Only '" + ",".join(keys) + "'" + (" -RiskyConfirmed" if risky else ""))
    lines.append("if($LASTEXITCODE -ne 0){throw 'Registry steps failed'}")
    lines.append("Read-Host 'Press Enter to close' | Out-Null")
    return "\n".join(lines) + "\n"


def linux_sh(state):
    en = state["enabled"]
    lines = ["#!/usr/bin/env bash",
             "# NVUNLOCKwVENTOY FirstBoot Linux - execute with sudo:",
             "#   sudo bash first-boot-linux.sh",
             "set -e",
             'if [ "$(id -u)" -ne 0 ]; then echo "Please start with sudo."; exit 1; fi']
    if en.get("zagitta_linux"):
        lines += ["# Zagitta gpu-unlock (Linux kernel module) Activation:",
                  "modprobe gpu_unlock || echo 'gpu_unlock module missing - install it first (See Mods folder)'"]
    if en.get("nvidia_patch"):
        lines += ["# keylase nvidia-patch (NVENC) - Work installation only:",
                  "echo 'nvidia-patch manually in the Mods folder: bash patch.sh'"]
    lines += ["# Linux tools on the stick: Programs/Linux (LACT, MangoHud, vkBasalt)",
              "echo 'Windows Registry mods don’t run here, they are under scripts/Windows.'"]
    return "\n".join(lines) + "\n"


def script_files(state, options=None):
    files = {
        "Scripts/Windows/FirstBoot-Windows.ps1": windows_ps1(state, options).encode("utf-8-sig"),
        "Scripts/Windows/Registry-Mods.reg": windows_reg(state, options).encode("utf-16"),
        "Scripts/Linux/first-boot-linux.sh": linux_sh(state).encode(),
    }
    for name in ("Fix-PowerShell7.ps1", "Apply-RegistryMods.ps1"):
        src = Path(__file__).with_name(name)
        if src.is_file():
            files["Scripts/Windows/" + name] = src.read_bytes()
    return files


def write_to_usb(base, state, options=None):
    from profiles import safe, write
    out = []
    for rel, data in script_files(state, options).items():
        path = safe(Path(base), rel)
        write(path, data)
        out.append(str(path))
    return out
