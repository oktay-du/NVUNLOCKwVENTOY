"""Download selected diagnostic packages only. Never extract or run them."""
import hashlib, tempfile, os, urllib.request, re
from catalog import DATA as ROOT, read, api, select, timestamp, pwsh_exe
RULES={
 ('ff','W'):('fastfetch-cli/fastfetch',r'fastfetch-windows-amd64\.zip'),
 ('ff','L'):('fastfetch-cli/fastfetch',r'fastfetch-linux-amd64\.tar\.gz'),
 ('inspector','W'):('Orbmu2k/nvidiaProfileInspector',r'nvidiaProfileInspector\.zip'),
 ('present','W'):('GameTechDev/PresentMon',r'PresentMon-[0-9.]+-x64\.exe'),
 ('memtest','W'):('GpuZelenograd/memtest_vulkan',r'memtest_vulkan-[\w.-]+\.exe'),
 ('memtest','L'):('GpuZelenograd/memtest_vulkan',r'memtest_vulkan-[\w.-]+_DesktopLinux_X86_64\.tar\.xz')}
def verify(dest,wanted,size,stream,*,limit=64000000):
    if (wanted and not re.fullmatch(r'sha256:[a-f0-9]{64}',wanted)) or not 0<size<=limit:raise ValueError('Invalid digest or size')
    h=hashlib.sha256()
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as out:
        try:
            while chunk:=stream.read(65536):
                h.update(chunk);out.write(chunk)
                if out.tell()>size:raise ValueError('Size exceeded')
            if out.tell()!=size or (wanted and 'sha256:'+h.hexdigest()!=wanted):raise ValueError('Integrity error')
        except Exception:
            out.close()
            os.unlink(out.name)
            raise
    os.replace(out.name,dest)
def download(keys,oscode,preview):
    results=[]
    for x in read('catalog.json'):
        k=x['key']
        if k not in keys or (k,oscode) not in RULES:continue
        repo,pattern=RULES[k,oscode]
        try:
            releases=api('repos/'+repo+'/releases?per_page=100')
            picked=select(releases,preview)[0]
            if not picked:raise ValueError('No dated stable release')
            r=picked[2]
            tag=r['tag_name']
            if not re.fullmatch(r'[a-zA-Z0-9][\w.-]*',tag):raise ValueError('Unsupported tag')
            assets=[a for a in r['assets'] if re.fullmatch(pattern,a['name'])]
            if len(assets)!=1:raise ValueError('No unique matching x64 asset')
            a=assets[0]
            url=f"https://github.com/{repo}/releases/download/{tag}/{a['name']}"
            if url!=a['browser_download_url']:raise ValueError('Unexpected source')
            path=ROOT/'Downloads'/k/tag/a['name']
            path.parent.mkdir(parents=True,exist_ok=True)
            with urllib.request.urlopen(url,timeout=30) as f:
                if not f.url.startswith('https://'):raise ValueError('Redirect')
                verify(path,a.get('digest'),a['size'],f)
            results.append(f"{k} {tag} "+("SHA-256 OK" if a.get("digest") else "without reference hash"))
        except Exception as e:results.append(f"{k}: {e}")
    return results

def get_ddu():
    # Microsoft winget-pkgs manifests/w/Wagnardsoft/DisplayDriverUninstaller/18.1.5.3
    url='https://www.wagnardsoft.com/DDU/download/DDU%20v18.1.5.3_setup.exe'
    wanted='sha256:1e854c00aa7086a85559551abbfb8f0f3ebbb88a1c6126c6e7a1d0a61f25c0a1'
    path=ROOT/'Downloads'/'DDU'/'DDU-18.1.5.3_setup.exe'
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if 'sha256:'+hashlib.sha256(path.read_bytes()).hexdigest()!=wanted:
            raise ValueError('Existing DDU differs')
    else:
        import subprocess,io
        script="""$ErrorActionPreference='Stop'
$r=Invoke-WebRequest -Uri $env:STUDIO_DDU -MaximumRedirection 0 -TimeoutSec 30
if ($r.RawContentLength -ne 1747240) {throw 'Unexpected size'}
[Console]::OpenStandardOutput().Write([byte[]]$r.Content,0,1747240)"""
        data=subprocess.check_output([pwsh_exe(),'-NoProfile','-NonInteractive','-Command',script],
            env={**os.environ,'STUDIO_DDU':url},timeout=40)
        verify(path,wanted,1747240,io.BytesIO(data))
    return path,wanted[7:]
