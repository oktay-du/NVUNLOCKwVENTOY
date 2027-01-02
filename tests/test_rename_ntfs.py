import pathlib, unittest
import partitions as p
HERE = (pathlib.Path(__file__).resolve().parents[1] / "src")

class RenameNtfsTest(unittest.TestCase):
    def test_name_everywhere(self):
        for f in ("Studio.py", "cli.py", "mcp_server.py", "Install-SettingsUI.ps1", "Start.ps1"):
            t = (HERE / f).read_text(encoding="utf-8")
            self.assertIn("NVUNLOCKwVENTOY", t, f)
            self.assertNotIn("NVMODwVentoy", t.replace("C:\\AI\\NVMODwVentoy",""), f)  # old path only migration
    def test_default_off_three_partitions(self):
        plan = p.plan(64)
        self.assertFalse(plan["ntfs"]["enabled"])
        self.assertEqual([x["label"] for x in plan["partitions"]], ["Ventoy", "VTOYEFI", "NVUNLOCK"])
    def test_ntfs_rest_at_end(self):
        plan = p.plan(64, {"enabled": True, "gib": 0})
        last = plan["partitions"][-1]
        self.assertEqual((last["number"], last["label"], last["fs"]), (4, "DATA", "NTFS"))
        self.assertEqual(plan["partitions"][0]["gib"], 6)
        self.assertEqual(sum(x["gib"] for x in plan["partitions"]) + 6/1024, 64)  # GPT and alignment
    def test_ntfs_fixed_size_and_too_big(self):
        plan = p.plan(64, {"enabled": True, "gib": 20})
        self.assertEqual(plan["partitions"][-1]["gib"], 20)
        with self.assertRaises(ValueError):
            p.plan(64, {"enabled": True, "gib": 60})
    def test_question_tab1_tab5_studio(self):
        t = (HERE / "Studio.py").read_text(encoding="utf-8")
        self.assertIn("Own NTFS data partition at end", t)
        self.assertIn("ntfs_plan_text()", t)
        self.assertIn("ntfs_partition=ntfs_option()", t)
    def test_cli_mcp_partition_plan(self):
        self.assertIn("partition-plan", (HERE / "cli.py").read_text(encoding='utf-8'))
        self.assertIn("partition_plan", (HERE / "mcp_server.py").read_text(encoding='utf-8'))

if __name__ == "__main__":
    unittest.main()
