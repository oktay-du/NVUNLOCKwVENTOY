param([switch]$LibraryOnly,[switch]$Rehearse)
$ErrorActionPreference='Stop'
# Render prompts on the builder. WinPE does not need a voice or a network.
$script:RescueSpeech=$false
$script:VoiceDir=Join-Path $PSScriptRoot 'RescueVoice'
$script:Prompts=[ordered]@{
    question='Do you see an image? If no, press 9 again. Any other key turns speech off.'
    enabled='Speech is on. I can help you restore the original graphics card BIOS. No firmware has been written.'
    checking='Checking the recovery drive, graphics adapter, original BIOS and flash utility.'
    nvidia='NVIDIA. The standard tool is N V Flash 64. The file is original dot ROM.'
    amd='A M D. The standard tool is A M D V B Flash. Program adapter zero with original dot ROM.'
    device='Device I D.'
    board='Subsystem I D.'
    verified='The file checksums match. This does not prove the ROM is compatible.'
    caution='Check the card, memory and board revision. Connect reliable power. The vendor tool may ask questions I cannot read. If you cannot verify the card or follow its prompts, cancel.'
    confirm='To start the vendor tool, type RESTORE, a space, then the four character device I D, and press Enter. For a repeat type R and Enter. Enter alone cancels.'
    launch='Starting the vendor tool. I cannot read its own prompts. Do not interrupt power.'
    done='The tool returned success. This does not prove recovery. Verify video output after reboot.'
    toolError='The vendor tool did not report success. The firmware state is unknown. Do not retry blindly.'
    media='I need exactly one prepared recovery drive. Recovery stopped.'
    identity='I cannot identify one complete A M D or NVIDIA adapter. Recovery stopped.'
    original='I cannot find exactly one registered original BIOS for this board. Recovery stopped.'
    hash='A file checksum failed. Recovery stopped.'
    failed='I cannot verify the recovery files or hardware. Recovery stopped.'
    cancelled='Recovery cancelled. The flash utility was not started.'
    menu='Press 9 to review BIOS recovery again. Press Escape to turn speech off and return to the visual menu.'
    rehearsal='Practice mode. The following identifiers are examples. No flash utility can start.'
    finish='Practice complete. No hardware was changed.'
}
$words='zero one two three four five six seven eight nine Alpha Bravo Charlie Delta Echo Foxtrot'.Split(' ')
for($i=0;$i -lt 16;$i++) {$script:Prompts[('id{0:X}' -f $i)]=$words[$i]}
function New-RescueVoicePack([string]$Folder) {
    [void](New-Item -ItemType Directory -Path $Folder -Force)
    $voice=New-Object -ComObject SAPI.SpVoice
    $english=$voice.GetVoices('Language=409')
    if (!$english.Count) {throw 'English US desktop speech voice not installed.'}
    $voice.Voice=$english.Item(0)
    foreach ($key in $script:Prompts.Keys) {
        $file=Join-Path $Folder "$key.wav"
        $sink=New-Object -ComObject SAPI.SpFileStream
        $sink.Format.Type=22
        $sink.Open($file,3,$false)
        try {
            $voice.AudioOutputStream=$sink
            [void]$voice.Speak($script:Prompts[$key],16)
        } finally {$sink.Close()}
        if ((Get-Item -LiteralPath $file).Length -lt 512) {throw "Empty audio: $key"}
    }
    'Ready' | Set-Content -LiteralPath (Join-Path $Folder 'ready.txt') -Encoding ascii
}
function Initialize-RescueSound {
    if (!(Test-Path -LiteralPath (Join-Path $script:VoiceDir 'ready.txt'))) {return $false}
    try {
        if (Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Control\MiniNT') {
            foreach ($service in 'AudioEndpointBuilder','Audiosrv') {
                if (Get-Service -Name $service -ErrorAction SilentlyContinue) {
                    Start-Service -Name $service -ErrorAction SilentlyContinue
                }
            }
        }
        if (!('NvRescueAudio' -as [type])) {
            Add-Type -TypeDefinition @"
using System.Runtime.InteropServices;
public static class NvRescueAudio {
    [DllImport("winmm.dll")] public static extern uint waveOutGetNumDevs();
    [DllImport("winmm.dll", CharSet=CharSet.Unicode)]
    public static extern bool PlaySound(string path, System.IntPtr module, uint flags);
}
"@
        }
        return ([NvRescueAudio]::waveOutGetNumDevs() -gt 0)
    } catch {return $false}
}
function Play-RescuePrompt([string]$Id,[switch]$Async) {
    if (!$script:Prompts.Contains($Id)) {throw 'Unknown speech prompt'}
    $flags=0x20002 # SND_FILENAME | SND_NODEFAULT
    if ($Async) {$flags++}
    $ok=[NvRescueAudio]::PlaySound((Join-Path $script:VoiceDir "$Id.wav"),[IntPtr]::Zero,$flags)
    if (!$ok) {throw 'Audio playback failed. Verify the screen before continuing.'}
}
function Stop-RescuePrompt {
    [void][NvRescueAudio]::PlaySound($null,[IntPtr]::Zero,0)
}
function Say-Rescue([string]$Id) {
    Write-Host $script:Prompts[$Id]
    if ($script:RescueSpeech) {Play-RescuePrompt $Id}
}
function Read-RescueKey {
    return [Console]::ReadKey($true).KeyChar
}
function Start-RescueSpeech {
    $script:RescueSpeech=$false
    Write-Host $script:Prompts.question
    $audio=Initialize-RescueSound
    if ($audio) {
        try {
            Play-RescuePrompt question -Async
            $answer=Read-RescueKey
        } finally {Stop-RescuePrompt}
        $script:RescueSpeech=($answer -ceq '9')
    } else {
        Write-Warning 'Audio unavailable. Use a working display. Press any key for the visual menu.'
        $null=Read-RescueKey
    }
}
function Show-RescueIdentity([string]$Board) {
    if ($Board -cnotmatch '^(10DE|1002)-([A-F0-9]{4})-([A-F0-9]{8})\z') {throw 'Incomplete PCI ID'}
    $ids=$Board.Split('-')
    Write-Host "PCI $Board"
    if ($ids[0] -eq '1002') {Say-Rescue amd} else {Say-Rescue nvidia}
    foreach ($i in 1,2) {
        if ($i -eq 1) {Say-Rescue device} else {Say-Rescue board}
        Write-Host $ids[$i]
        if ($script:RescueSpeech) {
            foreach ($ch in $ids[$i].ToCharArray()) {Play-RescuePrompt "id$ch"}
        }
    }
}
function Confirm-RescueBoard([string]$Board) {
    do {
        Show-RescueIdentity $Board
        Say-Rescue verified
        Say-Rescue caution
        Say-Rescue confirm
        $answer=Read-Host "RESTORE $($Board.Split('-')[1])"
    } while ($answer -eq 'R')
    return ($answer -ceq "RESTORE $($Board.Split('-')[1])")
}
function Get-RescueFailure([string]$Message) {
    switch -Regex ($Message) {
        'recovery stick' {return 'media'}
        'display adapter|PCI ID' {return 'identity'}
        'unique original' {return 'original'}
        'checksum' {return 'hash'}
        default {return 'failed'}
    }
}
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
    $choice=''
    if (!$script:RescueSpeech) {
        $choice=Read-Host '9 reviews the original BIOS. M edits the command. Enter cancels'
        if ($choice -notin '9','M') {return}
    }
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
    } elseif (!(Confirm-RescueBoard $record.board)) {
        Say-Rescue cancelled
        return
    }
    if ((Get-FileHash -LiteralPath $rom).Hash -ne $record.hash -or
        ($choice -ne 'M' -and (Get-FileHash -LiteralPath $exe).Hash -ne $hash)) {
        throw 'Recovery checksum mismatch'
    }
    Say-Rescue launch
    Push-Location -LiteralPath $local
    try {
        try {
            & $exe @params
            if ($LASTEXITCODE -ne 0) {throw "Vendor tool exit $LASTEXITCODE"}
        } catch {
            Write-Warning $_.Exception.Message
            Say-Rescue toolError
            return
        }
        Say-Rescue done
        Signal-Rescue 3
    } finally {Pop-Location}
}
function Invoke-VoiceReview {
    Say-Rescue enabled
    while ($script:RescueSpeech) {
        try {
            Say-Rescue checking
            $sticks=@(Get-PSDrive -PSProvider FileSystem | Where-Object {
                Test-Path -LiteralPath ($_.Root+'BIOS\NVUNLOCK-RESCUE')
            })
            if ($sticks.Count -ne 1) {throw 'One recovery stick required'}
            Invoke-NvRecovery $sticks[0].Root
        } catch {
            Write-Warning $_.Exception.Message
            Say-Rescue (Get-RescueFailure $_.Exception.Message)
        }
        Say-Rescue menu
        do {$next=Read-RescueKey} until ($next -eq '9' -or $next -eq [char]27)
        if ($next -eq [char]27) {$script:RescueSpeech=$false}
    }
}
if ($LibraryOnly){return}
if ($Rehearse) {
    $script:VoiceDir=Join-Path $env:TEMP ('NvVoice-'+[guid]::NewGuid().ToString('N'))
    try {
        New-RescueVoicePack $script:VoiceDir
        Start-RescueSpeech
        if ($script:RescueSpeech) {
            Say-Rescue rehearsal
            $null=Confirm-RescueBoard '10DE-28A0-0123ABCD'
            Say-Rescue finish
        }
    } finally {
        if (Test-Path -LiteralPath $script:VoiceDir) {
            foreach($key in $script:Prompts.Keys) {
                Remove-Item -LiteralPath (Join-Path $script:VoiceDir "$key.wav") -ErrorAction SilentlyContinue
            }
            Remove-Item -LiteralPath (Join-Path $script:VoiceDir 'ready.txt') -ErrorAction SilentlyContinue
            [IO.Directory]::Delete($script:VoiceDir)
        }
    }
    return
}
if (!(Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Control\MiniNT')) {throw 'Use Windows PE only'}
try {
    Start-RescueSpeech
    if ($script:RescueSpeech) {Invoke-VoiceReview}
} catch {
    Write-Warning $_.Exception.Message
    Write-Warning 'Speech stopped. A working display is required.'
    Signal-Rescue 5
} finally {$script:RescueSpeech=$false}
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
