"""Isolated fixtures. No SSH connections, drives, actual GPU or firmware."""
import json
import types
import pytest

import gpu_mods
import gpu_picker
import gpu_bench as bench
import remote_pc as remote
import mcp_server
import recovery
import profiles


@pytest.mark.parametrize("name",["RX 470","RX 570","RX 580"])
def test_polaris(name):
    assert gpu_mods.identify(name) == ("AMD","Polaris")
    assert {c.memory for c in gpu_picker.records({}, {}) if c.variant == name} >= {"4 GB","8 GB"}


def test_legacy():
    assert gpu_mods.identify("GeForce 7600 GT") == ("NVIDIA","G7x")
    profile = gpu_mods.plan("NVIDIA","G7x","Windows","legacy-video,legacy-retro")
    assert "hwdec=no" in profile["files"]["mpv.conf"]


def test_first_menu():
    menu = profiles.menu("Windows") + recovery.RESCUE_MENU.replace("@SIZE@", "538")
    opts = {"control":[{"VTOY_MENU_TIMEOUT":"8"},{"VTOY_DEFAULT_MENU_MODE":"0"},{"VTOY_DEFAULT_IMAGE":"F6>0"}]}
    recovery.check_first_menu(opts,menu,538)
    for bad in (menu.replace("--hotkey=9",""),menu+menu,menu.replace("538","99")):
        with pytest.raises(ValueError):
            recovery.check_first_menu(opts,bad,538)
    for settings in ({"control":opts["control"][:-1]},dict(opts,control_uefi=[])):
        with pytest.raises(ValueError):
            recovery.check_first_menu(settings,menu,538)


def test_fp8():
    lut = bench.magnitudes()
    assert len(lut)==127 and sorted(set(lut))==lut
    assert [lut[i] for i in (0,1,8,56,126)] == [0,2**-9,2**-6,1,448]
    assert "skipped" in bench.result([1,2],1000,float("nan"),0.1)


def test_compare():
    def sample(ms, **kw):
        info = dict(format="nv-gpu-1",gpu="demo",size=1024,index=0,backend="opencl",
                    runtime="1",driver="2",label="baseline",cases={"sample":{"ms":ms}})
        return json.dumps({**info,**kw})
    args = {"before":sample(3), "after":sample(2,label="candidate")}
    assert mcp_server.call("gpu_compare", args)["speedup"] == {"sample":1.5}
    for bad in (sample(-1),sample(False),sample(1,index=2),sample(1,size=2048),sample(1,driver="3")):
        with pytest.raises(ValueError):
            bench.compare(args["before"],bad)


def test_ssh_mock(monkeypatch,tmp_path):
    settings = tmp_path/"config"
    settings.write_text("Host *\nHost bench demo\nHost !invalid\n",encoding="utf8")
    monkeypatch.setattr(remote,"config",lambda fleet:settings)
    assert remote.hosts(True)==["bench","demo"]
    for host in ("-oFake", "u@-v", "demo && more", "a\n", "host;echo", "user@other@host"):
        with pytest.raises(ValueError):
            remote.ssh(host)
    assert remote.endpoint("demo","Windows",True,True)[-3:] == ["demo","nvunlock-cli.exe","mcp"]
    assert remote.endpoint("demo","Linux",True,True)[-3:] == ["demo","nvunlock","mcp"]
    def fake(cmd, input, **kwargs):
        assert "StrictHostKeyChecking=yes" in cmd and "BatchMode=yes" in cmd
        assert "ForwardAgent=no" in cmd and "ClearAllForwardings=yes" in cmd
        data = b'{"blockdevices":[]}\nNV_GPU_LIST\nRX 580' if b"lsblk" in input else b'{"gpus":["demo"]}'
        return types.SimpleNamespace(stdout=data,returncode=0)
    monkeypatch.setattr(remote.subprocess,"run",fake)
    assert remote.inspect("demo","Linux")["observations"]["gpus"] == ["RX 580"]
    assert remote.inspect("demo","Windows")["read_only"]
    assert remote.inspect("demo","Windows",diagnose=True)["observations"]["gpus"]==["demo"]
