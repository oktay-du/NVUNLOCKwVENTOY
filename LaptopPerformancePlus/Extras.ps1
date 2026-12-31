[CmdletBinding()]
param([ValidateSet('Status','Full','Preview','Intel','Nvidia','Block','Remove','UndoIntel','UndoNvidia','Unblock','RestoreDrivers','Test')][string]$Action='Status')
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Nahimic.ps1"
$base='HKLM:\SOFTWARE\LaptopPerformanceLocal\Extras'
$policy='HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeviceInstall\Restrictions'
$list="$policy\DenyDeviceIDs"
$plugin='HKLM:\SYSTEM\CurrentControlSet\Services\NVDisplay.ContainerLocalSystem\Parameters\LocalSystem\_nvtopps'
$log="$env:ProgramData\NVIDIA Corporation\nvtopps\nct\nvlog.nvlgstg"
$intel=@('IntelTelemetryAgent','IntelCollectorService','dptftcs')
$pnputil="$env:windir\System32\pnputil.exe"
$known=@('ROOT\NahimicBTLink','ROOT\NAHIMIC_MIRRORING','ROOT\NahimicXVAD','SWC\VEN_AVOL&AID_0302','SWC\VEN_AVOL&IID_0300','SWC\VEN_AVOL&AID_FFFF','SWC\VEN_AAF&AID_AVONH3APO3','SWC\VEN_AAF&AID_AVONH3APO4')
$known+=@('103C','1462','10DE','1043')|ForEach-Object {"SWC\VEN_$_&AID_NAHIMIC"}
function Test-ID([string]$v){
 return ($v -in $known -or $v -match '^SWC\\VEN_AVOL&[AI]ID_[0-9A-F]{4}$' -or $v -match '^SWC\\VEN_[0-9A-F]{4}&AID_NAHIMIC$')
}
function Read-Reg($k,$n){if(Test-Path -LiteralPath $k){(Get-Item -LiteralPath $k).GetValue($n)}}
function Write-Reg($k,$n,$v,$kind='DWord'){
 if(!(Test-Path -LiteralPath $k)){New-Item -Path $k -Force|Out-Null}
 New-ItemProperty -LiteralPath $k -Name $n -Value $v -PropertyType $kind -Force|Out-Null
 if((Read-Reg $k $n) -ne $v){throw "Control failed: $n"}
}
function Get-IDs($k){
 if(Test-Path $k){$item=Get-Item $k;foreach($n in $item.GetValueNames()){$item.GetValue($n)}}
}
function Test-Inf([string]$raw){
 $raw=$raw -replace '(?m);.*$',''
 return ($raw -match '(?im)^\s*Class\s*=\s*(SoftwareComponent|AudioProcessingObject)\s*$' -and
 $raw -match '(?im)^\s*Provider\s*=\s*"(A-Volute|Nahimic)"\s*$' -and
 $raw -match '(?im)^\s*CatalogFile\s*=\s*(A-VoluteNhApo\w*|NHMirroringInstallerSWC)\.cat\s*$' -and
 $raw -match '(?i)SWC\\VEN_AVOL&[AI]ID_' -and $raw -notmatch '(?i)(HDAUDIO|INTELAUDIO|PCI|USB)\\')
}
function Get-Packages {
 foreach($file in Get-ChildItem "$env:windir\INF\oem*.inf" -File){
  if($file.Name -notmatch '^oem\d+\.inf$'){continue}
  $raw=[IO.File]::ReadAllText($file.FullName)
  if(Test-Inf $raw){$file}
 }
}
function Assert-Local {
 $ds=& "$env:windir\System32\dsregcmd.exe" /status
 if($LASTEXITCODE -or (Get-CimInstance Win32_ComputerSystem).PartOfDomain -or
 ($ds -match '(AzureAdJoined|WorkplaceJoined|DomainJoined)\s*:\s*(YES|JA)') -or
 (Get-ChildItem HKLM:\SOFTWARE\Microsoft\Enrollments|Where-Object {$_.GetValue('ProviderID') -eq 'MS DM Server'})){throw 'Only for unmanaged personal equipment.'}
}
function Add-Block {
 $old=@(Get-IDs $list)
 $switch=Read-Reg $policy DenyDeviceIDs
 if($null -ne $switch -and $switch -ne 1){throw 'Existing deactivated policy remains unaffected.'}
 if($null -eq $switch -and $old.Count){throw 'Existing inactive list remains unaffected.'}
 foreach($id in $ids){
  if(!(Test-ID $id)){throw 'Unauthorised device identification'}
  if($id -in $old){continue}
  $i=1
  while($null -ne (Read-Reg $list "$i") -or $null -ne (Read-Reg "$base\Added" "$i")){$i++}
  Write-Reg "$base\Added" "$i" $id String
  Write-Reg $list "$i" $id String
  "Locked: $id"
 }
 if($null -eq $switch){Write-Reg $base CreatedPolicy 1;Write-Reg $policy DenyDeviceIDs 1}
 if(@($ids|Where-Object {$_ -notin @(Get-IDs $list)}).Count){throw 'Blocked list incomplete'}
 'ID list set. Check effectiveness after restart.'
}
function Undo-Block {
 $b="$base\Added"
 if(Test-Path $b){
  foreach($n in (Get-Item $b).GetValueNames()){
   $id=Read-Reg $b $n
   if($n -notmatch '^\d+$' -or !(Test-ID $id) -or (Read-Reg $list $n) -ne $id){throw 'Change to the blocked list. Please check.'}
   Remove-ItemProperty $list $n
   Remove-ItemProperty $b $n
  }
 }
 if((Read-Reg $base CreatedPolicy) -eq 1){
  if(!@(Get-IDs $list).Count -and (Read-Reg $policy DenyDeviceIDs) -eq 1){Remove-ItemProperty $policy DenyDeviceIDs}
  Remove-ItemProperty $base CreatedPolicy
 }
 'Remove your own locks. Remain with existing requirements.'
}
function Change-Intel([bool]$undo){
 foreach($name in $intel){
  $svc=Get-Service -Name $name -ErrorAction SilentlyContinue
  if(!$svc){continue}
  $key="$base\$name"
  if($undo){
   $old=Read-Reg $key Before
   if(!$old){continue}
   if($old -notin 'Manual','Automatic' -or $svc.StartType -ne 'Disabled'){throw "Alternate service: $name"}
   Set-Service -Name $name -StartupType $old
   if((Read-Reg $key Running) -eq 1){Start-Service -Name $name}
   Remove-Item -LiteralPath $key
  }elseif($svc.StartType -ne 'Disabled'){
   if((Test-Path $key) -or $svc.StartType -notin 'Manual','Automatic' -or (Read-Reg "HKLM:\SYSTEM\CurrentControlSet\Services\$name" DelayedAutoStart) -eq 1){throw "Sonderkonfiguration: $name"}
   Write-Reg $key Before ($svc.StartType.ToString()) String
   Write-Reg $key Running ([int]($svc.Status -eq 'Running'))
   Set-Service -Name $name -StartupType Disabled
   if($svc.Status -eq 'Running'){Stop-Service -Name $name}
  }
  Get-Service $name|Select-Object Name,Status,StartType
 }
}
function Change-Nvidia([bool]$undo){
 $v=Read-Reg $plugin DisableLoad
 if($undo){
  $old=Read-Reg $base NvBefore
  if($null -eq $old){return}
  if($v -ne 1){throw 'Foreign change in NVIDIA value'}
  if($old -eq 2){Remove-ItemProperty $plugin DisableLoad}else{Write-Reg $plugin DisableLoad 0}
  Remove-ItemProperty $base NvBefore
 }else{
  if($v -eq 1){'Workaround already set';return}
  if($null -ne (Read-Reg $base NvBefore) -or ($null -ne $v -and $v -ne 0)){throw 'Check existing NVIDIA configuration'}
  Get-Service NVDisplay.ContainerLocalSystem|Out-Null
  if($null -eq $v){$v=2}
  Write-Reg $base NvBefore $v
  Write-Reg $plugin DisableLoad 1
 }
 'After Windows restart, check NVIDIA functions and log.'
}
function Invoke-Pnp([string[]]$Words){
 & $pnputil @Words
 if($LASTEXITCODE -notin 0,3010){throw "PnPUtil has canceled ($LASTEXITCODE). Maintaining security."}
 if($LASTEXITCODE -eq 3010){Write-Warning 'Restart required.'}
}
function Remove-Components {
 if(!$packages.Count){throw 'No matching INF packets detected.'}
 $dest=Join-Path $env:ProgramFiles ('LaptopPerformance DriverBackup-'+[guid]::NewGuid().ToString('N'))
 if(Read-Reg $base Export){throw 'There is already a fuse.'}
 New-Item $dest -ItemType Directory|Out-Null
 foreach($f in $packages){
  $dir=Join-Path $dest $f.BaseName
  New-Item $dir -ItemType Directory|Out-Null
  Invoke-Pnp @('/export-driver',$f.Name,$dir)
  $hash=(Get-FileHash $f.FullName).Hash
  $found=@(Get-ChildItem $dir -Recurse -Filter '*.inf'|Where-Object {(Get-FileHash $_.FullName).Hash -eq $hash})
  if($found.Count -ne 1 -or !(Get-ChildItem $dir -Filter '*.cat' -Recurse)){throw 'Driver export not confirmed'}
 }
 "Backup: $dest"
 Write-Reg $base Export $dest String
 Add-Block
 foreach($f in $packages){
  $copy=Get-ChildItem (Join-Path $dest $f.BaseName) -Filter '*.inf' -Recurse
  if($copy.Count -ne 1 -or (Get-FileHash $f.FullName).Hash -ne (Get-FileHash $copy.FullName).Hash){throw 'The package has changed'}
  Invoke-Pnp @('/delete-driver',$f.Name,'/uninstall')
 }
 foreach($dev in $devices){
  if($dev.HardwareID.Count -eq 1 -and $dev.HardwareID[0] -in $known -and $dev.DeviceID -match '^ROOT\\' -and (Get-PnpDevice -InstanceId $dev.DeviceID -PresentOnly -ErrorAction SilentlyContinue)){
    Invoke-Pnp @('/remove-device',$dev.DeviceID)
  }
 }
 'Restart manually.Recheck audio and status.'
}
function Restore-Components {
 $dest=Read-Reg $base Export
 if(!$dest -or (Split-Path $dest -Parent) -ne $env:ProgramFiles -or (Split-Path $dest -Leaf) -notmatch '^LaptopPerformance-DriverBackup-[0-9a-f]{32}$'){throw 'No own export'}
 $all=@(Get-ChildItem -LiteralPath $dest -Filter '*.inf' -Recurse)
 if(!$all.Count){throw 'Safety clearance empty'}
 foreach($f in $all){if(!(Test-Inf ([IO.File]::ReadAllText($f.FullName)))){throw 'Third-party package in backup'}}
 Undo-Block
 foreach($f in $all){Invoke-Pnp @('/add-driver',$f.FullName,'/install')}
 Remove-ItemProperty $base Export
 'Packets are read in, check for existing locks and device binding.'
}
if($Action -eq 'Test'){
 foreach($id in 'HDAUDIO\FUNC_01','PCI\VEN_10DE','USB\VID_1234','SWC\VEN_AVOL&AID_0302X','ROOT\MEDIA','SWC\VEN_1043&AID_SONICSTUDIO'){
  if(Test-ID $id){throw "Inadmissible ID: $id"}
 }
 foreach($id in $known){if(!(Test-ID $id)){throw 'ID is missing'}}
 $sample="Class=SoftwareComponent`nProvider=`"Nahimic`"`nCatalogFile=NHMirroringInstallerSWC.cat`nName=abc,SWC\VEN_AVOL&IID_0300"
 if(!(Test-Inf $sample) -or (Test-Inf ($sample+' HDAUDIO\FUNC_01')) -or (Test-Inf ($sample.Replace('SoftwareComponent','MEDIA')))){throw 'INF-Test'}
 'ID and INF filter OK';return
}
if($Action -ne 'Status'){
 if(!([Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))){
  $proc=Start-Process (Get-Process -Id $PID).Path -ArgumentList ('-NoProfile -File "{0}" -Action {1}' -f $PSCommandPath,$Action) -Verb RunAs -WindowStyle Normal -Wait -PassThru
  if($proc.ExitCode){throw 'Action incomplete. Check status.'};return
 }
 Assert-Local
}
try{
 if($Action -in 'Intel','UndoIntel'){Change-Intel ($Action -eq 'UndoIntel');return}
 if($Action -in 'Nvidia','UndoNvidia'){Change-Nvidia ($Action -eq 'UndoNvidia');return}
 $devices=@(Get-CimInstance Win32_PnPEntity|Where-Object {$_.Name -match 'Nahimic|A-Volute' -and $_.PNPClass -in 'SoftwareComponent','AudioProcessingObject','MEDIA'})
 $packages=@(Get-Packages)
 $ids=@(($known+@($devices.HardwareID|Where-Object {Test-ID $_}))|Sort-Object -Unique)
 $have=@(Get-IDs $list)
 $devices|Format-Table Name,HardwareID,ConfigManagerErrorCode -AutoSize
 "INF: $($packages.Name -join ', ')"
 "DenyDeviceIDs: $(Read-Reg $policy DenyDeviceIDs) / retrospective: $(Read-Reg $policy DenyDeviceIDsRetroactive)"
 "Already included: $(($ids|Where-Object {$_ -in $have}) -join ', ')"
 "Complementable: $(($ids|Where-Object {$_ -notin $have}) -join ', ')"
 "Own driver export: $(Read-Reg $base Export)"
 switch($Action){
 'Status' {
  Get-Service -Name ($intel+@('PresentMonSharedService','FvSvc','DSAService','DSAUpdateService','NahimicService')) -ErrorAction SilentlyContinue|Format-Table Name,Status,StartType
  "NVIDIA _nvtopps DisableLoad: $(Read-Reg $plugin DisableLoad)"
  if(Test-Path $log){$before=Get-Item $log;Start-Sleep 3;$after=Get-Item $log;"nvlog.nvlgstg: $($after.Length) Bytes. timestamp changed to 3 seconds: $($after.LastWriteTimeUtc -ne $before.LastWriteTimeUtc)"}else{'nvlog.nvlgstg not found.'}
  Get-AppxPackage '*Nahimic*'|Select-Object Name,Version
 }
 'Preview' {Invoke-NahimicCleanup}
 'Full' {
  Invoke-NahimicCleanup
  $confirmed=(Read-Host 'All accounts: Remove Nahimic apps, services, tasks, settings and drivers and lock IDs. Only backup drivers. No automatic restart. Enter ONE to continue') -ceq 'CLEAN UP'
  if(!$confirmed){'Canceled';return}
  if($packages.Count){Remove-Components}else{Add-Block}
  Invoke-NahimicCleanup -Apply
  'Clean up. Dont restart. Preview again and check audio.'
 }
 'Block' {Add-Block}
 'Unblock' {Undo-Block}
 'Remove' {
  if((Read-Host 'Nahimic effects and virtual devices can be omitted. Enter Remove to export, lock and uninstall') -ceq 'REMOVED'){Remove-Components}
 }
 'RestoreDrivers' {Restore-Components}
 }
} catch {Write-Host $_ -ForegroundColor Red;throw}
finally{if($Action -ne 'Status'){Read-Host 'Continue with Entry'|Out-Null}}
