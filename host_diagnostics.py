"""Local observations and explicitly confirmed boot results. Never infer a boot from an inserted disk."""
import datetime as dt
import json
import os
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

from catalog import APP_DIR, pwsh_exe
from profiles import safe, once
import rc7_assets as rc

HOME = Path(os.environ.get("LOCALAPPDATA", Path.home()/".local/share")) / "NVUNLOCKwVENTOY"
DB = HOME / "Private" / "diagnostics.sqlite3"
FLAGS = frozenset(("quadro","gpc_unlock","tpc_unlock","rebar","rebar_realloc","reconnect","output","console",
                   "console_auto_ms","log_commit","preserve_log","acpi_patch","acpi_patch_method","i_know_what_i_am_doing"))
STATUSES = ("UNLOCKED","LOCKED","mixed","unknown","Administrator access required","SSDiag missing","Measurement error")
EVENTS = ("Observation","Prepared","Confirmed start","Other PC")
VERSION = r"(?:\d{1,3}\.){2}\d{1,3}(?:-rc\d{1,3})?"
EMPTY = dict(config="",route="none",version="",log="",flags={},problem=False,fallback=False)


def machine():
    if sys.platform != "win32":
        raise ValueError("SSDiag needs Windows.")
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                        winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
        guid=winreg.QueryValueEx(key, "MachineGuid")[0]
    host=rc.sha(("nvunlock-v1:"+guid).encode())[:16]
    try:
        boot=subprocess.check_output([pwsh_exe(),"-NoProfile","-NonInteractive","-Command",
            "(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('yyyyMMddHHmmss')"],
            timeout=16,text=True).strip()
    except (OSError,subprocess.SubprocessError):
        boot=""
    return host,boot if re.fullmatch("[0-9]{14}",boot) else ""


def parse_gpus(output):
    devices=[]
    for m in re.finditer(r"(?mi)^GPU (\d+) PCI: ([\da-f]{4}:[\da-f]{4}) SUBSYS ([\da-f]{8}) BDF ([\da-f:.]+)",output):
        n,pci,sub,bdf=m.groups()
        def read(field,pattern):
            match=re.search(r"(?mi)^GPU "+n+field+r":[ \t]*"+pattern,output)
            return match[1].strip() if match else ""
        devices.append(dict(name=read("",r"([A-Za-z0-9 .()_+-]{1,90})"),pci=pci.upper(),sub=sub.upper(),bdf=bdf,
                       driver=read(" driver",r"[\d.]+ \(([\d.]+)\)"),vbios=read(" VBIOS",r"([\da-f.]+)"),
                       rtd3=read(" RTD3",r"EnableRuntimePowerManagement\s*=\s*(\d+)")))
    return devices[:16]


def probe():
    from fix_status import run_ssdiag
    paths=[safe(folder,sub+"/"+rc.DIAG) for folder in (HOME,APP_DIR) for sub in ("SSDiag","UnlockerInstaller")]
    result=run_ssdiag(paths)
    output=result.get("output","")
    verdict=result["verdict"]
    if not result["path"]:
        verdict="SSDiag missing"
    elif verdict not in STATUSES:
        verdict="Administrator access required" if "admin required" in output.lower() or "win32 5" in output.lower() else "Measurement error"
    elif not re.search(r"(?mi)^\s*VERDICT\b",output):
        verdict="unknown"
    cards=parse_gpus(output)
    if not cards:
        from catalog import detect
        try:
            for dev,sub,name,driver in detect():
                pci=dev if ":" in dev else "10DE:"+dev
                if not re.fullmatch(r"[A-F\d]{4}:[A-F\d]{4}",pci):continue
                cards.append(dict(pci=pci,sub=sub if re.fullmatch("[A-F0-9]{8}",sub) else "",
                    name=re.sub(r"[^A-Za-z0-9 .()_+-]","",name)[:90],bdf="",vbios="",rtd3="",
                    driver=driver if re.fullmatch(r"[\d.]{1,16}",driver) else ""))
        except (ValueError,OSError,subprocess.SubprocessError):
            pass
    return verdict,cards[:16]


