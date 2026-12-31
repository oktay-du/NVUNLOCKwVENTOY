import unittest
from ui_logic import *
class T(unittest.TestCase):
 def test_iso(self): self.assertIn("No special YUMI-ISO",ISO_HELP)
 def test_decision(self):
  self.assertEqual(stick_decision("2080","4060"),"ask");self.assertEqual(stick_decision("4060","4060"),"load")
 def test_defaults_dual(self):
  items=[{"key":"lact"},{"key":"curve"},{"key":"bad"}]
  m=lambda k,o,f:k!="bad";pin=lambda k,o,p:True
  self.assertEqual(default_keys(items,"RTX 4060",m,pin),{"lact","curve"})
 def test_status(self): self.assertIn("Dual-boot",status_label("Other OS / GPU","L","W"))
if __name__=="__main__":unittest.main()
