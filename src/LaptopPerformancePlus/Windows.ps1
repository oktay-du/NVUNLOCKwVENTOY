$general=[ordered]@{
 LongPaths=@('Activate long Windows paths','HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem','LongPathsEnabled',1,'DWord')
 Extensions=@('Show file endings','HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced','HideFileExt',0,'DWord')
 HiddenFiles=@('Show hidden files','HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced','Hidden',1,'DWord')
 ThisPC=@('Explorer starts with this PC','HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced','LaunchTo',1,'DWord')
 Shake=@('Disable window shaking','HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced','DisallowShaking',1,'DWord')
 Glass=@('Transparency effects','HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize','EnableTransparency',0,'DWord')
 MenuDelay=@('Menu delay to 150 ms','HKCU:\Control Panel\Desktop','MenuShowDelay','150','String')
 Mouse=@('Mouse acceleration','HKCU:\Control Panel\Mouse','MouseSpeed','0','String')
 Preview=@('Explorer preview handler from','HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced','ShowPreviewHandlers',0,'DWord')
 Tips=@('Explorer Provider Notice from','HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced','ShowSyncProviderNotifications',0,'DWord')
 Ads=@('Windows Advertising ID from','HKCU:\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo','Enabled',0,'DWord')
 NoRecent=@('Hide recently used files','HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer','ShowRecent',0,'DWord')
 NoFrequent=@('Hide Frequent Folders','HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer','ShowFrequent',0,'DWord')
 Separate=@('Run Explorer window separately','HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced','SeparateProcess',1,'DWord')
}
function Show-Storage {
 "Windows LongPathsEnabled = $(Get-Value $general.LongPaths[1] LongPathsEnabled)"
 'Long paths also require support of the respective application.'
 $git=Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue|Select-Object -First 1
 if($git -and $git.Source -match '\\Git\\(cmd|bin)\\git\.exe$|\\scoop\\shims\\git.exe$'){
  $value=& $git.Source config --global --get core.longpaths
  if($LASTEXITCODE -eq 0){"Git core.longpaths (global): $value"}else{'Git core.longpaths globally not read.'}
 }
 'TRIM: DisableDeleteNotify = 0 Meanings allowed.'
 & "$env:SystemRoot\System32\fsutil.exe" behavior query DisableDeleteNotify
 if($LASTEXITCODE){Write-Warning 'TRIM status not available'}
 'NTFS Last Access (only display)'
 & "$env:SystemRoot\System32\fsutil.exe" behavior query DisableLastAccess
 Get-ScheduledTask -TaskName ScheduledDefrag -ErrorAction SilentlyContinue|Format-Table TaskName,State
 Get-Volume|Where-Object {$_.DriveType -eq 'Fixed' -and $_.DriveLetter}|Format-Table DriveLetter,FileSystem,HealthStatus,@{n='Free GiB';e={[math]::Round($_.SizeRemaining/1GB,1)}}
 foreach($disk in Get-PhysicalDisk){
  "Disk $($disk.DeviceId): $($disk.MediaType) / $($disk.HealthStatus)"
  try{
   $c=Get-StorageReliabilityCounter -PhysicalDisk $disk -ErrorAction Stop
   if($null -eq $c){throw 'No data'}
   $c|Format-List Temperature,Wear,PowerOnHours,ReadErrorsUncorrected,WriteErrorsUncorrected
  }catch{'No detail values from the driver or no reading rights.'}
 }
 'Empty sensor values are unknown. No complete SMART self-test.'
}
function Start-Retrim {
 $letter=$env:SystemDrive.TrimEnd(':')
 $disk=@(Get-Partition -DriveLetter $letter|Get-Disk)
 $physical=@(Get-PhysicalDisk|Where-Object {$_.DeviceId -eq $disk[0].Number -and $_.UniqueId -and $_.UniqueId -eq $disk[0].UniqueId})
 if($disk.Count -ne 1 -or $physical.Count -ne 1 -or $physical[0].MediaType -ne 'SSD' -or $physical[0].HealthStatus -ne 'Healthy' -or $disk[0].BusType -notin 'NVMe','SATA','ATA'){throw 'No clearly assigned healthy internal SSD.'}
 if(![LaptopCpu]::AC()){throw 'Power supply only'}
 if((Read-Host "One-time retrim on $letter without defragmentation. Enter TRIM") -ceq 'TRIM'){
  Optimize-Volume -DriveLetter $letter -ReTrim -Verbose -ErrorAction Stop
 }
}