def limited(folder,relative,limit=262144):
    file=safe(folder,relative)
    return file.read_bytes() if file.is_file() and file.stat().st_size<=limit else b""


def snapshot(nv,base=None,live=None):
    nv=Path(nv)
    direct=safe(nv,rc.DIRECT)
    via=safe(nv,rc.VENTOY)
    loader=via if (base is not None or safe(nv,"NVONCE.json").is_file()) and via.exists() else direct
    version=rc.installed(loader)
    route="local" if base is None else "Ventoy" if loader==via else "legacy"
    pre=limited(nv,"tx.ini")
    second=limited(base,"tx.ini") if route=="legacy" else b""
    menu=limited(base,"ventoy/ventoy_grub.cfg") if base else b""
    control=limited(base,"ventoy/ventoy.json") if base else b""
    log=limited(nv,"loader.log",4*1024**2).decode("utf8","replace")
    versions=re.findall(r"nv-uefi-unlocker v("+VERSION+r")\b",log)
    text=pre.decode("utf-8-sig","replace")
    flags={k:v for k,v in re.findall(r"(?m)^([a-z_0-9]+)[ \t]*=[ \t]*([a-z0-9_-]{1,32})[ \t]*\r?$",text) if k in FLAGS}
    targets=re.findall(r"(?mi)^chain_target[ \t]*=[ \t]*(.*)$",text)
    wrong=(len(targets)!=1 or targets[0].strip().lower()!=rc.WINDOWS.lower()) if route!="legacy" else False
    digest=rc.sha(b"\0".join([pre,second,menu,control,version.encode()])) if pre else ""
    return dict(config=digest,route=route,version=version,log=versions[-1] if versions else "",flags=flags,
                problem=bool(wrong or not pre or (live or {}).get("problems")),
                fallback=bool((live or {}).get("fallback") or "pinned target not found" in log.lower()))


def checked(row):
    # Normalize older local records without modifying the original export or the database.
    from ui_language import translations
    aliases = translations("de").get("legacy_diagnostic_names", {})
    if isinstance(row, dict) and isinstance(aliases, dict):
        row = row.copy()
        for key in ("status", "event"):
            if isinstance(row.get(key), str):
                row[key] = aliases.get(row[key], row[key])
        if isinstance(row.get("media"), dict) and isinstance(row["media"].get("route"), str):
            route = row["media"]["route"]
            row["media"] = dict(row["media"], route=aliases.get(route, route))

    def check(obj,rules):
        if not isinstance(obj,dict) or set(obj)!=set(rules):
            raise ValueError("Unexpected diagnostic fields.")
        for k,rule in rules.items():
            v=obj[k]
            if rule is None: continue
            if rule is bool: valid=type(v) is bool
            elif isinstance(rule,tuple):valid=v in rule
            else:valid=isinstance(v,str) and re.fullmatch(rule,v)
            if not valid:raise ValueError("Invalid diagnostic field: "+k)
    check(row,dict(host="[a-f0-9]{16}",boot=r"(?:\d{14})?",at=r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z",
                   event=EVENTS,status=STATUSES,devices=None,media=None))
    dt.datetime.fromisoformat(row["at"])
    if not isinstance(row["devices"],list) or len(row["devices"])>16:raise ValueError("Check devices.")
    for d in row["devices"]:
        check(d,dict(name=r"[A-Za-z0-9 .()_+-]{0,90}",pci=r"[A-F0-9]{4}:[A-F0-9]{4}",sub=r"(?:[0-9A-F]{8})?",
                     bdf=r"[\da-fA-F:.]{0,16}",driver=r"[\d.]{0,16}",vbios=r"[0-9A-Fa-f.]{0,32}",rtd3=r"\d{0,6}"))
    m=row["media"]
    check(m,dict(config="(?:[a-f0-9]{64})?",route=("Ventoy","legacy","local","none"),version=("",rc.VERSION,*rc.LEGACY.values()),
                 log=r"(?:"+VERSION+r")?",flags=None,problem=bool,fallback=bool))
    if not isinstance(m["flags"],dict) or not set(m["flags"])<=FLAGS:raise ValueError("Unknown Options.")
    check(m["flags"],{k:"[a-z0-9_-]{1,32}" for k in m["flags"]})
    if row["event"]=="Confirmed start" and (not m["config"] or not row["boot"]):
        raise ValueError("boot or configuration identifier missing.")
    return row


