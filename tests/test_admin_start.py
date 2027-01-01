import pathlib,unittest
B=(pathlib.Path(__file__).resolve().parents[1] / "src")
class T(unittest.TestCase):
 def test_start_elevates(self):
  s=(B/'Start.ps1').read_text(encoding='utf-8');self.assertIn('Verb RunAs',s);self.assertIn('Elevated',s)
 def test_studio_admin(self):
  s=(B/'Studio.py').read_text(encoding='utf-8');self.assertIn('_ensure_admin',s);self.assertIn('IsUserAnAdmin',s);self.assertIn('create-usb.log',s);self.assertIn('Reason for error',s)
 def test_create_log(self):
  s=(B/'Create-USB.ps1').read_text(encoding='utf-8');self.assertIn('Start-Transcript',s);self.assertIn('create-usb.log',s)
if __name__=='__main__':unittest.main()
