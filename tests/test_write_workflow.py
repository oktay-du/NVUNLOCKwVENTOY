"""Real file I/O on simulated volumes only."""
import json
import os
import shutil
import subprocess
import pytest

import flash_tools
import profiles
import rescue_store
import settings_model as sm
from usb_target import bind_pass_one
from test_usb_target import DISK


def test_first_write_update_idempotent(tmp_path,monkeypatch):
    p1,p3=tmp_path/"P1",tmp_path/"P3"
    p1.mkdir()
    p3.mkdir()
    state=sm.defaults()
    import rc7_assets as rc
    old=p3/rc.DIRECT
    old.parent.mkdir(parents=True)
    old.write_bytes(b"old rc7")
    monkeypatch.setattr(rc,"EFI_SHA",rc.sha(old.read_bytes()))
    state=rc.single_state(state)
    first=sm.render_tx_ini("E",state,1)
    second=sm.render_tx_ini("E",state,2)
    menu=sm.render_ventoy_cfg("E",state,False)
    def apply(seconds):
        return profiles.apply(p1,"Windows",seconds,"RTX 4060","W",set(),False,
            deploy=True,installer_settings=state,checks=["pci"],boot_files=(p3,second,menu,None))
    apply(15)
    assert (p3/"tx.ini").read_text(encoding="utf8")==second and DISK["guid"] not in second
    assert not (p1/"tx.ini").exists() and not old.exists() and (p3/rc.VENTOY).read_bytes()==b"old rc7"
    assert apply(15)=="Unchanged"
    apply(7)
    text=(p1/profiles.GRUB).read_text(encoding="utf8")
    assert text.startswith(profiles.MARK)
    assert "set timeout=7" in text
    assert "set pager=0\n    terminal_output console\n    lspci\n    sleep 4" in text
    assert text.index("sleep 4") < text.index("chainloader")
    assert text.count("set timeout=")==1 and "($vtoydev,3)/EFI/NVUNLOCK/" in text
    control=json.loads((p1/profiles.CFG).read_bytes())["control"]
    assert {"VTOY_DEFAULT_IMAGE":"F6>0"} in control
    assert {"VTOY_MENU_TIMEOUT":"7"} in control
    plan=json.loads((p1/profiles.PLAN).read_bytes())
    assert plan["installer_settings"]["config"]["unlocker_pass1"]["chain_target_disk"]==""
    (p1/profiles.GRUB).write_text("custom")
    with pytest.raises(ValueError):apply(10)
    assert (p1/profiles.GRUB).read_text(encoding="utf8")=="custom"


def test_legacy_and_hotkey(tmp_path):
    path=tmp_path/"menu"
    path.write_text(sm.render_ventoy_cfg("E",sm.defaults(),False))
    assert profiles.managed_menu(path)
    from recovery import RESCUE_MENU
    s=profiles.boot_menu(path.read_text(encoding="utf8"),"Windows",12,(),RESCUE_MENU.replace("@SIZE@","123"))
    assert s.count("--hotkey=9")==1 and "set timeout=12" in s


def test_rollback_both_partitions(tmp_path,monkeypatch):
    p1,p3=tmp_path/"P1",tmp_path/"P3"
    p1.mkdir()
    p3.mkdir()
    one,two=p3/"tx.ini",p1/"tx.ini"
    one.write_bytes(b"a")
    two.write_bytes(b"b")
    real=profiles.write
    def fail(path,data):
        real(path,data)
        if path==one and data==b"new":
            raise IOError("simulated readback fault")
    monkeypatch.setattr(profiles,"write",fail)
    with pytest.raises(IOError):
        profiles.commit_files(p1,{"tx.ini":(two,b"second"),"P3/tx.ini":(one,b"new")},lambda:None)
    assert one.read_bytes()==b"a" and two.read_bytes()==b"b"


def test_backup_restore_original(tmp_path):
    drive=tmp_path/"src"
    rom=drive/"BIOS-Tools"/"RX580"/"Original"/"card.rom"
    rom.parent.mkdir(parents=True)
    rom.write_bytes(b"preserved")
    backup=tmp_path/"backup"
    rescue_store.snapshot(drive,backup)
    next_drive=tmp_path/"dest"
    next_drive.mkdir()
    rescue_store.restore(backup,next_drive)
    dest=next_drive/rom.relative_to(drive)
    assert dest.read_bytes()==rom.read_bytes()
    dest.write_bytes(b"another original")
    with pytest.raises(FileExistsError):rescue_store.restore(backup,next_drive)


def test_validate_board(tmp_path,monkeypatch):
    raw=bytearray(1024)
    raw[:2]=b"\x55\xaa"
    raw[24]=64
    raw[64:72]=b"PCIR\xde\x10\xa0\x28"
    file=tmp_path/"test.rom"
    file.write_bytes(raw)
    library=tmp_path/"source"
    with pytest.raises(ValueError):rescue_store.register(file,"AMD","28A0-12345678",library)
    rescue_store.register(file,"NVIDIA","28A0-12345678",library)
    drive=tmp_path/"dest"
    drive.mkdir()
    import hashlib
    expected=hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(rescue_store,"TOOLS",{"NVIDIA":("test.zip","example.exe","",expected)})
    monkeypatch.setattr(rescue_store,"standard",lambda _:file)
    rescue_store.prepare(drive,library)
    assert (drive/"BIOS/Original/10DE-28A0-12345678.rom").read_bytes()==raw
    file.write_bytes(raw+b"x")
    with pytest.raises(FileExistsError):rescue_store.register(file,"NVIDIA","28A0-12345678",library)


@pytest.mark.skipif(os.name!="nt",reason="Windows argument parsing")
def test_command_roundtrip():
    for brand in ("NVIDIA","AMD"):
        args=flash_tools.arguments(brand,"flash",r"C:\A & B\my firmware.rom")
        assert flash_tools.split_args(subprocess.list2cmdline(args))==args
    assert flash_tools.split_args('-p 1 "C:\\A B\\a.rom"')==["-p","1",r"C:\A B\a.rom"]


@pytest.mark.skipif(not shutil.which("pwsh"),reason="PowerShell required")
def test_winpe_select():
    script=r"""
. ./src/Rescue-Menu.ps1 -LibraryOnly
$id='PCI\VEN_10DE&DEV_28A0&SUBSYS_01234567'
$db=@([pscustomobject]@{board='10DE-28A0-01234567';hash='a'*64})
if ((Select-NvRecovery @($id) $db).board -ne $db[0].board) {exit 1}
foreach ($ids in @(@($id,$id),@($id.Replace('01234567','76543210')), @())) {
    $denied=$false
    try {Select-NvRecovery $ids $db} catch {$denied=$true}
    if (!$denied) {exit 2}
}
exit 0
"""
    subprocess.run(["pwsh","-NoProfile","-NonInteractive","-Command",script],check=True)
