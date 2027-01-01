"""Create reviewed boot menus. Never load a user-supplied EFI path."""
from catalog import ROOT, read, select, classification, pwsh_exe
import json, os, re, tempfile, datetime, subprocess
from pathlib import Path

LOCAL={'Windows':'/EFI/Microsoft/Boot/bootmgfw.efi',
       **{x:f'/EFI/{x.lower()}/shimx64.efi' for x in ('Ubuntu','Debian','Fedora')}}
TARGETS=[*LOCAL,'Linux ISO','YUMI']
CFG='ventoy/ventoy.json'
GRUB='ventoy/ventoy_grub.cfg'
PLAN='Profiles/selection.json'
MARK='# USB-Multiboot-Kit managed menu v2\n'

DIAGNOSTICS={'pci':'lspci','display':'videoinfo'}
def _boot_diagnostics(checks, indent):
    # Ventoy's graphics terminal can stall on long PCI/video output (OVMF).
    commands = ["set pager=0", "terminal_output console"]
    commands.extend(cmd for key, cmd in DIAGNOSTICS.items() if key in checks)
    return "".join(indent + cmd + "\n" for cmd in [*commands, "sleep 4"])

def menu(target,checks=()):
    if not set(checks)<=DIAGNOSTICS.keys():raise ValueError('Bootdiagnose')

    result=MARK
    for name in dict.fromkeys([target,*LOCAL]):
        path=LOCAL[name]
        before=''
        if name==target and checks:
            before=_boot_diagnostics(checks, "        ")
        result+=f"""menuentry "{name}" {{
    if search --no-floppy --file --set=osroot {path}; then
{before}        chainloader ($osroot){path}
        boot
    else
        echo "{name} EFI file not found. Return to YUMI."
        sleep 4
    fi
}}
"""
    if checks:
        path=LOCAL[target]
        result+=f'menuentry "{target} - standard" {{\n    if search --no-floppy --file --set=osroot {path}; then\n        chainloader ($osroot){path}\n        boot\n    fi\n}}\n'
    return result+'menuentry "YUMI - ISO menu" VTOY_RET { echo "YUMI" }\n'

def usb_state(labels):
    """system = already installed with this system (Ventoy+NVUNLOCK)."""
    labels={str(x or '').upper() for x in labels}
    if {'VTOYEFI','NVUNLOCK'}<=labels:return 'system'
    if 'VTOYEFI' in labels:return 'ventoy'
    return 'plain'

def identity_key(identity):
    parts=str(identity or '').split('|')
    root=parts[0] if parts else ''
    if re.fullmatch(r'[A-Z]:\\',root):return root[0]
    if len(parts)>3 and parts[3].isdigit():return 'Disk'+parts[3]
    return root or 'USB'

def usb_label(identity):
    """Always display with name + Great, even uninitialized/RAW.

    For example, 'Disk 1 \u00b7 Example USB \u00b7 64.00 GiB (68.72 GB) \u00b7 not initialized'
    """
    parts=str(identity or '').split('|')
    root=parts[0] if parts else ''
    try:size=int(float(parts[2])) if len(parts)>2 and parts[2] else 0
    except ValueError:size=0
    num=parts[3] if len(parts)>3 else ''
    state=parts[4] if len(parts)>4 else 'plain'
    name=(parts[5].strip() if len(parts)>5 and parts[5].strip() else '')
    if not name and len(parts)>1 and not re.fullmatch(r'[0-9A-Fa-f-]{16,}',parts[1] or ''):
        name=(parts[1] or '').strip()
    head=root.rstrip('\\') if re.fullmatch(r'[A-Z]:\\',root) else ('Disk '+num if num else 'USB')
    gib=size/1024**3; gb=size/1000**3
    size_txt=f'{gib:.2f} GiB ({gb:.2f} GB)' if size else 'Large unknown'
    state_txt={'system':'Ventoy+NVUNLOCK','ventoy':'Ventoy'}.get(state,'Not initialized / No Ventoy' if not root else 'Without Ventoy')
    return ' \u00b7 '.join(x for x in (head,name,size_txt,state_txt) if x)

