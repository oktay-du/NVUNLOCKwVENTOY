"""Resolve public GitHub release files using app-owned platform rules."""
from concurrent.futures import ThreadPoolExecutor
import re
from catalog import api, select
from packages import RULES

PATTERNS={o+'/'+k:p for (k,o),(_,p) in RULES.items()}
PATTERNS.update({
 'W/curve':r'greencurve-[\w.-]+-windows-x64-setup\.exe',
 'L/curve':r'greencurve-[\w.-]+-linux-x64\.tar\.xz',
 'L/lact':r'io\.github\.ilya_zlobintsev\.LACT\.flatpak',
 'L/nvtop':r'nvtop-[\w.-]+-x86_64\.AppImage',
 'L/mango':r'MangoHud-[0-9][\w.-]+\.tar\.gz',
 'L/nvml':r'nvidia_gpu_exporter_[0-9.]+_linux_x86_64\.tar\.gz',
 'W/editor':r'nvbios-gui\.exe','L/editor':r'nvbios-[\d.]+-linux-x86_64',
 'L/cpux':r'CPU-X-[\w.-]+-x86_64\.AppImage','W/lhm':r'LibreHardwareMonitor\.zip',
 'L/btop':r'btop-x86_64-unknown-linux-musl\.tar\.gz',
 'L/dxvk':r'dxvk-[\d.]+\.tar\.gz','L/vkd3d':r'vkd3d-proton-[\d.]+\.tar\.zst',
 'L/amdgpu':r'amdgpu-top_[\d.]+-\d+_amd64\.deb','W/magpie':r'Magpie-v?[\d.]+-x64\.zip',
 'W/fancontrol':r'FanControl_\d+_net_4_8\.zip',
 'L/slimit':r'slimit-gui_[\d.]+-\d+_amd64\.deb','L/slimitd':r'slimit-daemon_[\d.]+-\d+_amd64\.deb',
 'W/uefitool':r'UEFITool_[\d.]+_win64\.zip','L/uefitool':r'UEFITool_[\d.]+_x64_linux\.zip'
})

def candidate(key,repo,rows,preview):
    versions=[]
    for row in rows or []:
        if not isinstance(row,dict):continue
        matches=[a for a in (row.get('assets') or []) if isinstance(a,dict) and isinstance(a.get('name'),str) and re.fullmatch(PATTERNS[key],a['name'],re.ASCII)]
        if matches:versions.append(dict(row,matches=matches))
    choice=select(versions,preview)[0]
    if not choice:raise ValueError(key+' · No suitable stable package')
    r=choice[2];tag=r.get('tag_name') or ''
    if not repo or not tag:raise ValueError(key+' · Repo/Day missing')
    if len(r['matches'])!=1 or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,94}',tag) or tag.endswith('.') or tag.split('.')[0].upper() in {'AUX','PRN','NUL','CON',*('COM'+str(i) for i in range(10)),*('LPT'+str(i) for i in range(10))}:
        raise ValueError(key+' · Ambiguous package or tag')
    a=r['matches'][0]
    if not re.fullmatch('sha256:[a-f0-9]{64}',a.get('digest') or '') or not isinstance(a.get('size'),int) or not 0<a['size']<=64000000:
        raise ValueError(key+' · SHA-256 missing or size limit')
    if a['browser_download_url']!=f"https://github.com/{repo}/releases/download/{tag}/{a['name']}":
        raise ValueError(key+' · Unexpected source')
    return dict(repo=repo,tag=tag,name=a['name'],size=a['size'],digest=a['digest'])

def resolvable(keys,oscode):
    """Return entries with a release pattern and an upstream repository. Display labels are not identifiers."""
    from payloads import INDEX,LOCKED
    return {k for k in keys if oscode+'/'+k in PATTERNS and k not in LOCKED and INDEX.get(k,{}).get('repo')}

def latest(keys,oscode,preview):
    from payloads import INDEX
    groups={}
    for k in sorted(resolvable(keys,oscode)):
        groups.setdefault(INDEX[k]['repo'],[]).append(k)
    def lookup(repo):
        rows=api('repos/'+repo+'/releases?per_page=100')
        return {k:candidate(oscode+'/'+k,repo,rows,preview) for k in groups[repo]}
    result={}
    with ThreadPoolExecutor(4) as pool:
        for values in pool.map(lookup,groups):result.update(values)
    return result
