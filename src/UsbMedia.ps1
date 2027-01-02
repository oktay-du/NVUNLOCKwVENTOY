# Read-only inventory. Never mount the hidden Ventoy volume.
function Get-NvMedia {
    [CmdletBinding()]
    param([switch]$SeparateDisk)
    foreach ($disk in Get-Disk -ErrorAction Stop) {
        if ($disk.IsBoot -or $disk.IsSystem) { continue }
        if ($SeparateDisk) {
            if ($disk.BusType -notin 'NVMe','SATA','ATA' -or $disk.Number -eq (Get-Partition -DriveLetter $env:SystemDrive[0]).DiskNumber) {continue}
        } elseif ($disk.BusType -notin 'USB','SD','MMC') {continue}
        $parts = foreach ($p in Get-Partition -DiskNumber $disk.Number -ErrorAction SilentlyContinue) {
            $v = Get-Volume -Partition $p -ErrorAction SilentlyContinue
            if (-not $v) { continue }
            $letter = [string]$p.DriveLetter
            $root = if ($letter -match '^[A-Z]$') { "$($letter):\" } else { '' }
            [pscustomobject]@{
                Disk = $disk.Number; Number = $p.PartitionNumber; Label = $v.FileSystemLabel
                Root = $root; FileSystem = $v.FileSystem; VolumePath = $v.Path; Guid = $p.Guid
            }
        }
        Resolve-NvMedia -Parts @($parts) -DiskNumber $disk.Number
    }
}

function Resolve-NvMedia($Parts, [int]$DiskNumber) {
    $local = @($Parts | Where-Object { $_.Disk -eq $DiskNumber })
    $p1 = @($local | Where-Object { $_.Label -in 'Ventoy','YUMI' })
    $p2 = @($local | Where-Object Label -eq 'VTOYEFI')
    $p3 = @($local | Where-Object Label -eq 'NVUNLOCK')
    if (!$p1.Count -and $p2.Count -eq 1 -and $p3.Count -eq 1) {
        $p1 = @($local | Where-Object { $_.Number -eq 1 -and $_.FileSystem -in 'NTFS','exFAT' })
    }
    if (!$p1.Count -and !$p3.Count) { return }
    if ($p1.Count -ne 1 -or $p2.Count -ne 1 -or $p3.Count -ne 1 -or
        $p1[0].Number -ne 1 -or $p2[0].Number -ne 2 -or $p3[0].Number -ne 3 -or
        !$p1[0].Root -or !$p3[0].Root -or $p1[0].Root -eq $p3[0].Root) {
        Write-Warning "Disk $DiskNumber skipped. Expected a unique Ventoy P1, VTOYEFI P2 and NVUNLOCK P3 with letters on P1/P3."
        return
    }
    [pscustomobject]@{
        Number = $DiskNumber; Ventoy = $p1[0].Root; Nv = $p3[0].Root
        EfiRoot = $p2[0].VolumePath; EfiGuid = $p2[0].Guid
    }
}

function Select-NvMedia($Media, [int]$DiskNumber = -1) {
    $matchesFound = @($Media | Where-Object { $_ -and ($DiskNumber -eq -1 -or $_.Number -eq $DiskNumber) })
    if ($matchesFound.Count -ne 1) { throw 'Select exactly one complete stick with -DiskNumber. No files changed.' }
    return $matchesFound[0]
}

function Get-NvVentoyTarget($Media) {
    $id = [guid]$Media.EfiGuid
    if ($id -eq [guid]::Empty -or !$Media.EfiRoot) { throw 'Missing VTOYEFI GPT partition ID or volume path.' }
    foreach ($name in 'grubx64.efi','BOOTX64.EFI') {
        $path = "\EFI\BOOT\$name"
        $file = [IO.FileInfo]::new($Media.EfiRoot.TrimEnd('\') + $path)
        if ($file.Exists -and $file.Length -gt 0) {
            return [pscustomobject]@{ Path = $path; Guid = $id.ToString('D') }
        }
    }
    throw 'Cannot read the x64 Ventoy loader on P2. Check access and the Ventoy installation.'
}

function Get-NvBootProblems($Media, [switch]$SkipLog) {
    $target = Get-NvVentoyTarget $Media
    $ini = [IO.File]::ReadAllText((Join-Path $Media.Nv 'tx.ini'))
    $paths = [regex]::Matches($ini,'(?im)^[ \t]*chain_target[ \t]*=[ \t]*([^\r\n]+)')
    $ids = [regex]::Matches($ini,'(?im)^[ \t]*chain_target_disk[ \t]*=[ \t]*([^\r\n]+)')
    $loader=Join-Path $Media.Nv 'EFI\NVUNLOCK\BOOTX64.EFI'
    if (Test-Path -LiteralPath $loader -PathType Leaf) {
        if ($paths.Count -ne 1 -or $paths[0].Groups[1].Value.Trim() -ne '\EFI\Microsoft\Boot\bootmgfw.efi') {
            'NVUNLOCK must hand off directly to Windows.'
        }
        if ($ids.Count -gt 1 -or ($ids.Count -eq 1 -and $ids[0].Groups[1].Value.Trim().Trim('{}') -eq $target.Guid)) {
            'Conflicting or incorrect Windows partition ID.'
        }
        if (Test-Path -LiteralPath (Join-Path $Media.Nv 'EFI\BOOT\BOOTX64.EFI')) {'Unexpected early loader on P3.'}
        $menu=[IO.File]::ReadAllText((Join-Path $Media.Ventoy 'ventoy\ventoy_grub.cfg'))
        if (!$menu.Contains('chainloader ($vtoydev,3)/EFI/NVUNLOCK/BOOTX64.EFI')) {'Ventoy menu does not start NVUNLOCK from P3.'}
        if ((Get-FileHash -LiteralPath $loader).Hash -ne 'c1530ce3368bf8eaeed102b04a52ae08f01097d2f79943904ad3bbeed1af3f47') {'Unverified P3 loader.'}
    } else {
        if ($paths.Count -ne 1 -or $paths[0].Groups[1].Value.Trim() -ne $target.Path) {
            "Pass 1 does not point to the detected Ventoy loader ($($target.Path))."
        }
        if ($ids.Count -ne 1 -or $ids[0].Groups[1].Value.Trim().Trim('{}') -ne $target.Guid) {
            'Pass 1 is not pinned to the GPT partition ID of VTOYEFI on this disk.'
        }
    }
    foreach ($marker in 'chain-target.txt','chain-target-disk.txt') {
        if (Test-Path -LiteralPath (Join-Path $Media.Nv $marker)) { "Conflicting legacy marker $marker on P3." }
    }
    $log = Join-Path $Media.Nv 'loader.log'
    if (!$SkipLog -and (Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -SimpleMatch 'pinned target not found' -Quiet)) {
        'The saved loader.log records a fallback after a missing target. Check the next boot separately.'
    }
}

function Get-NvDiagnostic([string]$AppDir) {
    # GitHub release asset digest, v2.3.0-rc7. Never launch a program from removable media.
    $expected = '28173cceedc35a68b2794d0096aad07b82b058e2dc90e999d8de49c0429a7c0c'
    $asset = 'ssdiag-x86_64-windows-0.9.14.exe'
    foreach ($name in "SSDiag\$asset","UnlockerInstaller\$asset",'ssdiag.exe') {
        $path = Join-Path $AppDir $name
        if ((Test-Path -LiteralPath $path -PathType Leaf) -and
            (Get-FileHash -LiteralPath $path -Algorithm SHA256 -ErrorAction Stop).Hash -eq $expected) { return $path }
    }
}

function Get-NvReserve([long]$Bytes, [bool]$Ntfs, [double]$GiB, [bool]$Minimal=$false) {
    $minimum = if ($Minimal) {512MB} else {6GB}
    if (($Minimal -and $Ntfs) -or $Bytes -lt ($minimum + 550MB) -or $GiB -lt 0 -or [double]::IsNaN($GiB) -or [double]::IsInfinity($GiB)) {throw 'Invalid drive or partition size.'}
    $maxMiB=[math]::Floor($Bytes/1MB)-6144-32-4
    if (!$Ntfs) {return 514}
    if ($maxMiB -lt (514 + 64)) {throw 'DATA needs at least 64 MiB.'}
    if ($GiB -eq 0) {return [int]$maxMiB}
    if ($GiB -lt 0.0625 -or (514+[math]::Ceiling($GiB*1024)) -gt $maxMiB) {throw 'Invalid NTFS size. Keep 6 GiB for Ventoy.'}
    return [int](514+[math]::Ceiling($GiB*1024))
}
