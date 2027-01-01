"""Staging and backup only. Neither firmware nor flash utilities are run."""
from ui_language import tr
from pathlib import Path
import os, re, json, shutil, tempfile, subprocess, hashlib, csv
from catalog import ROOT as ASSETS, DATA as ROOT, pwsh_exe
from profiles import safe, write, disks

PE='YUMI/Rescue/Rescue.iso'
RESCUE_MENU=r'''
menuentry "Press 9 for GPU BIOS Rescue" --hotkey=9 {
    unset timeout
    terminal_output console
    echo "Opening GPU BIOS Rescue. No flash has started."
    set vt_chosen_path="/YUMI/Rescue/Rescue.iso"
    set vt_chosen_size=@SIZE@
    unset vtMemDiskBoot
    set vt_chosen_name="Rescue.iso"
    if [ -f "${vtoy_iso_part}${vt_chosen_path}" ]; then
        if vt_check_password "$vt_chosen_path"; then
            return
        fi
        vt_parse_iso_volume "${vtoy_iso_part}${vt_chosen_path}" vt_system_id vt_volume_id vt_volume_space
        set ventoy_fs_probe=udf
        if [ -d (loop)/ ]; then
            loopback -d loop
        fi
        loopback loop "${vtoy_iso_part}${vt_chosen_path}"
        get_os_type (loop)
        if [ "$grub_platform" = "pc" ]; then
            legacy_iso_menu_func "$vtoy_iso_part" "$vt_chosen_path"
        else
            uefi_iso_menu_func "$vtoy_iso_part" "$vt_chosen_path"
        fi
    else
        echo "WinPE missing - no changes"
        sleep 5
    fi
}
'''

def check_first_menu(settings, menu, size):
    """Check the automatic extension menu and a unique, direct rescue hotkey."""
    if any(k.startswith("control_") for k in settings):
        raise ValueError("Separate boot mode controls")
    control = {}
    for item in settings["control"]:
        for key, value in item.items():
            if key in control and key in ("VTOY_DEFAULT_IMAGE","VTOY_MENU_TIMEOUT","VTOY_DEFAULT_MENU_MODE"):
                raise ValueError("Duplicate boot setting")
            control[key] = value
    if (not 3 <= int(control.get("VTOY_MENU_TIMEOUT", 0)) <= 600
            or control.get("VTOY_DEFAULT_IMAGE") != "F6>0"
            or control.get("VTOY_DEFAULT_MENU_MODE") != "0" or size <= 0
            or menu.count("--hotkey=9") != 1
            or RESCUE_MENU.replace("@SIZE@", str(size)) not in menu):
        raise ValueError("Rescue must open with 9 in the first menu")


def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def stage(src,dest,expected):
    if not re.fullmatch('[a-fA-F0-9]{64}',expected) or digest(src)!=expected.lower():
        raise ValueError('SHA-256 mismatch')
    if dest.exists():
        if digest(dest)==expected.lower():return
        raise FileExistsError('Existing version differs. Preserve and review it first.')
    dest.parent.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(dest.parent).free<src.stat().st_size+16*1024*1024:raise IOError('Space')
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as f:tmp=Path(f.name)
    try:
        shutil.copyfile(src,tmp)
        if digest(tmp)!=expected.lower():raise IOError('Readback mismatch')
        tmp.rename(dest)
    finally:tmp.unlink(missing_ok=True)

def archive(root,src,kind,pci,driver,expected):
    if kind not in ('Firmware','Original-ROM','Flash-Tool','Driver'):raise ValueError(kind)
    if not re.fullmatch('[0-9A-F]{4}-[0-9A-F]{8}',pci):raise ValueError('PCI ID and subsystem required')
    if not re.fullmatch(r'\d{3}\.\d{2}(?:\.\d{1,3})?',driver):raise ValueError('Driver status missing')
    allowed={'Firmware':('.bin','.fw'),'Original-ROM':('.rom','.bin'),'Driver':('.exe','.zip'),'Flash-Tool':('.zip','.exe')}
    if src.suffix.lower() not in allowed[kind]:raise ValueError('File type')
    supplied=bool(expected)
    expected=expected or digest(src)
    name=f'Vault/{pci}/{driver}/{kind}/{expected.lower()}'
    if not re.fullmatch('[a-fA-F0-9]{64}',expected):raise ValueError('SHA-256')
    dest=safe(root,name+'/payload'+src.suffix.lower())
    if not src.stat().st_size:raise ValueError('Empty file')
    stage(src,dest,expected)
    write(safe(root,name+'/metadata.json'),json.dumps(dict(file=src.name,sha256=expected.lower(),kind=kind,
          device=pci,driver=driver,active=False,reference_supplied=supplied,compatibility='unverified'),indent=2).encode())
    return dest

