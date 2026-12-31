# NVUNLOCKwVENTOY USB stick repair without formatting.
# Example: ASUS RTX 2080 Max-Q (1E90/131F1043, Turing tu10x).
# Write P3 tx.ini Correct (gpc/tpc all-off, rebar auto,
# quadro true), backup as tx.ini.bak, check BOOTX64/ssdiag/Payloads.
# No formatting, no touching of partitions, no deletion.
param([Parameter(Mandatory)][ValidateSet('28A0','1E90')][string]$Dev,[int]$DiskNumber=-1)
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
. "$PSScriptRoot\UsbMedia.ps1"
$media = Select-NvMedia @(Get-NvMedia) $DiskNumber
$target = Get-NvVentoyTarget $media
$nvRoot = $media.Nv
$p1Root = $media.Ventoy
if (!(Test-Path -LiteralPath (Join-Path $nvRoot 'EFI\NVUNLOCK\BOOTX64.EFI'))) {
    throw 'Older layout. Use Studio to migrate the loader and menu together.'
}
if ((Read-Host "Rewrite P3 tx.ini on disk $($media.Number) ($nvRoot) for DEV $Dev? Type YES") -cne 'YES') {return}
$again = Select-NvMedia @(Get-NvMedia) $media.Number
if ($again.EfiGuid -ne $media.EfiGuid -or $again.Nv -ne $nvRoot -or $again.Ventoy -ne $p1Root) { throw 'USB changed.' }
Write-Host "NVUNLOCK (P3): $nvRoot"
Write-Host "Ventoy   (P1): $p1Root"
# GPU-specific rows: Turing tu10x vs. Rest (Ada/Ampere never gpc/tpc/rebar)
$turing = $Dev -match '^(1E|1F[0-7])'
function TxIni([string]$chain){
  $l=@('i_know_what_i_am_doing = 0',"chain_target = $chain")
  if($turing){$l+=@('gpc_unlock = all-off','tpc_unlock = all-off')}
  $l+=@('quadro = true','reconnect = on','output = normal','console = auto','console_auto_ms = 100','log_commit = off','preserve_log = true')
  if($turing){$l+=@('rebar = auto','rebar_realloc = best-effort')}
  return ($l -join "`n")+"`n"
}
foreach($job in @(@{Path="$($nvRoot)tx.ini";Chain='\EFI\Microsoft\Boot\bootmgfw.efi';Name='NVUNLOCK -> Windows'})){
  if(Test-Path $job.Path){Copy-Item $job.Path "$($job.Path).bak" -Force;Write-Host "Backup: $($job.Path).bak"}
  Set-Content -Path $job.Path -Value (TxIni $job.Chain) -Encoding utf8 -NoNewline
  Write-Host "Written: $($job.Path) ($($job.Name))"
}
# File check as in the app: Everything is available/Not empty + tx.ini-Content
$ok=$true
function Check([string]$label,[string]$path){
  $good=(Test-Path $path) -and ((Get-Item $path).Length -gt 0)
  Write-Host "$(if($good){'OK  '}else{'MISSING'}) $label : $path"
  if(-not $good){$script:ok=$false}
}
Check 'NVUNLOCK P3' "$($nvRoot)EFI\NVUNLOCK\BOOTX64.EFI"
Check 'ssdiag NVUNLOCK' "${nvRoot}ssdiag.exe"
Check 'ssdiag P1' "${p1Root}ssdiag.exe"
$bins=@(Get-ChildItem "${nvRoot}*.bin" -ErrorAction SilentlyContinue | Where-Object Length -gt 0)
Write-Host "$(if($bins.Count -gt 0){'OK  '}else{'MISSING'}) Payload-.bin NVUNLOCK: $($bins.Count) Existing"
if($bins.Count -eq 0){$ok=$false}
foreach($f in @("$($nvRoot)tx.ini")){
  $txt=Get-Content $f -Raw
  $need=if($turing){@('gpc_unlock = all-off','tpc_unlock = all-off','rebar = auto','rebar_realloc = best-effort','quadro = true')}else{@('quadro = true')}
  $miss=@($need | Where-Object { $txt -notmatch [regex]::Escape($_) })
  $bad=if($turing){@()}else{@('gpc_unlock','tpc_unlock','rebar =') | Where-Object { $txt -match "(?m)^$([regex]::Escape($_))" }}
  $good=($miss.Count -eq 0 -and $bad.Count -eq 0)
  Write-Host "$(if($good){'OK  '}else{'MISSING'}) tx.ini Content $f : $(if($good){$need -join ', '}else{ 'missing '+($miss -join ', ')+' Prohibited '+($bad -join ', ')})"
  if(-not $good){$ok=$false}
}
if($ok){Write-Host 'ALL FILES PRESENT - Drive repaired. Eject it in Windows.' -ForegroundColor Green}
else{Write-Host 'Mistake - Do not throw out stick/withdraw, send out.' -ForegroundColor Red}
Read-Host 'Press Enter to close'|Out-Null
if(-not $ok){exit 1}
