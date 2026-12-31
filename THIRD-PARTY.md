# NVUNLOCKwVENTOY · Third-party notices

The project's original code is under [PolyForm Noncommercial 1.0.0](LICENSE). Each third-party component retains its own copyright and license. The Windows release includes THIRD-PARTY-NOTICES.txt with license texts. Keep these notices with copies.

## Windows x64 executables

- The GUI and CLI include unmodified components of [CPython 3.14.11](https://docs.python.org/3.14/license.html) and a subset of its standard library. The full Windows Python license includes the PSF terms, historical notices, additional Microsoft Distributable Code conditions and other component licenses. The bundled Microsoft runtime files are for Windows only. Users and redistributors must comply with the Microsoft conditions reproduced in the Windows license.
- Runtime and extension dependencies include Tcl/Tk 9.0.5, LibTomMath, zlib, zlib-ng, bzip2, liblzma, Zstandard, Expat, mpdecimal, libffi, OpenSSL 3.5.10 (Apache 2.0) and [SQLite 3.50.4](https://sqlite.org/copyright.html) (public domain). The Windows release notice contains the applicable texts and upstream references. See [CPython's Windows build inputs](https://github.com/python/cpython/blob/v3.14.11/PCbuild/get_externals.bat).
- [PyInstaller 6.22.3](https://pyinstaller.org/en/stable/license.html) supplies its unmodified loader and runtime hooks under the terms in COPYING.txt, including the bootloader exception. The build tool itself is not installed.
- The Linux and PowerShell source packages require a separate Python installation. The Windows PowerShell wrapper can instead use the adjacent Windows CLI. No Python interpreter is shipped inside the DEB or the source packages.

## Optional downloads and local files

Downloading from GitHub through Studio grants no additional license. Check each provider's terms for use, modification and redistribution before downloading, running or sharing its files. A catalog entry or download link is not permission to redistribute. A download that you copy to USB may itself be subject to redistribution conditions.

The public packages exclude [Ventoy](https://github.com/ventoy/Ventoy), [nv-uefi-unlocker](https://github.com/physicsdolphin/nv-uefi-unlocker), SSDiag, GPU firmware, flash utilities, Windows PE, ISOs, drivers, QEMU and the optional Maintenance.zip and VirtualBoot.zip binary bundles. The latter contain components such as Linux, BusyBox, NTFS tools, OVMF and EfiFs in local builds. See the [maintenance notes](docs/STUDIO-0784.md) and [UEFI lab instructions](virtual_boot/README.md) before building locally. Rebuilding requires verifying the resulting artifacts and updating the pinned digests before rebuilding Studio.

## Deutsch

PolyForm Noncommercial 1.0.0 gilt für den eigenen Projektcode. Für mitgelieferte Laufzeitdateien gelten die jeweiligen Lizenztexte in THIRD-PARTY-NOTICES.txt. Ein GitHub-Download über Studio gewährt keine zusätzlichen Nutzungsrechte. Prüfe die Lizenz des jeweiligen Anbieters vor Nutzung, Änderung und Weitergabe, auch beim Kopieren auf einen USB-Stick.
