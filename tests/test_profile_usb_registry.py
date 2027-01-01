import pathlib, usb_pick
D=(pathlib.Path(__file__).resolve().parents[1] / "src")
def test_pick():
    assert usb_pick.pick('D',{'D':'x','E':'y'})==('ok','D')
    assert usb_pick.pick('',{'D':'x'})==('auto','D')
    assert usb_pick.pick('',{'D':'x','E':'y'})[0]=='ask'
    assert usb_pick.pick('',{})==('none',[])
def test_studio_asks_usb_first():
    s=(D/'Studio.py').read_text(encoding='utf-8')
    assert 'Choose prepared YUMI stick' not in s
    for action in ('Loading profile file','Load my default profile','Load profile from list'):
        assert "ensure_usb('"+action not in s
    assert "ensure_usb('Profile + Write packages on USB stick')" in s
def test_registry_dotnet_no_provider():
    r=(D/'Apply-RegistryMods.ps1').read_text(encoding='utf-8')
    assert 'New-ItemProperty -Path' not in r and 'Set-ItemProperty' not in r.split('function Set-RegValue')[1].split('function Backup')[0]
    assert 'Registry]::LocalMachine' in r and 'CreateSubKey' in r and 'HKEY_LOCAL_MACHINE' in r
    assert "Get-RegValue $e.Path $e.Name" in r
