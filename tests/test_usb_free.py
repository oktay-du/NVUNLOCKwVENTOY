
from pathlib import Path
C = (Path(__file__).resolve().parents[1] / "src" / "Create-USB.ps1").read_text(encoding="utf8")


def test_verified_ventoy():
    assert C.index("$code -ne") < C.index("New-Partition")


def test_prereqs_first():
    assert C.index("$maker.FullName -Family") < C.index("Start-Process -FilePath $exe.FullName")


def test_disk_binding():
    assert all(k in C for k in ("$ExpectedId","$ExpectedSize","$RecreateConfirmed","$current.IsBoot","$current.IsSystem"))


def test_copy_hash():
    assert "Copy-NvVerified" in C and "Get-FileHash -LiteralPath $dest" in C


def test_no_preliminary_config():
    assert "AppendAllText" not in C and "-Out $stage" in C
