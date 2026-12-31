"""BIOS mod + Driver-Mod + Mod-overview (2026-12-31).

- Main menu buttons BIOS Mod / Driver Mod, usable without USB creation.
- Read BIOS/Modifications/Flashing in the running OS; Flash only with
  Existing original backup and double verification (UI).
- Library: All BIOS (Original+gemoddet+Firmware) All GPUs in
  Hardware folders (For example, RTX-2080-Ti, RX-580), Import of other PC.
- When USB is created, the entire library + Driver generation on
  Each stick is copied (BIOS-Tools\\<Hardware>\\..., Driver-Mod\\...),
  Even if before, "Now copying" was chosen (Copy again).
- Overview: Windows Boot/OS, Linux Boot/OS, selectable.
"""
import hashlib, json, re, shutil
from pathlib import Path

KINDS = ("Original", "Modded", "Firmware")
BOOT_KEYS = {"unlocker_pass1","unlocker_pass2","zagitta",
             "alt_unlocker","nvstraps_rebar","rebar_uefi","ssdiag_verify"}
from catalog import APP_DIR
DEFAULT_LIBRARY = APP_DIR / "BIOS-Library"

def hardware_folder(name):
    s = re.sub(r"[^A-Za-z0-9]+", "-", str(name).strip()).strip("-")
    return s or "Unknown GPU"

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
    return h.hexdigest()

def library_paths(library=DEFAULT_LIBRARY):
    library = Path(library)
    return {"root": library, "bios": library / "BIOS-Tools",
            "driver": library / "Driver-Mod"}

def import_bios(src, hardware, kind="Original", library=DEFAULT_LIBRARY):
    """BIOS/Import firmware from this or other PC into hardware folder."""
    if kind not in KINDS: raise ValueError("kind: Original/Modded/Firmware")
    src = Path(src)
    if not src.is_file(): raise FileNotFoundError(src)
    dst_dir = library_paths(library)["bios"] / hardware_folder(hardware) / kind
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / src.name
    if not src.stat().st_size: raise ValueError("Empty BIOS file")
    if dst.exists() and sha256(src) != sha256(dst):
        raise FileExistsError("Backup name in use. Use a unique hardware name.")
    if not dst.exists():
        from recovery import stage
        stage(src, dst, sha256(src))
    meta = {"hardware": hardware, "kind": kind, "file": src.name,
            "sha256": sha256(dst), "bytes": dst.stat().st_size}
    (dst_dir / (src.name + ".json")).write_text(
        json.dumps(meta, indent=2), encoding="utf-8")
    return dst, meta

def collect_library(library=DEFAULT_LIBRARY):
    """All files of all GPUs (Original+Modded+Firmware+Driver)."""
    out = []
    for base in library_paths(library).values():
        if base == Path(library) or not base.is_dir(): continue
        for p in sorted(base.rglob("*")):
            if p.is_file(): out.append(p)
    return out

def copy_library_to_usb(usb_root, library=DEFAULT_LIBRARY, progress=None):
    """Copy entire library on stick; Recall again when recreated."""
    usb_root = Path(usb_root); copied = []
    from profiles import safe,write
    from recovery import stage
    usb_root.mkdir(parents=True,exist_ok=True)
    sources=collect_library(library)
    records=[]
    for src in sources:
        src=Path(src)
        rel=src.relative_to(library).as_posix()
        safe(Path(library),rel)
        target=safe(usb_root,rel)
        expected=sha256(src)
        if target.exists() and sha256(target)!=expected:
            if "Original" in src.parts:
                raise FileExistsError("USB original differs: "+rel)
            rel=target.with_name(expected+"-"+target.name).relative_to(usb_root).as_posix()
            target=safe(usb_root,rel)
        stage(src,target,expected)
        copied.append(target)
        records.append({"path":rel,"sha256":expected})
        if progress:progress(int(100*len(copied)/max(1,len(sources))),f"Library {len(copied)}/{len(sources)}: {src.name}")
    manifest=safe(usb_root,"BIOS-Tools/manifest.json")
    if manifest.exists():
        for old in json.loads(manifest.read_bytes()):
            if old["path"].replace(chr(92),"/") not in {entry["path"] for entry in records}:
                records.append(old)
    write(manifest,json.dumps(records,indent=2).encode())
    return copied

