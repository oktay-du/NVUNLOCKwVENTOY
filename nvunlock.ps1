# NVUNLOCKwVENTOY | PolyForm Noncommercial 1.0.0
# https://github.com/oktay-du/NVUNLOCKwVENTOY/blob/main/LICENSE
# Place next to nvunlock-cli.exe or use inside the source directory.
# Forward every argument and exit code. MCP must own standard output.
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHON_JIT = if ($env:NVUNLOCK_JIT -eq '0') {'0'} else {'1'}
$env:PYTHON_GIL = '1'
$exe = Join-Path $PSScriptRoot 'nvunlock-cli.exe'
if (Test-Path -LiteralPath $exe -PathType Leaf) {
    & $exe @args
} else {
    $scriptFile = Join-Path $PSScriptRoot 'cli.py'
    if (!(Test-Path -LiteralPath $scriptFile -PathType Leaf)) {
        throw 'Extract the Windows ZIP first. Place nvunlock.ps1 beside nvunlock-cli.exe or cli.py.'
    }
    if (Get-Command python3 -ErrorAction SilentlyContinue) {
        if ($IsLinux -or $IsMacOS) { & python3 $scriptFile @args; exit $LASTEXITCODE }
    }
    & python $scriptFile @args
}
exit $LASTEXITCODE
