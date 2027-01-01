"""Resolve NVIDIA PCI device and board IDs without inferring board compatibility."""
import re, json, os
from pathlib import Path
from catalog import read

def parse_ids(text):
    models=read('models.json')
    found={}
    vendor=device=None
    for line in text.splitlines():
        if not line.strip() or line.startswith('#'):continue
        if not line.startswith('\t'):
            vendor=line[:4].upper()
            device=None
        elif vendor=='10DE':
            if line.startswith('\t\t'):
                m=re.match(r'\t\t([0-9a-f]{4}) ([0-9a-f]{4})\s',line,re.I)
                if m and device in models:
                    found.setdefault(device,set()).add((m[2]+m[1]).upper())
            else:device=line[1:5].upper()
    return {k:sorted(v) for k,v in found.items()}

def board_ids():
    data={k:set(v) for k,v in read('boards.json').items()}
    for code in read('models.json'):
        if ':' in code:
            dev,v,d=code.split(':')
            data.setdefault(dev,set()).add(d+v)
    if os.name=='nt':
        folder=Path(os.environ['SystemRoot'])/'System32/DriverStore/FileRepository'
        for file in folder.glob('nv*.inf_*/nv*.inf'):
            try:
                if file.stat().st_size>16000000:continue
                text=file.read_bytes().replace(b'\0',b'').decode('ascii','ignore').upper()
                for dev,sub in re.findall(r'VEN_10DE&DEV_([0-9A-F]{4})&SUBSYS_([0-9A-F]{8})',text):
                    data.setdefault(dev,set()).add(sub)
            except OSError:continue
    return data

def models_for(models):
    return sorted(set(models.values()),key=str.casefold)

def variants(models,name):
    return sorted(k for k,v in models.items() if v==name)

def nv_defaults():
    return dict(options=dict(nvenc=True,audio=True,keepalive=True,msi=True,disable_ansel=True),priority='Default')

def nv_validate(settings):
    opts=settings['options']
    if set(opts)!=set(nv_defaults()['options']) or not all(type(v) is bool for v in opts.values()):
        raise ValueError('NVCleanstall options')
    if opts['keepalive'] and not opts['audio']:raise ValueError('Keepalive requires HD audio')
    if settings['priority'] not in ('Default','Low','Normal','High'):raise ValueError('MSI priority')
    return dict(options=opts.copy(),priority=settings['priority'])

def validate(plan,models,keys):
    if not isinstance(plan,dict):raise ValueError('Profile format')
    nv_validate(plan.get('nvclean',nv_defaults()))
    if 'deployment' in plan:
        import mod_steps
        mod_steps.validate(plan['deployment'])
    if 'installer_settings' in plan:
        import settings_model;settings_model.validate(plan['installer_settings'])
    if plan.get('style','keep') not in ('keep','matrix','yumi') or type(plan.get('checks',[]))!=list or any(k not in ('display','pci') for k in plan.get('checks',[])):raise ValueError('Bootoption')
    parts=plan['gpu'].split(' | ')
    # Older drivers exported the long Max-Q marketing name for the same PCI ID.
    if (parts[:2]==['1E90','RTX 2080 with Max-Q Design'] and models.get('1E90')=='RTX 2080 Max-Q'):
        parts[1]=models['1E90']
    if parts[0]=='Unknown':
        if len(parts)!=2 or parts[1] not in ({' '.join(n.split()[:2]) for n in models.values()}|{'AMD Radeon','Intel Arc','Intel Graphics'}):raise ValueError('GPU family')
    elif ':' in parts[0]:
        from gpu_picker import vendor_family
        if len(parts) not in (2,3) or not vendor_family(parts[0],parts[1]) or vendor_family(parts[0],parts[1])!=parts[1]:raise ValueError('GPU manufacturers')
    elif len(parts) not in (2,3) or models.get(parts[0])!=parts[1]:raise ValueError('GPU-ID')
    if len(parts)==3 and not re.fullmatch('[0-9A-F]{8}',parts[2]):raise ValueError('Subsystem')
    from profiles import TARGETS
    if plan['boot'] not in TARGETS or plan['os'] not in ('W','L'):raise ValueError('OS')
    if plan['boot']!='YUMI' and (plan['boot']=='Windows')!=(plan['os']=='W'):raise ValueError('OS mismatch')
    if type(plan['seconds']) is not int or not 0<=plan['seconds']<=600:raise ValueError('Countdown')
    if any(type(plan.get(k,False)) is not bool for k in ('rescue','preview')):raise ValueError('Flags')
    import partitions;partitions.validate_option(plan.get('ntfs_partition'))
    if not isinstance(plan.get('iso',''),str):raise ValueError('ISO')
    if any(x['key'] not in keys or x.get('activated',False) for x in plan['projects']):raise ValueError('Unknown or active project')
    if type(plan.get('selection_complete',False)) is not bool or type(plan.get('disabled',[]))!=list or any(k not in keys for k in plan.get('disabled',[])):raise ValueError('Selection list')
    return parts

if __name__=='__main__':
    data=parse_ids(Path('Private/pci.ids').read_text(encoding='utf8',errors='replace'))
    Path('boards.json').write_text(json.dumps(data,sort_keys=True),encoding='utf8')
    for d in (data,board_ids()):print(len(d),sum(map(len,d.values())),len(d.get('28A0',[])),len(d.get('1E90',[])))
