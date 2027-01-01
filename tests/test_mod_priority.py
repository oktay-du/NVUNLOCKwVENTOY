"""MOD-PRIORITAET 0.63.0: rc7 Highest Priority, Contains red."""
import json, unittest
from incompatible import compatibility, boot_module_compatibility, superseded_reason, SUPERSEDED_BY_RC7
from mod_matrix import merge_plan, optimal_state
import settings_model as sm

ITEMS = {x["key"]: x for x in json.load(open("src/catalog.json",encoding="utf-8"))}
RC7 = ["16", "20", "30", "40"]

class ModPrioritaetRot(unittest.TestCase):
    def test_rc7_duplicates_marked(self):
        for fam in RC7:
            for key in SUPERSEDED_BY_RC7:
                if key in ITEMS:
                    ok, reason = compatibility(ITEMS[key], fam)
                    self.assertFalse(ok, (key, fam)); self.assertIn("rc7", reason)

    def test_2080_and_4060(self):
        for gpu in ("20", "40"):
            for key in ("zag", "tur", "universal", "zihao", "aar", "tray",
                        "rebar", "rebaruefi", "rebar138", "usb477"):
                self.assertFalse(compatibility(ITEMS[key], gpu)[0], (key, gpu))

    def test_rc7_and_unique_features_remain(self):
        for fam in RC7:
            self.assertTrue(compatibility(ITEMS["usb"], fam)[0])      # rc7 itself
            self.assertTrue(compatibility(ITEMS["enc"], fam)[0])      # NVENC not in rc7
            self.assertTrue(compatibility(ITEMS["vixwin"], fam)[0])   # TGP not in rc7
            self.assertTrue(compatibility(ITEMS["diag"], fam)[0])     # ssdiag Verify
            self.assertTrue(compatibility(ITEMS["curve"], fam)[0])
            self.assertTrue(compatibility(ITEMS["editor"], fam)[0])

    def test_priority_limited_to_rc7(self):
        self.assertEqual(superseded_reason("rebaruefi", "10"), "")
        self.assertTrue(compatibility(ITEMS["rebaruefi"], "10")[0])

    def test_matrix_marks_conflicts(self):
        enabled = {"unlocker_pass1", "unlocker_pass2", "alt_unlocker",
                   "zagitta_linux", "nvstraps_rebar", "rebaruefi",
                   "early_pcie_reconnect", "reg_rebar_profile",
                   "lpp_unlocker_active", "reg_rtd3", "nvidia_patch",
                   "vix_loader"}
        for fam in RC7:
            plan = merge_plan(enabled, fam)
            disabled = {k for k, _ in plan["disabled"]}
            self.assertTrue({"alt_unlocker", "zagitta_linux", "nvstraps_rebar",
                    "rebaruefi", "early_pcie_reconnect", "reg_rebar_profile",
                    "lpp_unlocker_active"} <= disabled, (fam, disabled))
            self.assertIn("unlocker_pass1", plan["active"])
            self.assertIn("reg_rtd3", plan["active"])       # Must with rc7, stays
            self.assertIn("nvidia_patch", plan["active"])   # NVENC not in rc7
            self.assertIn("vix_loader", plan["active"])     # TGP not in rc7
            for k, reason in plan["disabled"]:
                self.assertIn("rc7", reason, (k, reason))

    def test_optimal_state_disables_duplicates(self):
        state = sm.defaults()
        for k in ("alt_unlocker", "zagitta_linux", "early_pcie_reconnect"):
            state["enabled"][k] = True
        out, plan = optimal_state(state, "20")
        self.assertFalse(out["enabled"]["alt_unlocker"])
        self.assertFalse(out["enabled"]["zagitta_linux"])
        self.assertFalse(out["enabled"]["early_pcie_reconnect"])
        self.assertTrue(out["enabled"]["unlocker_pass1"])

    def test_boot_module_arguments(self):
        # Studio calls with 4th argument - may not deliver more True
        self.assertFalse(boot_module_compatibility("rebar", "20", True, {"ventoy": True})[0])
        self.assertFalse(boot_module_compatibility("zag", "20", True, {})[0])
        self.assertTrue(boot_module_compatibility("usb", "20", True, {})[0])

if __name__ == "__main__":
    unittest.main()

class Ergaenzung(unittest.TestCase):
    def test_selectable_without_rc7(self):
        # GTX10: No RC7 -> Rebaruefi selectable; RTX50: No RC7 ->
        # Alternative Unlocker + NVOC + Vix selectable, not red.
        self.assertTrue(compatibility(ITEMS["rebaruefi"], "10")[0])
        plan = merge_plan({"alt_unlocker", "rebaruefi"}, "10")
        self.assertIn("alt_unlocker", plan["active"])
        self.assertIn("rebaruefi", plan["active"])
        plan = merge_plan({"alt_unlocker"}, "50")
        self.assertIn("alt_unlocker", plan["active"])
        self.assertTrue(compatibility(ITEMS["nvoc"], "50")[0])
        self.assertTrue(compatibility(ITEMS["enc"], "50")[0])

    def test_conflict_loser_marked(self):
        # vix_loader disables vix_flash. Show the conflict in red.
        plan = merge_plan({"vix_loader", "vix_flash"}, "40")
        disabled = dict(plan["disabled"])
        self.assertIn("vix_flash", disabled)
        self.assertIn("deactivated by vix_loader", disabled["vix_flash"])
        self.assertIn("vix_loader", plan["active"])
        # alt_unlocker vs zagitta without rc7: Old wins, zagitta red
        plan = merge_plan({"alt_unlocker", "zagitta_linux"}, "20")
        self.assertIn("zagitta_linux", dict(plan["disabled"]))

    def test_optional_features_allowed_with_rc7(self):
        optional = {o["key"] for o in sm.OPTIONS
                    if o["category"] == sm.OPTIONAL}
        enabled = optional | {"unlocker_pass1", "unlocker_pass2"}
        for fam in ("20", "40"):
            plan = merge_plan(enabled, fam)
            for key in optional:
                self.assertIn(key, plan["active"], (key, fam))
