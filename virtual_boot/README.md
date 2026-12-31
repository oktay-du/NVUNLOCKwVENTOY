# Option 6 · Local UEFI laboratory

The app exports a boot package to a local directory. Its VM action uses a private copy of a disk fixture and OVMF variables. There is no host firmware installer for this option. Do not substitute host disks for the test files.

## Rebuilding the local fixture

The tested environment used Ubuntu 24.04 x86_64 under WSL and Windows QEMU x86_64. From the repository root run the following in Ubuntu with GCC, binutils, curl, xz-utils, dpkg and apt available. Use a private work directory on a Linux filesystem. Set NV_LAB_NTFS in the Python environment to the extracted pkg directory when using a different location.

~~~bash
set -eu
work=/tmp/nv785
mkdir -p "$work/debs" build/usr/share/OVMF build/virtual785
(
    cd "$work/debs"
    apt-get download ovmf ntfs-3g libntfs-3g89t64
    for f in *.deb; do dpkg-deb -x "$f" ../pkg; done
)
cp "$work"/pkg/usr/share/OVMF/OVMF_{CODE,VARS}_4M.fd build/usr/share/OVMF/
cp "$work/pkg/usr/share/doc/ovmf/copyright" build/virtual785/ovmf.txt
curl -fsSL https://github.com/pbatard/EfiFs/releases/download/v1.13/ntfs_x64.efi -o build/virtual785/ntfs_x64.efi
echo '202aeb2cc078693e9c03f3c0a64e8c6c44f2c75eded8a32ada5e1589753b3317  build/virtual785/ntfs_x64.efi' | sha256sum -c -
{ echo 'EfiFs 1.13 · GPL-3.0-or-later · https://github.com/pbatard/EfiFs/tree/v1.13'; cat /usr/share/common-licenses/GPL-3; } >build/virtual785/EfiFs.txt
bash virtual_boot/build.sh "$work"
~~~

The build uses GNU-EFI and the SHA-256 implementation from libmd 1.1.0. The EFI bridge reads a fixed NTFS path, verifies the file in RAM against IMAGE.DAT and uses the [standard RAM disk interface](https://github.com/tianocore/edk2/blob/master/MdePkg/Include/Protocol/RamDisk.h). The only NTFS driver loaded by the bridge itself is the pinned [EfiFs](https://github.com/pbatard/EfiFs/releases/tag/v1.13) binary. No boot variable is written by the application.

For the test, set NV_LAB_WSL to the selected WSL distribution when Python runs on Windows. Set NV_LAB_RC7 to the verified upstream rc7 release ZIP and put its matching license in build/virtual785/rc7-license.txt. Use Python 3.11+ with assertions enabled. QEMU must be on PATH. Allow at least 1.6 GiB free space.

~~~text
python virtual_boot/lab.py
python virtual_boot/lab.py --rc7
python virtual_boot/lab.py --rc7 --bundle
~~~

The first run checks configuration and asset reads followed by a test handoff twice. It also checks independent firmware fallback for damaged and missing image files. The second run tests the original rc7 executable with a synthetic Windows endpoint. That VM has no NVIDIA device and no separate Windows fallback in BootOrder. The third run also regenerates build/VirtualBoot.zip with two independent fixtures. The direct.raw and direct.fd pair boots rc7 on its own FAT32 volume without NTFS or an image bridge. The system.raw and vars.fd pair exercises the NTFS image route. Verify both pairs using Studio's VM test after updating the package digest. Use only a reviewed local package. A new build has different GPT UUIDs and ZIP timestamps. After verifying the results, update the matching package digest in virtual_start.py before packaging Studio. OVMF variable templates must have the verified empty variable store layout. The lab uses the Ubuntu 2024.02 4M template.

All disk writes in the fixture builder address newly created files under build. Neither probe.efi nor win_marker.efi is a user boot target. Local third-party artifacts are excluded from git. Confirm licensing and corresponding source obligations before distribution.
