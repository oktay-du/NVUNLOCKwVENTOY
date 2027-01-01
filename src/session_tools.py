"""Visible, per-user session startup. Never interpret a command from a USB drive."""
from pathlib import Path
import hashlib, io, json, os, subprocess, sys, tarfile, zipfile
from catalog import DATA, pwsh_exe
from profiles import safe,write,disks,PLAN
from payloads import LOGIN,checked,pin,dest,manifest,eligible

OS='W' if sys.platform=='win32' else 'L'
BIND=DATA/'session.json'
MANIFEST='GPU-Tools/session.json'
def digest(b):return hashlib.sha256(b).hexdigest()
def fingerprint(identity):
    _,part,size=identity.split('|')[:3]
    if not part:raise ValueError('No unique USB partition ID')
    return digest((part+'|'+size).encode())

def config(root,trusted=None):
    f=safe(root,PLAN)
    if f.stat().st_size>256000:raise ValueError('Profile size')
    raw=f.read_bytes()
    p=json.loads(raw)
    if p['os']!=OS or p['boot'] not in (['Windows'] if OS=='W' else ['Ubuntu','Debian','Fedora']):
        raise ValueError('Only for local launch of this operating system')
    keys=eligible({x['key'] for x in p['projects']},OS,p['gpu'])
    preview=p.get('preview',False)
    versions=p.get('resolved',{})
    if not isinstance(versions,dict) or set(versions)-keys:raise ValueError('Package profile')
    if trusted is not None:
        if trusted!=versions:raise ValueError('Change of version')
    elif versions:
        changed={k for k,v in versions.items() if pin(k,OS,preview)!=v}
        if changed:
            from releases import latest
            if latest(changed,OS,preview)!={k:versions[k] for k in changed}:raise ValueError('Re-check package version before setup')
    m=manifest(keys,OS,preview,versions)
    doc=safe(root,MANIFEST)
    if doc.stat().st_size>64000 or json.loads(doc.read_bytes())!=m:raise ValueError('Write USB profile again')
    if not m['session']:raise ValueError('No programs selected for registration')
    if versions:m['resolved']=versions
    return m,digest(raw)

def command(k,folder):
    if k=='smi':
        exe=Path('/usr/bin/nvidia-smi')
        if OS=='W':
            exe=Path(os.environ['SystemRoot'])/'System32/nvidia-smi.exe'
            if not exe.is_file():exe=Path(os.environ['ProgramFiles'])/'NVIDIA Corporation/NVSMI/nvidia-smi.exe'
        return [str(exe),'--query-gpu=name,driver_version,temperature.gpu,power.draw,clocks.current.graphics,clocks.current.memory,memory.total','--format=csv']
    if k=='ff':return [str(folder/('fastfetch.exe' if OS=='W' else 'fastfetch')),'--structure','GPU']
    if OS=='W':
        if k=='inspector':return [str(folder/'nvidiaProfileInspector.exe')]
        if k=='curve':return [str(Path(os.environ['ProgramFiles'])/'Green Curve/greencurve.exe')]
    if OS=='L':
        if k=='lact' and not Path('/usr/bin/lact').is_file() and Path('/usr/bin/flatpak').is_file():
            return ['/usr/bin/flatpak','run','io.github.ilya_zlobintsev.LACT','gui']
        if k=='curve' and Path('/usr/local/bin/greencurve').is_file():return ['/usr/local/bin/greencurve']
        return {'amdgpu':['/usr/bin/amdgpu_top'],'btop':['/usr/bin/btop'],'cpux':['/usr/bin/cpu-x','-G'],
                'clinfo':['/usr/bin/clinfo','-l'],'nvitop':['/usr/bin/nvitop'],'lact':['/usr/bin/lact','gui'],'curve':['/usr/bin/greencurve'],'nvtop':['/usr/bin/nvtop'],
                'vk':['/usr/bin/vulkaninfo','--summary'],'ns':['/usr/bin/nvidia-system-monitor-qt']}[k]
    raise ValueError('Unsupported application')

def install_files(k,blob,folder):
    if OS=='L':
        with tarfile.open(fileobj=io.BytesIO(blob),mode='r:gz') as archive:
            item=archive.getmember('fastfetch-linux-amd64/usr/bin/fastfetch')
            if not item.isfile() or item.size>32000000:raise ValueError('Invalid fastfetch')
            files={'fastfetch':archive.extractfile(item).read()}
    else:
        names=['fastfetch.exe','lua55.dll'] if k=='ff' else ['nvidiaProfileInspector.exe','nvidiaProfileInspector.exe.config','Reference.xml']
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            files={f:archive.read(f) for f in names if f in archive.namelist() and archive.getinfo(f).file_size<=32000000}
            if names[0] not in files:raise ValueError('Unexpected ZIP')
    for name,b in files.items():
        out=safe(folder,name)
        write(out,b)
        if OS=='L':out.chmod(0o700)
    return {name:digest(b) for name,b in files.items()}

