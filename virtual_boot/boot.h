#include <efi.h>
#include <efilib.h>
#include <sha2.h>

/* Match a GPT partition by GUID. Duplicate clones must never win by enumeration order. */
static EFI_HANDLE partition(const UINT8 *id) {
    EFI_HANDLE *list = NULL, result = NULL;
    UINTN count = 0, hits = 0;
    if (BS->LocateHandleBuffer(ByProtocol, &BlockIoProtocol, NULL, &count, &list))
        return NULL;
    for (UINTN i=0; i<count; ++i) {
        EFI_DEVICE_PATH *p = DevicePathFromHandle(list[i]);
        while (p && !IsDevicePathEnd(p)) {
            if (DevicePathType(p)==MEDIA_DEVICE_PATH && DevicePathSubType(p)==MEDIA_HARDDRIVE_DP &&
                DevicePathNodeLength(p)>=42 && IsDevicePathEnd(NextDevicePathNode(p))) {
                HARDDRIVE_DEVICE_PATH *hd = (HARDDRIVE_DEVICE_PATH *)p;
                if (hd->SignatureType==SIGNATURE_TYPE_GUID && !CompareMem(hd->Signature,(VOID *)id,16)) {
                    hits++;
                    result=list[i];
                }
            }
            p=NextDevicePathNode(p);
        }
    }
    FreePool(list);
    return hits==1 ? result : NULL;
}

static EFI_STATUS read_file(EFI_HANDLE dev, CHAR16 *path, VOID *data, UINTN length) {
    EFI_FILE_HANDLE dir = LibOpenRoot(dev), file = NULL;
    if (!dir) return EFI_NOT_FOUND;
    EFI_STATUS st=dir->Open(dir,&file,path,EFI_FILE_MODE_READ,0);
    dir->Close(dir);
    if (st) return st;
    EFI_FILE_INFO *info=LibFileInfo(file);
    if (!info || info->FileSize!=length || (info->Attribute & EFI_FILE_DIRECTORY)) st=EFI_BAD_BUFFER_SIZE;
    if (info) FreePool(info);
    for (UINTN off=0; !st && off<length; ) {
        UINTN n=length-off;
        if (n>1024*1024) n=1024*1024;
        st=file->Read(file,&n,(UINT8*)data+off);
        if (n==0 || n>length-off) st=EFI_DEVICE_ERROR;
        off+=n;
    }
    file->Close(file);
    return st;
}

static EFI_STATUS launch(EFI_HANDLE parent, EFI_HANDLE dev, CHAR16 *path, VOID *data, UINTN size) {
    EFI_HANDLE child = NULL;
    EFI_DEVICE_PATH *dp=FileDevicePath(dev,path);
    if (!dp) return EFI_OUT_OF_RESOURCES;
    EFI_STATUS st=BS->LoadImage(FALSE,parent,dp,data,size,&child);
    if (!st) st=BS->StartImage(child,NULL,NULL);
    FreePool(dp);
    return st;
}
