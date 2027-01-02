# Synthetic inventory, no storage cmdlets or real media.
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\UsbMedia.ps1"
function Part($disk,$number,$label,$root) {
    [pscustomobject]@{Disk=$disk; Number=$number; Label=$label; Root=$root}
}
$parts = @(
    Part 1 1 Ventoy 'D:\'
    Part 2 3 NVUNLOCK 'K:\'
    Part 1 2 VTOYEFI ''
    Part 2 2 VTOYEFI ''
    Part 2 1 Ventoy 'G:\'
    Part 1 3 NVUNLOCK 'E:\'
)
$both = @(Resolve-NvMedia $parts 1; Resolve-NvMedia $parts 2)
if ($both.Count -ne 2 -or $both[0].Nv -ne 'E:\' -or $both[1].Ventoy -ne 'G:\') { throw 'Mixed disks' }
if ((Select-NvMedia $both 2).Nv -ne 'K:\') { throw 'Wrong selection' }
$blocked = $false
try { Select-NvMedia $both } catch { $blocked = $true }
if (!$blocked) { throw 'Ambiguous disk accepted' }
if (Resolve-NvMedia $parts[0..4] 1) { throw 'Incomplete disk accepted' }
if (Resolve-NvMedia ($parts + $parts[0]) 1) { throw 'Duplicate label accepted' }
if ($IsWindows) {
    $dir = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
    $boot = Join-Path $dir 'EFI\BOOT'
    [void][IO.Directory]::CreateDirectory($boot)
    $file = Join-Path $boot 'BOOTX64.EFI'
    $ini = Join-Path $dir 'tx.ini'
    try {
        [IO.File]::WriteAllText($file, 'fixture')
        $media = @{ Nv=$dir; EfiRoot=$dir; EfiGuid=[guid]::NewGuid() }
        $target = Get-NvVentoyTarget $media
        if ($target.Path -ne '\EFI\BOOT\BOOTX64.EFI') { throw 'Wrong EFI loader' }
        [IO.File]::WriteAllText($ini, "chain_target = \EFI\BOOT\grubx64.efi")
        if (@(Get-NvBootProblems $media).Count -ne 2) { throw 'Missed missing path or GUID' }
        [IO.File]::WriteAllLines($ini, @("chain_target = $($target.Path)", "chain_target_disk = $($target.Guid)"))
        if (@(Get-NvBootProblems $media).Count) { throw 'Valid binding refused' }
    } finally {
        [IO.File]::Delete($ini)
        [IO.File]::Delete($file)
        [IO.Directory]::Delete($boot)
        [IO.Directory]::Delete((Join-Path $dir 'EFI'))
        [IO.Directory]::Delete($dir)
    }
}

if ((Get-NvReserve 64GB $false 0) -ne 514) {throw "Invalid P3"}
if ((Get-NvReserve 64GB $true 3) -ne 3586) {throw "Invalid P4"}
if ((Get-NvReserve 64GB $true 0) -ne 59356) {throw "Invalid remainder"}
if ((Get-NvReserve 1062MB $false 0 $true) -ne 514) {throw 'Minimal boundary'}
foreach ($case in @(@((1062MB-1),$false,$true),@((6694MB-1),$false,$false),@(6757MB,$true,$false),@(8GB,$true,$true))) {
    $rejected=$false
    try {Get-NvReserve $case[0] $case[1] 0 $case[2]} catch {$rejected=$true}
    if (!$rejected) {throw 'Invalid profile capacity accepted'}
}
if ((Get-NvReserve 2GB $false 0 $true) -ne 514) {throw 'Minimal 2 GiB'}
if ((Get-NvReserve 8011120640 $false 0) -ne 514) {throw 'Standard 8 GB'}
foreach ($case in @(@(6GB,0),@(64GB,63),@(64GB,-1),@(64GB,[double]::NaN))) {
    $rejected=$false
    try {Get-NvReserve $case[0] $true $case[1]} catch {$rejected=$true}
    if (!$rejected) {throw "Invalid input accepted"}
}
