# Installation methods

Open **Device & USB → Choose installation**. Keys 1–6 select a method. Escape closes the dialog. Selecting a method does not start a write.

| Method | Effect | Public release |
| --- | --- | --- |
| 1 · New installation | Recreate a USB drive or prepare an empty secondary SSD. All partitions on a selected USB drive are erased. | Requires verified upstream assets. |
| 2 · Update | Replace boot and profile files on existing Ventoy and NVUNLOCK media. | Requires an existing compatible layout. |
| 3 · Keep Data · USB | Move the NTFS data partition to make room at the front. | Offline execution requires a separate Maintenance.zip build. |
| 4 · Keep Data · SSD | Move an eligible partition on a secondary internal SSD. | Same maintenance requirement as option 3. |
| 5 · Temporary Start | Schedule one start before Windows, or cancel a pending start. | Requires explicit confirmation and supported firmware. |
| 6 · Persistent boot | Prepare a direct FAT32 profile or a virtual image. | File export only. The image route and VM test require a separate VirtualBoot.zip build. |

## Before changing a drive

Verify the disk number, model, size and contents. Store an independent, verified backup on a different disk. Moving partitions is experimental and a failure can destroy files. Never disconnect the target during a write. Keep a separate recovery medium and your recovery keys available offline.

The one-time route needs 512 MiB of unallocated space for a dedicated FAT32 volume. Free space inside C does not count. Studio does not shrink the Windows volume. It checks the Windows boot entry, Secure Boot and encryption status. If the checks fail, stop and review the configuration. See [one-time startup](STUDIO-0783.md).

## Maintenance environment for developers

The maintenance builder in maintenance/build.sh uses Ubuntu packages to assemble a separate offline environment. The tested kernel was 6.8.0-163-generic. Review each component and its corresponding source requirements before redistribution. Verify any new archive, repeat the VM tests and update the digest in maintenance_uki.py for that build.

The offline workflow checks the filesystem and the proposed layout, creates a backup, shrinks eligible NTFS data at the end, then moves the data to make room at the front. It can rewrite the partition table. This is different from a file update. Review the target identity and backup destination before confirmation.

If a write stops unexpectedly, do not initialize, format or retry the disk. Canceling a pending UEFI entry cannot recover a moved partition. Verify the saved image against its checksum and examine a copy in an isolated VM first. Do not attach a clone and the original to the same operating system. They can have identical GPT identifiers.

See [persistent boot](STUDIO-0786.md) for the two file layouts and the limits of the VM test.

For firmware order and recovery, see [Microsoft's BCDBoot reference](https://learn.microsoft.com/windows-hardware/manufacture/desktop/bcdboot-command-line-options-techref-di?view=windows-11) and the [UEFI Boot Manager specification](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html).
