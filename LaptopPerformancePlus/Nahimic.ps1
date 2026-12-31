# Loaded by Extras.ps1. No cleanup on import.
function Test-NahimicName([string]$text){
 return ($text -match '(?i)nahimic|a[- ]?volute|^NhNotifSys' -and $text -notmatch '(?i)Realtek|Intel\b|NVIDIA|Sonic Studio|PolicyGuard')
}
function Get-NahimicApps {
 foreach($root in 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall','HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall','HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall'){
  if(!(Test-Path $root)){continue}
  foreach($k in Get-ChildItem $root){
   $label=$k.GetValue('DisplayName')
   if(!(Test-NahimicName $label)){continue}
   $code=$k.PSChildName
   $msi=($code -match '^\{[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\}$' -and $k.GetValue('WindowsInstaller') -eq 1 -and $root.StartsWith('HKLM'))
   [pscustomobject]@{Name=$label;Code=$code;MSI=$msi}
  }
 }
}
function Get-NahimicPaths {
 foreach($parent in @($env:ProgramFiles,${env:ProgramFiles(x86)},$env:ProgramData,$env:LOCALAPPDATA,$env:APPDATA)){
  if(!$parent){continue}
  foreach($child in 'Nahimic','A-Volute'){
   Join-Path $parent $child
  }
 }
 foreach($parent in @($env:ProgramFiles,${env:ProgramFiles(x86)})){
  if($parent){Join-Path $parent 'MSI\One Dragon Center\Nahimic'}
 }
 Join-Path $env:SystemRoot 'System32\A-Volute'
 Join-Path $env:SystemRoot 'System32\NahimicService.exe'
 Join-Path $env:LOCALAPPDATA 'NhNotifSys'
}
function Assert-NahimicTree([string]$path){
 $absolute=[IO.Path]::GetFullPath($path)
 if($absolute -notin @(Get-NahimicPaths) -or $absolute -notmatch '^[A-Z]:\\.+\\(A-Volute|Nahimic|NahimicService\.exe|NhNotifSys)$'){throw 'Target path rejected'}
 $cursor=$absolute
 while($cursor){
  $item=Get-Item -LiteralPath $cursor -Force
  if($item.Attributes -band [IO.FileAttributes]::ReparsePoint){throw "Skipped linkage: $cursor"}
  $cursor=Split-Path $cursor -Parent
 }
 $pending=New-Object 'System.Collections.Generic.Stack[string]'
 $pending.Push($absolute)
 while($pending.Count){
  $cur=$pending.Pop()
  $it=Get-Item -LiteralPath $cur -Force
  if(($it.Attributes -band [IO.FileAttributes]::ReparsePoint) -or ($cur -ne $absolute -and !$cur.StartsWith($absolute+'\',[StringComparison]::OrdinalIgnoreCase))){throw "Linkage or external path: $cur"}
  if($it.PSIsContainer){foreach($f in Get-ChildItem -LiteralPath $cur -Force){$pending.Push($f.FullName)}}
 }
 return $absolute
}
function Invoke-NahimicCleanup([switch]$Apply){
 $problems=New-Object 'System.Collections.Generic.List[string]'
 $isAdmin=([Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
 if($Apply -and (!$isAdmin -or $Action -ne 'Full' -or !$confirmed)){throw 'No confirmed complete cleanup'}
 function Step([string]$label,[scriptblock]$work){
  Write-Host $label
  if($Apply){try{& $work}catch{$problems.Add("$label - $_")}}
 }
 $apps=@(Get-NahimicApps)
 foreach($app in $apps){
  if(!$app.MSI){Write-Warning "Manually check, no safe restart behavior: $($app.Name)";$problems.Add($app.Name);continue}
  Step "MSI: $($app.Name)" {
   $x=Start-Process "$env:windir\System32\msiexec.exe" -ArgumentList @('/x',$app.Code,'/qn','/norestart','REBOOT=ReallySuppress') -WindowStyle Hidden -Wait -PassThru
   if($x.ExitCode -notin 0,1605,3010){throw "MSI-Code $($x.ExitCode)"}
   if($x.ExitCode -eq 3010){Write-Warning 'Restart pending, no automatic restart.'}
  }
 }
 if($isAdmin){
  foreach($pkg in Get-AppxProvisionedPackage -Online|Where-Object {Test-NahimicName $_.DisplayName}){
   Step "Provided App: $($pkg.DisplayName)" {Remove-AppxProvisionedPackage -Online -PackageName $pkg.PackageName -ErrorAction Stop|Out-Null}
  }
 }else{'Increased preview required for packages of other accounts.'}
 $params=@{}
 if($isAdmin){$params.AllUsers=$true}
 foreach($pkg in Get-AppxPackage @params|Where-Object {Test-NahimicName $_.Name}|Sort-Object PackageFullName -Unique){
  Step "Store: $($pkg.Name)" {Remove-AppxPackage -AllUsers -Package $pkg.PackageFullName -ErrorAction Stop}
 }
 foreach($task in Get-ScheduledTask|Where-Object {Test-NahimicName $_.TaskName}){
  Step "Task: $($task.TaskName)" {Unregister-ScheduledTask -InputObject $task -Confirm:$false -ErrorAction Stop}
 }
 foreach($svc in Get-CimInstance Win32_Service|Where-Object {$_.Name -match '^(NahimicService|Nahimic_Mirroring|NahimicSvc(32|64)?|AVolute[A-Za-z0-9._-]*)$' -and (Test-NahimicName $_.PathName)}){
  Step "Service: $($svc.Name)" {
   if($svc.State -ne 'Stopped'){Stop-Service -Name $svc.Name -ErrorAction Stop}
   & "$env:windir\System32\sc.exe" delete $svc.Name
   if($LASTEXITCODE){throw "Service errors $LASTEXITCODE"}
  }
 }
 foreach($proc in Get-Process|Where-Object {$_.Name -match '^(NahimicSvc(32|64)?|NahimicService|Nahimic|NhNotifSys|Nahimic3)$' -and $_.Path -and (Test-NahimicName $_.Path)}){
  Step "Process: $($proc.Name)" {Stop-Process -InputObject $proc -ErrorAction Stop}
 }
 foreach($r in 'HKLM:\SOFTWARE','HKLM:\SOFTWARE\WOW6432Node','HKCU:\SOFTWARE'){
  $runKey=$r+'\Microsoft\Windows\CurrentVersion\Run'
  if(Test-Path $runKey){
   foreach($name in (Get-Item $runKey).GetValueNames()){
    if((Test-NahimicName $name) -and (Test-NahimicName (Read-Reg $runKey $name))){
     Step "Autostart: $name" {Remove-ItemProperty -LiteralPath $runKey -Name ([WildcardPattern]::Escape($name)) -ErrorAction Stop}
    }
   }
  }
 }
 $pendingApps=@(Get-NahimicApps)
 if($pendingApps.Count -or $problems.Count){Write-Warning 'Remaining programs or errors retain files and settings.'}
 else{
  foreach($path in Get-NahimicPaths|Sort-Object -Unique){
   if(Test-Path -LiteralPath $path){
    Step "Residual files: $path" {
     $verified=Assert-NahimicTree $path
     Remove-Item -LiteralPath $verified -Recurse -Force -ErrorAction Stop
    }
   }
  }
  if(!$problems.Count){
   foreach($regKey in 'HKCU:\SOFTWARE\A-Volute','HKLM:\SOFTWARE\A-Volute','HKLM:\SOFTWARE\WOW6432Node\A-Volute','HKCU:\SOFTWARE\Nahimic','HKLM:\SOFTWARE\Nahimic','HKLM:\SOFTWARE\WOW6432Node\Nahimic'){
    if(Test-Path $regKey){Step "Program settings: $regKey" {Remove-Item -LiteralPath $regKey -Recurse -Force}}
   }
  }
 }
 if($Apply -and ($problems.Count -or $pendingApps.Count)){throw "Partial adjustment. Check remaining programs and errors: $($problems -join ' / ')"}
}