def startup():
    if OS=='W':return Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Startup/NVUNLOCKwVENTOY.lnk'
    return Path.home()/'.config/autostart/nvunlockwventoy.desktop'

def register(identity,keys):
    if identity not in disks():raise ValueError('Stick changed')
    root=Path(identity.split('|')[0])
    m,sha=config(root)
    if set(m['session'])!=set(keys):raise ValueError('Selection changed. Write profile first.')
    # Directly set up, also from python Studio.py (No need for an installed EXE).
    studio=Path(__file__).resolve().parent/'Studio.py'
    if OS=='W' and getattr(sys,'frozen',False):
        app=Path(sys.executable);app_args='--session'
    elif OS=='W':
        pyw=Path(sys.executable).with_name('pythonw.exe')
        app=pyw if pyw.is_file() else Path(sys.executable)
        app_args=f'"{studio}" --session'
    else:
        app=Path('/usr/bin/nvunlockwventoy');app_args='--session'
        if not app.exists():raise ValueError('First install the Linux package.')
    cfg=dict(device=fingerprint(identity),profile=sha,programs={},versions=m.get('resolved',{}))
    for k in m['session']:
        p=m.get('resolved',{}).get(k) or pin(k,OS,m['preview'])
        folder=DATA/'SessionApps'/k/(p['tag'] if p else 'system')
        hashes={}
        if k in ('ff','inspector'):
            hashes=install_files(k,checked(safe(root,dest(k,OS,p)),p),folder)
        cmd=command(k,folder)
        if not Path(cmd[0]).is_file():raise ValueError('Install first: '+cmd[0])
        if cmd[0]=='/usr/bin/flatpak':subprocess.run(['/usr/bin/flatpak','info',cmd[2]],check=True,stdout=subprocess.DEVNULL)
        cfg['programs'][k]=hashes
    if identity not in disks() or config(root)[1]!=sha:raise ValueError('USB profile changed')
    link=startup()
    if link.exists() and not BIND.exists():raise ValueError('Foreign Autostart Entry')
    link.parent.mkdir(parents=True,exist_ok=True)
    if OS=='W':
        script="""$ErrorActionPreference='Stop'
$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:NV_LINK)
$s.TargetPath=$env:NV_APP
$s.Arguments=$env:NV_ARGS
$s.WorkingDirectory=Split-Path $env:NV_APP
$s.Save()"""
        subprocess.run([pwsh_exe(),'-NoProfile','-Command',script],env={**os.environ,'NV_LINK':str(link),'NV_APP':str(app),'NV_ARGS':app_args},check=True)
    else:
        write(link,b'[Desktop Entry]\nName=NVUNLOCKwVENTOY GPU tools\nType=Application\nExec=/usr/bin/nvunlockwventoy --session\nTerminal=false\n')
    write(BIND,json.dumps(cfg).encode())

def unregister():
    if BIND.exists():
        startup().unlink(missing_ok=True)
        BIND.unlink()

def run():
    if not BIND.is_file():return []
    cfg=json.loads(BIND.read_bytes())
    ids=[i for i in disks() if i.split('|')[1] and fingerprint(i)==cfg['device']]
    if len(ids)!=1:return []
    m,sha=config(Path(ids[0].split('|')[0]),cfg.get('versions',{}))
    if cfg['profile']!=sha or sorted(cfg['programs'])!=m['session']:return []
    results=[]
    for k in m['session']:
        p=m.get('resolved',{}).get(k) or pin(k,OS,m['preview'])
        folder=DATA/'SessionApps'/k/(p['tag'] if p else 'system')
        try:
            for f,h in cfg['programs'][k].items():
                if digest(safe(folder,f).read_bytes())!=h:raise ValueError('Hash mismatch')
            cmd=command(k,folder)
            if k in ('ff','vk','smi','clinfo'):
                output=subprocess.check_output(cmd,timeout=25,cwd=Path(cmd[0]).parent,stderr=subprocess.STDOUT)
                write(DATA/(k+'-last.txt'),output[:65536])
            else:
                if OS=='L' and k in ('curve','nvtop','nvitop','btop','amdgpu'):
                    cmd=['/usr/bin/x-terminal-emulator','-e',*cmd]
                subprocess.Popen(cmd,cwd=Path(cmd[0]).parent)
            results.append(k+(' report' if k in ('ff','vk','smi','clinfo') else ' launched'))
        except (OSError,ValueError,subprocess.SubprocessError) as e:results.append(k+' '+type(e).__name__)
    return results