def save(rows, imported=False):
    values=[]
    for row in rows:
        data=json.dumps(checked(row),sort_keys=True,ensure_ascii=False)
        values.append((rc.sha(data.encode()),row["at"],int(imported),data))
    DB.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(DB)) as conn,conn:
        conn.execute("CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, stamp TEXT, foreign_source INTEGER, body TEXT)")
        conn.executemany("INSERT OR IGNORE INTO reports VALUES(?,?,?,?)",values)
        count=conn.total_changes
        conn.execute("DELETE FROM reports WHERE id IN (SELECT id FROM reports ORDER BY rowid DESC LIMIT -1 OFFSET 2000)")
    return count


def history(limit=100):
    if not DB.is_file():return []
    with closing(sqlite3.connect(DB)) as conn:
        data=conn.execute("SELECT body,foreign_source FROM reports ORDER BY stamp DESC,rowid DESC LIMIT ?",(min(max(limit,1),2000),))
        return [dict(checked(json.loads(body)),imported=bool(foreign)) for body,foreign in data]


def record(event="Observation", media=None, measurement=None, identity=None):
    host,boot=identity or machine()
    status,devices=measurement or probe()
    row=dict(host=host,boot=boot,status=status,devices=devices,event=event,media=media or EMPTY.copy(),
             at=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"))
    save([row])
    return row


def export_file(path):
    from profiles import write
    rows=[{k:v for k,v in r.items() if k!="imported"} for r in history(500) if not r["imported"]]
    write(Path(path),json.dumps({"schema":1,"records":rows},ensure_ascii=False).encode())


def import_file(path):
    path=Path(path)
    if path.stat().st_size>4*1024**2:raise ValueError("Diagnostic export too big.")
    data=json.loads(path.read_bytes(),object_pairs_hook=once)
    if (not isinstance(data,dict) or set(data)!={"schema","records"} or data["schema"]!=1
            or not isinstance(data["records"],list) or len(data["records"])>500):
        raise ValueError("Export of invalid diagnostics.")
    return save(data["records"],imported=True)


def comparison(rows):
    groups={}
    for r in rows:
        if r["event"]!="Confirmed start" or r["status"] not in ("UNLOCKED","LOCKED"):continue
        devices=[d for d in r["devices"] if d["pci"].startswith("10DE:")]
        if len(devices)!=1 or not all(devices[0][key] for key in ("bdf","sub","driver")):continue
        d=devices[0]
        key=(r["host"],d["pci"],d["sub"],d["bdf"],d["driver"],d["vbios"],r["media"]["config"],r.get("imported",False))
        groups.setdefault(key,{}).setdefault(r["boot"],set()).add(r["status"])
    return [dict(zip(("host","pci","sub","bdf","driver","vbios","config","imported"),key),
                 boots=len(boots),unlocked=sum(s=={"UNLOCKED"} for s in boots.values()),
                 mixed=sum(len(s)>1 for s in boots.values())) for key,boots in groups.items()]


def advice(row,rows):
    m=row["media"]; notes=[]
    if row["status"]=="SSDiag missing":notes.append("SSDiag 0.9.14 is missing. Download the verified version in Studio.")
    elif row["status"]!="UNLOCKED":notes.append("No unequivocal unlock. Check admin rights, device selection and starting route.")
    if any(d["rtd3"] not in ("","0") for d in row["devices"]):notes.append("Test RTD3 value. Energy saving can change the GPU state.")
    if m["route"]=="legacy":notes.append("Old layout. File mode on Ventoy → once NVUNLOCK → Switching Windows.")
    if m["route"]!="none" and not m["version"]:notes.append("EFI version unchecked. In Studio before writing compare with rc7.")
    if m["version"] in rc.LEGACY.values():notes.append("Older EFI file "+m["version"]+" Prepare rc7 in Studio when updating.")
    if m["problem"]:notes.append("Launch target incorrect or configuration incomplete. Check before booting.")
    if m["fallback"]:notes.append("Saved boot log contains an earlier backup.")
    for r in rows:
        if r.get("imported") or r["host"]!=row["host"] or not m["config"] or r["media"]["config"]!=m["config"]:continue
        if r["event"]=="Confirmed start":break
        if r["event"]=="Prepared" and r["boot"] and row["boot"]:
            notes.append("New Windows startup detected. Confirm configuration used." if r["boot"]!=row["boot"]
                         else "After a later restart, compare the diagnosis with the baseline.")
            break
    return notes


def observe(identity=None, local_volume=None):
    measurement=probe()
    if local_volume is not None:
        m=snapshot(local_volume)
    elif identity and identity.split("|")[4]=="system":
        import usb_target
        try:
            live=usb_target.read_target(identity,inspect=True)
            m=snapshot(Path(live["nvLetter"]+":\\"),Path(live["p1Letter"]+":\\"),live)
        except (OSError,ValueError,subprocess.SubprocessError,KeyError):
            m=dict(EMPTY,problem=True)
    else:m=None
    return record(media=m,measurement=measurement)


def changes(row, rows):
    """A baseline is a measurement on this host, not proof the written config ran."""
    media=row["media"]
    if row["event"] not in ("Observation","Confirmed start") or not media["config"] or not row["boot"]:return []
    def cards(r):
        return sorted((d["pci"],d["sub"],d["bdf"]) for d in r["devices"] if d["pci"].startswith("10DE:"))
    devices=cards(row)
    if len(devices)!=1 or not all(devices[0]):return []
    prior=[r for r in rows if r["at"]<row["at"] and r["host"]==row["host"]
           and r.get("imported",False)==row.get("imported",False)
           and r["boot"] and r["boot"]<row["boot"] and cards(r)==devices]
    summary=[]
    before=next((r for r in prior if r["event"]=="Prepared" and r["media"]["config"]==media["config"]),None)
    if before:
        summary.append("Before the restart "+before["status"]+" → now "+row["status"]+
                       (" · Assignment open" if row["event"]!="Confirmed start" else " · Confirmed start"))
    other=next((r for r in prior if r["event"]=="Confirmed start" and r["media"]["config"]!=media["config"]),None)
    if other:
        old,new=other["media"]["flags"],media["flags"]
        delta=[f"{k} {old.get(k,'–')} → {new.get(k,'–')}" for k in sorted(old.keys()|new.keys()) if old.get(k)!=new.get(k)]
        summary.append("Last confirmed other configuration "+other["media"]["config"][:11]+" · "+other["status"]+
                       " · "+(", ".join(delta) or "Same covered GPU options"))
    return summary


def describe(row, rows):
    m=row["media"]
    parts=[f"{row['status']}   ·   PC {row['host']}   ·   {row['at'][:19].replace('T',' ')} UTC",
           f"{row['event']}   ·   Windows boot {row['boot'] or 'unknown'}" +
           ("   ·   Imported data" if row.get("imported") else "")]
    for d in row["devices"]:
        parts.extend([f"{d['name']}   ·   {d['pci']} / {d['sub']}   ·   PCI {d['bdf']}",
                      f"Driver {d['driver'] or '?'}   ·   VBIOS {d['vbios'] or '?'}   ·   RTD3 {d['rtd3'] or '?'}"])
    parts.append(f"Layout {m['route']}   ·   EFI file {m['version'] or 'unknown'}   ·   Last loader log {m['log'] or '–'}")
    if m["config"]:
        parts.extend(["Configuration "+m["config"][:16],"   ·   ".join(k+"="+v for k,v in m["flags"].items())])
    parts.extend(changes(row,rows))
    parts.extend("• "+s for s in advice(row,rows))
    if row["event"]!="Confirmed start":parts.append("The detected EFI file does not start with this configuration.")
    return "\n".join(parts)
