from ui_language import tr
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from scroll_dialog import ask_scroll, show_scroll
import sys, subprocess, json
from catalog import ROOT, APP_DIR, script_path, read, select, detect, classification, refresh, pwsh_exe
from devices import nv_defaults,nv_validate,board_ids,models_for,variants,validate
from profiles import once,safe,write,TARGETS, disks, apply, Path, identity_key, usb_label

from payloads import manifest,pin,status,LOGIN,LOCKED,assemble,eligible,matches,placeholders
import session_tools
import settings_model
from settings_ui import SettingsPage
from ui_logic import ISO_HELP,stick_decision,default_keys,status_label,merge_profile_selection
from active_badge import make_toggle,tree_pick,badge_state
from incompatible import compatibility,boot_order,render_disabled,boot_module_compatibility
from categories import CATEGORIES,category_of,group_items,category_state,toggle_category,apply_category_toggle
import bios_driver as bd
import partitions as part
import usb_modes
import local_boot
import boot_review
import front_wizard
import install_methods
import next_start
from profiles import media_disks
import studio_ui as ui
import help_pages
import registry_scripts as rs
import perf
import mod_matrix
import mod_steps
import delivery
import mod_editor
import profile_store, usb_pick
import mod_pages
import gpu_config, device_profile
import os_scripts
from scrollframe import ScrollFrame
from gpu_picker import vendor_family,Card,U,records,choose,Filters,restore_card,check_card

def _ensure_admin():
    # Direktstart python Studio.py: Restart as an admin (UAC), Other
    # Failed Create USB/Ventoy without visible reason.
    if sys.platform!='win32':return True
    import ctypes,os
    try:
        if ctypes.windll.shell32.IsUserAnAdmin():return True
    except Exception:return True
    if os.environ.get('NVUNLOCK_ELEVATED')=='1':return True
    os.environ['NVUNLOCK_ELEVATED']='1'
    params=' '.join('"'+a+'"' for a in ([] if getattr(sys,'frozen',False) else [__file__])+sys.argv[1:])
    rc=ctypes.windll.shell32.ShellExecuteW(None,'runas',sys.executable,params,None,1)
    return rc>32

