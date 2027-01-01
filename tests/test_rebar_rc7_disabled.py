import json, pathlib, unittest
import categories, mod_matrix, mod_pages
from incompatible import (RC7_FAMILIES, boot_module_compatibility,
                          compatibility)
HERE = (pathlib.Path(__file__).resolve().parents[1] / "src")
ITEMS = json.loads((HERE / "catalog.json").read_text(encoding="utf-8"))
BY = {x["key"]: x for x in ITEMS}

class RebarRc7Disabled(unittest.TestCase):
    def test_all_rc7_families_disabled_regardless_unlocker(self):
        # Disable ReBAR things for all GPUs that cover rc7.
        for fam in sorted(RC7_FAMILIES):
            for key in ("rebar", "rebaruefi"):
                for unlocker in (True, False):
                    ok, reason = boot_module_compatibility(key, fam, unlocker)
                    self.assertFalse(ok, (key, fam, unlocker))
                    self.assertIn("Deactivated", reason)
                    self.assertIn("disabled", reason)
            for key in ("rebar", "rebaruefi", "rebar138"):
                self.assertFalse(compatibility(BY[key], fam)[0], (key, fam))

    def test_outside_rc7_unchanged(self):
        # GTX10 (No RC7): ReBarUEFI stays away, NvStrapsReBar not.
        self.assertTrue(boot_module_compatibility("rebaruefi", "GTX 1060", False)[0])
        self.assertFalse(boot_module_compatibility("rebar", "GTX 1060", False)[0])
        # RTX50 native, rc7 does not work there.
        self.assertFalse(boot_module_compatibility("rebaruefi", "RTX 5090", False)[0])
        self.assertFalse(boot_module_compatibility("usb", "RTX 5090")[0])
        self.assertTrue(boot_module_compatibility("usb", "RTX 2080")[0])

    def test_category_and_toggle_2080_4060(self):
        for fam in ("16", "20", "30", "40"):
            st = categories.category_state(ITEMS, {"usb"}, fam, False)
            self.assertEqual(st["rebar"]["state"], "INCOMPATIBLE", fam)
            active = categories.toggle_category(ITEMS, set(), "rebar", True, fam)
            self.assertFalse({"rebar", "rebaruefi"} & active, fam)

    def test_matrix_and_hardware_page_disabled(self):
        for fam in ("16", "20", "30", "40"):
            plan = mod_matrix.merge_plan(
                {"unlocker_pass1", "nvstraps_rebar", "rebaruefi"}, fam)
            self.assertEqual(plan["active"], ["unlocker_pass1"], fam)
            self.assertEqual({k for k, _ in plan["disabled"]},
                             {"nvstraps_rebar", "rebaruefi"}, fam)
            rows = {r["key"]: r for r in mod_pages.hardware_rows(
                ITEMS, set(), fam, {"nvstraps_rebar": True, "rebaruefi": True},
                unlocker_active=False)}
            for key in ("nvstraps_rebar", "rebaruefi"):
                self.assertEqual(rows[key]["state"], "INCOMPATIBLE", (key, fam))

if __name__ == "__main__":
    unittest.main()
