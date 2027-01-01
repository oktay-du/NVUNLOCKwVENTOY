import pathlib
H=(pathlib.Path(__file__).resolve().parents[1] / "src")
def test_ventoy_standard_install():
 s=(H/"Create-USB.ps1").read_text(encoding='utf-8')
 assert "Ventoy2Disk.exe" in s and "'VTOYCLI','/I',\"/PhyDrive:" in s
 assert "'/GPT','/FS:EXFAT','/NOSB',\"/R:$reserveMB\"" in s
 assert "ventoy-1.1.19-windows.zip" in s
 assert "NVUNLOCK" in s and "512MB" in s
 # no more fake VTOYEFI, Ventoy installs itself
 assert "NewFileSystemLabel 'VTOYEFI'" not in s
 assert "Ventoy/YUMI still needs to be installed" not in s
