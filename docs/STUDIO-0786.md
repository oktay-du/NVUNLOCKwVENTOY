# Studio 0.78.6 · Persistent boot before Windows

Open **Choose installation → 6 Persistent boot**. The default is **Direct from FAT32**. Option 5 remains reserved for a one-time start.

| | Direct from FAT32 | Virtual drive on C |
| --- | --- | --- |
| Own FAT32 partition | rc7 under EFI/NVUNLOCK/BOOTX64.EFI, tx.ini and GPU files in the root directory | Small starter, NTFS read driver and IMAGE.DAT under EFI/NVSTUDIO |
| File on C | None required | C:\NVUNLOCK.IMG contains the profile with rc7, tx.ini and GPU files |
| Workflow | UEFI → rc7 → Windows Start Path | UEFI → Starter → Tested image in RAM → rc7 → Windows Start Path |
| Benefits | Fewer dependencies, no image in RAM | The profile is bundled on C and requires little space on the starting partition |
| Boundaries | All profile files must fit on FAT32 | NTFS must be readable before Windows. A new image requires the associated IMAGE.DAT. Changes in RAM are lost when switched off. |

Both variants use their own entry in the permanent UEFI start order in the VM. rc7 reads tx.ini and in the same boot process starts the loader on the Windows EFI specified therein. The Windows EFI remains separate. The IMG file alone does not provide a UEFI launch entry.

## Run VM test

The public release excludes VirtualBoot.zip. Developers can build the test fixtures using the [UEFI lab guide](../virtual_boot/README.md). The archive digest must match the Studio build. The direct FAT32 export works separately and requires the verified upstream loader and an exact GPU profile.

The VM runs twice using the same private firmware variable store. The test verifies that rc7 reads tx.ini and hands control to an EFI marker at the selected Windows loader path. It checks the virtual partition table and the SHA-256 digest of the Windows test partition after each run. It does not boot a full Windows installation or validate GPU behavior.

Export creates files in a new directory. It does not install a persistent boot entry, repartition the host, modify Windows Boot Manager or change the host boot order. The image route needs preboot access to the NTFS file, a separate FAT32 starter and a compatible UEFI RAM disk service.