def linux_volumes(devices):
    # Every USB stick is selectable, even without a Ventoy/Without a mount.
    # Ventoy is installed as standard when writing.
    result=[]
    for disk in devices:
        if disk.get('tran')!='usb' or disk.get('type')!='disk':continue
        parts=disk.get('children') or []
        labels=[x.get('label') for x in parts]
        mount=''
        for part in parts:
            m=part.get('mountpoint')
            if m and part.get('label') not in ('VTOYEFI','NVUNLOCK') and '|' not in m and m not in ('/','/boot','/boot/efi','/home') and not part.get('ro'):
                mount=m;break
        num=''.join(ch for ch in str(disk.get('name','')) if ch.isdigit())
        result.append(f"{mount}|{disk.get('name','')}|{disk.get('size',0)}|{num}|{usb_state(labels)}|{str(disk.get('model') or '').replace('|','/').strip()}")
    return result

def disks():
    """All USB/SD disk out of system/boot - no ventoy needed.

    Identity: root|Guid or name|size|diskNumber|state
    state: system (VTOYEFI+NVUNLOCK is already there), ventoy, plain (Also included RAW).
    """
    if os.name!='nt':
        raw=subprocess.check_output(['lsblk','-Jb','-o','NAME,TYPE,TRAN,SIZE,PARTUUID,LABEL,MOUNTPOINT,RO,MODEL'],timeout=15)
        return linux_volumes(json.loads(raw)['blockdevices'])
    cmd="""Get-Disk | Where-Object {$_.BusType -in 'USB','SD','MMC' -and !$_.IsBoot -and !$_.IsSystem} |
    ForEach-Object { $disk=$_; $parts=@($disk|Get-Partition -ErrorAction SilentlyContinue)
    $labels=@(); $letter=''
    foreach($part in $parts){ $vol=$part|Get-Volume -ErrorAction SilentlyContinue
      if($vol){$labels+=$vol.FileSystemLabel}
      if($part.PartitionNumber -eq 1 -and $part.DriveLetter -and $vol.FileSystemLabel -notin 'VTOYEFI','NVUNLOCK'){$letter=$part.DriveLetter} }
    if(-not $letter){foreach($part in $parts){if($part.DriveLetter){$letter=$part.DriveLetter;break}}}
    $state=if($labels -contains 'VTOYEFI' -and $labels -contains 'NVUNLOCK'){'system'}elseif($labels -contains 'VTOYEFI'){'ventoy'}else{'plain'}
    $root=if($letter){"$($letter):\\"}else{''}
    "$root|$($disk.UniqueId)|$($disk.Size)|$($disk.Number)|$state|$($disk.FriendlyName -replace '\\|','/')" }"""
    return [x for x in subprocess.check_output([pwsh_exe(),'-NoProfile','-Command',cmd],timeout=25,text=True).splitlines() if x.strip()]

def media_disks(identity):
    if identity and len(identity.split("|"))==7 and identity.endswith("|internal"):
        import local_boot
        return [local_boot.device_id(d) for d in local_boot.inventory()["separate"]]
    return disks()


def safe(root,rel):
    p=root
    for name in Path(rel).parts:
        p=p/name
        if p.is_symlink() or (hasattr(p,'is_junction') and p.is_junction()): raise ValueError('Link: '+str(name))
    if not p.resolve().is_relative_to(root.resolve()): raise ValueError('Path outside target')
    return p

