#!/bin/bash
# Ubuntu 24.04 x86_64. Unprivileged extraction, no devices or mounts.
set -euo pipefail
cd "$(dirname "$0")/.."
repo=$PWD
work=$1
version=$2
mkdir -p "$work/debs" "$work/pkg" build
cd "$work"
if [ ! -e pkg/boot/vmlinuz-"$version" ];then
 (cd debs && apt-get download "linux-image-$version" "linux-modules-$version" busybox-static ntfs-3g libntfs-3g89t64 dosfstools systemd-boot-efi cpio zstd)
 for f in debs/*.deb;do dpkg-deb -x "$f" pkg;done
fi
p=$PWD/pkg
r=$(mktemp -d "$PWD/init.XXXXXX")
export LD_LIBRARY_PATH="$p/lib/x86_64-linux-gnu"
mkdir -p "$r"/{bin,sbin,dev,sys,proc,run,tmp,modules,etc,work,save,media,usr/lib/python3.12/lib-dynload,usr/bin}
cp "$p"/usr/bin/busybox "$r"/bin/
ln -s busybox "$r/bin/sh"
cp "$p"/sbin/{ntfsresize,mkntfs} "$p"/bin/{ntfs-3g,ntfscat} "$p"/usr/sbin/{mkfs.fat,fsck.fat} /usr/sbin/blkid "$r/bin"
cp /usr/bin/python3.12 "$r/usr/bin/"
lib=/usr/lib/python3.12
cp "$lib"/*.py "$r$lib/"
cp -r "$lib"/{collections,encodings,importlib,json,re,urllib,zipfile,email} "$r$lib/"
cp "$lib"/lib-dynload/{_hashlib,_lzma,_bz2,_json,_decimal}.*.so "$r$lib/lib-dynload/"
for binary in "$r"/bin/{ntfsresize,mkntfs,ntfs-3g,ntfscat,mkfs.fat,fsck.fat,blkid} "$r/usr/bin/python3.12" "$r"$lib/lib-dynload/*;do
 while read -r f;do
   dest="$r${f#"$p"}"
   mkdir -p "$(dirname "$dest")"
   cp -L "$f" "$dest"
 done < <(ldd "$binary"|awk '/=> \// {print $3} /^[[:space:]]*\// {print $1}')
done
depmod -b "$p" "$version"
for mod in ahci nvme xhci-pci usb-storage uas usbhid hid_generic nls_iso8859-1 nls_cp850 crc32c_intel sha256_ssse3;do
 modprobe -d "$p" -S "$version" --show-depends "$mod" 2>/dev/null || true
done |awk '$1=="insmod" && !seen[$2]++{print $2}'|while read -r f;do
 name=$(basename "$f" .zst)
 "$p/usr/bin/zstd" -dc "$f" >"$r/modules/$name"
 echo "$name" >>"$r/modules/list"
done
cp "$repo"/maintenance/init "$r"/init
chmod 755 "$r/init"
printf 'root:x:0:0:root:/:/bin/sh\n' >"$r/etc/passwd"
printf 'root:x:0:\n' >"$r/etc/group"
ln -s /proc/mounts "$r/etc/mtab"
(cd "$r" && find . ! -path '*__pycache__*' -print0|LC_ALL=C sort -z| "$p/usr/bin/cpio" --null -o -H newc --owner=0:0 --quiet |gzip -2n > "$work/base.gz")
cp "$p/boot/vmlinuz-$version" kernel
cp "$p/usr/lib/systemd/boot/efi/linuxx64.efi.stub" stub
python3 - "$repo" <<'PY'
from pathlib import Path
from zipfile import ZipFile
import sys,hashlib,subprocess
out=Path(sys.argv[1])/'build'/'Maintenance.zip'
with ZipFile(out,'w') as z:
    for f in ['kernel','stub','base.gz']:z.write(f)
    for f in sorted(Path('pkg/usr/share/doc').glob('*/copyright')):
        if f.is_file():z.write(f,'licenses/'+f.parent.name+'.txt')
    for pkg in ['python3.12-minimal','libpython3.12-stdlib','libc6','libssl3t64','liblzma5','libbz2-1.0','libblkid1','libexpat1','zlib1g']:
        f=Path('/usr/share/doc')/pkg/'copyright'
        if f.is_file():z.write(f,'licenses/'+pkg+'.txt')
    z.writestr('licenses/packages.txt',subprocess.check_output(['dpkg-query','-W','python3.12-minimal','libc6','libssl3t64','libblkid1','liblzma5','libbz2-1.0','libexpat1','zlib1g'])+b'\n'.join(str(f.name).encode() for f in Path('debs').glob('*.deb')))
print(out,out.stat().st_size,hashlib.sha256(out.read_bytes()).hexdigest())
PY
