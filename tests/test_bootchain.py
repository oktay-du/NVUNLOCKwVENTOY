import unittest,bootchain
class T(unittest.TestCase):
 def test_e_no_gpc(self):self.assertNotIn('gpc_unlock',bootchain.tx_ini('E'))
 def test_d_gpc(self):self.assertIn('gpc_unlock = all-off',bootchain.tx_ini('D'))
 def test_chain(self):self.assertIn('Ventoy',bootchain.chain('E')[0])
if __name__=='__main__':unittest.main()
class T2(unittest.TestCase):
 def test_pass1_ventoy(self):self.assertIn('grubx64',bootchain.tx_ini_pass('E',1))
 def test_pass2_windows_no_ventoy(self):
  t=bootchain.tx_ini_pass('D',2);self.assertIn('bootmgfw',t);self.assertNotIn('grubx64',t);self.assertIn('gpc_unlock',t)
 def test_no_loop(self):
  tr=bootchain.simulate(['boot','select_windows_mods','select_windows_mods'])
  self.assertEqual(tr[-1],'ignored:select_windows_mods@windows')
 def test_guard(self):
  bootchain.MAX_PASSES
  tr=bootchain.simulate(['boot','select_iso']);self.assertIn('iso',tr[-1])
 def test_cfg(self):self.assertIn('($vtoydev,3)/EFI/NVUNLOCK/',bootchain.ventoy_grub_cfg('E'))
class LinuxDetect(unittest.TestCase):
 def test_no_linux_only_windows(self):
  t=bootchain.ventoy_grub_cfg('E')
  self.assertIn('Start Windows with Mods',t);self.assertIn('Start Windows without Mods',t)
  self.assertNotIn('Start Linux',t)
 def test_linux_entries_when_detected(self):
  t=bootchain.ventoy_grub_cfg('D',True,'/EFI/fedora/shimx64.efi')
  self.assertIn('Start Linux with Mods',t);self.assertIn('Start Linux without Mods',t)
  self.assertIn('/EFI/fedora/shimx64.efi',t)
 def test_detect_esp_bootloader(self):
  import tempfile,os
  with tempfile.TemporaryDirectory() as d:
   os.makedirs(os.path.join(d,'EFI','ubuntu'))
   open(os.path.join(d,'EFI','ubuntu','shimx64.efi'),'wb').close()
   r=bootchain.detect_linux_installation([d],[])
   self.assertTrue(r['detected']);self.assertEqual(r['bootloader'],'/EFI/ubuntu/shimx64.efi')
 def test_detect_windows_only_esp(self):
  import tempfile,os
  with tempfile.TemporaryDirectory() as d:
   os.makedirs(os.path.join(d,'EFI','Microsoft','Boot'))
   open(os.path.join(d,'EFI','Microsoft','Boot','bootmgfw.efi'),'wb').close()
   self.assertFalse(bootchain.detect_linux_installation([d],[])['detected'])
 def test_detect_linux_partition(self):
  r=bootchain.detect_linux_installation([], [{'label':'root','fstype':'btrfs'}])
  self.assertTrue(r['detected'])
  r=bootchain.detect_linux_installation([], [{'label':'swap','fstype':'swap'}])
  self.assertFalse(r['detected'])
  r=bootchain.detect_linux_installation([], [{'label':'data','type':'{0FC63DAF-8483-4772-8E79-3D69D8477DE4}'}])
  self.assertTrue(r['detected'])
