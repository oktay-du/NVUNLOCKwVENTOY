import pathlib, re, unittest
R = (pathlib.Path(__file__).resolve().parents[1] / "src")

# Synthetic BAR1 report with a misleading initial BAR0 value
SSDIAG = """
    BAR0 current 16 MiB
    config-space ReBAR (bus 2 dev 0 fn 0): cap @0x0bb0 - 3 resizable BAR(s)
    BAR1 supported [8G/4G/2G/1G/512M/256M/128M/64M] current 8192 MiB (size_idx 13)
    PLATFORM-WINDOW: GPU 02:00.0 BAR1 base 0x1000000000 live aperture 8192 MiB (size_idx 13); stock cap top 8192 MiB (size_idx 13)
    PLATFORM-REBAR: GPU 02:00.0 usable FB 8180 MiB needs_rebar=no (live BAR1 8192 MiB vs usable FB 8180 MiB)
    PSTRAPS: BAR1 index 0 = 64MiB   BAR0 = 16MiB   BAR3 = 2xBAR0
    [PASS] ReBAR: BAR1 base=0x1000000000 aperture=8192 MiB live_idx=13
"""

def parse_bar1(text):
    best = 0
    for line in text.splitlines():
        if "BAR1" not in line or "PSTRAPS" in line or "BAR0" in line:
            continue
        for pat in (r"current\s+(\d+)\s+MiB", r"aperture\s*[= ]\s*(\d+)\s+MiB", r"live BAR1\s+(\d+)\s+MiB"):
            for m in re.finditer(pat, line):
                best = max(best, int(m.group(1)))
    return best

class Bar1Fix(unittest.TestCase):
    def test_synthetic_ssdiag_8192_not_16(self):
        self.assertEqual(parse_bar1(SSDIAG), 8192)
    def test_script_logic(self):
        t = (R / "Test-All.ps1").read_text(encoding="utf-8")
        self.assertIn("0.81.0", t)
        self.assertIn("PSTRAPS|BAR0", t)
        self.assertIn("live BAR1", t)
        self.assertIn("BAR1 unknown", t)
        self.assertNotIn("Baseline 256", t)
        self.assertNotIn("192.168", t)
    def test_version_and_installer(self):
        self.assertIn('version="0.81.0"', (R.parent / "pyproject.toml").read_text(encoding="utf-8"))
        inst = (R / "Install-SettingsUI.ps1").read_text(encoding="utf-8")
        self.assertIn("TEST-ALL-BAR1-FIX 0.81.0", inst)
        self.assertIn("test_diagnostics_bar1_fix.py", inst)
        self.assertNotIn("192.168", inst)

if __name__ == "__main__":
    unittest.main()
