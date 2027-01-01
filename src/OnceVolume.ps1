# Dedicated basic-data partition for a local one-time boot. Windows ESP is never a target.
function Get-NvOnceSpace($parts,[long]$size,[long]$after) {
    $cursor=$after
    $last=$size-1MB
    foreach ($p in @($parts|Sort-Object Offset)) {
        if ($p.Offset -lt 17408 -or $p.Size -le 0 -or $p.Offset+$p.Size -gt $size) {throw 'Invalid disk map.'}
        $start=[long]([math]::Ceiling($cursor/1MB)*1MB)
        if ($p.Offset-$start -ge 512MB -and $start+512MB -le $last) {return $start}
        $cursor=[math]::Max([long]$cursor,[long]($p.Offset+$p.Size))
    }
    $start=[long]([math]::Ceiling($cursor/1MB)*1MB)
    if ($last-$start -ge 512MB) {return $start}
    return 0
}

function Read-NvOnceVolume($disk,$os,$esp) {
    if (!$disk.IsBoot -or !$disk.IsSystem -or $disk.Number -ne $os.DiskNumber -or
        @($esp).Count -ne 1 -or $disk.Number -ne $esp[0].DiskNumber -or !$disk.UniqueId -or
        $disk.PartitionStyle -ne 'GPT' -or $disk.IsOffline -or $disk.IsReadOnly -or $disk.IsClustered -or
        $disk.HealthStatus -ne 'Healthy' -or $disk.BusType -notin 'NVMe','SATA','ATA' -or
        $disk.LogicalSectorSize -notin 512,4096) {return}
    $all=@($disk|Get-Partition -ErrorAction Stop|Sort-Object Offset)
    if ($all.Count -ne $disk.NumberOfPartitions -or $all.Count -ge 128 -or !$os.IsBoot) {return}
    $base=@{number=$disk.Number;uid=[string]$disk.UniqueId;bytes=[long]$disk.Size
        sector=[int]$disk.LogicalSectorSize;model=[string]$disk.FriendlyName;osGuid=[string]$os.Guid}
    $matchesFound=@()
    foreach ($p in $all) {
        if ([guid]$p.GptType -ne [guid]'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7' -or $p.IsBoot -or $p.IsSystem) {continue}
        $v=$p|Get-Volume -ErrorAction SilentlyContinue
        if ($v.FileSystemLabel -ne 'NVONCE') {continue}
        if ($p.IsHidden -or $p.IsOffline -or $p.IsReadOnly -or $p.Size -ne 512MB -or
            $v.FileSystem -ne 'FAT32' -or $v.HealthStatus -ne 'Healthy' -or
            [string]$p.DriveLetter -notmatch '^[A-Z]$' -or $p.Offset -lt ($os.Offset+$os.Size)) {return}
        $matchesFound+=[pscustomobject]($base+@{offset=$p.Offset;size=$p.Size;guid=([guid]$p.Guid).ToString('D')
            index=$p.PartitionNumber;root="$($p.DriveLetter):\";kind='managed'})
    }
    if ($matchesFound.Count -eq 1) {return $matchesFound[0]}
    if ($matchesFound.Count -or $disk.LargestFreeExtent -lt 512MB) {return}
    $where=Get-NvOnceSpace $all $disk.Size ($os.Offset+$os.Size)
    if ($where -gt 0) {return [pscustomobject]($base+@{offset=$where;size=512MB;kind='free'})}
}

function New-NvOnceVolume($layout,[int]$diskNumber,[long]$bytes,[string]$deviceId,[long]$where,[string]$espId,[string]$osId) {
    $candidate=$layout.once
    if (!$candidate -or !$deviceId -or !$espId -or !$osId -or $candidate.kind -ne 'free' -or
        $candidate.number -ne $diskNumber -or $candidate.bytes -ne $bytes -or $candidate.uid -ne $deviceId -or
        $candidate.offset -ne $where -or $candidate.osGuid -ne $osId -or $layout.esp -ne $espId -or
        $layout.secure -ne 'off' -or $layout.encrypted -ne 'off') {throw 'System SSD or availability changed.'}
    $os=Get-Partition -DriveLetter $env:SystemDrive[0]
    $disk=Get-Disk -Number $os.DiskNumber
    $map=@($disk|Get-Partition)
    $esp=@($map|Where-Object {$_.IsSystem -and $_.Type -eq 'System'})
    $live=Read-NvOnceVolume $disk $os $esp
    if (!$live -or $live.kind -ne 'free' -or $disk.Number -ne $diskNumber -or $disk.Size -ne $bytes -or
        $disk.UniqueId -ne $deviceId -or $live.offset -ne $where -or $live.osGuid -ne $osId -or
        ([guid]$esp[0].Guid).ToString('D') -ne $espId) {throw 'Destination changed.'}
    $type=[guid]'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7'
    $new=New-Partition -InputObject $disk -Offset $where -Size 512MB -GptType $type.ToString('B') -AssignDriveLetter -ErrorAction Stop
    $now=Get-Disk -Number $diskNumber
    $after=@($now|Get-Partition)
    if ($now.UniqueId -ne $deviceId -or !$now.IsBoot -or !$now.IsSystem -or $after.Count -ne $map.Count+1) {throw 'Verify new partition.'}
    foreach ($old in $map) {
        if (@($after|Where-Object {$_.Guid -eq $old.Guid -and $_.Offset -eq $old.Offset -and $_.Size -eq $old.Size -and $_.GptType -eq $old.GptType}).Count -ne 1) {
            throw 'Existing partition changed. Stop.'
        }
    }
    $fresh=@($after|Where-Object {$_.Guid -eq $new.Guid -and $_.DiskNumber -eq $diskNumber -and $_.Offset -eq $where -and
        $_.Size -eq 512MB -and [guid]$_.GptType -eq $type -and !$_.IsBoot -and !$_.IsSystem -and !$_.IsHidden})
    if ($fresh.Count -ne 1 -or !$fresh[0].DriveLetter -or !$new.Guid -or $new.Guid -in $map.Guid) {throw 'No unique new volume.'}
    Format-Volume -Partition $fresh[0] -FileSystem FAT32 -NewFileSystemLabel NVONCE -Confirm:$false -ErrorAction Stop|Out-Null
    return ([guid]$new.Guid).ToString('D')
}
