import help_pages as h
def test_pages():
    assert len(h.PAGES)==7
    t=h.all_text()
    for k in ["VTOYEFI", "GPT ID", "tx.ini", "Programs/", "BIOS/Tools/nvflash64.exe",
              "BIOS/Tools/amdvbflash.exe", "BIOS/Original", "ISO", "VHDX", "YUMI",
              "Update", "erase the entire drive", "subtracted from P1"]:
        assert k in t, k
    assert "Programs/Windows/atiflash.exe" not in t
def test_studio_button():
    from pathlib import Path as _P; s=_P('src/Studio.py').read_text(encoding='utf-8')+_P('src/header_nav.py').read_text(encoding='utf-8');assert 'Help / Structure' in s and 'help_pages.open_help' in s
