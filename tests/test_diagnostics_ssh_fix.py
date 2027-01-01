import unittest
from pathlib import Path
R = (Path(__file__).resolve().parents[1] / "src")
class TestAllSshFix(unittest.TestCase):
    def script(self): return (R/'Test-All.ps1').read_text(encoding='utf-8')
    def test_ssh_stdin_no_encoded(self):
        t=self.script()
        self.assertIn("$remote | & ssh -t $RemoteHost 'pwsh -NoProfile -NonInteractive -Command -'", t)
        self.assertNotIn('EncodedCommand $b64', t)
        self.assertIn('fallback short single commands', t)
        for n in ('nvidia-smi','pnputil /enum-devices','EnableRuntimePowerManagement','Confirm-SecureBootUEFI'):
            self.assertIn(n,t,n)
    def test_ssdiag_bar1_parser(self):
        t=self.script()
        for n in (r'current\s+(\d+)\s+MiB', r'aperture\s*[= ]\s*(\d+)\s+MiB', r'live BAR1\s+(\d+)\s+MiB', 'ssdiag BAR1: {0} MiB (Relevant)'):
            self.assertIn(n,t,n)
        self.assertNotIn("aperture=(\\d+) MiB|current", t)
    def test_profile_red_classification(self):
        t=self.script()
        for n in ('rc7RedKeys','RED INCOMPATIBLE boot-disabled, does not run','Optional green mods','rc7 active','Old profile: Red mods'):
            self.assertIn(n,t,n)
        self.assertNotIn('Active mods (projects', t)
    def test_version_installer(self):
        t=(R/'Install-SettingsUI.ps1').read_text(encoding='utf-8')
        self.assertIn('TEST-ALL-SSH-FIX 0.74.0',t)
        self.assertIn("'test_diagnostics_ssh_fix.py'",t)
        self.assertIn('version="0.80.0"',(R.parent / 'pyproject.toml').read_text(encoding='utf-8'))
        self.assertTrue((R.parent / 'README.de.md').is_file())
if __name__=='__main__': unittest.main()
