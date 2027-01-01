import pathlib, profiles
H=(pathlib.Path(__file__).resolve().parents[1] / "src")
def test_usb_label_shows_name_and_gb():
    # Not initialized: No letter, but name + GiB + GB
    l=profiles.usb_label("|guid|68719476736|1|plain|Example USB")
    assert l=="Disk 1 \u00b7 Example USB \u00b7 64.00 GiB (68.72 GB) \u00b7 Not initialized / No Ventoy",l
    l=profiles.usb_label("D:\\|guid|68719476736|1|system|Example USB")
    assert l.startswith("D: \u00b7 Example") and "64.00 GiB (68.72 GB)" in l and "Ventoy+NVUNLOCK" in l
    # Old identity without name field: Large but still visible
    assert "32.00 GiB" in profiles.usb_label("|guid|34359738368|2|plain")
    # Linux Model Name Lands on the Label
    out=profiles.linux_volumes([{"name":"sdb","type":"disk","tran":"usb","size":68719476736,"model":"Example USB","children":[]}])
    assert "Example USB" in profiles.usb_label(out[0]) and "64.00 GiB" in profiles.usb_label(out[0])
    studio=(H/"Studio.py").read_text(encoding='utf-8')
    assert "identities={usb_label(i):i for i in disks()}" in studio
    assert "ord(usb.get())" not in studio  # Label is no longer a letter

from pathlib import Path
C = (Path(__file__).resolve().parents[1] / "src" / "Create-USB.ps1").read_text(encoding="utf8")


def test_preserve_usb_guard():
    assert "/NOUSBCheck" not in C and "Get-NvReserve" in C
