import pathlib
import unittest

from active_badge import ACTIVE_BG, OFF_BG, badge_state, tree_pick

HERE = (pathlib.Path(__file__).resolve().parents[1] / "src")


class BadgeTest(unittest.TestCase):
    def test_active_green(self):
        s = badge_state(True)
        self.assertEqual(s["text"], "● ACTIVE")
        self.assertEqual(s["check"], "☑")
        self.assertEqual(s["badge_bg"], ACTIVE_BG)
        self.assertEqual(tree_pick(True), "☑ ACTIVE")

    def test_off_grey(self):
        s = badge_state(False)
        self.assertEqual(s["text"], "○ OFF")
        self.assertEqual(s["check"], "☐")
        self.assertEqual(s["badge_bg"], OFF_BG)
        self.assertEqual(tree_pick(False), "☐ OFF")
        self.assertNotEqual(badge_state(True)["row_bg"], s["row_bg"])

    def test_no_ttk_checkbutton_left(self):
        # ttk checkbox hook was invisible in dark theme (Screenshot).
        for name in ("Studio.py", "settings_ui.py"):
            src = (HERE / name).read_text(encoding="utf-8")
            self.assertNotIn("ttk.Checkbutton", src, name)
            self.assertIn("make_toggle", src, name)

    def test_bootpage_and_tree_use_badge(self):
        src = (HERE / "Studio.py").read_text(encoding="utf-8")
        self.assertIn("make_toggle(bootpage,label,checks[key])", src)
        self.assertIn("make_toggle(bootpage,label,remember[key],compatible=", src)
        self.assertIn("tree_pick(picked,compat)", src)
        self.assertIn("design_badges", src)


if __name__ == "__main__":
    unittest.main()
