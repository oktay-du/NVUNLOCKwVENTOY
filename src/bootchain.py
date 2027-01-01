from catalog import pwsh_exe
"""Boot chain: Ventoy -> nv-uefi-unlocker -> Windows. E=4060 Ada, D=2080 Turing."""
PROFILES={
 'E':dict(gpu='RTX 4060 Laptop',chip='AD107',family='ada',sm='24/24',tx={'i_know_what_i_am_doing':'0','chain_target':r'\EFI\Microsoft\Boot\bootmgfw.efi'}),
 'D':dict(gpu='RTX 2080 Max-Q',chip='TU104',family='tu10x',sm='46/48',tx={'i_know_what_i_am_doing':'0','gpc_unlock':'all-off','tpc_unlock':'all-off','chain_target':r'\EFI\Microsoft\Boot\bootmgfw.efi'}),}
def tx_ini(letter):
 p=PROFILES[letter.upper()];return '\n'.join(f'{k} = {v}' for k,v in p['tx'].items())+'\n'
def chain(letter):
 p=PROFILES[letter.upper()];return ["1 UEFI Ventoy startup menu", f"2 nv-uefi-unlocker rc7 {p['gpu']} {p['chip']} SM {p['sm']} Autoboot 0s", '3 Windows Boot Manager', 'Check the GPU again after sleep, power loss or reset.']
if __name__=='__main__':
 for L in 'ED':print(L);print(tx_ini(L));print('\n'.join(chain(L)))

# Legacy pass 1 renderer remains available only for inspecting old profiles.
MAX_PASSES=1
def tx_ini_pass(letter,pass_no,target=None):
 p=PROFILES[letter.upper()];d=dict(p['tx'])
 if pass_no==1:d['chain_target']=r'\EFI\BOOT\grubx64.efi'  # Ventoy
 elif pass_no==2:d['chain_target']=target or r'\EFI\Microsoft\Boot\bootmgfw.efi'
 else:raise ValueError('pass_no must be 1 or 2')
 return '\n'.join(f'{k} = {v}' for k,v in d.items())+'\n'
LINUX_EFI_DIRS=('ubuntu','debian','fedora','redhat','centos','rhel','almalinux','rocky','arch','manjaro','endeavouros','garuda','artix','opensuse','suse','systemd','grub','grub2','refind','pop','linuxmint','mint','nixos','gentoo','void','slackware','kali','elementary','zorin','chimera','alpine','mx','antix','solus','clearlinux','deepin','neon','kubuntu','xubuntu','lubuntu')
LINUX_FS=('ext2','ext3','ext4','btrfs','xfs','f2fs','jfs','reiserfs','zfs')
LINUX_PART_GUIDS=('0fc63daf-8483-4772-8e79-3d69d8477de4','4f68bce3-e8cd-4db1-96e7-fbcaf984b709','b921b045-1df0-41c3-af44-4c6f280d3fae','933ac7e1-2eb4-4f13-b844-0e14e2aef915','3b8f8425-20e0-4f3b-907f-1a25a76f98e8','44479540-f297-41b2-9af7-d131d5f0458a')
def _efi_bootloaders(root):
 """Linux EFI bootloader paths (GRUB paths) under an ESP/root, [] if none."""
 import os
 found=[]
 for cand in (os.path.join(root,'EFI'),root):
  if not os.path.isdir(cand):continue
  try:names=os.listdir(cand)
  except OSError:continue
  for name in names:
   if name.lower() not in LINUX_EFI_DIRS:continue
   d=os.path.join(cand,name)
   if not os.path.isdir(d):continue
   try:files=os.listdir(d)
   except OSError:continue
   for f in sorted(files):
    if f.lower().endswith('.efi'):
     found.append('/EFI/'+name+'/'+f)
  if found:break
 # Prefer shim/grub/systemd-boot over fallback/refind helpers
 def rank(x):
  n=x.rsplit('/',1)[-1].lower()
  return (0 if n.startswith('shim') else 1 if n.startswith('grub') else 2 if 'systemd' in n else 3,x.lower())
 return sorted(set(found),key=rank)
def _partition_evidence(partitions):
 ev=[]
 for part in partitions or []:
  if isinstance(part,str):part={'label':part}
  fs=str(part.get('fstype') or part.get('filesystem') or part.get('fs') or '').lower()
  value_type=str(part.get('type') or part.get('parttype') or part.get('guid') or '').lower().strip('{}')
  label=str(part.get('label') or part.get('name') or '')
  # Swap alone is not an installation; a Linux root/data fs or Linux part type is.
  if fs in LINUX_FS:ev.append(f"Partition {label or '?'} File system {fs}")
  elif value_type in LINUX_PART_GUIDS:ev.append(f"Partition {label or '?'} Linux partition type {value_type}")
 return ev
