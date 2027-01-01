# NVUNLOCKwVENTOY Settings UI. No formatting, no stick writing.
# Prefer PowerShell 7: Restart at 5.1 in pwsh, if any.
# If pwsh is unavailable, warn and use Windows PowerShell 5.1.
# Continue to run instead of stopping (Scripts remain 5.1 compatible).
$script:PwshExe=(Get-Command pwsh -ErrorAction SilentlyContinue).Source
if(-not $script:PwshExe -and (Test-Path 'C:\Program Files\PowerShell\7\pwsh.exe')){$script:PwshExe='C:\Program Files\PowerShell\7\pwsh.exe'}
if(-not $script:PwshExe){$script:PwshExe=(Get-Process -Id $PID).Path}
if($PSVersionTable.PSVersion.Major -lt 7){
  if($script:PwshExe -like '*pwsh*'){
    $a=@('-NoProfile','-ExecutionPolicy','Bypass','-File',$PSCommandPath)
    foreach($k in $PSBoundParameters.Keys){$v=$PSBoundParameters[$k];if($v -is [switch]){if($v){$a+="-$k"}}elseif($v -is [array]){$a+="-$k";$a+=($v -join ',')}else{$a+="-$k";$a+=[string]$v}}
    $a+=$args; & $script:PwshExe @a; exit $LASTEXITCODE
  }
  Write-Host 'WARNING: PowerShell 7 (pwsh) not found, falling back to Windows PowerShell 5.1. See Fix-PowerShell7.ps1.' -ForegroundColor Yellow
}
$ErrorActionPreference='Stop'
$src=$PSScriptRoot
. "$PSScriptRoot\BackupHistory.ps1"
$backup=New-NvHistoryPath Settings
New-Item -ItemType Directory -Force $backup | Out-Null
$target='C:\AI\NVUNLOCKwVENTOY'; $old='C:\AI\NVMODwVentoy'
if((Test-Path $old) -and -not (Test-Path $target)){ Rename-Item $old $target; Write-Host "The folder is renamed: $old -> $target" }
if(-not (Test-Path $target)){ New-Item -ItemType Directory -Force $target|Out-Null }
$repo=Split-Path -Parent $src
$sourceFiles=@(
    'BackupHistory.ps1',
    'Apply-RegistryMods.ps1',
    'Build-WinPE.ps1',
    'Create-USB.ps1',
    'Fix-Check.ps1',
    'Fix-PowerShell7.ps1',
    'FrontImage.ps1',
    'Install-SettingsUI.ps1',
    'LocalLayout.ps1',
    'MediaMaintenance.ps1',
    'OnceVolume.ps1',
    'Repair-USB.ps1',
    'Rescue-Menu.ps1',
    'Start.ps1',
    'Studio-Config.ps1',
    'Studio.py',
    'Test-All.ps1',
    'Test-MediaFixtures.ps1',
    'Test-USB.ps1',
    'UsbMedia.ps1',
    'active_badge.py',
    'bios_driver.py',
    'boards.json',
    'boot_review.py',
    'bootchain.py',
    'build-exe.ps1',
    'bundles.json',
    'catalog.json',
    'catalog.py',
    'categories.py',
    'cli.py',
    'control_labels.py',
    'delivery.py',
    'device_profile.py',
    'devices.py',
    'diagnostic_ui.py',
    'fix_status.py',
    'flash_tools.py',
    'front_image.py',
    'front_layout.py',
    'front_wizard.py',
    'gpu_bench.py',
    'gpu_config.py',
    'gpu_mod_ui.py',
    'gpu_mods.py',
    'gpu_picker.py',
    'Remote-maintenance.md',
    'Library-review.md',
    'headless.py',
    'headless_bios.py',
    'headless_media.py',
    'library_install.py',
    'library_steps.py',
    'library_actions.py',
    'library_guide.py',
    'library_recipes.py',
    'library_bios.py',
    'library_plan.py',
    'library_queue.py',
    'library_portable.py',
    'mod_library.py',
    'mod_library_ui.py',
    'mod_library.json',
    'header_nav.py',
    'help_pages.py',
    'host_diagnostics.py',
    'incompatible.py',
    'install_methods.py',
    'local_boot.py',
    'local_install.py',
    'look.py',
    'maintenance_jobs.py',
    'maintenance_uki.py',
    'matrix_rain.py',
    'mcp_server.py',
    'mod_editor.py',
    'mod_matrix.py',
    'mod_pages.py',
    'mod_steps.py',
    'models.json',
    'next_start.py',
    'os_scripts.py',
    'packages.py',
    'partitions.py',
    'payloads.py',
    'pc_tools.py',
    'perf.py',
    'preflight.py',
    'profile_store.py',
    'profiles.py',
    'program_launcher.py',
    'rc7_assets.py',
    'recovery.py',
    'registry_scripts.py',
    'releases.py',
    'remote_pc.py',
    'rescue_store.py',
    'scroll_dialog.py',
    'scrollframe.py',
    'session_tools.py',
    'settings_model.py',
    'settings_ui.py',
    'studio_control.py',
    'studio_ui.py',
    'tab1_layout.py',
    'uefi_once.py',
    'ui_language.py',
    'ui_logic.py',
    'usb_inspection.py',
    'usb_modes.py',
    'usb_pick.py',
    'usb_target.py',
    'verify_usb.py',
    'version-info.txt',
    'virtual_start.py',
    'win_setup.py'
)
$rootFiles=@(
    '.editorconfig',
    'tools/.jscpd.json',
    '.pre-commit-config.yaml',
    'tools/.semgrep.yml',
    'LICENSE',
    'tools/PSScriptAnalyzerSettings.psd1',
    'README.de.md',
    'README.md',
    'Start.ps1',
    'Studio.py',
    'THIRD-PARTY.md',
    'Test-All.ps1',
    'build-exe.ps1',
    'build-linux.sh',
    'cli.py',
    'mcp_server.py',
    'nvunlock',
    'nvunlock.ps1',
    'pyproject.toml',
    'start.sh'
)
$testFiles=@(
    'test_active_badge.py',
    'test_backup_history.py',
    'test_admin_start.py',
    'test_bios_driver.py',
    'test_bootchain.py',
    'test_categories.py',
    'test_category_groups.py',
    'test_category_overlap.py',
    'test_control.py',
    'test_defaults_on.py',
    'test_device_profile_autoload.py',
    'test_diagnostics.py',
    'test_diagnostics_bar1_fix.py',
    'test_diagnostics_comparison_fix.py',
    'test_diagnostics_fix.py',
    'test_diagnostics_parser_fix.py',
    'test_diagnostics_ssh_fix.py',
    'test_dialog_scroll.py',
    'test_exe_tests_fix.py',
    'test_final_audit.py',
    'test_final_exe.py',
    'test_fix_status.py',
    'test_front_ssd.py',
    'test_gpc_tpc_setting.py',
    'test_gpu_config_verify_fix.py',
    'test_gpu_configs_all.py',
    'test_gpu_mods.py',
    'test_headless.py',
    'test_mod_library.py',
    'test_library_install.py',
    'test_library_guide.py',
    'test_handle_close.py',
    'test_handle_fix.py',
    'test_handle_scan.py',
    'test_header_nav.py',
    'test_help_pages.py',
    'test_incompatible.py',
    'test_maintenance.py',
    'test_mod_pages.py',
    'test_mod_priority.py',
    'test_none_driver_programs.py',
    'test_none_ps_enter.py',
    'test_perf_opt.py',
    'test_preflight_config.py',
    'test_profile_defaults.py',
    'test_profile_matrix.py',
    'test_profile_usb_registry.py',
    'test_public_release.py',
    'test_pwsh7.py',
    'test_pwsh7_fallback.py',
    'test_quality_cli.py',
    'test_quick_format.py',
    'test_rc7_progress.py',
    'test_rebar_2080_auto.py',
    'test_rebar_rc7_disabled.py',
    'test_registry_scripts.py',
    'test_remote_gpu.py',
    'test_rename_ntfs.py',
    'test_repair_fix.py',
    'test_rtd3_read_fix.py',
    'test_settings.py',
    'test_ssdiag_fix.py',
    'test_studio_0782.py',
    'test_studio_access.py',
    'test_studio_layout.py',
    'test_syntax_fix.py',
    'test_tab1_ui.py',
    'test_tab2_red.py',
    'test_uefi_once.py',
    'test_ui_fix.py',
    'test_usb_free.py',
    'test_usb_init.py',
    'test_usb_modes.py',
    'test_usb_target.py',
    'test_ventoy_retry.py',
    'test_ventoy_standard.py',
    'test_ventoy_x64.py',
    'test_verify_eject.py',
    'test_virtual_start.py',
    'test_website.py',
    'test_winpe_usb.py',
    'test_write_workflow.py'
)
$files=@($rootFiles)+@($testFiles | ForEach-Object {"tests\$_"})+@($sourceFiles | ForEach-Object {"src\$_"})
foreach ($file in $files) {
    if (!(Test-Path -LiteralPath (Join-Path $repo $file) -PathType Leaf)) { throw "Incomplete package. Missing $file" }
}
[void][IO.Directory]::CreateDirectory((Join-Path $target 'src'))
[void][IO.Directory]::CreateDirectory((Join-Path $backup 'src'))
[void][IO.Directory]::CreateDirectory((Join-Path $target 'tests'))
[void][IO.Directory]::CreateDirectory((Join-Path $target 'tools'))
[void][IO.Directory]::CreateDirectory((Join-Path $backup 'tests'))
[void][IO.Directory]::CreateDirectory((Join-Path $backup 'tools'))
foreach($f in $files){
  $from=Join-Path $repo $f; $to=Join-Path $target $f
  if ($from -eq $to) { continue }
  if ((Test-Path -LiteralPath $to) -and (Get-FileHash -LiteralPath $from).Hash -eq (Get-FileHash -LiteralPath $to).Hash) { continue }
  if(Test-Path $to){ Copy-Item $to (Join-Path $backup $f) -Force }
  if($from -ne $to){ Copy-Item $from $to -Force }
  Write-Host "Installed: $to"
}

