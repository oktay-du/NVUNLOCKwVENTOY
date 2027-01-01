param([string]$Mode='gui',[switch]$Elevated)
& (Join-Path $PSScriptRoot "src/Start.ps1") @PSBoundParameters @args