def write(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(b); f.flush();os.fsync(f.fileno())
    try:
        os.replace(f.name,path)
        if path.read_bytes()!=b: raise IOError(str(path))
    finally:Path(f.name).unlink(missing_ok=True)

def once(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('Duplicate config key: '+k)
        d[k]=v
    return d

def managed_menu(path):
    if not path.exists():
        return True
    if path.stat().st_size > 262144:
        return False
    text=path.read_text(encoding="utf-8-sig")
    return text.startswith(MARK) or (text.startswith("# NVUNLOCKwVENTOY ") and
            any(path in text for path in ("/EFI/NVUNLOCK2/BOOTX64.EFI","($vtoydev,3)/EFI/NVUNLOCK/BOOTX64.EFI")) and "VTOY_RET" in text)


def boot_menu(source,target,seconds,checks=(),extra=""):
    if not set(checks)<=DIAGNOSTICS.keys():
        raise ValueError("Invalid diagnostics")
    source=source.replace("set timeout=10",f"set timeout={int(seconds)}")
    if target in LOCAL and target != "Windows":
        first=menu(target,checks).split('menuentry "Windows"')[0].removeprefix(MARK)
        source=source.replace('menuentry "',first+'menuentry "',1)
    elif checks:
        commands=_boot_diagnostics(checks, "    ")
        anchor="    if [ -f ($vtoydev,3)" if "    if [ -f ($vtoydev,3)" in source else "    search "
        source=source.replace(anchor,commands+anchor,1)
    return MARK+source+extra


def commit_files(root, files, guard, progress=None):
    # Each record specifies the real destination and a unique relative backup name.
    changed=[]
    for key,(path,data) in files.items():
        if path.exists() and path.stat().st_size > (64 if key.startswith("P3/") and key.endswith(".bin") else 4)*1024*1024:
            raise ValueError("Oversized configuration: "+key)
        old=path.read_bytes() if path.exists() else None
        if old != data:
            changed.append((key,path,old,data))
    if not changed:
        return "Unchanged"
    guard()
    dest=safe(root,'Backup/'+datetime.datetime.now().strftime('Profile-%Y%m%d-%H%M%S-%f'))
    dest.mkdir(parents=True,exist_ok=False)
    for key,_,old,_ in changed:
        if old is not None:
            write(safe(dest,key),old)
    write(dest/'missing.json',json.dumps([k for k,_,old,_ in changed if old is None]).encode())
    guard()
    attempted=[]
    try:
        for i,(key,path,old,data) in enumerate(changed):
            if progress:progress(int(100*i/len(changed)),key)
            if (path.read_bytes() if path.exists() else None) != old:
                raise ValueError("Changed during write: "+key)
            attempted.append((path,old))
            if data is None:
                from rc7_assets import DIRECT, loader_version
                if key!="P3/"+DIRECT or old is None or not loader_version(old):
                    raise ValueError("Cannot retire an unverified loader")
                path.unlink()
            else:
                write(path,data)
        guard()
        for key,(path,data) in files.items():
            if (path.read_bytes() if path.exists() else None)!=data:raise IOError("Readback mismatch: "+key)
    except Exception:
        guard()
        for path,old in reversed(attempted):
            if old is None:path.unlink(missing_ok=True)
            else:write(path,old)
        raise
    return str(dest)


def apply(root,target,seconds,gpu,oscode,keys,preview,iso='',identity=None,rescue=False,nvclean=None,variant='Unknown',vram='Unknown',deploy=False,style='keep',checks=(),wishlist=(),versions=None,installer_settings=None,ntfs_partition=None,progress=None,boot_files=None,guard=None,deployment=None,extra_files=None):
    target=str(target or ''); gpu=str(gpu or ''); oscode=str(oscode or ''); iso=str(iso or ''); style=str(style or 'keep'); variant=str(variant or 'Unknown'); vram=str(vram or 'Unknown')
    import mod_steps
    options = mod_steps.validate(deployment)
    mod_steps.overlay(options)
    if target not in TARGETS or not 0<=seconds<=600: raise ValueError('Boot target / seconds')
    if target=='Windows' and oscode!='W' or target not in ('Windows','YUMI') and oscode!='L':
        raise ValueError('boot Target does not fit the OS')
    if identity and (Path(identity.split('|')[0]).resolve()!=root.resolve() or identity not in media_disks(identity)):raise RuntimeError('USB changed')
    # Not a Ventoy/YUMI is necessary: Ventoy is standard of procedure and
    # is installed when re-created (Create-USB.ps1).
    root.mkdir(parents=True,exist_ok=True)
    if not managed_menu(safe(root,GRUB)):
        raise ValueError('Existing foreign F6 menu')
    cfg_path=safe(root,CFG);cfg_path.parent.mkdir(parents=True,exist_ok=True)
    if cfg_path.exists() and cfg_path.stat().st_size>1048576:raise ValueError('Oversized ventoy.json')
    data=json.loads(cfg_path.read_text(encoding='utf-8-sig'),object_pairs_hook=once) if cfg_path.exists() else {}
    if any(k.startswith('control_') for k in data):raise ValueError('Separate boot mode controls')
    managed={'VTOY_MENU_TIMEOUT','VTOY_DEFAULT_IMAGE','VTOY_DEFAULT_SEARCH_ROOT','VTOY_DEFAULT_MENU_MODE'}
    ctl=[{k:v} for obj in data.get('control',[]) for k,v in obj.items() if k not in managed]
    ctl.extend([{'VTOY_DEFAULT_SEARCH_ROOT':'/YUMI'},{'VTOY_DEFAULT_MENU_MODE':'1' if target=='YUMI' else '0'}])
    if target!='YUMI':
        if target=='Linux ISO':
            if not iso or not iso.lower().endswith('.iso') or any(c in iso for c in '\\:*?"<>|#\r\n') or '..' in iso or iso.startswith('/'):
                raise ValueError('Relative ISO path required under YUMI')
            if not safe(root,'YUMI/'+iso).is_file():raise ValueError('ISO is missing')
            default='/YUMI/'+iso
        else:
            # Ventoy opens its extension menu automatically. Index 0 is the selected OS.
            default='F6>0' if boot_files or rescue else 'F6>'+target
        ctl.extend([{'VTOY_DEFAULT_IMAGE':default},{'VTOY_MENU_TIMEOUT':str(seconds)}])
    extra=''
    if rescue:
        if target not in LOCAL or seconds<3:
            raise ValueError('Button 9 requires a local OS and at least 3 seconds')
        from recovery import verify_pe, stage_pe, RESCUE_MENU
        stage_pe(root)  # Build or load WinPE, copy to USB and verify
        verify_pe(root)
        extra=RESCUE_MENU.replace('@SIZE@',str(safe(root,'YUMI/Rescue/Rescue.iso').stat().st_size))
    data['control']=ctl
    if style not in ('keep','matrix','yumi'):raise ValueError('Design')
    if checks and target not in LOCAL:raise ValueError('Diagnosis only for local EFI launch targets')
    theme_files={}
    if style!='keep':
        file='Matrix' if style=='matrix' else 'YUMI'
        if style=='yumi' and not safe(root,'ventoy/theme/YUMI/theme.txt').is_file():raise ValueError('YUMI design is missing')
        if not isinstance(data.setdefault('theme',{}),dict):raise ValueError('Check individual theme first')
        data['theme']['file']='/ventoy/theme/'+file+'/theme.txt'
        if style=='matrix':
            for name in ('theme.txt','matrix.png','focus_c.png'):
                theme_files['ventoy/theme/Matrix/'+name]=(ROOT/'Matrix'/name).read_bytes()
    def encode(x):return json.dumps(x,ensure_ascii=False,indent=2).encode()
    notes=[]
    for x in read('catalog.json'):
        if x['key'] not in keys:continue
        candidate=select(x.get('releases',[]),preview)[0]
        notes.append({'key':x['key'],'name':x['name'],'state':classification(x,oscode,gpu),
                      'version':str(candidate[2].get('tag_name') or '') or None if candidate else None,'activated':False})
    from devices import nv_validate,nv_defaults
    if not set(wishlist)<={'usb','rebar','rebaruefi'}:raise ValueError('Pre-notification')
    import settings_model
    from ui_logic import default_keys as _dk
    from incompatible import compatibility as _compat
    from payloads import matches as _matches,pin as _pin
    _fam=gpu.split(' | ')[1] if ' | ' in gpu else gpu
    _disabled=sorted(_dk(read('catalog.json'),_fam,_matches,_pin,compatible=lambda x,f:_compat(x,f)[0])-set(keys))
    plan=dict(installer_settings=settings_model.validate(installer_settings or settings_model.defaults()),wishlist=sorted(set(wishlist)),style=style,checks=sorted(set(checks)),variant=variant,vram=vram,nvclean=nv_validate(nvclean if nvclean is not None else nv_defaults()),preview=preview,ntfs_partition=__import__('partitions').validate_option(ntfs_partition),gpu=gpu,os=oscode,boot=target,seconds=seconds,iso=iso,rescue=rescue,selection_complete=True,disabled=_disabled,projects=notes)
    if deployment is not None:
        plan['deployment']=options
    hint=' | Press 9 once in the first menu for GPU BIOS Rescue' if rescue else ''
    files={**theme_files,GRUB:(menu(target if target in LOCAL else 'Windows',checks)+extra).encode(),PLAN:encode(plan),
          'Start.txt':f'{gpu} | {target} | {seconds}s (YUMI: manual) | Esc: YUMI{hint} | No automatic mods\n'.encode(),
          CFG:encode(data)}
    if rescue:
        editor='Programs and Scripts/Studio-Config.ps1'
        src=(ROOT/'Studio-Config.ps1').read_bytes()
        previous=safe(root,editor)
        if previous.exists():
            import hashlib
            if previous.stat().st_size>262144:raise ValueError("Check existing USB editor")
            old=previous.read_bytes()
            # Historical R5 editors. The file transaction backs up known predecessors.
            known={"0465fba5dc1808f007f7e466a8864dab8acf91fd58b24c6c64a0fd56e6a1bd5f",
                   "3a3f567b93c4c746b09dfa3b8d4d023bf127cf3f4fc3b953b84ccc500e726125",
                   "ce4b6cb0230fb04d89b8516d8da4aa06361ab8479b1f1cc3f9d901cc94e1bf34"}
            if (hashlib.sha256(old).hexdigest() not in known and
                    old.decode("utf-8-sig").splitlines()!=src.decode("utf-8-sig").splitlines()):
                raise ValueError("Check existing USB editor before replacing it")
        files[editor]=src
    if deploy:
        from payloads import manifest,assemble,status,eligible,vulkan_profile
        keys=eligible(keys,oscode,gpu)
        if versions is not None:
            from releases import resolvable
            expected=resolvable(keys,oscode)
            if set(versions)!=expected:
                raise ValueError('Package Selection Changed: missing '+(', '.join(sorted(expected-set(versions))) or '-')+', unexpected '+(', '.join(sorted(set(versions)-expected)) or '-')+'. Reload and rewrite packages.')
            plan['resolved']=versions
        selection=manifest(keys,oscode,preview,versions)
        import delivery
        files.update(delivery.files(selection,options))
        if extra_files:
            for rel, contents in extra_files.items():
                if not rel.startswith("Scripts/") or ".." in rel or rel in files:
                    raise ValueError("Inadmissible scripting objective")
                files[rel]=contents
        for x in notes:
            x['delivery']=status(x['key'],oscode,preview,gpu)
            if x['key'] in selection['packages']:x['version']=selection['packages'][x['key']]['version']
        files.update(vulkan_profile(keys,oscode))
        files[PLAN]=encode(plan)
        if len(files[PLAN])>256000:raise ValueError("Profile over 256 kB. Take less configuration files.")
        files['GPU-Tools/session.json']=encode(selection)
        from recovery import stage
        packages=assemble(keys,oscode,preview,root,versions,paths_only=True)
        if guard:guard()
        for rel,source in packages.items():
            expected=next(item["sha256"] for item in selection["packages"].values() if item["file"]==rel)
            stage(source,safe(root,rel),expected)
    def check():
        if guard:guard()
        elif identity and identity not in media_disks(identity):raise RuntimeError("USB changed")
    if boot_files:
        nv,config,source,upgrade=boot_files
        files[GRUB]=boot_menu(source,target,seconds,checks,extra).encode()
    if rescue:
        from recovery import check_first_menu, PE
        check_first_menu(data, files[GRUB].decode(), safe(root,PE).stat().st_size)
    records={key:(safe(root,key),data) for key,data in files.items()}
    if boot_files:
        from rc7_assets import usb_records
        records.update(usb_records(nv,config,upgrade))
        # Publish the menu only after the P3 payload and configuration are verified.
        for key in (GRUB, CFG):
            records[key]=records.pop(key)
    return commit_files(root,records,check,progress)