# --- Reading BIOS / Modifications / Flashes (Orders, execution only UI) ---
def bios_commands(vendor, hardware, library=DEFAULT_LIBRARY):
    hw = hardware_folder(hardware)
    orig = library_paths(library)["bios"] / hw / "Original" / f"{hw}-original.rom"
    mod = library_paths(library)["bios"] / hw / "Modded" / f"{hw}-modded.rom"
    v = vendor.lower()
    if v.startswith("nvidia"):
        return {"read": f'nvflash64 --save "{orig}"',
                "modify": "Vix Editor / NiBiTor: Open the original, save as a modded, never overwrite the original",
                "flash": f'nvflash64 "{mod}"', "backup": str(orig), "modded": str(mod)}
    if v.startswith("amd"):
        return {"read": f'atiflash -s 0 "{orig}"',
                "modify": "Red BIOS Editor / MorePowerTool: Open the original, save as a modded",
                "flash": f'atiflash -p 0 "{mod}"', "backup": str(orig), "modded": str(mod)}
    return {"read": "Intel: BIOS by Manufacturer Tool / Read and import UEFITool",
            "modify": "UEFITool: Analyze original, save modded separately",
            "flash": "Intel flash only with manufacturer tool, not a generic command",
            "backup": str(orig), "modded": str(mod)}

def flash_allowed(backup, modded, confirmations):
    """Flash-Gate: Original-Backup + Modded Existing + 2 Confirmations."""
    return (Path(backup).is_file() and Path(modded).is_file()
            and int(confirmations) >= 2)

# --- NVIDIA driver generation (NVCleanstall-Preset) ---
DRIVER_PRESET = {
    "telemetry_off": True, "nvidia_container": True,  # NOT from containers
    "msi_mode": True, "hd_audio_keep_alive": True,
    "clean_install": True,
    "nvenc_patch": False,  # only separate test installation, not online drivers
}

def generate_driver(hardware, version="", library=DEFAULT_LIBRARY, preset=None):
    hw = hardware_folder(hardware)
    dst = library_paths(library)["driver"] / hw
    dst.mkdir(parents=True, exist_ok=True)
    data = dict(DRIVER_PRESET); data.update(preset or {})
    data.update(hardware=hardware, driver_version=version or "current")
    (dst / "nvcleanstall-preset.json").write_text(
        json.dumps(data, indent=2), encoding="utf-8")
    (dst / "README-Driver.md").write_text(
        f"# NVIDIA drivers {hardware} {data['driver_version']}\n"
        "NVCleanstall preset with telemetry disabled, NVIDIA Container enabled, "
        "MSI mode enabled, HD Audio keep-alive enabled, "
        "NVENC patch not in the online driver.\n",
        encoding="utf-8")
    return dst, data

# --- Decisions: Install now / Only USB; Copies / Re-writing ---
def install_decision(answer):
    """yes=Install now, no=Only on USB, cancel=cancel."""
    return {True: "install_now", False: "usb_only", None: "cancel"}[answer]

def copy_decision(answer):
    """yes=Copy now, no=copy when resetting USB, cancel=cancel.
    In both cases is copied again when USB is created."""
    return {True: "copy_now_and_on_rebuild",
            False: "copy_on_rebuild", None: "cancel"}[answer]

# --- Overview of Windows/Linux Boot vs OS ---
def overview(enabled, options):
    """enabled: dict key->bool; options: settings_model.OPTIONS."""
    out = {"windows_boot": [], "windows_os": [],
           "linux_boot": [], "linux_os": []}
    for opt in options:
        if not enabled.get(opt["key"]): continue
        phase = "boot" if opt["key"] in BOOT_KEYS else "os"
        scope = opt.get("os_scope", "universal")
        if scope in ("windows", "universal", "windows+linux"):
            out[f"windows_{phase}"].append(opt["label"])
        if scope in ("linux", "universal", "windows+linux"):
            out[f"linux_{phase}"].append(opt["label"])
    return out

def overview_text(enabled, options):
    o = overview(enabled, options)
    def block(title, boot, os_):
        return (f"{title}:\n  Boot: " + (", ".join(boot) or "-") +
                f"\n  In the OS: " + (", ".join(os_) or "-"))
    return (block("Windows", o["windows_boot"], o["windows_os"]) + "\n\n" +
            block("Linux", o["linux_boot"], o["linux_os"]) +
            "\n\nAlle Mods are selectable in Tab 4 (ACTIVE = an).")
