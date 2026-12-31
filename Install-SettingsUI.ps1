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
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$backup=Join-Path $env:USERPROFILE "Desktop\NVUNLOCK-settings-backup-$stamp"
New-Item -ItemType Directory -Force $backup | Out-Null
$target='C:\AI\NVUNLOCKwVENTOY'; $old='C:\AI\NVMODwVentoy'
if((Test-Path $old) -and -not (Test-Path $target)){ Rename-Item $old $target; Write-Host "The folder is renamed: $old -> $target" }
if(-not (Test-Path $target)){ New-Item -ItemType Directory -Force $target|Out-Null }
$files=@('boot_review.py','front_image.py','front_layout.py','front_wizard.py','install_methods.py','maintenance_jobs.py','maintenance_uki.py','matrix_rain.py','next_start.py','uefi_once.py','ui_language.py','virtual_start.py','FrontImage.ps1','OnceVolume.ps1','THIRD-PARTY.md','LICENSE','LocalLayout.ps1','MediaMaintenance.ps1','delivery.py','diagnostic_ui.py','host_diagnostics.py','local_boot.py','mod_editor.py','mod_steps.py','rc7_assets.py','studio_ui.py','usb_inspection.py','settings_model.py','settings_ui.py','test_settings.py','Studio.py','profiles.py','devices.py','bootchain.py','Apply-RegistryMods.ps1','fix_status.py','test_fix_status.py','Fix-Check.ps1','test_bootchain.py','ui_logic.py','test_ui_fix.py','active_badge.py','test_active_badge.py','bios_driver.py','test_bios_driver.py','registry_scripts.py','test_registry_scripts.py','incompatible.py','test_incompatible.py','payloads.py','session_tools.py','local_install.py','test_final_audit.py','README.md','README.de.md','UsbMedia.ps1','Test-USB.ps1','usb_target.py','test_usb_target.py','studio_control.py','control_labels.py','test_control.py','flash_tools.py','rescue_store.py','test_write_workflow.py','nvunlock.ps1','nvunlock','Test-MediaFixtures.ps1','test_defaults_on.py','test_tab2_red.py','categories.py','test_categories.py','cli.py','mcp_server.py','perf.py','test_quality_cli.py','pyproject.toml','.pre-commit-config.yaml','.semgrep.yml','.jscpd.json','.editorconfig','Start.ps1','start.sh','build-exe.ps1','build-linux.sh','test_category_groups.py','partitions.py','test_rename_ntfs.py','help_pages.py','test_help_pages.py','test_perf_opt.py','PSScriptAnalyzerSettings.psd1','mod_matrix.py','profile_store.py','test_profile_matrix.py','mod_pages.py','test_mod_pages.py','scrollframe.py','os_scripts.py','test_studio_layout.py','header_nav.py','test_header_nav.py','tab1_layout.py','test_tab1_ui.py','catalog.py','releases.py','packages.py','recovery.py','gpu_picker.py','look.py','win_setup.py','bundles.json','catalog.json','models.json','boards.json','Studio-Config.ps1','program_launcher.py','test_none_driver_programs.py','test_none_ps_enter.py','usb_pick.py','test_profile_usb_registry.py','scroll_dialog.py','test_dialog_scroll.py','usb_modes.py','Create-USB.ps1','test_usb_modes.py','test_usb_init.py','test_ventoy_standard.py','test_ventoy_retry.py','preflight.py','test_preflight_config.py','Build-WinPE.ps1','Rescue-Menu.ps1','test_winpe_usb.py','test_usb_free.py','test_admin_start.py','test_ventoy_x64.py','test_pwsh7.py','test_handle_fix.py','test_handle_close.py','test_handle_scan.py','test_quick_format.py','test_rc7_progress.py','verify_usb.py','test_verify_eject.py','test_ssdiag_fix.py','test_rtd3_read_fix.py','test_gpc_tpc_setting.py','test_category_overlap.py','test_profile_defaults.py','test_rebar_2080_auto.py','test_rebar_rc7_disabled.py','test_mod_priority.py','test_syntax_fix.py','gpu_config.py','test_gpu_configs_all.py','device_profile.py','test_device_profile_autoload.py','test_gpu_config_verify_fix.py','Repair-USB.ps1','version-info.txt','test_final_exe.py','test_repair_fix.py','Install-SettingsUI.ps1','test_exe_tests_fix.py','Fix-PowerShell7.ps1','test_pwsh7_fallback.py','Test-All.ps1','test_diagnostics.py','test_diagnostics_fix.py','test_diagnostics_ssh_fix.py','test_diagnostics_parser_fix.py','test_diagnostics_bar1_fix.py','test_diagnostics_comparison_fix.py')
foreach ($file in $files) {
    if (!(Test-Path -LiteralPath (Join-Path $src $file) -PathType Leaf)) { throw "Incomplete package. Missing $file" }
}
foreach($f in $files){
  $from=Join-Path $src $f; $to=Join-Path $target $f
  if ($from -eq $to) { continue }
  if ((Test-Path -LiteralPath $to) -and (Get-FileHash -LiteralPath $from).Hash -eq (Get-FileHash -LiteralPath $to).Hash) { continue }
  if(Test-Path $to){ Copy-Item $to (Join-Path $backup $f) -Force }
  if($from -ne $to){ Copy-Item $from $to -Force }
  Write-Host "Installed: $to"
}
Write-Host "Backup: $backup"
Write-Host "Start: python $target\Studio.py  (Tab 4: Mod settings and config)"
Write-Host "Registry-Mods: pwsh -ExecutionPolicy Bypass -File $target\Apply-RegistryMods.ps1  (Admin, backup to desktop, -Restore makes rueckgeng). RTD3-Fix Must with nv-unlocker."
Write-Host "Review the selected packages, boot options and registry presets in Studio."

Write-Host "Fix-Check: pwsh -ExecutionPolicy Bypass -File $target\Fix-Check.ps1 (ssdiag+Registry+Partitions, just read)"
$lppSrc=Join-Path $src 'LaptopPerformancePlus'; $lppDst=Join-Path $target 'LaptopPerformancePlus'
if($lppSrc -ne $lppDst -and (Test-Path $lppSrc)){ New-Item -ItemType Directory -Force $lppDst|Out-Null; Copy-Item "$lppSrc\*" $lppDst -Recurse -Force; Write-Host "Installed: $lppDst (44 Instructions, Default ON, Nahimic Default ON, no double certification)" }

foreach ($folder in 'locales','Matrix','maintenance') {
    $inputDir = Join-Path $src $folder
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
Write-Host "Studio 0.78.8 installed. Start Studio.py with Python 3.11 or later."
# PWSH7-FALLBACK 0.71.0 added PowerShell 7 detection.
# TEST-ALL-FIX 0.73.0 and TEST-ALL-SSH-FIX 0.74.0 fixed remote diagnostics.
# TEST-ALL-PARSER-FIX 0.78.8 validates PowerShell syntax.
# TEST-ALL-COMPARISON-FIX 0.78.8 and TEST-ALL-BAR1-FIX 0.78.8 compare device reports.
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