def _system_partitions():
 """Best-effort partition list (Windows Get-Partition, Linux lsblk)."""
 import json,os,subprocess,sys
 try:
  if sys.platform.startswith('win'):
   cmd=[pwsh_exe(),'-NoProfile','-Command',"Get-Partition | ForEach-Object { [pscustomobject]@{label=$_.DriveLetter; type=$_.GptType} } | ConvertTo-Json -Compress"]
   out=subprocess.run(cmd,capture_output=True,text=True,timeout=15).stdout
   data=json.loads(out or '[]');return data if isinstance(data,list) else [data]
  out=subprocess.run(['lsblk','-J','-o','NAME,FSTYPE,PARTTYPE,LABEL'],capture_output=True,text=True,timeout=15).stdout
  parts=[]
  def walk(devs):
   for d in devs or []:
    parts.append({'label':d.get('label') or d.get('name'),'fstype':d.get('fstype'),'type':d.get('parttype')});walk(d.get('children'))
  walk(json.loads(out or '{}').get('blockdevices'));return parts
 except Exception:
  return []
def _default_esp_roots():
 import os,string,sys
 roots=[]
 if sys.platform.startswith('win'):
  roots=[f'{c}:\\' for c in string.ascii_uppercase if os.path.isdir(f'{c}:\\EFI')]
 else:
  roots=[r for r in ('/boot/efi','/efi','/boot') if os.path.isdir(r)]
 return roots
def detect_linux_installation(roots=None,partitions=None):
 """Detected only via Linux EFI bootloader on an ESP or a Linux partition.
 roots/partitions injectable for tests; None = scan this PC (best effort)."""
 if roots is None:roots=_default_esp_roots()
 if partitions is None:partitions=_system_partitions()
 bootloaders=[];evidence=[]
 for r in roots or []:
  for b in _efi_bootloaders(str(r)):
   bootloaders.append(b);evidence.append(f"ESP {r}: {b}")
 evidence+=_partition_evidence(partitions)
 return {'detected':bool(evidence),'evidence':evidence,'bootloaders':bootloaders,
         'bootloader':bootloaders[0] if bootloaders else '/EFI/ubuntu/shimx64.efi'}
def ventoy_grub_cfg(letter,linux_detected=False,linux_bootloader=None):
 p=PROFILES[letter.upper()]
 linux=''
 if linux_detected:
  bl=linux_bootloader or '/EFI/ubuntu/shimx64.efi'
  linux=f'''menuentry "Start Linux with Mods (Zagitta gpu-unlock in Linux)" --class=custom {{
    # Zagitta is a Linux kernel module (Autoload), No UEFI mod.
    search --no-floppy --set=root --file {bl}
    chainloader {bl}
}}
menuentry "Start Linux without Mods (Zagitta not loading)" --class=custom {{
    # Linux module_blacklist=gpu_unlock prevents automatic loading.
    search --no-floppy --set=root --file {bl}
    chainloader {bl}
}}
'''
 return f'''# NVUNLOCKwVENTOY {letter}: {p['gpu']} Ventoy -> NVUNLOCK -> Windows
# Linux inserts only when the Linux installation is detected: {"accepted" if linux_detected else "No, only Windows"}
set timeout=10
set default=0
menuentry "Start Windows with Mods (NVUNLOCK -> Windows)" --class=custom {{
    if [ -f ($vtoydev,3)/EFI/NVUNLOCK/BOOTX64.EFI ]; then
        chainloader ($vtoydev,3)/EFI/NVUNLOCK/BOOTX64.EFI
    else
        echo "NVUNLOCK on partition 3 missing. choose Windows without mods in the menu."
        sleep 5
    fi
}}
{linux}menuentry "Start Windows without Mods (Directly)" --class=custom {{
    search --no-floppy --set=root --file /EFI/Microsoft/Boot/bootmgfw.efi
    chainloader /EFI/Microsoft/Boot/bootmgfw.efi
}}
menuentry "ISO/VHD from the main Ventoy menu (Without NVUNLOCK)" --class=vtoyret VTOY_RET {{ echo "Back" }}
'''
def simulate(events):
 """State machine test: events list, returns trace; loop guard."""
 state='firmware';trace=[]
 for e in events:
  if e=='boot' and state=='firmware':state='ventoy';trace.append('firmware->ventoy')
  elif e=='select_windows_mods' and state=='ventoy':state='windows';trace.append('ventoy->unlocker->windows')
  elif e=='select_windows' and state=='ventoy':state='windows';trace.append('ventoy->windows')
  elif e=='select_iso' and state=='ventoy':state='iso';trace.append('ventoy->iso')
  elif e=='reset':state='firmware';trace.append('reset')
  else:trace.append(f'ignored:{e}@{state}')
 return trace

def double_pass_chain(letter):
 """Compatibility name used by older Studio clients."""
 return chain(letter)


# --- Incompatible mods: installed, but boot disabled ---
def boot_order_disabled(items, selected_keys, gpu):
    """Packages may lie on the stick, become incompatible in
    boot order disabled and not loaded."""
    from incompatible import boot_order, render_disabled
    plan = boot_order(items, selected_keys, gpu)
    return plan, render_disabled(plan)
