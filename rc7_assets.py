"""Pinned loader and diagnostic assets. No firmware or driver changes by the installer."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import hashlib
import re
import shutil
import subprocess
import urllib.request
from catalog import APP_DIR, pwsh_exe

VERSION = "2.3.0-rc7"
BASE = "https://github.com/physicsdolphin/nv-uefi-unlocker/releases/download/v" + VERSION + "/"
ZIP = "nv-uefi-unlocker-v" + VERSION + ".zip"
ZIP_SHA = "679641cc7588193a4f94a2cd80376ba98eb647175a001bbf61603a84e44ecc5f"
DIAG = "ssdiag-x86_64-windows-0.9.14.exe"
DIAG_SHA = "28173cceedc35a68b2794d0096aad07b82b058e2dc90e999d8de49c0429a7c0c"
EFI_SHA = "c1530ce3368bf8eaeed102b04a52ae08f01097d2f79943904ad3bbeed1af3f47"
MAKER_SHA = "f16437dc3e75608b4d90ef53717cbe7bba30b6403efd2364e8493a999448431c"
DIRECT = "EFI/BOOT/BOOTX64.EFI"
VENTOY = "EFI/NVUNLOCK/BOOTX64.EFI"
WINDOWS = r"\EFI\Microsoft\Boot\bootmgfw.efi"


def sha(data):
    return hashlib.sha256(data).hexdigest()


# SHA-256 of EFI/BOOT/BOOTX64.EFI from the upstream GitHub release ZIPs.
# Each archive was checked against the asset digest before reading its loader.
LEGACY = {
    "2fae1de296e2893abf3449875ff8a752cf6bb6e105afe693b906d12f354a67af": "2.3.0-rc6",
    "67fb9bec0985f20994f1c3d9cb2b74237523416db57f1e443d6e430b4bc7f670": "2.3.0-rc5",
    "25708038dfc9acf7d6749aded1b5d83ff67f85182963934be83392a16e3571ad": "2.3.0-rc4",
    "2cd5827ee9c2c30f89b2470f38858fd11a3157f5076c88d51907b7ffdb1961b0": "2.3.0-rc3",
    "15860dc9cb56b15c27bf1056ddb9f023a9d9e10bde961cc02af32f7e95d20813": "2.3.0-rc2",
    "201b0d53aa57d4eea024749bfec3ff7769a4aea5c0dccb980f456249fba60bde": "2.3.0-rc1",
    "3aa2b2c36b2bcc51af8053718df68d5c696b4e7dcad472bd661d72e83deba976": "2.2.1",
    "a47e920ba5ef8bd940846f27d5adb34fc515aaead41edcd615048308ce3cd343": "2.2.0"
}


def loader_version(data):
    digest=sha(data)
    return VERSION if digest==EFI_SHA else LEGACY.get(digest,"")


def installed(path):
    if not path.is_file() or path.stat().st_size>4*1024**2 or path.is_symlink():
        return ""
    return loader_version(path.read_bytes())


def needs_stage(folder,cfg):
    from profiles import safe
    loader=safe(folder,VENTOY)
    if not loader.exists():loader=safe(folder,DIRECT)
    if loader.exists() and not installed(loader):
        raise ValueError("Unknown EFI file on P3. Check separately first.")
    if installed(loader)!=VERSION:return True
    for prefix in ("fwimage","fwsignature","booter_load","gsp_boot","gsp_boot_desc"):
        path=safe(folder,prefix+"_"+cfg["route"]+".bin")
        if not path.is_file() or not path.stat().st_size:return True
    return not verified(safe(folder,"ssdiag.exe"),DIAG_SHA)


def verified(path, digest, limit=8*1024**2):
    if not path.is_file() or path.stat().st_size > limit or path.is_symlink():
        return False
    return sha(path.read_bytes()) == digest


def asset(name, folder=APP_DIR):
    from profiles import safe, write
    digest = {ZIP:ZIP_SHA, DIAG:DIAG_SHA}[name]
    target = safe(folder, "UnlockerInstaller/"+name)
    if target.exists():
        if not verified(target, digest):
            raise ValueError("Wrong checksum in the cache: " + name)
        return target
    with urllib.request.urlopen(BASE+name, timeout=45) as response:
        data = response.read(8*1024**2)
    if sha(data) != digest:
        raise ValueError("Download checksum is not correct: " + name)
    write(target, data)
    return target


def stage(family, folder=APP_DIR):
    if family not in ("16","20","30","40"):
        raise ValueError("GPU family not supported.")
    if shutil.disk_usage(folder).free < 512*1024**2:
        raise ValueError("Locally keep at least 512 MiB free for preparation.")
    archive = asset(ZIP, folder).read_bytes()
    if sha(archive) != ZIP_SHA:
        raise ValueError("Modified archive.")
    import io
    with TemporaryDirectory(prefix="rc7-", dir=folder) as tmp:
        work = Path(tmp)
        with ZipFile(io.BytesIO(archive)) as z:
            for key in (DIRECT, "assets-x86_64-windows.exe", "make-usbroot.ps1"):
                z.extract(key, tmp)
        maker = work / "make-usbroot.ps1"
        if not verified(maker, MAKER_SHA):
            raise ValueError("Unknown start script.")
        out = work / "layout"
        run = subprocess.run([pwsh_exe(), "-NoProfile", "-NonInteractive", "-File", str(maker),
                              "-Family", family, "-Out", str(out), "-UtilsSource", "local",
                              "-NoInstallPrompt", "-NoMarkerPrompt", "-AutoRun", "0", "-ChainTarget", "off"],
                             cwd=work, capture_output=True, timeout=210)
        if run.returncode or not verified(out / DIRECT, EFI_SHA):
            raise ValueError("rc7 could not be prepared with the local driver. " +
                             run.stdout.decode("utf8","replace")[-420:])
        bins = list(out.glob("*.bin"))
        if (not bins or any(not re.fullmatch(r"[\w.-]+\.bin",p.name) or p.is_symlink() or not p.stat().st_size for p in bins)
                or sum(p.stat().st_size for p in bins)>128*1024**2):
            raise ValueError("Incomplete or excessively large useful data.")
        return {DIRECT:(out/DIRECT).read_bytes(), **{p.name:p.read_bytes() for p in bins}}


def single_state(state, windows_guid=None):
    import copy
    from uuid import UUID
    st=copy.deepcopy(state)
    if st["enabled"].get("alt_unlocker") or not all(st["enabled"].get(k) for k in ("unlocker_pass1","unlocker_pass2")):
        raise ValueError("For Windows with mods, the GPU settings and Windows launch destination of rc7 must be active.")
    gpu, win = (st["config"][k] for k in ("unlocker_pass1","unlocker_pass2"))
    guid = windows_guid if windows_guid is not None else win.get("chain_target_disk","").strip()
    if guid and not UUID(guid).int:
        raise ValueError("Invalid partition ID for Windows.")
    for cfg in (gpu,win):
        cfg.update(chain_target=WINDOWS,chain_target_disk=str(UUID(guid)) if guid else "")
    return st


def usb_records(nv, config, upgrade=None):
    """Back up and retire the old P3 fallback only if it belongs to rc7."""
    from profiles import safe
    current, old = safe(nv,VENTOY),safe(nv,DIRECT)
    if old.exists() and not installed(old):
        raise ValueError("External EFI start file on P3 remains protected. Please check separately.")
    if current.exists() and (not installed(current) or (not verified(current, EFI_SHA) and not upgrade)):
        raise ValueError("Check installed loaders first and upgrade to rc7.")
    if upgrade:
        if sha(upgrade[DIRECT])!=EFI_SHA:
            raise ValueError("Unknown EFI file.")
        loader = upgrade[DIRECT]
    else:
        source = current if current.exists() else old
        if not verified(source,EFI_SHA):
            raise ValueError("No verified rc7 loader found.")
        loader = source.read_bytes()
    if not re.search(r"(?im)^chain_target\s*=\s*"+re.escape(WINDOWS)+r"\s*$",config) or len(re.findall(r"(?im)^chain_target\s*=",config))!=1:
        raise ValueError("Check the Windows target.")
    records = {"P3/"+name:(safe(nv,name),data) for name,data in (upgrade or {}).items()
               if re.fullmatch(r"[\w.-]+\.bin",name)}
    if upgrade and "ssdiag.exe" in upgrade:
        if sha(upgrade["ssdiag.exe"])!=DIAG_SHA:raise ValueError("SSDiag checksum wrong.")
        records["P3/ssdiag.exe"]=(safe(nv,"ssdiag.exe"),upgrade["ssdiag.exe"])
    records["P3/tx.ini"]=(safe(nv,"tx.ini"),config.encode())
    records["P3/"+VENTOY]=(current,loader)
    if old.exists():
        records["P3/"+DIRECT]=(old,None)
    return records
