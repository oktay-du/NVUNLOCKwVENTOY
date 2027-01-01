"""Read public release metadata. Never run downloaded binaries."""
import os
import datetime as dt
import json, re, subprocess, urllib.request, shutil, concurrent.futures, sys
from pathlib import Path

ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
DATA=(Path(os.environ.get('LOCALAPPDATA',Path.home()))/'NVUNLOCKwVENTOY' if getattr(sys,'frozen',False) else
      Path.home()/'.local/share/NVUNLOCKwVENTOY' if str(ROOT).startswith('/usr/') else ROOT.parent if ROOT.name=='src' else ROOT)
# Writable app for you (logs, result json, caches): installed folder on
# Windows, never the PyInstaller temp dir (ROOT/_MEIPASS is read-only
# in effect and deleted on exit).
APP_DIR=DATA
try:
    APP_DIR.mkdir(parents=True,exist_ok=True)
except Exception:
    APP_DIR=DATA
    try:APP_DIR.mkdir(parents=True,exist_ok=True)
    except Exception:pass
def pwsh_exe():
    """PowerShell 7 if present, else Windows PowerShell 5.1 fallback.

    On a PC without pwsh the app
    must keep working instead of crashing on a missing 'pwsh' command.
    """
    return shutil.which('pwsh') or shutil.which('pwsh.exe') or 'powershell.exe'
def script_path(name):
    for base in (ROOT,APP_DIR):
        f=base/name
        if f.is_file():return f
    return APP_DIR/name
def read(name):
    if name=='catalog.json' and '--smoke' not in sys.argv and (DATA/name).is_file():
        source=json.loads((ROOT/name).read_text(encoding='utf-8-sig'))
        if DATA==ROOT:return source
        cached={r['key']:r for r in json.loads((DATA/name).read_text(encoding='utf-8-sig'))}
        for item in source:
            old=cached.get(item['key'],{})
            if old.get('repo')==item.get('repo') and old.get('number')==item.get('number') and (old.get('checked') or '')>(item.get('checked') or ''):
                item.update({k:old[k] for k in ('releases','checked','status','title','files','error','date') if k in old})
        return source
    return json.loads((ROOT/name).read_text(encoding='utf-8-sig'))

def timestamp(x):
    return dt.datetime.fromisoformat(x.replace('Z','+00:00')).astimezone(dt.timezone.utc)

def select(rows,preview=False):
    valid=[]
    for x in rows:
        if not isinstance(x,dict) or x.get('draft') or not isinstance(x.get('published_at'),str) or not isinstance(x.get('tag_name'),str): continue
        try: when=timestamp(x['published_at'])
        except ValueError: continue
        test=bool(x.get('prerelease') or re.search(r'(?i)alpha|beta|preview|nightly|canary|test|dev|rc\d*',x['tag_name']))
        valid.append((when,test,x))
    def newest(test):
        return max((v for v in valid if v[1]==test),key=lambda v:v[0],default=None)
    a,b=newest(False),newest(True)
    return (b if preview and a and b and b[0]>a[0] else a),a,b

def api(path):
    path=str(path or '')
    if not re.fullmatch(r'repos/[\w.-]+/[\w.-]+/(?:releases\?per_page=100|(?:pulls|issues)/\d+)',path): raise ValueError(path)
    if shutil.which('gh'):
        r=subprocess.run(['gh','api','--hostname','github.com',path],capture_output=True,timeout=35)
        if r.returncode==0: return json.loads(r.stdout)
    with urllib.request.urlopen('https://api.github.com/'+path,timeout=15) as f: return json.load(f)

def refresh():
    data=read('catalog.json')
    def fetch(x):
        if not x.get('repo'): return
        try:
            base='repos/'+x['repo']+'/'
            if x.get('number'):
                y=api(base+x['kind']+'/'+str(x['number']))
                x['status']='merged' if y.get('merged') else y['state']
                x['date']=y['updated_at']
                x['title']=y['title']
                x['files']=y.get('changed_files')
            else:
                rows=api(base+'releases?per_page=100')
                x['releases']=[{k:r.get(k) for k in ('tag_name','published_at','prerelease','draft')} for r in rows if not r['draft']]
            x['checked']=dt.datetime.now(dt.timezone.utc).isoformat()
            x.pop('error',None)
        except Exception as exc: x['error']=type(exc).__name__
    with concurrent.futures.ThreadPoolExecutor(3) as pool: list(pool.map(fetch,data))
    DATA.mkdir(parents=True,exist_ok=True)
    tmp=DATA/'catalog.tmp'
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf8')
    tmp.replace(DATA/'catalog.json')
    print(len(data),'entries, errors:',[x['key'] for x in data if x.get('error')])

def display_id(vendor,dev,sub,name='',driver=''):
    if vendor not in ('1002','8086','10DE') or not re.fullmatch('[A-F0-9]{4}',dev):return None
    if not re.fullmatch('[A-F0-9]{8}',sub) or sub in ('00000000','FFFFFFFF'):sub='Unknown'
    return (dev if vendor=='10DE' else vendor+':'+dev,sub,name,driver)

def windows_cards(devices):
    for device in devices:
        value=(device.get('PNPDeviceID') or '').upper()
        m=re.match(r'PCI\\VEN_([A-F0-9]{4})&DEV_([A-F0-9]{4})(?:&|$)',value)
        if not m:continue
        sub=re.search(r'&SUBSYS_([A-F0-9]{8})(?:&|\\|$)',value)
        row=display_id(*m.groups(),sub[1] if sub else '',device.get('Name') or '',device.get('DriverVersion') or '')
        if row:yield row

def linux_cards(root):
    for f in sorted(root.glob('*')):
        def val(k):
            try:return (f/k).read_text(encoding='utf-8').strip().upper().removeprefix('0X')
            except OSError:return ''
        if not val('class').startswith('03'):continue
        v,d=val('vendor'),val('device')
        name=f.name
        if v in ('1002','8086') and shutil.which('lspci') and re.fullmatch(r'[\da-fA-F:.]+',name):
            try:name=subprocess.check_output(['lspci','-s',name],text=True,timeout=4).strip() or name
            except (OSError,subprocess.SubprocessError,UnicodeError):pass
        row=display_id(v,d,val('subsystem_device')+val('subsystem_vendor'),name)
        if row:yield row

def detect():
    if sys.platform=='win32':
        cmd="ConvertTo-Json -InputObject @(Get-CimInstance Win32_VideoController | Select-Object Name,PNPDeviceID,DriverVersion) -Compress"
        raw=subprocess.check_output([pwsh_exe(),'-NoProfile','-Command',cmd],timeout=20)
        return list(windows_cards(json.loads(raw or b'[]')))
    return list(linux_cards(Path('/sys/bus/pci/devices')))

def family(name):
    m=re.search(r'\b(?:RTX|GTX)\s*(10|16|20|30|40|50)\d\d\b',name,re.I)
    return m[1] if m else '?'

def classification(x,oscode,name):
    if x['mode']=='reference': return 'Information only'
    if x['mode']=='tracking': return 'Observation'
    if oscode not in x['os']:return 'Other OS'
    if x['families'] and family(name) not in x['families']: return 'Unconfirmed'
    return 'Test candidate'

if __name__=='__main__':refresh()
