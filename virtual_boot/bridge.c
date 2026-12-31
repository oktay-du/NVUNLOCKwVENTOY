/* Standalone x64 UEFI boot application. No firmware variable, ESP or NTFS writes. */
#include "boot.h"

typedef struct {
    EFI_STATUS (EFIAPI *Register)(UINT64,UINT64,EFI_GUID*,EFI_DEVICE_PATH*,EFI_DEVICE_PATH**);
    EFI_STATUS (EFIAPI *Unregister)(EFI_DEVICE_PATH*);
} RAM_DISK;
static EFI_GUID ram_protocol={0xab38a0df,0x6873,0x44a9,{0x87,0xe6,0xd4,0xeb,0x56,0x14,0x84,0x49}};
static EFI_GUID ram_type={0x77ab535a,0x45fc,0x624b,{0x55,0x60,0xf7,0xb2,0x81,0xd1,0xf9,0x6e}};
static UINT8 ntfs_hash[32]={0x20,0x2a,0xeb,0x2c,0xc0,0x78,0x69,0x3e,0x9c,0x03,0xf3,0xc0,0xa6,0x4e,0x8c,0x6c,0x44,0xf2,0xc7,0x5e,0xde,0xd8,0xa3,0x2a,0xda,0x5e,0x15,0x89,0x75,0x3b,0x33,0x17};
typedef struct {
    UINT8 magic[8], source[16], inner[16], sha[32];
    UINT64 bytes;
} MANIFEST;

static BOOLEAN valid(VOID *data,UINTN n,UINT8 *expected) {
    SHA2_CTX ctx;
    UINT8 actual[32];
    SHA256Init(&ctx);
    SHA256Update(&ctx,data,n);
    SHA256Final(actual,&ctx);
    return !CompareMem(actual,expected,32);
}

static EFI_STATUS connect_ntfs(EFI_HANDLE app, EFI_HANDLE boot,EFI_HANDLE source) {
    EFI_SIMPLE_FILE_SYSTEM_PROTOCOL *fs=NULL;
    if (!BS->HandleProtocol(source,&FileSystemProtocol,(VOID**)&fs)) return EFI_SUCCESS;
    CHAR16 *path=L"\\EFI\\NVSTUDIO\\NTFS.EFI";
    VOID *driver=AllocatePool(65536);
    if (!driver) return EFI_OUT_OF_RESOURCES;
    EFI_STATUS st=read_file(boot,path,driver,65536);
    if (!st && !valid(driver,65536,ntfs_hash)) st=EFI_SECURITY_VIOLATION;
    if (!st) st=launch(app,boot,path,driver,65536);
    FreePool(driver);
    if (st) return st;
    BS->ConnectController(source,NULL,NULL,TRUE);
    return BS->HandleProtocol(source,&FileSystemProtocol,(VOID**)&fs);
}

EFI_STATUS efi_main(EFI_HANDLE app, EFI_SYSTEM_TABLE *system) {
    InitializeLib(app,system);
    Print(L"NVUNLOCK Studio | Virtual drive\r\n");
    EFI_LOADED_IMAGE *self=NULL;
    RAM_DISK *ram=NULL;
    MANIFEST m;
    if (BS->HandleProtocol(app,&LoadedImageProtocol,(VOID**)&self)) return EFI_NOT_FOUND;
    if (read_file(self->DeviceHandle,L"\\EFI\\NVSTUDIO\\IMAGE.DAT",&m,sizeof m) ||
        CompareMem(m.magic,"NVIMG001",8) || m.bytes<66*1048576ULL || m.bytes>514*1048576ULL ||
        m.bytes%4096 || !CompareMem(m.source,m.inner,16)) return EFI_INVALID_PARAMETER;
    if (BS->LocateProtocol(&ram_protocol,NULL,(VOID**)&ram)) {
        Print(L"UEFI RAM disk unavailable\r\n");
        return EFI_UNSUPPORTED;
    }
    EFI_HANDLE source=partition(m.source);
    if (!source || source==self->DeviceHandle || partition(m.inner)) return EFI_NOT_FOUND;
    EFI_STATUS st=connect_ntfs(app,self->DeviceHandle,source);
    if (st) { Print(L"NTFS: %r\r\n",st); return st; }
    EFI_PHYSICAL_ADDRESS addr=0;
    UINTN pages=EFI_SIZE_TO_PAGES(m.bytes);
    st=BS->AllocatePages(AllocateAnyPages,EfiLoaderData,pages,&addr);
    if (st) return st;
    Print(L"Reading NVUNLOCK.IMG from NTFS\r\n");
    st=read_file(source,L"\\NVUNLOCK.IMG",(VOID*)addr,m.bytes);
    if (!st && !valid((VOID*)addr,m.bytes,m.sha)) st=EFI_SECURITY_VIOLATION;
    EFI_DEVICE_PATH *path=NULL;
    if (!st) {
        Print(L"Image SHA-256 OK\r\n");
        st=ram->Register(addr,m.bytes,&ram_type,NULL,&path);
        if (!st) {
            EFI_HANDLE volume=partition(m.inner);
            EFI_DEVICE_PATH *dp=volume ? DevicePathFromHandle(volume) : NULL;
            UINTN prefix=DevicePathSize(path)-sizeof(EFI_DEVICE_PATH);
            if (!dp || !prefix || DevicePathSize(dp)<=prefix || CompareMem(path,dp,prefix)) {
                st=EFI_NOT_FOUND;
            } else {
                Print(L"Starting NVUNLOCK from virtual FAT32\r\n");
                st=launch(app,volume,L"\\EFI\\BOOT\\BOOTX64.EFI",NULL,0);
            }
            if (ram->Unregister(path)) return EFI_DEVICE_ERROR;
        }
    }
    BS->FreePages(addr,pages);
    Print(L"Image returned (%r). Continuing boot menu.\r\n",st);
    return st ? st : EFI_ABORTED;
}
