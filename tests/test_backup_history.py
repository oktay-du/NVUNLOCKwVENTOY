"""Exercise retention with synthetic files only, never change the host registry."""
from pathlib import Path
import shutil
import subprocess
import pytest

SRC = Path(__file__).resolve().parents[1] / "src"


def test_history_paths():
    for name in ("Apply-RegistryMods.ps1", "Install-SettingsUI.ps1", "Test-All.ps1"):
        script = (SRC / name).read_text("utf8")
        assert "Desktop\\" not in script and "GetFolderPath('Desktop')" not in script
    assert "BackupHistory.ps1" in (SRC / "Install-SettingsUI.ps1").read_text("utf8")


@pytest.mark.skipif(not shutil.which("pwsh"), reason="PowerShell required")
def test_history_rotation(tmp_path):
    registry = (SRC / "Apply-RegistryMods.ps1").read_text("utf8")
    paths = registry[registry.index("$historyRoot ="):registry.index("function Test-Admin {")]
    save = registry[registry.index("function Backup-Entries"):registry.index("if ($Restore) {", registry.index("function Backup-Entries"))]
    fixture = (SRC / "BackupHistory.ps1").read_text("utf8") + "\n" + save
    fixture += "\nfunction Get-RegValue { return 0 }\n" + r"""
    foreach ($kind in 'Settings','USB','Asus','Tests','AsusReports'){
        foreach ($i in 1..8) {
            $p = New-NvHistoryPath $kind
            if ($kind -in 'AsusReports','Tests') {
                Set-Content -LiteralPath $p -Value $i
            } else {
                [void][IO.Directory]::CreateDirectory((Join-Path $p 'sub'))
                Set-Content -LiteralPath (Join-Path $p 'sub/data') -Value $i
            }
            Complete-NvHistory $p
        }
        if (@(Get-ChildItem -LiteralPath (Split-Path $p -Parent)).Count -ne 5){throw "Rotation failed $kind"}
    }
    $p = New-NvHistoryPath Settings
    [void][IO.Directory]::CreateDirectory((Join-Path $p 'sub'))
    Complete-NvHistory $p
    if (Test-Path -LiteralPath $p){throw 'Empty snapshot left behind'}
    foreach ($i in 1..8) {
    """ + paths + r"""
        Backup-Entries @([pscustomobject]@{Path='fake'; Name="entry-$i"; Type='DWord'})
    }
    $dirs = @(Get-ChildItem -LiteralPath $historyRoot -Directory)
    if ($dirs.Count -ne 5){throw 'Registry history size'}
    $dir = (Get-Content -LiteralPath $latestFile -Raw).Trim()
    $latest = Get-Content -LiteralPath (Join-Path $dir 'registry-backup.json') -Raw | ConvertFrom-Json
    if ($latest.Name -ne 'entry-8'){throw 'Wrong registry snapshot'}
    """
    fixture = fixture.replace("[Environment]::GetFolderPath('LocalApplicationData')", "$PSScriptRoot")
    assert "LocalApplicationData" not in fixture and "Set-ItemProperty" not in fixture
    path = tmp_path / "history.ps1"
    path.write_text("$ErrorActionPreference='Stop'\n" + fixture, encoding="utf8")
    subprocess.run(["pwsh", "-NoProfile", "-File", str(path)], check=True, cwd=tmp_path)
