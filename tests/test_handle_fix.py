
from pathlib import Path
C = (Path(__file__).resolve().parents[1] / "src" / "Create-USB.ps1").read_text(encoding="utf8")


def test_no_process_kill():
    assert "Stop-Process" not in C


def test_no_services():
    assert "Stop-Service" not in C and "Start-Service" not in C
