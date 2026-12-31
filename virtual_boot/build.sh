#!/bin/bash
# Build in an unprivileged Linux workspace. No mounting, firmware or disk access.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
out="$repo/build/virtual785"
mkdir -p "$out" "$1"
cd "$1"
if [ ! -e pkg/usr/lib/libgnuefi.a ];then
  apt-get download gnu-efi
  for f in gnu-efi*.deb;do dpkg-deb -x "$f" pkg;done
fi
if [ ! -e md.tar.xz ];then
  curl -fsSL 'https://deb.debian.org/debian/pool/main/libm/libmd/libmd_1.1.0.orig.tar.xz' -o md.tar.xz
fi
echo "1bd6aa42275313af3141c7cf2e5b964e8b1fd488025caf2f971f43b00776b332  md.tar.xz"|sha256sum -c -
tar xf md.tar.xz
: >config.h
inc=pkg/usr/include/efi
lib=pkg/usr/lib
flags="-Os -fpic -ffreestanding -fno-stack-protector -fshort-wchar -mno-red-zone -mgeneral-regs-only -fno-strict-aliasing -I. -Ilibmd-1.1.0/include -I$inc -I$inc/x86_64 -DGNU_EFI_USE_MS_ABI"
gcc $flags -DSHA2_SMALL -c libmd-1.1.0/src/sha2.c -o sha2.o
for app in bridge probe win_marker;do
  gcc $flags -Wall -Werror -c "$repo/virtual_boot/$app.c" -o "$app.o"
  ld -nostdlib -znocombreloc -T "$lib/elf_x86_64_efi.lds" -shared -Bsymbolic -z noexecstack "$lib/crt0-efi-x86_64.o" "$app.o" sha2.o -L"$lib" -lefi -lgnuefi -o "$app.so"
  if nm -u "$app.so"|grep ' U ';then exit 1;fi
  objcopy -j .text -j .data -j .sdata -j .dynamic -j .dynsym -j .rel -j .rela -j .reloc --target=efi-app-x86_64 "$app.so" "$out/$app.efi"
done
cp pkg/usr/share/doc/gnu-efi/copyright "$out/GNU-EFI.txt"
cp libmd-1.1.0/COPYING "$out/libmd.txt"
sha256sum "$out/"*.efi