def rescue_inputs():
    from rescue_store import ORIGINALS
    records=[]
    for path in sorted(ORIGINALS.glob("*.rom")):
        value=digest(path)
        if value != path.with_suffix(".sha256").read_text(encoding="ascii").strip():
            raise ValueError("Original ROM changed")
        records.append({"board":path.stem,"hash":value})
    data=json.dumps(records,sort_keys=True).encode()
    key=hashlib.sha256(data+(ASSETS/"Rescue-Menu.ps1").read_bytes()+
                       (ASSETS/"Build-WinPE.ps1").read_bytes()).hexdigest()
    return ROOT/"Private/R5/Rescue.iso",data,key


def local_pe():
    iso,_,key=rescue_inputs()
    marker=iso.with_suffix(".inputs")
    if (iso.is_file() and iso.stat().st_size>50*1024*1024 and marker.exists()
            and marker.read_text(encoding="ascii")==key and iso.with_suffix(".iso.sha256").exists()
            and digest(iso)==iso.with_suffix(".iso.sha256").read_text(encoding="ascii").strip().lower()):
        return iso


def ensure_pe():
    iso=local_pe()
    if iso:return iso
    if os.name!='nt':raise ValueError('WinPE is missing: Build-WinPE.ps1 Executing on Windows')
    iso,data,key=rescue_inputs()
    if shutil.disk_usage(ROOT).free<5*1024**3:raise OSError("WinPE: 5 GiB free space required")
    write(iso.parent/"Originals.json",data)
    script=ASSETS/'Build-WinPE.ps1'
    subprocess.run([pwsh_exe(),'-NoProfile','-File',str(script),'-OutputRoot',str(iso.parent)],check=True)
    if not iso.exists() or digest(iso)!=iso.with_suffix(".iso.sha256").read_text(encoding="ascii").strip().lower():
        raise ValueError("WinPE validation failed")
    write(iso.with_suffix(".inputs"),key.encode())
    return iso


def stage_pe(root):
    iso=ensure_pe()
    side=iso.with_suffix('.iso.sha256')
    expected=side.read_text(encoding='ascii').strip().lower() if side.exists() else digest(iso)
    dest=safe(root,PE)
    if dest.exists() and digest(dest)!=expected:
        import uuid
        new=dest.with_name("Rescue-"+uuid.uuid4().hex+".tmp")
        stage(iso,new,expected)
        os.replace(new,dest)
    else:
        stage(iso,dest,expected)
    write(safe(root,PE+'.sha256'),expected.encode())
    safe(root,'Programs and Scripts').mkdir(exist_ok=True)

def verify_pe(root):
    iso=safe(root,PE)
    if not iso.is_file() or not iso.stat().st_size:raise ValueError('WinPE is missing')
    actual=digest(iso)
    for ref in [safe(root,PE+'.sha256')]:
        if ref.exists() and actual!=ref.read_text(encoding='ascii').strip().lower():
            raise ValueError('WinPE checksum deviates')

def check_driver(current,minimum,maximum):
    def version(v):
        if not re.fullmatch(r'[0-9]{3}\.[0-9]{2}(?:\.[0-9]{1,3})?',v):
            raise ValueError('Driver format e.g. 580.00')
        return (tuple(map(int,v.split('.')))+(0,))[:3]
    if not minimum and not maximum:return 'No version specification'
    v=version(current)
    lo=version(minimum) if minimum else (0,0,0)
    hi=version(maximum) if maximum else (999,99,999)
    if lo>hi:raise ValueError('Version range reversed')
    if v<lo:return 'Drivers too old'
    if v>hi:return 'Drivers to New'
    return 'Check the drivers in the area of hardware and firmware separately.'

