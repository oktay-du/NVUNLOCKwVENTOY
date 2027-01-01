# Fix-Check: Drive + Testing running Windows. Just reading, not formatting.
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
$ErrorActionPreference='Continue'
Write-Host "== ssdiag test command (Unlock proved?) =="
. "$PSScriptRoot\UsbMedia.ps1"
$diagnostic = Get-NvDiagnostic $PSScriptRoot
if ($diagnostic) { & $diagnostic }
else { Write-Warning 'No verified local ssdiag 0.9.14 executable found.' }
Write-Host "== Registry/Fixed running Windows =="
$checks=@(
 @('Game Mode','HKCU:\Software\Microsoft\GameBar','AllowAutoGameMode',1),
 @('HAGS','HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers','HwSchMode',2),
 @('MMCSS','HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile','SystemResponsiveness',10),
 @('CPU Priority','HKLM:\SYSTEM\CurrentControlSet\Control\PriorityControl','Win32PrioritySeparation',38))
foreach($c in $checks){
  $v=(Get-ItemProperty -Path $c[1] -Name $c[2] -ErrorAction SilentlyContinue).($c[2])
  if($v -eq $c[3]){ Write-Host "OK   $($c[0]) = $v" } else { Write-Host "MISSING/FALSE $($c[0]) is '$v', expected $($c[3]) - Fix: Apply-RegistryMods.ps1" }
}
Write-Host "RTD3: EnableRuntimePowerManagement on NVIDIA adapters must be 0 (Must with nv-unlocker)"
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}' -ErrorAction SilentlyContinue | ForEach-Object {
  $p=Get-ItemProperty $_.PsPath -ErrorAction SilentlyContinue
  if($p.DriverDesc -match 'NVIDIA'){ Write-Host "  $($p.DriverDesc): EnableRuntimePowerManagement=$($p.EnableRuntimePowerManagement)" }
}
Write-Host "== Stick partitions / ISO folder on all drives =="
Get-Volume | Where-Object DriveLetter | ForEach-Object {
  Write-Host "$($_.DriveLetter): $($_.FileSystemLabel) $($_.FileSystem) $([math]::Round($_.Size/1GB,1)) GiB"
  foreach($d in 'ISO','VHD','ventoy','YUMI'){ $p="$($_.DriveLetter):\$d"; if(Test-Path $p){ Write-Host "  Folder: $p" } }
}
Write-Host "Ventoy automatically scans only partition 1. ISOs on other partitions only by F2."
Write-Host "Install missing fixes: pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1"

Write-Host "== Preflight BIOS/UEFI/OS (in front of USB boot, just read) =="
try { $sb=Confirm-SecureBootUEFI -ErrorAction Stop; Write-Host "Secure Boot: $sb (Expected: False or loader signed/MOK/db)" }
catch { Write-Host "Secure Boot: Not legible (No UEFI/Admin?) - Testing in the BIOS" }
Write-Host "Firmware type: $((Get-ComputerInfo -Property BiosFirmwareType).BiosFirmwareType) (Expected: Uefi, CSM)"
$hib=(Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -ErrorAction SilentlyContinue).HiberbootEnabled
Write-Host "Quick start HiberbootEnabled=$hib (Expected: 0)"
$hvci=(Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity' -Name Enabled -ErrorAction SilentlyContinue).Enabled
Write-Host "HVCI Enabled=$hvci (Remains; Testing ssdiag drivers)"
Write-Host "Manually checking BIOS: Above 4G Decoding ON, Resizable BAR ON/Auto, Fast boot OFF (Test), CSM OFF, Stick only one-time boot"
Write-Host "OS: BitLocker Key Secured? Power supply on? S3 Removes Unlock, reboots to Sleep: GSP mode on."
Write-Host "PCIe-EARLY-Reconnect is built in (No switches): loader.log 'EARLY: reconnect pass done' check."

Read-Host 'Press Enter to close' | Out-Null
