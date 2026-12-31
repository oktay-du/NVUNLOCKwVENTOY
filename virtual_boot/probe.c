/* Test marker for QEMU only. Read files through the loaded image's own FAT device. */
#include "boot.h"
static void logmsg(const char *s) {
    while (*s) __asm__ volatile("outb %0, $0xe9" :: "a"(*s++));
}
EFI_STATUS efi_main(EFI_HANDLE app, EFI_SYSTEM_TABLE *system) {
    InitializeLib(app,system);
    EFI_LOADED_IMAGE *self=NULL;
    UINT8 esp[16], blob[8], ini[16];
    logmsg("IMAGE-ENTRY\n");
    if (BS->HandleProtocol(app,&LoadedImageProtocol,(VOID**)&self) ||
        read_file(self->DeviceHandle,L"\\tx.ini",ini,sizeof ini) ||
        CompareMem(ini,"VIRTUAL-PROFILE\n",16) ||
        read_file(self->DeviceHandle,L"\\nv-test-profile.bin",blob,sizeof blob) ||
        CompareMem(blob,"ASSET-OK",8) ||
        read_file(self->DeviceHandle,L"\\esp.bin",esp,sizeof esp)) return EFI_NOT_FOUND;
    logmsg("FAT-CONFIG-AND-ASSET-OK\n");
    EFI_HANDLE target=partition(esp);
    if (!target) return EFI_NOT_FOUND;
    logmsg("HANDOFF\n");
    return launch(app,target,L"\\EFI\\Microsoft\\Boot\\bootmgfw.efi",NULL,0);
}
