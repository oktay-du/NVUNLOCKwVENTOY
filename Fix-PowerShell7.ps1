# Fix-PowerShell7.ps1 (NVUNLOCKwVENTOY 0.71.0)
# Make PowerShell 7 the default shell on this PC.
#  - Fully available on Windows PowerShell 5.1 (No PS7 syntax)
#  - Install PowerShell 7 by winget (silent), If pwsh is missing;
#    Fallback: Official install-powershell.ps1 by aka.ms (-UseMSI -Quiet)
#  - PATH (User + Machine): PowerShell 7 folder in first place
#  - Windows Terminal: Standard profile = PowerShell 7 (settings.json shall be
#    Created if the package folder exists; Backup before)
#  - Standard-Terminal (Delegation) = Windows Terminal
#  - .Open ps1 files with pwsh instead of Windows PowerShell 5.1
#  - ExecutionPolicy RemoteSigned (CurrentUser, pwsh and 5.1)
#  - Testing with version/Path, window remains open until Enter
# Note: powershell.exe remains 5.1 due to the system and cannot be replaced
# Anything pwsh/Terminal/.PS1 is used, then starts with 7.
# Unique UAC Elevation (Admin for machine PATH and MSI installation).
param([switch]$Elevated)

$ErrorActionPreference = 'Continue'

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Find-Pwsh {
    $cmd = Get-Command pwsh -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -and (Test-Path $cmd.Source)) { return $cmd.Source }
    $candidates = @(
        "$env:ProgramFiles\PowerShell\7\pwsh.exe",
        "$env:ProgramFiles\PowerShell\7-preview\pwsh.exe",
        "$env:LOCALAPPDATA\Microsoft\WindowsApps\pwsh.exe"
    )
    foreach ($c in $candidates) { if (Test-Path $c) { return $c } }
    return $null
}

function Update-PathFromRegistry {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = $machine + ';' + $user
}

