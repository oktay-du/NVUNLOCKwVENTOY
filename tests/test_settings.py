import unittest
import settings_model as sm


class Defaults(unittest.TestCase):
    def test_standard_optional_on_risky_off(self):
        s = sm.defaults()
        for o in sm.OPTIONS:
            self.assertEqual(s["enabled"][o["key"]],
                             o["category"] in (sm.STANDARD, sm.OPTIONAL)
                             and o["key"] not in ("early_pcie_reconnect","reg_rebar_profile","lpp_unlocker_active"), o["key"])  # 0.63.0 rc7-dublets of

    def test_timers(self):
        s = sm.defaults()
        for k in ("unlocker_pass1", "unlocker_pass2"):
            self.assertEqual(s["config"][k]["countdown_seconds"], 0)
            self.assertFalse(s["config"][k]["wait_for_enter"])
        # Ventoy is standard of procedure, not setting/Config.
        self.assertNotIn("ventoy_menu", s["enabled"])
        self.assertNotIn("ventoy_menu", s["config"])

    def test_every_config_mod_has_page_data_and_command(self):
        for o in sm.OPTIONS:
            self.assertTrue(o["description"], o["key"])
            self.assertIn("start_command", o["config"], o["key"])


class DoubleConfirmation(unittest.TestCase):
    def test_risky_on_needs_two(self):
        s = sm.defaults()
        self.assertEqual(sm.required_confirmations("vix_loader", True), 2)
        for n in (0, 1):
            with self.assertRaises(ValueError):
                sm.apply_toggle(s, "vix_loader", True, n)
        self.assertTrue(sm.apply_toggle(s, "vix_loader", True, 2)
                        ["enabled"]["vix_loader"])
        # every click on ON again: Also off/On again 2
        s2 = sm.apply_toggle(s, "vix_loader", True, 2)
        s2 = sm.apply_toggle(s2, "vix_loader", False, 0)
        with self.assertRaises(ValueError):
            sm.apply_toggle(s2, "vix_loader", True, 1)

    def test_standard_off_needs_two_with_warning_text(self):
        s = sm.defaults()
        warnings = sm.toggle_warnings("unlocker_pass1", False)
        self.assertEqual(len(warnings), 2)
        self.assertIn("recommended settings", warnings[0])
        self.assertIn("leave this option enabled", warnings[0].lower())
        with self.assertRaises(ValueError):
            sm.apply_toggle(s, "unlocker_pass1", False, 1)
        self.assertFalse(sm.apply_toggle(s, "unlocker_pass1", False, 2)
                         ["enabled"]["unlocker_pass1"])

    def test_optional_off_needs_two(self):
        self.assertEqual(sm.required_confirmations("lact", False), 2)

    def test_safe_directions_need_none(self):
        self.assertEqual(sm.required_confirmations("unlocker_pass1", True), 0)
        self.assertEqual(sm.required_confirmations("lact", True), 0)
        self.assertEqual(sm.required_confirmations("vix_loader", False), 0)
        self.assertEqual(sm.toggle_warnings("vix_loader", False), [])


class ConfigPages(unittest.TestCase):
    def test_reset_config_restores_standard(self):
        s = sm.defaults()
        s["config"]["unlocker_pass1"]["countdown_seconds"] = 30
        s["config"]["unlocker_pass1"]["wait_for_enter"] = True
        s = sm.reset_config(s, "unlocker_pass1")
        self.assertEqual(s["config"]["unlocker_pass1"],
                         sm.default_config("unlocker_pass1"))

    def test_command_editable_but_not_empty(self):
        s = sm.defaults()
        s["config"]["lact"]["start_command"] = "lact daemon"
        sm.validate(s)
        s["config"]["lact"]["start_command"] = "  "
        with self.assertRaises(ValueError):
            sm.validate(s)

    def test_timer_range(self):
        s = sm.defaults()
        s["config"]["unlocker_pass1"]["countdown_seconds"] = 601
        with self.assertRaises(ValueError):
            sm.validate(s)

    def test_unknown_key_migrated_away(self):
        # Old profiles: Unknown/Removed keys fall away instead of
        # USB Writing with None/str-error to abort.
        s = sm.defaults()
        s["enabled"]["nope"] = True
        out = sm.validate(s)
        self.assertNotIn("nope", out["enabled"])


