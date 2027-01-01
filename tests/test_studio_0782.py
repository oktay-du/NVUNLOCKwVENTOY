"""Regression fixtures run without hardware, admin rights, networking or reboot."""
import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

import bootchain
import delivery
import fix_status
import host_diagnostics as diag
import local_boot
import mcp_server
import mod_steps as ms
import os_scripts
import profiles
import rc7_assets as rc
import settings_model as sm
import usb_modes


def test_layer_order_selection_and_conflicts():
    opts={"layers":[dict(name="Main",files={"base.ini":"original","sub/data.json":"{}"},skip=[]),
                    dict(name="Later",files={"Base.ini":"later","options.cfg":"opt","skip.ini":"x"},skip=["skip.ini"])]}
    files,steps,notes=ms.overlay(opts)
    assert len(steps)==3 and b"original" in files.values() and b"opt" in files.values() and "Skipped" in notes[0]
    files2,steps2,notes2=ms.overlay(dict(opts,mode="chain"))
    assert len(steps2)==4 and b"later" in files2.values() and "last value" in notes2[0]
    assert next(iter(files2)).split("/")[2]!=next(iter(files)).split("/")[2]
    opts["layers"].reverse()
    assert b"later" in ms.overlay(opts)[0].values()


@pytest.mark.parametrize("path",["../evil.ini","/main.cfg","C:/boot.ini","LPT1.ini","a//b.txt",
                                  "trick.exe","setup.ps1","x.cfg:ads.txt","a\\b.cfg","file.ini."])
def test_unsafe_mod_paths(path):
    with pytest.raises(ValueError):ms.valid_path(path)


def test_registry_selection_and_duplicates():
    state=sm.defaults()
    state["enabled"].update(reg_game_mode=True,reg_mmcss_cpu_affinity=True)
    plan={"skip":["GameMode.1","Performance.GameMode.1"],"order":["Mmcss.4","Performance.GameMode.2","GameMode.2"]}
    assert ms.tokens(state,plan)[:2]==["Mmcss.4","GameMode.2"]
    assert ms.tokens(state,plan).count("GameMode.2")==1
    assert ms.tokens(state,dict(plan,mode="chain")).count("GameMode.2")==2
    text=os_scripts.windows_reg(state,plan)
    assert "AllowAutoGameMode" not in text and "AutoGameModeEnabled" in text and '"Affinity"=dword:' in text
    with pytest.raises(ValueError):ms.validate({"order":["GameMode.1","GameMode.1"]})
    with pytest.raises(ValueError):ms.validate({"skip":["Rtd3"]})


def test_package_actions(tmp_path,monkeypatch):
    key="curve"
    data=b"harmless sample data"
    rel="GPU-Tools/W/curve/1.0/Setup.exe"
    selection=dict(os="W",session=[],packages={key:dict(file=rel,sha256=rc.sha(data))})
    assert delivery.rows(selection,None)[0]["action"]=="usb"
    opts={"other":True,"packages":{key:"copy"}}
    files=delivery.files(selection,opts)
    assert b"-Key curve" in files["Target-PC.txt"]
    for name,content in {**files,rel:data}.items():profiles.write(profiles.safe(tmp_path,name),content)
    if shutil.which("pwsh") and __import__("sys").platform=="win32":
        monkeypatch.setenv("LOCALAPPDATA",str(tmp_path/"pc"))
        cmd=["pwsh","-NonInteractive","-NoProfile","-File",str(tmp_path/"Scripts/Windows/Target-PC.ps1"),"-Key",key]
        subprocess.run(cmd+["-WhatIf"],check=True,timeout=20)
        assert not (tmp_path/"pc").exists()
        subprocess.run(cmd,check=True,timeout=20)
        assert next((tmp_path/"pc").rglob("Setup.exe")).read_bytes()==data
        (tmp_path/rel).write_bytes(b"changed")
        assert subprocess.run(cmd,timeout=20).returncode!=0
    opts["packages"][key]="setup"
    assert delivery.rows(selection,opts)[0]["action"]=="setup"
    selection["packages"][key]["file"]=rel.replace("Setup.exe","tool.zip")
    with pytest.raises(ValueError):delivery.rows(selection,opts)


def test_verdict_precedes_incidental_words():
    assert fix_status.parse_ssdiag("something locked\nVERDICT [turing]: UNLOCKED (live)\n")["unlock"] is True
    assert fix_status.parse_ssdiag("VERDICT: LOCKED\nVERDICT: UNLOCKED")["unlock"] is None
    assert fix_status.parse_ssdiag("VERDICT: inconclusive\nmaybe unlocked")["unlock"] is None


def measurement(status="UNLOCKED"):
    return (status,diag.parse_gpus("GPU 1: NVIDIA Sample\nGPU 1 PCI: 10de:28a0 SUBSYS 13b91462 BDF 01:00.0\n"
                       "GPU 1 driver: 23.40.19.234 (551.21)\nGPU 1 RTD3: EnableRuntimePowerManagement = 0\n"))


