# System disk read-only unless CreateOnce is explicitly confirmed. No modification of C:, the Windows ESP, BCD or NVRAM.
param([switch]$Inventory,[switch]$CreateOnce,[string]$ExpectedEsp,[string]$ExpectedOs,[switch]$CreateDirect,[int]$Number=-1,[long]$Size,[string]$ExpectedId,[long]$Offset)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$basic=[guid]'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7'
. "$PSScriptRoot\OnceVolume.ps1"
function Read-LocalLayout {
    $os=Get-Partition -DriveLetter $env:SystemDrive[0]
    $sys=Get-Disk -Number $os.DiskNumber
    $esp=@(Get-Partition | Where-Object { $_.IsSystem -and $_.Type -eq 'System' })
    $efi=''
    if ($esp.Count -eq 1) {
        $v=$esp[0]|Get-Volume
        if ($v.Path -and $v.FileSystem -eq 'FAT32' -and [IO.File]::Exists($v.Path.TrimEnd('\')+'\EFI\Microsoft\Boot\bootmgfw.efi')) {
            $efi=([guid]$esp[0].Guid).ToString('D')
        }
    }
    $pending='unknown'
    try {
        $queue=(Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager' -Name BootExecute -ErrorAction Stop).BootExecute
        $pending=if (@($queue | Where-Object {$_ -match 'pwnative|partitionwizard|MiniTool'}).Count) {'pending'} else {'clear'}
    } catch {}
    $secure='unknown'
    try { $secure=if (Confirm-SecureBootUEFI -ErrorAction Stop) {'on'} else {'off'} } catch {}
    $min=0
    if (!$Inventory) {try {$min=(Get-PartitionSupportedSize -InputObject $os -ErrorAction Stop).SizeMin} catch {}}
    $status='unknown'
    try {
        $enc=Get-CimInstance -Namespace 'root\CIMV2\Security\MicrosoftVolumeEncryption' -ClassName Win32_EncryptableVolume -Filter "DriveLetter='$env:SystemDrive'" -ErrorAction Stop
        if ($enc) {
            $out=Invoke-CimMethod -InputObject $enc -MethodName GetConversionStatus -ErrorAction Stop
            if ($out.ReturnValue -eq 0) {$status=if ($out.ConversionStatus -eq 0) {'off'} else {'active'}}
        }
    } catch {}
    $fat=@()
    $alt=@()
    $front=@()
    $spare=@()
    foreach ($d in @(Get-Disk)) {
        if ($d.BusType -notin 'NVMe','SATA','ATA','USB' -or $d.IsOffline -or $d.IsReadOnly -or
            $d.HealthStatus -ne 'Healthy' -or !$d.UniqueId -or $d.IsClustered) {continue}
        $internal=$d.Number -eq $os.DiskNumber -or $d.IsBoot -or $d.IsSystem
        $parts=@($d|Get-Partition -ErrorAction SilentlyContinue|Sort-Object Offset)
        $id=@{number=$d.Number; uid=[string]$d.UniqueId; bytes=[long]$d.Size; model=[string]$d.FriendlyName}
        if ($d.BusType -ne 'USB' -and !$internal -and $d.Size -ge 16GB -and $d.LogicalSectorSize -eq 512 -and
            $d.PartitionStyle -in 'RAW','GPT' -and !$d.IsBoot -and !$d.IsSystem -and
            (!$parts.Count -or $d.PartitionStyle -eq 'GPT')) {
            $state='blocked'
            $root=''
            if (!$parts.Count -and $d.NumberOfPartitions -eq 0) {$state='empty'}
            elseif ($parts[0].PartitionNumber -eq 1 -and [string]$parts[0].DriveLetter -match '^[A-Z]$') {
                $root="$($parts[0].DriveLetter):\"
                if ($parts.Count -eq 1 -and [guid]$parts[0].GptType -eq $basic -and
                     ($parts[0]|Get-Volume).FileSystem -in 'NTFS','exFAT') {$state='plain'}
                if ($parts.Count -ge 3 -and $parts[1].PartitionNumber -eq 2 -and $parts[2].PartitionNumber -eq 3 -and
                    ($parts[1]|Get-Volume).FileSystemLabel -eq 'VTOYEFI' -and ($parts[2]|Get-Volume).FileSystemLabel -eq 'NVUNLOCK') {$state='system'}
            }
            if ($state -ne 'blocked') {$alt += [pscustomobject]($id+@{root=$root;state=$state})}
        }
        if ($internal -or $d.PartitionStyle -ne 'GPT') {continue}
        if ($parts.Count -in 1,2 -and $parts.Count -eq $d.NumberOfPartitions -and
            $d.Size -ge 16GB -and $d.LogicalSectorSize -eq 512 -and
            [guid]$parts[-1].GptType -eq $basic -and [string]$parts[-1].DriveLetter -match '^[A-Z]$' -and
            ($parts.Count -eq 1 -or [guid]$parts[0].GptType -eq [guid]'e3c9e316-0b5c-4db8-817d-f92df00215ae')) {
            $data=$parts[-1]
            $v=$data|Get-Volume -ErrorAction SilentlyContinue
            if ($v -and $v.FileSystem -eq 'NTFS' -and $v.FileSystemLabel -notin 'VTOYEFI','NVUNLOCK','Ventoy','YUMI','SYSTEM','ESP','EFI','RECOVERY') {
                $bounds=0
                if (!$Inventory) {
                    try {$bounds=(Get-PartitionSupportedSize -InputObject $data -ErrorAction Stop).SizeMin} catch {}
                }
                $detail=@($parts | ForEach-Object {
                    [pscustomobject]@{index=$_.PartitionNumber;offset=[long]$_.Offset;size=[long]$_.Size
                        type=([guid]$_.GptType).ToString('D');guid=([guid]$_.Guid).ToString('D')
                        safe=[bool](!$_.IsOffline -and !$_.IsReadOnly -and !$_.IsBoot -and !$_.IsSystem -and
                            (!$_.IsHidden -or [guid]$_.GptType -ne $basic))}
                })
                $front+=[pscustomobject]($id+@{diskGuid=([guid]$d.Guid).ToString('D');bus=[string]$d.BusType;sector=$d.LogicalSectorSize
                    fs=$v.FileSystem;free=[long]$v.SizeRemaining;min=[long]$bounds;parts=$detail
                    safe=[bool]($v.HealthStatus -eq 'Healthy');root="$($data.DriveLetter):\"})
            }
        }
        if ($d.BusType -eq 'USB') {continue}
        foreach ($p in $parts) {
            if ($p.IsSystem -or $p.IsBoot -or $p.IsHidden -or $p.IsOffline -or $p.IsReadOnly -or
                 $p.Size -lt 128MB -or [guid]$p.GptType -ne $basic -or [string]$p.DriveLetter -notmatch '^[A-Z]$') {continue}
            $v=$p | Get-Volume -ErrorAction SilentlyContinue
            if ($v -and $v.HealthStatus -eq 'Healthy' -and $v.FileSystem -eq 'FAT32' -and $v.FileSystemLabel -notin 'NVUNLOCK','VTOYEFI','SYSTEM','ESP','EFI','RECOVERY') {
                $fat += [pscustomobject]($id+@{root="$($p.DriveLetter):\";guid=[string]$p.Guid;capacity=$p.Size;label=$v.FileSystemLabel})
            }
        }
        if (!$internal -and $d.LargestFreeExtent -ge 512MB -and $parts.Count -eq $d.NumberOfPartitions -and $parts.Count) {
            $start=[long]([math]::Ceiling(($parts[-1].Offset+$parts[-1].Size)/1MB)*1MB)
            if ($d.Size-$start -ge 513MB) {$spare += [pscustomobject]($id+@{offset=$start})}
        }
    }
    $map=@($sys|Get-Partition|Sort-Object Offset|ForEach-Object {
        [pscustomobject]@{index=$_.PartitionNumber;type=$_.Type;offset=$_.Offset;size=$_.Size}
    })
    $once=Read-NvOnceVolume $sys $os $esp
    [pscustomobject]@{once=$once;osGuid=([guid]$os.Guid).ToString('D');number=$sys.Number;diskSize=$sys.Size;os=[string]$os.DriveLetter;osSize=$os.Size;min=$min
        osFree=($os|Get-Volume).SizeRemaining;extent=$sys.LargestFreeExtent;map=$map;encrypted=$status
        esp=$efi;miniTool=$pending;secure=$secure;separate=$alt;existing=$fat;spare=$spare;front=$front}
}
$layout=Read-LocalLayout
if ($CreateOnce) {
    if ($CreateDirect) {throw 'Conflicting targets.'}
    $createdId=New-NvOnceVolume $layout $Number $Size $ExpectedId $Offset $ExpectedEsp $ExpectedOs
    $layout=Read-LocalLayout
    if (!$layout.once -or $layout.once.guid -ne $createdId) {throw 'New NVONCE partition needs inspection.'}
}
if ($CreateDirect) {
    $match=@($layout.spare|Where-Object {$_.number -eq $Number -and $_.uid -eq $ExpectedId -and $_.bytes -eq $Size -and $_.offset -eq $Offset})
    if ($match.Count -ne 1 -or !$layout.esp -or $layout.secure -ne 'off') {throw 'Selected space not available.'}
    $disk=Get-Disk -Number $Number
    if ($disk.IsSystem -or $disk.IsBoot -or $disk.Number -eq $layout.number -or $disk.UniqueId -ne $ExpectedId -or
        $disk.Size -ne $Size -or $disk.BusType -notin 'NVMe','SATA','ATA' -or $disk.PartitionStyle -ne 'GPT') {throw 'Wrong disk.'}
    $p=New-Partition -InputObject $disk -Offset $Offset -Size 512MB -GptType $basic.ToString('B') -AssignDriveLetter -ErrorAction Stop
    $again=Get-Disk -Number $Number
    if ($again.IsSystem -or $again.IsBoot -or $again.UniqueId -ne $ExpectedId -or $p.DiskNumber -ne $Number -or
        $p.Size -ne 512MB -or $p.Offset -ne $Offset -or $p.IsBoot -or $p.IsSystem -or [guid]$p.GptType -ne $basic) {throw 'Unexpected new partition.'}
    Format-Volume -Partition $p -FileSystem FAT32 -NewFileSystemLabel NVLOCAL -Confirm:$false |Out-Null
    $layout=Read-LocalLayout
    $created=@($layout.existing |Where-Object {$_.guid -eq [string]$p.Guid -and $_.uid -eq $ExpectedId})
    if ($created.Count -ne 1) {throw 'New partition needs inspection.'}
    $layout|Add-Member NoteProperty created $created[0]
}
$layout|ConvertTo-Json -Depth 5 -Compress
