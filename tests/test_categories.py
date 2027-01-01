import pathlib, unittest
from categories import CATEGORIES, category_of, group_items, category_state, toggle_category
HERE=(pathlib.Path(__file__).resolve().parents[1] / "src")
def item(key,name,oscode="W",families=None,assessment=None):
    return dict(key=key,name=name,os=oscode,families=families or [],assessment=assessment or ["","","",""])
ITEMS=[item("usb","nv-uefi-unlocker","WL"),item("rebar","NvStrapsReBar","WL"),
 item("rebaruefi","ReBarUEFI","WL"),item("curve","Green Curve","WL"),
 item("lact","LACT","L"),item("ags","Radeon GPU Profiler","W"),
 item("editor","Vix Editor","W"),item("vixwin","Vix Loader Windows","W"),
 item("vgpu","vGPU Community","L"),item("winapp","Windows App","W"),
 item("linapp","Linux App","L")]
class CategoriesTest(unittest.TestCase):
    def test_visible_package_counts(self):
        from studio_ui import package_counts
        rows = [ITEMS[0], ITEMS[5]]
        self.assertEqual(package_counts(rows, {"usb", "curve"}, "RTX 4060"), (1, 1))
        self.assertEqual(package_counts(rows[1:], {"usb"}, "RTX 4060"), (0, 1))
        self.assertEqual(package_counts([], {"usb"}, "RTX 4060"), (0, 0))

    def test_page3_groups_all_files_nothing_lost(self):
        groups=group_items(ITEMS)
        self.assertEqual(sum(len(v) for v in groups.values()),len(ITEMS))
        self.assertEqual([k for k,_ in CATEGORIES],list(groups))
        self.assertEqual(category_of(ITEMS[0]),"boot")
        self.assertEqual(category_of(ITEMS[4]),"linux")  # LACT L -> linux
    def test_page2_categories_active_off_conflict_4060(self):
        st=category_state(ITEMS,{"usb","curve","lact"},"RTX 4060",True)
        self.assertEqual(st["boot"]["state"],"ACTIVE")
        self.assertEqual(st["rebar"]["state"],"INCOMPATIBLE")  # red, exclusion
        self.assertEqual(st["ventoy"]["state"],"ACTIVE")
        self.assertEqual(st["registry"]["state"],"ACTIVE")
        self.assertGreater(st["windows"]["incompatible"],0)  # AMD red below
    def test_toggle_category_only_compatible(self):
        sel=toggle_category(ITEMS,set(),"windows",True,"RTX 4060")
        self.assertIn("winapp",sel);self.assertNotIn("ags",sel)  # not incompatible with
        sel=toggle_category(ITEMS,sel,"windows",False,"RTX 4060")
        self.assertNotIn("winapp",sel)
    def test_studio_wiring(self):
        src=(HERE/"Studio.py").read_text(encoding="utf-8")
        from studio_ui import STEPS
        self.assertEqual(STEPS[1:3], ("Categories", "Packages"))
        for needle in ("enumerate(ui.STEPS,1)",
                       "cat_toggles","group_items(items)","tree.insert(_parent",
                       "cat:","Choose categories"):
            self.assertIn(needle,src)
if __name__=="__main__":unittest.main()
