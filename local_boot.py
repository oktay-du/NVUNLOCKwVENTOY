"""Windows disk plan and explicitly selected local boot destinations."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import UUID

from catalog import script_path, pwsh_exe
import profiles
import rc7_assets as rc

GIB=1024**3
DIRECT_NAME="NVLOCAL.json"
SYSTEM="Windows-SSD · Compare options"


def inventory(create=None, full=False, create_once=None):
    if sys.platform!="win32":raise ValueError("Local disks need Windows.")
    cmd=[pwsh_exe(),"-NoProfile","-NonInteractive","-File",str(script_path("LocalLayout.ps1"))]
    if not full:cmd.append("-Inventory")
    if create is not None:
        cmd+=["-CreateDirect","-Number",str(create["number"]),"-Size",str(create["bytes"]),
              "-ExpectedId",create["uid"],"-Offset",str(create["offset"])]
    if create_once is not None:
        d=create_once["once"]
        cmd+=["-CreateOnce","-Number",str(d["number"]),"-Size",str(d["bytes"]),"-ExpectedId",d["uid"],
              "-Offset",str(d["offset"]),"-ExpectedEsp",create_once["esp"],"-ExpectedOs",d["osGuid"]]
    result=subprocess.run(cmd,capture_output=True,timeout=180 if full or create or create_once else 45)
    if result.returncode:raise ValueError(result.stderr.decode("utf8","replace")[-600:] or "Check drives.")
    return json.loads(result.stdout)


def device_id(d):
    if "|" in d["uid"] or not d["uid"].strip():raise ValueError("Unknown disk ID.")
    return "|".join((d["root"],d["uid"],str(d["bytes"]),str(d["number"]),d["state"],d["model"].replace("|","/"),"internal"))


def targets(layout):
    choices={SYSTEM:("system",None)}
    choices["One-time boot · NVUNLOCK → Windows · Without USB"]=("once",layout.get("once"))
    for d in layout.get("front",[]):
        if d.get("bus")=="USB" or d["number"]==layout["number"]:continue
        choices[f"Setting up front · Disk {d['number']} · {d['model']} · {d['root']} NTFS"]=("front",d)
    for d in layout["separate"]:
        if d["number"]==layout["number"]:continue
        hint={"empty":"empty","plain":"P1 also used · Complementary","system":"update"}[d["state"]]
        choices[f"Ventoy · Disk {d['number']} · {d['model']} · {d['bytes']/GIB:.1f} GiB · {hint}"]=("separate",d)
    for d in layout["existing"]:
        if d["number"]==layout["number"]:continue
        choices[f"Directly · Disk {d['number']} · {d['root']} {d['label']} · FAT32"]=("existing",d)
    for d in layout["spare"]:
        if d["number"]==layout["number"]:continue
        choices[f"Directly · Disk {d['number']} · 512 MiB new in the free area"]=("spare",d)
    return choices


def plan(layout):
    space=layout["extent"]/GIB
    available=(layout["osSize"]-layout["min"])/GIB if layout["min"] else None
    main=[f"Windows on {layout['os']}:   ·   Disk {layout['number']}   ·   {layout['diskSize']/GIB:.1f} GiB",
          f"{layout['osFree']/GIB:.1f} GiB free in the file system   ·   {space:.3f} GiB largest unallocated gap",
          f"BitLocker {layout['encrypted']}   ·   Secure Boot {layout['secure']}   ·   Windows-EFI "+("readable" if layout["esp"] else "Unchecked"),
          "   ·   ".join(f"P{p['index']} {p['type']} {p['size']/GIB:.2f} GiB" for p in layout["map"])]
    if space>=32:
        main.append("32 GiB of unallocated space is available. No need to shrink Windows.")
    elif available is None:
        main.append("32 GiB are not available in a coherent manner. The possible NTFS reduction is unknown.")
    else:
        main.append(f"Windows reports up to {available:.2f} GiB Reduction at the End. "+
                    ("32 GiB is computationally possible." if available>=32 else "32 GiB is not currently available."))
    main.extend(["","System-SSD · Only planning",
        "Windows partition, startup files and restore remain unchanged. a reduction creates space at the end of C:. As a result, P1 and P2 are not freed.",
        "• Direct start via a dedicated FAT32 data partition. UEFI must recognize the volume or offer a file launch.",
        "• Own data partition plus FAT32. space for scripts, backups and files. ISO menu and button 9 need their own boot manager.",
        "• Separate UEFI menu with direct Windows entry. Own implementation and firmware testing required.",
        "• Image on C: The rc7 loader expects a readable FAT32 root. A file on NTFS alone is not enough.",
        "","Separate SSD · Full Ventoy layout",
        "P1 Data, P2 VTOYEFI, P3 NVUNLOCK. Windows remains on its own SSD. Select from the firmware menu. "
        "Initialization requires a partitionless drive, and if you have an NTFS data partition, there is the additional option for space at the beginning.",
        "","Provide an external backup and a working Windows rescue route before any subsequent change. "
        "Booting capability and data retention cannot be guaranteed from the place report alone."])
    return "\n".join(main)


def inspect_direct(root, target):
    """Only an empty volume or an unchanged managed installation is eligible."""
    root=Path(root)
    marker=profiles.safe(root,DIRECT_NAME)
    if not marker.exists():
        if any(p.name.casefold() not in ("system volume information","$recycle.bin") for p in root.iterdir()):
            raise ValueError("Direct start requires an empty FAT32 data partition.")
        return {}
    if marker.stat().st_size>16384:raise ValueError("Manifesto too big.")
    data=json.loads(marker.read_bytes(),object_pairs_hook=profiles.once)
    if data.get("guid")!=target["guid"] or not isinstance(data.get("files"),dict):
        raise ValueError("Installation identifier does not fit.")
    import re
    for name,expected in data["files"].items():
        if name not in (rc.DIRECT,"tx.ini") and not re.fullmatch(r"[\w.-]+\.bin",name):
            raise ValueError("Unknown Path in the Manifesto.")
        if not rc.verified(profiles.safe(root,name),expected,64*1024**2):
            raise ValueError("Local file has been changed: "+name)
    if data["files"].get(rc.DIRECT)!=rc.EFI_SHA or "tx.ini" not in data["files"]:
        raise ValueError("Unknown local installation.")
    return data["files"]


def direct_records(root,target,assets,config):
    root=Path(root)
    owned=inspect_direct(root,target)
    if any(profiles.safe(root,key).exists() for key in ("chain-target.txt","chain-target-disk.txt")):
        raise ValueError("Existing old start marker.")
    if rc.sha(assets[rc.DIRECT])!=rc.EFI_SHA or "chain_target = "+rc.WINDOWS not in config:
        raise ValueError("EFI file or Windows launch destination invalid.")
    files={k:v for k,v in assets.items() if k!=rc.DIRECT}
    files["tx.ini"]=config.encode()
    files[rc.DIRECT]=assets[rc.DIRECT]
    if owned and set(owned)!=set(files):raise ValueError("Modified GPU family. Select separate target partition.")
    if shutil.disk_usage(root).free < sum(map(len,files.values()))+16*1024**2:raise ValueError("Too little space.")
    files[DIRECT_NAME]=json.dumps(dict(guid=target["guid"],files={k:rc.sha(v) for k,v in files.items()})).encode()
    return {"P3/"+name:(profiles.safe(root,name),data) for name,data in files.items()}


def direct_install(layout,kind,target,cfg,state):
    import settings_model
    if kind not in ("existing","spare") or target not in layout[kind] or target["number"]==layout["number"] or not cfg["rc7"] or not cfg["device_exact"]:
        raise ValueError("Local GPU or Target Not Clearly Detected.")
    if not layout["esp"] or layout["secure"]!="off" or not UUID(layout["esp"]).int:
        raise ValueError("Windows launch destination or firmware compatibility unexplained. Studio does not change security settings.")
    if kind=="existing":inspect_direct(target["root"],target)
    state=rc.single_state(state,layout["esp"])
    cfg_text=settings_model.render_tx_ini("D" if cfg["route"]=="tu10x" else "E",state,2,device=cfg)
    assets=rc.stage(cfg["maker_family"])
    def check(kind,d):
        live=inventory()
        if live["esp"]!=layout["esp"] or live["secure"]!="off" or d not in live[kind] or d["number"]==live["number"]:
            raise ValueError("Target or Windows EFI changed.")
    check(kind,target)
    if kind=="spare":
        target=inventory(create=target)["created"]
        check("existing",target)
    root=Path(target["root"])
    records=direct_records(root,target,assets,cfg_text)
    profiles.commit_files(root,records,lambda:check("existing",target))
    inspect_direct(root,target)
    return root
