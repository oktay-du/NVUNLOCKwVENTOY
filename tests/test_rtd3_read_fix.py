import unittest
from pathlib import Path
import registry_scripts as rs
class Rtd3ReadFix(unittest.TestCase):
    def test_properties_not_adapter(self):
        a=[{"desc":"Intel(R) UHD Graphics","provider":"Intel","value":None},
           {"desc":"NVIDIA GeForce RTX 4060 Laptop GPU","provider":"NVIDIA","value":0},
           {"desc":None,"provider":None,"value":None}]
        self.assertEqual(rs.rtd3_from_adapters(a),0)
    def test_missing_value_still_missing(self):
        a=[{"desc":"NVIDIA GeForce RTX 4060 Laptop GPU","provider":"NVIDIA","value":None}]
        self.assertIsNone(rs.rtd3_from_adapters(a))
    def test_wrong_value(self):
        self.assertEqual(rs.rtd3_from_adapters([{"desc":"NVIDIA RTX 2080","provider":"NVIDIA","value":1}]),1)
    def test_no_nvidia(self):
        self.assertIsNone(rs.rtd3_from_adapters([{"desc":"Intel UHD","provider":"Intel","value":0}]))
    def test_studio_rereads_after_apply(self):
        s=Path("src/Studio.py").read_text(encoding="utf-8")
        self.assertIn("Re-read Registry After Applying",s)
        self.assertIn("still missing or incorrect",s)
