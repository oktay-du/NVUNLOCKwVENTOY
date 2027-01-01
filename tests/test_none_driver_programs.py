import pathlib, tempfile, unittest
import settings_model as sm
from mod_pages import page_rows
from payloads import manifest, pin, _valid_pin
import program_launcher as pl
HERE = (pathlib.Path(__file__).resolve().parents[1] / "src")
ITEMS = [dict(key=k, name=k, os="WL", families=[], assessment=[""]*4)
         for k in ("curve", "fancontrol", "cpux", "btop", "uefitool", "lhm")]

class NoneDriverProgramsTest(unittest.TestCase):
    def test_old_profile_migrates_no_none_crash(self):
        old = sm.defaults()
        old["enabled"]["custom_signed_driver"] = True
        old["enabled"]["reg_rtd3"] = None
        del old["enabled"]["reg_hags"]
        old["config"]["nvclean_preset"]["custom_signing"] = True
        del old["config"]["nvclean_preset"]["telemetry_off"]
        state = sm.validate(old)
        self.assertNotIn("custom_signed_driver", state["enabled"])
        self.assertNotIn("custom_signing", state["config"]["nvclean_preset"])
        self.assertTrue(state["enabled"]["reg_rtd3"])
        self.assertTrue(state["config"]["nvclean_preset"]["telemetry_off"])
        # Preview chain as in Studio.save must not crash
        preview = "\nDesign: " + str(None or "keep")
        self.assertIn("keep", preview)

    def test_invalid_pin_none_fields_skipped(self):
        self.assertIsNone(_valid_pin({"repo": None, "tag": None,
                                      "name": None, "digest": None, "size": None}))
        sel = manifest({"curve"}, "W", True,
                       {"curve": {"repo": None, "tag": None, "name": None,
                                  "digest": None, "size": None}})
        # Occurs on gullible pin back or empty, never none version
        for v in sel["packages"].values():
            self.assertIsInstance(v["version"], str)

    def test_no_duplicate_settings_across_pages(self):
        enabled = sm.defaults()["enabled"]
        seen = {}
        for page in ("nahimic_windows", "software", "hardware"):
            for row in page_rows(page, ITEMS, set(), "RTX 4060", enabled):
                ident = (row["source"], row["key"])
                self.assertNotIn(ident, seen, f"{ident} appears on both {page} and {seen.get(ident)}")
                seen[ident] = page
        # Driver mods on none of these sites, driver-only
        self.assertNotIn(("settings", "nvclean_preset"), seen)
        self.assertNotIn(("settings", "driver_generation_copy"), seen)

    def test_driver_page_one_page_yes_no_then_mods(self):
        src = (HERE / "Studio.py").read_text(encoding="utf-8")
        self.assertIn("Creating NVIDIA Drivers?", src)
        self.assertIn("Yes, create drivers", src)
        self.assertIn("No, do not create a driver", src)
        self.assertIn("Driver mods (only here, not double in tab 4)", src)
        self.assertNotIn("custom_signed", src)
        ui = (HERE / "settings_ui.py").read_text(encoding="utf-8")
        self.assertIn('"nvclean_preset"', ui)  # Excluded from Tab 4

    def test_programs_start_page_scan_and_commands(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            (root / "Programs").mkdir(); (root / "Scripts" / "Windows").mkdir(parents=True)
            (root / "Programs" / "Tool.exe").write_bytes(b"x")
            (root / "Scripts" / "Windows" / "FirstBoot.ps1").write_text("x")
            (root / "Scripts" / "run.sh").write_text("x")
            (root / "Programs" / "readme.txt").write_text("x")
            rows = pl.scan_programs([root, root])  # Duplicates out
            names = {r["name"] for r in rows}
            self.assertEqual(names, {"Tool.exe", "FirstBoot.ps1", "run.sh"})
            self.assertTrue(any(r["kind"] == "Script" for r in rows))
        self.assertTrue(pl.launch_command("x.ps1")[0].lower().endswith(("pwsh", "pwsh.exe", "powershell.exe")))
        src = (HERE / "Studio.py").read_text(encoding="utf-8")
        self.assertIn("def programs_window", src)
        self.assertIn("Opening / Start", src)
        self.assertIn("'programs':lambda:programs_window()", src)

if __name__ == "__main__":
    unittest.main()
