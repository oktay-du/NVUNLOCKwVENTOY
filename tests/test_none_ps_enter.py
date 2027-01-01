"""0.36.0: None error, PS window Enter, profile unchanged/Import/List."""
import json, tempfile, unittest
from pathlib import Path
import profile_store, catalog, releases, settings_model, os_scripts, program_launcher
ROOT = (Path(__file__).resolve().parents[1] / "src")


class NonePsEnter(unittest.TestCase):
    def test_profile_unchanged_not_saved(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td); data = {"gpu": "x", "projects": []}
            p, changed = profile_store.save_named_if_changed("Test", data, base)
            assert changed and p.is_file()
            mtime = p.stat().st_mtime_ns
            p2, changed2 = profile_store.save_named_if_changed("Test", dict(data), base)
            assert not changed2 and p2.stat().st_mtime_ns == mtime  # Not stored
            assert profile_store.profile_unchanged("Test", data, base)
            _, changed3 = profile_store.save_named_if_changed("Test", {"gpu": "y"}, base)
            assert changed3

    def test_profile_import_and_delete(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "app"; src = Path(td) / "My Profile.json"
            src.write_text(json.dumps({"profile_name": "Imported", "gpu": "z"}))
            name, path, changed = profile_store.import_profile(src, base=base)
            assert (name, changed) == ("Imported", True) and path.is_file()
            assert profile_store.list_profiles(base) == ["Imported"]
            _, _, changed2 = profile_store.import_profile(src, base=base)
            assert not changed2  # Unaltered: Not newly stored
            profile_store.delete_profile("Imported", base)
            assert profile_store.list_profiles(base) == []

    def test_none_safe_catalog_releases(self):
        rows = [None, {"tag_name": None, "published_at": None},
                {"tag_name": "v1", "published_at": "2026-01-01T00:00:00Z", "assets": None}]
        assert catalog.select(rows, True)[0][2]["tag_name"] == "v1"
        try:
            releases.candidate("W/ff", "a/b", rows, True); assert False
        except ValueError:
            pass  # Not a none+str TypeError

    def test_deviations_migrates_old_state(self):
        assert settings_model.deviations({"enabled": {"self_signed_driver": True}}) == []

    def test_powershell_stays_open_until_enter(self):
        reg = (ROOT / "Apply-RegistryMods.ps1").read_text(encoding='utf-8')
        assert "Read-Host 'Press Enter to close'" in reg and "} catch {" in reg
        assert "Press Enter to close" in (ROOT / "Start.ps1").read_text(encoding='utf-8')
        assert "Press Enter to close" in (ROOT / "Fix-Check.ps1").read_text(encoding='utf-8')
        assert "Read-Host 'Press Enter to close'" in os_scripts.windows_ps1(settings_model.defaults())
        assert "-NoExit" in program_launcher.launch_command("x.ps1")

    def test_studio_traceback_log_and_profile_list(self):
        s = (ROOT / "Studio.py").read_text(encoding='utf-8')
        assert "last-error.log" in s and "Details are in the console" not in s
        assert "Profile unchanged - not saved again" in s
        assert "profile_list_window" in s and "<Button-3>" in s and "import_profile" in s
        assert "delete_profile" in s
