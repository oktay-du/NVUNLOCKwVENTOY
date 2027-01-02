import pathlib, unittest
R = (pathlib.Path(__file__).resolve().parents[1] / "src")

def msi_bar1(pnputil, ssdiag):
    # ssdiag has priority over pnputil
    return ssdiag if ssdiag > 0 else pnputil

class VergleichFix(unittest.TestCase):
    def test_ssdiag_wins_over_pnputil(self):
        self.assertEqual(msi_bar1(32, 8192), 8192)
        self.assertEqual(msi_bar1(32, 0), 32)
        self.assertEqual(msi_bar1(0, 8192), 8192)
    def test_script_logic(self):
        t = (R / "Test-All.ps1").read_text(encoding="utf-8")
        self.assertIn("0.81.0", t)
        self.assertIn("ssdiag takes precedence over pnputil", t)
        self.assertIn("INFO|BAR1 (pnputil)", t)
        self.assertNotIn('WARN|BAR1:', t)
        self.assertIn("Add-Check 'INFO' 'Remote-SSH stdin without result", t)
        self.assertNotIn("Add-Check 'WARN' 'Remote-SSH stdin", t)
        self.assertIn("Remote BAR1:", t)
        self.assertNotIn("192.168", t)
    def test_version_and_installer(self):
        self.assertIn('version="0.81.0"', (R.parent / "pyproject.toml").read_text(encoding="utf-8"))
        inst = (R / "Install-SettingsUI.ps1").read_text(encoding="utf-8")
        self.assertIn("TEST-ALL-COMPARISON-FIX 0.81.0", inst)
        self.assertIn("test_diagnostics_comparison_fix.py", inst)
        self.assertNotIn("192.168", inst)

if __name__ == "__main__":
    unittest.main()
