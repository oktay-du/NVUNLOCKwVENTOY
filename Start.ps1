# NVUNLOCKwVENTOY Start (PowerShell 7 (pwsh)). Python 3.14 JIT on, disabled: $env:NVUNLOCK_JIT='0'
param([string]$Mode='gui',[switch]$Elevated)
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
# GUI always as admin (USB/Ventoy/Registry needs it): UAC once at start.
$admin=([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if($Mode -eq 'gui' -and -not $admin -and -not $Elevated){try{$a="-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Mode gui -Elevated";$p=Start-Process $script:PwshExe -Verb RunAs -ArgumentList $a -Wait -PassThru;exit $p.ExitCode}catch{Write-Host 'UAC canceled: Studio needs admin for USB writing.' -ForegroundColor Red;Read-Host 'Press Enter to close';exit 1223}}
$env:PYTHONUTF8='1'
$env:PYTHON_JIT = if ($env:NVUNLOCK_JIT -eq '0') {'0'} else {'1'}
$env:PYTHON_GIL = '1'
$py=(Get-Command python -ErrorAction SilentlyContinue).Source
if(-not $py){ throw 'Python not found (3.14.11 Recommended)' }
if($Mode -eq 'gui'){ & $py (Join-Path $PSScriptRoot 'Studio.py'); if($LASTEXITCODE -ne 0){ Write-Host "Studio ends with error (Exit $LASTEXITCODE) - Traceback on top / last-error.log" -ForegroundColor Red; Read-Host 'Press Enter to close' | Out-Null } }
elseif($Mode -eq 'mcp'){ & $py (Join-Path $PSScriptRoot 'mcp_server.py') }
else { & $py (Join-Path $PSScriptRoot 'cli.py') $Mode @args }
