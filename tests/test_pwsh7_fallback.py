import pathlib, re, unittest
R = (pathlib.Path(__file__).resolve().parents[1] / "src")
SCRIPTS = ['Start.ps1', 'Create-USB.ps1', 'Apply-RegistryMods.ps1',
           'Fix-Check.ps1', 'Build-WinPE.ps1', 'Studio-Config.ps1',
           'Repair-USB.ps1', 'build-exe.ps1', 'Install-SettingsUI.ps1',
           'Fix-PowerShell7.ps1']
PS7_ONLY = [r'\?\?', r'\s&&\s', r'\s\|\|\s', r'ForEach-Object\s+-Parallel',
            r'\?\s*[^:]+\s*:\s*']  # approximate ternary check


class PowerShellFallback(unittest.TestCase):
    def test_no_abort_guard_without_pwsh(self):
        for n in SCRIPTS[:-1]:
            t = (R / n).read_text(encoding='utf-8')
            self.assertNotIn('5.1 is not used', t, n)
            self.assertIn('WARNING: PowerShell 7 (pwsh) not found', t, n)
            self.assertIn('$script:PwshExe', t, n)
            self.assertNotIn('Start-Process pwsh', t, n)

    def test_scripts_51_syntax(self):
        for n in SCRIPTS:
            t = (R / n).read_text(encoding='utf-8')
            # Ignore inline C# blocks that may use &&.
            t = re.sub(r"@'.*?\'@", '', t, flags=re.S)
            for pat in PS7_ONLY[:4]:
                self.assertIsNone(re.search(pat, t), (n, pat))

    def test_fix_script_winget_and_msi_fallback(self):
        t = (R / 'Fix-PowerShell7.ps1').read_text(encoding='utf-8')
        self.assertIn('winget install --id Microsoft.PowerShell', t)
        self.assertIn('--silent', t)
        self.assertIn('--accept-package-agreements', t)
        self.assertIn('--accept-source-agreements', t)
        self.assertIn('https://aka.ms/install-powershell.ps1', t)
        self.assertIn('-UseMSI -Quiet', t)
        self.assertIn('Tls12', t)
        # PATH User+Machine, terminal profile, delegation, .ps1, policy
        self.assertIn("'User', 'Machine'", t)
        self.assertIn('{574e775e-4f2a-5b96-ac1e-a2962a402336}', t)
        self.assertIn('DelegationTerminal', t)
        self.assertIn('Microsoft.PowerShellScript.1', t)
        self.assertIn('RemoteSigned', t)
        self.assertIn('settings.json created', t)  # Create when the package folder is there
        self.assertIn('.backup-', t)
        self.assertIn("Read-Host 'Press Enter to close'", t)
        self.assertIn('-Verb RunAs', t)  # Unique UAC Elevation
        for pat in PS7_ONLY:
            self.assertIsNone(re.search(pat, t), pat)

    def test_python_fallback_central(self):
        import catalog, program_launcher as pl
        self.assertTrue(catalog.pwsh_exe().lower().endswith(
            ('pwsh', 'pwsh.exe', 'powershell.exe')))
        self.assertTrue(pl.pwsh_exe().lower().endswith(
            ('pwsh', 'pwsh.exe', 'powershell.exe')))
        for n in ['Studio.py', 'profiles.py', 'bootchain.py', 'catalog.py',
                  'packages.py', 'recovery.py', 'session_tools.py',
                  'win_setup.py', 'program_launcher.py']:
            t = (R / n).read_text(encoding='utf-8')
            self.assertIn('pwsh_exe()', t, n)
            self.assertNotIn("['pwsh'", t, n)

    def test_stick_firstboot_fallback(self):
        import os_scripts, settings_model as sm
        ps1 = os_scripts.windows_ps1(sm.defaults())
        self.assertIn('Get-Command pwsh', ps1)
        self.assertIn('WARNING: pwsh unavailable', ps1)
        self.assertNotIn('Start-Process pwsh', ps1)
        self.assertIn('Fix-PowerShell7.ps1',
                      (R / 'os_scripts.py').read_text(encoding='utf-8'))

    def test_installer_copies_fix_script(self):
        t = (R / 'Install-SettingsUI.ps1').read_text(encoding='utf-8')
        self.assertIn("'Fix-PowerShell7.ps1'", t)
        self.assertIn('PWSH7-FALLBACK 0.71.0', t)
        self.assertIn('version="0.80.0"',
                      (R.parent / 'pyproject.toml').read_text(encoding='utf-8'))

    def test_winpe_internal_powershell(self):
        t = (R / 'Build-WinPE.ps1').read_text(encoding='utf-8')
        self.assertIn('powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File X:', t)


if __name__ == '__main__':
    unittest.main()
