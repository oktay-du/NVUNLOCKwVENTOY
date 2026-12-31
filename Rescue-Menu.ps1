param([switch]$LibraryOnly)
$ErrorActionPreference='Stop'
function Get-UsbPrograms([string]$Folder) {
    if (!(Test-Path -LiteralPath $Folder -PathType Container)) {return}
    if ((Get-Item -LiteralPath $Folder).Attributes -band [IO.FileAttributes]::ReparsePoint) {return}
    foreach ($f in Get-ChildItem -LiteralPath $Folder) {
        if ($f.Attributes -band [IO.FileAttributes]::ReparsePoint) {continue}
        if ($f.PSIsContainer) {Get-UsbPrograms $f.FullName}
        elseif ($f.Extension -in '.exe','.cmd','.bat','.ps1') {$f.FullName}
    }
}
function Select-UsbProgram($Base) {
    $list=@(Get-UsbPrograms (Join-Path $Base 'Programs and Scripts') | Sort-Object)
    if (!$list.Count) {Write-Host 'No programs found.';return}
    for ($i=0;$i -lt $list.Count;$i++){Write-Host "[$($i+1)] $($list[$i])"}
    $n=Read-Host 'Number or Enter to cancel'
    if ($n -notmatch '^[1-9][0-9]{0,5}$' -or [int]$n -gt $list.Count){return}
    $path=$list[[int]$n-1]
    if ($path -match '[%&|<>^!()]' -and $path -match '\.(cmd|bat)$') {throw 'Rename batch path without shell metacharacters.'}
    if ((Read-Host "Run $path with full WinPE privileges? Type RUN") -cne 'RUN') {return}
    if ($path -notin @(Get-UsbPrograms (Join-Path $Base 'Programs and Scripts'))) {throw 'File changed'}
    Push-Location -LiteralPath (Split-Path -LiteralPath $path)
    try {
        if ($path -match '\.ps1$') {& "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -File $path}
        else {& $path}
    } finally {Pop-Location}
}
function Get-DisplayPackages($Root) {
    Get-WindowsDriver -Path $Root | Where-Object {
        $_.ClassName -eq 'Display' -and $_.BootCritical -eq $false -and $_.Inbox -eq $false -and $_.Driver -match '^oem[0-9]+\.inf$'
    }
}
function Show-OfflineDrivers($Usb) {
    $drive=Read-Host 'Offline Windows drive letter only'
    if ($drive -notmatch '^[a-z]$') {throw 'Invalid drive'}
    $os=$drive+':\'
    if ($os -eq $Usb -or $os -eq ($env:SystemDrive+'\') -or !(Test-Path -LiteralPath ($os+'Windows\System32\Config\SYSTEM'))) {throw 'Not an offline Windows volume'}
    $candidates=@(Get-DisplayPackages $os)
    $candidates | Format-Table Driver,ProviderName,Version,Date | Out-Host
    $id=Read-Host 'One listed OEM INF to back up and remove or Enter to return'
    if (!$id){return}
    $selected=@($candidates | Where-Object Driver -eq $id)
    if ($selected.Count -ne 1){throw 'Not eligible'}
    $selected | Format-List Driver,ProviderName,Version,OriginalFileName | Out-Host
    if ((Read-Host "This may prevent Windows from booting. Type REMOVE $drive $id") -cne "REMOVE $drive $id"){return}
    $dest=Join-Path $Usb ('DriverBackup-'+[guid]::NewGuid().ToString('N'))
    [void](New-Item -Type Directory -Path $dest)
    Export-WindowsDriver -Path $os -Destination $dest | Out-Null
    $original=$selected[0].OriginalFileName
    $leaf=[IO.Path]::GetFileName($original)
    $copies=@(Get-ChildItem -LiteralPath $dest -File -Recurse | Where-Object Name -eq $leaf)
    if (!$copies.Count -or !$original.StartsWith($os,[StringComparison]::OrdinalIgnoreCase)){throw 'Backup not confirmed'}
    $hash=(Get-FileHash -LiteralPath $original).Hash
    if ($hash -notin @($copies | ForEach-Object {(Get-FileHash -LiteralPath $_.FullName).Hash})){throw 'Backup mismatch'}
    $again=@(Get-DisplayPackages $os | Where-Object {$_.Driver -eq $id -and $_.OriginalFileName -eq $original -and $_.Version -eq $selected[0].Version})
    if ($again.Count -ne 1){throw 'Driver changed'}
    Write-Host "Backup $dest"
    Remove-WindowsDriver -Path $os -Driver $id -ErrorAction Stop
}
function Select-NvRecovery($Devices,$Records) {
    # Count candidate adapters before examining SUBSYS. An incomplete second ID
    # must never silently change which physical card a vendor tool will target.
    foreach ($device in $Devices) {
        if ([string]::IsNullOrWhiteSpace($device) -or
            ($device -match '^PCI\\' -and $device -notmatch '^PCI\\VEN_[0-9A-F]{4}&DEV_[0-9A-F]{4}(?:&|\\|$)')) {
            throw 'Incomplete display adapter identity.'
        }
    }
    $cards=@($Devices | Where-Object {$_ -match '^PCI\\VEN_(10DE|1002)&'})
    if ($cards.Count -ne 1) {throw 'Exactly one AMD or NVIDIA display adapter must be visible.'}
    if ($cards[0] -notmatch '^PCI\\VEN_(10DE|1002)&DEV_([0-9A-F]{4})&SUBSYS_([0-9A-F]{8})(?:&REV_[0-9A-F]{2})?(?:\\[A-Z0-9&._-]+)?\z') {throw 'Incomplete PCI ID'}
    $key=("$($Matches[1])-$($Matches[2])-$($Matches[3])").ToUpperInvariant()
    $rows=@($Records | Where-Object {$_.board -ceq $key})
    if ($rows.Count -ne 1 -or $rows[0].hash -isnot [string] -or $rows[0].hash -notmatch '^[0-9a-f]{64}\z') {throw 'No unique original for this board.'}
    return $rows[0]
}
function Signal-Rescue([int]$Count) {
    for ($i=0;$i -lt $Count;$i++) {try {[Console]::Beep(850,200)}catch{};Start-Sleep -Milliseconds 120}
}
function Invoke-NvRecovery($Base) {
    $db=Get-Content -LiteralPath "$PSScriptRoot\Originals.json" -Raw | ConvertFrom-Json
    $devices=@(Get-CimInstance Win32_PnPEntity | Where-Object {
        $_.PNPClass -eq 'Display' -or ($_.CompatibleID -match '^PCI\\CC_03')
    } | ForEach-Object {$_.PNPDeviceID})
    $record=Select-NvRecovery $devices $db
    $amd=$record.board.StartsWith('1002-')
    if ($amd) {
        $name='amdvbflash.exe'
        $hash='1c77562989def3fbf7898afa72689dabfa7472f233a41fe063b59be85569a237'
    } else {
        $name='nvflash64.exe'
        $hash='c0620a7be0ffdad3782d9ddf238d1a19c31b587cbcfee7036819c8a50e2d89cd'
    }
    $local=Join-Path $env:TEMP ([guid]::NewGuid().ToString('N'))
    [void](New-Item -ItemType Directory -Path $local)
    $exe=Join-Path $local $name
    $rom=Join-Path $local 'original.rom'
    Copy-Item -LiteralPath (Join-Path $Base "BIOS\Tools\$name") -Destination $exe
    Copy-Item -LiteralPath (Join-Path $Base "BIOS\Original\$($record.board).rom") -Destination $rom
    if ((Get-FileHash -LiteralPath $exe).Hash -ne $hash -or (Get-FileHash -LiteralPath $rom).Hash -ne $record.hash) {throw 'Recovery checksum mismatch'}
    $params=if ($amd) {@('-p','0','original.rom')} else {@('original.rom')}
    Write-Host "$($record.board)  $name $params"
    Signal-Rescue 2
    $choice=Read-Host 'Connect power. 9 + Enter starts standard recovery. M edits the command. Enter cancels'
    if ($choice -eq 'M') {
        $tool=Read-Host 'Enter uses the standard utility. C selects another EXE'
        if ($tool -eq 'C') {
            Add-Type -AssemblyName System.Windows.Forms
            $dialog=New-Object System.Windows.Forms.OpenFileDialog
            try {
                $dialog.Filter='Windows executable (*.exe)|*.exe'
                if ($dialog.ShowDialog() -ne 'OK') {return}
                $exe=$dialog.FileName
            } finally {$dialog.Dispose()}
            if ([IO.Path]::GetExtension($exe) -ne '.exe' -or !(Test-Path -LiteralPath $exe -PathType Leaf)) {return}
        } elseif ($tool) {return}
        $line=Read-Host "Arguments. Enter keeps [$params]. Keep original.rom as target"
        if ($line) {
            if ($line -notmatch '^[A-Za-z0-9=.\-: _]+$') {throw 'Only simple space-separated options supported'}
            $params=$line.Trim() -split '\s+'
            $images=@($params | Where-Object {$_ -match '\.(bin|rom)$'})
            if ($images.Count -ne 1 -or $images[0] -cne 'original.rom') {throw 'Original ROM required'}
        }
        Write-Host "$exe $params"
        if ((Read-Host 'Type START to continue') -cne 'START') {return}
    } elseif ($choice -ne '9') {return}
    Push-Location -LiteralPath $local
    try {
        & $exe @params
        if ($LASTEXITCODE -ne 0) {throw "Vendor tool exit $LASTEXITCODE"}
        Write-Host 'Tool returned success. Verify after reboot.'
        Signal-Rescue 3
    } finally {Pop-Location}
}
if ($LibraryOnly){return}
if (!(Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Control\MiniNT')) {throw 'Use Windows PE only'}
while ($true) {
    try {
        $media=@(Get-PSDrive -PSProvider FileSystem | Where-Object {
            (Test-Path -LiteralPath ($_.Root+'YUMIDRV')) -or (Test-Path -LiteralPath ($_.Root+'BIOS\NVUNLOCK-RESCUE'))
        })
        Signal-Rescue 1
        $letter=Read-Host '[9] Original GPU BIOS recovery, drive letter for tools or Enter for CMD'
        if ($letter -eq '9') {
            $sticks=@($media | Where-Object {Test-Path -LiteralPath ($_.Root+'BIOS\NVUNLOCK-RESCUE')})
            if ($sticks.Count -ne 1) {throw 'One recovery stick required'}
            Invoke-NvRecovery $sticks[0].Root
            continue
        }
        $media | Format-Table Name,Root,Description | Out-Host
        if (!$letter){break}
        if ($letter -notmatch '^[a-z]$' -or $letter -notin $media.Name){continue}
        $base=$letter+':\'
        switch (Read-Host '[1] Programs and Scripts  [2] DISM display drivers  [3] PowerShell  [4] CMD') {
            '1' {Select-UsbProgram $base}
            '2' {Show-OfflineDrivers $base}
            '3' {& "$PSHOME\powershell.exe" -NoProfile}
            '4' {return}
        }
    } catch {Write-Host $_.Exception.Message;Signal-Rescue 5}
}
