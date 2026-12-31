[CmdletBinding()]
param([ValidateSet('Check','Fix','Restore')][string]$Action='Check')
$ErrorActionPreference='Stop'
$bt='HKLM:\SOFTWARE\Microsoft\PolicyManager\current\device\Bluetooth'
$conn='HKLM:\SOFTWARE\Microsoft\PolicyManager\current\device\Connectivity'
$backup='HKLM:\SOFTWARE\LaptopPerformanceLocal\NekoBeacon'
function Read-Number($key,$name){
 if(Test-Path -LiteralPath $key){
   $k=Get-Item -LiteralPath $key
   if($k.GetValueNames() -contains $name){
      if($k.GetValueKind($name) -ne 'DWord'){throw "unexpected type: $name"}
      return $k.GetValue($name)
   }
 }
}
function Report-Value($key,$name,$default){
 $v=Read-Number $key $name
 if($null -eq $v){"$name - not set ($default)"}else{"$name = $v"}
}
Report-Value $bt AllowAdvertising 'Standard allowed'
Report-Value $bt AllowDiscoverableMode 'Standard allowed'
Report-Value $conn AllowBluetooth 'Windows-Standard'
Report-Value 'HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters' DisabledComponents 'Windows-Standard'
Get-Service -Name bthserv,NekoDropService -ErrorAction SilentlyContinue | Format-Table Name,Status,StartType
$log=Join-Path $env:LOCALAPPDATA 'nekodrop\engine.log'
if(Test-Path -LiteralPath $log){
 $lines=@(Get-Content -LiteralPath $log -Tail 1000 | Where-Object {$_ -match 'BluetoothError\(5\)|"beacon":true'})
 if($lines.Count){if($lines[-1] -match 'BluetoothError\(5\)'){'Last log indication: Policy errors (Can be historical)'}else{'Last log indication: Beacon active'}}
}
if($Action -eq 'Check'){return}
$old=Read-Number $bt AllowAdvertising
if($Action -eq 'Fix' -and ($null -eq $old -or $old -eq 1)){'Advertising already allowed. No change.';return}
if($Action -eq 'Restore' -and !(Test-Path $backup)){'No backup on this PC.';return}
if(!( [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))){
 $p=Start-Process -FilePath (Get-Process -Id $PID).Path -WindowStyle Hidden -Verb RunAs -ArgumentList ('-NoProfile -File "{0}" -Action {1}' -f $PSCommandPath,$Action) -PassThru -Wait
 if($p.ExitCode){throw 'Check as an administrator with -Action Fix or Restore. Change no managed policies.'}
 Report-Value $bt AllowAdvertising 'Standard allowed'
 return
}
$ds=& "$env:SystemRoot\System32\dsregcmd.exe" /status
if($LASTEXITCODE -or (Get-CimInstance Win32_ComputerSystem).PartOfDomain -or ($ds -match '(AzureAdJoined|WorkplaceJoined|DomainJoined)\s*:\s*(YES|JA)') -or
 (Get-ChildItem HKLM:\SOFTWARE\Microsoft\Enrollments | Where-Object {$_.GetValue('ProviderID') -eq 'MS DM Server'}) -or
 ((Get-Item $bt).Property -match 'AllowAdvertising_(ProviderSet|WinningProvider)')){throw 'Managed device or policy. Check IT management.'}
if($Action -eq 'Fix'){
 if($old -ne 0){throw 'Unexpected baseline'}
 if(!(Test-Path $backup)){New-Item $backup -Force|Out-Null}
 New-ItemProperty $backup -Name OriginalAdvertising -Value 0 -PropertyType DWord -Force|Out-Null
 if((Read-Number $backup OriginalAdvertising) -ne 0){throw 'Safety missing'}
 $value=1
}else{
 if($old -ne 1 -or (Read-Number $backup OriginalAdvertising) -ne 0){throw 'Safety or actual value does not fit'}
 $value=0
}
Set-ItemProperty -LiteralPath $bt -Name AllowAdvertising -Value $value
if((Read-Number $bt AllowAdvertising) -ne $value){throw 'Amendment not confirmed'}
if((Get-Service bthserv).Status -eq 'Running'){Restart-Service -Name bthserv -ErrorAction Stop} else {Start-Service bthserv -ErrorAction Stop}
if($Action -eq 'Restore'){Remove-ItemProperty $backup -Name OriginalAdvertising}
Report-Value $bt AllowAdvertising 'Standard allowed'
'Bluetooth service updated. restart NekoDrop search.'
