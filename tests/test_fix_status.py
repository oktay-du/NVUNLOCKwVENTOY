import unittest, settings_model as sm, fix_status as fx
class T(unittest.TestCase):
    def test_ssdiag(self):
        self.assertTrue(fx.parse_ssdiag("VERDICT UNLOCKED")["unlock"])
        self.assertFalse(fx.parse_ssdiag("LOCKED")["unlock"])
    def test_registry_status(self):
        st=sm.defaults(); rep=fx.registry_status(st, {"reg_game_mode":1})
        d={r["key"]:r["status"] for r in rep}
        self.assertEqual(d["reg_game_mode"],"ok"); self.assertEqual(d["reg_hags"],"missing")
    def test_format_warnings(self):
        self.assertEqual(fx.format_warnings(32)["confirmations"],2)
        self.assertEqual(fx.format_warnings(128)["confirmations"],3)
        self.assertEqual(fx.format_warnings(256,is_ssd=True)["confirmations"],4)
        self.assertFalse(fx.format_warnings(512,bus="NVMe",removable=False)["allowed"])
    def test_partition_256(self):
        p=fx.partition_plan(256, reserve_ntfs_gib=100)
        self.assertEqual(p["efi_partitions"],2); self.assertEqual(len(p["partitions"]),4)
        self.assertIn("F2", p["partitions"][3]["contents"])
        self.assertAlmostEqual(sum(x["gib"] for x in p["partitions"]),256,places=1)
    def test_ntfs_p1(self):
        self.assertEqual(fx.partition_plan(64,data_fs="NTFS")["partitions"][0]["fs"],"NTFS")
    def test_fix_offers_missing(self):
        rep=fx.fix_report(sm.defaults(), {}, ssdiag_text="LOCKED")
        self.assertTrue(rep["missing"]); self.assertTrue(rep["available_fixes"])
if __name__=="__main__": unittest.main()
