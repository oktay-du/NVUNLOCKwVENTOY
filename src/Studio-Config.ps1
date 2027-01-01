# Studio R5 - edit data, never execute configuration values
param([switch]$LibraryOnly)
# Prefer PowerShell 7: Restart at 5.1 in pwsh, if any.
# If pwsh is unavailable, warn and use Windows PowerShell 5.1.
# Continue to run instead of stopping (Scripts remain 5.1 compatible).
$script:PwshExe=(Get-Command pwsh -ErrorAction SilentlyContinue).Source
if(-not $script:PwshExe -and (Test-Path 'C:\Program Files\PowerShell\7\pwsh.exe')){$script:PwshExe='C:\Program Files\PowerShell\7\pwsh.exe'}
if(-not $script:PwshExe){$script:PwshExe=(Get-Process -Id $PID).Path}
if($PSVersionTable.PSVersion.Major -lt 7){
  if($script:PwshExe -like '*pwsh*'){
    $a=@('-NoProfile','-ExecutionPolicy','Bypass','-File',$PSCommandPath)
    foreach($k in $PSBoundParameters.Keys){$v=$PSBoundParameters[$k];if($v -is [switch]){if($v){$a+="-$k"}}elseif($v -is [array]){$a+="-$k";$a+=($v -join ',')}else{$a+="-$k";$a+=[string]$v}}
    $a+=$args; & $script:PwshExe @a; exit $LASTEXITCODE
  }
  Write-Host 'WARNING: PowerShell 7 (pwsh) not found, falling back to Windows PowerShell 5.1. See Fix-PowerShell7.ps1.' -ForegroundColor Yellow
}
$ErrorActionPreference='Stop'
function Update-MenuData($plan,$control,$os,[int]$seconds,[bool]$rescue){
    if($os -notin 'Windows','Ubuntu','Debian','Fedora' -or $seconds -lt 3 -or $seconds -gt 600){throw 'Invalid profile'}
    $plan.boot=$os
    $plan.os=if($os -eq 'Windows'){'W'}else{'L'}
    $plan.seconds=$seconds
    $plan.rescue=$rescue
    $plan.iso=''
    $control.control=@($control.control | Where-Object {!($_.PSObject.Properties.Name -match '^VTOY_(DEFAULT_IMAGE|MENU_TIMEOUT|DEFAULT_MENU_MODE)$')})
    $control.control+=@(@{VTOY_DEFAULT_IMAGE="F6>0"},@{VTOY_MENU_TIMEOUT="$seconds"},@{VTOY_DEFAULT_MENU_MODE='0'})
}
if($LibraryOnly){return}
$base=Split-Path -Parent $PSScriptRoot
if(!(Test-Path -LiteralPath "$base\BIOS\NVUNLOCK-RESCUE")){throw 'Run from Programs and Scripts on the NVUNLOCK stick'}
$planFile="$base\Profiles\selection.json"
$ventoy="$base\ventoy\ventoy.json"
$menuFile="$base\ventoy\ventoy_grub.cfg"
$utf=[Text.UTF8Encoding]::new($false)
$plan=[IO.File]::ReadAllText($planFile)|ConvertFrom-Json
$control=[IO.File]::ReadAllText($ventoy)|ConvertFrom-Json
$menu=[IO.File]::ReadAllText($menuFile)
if(!$menu.StartsWith('# USB-Multiboot-Kit managed menu') -or !$menu.Contains('--hotkey=9')){throw 'Enable rescue through Studio first'}
if($plan.boot -notin 'Windows','Ubuntu','Debian','Fedora'){throw 'Local OS profiles only'}
$choices=@('Windows','Ubuntu','Debian','Fedora')
function Reset-NvProfile {
    $plan | Add-Member -Force NoteProperty nvclean ([pscustomobject]@{options=[pscustomobject]@{nvenc=$true;audio=$true;keepalive=$true;msi=$true;disable_ansel=$true};priority='Default'})
}
if(!$plan.nvclean){Reset-NvProfile}
while($true){
    Write-Host "$($plan.gpu) | $($plan.boot) | $($plan.seconds) seconds | Rescue key 9"
    Write-Host 'No active GPU mods. Project marks are for planning only.'
    switch(Read-Host '[1] Boot target [2] Timeout [3] Clear marks [4] Defaults [5] View [6] NV plan [S] Save [Enter] Cancel'){
        '1' {Write-Host 'Open NVUNLOCK Studio on the desktop to change the OS and rebuild the boot menu.'}
        '2' {$n=Read-Host '3 to 600 seconds';if($n -match '^[0-9]{1,3}$' -and [int]$n -ge 3 -and [int]$n -le 600){$plan.seconds=[int]$n}}
        '3' {$plan.projects=@()}
        '4' {Reset-NvProfile;$plan.boot='Windows';$plan.seconds=10;$plan.projects=@();$plan|Add-Member -Force NoteProperty preview $false}
        '5' {$plan|ConvertTo-Json -Depth 12|Out-Host}
        '6' {
            $fields=@('audio','keepalive','nvenc','msi','disable_ansel')
            for($i=0;$i -lt $fields.Count;$i++){
                $k=$fields[$i]
                $mark=if($plan.nvclean.options.$k){'x'}else{' '}
                Write-Host "$($i+1) [$mark] $k"
            }
            $n=Read-Host 'Toggle number, planning only'
            if($n -match '^[1-5]$'){
                $k=$fields[[int]$n-1]
                $plan.nvclean.options.$k=!$plan.nvclean.options.$k
                if(!$plan.nvclean.options.audio){$plan.nvclean.options.keepalive=$false}
            }
        }
        'S' {
            Update-MenuData $plan $control $plan.boot $plan.seconds $true
            if((Read-Host 'Type SAVE to apply') -cne 'SAVE'){return}
            $dir="$base\Backup\Profile-"+[guid]::NewGuid().ToString('N')
            [void][IO.Directory]::CreateDirectory($dir)
            if ($plan.boot -ne 'Windows' -or $menu -notmatch '(?m)^menuentry "Start Windows with Mods' -or
                ([regex]::Matches($menu,'(?m)^set timeout=[0-9]+')).Count -ne 1) {throw 'Please rebuild in Studio'}
            $reordered=[regex]::Replace($menu,'(?m)^set timeout=[0-9]+',"set timeout=$($plan.seconds)")
            $files=@($planFile,$ventoy,$menuFile,"$base\Start.txt")
            $new=@(($plan|ConvertTo-Json -Depth 15),($control|ConvertTo-Json -Depth 40),$reordered,"$($plan.gpu) | $($plan.boot) | $($plan.seconds)s | 9 WinPE | No automatic mods")
            foreach($f in $files){[IO.File]::Copy($f,(Join-Path $dir ([IO.Path]::GetFileName($f))))}
            try{
                for($i=0;$i -lt $files.Count;$i++){
                    [IO.File]::WriteAllText($files[$i],$new[$i],$utf)
                    if([IO.File]::ReadAllText($files[$i]) -cne $new[$i]){throw 'Readback failed'}
                }
            }catch{
                foreach($f in $files){[IO.File]::Copy((Join-Path $dir ([IO.Path]::GetFileName($f))),$f,$true)}
                throw
            }
            Write-Host "Saved. Backup $dir"
            return
        }
        '' {return}
    }
}
