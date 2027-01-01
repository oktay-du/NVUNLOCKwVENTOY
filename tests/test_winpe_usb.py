import pathlib
HERE=(pathlib.Path(__file__).resolve().parents[1] / "src")
def read(n):return (HERE/n).read_text(encoding='utf-8',errors='ignore')
def test_winpe_built_before_format():
    s=read('Studio.py');assert 'ensure_pe' in s and s.index('ensure_pe')<s.index("Create-USB.ps1")
    r=read('recovery.py');assert 'def ensure_pe' in r and 'Build-WinPE.ps1' in r
    b=read('Build-WinPE.ps1');assert 'linkid=2289980' in b and 'linkid=2289981' in b and 'OptionId.DeploymentTools' in b and 'Rescue.iso' in b
    assert (HERE/'Rescue-Menu.ps1').exists()
    pr=read('profiles.py');assert 'stage_pe(root)' in pr

from pathlib import Path
C = (Path(__file__).resolve().parents[1] / "src" / "Create-USB.ps1").read_text(encoding="utf8")


def test_install_failure_stops():
    assert "No automatic retry" in C and "Clear-Disk" not in C
