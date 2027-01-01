import pathlib,unittest
B=(pathlib.Path(__file__).resolve().parents[1] / "src")
class T(unittest.TestCase):
 def test_repair_usb_no_backtick_escape(self):
  s=(B/'Repair-USB.ps1').read_text(encoding='utf-8')
  self.assertNotIn('$nvRoot`',s);self.assertNotIn('$p1Root`',s)
  self.assertIn("$($nvRoot)tx.ini",s);self.assertNotIn("$($p1Root)tx.ini",s)
 def test_all_read_text_utf8(self):
  for f in B.glob('*.py'):
   self.assertNotIn('.read_text'+'()',f.read_text(encoding='utf-8'),f.name) if f.name!='test_repair_fix.py' else None
 def test_build_utf8(self):
  self.assertIn("PYTHONUTF8='1'",(B/'build-exe.ps1').read_text(encoding='utf-8'))
if __name__=='__main__':unittest.main()
