
from pathlib import Path
C = (Path(__file__).resolve().parents[1] / "src" / "Create-USB.ps1").read_text(encoding="utf8")


def test_no_foreign_handles():
    assert "DuplicateHandle" not in C and "NtQuerySystemInformation" not in C


def test_no_defender_mutation():
    assert "MpPreference" not in C


def test_no_automount():
    assert "mountvol" not in C
