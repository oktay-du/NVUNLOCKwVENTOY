# Offline-testable eligibility and layout calculation. No physical device writes here.
function Get-NvKeepLayout($Disk, $Partitions, $Volume, [long]$MinimumSize, [long]$NeedBytes, [bool]$SeparateDisk=$false, [bool]$Minimal=$false) {
    if ($SeparateDisk -and $Disk.Size -lt 16GB) {throw 'Internal SSD requires 16 GiB.'}
    $minimumP1 = if ($Minimal -and !$SeparateDisk) {512MB} else {6GB}
    if ($Disk.IsSystem -or $Disk.IsBoot -or $Disk.IsOffline -or $Disk.IsReadOnly -or
        (($Disk.BusType -ne 'USB' -and !$SeparateDisk) -or ($SeparateDisk -and $Disk.BusType -notin 'NVMe','SATA','ATA')) -or $Disk.PartitionStyle -ne 'GPT' -or
        $Disk.HealthStatus -ne 'Healthy' -or $Disk.LogicalSectorSize -ne 512 -or
        !$Disk.UniqueId -or $Disk.Size -lt ($minimumP1 + 550MB) -or $NeedBytes -lt 0) {
        throw 'Only healthy GPT-USB disks with enough space for this profile with 512-byte sectors are supported.'
    }
    $parts = @($Partitions)
    if ($parts.Count -ne 1) { throw 'Exactly one data partition required. Update finished sticks.' }
    $p = $parts[0]
    if ($p.DiskNumber -ne $Disk.Number -or $p.PartitionNumber -ne 1 -or $p.Offset -ne 1MB -or
        !$p.Guid -or ([guid]$p.Guid -eq [guid]::Empty) -or [guid]$p.GptType -ne [guid]'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7' -or
        $p.IsHidden -or $p.IsBoot -or $p.IsSystem -or $p.IsReadOnly -or $p.IsOffline -or
        [string]$p.DriveLetter -notmatch '^[A-Z]$' -or $p.DriveLetter -ne $Volume.DriveLetter -or
        $Volume.HealthStatus -ne 'Healthy' -or $Volume.FileSystem -notin 'NTFS','exFAT' -or
        $Volume.FileSystemLabel -in 'VTOYEFI','NVUNLOCK' -or $p.Size -lt $minimumP1 -or
        $p.Offset+$p.Size -ge $Disk.Size -or $p.Size % 512 -ne 0) {
        throw 'P1 must be a healthy NTFS or exFAT data partition from 1 MiB with drive letters.'
    }
    # 32 MiB Ventoy + 512 MiB NVUNLOCK + alignment and backup GPT.
    $limit = [long]([math]::Floor(($Disk.Size - 546MB - $p.Offset)/1MB)*1MB)
    $target = [math]::Min([long]$p.Size, $limit)
    $shrink = [long]$p.Size - $target
    if ($shrink -gt 0 -and $Volume.FileSystem -ne 'NTFS') {
        throw 'exFAT cant shrink Windows. There are free sectors behind P1. No change.'
    }
    if ($shrink -gt 0 -and ($MinimumSize -le 0 -or $target -lt $MinimumSize)) {
        throw 'Windows cant shrink P1 far enough.'
    }
    if ($target -lt $minimumP1 -or $Volume.SizeRemaining -lt $shrink+$NeedBytes+256MB) {
        throw 'Too little free space on P1 for reduction, packages and security reserve.'
    }
    [pscustomobject]@{
        SizeBefore=[long]$p.Size; SizeAfter=$target; Shrink=$shrink; Offset=[long]$p.Offset
        Guid=[string]$p.Guid; Letter=[string]$p.DriveLetter; Label=[string]$Volume.FileSystemLabel
        FileSystem=$Volume.FileSystem; DiskNumber=$Disk.Number; DiskSize=$Disk.Size
        Remaining=[long]$Volume.SizeRemaining-$shrink-$NeedBytes
    }
}

