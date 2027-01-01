"""Tab 1 UI: groups GPU -> Profile -> USB -> Partitions, clear labels."""
import pathlib

import tab1_layout as t1

STUDIO = (pathlib.Path(__file__).resolve().parents[1] / "src" / "Studio.py").read_text(encoding="utf-8")


def test_group_order_profile_directly_after_gpu():
    keys = [k for k, _, _ in t1.GROUPS]
    assert keys == ["gpu", "profile", "usb", "partitions"]


def test_every_group_described():
    for _k, title, desc in t1.GROUPS:
        assert title and len(desc) > 40


def test_profile_buttons_clear_labels_and_tooltips():
    for key in t1.PROFILE_ORDER:
        label, tip = t1.BUTTONS[key]
        assert label and len(tip) > 30
    assert t1.BUTTONS["repair"][0] == "Repair Ventoy menu"
    assert t1.BUTTONS["standard"][0] == "Load my default"


def test_studio_wiring():
    for key in ("gpu", "profile", "usb", "partitions"):
        assert f"t1.group(panel,'{key}')" in STUDIO
    # profile bar lives in the profile group, not loose at Tab-1 bottom
    assert "profilebar=line(profile_group)" in STUDIO
    assert "profilebar=line()\n" not in STUDIO
    for key in t1.PROFILE_ORDER:
        assert f"t1.action_button(profilebar,'{key}'" in STUDIO
    # old loose target device block and cryptic labels are gone
    assert "Target device" not in STUDIO
    assert "button(profilebar,'Repair menu'" not in STUDIO
    assert "t1.action_button(second,'rescan',rescan)" in STUDIO
