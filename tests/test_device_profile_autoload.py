"""0.66: device selection in main menu loads its profile."""
import json, unittest
from pathlib import Path
import device_profile as dp, gpu_config as g, settings_model as m
MODELS=json.loads(((Path(__file__).resolve().parents[1] / "src")/"models.json").read_text(encoding="utf-8"))
class Autoload(unittest.TestCase):
    def cfg(self,dev,sub=""): return g.resolve(dev=dev,sub=sub,models=MODELS)
    def test_2080_profile(self):
        st=dp.settings_for(self.cfg("1E90","131F1043"));c=st["config"]["unlocker_pass1"]
        self.assertEqual((c["gpc_unlock"],c["tpc_unlock"],c["rebar_arm"],c["quadro"],c["countdown_seconds"]),("all-off","all-off","auto",True,0))
        self.assertTrue(st["enabled"]["unlocker_pass1"] and st["enabled"]["reg_rtd3"])
        for k in dp.RC7_SUPERSEDED: self.assertFalse(st["enabled"][k],k)
    def test_4060_profile_no_turing_keys(self):
        st=dp.settings_for(self.cfg("28A0","13B91462"));c=st["config"]["unlocker_pass1"]
        self.assertEqual((c["gpc_unlock"],c["tpc_unlock"],c["rebar_arm"]),("off","off","off"))
        tx=m.render_tx_ini("E",st,1,device=self.cfg("28A0","13B91462"))
        self.assertNotIn("gpc_unlock",tx);self.assertNotIn("rebar =",tx)
    def test_tu11x_and_unsupported(self):
        c=dp.settings_for(self.cfg("2188"))["config"]["unlocker_pass1"]
        self.assertEqual((c["gpc_unlock"],c["tpc_unlock"],c["quadro"]),("off","all-off",False))
        st=dp.settings_for(self.cfg("1B06"))  # Pascal, no rc7
        self.assertFalse(st["enabled"]["unlocker_pass1"])
    def test_saved_exact_beats_dev_only_and_other_dev_never(self):
        profiles={"A dev":{"gpu":"1E90 | RTX 2080"},"B exact":{"gpu":"1E90 | RTX 2080 | 131F1043"},"C other":{"gpu":"28A0 | RTX 4060 | 13B91462"}}
        name,_=dp.find_saved(self.cfg("1E90","131F1043"),profiles);self.assertEqual(name,"B exact")
        name,_=dp.find_saved(self.cfg("1E90","99991043"),profiles);self.assertEqual(name,"A dev")
        self.assertEqual(dp.find_saved(self.cfg("2206"),profiles),(None,None))
    def test_other_subsystem_cannot_be_used_as_device_default(self):
        profiles = {"Board A": {"gpu": "28A0 | RTX 4060 | 12341462"}}
        for sub in ("FFFF1462", ""):
            self.assertEqual(dp.find_saved(self.cfg("28A0", sub), profiles), (None, None))
    def test_studio_wires_explicit_selection_only(self):
        s=((Path(__file__).resolve().parents[1] / "src")/"Studio.py").read_text(encoding="utf-8")
        self.assertIn("apply_device_profile()",s)
        self.assertIn("fill_mode(load_profile=True)",s)
        # restore/reset/load_usb must not autoload over a stick profile
        self.assertEqual(s.count("load_profile=True"),3)
        self.assertIn("device_profile.settings_for(device_cfg())",s)
    def test_all_catalog_devices_have_profile(self):
        for dev in [k for k in MODELS if ":" not in k]:
            st=dp.settings_for(self.cfg(dev));m.validate(st)
if __name__=="__main__":unittest.main()