function Read-NvKeepLayout([int]$Number, [string]$ExpectedId, [long]$ExpectedSize, [long]$NeedBytes, [bool]$SeparateDisk=$false, [bool]$Minimal=$false) {
    $disk = Get-Disk -Number $Number -ErrorAction Stop
    if (!$ExpectedId -or $ExpectedId -ne $disk.UniqueId -or $ExpectedSize -ne $disk.Size) { throw 'USB identity has changed.' }
    if ($SeparateDisk) {Assert-NvSeparate $disk}
    $parts = @(Get-Partition -DiskNumber $Number -ErrorAction Stop)
    if ($parts.Count -ne 1) { throw 'Exactly one data partition required. No automatic removal of other partitions.' }
    $p = $parts[0]
    $v = $p | Get-Volume -ErrorAction Stop
    $min = 0
    if ($v.FileSystem -eq 'NTFS' -and ($disk.Size-$p.Offset-$p.Size) -lt 546MB) {
        $min = (Get-PartitionSupportedSize -DiskNumber $Number -PartitionNumber 1 -ErrorAction Stop).SizeMin
    }
    $plan = Get-NvKeepLayout $disk $parts $v $min $NeedBytes $SeparateDisk $Minimal
    $drive = "$($plan.Letter):"
    $bitlocker = Get-CimInstance -Namespace 'root\CIMV2\Security\MicrosoftVolumeEncryption' -ClassName Win32_EncryptableVolume -Filter "DriveLetter='$drive'" -ErrorAction Stop
    if ($bitlocker) {
        $state = Invoke-CimMethod -InputObject $bitlocker -MethodName GetConversionStatus -ErrorAction Stop
        if ($state.ReturnValue -ne 0 -or $state.ConversionStatus -ne 0) { throw 'BitLocker active or status unclear.' }
    }
    $osVol = Get-CimInstance -ClassName Win32_Volume -Filter "DriveLetter='$drive'" -ErrorAction Stop
    if ($osVol -and ($osVol.DirtyBitSet -or $osVol.BootVolume -or $osVol.SystemVolume -or $osVol.PageFilePresent)) {
        throw 'The volume is in use or reports file system error.'
    }
    $plan
}

function Assert-NvKeptPartition($Plan) {
    $p = Get-Partition -DiskNumber $Plan.DiskNumber -PartitionNumber 1 -ErrorAction Stop
    $vol = $p | Get-Volume -ErrorAction Stop
    if ($p.Offset -ne $Plan.Offset -or $p.Size -ne $Plan.SizeAfter -or $p.Guid -ne $Plan.Guid -or
        $p.DriveLetter -ne $Plan.Letter -or $vol.FileSystem -ne $Plan.FileSystem -or
        [string]$vol.FileSystemLabel -ne $Plan.Label -or $vol.HealthStatus -ne 'Healthy') {
        throw 'P1 no longer corresponds to the specified layout.'
    }
}

function Get-NvDataManifest([string]$Root, [string[]]$PayloadNames) {
    $Root = [IO.Path]::GetFullPath($Root)
    $reserved = @('EFI','BIOS','BIOS-Tools','BIOS-Library','Drivers','Profiles','Scripts','ventoy','YUMI',
        'GPU-Tools','Programs','Updates','Programs and Scripts','Backup','tx.ini','ssdiag.exe','Start.txt','Target-PC.txt',
        'chain-target.txt','chain-target-disk.txt','loader.log','boot','bootmgr') + $PayloadNames
    $entries = @{}
    $dirs = [Collections.Generic.Stack[string]]::new()
    $dirs.Push($Root)
    while ($dirs.Count -gt 0) {
        $here=$dirs.Pop()
        foreach ($item in Get-ChildItem -LiteralPath $here -Force -ErrorAction Stop) {
            if ($here -eq $Root) {
                if ($item.Name -in 'System Volume Information','$RECYCLE.BIN') { continue }
                if ($item.Name -eq 'ISO' -and !$item.PSIsContainer) {throw 'ISO name occupied by a file.'}
                if ($item.Name -in $reserved) { throw "Existing name collides with project files: $($item.Name)" }
            }
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Find links or havens. Please check separately.' }
            $relative=$item.FullName.Substring($Root.Length)
            if ($item.PSIsContainer) {
                $dirs.Push($item.FullName)
                $entries[$relative]='directory'
            } else {
                $entries[$relative]=(Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256 -ErrorAction Stop).Hash
            }
        }
    }
    return $entries
}

function Test-NvDataManifest([string]$Root, $Entries) {
    foreach ($name in $Entries.Keys) {
        $item=Get-Item -LiteralPath (Join-Path $Root $name) -Force -ErrorAction Stop
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Connection found.' }
        if ($Entries[$name] -eq 'directory') {
            if (!$item.PSIsContainer) {throw 'List has changed.'}
        } elseif ((Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256 -ErrorAction Stop).Hash -ne $Entries[$name]) {
            throw "The file has changed: $name"
        }
    }
}

