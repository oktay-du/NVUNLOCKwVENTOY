import unittest
from categories import category_of, category_state, VIRTUAL
from ui_logic import default_keys
def item(key,name,oscode="W",assessment=None):
    return dict(key=key,name=name,os=oscode,families=[],assessment=assessment or ["","","",""])
ITEMS=[item("usb","nv-uefi-unlocker","WL"),item("curve","Green Curve","W"),
 item("inspector","Profile Inspector","W"),item("ags","Radeon Profiler","W"),
 item("lact","LACT","L"),item("mango","MangoHud","L"),
 item("vixwin","Vix Loader","W"),item("enc","NVENC","WL"),
 item("editor","Vix Editor","W"),item("rebar","NvStrapsReBar","WL")]
class FixTest(unittest.TestCase):
    def test_os_first_assignment(self):
        self.assertEqual(category_of(ITEMS[1]),"windows")  # Not tools
        self.assertEqual(category_of(ITEMS[4]),"linux")
        self.assertEqual(category_of(ITEMS[6]),"driver")
        self.assertEqual(category_of(ITEMS[8]),"bios")
    def test_windows_linux_driver_active_4060(self):
        sel=default_keys(ITEMS,"RTX 4060",lambda *a:False,lambda *a:None,
                         compatible=lambda x,f: x["key"]!="ags")
        st=category_state(ITEMS,sel,"RTX 4060",True)
        for k in ("windows","linux","driver","bios","ventoy","registry","laptop"):
            self.assertEqual(st[k]["state"],"ACTIVE",k)
        self.assertEqual(st["rebar"]["state"],"INCOMPATIBLE")
        self.assertGreater(st["windows"]["selected"],0)
        self.assertGreater(st["linux"]["selected"],0)
        self.assertEqual(st["ventoy"]["total"],VIRTUAL["ventoy"])
        self.assertNotEqual(st["registry"]["total"],0)
        self.assertEqual(st["laptop"]["total"],37)
    def test_only_real_incompatible_red(self):
        st=category_state([item("ags","Radeon","W")],set(),"RTX 4060",True)
        self.assertEqual(st["windows"]["state"],"INCOMPATIBLE")
if __name__=="__main__":unittest.main()
