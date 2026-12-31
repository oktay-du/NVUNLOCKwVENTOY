# NVUNLOCKwVENTOY Studio 0.78.2

This experimental version sets up Windows startup with a single NVUNLOCK pass, and the existing Windows Boot Manager remains the way back.

## The first start

1. In the Windows package **NVUNLOCKwVENTOY.exe → Run without installing** The installation to the user account is voluntary. Python is included in the Windows EXE files.
2. In the first step, check the target PC and the GPU. For another PC, use the specific PCI device identifier and, if known, the board ID.
3. In the header **Diagnostics** If the local file is missing, **Loading SSDiag** download the tested version 0.9.14. SSDiag requires administrator privileges for GPU measurement and loads a driver for a short time. Studio automatically starts the existing tested file at the next program launch. The routine does not set GPU register values. If an error occurs, the available inventory data remains.
4. In the first step, select the destination and write mode **Update files** No boot files are written at the destination selection stage.
5. In **Mods → Mod order and files** Examine the individual values, programmes and conflicts. The preview in the last step shows the planned actions.

## Boot sequence

| Target | Workflow |
| --- | --- |
| Windows with mods | UEFI → Ventoy on P2 → NVUNLOCK on P3 → Windows Boot Manager |
| Windows without mods | UEFI → Ventoy → Windows Boot Manager |
| ISO or VHD | Ventoy menu without NVUNLOCK |
| Direct start on suitable internal FAT32 data partition | UEFI → NVUNLOCK → Windows Boot Manager |

The direct Windows record skips the EFI loader, and pre-installed registry values, services, and drivers remain effective.

