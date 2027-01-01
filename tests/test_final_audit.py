import pathlib, tempfile, unittest
from local_install import find_installer

ROOT = (pathlib.Path(__file__).resolve().parents[1] / "src")

class FinalAudit(unittest.TestCase):
    def test_tab4_packed(self):
        s = (ROOT / "Studio.py").read_text(encoding='utf-8')
        self.assertIn("settings_ui.pack(fill='both',expand=True)", s)

    def test_no_exe_popup(self):
        s = (ROOT / "session_tools.py").read_text(encoding='utf-8')
        self.assertNotIn("Installed EXE from the Start Menu", s)
        self.assertIn("pythonw.exe", s)
        self.assertIn("NV_ARGS", s)

    def test_no_reference_placeholder_labels(self):
        s = (ROOT / "payloads.py").read_text(encoding='utf-8')
        self.assertNotIn("Reference only", s)
        self.assertNotIn("Inactive pre-allocation", s)
        self.assertIn("Installable", s)
        self.assertIn("Research/Issue", s)

    def test_local_installer_found(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "GPU-Tools/W/ddu/v1"
            p.mkdir(parents=True)
            (p / "DDU_setup.exe").write_bytes(b"x" * 10)
            self.assertEqual(find_installer("ddu", "W", [d]).name,
                             "DDU_setup.exe")
            self.assertIsNone(find_installer("nope", "W", [d]))

if __name__ == "__main__":
    unittest.main()
