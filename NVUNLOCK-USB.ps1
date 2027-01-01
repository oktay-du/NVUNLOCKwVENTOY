#requires -Version 5.1
# NVUNLOCKwVENTOY | PolyForm Noncommercial 1.0.0
# Place anywhere. From an elevated console run .\NVUNLOCK-USB.ps1 new or update.
[CmdletBinding()]
param([Parameter(Position=0)][ValidateSet('new', 'update')][string]$Action)

$ErrorActionPreference = 'Stop'

function Get-VerifiedAsset {
    param($Release, [string]$Name, [string]$Folder, [long]$Limit)
    $assets = @($Release.assets | Where-Object { $_.name -ceq $Name -and $_.state -eq 'uploaded' })
    $url = 'https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/' + $Release.tag_name + '/' + $Name
    if ($assets.Count -ne 1 -or $assets[0].browser_download_url -cne $url -or
        $assets[0].digest -notmatch '^sha256:[a-f0-9]{64}$' -or
        $assets[0].size -le 0 -or $assets[0].size -gt $Limit) {
        throw "Missing or invalid GitHub asset metadata for $Name."
    }
    $path = Join-Path $Folder $Name
    if (Test-Path -LiteralPath $path) { throw 'Unexpected file in the temporary directory.' }
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $path -TimeoutSec 300
    if ((Get-Item -LiteralPath $path).Length -ne $assets[0].size -or
        ('sha256:' + (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash) -ne $assets[0].digest) {
        throw "GitHub checksum mismatch for $Name. Stopped."
    }
    return $path
}

function Get-InstalledCli {
    param([string]$Digest)
    $root = Join-Path $env:LOCALAPPDATA 'Programs\NVUNLOCKwVENTOY'
    $receipt = Join-Path $env:LOCALAPPDATA 'SharedSetup\v1\nvunlockwventoy\state.json'
    if (Test-Path -LiteralPath $receipt -PathType Leaf) {
        $state = Get-Content -LiteralPath $receipt -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($state.Root) { $root = $state.Root }
    }
    if ($root -notmatch '^[A-Za-z]:\\' -or ([IO.DriveInfo]::new($root)).DriveType -ne 'Fixed') {
        throw 'Install NVUNLOCKwVENTOY on a local fixed drive.'
    }
    $exe = Join-Path $root 'nvunlock-cli.exe'
    if ((Test-Path -LiteralPath $exe -PathType Leaf) -and
        (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash -eq $Digest) {
        return $exe
    }
}

if ($env:OS -ne 'Windows_NT') { throw 'USB setup requires Windows.' }
if ([Console]::IsInputRedirected -or [Console]::IsOutputRedirected) {
    throw 'Run in an interactive console. Piped input and output are not supported.'
}
$principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Open PowerShell as administrator and run the command again.'
}
if (!$Action) {
    Write-Host '1. New USB installation. Erases every partition on the chosen USB drive.'
    Write-Host '2. Update NVUNLOCK files. Keeps the existing layout and configuration.'
    switch (Read-Host 'Choose 1 or 2. Enter cancels') {
        '1' { $Action = 'new' }
        '2' { $Action = 'update' }
        default { exit 2 }
    }
}
$release = Invoke-RestMethod -Uri 'https://api.github.com/repos/oktay-du/NVUNLOCKwVENTOY/releases/latest' -TimeoutSec 30
if ($release.draft -or $release.prerelease -or $release.tag_name -cnotmatch '^v[0-9]+\.[0-9]+\.[0-9]+$') {
    throw 'The latest public release could not be identified.'
}
$version = $release.tag_name.Substring(1)
$work = Join-Path ([IO.Path]::GetTempPath()) ('nvunlock-' + [guid]::NewGuid().ToString('N'))
[void](New-Item -ItemType Directory -Path $work)
try {
    $checksums = Get-VerifiedAsset $release 'SHA256SUMS.txt' $work 1MB
    $lines = @(Get-Content -LiteralPath $checksums | Where-Object { $_ -cmatch '^[a-fA-F0-9]{64}  nvunlock-cli\.exe$' })
    if ($lines.Count -ne 1) { throw 'No unique installed CLI checksum. Use the matching release of this launcher.' }
    $digest = $lines[0].Substring(0,64)
    $cli = Get-InstalledCli $digest
    if (!$cli) {
        $name = "NVUNLOCKwVENTOY-$version-x64.exe"
        Write-Host "The Windows app is missing or different from release $version."
        if ((Read-Host "Download and open $name now? Type YES to continue") -cne 'YES') { exit 2 }
        $setup = Get-VerifiedAsset $release $name $work 512MB
        $process = Start-Process -FilePath $setup -WorkingDirectory $work -Wait -PassThru
        if ($process.ExitCode -ne 0) { throw "Setup closed with exit code $($process.ExitCode)." }
        $cli = Get-InstalledCli $digest
        if (!$cli) { throw 'Setup did not install the expected CLI. No USB operation started.' }
    }
} finally {
    foreach ($name in @('SHA256SUMS.txt',"NVUNLOCKwVENTOY-$version-x64.exe")) {
        $item = Join-Path $work $name
        if (Test-Path -LiteralPath $item -PathType Leaf) { Remove-Item -LiteralPath $item -Force }
    }
    if (!(Get-ChildItem -LiteralPath $work -Force)) { [IO.Directory]::Delete($work) }
}
Write-Host "NVUNLOCKwVENTOY $version. Review the target before confirming."
if ((Get-FileHash -LiteralPath $cli -Algorithm SHA256).Hash -ne $digest) {
    throw 'The installed application changed. No USB operation started.'
}
& $cli usb $Action
exit $LASTEXITCODE
