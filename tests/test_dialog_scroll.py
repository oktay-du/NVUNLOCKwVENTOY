"""0.38: Scroll-Dialog + Package selection logic (Screenshot-Fall D: RTX 4060)."""
import pathlib
ROOT=(pathlib.Path(__file__).resolve().parents[1] / "src")
def test_dialog_scroll_responsive():
    from scroll_dialog import dialog_size
    assert dialog_size(1920,1080)==(920,720)
    w,h=dialog_size(1024,600);assert w<=1024 and h<=600
    src=(ROOT/"scroll_dialog.py").read_text(encoding="utf-8")
    for x in ("Scrollbar","MouseWheel","<Return>","<Escape>","grab_set"):assert x in src
    studio=(ROOT/"Studio.py").read_text(encoding="utf-8")
    assert "ask_scroll(root,'USB drive',preview" in studio
    assert "messagebox.askyesno('Write on USB stick?'" not in studio
def test_package_selection_matches_latest():
    # Screenshot packages must be in the expected amount, although
    # status() Today 'Installable - USB...' instead of a plain USB label.
    from payloads import eligible,status
    from releases import resolvable
    keys={'curve','editor','fancontrol','ff','inspector','lhm','magpie','memtest','present','uefitool','basalt','usb'}
    gpu='28A0 | RTX 4060 Laptop GPU | 13B91462'
    elig=eligible(keys,'W',gpu)
    exp=resolvable(elig,'W')
    assert {'curve','editor','fancontrol','ff','inspector','lhm','magpie','memtest','present','uefitool'}<=exp,exp
    assert 'basalt' not in exp and 'usb' not in exp
    assert not status('editor','W',True,gpu).startswith('USB')  # The old test was broken
    src=(ROOT/"profiles.py").read_text(encoding="utf-8")
    assert "startswith('USB')" not in src and "resolvable(keys,oscode)" in src
def test_latest_uses_resolvable():
    src=(ROOT/"releases.py").read_text(encoding="utf-8")
    assert "sorted(resolvable(keys,oscode))" in src
if __name__=="__main__":
    test_dialog_scroll_responsive();test_package_selection_matches_latest();test_latest_uses_resolvable();print("ok")