class Render(unittest.TestCase):
    def test_tx_ini_e_no_gpc_timer0(self):
        t = sm.render_tx_ini("E", sm.defaults(), 1)
        self.assertIn("i_know_what_i_am_doing = 0", t)
        self.assertNotIn("gpc_unlock", t)
        self.assertIn("continue booting immediately", t)

    def test_tx_ini_d_gpc_pass2_windows(self):
        t = sm.render_tx_ini("D", sm.defaults(), 2)
        self.assertIn("gpc_unlock = all-off", t)
        self.assertIn("bootmgfw.efi", t)
        self.assertNotIn("grubx64", t)

    def test_ventoy_10s_windows_mods(self):
        t = sm.render_ventoy_cfg("E", sm.defaults(), linux_detected=True)
        self.assertIn("set timeout=10", t)
        self.assertIn("Start Windows with Mods", t)
        self.assertIn("Start Linux with Mods", t)
        self.assertIn("Start Windows without Mods", t)
        self.assertIn("Start Linux without Mods", t)
        self.assertIn("Zagitta", t)

    def test_ventoy_no_linux_only_windows(self):
        t = sm.render_ventoy_cfg("E", sm.defaults(), linux_detected=False)
        self.assertIn("Start Windows with Mods", t)
        self.assertIn("Start Windows without Mods", t)
        self.assertNotIn("Start Linux", t)
        self.assertNotIn("Zagitta", t)

    def test_deviations(self):
        s = sm.apply_toggle(sm.defaults(), "reg_tdr_delay", True, 2)
        self.assertTrue(any("Risky" in d for d in sm.deviations(s)))
        self.assertEqual(sm.deviations(sm.defaults()), [])


class OsScopeConflicts(unittest.TestCase):
    def test_os_labels_only_mentioned(self):
        self.assertEqual(sm.os_label("zagitta_linux"), "Linux")
        self.assertEqual(sm.os_label("unlocker_pass1"), "Windows")
        self.assertEqual(sm.os_label("lact"), "Linux")
        self.assertEqual(sm.os_label("green_curve"), "Windows + Linux")
        for o in sm.OPTIONS:
            self.assertIn(o["os_scope"], sm.OS_LABELS, o["key"])

    def test_zagitta_and_nv_unlocker_simultaneous(self):
        # Linux on PC: Windows with nv-unlocker, Linux with Zagitta.
        s = sm.defaults()
        self.assertTrue(s["enabled"]["unlocker_pass1"])
        self.assertEqual(sm.conflicts_for(s, "zagitta_linux"), [])
        s = sm.apply_toggle(s, "zagitta_linux", True, 2)
        self.assertTrue(s["enabled"]["zagitta_linux"])
        self.assertTrue(s["enabled"]["unlocker_pass1"])
        self.assertTrue(s["enabled"]["unlocker_pass2"])

    def test_conflict_asks_yes_no_and_switches(self):
        s = sm.defaults()  # unlocker_pass1/2 ON
        conflicts = sm.conflicts_for(s, "alt_unlocker")
        self.assertEqual({c[0] for c in conflicts},
                         {"unlocker_pass1", "unlocker_pass2"})
        msg = sm.conflict_message("alt_unlocker", conflicts)
        self.assertIn("Deactivate", msg)
        self.assertIn("Yes", msg); self.assertIn("No", msg)
        with self.assertRaises(ValueError):  # No decision
            sm.apply_toggle(s, "alt_unlocker", True, 2)
        declined = sm.apply_toggle(s, "alt_unlocker", True, 2,
                               resolve_conflicts=False)
        self.assertEqual(declined, s)  # No: Everything undeclared
        accepted = sm.apply_toggle(s, "alt_unlocker", True, 2,
                             resolve_conflicts=True)
        self.assertTrue(accepted["enabled"]["alt_unlocker"])
        self.assertFalse(accepted["enabled"]["unlocker_pass1"])  # Modified
        self.assertFalse(accepted["enabled"]["unlocker_pass2"])
        # simple rear-view switchover: unlocker back on, old goes out
        reverted = sm.apply_toggle(accepted, "unlocker_pass1", True, 0,
                                  resolve_conflicts=True)
        self.assertTrue(reverted["enabled"]["unlocker_pass1"])
        self.assertFalse(reverted["enabled"]["alt_unlocker"])

    def test_same_os_conflict_disjoint_os_none(self):
        s = sm.apply_toggle(sm.defaults(), "zagitta_linux", True, 2)
        # alt_unlocker universal also disables Zagitta on Linux
        self.assertIn("zagitta_linux",
                      {c[0] for c in sm.conflicts_for(s, "alt_unlocker")})
        # nvidia-patch Linux vs NVClean-Preset Windows: No conflict
        self.assertEqual(sm.conflicts_for(s, "nvidia_patch"), [])


