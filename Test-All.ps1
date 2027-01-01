param([string]$RemoteHost = '', [int]$DiskNumber = -1, [switch]$LocalOnly, [switch]$NoReport, [switch]$RunSsdiag)
& (Join-Path $PSScriptRoot "src/Test-All.ps1") @PSBoundParameters @args
