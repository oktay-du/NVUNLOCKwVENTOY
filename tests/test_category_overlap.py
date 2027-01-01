import json, pathlib, unittest
from categories import (apply_category_toggle, category_state,
                        group_items, toggle_category)
HERE = (pathlib.Path(__file__).resolve().parents[1] / "src")
ITEMS = json.loads((HERE / "catalog.json").read_text(encoding="utf-8"))

def keys_of(cat):
    return {x["key"] for x in group_items(ITEMS)[cat]}

class KeinAusschlussTest(unittest.TestCase):
    def test_enabling_boot_preserves_other_categories_2080(self):
        # NVUNLOCKwVENTOY-Screenshot RTX 2080: boot was OFF, click on it
        # Unnecessarily switched off other categories.
        active = set()
        for cat in ("windows", "linux", "bios", "driver", "tools"):
            active = toggle_category(ITEMS, active, cat, True, "20")
        before = set(active)
        self.assertTrue(before)
        apply_category_toggle(active, ITEMS, "boot", True, "20")
        self.assertTrue(before <= active)          # Nothing lost
        self.assertIn("usb", active)               # boot now on
        st = category_state(ITEMS, active, "20", True)
        for cat in ("boot", "windows", "linux", "bios", "driver", "tools"):
            self.assertEqual(st[cat]["state"], "ACTIVE", cat)

    def test_disable_only_boot(self):
        active = set()
        for cat in ("boot", "windows", "tools"):
            active = toggle_category(ITEMS, active, cat, True, "20")
        others = active - keys_of("boot")
        apply_category_toggle(active, ITEMS, "boot", False, "20")
        self.assertEqual(active, others)
        st = category_state(ITEMS, active, "20", False)
        self.assertEqual(st["windows"]["state"], "ACTIVE")
        self.assertEqual(st["tools"]["state"], "ACTIVE")

    def test_independent_categories_4060(self):
        active = set()
        for cat in ("boot", "windows", "linux", "bios", "driver", "tools"):
            active = toggle_category(ITEMS, active, cat, True, "40")
        snapshot = set(active)
        for cat in ("windows", "linux", "bios", "driver", "tools", "boot"):
            apply_category_toggle(active, ITEMS, cat, False, "40")
            self.assertEqual(active, snapshot - keys_of(cat), cat)
            apply_category_toggle(active, ITEMS, cat, True, "40")
            self.assertTrue(snapshot <= active, cat)

    def test_virtual_categories_preserve_selection(self):
        active = {"usb", "curve"}
        for cat in ("ventoy", "registry", "laptop"):
            apply_category_toggle(active, ITEMS, cat, False, "20")
            self.assertEqual(active, {"usb", "curve"}, cat)
        st = category_state(ITEMS, active, "20", True, {"ventoy": False})
        self.assertEqual(st["ventoy"]["state"], "OFF")
        self.assertEqual(st["ventoy"]["selected"], 0)
        self.assertEqual(st["registry"]["state"], "ACTIVE")
        self.assertEqual(st["laptop"]["state"], "ACTIVE")

    def test_rebar_conflict_preserved(self):
        # Only true exclusion remains red: Unlocker makes ReBAR himself.
        st = category_state(ITEMS, {"usb"}, "20", True)
        self.assertEqual(st["rebar"]["state"], "INCOMPATIBLE")
        # Even without unlocking: rc7 covers row 20, deactivated.
        st = category_state(ITEMS, set(), "20", False)
        self.assertEqual(st["rebar"]["state"], "INCOMPATIBLE")

    def test_studio_calculates_before_clearing(self):
        src = (HERE / "Studio.py").read_text(encoding="utf-8")
        self.assertNotIn("active.clear();active.update(toggle_category", src)
        self.assertIn("apply_category_toggle(active,items,key", src)

if __name__ == "__main__":
    unittest.main()
