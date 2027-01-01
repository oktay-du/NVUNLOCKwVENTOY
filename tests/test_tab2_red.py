import pathlib
import unittest

from active_badge import INCOMPATIBLE_BG, badge_state
from incompatible import boot_module_compatibility

HERE = (pathlib.Path(__file__).resolve().parents[1] / "src")


class Tab2RedTest(unittest.TestCase):
    def test_screenshot_4060_rebar_mods_red(self):
        # Screenshot page 2, RTX 4060: Gray OFF was wrong.
        for key in ("rebar", "rebaruefi"):
            ok, reason = boot_module_compatibility(key, "RTX 4060", True)
            self.assertFalse(ok, key)
            self.assertIn("Deactivated", reason)
            self.assertIn("disabled", reason)
            s = badge_state(False, compatible=ok)
            self.assertEqual(s["text"], "✕ INCOMPATIBLE")
            self.assertEqual(s["badge_bg"], INCOMPATIBLE_BG)
            self.assertTrue(s["disabled"])
        self.assertTrue(boot_module_compatibility("usb", "RTX 4060")[0])

    def test_2080_unlocker_excludes_rebar_mods(self):
        for key in ("rebar", "rebaruefi"):
            self.assertFalse(
                boot_module_compatibility(key, "RTX 2080", True)[0], key)
            # Also deactivated without unlocker: rc7 covers Turing.
            self.assertFalse(
                boot_module_compatibility(key, "RTX 2080", False)[0], key)

    def test_other_series(self):
        self.assertFalse(boot_module_compatibility("usb", "RTX 5090")[0])
        self.assertFalse(boot_module_compatibility("rebar", "GTX 1060", False)[0])
        self.assertTrue(boot_module_compatibility("rebaruefi", "GTX 1060", False)[0])
        self.assertFalse(boot_module_compatibility("rebar", "RTX 3080", False)[0])

    def test_studio_wiring(self):
        src = (HERE / "Studio.py").read_text(encoding="utf-8")
        self.assertIn("boot_module_compatibility", src)
        self.assertIn("compatible=(lambda k=key:boot_compat(k))", src)
        self.assertIn("boot_toggles", src)
        self.assertIn("Deactivated on all rc7 GPUs", src)
        badge = (HERE / "active_badge.py").read_text(encoding="utf-8")
        self.assertIn("callable(compatible)", badge)
        self.assertIn('"disabled" if s["disabled"]', badge)


if __name__ == "__main__":
    unittest.main()
