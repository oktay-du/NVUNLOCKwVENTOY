# Test-All.ps1 (NVUNLOCKwVENTOY 0.78.8) - READ ONLY. Do not change the system.
# Check this PC (Local) locally and optionally a remote PC via SSH (Read only).
# Single written file: Test report on the desktop.
# PowerShell 7 and Windows PowerShell 5.1.
param([string]$RemoteHost = '', [int]$DiskNumber = -1, [switch]$LocalOnly, [switch]$NoReport, [switch]$RunSsdiag)
. "$PSScriptRoot\UsbMedia.ps1"
if ($LocalOnly) { $RemoteHost = '' }

$ErrorActionPreference = 'Continue'
$script:Report = New-Object System.Collections.ArrayList
$script:Counts = @{ OK = 0; WARN = 0; ERROR = 0; INFO = 0 }
$script:ssdiagBar1 = 0

function Add-Line([string]$Text) {
    [void]$script:Report.Add($Text)
    Write-Host $Text
}
function Add-Check([string]$Status, [string]$Text) {
    if ($script:Counts.ContainsKey($Status)) { $script:Counts[$Status]++ }
    Add-Line ("[{0}] {1}" -f $Status, $Text)
}

# ---------- Common checks (local and remote, identical code) ----------
$CommonChecks = @'
function Reg-Val([string]$Path, [string]$Name) {
    try {
        $k = Get-ItemProperty -Path $Path -Name $Name -ErrorAction Stop
        return $k.$Name
    } catch { return $null }
}
function Run-CommonChecks([string]$Label) {
    Write-Output "=== $Label ==="
    $os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
    if ($os) { Write-Output ("INFO|Windows: {0} Build {1}" -f $os.Caption, $os.BuildNumber) }
    $pwshCmd = Get-Command pwsh -ErrorAction SilentlyContinue
    if ($pwshCmd) {
        $v = & $pwshCmd.Source -NoProfile -Command '$PSVersionTable.PSVersion.ToString()' 2>$null
        Write-Output ("OK|PowerShell 7 (pwsh): Version {0}, Path {1}" -f $v, $pwshCmd.Source)
    } else {
        Write-Output "ERROR|PowerShell 7 (pwsh) not found, only 5.1. fix: Fix-PowerShell7.ps1"
    }
    Write-Output ("INFO|Started with PowerShell {0}; powershell.exe Remains systemic 5.1" -f $PSVersionTable.PSVersion.ToString())
    foreach ($scope in @('User','Machine')) {
        $p = [Environment]::GetEnvironmentVariable('Path', $scope)
        $first = if ($p) { ($p -split ';')[0] } else { '' }
        if ($first -like '*PowerShell*') { Write-Output "OK|PATH ($scope) Beginning" }
        else { Write-Output "WARN|PATH ($scope) The beginning is not PowerShell 7" }
    }
    $wt = "$env:LOCALAPPDATA\Packages\Microsoft.WindowsTerminal_8wekyb3d8bbwe\LocalState\settings.json"
    if (Test-Path $wt) {
        $j = Get-Content $wt -Raw -ErrorAction SilentlyContinue
        if ($j -match '574e775e-4f2a-5b96-ac1e-a2962a402336') { Write-Output "OK|Windows Terminal Standard Profile: PowerShell 7" }
        else { Write-Output "WARN|Windows Terminal Standard Profile is not PowerShell 7" }
    } else { Write-Output "WARN|Windows Terminal settings.json Not found" }
    $openCmd = Reg-Val 'HKCU:\Software\Classes\Microsoft.PowerShellScript.1\shell\open\command' '(Default)'
    if ($openCmd -like '*pwsh*') { Write-Output "OK|.PS1 opens with pwsh" }
    elseif ($openCmd) { Write-Output "WARN|.PS1 does not open with pwsh" }
    else { Write-Output "INFO|.ps1 assignment: No HKCU entry (System-Standard)" }

    $smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
    if ($smi) {
        $q = & $smi.Source --query-gpu=name,driver_version,memory.total,power.limit,temperature.gpu,clocks.gr,clocks.mem --format=csv,noheader 2>$null
        foreach ($line in $q) { Write-Output "INFO|GPU (nvidia-smi): $line" }
    } else { Write-Output "WARN|nvidia-smi not found" }

    # BAR1 from pnputil resources (Largest memory range of the NVIDIA card)
    $bar1 = 0
    try {
        $inNvidia = $false
        foreach ($line in (& pnputil /enum-devices /class Display /resources 2>$null)) {
            # Language independent: Instance ID with VEN_10DE = NVIDIA-Block,
            # A different VEN_ device instance ends the current block.
            if ($line -match 'VEN_10DE') { $inNvidia = $true }
            elseif ($line -match 'VEN_[0-9A-Fa-f]{4}') { $inNvidia = $false }
            elseif ($line -match '(Device Description|Description)\s*:\s*(.+)') { $inNvidia = ($Matches[2] -like '*NVIDIA*') }
            if ($inNvidia -and $line -match '(?:0x)?([0-9A-Fa-f]{8,16})\s*-\s*(?:0x)?([0-9A-Fa-f]{8,16})') {
                $start = [Convert]::ToInt64($Matches[1], 16)
                $end = [Convert]::ToInt64($Matches[2], 16)
                $mib = [math]::Round(($end - $start + 1) / 1MB)
                if ($mib -gt $bar1) { $bar1 = $mib }
            }
        }
    } catch { }
    # pnputil is only INFO: ssdiag has priority.
    # WARN for small BAR1 comes only after ssdiag (Local) or Remote section.
    if ($bar1 -ge 4096) { Write-Output "OK|BAR1 (pnputil): $bar1 MiB (Resistable BAR active)" }
    elseif ($bar1 -gt 0) { Write-Output "INFO|BAR1 (pnputil): $bar1 MiB (ssdiag is relevant, if available)" }
    else { Write-Output "INFO|BAR1: Not legible from pnputil (ssdiag is essential)" }
    Write-Output "BAR1MIB|$bar1"

    # RTD3: NVIDIA adapter, just numerical locks, properties ignore
    $classKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
    $rtd3Found = $false
    foreach ($sub in (Get-ChildItem $classKey -ErrorAction SilentlyContinue)) {
        if ($sub.PSChildName -notmatch '^\d{4}$') { continue }
        $desc = Reg-Val $sub.PSPath 'DriverDesc'
        if ($desc -like '*NVIDIA*') {
            $rtd3Found = $true
            $val = Reg-Val $sub.PSPath 'EnableRuntimePowerManagement'
            if ($val -eq 0) { Write-Output "OK|RTD3 disabled (EnableRuntimePowerManagement=0) on $desc" }
            elseif ($null -eq $val) { Write-Output "ERROR|RTD3 is absent $desc (0, otherwise Unlock will be lost)" }
            else { Write-Output "ERROR|RTD3 is $val on $desc (expected 0)" }
        }
    }
    if (-not $rtd3Found) { Write-Output "WARN|No NVIDIA adapter found in the registry (RTD3 not testable)" }

    try {
        $sb = Confirm-SecureBootUEFI -ErrorAction Stop
        if ($sb) { Write-Output "WARN|Secure Boot: ON (Unlocker needs off or signed/MOK)" }
        else { Write-Output "OK|Secure Boot: off" }
    } catch {
        $state = Reg-Val 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State' 'UEFISecureBootEnabled'
        if ($null -ne $state -and $state -in 0,1) { Write-Output "INFO|Secure Boot (Windows registry): $state (1=on, 0=off)" }
        else { Write-Output "INFO|Secure Boot: unknown (UEFI or permissions)" }
    }
    $hvci = Reg-Val 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity' 'Enabled'
    if ($null -eq $hvci) { Write-Output "INFO|HVCI: unknown" }
    else { Write-Output "INFO|HVCI (configured): $hvci" }
    $block = Reg-Val 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Config' 'VulnerableDriverBlocklistEnable'
    if ($null -eq $block) { Write-Output "INFO|Vulnerable driver blocklist: unknown" }
    else { Write-Output "INFO|Vulnerable driver blocklist (configured): $block" }

    Write-Output "--- Registry mods should/Is the (Resume now, if=Expected) ---"
    $mm = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile'
    $checks = @(
        @('GameMode AllowAutoGameMode', 'HKCU:\Software\Microsoft\GameBar', 'AllowAutoGameMode', 1),
        @('GameMode AutoGameModeEnabled', 'HKCU:\Software\Microsoft\GameBar', 'AutoGameModeEnabled', 1),
        @('HAGS HwSchMode', 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers', 'HwSchMode', 2),
        @('MMCSS SystemResponsiveness', $mm, 'SystemResponsiveness', 10),
        @('MMCSS Games Scheduling Category', "$mm\Tasks\Games", 'Scheduling Category', 'High'),
        @('MMCSS Games Priority', "$mm\Tasks\Games", 'Priority', 2),
        @('MMCSS Games Affinity', "$mm\Tasks\Games", 'Affinity', 0),
        @('CpuPriority Win32PrioritySeparation', 'HKLM:\SYSTEM\CurrentControlSet\Control\PriorityControl', 'Win32PrioritySeparation', 38),
        @('PowerThrottlingOff (optional)', 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling', 'PowerThrottlingOff', 1),
        @('EnableGR535 (optional)', 'HKLM:\SYSTEM\CurrentControlSet\Services\nvlddmkm\FTS', 'EnableGR535', 0),
        @('LargeSystemCache (Risky, Standard)', 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management', 'LargeSystemCache', 0),
        @('TdrDelay (Risky, Standard)', 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers', 'TdrDelay', 10),
        @('MPO OverlayTestMode (Risky, Standard)', 'HKLM:\SOFTWARE\Microsoft\Windows\Dwm', 'OverlayTestMode', 5)
    )
    foreach ($c in $checks) {
        $actualValue = Reg-Val $c[1] $c[2]
        if ($null -eq $actualValue) { Write-Output ("INFO|{0}: Current=missing, target={1}" -f $c[0], $c[3]) }
        elseif ($c[2] -eq 'LargeSystemCache' -and [string]$actualValue -eq '1') { Write-Output "WARN|LargeSystemCache (Risky): current=1 active, standard is off (0/missing)" }
        elseif ([string]$actualValue -eq [string]$c[3]) { Write-Output ("OK|{0}: Current={1} = Expected (Active)" -f $c[0], $actualValue) }
        else { Write-Output ("WARN|{0}: Current={1}, Expected={2}" -f $c[0], $actualValue, $c[3]) }
    }
}
'@

function Show-CommonOutput([string[]]$Lines) {
    $bar1 = 0
    foreach ($line in $Lines) {
        if ($line -match '^BAR1MIB\|(\d+)') { $bar1 = [int]$Matches[1]; continue }
        if ($line -match '^(OK|WARN|ERROR|INFO)\|(.*)$') { Add-Check $Matches[1] $Matches[2] }
        elseif ($line.Trim()) { Add-Line $line }
    }
    return $bar1
}

Add-Line '=== NVUNLOCKwVENTOY test everything 0.78.8 (Read only) ==='
Add-Line ("Date: {0}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Add-Line 'Local = local PC. Remote = optional remote PC. Device labels are examples.'
Add-Line ''

# ---------- Local locally ----------
. ([scriptblock]::Create($CommonChecks))
$localBar1 = Show-CommonOutput (Run-CommonChecks 'Local (This PC)')

Add-Line ''
Add-Line '--- App / EXE / CLI (Local) ---'
$appDir = Split-Path -Parent $PSScriptRoot
$verFile = Join-Path $PSScriptRoot 'version-info.txt'
if (Test-Path $verFile) {
    $m = Select-String -Path $verFile -Pattern "FileVersion', '([^']+)'" | Select-Object -First 1
    if ($m) { Add-Check 'INFO' ("App version: {0}" -f $m.Matches[0].Groups[1].Value) }
} else { Add-Check 'WARN' "version-info.txt Absent in $appDir" }
foreach ($exeName in @('dist\NVUNLOCKwVENTOY.exe', 'dist\nvunlock-cli.exe')) {
    $exePath = Join-Path $appDir $exeName
    if (Test-Path $exePath) {
        $item = Get-Item $exePath
        $hash = (Get-FileHash $exePath -Algorithm SHA256).Hash.ToLower()
        Add-Check 'OK' ("EXE {0}: {1} Bytes, SHA256 {2}" -f $exeName, $item.Length, $hash)
    } else { Add-Check 'WARN' "EXE is missing: $exePath (build-exe.ps1 Running)" }
}
$cliExe = Join-Path $appDir 'dist\nvunlock-cli.exe'
if (Test-Path $cliExe) {
    foreach ($pair in @(@('28A0','13B91462'), @('1E90','131F1043'))) {
        $out = & $cliExe gpu-config --dev $pair[0] --sub $pair[1] 2>$null | Select-Object -First 1
        if ($out) { Add-Check 'OK' ("CLI gpu-config {0}: {1}" -f $pair[0], $out) }
        else { Add-Check 'ERROR' ("CLI gpu-config {0} Without outgoing" -f $pair[0]) }
    }
}

# ---------- Drive ----------
Add-Line ''
Add-Line '--- USB drive (If fitted) ---'
$sticks = @(Get-NvMedia | Where-Object { $DiskNumber -eq -1 -or $_.Number -eq $DiskNumber })
if (!$sticks.Count) { Add-Check 'WARN' 'No matching complete NVUNLOCK stick.' }
foreach ($stick in $sticks) {
    $stickRoots = @{ NVUNLOCK = $stick.Nv; Ventoy = $stick.Ventoy }
    Add-Line "--- Disk $($stick.Number) / P1 $($stick.Ventoy) / P3 $($stick.Nv) ---"
    try {
        foreach ($problem in Get-NvBootProblems $stick) { Add-Check 'WARN' $problem }
    } catch { Add-Check 'WARN' $_.Exception.Message }
    foreach ($label in @('NVUNLOCK')) {
        if (-not $stickRoots.ContainsKey($label)) { continue }
        $root = $stickRoots[$label]
        $tx = Join-Path $root 'tx.ini'
        if (Test-Path $tx) {
            $txText = Get-Content $tx -Raw
            Add-Line ("--- tx.ini {0} ({1}) ---" -f $label, $tx)
            foreach ($l in ($txText -split "`r?`n")) { if ($l.Trim()) { Add-Line "    $l" } }
            if ($txText -match 'gpc_unlock\s*=\s*all-off') {
                Add-Check 'INFO' 'tx.ini is Turing/2080-Config (gpc/tpc all-off, ReBAR auto prepared).'
                foreach ($need in @('tpc_unlock\s*=\s*all-off','rebar\s*=\s*auto','rebar_realloc\s*=\s*best-effort','quadro\s*=\s*true')) {
                    if ($txText -match $need) { Add-Check 'OK' "tx.ini Contained $need" }
                    else { Add-Check 'ERROR' "tx.ini missing $need" }
                }
            } else {
                Add-Check 'INFO' 'tx.ini Without Turing Keys (Ada/4060-Config or incomplete).'
                if ($txText -match 'quadro\s*=\s*true') { Add-Check 'OK' 'tx.ini contains quadro = true' }
            }
        } else { Add-Check 'ERROR' "tx.ini Missing $label ($root)" }
        $bins = Get-ChildItem $root -Filter '*.bin' -ErrorAction SilentlyContinue
        Add-Check 'INFO' ("Payload files on {0}: {1}" -f $label, @($bins).Count)
        if (Test-Path (Join-Path $root 'ssdiag.exe')) { Add-Check 'OK' "ssdiag.exe found on $label" }
        else { Add-Check 'WARN' "ssdiag.exe Missing $label" }
    }
    if ($stickRoots.ContainsKey('NVUNLOCK')) {
        $b1 = Join-Path $stickRoots['NVUNLOCK'] 'EFI\NVUNLOCK\BOOTX64.EFI'
        if (Test-Path $b1) { Add-Check 'OK' "BOOTX64 P3 is available: $b1" } else { Add-Check 'ERROR' "BOOTX64 P3 is missing: $b1" }
    }
    if ($stickRoots.ContainsKey('Ventoy')) {
        $vroot = $stickRoots['Ventoy']
        # Ventoy-Config: ventoy\ventoy.json (control/theme), Menu titles
        # are in ventoy\ventoy_grub.cfg as menu entries.
        $ventoyJson = $null
        foreach ($cand in @('ventoy\ventoy.json','ventoy.json','Ventoy\ventoy.json')) {
            $candPath = Join-Path $vroot $cand
            if (Test-Path $candPath) { $ventoyJson = $candPath; break }
        }
        if ($ventoyJson) {
            Add-Check 'OK' "Ventoy-Config found: $ventoyJson"
            try {
                $vj = Get-Content $ventoyJson -Raw | ConvertFrom-Json
                foreach ($ctl in @($vj.control)) {
                    foreach ($prop in $ctl.PSObject.Properties) {
                        Add-Check 'INFO' ("Ventoy-Control {0} = {1}" -f $prop.Name, $prop.Value)
                    }
                }
                if ($vj.theme -and $vj.theme.file) { Add-Check 'INFO' "Ventoy-Theme: $($vj.theme.file)" }
                $aliases = @()
                foreach ($a in @($vj.menu_alias)) { if ($a.alias) { $aliases += [string]$a.alias } }
                if ($aliases.Count) { Add-Check 'INFO' ("Ventoy menu alias: {0}" -f ($aliases -join ' | ')) }
            } catch { Add-Check 'WARN' "ventoy.json Not legible: $($_.Exception.Message)" }
        } else { Add-Check 'WARN' "Missing ventoy\ventoy.json on $vroot" }
        $grubCfg = Join-Path $vroot 'ventoy\ventoy_grub.cfg'
        if (Test-Path $grubCfg) {
            $menuTitles = [regex]::Matches((Get-Content $grubCfg -Raw), 'menuentry\s+"([^"]+)"') | ForEach-Object { $_.Groups[1].Value }
            if (@($menuTitles).Count) { Add-Check 'OK' ("Ventoy menu ({0}): {1}" -f @($menuTitles).Count, ($menuTitles -join ' | ')) }
            else { Add-Check 'WARN' 'ventoy_grub.cfg Without menuentry' }
        } else { Add-Check 'WARN' "ventoy_grub.cfg missing: $grubCfg" }
        # Profile: Actual Structure projects=[{key,name,state,...}],
        # disabled=[keys], gpu/boot/seconds/selection_complete.
        $catalogNames = @{}
        $catFile = Join-Path $PSScriptRoot 'catalog.json'
        if (Test-Path $catFile) {
            try {
                foreach ($item in (Get-Content $catFile -Raw | ConvertFrom-Json)) {
                    if ($item.key) { $catalogNames[[string]$item.key] = [string]$item.name }
                }
            } catch { }
        }
        function Mod-Name([string]$Key) {
            if ($catalogNames.ContainsKey($Key)) { return $catalogNames[$Key] }
            return $Key
        }
        $profiles = @()
        $profDir = Join-Path $vroot 'Profiles'
        if (Test-Path $profDir) { $profiles = Get-ChildItem $profDir -Filter '*.json' -ErrorAction SilentlyContinue }
        if (@($profiles).Count -eq 0) { Add-Check 'WARN' 'No profile JSON found on the stick (Profiles\*.json missing, active mods not listable).' }
        foreach ($prof in $profiles) {
            Add-Line ("--- Profile {0} ---" -f $prof.Name)
            $raw = Get-Content $prof.FullName -Raw -ErrorAction SilentlyContinue
            if (-not $raw -or -not $raw.Trim()) { Add-Check 'WARN' "Profile $($prof.Name) is empty (0 Selection)."; continue }
            try {
                $pj = $raw | ConvertFrom-Json
                if ($pj.gpu) { Add-Check 'INFO' "Profile GPU: $($pj.gpu), Boot: $($pj.boot), Timeout: $($pj.seconds)s" }
                $projects = @($pj.projects)
                if ($projects.Count -and $projects[0]) {
                    # rc7-Prioritaet (incompatible.py SUPERSEDED_BY_RC7):
                    # alternative Unlocker/Tensor/ReBAR tools are red
                    # INCOMPATIBLE boot-disabled, even if an old profile
                    # it still leads into projects and disabled is empty.
                    $rc7RedKeys = @('zag','ada','mix','tur','universal','ginza','zihao','aar','koh','ad103','tray','usb477','usb408','usb405','rebar','rebaruefi','rebar138','curve25','editor47')
                    $greenNames = @(); $redNames = @(); $rc7Names = @()
                    foreach ($pr in $projects) {
                        $key = if ($pr.key) { [string]$pr.key } else { '' }
                        $name = if ($pr.name) { [string]$pr.name } elseif ($key) { Mod-Name $key } else { [string]$pr }
                        $stateRed = ($pr.state -and ([string]$pr.state) -match 'INCOMPATIBLE|incompatible|red')
                        if ($key -eq 'usb') { $rc7Names += $name }
                        elseif ($stateRed -or ($rc7RedKeys -contains $key)) { $redNames += $name }
                        else { $greenNames += $name }
                    }
                    if (@($rc7Names).Count) { Add-Check 'OK' ("rc7 active (Highest priority): {0}" -f (@($rc7Names) -join ', ')) }
                    else { Add-Check 'WARN' 'nv-uefi-unlocker rc7 (usb) Lack of projects.' }
                    if (@($greenNames).Count) { Add-Check 'OK' ("Optional green mods ({0}): {1}" -f @($greenNames).Count, (@($greenNames) -join ', ')) }
                    if (@($redNames).Count) {
                        Add-Check 'WARN' ("RED INCOMPATIBLE boot-disabled, does not run ({0}): {1}" -f @($redNames).Count, (@($redNames) -join ', '))
                        $disabledNow = @($pj.disabled)
                        if (-not ($disabledNow.Count -and $disabledNow[0])) {
                            Add-Check 'WARN' 'Old profile: Red mods are in projects and disabled is empty; Correct the next writing in the app (red/disabled).'
                        }
                    }
                    Add-Check 'INFO' ("Total profile {0} Projects, not all of them active: {1} active/rc7, {2} disabled at boot." -f @($projects).Count, (@($greenNames).Count + @($rc7Names).Count), @($redNames).Count)
                } else { Add-Check 'WARN' "Profile $($prof.Name): No saved projects." }
                $disabled = @($pj.disabled)
                if ($disabled.Count -and $disabled[0]) {
                    $disNames = foreach ($k in $disabled) { Mod-Name ([string]$k) }
                    Add-Check 'INFO' ("Off/Red deactivated (disabled, {0}): {1}" -f $disNames.Count, ($disNames -join ', '))
                } else { Add-Check 'INFO' "Profile $($prof.Name): No disabled entries recorded." }
                foreach ($prop in @('selected','active','mods','enabled')) {
                    if ($pj.$prop) {
                        $names = foreach ($k in @($pj.$prop)) { Mod-Name ([string]$k) }
                        Add-Check 'OK' ("Active mods ({0}, {1}): {2}" -f $prop, @($names).Count, ($names -join ', '))
                    }
                }
            } catch { Add-Check 'WARN' "Profile $($prof.Name) Not legible: $($_.Exception.Message)" }
        }
    }
}

# Session diagnostics belong to the local PC, never to a particular USB disk.
if ($RunSsdiag) {
    $ssdiag = Get-NvDiagnostic $appDir
    if (!$ssdiag) { Add-Check 'WARN' 'Missing verified local ssdiag 0.9.14.' }
    else {
        Add-Line '--- ssdiag (local PC) ---'
        $ssOut = (& $ssdiag 2>&1 | ForEach-Object { [string]$_ }) -join [Environment]::NewLine
        if ($LASTEXITCODE -ne 0) { Add-Check 'WARN' "ssdiag exit $LASTEXITCODE. Result ignored." }
        else {
            foreach ($l in ($ssOut -split "`r?`n")) {
                if ($l -match 'VERDICT|BAR1|SM|UNLOCKED|RTD3|Resizable') { Add-Line "    $($l.Trim())" }
            }
            # Only BAR1 lines relevant: 'current 8192 MiB',
            # 'aperture 8192 MiB', 'live BAR1 8192 MiB'. Biggest hit.
            # PSTRAPS/BAR0 (16 MiB) and ignore other current lines:
            # ssdiag reports earlier in the text BAR0-current values, the first
            # The hit was wrong (0.75: 16 instead of 8192).
            $script:ssdiagBar1 = 0
            foreach ($l in ($ssOut -split "`r?`n")) {
                if ($l -notmatch 'BAR1') { continue }
                if ($l -match 'PSTRAPS|BAR0') { continue }
                foreach ($pat in @('current\s+(\d+)\s+MiB','aperture\s*[= ]\s*(\d+)\s+MiB','live BAR1\s+(\d+)\s+MiB')) {
                    foreach ($ssBar in [regex]::Matches($l, $pat)) {
                        $v = [int]$ssBar.Groups[1].Value
                        if ($v -gt $script:ssdiagBar1) { $script:ssdiagBar1 = $v }
                    }
                }
            }
            if ($script:ssdiagBar1 -gt 0) {
                Add-Check 'OK' ("ssdiag BAR1: {0} MiB (Relevant)" -f $script:ssdiagBar1)
            } else { Add-Check 'WARN' 'ssdiag BAR1 not readable (current/aperture/Live BAR1 is missing).' }
            if ($ssOut -match '\bUNLOCKED\b' -and $ssOut -notmatch '\b(?:NOT[_ -]+UNLOCKED|LOCKED)\b') { Add-Check 'OK' 'ssdiag: UNLOCKED on the local PC in this Windows session.' }
            else { Add-Check 'WARN' 'ssdiag: No unlocked (normal in front of USB boot, unlock is fluent).' }
        }
    }
}

# ---------- Remote per SSH ----------
Add-Line ''
Add-Line '--- Remote per SSH (Read only) ---'
if (-not $LocalOnly -and -not $RemoteHost) {
    $RemoteHost = Read-Host 'Enter Remote SSH target (e.g. user@address), leave blank to skip'
}
$remoteBar1 = 0
if ($RemoteHost) {
    if ($RemoteHost -notmatch '^(?:[a-zA-Z0-9_][a-zA-Z0-9_.-]*@)?[a-zA-Z0-9][a-zA-Z0-9.-]*$') { throw 'Expected [user@]hostname or IPv4 address.' }
    $remote = $CommonChecks + "`nRun-CommonChecks 'Remote (per SSH)'`n"
    # Remote-Script per stdin pipen: No long command line, no
    # EncodedCommand (exec request failed on channel 0 0.72/0.73).
    Add-Line 'SSH diagnostics requested.'
    $sshOut = $remote | & ssh -t $RemoteHost 'pwsh -NoProfile -NonInteractive -Command -' 2>&1 | ForEach-Object { [string]$_ }
    if (-not ($sshOut -match 'Remote \(per SSH\)')) {
        Add-Check 'INFO' 'Remote-SSH stdin without result, fallback short single commands:'
        # Fallback commands: only single-quote strings, not nested
        # Quotes/Braces (ParserError 0.74). Registry of Reg Query.
        $fallback = @(
            'pwsh --version',
            'nvidia-smi --query-gpu=name,driver_version,memory.total,power.limit,temperature.gpu,clocks.gr,clocks.mem --format=csv,noheader',
            'pnputil /enum-devices /class Display /resources',
            'reg query HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001 /v EnableRuntimePowerManagement',
            'reg query HKCU\Software\Microsoft\GameBar /v AllowAutoGameMode',
            'reg query HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers /v HwSchMode',
            'reg query HKLM\SYSTEM\CurrentControlSet\Control\SecureBoot\State /v UEFISecureBootEnabled'
        )
        $fbLines = @('=== Remote (per SSH, Fallback) ===')
        foreach ($cmd in $fallback) {
            $fbLines += "INFO|SSH command: $cmd"
            $out = & ssh $RemoteHost $cmd 2>&1 | ForEach-Object { [string]$_ }
            foreach ($ol in $out) { if ($ol.Trim()) { $fbLines += "INFO|Remote: $($ol.Trim())" } }
            # parse BAR1 from pnputil fallback (Largest MEM range)
            if ($cmd -like 'pnputil*') {
                $inNv = $false
                foreach ($ol in $out) {
                    if ($ol -match 'VEN_10DE') { $inNv = $true }
                    elseif ($ol -match 'VEN_[0-9A-Fa-f]{4}') { $inNv = $false }
                    if ($inNv -and $ol -match '(?:0x)?([0-9A-Fa-f]{8,16})\s*-\s*(?:0x)?([0-9A-Fa-f]{8,16})') {
                        $mib = [math]::Round(([Convert]::ToInt64($Matches[2],16) - [Convert]::ToInt64($Matches[1],16) + 1) / 1MB)
                        if ($mib -gt $remoteBar1) { $remoteBar1 = $mib }
                    }
                }
                if ($remoteBar1 -gt 0) { $fbLines += "BAR1MIB|$remoteBar1" }
            }
        }
        $sshOut = $fbLines
    }
    $parsedBar1 = Show-CommonOutput $sshOut
    if ($parsedBar1 -gt 0) { $remoteBar1 = $parsedBar1 }
    if ($remoteBar1 -gt 0 -and $remoteBar1 -lt 4096) { Add-Check 'WARN' ("Remote BAR1: {0} MiB (check Resizable BAR settings)" -f $remoteBar1) }
    Add-Check 'INFO' 'No ssdiag on the remote PC in this check.'
} elseif (!$LocalOnly) {
    Add-Check 'INFO' 'Remote check skipped (No SSH target entered).'
}

# ---------- Comparison / Improvement ----------
Add-Line ''
Add-Line '=== Comparison before / Now ==='
# ssdiag takes precedence over pnputil.
if ($script:ssdiagBar1 -gt 0) {
    if ($localBar1 -gt 0 -and $localBar1 -ne $script:ssdiagBar1) { Add-Check 'INFO' ("Local BAR1: ssdiag {0} MiB relevant, pnputil {1} MiB is ignored." -f $script:ssdiagBar1, $localBar1) }
    $localBar1 = $script:ssdiagBar1
} elseif ($localBar1 -gt 0 -and $localBar1 -lt 4096) {
    Add-Check 'WARN' ("Local BAR1: {0} MiB (pnputil, no ssdiag value; check Resizable BAR settings)" -f $localBar1)
}
if ($localBar1 -gt 0) { Add-Line "Local BAR1: $localBar1 MiB" } else { Add-Line 'Local BAR1 unknown' }
if ($RemoteHost) {
    if ($remoteBar1 -gt 0) { Add-Line "Remote BAR1: $remoteBar1 MiB" } else { Add-Line 'Remote BAR1 unknown' }
}
Add-Line 'USB files and registry values do not prove that the boot chain ran.'
Add-Line ("Summary: OK={0} WARN={1} ERROR={2} INFO={3}" -f $script:Counts.OK, $script:Counts.WARN, $script:Counts.ERROR, $script:Counts.INFO)

if ($NoReport) { return }
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$reportPath = Join-Path ([Environment]::GetFolderPath('Desktop')) "NVUNLOCK test report-$stamp.txt"
$script:Report | Set-Content -LiteralPath $reportPath -Encoding UTF8 -ErrorAction Stop
Write-Host "Report saved to $reportPath. Redact personal information before sharing."
Read-Host 'Press Enter to close' | Out-Null
