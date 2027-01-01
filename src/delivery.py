"""Per-package target instructions; no installation during USB preparation."""
import json
import re
from pathlib import PurePosixPath

import mod_steps

LABELS = {
    "usb": "Keep on USB",
    "copy": "Copy to the target PC",
    "setup": "Run setup on the target PC",
}


def kind(path):
    name = PurePosixPath(path).name.lower()
    if name.endswith(".msi") or re.search(r"(?:^|[-_. ])(?:setup|installer|install)(?:[-_. ][\w.-]+)?\.exe$", name):
        return "setup"
    if name.endswith((".zip", ".7z", ".tar.gz", ".tar.xz", ".tar.zst")):
        return "archive"
    if name.endswith(".exe"):
        return "exe"
    return "file"


def rows(selection, options):
    opts = mod_steps.validate(options)
    out = []
    for key, pkg in sorted(selection["packages"].items()):
        path = pkg["file"]
        digest = pkg["sha256"]
        if (not re.fullmatch(r"[a-z0-9_-]{1,45}", key) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest)
                or not path.startswith(f"GPU-Tools/{selection['os']}/{key}/")
                or len(path.split("/")) != 5 or len(path) > 240
                or any(not re.fullmatch(r"[\w+(). @-]+", s) or s.startswith((".", " ")) or s.endswith((".", " "))
                       for s in path.split("/"))):
            raise ValueError(f"Unsafe package path or missing checksum for {key}")
        action = opts["packages"].get(key, "usb") if selection["os"] == "W" else "usb"
        form = kind(path)
        if action == "setup" and form != "setup":
            raise ValueError(f"{key} is not a recognized Windows setup. select USB or copy.")
        out.append(dict(key=key, file=path, sha256=digest.lower(), action=action, kind=form))
    return out


def summary(selection, options):
    data = rows(selection, options)
    lines = ["Setup PC · Writing files does not install packages or change the registry.",
             "Windows target · Start the selected actions manually after boot." if selection["os"] == "W"
             else "Linux target · Use files manually from the stick."]
    types = {"setup": "Installer", "archive": "Archive, extract before use",
             "exe": "Executable, check requirements first", "file": "File"}
    for row in data:
        lines.append(f"{row['key']}  ·  {types[row['kind']]}  ·  {LABELS[row['action']]}")
    if not data:
        lines.append("No package files selected.")
    if selection["session"]:
        lines.append("Configure sign-in tools separately on the target PC  ·  " + ", ".join(selection["session"]))
    return "\n".join(lines)


TARGET_PS = r"""# NVUNLOCK Studio. Explicit individual action on the Windows target.
param([string]$Key='', [switch]$WhatIf)
$ErrorActionPreference='Stop'
$rows = @(ConvertFrom-Json -InputObject '%%PACKAGES%%' | ForEach-Object { $_ })
if (!$Key) {
  $rows | Format-Table key,kind,action,file -AutoSize -Wrap
  Write-Host 'An action with -Key <Package> With -WhatIf only show.'
  return
}
$row = @($rows | Where-Object { $_.key -ceq $Key })
if ($row.Count -ne 1) { throw 'Package not in the current plan.' }
$r=$row[0]
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$src = [IO.Path]::GetFullPath((Join-Path $root $r.file))
if (!$src.StartsWith(($root.TrimEnd('\')+'\GPU-Tools\W\'),[StringComparison]::OrdinalIgnoreCase)) { throw 'Path unleading.' }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $src).Hash -ne $r.sha256) { throw 'SHA-256 ungueltig.' }
Write-Host "$Key  $($r.action)  $src"
if ($r.action -eq 'usb') {
  Write-Host 'Stay on the stick. Unpack archive first. No automatic start.'
  return
}
if ($r.action -notin @('copy','setup')) { throw 'Unknown action.' }
$folder = Join-Path $env:LOCALAPPDATA ('NVUNLOCKwVENTOY\Packages\'+$Key+'\'+$r.sha256)
$dest = Join-Path $folder ([IO.Path]::GetFileName($src))
Write-Host "Target $dest"
if ($WhatIf) { return }
[void][IO.Directory]::CreateDirectory($folder)
if (!(Test-Path -LiteralPath $dest)) { [IO.File]::Copy($src,$dest,$false) }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $dest).Hash -ne $r.sha256) { throw 'Target file modified.' }
if ($r.action -eq 'setup') {
  if ($r.kind -ne 'setup' -or [IO.Path]::GetExtension($dest) -notin @('.exe','.msi')) { throw 'No setup.' }
  if ((Read-Host 'Start this setup now? With START,') -cne 'START') { return }
  if ((Get-FileHash -Algorithm SHA256 -LiteralPath $dest).Hash -ne $r.sha256) { throw 'File modified.' }
  Start-Process -FilePath $dest -WorkingDirectory $folder -Wait
  Write-Host 'Setup ended. Check installation in the target program.'
} else { Write-Host 'Copied locally. No automatic start.' }
"""


def files(selection, options):
    plan = rows(selection, options)
    notes = [summary(selection, options), "", "Target PC · in the main folder of the stick",
             r"pwsh -NoProfile -File .\Scripts\Windows\Target-PC.ps1",
             r"pwsh -NoProfile -File .\Scripts\Windows\FirstBoot-Windows.ps1",
             "The registry file is a subset FirstBoot-Windows.ps1 Used.",
             "Linux · sudo bash Scripts/Linux/first-boot-linux.sh",
             "Run only on the intended destination and after checking the files.", ""]
    for row in plan:
        notes.append(row["file"])
        if row["action"] != "usb":
            notes.append(r"pwsh -NoProfile -File .\Scripts\Windows\Target-PC.ps1 -Key " + row["key"])
    merged, _, _ = mod_steps.overlay(options)
    if merged:
        notes.extend(["", "Merged configuration files · Manually", *merged])
    payload = json.dumps(plan if selection["os"] == "W" else [], ensure_ascii=False, separators=(",", ":"))
    return {
        "Scripts/Windows/Target-PC.ps1": TARGET_PS.replace("%%PACKAGES%%", payload.replace("'", "''")).encode("utf-8-sig"),
        "GPU-Tools/Delivery.json": json.dumps(plan, ensure_ascii=False, indent=2).encode(),
        "Target-PC.txt": ("\r\n".join(notes) + "\r\n").encode("utf-8-sig"),
        **merged,
    }
