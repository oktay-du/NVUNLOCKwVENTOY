"""Protocol and session tests. No USB device or elevated process required."""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import mcp_server as api
import studio_control as control


@pytest.mark.parametrize("name,args", [
    ("studio_usb", {"operation": "format"}),
    ("studio_usb", {"operation": "check", "disk": 1}),
    ("studio_profile", {"operation": "load", "name": "../file"}),
    ("studio_configure", {"mods": {"x": "false"}}),
    ("studio_configure", {"seconds": True}),
    ("studio_configure", {"seconds": -1}),
    ("studio_configure", {"ntfs_gib": float("nan")}),
    ("studio_registry", {"preset": "-File"}),
    ("gpu_config", {"dev": "0x23"}),
    ("model_answer", {"text": ""}),
    ("ui_navigate", {"route": "format"}),
])
def test_invalid(name, args):
    with pytest.raises(ValueError):
        api.call(name, args)


def test_unpaired():
    assert not api.call("studio_status", {})["paired"]
    for op in ("check", "boot", "update", "recreate"):
        with pytest.raises(ValueError, match="off"):
            api.call("studio_usb", {"operation": op})
    with pytest.raises(ValueError, match="off"):
        api.call("studio_registry", {})


def test_paired_link():
    link, studio = control.StudioLink(), control.Session()
    try:
        studio.start(link.pair()["code"], "FAKE")
        deadline = time.monotonic() + 6
        while link.conn is None and time.monotonic() < deadline:
            time.sleep(.005)
        assert link.conn
        studio.require_disk("FAKE", ["FAKE"])
        for selection, live in (("OTHER", ["OTHER"]), ("FAKE", [])):
            with pytest.raises(ValueError):
                studio.require_disk(selection, live)
        result = []
        def run():
            result.append(link.call("studio_usb", {"operation": "check"}))
        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        while worker.is_alive() and time.monotonic() < deadline:
            studio.poll(lambda name, args: [name, args["operation"]])
            worker.join(.01)
        assert result == [["studio_usb", "check"]]
        assert not link.call("studio_disconnect", {})["paired"]
    finally:
        studio.stop()
        link.close()


def test_rpc():
    req = dict(jsonrpc="2.0", method="tools/call", params={"name": "studio_status"})
    assert api.handle(req) is None
    assert api.handle(dict(req, id=False))["error"]["code"] == -32600
    msg = json.dumps(dict(req, id=2))
    data = "{bad\n" + json.dumps(req) + "\n" + msg + "\n" + msg + "\n"
    proc = subprocess.run([sys.executable, "cli.py", "--mcp"], input=data,
                          text=True, capture_output=True, check=True, timeout=25)
    bad, good, dup = map(json.loads, proc.stdout.splitlines())
    assert bad["error"]["code"] == -32700
    assert not json.loads(good["result"]["content"][0]["text"])["paired"]
    assert dup["error"]["code"] == -32600


def test_bridge(monkeypatch):
    if not Path("integrations/nvunlock_bridge.py").is_file():
        pytest.skip("Optional Jarvis module absent")
    from integrations import nvunlock_bridge as bridge
    monkeypatch.setattr(bridge, "SERVER", Path("mcp_server.py").resolve())
    monkeypatch.setattr(bridge, "ROOT", Path.cwd())
    def ask(messages):
        assert len(messages) == 2
        return '[{"name":"ui_routes","arguments":{}}]'
    try:
        assert "settings" in bridge.chat("/nvunlock ai list tabs", "a", ask)
        assert "GPU lock active" in bridge.chat("/nvunlock studio-registry", "b", ask, True)
        with pytest.raises(ValueError, match="recreate"):
            bridge.chat("/nvunlock ai list tabs", "a",
                        lambda _: '[{"name":"studio_usb","arguments":{"operation":"recreate"}}]')
        assert len(bridge.MCP.tools()) == len(api.TOOLS) == 28
        assert bridge.CHATS["a"] is not bridge.CHATS["b"]
    finally:
        bridge.close_all()
        bridge.CHATS.clear()


def test_conflict():
    import settings_model
    import device_profile
    with pytest.raises(ValueError):
        control.configure(settings_model.defaults(), {"rc7": True},
                          {next(iter(device_profile.RC7_SUPERSEDED)): True})
