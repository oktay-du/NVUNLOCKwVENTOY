/* QEMU-only destination. Terminal marker, no Windows files or OS. */
#include <efi.h>
EFI_STATUS efi_main(EFI_HANDLE app, EFI_SYSTEM_TABLE *system) {
    const char *s="WINDOWS-TEST-ENTRY\n";
    while (*s) __asm__ volatile("outb %0, $0xe9" :: "a"(*s++));
    for (;;) __asm__ volatile("pause");
}
