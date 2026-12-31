# Inspect one physical stick or list all complete sticks. Does not write to USB.
param([int]$DiskNumber = -1, [switch]$Json, [switch]$Inspect,[switch]$SeparateDisk)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\UsbMedia.ps1"
$media = @(Get-NvMedia -SeparateDisk:$SeparateDisk -WarningAction $(if ($Json) {'SilentlyContinue'} else {'Continue'}))
if ($Json -or $DiskNumber -ne -1) { $media = @(Select-NvMedia $media $DiskNumber) }
if (!$media.Count) { throw 'No complete NVUNLOCK stick found.' }
foreach ($item in $media) {
    $target = Get-NvVentoyTarget $item
    if ($Json) {
        $report = [ordered]@{
            diskNumber = $item.Number; p1Letter = $item.Ventoy[0].ToString()
            nvLetter = $item.Nv[0].ToString(); target = $target.Path; guid = $target.Guid
        }
        if ($Inspect) {
            $disk = Get-Disk -Number $item.Number -ErrorAction Stop
            $report.readOnly = [bool]$disk.IsReadOnly
            $report.problems = @()
            try { $report.problems = @(Get-NvBootProblems $item -SkipLog) }
            catch { $report.problems = @('NVUNLOCK configuration unavailable.') }
            $logPath = Join-Path $item.Nv 'loader.log'
            $report.fallback = $null
            try {
                if (Test-Path -LiteralPath $logPath -PathType Leaf) {
                    $report.fallback = [bool](Select-String -LiteralPath $logPath -SimpleMatch 'pinned target not found' -Quiet)
                }
            } catch { $report.fallback = $null }
        }
        [pscustomobject]$report | ConvertTo-Json -Compress
        continue
    }
    Write-Host "Disk $($item.Number)  P1 $($item.Ventoy)  P2 VTOYEFI $($target.Path)  P3 $($item.Nv)"
    $problems = @(Get-NvBootProblems $item)
    foreach ($problem in $problems) { Write-Warning $problem }
    if (!$problems.Count) { Write-Host 'Media configuration matches layout. Boot not verified.' }
}
