
from pathlib import Path
C = (Path(__file__).resolve().parents[1] / "src" / "Create-USB.ps1").read_text(encoding="utf8")


def test_no_preerase():
    assert "Clear-Disk" not in C and "Remove-PartitionAccessPath" not in C


def test_leave_readonly():
    assert "Set-Disk" not in C and "$current.IsReadOnly" in C


def test_no_unsafe_retry():
    assert C.count("Start-Process -FilePath $exe.FullName") == 1 and "$attempt" not in C
