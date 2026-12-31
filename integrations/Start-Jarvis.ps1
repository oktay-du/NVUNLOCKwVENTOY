# Use the bundled AI Suite interpreter only in this process tree.
param(
    [string]$Suite = (Join-Path $env:LOCALAPPDATA 'Programs\SharedSetup-v3-Tests\suite'),
    [ValidateSet('Desktop','Mcp','Check','Status')][string]$Mode = 'Desktop'
)
$ErrorActionPreference = 'Stop'
$Suite = (Resolve-Path -LiteralPath $Suite).Path
$previous = $env:SUITE_PYTHON
$homeBefore = $env:NVUNLOCK_HOME
try {
    $env:SUITE_PYTHON = (Resolve-Path -LiteralPath (Join-Path $Suite '.suite-runtime-31411\Scripts\python.exe')).Path
    $env:NVUNLOCK_HOME = Split-Path $PSScriptRoot -Parent
    $cli = Join-Path $Suite 'AI-Suite-CLI.exe'
    switch ($Mode) {
        'Desktop' { Start-Process -FilePath (Join-Path $Suite 'AI-Suite.exe') -WorkingDirectory $Suite; return }
        'Check' { & $cli --ui-check }
        'Status' { & $cli --cli nvunlock__studio_status }
        'Mcp' { & $cli --mcp }
    }
    $status = $LASTEXITCODE
} finally {
    $env:SUITE_PYTHON = $previous
    $env:NVUNLOCK_HOME = $homeBefore
}
exit $status