def main(smoke=False):
    if not smoke and not _ensure_admin():return
    root=tk.Tk()
    root.title(tr('NVUNLOCKwVENTOY  ·  Studio | GPU mod installer + SSH'))
    from look import theme
    theme(root)
    root.minsize(820,540);root.geometry(f"{min(1140,root.winfo_screenwidth()-80)}x{min(740,root.winfo_screenheight()-120)}")  # fits without full screen, scroll pages
    # Unified header: one row, grouped (Mods | Tools | Help), clear labels, tooltips.
    from header_nav import build_header
    import gpu_mod_ui, pc_tools, mod_library_ui

    def rescue_rehearsal():
        import subprocess
        try:
            subprocess.Popen([pwsh_exe(), "-NoProfile", "-File", str(script_path("Rescue-Menu.ps1")),
                              "-Rehearse"], creationflags=getattr(subprocess,"CREATE_NEW_CONSOLE",0))
        except OSError as exc:
            messagebox.showerror(tr("Rescue voice test"),str(exc),parent=root)

    import tab1_layout as t1
    from diagnostic_ui import Diagnostics
    def review_diagnostics():
        book.select(settingspage)
        settings_ui._config_dialog(settings_model.BY_KEY['unlocker_pass1'])
    def diagnostic_subject():
        kind,d=local_choice()
        if kind=='existing' or (kind=='once' and d and d.get('kind')=='managed'):return None,Path(d['root'])
        return identities.get(usb.get()),None
    diagnostics=Diagnostics(root,diagnostic_subject,review_diagnostics,lambda:writing_usb)
    build_header(root,{
        'diagnostic_label':diagnostics.label,
        'programs':lambda:programs_window(),
        'app_mods':lambda:gpu_mod_ui.open_dialog(root, " ".join((current().family,current().variant,models.get(current().dev,""))),osbox.get()),
        'library':lambda:mod_library_ui.open_dialog(root),
        'voice':rescue_rehearsal,
        'remote':lambda:pc_tools.open_dialog(root),
        'overview':lambda:overview_window(),
        'nahimic_windows':lambda:mod_page_window('nahimic_windows'),
        'software':lambda:mod_page_window('software'),
        'hardware':lambda:mod_page_window('hardware'),
        'driver':lambda:driver_window(),
        'bios':lambda:bios_window(),
        'registry':lambda:registry_window(),
        'plan':lambda:edit_plan(),
        'local_package':lambda:install_local(),
        'session_on':lambda:session(True),
        'session_off':lambda:session(False),
        'diagnostics':diagnostics.open,
        'help':lambda:ui.help_window(root,book.index('current'),lambda:help_pages.open_help(root)),
    })
    nav=ttk.Frame(root,padding=12);nav.pack(fill='x',side='bottom')
    book=ttk.Notebook(root);book.pack(fill='both',expand=True,padx=16)
    pages=[]
    for number,title in enumerate(ui.STEPS,1):
        tab=ttk.Frame(book,padding=(10,6))
        book.add(tab,text=tr(f'{number}   {title}'))
        pages.append(tab)
    panel,bootpage,apps,settingspage,review=pages
    _sp=ScrollFrame(panel);_sp.pack(fill='both',expand=True);panel=_sp.inner
    _sb=ScrollFrame(bootpage);_sb.pack(fill='both',expand=True);bootpage=_sb.inner
    settings_ui=SettingsPage(settingspage);settings_ui.pack(fill='both',expand=True)  # FIX Tab4 empty: Frame was never packed
    plan_options=mod_steps.validate()
    style=tk.StringVar(value='keep')
    remember={'usb':tk.BooleanVar(value=True),'rebar':tk.BooleanVar(),'rebaruefi':tk.BooleanVar()}
    boot_toggles={}
    cat_vars={k:tk.BooleanVar(value=True) for k,_ in CATEGORIES}  # Page2: Categories enabled by default
    cat_toggles={}
    cat_counts={}
    def boot_compat(key):
        try:return boot_module_compatibility(key,current().family,remember['usb'].get(),{'ventoy':rescue.get()})[0]
        except Exception:return True
    def wishlist():return [k for k,v in remember.items() if v.get() and boot_compat(k)]  # incompatible: boot disabled, not loaded
    checks={k:tk.BooleanVar(value=True) for k in ('pci','display')}
    def checked():return [k for k,v in checks.items() if v.get()]
    items=read('catalog.json')
    search_index=perf.SearchIndex(items)
    models=read('models.json')
    active=set()
    nv=nv_defaults()
    def line(parent=None):
        r=ttk.Frame(parent if parent is not None else panel);r.pack(fill='x',pady=3);return r
    def box(r,title,values,width,editable=False,**opts):
        widget=ttk.Combobox(r,values=values,width=width,state='normal' if editable else 'readonly')
        if values:widget.current(0)
        return ui.field(r,title,widget,**opts)
    setup_choice=tk.StringVar(value=part.DEFAULT_SETUP)
    setup_row=line(panel)
    for value,title in (('minimal','Minimal setup'),('standard','Standard setup')):
        ttk.Radiobutton(setup_row,text=tr(title),variable=setup_choice,value=value,command=lambda:apply_setup()).pack(side='left',padx=5)
    setup_hint=ttk.Label(setup_row,style='Quiet.TLabel',anchor='w',width=1)
    setup_hint.pack(side='left',fill='x',expand=True,padx=6)
    gpu_group=t1.group(panel,'gpu')
    first=line(gpu_group)
    mode=box(first,'Target',['This PC','Another PC'],12)
    adapter=box(first,'Local GPU',[],25,weight=4)
    osbox=box(first,'Operating system',['Windows','Linux'],11)
    specs=line(gpu_group)
    hw=box(specs,'GPU family',[U],15,True,weight=2)
    variant=box(specs,'Variant',[U],13)
    memory=box(specs,'VRAM',[U],10)
    ids=line(gpu_group)
    id_fields=ttk.Frame(ids)
    devid=box(id_fields,'Device ID (DEV)',[U],12,True,tip='Graphics card PCI device identifier')
    board=box(id_fields,'Board ID (SUBSYS)',[U],14,True,tip='Identifier of the specific board variant')
    profile_group=t1.group(panel,'profile')
    profilebar=line(profile_group)
    usb_group=t1.group(panel,'usb')
    method_row=line(usb_group)
    second=line(usb_group)
    local_mode=tk.BooleanVar(value=False)
    local_choices={}
    layout={}
    scan_id=0
    def local_choice():
        return local_choices.get(usb_name.get(),('system',None)) if local_mode.get() else ('usb',None)
    usb_name=tk.StringVar()
    usb=ttk.Combobox(second,state='readonly',textvariable=usb_name,width=26)
    starts=line(usb_group)
    target=box(starts,'Boot target',TARGETS,12)
    seconds=ui.field(starts,'Waiting period (s)',ttk.Spinbox(starts,from_=0,to=600,width=6))
    seconds.set(10)
    iso=box(starts,'Default ISO (optional)',[],22,True,weight=3,tip=ISO_HELP)
    part_group=t1.group(panel,'partitions')
    usb_mode=tk.StringVar(value='update')
    mode_row=line(part_group)
    mode_buttons={}
    for value,title in [('update','Update files'),('preserve','Keep data (slow)'),('recreate','Delete all partitions')]:
        mode_buttons[value]=ttk.Radiobutton(mode_row,text=tr(title),variable=usb_mode,value=value)
        mode_buttons[value].pack(side='left',padx=3)
    mode_hint=ttk.Label(part_group)
    mode_hint.pack(fill='x',padx=4,pady=4)
    maintenance_row=ttk.Frame(part_group)
    pause_paragon=tk.BooleanVar(value=False)
    def minimal_usb():
        return setup_choice.get()=='minimal' and not local_mode.get() and usb_mode.get() in ('recreate','preserve')
    def show_preservation():
        try:
            if usb.get() not in identities:raise ValueError('Please select a USB drive.')
            plan=usb_modes.preserve_report(identities[usb.get()],minimal=minimal_usb())
            show_scroll(root,'Check USB · No amendment',usb_modes.describe_plan(plan)+'\n\nDie Package size is checked separately before installation.')
        except Exception as exc:messagebox.showwarning(tr('Check USB'),str(exc),parent=root)
    inspect_plan=ttk.Button(maintenance_row,text=tr('Checking the location'),command=show_preservation)
    make_toggle(maintenance_row,'Paragon app and service pause, then restart',pause_paragon).pack(side='left',padx=3)
    ntfs_on=tk.BooleanVar(value=False)
    ntfs_row=ttk.Frame(part_group)
    make_toggle(ntfs_row,'Own NTFS data partition at end',ntfs_on).pack(side='left',padx=3)
    ntfs_gib=ttk.Spinbox(ntfs_row,from_=0,to=4000,increment=1,width=7)
    ntfs_gib.set(0);ntfs_gib.pack(side='right')
    ttk.Label(ntfs_row,text=tr('Size in GiB (0 = Rest)')).pack(side='right',padx=5)
    def ntfs_option():return part.validate_option({'enabled':ntfs_on.get(),'gib':float(ntfs_gib.get() or 0)})
    def ntfs_plan_text(mode=None):
        if (mode or usb_mode.get())=='update':return 'Existing partitions remain unchanged.'
        if (mode or usb_mode.get())=='preserve':
            return 'Keep P1 and P2 VTOYEFI + P3 NVUNLOCK in the open area. exFAT only with available space behind P1.'
        total=None
        try:
            if usb.get() in identities:total=int(identities[usb.get()].split('|')[2])/1024**3
        except Exception:total=None
        return part.render(total,ntfs_option(),setup='standard') if total else part.question_text(ntfs_option())+'\nP1 exFAT Ventoy (Auto-Scan) · P2 VTOYEFI FAT16 32 MiB · P3 NVUNLOCK FAT32 512 MiB'+(' · P4 DATA NTFS at the end' if ntfs_on.get() else ' · No P4')
    panel=apps
    ttk.Label(panel, text=tr('GitHub downloads grant no extra rights. Check each provider’s license before use or redistribution.'), wraplength=730).pack(anchor='w', padx=3, pady=(0, 3))
    third=line()
    pre=tk.BooleanVar(value=True)  # Preview/Preview Default ON, not just Stable
    online=tk.BooleanVar(value=True)
    make_toggle(third,'GitHub live',online).pack(side='left',padx=3)
    def resolve_packages():
        if not online.get():return None
        from releases import latest
        info.set('Checking suitable releases of GitHub …');root.update_idletasks()
        try:return latest(eligible(active,osbox.get()[0],gpu()),osbox.get()[0],pre.get())
        except Exception as exc:
            info.set('Live query failed')
            raise ValueError(str(exc)+' · Offline only with GitHub deactivated live') from exc
    make_toggle(third,'Pre-releases',pre,command=lambda:show()).pack(side='left',padx=3)
    search_row=line()
    ttk.Label(search_row,text=tr('Search packages   Ctrl + F')).pack(side='left',padx=3)
    search_term=tk.StringVar()
    flt=ttk.Entry(search_row,textvariable=search_term,width=24)
    flt.pack(side='left',fill='x',expand=True,padx=5)
    scope=ttk.Combobox(search_row,values=('All packages','Compatible','Selected','Incompatible'),width=13,state='readonly')
    scope.current(0);scope.pack(side='left',padx=3)
    scope.bind('<<ComboboxSelected>>',lambda event:show())
    hits=tk.StringVar()
    ttk.Label(search_row,textvariable=hits,style='Quiet.TLabel').pack(side='right',padx=6)
    def clear_filter(event=None):
        scope.current(0);search_term.set('');show();flt.focus_set()
        return 'break'
    ttk.Button(search_row,text=tr('Reset'),command=clear_filter).pack(side='left',padx=4)
    flt.bind('<Escape>',clear_filter)
    desc=tk.StringVar(value='Double-click to reserve. No activation by the watchlist.')
    info=tk.StringVar()
    actions=ttk.Menubutton(third,text=tr('Actions'),takefocus=True)
    tools=tk.Menu(actions,tearoff=False,font=('Segoe UI',10))
    actions.configure(menu=tools)
    actions.pack(side='right',padx=3)
    rescue=tk.BooleanVar(value=True)  # 9 enabled by default
    rescue_row=line()

    make_toggle(rescue_row,"Key 9 · GPU BIOS Rescue from the first menu",rescue).pack(side='left',padx=3)
    backup_efi = tk.BooleanVar(value=False)
    efi_toggle=make_toggle(rescue_row,"Back up this PC’s Windows EFI files",backup_efi)
    efi_toggle.pack(side="left",padx=3)
    def target_visibility(*args):
        if mode.get()!='This PC':
            backup_efi.set(False)
            efi_toggle.pack_forget()
        elif not efi_toggle.winfo_manager():
            efi_toggle.pack(side='left',padx=3,fill='x',expand=True)
    pc_choice=tk.StringVar(value=mode.get())
    mode.configure(textvariable=pc_choice)
    pc_choice.trace_add('write',target_visibility)
    def recovery_panel():
        from recovery import open_panel
        open_panel(root,usb.get(),identities,gpu() if hw.get()!=U else "",nv)

    def button(parent,label,fn):
        parent.add_command(label=tr(label),command=fn)
    identities={}
    local=[]
    boardmap={} if smoke else board_ids()
    rows=records(models,boardmap)
    fields=(hw,variant,memory,devid,board)
    def current():return Card(*(w.get().strip() or U for w in fields))
    def device_cfg():return gpu_config.from_card(current(),models=models)
    def gpu():
        c=check_card(rows,current())
        return ' | '.join([str(c.dev),str(models.get(c.dev) or c.family)]+([str(c.sub)] if c.sub!=U else []))
    filters=Filters(rows)
    def display(c,reload=True):
        nonlocal filters
        if reload:filters=Filters(rows,c)
        for i,w in enumerate(fields):
            w['values']=filters.values(i)
            w.set(c[i])
        show()
    def apply_setup():
        if local_mode.get():return
        if setup_choice.get()=='minimal':
            apply_minimal()
        else:
            rescue.set(True)
            for var in checks.values():var.set(True)
            for key,var in remember.items():var.set(key=='usb')
            settings_ui.set_state(device_profile.settings_for(device_cfg()))
            active.clear()
            active.update(default_keys(items,current().family,matches,pin,compatible=lambda x,f:compatibility(x,f)[0]))
        show()
    def apply_minimal():
        active.clear()
        for var in checks.values():var.set(False)
        for key,var in remember.items():var.set(key=='usb' and bool(device_cfg().get('rc7')))
        rescue.set(False);backup_efi.set(False);ntfs_on.set(False);iso.set('');style.set('keep')
        settings_ui.set_state(device_profile.minimal_settings(device_cfg()))
    def selected_setup():
        # A custom selection must reach the full writer instead of being silently discarded.
        if setup_choice.get()!='minimal' or local_mode.get():return 'standard'
        cfg=device_cfg()
        if (active or checked() or rescue.get() or backup_efi.get() or ntfs_on.get()
            or style.get()!='keep' or iso.get() or remember['rebar'].get() or remember['rebaruefi'].get()
            or remember['usb'].get()!=bool(cfg.get('rc7'))
            or settings_ui.get_state()!=device_profile.minimal_settings(cfg)):
            return 'standard'
        return 'minimal'
    def use_custom_selection():
        if minimal_usb() and selected_setup()=='standard':
            setup_choice.set('standard')
            info.set(tr('Standard setup'))
    def apply_device_profile():
        # Voted in the main menu -> Correct profile immediately
        # Loading (0.66.0): saved profile for exactly this
        # DEV+SUBSYS wins, otherwise built-in device profile
        # Set compatible defaults before updating the list.
        # Tab-4-Config of this device (gpc/tpc/rebar/quadro/RTD3).
        # Only with express selection, never from restore/reset/
        # Do not overwrite the profile loaded from USB.
        _cfg=device_cfg()
        requested_mode=mode.current()
        try:
            _name,_data=device_profile.find_saved(_cfg, {} if smoke else profile_store.load_all())
        except Exception:
            _name,_data=None,None
        if _data:
            # A device-wide fallback must keep the board selected in Studio.
            _data['gpu'] = gpu()
            _data['variant'] = current().variant
            _data['vram'] = current().memory
            restore(_data)
            mode.current(requested_mode)
            info.set(device_profile.render_loaded(device_cfg(),_name))
            return
        nv.update(nv_defaults());style.set('keep')
        for v in checks.values():v.set(True)
        remember['usb'].set(True);remember['rebar'].set(False);remember['rebaruefi'].set(False)
        rescue.set(True);seconds.set(10);target.set('Windows' if sys.platform=='win32' else 'Ubuntu')
        osbox.set('Windows' if sys.platform=='win32' else 'Linux');iso.set('');pre.set(True);search_term.set('')
        if setup_choice.get()=='minimal' and not local_mode.get():
            apply_minimal();show();info.set(tr('Minimal setup'));return
        settings_ui.set_state(device_profile.settings_for(_cfg))
        active.clear();active.update(default_keys(items,current().family,matches,pin,compatible=lambda x,f:compatibility(x,f)[0]))
        show();info.set(device_profile.render_loaded(_cfg))
    def pick(i):
        try:
            val=fields[i].get().strip()
            if i>=3 and val!=U:val=val.upper()
            display(filters.set(i,val or U),False)
            mode.current(1)
            apply_device_profile()
        except ValueError as e:
            info.set(str(e))
            fields[i].set(U)
    def fill_mode(*args,load_profile=False):
        empty=Card(*([U]*5))
        if mode.current()==0 and local:
            dev,sub=local[max(0,adapter.current())]
            display(choose(rows,choose(rows,empty,3,dev),4,sub))
        else:display(empty)
        if load_profile:apply_device_profile()
    mode.bind('<<ComboboxSelected>>',lambda e:fill_mode(load_profile=True))
    adapter.bind('<<ComboboxSelected>>',lambda e:(mode.current(0),fill_mode(load_profile=True)))
    t1.action_button(ids,'clear_gpu',lambda:(mode.current(1),fill_mode(load_profile=True))).pack_configure(anchor='s')
    id_fields.pack(side='left',fill='x',expand=True)
    for i,w in enumerate(fields):
        for event in ('<<ComboboxSelected>>','<Return>'):
            w.bind(event,lambda e,j=i:pick(j))
    def reset():
        nonlocal plan_options
        plan_options=mod_steps.validate()
        nv.update(nv_defaults())
        style.set('keep')
        for v in checks.values():v.set(True)
        remember['usb'].set(True);remember['rebar'].set(False);remember['rebaruefi'].set(False)
        rescue.set(True);ntfs_on.set(False);ntfs_gib.set(0);seconds.set(10);target.set('Windows');osbox.set('Windows' if sys.platform=='win32' else 'Linux');iso.set('');pre.set(True);search_term.set('')
        if sys.platform!='win32':target.set('Ubuntu')
        mode.current(0 if local else 1);fill_mode()
        if setup_choice.get()=='minimal' and not local_mode.get():
            apply_minimal();show();return
        settings_ui.set_state(device_profile.settings_for(device_cfg()))
        # Apply defaults once fill_mode has selected the GPU family.
        # Previously they were for the wrong GPU.
        active.clear();active.update(default_keys(items,current().family,matches,pin,compatible=lambda x,f:compatibility(x,f)[0]))
        show()
    def restore(val):
        from ui_language import normalize_legacy_settings
        if 'installer_settings' in val:
            val = dict(val, installer_settings=normalize_legacy_settings(val['installer_settings']))
        nonlocal rows,plan_options
        parts=validate(val,models,{i['key'] for i in items})
        # Older saved profiles always used the full Studio writer.
        setup_choice.set('minimal' if val.get('setup')=='minimal' else 'standard')
        if vendor_family(parts[0],parts[1]):
            if parts[0] in models and models[parts[0]]!=parts[1]:raise ValueError('GPU Profile Contradicts Detection')
            models[parts[0]]=parts[1]
            if len(parts)==3:boardmap.setdefault(parts[0],set()).add(parts[2])
            rows=records(models,boardmap)
        c=restore_card(rows,parts,val)
        if (c.dev,c.sub) in local:adapter.current(local.index((c.dev,c.sub)))
        plan_options=mod_steps.validate(val.get('deployment'))
        mode.current(0 if (c.dev,c.sub) in local and not plan_options['other'] else 1)
        display(c)

        nv.update(nv_validate(val.get('nvclean',nv_defaults())))
        style.set(val.get('style') if val.get('style') in ('keep','matrix','yumi') else 'keep')
        _complete=val.get('selection_complete') is True
        for k,v in remember.items():v.set(k in val.get('wishlist',[]) or (not _complete and k=='usb'))
        for k,v in checks.items():v.set(k in val.get('checks',[]) or not _complete)
        rescue.set(val.get('rescue',True));pre.set(val.get('preview',True));_ntfs=part.validate_option(val.get('ntfs_partition'));ntfs_on.set(_ntfs['enabled']);ntfs_gib.set(_ntfs['gib'])  # Missing information = Default ON
        target.set(val.get('boot') if val.get('boot') in TARGETS else 'Windows');osbox.set('Windows' if val.get('os')=='W' else 'Linux')
        seconds.set(val.get('seconds') if isinstance(val.get('seconds'),int) else 10);iso.set(val.get('iso') if isinstance(val.get('iso'),str) else '')
        settings_ui.set_state(settings_model.validate(val.get('installer_settings',device_profile.settings_for(device_cfg()))))
        active.clear();active.update(merge_profile_selection(items,current().family,[x['key'] for x in val['projects']],val.get('disabled'),_complete,matches,pin,compatible=lambda x,f:compatibility(x,f)[0]))
        search_term.set('');show()
    def load_usb(*args):
        if local_mode.get():
            kind,d=local_choice()
            if kind!='separate':
                usb_mode.set('update')
                if kind=='once':
                    info.set('Unique via NVUNLOCK to Windows Boot Manager.')
                elif kind=='front':
                    info.set('Front space for P1 to P3 · Check size and existing NTFS data.')
                else:
                    info.set('Comparison · Windows remains unchanged.' if kind=='system' else 'Direct start via internal FAT32 data partition.')
                return
            usb_mode.set({'empty':'recreate','plain':'preserve','system':'update'}[d['state']])
            info.set('Separate internal SSDs · Check partitions and target.')
            return
        try:
            ident=identities[usb.get()]
            usb_mode.set('update' if ident.split('|')[4]=='system' else 'preserve')
            _root=ident.split('|')[0]
            if not _root or not Path(_root).exists():
                reset();info.set('No readable profile. Please check the drives and write mode.');return
            base=Path(_root);plan=safe(base,'Profiles/selection.json')
            # Offer ISO files on the stick (Normal ISOs in YUMI/ISO)
            found=[]
            for d in ('YUMI','ISO','ventoy'):
                folder=base/d
                if folder.is_dir():found += [str(x.relative_to(base)) for x in folder.rglob('*') if x.suffix.lower() in ('.iso','.img','.vhd','.vhdx')]
            iso['values']=sorted(found)[:200]
            if not plan.exists():
                reset()
                info.set('No saved profile. Please check the selection.')
                return
            stick_gpu=json.loads(plan.read_bytes(),object_pairs_hook=once).get('gpu','')
            local_gpu=gpu() if local else ''
            if stick_decision(stick_gpu,local_gpu)=='ask':
                keep=messagebox.askyesnocancel('Stick belongs to other PC',f'On the stick is configured: {stick_gpu}\nThis PC: {local_gpu}\n\nJa = Old PC (Stick configuration) Continue to leave\nNo = Reconfigure for this PC\nCancel = Nothing to change')
                if keep is None:return
                if not keep:
                    reset();info.set('Reconfigured for this PC · Stick unchanged until writing');return
            reset();load_file(plan);info.set('Profile loaded from the stick. Changes are only taken on writing.')
        except Exception as e:info.set('Profile not loaded: '+str(e))
    def rescan(keep=False):
        # keep=True (During Save() by Create USB): Only USB-/GPU-
        # Re-read lists, DO NOT reset selections
        # rescan() reset() -> local MSI-RTX-4060 was loaded, and
        # tx.ini/File-Check then calculated with the 4060 instead of the
        # Choices 2080 (GPU Config line wrong below, tx.ini Without
        # gpc/tpc/rebar, check only quadro).
        nonlocal identities,local,rows
        _snap=None
        if keep:
            import copy as _copy
            _snap=dict(card=current(),mode=mode.current(),style=style.get(),
                       checks={k:v.get() for k,v in checks.items()},
                       remember={k:v.get() for k,v in remember.items()},
                       rescue=rescue.get(),seconds=seconds.get(),
                       target=target.get(),os=osbox.get(),iso=iso.get(),
                       pre=pre.get(),ntfs_on=ntfs_on.get(),
                       ntfs_gib=ntfs_gib.get(),active=set(active),
                       nv=dict(nv),settings=_copy.deepcopy(settings_ui.get_state()))
        if local_mode.get():
            if not keep:
                scan_local()
                return
            live_layout=local_boot.inventory()
            local_choices.clear();local_choices.update(local_boot.targets(live_layout))
            identities={key:local_boot.device_id(d) for key,(kind,d) in local_choices.items() if kind=='separate'}
        else:
            identities={usb_label(i):i for i in disks()}
        if sys.platform!='win32':usb.configure(width=25)
        usb['values']=list(local_choices if local_mode.get() else identities);usb.set('')
        local=[];labels=[];error=''
        try:devices=detect()
        except Exception as exc:devices=[];error='GPU detection failed · '+type(exc).__name__
        for i,sub,name,_ in sorted(devices,key=lambda x:':' in x[0]):
            vendor=vendor_family(i,name)
            if vendor:models[i]=vendor
            if i not in models:continue
            local.append((i,sub));labels.append(f'{len(local)} · {name} [{i}]')
            if sub!=U:boardmap.setdefault(i,set()).add(sub)
        adapter.set('');adapter['values']=labels
        if labels:adapter.current(0)
        rows=records(models,boardmap)
        if _snap is not None:
            mode.current(_snap['mode']);display(_snap['card'])
            style.set(_snap['style'])
            for k,v in _snap['checks'].items():checks[k].set(v)
            for k,v in _snap['remember'].items():remember[k].set(v)
            rescue.set(_snap['rescue']);seconds.set(_snap['seconds'])
            target.set(_snap['target']);osbox.set(_snap['os']);iso.set(_snap['iso'])
            pre.set(_snap['pre']);ntfs_on.set(_snap['ntfs_on']);ntfs_gib.set(_snap['ntfs_gib'])
            active.clear();active.update(_snap['active']);nv.update(_snap['nv'])
            settings_ui.set_state(_snap['settings']);show()
            if error:info.set(error)
            return
        reset()
        if len(identities)==1:usb.current(0);load_usb()
        else:info.set('Select a drive.' if identities else 'Connect a drive and select Rescan.')
        if error:info.set(error)
    def load_file(path):
        if path.stat().st_size>256000:raise ValueError('Profile too large')
        restore(json.loads(path.read_bytes(),object_pairs_hook=once))
    def transfer(save_file):
        try:
            if save_file:
                data=draft()
                dest=filedialog.asksaveasfilename(defaultextension='.json',initialfile='USB-Profile.json')
                if dest:write(Path(dest),json.dumps(data,ensure_ascii=False,indent=2).encode())
            else:
                src=filedialog.askopenfilename(filetypes=[('Profile','*.json')])
                if src:load_file(Path(src));info.set('Profile loaded. No changes to the stick.')
        except Exception as e:messagebox.showerror(tr('Profile'),str(e))
    def draft():
        data=dict(setup=selected_setup(),deployment=mod_steps.validate(dict(plan_options,other=mode.current()!=0)),style=style.get(),checks=checked(),wishlist=wishlist(),variant=variant.get(),vram=memory.get(),nvclean=nv_validate(nv),gpu=gpu(),os=osbox.get()[0],boot=target.get(),seconds=int(seconds.get()),iso=iso.get(),
                  preview=pre.get(),rescue=rescue.get(),ntfs_partition=ntfs_option(),installer_settings=settings_ui.get_state(),selection_complete=True,disabled=sorted(default_keys(items,current().family,matches,pin,compatible=lambda x,f:compatibility(x,f)[0])-active),projects=[dict(key=k,activated=False) for k in sorted(active)])
        validate(data,models,{i['key'] for i in items})
        return data

    def ensure_usb(action='Applying the profile'):
        """Before profile selection: Which USB stick? No traceback error."""
        if local_mode.get():
            if local_choice()[0]!='separate':raise ValueError('Please select a separate internal SSD.')
            return usb.get() in identities
        act,val=usb_pick.pick(usb.get(),identities)
        if act=='ok':return True
        if act=='none':
            rescan();act,val=usb_pick.pick(usb.get(),identities)
            if act=='ok':return True
        if act=='auto':
            usb.set(val);info.set('USB drive '+val+': Automatically selected for: '+action);return True
        if act=='none':
            messagebox.showinfo(tr('Select USB stick'),'No USB stick found.\n\nJeder USB stick goes, Ventoy does not have to be on it: it’s installed by default when you write, stick in, then re-install: '+action)
            info.set('No USB stick - plug in stick, then choose profile');return False
        win=tk.Toplevel(root);win.title(tr('Which USB stick?'));win.transient(root);win.grab_set()
        ttk.Label(win,text=tr('On which USB stick should the profile be applied?\n'+action)).pack(anchor='w',padx=12,pady=8)
        lb=tk.Listbox(win,width=40,height=min(10,len(val)));lb.pack(fill='both',expand=True,padx=12)
        for k in val:lb.insert('end',k)
        lb.selection_set(0);result={'ok':False}
        def ok(*_a):
            i=lb.curselection()
            if i:usb.set(val[i[0]]);result['ok']=True;win.destroy()
        lb.bind('<Double-Button-1>',ok)
        bar=ttk.Frame(win);bar.pack(fill='x',padx=12,pady=8)
        ttk.Button(bar,text=tr('Take this stick'),command=ok).pack(side='left',padx=3)
        ttk.Button(bar,text=tr('Cancel'),command=win.destroy).pack(side='right',padx=3)
        root.wait_window(win)
        if result['ok']:info.set('USB drive '+usb.get()+': selected - profile is applied to this stick')
        return result['ok']
    usb.bind('<<ComboboxSelected>>',load_usb)
    def auto_os(*args):
        if target.get()!='YUMI':osbox.set('Windows' if target.get()=='Windows' else 'Linux')
        show()
    target.bind('<<ComboboxSelected>>',auto_os)
    def os_changed(*args):
        if osbox.get()=='Windows':target.set('Windows')
        elif target.get() not in ('Ubuntu','Fedora','Debian','Linux ISO'):target.set('Ubuntu')
        show()
    osbox.bind('<<ComboboxSelected>>',os_changed)

    def run_registry_apply(tokens):
        if not tokens or any(t not in mod_steps.OPS or t.startswith('Performance.') for t in tokens):
            raise ValueError('No valid registry selection.')
        args=['-Only',','.join(tokens)]
        if any(k.split('.')[0] in mod_steps.RISK for k in tokens):
            if not messagebox.askyesno(tr('Risk'),tr('Also set the selected risky values on this PC?')):
                raise ValueError('Canceled.')
            args.append('-RiskyConfirmed')
        # -NoProfile: There is no PSReadLine profile error. Script elevates
        # Even with UAC (HKLM), Studio doesn’t have to run as an admin.
        info.set('Applying registry changes to this PC …');root.update_idletasks()
        r=subprocess.run([pwsh_exe(),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(script_path('Apply-RegistryMods.ps1')),*args],capture_output=True,text=True)
        if r.returncode==1223:
            raise ValueError('UAC canceled: Registry was not applied. Stick was not written.')
        if r.returncode!=0:
            tail=[l for l in (r.stdout+r.stderr).splitlines() if 'PSReadLine' not in l and 'Set-PSReadLineOption' not in l]
            raise ValueError('Registry Apply failed (Exit %d):\n'%r.returncode+'\n'.join(tail[-12:]))
        return r
    _prog={'win':None,'bar':None,'label':None}
    def progress_show(pct,text):
        # Show progress as a percentage (0.54): No freezing,
        # root.update() in every step, window closes itself.
        if _prog['win'] is None or not _prog['win'].winfo_exists():
            w=tk.Toplevel(root);w.title(tr('Write USB stick'));w.transient(root);w.geometry('560x130')
            _prog['label']=ttk.Label(w,text='',wraplength=520);_prog['label'].pack(fill='x',padx=14,pady=10)
            _prog['bar']=ttk.Progressbar(w,maximum=100,length=520);_prog['bar'].pack(fill='x',padx=14)
            w.protocol('WM_DELETE_WINDOW', lambda: None)
            w.grab_set()
            _prog['win']=w
        pct=max(0,min(100,int(pct)));_prog['bar']['value']=pct
        _prog['label'].configure(text=tr(f'{pct} %  ·  {text}'))
        info.set(f'{pct} %  ·  {text}');root.update()
    def progress_close():
        if _prog['win'] is not None and _prog['win'].winfo_exists():_prog['win'].destroy()
        _prog['win']=None
    def minimal_preview(identity,keep=None):
        size=int(identity.split('|')[2])/1024**3
        disk=usb_modes.render(identity_key(identity),round(size,2),usb_mode.get())
        layout=(usb_modes.describe_plan(keep or usb_modes.preserve_report(identity,256*1024**2,minimal=True))
                if usb_mode.get()=='preserve' else part.render(size,setup='minimal'))
        return '\n\n'.join((disk, gpu_config.render(device_cfg()), layout,
                           tr('Ventoy + NVUNLOCK only. Add ISO files to /YUMI.')))
    def save_minimal(identity,operation):
        import headless_media as media
        cfg=device_cfg()
        layout=media.windows_layout(identity)
        keep=usb_modes.preserve_report(identity,256*1024**2,minimal=True) if operation=='preserve' else None
        if not cfg.get('device_exact') or not cfg.get('rc7') or layout['bus']!='USB':
            raise ValueError('Select a USB device and an exact supported GPU.')
        preview=minimal_preview(identity,keep)
        for warning in usb_modes.warnings(identity_key(identity),round(layout['size']/1024**3,2),operation):
            if not ask_scroll(root,'Minimal setup',preview+'\n\n'+warning,yes='Yes, continue',no='Cancel'):return
        if operation=='recreate':
            token='DELETE '+identity.split('|')[3]
            if simpledialog.askstring(tr('Delete all partitions'),
                f'{usb.get()}\nAll data will be lost. Enter {token} to continue.',parent=root)!=token:return
        elif not messagebox.askokcancel(tr('Checking data backup'),
                tr('I have a tested backup. Change the partition table and boot area.'),parent=root,default='cancel'):return
        # Keep Tk responsive during device checks, downloads and the installer.
        # Only the main thread handles widgets. The worker gets the reviewed inputs.
        from concurrent.futures import ThreadPoolExecutor, wait
        pause=pause_paragon.get()
        progress_show(5,'Ventoy + NVUNLOCK')
        bar=_prog['bar']
        bar.configure(mode='indeterminate')
        bar.start()
        with ThreadPoolExecutor(max_workers=1) as pool:
            job=pool.submit(media.create_minimal,identity,layout,cfg,keep=keep,pause=pause)
            while not job.done():
                root.update()
                wait([job],timeout=0.08)
            job.result()
        bar.stop()
        progress_close()
        rescan()
        book.select(0)
        show_scroll(root,'Minimal setup',tr('Verified Ventoy and NVUNLOCK. Add ISO files to /YUMI.'))
    writing_usb = False
    def save(repair=False, automation=None):
        nonlocal writing_usb
        if writing_usb:
            return
        writing_usb = True
        try:
            if local_mode.get():
                if automation:raise ValueError('Local drives are not released for USB automation.')
                if local_choice()[0]!='separate':
                    if repair:raise ValueError('For a USB repair, choose a USB drive first.')
                    return direct_or_compare()
                if mode.current()!=0:raise ValueError('For the internal SSD please select the GPU of this PC.')
            if automation:
                control.require_disk(identities.get(usb.get()), disks())
            elif not ensure_usb('Profile + Write packages on USB stick'):return
            identity=identities[usb.get()]
            base=Path(identity.split('|')[0]) if identity.split('|')[0] else Path('.')
            _state=identity.split('|')[4] if identity.count('|')>=4 else 'plain'
            # Standard procedure: Install Ventoy. Only if the stick
            # already installed with this system (VTOYEFI+NVUNLOCK)
            # Update files without formatting or reinstalling Ventoy.
            from usb_target import read_target, validate_target
            import rc7_assets
            _mode = automation or ('update' if repair else usb_mode.get())
            if not identity.split('|')[1].strip():raise ValueError('Missing USB hardware ID.')
            if _mode not in usb_modes.MODES or (_mode == 'update' and _state != 'system'):
                raise ValueError('Update requires a complete NVUNLOCK stick. No formatting attempted.')
            if sys.platform != 'win32':
                raise ValueError('USB creation and repair require Windows.')
            if identity not in media_disks(identity):
                raise ValueError('USB identity has changed.')
            _internal=local_mode.get()
            if _internal and (_mode!={'system':'update','empty':'recreate','plain':'preserve'}.get(_state) or
                               not identity.endswith('|internal') or ntfs_on.get() and _mode=='recreate'):
                raise ValueError('The internal SSD is only shared for the mode displayed and three partitions.')
            _pause=not automation and _mode!='update' and pause_paragon.get()
            if not automation and not repair:
                use_custom_selection()
            if not automation and not repair and minimal_usb():
                return save_minimal(identity,_mode)
            _plan=usb_modes.preserve_report(identity) if _mode=='preserve' else None
            if repair:
                keep=messagebox.askyesnocancel('Repair menu','Keep the saved profile?\nYes – Loading from the stick\nNo – Windows, 10 seconds, no prior notices\nCancel – no change')
                if keep is None:return
                if keep:load_file(safe(base,'Profiles/selection.json'))
                else:
                    old=gpu();reset();restore(dict(gpu=old,os='W',boot='Windows',seconds=10,projects=[],selection_complete=True,disabled=[],wishlist=[],checks=[]))
            if rescue.get() and (target.get() not in ("Windows","Ubuntu","Debian","Fedora") or int(seconds.get())<3):
                raise ValueError("Button 9 requires a local OS and at least 3 seconds.")
            if rescue.get():
                info.set('Checking the WinPE recovery environment before formatting …');root.update_idletasks()
                from recovery import ensure_pe;ensure_pe()
            data=draft()
            # Save profile before writing with name (not everything
            # Choose again): Default = this selection.
            _std=profile_store.default_profile_name(gpu(),identity_key(identity))
            if automation:
                _name = 'AI-' + device_cfg()['dev']
            elif profile_store.profile_unchanged(profile_store.STANDARD_NAME,data):
                _name=profile_store.STANDARD_NAME
                info.set('Profile unchanged - not saved again. Reviewing files.')
            else:
                _name=simpledialog.askstring(tr('Save profile'),tr('Profile name for this selection (It will be local + stored on stick and noted as standard). Cancel = Writing nothing:'),initialvalue=_std,parent=root)
                if _name is None:return
                _name=profile_store.sanitize_name(_name)
                if _name.casefold()=='selection':raise ValueError('Reserved profile name')
                _p,_changed=profile_store.save_named_if_changed(_name,data)
                if _changed:profile_store.save_standard(data)
                info.set('Profile "'+_name+'" '+('Stored (Default)' if _changed else 'Unchanged - not re-stored')+', Now try it/Writing')
            names=[x['name'] for x in items if x['key'] in active]
            preview=f"{usb.get()}   {gpu()} · {variant.get()} · {memory.get()}\nStart: {target.get()} · "+('manual' if target.get()=='YUMI' else f'{seconds.get()} s')
            versions=resolve_packages()
            selected=manifest(eligible(active,osbox.get()[0],gpu()),osbox.get()[0],pre.get(),versions)
            if 'slimit' in selected['packages'] and 'slimitd' not in selected['packages']:raise ValueError('SLimit also requires the service package')
            preview+='\nDesign: '+str(style.get() or 'keep')+' · Diagnostics: '+(', '.join(checked()) or 'off')
            preview+='\nWinPE: '+('Key 9' if rescue.get() else 'off')
            preview+='\nUSB packages: '+(', '.join(str(k)+' '+str(v.get('version') or '-') for k,v in selected['packages'].items()) or 'none')
            if osbox.get()[0]=='L' and active & {'basalt','mango'}:preview+='\nVulkan profile for individual programs · manual'
            preview+='\nSet up registration separately on target PC: '+(', '.join(selected['session']) or 'none')
            preview+='\nOnly information / Locked: '+str(len(active-set(selected['packages'])-set(selected['session'])-eligible(active & {'basalt'},osbox.get()[0],gpu())))
            dev=settings_model.deviations(settings_ui.get_state())
            preview+=f"\nVentoy: {data['boot']} · {data['seconds']} s"
            preview+='\n'+gpu_config.render(device_cfg())
            preview+='\nDeviations from standard: '+(', '.join(dev) or 'none')
            preview+='\n'+str(render_disabled(boot_order(items,active,current().family)) or '')
            _enabled={k for k,v in settings_ui.get_state()['enabled'].items() if v}
            matrix=mod_matrix.merge_plan(_enabled,current().family)
            preview+='\n'+'\n'.join(f'Skipping · {k} · {reason}' for k,reason in matrix['disabled'])
            preview+='\nStarting order · Ventoy → NVUNLOCK (P3) → On old rc7 sticks, the early loader is backed up and moved.'
            preview+='\nUSB mode: '+usb_modes.render(identity_key(identity),round(int(identity.split('|')[2])/1024**3,2) if '|' in identity else 0,_mode)+'\nVentoy: ' + ('already installed with this system (VTOYEFI+NVUNLOCK), No new installation' if _mode=='update' else usb_modes.describe_plan(_plan) if _plan else 'Re-create GPT, exFAT + NVUNLOCK-Partition')
            preview+='\n'+str(ntfs_plan_text(_mode) or '')
            preview+='\nBIOS library (All GPUs Original+Modded+Firmware) + Driver generation is copied with.'
            opts=data['deployment']
            preview+='\n\n'+delivery.summary(selected,opts)
            preview+='\n\n'+mod_steps.describe(data['installer_settings'],opts)
            preview+='\n\nScripts are copied to the drive. The registry on this PC will not change.'
            if opts['other']:
                preview+='\nAnother PC · No EFI backup of the creator PC.'
            script_files=os_scripts.script_files(data['installer_settings'],opts)
            delivery.files(selected,opts)  # Check target actions before any format.
            _gib=round(int(identity.split('|')[2])/1024**3,2) if '|' in identity else 0
            for _w in usb_modes.warnings(identity_key(identity),_gib,_mode):
                if not automation and not ask_scroll(root,'USB drive',preview+'\n\n'+_w+'\n\nWeiter?',yes='Yes, continue',no='Cancel'):return
            if _internal:
                token='SSD '+identity.split('|')[3]
                if simpledialog.askstring(tr('Separate internal SSDs'),
                    f'{usb.get()}\nEdit internal SSD. Windows continues to launch through its own EFI.\n'
                    f'Check external fuse. Continue {token} Enter.',parent=root)!=token:return
            if _mode=='recreate' and not automation and not _internal:
                token='DELETE '+identity.split('|')[3]
                if simpledialog.askstring(tr('Delete all partitions'),
                    f'{usb.get()}\nAll data is lost {token} Enter.',parent=root)!=token:return
            if _plan and not messagebox.askokcancel(tr('Checking data backup'),
                    tr('I have a separate, tested fuse. The attempt is allowed to change the partition table and the boot area.'),
                    parent=root,default='cancel'):return
            if _pause and not messagebox.askokcancel(tr('Paragon temporarily closing'),
                    tr('Close all Linux drives. Unstored changes may be lost. '
                    'Studio may terminate Paragon app and stop service if necessary. '
                    'Both are then transferred to the previous state.'),parent=root,default='cancel'):return
            # Snapshot BEFORE Create USB/rescan: tx.ini, GPU Config line
            # and file check must use the selected target GPU,
            # never the local GPU of this PC.
            import copy as _copy2
            _dcfg_save=device_cfg();_state_save=_copy2.deepcopy(settings_ui.get_state())
            _disk = identity.split('|')[3]
            _original_id = identity.split('|')[1:4]
            _state_save=rc7_assets.single_state(_state_save,layout.get('esp') if _internal else None)
            _upgrade=None
            if _mode=="update":
                _preflight=read_target(identity)
                _volume=Path(_preflight['nvLetter'] + ':\\')
                if not _dcfg_save['rc7'] or not _dcfg_save['device_exact']:
                    raise ValueError('Select a supported GPU with exact PCI ID.')
                if rc7_assets.needs_stage(_volume,_dcfg_save):
                    if automation or not messagebox.askokcancel(tr('Checking loaders'),
                            tr('Loader, diagnosis or GPU files are missing or outdated. Prepare the tested status 2.3.0-rc7 for the target GPU? '
                            'Foreign EFI startup files remain protected.'),parent=root,default='cancel'):
                        raise ValueError('Loader Update Required.')
                    _upgrade=rc7_assets.stage(_dcfg_save['maker_family'])
                    _upgrade['ssdiag.exe']=rc7_assets.asset(rc7_assets.DIAG).read_bytes()
                rc7_assets.usb_records(_volume,settings_model.render_tx_ini('E',_state_save,2,device=_dcfg_save),_upgrade)
            if automation:
                control.require_disk(identity, disks())
            if not _dcfg_save['rc7'] or not _dcfg_save['device_exact']:
                raise ValueError('Unsupported GPU. USB write cancelled.')
            import rescue_store, datetime
            _staged = APP_DIR / "Backup" / datetime.datetime.now().strftime("Media-%Y%m%d-%H%M%S-%f")
            _windows = backup_efi.get() and not data['deployment']['other']
            if _windows:
                rescue_store.export_windows_efi(_staged/"Backup"/"Windows-EFI"/_staged.name)
            if data["rescue"]:
                from flash_tools import standard, TOOLS
                for vendor in TOOLS:
                    try: standard(vendor)
                    except FileNotFoundError:
                        if list(rescue_store.ORIGINALS.glob(rescue_store.PCI[vendor]+"-*.rom")):
                            raise
            if _mode in ('recreate','preserve'):
                if not _plan:part.plan(int(identity.split('|')[2])/1024**3,ntfs_option(),setup='standard')
                if data["boot"]=="Linux ISO" or data["style"]=="yumi":
                    raise ValueError("Copy ISO and YUMI design to P1 first after creation.")
                if identity.split('|')[0]:
                    if base.resolve() in APP_DIR.resolve().parents:
                        raise ValueError("Start Studio from Internal Drive.")
                    if not _plan:rescue_store.snapshot(base,_staged)
                    if _state == "system":
                        old_volume = Path(read_target(identity)["nvLetter"] + ":\\")
                        old_ini = safe(old_volume, "tx.ini")
                        if old_ini.is_file():
                            write(_staged/"Previous"/"pass1.ini", old_ini.read_bytes())
                if identity not in media_disks(identity):raise ValueError("USB changed")
                packages=assemble(eligible(active,osbox.get()[0],gpu()),osbox.get()[0],pre.get(),versions=versions,paths_only=True)
                planned=None if _plan else part.plan(int(identity.split('|')[2])/1024**3,data["ntfs_partition"],setup="standard")
                sources=list(packages.values()) + bd.collect_library()
                if data["rescue"]:
                    from recovery import local_pe
                    sources.append(local_pe())
                if _staged.exists():
                    sources.extend(f for f in _staged.rglob("*") if f.is_file())
                _need=sum(src.stat().st_size for src in sources)+sum(len(x) for x in script_files.values())+64*1024**2
                if _plan:
                    _check=usb_modes.preserve_report(identity,_need)
                    if any(_check[k]!=v for k,v in _plan.items() if k!='Remaining'):
                        raise ValueError('The confirmed USB plan has changed.')
                elif _need+256*1024**2 > planned["partitions"][0]["gib"]*1024**3:
                    raise ValueError("P1 is too small for fuses and packets.")
                progress_show(2,'Check data retention · No automatic deletion' if _plan else 'Delete and recreate all partitions')
                _dcfg=_dcfg_save
                _fam=_dcfg['maker_family']
                _pletter='D' if _dcfg['route']=='tu10x' else 'E'
                _args=[pwsh_exe(),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(script_path('Create-USB.ps1')),'-DiskNumber',_disk,'-NtfsGib',str(float(ntfs_gib.get() or 0)),'-GpuFamily',_fam,'-ProfileLetter',_pletter]
                _root0=identity.split('|')[0]
                if len(_root0)>=2 and _root0[1]==':':_args+=['-Letter',_root0[0]]
                if _plan:
                    _args+=['-PreserveConfirmed','-ExpectedPartition',_plan['Guid'],'-ExpectedPartSize',str(_plan['SizeBefore']),
                            '-ExpectedAfter',str(_plan['SizeAfter']),'-NeedBytes',str(_need)]
                else:
                    _args.append('-RecreateConfirmed')
                    if ntfs_on.get():_args.append('-Ntfs')
                if _pause:_args.append('-PauseParagon')
                if _internal:_args.append('-SeparateDisk')
                if identity not in media_disks(identity):
                    raise ValueError('USB identity has changed.')
                _result_path = APP_DIR/'create-usb-result.json'
                _result_path.unlink(missing_ok=True)
                if not identity.split('|')[1].strip():
                    raise ValueError('Missing USB hardware ID.')
                _args += ['-AppDir', str(APP_DIR), '-ExpectedId', identity.split('|')[1],
                          '-ExpectedSize', identity.split('|')[2]]
                _log=APP_DIR/'create-usb.log'
                try:_log.unlink()
                except Exception:pass
                # No PowerShell window, no Enter (0.54): Issued in
                # Log, percent in the app, app remains usable (update).
                import time as _time
                _out=open(APP_DIR/'create-usb-out.log','w',encoding='utf-8',errors='replace')
                _p=subprocess.Popen(_args,stdout=_out,stderr=subprocess.STDOUT)
                _pct=5
                while _p.poll() is None:
                    try:
                        _txt=(APP_DIR/'create-usb-out.log').read_text(errors='replace')
                        for _line in _txt.splitlines():
                            if _line.startswith('PROGRESS '):
                                _n=_line.split(' ',2);_pct=int(_n[1]);progress_show(_pct,_n[2] if len(_n)>2 else 'Creating USB')
                        _last=[l for l in _txt.splitlines() if l.strip()]
                        if _last:progress_show(_pct,_last[-1][:110])
                    except Exception:pass
                    _time.sleep(0.25);root.update()
                _out.close()
                class _R:returncode=_p.returncode
                _r=_R()
                if _r.returncode!=0:
                    progress_close()
                    _tail=''
                    try:_tail='\n'.join(_log.read_text(errors='replace').splitlines()[-25:])
                    except Exception:pass
                    raise ValueError('USB operation stopped (Exit %d). Changes are possible. Check layout and data.\n\nReason for error in create-usb.log:\n%s'%(_r.returncode,_tail or '(no log - UAC aborted or window closed)'))
                rescan(keep=True)
                _key=next((k for k,v in identities.items() if v.count('|')>=3 and v.split('|')[3]==_disk),None)
                if not _key:raise ValueError('USB not found after Ventoy installation (Disk '+_disk+')')
                usb_mode.set('update')
                usb.set(_key);identity=identities[_key];base=Path(identity.split('|')[0])
            if identity.split('|')[1:4] != _original_id:
                raise ValueError('Disk identity changed.')
            _live = read_target(identity)
            _bins = []
            if _mode in ('recreate','preserve'):
                _created = json.loads(_result_path.read_text(encoding='utf-8-sig'))
                validate_target(_live, int(_disk), identity.split('|')[0], _created)
                _bins = _created['bins']
            if _state_save["config"]["unlocker_pass2"].get("chain_target_disk","").lower()==_live["guid"].lower():
                raise ValueError("Windows target must not be the Ventoy partition.")
            if identity not in media_disks(identity):raise ValueError("Disk changed before recovery")
            if _staged.is_dir():
                rescue_store.restore(_staged,base)
            if data["rescue"]:
                rescue_store.prepare(base)
            data["installer_settings"]=_state_save
            _pletter = 'D' if _dcfg_save['route'] == 'tu10x' else 'E'
            def guard_target():
                if identity not in media_disks(identity) or read_target(identity) != _live:
                    raise ValueError("USB changed. Do not continue.")
            _nv = Path(_live['nvLetter'] + ':\\')
            from profiles import managed_menu
            if not managed_menu(safe(base,'ventoy/ventoy_grub.cfg')):
                raise ValueError("First, back up and check manually.")
            for marker in ("chain-target.txt","chain-target-disk.txt"):
                if any(safe(volume,marker).exists() for volume in (base,_nv)):
                    raise ValueError("Conflicting boot marker: "+marker)
            _second = settings_model.render_tx_ini(_pletter,_state_save,2,device=_dcfg_save)
            _menu = settings_model.render_ventoy_cfg(_pletter,_state_save)
            progress_show(75,'Copy library and scripts')
            guard_target()
            copied=bd.copy_library_to_usb(base,progress=lambda pct,txt:progress_show(75+int(pct*0.09),txt))
            _scripts=[str(safe(base,key)) for key in (*script_files, 'Scripts/Windows/Target-PC.ps1','Target-PC.txt')]
            guard_target()
            if _name.casefold() == "selection": raise ValueError("Reserved profile name")
            safe(base,"Profiles/"+_name+".json")
            profile_store.save_named_if_changed(_name,data,base=base)
            progress_show(85,'Write packages and configuration')
            result=apply(base,data["boot"],data["seconds"],data["gpu"],data["os"],
                {x["key"] for x in data["projects"]},data["preview"],data["iso"],identity,
                rescue=data["rescue"],nvclean=data["nvclean"],variant=data["variant"],vram=data["vram"],
                deploy=True,versions=versions,style=data["style"],checks=data["checks"],wishlist=data["wishlist"],
                installer_settings=_state_save,ntfs_partition=data["ntfs_partition"],
                deployment=opts,extra_files=script_files,
                progress=lambda pct,txt:progress_show(85+int(pct*0.13),txt),
                boot_files=(_nv,_second,_menu,_upgrade),guard=guard_target)
            preview+='\n'+gpu_config.render(_dcfg_save)
            preview+='\nVentoy P2: '+_live['target']
            preview+='\nOS scripts on stick: '+', '.join(_scripts)
            # Eject only after complete copying + File check (0.55):
            progress_show(99,'File check: Check all files on the stick ...')
            from verify_usb import verify_usb
            _vok,_vlines=verify_usb(base,nv_root=_nv,bins=_bins,profile_name=_name,scripts=_scripts,copied=copied,rescue=data['rescue'],tx_expect=(gpu_config.tx_expect(_dcfg_save,_state_save['config']['unlocker_pass1'])),tx_forbid=(gpu_config.tx_forbid(_dcfg_save)))
            preview+='\n'+'\n'.join(_vlines)
            guard_target()
            progress_show(100 if _vok else 99,'Write complete' if _vok else 'Test failed');progress_close()
            if _vok:
                usb_mode.set("update")
                diagnostics.prepared(_nv,base,opts['other'])
            if not _vok and automation:
                raise ValueError("USB verification failed. Keep the drive connected.")
            if not _vok:
                info.set('File-Check ERROR - DON’T throw out stick, rewrite')
                show_scroll(root,'File check failed',preview+'\n\nDo not eject. Check the log and retry only after correcting the error.')
                return
            info.set('Tested · '+str(result or 'OK')+f' · {len(copied)} BIOS-/Driver files of all GPUs copied')
            if sys.platform!='win32':
                show_scroll(root,'Written',preview+'\nSafely eject in the file manager.');return
            if automation:
                if control.conn is not None:
                    control.disk = identity
                return {'operation': automation, 'verified': True, 'boot_tested': False}
            if _internal:
                show_scroll(root,'Internal SSD audited',preview+'\n\nVentoy Select in the UEFI Start Menu of this SSD. Windows remains available as your own starting path.')
                return
            if ask_scroll(root,'Write complete',preview+'\n\nAll files verified. Eject the drive now?',yes='Yes, eject',no='No'):
                if identity not in media_disks(identity):raise ValueError('USB changed')
                import re
                _letter=identity.split('|')[0][:1]
                if not re.fullmatch('[A-Z]',_letter):raise ValueError('USB')
                subprocess.run([pwsh_exe(),'-NoProfile','-Command',"$ErrorActionPreference='Stop'; (New-Object -ComObject Shell.Application).Namespace(17).ParseName('"+_letter+":').InvokeVerb('Eject')"],check=True)
                root.after(3500,lambda:info.set('Windows still reports the stick as connected' if identity in disks() else 'Stick logged off · Select USB boot at the target PC'))
        except Exception as e:
            progress_close()
            if automation:
                raise
            import traceback;_tb=traceback.format_exc();print(_tb)
            try:(APP_DIR/'last-error.log').write_text(_tb,encoding='utf-8')
            except OSError:pass
            messagebox.showerror(tr('USB profile'),str(e)+'\n\n'+'\n'.join(_tb.strip().splitlines()[-4:])+'\n\nFull traceback: '+str(APP_DIR/'last-error.log'))

        finally:
            writing_usb = False

    from control_labels import CONTROL_TEXT
    from studio_control import Session, ROUTES, boot_only, configure
    control = Session()
    full_control = tk.BooleanVar(value=False)
    connection_label = tk.StringVar(value="MCP | " + CONTROL_TEXT["offline"])
    history_tabs = []

    def disconnect_ai():
        control.stop()
        full_control.set(False)
        connection_label.set("MCP | " + CONTROL_TEXT["offline"])

    def toggle_ai():
        if not full_control.get():
            disconnect_ai()
            return
        selected = identities.get(usb.get())
        label = usb.get() if selected else CONTROL_TEXT["no_usb"]
        code = simpledialog.askstring(CONTROL_TEXT["label"], CONTROL_TEXT["prompt"].format(label),
                                      parent=root)
        if not code:
            disconnect_ai()
            return
        try:
            control.start(code, selected)
            connection_label.set("MCP | " + CONTROL_TEXT["online"] + " | " + label)
        except Exception:
            disconnect_ai()
            messagebox.showerror(tr("MCP"), CONTROL_TEXT["error"], parent=root)

    def ai_action(name, args):
        if not full_control.get() or control.conn is None or writing_usb:
            raise PermissionError("Full control is off or Studio is busy")
        if name.startswith("ui_"):
            idx = book.index(book.select())
            if name == "ui_navigate":
                history_tabs.append(idx)
                book.select(ROUTES.index(args["route"]))
            elif name == "ui_back":
                book.select(history_tabs.pop() if history_tabs else 0)
            return {"route": ROUTES[book.index(book.select())]}
        if name == "studio_status":
            selected = identities.get(usb.get())
            return {"paired": True, "gpu": device_cfg(), "seconds": seconds.get(),
                    "packages": sorted(active), "mods": settings_ui.get_state()["enabled"],
                    "usb": usb.get() if selected and selected == control.disk else None,
                    "rescue": rescue.get(), "preview": pre.get(), "ntfs": ntfs_option()}
        if name == "studio_gpu":
            dev = args["dev"].upper()
            sub = args.get("sub", U).upper() if "sub" in args else U
            if dev not in models or not gpu_config.resolve(dev=dev)["rc7"]:
                raise ValueError("Select a supported device from the catalog")
            card = choose(rows, Card(*([U]*5)), 3, dev)
            if sub != U:
                card = choose(rows, card, 4, sub)
            mode.current(1)
            display(card)
            apply_device_profile()
            return device_cfg()
        if name == "studio_configure":
            state = configure(settings_ui.get_state(), device_cfg(), args.get("mods", {}))
            changes = args.get("packages", {})
            by_key = {item["key"]: item for item in items}
            for key, value in changes.items():
                if key not in by_key or (value and not compatibility(by_key[key], current().family)[0]):
                    raise ValueError("Unknown or incompatible package: " + key)
            for key, value in changes.items():
                (active.add if value else active.discard)(key)
            for key, var in (("seconds", seconds), ("ntfs", ntfs_on), ("ntfs_gib", ntfs_gib),
                             ("preview", pre), ("rescue", rescue)):
                if key in args:
                    var.set(args[key])
            settings_ui.set_state(state)
            show()
            return {"updated": sorted(args)}
        if name == "studio_profile":
            op = args["operation"]
            if op == "list":
                return profile_store.list_profiles()
            key = args.get("name")
            if not key:
                raise ValueError("Missing profile name")
            if op == "save":
                key = key if key.startswith("AI-") else "AI-" + key
                if profile_store.sanitize_name(key) != key:
                    raise ValueError("Invalid profile name")
                path = safe(APP_DIR, 'Profiles/' + key + '.json')
                write(path, json.dumps(dict(draft(), profile_name=key), indent=2).encode())
            else:
                if key not in profile_store.list_profiles():
                    raise ValueError("Profile not found")
                load_file(safe(APP_DIR, 'Profiles/' + key + '.json'))
            return {"profile": key, "operation": op}
        if name == "studio_registry":
            if mode.current()!=0:
                raise ValueError("Local registry changes are unavailable in a USB session.")
            preset = args.get("preset")
            cmd = [pwsh_exe(), "-NoProfile", "-NonInteractive", "-File",
                   str(script_path("Apply-RegistryMods.ps1"))]
            if preset:
                cmd.extend(["-Only", preset])
            if preset in ("CacheRisky", "Tdr", "Mpo"):
                cmd.append("-RiskyConfirmed")
            outcome = subprocess.run(cmd, capture_output=True, timeout=180)
            if outcome.returncode:
                raise RuntimeError("Registry operation failed. Check the local backup before retrying.")
            return {"applied": preset or "defaults", "verified": True}
        if name == "studio_usb":
            selected = identities.get(usb.get())
            control.require_disk(selected, disks())
            op = args["operation"]
            if op == "check":
                from usb_target import read_target
                live = read_target(selected)
                return {k: v for k, v in live.items() if k != "guid"}
            if op == "boot":
                return boot_only(selected, device_cfg(), settings_ui.get_state())
            result = save(automation=op)
            if not result:
                raise RuntimeError("Write was not completed. Check Studio.")
            return result
        raise ValueError("Unsupported Studio action")

    def check_session():
        if control.conn and not writing_usb:
            try:
                control.poll(ai_action)
            except Exception:
                disconnect_ai()
        root.after(150, check_session)

    control_row = ttk.Frame(settingspage)
    control_row.pack(before=settings_ui, fill="x", pady=(0, 5))
    make_toggle(control_row, CONTROL_TEXT["label"], full_control, command=toggle_ai).pack(side="left",ipadx=14)
    ttk.Label(control_row, textvariable=connection_label).pack(side="left", padx=10)
    root.bind("<Destroy>", lambda event: control.stop() if event.widget is root else None, add="+")
    root.after(150, check_session)

    def update():
        info.set('GitHub metadata is loaded …')
        p=subprocess.Popen([sys.executable,'--refresh'] if getattr(sys,'frozen',False) else [sys.executable,str(ROOT/'catalog.py')],cwd=APP_DIR)
        def poll():
            if p.poll() is None:root.after(300,poll);return
            nonlocal search_index
            items[:]=read('catalog.json')
            search_index=perf.SearchIndex(items)
            info.set(f'Query ended · Exit {p.returncode} · {sum("error" in x for x in items)} Open sources')
            show()
        poll()
    def fetch_tools():
        try:
            files=assemble(eligible(active,osbox.get()[0],gpu()),osbox.get()[0],pre.get(),versions=resolve_packages())
            messagebox.showinfo(tr('Downloads'),f'{len(files)} local packages checked. Write the profile to copy them to the drive.')
        except Exception as e:messagebox.showerror(tr('Downloads'),str(e))
    def session(enable):
        try:
            if not enable:
                if messagebox.askyesno(tr('Sign-in'),tr('Remove NVUNLOCKwVENTOY login start for this user account?')):
                    session_tools.unregister();info.set('Registration Removed')
                return
            if mode.current()!=0 or local_mode.get():
                raise ValueError('Registration requires a USB profile for this PC.')
            if not ensure_usb('Bind start of registration to USB profile'):return
            identity=identities[usb.get()]
            plan,_=session_tools.config(Path(identity.split('|')[0]))
            if osbox.get()[0]!=session_tools.OS or sorted(eligible(active,session_tools.OS,gpu()) & LOGIN[session_tools.OS])!=plan['session']:
                raise ValueError('Selection to Write USB First')
            if not messagebox.askyesno(tr('Only on this PC'),'Start these tools from the drive at sign-in?\n'+', '.join(plan['session'])+'\n\nLocal tools may load their own settings. No automatic installation of services.'):
                return
            session_tools.register(identity,plan['session'])
            info.set('Start of registration linked to this USB profile')
        except Exception as e:messagebox.showerror(tr('Start at sign-in'),str(e))
    button(tools,'Mod plan and target PC …',lambda:edit_plan())
    button(tools,'Driver, firmware and rescue',recovery_panel)
    def install_local():
        if mode.current()!=0:
            messagebox.showinfo(tr('This PC'),tr('For local installations in the first step, select “This PC”.'),parent=root)
            return
        if not tree.selection():messagebox.showinfo(tr('Install'),tr('First select a project in the list.'));return
        k=tree.selection()[0]
        if k.startswith('cat:'):messagebox.showinfo(tr('Install'),tr('Category selected: Please select a single file under it.'));return
        x=next(i for i in items if i['key']==k)
        from local_install import find_installer,launch
        roots=[]
        if usb.get() in identities:roots.append(Path(identities[usb.get()].split('|')[0]))
        roots += [APP_DIR,ROOT,Path.home()/'Downloads']
        found=find_installer(k,session_tools.OS,roots)
        if not found:
            messagebox.showinfo(tr('Install'),x['name']+': No local package yet/Stick found.\n\n1. Leave GitHub live on top\n2. Load packages click\n3. Write on USB stick (Tab 5)\n4. Then install again here.\n\nResearch/Issue entries without release are not installable, this is stated in the provision.')
            return
        if messagebox.askyesno(tr('Install on this PC'),x['name']+'\n'+str(found)+'\n\nJetzt on this Windows/Launch of Linux/Installing?'):
            launch(found);info.set('Installer launched: '+str(found))
    ttk.Button(third,text=tr('Load packages'),command=fetch_tools).pack(side='right',padx=3)
    identities={}
    def scan_local(full=False,route=None):
        nonlocal identities,scan_id
        if not local_mode.get() or writing_usb and not full:return
        import queue,threading
        scan_id+=1;ticket=scan_id
        if not full:
            identities={};local_choices.clear();layout.clear()
            usb.set('');usb.configure(values=(),state='disabled')
        info.set('Check Windows and internal drives …')
        out=queue.Queue()
        def job():
            try:
                result=local_boot.inventory(full=full)
                if full:result["firmware"]=boot_review.read_firmware()
                out.put((result,None))
            except Exception as exc:out.put((None,str(exc)))
        def poll():
            nonlocal identities
            if ticket!=scan_id or not local_mode.get():return
            try:result,error=out.get_nowait()
            except queue.Empty:
                root.after(160,poll);return
            usb.configure(state='readonly')
            if error:
                info.set(error);messagebox.showwarning(tr('Local selection'),error,parent=root);return
            if full:
                info.set('Drives tested · No amendment.')
                boot_review.show(root,local_boot.plan(result),result['firmware']);return
            layout.update(result);local_choices.update(local_boot.targets(result))
            identities={k:local_boot.device_id(d) for k,(kind,d) in local_choices.items() if kind=='separate'}
            usb.configure(values=list(local_choices))
            index=next((i for i,(kind,_) in enumerate(local_choices.values()) if kind==route),0)
            usb.current(index);load_usb()
            if route=='once':return
            info.set('Windows remains unchanged. More targets are in the list for suitable drives.')
        threading.Thread(target=job,daemon=True).start()
        root.after(120,poll)

    def change_destination(route=None):
        nonlocal scan_id
        scan_id+=1
        if writing_usb:
            local_mode.set(not local_mode.get());return
        disconnect_ai()
        usb_mode.set('update')
        pause_paragon.set(False)
        if local_mode.get():
            ntfs_on.set(False)
            scan_local(route=route)
        else:
            usb.configure(state='readonly')
            rescan(keep=True)
            if len(identities)==1:
                usb.current(0)
                if list(identities.values())[0].split('|')[4]!='system':usb_mode.set('preserve')
            info.set('Check the USB target. The current profile is maintained.')
        update_nav()

    def direct_or_compare():
        kind,d=local_choice()
        if kind=='once':
            if not next_start.RECEIPT.exists() and (mode.current()!=0 or osbox.get()!='Windows' or target.get()!='Windows'):
                raise ValueError('Choose Local GPU and Windows as the Start Destination.')
            next_start.show(root,layout,device_cfg,settings_ui.get_state,progress_show,progress_close,diagnostics)
            root.after(100,scan_local)
            return
        if kind=='front':
            front_wizard.open_dialog(root,d,device_cfg,settings_ui.get_state,lambda:mode.current()==0 and osbox.get()=='Windows' and target.get()=='Windows')
            return
        if kind=='system':
            scan_local(True);return
        if kind not in ('spare','existing') or mode.current()!=0 or osbox.get()!='Windows' or target.get()!='Windows':
            raise ValueError('Direct Start requires the local GPU and Windows launch destination.')
        text=usb.get()+'\n\nEinmal NVUNLOCK, then Windows. No ventoy, no additional scripts and no change in startup order. '
        if kind=='spare':text+='Studio creates a new FAT32 data partition in the unallocated location of the separate SSD. '
        text+='The firmware must support the start of this partition. External backup check beforehand.'
        if not ask_scroll(root,'Local direct start',text,yes='Next',no='Cancel'):return
        token='LOCAL '+str(d['number'])
        if simpledialog.askstring(tr('Confirm local destination'),usb.get()+'\nFor confirmation '+token+' Enter.',parent=root)!=token:return
        progress_show(10,'Check local destination and rc7')
        volume=local_boot.direct_install(layout,kind,d,device_cfg(),settings_ui.get_state())
        progress_close()
        diagnostics.prepared(volume)
        show_scroll(root,'Local direct start',str(volume)+' · NVUNLOCK checked in the UEFI start menu of this volume or EFI/BOOT/BOOTX64.EFI The real start is unchecked.')
        root.after(100,scan_local)

    t1.action_button(second,'rescan',rescan)
    def focus_usb():
        book.select(0)
        root.after_idle(lambda:(_sp.scroll_to(usb_group),usb.focus_set()))
    def inspect_usb():
        if writing_usb:return
        if local_mode.get() and local_choice()[0]!='separate':
            if local_choice()[0] in ('front','once'):save()
            else:scan_local(True)
            return
        if usb_mode.get()=='preserve':
            show_preservation();return
        ident=identities.get(usb.get())
        if not ident:
            focus_usb();info.set('Please select a USB stick first.');return
        from usb_inspection import open_report
        open_report(root,ident,lambda:identities.get(usb.get()) if not writing_usb else None)
    def accept_media(number,kind,identity,data):
        nonlocal identities,scan_id
        if writing_usb:return
        scan_id+=1
        disconnect_ai()
        pause_paragon.set(False)
        local_mode.set(kind=='Internal SSD')
        local_choices.clear()
        layout.clear()
        usb.set('')
        if local_mode.get():
            ntfs_on.set(False)
            layout.update(data)
            local_choices.update(local_boot.targets(data))
            identities={key:local_boot.device_id(d) for key,(k,d) in local_choices.items() if k=='separate'}
            labels=list(local_choices)
        else:
            identities={usb_label(identity):identity}
            labels=list(identities)
        usb.configure(state='readonly',values=labels)
        chosen=next((k for k,v in identities.items() if v==identity),None)
        if not chosen:
            info.set('Goal has changed. Please reselect.')
            return
        usb.set(chosen)
        if number==2 or local_mode.get():load_usb()
        usb_mode.set('recreate' if number==1 else 'update')
        if number==1:iso.set('');iso.configure(values=())
        info.set(kind+' · '+install_methods.ROUTES[number-1][0]+' · '+chosen)
        focus_usb()
        update_nav()

    def select_method(number):
        if writing_usb:return
        if number in (1,2):
            install_methods.pick_media(root,number,disks,accept_media)
            return
        if number==6:
            def export_cfg():
                if mode.current()!=0 or osbox.get()!='Windows' or target.get()!='Windows':
                    raise ValueError('For export, select this PC and Windows as your starting destination.')
                return device_cfg()
            install_methods.virtual_window(root,export_cfg,settings_ui.get_state)
            return
        if number in (3,4):
            if mode.current()!=0 or osbox.get()!='Windows' or target.get()!='Windows':
                messagebox.showwarning(tr('Installation'),tr('Choose this PC, local GPU and Windows as your starting destination.'),parent=root)
                return
            install_methods.storage(root,number,device_cfg,settings_ui.get_state)
            return
        if number==5:
            local_mode.set(True)
            change_destination('once')
            focus_usb()
    method_button=ttk.Button(method_row,text=tr('Choose installation …'),command=lambda:install_methods.choose(root,select_method) if not writing_usb else None)
    method_button.pack(side='left')
    ttk.Label(method_row,text=tr('6 options  ·  USB, SSD, one-time and persistent boot'),style='Notice.TLabel').pack(side='left',padx=10)
    inspect_name=tk.StringVar(value='Check USB')
    ttk.Button(second,textvariable=inspect_name,command=inspect_usb).pack(side='right',padx=3)
    make_toggle(second,'Local',local_mode,command=change_destination).pack(side='right',padx=4)
    usb.pack(side='left',fill='x',expand=True,padx=3)

    ttk.Label(bootpage,text=tr('Choose categories'),style='Header.TLabel').pack(anchor='w')
    ttk.Label(bootpage,text=tr('Select entire groups or customize individual packages in step 3.'),style='Notice.TLabel').pack(fill='x',pady=6)
    def _cat_click(key):
        # Category of/from switches all compatible files of the category.
        # Incompatible remain red, are not activated.
        apply_category_toggle(active,items,key,cat_vars[key].get(),current().family)  # Other categories remain (No clear before the calculation)
        if key=='boot':remember['usb'].set(cat_vars[key].get())
        if key=='ventoy':rescue.set(cat_vars[key].get())
        if key in ('registry','laptop'):
            # Individual OS changes require their own confirmation in Settings.
            book.select(settingspage)
        show()
    for _ck,_cl in CATEGORIES:
        _row=make_toggle(bootpage,_cl,cat_vars[_ck],command=(lambda k=_ck:_cat_click(k)),compatible=(lambda k=_ck:category_state(items,active|set(wishlist()),current().family,remember['usb'].get(),{'ventoy':rescue.get()})[k]['state']!='INCOMPATIBLE'))
        _row.pack(anchor='w',pady=1,fill='x');cat_toggles[_ck]=_row
        _cnt=ttk.Label(bootpage,text='');_cnt.pack(anchor='w',padx=28);cat_counts[_ck]=_cnt
    ttk.Label(bootpage,text=tr('Ventoy → Local EFI start file (Details about the Ventoy Category)'),style='Header.TLabel').pack(anchor='w',pady=(12,0))
    ttk.Label(bootpage,text=tr('These options work before Windows or Linux. For driver programs, see Programs and Profiles. Diagnosis is optional, shows data for four seconds and does not change GPU values.'),style='Notice.TLabel').pack(fill='x',pady=10)
    bar=ttk.Frame(bootpage);bar.pack(anchor='w',pady=5)
    design_badges={}
    for key,label in [('keep','Keeping design'),('matrix','Matrix'),('yumi','YUMI-Original')]:
        ttk.Radiobutton(bar,text=tr(label),value=key,variable=style).pack(side='left',padx=(8,2))
        b=tk.Label(bar,text=tr('○ OFF'),bg='#4a4a4a',fg='#d0d0d0',font=('Segoe UI',9,'bold'),padx=8,pady=2);b.pack(side='left');design_badges[key]=b
    def _design_badges(*a):
        for k,b in design_badges.items():
            st=badge_state(style.get()==k);b.configure(text=tr(st['text']),bg=st['badge_bg'],fg=st['badge_fg'])
    style.trace_add('write',_design_badges);_design_badges()
    for key,label in [('pci','Displaying PCI devices  /  lspci'),('display','Show graphics modes  /  videoinfo')]:
        make_toggle(bootpage,label,checks[key]).pack(anchor='w',pady=3,fill='x')
    ttk.Label(bootpage,text=tr('GPU-Bootmodule'),style='Header.TLabel').pack(anchor='w',pady=(14,5))
    for key,label in zip(('usb','rebar','rebaruefi'),('nv-uefi-unlocker rc7   ·   After Ventoy, before Windows','NvStrapsReBar   ·   Deactivated on all rc7 GPUs (16/20/30/40), rc7 makes ReBAR itself','ReBarUEFI   ·   Deactivated on all rc7 GPUs (16/20/30/40), Only GTX10 remains')):
        row=make_toggle(bootpage,label,remember[key],compatible=(lambda k=key:boot_compat(k)))
        row.pack(anchor='w',pady=2,fill='x');boot_toggles[key]=row
    remember['usb'].trace_add('write',lambda *a:[r.refresh() for r in boot_toggles.values()])
    ttk.Label(bootpage,text=tr('Ventoy can start NVUNLOCK once before Windows or start Windows directly.'),wraplength=630).pack(anchor='w',pady=8)

    button(tools,'Update versions',update)
    tools.add_separator()
    button(tools,'All USB packages',lambda:(active.update(x['key'] for x in items if matches(x['key'],osbox.get()[0],current().family) and pin(x['key'],osbox.get()[0],pre.get())),show()))
    online.trace_add('write',lambda *args:show())
    def clear_choices():
        active.clear()
        for flag in remember.values():flag.set(False)
        show()
    button(tools,'Delete the selection',clear_choices)
    for group in (rescue_row,third):
        for item in group.winfo_children():
            if hasattr(item,'checkbutton'):item.pack_configure(fill='x',expand=True)

    panel=apps
    def edit_plan():
        def accept(value):
            nonlocal plan_options
            plan_options=value
            info.set('Mod plan adopted. Save profile or check in step 5.')
            if book.index('current')==4:flow()
        try:
            code=osbox.get()[0]
            candidates=eligible(active,code,current().family)
            return mod_editor.edit(root,settings_ui.get_state(),manifest(candidates,code,pre.get()),plan_options,accept)
        except ValueError as exc:
            messagebox.showerror(tr('Mod-Plan'),str(exc),parent=root)
    ttk.Button(control_row,text=tr("Mod order and files …"),command=edit_plan).pack(side="right")
    def flow():
        use_custom_selection()
        if minimal_usb():
            summary.configure(state='normal');summary.delete('1.0','end')
            summary.insert('end',tr('Minimal setup')+'\n\n','heading')
            try:
                identity=identities.get(usb.get())
                summary.insert('end',minimal_preview(identity) if identity else tr('Select drive'))
            except Exception as exc:
                summary.insert('end',str(exc),'alert')
            summary.configure(state='disabled');book.select(review);return
        kind,d=local_choice()
        if kind in ('system','spare','existing','front','once'):
            summary.configure(state='normal');summary.delete('1.0','end')
            summary.insert('end',(usb.get() or 'Choosing a local destination')+'\n\n','heading')
            if kind=='system':summary.insert('end',local_boot.plan(layout) if layout else 'Drives are tested …')
            elif kind=='once':summary.insert('end',next_start.SUMMARY)
            elif kind=='front':summary.insert('end','P1 Ventoy → P2 VTOYEFI → P3 NVUNLOCK → Existing data\n\n'
                'The wizard checks how much space Windows can gain by shrinking and moving NTFS forward. '
                'The sample only processes a new VHD copy. Windows, USB sticks and the original SSD remain unchanged.')
            else:summary.insert('end','UEFI → NVUNLOCK → Windows\n\nOnly the local EFI loader and its GPU configuration are provided. '
                'USB packages, Registry, Ventoy and WinPE are not part of the installation here. Windows startup files remain unchanged.')
            summary.configure(state='disabled');book.select(review);return
        code=osbox.get()[0]
        selected=eligible(active,code,current().family)
        selected={k for k in selected if pin(k,code,pre.get()) or k in LOGIN[code] or k=='basalt'}
        plan=manifest(selected,code,pre.get())
        def names(keys):return ', '.join(x['name'] for x in items if x['key'] in keys) or '–'
        lines=[current().family+' · '+current().variant,'1   Ventoy → '+('NVUNLOCK → Windows' if target.get()=='Windows' else target.get()),
               '2   Files on the target drive · No automatic start',names(set(plan['packages']) | (selected & {'basalt'})),
               '3   At sign-in · Configure once on the target PC',names(plan['session']),
               'Not active / Other hardware or platform',names(active-selected),
               'Manual tools require their own set-up. No automatic use of clock profiles.',
               'See Settings for Unlocker, Vix and NVENC. Research entries without a release cannot be installed.']+['• '+r['name']+'  /  '+next(x['assessment'][1] for x in items if x['key']==r['key']) for r in placeholders()]
        lines[1]+='  ·  '+seconds.get()+' s  ·  '+style.get()+'  ·  Diagnostics '+(', '.join(checked()) or 'off')
        if wishlist():lines.insert(0,'Boot sequence · '+', '.join(wishlist()))
        dev=settings_model.deviations(settings_ui.get_state())
        if dev:lines.insert(0,'Deviations from the standard profile\n'+', '.join(dev))
        lines.insert(0,render_disabled(boot_order(items,active,current().family)))
        lines.append(bd.overview_text(settings_ui.get_state()['enabled'],settings_model.OPTIONS))
        try:parts=ntfs_plan_text()
        except ValueError:parts='Please check the size of the data partition in step 1.'
        summary.configure(state='normal');summary.delete('1.0','end')
        summary.insert('end',(usb.get() or 'No drive selected')+'\n','heading')
        summary.insert('end',ui.mode_text(usb_mode.get())+'\n','alert' if usb_mode.get()=='recreate' else 'heading')
        if usb_mode.get()!='update':summary.insert('end',parts+'\n')
        summary.insert('end',f'{hw.get()}   ·   System {osbox.get()}   ·   Boot target {target.get()}   ·   {seconds.get()} s\n')
        summary.insert('end','Key 9  '+('WinPE rescue' if rescue.get() else 'Off')+
                       '   ·   Back up Windows EFI  '+('Yes' if backup_efi.get() else 'No')+'\n')
        summary.insert('end',f'{len(plan["packages"])} USB packages   ·   {len(plan["session"])} at sign-in   ·   {len(dev)} Profile changes\n','heading')
        try:
            instructions=delivery.summary(plan,plan_options)+'\n\n'+mod_steps.describe(settings_ui.get_state(),plan_options)
        except ValueError as exc:
            instructions='Examining the plan · '+str(exc)
        summary.insert('end',mode.get()+'\n','heading')
        summary.insert('end',instructions+'\n\n')
        if diagnostics.latest:
            import host_diagnostics
            summary.insert('end','Diagnostic Builder PC · '+diagnostics.latest['status']+'\n','heading')
            for note in host_diagnostics.advice(diagnostics.latest,[]):
                summary.insert('end',note+'\n','alert')
        summary.insert('end','Further details\n','heading')
        summary.insert('end','\n\n'.join(lines));summary.configure(state='disabled')
        summary.yview_moveto(0)
        book.select(review)
    summary=ui.review_text(review)
    summary.bind('<Tab>',lambda event:(forward.focus_set(),'break')[1])
    def navigate(step):
        index=book.index('current');last=len(pages)-1
        if step>0 and index==last:
            if local_mode.get():return save()
            if usb.get() not in identities:
                focus_usb()
                info.set('Before writing, please select the stick and check the mode.')
                return
            return save()
        if minimal_usb() and ((index==0 and step>0) or (index==last and step<0)):
            book.select(review if step>0 else pages[0]);return
        book.select(pages[max(0,min(last,index+step))])
    forward=ttk.Button(nav,style='Go.TButton',command=lambda:navigate(1));forward.pack(side='right')
    back=ttk.Button(nav,text=tr('Back'),command=lambda:navigate(-1));back.pack(side='right',padx=7)
    ttk.Button(nav,textvariable=inspect_name,command=inspect_usb).pack(side='right',padx=(0,4))
    status_box=ttk.Frame(nav)
    status_box.pack(side='left',fill='x',expand=True)
    context=ttk.Label(status_box,anchor='w',width=1)
    context.pack(fill='x')
    notice=ttk.Label(status_box,style='Quiet.TLabel',width=1,anchor='w',cursor='hand2')
    notice.pack(fill='x',pady=(2,0))
    ui.compact_label(notice,info)
    notice.bind('<Button-1>',lambda e:show_scroll(root,'Status',info.get()) if info.get() else None)
    def update_nav(*args):
        i=book.index('current')
        last=i==len(pages)-1
        destructive=usb_mode.get()=='recreate'
        back.configure(state='disabled' if i==0 else 'normal')
        label=('Delete all …' if destructive else 'Keep data …' if usb_mode.get()=='preserve' else 'Update USB …') if usb_name.get() else 'Select drive'
        kind,d=local_choice()
        inspect_name.set('One-time boot …' if kind=='once' else 'Testing SSD' if local_mode.get() else 'Check USB')
        if local_mode.get():
            label={'once':('Checking for withdrawal …' if next_start.RECEIPT.exists() else 'Check one-time start …'),'front':'Setting up front …','existing':'Directly install …','spare':'Creating FAT32 …','system':'Comparisons …','separate':('Update SSD …' if usb_mode.get()=='update' else 'Setting up an SSD …')}[kind]
        hint='Ventoy + NVUNLOCK only. Add ISO files to /YUMI.' if setup_choice.get()=='minimal' else 'Packages, recovery and optional DATA'
        if local_mode.get() or (usb_name.get() and usb_mode.get()=='update'):hint='Applies to new USB setups only'
        setup_hint.configure(text=tr(hint))
        if minimal_usb():
            starts.pack_forget()
        elif not starts.winfo_manager():
            starts.pack(fill='x',pady=3)
        forward.configure(text=tr(label) if last else tr('Next')+'  →  '+tr(ui.STEPS[-1 if minimal_usb() and i==0 else i+1]),
                          style='Danger.TButton' if destructive and last else 'Go.TButton')
        device=usb_name.get().split(' · ')[0] or 'No drive'
        textstyle='Warn.TLabel' if usb_mode.get()!='update' else 'Safe.TLabel'
        current_mode=ui.mode_text(usb_mode.get()) if usb_name.get() else 'Select target'
        mode_buttons['recreate'].configure(text=tr('Setting up empty SSD' if kind=='separate' else 'Delete all partitions'))
        if kind=='separate' and d['state']=='empty':current_mode='Setting up Empty Internal SSD'
        for action,btn in mode_buttons.items():
            btn.configure(state='normal' if kind=='usb' or (kind=='separate' and action=={'system':'update','empty':'recreate','plain':'preserve'}[d['state']]) else 'disabled')
        if kind=='once':current_mode='One-time boot · Without Ventoy'
        if kind=='front':current_mode='Create space in front · Delay NTFS'
        if kind in ('system','spare','existing'):
            current_mode='Test only · No changes' if kind=='system' else 'Direktstart · Without Ventoy'
        context.configure(text=tr(f'{i+1} / 5    ·    {device}    ·    '+current_mode),style=textstyle)
        mode_hint.configure(text=tr(current_mode),style=textstyle)
        if usb_mode.get()!='update':maintenance_row.pack(fill='x')
        else:
            maintenance_row.pack_forget()
            pause_paragon.set(False)
        if usb_mode.get()=='preserve':inspect_plan.pack(side='right')
        else:inspect_plan.pack_forget()
        if destructive and kind=='usb' and not minimal_usb():ntfs_row.pack(fill='x',pady=4)
        else:ntfs_row.pack_forget()
    def page_changed(*args):
        update_nav()
        i=book.index('current')
        if i in (1,2):show()
        if i==len(pages)-1:flow()
    def shortcut(fn):
        def handle(event):
            if not writing_usb and root.grab_current() is None:
                fn()
            return 'break'
        return handle
    def find_packages():
        book.select(apps)
        root.after_idle(flt.focus_set);flt.selection_range(0,'end')
    for index in range(len(pages)):
        root.bind(f'<Alt-Key-{index+1}>',shortcut(lambda i=index:book.select(i)))
    root.bind('<Control-f>',shortcut(find_packages))
    root.bind('<Alt-u>',shortcut(focus_usb))
    root.bind('<F1>',shortcut(lambda:ui.help_window(root,book.index('current'),lambda:help_pages.open_help(root))))
    setup_choice.trace_add('write',update_nav)
    usb_mode.trace_add('write',update_nav)
    usb_name.trace_add('write',update_nav)
    book.bind('<<NotebookTabChanged>>',page_changed)
    update_nav()
    t1.action_button(profilebar,'flow',flow)
    t1.action_button(profilebar,'load',lambda:transfer(False))
    t1.action_button(profilebar,'export',lambda:transfer(True))
    def save_named_profile():
        try:
            _n=simpledialog.askstring(tr('Save profile'),tr('Profile name:'),initialvalue=profile_store.default_profile_name(gpu(),identity_key(identities[usb.get()]) if usb.get() in identities else 'PC'),parent=root)
            if _n is None:return
            _d=draft();_p,_changed=profile_store.save_named_if_changed(_n,_d)
            if _changed:profile_store.save_standard(_d)
            info.set('Profile "'+profile_store.sanitize_name(_n)+'" '+('stored and noted as standard' if _changed else 'Unchanged - not stored')+': '+', '.join(profile_store.list_profiles()))
        except Exception as e:messagebox.showerror(tr('Profile'),str(e))
    def load_standard_profile():
        _d=profile_store.load_standard()
        if not _d:messagebox.showinfo(tr('Default'),tr('No standard profile saved yet. Save profile first.'));return
        restore(_d);info.set('Standard profile loaded.')
    t1.action_button(profilebar,'save',save_named_profile)
    t1.action_button(profilebar,'standard',load_standard_profile)
    t1.action_button(profilebar,'defaults',reset)
    t1.action_button(profilebar,'repair',lambda:save(True))
    def profile_list_window():
        win=tk.Toplevel(root);win.title(tr('Profiles - List, Import, Delete (Right-click)'))
        ttk.Label(win,text=tr('Existing profiles. Double-click = load. Right click = Remove. Import = Profile JSON of File.')).pack(anchor='w',padx=12,pady=8)
        lb=tk.Listbox(win,width=64,height=16);lb.pack(fill='both',expand=True,padx=12)
        def refresh():
            lb.delete(0,'end')
            for _n in profile_store.list_profiles():lb.insert('end',_n)
            if usb.get() in identities:
                for _n in profile_store.list_profiles(Path(identities[usb.get()].split('|')[0])):
                    lb.insert('end',_n+'  [Drive '+usb.get()+':]')
        def chosen():
            _s=lb.curselection();return lb.get(_s[0]) if _s else None
        def load_chosen(*_a):
            _n=chosen()
            if not _n:return
            try:
                if '  [Drive ' in _n:restore(profile_store.load_named(_n.split('  [Drive ')[0],Path(identities[usb.get()].split('|')[0])))
                else:restore(profile_store.load_named(_n))
                info.set('Profile loaded · '+_n);win.destroy()
            except Exception as e:messagebox.showerror(tr('Profile'),str(e),parent=win)
        def delete_chosen():
            _n=chosen()
            if not _n:return
            if not messagebox.askyesno(tr('Remove profile'),'Profile "'+_n+'" Really deleted?',parent=win):return
            try:
                if '  [Drive ' in _n:profile_store.delete_profile(_n.split('  [Drive ')[0],Path(identities[usb.get()].split('|')[0]))
                else:profile_store.delete_profile(_n)
                info.set('Profile expelled: '+_n);refresh()
            except Exception as e:messagebox.showerror(tr('Profile'),str(e),parent=win)
        def import_chosen():
            _src=filedialog.askopenfilename(filetypes=[('Profile','*.json')],parent=win)
            if not _src:return
            try:
                _n,_p,_changed=profile_store.import_profile(_src)
                info.set('Profile imported: '+_n+('' if _changed else ' (Unaltered, not newly stored)'));refresh()
            except Exception as e:messagebox.showerror(tr('Profile import'),str(e),parent=win)
        menu=tk.Menu(win,tearoff=0);menu.add_command(label=tr('Load'),command=load_chosen);menu.add_command(label=tr('Delete'),command=delete_chosen)
        def right_click(ev):
            _i=lb.nearest(ev.y)
            if _i>=0:lb.selection_clear(0,'end');lb.selection_set(_i);menu.tk_popup(ev.x_root,ev.y_root)
        lb.bind('<Double-Button-1>',load_chosen);lb.bind('<Button-3>',right_click);lb.bind('<Delete>',lambda e:delete_chosen())
        bar=ttk.Frame(win);bar.pack(fill='x',padx=12,pady=8)
        ttk.Button(bar,text=tr('Load'),command=load_chosen).pack(side='left',padx=3)
        ttk.Button(bar,text=tr('Import ...'),command=import_chosen).pack(side='left',padx=3)
        ttk.Button(bar,text=tr('Delete (Right-click)'),command=delete_chosen).pack(side='left',padx=3)
        ttk.Button(bar,text=tr('Closure'),command=win.destroy).pack(side='right',padx=3)
        refresh()
    ttk.Button(profilebar,text=tr('Manage profiles'),command=profile_list_window).grid(row=0,column=7)
    ui.reflow(profilebar)

    foot=ttk.Frame(panel)
    foot.pack(side='bottom',fill='x',pady=(5,0))
    ttk.Button(foot,text=tr('Details'),command=lambda:show_scroll(root,'Package selection',desc.get())).pack(side='right')
    footer=ttk.Label(foot,width=1,padding=4,style='Quiet.TLabel')
    footer.pack(side='left',fill='x',expand=True)
    ui.compact_label(footer,desc)
    frame=ttk.Frame(panel);frame.pack(fill='both',expand=True)
    tree=ttk.Treeview(frame,columns=('pick','project','os','status','version','when'),show='headings',selectmode='browse')
    for c,h,w in zip(tree['columns'],['Choice','Project','OS','Deployment','Version','Date'],[100,300,65,185,135,108]):
        tree.heading(c,text=tr(h));tree.column(c,width=w,minwidth={'pick':128,'project':225,'status':170,'when':98}.get(c,60))
    horizontal=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview)
    def scroll_range(first,last):
        if float(first)<=0 and float(last)>=1:horizontal.pack_forget()
        elif not horizontal.winfo_manager():horizontal.pack(side='bottom',fill='x',before=scroll)
        horizontal.set(first,last)
    tree.config(xscrollcommand=scroll_range)
    scroll=ttk.Scrollbar(frame,command=tree.yview)
    tree.config(yscrollcommand=scroll.set)
    scroll.pack(side='right',fill='y');tree.pack(side='left',fill='both',expand=True)
    tree.tag_configure('picked',background='#183832',foreground='#ffffff')
    tree.tag_configure('off',foreground='#9aa0a6')
    tree.tag_configure('incompatible',background='#43232d',foreground='#ffb3b3')
    def show(*args):
        for r in boot_toggles.values():r.refresh()  # Tab2 disabled/green on GPU change
        enabled=settings_ui.get_state()['enabled']
        virtual={'ventoy':rescue.get(),
                 'registry':any(on and key.startswith('reg_') for key,on in enabled.items()),
                 'laptop':any(on and key.startswith('lpp_') for key,on in enabled.items())}
        _states=category_state(items,active|set(wishlist()),current().family,remember['usb'].get(),virtual)
        for _ck,_st in _states.items():
            cat_vars[_ck].set(_st['state']=='ACTIVE')
            cat_counts[_ck].configure(text=tr(f"{_st['selected']}/{_st['total']} Packages selected   ·   {_st['incompatible']} incompatible"))
            cat_toggles[_ck].refresh()
        tree.delete(*tree.get_children())
        _groups=group_items(items)
        _allowed=None
        if flt.get() or scope.current()>0:
            found=search_index.search(flt.get()) if flt.get() else items
            _allowed=ui.filter_ids(found,scope.current(),active|set(wishlist()),current().family)
        for _ck,_cl in CATEGORIES:
            _st=_states[_ck]
            if _allowed is not None and not any(id(x) in _allowed for x in _groups[_ck]):continue
            _parent=tree.insert('','end',iid='cat:'+_ck,open=True,values=(('✕ INCOMPATIBLE' if _st['state']=='INCOMPATIBLE' else '☑ ACTIVE' if _st['state']=='ACTIVE' else '☐ OFF'),_cl,'',f"Group  ·  {_st['selected']}/{_st['total']} selected",'',''),tags=('incompatible',) if _st['state']=='INCOMPATIBLE' else ('picked',) if _st['state']=='ACTIVE' else ('off',))
            for x in _groups[_ck]:
                if _allowed is not None and id(x) not in _allowed:continue
                k=x['key'];picked=k in active or k in wishlist()
                r=select(x.get('releases',[]),pre.get())[0]
                v=r[2]['tag_name'] if r else x.get('status','–')
                asset=pin(k,osbox.get()[0],pre.get())
                if asset and not online.get():v=asset['tag']
                day=r[2]['published_at'] if r else x.get('date','')
                compat,reason=compatibility(x,current().family)
                state='Not loaded' if not compat else 'Outdated metadata' if x.get('error') else status_label(
                    status(k,osbox.get()[0],pre.get(),current().family),x['os'],osbox.get()[0])
                tree.insert(_parent,'end',iid=k,values=(tree_pick(picked,compat),x['name'],x['os'],state,v,day[:10]),
                            tags=('incompatible',) if not compat else ('picked',) if picked else ('off',))
        hits.set(f'{len(items) if _allowed is None else len(_allowed)} of {len(items)}')
        visible=[x for x in items if _allowed is None or id(x) in _allowed]
        picked_count, blocked_count = ui.package_counts(visible,active|set(wishlist()),current().family)
        desc.set('No hits. Change or reset search term.' if _allowed==set() else
                 f"{picked_count} selected · {blocked_count} incompatible   ·   Space or double-click to switch")
    def details(*args):
        if not tree.selection():return
        if tree.selection()[0].startswith('cat:'):
            _ck=tree.selection()[0][4:];_st=category_state(items,active|set(wishlist()),current().family,remember['usb'].get(),{'ventoy':rescue.get()})[_ck]
            hint='For the entire group, reset the search first.' if flt.get() or scope.current()>0 else 'Spacebar switches the whole group.'
            desc.set(f"{_st['label']}   ·   {_st['selected']}/{_st['total']} Selected   ·   {_st['incompatible']} incompatible. {hint}");return
        x=next(x for x in items if x['key']==tree.selection()[0])
        _,stable,beta=select(x.get('releases',[]))
        def label(t):return str(t[2].get('tag_name') or '–')+' '+str(t[2].get('published_at') or '')[:10] if t else '–'
        gpu_range,stage,can,why=x['assessment']
        _compat,_reason=compatibility(x,current().family)
        desc.set(f"{stage}  ·  {gpu_range}  ·  Integration: {can}\n{why}\nStable {label(stable)}   |   Preview {label(beta)}"+("" if _compat else f"\nINCOMPATIBLE: {_reason}. Package may be installed on the stick, disabled in boot order and not loaded."))
    def toggle(event):
        if tree.selection():
            k=tree.selection()[0]
            if k.startswith('cat:') and (flt.get() or scope.current()>0):
                desc.set('To switch an entire category first, reset the search.')
                return 'break'
            if k.startswith('cat:'):
                _ck=k[4:]
                if cat_toggles[_ck].checkbutton.cget('state')!='disabled':
                    cat_vars[_ck].set(not cat_vars[_ck].get());_cat_click(_ck)
                if tree.exists(k):tree.selection_set(k);tree.focus(k);tree.see(k)
                return 'break'
            if k in remember:
                if boot_compat(k):remember[k].set(not remember[k].get());show()
                if tree.exists(k):tree.selection_set(k);tree.focus(k);tree.see(k)
                return 'break'
            # Dual-Boot: Package of the other OS is installed on the stick,
            # is only active under his OS (For example, LACT only on Linux).
            # No pop-up blocker, checkmark is set.
            active.symmetric_difference_update({k})
            if k=='slimit' and k in active:active.add('slimitd')
            if k=='slimitd' and k not in active:active.discard('slimit')
            show()
            if tree.exists(k):tree.selection_set(k);tree.focus(k);tree.see(k)
            return 'break'
    _debounce=perf.Debouncer(root,180)  # Search debounces instead of refresh per button
    def refresh_filter():
        selected=tree.focus()
        show()
        if selected and tree.exists(selected):
            tree.focus(selected);tree.selection_set(selected);tree.see(selected)
    search_term.trace_add('write',lambda *args:_debounce.call(refresh_filter))
    def focus_results(event):
        show()
        keys=[k for group in tree.get_children() for k in tree.get_children(group)]
        if keys:
            tree.focus_set();tree.selection_set(keys[0]);tree.focus(keys[0]);tree.see(keys[0])
        return 'break'
    flt.bind('<Return>',focus_results)
    flt.bind('<Down>',focus_results)
    def click(e):
        row=tree.identify_row(e.y)
        if row and tree.identify_column(e.x)=='#1':
            tree.focus_set();tree.selection_set(row);tree.focus(row);toggle(e);return 'break'
    tree.bind('<Button-1>',click)
    tree.bind('<Double-1>',lambda e:toggle(e) if tree.identify_column(e.x)!='#1' else 'break');tree.bind('<space>',toggle);tree.bind('<<TreeviewSelect>>',details)

    def _ask_install_usb(what):
        if mode.current()!=0:return 'usb_only'
        a=messagebox.askyesnocancel(what+' finished',what+' Install now?\nYes = Install now\nNo = Only on USB stick\nCancel = do nothing')
        return bd.install_decision(a)
    def _ask_copy(what):
        a=messagebox.askyesnocancel(what+' on USB',what+' Copy to the USB drive?\nYes = Copy now and during setup\nNo = Copy during setup only\nCancel = do nothing')
        d=bd.copy_decision(a)
        if d=='copy_now_and_on_rebuild' and usb.get() in identities:
            identity=identities[usb.get()]
            from usb_target import read_target
            if identity not in media_disks(identity): raise ValueError("USB changed")
            read_target(identity)
            base = Path(identity.split('|')[0])
            import rescue_store
            rescue_store.prepare(base)
            copied=bd.copy_library_to_usb(base)
            info.set(f'{len(copied)} BIOS-/Driver files now copied, re-created when restored')
        return d
    def overview_window():
        win=tk.Toplevel(root);win.title(tr('Mod overview for Windows / Linux'))
        txt=tk.Text(win,width=110,height=34,bg='#15282b',fg='#f5f5f5',font=('Segoe UI',11))
        txt.pack(fill='both',expand=True)
        txt.insert('1.0',bd.overview_text(settings_ui.get_state()['enabled'],settings_model.OPTIONS))
        txt.configure(state='disabled')
        ttk.Button(win,text=tr('Choose mods in Settings'),command=lambda:(book.select(settingspage),win.destroy())).pack(pady=6)


    def mod_page_window(page):
        # Own page per area, such as GPU mods: Groups, ACTIVE/OFF/red.
        title=dict(mod_pages.PAGES)[page]
        win=tk.Toplevel(root);win.title(title);win.geometry('980x620')
        ttk.Label(win,text=tr(title+' - Double click switches, red INCOMPATIBEL is disabled and does not load'),style='Header.TLabel').pack(anchor='w',padx=14,pady=10)
        tree=ttk.Treeview(win,columns=('state','name','detail'),show='headings')
        for col,text,width in [('state','Choice',150),('name','Mod / Software / Hardware',340),('detail','Detail / Reason',440)]:
            tree.heading(col,text=tr(text));tree.column(col,width=width)
        tree.tag_configure('on',background='#183832',foreground='#ffffff')
        tree.tag_configure('off',background='#262626',foreground='#d0d0d0')
        tree.tag_configure('incompat',background='#43232d',foreground='#ffffff')
        tree.tag_configure('group',background='#15282b',foreground='#7fffd4')
        tree.pack(fill='both',expand=True,padx=14,pady=6)
        info_label=ttk.Label(win,text='');info_label.pack(anchor='w',padx=14,pady=6)
        def rows_now():
            return mod_pages.page_rows(page,items,active,current().family,settings_ui.get_state()['enabled'],remember['usb'].get(),{'ventoy':rescue.get()})
        def refresh():
            tree.delete(*tree.get_children());group=None
            for row in rows_now():
                if row['group']!=group:
                    group=row['group'];tree.insert('','end',iid='group:'+group,values=('',group,''),tags=('group',))
                tag='incompat' if not row['compatible'] else 'on' if row['on'] else 'off'
                tree.insert('','end',iid=row['source']+':'+row['key'],values=(row['badge'],row['label'],row['detail']),tags=(tag,))
            c=mod_pages.counts(rows_now());info_label.configure(text=tr(f"{c['active']} ACTIVE · {c['off']} OFF · {c['incompatible']} Red INCOMPATIBLE (boot disabled, not loaded)"))
        def toggle_page(_event=None):
            iid=tree.focus()
            if not iid or iid.startswith('group:'):return
            source,key=iid.split(':',1);row=next((r for r in rows_now() if r['key']==key and r['source']==source),None)
            if not row or not row['compatible']:return  # red: Disabled, not loaded
            if source=='settings' and key in settings_ui.vars:
                settings_ui.vars[key].set(not settings_ui.vars[key].get());settings_ui._toggle(key)
            elif source=='catalog':
                active.symmetric_difference_update({key});show()
            refresh()
        tree.bind('<Double-1>',toggle_page);tree.bind('<space>',toggle_page)
        bar=ttk.Frame(win);bar.pack(fill='x',padx=14,pady=8)
        ttk.Button(bar,text=tr('Refresh'),command=refresh).pack(side='left',padx=3)
        ttk.Button(bar,text=tr('Choose mods in Settings'),command=lambda:(book.select(settingspage),win.destroy())).pack(side='left',padx=3)
        refresh()

    def registry_window():
        win=tk.Toplevel(root);win.title(tr('This PC · Registry and scripts'));win.geometry('870x570')
        ttk.Label(win,text=tr('Local Windows settings · No USB required'),style='Header.TLabel').pack(anchor='w',padx=14,pady=10)
        if mode.current()!=0:
            # A foreign device profile must not become a local registry preset.
            local_state=settings_model.defaults()
            local_options=mod_steps.validate()
            ttk.Label(win,text=tr('Other target PC selected, only local default values apply.'),style='Warn.TLabel').pack(anchor='w',padx=14)
        else:
            local_state=settings_ui.get_state()
            local_options=mod_steps.validate(dict(plan_options,layers=[],packages={},other=False))
        bar=ttk.Frame(win);bar.pack(side='bottom',fill='x',padx=14,pady=8)
        out=ui.review_text(win)
        def refresh():
            out.configure(state='normal');out.delete('1.0','end')
            out.insert('end',mod_steps.describe(local_state,local_options)+'\n\n')
            out.insert('end','Local status of primary values\n','heading')
            out.insert('end',rs.render_page(local_state));out.configure(state='disabled')
        def changed(opts):
            nonlocal local_options
            local_options=opts
            refresh()
        def apply_now():
            tokens=mod_steps.tokens(local_state,local_options)
            if not tokens:
                messagebox.showinfo(tr('No selection'),tr('Nothing is applied.'),parent=win);return
            if not ask_scroll(win,'This PC',mod_steps.describe(local_state,local_options)+
                              '\n\nApply only on this PC? Windows creates a registry backup in local app data (NVUNLOCKwVENTOY / Backups / Registry).',
                              yes='Apply locally',no='Cancel'):return
            try:
                result=run_registry_apply(tokens)
                refresh()
                show_scroll(win,'Re-read Registry After Applying',result.stdout+
                            '\nIf a main value is still missing or incorrect, check the selected individual values.')
            except Exception as exc:messagebox.showerror(tr('Registry'),str(exc),parent=win)
        def fix_check():
            result=subprocess.run([pwsh_exe(),'-NoProfile','-File',str(script_path('Fix-Check.ps1'))],
                                  capture_output=True,text=True,input='\n',timeout=100)
            show_scroll(win,'Fix-Check',result.stdout+'\n'+result.stderr)
        for label,fn in [('Reading new',refresh),('Choose values …',lambda:mod_editor.edit(win,local_state,{},local_options,changed,True)),
                         ('Apply locally …',apply_now),('Fix-Check',fix_check),('Opening scripts',programs_window)]:
            ttk.Button(bar,text=tr(label),command=fn).pack(side='left',padx=3)
        refresh()
        return win
    def bios_window():
        win=tk.Toplevel(root);win.title(tr('BIOS Mod'));win.geometry('920x620')
        ttk.Label(win,text=tr('BIOS Mod - read, modify, flash, import'),style='Header.TLabel').pack(anchor='w',padx=14,pady=10)
        ttk.Label(win,text=tr('Library: '+str(bd.DEFAULT_LIBRARY)+'  (BIOS-Tools\\<Hardware>\\Original|Modded|Firmware, all GPUs on all sticks)'),wraplength=720).pack(anchor='w',padx=14)
        row=ttk.Frame(win);row.pack(fill='x',padx=14,pady=8)
        ttk.Label(row,text=tr('Hardware')).pack(side='left');hw_entry=ttk.Entry(row,width=28);hw_entry.insert(0,current().family);hw_entry.pack(side='left',padx=4)
        ttk.Label(row,text=tr('Manufacturer')).pack(side='left');vendor=ttk.Combobox(row,values=['NVIDIA','AMD','Intel'],width=12);vendor.configure(state='readonly');vendor.current(0);vendor.pack(side='left',padx=4)
        import flash_tools
        tools = ttk.Frame(win)
        tools.pack(fill="x", padx=14, pady=5)
        choice = tk.StringVar(value="Default")
        custom = tk.StringVar()
        def choose_exe():
            path = filedialog.askopenfilename(parent=win, title=tr("Selecting Flashers"),
                                               filetypes=[("Windows program", "*.exe")])
            if path:
                custom.set(path)
                choice.set("Custom EXE")
            elif not custom.get():
                choice.set("Default")
            show_cmds()
        ttk.Label(tools, text=tr("Flasher")).pack(side="left")
        ttk.Radiobutton(tools, text=tr("Default"), variable=choice, value="Default",command=lambda:show_cmds()).pack(side="left")
        ttk.Radiobutton(tools, text=tr("Custom EXE"), variable=choice, value="Custom EXE", command=choose_exe).pack(side="left")
        ttk.Entry(tools, textvariable=custom, state="readonly", width=48).pack(side="left", padx=5)
        ttk.Button(tools, text=tr("Browse …"), command=choose_exe).pack(side="left")
        vendor.bind("<<ComboboxSelected>>", lambda e: (choice.set("Default"), custom.set(""), show_cmds()))
        ttk.Label(win, text=tr("Standard uses NVFlash 5.867 or AMDVBFlash 5.0.905. Before starting, you can change the arguments.")).pack(anchor="w", padx=14)
        out=tk.Text(win,height=14,bg='#15282b',fg='#f5f5f5');out.pack(fill='both',expand=True,padx=14,pady=6)
        def show_cmds():
            c=bd.bios_commands(vendor.get(),hw_entry.get());out.delete('1.0','end')
            if vendor.get() in flash_tools.TOOLS:
                tool=custom.get() if choice.get()=="Custom EXE" else flash_tools.TOOLS[vendor.get()][1]
                for task,filekey in (("read","backup"),("flash","modded")):
                    c[task]=subprocess.list2cmdline([tool,*flash_tools.arguments(vendor.get(),task,c[filekey])])
            out.insert('1.0',f"Read: {c['read']}\nModify: {c['modify']}\nFlash: {c['flash']}\nBackup: {c['backup']}\nModded: {c['modded']}")
            return c
        def do_import(kind):
            src=filedialog.askopenfilename(title=tr(kind+' BIOS/Importing firmware (Also other PCs)'))
            if not src:return
            dst,meta=bd.import_bios(src,hw_entry.get(),kind)
            out.insert('end',f"\nImported {kind}: {dst} sha256={meta['sha256'][:16]}...")
            _ask_copy('BIOS library')
        def run_tool(operation, original=False):
            try:
                brand=vendor.get()
                if brand not in flash_tools.TOOLS:
                    raise ValueError("For this card, the manufacturer program is required.")
                selected = custom.get() if choice.get() == "Custom EXE" else None
                if selected == "":
                    raise ValueError("Please select an EXE.")
                c=show_cmds()
                path=Path(c["backup"])
                if operation=="read":
                    path.parent.mkdir(parents=True,exist_ok=True)
                    if path.exists():
                        raise ValueError("Backup already available. Use your own hardware name.")
                else:
                    directory=bd.library_paths()["bios"]/bd.hardware_folder(hw_entry.get())
                    originals=list((directory/"Original").glob("*.rom"))
                    if not any(x.stat().st_size for x in originals):
                        raise ValueError("First read or import an original ROM.")
                    kind="Original" if original else "Modded"
                    file=filedialog.askopenfilename(parent=win, title=tr(kind+" select"),
                              initialdir=str(directory/kind), filetypes=[("GPU-BIOS","*.rom")])
                    if not file:return
                    path=Path(file)
                    if not path.stat().st_size or (original and path not in originals):
                        raise ValueError("Invalid ROM selection.")
                    if not messagebox.askyesno(tr("Checking GPU"), f"{brand} · {hw_entry.get()}\n{path}\n"
                            "Match card, board and memory? Power supply connected?",
                            parent=win,default="no"):return
                result=flash_tools.review(win,brand,operation,path,selected)
                if result is None:return
                out.insert("end", f"\n{operation} · Exit {result.returncode}")
                if result.returncode:
                    raise ValueError("Flasher reports an error.")
                if operation=="read":
                    bd.import_bios(path,hw_entry.get(),"Original")
                    _ask_copy("Original-ROM")
            except Exception as exc:
                messagebox.showerror(tr("GPU-BIOS"),str(exc),parent=win)
        def prepare_rescue():
            import rescue_store
            try:
                path=filedialog.askopenfilename(parent=win,title=tr("Original ROM of this card"),
                        filetypes=[("GPU-BIOS","*.rom")])
                if not path:return
                pci=simpledialog.askstring(tr("Preparing for rescue"),tr("PCI device and subsystem (DEV-SUBSYS):"),
                         initialvalue=devid.get()+"-"+board.get(),parent=win)
                if not pci:return
                if not messagebox.askyesno(tr("Original confirmation"),
                        f"{vendor.get()} · {pci}\n{path}\nOwn unchanged original of exactly this card?",
                        parent=win,default="no"):return
                rescue_store.register(Path(path), vendor.get(),pci.upper())
                out.insert("end","\nTagged for button 9: Update USB with rescue enabled.")
            except Exception as exc:messagebox.showerror(tr("Rescue"),str(exc),parent=win)
        bar=ttk.Frame(win);bar.pack(fill='x',padx=14,pady=8)
        for i,(label,fn) in enumerate([('Show commands',show_cmds),('Read BIOS',lambda:run_tool("read")),
                         ('Original import',lambda:do_import('Original')),
                         ('Import Modded',lambda:do_import('Modded')),
                         ('Importing firmware',lambda:do_import('Firmware')),
                         ('Flash BIOS',lambda:run_tool("flash")),
                         ('Restore the original',lambda:run_tool("flash",True)),
                         ('Prepare button 9',prepare_rescue),
                         ('Copy library to USB',lambda:_ask_copy('BIOS library'))]):
            ttk.Button(bar,text=tr(label),command=fn).grid(row=i//3,column=i%3,sticky="ew",padx=3,pady=3)
        show_cmds()
    def programs_window():
        # Starting page: Opening Apps and Scripts/start (Drive + This PC).
        import program_launcher as pl
        win=tk.Toplevel(root);win.title(tr('Starting programmes'));win.geometry('980x620')
        ttk.Label(win,text=tr('Start Programs - Select App or Script, then Open/Start'),style='Header.TLabel').pack(anchor='w',padx=14,pady=10)
        ttk.Label(win,text=tr('Found on the selected USB stick and on this PC (Programs, GPU-Tools, Scripts, Windows-Tools, Downloads). It starts only after your confirmation.'),wraplength=920).pack(anchor='w',padx=14)
        search=ttk.Entry(win,width=40);search.pack(anchor='w',padx=14,pady=6)
        tree=ttk.Treeview(win,columns=('kind','name','path'),show='headings')
        for col,text,width in [('kind','Type',90),('name','Program / Script',300),('path','Path',540)]:
            tree.heading(col,text=tr(text));tree.column(col,width=width)
        tree.pack(fill='both',expand=True,padx=14,pady=6)
        status=ttk.Label(win,text='');status.pack(anchor='w',padx=14,pady=4)
        found=[]
        def roots_now():
            roots=[]
            if usb.get() in identities:roots.append(Path(identities[usb.get()].split('|')[0]))
            roots += [Path(r'C:\AI\NVUNLOCKwVENTOY'),Path.home()/'Downloads',Path.home()]
            return roots
        def refresh(*_a):
            nonlocal found
            found=pl.scan_programs(roots_now())
            filter_programs()
        def filter_programs():
            q=search.get().strip().lower();tree.delete(*tree.get_children())
            shown=0
            for i,row in enumerate(found):
                if q and q not in (row['name']+' '+row['path']).lower():continue
                tree.insert('','end',iid=str(i),values=(row['kind'],row['name'],row['path']));shown+=1
            status.configure(text=tr(f'{shown} Programs/Scripts found. Selecting and opening/Start Click.'))
        def selected_row():
            sel=tree.selection()
            return found[int(sel[0])] if sel else None
        def open_selected(_event=None):
            row=selected_row()
            if not row:messagebox.showinfo(tr('Programs'),tr('First select a program or script.'),parent=win);return
            if not messagebox.askyesno(tr('Open or run'),row['kind']+' start?\n\n'+row['name']+'\n'+row['path'],parent=win):return
            try:
                pl.launch(row['path']);status.configure(text=tr('Launched: '+row['name']))
            except Exception as e:messagebox.showerror(tr('Failure to start'),str(e),parent=win)
        def folder_selected():
            row=selected_row()
            if not row:messagebox.showinfo(tr('Programs'),tr('First select a program or script.'),parent=win);return
            try:pl.open_folder(row['path'])
            except Exception as e:messagebox.showerror(tr('Folder'),str(e),parent=win)
        tree.bind('<Double-1>',open_selected)
        program_filter = perf.Debouncer(win, 125)
        search.bind('<KeyRelease>', lambda event: program_filter.call(filter_programs))
        bar=ttk.Frame(win);bar.pack(fill='x',padx=14,pady=8)
        ttk.Button(bar,text=tr('Opening / Start'),command=open_selected).pack(side='left',padx=3)
        ttk.Button(bar,text=tr('Open the folders'),command=folder_selected).pack(side='left',padx=3)
        ttk.Button(bar,text=tr('Looking for new'),command=refresh).pack(side='left',padx=3)
        refresh()
    def driver_window():
        # One side: First question: Yes/No, then the driver mods.
        win=tk.Toplevel(root);win.title(tr('Creating NVIDIA Drivers'));win.geometry('760x560')
        ttk.Label(win,text=tr('Creating NVIDIA Drivers?'),style='Header.TLabel').pack(anchor='w',padx=14,pady=10)
        create=tk.BooleanVar(value=True)
        qrow=ttk.Frame(win);qrow.pack(anchor='w',padx=14,pady=4)
        ttk.Label(win,text=tr('Driver mods (only here, not double in tab 4):'),style='Header.TLabel').pack(anchor='w',padx=14,pady=(12,4))
        mods_frame=ttk.Frame(win);mods_frame.pack(fill='x',padx=14)
        state=settings_ui.get_state()
        for key in ('nvclean_preset','driver_generation_copy'):
            opt=settings_model.BY_KEY[key];var=tk.BooleanVar(value=state['enabled'][key])
            row=ttk.Frame(mods_frame);row.pack(anchor='w',fill='x',pady=2)
            make_toggle(row,opt['label'],var,command=lambda k=key,v=var:settings_ui.set_enabled(k,v.get())).pack(side='left',fill='x',expand=True)
            ttk.Label(mods_frame,text=tr(opt['description']),wraplength=680,justify='left').pack(anchor='w',padx=24,pady=(0,4))
        cfg=state['config']['nvclean_preset']
        for field,label in [('telemetry_off','Disable telemetry'),('keep_nvidia_container','Leave NVIDIA containers on'),('msi_interrupts','MSI-Interrupts an'),('audio_keepalive','HD-Audio Keep-Alive an')]:
            var=tk.BooleanVar(value=cfg[field]);row=ttk.Frame(mods_frame);row.pack(anchor='w',fill='x',pady=1)
            def _cfg(f=field,v=var):
                st=settings_ui.get_state();st['config']['nvclean_preset'][f]=v.get();settings_ui.set_state(st)
            make_toggle(row,label,var,command=_cfg).pack(side='left',fill='x',expand=True)
        row=ttk.Frame(win);row.pack(fill='x',padx=14,pady=8)
        ttk.Label(row,text=tr('Hardware')).pack(side='left');hw_entry=ttk.Entry(row,width=28);hw_entry.insert(0,current().family);hw_entry.pack(side='left',padx=4)
        ttk.Label(row,text=tr('Version')).pack(side='left');ver=ttk.Entry(row,width=16);ver.pack(side='left',padx=4)
        out=tk.Text(win,height=8,bg='#15282b',fg='#f5f5f5');out.pack(fill='both',expand=True,padx=14,pady=6)
        def do_generate():
            if not create.get():return
            c=settings_ui.get_state()['config']['nvclean_preset']
            preset={'telemetry_off':c['telemetry_off'],'nvidia_container':c['keep_nvidia_container'],'msi_mode':c['msi_interrupts'],'hd_audio_keep_alive':c['audio_keepalive']}
            dst,data=bd.generate_driver(hw_entry.get(),ver.get(),preset=preset)
            out.delete('1.0','end');out.insert('1.0',f"Generated: {dst}\n{data}")
            decision=_ask_install_usb('Driver')
            if decision=='install_now':
                out.insert('end','\nInstall now: NVCleanstall with preset in '+str(dst)+' start (Manually checking).')
            elif decision=='usb_only':_ask_copy('Driver generation')
        bar=ttk.Frame(win);bar.pack(fill='x',padx=14,pady=8)
        generate_btn=ttk.Button(bar,text=tr('Generate drivers'),command=do_generate);generate_btn.pack(side='left',padx=3)
        ttk.Button(bar,text=tr('Copy to USB'),command=lambda:_ask_copy('Driver generation')).pack(side='left',padx=3)
        def refresh_mods():
            for child in mods_frame.winfo_children():
                for w in [child]+list(child.winfo_children()):
                    try:w.configure(state='normal' if create.get() else 'disabled')
                    except Exception:pass
            generate_btn.configure(state='normal' if create.get() else 'disabled')
        ttk.Radiobutton(qrow,text=tr('Yes, create drivers'),value=True,variable=create,command=refresh_mods).pack(side='left',padx=4)
        ttk.Radiobutton(qrow,text=tr('No, do not create a driver'),value=False,variable=create,command=refresh_mods).pack(side='left',padx=4)
        refresh_mods()

    if smoke:
        root.withdraw()
        assert setup_choice.get()=='minimal'
        setup_choice.set('standard')
        assert not minimal_usb()
        setup_choice.set('minimal')
        assert not full_control.get() and control.conn is None
        book.select(settingspage)
        root.update_idletasks()
        assert control_row.winfo_reqwidth() > 0
        bios_window()
        for child in root.winfo_children():
            if isinstance(child, tk.Toplevel) and child.title()=="BIOS Mod":
                child.withdraw()
                child.update_idletasks()
                child.destroy()
        import socket
        control.conn, fake_peer = socket.socketpair()
        try:
            full_control.set(True)
            assert ai_action("ui_current", {})["route"] == "settings"
            assert ai_action("ui_navigate", {"route": "review"})["route"] == "review"
            assert ai_action("ui_back", {})["route"] == "settings"
            assert ai_action("studio_configure", {"seconds": 10})["updated"] == ["seconds"]
            assert ai_action("studio_status", {})["paired"]
        finally:
            fake_peer.close()
            disconnect_ai()
        book.select(0)
        adapter['values']=['RTX 4060'];adapter.current(0);local.append(('28A0','ABCD1462'));boardmap['28A0']={'ABCD1462'}
        rows=records(models,boardmap);reset();assert gpu().endswith('ABCD1462')
        assert not active and wishlist()==['usb'] and not rescue.get() and not checked()
        assert not cat_vars['registry'].get() and not cat_vars['laptop'].get()
        assert {k for k,v in settings_ui.get_state()['enabled'].items() if v}=={'unlocker_pass1','unlocker_pass2'}
        # Exercise both new setup paths with an in-memory 8 GB target.
        sample='sample USB'
        identities[sample]='X:\\|fixture|8011120640|4|plain|Fixture'
        usb.set(sample);usb_mode.set('recreate')
        root.update()
        assert minimal_usb() and not starts.winfo_manager()
        navigate(1);root.update()
        assert book.index('current')==4 and '/YUMI' in summary.get('1.0','end')
        navigate(-1);root.update()
        assert book.index('current')==0
        setup_choice.set('standard');apply_setup();root.update()
        assert active and rescue.get() and checked() and cat_vars['registry'].get()
        assert starts.winfo_manager() and ntfs_row.winfo_manager()
        navigate(1);root.update()
        assert book.index('current')==1
        book.select(0);usb.set('');del identities[sample]
        usb_mode.set('update');setup_choice.set('minimal');apply_setup();root.update()
        assert not active and not checked() and wishlist()==['usb']
        assert selected_setup()=='minimal'
        active.add('diag')
        assert selected_setup()=='standard'
        apply_setup()
        mode.current(1);fill_mode();hw.set('RTX 4060');pick(0);variant.set('Mobile');pick(1)
        assert set(devid['values'])=={U,'28A0','28E0'} and board.get()=='Unknown'
        assert draft()['gpu']=='Unknown | RTX 4060'
        board.set('ABCD1462');pick(4);assert devid.get()=='28A0'
        fill_mode();board.set('ABCD1462');pick(4)
        assert current()==Card('RTX 4060','Mobile','8 GB','28A0','ABCD1462')
        osbox.set('Linux');os_changed()
        active.update(x['key'] for x in items);pre.set(True);rescue.set(True)
        nv['priority']='High'
        val=draft();reset();restore(val);assert draft()==val and nv['priority']=='High'
        show();root.update()
        assert sum(len(tree.get_children(c)) for c in tree.get_children())==len(items)  # Page3: Categories with all files
        for vendor in ('AMD Radeon','Intel Arc'):
            mode.current(1);fill_mode();hw.set(vendor);pick(0)
            assert gpu()=='Unknown | '+vendor
            val=draft();restore(val);assert draft()==val
        assert 'ventoy_menu' not in settings_ui.get_state()['enabled']  # Ventoy is standard, not attitude
        assert settings_ui.get_state()['config']['unlocker_pass1']['countdown_seconds']==0
        flow();root.update();assert target.get() in summary.get('1.0','end') and ui.mode_text(usb_mode.get()) in summary.get('1.0','end')
        from unittest.mock import patch
        with patch('profiles.disks',return_value=[]),patch.dict(rescan.__globals__,{'disks':lambda:[], 'detect':lambda:[('1002:67DF','12341462','RX 580',''),('8086:56A0',U,'Intel Arc A770','')]}):
            rescan();assert gpu()=='1002:67DF | AMD Radeon | 12341462'
            adapter.current(1);fill_mode();assert gpu()=='8086:56A0 | Intel Arc'
            restore(draft())
        with patch("recovery.subprocess.check_output",return_value=""):
            recovery_panel();root.update()
        root.destroy();return
    def watch_usb():
        if sys.platform=='win32':
            import ctypes
            current=ctypes.windll.kernel32.GetLogicalDrives()
            if current!=watch_usb.last and not writing_usb and not local_mode.get():
                watch_usb.last=current
                try:
                    _lr=identities.get(usb.get(),'').split('|')[0][:1]
                    if not usb.get() or not ('A'<=_lr<='Z') or not current & (1<<(ord(_lr)-65)):rescan()
                    else:info.set('Modified drive · Recognition updates the list')
                except Exception as exc:info.set(str(exc))
        root.after(1500,watch_usb)
    if sys.platform=='win32':
        import ctypes
        watch_usb.last=ctypes.windll.kernel32.GetLogicalDrives()
        root.after(1500,watch_usb)
    try:rescan()
    except Exception as e:reset();info.set(str(e))
    import os
    if "PYTEST_CURRENT_TEST" not in os.environ:
        root.after(150,diagnostics.start)
    show();root.mainloop()

if __name__=='__main__':
    if '--session' in sys.argv:
        try:result=session_tools.run()
        except Exception as exc:result=[type(exc).__name__]
        if result:write(session_tools.DATA/'session-last.txt',chr(10).join(result).encode())
    elif '--refresh' in sys.argv:refresh()
    elif getattr(sys,'frozen',False) and len(sys.argv)==1:
        from win_setup import start
        start(main)
    else:main('--smoke' in sys.argv)
