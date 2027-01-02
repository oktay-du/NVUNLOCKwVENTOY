# All layout inputs and service controls are in-memory fixtures.
$ErrorActionPreference='Stop'
. "$PSScriptRoot\MediaMaintenance.ps1"
function Expect-Rejection([scriptblock]$Run) {
    $rejected=$false
    try { &$Run |Out-Null } catch { $rejected=$true }
    if (!$rejected) {throw "Unsafe plan accepted: $Run"}
}
$d=@{Number=5;UniqueId='test';BusType='USB';PartitionStyle='GPT';HealthStatus='Healthy';Size=32GB;LogicalSectorSize=512}
$p=@{DiskNumber=5;PartitionNumber=1;Offset=1MB;Size=32GB-2MB;Guid=[guid]::NewGuid()
     GptType='ebd0a0a2-b9e5-4433-87c0-68b6b72699c7';DriveLetter='X'}
$v=@{FileSystem='NTFS';FileSystemLabel='Example';DriveLetter='X';HealthStatus='Healthy';SizeRemaining=3GB}
$small=$d.Clone();$small.Size=2GB
$smallP=$p.Clone();$smallP.Size=2GB-2MB
$smallV=$v.Clone();$smallV.SizeRemaining=1600MB
Expect-Rejection {Get-NvKeepLayout $small $smallP $smallV 512MB 256MB}
$mini=Get-NvKeepLayout $small $smallP $smallV 512MB 256MB $false $true
if ($mini.SizeAfter -lt 512MB -or $mini.Shrink -ne 545MB) {throw 'Minimal preservation plan'}
$plan=Get-NvKeepLayout $d $p $v 6GB 512MB
if ($plan.Shrink -ne 545MB -or $plan.SizeBefore-$plan.SizeAfter -ne 545MB -or $plan.Offset -ne 1MB) {throw 'Size error'}
Expect-Rejection {Get-NvKeepLayout $d $p $v 32GB 0}
Expect-Rejection {Get-NvKeepLayout $d $p $v 6GB 3GB}
Expect-Rejection {Get-NvKeepLayout $d @($p,$p) $v 6GB 0}
foreach ($field in 'IsBoot','IsReadOnly','IsSystem','IsOffline') {
    $alt=$d.Clone();$alt[$field]=$true
    Expect-Rejection {Get-NvKeepLayout $alt $p $v 6GB 0}
}
$alt=$d.Clone();$alt.BusType='NVMe'
Expect-Rejection {Get-NvKeepLayout $alt $p $v 6GB 0}
if (!(Get-NvKeepLayout $alt $p $v 6GB 0 $true)) {throw 'Secondary disk unavailable'}
$alt.IsSystem=$true
Expect-Rejection {Get-NvKeepLayout $alt $p $v 6GB 0 $true}
$v.FileSystem='exFAT'
Expect-Rejection {Get-NvKeepLayout $d $p $v 6GB 0}
$p.Size=31GB
if ((Get-NvKeepLayout $d $p $v 0 0).Shrink -ne 0) {throw 'Unexpected shrink'}
$p.Offset=2MB
Expect-Rejection {Get-NvKeepLayout $d $p $v 0 0}
$p.Offset=1MB
$v.FileSystemLabel='VTOYEFI'
Expect-Rejection {Get-NvKeepLayout $d $p $v 0 0}
# No service command below targets a real service.
$script:log=@()
$script:stub=[pscustomobject]@{Status='Running'}
$script:stub|Add-Member ScriptMethod WaitForStatus {param($status,$timeout) if($status -ne $this.Status){throw 'Status mismatch'}}
function Get-Service { $script:stub }
function Start-Service { $script:log+='start'; $script:stub.Status='Running' }
function Stop-Service { $script:log+='stop'; $script:stub.Status='Stopped' }
function Get-Process {}
function Start-Process { $script:log+='launch' }
$state=@{ServiceRunning=$true;App='test';Processes=@([pscustomobject]@{HasExited=$true});Stopped=$false;Closed=$false}
try { Suspend-NvParagon $state; throw 'disk unavailable' } catch {if ($_.Exception.Message -ne 'disk unavailable'){throw}}
finally { Restore-NvParagon $state }
if (($script:log -join ',') -ne 'stop,start,launch') {throw 'Paragon restoration failed'}
$script:log=@()
$state=@{ServiceRunning=$false;Processes=@();Stopped=$false;Closed=$false}
Suspend-NvParagon $state
Restore-NvParagon $state
if ($script:log.Count -ne 0) {throw 'Unexpected service change'}
Write-Host 'Layout and service fixtures OK'
