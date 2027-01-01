import pathlib, shutil, subprocess, unittest
R = (pathlib.Path(__file__).resolve().parents[1] / "src")

class ParserFix(unittest.TestCase):
    def test_fallback_no_nested_quotes(self):
        t = (R / "Test-All.ps1").read_text(encoding="utf-8")
        self.assertNotIn(chr(92) + chr(34) + "(", t)
        self.assertIn("reg query HKLM", t)
        self.assertIn("EnableRuntimePowerManagement", t)
        self.assertIn("-Command -", t)  # SSH stdin remains
        self.assertIn("0.79.1", t)

    def test_no_asus_address_in_code(self):
        for f in list(R.glob("*.ps1")) + list(R.glob("*.py")):
            self.assertNotIn("192." + "168.", f.read_text(encoding="utf-8", errors="ignore"), f.name)

    def test_installer_parser_check(self):
        t = (R / "Install-SettingsUI.ps1").read_text(encoding="utf-8")
        self.assertIn("Parser]::ParseFile", t)
        self.assertIn("TEST-ALL-PARSER-FIX 0.79.1", t)
        self.assertIn("test_diagnostics_parser_fix.py", t)

    def test_all_ps1_parse(self):
        pwsh = shutil.which("pwsh") or shutil.which("powershell")
        if not pwsh:
            # Static: No backslash quota escape in any script
            for f in R.glob("*.ps1"):
                self.assertNotIn(chr(92) + chr(34) + "(", f.read_text(encoding="utf-8", errors="ignore"), f.name)
            return
        for f in sorted(R.glob("*.ps1")):
            script = "$t=$null;$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('" + str(f).replace("'", "''") + "',[ref]$t,[ref]$e);if($e){$e|ForEach-Object{$_.Message};exit 1}"
            r = subprocess.run([pwsh, "-NoProfile", "-Command", script], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f.name + ": " + r.stdout + r.stderr)

    def test_version(self):
        self.assertIn('version="0.79.1"', (R.parent / "pyproject.toml").read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
