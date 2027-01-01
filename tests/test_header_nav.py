import pathlib
from header_nav import NAV_GROUPS, HEADER_SUBTITLE

def test_groups_and_labels():
    assert [g for g, _ in NAV_GROUPS] == ["Mods", "Start", "Tools", "Help"]
    keys = [k for _, items in NAV_GROUPS for k, _, _ in items]
    assert keys == ["app_mods", "library", "overview", "nahimic_windows", "software", "hardware",
                    "programs", "remote", "voice", "driver", "bios", "registry", "help"]
    for _, items in NAV_GROUPS:
        for key, label, tip in items:
            assert label and len(label) <= 22, (key, label)  # one row fits
            assert len(tip) >= 40, key  # real explanation, not a stub

def test_subtitle_explains_layout():
    assert "Tabs 1" in HEADER_SUBTITLE and "ACTIVE" in HEADER_SUBTITLE
    assert "INCOMPATIBLE" in HEADER_SUBTITLE

def test_studio_uses_unified_header():
    src = (pathlib.Path(__file__).resolve().parents[1] / "src" / "Studio.py").read_text(encoding="utf-8")
    assert "build_header(root" in src
    assert "pages_row" not in src and "Pages:" not in src
    for key in ("overview", "nahimic_windows", "software", "hardware",
                "programs", "driver", "bios", "registry", "help"):
        assert f"'{key}':" in src, key

if __name__ == "__main__":
    test_groups_and_labels(); test_subtitle_explains_layout(); test_studio_uses_unified_header()
    print("header-nav OK")