def open_cleanstall():
    script=r"""
    $ErrorActionPreference='Stop'
    $exe=Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'NVCleanstall\NVCleanstall.exe'
    $s=Get-AuthenticodeSignature -LiteralPath $exe
    if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'CN=TechPowerUp LLC(,|$)') {throw 'Invalid signature'}
    Start-Process -FilePath $exe
    """
    subprocess.run([pwsh_exe(),'-NoProfile','-NonInteractive','-Command',script],check=True)

def open_panel(parent,usb,identities,hw,settings=None):
    from devices import nv_defaults,nv_validate
    if settings is None:settings=nv_defaults()
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog,simpledialog
    win=tk.Toplevel(parent)
    win.title(tr('Driver · Archives · Rescue'))
    win.transient(parent);win.grab_set()
    pane=ttk.Frame(win,padding=16);pane.pack(fill='both',expand=True)
    match=re.match(r'([0-9A-F]{4}) \| .+ \| ([0-9A-F]{8})$',hw)
    pci=tk.StringVar(value='-'.join(match.groups()) if match else '')
    driver=tk.StringVar()
    try:
        rows=csv.reader(subprocess.check_output(['nvidia-smi','--query-gpu=pci.device_id,pci.sub_device_id,driver_version','--format=csv,noheader'],text=True,timeout=5).splitlines())
        for a,b,c in rows:
            if a.strip()[2:6]+'-'+b.strip()[2:] == pci.get():driver.set(c.strip())
    except (OSError,subprocess.SubprocessError,ValueError):pass
    def label(s):ttk.Label(pane,text=tr(s),wraplength=600).pack(anchor='w',pady=4)
    def run(fn):
        try:fn()
        except Exception as e:messagebox.showerror(tr('Canceled operation'),str(e),parent=win)
    def btn(s,fn):ttk.Button(pane,text=tr(s),command=lambda:run(fn)).pack(fill='x',pady=3)
    def volume():
        if usb not in identities or identities[usb] not in disks():raise ValueError('Re-select USB target')
        return Path(identities[usb].split('|')[0])
    label(f'Target {usb or "–"}   ·   {hw or "Select GPU"}')
    for title,val in [('PCI ID and subsystem, e.g. 28A0-13B91462',pci),('Driver status of the target device',driver)]:
        label(title);ttk.Entry(pane,textvariable=val).pack(fill='x')
    limits=ttk.Frame(pane);limits.pack(fill='x')
    low,high=tk.StringVar(),tk.StringVar()
    for title,var in [('First version',low),('Last version',high)]:
        ttk.Label(limits,text=tr(title)).pack(side='left')
        ttk.Entry(limits,textvariable=var,width=10).pack(side='left',padx=5)
    def result():return check_driver(driver.get().strip(),low.get().strip(),high.get().strip())
    ttk.Button(limits,text=tr('Examination of area'),command=lambda:run(lambda:messagebox.showinfo(tr('Driver'),result(),parent=win))).pack(side='left')
    label('NVCleanstall target profile · Apply values manually in the manufacturer’s program')
    opts=ttk.Frame(pane);opts.pack(fill='x')
    checks={}
    for i,(key,title) in enumerate([('nvenc','NVENC received'),('audio','Install HD Audio'),('keepalive','Audio Keepalive an'),('msi','MSI-Interrupts an'),('disable_ansel','Ansel deactivation')]):
        checks[key]=tk.BooleanVar(value=settings['options'][key])
        ttk.Checkbutton(opts,text=tr(title),variable=checks[key]).grid(row=i//2,column=i%2,sticky='w')
    priority=ttk.Combobox(opts,values=['Default','Low','Normal','High'],state='readonly',width=10)
    priority.set(settings['priority']);priority.grid(row=3,column=1,sticky='w')
    ttk.Label(opts,text=tr('Interrupt priority')).grid(row=3,column=0,sticky='w')
    def profile():
        values={k:v.get() for k,v in checks.items()}
        if values['keepalive'] and not values['audio']:raise ValueError('Keepalive requires HD audio')
        return dict(device=pci.get(),driver=driver.get(),minimum=low.get(),maximum=high.get(),check=result(),
                    options=values,priority=priority.get() if values['msi'] else None,applied=False)
    def checklist():
        data=profile()
        f=filedialog.asksaveasfilename(parent=win,defaultextension='.json',initialfile='DriverProfile.json')
        if f:write(Path(f),json.dumps(data,ensure_ascii=False,indent=2).encode())
    actions=ttk.Frame(pane);actions.pack(fill='x')
    for title,fn in [('Export profile',checklist),('Open NVCleanstall',open_cleanstall)]:
        ttk.Button(actions,text=tr(title),command=lambda f=fn:run(f)).pack(side='left')
    def transfer():
        data=profile()
        if not messagebox.askyesno(tr('NVCleanstall'),tr('Only visible, clearly recognized check marks? Do not click or install.'),parent=win):return
        proc=subprocess.run([pwsh_exe(),'-NoProfile','-File',str(ASSETS/'NVClean-Options.ps1')],
                env={**os.environ,'STUDIO_OPTIONS':json.dumps(data)},capture_output=True,text=True,errors='replace',timeout=30)
        if proc.returncode:raise ValueError(proc.stderr[:500])
        messagebox.showinfo(tr('NVCleanstall'),proc.stdout,parent=win)
    ttk.Button(actions,text=tr('Put ticks'),command=lambda:run(transfer)).pack(side='left')
    def ddu():
        from packages import get_ddu
        root=volume()
        src,h=get_ddu()
        if volume()!=root:raise ValueError('USB changed')
        stage(src,safe(root,'Windows-Tools/DDU/'+src.name),h)
        messagebox.showinfo(tr('DDU'),tr('Setup in Windows-Tools/DDU saved. Use only in target windows.'),parent=win)
    ttk.Button(actions,text=tr('DDU setup on USB'),command=lambda:run(ddu)).pack(side='left')
    kind=ttk.Combobox(pane,values=['Original-ROM','Flash-Tool','Driver','Firmware'],state='readonly')
    kind.current(0);kind.pack(fill='x',pady=4)
    def save():
        root=volume()
        f=filedialog.askopenfilename(parent=win)
        if not f:return
        h=simpledialog.askstring(tr('SHA-256'),tr('Optional comparative value · Leave blank for automatic calculation'),parent=win)
        if h is not None and volume()==root:
            dest=archive(root,Path(f),kind.get(),pci.get().upper(),driver.get(),h.strip())
            messagebox.showinfo(tr('Archived, not activated'),str(dest),parent=win)
    btn('File versioned to archive on USB',save)
    label('Rescue: Create ISO once locally from Windows ADK, copy it, then activate button 9 in the main window and write profile.')
    def build():
        if not messagebox.askyesno(tr('WinPE'),tr('Only start the local ADK build with administrator rights?'),parent=win):return
        subprocess.run([pwsh_exe(),'-NoProfile','-Command', '''$ErrorActionPreference='Stop'
$p=Start-Process -FilePath (Get-Process -Id $PID).Path -Verb RunAs -Wait -PassThru -ArgumentList ('-NoProfile -File "' + $env:STUDIO_BUILD + '"')
exit $p.ExitCode'''],env={**os.environ,'STUDIO_BUILD':str(ASSETS/'Build-WinPE.ps1')},check=True)
        messagebox.showinfo(tr('WinPE'),tr('ISO created'),parent=win)
    def copy():
        stage_pe(volume());messagebox.showinfo(tr('WinPE'),tr('USB copy checked. Write profile separately.'),parent=win)
    btn('Creating WinPE Locally',build);btn('Copy WinPE on selected stick',copy)
    def accept():
        val=nv_validate(dict(options={k:v.get() for k,v in checks.items()},priority=priority.get()))
        settings.update(val)
        win.destroy()
    if os.name!='nt':
        for group in (actions,pane):
            for w in group.winfo_children():
                if isinstance(w,ttk.Button) and w.cget('text') in ('Open NVCleanstall','Put ticks','DDU setup on USB','Creating WinPE Locally'):
                    w.configure(state='disabled')
    btn('Adopt Options in Profile · back',accept)
