import json, pathlib, unittest
from categories import category_state
from incompatible import compatibility
from payloads import matches, pin
from ui_logic import default_keys, merge_profile_selection
HERE = (pathlib.Path(__file__).resolve().parents[1] / "src")
ITEMS = json.loads((HERE / "catalog.json").read_text(encoding="utf-8"))
COMPAT = lambda x, f: compatibility(x, f)[0]

def merged(fam, selected, disabled=None, complete=False):
    return merge_profile_selection(ITEMS, fam, selected, disabled,
                                   complete, matches, pin, COMPAT)

class ProfilDefaultsTest(unittest.TestCase):
    def test_legacy_2080_defaults_enabled(self):
        # Screenshot page 2 RTX 2080, nothing expressed:
        # Vessel OFF 0/12, Linux 0/35, Driver 0/5, Windows 4/13.
        # Old profile without an explicit exclusion list uses defaults.
        sparse = {"curve", "editor", "fancontrol", "ff"}
        act = merged("20", sparse)
        st = category_state(ITEMS, act | {"usb"}, "20", True,
                            {"ventoy": True})
        for cat in ("boot", "windows", "linux", "bios", "driver",
                    "tools", "ventoy", "registry", "laptop"):
            self.assertEqual(st[cat]["state"], "ACTIVE", cat)
        self.assertEqual(st["rebar"]["state"], "INCOMPATIBLE")

    def test_legacy_4060_defaults_enabled(self):
        # Same way MSI/RTX 4060: Old profile may default
        # Do not delete.
        act = merged("40", {"curve"})
        st = category_state(ITEMS, act | {"usb"}, "40", True,
                            {"ventoy": True})
        for cat in ("boot", "windows", "linux", "bios", "driver",
                    "tools"):
            self.assertEqual(st[cat]["state"], "ACTIVE", cat)
        self.assertEqual(st["rebar"]["state"], "INCOMPATIBLE")

    def test_explicit_off_preserved(self):
        defaults = default_keys(ITEMS, "20", matches, pin,
                                compatible=COMPAT)
        act = merged("20", defaults - {"lact", "usb"},
                     disabled=["lact", "usb"], complete=True)
        self.assertNotIn("lact", act)
        self.assertNotIn("usb", act)

    def test_empty_legacy_profile_uses_defaults(self):
        for fam in ("20", "40"):
            self.assertEqual(
                merged(fam, []),
                default_keys(ITEMS, fam, matches, pin,
                             compatible=COMPAT))

    def test_studio_restore_and_draft(self):
        src = (HERE / "Studio.py").read_text(encoding="utf-8")
        self.assertIn("merge_profile_selection(items,current().family", src)
        self.assertIn("selection_complete=True,disabled=sorted(", src)
        self.assertIn("not _complete and k=='usb'", src)
        # Defaults in reset after fill_mode (GPU family)
        reset = src[src.index("    def reset():"):]
        self.assertLess(reset.index("mode.current(0 if local else 1);fill_mode()"),
                        reset.index("active.update(default_keys(items,current().family"))

    def test_plan_marks_complete(self):
        src = (HERE / "profiles.py").read_text(encoding="utf-8")
        self.assertIn("selection_complete=True,disabled=_disabled", src)

if __name__ == "__main__":
    unittest.main()
