param([switch]$Nuitka,[switch]$NoPause,[string]$BuildVenv,[switch]$IncludeLocalImages)
& (Join-Path $PSScriptRoot "src/build-exe.ps1") @PSBoundParameters @args
