param([string]$Letter='',[int]$DiskNumber=-1,[double]$NtfsGib=0,[switch]$Ntfs,[string]$GpuFamily='40',[string]$ProfileLetter='E',
      [string]$AppDir=$PSScriptRoot,[string]$ExpectedId,[long]$ExpectedSize,[string]$ExpectedUsbLayout,
      [switch]$RecreateConfirmed,[switch]$RequireEmpty,[switch]$PreserveConfirmed,[switch]$PauseParagon,[switch]$PlanOnly,[switch]$Minimal,[switch]$SeparateDisk,
      [long]$NeedBytes,[string]$ExpectedPartition,[long]$ExpectedPartSize,[long]$ExpectedAfter)
. "$PSScriptRoot\UsbMedia.ps1"
. "$PSScriptRoot\MediaMaintenance.ps1"
if ($Minimal -and ($SeparateDisk -or $Ntfs)) {throw 'Minimal setup requires removable media and no DATA partition.'}
$minimumP1 = if ($Minimal) {512MB} else {6GB}
if ($PlanOnly) {
    $ErrorActionPreference='Stop'
    [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
    Read-NvKeepLayout $DiskNumber $ExpectedId $ExpectedSize $NeedBytes $SeparateDisk.IsPresent $Minimal.IsPresent | ConvertTo-Json -Compress
    exit 0
}
if ($PreserveConfirmed.IsPresent -eq $RecreateConfirmed.IsPresent) {throw 'Select exactly one installation mode.'}
if ($PreserveConfirmed -and ($Ntfs -or !$ExpectedPartition -or !$ExpectedPartSize -or !$ExpectedAfter -or !$Letter)) {
    throw 'Missing preservation plan or conflicting options.'
}
function Get-ConfirmedLayout {
    $check=Read-NvKeepLayout $DiskNumber $ExpectedId $ExpectedSize $NeedBytes $SeparateDisk.IsPresent $Minimal.IsPresent
    if ($check.Guid -ne $ExpectedPartition -or $check.SizeBefore -ne $ExpectedPartSize -or
        $check.SizeAfter -ne $ExpectedAfter -or $check.Letter -ne $Letter.TrimEnd(':')) {
        throw 'Partition or resize plan changed after confirmation.'
    }
    $check
}
function Assert-NvReviewedUsb {
    if (!$ExpectedUsbLayout) {return}
    $d=Get-Disk -Number $DiskNumber -ErrorAction Stop
    $parts=@(Get-Partition -DiskNumber $DiskNumber -ErrorAction SilentlyContinue | Sort-Object PartitionNumber)
    $key=[string]$d.PartitionStyle
    foreach($p in $parts){ $key+="_$($p.PartitionNumber)-$($p.Offset)-$($p.Size)" }
    if (!$RecreateConfirmed -or $SeparateDisk -or $d.BusType -ne 'USB' -or
        $d.IsOffline -or $d.IsReadOnly -or $d.IsClustered -or $d.IsSystem -or $d.IsBoot -or
        $d.UniqueId -ne $ExpectedId -or $d.Size -ne $ExpectedSize -or $d.HealthStatus -ne 'Healthy' -or
        $d.NumberOfPartitions -ne $parts.Count -or $key -cne $ExpectedUsbLayout -or
        $parts.IsBoot -contains $true -or $parts.IsSystem -contains $true -or
        $DiskNumber -eq (Get-Partition -DriveLetter $env:SystemDrive[0] -ErrorAction Stop).DiskNumber -or
        @(Get-Disk | Where-Object UniqueId -eq $ExpectedId).Count -ne 1) {
        throw 'The reviewed USB layout or device changed. No installation started.'
    }
}
function Assert-NvBlank {
    if (!$RequireEmpty) {return}
    $targetDisk=Get-Disk -Number $DiskNumber -ErrorAction Stop
    if (!$RecreateConfirmed -or $targetDisk.PartitionStyle -notin 'RAW','GPT' -or
        $targetDisk.NumberOfPartitions -ne 0 -or $targetDisk.IsClustered -or
        $targetDisk.HealthStatus -ne 'Healthy' -or
        @(Get-Partition -DiskNumber $DiskNumber -ErrorAction SilentlyContinue).Count -or
        $DiskNumber -eq (Get-Partition -DriveLetter $env:SystemDrive[0] -ErrorAction Stop).DiskNumber -or
        @(Get-Disk | Where-Object UniqueId -eq $ExpectedId).Count -ne 1) {
        throw 'Headless initialization requires a unique empty non-system disk.'
    }
}
function Assert-NvDisk {
    $current = Get-Disk -Number $DiskNumber -ErrorAction Stop
    if ($SeparateDisk) {Assert-NvSeparate $current}
    if ($current.IsOffline -or $current.IsReadOnly -or !$ExpectedId.Trim() -or $current.UniqueId -ne $ExpectedId -or $current.Size -ne $ExpectedSize -or
        $current.IsSystem -or $current.IsBoot -or (!$SeparateDisk -and $current.BusType -notin 'USB','SD','MMC')) {
        throw 'The confirmed USB identity is missing or changed. Operation cancelled.'
    }
}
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
# Standard procedure: Ventoy is always installed (No recruitment,
# No need for a prepared stick). Exception to Studio: is the
# Drive already contains VTOYEFI and NVUNLOCK.
# Mode 'Mods update' If you choose, this script is not called.
$ErrorActionPreference='Stop'
$logFile=Join-Path $AppDir 'create-usb.log';try{Start-Transcript -Path $logFile -Force|Out-Null}catch{}
$admin=([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if(-not $admin){throw 'Start Studio as administrator to confirm the USB device.'}
$lock=$null
$work=$null
$paragon=$null
try{
 if($DiskNumber -ge 0){$disk=Get-Disk -Number $DiskNumber}
 elseif($Letter){$disk=Get-Disk -Number (Get-Partition -DriveLetter $Letter.TrimEnd(':')).DiskNumber}
 else{throw 'DiskNumber or Letter required.'}
 $DiskNumber=$disk.Number
 Assert-NvDisk
 Assert-NvBlank
 if($disk.IsSystem -or $disk.IsBoot){throw 'System-/Boot disk is never formatted.'}
 if(!$SeparateDisk -and $disk.BusType -notin 'USB','SD','MMC'){throw "Only USB/SD allowed, BusType=$($disk.BusType)"}
 if ($PreserveConfirmed) {
    $plan=Get-ConfirmedLayout
 } else {
    $reserveMB=Get-NvReserve $disk.Size $Ntfs.IsPresent $NtfsGib $Minimal.IsPresent
 }
 if ($Letter -and $Letter -notmatch '^[A-Za-z]:?$') { throw 'Invalid drive letter' }
 $lock = [IO.File]::Open((Join-Path $AppDir 'create-usb.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
 $work = Join-Path $AppDir ('stage-' + [guid]::NewGuid().ToString('N'))
 [void](New-Item -ItemType Directory -Path $work)
 $cache=Join-Path $AppDir 'VentoyInstaller';New-Item -ItemType Directory -Force $cache|Out-Null
 # Ventoy package: Ventoy2Disk.exe (x86) is in the main folder, which
 # Ventoy requires moving the x64 or ARM binaries from altexe
 # Main folders are copied ("copy them to the upper directory").
 # Launching from altexe prevents Ventoy from finding its files (ventoy\, boot\)
 # does not, ends with Exit 1 and writes NO cli_log.txt.
 # A recursive search could select altexe\Ventoy2Disk_X64.exe
 # First, WorkingDirectory was altexe, log was searched there.
 function Find-VentoyMain{
   Get-ChildItem $cache -Recurse -Filter 'Ventoy2Disk.exe' -ErrorAction SilentlyContinue|
     Where-Object{$_.DirectoryName -notmatch '\\altexe$'}|
     Sort-Object DirectoryName -Descending|Select-Object -First 1
 }
 $zip=Join-Path $cache 'ventoy-1.1.19-windows.zip'
 if (!(Test-Path -LiteralPath $zip)) {
   Invoke-WebRequest 'https://github.com/ventoy/Ventoy/releases/download/v1.1.19/ventoy-1.1.19-windows.zip' -OutFile $zip
 }
 if ((Get-FileHash -LiteralPath $zip).Hash -ne '08c5b2ffabcb81da89eb24fc3607842cb58ada3ee67579f16682208aef685b00') { throw 'Ventoy archive digest mismatch.' }
 $cache=Join-Path $work 'ventoy'
 Expand-Archive -LiteralPath $zip -DestinationPath $cache
 $mainExe=Find-VentoyMain
 if (!$mainExe) {throw 'Missing Ventoy executable.'}
 if ((Get-FileHash -LiteralPath $mainExe.FullName).Hash -ne 'aa194a077ff8b57db01ce51cf492201f708e66d89535e80df2748eb13f86b951') { throw 'Expected Ventoy 1.1.19. Unverified installer refused.' }
 $ventoyDir=$mainExe.DirectoryName
 $exe=$mainExe
 if([Environment]::Is64BitOperatingSystem){
   $x64src=Join-Path $ventoyDir 'altexe\Ventoy2Disk_X64.exe'
   $x64dst=Join-Path $ventoyDir 'Ventoy2Disk_X64.exe'
   if(Test-Path $x64src){Copy-Item $x64src $x64dst -Force;$exe=Get-Item $x64dst;Write-Host "Ventoy X64 copied from altexe into main folder (Duty according to Ventoy): $x64dst"}
   elseif(Test-Path $x64dst){$exe=Get-Item $x64dst}
 }
 if ($exe.Name -eq 'Ventoy2Disk_X64.exe' -and (Get-FileHash -LiteralPath $exe.FullName).Hash -ne 'c459f07605e3e727cbaa7829d3118db6a03f035647ec0e6d7aa470ce46497288') { throw 'Ventoy x64 digest mismatch.' }
 Write-Host "Ventoy-EXE: $($exe.FullName) | Working directory: $ventoyDir"
 # Prepare and verify both layouts locally before touching the device.
 $rcCache=Join-Path $AppDir 'UnlockerInstaller'
 [void](New-Item -ItemType Directory -Force -Path $rcCache)
 $zip=Join-Path $rcCache 'nv-uefi-unlocker-v2.3.0-rc7.zip'
 $releaseUrl='https://github.com/physicsdolphin/nv-uefi-unlocker/releases/download/v2.3.0-rc7'
 if (!(Test-Path -LiteralPath $zip)) {Invoke-WebRequest "$releaseUrl/nv-uefi-unlocker-v2.3.0-rc7.zip" -OutFile $zip}
 if ((Get-FileHash -LiteralPath $zip).Hash -ne '679641cc7588193a4f94a2cd80376ba98eb647175a001bbf61603a84e44ecc5f') {throw 'Invalid rc7 archive digest.'}
 Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $work 'rc7')
 $maker=Get-ChildItem (Join-Path $work 'rc7') -Recurse -Filter 'make-usbroot.ps1' | Select-Object -First 1
 if ((Get-FileHash -LiteralPath $maker.FullName).Hash -ne 'f16437dc3e75608b4d90ef53717cbe7bba30b6403efd2364e8493a999448431c') {throw 'Invalid rc7 maker digest.'}
 $ssPath=Join-Path $rcCache 'ssdiag-x86_64-windows-0.9.14.exe'
 $ssUrl='https://github.com/physicsdolphin/nv-uefi-unlocker/releases/download/v2.3.0-rc7/ssdiag-x86_64-windows-0.9.14.exe'
 if (!(Test-Path -LiteralPath $ssPath)) {Invoke-WebRequest $ssUrl -OutFile $ssPath}
 if ((Get-FileHash -LiteralPath $ssPath).Hash -ne '28173cceedc35a68b2794d0096aad07b82b058e2dc90e999d8de49c0429a7c0c') {throw 'Invalid diagnostic executable.'}
 $stage=Join-Path $work 'layout'
 Write-Host 'PROGRESS 10 Preparing files locally'
 Push-Location -LiteralPath $work
 try {
   & $script:PwshExe -NoProfile -NonInteractive -File $maker.FullName -Family $GpuFamily -Out $stage -UtilsSource local -NoInstallPrompt -NoMarkerPrompt -AutoRun 0 -ChainTarget off
   if ($LASTEXITCODE -ne 0) {throw 'Layout creation failed before formatting.'}
 } finally {Pop-Location}
 $efi=Join-Path $stage 'EFI\BOOT\BOOTX64.EFI'
 $bins=@(Get-ChildItem -LiteralPath $stage -File -Filter '*.bin')
 $payloadBytes=($bins|Measure-Object -Property Length -Sum).Sum
 if (!$bins.Count -or (Get-FileHash -LiteralPath $efi).Hash -ne 'c1530ce3368bf8eaeed102b04a52ae08f01097d2f79943904ad3bbeed1af3f47' -or
     ($payloadBytes+(Get-Item $efi).Length+(Get-Item $ssPath).Length) -gt 500MB) {throw 'Invalid layout size.'}
 foreach($file in $bins) {if (!$file.Length -or $file.Name -notmatch '^[\w.-]+\.bin$') {throw 'Invalid payload.'}}
 # DO NOT copy back the old boot files. Studio commits both final configs after readback.
 if ($PreserveConfirmed) {
    $plan=Get-ConfirmedLayout
    $rootPath=$plan.Letter + ':\'
    Write-Host 'PROGRESS 15 SHA-256 of all existing files read.'
    $before=Get-NvDataManifest $rootPath @($bins.Name)
 }
 if ($PauseParagon) {
    $paragon=Get-NvParagonState
    Suspend-NvParagon $paragon
 }
 Assert-NvDisk
 if ($PreserveConfirmed) {
    $plan=Get-ConfirmedLayout
    if ($plan.Shrink -gt 0) {
       Write-Host 'PROGRESS 23 Windows shrinks NTFS from the end. Do not disconnect the drive.'
       $original=Get-Partition -DiskNumber $DiskNumber -PartitionNumber 1 -ErrorAction Stop
       if ($original.Guid -ne $plan.Guid -or $original.Size -ne $plan.SizeBefore) {throw 'P1 changed.'}
       Resize-Partition -InputObject $original -Size $plan.SizeAfter -Confirm:$false -ErrorAction Stop
       Update-HostStorageCache -ErrorAction Stop
    }
    Assert-NvDisk
    Assert-NvKeptPartition $plan
    Write-Host 'PROGRESS 25 Ventoy only in open area (NonDest)'
    $vargs=@('VTOYCLI','/I',"/PhyDrive:$($disk.Number)",'/NonDest','/GPT','/NOSB')
 } else {
    Write-Host 'PROGRESS 25 Delete all partitions, Ventoy in Fast mode (QuickFormat), No slow full format.'
    $vargs=@('VTOYCLI','/I',"/PhyDrive:$($disk.Number)",'/GPT','/FS:EXFAT','/NOSB',"/R:$reserveMB")
 }
 $log=Join-Path $ventoyDir 'cli_log.txt'
 $done=Join-Path $ventoyDir 'cli_done.txt'
 if (Test-Path -LiteralPath $done) { throw 'Unexpected installer result in fresh workspace.' }
 Assert-NvDisk
 if ($PreserveConfirmed) {
    if ('/NonDest' -notin $vargs -or @(Get-Partition -DiskNumber $DiskNumber).Count -ne 1) {throw 'Invalid NonDest request.'}
    Assert-NvKeptPartition $plan
 }
 if ($SeparateDisk) {
    Assert-NvSeparate (Get-Disk -Number $DiskNumber) -Empty:$RecreateConfirmed
    $vargs+='/NoUSBCheck'
    Assert-NvDisk
 }
 Assert-NvBlank
 Assert-NvReviewedUsb
 $vp=Start-Process -FilePath $exe.FullName -ArgumentList $vargs -WorkingDirectory $ventoyDir -Wait -PassThru
 $code=if (Test-Path -LiteralPath $done) { (Get-Content -LiteralPath $done -Raw).Trim() } else { 'missing' }
 if ($code -ne '0' -or $vp.ExitCode -ne 0) {
    if (Test-Path $log) {Get-Content $log -Tail 12 | Out-Host}
    throw "Ventoy failed ($code, process $($vp.ExitCode)). No automatic retry. Check the drive."
 }
 # cli_percent.txt is informational. Poll for enumeration only.
 for ($i=0;$i -lt 20;$i++) {
    Update-HostStorageCache -ErrorAction SilentlyContinue
    $parts=@(Get-Partition -DiskNumber $disk.Number -ErrorAction SilentlyContinue | Sort-Object Offset)
    if ($parts.Count -eq 2 -and ($parts[1]|Get-Volume -ErrorAction SilentlyContinue).FileSystemLabel -eq 'VTOYEFI') {break}
    Start-Sleep -Milliseconds 500
 }
 Assert-NvDisk
 $disk=Get-Disk -Number $DiskNumber
 $p1=$parts[0]
 $v1=$p1|Get-Volume
 $v2=$parts[1]|Get-Volume
 if ($parts.Count -ne 2 -or $disk.PartitionStyle -ne 'GPT' -or $p1.PartitionNumber -ne 1 -or
     $parts[1].PartitionNumber -ne 2 -or (!$PreserveConfirmed -and ($v1.FileSystemLabel -ne 'Ventoy' -or $v1.FileSystem -ne 'exFAT')) -or
     $v2.FileSystemLabel -ne 'VTOYEFI' -or $p1.Size -lt $minimumP1 -or $disk.LargestFreeExtent -lt 512MB) {
    throw 'Unexpected partition layout after Ventoy.'
 }
 if ($PreserveConfirmed) {
    Assert-NvKeptPartition $plan
    if ($parts[1].Offset -ne $plan.Offset+$plan.SizeAfter -or $parts[1].Size -ne 32MB) {throw 'Unexpected VTOYEFI position.'}
 }
 if(-not $p1.DriveLetter){
   if($Letter -and -not (Get-Partition -DriveLetter $Letter.TrimEnd(':') -ErrorAction SilentlyContinue)){Set-Partition -DiskNumber $disk.Number -PartitionNumber $p1.PartitionNumber -NewDriveLetter $Letter.TrimEnd(':')}
   else{Add-PartitionAccessPath -DiskNumber $disk.Number -PartitionNumber $p1.PartitionNumber -AssignDriveLetter}
   $p1=Get-Partition -DiskNumber $disk.Number -PartitionNumber $p1.PartitionNumber
 }
 $letter=$p1.DriveLetter
 Assert-NvDisk
 $c=New-Partition -DiskNumber $disk.Number -Size 512MB -AssignDriveLetter
 Assert-NvDisk
 if ($c.DiskNumber -ne $DiskNumber -or $c.PartitionNumber -ne 3 -or $c.Offset -lt ($parts[1].Offset+$parts[1].Size)) {throw 'Wrong P3.'}
 Format-Volume -Partition $c -FileSystem FAT32 -NewFileSystemLabel 'NVUNLOCK' -Confirm:$false | Out-Null
 if ($Ntfs) {
    Assert-NvDisk
    $d=New-Partition -DiskNumber $disk.Number -UseMaximumSize -AssignDriveLetter
    Assert-NvDisk
    if ($d.DiskNumber -ne $DiskNumber -or $d.PartitionNumber -ne 4 -or $d.Offset -lt ($c.Offset+$c.Size)) {throw 'Wrong P4.'}
    Format-Volume -Partition $d -FileSystem NTFS -NewFileSystemLabel 'DATA' -Confirm:$false | Out-Null
 }
 Assert-NvDisk
 $order=@(Get-Partition -DiskNumber $disk.Number | Sort-Object Offset | ForEach-Object {($_|Get-Volume).FileSystemLabel})
 $expected=if ($PreserveConfirmed) { $plan.Label + ',VTOYEFI,NVUNLOCK' } elseif ($Ntfs) {'Ventoy,VTOYEFI,NVUNLOCK,DATA'} else {'Ventoy,VTOYEFI,NVUNLOCK'}
 if (($order -join ',') -ne $expected) {throw "Partitions Order Wrong: $order"}
 Write-Host 'PROGRESS 55 Partition order OK: P1 Data -> P2 VTOYEFI -> P3 NVUNLOCK FAT32'
 $media=Select-NvMedia @(Get-NvMedia -SeparateDisk:$SeparateDisk) $disk.Number
 $ventoyTarget=Get-NvVentoyTarget $media
 if ($media.Nv -ne "$($c.DriveLetter):\" -or $media.Ventoy -ne "$($letter):\") { throw 'USB partition mismatch.' }
 function Copy-NvVerified($source,$root,$relative,$part) {
    Assert-NvDisk
    if ((Get-Partition -DiskNumber $DiskNumber -PartitionNumber $part).DriveLetter -ne $root[0]) {throw 'Drive changed.'}
    $dest=Join-Path $root $relative
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))
    [IO.File]::Copy($source,$dest,$false)
    if ((Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $dest).Hash) {throw "Copy verification failed: $relative"}
 }
 foreach ($part in 1,3) {
    $root=if ($part -eq 1) {$media.Ventoy} else {$media.Nv}
    if (!$Minimal -or $part -eq 3) {Copy-NvVerified $ssPath $root 'ssdiag.exe' $part}
    if ($part -eq 3) {
       Copy-NvVerified $efi $root 'EFI\NVUNLOCK\BOOTX64.EFI' $part
       foreach ($file in $bins) {Copy-NvVerified $file.FullName $root $file.Name $part}
    }
 }
 $folders = if ($Minimal) {@('ventoy','YUMI')} else {@('ventoy','ISO','YUMI','Programs','Scripts','Profiles','Drivers','Updates')}
 foreach ($name in $folders) {
    [void][IO.Directory]::CreateDirectory((Join-Path $media.Ventoy $name))
 }
 Assert-NvDisk
 if ($PreserveConfirmed) {
    Assert-NvKeptPartition $plan
    Write-Host 'PROGRESS 65 Compare data with SHA-256'
    Test-NvDataManifest $rootPath $before
    Write-Host "Tested entries: $($before.Count)"
 }
 @{guid=$ventoyTarget.Guid;p1Letter=[string]$letter;nvLetter=[string]$c.DriveLetter;diskNumber=$disk.Number;family=$GpuFamily;profile=$ProfileLetter;bins=@($bins|ForEach-Object Name)}|ConvertTo-Json|Set-Content -LiteralPath (Join-Path $AppDir 'create-usb-result.json') -Encoding utf8
 Write-Host 'PROGRESS 70 Ventoy+NVUNLOCK ready to copy files'
 Write-Host "Done: ${letter}: P1 $($v1.FileSystem), P2 VTOYEFI, P3 NVUNLOCK FAT32 512MiB with rc7 layout$(if($Ntfs){', P4 DATA NTFS'}else{''})"
}catch{Write-Host "ERROR: $_" -ForegroundColor Red;try{Stop-Transcript|Out-Null}catch{};exit 1}
finally {
 if ($paragon) {
   try { Restore-NvParagon $paragon }
   catch { Write-Host "ERROR: $_"; $restoreError=$_ }
 }
 if ($lock) {$lock.Dispose()}
 if ($work -and (Test-Path -LiteralPath $work)) {
   $resolved = (Resolve-Path -LiteralPath $work).Path
   if ((Split-Path $resolved -Parent) -eq (Resolve-Path -LiteralPath $AppDir).Path -and
       (Split-Path $resolved -Leaf) -match '^stage-[0-9a-f]{32}$') {
     Remove-Item -LiteralPath $resolved -Force -Recurse -ErrorAction SilentlyContinue
   }
 }
 if ($restoreError) {throw $restoreError}
}
try{Stop-Transcript|Out-Null}catch{}
Write-Host 'PROGRESS 70 Layout ready, window closes itself.'
exit 0
