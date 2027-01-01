"""Release checks using generated plans, never physical drives."""

import json
import subprocess
import sys
import os
from pathlib import Path
import pytest
import mcp_server
import ui_language as lang
from matrix_rain import glyph


@pytest.mark.parametrize("name", ["dev.rom", "boot.efi", "Private/db.py", "Backups/config.md",
                                  "profiles/export.json", ".env", "tx.ini", "user.pfx", "session.log"])
def test_private_files_are_not_release_inputs(name):
    from tools.check_release import inspect
    assert inspect(name, b"test") is not None


def test_credential_check():
    from tools.check_release import inspect
    assert inspect("example.py", b"ghp_" + b"A" * 36) == "credential"
    assert inspect("example.py", b"https://" + b"user:pass" + b"@example.org") == "credential URL"
    assert inspect("example.py", b"print(1)") is None


def test_diagnostic_import_normalizes_old_records(tmp_path, monkeypatch):
    import host_diagnostics as hd

    monkeypatch.setattr(hd, "DB", tmp_path / "test.sqlite3")
    old = {v: k for k, v in lang.translations("de")["legacy_diagnostic_names"].items()}
    data = dict(host="0" * 16, boot="", at="2025-01-01T00:00:00.000000Z",
                event=old["Observation"], status=old["mixed"], devices=[],
                media=dict(hd.EMPTY, route=old["local"]))
    assert hd.save([data]) == 1
    assert data["media"]["route"] == old["local"]
    row, = hd.history()
    assert (row["event"], row["status"], row["media"]["route"]) == ("Observation", "mixed", "local")
    with pytest.raises(ValueError):
        hd.checked(dict(data, media=dict(data["media"], route="bad-route")))


def test_matrix_moves_without_changing_controls():
    frames = [glyph(3, 2, n)[0] for n in range(64)]
    assert "" in frames and len(set(frames)) > 2


def test_new_label_in_writer_and_planner():
    plan = mcp_server.call("partition_plan", {"total_gib": 64, "ntfs": True})
    assert plan["partitions"][-1]["label"] == "DATA"
    assert plan["partitions"][-1]["number"] == 4
    assert "contents" in plan["partitions"][-1]
    writer = (Path(__file__).resolve().parents[1] / "src" / "Create-USB.ps1").read_text("utf-8-sig")
    assert "-NewFileSystemLabel 'DATA'" in writer
    assert "Ventoy,VTOYEFI,NVUNLOCK,DATA" in writer


def test_language_defaults_and_legacy_profile(monkeypatch, tmp_path):
    monkeypatch.delenv("NVUNLOCK_LANG", raising=False)
    monkeypatch.setattr(lang, "PREF", tmp_path / "unset")
    assert lang.selected() == "en"
    old = lang.translations("de")["legacy_off"]
    profile = {"config": {"unlocker_pass1": {"rebar_arm": old, "start_command": old}}}
    new = lang.normalize_legacy_settings(profile)["config"]["unlocker_pass1"]
    assert new == {"rebar_arm": "off", "start_command": old}
    assert profile["config"]["unlocker_pass1"]["rebar_arm"] == old


@pytest.mark.parametrize("code", ["de", "ar", "tr"])
def test_translations_do_not_change_protocol(code, monkeypatch):
    monkeypatch.setattr(lang, "LANGUAGE", code)
    assert lang.tr("Settings") != "Settings"
    assert lang.tr("4   Settings") == "4   " + lang.tr("Settings")
    assert lang.tr("NVUNLOCK.IMG") == "NVUNLOCK.IMG"
    env = dict(os.environ, NVUNLOCK_LANG=code, PYTHONUTF8="1")
    request = dict(jsonrpc="2.0", id=42, method="tools/list", params={})
    process = subprocess.run(
        [sys.executable, str((Path(__file__).resolve().parents[1] / "src" / "cli.py")), "--mcp"],
        input=json.dumps(request) + "\n",
        text=True,
        capture_output=True,
        env=env,
        check=True,
        timeout=20,
    )
    tools = json.loads(process.stdout)["result"]["tools"]
    assert tools == mcp_server.TOOLS and len(tools) == 30
    assert all(t["description"].isascii() for t in tools)
