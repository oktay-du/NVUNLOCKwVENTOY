import unittest
from pathlib import Path

R = (Path(__file__).resolve().parents[1] / "src")


class TestAllFix(unittest.TestCase):
    def script(self):
        return (R / 'Test-All.ps1').read_text(encoding='utf-8')

    def test_ssh_packed_encoded_command(self):
        t = self.script()
        self.assertIn('-Command -', t)
        self.assertIn('fallback short single commands', t)
        self.assertIn('pwsh --version', t)

    def test_bar1_parsing_and_ssdiag_fallback(self):
        t = self.script()
        self.assertIn('VEN_10DE', t)
        self.assertIn('ssdiagBar1', t)
        self.assertIn('ssdiag takes precedence over pnputil', t)

    def test_ventoy_and_profile_structure(self):
        t = self.script()
        for needle in ('ventoy_grub.cfg', 'menuentry', 'Ventoy-Control',
                       'projects', 'disabled', 'Optional green mods',
                       'is empty'):
            self.assertIn(needle, t, needle)

    def test_largesystemcache_warn(self):
        t = self.script()
        self.assertIn('WARN|LargeSystemCache (Risky): current=1 active', t)

    def test_version_and_installer(self):
        t = (R / 'Install-SettingsUI.ps1').read_text(encoding='utf-8')
        self.assertIn('TEST-ALL-FIX 0.73.0', t)
        self.assertIn("'test_diagnostics_fix.py'", t)
        self.assertIn('version="0.80.0"',
                      (R.parent / 'pyproject.toml').read_text(encoding='utf-8'))
        self.assertTrue((R.parent / 'README.de.md').is_file())


if __name__ == '__main__':
    unittest.main()
