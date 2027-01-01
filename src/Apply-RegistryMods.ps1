# NVUNLOCKwVENTOY Registry mods. Reversible: Backups in local app data.
# Default: All Standard+Optional mods. Risky only with -Only + -RiskyConfirmed.
# Examples (bare, no manual flags required):
#   pwsh -ExecutionPolicy Bypass -File C:\AI\NVUNLOCKwVENTOY\Apply-RegistryMods.ps1
#   ... -Restore   (Restoring Last Backup)
#   ... -WhatIf    (Show only)
param(
  [string[]]$Only = @(),
  [switch]$Restore,
  [switch]$RiskyConfirmed,
  [switch]$WhatIf,
  [string]$LogFile = '',
  [switch]$Elevated
)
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
# UAC self-elevation (2026-12-31): HKLM needs admin instead
# Error restarts the script itself via UAC (-NoProfile against
# PSReadLine profile error), Wait, give the log+Exit code back.
function Invoke-Elevated {
  $log = Join-Path $env:TEMP ("nvunlock-registry-" + [guid]::NewGuid().ToString('N') + '.log')
  $args = @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"' + $PSCommandPath + '"'),'-Elevated','-LogFile',('"' + $log + '"'))
  if ($Only) { $args += '-Only'; $args += ($Only -join ',') }
  if ($Restore) { $args += '-Restore' }
  if ($RiskyConfirmed) { $args += '-RiskyConfirmed' }
  Write-Host 'Admin required for HKLM registry mods: UAC query is now coming ...'
  try {
    $proc = Start-Process $script:PwshExe -Verb RunAs -Wait -PassThru -ArgumentList $args
  } catch {
    Write-Host 'UAC canceled: Registry has NOT been applied.'
    exit 1223
  }
  if (Test-Path $log) { Get-Content $log | ForEach-Object { Write-Host $_ }; Remove-Item $log -Force -ErrorAction SilentlyContinue }
  exit $proc.ExitCode
}
function Test-AdminEarly {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
if ($Only) {
  $Only = @($Only | ForEach-Object { $_ -split ',' })
  foreach ($token in $Only) {
    if ($token -notmatch '^[a-zA-Z]+(?:\.[1-9])?$') { throw 'Invalid registry selector.' }
  }
}
if ($LogFile) { Start-Transcript -Path $LogFile -Force | Out-Null }
# Own (eleviertes) Window remains open until Enter is printed -
# Error (red) Do not close the window automatically anymore.
$script:exitCode = 0
try {
$hkcuOnly = @('GameMode','RebarCheck')
$needsAdmin = $Restore -or (-not $Only) -or (@($Only | Where-Object { $_ -notin $hkcuOnly }).Count -gt 0)
if (-not $WhatIf -and $needsAdmin -and -not (Test-AdminEarly)) { Invoke-Elevated }
$ErrorActionPreference = 'Stop'
$historyRoot = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'NVUNLOCKwVENTOY\Backups\Registry'
$stamp = [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss-fffffff')
$backupDir = Join-Path $historyRoot "NVUNLOCK-registry-backup-$stamp"
$latestFile = Join-Path $historyRoot 'NVUNLOCK-registry-backup-latest.txt'

function Test-Admin {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  ([Security.Principal.WindowsPrincipal]$id).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
}

# Mod definitions: Name, Risky, Entry (Path, value, type, data).
# RTD3 path is dissolved per NVIDIA adapter (Get-NvidiaAdapterKeys).
function Get-NvidiaAdapterKeys {
  $class = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
  Get-ChildItem $class -ErrorAction SilentlyContinue | Where-Object {
    $p = Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue
    ($p.ProviderName -match 'NVIDIA') -or ($p.DriverDesc -match 'GeForce|RTX|GTX|Quadro')
  } | ForEach-Object { 'HKLM:\' + ($_.PSPath -replace '^Microsoft\.PowerShell\.Core\\Registry::HKEY_LOCAL_MACHINE\\','') }
}

function Get-Mods {
  $mods = [ordered]@{}
  $rtd3 = @()
  foreach ($k in Get-NvidiaAdapterKeys) {
    $rtd3 += @{ Path = $k; Name = 'EnableRuntimePowerManagement'; Type = 'DWord'; Value = 0 }
  }
  if (-not $rtd3) { Write-Warning 'No NVIDIA adapter driver key found, RTD3 fix jumped over.' }
  $mods['Rtd3'] = @{ Risky = $false; Entries = $rtd3
    Note = 'Must with nv-unlocker: prevents runtime-D3/D3cold that removes the unlock.' }
  $mods['GameMode'] = @{ Risky = $false; Note = 'Windows Game Mode an.'
    Entries = @(
      @{ Path='HKCU:\Software\Microsoft\GameBar'; Name='AllowAutoGameMode'; Type='DWord'; Value=1 },
      @{ Path='HKCU:\Software\Microsoft\GameBar'; Name='AutoGameModeEnabled'; Type='DWord'; Value=1 }) }
  $policy = Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\GameDVR' `
    -Name AllowAutoGameMode -ErrorAction SilentlyContinue
  if ($policy -and $policy.AllowAutoGameMode -eq 0) {
    Write-Warning 'HKLM-Policy AllowAutoGameMode=0 blocks game mode. Not written over.'
  }
  $mods['Hags'] = @{ Risky = $false; Note = 'HAGS on, restart necessary.'
    Entries = @(@{ Path='HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers';
                   Name='HwSchMode'; Type='DWord'; Value=2 }) }
  $mm = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile'
  $mods['Mmcss'] = @{ Risky = $false
    Note = 'MMCSS Games + CPU-Affinity 0=All cores. SystemResponsiveness=10 (0 It was clamped to 20).'
    Entries = @(
      @{ Path=$mm; Name='SystemResponsiveness'; Type='DWord'; Value=10 },
      @{ Path="$mm\Tasks\Games"; Name='Scheduling Category'; Type='String'; Value='High' },
      @{ Path="$mm\Tasks\Games"; Name='Priority'; Type='DWord'; Value=2 },
      @{ Path="$mm\Tasks\Games"; Name='Affinity'; Type='DWord'; Value=0 }) }
  $mods['CpuPriority'] = @{ Risky = $false; Note = 'foreground programs, 0x26.'
    Entries = @(@{ Path='HKLM:\SYSTEM\CurrentControlSet\Control\PriorityControl';
                   Name='Win32PrioritySeparation'; Type='DWord'; Value=38 }) }
  $mods['RebarCheck'] = @{ Risky = $false; Entries = @()
    Note = 'ReBAR only read test (BIOS/Unlocker), No placebo key.' }
  $mods['PowerThrottling'] = @{ Risky = $false; Note = 'Optional: More power, more battery/Heat.'
    Entries = @(@{ Path='HKLM:\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling';
                   Name='PowerThrottlingOff'; Type='DWord'; Value=1 }) }
  $mods['Sharpen'] = @{ Risky = $false; Note = 'Optional: Legacy sharpening instead of NIS.'
    Entries = @(
      @{ Path='HKLM:\SYSTEM\CurrentControlSet\Services\nvlddmkm\FTS';
         Name='EnableGR535'; Type='DWord'; Value=0 },
      @{ Path='HKLM:\SYSTEM\CurrentControlSet\Services\nvlddmkm\Parameters\FTS';
         Name='EnableGR535'; Type='DWord'; Value=0 }) }
  $mem = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management'
  $mods['CacheRisky'] = @{ Risky = $true; Note = 'RISKY server cache, standard OFF.'
    Entries = @(
      @{ Path=$mem; Name='LargeSystemCache'; Type='DWord'; Value=1 },
      @{ Path=$mem; Name='DisablePagingExecutive'; Type='DWord'; Value=1 }) }
  $mods['Tdr'] = @{ Risky = $true; Note = 'RISKY TDR Delay, OFF standard.'
    Entries = @(@{ Path='HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers';
                   Name='TdrDelay'; Type='DWord'; Value=10 }) }
  $mods['Mpo'] = @{ Risky = $true; Note = 'RISKY MPO off, standard OFF.'
    Entries = @(@{ Path='HKLM:\SOFTWARE\Microsoft\Windows\Dwm';
                   Name='OverlayTestMode'; Type='DWord'; Value=5 }) }
  $mods
}

# Set-ItemProperty has no -Type-Parameter (Error 2026-12-31).
# New-ItemProperty -PropertyType -Force.
# Provider error IDynamicPropertyCmdletProvider (2026-12-31):
# The RTD3 path used HKEY_LOCAL_MACHINE without a PowerShell drive,
# Use the .NET registry API if the provider rejects the operation.
# Normalizes HKLM:\ / HKEY_LOCAL_MACHINE\ / HKCU:\ consistently.
function Resolve-RegKey($Path) {
  $p = $Path -replace '^Microsoft\.PowerShell\.Core\\Registry::',''
  if ($p -match '^(HKLM:|HKEY_LOCAL_MACHINE)\\(.*)$') { return @([Microsoft.Win32.Registry]::LocalMachine, $Matches[2]) }
  if ($p -match '^(HKCU:|HKEY_CURRENT_USER)\\(.*)$') { return @([Microsoft.Win32.Registry]::CurrentUser, $Matches[2]) }
  throw "Unknown registry path: $Path"
}
function Set-RegValue($Path,$Name,$Value,$Type) {
  $hive,$sub = Resolve-RegKey $Path
  $kind = switch ($Type) { 'DWord' {[Microsoft.Win32.RegistryValueKind]::DWord}
    'QWord' {[Microsoft.Win32.RegistryValueKind]::QWord}
    'String' {[Microsoft.Win32.RegistryValueKind]::String}
    'ExpandString' {[Microsoft.Win32.RegistryValueKind]::ExpandString}
    'MultiString' {[Microsoft.Win32.RegistryValueKind]::MultiString}
    default {[Microsoft.Win32.RegistryValueKind]::String} }
  $key = $hive.CreateSubKey($sub)
  try { $key.SetValue($Name, $Value, $kind) } finally { $key.Close() }
}
function Get-RegValue($Path,$Name) {
  $hive,$sub = Resolve-RegKey $Path
  $key = $hive.OpenSubKey($sub)
  if (-not $key) { return $null }
  try { $key.GetValue($Name, $null) } finally { $key.Close() }
}

function Backup-Entries($entries) {
  foreach ($part in @((Split-Path (Split-Path $historyRoot -Parent) -Parent), (Split-Path $historyRoot -Parent), $historyRoot, $latestFile)) {
    if ((Test-Path -LiteralPath $part) -and ((Get-Item -LiteralPath $part -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
      throw "Unexpected link in backup path $part"
    }
  }
  New-Item -ItemType Directory -Path $backupDir -ErrorAction Stop | Out-Null
  $rows = foreach ($e in $entries) {
    $old = Get-RegValue $e.Path $e.Name
    [pscustomobject]@{ Path=$e.Path; Name=$e.Name; Type=$e.Type
      Existed = ($null -ne $old); OldValue = $old }
  }
  $rows | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $backupDir 'registry-backup.json') -Encoding UTF8 -ErrorAction Stop
  $backupDir | Set-Content -LiteralPath $latestFile -Encoding UTF8 -ErrorAction Stop
  # Retain five completed snapshots. Preserve imported backups and unrelated files.
  $history = Get-ChildItem -LiteralPath $historyRoot -Directory | Where-Object {
    $_.Name -match '^NVUNLOCK-registry-backup-\d{8}-\d{6}-\d{7}$' -and
    !($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -and
    (Test-Path -LiteralPath (Join-Path $_.FullName 'registry-backup.json') -PathType Leaf)
  }
  foreach ($old in @($history | Sort-Object Name -Descending | Select-Object -Skip 5)) {
    if ($old.FullName -eq $backupDir -or $old.FullName -eq (Get-Content -LiteralPath $latestFile -Raw).Trim()) { continue }
    $files = @(Get-ChildItem -LiteralPath $old.FullName -Force)
    if ($files.Count -eq 1 -and $files[0].Name -eq 'registry-backup.json' -and
        !($files[0].Attributes -band [IO.FileAttributes]::ReparsePoint)) {
      [IO.File]::Delete($files[0].FullName)
      [IO.Directory]::Delete($old.FullName)
    }
  }
  Write-Host "Backup: $backupDir"
}

if ($Restore) {
  if (-not (Test-Path $latestFile)) { throw 'No registry backup found.' }
  $dir = (Get-Content $latestFile -Raw).Trim()
  $rows = Get-Content (Join-Path $dir 'registry-backup.json') -Raw | ConvertFrom-Json
  foreach ($r in $rows) {
    if ($r.Existed) {
      Set-RegValue $r.Path $r.Name $r.OldValue $r.Type
    } else {
      $hive,$sub = Resolve-RegKey $r.Path; $k=$hive.OpenSubKey($sub,$true)
      if ($k) { try { $k.DeleteValue($r.Name,$false) } finally { $k.Close() } }
    }
    Write-Host "Restored: $($r.Path) $($r.Name)"
  }
  Write-Host 'Restore ready. Restart recommended.'
  return
}

$mods = Get-Mods
$selected = if ($Only) { $Only } else {
  $mods.Keys | Where-Object { -not $mods[$_].Risky } }
$entries = @()
foreach ($token in $selected) {
  $name,$index = $token -split '\.',2
  if (-not $mods.Contains($name)) { throw "Unknown mod: $name" }
  if ($mods[$name].Risky -and -not $RiskyConfirmed) {
    throw "$name is risky/Standard OFF. Only with double verification in the installer (-RiskyConfirmed)."
  }
  Write-Host "Mod $name [Windows]: $($mods[$name].Note)"
  $values = @($mods[$name].Entries)
  if ($index) {
    if ($name -notin @('GameMode','Mmcss','Sharpen','CacheRisky') -or [int]$index -gt $values.Count) { throw "Invalid selection: $token" }
    $values = @($values[([int]$index - 1)])
  }
  foreach ($e in $values) {
    Write-Host "  $($e.Path)  $($e.Name) = $($e.Value) ($($e.Type))"
    $entries += $e
  }
  if ($name -eq 'RebarCheck') {
    Write-Host '  ReBAR-Status in NVIDIA Control Panel / ssdiag test, nothing is written here.'
  }
}
if ($WhatIf) { Write-Host 'WhatIf: Nothing written.'; return }
if (($entries | Where-Object { $_.Path -like 'HKLM:*' }) -and -not (Test-Admin)) {
  Invoke-Elevated  # UAC instead of errors; Returns only by exit
}
if (!$entries.Count) { Write-Host 'No registry changes.'; return }
Backup-Entries $entries
foreach ($e in $entries) {
  Set-RegValue $e.Path $e.Name $e.Value $e.Type
  $now = Get-RegValue $e.Path $e.Name
  if ("$now" -ne "$($e.Value)") { throw "Verify has failed: $($e.Path) $($e.Name)=$now" }
  Write-Host "set+Verified: $($e.Name)=$now"
}
Write-Host 'Ready. Restart recommended (HAGS/RTD3 is effective from driver start).'
Write-Host "Rueckgaeng: Apply-RegistryMods.ps1 -Restore  (Backup $backupDir)"

} catch {
  $script:exitCode = 1
  Write-Host ''
  Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red
  Write-Host $_.ScriptStackTrace -ForegroundColor Red
} finally {
  if ($LogFile) { try { Stop-Transcript | Out-Null } catch {} }
  if ($Elevated) { Read-Host 'Press Enter to close' | Out-Null }
}
exit $script:exitCode
