"""Keep original ROMs separate from tools and modified files. No flashing here."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from catalog import APP_DIR, pwsh_exe
from flash_tools import TOOLS, standard, digest
from profiles import safe, write
from recovery import stage

ORIGINALS = APP_DIR / "BIOS-Library" / "Rescue"
PCI = {"NVIDIA": "10DE", "AMD": "1002"}


def register(source, vendor, pci, library=ORIGINALS):
    if vendor not in PCI or not re.fullmatch(r"[0-9A-F]{4}-[0-9A-F]{8}", pci):
        raise ValueError("Expected DEV-SUBSYS from the original board")
    if not 512 <= source.stat().st_size <= 16*1024*1024:
        raise ValueError("Unexpected ROM size")
    rom = source.read_bytes()
    offset = int.from_bytes(rom[24:26], "little")
    if (rom[:2] != b"\x55\xaa" or rom[offset:offset+4] != b"PCIR" or
        int.from_bytes(rom[offset+4:offset+6], "little") != int(PCI[vendor], 16) or
        int.from_bytes(rom[offset+6:offset+8], "little") != int(pci[:4], 16)):
        raise ValueError("ROM PCI ID mismatch or missing PCIR header")
    name = PCI[vendor] + "-" + pci
    target = safe(library, name + ".rom")
    value = hashlib.sha256(rom).hexdigest()
    stage(source, target, value)
    write(safe(library, name + ".sha256"), value.encode())


def prepare(root, library=ORIGINALS):
    tools={}
    for vendor, (_, name, _, expected) in TOOLS.items():
        try:
            exe=standard(vendor)
        except FileNotFoundError:
            continue
        stage(exe, safe(root, "BIOS/Tools/"+name), expected)
        tools[vendor]=name
    for source in sorted(library.glob("*.rom")):
        name=source.stem
        if not any(name.startswith(PCI[v]+"-") for v in tools):
            raise ValueError("Missing standard utility for "+name)
        if not re.fullmatch(r"(10DE|1002)-[0-9A-F]{4}-[0-9A-F]{8}", name):
            raise ValueError("Invalid rescue record")
        expected=safe(library,name+".sha256").read_text(encoding="ascii").strip()
        stage(safe(library,source.name),safe(root,"BIOS/Original/"+source.name),expected)
        write(safe(root,"BIOS/Original/"+name+".sha256"),expected.encode())
    write(safe(root,"BIOS/NVUNLOCK-RESCUE"), b"v1\n")
    return tools


def snapshot(base, saved):
    """Save only known recovery data before recreating a stick. Never execute its contents."""
    for folder in ("BIOS-Tools", "BIOS-Library", "BIOS", "Backup/Windows-EFI"):
        directory=safe(base, folder)
        if not directory.is_dir():
            continue
        for src in directory.rglob("*"):
            rel=src.relative_to(base)
            safe(base, rel)
            if not src.is_file() or src.suffix.lower() not in {".rom",".bin",".json",".sha256",".efi",".bcd"}:
                continue
            stage(src,safe(saved,rel),digest(src))
    for name in ("tx.ini","ventoy/ventoy.json","ventoy/ventoy_grub.cfg","Profiles/selection.json"):
        file=safe(base,name)
        if file.is_file():
            stage(file,safe(saved,"Previous/"+name),digest(file))


def restore(saved,root):
    for src in saved.rglob("*"):
        rel=src.relative_to(saved)
        if rel.parts[0] == "Previous" or not src.is_file():
            continue
        safe(saved,rel)
        stage(src,safe(root,rel),digest(src))


def export_windows_efi(dest):
    # Access the current Windows ESP via its volume GUID. Never mount or edit the ESP.
    script=r"""
$ErrorActionPreference='Stop'
$part=@(Get-Partition | Where-Object { $_.IsSystem -and $_.Type -eq 'System' })
if ($part.Count -ne 1) {throw 'Ambiguous system partition'}
$vol=$part[0] | Get-Volume
if (!$vol.Path -or $vol.FileSystem -ne 'FAT32') {throw 'Cannot read ESP'}
$src=$vol.Path.TrimEnd('\')+'\EFI\Microsoft\Boot\'
foreach ($name in 'bootmgfw.efi','bootmgr.efi','memtest.efi') {
    if ($name -ne 'bootmgfw.efi' -and ![IO.File]::Exists($src+$name)) {continue}
    $data=[IO.File]::ReadAllBytes($src+$name)
    if (!$data.Length) {throw 'Empty file'}
    [IO.File]::WriteAllBytes((Join-Path $pwd $name),$data)
}
& "$env:SystemRoot\System32\bcdedit.exe" /export (Join-Path $pwd 'Windows.bcd')
if ($LASTEXITCODE) {throw 'BCD export failed'}
"""
    dest.mkdir(parents=True,exist_ok=False)
    subprocess.run([pwsh_exe(),"-NoProfile","-NonInteractive","-Command",script],
                   cwd=dest,check=True,timeout=60)
    write(dest/"hashes.json",json.dumps({p.name:digest(p) for p in dest.iterdir()},indent=2).encode())