def test_local_history_no_attribution_until_confirmed(tmp_path,monkeypatch):
    monkeypatch.setattr(diag,"DB",tmp_path/"private.sqlite")
    host="abcde12345678900"
    boot=(host,"20261231130000")
    media=dict(diag.EMPTY,route="Ventoy",config="b"*64)
    diag.record("Prepared",media,measurement(),boot)
    diag.record("Observation",media,measurement(),boot)
    assert not mcp_server.call("diagnostic_compare",{})
    assert len(mcp_server.call("diagnostic_history",{}))==2
    reboot=(host,"20261231140000")
    observation=diag.record("Observation",media,measurement(),reboot)
    assert "Before the restart" in diag.changes(observation,diag.history())[0]
    assert not diag.changes(dict(observation,host="0000000000000000"),diag.history())
    assert "New Windows startup" in " ".join(diag.advice(observation,diag.history()))
    for _ in range(2):diag.record("Confirmed start",media,measurement(),reboot)
    assert diag.comparison(diag.history())[0]["boots"]==1
    diag.record("Confirmed start",media,measurement("LOCKED"),reboot)
    group=diag.comparison(diag.history())[0]
    assert group["mixed"]==1 and group["unlocked"]==0
    export=tmp_path/"report.json"
    diag.export_file(export)
    monkeypatch.setattr(diag,"DB",tmp_path/"other.sqlite")
    assert diag.import_file(export)==6 and diag.import_file(export)==0
    assert all(r["imported"] for r in diag.history())
    rows=json.loads(export.read_bytes())
    rows["records"][0]["cmd"]="untrusted text"
    export.write_text(json.dumps(rows),encoding="utf8")
    with pytest.raises(ValueError):diag.import_file(export)
    assert len(diag.history())==6


def test_direct_volume_and_target_ownership(tmp_path,monkeypatch):
    fake=b"test-efi"
    monkeypatch.setattr(rc,"EFI_SHA",rc.sha(fake))
    target={"guid":"lab"}
    payload={rc.DIRECT:fake,"fw.bin":b"example"}
    config="chain_target = "+rc.WINDOWS
    rec=local_boot.direct_records(tmp_path,target,payload,config)
    profiles.commit_files(tmp_path,rec,lambda:None)
    assert local_boot.inspect_direct(tmp_path,target)[rc.DIRECT]==rc.sha(fake)
    assert profiles.commit_files(tmp_path,local_boot.direct_records(tmp_path,target,payload,config),lambda:None)=="Unchanged"
    (tmp_path/"tx.ini").write_text("modified",encoding="ascii")
    with pytest.raises(ValueError):local_boot.direct_records(tmp_path,target,payload,config)


def test_old_loader_restored_on_publish_error(tmp_path,monkeypatch):
    old=tmp_path/rc.DIRECT
    profiles.write(old,b"rc7")
    monkeypatch.setattr(rc,"EFI_SHA",rc.sha(b"rc7"))
    records=rc.usb_records(tmp_path,"chain_target = "+rc.WINDOWS)
    records["menu"]=(tmp_path/"menu",b"x")
    def progress(pct,key):
        if key=="menu":raise ValueError("test interruption")
    with pytest.raises(ValueError):profiles.commit_files(tmp_path,records,lambda:None,progress)
    assert old.read_bytes()==b"rc7"
    assert not (tmp_path/rc.VENTOY).exists() and not (tmp_path/"tx.ini").exists()


def test_single_pass_windows_and_iso():
    state=rc.single_state(sm.defaults())
    assert sm.render_tx_ini("D",state,2).count(rc.WINDOWS)==1
    assert bootchain.simulate(["boot","select_iso"])==["firmware->ventoy","ventoy->iso"]
    assert bootchain.simulate(["boot","select_windows_mods"])==["firmware->ventoy","ventoy->unlocker->windows"]
    assert bootchain.simulate(["boot","select_windows"])[1]=="ventoy->windows"
    menu=sm.render_ventoy_cfg("E",state,False)
    assert menu.count("chainloader ($vtoydev,3)/"+rc.VENTOY)==1
    assert "NVUNLOCK2" not in menu


def test_read_only_local_comparison():
    gb=1024**3
    layout=dict(number=0,os="C",osSize=500*gb,diskSize=512*gb,min=461*gb,osFree=80*gb,extent=1024**2,
                esp="",secure="unknown",encrypted="unknown",map=[],separate=[],existing=[],spare=[])
    assert "computationally possible" in local_boot.plan(layout)
    fat=dict(number=0,root="Q:\\",label="DATA")
    layout["existing"]=[fat]
    assert [k for k,_ in local_boot.targets(layout).values()]==["system","once"]
    with pytest.raises(ValueError):
        local_boot.direct_install(layout,"existing",fat,{}, {})
    assert len(local_boot.targets(dict(layout,existing=[dict(fat,number=1)])))==3
    assert "No need to shrink Windows" in local_boot.plan(dict(layout,extent=40*gb))
    with patch("subprocess.run") as run:
        with pytest.raises(ValueError):local_boot.direct_install(layout,"system",{}, {}, {})
        run.assert_not_called()


def test_preserve_guard():
    with patch("subprocess.run") as run:
        with pytest.raises(ValueError):usb_modes.preserve_report("D:\\|demo|123|2|system")
        run.assert_not_called()
    assert "Experimental" in usb_modes.render("D",32,"preserve")
    script=(Path(__file__).resolve().parents[1] / "src" / "Create-USB.ps1").read_text(encoding="utf8")
    assert script.count("Start-Process -FilePath $exe.FullName")==1
    assert script.index("Get-NvDataManifest")<script.index("Resize-Partition")<script.index("'/NonDest'")<script.index("$vp=Start-Process")
    assert "Restore-NvParagon" in script.split("finally {")[-1]


@pytest.mark.skipif(not shutil.which("pwsh"),reason="PowerShell required")
def test_layout_and_services():
    subprocess.run(["pwsh","-NoProfile","-NonInteractive","-File",str((Path(__file__).resolve().parents[1] / "src" / "Test-LayoutFixtures.ps1"))],
                   timeout=30,check=True)