function Get-NvParagonState {
    $svc = Get-Service -Name ParagonLinuxFSMounter -ErrorAction SilentlyContinue
    $dir = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Paragon Software\LinuxFS for Windows'
    $app = Join-Path $dir 'Linux File Systems for Windows by Paragon Software.exe'
    $procs = @(Get-Process -Name 'Linux File Systems for Windows by Paragon Software' -ErrorAction SilentlyContinue |
       Where-Object { $_.SessionId -eq (Get-Process -Id $PID).SessionId })
    if ($svc -and $svc.Status -notin 'Stopped','Running') { throw 'Paragon is just changing status.' }
    if ($svc -and $svc.Status -eq 'Running') {
        $service = Get-CimInstance Win32_Service -Filter "Name='ParagonLinuxFSMounter'" -ErrorAction Stop
        if ($service.PathName.Trim('"') -ne (Join-Path $dir 'paragon_service.exe')) { throw 'Unknown Paragon service path.' }
    }
    foreach ($proc in $procs) {
        if (!$proc.Path -or $proc.Path -ne $app) { throw 'Paragon app not clearly recognized.' }
    }
    [pscustomobject]@{ServiceRunning=($svc -and $svc.Status -eq 'Running'); App=$app; Processes=$procs; Stopped=$false; Closed=$false}
}

function Suspend-NvParagon($State) {
    $State.Closed=($State.Processes.Count -gt 0)
    if ($State.ServiceRunning) {
        Write-Host 'PROGRESS 20 paragon service temporarily suspended'
        $State.Stopped=$true
        Stop-Service -Name ParagonLinuxFSMounter -ErrorAction Stop
        (Get-Service ParagonLinuxFSMounter).WaitForStatus('Stopped',[TimeSpan]::FromSeconds(15))
    }
    foreach ($proc in $State.Processes) {
        $State.Closed=$true
        if (!$proc.HasExited) {
            if (!$proc.CloseMainWindow() -or !$proc.WaitForExit(5000)) {
                if (!$proc.HasExited -and $proc.Path -eq $State.App) {Stop-Process -InputObject $proc -ErrorAction Stop}
            }
            if (!$proc.WaitForExit(6000)) {throw 'Paragon app still active.'}
        }
    }
}

function Restore-NvParagon($State) {
    $failures = @()
    if ($State.Stopped) {
        try {
            if ((Get-Service ParagonLinuxFSMounter).Status -ne 'Running') {
                Start-Service -Name ParagonLinuxFSMounter -ErrorAction Stop
                (Get-Service ParagonLinuxFSMounter).WaitForStatus('Running',[TimeSpan]::FromSeconds(15))
            }
        } catch { $failures += "Service: $_" }
    }
    if ($State.Closed) {
        try {
            if (!(Get-Process -Name 'Linux File Systems for Windows by Paragon Software' -ErrorAction SilentlyContinue |
                 Where-Object { $_.Path -eq $State.App -and $_.SessionId -eq (Get-Process -Id $PID).SessionId })) {
                Start-Process -FilePath $State.App -WindowStyle Hidden -ErrorAction Stop
            }
        } catch { $failures += "App: $_" }
    }
    if ($failures.Count) {throw ('Check Paragon restoration: '+($failures -join ' | '))}
}

function Assert-NvSeparate($Disk, [switch]$Empty) {
    if (!$Disk.UniqueId -or $Disk.IsBoot -or $Disk.IsSystem -or $Disk.IsOffline -or $Disk.IsReadOnly -or $Disk.IsClustered -or
        $Disk.HealthStatus -ne 'Healthy' -or $Disk.BusType -notin 'NVMe','SATA','ATA' -or $Disk.LogicalSectorSize -ne 512 -or
        $Disk.Size -lt 16GB -or $Disk.PartitionStyle -notin 'RAW','GPT' -or
        $Disk.Number -eq (Get-Partition -DriveLetter $env:SystemDrive[0] -ErrorAction Stop).DiskNumber) {
        throw 'Only a separate internal data disk is eligible.'
    }
    if ($Empty -and ($null -eq $Disk.NumberOfPartitions -or $Disk.NumberOfPartitions -ne 0 -or
        @(Get-Partition -DiskNumber $Disk.Number -ErrorAction SilentlyContinue).Count)) {
        throw 'An internal disk with partitions cannot be erased.'
    }
}
