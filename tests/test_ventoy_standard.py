import pathlib, profiles, settings_model
H=(pathlib.Path(__file__).resolve().parents[1] / "src")
def test_every_usb_selectable():
    # plain/raw without ventoy, only ventoy, and system stick
    assert profiles.usb_state([])=="plain"
    assert profiles.usb_state(["Ventoy"])=="plain"
    assert profiles.usb_state(["VTOYEFI"])=="ventoy"
    assert profiles.usb_state(["VTOYEFI","NVUNLOCK"])=="system"
    assert profiles.identity_key("D:\\|g|100|1|plain")=="D"
    assert profiles.identity_key("|g|100|2|plain")=="Disk2"
    src=(H/"profiles.py").read_text(encoding='utf-8')
    assert "YUMIDRV" not in src
    assert "parts.Count -eq 2" not in src
    # Linux: USB without mount/Ventoy is listed
    dev=[{"name":"sdb","type":"disk","tran":"usb","size":100,"children":[]},
         {"name":"sda","type":"disk","tran":"sata","size":100,"children":[]}]
    out=profiles.linux_volumes(dev)
    assert len(out)==1 and "|plain|" in out[0]  # + Model name for GB label
def test_no_ventoy_setting():
    s=settings_model.defaults()
    assert "ventoy_menu" not in s["enabled"] and "ventoy_menu" not in s["config"]
    # Migrate old profiles that still contain ventoy_menu.
    s["enabled"]["ventoy_menu"]=False
    assert "ventoy_menu" not in settings_model.validate(s)["enabled"]
    studio=(H/"Studio.py").read_text(encoding='utf-8')
    assert "No prepared" not in studio
    assert "_mode == 'update' and _state != 'system'" in studio  # Update only for System-Stick
    assert "No saved profile" in studio
    assert "usb_mode.set('update' if ident.split('|')[4]=='system' else 'preserve')" in studio
