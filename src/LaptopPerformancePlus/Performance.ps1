param([ValidateSet('Menu','Status','Apply','Restore','AIConsole','Storage','ReTrim')][string]$Action='Menu',
 [ValidatePattern('^[a-zA-Z,]*$')][string]$Options='Game,Window,HAGS,MMCSS,Foreground,Cache',
 [switch]$MachineOnly,[switch]$UnlockerActive)
$ErrorActionPreference='Stop'
. "$PSScriptRoot\CPU.ps1"
. "$PSScriptRoot\ReBAR.ps1"
. "$PSScriptRoot\Windows.ps1"
$gpuClass='HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
$gpuBase='HKCU:\Software\Microsoft\DirectX\UserGpuPreferences'
$reg='HKLM:\SYSTEM\CurrentControlSet\Control'
$gpu=Get-CimInstance Win32_VideoController
$nv=@($gpu|Where-Object {$_.PNPDeviceID -match '^PCI\\VEN_10DE&'})
$nvkey=$null
if($nv.Count -eq 1){
 $enum=Get-ItemProperty -LiteralPath "HKLM:\SYSTEM\CurrentControlSet\Enum\$($nv[0].PNPDeviceID)"
 if($enum.Driver -match '^\{4d36e968-e325-11ce-bfc1-08002be10318\}\\[0-9]{4}$'){
  $nvkey="$reg\Class\$($enum.Driver)"
  if((Get-Item $nvkey).GetValue('DriverDesc') -notmatch 'NVIDIA'){$nvkey=$null}
 }
}
function Get-Value($Key,$Name){
 if($Key -and (Test-Path -LiteralPath $Key)){(Get-Item -LiteralPath $Key).GetValue($Name,$null,[Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)}
}
function Merge-Window([string]$v){
 if($v -match '(?i)(^|;)SwapEffectUpgradeEnable=[^;]*'){return ($v -replace '(?i)(^|;)SwapEffectUpgradeEnable=[^;]*',('$1'+'SwapEffectUpgradeEnable=1'))}
 if($v -and !$v.EndsWith(';')){$v+=';'}
 return $v+'SwapEffectUpgradeEnable=1;'
}
function Get-Settings {
 $settings=@(
 @('Game','HKCU:\Software\Microsoft\GameBar','AutoGameModeEnabled',1,'DWord'),
 @('Game','HKCU:\Software\Microsoft\GameBar','AllowAutoGameMode',1,'DWord'),
 @('Window',$gpuBase,'DirectXUserGlobalSettings',(Merge-Window (Get-Value $gpuBase DirectXUserGlobalSettings)),'String'),
 @('HAGS',"$reg\GraphicsDrivers",'HwSchMode',2,'DWord'),
 @('MMCSS','HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile','SystemResponsiveness',10,'DWord'),
 @('Foreground',"$reg\PriorityControl",'Win32PrioritySeparation',38,'DWord')
 )
 if($nv.Count){
   $limit=[Environment]::GetEnvironmentVariable('CUDA_CACHE_MAXSIZE','User')
   if(!$limit){$limit=[Environment]::GetEnvironmentVariable('CUDA_CACHE_MAXSIZE','Machine')}
   if(!$limit -or ($limit -match '^\d+$' -and [int64]$limit -le 2147483648)){
    $settings+=,@('Cache','HKCU:\Environment','CUDA_CACHE_MAXSIZE','2147483648','String')
   }
 }
 if($nvkey){$settings+=,@('RTD',$nvkey,'EnableRuntimePowerManagement',0,'DWord')}
 foreach($flagName in $general.Keys){
  $entry=$general[$flagName]
  $settings+=,@($flagName,$entry[1],$entry[2],$entry[3],$entry[4])
 }
 foreach($s in $settings){
  $before=Get-Value $s[1] $s[2]
  $scope=if($s[1].StartsWith('HKLM')){'HKLM'}else{'HKCU'}
  $id=$s[2]
  if($s[0] -eq 'RTD'){$id+='-'+(Split-Path $nvkey -Leaf)}
  [pscustomobject]@{Flag=$s[0];Key=$s[1];Name=$s[2];Goal=$s[3];Kind=$s[4];Old=$before;System=($scope -eq 'HKLM');Backup=($scope+':\SOFTWARE\LaptopPerformanceLocal\V1\'+$id)}
 }
}
function Show-State {
 Get-CimInstance Win32_Processor | ForEach-Object Name
 $l=Get-Layout
 "Cores $($l.Physical), Logically $($l.Logical), fast class $($l.Fast.Count), Additional class $($l.Slow.Count)"
 $gpu |ForEach-Object Name
 Get-Settings|Select-Object Flag,Name,Old,Goal|Format-Table -AutoSize|Out-Host
 "OpenMP process = $env:OMP_NUM_THREADS. AI console sets locally $($l.FastCores)."
 Get-RebarReport
 'Old Intel Gaming Tuning – Actual Values, No Changes'
 & powercfg.exe /getactivescheme
 $old=[ordered]@{
 CPMAXCORES=100;CPMAXCORES1=100;CPMINCORES=100;CPMINCORES1=100;PERFAUTONOMOUS=1;PERFAUTONOMOUSWINDOW=1000;PERFEPP=0;PERFEPP1=0;LATENCYHINTEPP=0;LATENCYHINTEPP1=0;PROCTHROTTLEMIN=5;PROCTHROTTLEMIN1=35;PROCTHROTTLEMAX=100;PROCTHROTTLEMAX1=100;PERFBOOSTPOL=100;PERFBOOSTMODE=2;SYSCOOLPOL=1;IDLEDISABLE=0;SCHEDPOLICY=2;SHORTSCHEDPOLICY=2;ASPM=0
 }
 $values=@{}
 $raw=& powercfg.exe /qh SCHEME_CURRENT|Out-String
 $blocks=$raw -split '(?m)^\s*[^\r\n]*[a-fA-F0-9]{8}-(?:[a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12}[^\r\n]*'
 foreach($block in $blocks){
   if($block -match 'GUID-Alias:\s*(\w+)'){
    $name=$Matches[1];$v=[regex]::Matches($block,'0x([a-fA-F0-9]{8})')
    if($v.Count -ge 2){$values[$name]=@([Convert]::ToInt32($v[$v.Count-2].Groups[1].Value,16),[Convert]::ToInt32($v[$v.Count-1].Groups[1].Value,16))}
   }
 }
 $old.Keys|ForEach-Object {
  $ac='?';$dc='?';if($values.ContainsKey($_)){$ac,$dc=$values[$_]}
  [pscustomobject]@{Parameter=$_;AC=$ac;Battery=$dc;PreviousAC=$old[$_]}
 }|Format-Table|Out-Host
 'Previous timer options disabledynamictick=yes, useplatformclock=Standard, information only.'
 Get-Service DSAService,DSAUpdateService,PresentMonSharedService,SysMain -ErrorAction SilentlyContinue|Format-Table Name,StartType,Status|Out-Host
}
function Save-Setting($s,$restore){
 $key=$s.Key;$name=$s.Name;$b=$s.Backup
 if($restore){
   if(!(Test-Path $b)){return}
   if($s.Flag -eq 'RTD' -and (Get-Value $b Device) -ne $nv[0].PNPDeviceID){throw 'GPU has changed'}
   if($null -eq $s.Old -or $s.Old -ne (Get-Value $b Written)){Write-Warning "Foreign change to $name Remaining";return}
   if((Get-Value $b Present) -eq 1){New-ItemProperty -LiteralPath $key -Name $name -PropertyType $s.Kind -Value (Get-Value $b Original) -Force|Out-Null}
   else{Remove-ItemProperty -LiteralPath $key -Name $name}
   if((Get-Value $key $name) -ne (Get-Value $b Original)){throw "Checking for withdrawal: $name"}
   Remove-Item -LiteralPath $b -Force
   "Reset: $name";return
 }
 if($null -ne $s.Old -and $s.Old -eq $s.Goal){"Already set: $name";return}
 if($s.Flag -eq 'Cache' -and ((Get-PSDrive -Name $env:SystemDrive.TrimEnd(':')).Free -lt 12GB -or $env:CUDA_CACHE_DISABLE -eq '1')){Write-Warning 'Cache omitted: little space or cache explicitly deactivated';return}
 if($s.Flag -eq 'HAGS' -and ($null -eq $s.Old -or [Environment]::OSVersion.Version.Build -lt 19041)){Write-Warning 'HAGS support unconfirmed. Check only in Windows graphics settings.';return}
 if($null -ne $s.Old -and (Get-Item $key).GetValueKind($name).ToString() -ne $s.Kind){throw "Check the data type: $name"}
 if(Test-Path $b){throw "Safety already exists. Check before: $name"}
 if(!(Test-Path $key)){New-Item $key -Force|Out-Null}
 New-Item $b -Force|Out-Null
 New-ItemProperty $b -Name Present -PropertyType DWord -Value ([int]($null -ne $s.Old))|Out-Null
 if($null -ne $s.Old){New-ItemProperty $b -Name Original -PropertyType $s.Kind -Value $s.Old|Out-Null}
 if($s.Flag -eq 'RTD'){New-ItemProperty $b -Name Device -PropertyType String -Value $nv[0].PNPDeviceID|Out-Null}
 New-ItemProperty $b -Name Written -PropertyType $s.Kind -Value $s.Goal|Out-Null
 New-ItemProperty -LiteralPath $key -Name $name -PropertyType $s.Kind -Value $s.Goal -Force|Out-Null
 if((Get-Value $key $name) -ne $s.Goal){throw "Control failed: $name"}
 "Legislation: $name = $($s.Goal)"
}
function Invoke-Settings([string]$Flags,[bool]$RestoreIt){
 if($Flags -notmatch '^[a-zA-Z,]+$'){throw 'Invalid options'}
 if($UnlockerActive){
   if(!$nvkey){throw 'RTD3 requires a uniquely detected NVIDIA GPU.'}
   if($RestoreIt -and $Flags.Split(',') -contains 'RTD'){throw 'RTD3 locked in active profile.'}
   if(!$RestoreIt){$Flags+=',RTD'}
 }
 $chosen=$Flags.Split(',')
 $pending=$false
 $admin=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
 foreach($s in Get-Settings){
  if($s.Flag -notin $chosen -or ($MachineOnly -and !$s.System)){continue}
  if($RestoreIt -and !(Test-Path $s.Backup)){continue}
  if(!$RestoreIt -and $null -ne $s.Old -and $s.Old -eq $s.Goal){"Already set: $($s.Name)";continue}
  if($s.System -and !$admin){$pending=$true;continue}
  Save-Setting $s $RestoreIt
 }
 if($pending){
  if($MachineOnly){throw 'Administrative rights required'}
  $act=if($RestoreIt){'Restore'}else{'Apply'}
  $argsLine='-NoProfile -File "{0}" -Action {1} -Options {2} -MachineOnly' -f $PSCommandPath,$act,$Flags
  $child=Start-Process -FilePath (Get-Process -Id $PID).Path -Verb RunAs -WindowStyle Hidden -ArgumentList $argsLine -Wait -PassThru
  if($child.ExitCode){throw 'System-wide values not fully confirmed. Check status.'}
  Get-Settings|Where-Object System|Format-Table Name,Old,Goal|Out-Host
 }
}
if($Action -eq 'Storage'){Show-Storage;return}
if($Action -eq 'ReTrim'){Start-Retrim;return}
if($Action -eq 'Status'){Show-State;return}
if($Action -eq 'AIConsole'){& "$PSScriptRoot\Workloads.ps1" -Mode AI;return}
if($Action -in 'Apply','Restore'){Invoke-Settings $Options ($Action -eq 'Restore');return}
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$form=New-Object Windows.Forms.Form
$form.Text='Laptop Performance | Windows'
$form.ClientSize=[Drawing.Size]::new(780,765)
$form.AutoScaleMode='Dpi';$form.AutoScroll=$true;$form.StartPosition='CenterScreen'
$form.Font=[Drawing.Font]::new('Segoe UI',10)
$form.BackColor=[Drawing.Color]::FromArgb(13,26,28);$form.ForeColor=[Drawing.Color]::WhiteSmoke
function New-Control($type,$label,$x,$y,$w,$h){
 $c=New-Object ("System.Windows.Forms."+$type);$c.Text=$label;$c.SetBounds($x,$y,$w,$h)
 $form.Controls.Add($c)
 if($type -eq 'Button'){$c.FlatStyle='Flat';$c.BackColor=[Drawing.Color]::FromArgb(32,50,54)}
 if($type -eq 'Label'){$c.ForeColor=[Drawing.Color]::Aquamarine}
 return $c
}
function Show-Failure($e){[Windows.Forms.MessageBox]::Show([string]$e,'Note')|Out-Null}
$title=New-Control Label 'Laptop Performance   /   Windows' 24 15 715 33
$title.Font=[Drawing.Font]::new('Segoe UI',15,[Drawing.FontStyle]::Bold)
$null=New-Control Label 'Energy plan unchanged   ·   ReBAR only check   ·   No automatic starts' 25 53 730 26
$flags=[ordered]@{}
$i=0
foreach($v in @('Game|Windows Game Mode','Window|DX10/11 · Window games','HAGS|GPU-Scheduling (HAGS)','MMCSS|MMCSS · SystemResponsiveness 10','Foreground|Foreground · 0x26','Cache|CUDA-JIT-Cache · Limit 2 GiB','RTD|NVIDIA RTD3 disabled · more idle current','Affinity|CPU sets for sessions')){
 $k,$txt=$v.Split('|')
 $c=New-Control CheckBox $txt (25+365*($i%2)) (87+34*[math]::Floor($i/2)) 363 32
 $c.Checked=$k -ne 'RTD';$flags[$k]=$c;$i++
}
$flags.RTD.Enabled=[bool]$nvkey;$flags.Cache.Enabled=[bool]$nv.Count
$apply=New-Control Button 'Applying selection' 25 233 217 39
$apply.ForeColor=[Drawing.Color]::Black;$apply.BackColor=[Drawing.Color]::Aquamarine
$restore=New-Control Button 'Reset selection' 252 233 236 39
$status=New-Control Button 'Status and ReBAR' 500 233 235 39
$null=New-Control Label 'Power supply session   /   Select the current program, Q terminates the profile' 25 287 730 25
$list=New-Control ComboBox '' 25 319 555 30;$list.DropDownStyle='DropDownList'
$reload=New-Control Button 'Update' 590 315 145 33
function Refresh-List {
 $list.Items.Clear()
 $idSession=(Get-Process -Id $PID).SessionId
 Get-Process|Where-Object {$_.SessionId -eq $idSession -and $_.Id -ne $PID -and $_.Path -and !$_.Path.StartsWith("$env:SystemRoot\",[StringComparison]::OrdinalIgnoreCase)}|Sort-Object Name|ForEach-Object {
   $null=$list.Items.Add(('{0}   |   {1}   |   {2}' -f $_.Id,$_.Name,$_.StartTime.Ticks))
 }
}
$reload.Add_Click({Refresh-List})
function Select-Flags {return (($flags.Keys|Where-Object {$flags[$_].Enabled -and $flags[$_].Checked -and $_ -ne 'Affinity'}) -join ',')}
function Update-Options([bool]$undo){
 try{
  $opts=Select-Flags; if($active.Checked -and !$undo){$opts=($opts+',RTD').Trim(',')}
  if(!$opts){throw 'No permanent settings chosen.'}
  if([Windows.Forms.MessageBox]::Show("Selection: $opts. CPU sets are only valid in one session. HAGS and RTD3 may require a restart?",'Confirm','YesNo') -ne 'Yes'){return}
  $result.Text=(Invoke-Settings $opts $undo|Out-String)+"Ready. Check status. Changes to the cache apply to newly registered applications."
 }catch{Show-Failure $_}
}
$apply.Add_Click({Update-Options $false})
$restore.Add_Click({Update-Options $true})
$status.Add_Click({Start-Process -WindowStyle Normal -FilePath (Get-Process -Id $PID).Path -ArgumentList ('-NoProfile -NoExit -File "{0}" -Action Status' -f $PSCommandPath)})
$i=0
foreach($r in 'Gaming','AI','Mining','Background'){
 $c=New-Control Button $r (25+180*$i) 357 170 38;$c.Tag=$r;$i++
 $c.Add_Click({
  try{
   if($list.SelectedIndex -lt 0){throw 'Please select an ongoing program.'}
   $num,$nm,$ticks=$list.SelectedItem -split '\s+\|\s+'
   $proc=Get-Process -Id ([int]$num)
   if($proc.StartTime.Ticks -ne [long]$ticks){throw 'Changed process. Update list.'}
   $role=$this.Tag
   if([Windows.Forms.MessageBox]::Show("$nm With profile $role start? Only change the priority and, if applicable, CPU sets of the current process/AI will subordinate active local fleet miners in priority.",'Session','YesNo') -ne 'Yes'){return}
   $form.Hide()
   try{Invoke-Session $role ([int]$num) $flags.Affinity.Checked}finally{$form.Show()}
  }catch{Show-Failure $_}
 })
}
$ai=New-Control Button 'AI console' 25 414 180 36
$ai.Add_Click({Start-Process -WindowStyle Normal -FilePath (Get-Process -Id $PID).Path -ArgumentList ('-NoProfile -File "{0}" -Action AIConsole' -f $PSCommandPath)})
$neko=New-Control Button 'NekoDrop · only beacon fix' 215 414 310 36
$neko.Add_Click({Start-Process -WindowStyle Normal -FilePath "$env:SystemRoot\System32\cmd.exe" -WorkingDirectory $PSScriptRoot -ArgumentList '/d /c NekoDrop.cmd'})
$done=New-Control Button 'Close' 535 414 200 36;$done.Add_Click({$form.Close()})
$result=New-Control TextBox '' 25 469 710 170
$result.Multiline=$true;$result.Height=170;$result.ReadOnly=$true;$result.ScrollBars='Vertical'
$result.BackColor=[Drawing.Color]::FromArgb(21,40,43);$result.ForeColor=[Drawing.Color]::WhiteSmoke
$result.Text=((Get-RebarReport) -join [Environment]::NewLine)+[Environment]::NewLine+((Get-Settings|ForEach-Object {"$($_.Name)   Is the: $($_.Old)   Target: $($_.Goal)"}) -join [Environment]::NewLine)
Refresh-List
$active=New-Control CheckBox 'Unlocker already active (Manually specify) · RTD3 off is then mandatory' 25 645 720 33
$active.Enabled=[bool]$nvkey
$active.Add_CheckedChanged({
 if($active.Checked){$active.Tag=$flags.RTD.Checked;$flags.RTD.Checked=$true}
 else{$flags.RTD.Checked=[bool]$active.Tag}
 $flags.RTD.Enabled=(!$active.Checked -and [bool]$nvkey)
 $script:UnlockerActive=$active.Checked
})
$active.Checked=[bool]$UnlockerActive
$null=New-Control Label 'Tools and drivers   /   First check, then specifically change' 25 684 720 25
$tools=New-Control ComboBox '' 25 713 515 36
$tools.DropDownStyle='DropDownList'
$choices=[ordered]@{
 'Status'='Review · NVIDIA, Intel, Nahimic and Block List'
 'Tools'='Search for programmes · PATH only'
 'Build'='Development · Balanced Build Console'
 'BuildFast'='Development · fast build console on the network'
 'Gaming'='Gaming · Measuring instructions and console'
 'Mining'='Mining · CPU Comparison and Console'
 'AI'='KI · llama.cpp and OpenMP console'
 'Nvidia'='NVIDIA · Disable _nvtopps at next startup'
 'UndoNvidia'='NVIDIA · Withdrawal of own amendment'
 'Intel'='Intel · Deactivate three telemetry services'
 'UndoIntel'='Intel · Withdrawal of own changes'
 'Preview'='Nahimic · Complete preview (Admin)'
 'Full'='Nahimic · Remove programs, services and drivers + Locking'
 'Block'='Nahimic · Permanently block hardware IDs'
 'Remove'='Nahimic · Secure, lock and remove drivers'
 'Unblock'='Nahimic · Remove only your own locks'
 'RestoreDrivers'='Nahimic · Re-install secured packages'
}
foreach($label in $choices.Values){$null=$tools.Items.Add($label)}
$tools.SelectedIndex=0
$run=New-Control Button 'Run' 549 706 185 40
$run.Add_Click({
 try{
  $op=@($choices.Keys)[$tools.SelectedIndex]
  $arg='-NoProfile -File "{0}\Workloads.ps1" -Mode {1}' -f $PSScriptRoot,$op
  if($op -eq 'Tools'){$arg=$arg.Replace('-File','-NoExit -File')}
  if($op -notin 'Tools','Build','BuildFast','Gaming','Mining','AI'){
   if($op -notin 'Status','Preview' -and [Windows.Forms.MessageBox]::Show("$($choices[$op])? Audio effects or driver functions may be omitted. Already active retroactive locks also apply to new entries?",'Confirm','YesNo') -ne 'Yes'){return}
   $arg='-NoProfile -NoExit -File "{0}\Extras.ps1" -Action {1}' -f $PSScriptRoot,$op
  }
  Start-Process -FilePath (Get-Process -Id $PID).Path -WindowStyle Normal -ArgumentList $arg
 }catch{Show-Failure $_}
})

$null=New-Control Label 'Windows · optional   /   Apply or Reset selection above' 25 760 728 28
$i=0
foreach($key in $general.Keys){
 $c=New-Control CheckBox $general[$key][0] (25+365*($i%2)) (795+34*[math]::Floor($i/2)) 365 32
 $flags[$key]=$c;$i++
}
$storage=New-Control Button 'Checking SSD and Paths' 25 1040 300 38
$storage.Add_Click({Start-Process -FilePath (Get-Process -Id $PID).Path -WindowStyle Normal -ArgumentList ('-NoProfile -NoExit -File "{0}" -Action Storage' -f $PSCommandPath)})
$trim=New-Control Button 'System-SSD · Unique ReTrim' 340 1040 395 38
$trim.Add_Click({Start-Process -FilePath (Get-Process -Id $PID).Path -WindowStyle Normal -Verb RunAs -ArgumentList ('-NoProfile -NoExit -File "{0}" -Action ReTrim' -f $PSCommandPath)})
$only=New-Control Button 'Select all check marks' 25 1090 315 38
$only.Add_Click({foreach($item in $flags.Values){if($item.Enabled){$item.Checked=$false}}})
$go=New-Control Button 'Apply' 354 1090 175 38
$go.Add_Click({Update-Options $false})
$back=New-Control Button 'Reset' 540 1090 195 38
$back.Add_Click({Update-Options $true})

if($env:LAPTOP_PROFILE_TEST -eq '1'){$form.Add_Shown({$form.Close()})}
$null=$form.ShowDialog()
$form.Dispose()