if __name__ == "__main__":
    unittest.main()


class RegistryMods(unittest.TestCase):
    def test_registry_standard_on_risky_off_windows(self):
        s = sm.defaults()
        for k in ("reg_rtd3", "reg_game_mode", "reg_hags",
                  "reg_mmcss_cpu_affinity", "reg_cpu_priority"):
            self.assertTrue(s["enabled"][k], k)
            self.assertEqual(sm.os_label(k), "Windows", k)
        for k in ("reg_cache_large_system", "reg_tdr_delay", "reg_mpo_off"):
            self.assertFalse(s["enabled"][k], k)
            self.assertEqual(sm.required_confirmations(k, True), 2, k)

    def test_rtd3_required_with_unlocker_but_independent(self):
        s = sm.defaults()  # unlocker ON
        with self.assertRaises(ValueError):  # Must: Not switched off
            sm.apply_toggle(s, "reg_rtd3", False, 2)
        # Independent: Unlocker off, then RTD3 alone/from possible
        s = sm.apply_toggle(s, "unlocker_pass1", False, 2)
        s = sm.apply_toggle(s, "unlocker_pass2", False, 2)
        s = sm.apply_toggle(s, "reg_rtd3", False, 2)
        self.assertFalse(s["enabled"]["reg_rtd3"])
        s = sm.apply_toggle(s, "reg_rtd3", True, 0)  # Alone
        self.assertTrue(s["enabled"]["reg_rtd3"])
        # Unlocker on activates RTD3 automatically (Must)
        s = sm.apply_toggle(s, "reg_rtd3", False, 2)
        s = sm.apply_toggle(s, "unlocker_pass1", True, 0,
                            resolve_conflicts=True)
        self.assertTrue(s["enabled"]["reg_rtd3"])

    def test_registry_plan_keys(self):
        plan = {r[0]: r for r in sm.registry_plan(sm.defaults())}
        self.assertIn("EnableRuntimePowerManagement", plan["reg_rtd3"][2])
        self.assertEqual(plan["reg_rtd3"][4], 0)
        self.assertIn("GameBar", plan["reg_game_mode"][1])
        self.assertIn("HwSchMode", plan["reg_hags"][2])
        self.assertNotIn("reg_tdr_delay", plan)  # Risky OFF

    def test_apply_script_backup_restore_risky_gate(self):
        import pathlib
        text = ((pathlib.Path(__file__).resolve().parents[1] / "src")
                / "Apply-RegistryMods.ps1").read_text(encoding='utf-8')
        for needle in ("EnableRuntimePowerManagement", "AllowAutoGameMode",
                       "HwSchMode", "SystemResponsiveness",
                       "Win32PrioritySeparation", "registry-backup.json",
                       "-Restore", "RiskyConfirmed", "Get-NvidiaAdapterKeys"):
            self.assertIn(needle, text, needle)

class LaptopPerformancePlusTest(unittest.TestCase):
    def test_lpp_standard_an_nahimic_standard(self):
        s=sm.defaults()
        lpp=[o for o in sm.OPTIONS if o["key"].startswith("lpp_")]
        self.assertEqual(len(lpp),37)
        for o in lpp:
            self.assertEqual(sm.os_label(o["key"]),"Windows")
            # NVUNLOCKwVENTOY correction: Nahimic not risky, no double
            # Acknowledgment, all enabled by default.
            # 0.63.0: lpp_unlocker_active already included in rc7, disabled
            self.assertEqual(s["enabled"][o["key"]],
                             o["key"] != "lpp_unlocker_active", o["key"])
            self.assertEqual(o["category"],sm.STANDARD)
            self.assertEqual(o["enable_warning"],"")
            self.assertLess(sm.required_confirmations(o["key"],True),2)
    def test_lpp_profiles_and_windows(self):
        s=sm.defaults()
        for k in ("lpp_profile_gaming","lpp_profile_mining","lpp_profile_ai","lpp_long_paths","lpp_storage_check","lpp_mouse_accel_off","lpp_advertising_id_off"):
            self.assertTrue(s["enabled"][k],k)
