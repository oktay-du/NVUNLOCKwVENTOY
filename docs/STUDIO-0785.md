# Studio 0.78.5 · Virtual drive before Windows

**Tested in QEMU with UEFI and rc7.** Studio creates a launch package and offers a repeatable VM test, which enables option 6 exclusively in the testing environment [Overview](STUDIO-0784.md) described.

## This is how the start works

The test VM has **one of the following** GPT virtual disk, on which are the Windows Test EFI, an NTFS volume containing the file NVUNLOCK.IMG QEMU sees only the outer disk. The IMG file opens every time it is launched in the guest.

1. The virtual firmware launches its own FAT32 starter, the order is stored in a private OVMF file and remains for both passes.
2. The starter identifies the NTFS volume by its GPT partition identifier and uses an existing file system service or the supplied read-only [EfiFs NTFS drivers](https://github.com/pbatard/EfiFs/tree/v1.13).
3. He reads the file from the root directory, checks size and SHA-256 and reports the verified copy through the [UEFI RAM Disk Protocol](https://uefi.org/sites/default/files/resources/UEFI_Spec_2_10_Aug29.pdf#page=620) The operating system has not started at this time.
4. From the contained FAT32 volume, rc7 starts tx.ini and locates the Windows startup path on the specified EFI partition.
5. The original Windows system is replaced in the VM by a small EFI test program on the Windows path, which only outputs a recognition signal, and it proves the handover.

If the image is missing or damaged, the starter returns to the firmware. The separate error sample had the Windows test entry in second place and reached it in both cases. Whether a real firmware continues on the next entry depends on its implementation. The included test with rc7 intentionally omits the separate Windows entry in the boot order.

## Repeat in Studio


For the current test procedure and export limits, see [Persistent boot](STUDIO-0786.md). The optional VM fixture is not included in the public release.
