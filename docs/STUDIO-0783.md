# Temporary Start on the Windows SSD

This experimental option starts NVUNLOCK once before Windows. A regular Windows boot goes straight to Windows Boot Manager. Ventoy is only part of the removable media path.

| Method | Boot sequence |
| --- | --- |
| Ventoy with mods | Ventoy → NVUNLOCK → Windows Boot Manager → Windows |
| Temporary Start | UEFI BootNext → NVUNLOCK → Windows Boot Manager → Windows |
| Direct Windows | Windows Boot Manager → Windows |

NVUNLOCK passes control to the existing **\EFI\Microsoft\Boot\bootmgfw.efi** in the same boot session. Studio records the target path and GPT partition identifier in tx.ini. The existing [Windows BCD configuration](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/bcd-system-store-settings-for-uefi?view=windows-11) determines which Windows installation loads. Studio leaves the Windows EFI files and BCD intact.

## Review before scheduling

Back up your data and keep your [recovery key](https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/recovery-overview) offline. Keep an independent bootable rescue medium available.

The preview requires an eligible GPT system drive, a readable Windows EFI partition and 512 MiB of contiguous unallocated space after the Windows volume or a managed NVONCE partition. It checks drive encryption and Secure Boot. It cannot prepare this path when those checks fail.

1. Select your local NVIDIA GPU and Windows. Open **Temporary Start**.
2. Review the disk number, EFI target and rc7 settings. Enter the displayed confirmation only if they match your intended target.
3. A confirmed operation writes files to a dedicated FAT32 volume and schedules a one-time boot. Studio does not restart your PC.
4. After a manual restart and sign-in, inspect the diagnostic result. A successful boot alone cannot confirm the GPU state.
5. Return to Temporary Start to inspect or cancel the pending entry. Cancellation does not undo files or partition changes.

This workflow has not been validated on a physical PC. Review the [current installation options](STUDIO-0784.md) before testing.
