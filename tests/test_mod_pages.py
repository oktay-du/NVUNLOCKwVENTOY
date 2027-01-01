import pathlib, unittest
import settings_model as sm
from mod_pages import PAGES, page_rows, counts, render_page
HERE = (pathlib.Path(__file__).resolve().parents[1] / "src")
def item(key, name, oscode="W"):
    return dict(key=key, name=name, os=oscode, families=[],
                assessment=["", "", "", ""])
ITEMS = [item("usb", "nv-uefi-unlocker", "WL"),
         item("curve", "Green Curve", "WL"),
         item("fancontrol", "Fan Control"),
         item("cpux", "CPU-X", "L"),
         item("appleefi", "apple_set_os.efi"),
         item("rebaruefi", "ReBarUEFI", "WL"),
         item("ags", "Radeon GPU Profiler")]
ENABLED = sm.defaults()["enabled"]

class ModPagesTest(unittest.TestCase):
    def test_nahimic_windows_each_single(self):
        rows = page_rows("nahimic_windows", enabled=ENABLED)
        nahimic = [r for r in rows if r["group"].startswith("Nahimic")]
        self.assertEqual(len(nahimic), 5)
        self.assertTrue(all(r["state"] == "ACTIVE" for r in nahimic))
        self.assertTrue(all("no double confirmation" in r["detail"]
                            for r in nahimic))
        self.assertTrue(any(r["key"] == "reg_rtd3" for r in rows))
        self.assertTrue(any(r["key"] == "lpp_long_paths" for r in rows))
        self.assertFalse(any(r["key"] == "unlocker_pass1" for r in rows))

    def test_software_own_page_no_gpu_boot(self):
        rows = page_rows("software", ITEMS, {"curve"}, "RTX 4060", ENABLED)
        keys = {r["key"] for r in rows}
        self.assertIn("curve", keys); self.assertIn("fancontrol", keys)
        self.assertNotIn("green_curve", keys)  # No doubles to curve
        self.assertNotIn("nvclean_preset", keys)  # Driver side only
        self.assertNotIn("usb", keys); self.assertNotIn("ags", keys)
        curve = next(r for r in rows if r["key"] == "curve")
        self.assertEqual(curve["state"], "ACTIVE")

    def test_hardware_cpu_mainboard_red(self):
        rows = page_rows("hardware", ITEMS, set(), "RTX 4060", ENABLED)
        groups = {r["group"] for r in rows}
        self.assertIn("CPU", groups)
        self.assertIn("Mainboard / Firmware", groups)
        rebar = next(r for r in rows if r["key"] == "nvstraps_rebar")
        self.assertEqual(rebar["state"], "INCOMPATIBLE")
        self.assertIn("Not loaded", rebar["detail"])
        cpu = next(r for r in rows if r["key"] == "reg_cpu_priority")
        self.assertEqual(cpu["state"], "ACTIVE")

    def test_render_and_studio_wiring(self):
        for page, _ in PAGES:
            rows = page_rows(page, ITEMS, set(), "RTX 4060", ENABLED)
            self.assertIn("ACTIVE", render_page(page, rows))
            self.assertEqual(counts(rows)["total"], len(rows))
        src = (HERE / "Studio.py").read_text(encoding="utf-8")
        for needle in ("build_header(root",
                       "mod_page_window('nahimic_windows')",
                       "mod_page_window('hardware')",
                       "mod_page_window('software')", "mod_pages"):
            self.assertIn(needle, src)

if __name__ == "__main__":
    unittest.main()
