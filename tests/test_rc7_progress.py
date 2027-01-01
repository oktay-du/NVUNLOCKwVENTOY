import pathlib,unittest
B=(pathlib.Path(__file__).resolve().parents[1] / "src")
class T(unittest.TestCase):
 def test_rc7_layout_written(self):
  s=(B/'Create-USB.ps1').read_text(encoding='utf-8')
  for x in ('v2.3.0-rc7','make-usbroot.ps1','-NoInstallPrompt','-NoMarkerPrompt','-AutoRun 0',r'EFI\NVUNLOCK\BOOTX64.EFI','ssdiag.exe','create-usb-result.json'):self.assertIn(x,s)
  self.assertNotIn('NVUNLOCK empty',s)
 def test_no_enter_window(self):
  s=(B/'Create-USB.ps1').read_text(encoding='utf-8');self.assertNotIn('Read-Host',s)
  self.assertIn('window closes itself',s)
 def test_progress_percent_app(self):
  s=(B/'Studio.py').read_text(encoding='utf-8')
  for x in ('Progressbar','progress_show','PROGRESS ','Popen','create-usb-out.log'):self.assertIn(x,s)
  self.assertIn('progress=',(B/'profiles.py').read_text(encoding='utf-8'))
  self.assertIn('progress=',(B/'bios_driver.py').read_text(encoding='utf-8'))
 def test_single_windows_pass(self):
  s=(B/'Studio.py').read_text(encoding='utf-8')
  self.assertNotIn('render_tx_ini(_pletter,_state_save,1,device=_dcfg_save)',s)
  self.assertIn('render_tx_ini(_pletter,_state_save,2,device=_dcfg_save)',s)
  self.assertIn('render_ventoy_cfg',s)
if __name__=='__main__':unittest.main()
