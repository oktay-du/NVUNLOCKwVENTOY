import pathlib, tempfile, unittest
import mod_matrix, profile_store, settings_model

class ProfileMatrix(unittest.TestCase):
    def test_uac_elevation_in_ps1(self):
        s = (pathlib.Path(__file__).resolve().parents[1] / "src" / "Apply-RegistryMods.ps1").read_text(encoding='utf-8')
        assert "RunAs" in s and "Invoke-Elevated" in s and "-NoProfile" in s
        assert "1223" in s  # UAC canceled
        assert "throw 'Admin Needs" not in s
        studio = (pathlib.Path(__file__).resolve().parents[1] / "src" / "Studio.py").read_text(encoding='utf-8')
        assert "run_registry_apply" in studio and "'-NoProfile'" in studio
        assert "Admin Needs?" not in studio

    def test_profile_save_name_and_standard(self):
        with tempfile.TemporaryDirectory() as d:
            data = {"gpu": "RTX 4060", "projects": []}
            p = profile_store.save_named("Standard RTX 4060 D", data, base=d)
            assert p.exists() and profile_store.load_named("Standard RTX 4060 D", base=d)["gpu"] == "RTX 4060"
            profile_store.save_standard(data, base=d)
            assert profile_store.load_standard(base=d)["gpu"] == "RTX 4060"
            assert "Standard" in profile_store.list_profiles(base=d)
            assert profile_store.sanitize_name('a/b:c') == "a-b-c"
            assert profile_store.default_profile_name("RTX 4060", "D") == "Standard RTX 4060 D"

    def test_profile_dialog_before_usb(self):
        s = (pathlib.Path(__file__).resolve().parents[1] / "src" / "Studio.py").read_text(encoding='utf-8')
        assert "Profile name for this selection" in s
        usb = s.split("def save(repair",1)[1].split("writing_usb = False",1)[0]
        assert "Registry before stick creation" not in s
        assert "run_registry_apply" not in usb and "rs.status_rows" not in usb
        assert usb.index("Profile name for this selection") < usb.index("result=apply(")
        layout = (pathlib.Path(__file__).resolve().parents[1] / "src" / "tab1_layout.py").read_text(encoding='utf-8')
        assert "Save profile (Name)" in layout and "Load my default" in layout

    def test_matrix_merge_disjoint_and_same_value(self):
        plan = mod_matrix.merge_plan({"unlocker_pass1", "unlocker_pass2", "reg_rtd3", "green_curve"}, "40")
        assert set(plan["active"]) == {"unlocker_pass1", "unlocker_pass2", "reg_rtd3", "green_curve"}
        assert not plan["conflicts"]  # BOOTX64 merged with the same value rc7, rest disjunct
        assert any("BOOTX64" in t for t, *_ in plan["merged"])

    def test_matrix_conflict_winner_rest_stays(self):
        # 0.63.0: Conflict Losers Red Deactivated (vix_flash disabled by
        # vix_loader), Winners remain active.
        plan = mod_matrix.merge_plan({"vix_loader", "vix_flash", "reg_rtd3"}, "40")
        assert "vix_loader" in plan["active"]
        assert "vix_flash" in dict(plan["disabled"])
        assert "reg_rtd3" in plan["active"]

    def test_matrix_incompatible_disabled_not_loaded(self):
        plan = mod_matrix.merge_plan({"unlocker_pass1", "nvstraps_rebar", "rebaruefi", "zagitta_linux"}, "40")
        assert plan["active"] == ["unlocker_pass1"]
        assert {k for k, _ in plan["disabled"]} == {"nvstraps_rebar", "rebaruefi", "zagitta_linux"}
        txt = mod_matrix.render_matrix(plan)
        assert "INCOMPATIBLE" in txt and "boot disabled" in txt

    def test_defaults_standard_an_matrix_clean(self):
        st = settings_model.defaults()
        en = {k for k, v in st["enabled"].items() if v}
        plan = mod_matrix.merge_plan(en, "40")
        assert not plan["disabled"] and not plan["conflicts"]
        out, _ = mod_matrix.optimal_state(st, "40")
        assert out["enabled"]["reg_rtd3"] and out["enabled"]["unlocker_pass1"]
