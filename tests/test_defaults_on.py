import pathlib, unittest
import settings_model as sm
from ui_logic import default_keys
class DefaultsOn(unittest.TestCase):
    def test_taste9_preview_default_on_in_studio(self):
        src=pathlib.Path('src/Studio.py').read_text(encoding='utf-8')
        self.assertIn('pre=tk.BooleanVar(value=True)',src)
        self.assertIn('rescue=tk.BooleanVar(value=True)',src)
        self.assertIn('rescue.set(True)',src); self.assertIn('pre.set(True)',src)
        self.assertIn("val.get('rescue',True)",src); self.assertIn("val.get('preview',True)",src)
    def test_all_optional_and_standard_on_risky_off_nahimic_on(self):
        en=sm.defaults()['enabled']
        for o in sm.OPTIONS:
            if o['category'] in (sm.STANDARD,sm.OPTIONAL) and o['key'] not in ("early_pcie_reconnect","reg_rebar_profile","lpp_unlocker_active"):  # 0.63.0 Contained in rc7, red of
                self.assertTrue(en[o['key']],o['key'])
            if o['category']==sm.RISKY:
                self.assertFalse(en[o['key']],o['key'])
        for k in ('lpp_nahimic_preview','lpp_nahimic_restore','lpp_nahimic_blocklist','lpp_nahimic_remove_driver','lpp_nahimic_full_cleanup'):
            self.assertTrue(en[k],k)
    def test_preview_only_package_default_on_incompatible_off(self):
        items=[{'key':'prev'},{'key':'stable'},{'key':'bad'}]
        pin=lambda k,os,preview: (preview and k=='prev') or k=='stable' or k=='bad'
        compat=lambda x,f: x['key']!='bad'
        self.assertEqual(default_keys(items,'RTX 4060',lambda k,o,f:True,pin,compatible=compat),{'prev','stable'})
if __name__=='__main__': unittest.main()