try {
    Write-Host '=== Set PowerShell 7 as the default ==='
    Write-Host ("Started with: PowerShell " + $PSVersionTable.PSVersion.ToString() + " (" + $PSHOME + ")")

    # 0) Restart as an admin once (Machine-PATH + MSI needs it).
    #    Current host (5.1 or 7), It also works without pwsh.
    if (-not (Test-Admin) -and -not $Elevated) {
        Write-Host 'Restart as an admin (UAC testify)...'
        try {
            $hostExe = (Get-Process -Id $PID).Path
            Start-Process -FilePath $hostExe -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $PSCommandPath + '"'), '-Elevated') -Verb RunAs
            Write-Host 'Admin window started, this window can be.'
            Read-Host 'Press Enter to close'
            return
        } catch {
            Write-Host 'UAC cancelled, continue without admin (User PATH only/Registry).'
        }
    }

    # 1) Find or install PowerShell: win first, then MSI fallback.
    $pwsh = Find-Pwsh
    if (-not $pwsh) {
        $winget = Get-Command winget -ErrorAction SilentlyContinue
        if ($winget) {
            Write-Host 'PowerShell 7 was not found. Installing it with winget (silent)...'
            & winget install --id Microsoft.PowerShell -e --source winget --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
            Write-Host ("winget Exit-Code: " + $LASTEXITCODE)
            Update-PathFromRegistry
            $pwsh = Find-Pwsh
        } else {
            Write-Host 'winget not found, use MSI fallback.'
        }
    }
    if (-not $pwsh) {
        Write-Host 'Install PowerShell 7 by official install-powershell.ps1 (aka.ms, MSI quiet)...'
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            $installer = Join-Path $env:TEMP 'install-powershell.ps1'
            Invoke-WebRequest -Uri 'https://aka.ms/install-powershell.ps1' -OutFile $installer -UseBasicParsing
            & $installer -UseMSI -Quiet
            Update-PathFromRegistry
            $pwsh = Find-Pwsh
        } catch {
            Write-Host ('MSI fallback error: ' + $_.Exception.Message) -ForegroundColor Yellow
        }
    }
    if (-not $pwsh) {
        throw 'PowerShell 7 (pwsh) not found and could not be installed. Please manually: winget install Microsoft.PowerShell'
    }
    $pwshDir = Split-Path $pwsh -Parent
    $ver = & $pwsh -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'
    Write-Host "Found pwsh: $pwsh (Version $ver)"

    # 2) PATH: pwsh folder first (User always, machine when admin)
    foreach ($scope in @('User', 'Machine')) {
        if ($scope -eq 'Machine' -and -not (Test-Admin)) {
            Write-Host 'Machine-PATH jumped over (No admin).'
            continue
        }
        $old = [Environment]::GetEnvironmentVariable('Path', $scope)
        if (-not $old) { $old = '' }
        $parts = @($old -split ';' | Where-Object { $_ -and $_.Trim() -ne '' -and $_.TrimEnd('\') -ine $pwshDir.TrimEnd('\') })
        $new = (@($pwshDir) + $parts) -join ';'
        [Environment]::SetEnvironmentVariable('Path', $new, $scope)
        Write-Host "PATH ($scope): $pwshDir is now in first place."
    }
    $env:Path = $pwshDir + ';' + $env:Path

    # 3) Windows Terminal: PowerShell standard profile 7.
    #    settings.json Create if the package folder exists.
    $wtGuid = '{574e775e-4f2a-5b96-ac1e-a2962a402336}'
    $wtFiles = @(
        "$env:LOCALAPPDATA\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json",
        "$env:LOCALAPPDATA\Packages\Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe\LocalState\settings.json",
        "$env:LOCALAPPDATA\Microsoft\Windows Terminal\settings.json"
    )
    $wtDone = $false
    foreach ($f in $wtFiles) {
        $dir = Split-Path $f -Parent
        $pkgDir = Split-Path $dir -Parent
        if (-not (Test-Path $f)) {
            if (Test-Path $pkgDir) {
                if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force $dir | Out-Null }
                $created = '{ "defaultProfile": "' + $wtGuid + '" }'
                [IO.File]::WriteAllText($f, $created, (New-Object Text.UTF8Encoding($false)))
                Write-Host "Windows Terminal settings.json created, standard profile = PowerShell 7 ($f)"
                $wtDone = $true
            }
            continue
        }
        $backup = $f + '.backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
        Copy-Item $f $backup -Force
        $json = Get-Content $f -Raw
        if ($json -match '"defaultProfile"\s*:\s*"[^"]*"') {
            $json = $json -replace '"defaultProfile"\s*:\s*"[^"]*"', ('"defaultProfile": "' + $wtGuid + '"')
        } elseif ($json -match '^\s*\{') {
            $json = $json -replace '^\s*\{', ('{' + "`r`n    `"defaultProfile`": `"" + $wtGuid + '",')
        } else {
            $json = '{ "defaultProfile": "' + $wtGuid + '" }'
        }
        [IO.File]::WriteAllText($f, $json, (New-Object Text.UTF8Encoding($false)))
        Write-Host "Windows Terminal Standard Profile = PowerShell 7 ($f, Backup: $backup)"
        $wtDone = $true
    }
    if (-not $wtDone) {
        Write-Host 'Windows terminal not found (No package folder). Install terminal from the store, then run script again.'
    }

    # 4) Standard-Terminal = Windows Terminal (Delegation)
    $startupKey = 'HKCU:\Console\%%Startup'
    if (-not (Test-Path $startupKey)) { New-Item -Path $startupKey -Force | Out-Null }
    Set-ItemProperty -Path $startupKey -Name 'DelegationConsole' -Value '{2EACA947-7F5F-4CFA-BA87-8F7FBEEFBE69}'
    Set-ItemProperty -Path $startupKey -Name 'DelegationTerminal' -Value '{E12CFF52-A866-4C77-9A90-F570A7AA2C6B}'
    Write-Host 'Standard-Terminal = Windows Terminal (Registry HKCU\Console\%%Startup).'

    # 5) .PS1 with pwsh opening
    $classes = 'HKCU:\Software\Classes'
    if (-not (Test-Path "$classes\.ps1")) { New-Item -Path "$classes\.ps1" -Force | Out-Null }
    Set-ItemProperty -Path "$classes\.ps1" -Name '(Default)' -Value 'Microsoft.PowerShellScript.1'
    $openKey = "$classes\Microsoft.PowerShellScript.1\shell\open\command"
    if (-not (Test-Path $openKey)) { New-Item -Path $openKey -Force | Out-Null }
    $openCmd = '"' + $pwsh + '" -NoLogo -ExecutionPolicy Bypass -File "%1" %*'
    Set-ItemProperty -Path $openKey -Name '(Default)' -Value $openCmd
    $userChoice = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.ps1\UserChoice'
    if (Test-Path $userChoice) {
        Write-Host 'Old .ps1 user choice is removed (was set to 5.1, if applicable).'
        Remove-Item -Path $userChoice -Recurse -Force -ErrorAction SilentlyContinue
    }
    Write-Host ".PS1 now opens with: $openCmd"

    # 6) ExecutionPolicy RemoteSigned (CurrentUser): pwsh and 5.1
    & $pwsh -NoProfile -Command "Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force; 'ExecutionPolicy (pwsh, CurrentUser): ' + (Get-ExecutionPolicy -Scope CurrentUser)"
    try {
        Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force
        Write-Host ('ExecutionPolicy (5.1, CurrentUser): ' + (Get-ExecutionPolicy -Scope CurrentUser))
    } catch {
        Write-Host ('ExecutionPolicy 5.1 not set: ' + $_.Exception.Message) -ForegroundColor Yellow
    }

    # 7) Check
    Write-Host ''
    Write-Host '--- Check ---'
    & $pwsh -NoProfile -Command "'pwsh Version: ' + `$PSVersionTable.PSVersion.ToString(); 'pwsh Path:    ' + (Get-Command pwsh).Source"
    Write-Host ("PATH User Beginning:    " + (([Environment]::GetEnvironmentVariable('Path', 'User') -split ';')[0]))
    if (Test-Admin) {
        Write-Host ("PATH Machine Beginning: " + (([Environment]::GetEnvironmentVariable('Path', 'Machine') -split ';')[0]))
    }
    Write-Host ''
    Write-Host 'Ready. Open new terminal: Starting with PowerShell 7.'
    Write-Host 'powershell.exe Remaining 5.1 (Windows system file, not replaceable).'
    Write-Host 'Scripts that explicitly call powershell continue with 5.1; use pwsh for PowerShell 7.'
} catch {
    Write-Host ''
    Write-Host ('ERROR: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host $_.ScriptStackTrace
}
Read-Host 'Press Enter to close'
