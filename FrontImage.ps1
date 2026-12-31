# All mutations here require an isolated, newly copied, file-backed virtual disk.
param([Parameter(Mandatory)][string]$Image,[Parameter(Mandatory)][guid]$DiskGuid,
      [Parameter(Mandatory)][guid]$DataGuid,[Parameter(Mandatory)][long]$Bytes,
      [ValidateSet('Shrink','Prepare','Finish')][string]$Action,[long]$After,[long]$Prefix,
      [string]$Bundle)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$item=Get-Item -LiteralPath $Image
if ($item.FullName -ne $Image -or $item.Name -notmatch '^nvfront-[a-f0-9]{32}\.vhd$' -or
    $item.Length -ne $Bytes+512 -or $item.Attributes -band [IO.FileAttributes]::ReparsePoint -or
    $Image -notmatch '^[A-Z]:\\' -or $After -lt 2GB -or $Prefix -lt 8GB -or $Prefix -gt 128GB -or
    $Prefix%1GB -ne 0 -or $Bytes -lt 16GB -or (Get-DiskImage -ImagePath $Image).Attached) {throw 'Expected new fixed VHD copy.'}
function Read-FrontDisk {
    $file=Get-DiskImage -ImagePath $Image -ErrorAction Stop
    $ds=@($file | Get-Disk -ErrorAction Stop)
    if (!$file.Attached -or $file.ImagePath -ne $Image -or $ds.Count -ne 1) {throw 'No unique image'}
    $d=$ds[0]
    if ($d.BusType -ne 'File Backed Virtual' -or $d.PartitionStyle -ne 'GPT' -or $d.IsOffline -or $d.IsReadOnly -or
        $d.IsBoot -or $d.IsSystem -or $d.Size -ne $Bytes -or $d.LogicalSectorSize -ne 512 -or
        [guid]$d.Guid -ne $DiskGuid -or $d.Number -eq (Get-Partition -DriveLetter $env:SystemDrive[0]).DiskNumber) {
        throw 'Only an isolated GPT VHD is supported.'
    }
    return $d
}
function Get-FrontPartition([int]$Index,[long]$Start,[long]$Length) {
    $d=Read-FrontDisk
    $p=Get-Partition -DiskNumber $d.Number -PartitionNumber $Index
    if ($p.IsSystem -or $p.IsBoot -or $p.IsHidden -or $p.IsReadOnly -or $p.IsOffline -or
        $p.Offset -ne $Start -or $p.Size -ne $Length -or [guid]$p.GptType -ne [guid]'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7') {
        throw 'Wrong partition geometry.'
    }
    return $p
}
function Read-Data {
    $d=Read-FrontDisk
    $parts=@($d|Get-Partition|Sort-Object Offset)
    $p=$parts[-1]
    if ([guid]$p.Guid -ne $DataGuid -or $p.IsBoot -or $p.IsSystem -or $p.IsReadOnly -or
        $p.IsOffline -or $p.IsHidden -or $p.Size -lt $After -or ($p|Get-Volume).FileSystem -ne 'NTFS' -or
        ($p|Get-Volume).HealthStatus -ne 'Healthy') {throw 'NTFS copy mismatch.'}
    return $p
}
Mount-DiskImage -ImagePath $Image -NoDriveLetter -StorageType VHD -ErrorAction Stop | Out-Null
try {
    $p=Read-Data
    if ($Action -eq 'Shrink') {
        if ($p.PartitionNumber -notin 1,2) {throw 'Unexpected source layout.'}
        if ($p.Size -gt $After) {
            $min=(Get-PartitionSupportedSize -InputObject $p).SizeMin
            if ($min -le 0 -or $min -gt $After) {throw 'NTFS minimum exceeds target size.'}
            $p=Read-Data
            Resize-Partition -InputObject $p -Size $After -Confirm:$false
        }
        $p=Read-Data
        if ($p.Size -ne $After) {throw 'Shrink not exact.'}
    } else {
        if ($p.PartitionNumber -notin 4,5 -or $p.Size -ne $After -or $p.Offset -lt $Prefix) {throw 'Old partition moved incorrectly.'}
        $efi=Get-Partition -DiskNumber $p.DiskNumber -PartitionNumber 2
        if ($efi.Size -ne 32MB -or $efi.Offset -ne $Prefix-544MB -or ($efi|Get-Volume).FileSystemLabel -ne 'VTOYEFI') {
            throw 'VTOYEFI check failed.'
        }
        foreach ($i in 1,3) {
            if ($i -eq 1) {$start=1MB;$len=$Prefix-545MB;$fs='exFAT';$label='Ventoy'}
            else {$start=$Prefix-512MB;$len=512MB;$fs='FAT32';$label='NVUNLOCK'}
            $new=Get-FrontPartition $i $start $len
            if ($Action -eq 'Prepare') {
                if (($new|Get-Volume).FileSystem -in 'NTFS','FAT','FAT32','exFAT','ReFS') {throw 'Expected blank new partition.'}
                Format-Volume -Partition $new -FileSystem $fs -NewFileSystemLabel $label -Confirm:$false |Out-Null
                $new=Get-FrontPartition $i $start $len
            }
            $v=$new|Get-Volume
            if ($v.FileSystem -ne $fs -or $v.FileSystemLabel -ne $label -or !$v.Path) {throw 'New volume verification failed.'}
            if ($Bundle) {
                $source=Join-Path $Bundle "P$i"
                if (!(Test-Path -LiteralPath $source -PathType Container)) {throw 'Missing boot files.'}
                $files=@(Get-ChildItem -LiteralPath $source -File -Recurse -Force)
                if (!$files.Count) {throw 'Empty payload.'}
                foreach ($file in $files) {
                    $rel=$file.FullName.Substring($source.Length+1)
                    if ($file.Attributes -band [IO.FileAttributes]::ReparsePoint -or $rel.Contains('..')) {throw 'Invalid payload file.'}
                    $dest=$v.Path.TrimEnd('\')+'\'+$rel
                    if ($Action -eq 'Prepare') {
                        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))
                        [IO.File]::Copy($file.FullName,$dest,$false)
                    }
                    if ((Get-FileHash -LiteralPath $file.FullName).Hash -ne (Get-FileHash -LiteralPath $dest).Hash) {throw 'Boot data unreadable.'}
                }
                if ($i -eq 1 -and $Action -eq 'Prepare') {
                    [void][IO.Directory]::CreateDirectory($v.Path.TrimEnd('\')+'\YUMI')
                }
            }
        }
    }
    Write-Output "VHD OK $Action"
} finally {
    Dismount-DiskImage -ImagePath $Image -ErrorAction Stop|Out-Null
}
