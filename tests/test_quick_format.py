import pathlib, re
S=((pathlib.Path(__file__).resolve().parents[1] / "src")/"Create-USB.ps1").read_text(encoding='utf-8')
def test_quick_only():
    lines=[l for l in S.splitlines() if l.strip().startswith("Format-Volume") or ";Format-Volume" in l]
    assert len(lines)==2, lines
    assert all("-Full" not in l for l in lines)
    code="\n".join(l for l in S.splitlines() if not l.strip().startswith("#"))
    assert "clean all" not in code.lower()
    assert not re.search(r"format\.com", S, re.I)
def test_log_says_quick():
    assert "Fast mode (QuickFormat)" in S
    assert "No slow full format" in S
