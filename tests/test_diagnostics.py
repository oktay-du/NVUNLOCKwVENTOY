import unittest
from pathlib import Path

R = (Path(__file__).resolve().parents[1] / "src")


class TestAll(unittest.TestCase):
    def script(self):
        return (R / 'Test-All.ps1').read_text(encoding='utf-8')

    def test_script_exists_and_readonly(self):
        t = self.script()
        self.assertIn('READ ONLY', t)
        for forbidden in ('Set-ItemProperty', 'New-ItemProperty', 'Remove-Item',
                          'Set-ExecutionPolicy', 'Format-Volume', 'Clear-Disk',
                          'winget install', 'Start-Process'):
            self.assertNotIn(forbidden, t, forbidden)
        # Single written file: Report in the app data folder.
        self.assertEqual(t.count('Set-Content'), 1)
        self.assertIn('New-NvHistoryPath Tests', t)
        self.assertIn('Complete-NvHistory $reportPath', t)
        self.assertNotIn("GetFolderPath('Desktop')", t)

    def test_remote_ssh(self):
        t = self.script()
        self.assertIn('ssh -t $RemoteHost', t)
        self.assertIn('-Command -', t)
        self.assertIn('Read-Host', t)  # Ask for target at runtime, empty = skip
        self.assertIn('No ssdiag on the remote PC', t)

    def test_checks_present(self):
        t = self.script()
        for needle in ('nvidia-smi', 'pnputil', 'BAR1', 'EnableRuntimePowerManagement',
                       'Confirm-SecureBootUEFI', 'HypervisorEnforcedCodeIntegrity',
                       'VulnerableDriverBlocklistEnable', 'AllowAutoGameMode',
                       'HwSchMode', 'SystemResponsiveness', 'PowerThrottlingOff',
                       'EnableGR535', 'gpu-config', '28A0', '1E90', 'tx.ini',
                       'gpc_unlock', 'rebar_realloc', 'BOOTX64', 'ssdiag',
                       'ventoy.json', 'Get-FileHash'):
            self.assertIn(needle, t, needle)

    def test_no_hardcoded_session_results(self):
        t = self.script()
        self.assertNotIn('Local before:', t)
        self.assertNotIn('Remote before:', t)
        self.assertIn('Get-NvBootProblems $stick', t)
        self.assertIn('Get-NvDiagnostic $appDir', t)

    def test_installer_and_version(self):
        t = (R / 'Install-SettingsUI.ps1').read_text(encoding='utf-8')
        self.assertIn("'Test-All.ps1'", t)
        self.assertIn('TEST-ALL-FIX 0.73.0', t)
        self.assertIn('version="0.80.0"',
                      (R.parent / 'pyproject.toml').read_text(encoding='utf-8'))
        self.assertIn('0.80.0', (R / 'version-info.txt').read_text(encoding='utf-8'))
        self.assertTrue((R.parent / 'README.de.md').is_file())

    def test_ps51_compatible(self):
        t = self.script()
        for bad in ('??', '?.'):
            self.assertNotIn(bad, t, bad)


if __name__ == '__main__':
    unittest.main()
