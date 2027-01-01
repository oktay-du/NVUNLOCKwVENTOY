import usb_modes,pathlib
H=(pathlib.Path(__file__).resolve().parents[1] / "src")
def test_modes():
 import unittest
 with unittest.TestCase().assertRaises(ValueError): usb_modes.validate("x")
 assert usb_modes.confirmations(32)==2 and usb_modes.confirmations(64)==3 and usb_modes.confirmations(256)==4
 for size,expected in [(63.99,2),(64,3),(199.99,3),(200,4)]:
  assert len(usb_modes.warnings("D",size,"recreate"))==expected
 assert "no formatting" in usb_modes.warnings("D",57,"update")[0]
def test_no_format_checkbox():
 assert "format_stick" not in (H/"settings_model.py").read_text(encoding='utf-8')
 s=(H/"Studio.py").read_text(encoding='utf-8');assert "usb_mode" in s and "Create-USB.ps1" in s and "Nothing is formatted" not in s
 assert "'VTOYCLI','/I'" in (H/"Create-USB.ps1").read_text(encoding='utf-8')
