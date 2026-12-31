# USB configuration and GPU recovery

**Update existing rescue media before use.** Version 0.78.8 rejects incomplete or ambiguous PCI display identities before choosing a ROM. Older WinPE images contain the old selector. Rebuild the rescue image and update the drive. Updating Studio alone cannot replace a rescue image already on a USB drive.

## First configuration

On a new installation Studio checks the partition order before copying the profile. Ventoy belongs on P1 and VTOYEFI on P2. The GPU loader and tx.ini belong on P3. DATA is optional P4. The menu hands control to rc7 once for the Windows-with-mods entry. Review the detected GPU and the Windows target before writing. A successful file check cannot verify a hardware boot.

## Firmware files

Use a verified original ROM for the exact board revision and memory configuration. The device ID and ROM header are insufficient to establish compatibility. Notebook GPU firmware can be integrated in system firmware. In that case follow the manufacturer's recovery procedure.

Studio lets you inspect the proposed tool, select a custom Windows executable and review its arguments before final confirmation. A custom executable inherits Studio privileges. Verify its source, publisher and hash. Standard utilities, original firmware and Windows PE are not bundled. Follow the respective providers’ licenses.

## GPU BIOS Rescue after a loss of video signal

Prepare recovery media while the display still works. This experimental workflow is for a failed graphics card firmware update on a PC that can still boot WinPE. It cannot restore a motherboard BIOS or guarantee that a card with damaged firmware remains detectable.

1. Register the original VBIOS for the exact AMD or NVIDIA board before changing its firmware. Keep another verified copy offline.
2. Supply the matching standard utility. Build the WinPE rescue image and update the USB files. Check the hashes against your trusted originals.
3. Rehearse the key 9 menu with a working display. Cancel at the final prompt. Audio cues depend on the hardware and the vendor utility can ask further questions.
4. If the display is already dark, use a working secondary display path to verify the adapter and prompts. Stop if the target is unclear. Follow the board maker’s recovery process if the device cannot be identified.

## Recovery menu

The recovery workflow keeps registered originals in BIOS/Original and tools in BIOS/Tools. Firmware in the general BIOS library is separate. Windows EFI backup files, when selected, form a partial backup and do not include the whole OS.

The F6 menu can launch a separately prepared WinPE environment using key 9. It checks the selected adapter, medium, registered ROM and file hashes before presenting the final action. This workflow has not been validated on physical hardware. Test with a visible display and cancel before confirming a flash. Never rely on a beep or an exit status as proof of successful recovery.
