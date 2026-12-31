"""Packages are data. Only the local application defines session actions."""
import hashlib, re
import perf
from pathlib import Path
from catalog import ROOT, DATA, family
from packages import verify

PIN=perf.read_json_cached(ROOT/'bundles.json')
LOGIN={'W':{'smi','ff','inspector','curve'},'L':{'smi','nvitop','clinfo','btop','cpux','amdgpu','lact','curve','nvtop','ff','vk','ns'}}
LOCKED={'usb','tray','zag','ada','mix','tur','universal','ginza','zihao','aar','koh','ad103','vixwin','vixlinux','enc','rebar','vgpu','cmp','cmp170'}
INDEX={x['key']:x for x in perf.read_json_cached(ROOT/'catalog.json')}
COMMON=set('uefitool fancontrol renderdoc reshade ddu ff nvtop vk clinfo btop cpux memtest present mango lhm caps dxvk vkd3d basalt gamescope magpie'.split())

def matches(k,oscode,gpu):
    if k not in INDEX or oscode not in INDEX[k]['os'] or k in LOCKED:return False
    if k in COMMON:return True
    if k in {'rebaruefi','appleefi'}:return False
    amd=set('ags rga rgp rmv rgd amdprofile fsr amdgpu radeontop'.split())
    intel=set('intelgpu intelcompute igcl xpu xess'.split())
    if 'AMD Radeon' in gpu:return k in amd|{'lact','slimit','slimitd'}
    if k in amd:return False
    if 'Intel Arc' in gpu or 'Intel Graphics' in gpu:return k in intel|{'lact'}
    if k in intel:return False
    gen=family(gpu)
    if k=='editor':return gen in {'16','20','30','40','50'}
    return gen!='?' and (not INDEX[k]['families'] or gen in INDEX[k]['families'])

def eligible(keys,oscode,gpu):
    return {k for k in keys if matches(k,oscode,gpu)}

def placeholders():
    return [dict(key=k,state='inactive',name='Here comes nv-uefi-unlocker' if k=='usb' else INDEX[k]['name'])
            for k in sorted(LOCKED)]

def _valid_pin(p):
    """Only full pins; Missing fields (None) never to pass."""
    if not isinstance(p,dict):return None
    if not all(isinstance(p.get(f),str) and p[f] for f in ('repo','tag','name','digest')):return None
    if not isinstance(p.get('size'),int) or p['size']<=0:return None
    return p
def pin(k,oscode,preview):
    if k in LOCKED or k not in INDEX:return None
    base=f'{oscode}/{k}/'
    return _valid_pin(PIN.get(base+'preview') if preview else None) or _valid_pin(PIN.get(base+'stable'))
BOOT_OS={'usb':'UEFI · Windows handoff','tray':'Windows · Tray at sign-in','zag':'Linux · Kernel module','vixwin':'Windows-Mod · Vix Loader Tab 4','vixlinux':'Linux-Mod · Vix Loader','enc':'OS-Mod · NVENC-Patch Tab 4','universal':'Boot-Mod · A/B-Test Tab 4','ada':'Linux-Mod · Desktop Ada','mix':'Linux-Mod · Ampere/Ada','tur':'Linux-Mod · Turing','koh':'Linux-Mod · Turing','ginza':'Windows-Mod · only 3090 FE','zihao':'Windows-Mod · Desktop Ada','aar':'Windows-Mod · Filter drivers','ad103':'ROM profile · BIOS Mod'}
def status(k,oscode,preview,gpu=None):
    if k in {'rebar','rebaruefi','appleefi'}:return 'Firmware · BIOS Mod separately'
    if k in BOOT_OS:return BOOT_OS[k]
    if k in LOCKED:return 'Research · No package'
    if gpu is not None and not matches(k,oscode,gpu):return 'Other OS / GPU'
    if k=='basalt':return 'USB profile · manual'
    package=pin(k,oscode,preview)
    if k in LOGIN[oscode]:return 'USB + Sign-in' if package else 'Local · Sign-in'
    if package:return 'Installable · USB + This PC'
    if INDEX[k].get('releases'):return 'Check GitHub release'
    return 'Research/Issue · No package'
def dest(k,oscode,p):
    return f"GPU-Tools/{oscode}/{k}/{p['tag']}/{p['name']}"
def checked(src,p,paths_only=False):
    if src.stat().st_size!=p['size']:raise ValueError(f"File size: {p['name']}")
    if 'sha256:'+perf.sha256_file(src)!=str(p.get('digest') or ''):raise ValueError(f"SHA-256: {p.get('name')}")
    return src if paths_only else src.read_bytes()
def obtain(k,oscode,p,paths_only=False):
    path=DATA/'Downloads'/k/p['tag']/p['name']
    if path.is_file():
        try:return checked(path,p,paths_only)
        except ValueError:
            path=path.parent/p['digest'][7:]/p['name']
    if not path.is_file():
        url=f"https://github.com/{p['repo']}/releases/download/{p['tag']}/{p['name']}"
        path.parent.mkdir(parents=True,exist_ok=True)
        with perf.http_open(url,timeout=35) as response:
            if not response.url.startswith('https://'):raise ValueError('HTTPS required')
            verify(path,p['digest'],p['size'],response)
    return checked(path,p,paths_only)
def assemble(keys,oscode,preview,root=None,versions=None,paths_only=False):
    from profiles import safe
    files={}
    for k in sorted(keys):
        p=_valid_pin((versions or {}).get(k)) or pin(k,oscode,preview)
        if not p:continue
        rel=dest(k,oscode,p)
        if root and safe(root,rel).exists():
            checked(safe(root,rel),p,True)
            continue
        files[rel]=obtain(k,oscode,p,paths_only)
    return files
def manifest(keys,oscode,preview,versions=None):
    packages={}
    for k in sorted(keys):
        p=_valid_pin((versions or {}).get(k)) or pin(k,oscode,preview)
        if p:packages[k]={'file':dest(k,oscode,p),'sha256':p['digest'][7:],'version':str(p['tag'])}
    return dict(packages=packages,session=sorted(set(keys)&LOGIN[oscode]),os=oscode,preview=preview,
                # No executable path, command or boot hook can be supplied by removable media.
                reserved=placeholders())


def vulkan_profile(keys,oscode):
    """Generate a per-application preset. No system or shell startup modifications."""
    if oscode!='L' or not keys & {'mango','basalt'}:return {}
    files={}
    script=['#!/bin/sh','set -eu','cd_root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)',
            '[ "$#" -gt 0 ] || { echo "Usage: sh run-vulkan.sh /absolute/path/to/app [args]" >&2; exit 2; }',
            'case "$1" in /*) ;; *) exit 2 ;; esac']
    if 'basalt' in keys:
        files['vkBasalt.conf']=b'effects = cas\ncasSharpness = 0.35\n'
        script+=['export ENABLE_VKBASALT=1','export VKBASALT_CONFIG_FILE="$cd_root/vkBasalt.conf"']
    if 'mango' in keys:
        files['MangoHud.conf']=b'fps\nframetime\ngpu_stats\ngpu_temp\nvram\n'
        script+=['export MANGOHUD=1','export MANGOHUD_CONFIGFILE="$cd_root/MangoHud.conf"']
    files['run-vulkan.sh']=('\n'.join(script+['exec "$@"',''])).encode()
    return {'GPU-Tools/L/Vulkan/'+k:v for k,v in files.items()}
