import json
import pathlib
import unittest

from active_badge import INCOMPATIBLE_BG, badge_state, tree_pick
from bootchain import boot_order_disabled
from incompatible import boot_order, compatibility, gpu_family, render_disabled
from ui_logic import default_keys, status_label

HERE = (pathlib.Path(__file__).resolve().parents[1] / "src")
CATALOG = next((x for x in (HERE/"catalog.json", HERE.parent/"src"/"NVUNLOCKwVENTOY"/"catalog.json") if x.exists()), HERE/"catalog.json")


def items():
    return json.loads(CATALOG.read_text(encoding="utf-8"))


class IncompatibleTest(unittest.TestCase):
    def test_pascal_prs_red_on_4060(self):
        # Screenshot: GP106M/Pascal was active on RTX 4060.
        by = {x["key"]: x for x in items()}
        for key in ("pr2774", "pr1607", "pr2180", "pr1483", "pr332",
                    "pr2072", "pr3821", "pr1"):
            ok, reason = compatibility(by[key], "RTX 4060")
            self.assertFalse(ok, key)
            self.assertIn("40", reason)
        # On Pascal-GPU they are compatible.
        self.assertTrue(compatibility(by["pr2774"], "GTX 1060")[0])

    def test_compatible_stays_green(self):
        by = {x["key"]: x for x in items()}
        for key in ("lact", "nvk", "curve", "editor"):
            self.assertTrue(compatibility(by[key], "RTX 4060")[0], key)
        self.assertFalse(compatibility(by["nvoc"], "RTX 4060")[0])
        self.assertTrue(compatibility(by["nvoc"], "RTX 5090")[0])
        self.assertFalse(compatibility(by["rebar"], "RTX 4060")[0])
        self.assertFalse(compatibility(by["rebar"], "RTX 2080")[0])  # rc7-GPU: Deactivated
        self.assertFalse(compatibility(by["usb"], "RTX 5090")[0])
        self.assertTrue(compatibility(by["usb"], "RTX 4060")[0])

    def test_vendor(self):
        by = {x["key"]: x for x in items()}
        self.assertFalse(compatibility(by["amdgpu"], "RTX 4060")[0])
        self.assertTrue(compatibility(by["amdgpu"], "AMD Radeon")[0])
        self.assertFalse(compatibility(by["intelgpu"], "RTX 4060")[0])
        self.assertEqual(gpu_family("28A0 | RTX 4060"), "40")

    def test_red_badge(self):
        s = badge_state(True, compatible=False)
        self.assertEqual(s["text"], "✕ INCOMPATIBLE")
        self.assertEqual(s["badge_bg"], INCOMPATIBLE_BG)
        self.assertTrue(s["disabled"])
        self.assertEqual(tree_pick(True, compatible=False), "✕ INCOMPATIBLE")
        self.assertEqual(tree_pick(True), "☑ ACTIVE")
        self.assertIn("INCOMPATIBLE",
                      status_label("x", "L", "W", compatible=False))

    def test_installed_but_boot_disabled_not_loaded(self):
        plan = boot_order(items(), {"lact", "pr2774", "pr2180"}, "RTX 4060")
        self.assertEqual(plan["installed"], ["lact", "pr2180", "pr2774"])
        self.assertEqual(plan["loaded"], ["lact"])
        self.assertEqual([d["key"] for d in plan["disabled"]],
                         ["pr2180", "pr2774"])
        for d in plan["disabled"]:
            self.assertTrue(d["installed"])
            self.assertFalse(d["loaded"])
            self.assertEqual(d["state"], "disabled")
        txt = render_disabled(plan)
        self.assertIn("INCOMPATIBLE", txt)
        self.assertIn("NOT loaded", txt)
        plan2, txt2 = boot_order_disabled(items(), {"pr332"}, "RTX 4060")
        self.assertEqual(plan2["loaded"], [])
        self.assertIn("GP107", txt2)

    def test_defaults_exclude_incompatible(self):
        keys = default_keys(
            items(), "RTX 4060",
            matches=lambda k, oscode, fam: True,
            pin=lambda k, oscode, pre: True,
            compatible=lambda x, f: compatibility(x, f)[0])
        self.assertNotIn("pr2774", keys)
        self.assertIn("lact", keys)

    def test_studio_wiring(self):
        src = (HERE / "Studio.py").read_text(encoding="utf-8")
        self.assertIn("tag_configure('incompatible'", src)
        self.assertIn("tree_pick(picked,compat)", src)
        self.assertIn("render_disabled(boot_order(items,active", src)
        self.assertIn("compatible=lambda x,f:compatibility(x,f)[0]", src)


if __name__ == "__main__":
    unittest.main()
