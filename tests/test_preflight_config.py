import unittest, preflight, settings_model as sm
class T(unittest.TestCase):
 def test_backup_only_two_values(self):
  self.assertEqual(set(preflight.LEGACY_DEFAULTS),{"chain_target","i_know_what_i_am_doing"})
  self.assertEqual(preflight.LEGACY_DEFAULTS["i_know_what_i_am_doing"],"0")
 def test_no_rc8(self): self.assertIn("No RC8",preflight.render_compare())
 def test_checks_cover_bios_os(self):
  keys={c[0] for c in preflight.CHECKS}
  self.assertTrue({"secure_boot","csm_off","above4g","rebar_bios","rtd3_off","sleep_s3"}<=keys)
 def test_tx_ini_standard(self):
  t=sm.render_tx_ini("E",sm.defaults(),1)
  for x in ("i_know_what_i_am_doing = 0","quadro = true","reconnect = on","log_commit = off"): self.assertIn(x,t)
  self.assertNotIn("acpi_patch",t); self.assertNotIn("gpc_unlock",t)
 def test_tx_ini_d_gpc(self):
  t=sm.render_tx_ini("D",sm.defaults(),1); self.assertIn("gpc_unlock = all-off",t)
 def test_rc7_changelog_hardware(self):
  r=preflight.render_compare()
  for x in ("rc5","rc6","rc7","28A0","1E90","no direct proof","Fresh rc7"): self.assertIn(x,r)
 def test_tx_ini_both_passes_rc7(self):
  for pas in (1,2):
   t=sm.render_tx_ini("D",sm.defaults(),pas)
   for x in ("quadro = true","console = auto","console_auto_ms = 100","gpc_unlock = all-off","tpc_unlock = all-off"): self.assertIn(x,t)
  e=sm.render_tx_ini("E",sm.defaults(),2); self.assertNotIn("tpc_unlock",e)
 def test_chain_target_disk_guid_only(self):
  st=sm.defaults(); st["config"]["unlocker_pass2"]["chain_target_disk"]="12345678-1234-4234-8234-123456789abc"
  self.assertIn("chain_target_disk = 12345678",sm.render_tx_ini("E",st,2))
  st["config"]["unlocker_pass2"]["chain_target_disk"]="Defective"
  self.assertNotIn("chain_target_disk",sm.render_tx_ini("E",st,2))
 def test_create_usb_no_rc4_recycle(self):
  from pathlib import Path; t=Path("src/Create-USB.ps1").read_text(encoding='utf-8')
  self.assertIn("DO NOT copy back",t); self.assertNotIn(r'Copy-Item $_.FullName "$($c.DriveLetter):\$f"',t)
 def test_preflight_options_default_on(self):
  d=sm.defaults()
  for k in ("preflight_bios","preflight_os"): self.assertTrue(d["enabled"][k])
  self.assertFalse(d["enabled"]["early_pcie_reconnect"])  # 0.63.0 Incorporated in rc7, red of
if __name__=="__main__": unittest.main()
