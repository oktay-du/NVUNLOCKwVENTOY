from ui_language import tr
from catalog import pwsh_exe
"""Per-user setup. No registry, device or boot changes."""
import os, sys, subprocess, shutil, tempfile, hashlib
from pathlib import Path
import tkinter as tk
from tkinter import messagebox,ttk

def deploy(source,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(delete=False,dir=target.parent) as t:
        tmp=Path(t.name)
    try:
        shutil.copyfile(source,tmp)
        def sha(f):
            with f.open('rb') as s:return hashlib.file_digest(s,'sha256').digest()
        if sha(tmp)!=sha(source):raise IOError('Copy verification failed')
        tmp.replace(target)
    finally:tmp.unlink(missing_ok=True)

def start(main):
    source=Path(sys.executable).resolve()
    dest=Path(os.environ['LOCALAPPDATA'])/'Programs/NVUNLOCKwVENTOY/NVUNLOCKwVENTOY.exe'
    if source==dest.resolve():return main()
    root=tk.Tk()
    from look import theme
    theme(root)
    root.title(tr('NVUNLOCKwVENTOY · Windows-Setup'))
    panel=ttk.Frame(root,padding=24);panel.pack()
    ttk.Label(panel,text=tr('NVUNLOCKwVENTOY'),style='Header.TLabel').pack(anchor='w')
    ttk.Label(panel,text=tr('Install for this user account or start directly.\nStudio checks the GPU at start. SSDiag uses a driver for a short time.'),padding=(0,12)).pack(anchor='w')
    ttk.Label(panel,text=tr(str(dest)),wraplength=480).pack(anchor='w',pady=6)
    run=[]
    def launch():
        run.append(True);root.destroy()
    def install():
        if dest.exists() and not messagebox.askyesno(tr('Update'),tr('Replace existing program file?')):return
        try:
            package=source.with_name("Maintenance.zip")
            if package.is_file():
                from maintenance_uki import BASE_SHA
                with package.open("rb") as stream:
                    if hashlib.file_digest(stream,"sha256").hexdigest()!=BASE_SHA:
                        raise ValueError("Maintenance package does not fit the Studio version.")
                deploy(package,dest.with_name(package.name))
            virtual=source.with_name("VirtualBoot.zip")
            if virtual.is_file():
                from virtual_start import bundle
                with bundle(virtual):
                    deploy(virtual,dest.with_name(virtual.name))
            deploy(source,dest)
            cmd=r"""$ErrorActionPreference='Stop'
$path=Join-Path ([Environment]::GetFolderPath('Programs')) 'NVUNLOCKwVENTOY.lnk'
$s=(New-Object -ComObject WScript.Shell).CreateShortcut($path)
$s.TargetPath=$env:NV_TARGET
$s.WorkingDirectory=Split-Path $env:NV_TARGET
$s.Save()"""
            subprocess.run([pwsh_exe(),'-NoProfile','-NonInteractive','-Command',cmd],check=True,
                           env={**os.environ,'NV_TARGET':str(dest)},creationflags=subprocess.CREATE_NO_WINDOW)
        except Exception as e:
            messagebox.showerror(tr('Setup'),str(e));return
        messagebox.showinfo(tr('Setup'),tr('Installation and Start Menu Link Completed.'))
        launch()
    ttk.Button(panel,text=tr('Install and open'),style='Go.TButton',command=install).pack(fill='x',pady=5)
    ttk.Button(panel,text=tr('Run without installing'),command=launch).pack(fill='x')
    root.mainloop()
    if run:main()