P1 contains the profile, packages and ventoy menu **($vtoydev,3)/EFI/NVUNLOCK/BOOTX64.EFI** on the same medium tx.ini is located in the trunk of P3 **\EFI\Microsoft\Boot\bootmgfw.efi**. The variable vtoydev comes from the [Ventoy menu plugin](https://www.ventoy.net/en/plugin_grubmenu.html).

When converting a well-known old layout, Studio backs up modified files to **Backup/Profiles-…** on P1. The old start file under EFI/BOOT on P3 is removed from the early launch path only after transferring the new loader. Older files on P1 may remain as inactive copies. An old firmware record that directly selects the early loader on P3 can then point to the void **Ventoy-Startpartition** Choose. Keep a direct Windows launch destination available.

## Data carrier and data preservation

| Selection | Effects | Border |
| --- | --- | --- |
| Update files | Checks existing P1, P2 and P3. Replace managed files with read-back control. | No partitioning. Changes to start files are possible. |
| Keep data (slow) | Checks a simple GPT data partition, and if necessary, Windows will reduce NTFS at the end. Ventoy uses the free area for P23. | Experimental. No automatic switch to erasure. |
| Delete all partitions | Re-creates the USB layout, optionally with a fourth NTFS partition DATA. | All previous partitions are lost. With coupled full control, the USB erasure command is possible without a new GUI query. |
| Local → separate SSD | The complete layout requires an empty separate SSD or a P1 suitable for the maintenance test. | No clearance to delete existing internal partitions. Local selection disconnects the coupled USB control. |
| Local → Windows-SSD | Shows partitions, contiguous free areas and the Windows boundary for possible reduction. | Exclusively planning. The decision on the Windows SSD remains open. |

**Create a full, tested backup on another disk before each partitioning process.** SHA-256 does not help in case of a defect or interrupted partitioning, but the SHA-256 comparison detects changed data but cannot recover lost files.

Data retention supports healthy GPT disks from 16 GiB with logical 512-byte sectors and exactly one simple data partition from 1 MiB [NTFS at the end downsize](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/shrink). For exFAT, sufficient unallocated space must follow. 546 MiB are planned for VTOYEFI, NVUNLOCK and alignment.

The [experimental ventoy mode](https://www.ventoy.net/en/doc_non_destructive.html) changes the boot area and partition table. Studio rechecks the disk and partition before the procedure. Regular files are compared to SHA-256 before and after setup. System Volume Information and Trash is excluded. Own links, reserved project paths, unsupported layouts or insufficient space stop the attempt. Close applications, avoid other write accesses and let the process run until the end **Do not repeat blindly**. First check layout and files.

**Paragon** can only be paused on partitioning at express request. Stop all work on Linux drives beforehand. Option affects the detected app in the current session and ParagonLinuxFSMounter. Studio tries to restore the original state even if an intercepted error occurs. Power loss, process termination or a still active file system driver is not guaranteed. Option does not change startup mode.

## Which local variant fits?

| Variant | Benefit | Conditions and risks |
| --- | --- | --- |
| An own second SSD with Ventoy | Corresponds to the stick with menu, ISO selection and optional rescue | The SSD shall be separately bootable, it shall be empty for initial equipment or suitable for maintenance testing. |
| FAT32-Direktstart | Small space requirement, only the GPU loader before Windows | Separate GPT SSD with empty FAT32 data partition or a free area at the end, where Studio 512 MiB can be recreated and some firmware versions do not display data partitions. |
| Free gap on the Windows SSD | Existing space could use its own layout | [Ventoy needs P1 and P2](https://www.ventoy.net/en/doc_disk_layout_gpt.html). A gap behind Windows does not release these numbers. |
| C: Reduced by 32 GiB | Could make room for data and a separate direct starter | Windows can limit the available size. The EFI partition would remain in place. Bootability, recovery and encryption would have to be additionally checked. |
| Own UEFI menu and data partition | Could offer Windows with and without loader | Requires a separately tested boot manager and its own solution for ISOs. |
| Image on C: As with Android installers | Few changes to the partition layout | The [rc7-Loader](https://github.com/physicsdolphin/nv-uefi-unlocker/releases/tag/v2.3.0-rc7) expects its files to be in the root directory of a readable volume. An image file on NTFS alone is not enough. |
| Change existing Windows EFI or BCD | Could provide a permanent menu item | The startup and recovery chain would be immediately affected. Studio leaves Windows EFI, BCD and NVRAM unchanged. |

## Mod order and programs

**Only supplementary** Takes over the first selected value for each destination. **Use sequentially** also receives overlapping registry steps, and if the configuration path is identical, the last file selected determines the content, cancel the effect of a previous file, previews the conflicts.

The single choice for Windows refers to specific registry values, and the performance records cover the shared steps **GPU-Tools/ModConfig** Filed for manual transfer. Profile export contains these texts. Import no keys, credentials or private configurations. Executable mods are not automatically combined.

**Target-PC.txt** The package options distinguish files on the stick, verified local copies and a recognized Windows setup with additional confirmation. Windows registry and scripts are not applied locally by USB creation. **Tools → This PC · Registry** opens the separate local selection, for a foreign destination, its values are not used as a local default.

## Measurements, PC Change and AI

**Diagnosis and course** Differentiates an observation, a prepared configuration and a confirmed start. The check status comes from the SSDiag verdict. The loader version comes from a file hash or past boot log. A file on a plugged-in stick does not prove a start with this stick.

After a later restart, repeat the measurement and confirm only the actual configuration used. The evaluation counts Windows startups, not repeated app calls. It separates device identifier, subsystem, PCI address, driver, VBIOS, PC and configuration hash. Direct comparison requires a uniquely assignable NVIDIA GPU. A UNLOCKED result does not prove performance measurement.

The local archive is under **%LOCALAPPDATA%\NVUNLOCKwVENTOY\Private\diagnostics.sqlite3**. It stores up to 2,000 measurements with pseudonymous PC ID, device specifications, Windows start identifier, selected tx.ini-Values and configuration hash. An export contains up to 500 own measurements. Import the JSON file on another PC. The information remains marked as imported and is not executed automatically. Check the content before sharing.

Use diagnostic-history for local observations and diagnostic-compare for confirmed results. The corresponding MCP tools are diagnostic_history and diagnostic_compare. See [Jarvis](JARVIS.md).
