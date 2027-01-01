import pathlib, tempfile
import settings_model as sm
import os_scripts

ROOT = (pathlib.Path(__file__).resolve().parents[1] / "src")

def test_registry_type_fix():
    ps1 = (ROOT / "Apply-RegistryMods.ps1").read_text(encoding='utf-8')
    assert "Set-ItemProperty" not in ps1.replace(
        "# Set-ItemProperty has no", "")
    assert "New-ItemProperty" in ps1 and "-PropertyType" in ps1

def test_tab4_no_notebook_mini_tabs():
    ui = (ROOT / "settings_ui.py").read_text(encoding='utf-8')
    assert "ttk.Notebook" not in ui
    assert "ScrollFrame" in ui and "Unlocker selection" in ui
    assert 'opt["key"] in (' in ui and '"alt_unlocker", "nvclean_preset"' in ui  # Not with Risky
    assert "RISKY_WHY" in ui

def test_scrollframe_wheel_dark():
    sf = (ROOT / "scrollframe.py").read_text(encoding='utf-8')
    assert "MouseWheel" in sf and "theme_bg" in sf
    assert "itemconfigure" in sf  # Full width, no white box

def test_os_scripts_usb():
    state = sm.defaults()
    reg = os_scripts.windows_reg(state)
    assert "HKEY_LOCAL_MACHINE" in reg and "dword:" in reg
    ps1 = os_scripts.windows_ps1(state)
    assert "-Only" in ps1 and "Rtd3" in ps1
    sh = os_scripts.linux_sh(state)
    assert "sudo" in sh and "Registry" in sh
    with tempfile.TemporaryDirectory() as d:
        out = os_scripts.write_to_usb(d, state)
        assert len(out) >= 3
        assert (pathlib.Path(d) / "Scripts/Windows/FirstBoot-Windows.ps1").exists()
        assert (pathlib.Path(d) / "Scripts/Windows/Registry-Mods.reg").exists()
        assert (pathlib.Path(d) / "Scripts/Linux/first-boot-linux.sh").exists()

def test_studio_responsive_and_scripts():
    st = (ROOT / "Studio.py").read_text(encoding='utf-8')
    assert "minsize(820,540)" in st and "ScrollFrame(panel)" in st
    assert "os_scripts.script_files" in st and "extra_files=script_files" in st
    assert "Scripts are copied to the drive" in st