Write-Host "Start: python $target\Studio.py  (Tab 4: Mod settings and config)"
Write-Host "Registry-Mods: pwsh -ExecutionPolicy Bypass -File $target\src\Apply-RegistryMods.ps1  (Admin, backup in local app data, -Restore makes rueckgeng). RTD3-Fix Must with nv-unlocker."
Write-Host "Review the selected packages, boot options and registry presets in Studio."

Write-Host "Fix-Check: pwsh -ExecutionPolicy Bypass -File $target\src\Fix-Check.ps1 (ssdiag+Registry+Partitions, just read)"
$lppSrc=Join-Path $src 'LaptopPerformancePlus'; $lppDst=Join-Path $target 'src\LaptopPerformancePlus'
if($lppSrc -ne $lppDst -and (Test-Path $lppSrc)){ New-Item -ItemType Directory -Force $lppDst|Out-Null; Copy-Item "$lppSrc\*" $lppDst -Recurse -Force; Write-Host "Installed: $lppDst (44 Instructions, Default ON, Nahimic Default ON, no double certification)" }

foreach ($folder in 'src\locales','src\Matrix','maintenance') {
    $inputDir = Join-Path $repo $folder
    $outputDir = Join-Path $target $folder
    if ($inputDir -eq $outputDir) { continue }
    New-Item -ItemType Directory -Force $outputDir | Out-Null
    foreach ($part in (Get-ChildItem -LiteralPath $inputDir -File)) {
        $path = Join-Path $outputDir $part.Name
        if (Test-Path -LiteralPath $path) {
            $prior = Join-Path $backup $folder
            New-Item -ItemType Directory -Force $prior | Out-Null
            Copy-Item -LiteralPath $path -Destination $prior
        }
        Copy-Item -LiteralPath $part.FullName -Destination $outputDir -Force
    }
}
Complete-NvHistory $backup
Write-Host "Studio 0.80.0 installed. Start Studio.py with Python 3.11 or later."
# PWSH7-FALLBACK 0.71.0 added PowerShell 7 detection.
# TEST-ALL-FIX 0.73.0 and TEST-ALL-SSH-FIX 0.74.0 fixed remote diagnostics.
# TEST-ALL-PARSER-FIX 0.80.0 validates PowerShell syntax.
# TEST-ALL-COMPARISON-FIX 0.80.0 and TEST-ALL-BAR1-FIX 0.80.0 compare device reports.
# Parser-Check: All installed .ps1 must be syntactically valid.
$parseErrors = @()
foreach ($psFile in (Get-ChildItem -Path $Target -Filter '*.ps1' -File)) {
    $tokens = $null; $errs = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile($psFile.FullName, [ref]$tokens, [ref]$errs)
    if ($errs) { foreach ($e in $errs) { $parseErrors += "$($psFile.Name): $($e.Message)" } }
}
if ($parseErrors.Count -gt 0) {
    Write-Host "Parser errors in installed scripts:"
    $parseErrors | ForEach-Object { Write-Host "  $_" }
} else {
    Write-Host "All PowerShell scripts passed syntax checks."
}
