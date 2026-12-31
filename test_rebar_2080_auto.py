import unittest, settings_model as sm
class Rebar2080(unittest.TestCase):
 def test_default_auto(self):
  self.assertEqual(sm.defaults()["config"]["unlocker_pass1"]["rebar_arm"],"auto")
 def test_2080_both_passes(self):
  for pas in (1,2):
   t=sm.render_tx_ini("D",sm.defaults(),pas)
   self.assertIn("rebar = auto",t);self.assertIn("rebar_realloc = best-effort",t)
   self.assertIn("gpc_unlock = all-off",t)
 def test_4060_never(self):
  for pas in (1,2): self.assertNotIn("rebar",sm.render_tx_ini("E",sm.defaults(),pas))
 def test_off_omits_2080(self):
  st=sm.defaults();st["config"]["unlocker_pass1"]["rebar_arm"]="off"
  self.assertNotIn("rebar",sm.render_tx_ini("D",st,1))
 def test_bad_value_falls_back_auto(self):
  st=sm.defaults();st["config"]["unlocker_pass1"]["rebar_arm"]="Smooth"
  self.assertIn("rebar = auto",sm.render_tx_ini("D",st,1))
if __name__=="__main__": unittest.main()
