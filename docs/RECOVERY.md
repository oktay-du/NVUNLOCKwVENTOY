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

## Spoken guidance

**Source preview only.** The original 0.78.8 image offers tones. The preview can read the NVUNLOCK recovery prompts aloud. The **Tools → Rescue voice test** in Windows plays a simulation using example identifiers. This rehearsal cannot access a graphics card or launch a flash utility. It does not establish that sound works in WinPE.

A prepared stick gives you a recovery path after a GPU firmware update leaves the screen dark. In the Ventoy F6 menu, **9** opens the WinPE rescue image. When WinPE starts, the image question appears once. The menu does not try to infer what a person can see from a connected display.

> Do you see an image? If no, press 9 again.

- With working sound, **9** at this question keeps speech on for the session and starts the read-only checks. Any other ordinary key silences the question and returns to the visual menu immediately, without Enter. The key is consumed.
- The guide identifies the utility, reads the device and subsystem IDs one character at a time, and reports missing files, mismatches and ambiguous cards. It explains the separate typed confirmation. **R** followed by Enter repeats the review. Enter alone cancels. Neither press of **9** authorizes a write.
- After the review, speech remains on. Escape at the spoken menu returns to visual controls. Custom commands, other maintenance tools and the vendor utility's own prompts are outside the voice guide.
- A successful exit code is not proof of recovery. A second display or a sighted assistant is essential if the utility needs visual confirmation. An uncertain target, no sound or an unreadable prompt is a reason to stop.

The builder renders English WAV prompts locally with the installed US English desktop voice. WinPE needs a functioning audio stack, output driver and endpoint. Stock ADK images may lack these. No audio device means visual mode only. A missing voice during image creation triggers a warning. No speech service, user audio or firmware is included in this repository.

A new build of the WinPE image and an update of the rescue drive are required. The selection database, builder and rescue menu are part of the cache key. Test end to end with a working display before depending on a drive. No physical flash has been verified.
