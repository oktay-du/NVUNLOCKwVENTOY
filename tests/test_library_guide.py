"""Offline workflow execution with a simulated GPU and disposable ROMs."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import headless as op
import library_actions as actions
import library_guide as guide
import library_install as install
import library_plan as plans
import mod_library
from library_steps import REFERENCE, WORK

CARD = ("1002:67DF", "12341002", "Radeon RX 570", "")


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(op, "HOME", tmp_path / "home")
    monkeypatch.setattr(op, "SYSTEM", "Windows")
    monkeypatch.setattr(op.catalog, "detect", lambda: [CARD])
    monkeypatch.setattr(op.secrets, "token_hex", lambda n: "ab" * n)
    monkeypatch.setattr(op, "run", lambda *a, **k: pytest.fail("Unexpected command"))
    monkeypatch.setattr(guide, "DESKTOP", False)


def respond(monkeypatch, *lines):
    responses = iter(lines)
    monkeypatch.setattr("builtins.input", lambda _: next(responses))


def plan(key):
    return plans.plan(key + ":steps", "Windows", "AMD", "Polaris")["steps"][0]


def progress():
    folder = next((op.HOME / "jobs").iterdir())
    return json.loads((folder / "progress.json").read_bytes()), json.loads(
        (folder / "status.json").read_bytes()
    )["state"]


def rom(path, byte=0, device=0x67DF):
    raw = bytearray(512)
    raw[:2] = b"\x55\xaa"
    raw[24] = 64
    raw[64:72] = b"PCIR\x02\x10" + device.to_bytes(2, "little")
    raw[80] = byte
    path.write_bytes(raw)
    return path


def test_reachable_workflows():
    assert len(WORK) == 265
    assert len(REFERENCE) == 54
    assert not (REFERENCE.keys() & (WORK.keys() | plans.RECIPES.keys()))
    for row in mod_library.entries():
        key = row["id"]
        if key not in WORK:
            continue
        work = row["workflow"]
        assert work["systems"] and work["guide"] and (work["manual"] or work["action"]), key
        gen = plans.GENERATIONS.get(key, ["Unknown"])[0]
        for system in work["systems"]:
            steps = plans.plan(key + ":steps", system, row["vendor"], gen)["steps"]
            assert len(steps) == 1 and steps[0]["method"] == "workflow", key
            if work["action"] == "encode":
                actions.video_args(key, "out", "/dev/dri/renderD128")


def test_wait_for_exit_and_save(monkeypatch, tmp_path):
    p = guide.Checkpoint(plan("bios-001"), CARD, tmp_path)
    original = rom(tmp_path / "in.rom")
    before = original.read_bytes()
    p.prepare(original)
    assert p.working != original and p.working.read_bytes() == before
    process = SimpleNamespace(poll=lambda: None)
    calls = []
    monkeypatch.setattr(guide, "binary", lambda name: tmp_path / "editor.exe")
    monkeypatch.setattr(op, "WIN", True)
    monkeypatch.setattr(
        guide.subprocess, "Popen", lambda cmd, **kwargs: calls.append(cmd) or process
    )
    p.launch()
    assert calls == [[tmp_path / "editor.exe"]]
    with pytest.raises(ValueError, match="Close"):
        p.finish()
    process.poll = lambda: 1
    with pytest.raises(RuntimeError):
        p.finish()
    process.poll = lambda: 0
    with pytest.raises(ValueError, match="saved"):
        p.finish()
    p.saved = p.working
    with pytest.raises(ValueError, match="No edits"):
        p.finish()
    p.saved = rom(tmp_path / "other.rom", 1, 0xFFFF)
    with pytest.raises(ValueError, match="PCI"):
        p.finish()
    p.saved = rom(tmp_path / "out.rom", 8)
    assert p.finish()["changed_bytes"] == 1
    assert (tmp_path / "candidate.rom").read_bytes() == p.saved.read_bytes()
    assert original.read_bytes() == before


def test_reject_changed_source(tmp_path):
    p = guide.Checkpoint(plan("bios-002"), CARD, tmp_path)
    source = rom(tmp_path / "in.rom")
    p.prepare(source)
    rom(source, 3)
    with pytest.raises(ValueError, match="Original changed"):
        p.finish()


def test_ssh_comparison(monkeypatch, tmp_path):
    respond(monkeypatch, str(rom(tmp_path / "in.rom")), str(rom(tmp_path / "out.bin", 2)), "d")
    monkeypatch.setenv("SSH_CONNECTION", "fixture")
    monkeypatch.setattr(guide, "DESKTOP", True)
    r = guide.execute(plan("amd-012"), CARD, tmp_path, tmp_path)
    assert r["status"] == "compared" and r["changed_bytes"] == 1
    assert not (tmp_path / "candidate.rom").exists()


@pytest.mark.parametrize("stage", ["preflight", "execute"])
def test_continue_skips_dependent_editor_not_other_tasks(stage, monkeypatch):
    def broken(*args):
        raise TypeError("intentional failure")

    monkeypatch.setattr(install, "preflight", lambda step: None)
    monkeypatch.setattr(install, "execute", broken)
    monkeypatch.setattr(install, stage, broken)
    lines = ["INSTALL ABABAB", "s"]
    if stage == "preflight":
        lines.reverse()
    respond(monkeypatch, "1", *lines, "d")
    install.menu("bios-001,bios-002,amd-021")
    history, status = progress()
    assert status == "finished with skips"
    assert [s["method"] for s in history["skipped"]] == ["portable", "workflow", "workflow"]
    assert [s["id"] for s in history["completed"]] == ["amd-021"]
    assert history["current"] is None and "TypeError" in history["errors"][0]["error"]


def test_retry_then_continue(monkeypatch):
    calls = []

    def execute(step, job):
        calls.append(step["value"])
        if len(calls) == 1:
            raise RuntimeError("temporary")
        return "fixture"

    monkeypatch.setattr(install, "preflight", lambda step: None)
    monkeypatch.setattr(install, "execute", execute)
    respond(monkeypatch, "1", "INSTALL ABABAB", "r", "s", "d")
    install.menu("bios-001,amd-021")
    history, status = progress()
    assert calls == ["polaris-editor"] * 2
    assert len(history["completed"]) == 2
    assert len(history["skipped"]) == 1 and history["skipped"][0]["method"] == "workflow"


def test_manual_skip_and_stop(monkeypatch):
    respond(monkeypatch, "1", "INSTALL ABABAB", "s", "")
    with pytest.raises(op.Cancelled):
        install.menu("amd-021,amd-061,amd-099")
    history, status = progress()
    assert status.startswith("incomplete")
    assert history["current"]["id"] == "amd-061"
    assert not history["completed"] and len(history["skipped"]) == 1


def test_failed_profile_dependency(monkeypatch, tmp_path):
    monkeypatch.setattr(op, "SYSTEM", "Linux")
    monkeypatch.setattr(install, "preflight", lambda s: None)

    def fail(*args):
        raise ValueError("No package")

    monkeypatch.setattr(install, "execute", fail)
    respond(monkeypatch, "1", str(tmp_path), "INSTALL ABABAB", "s", "APPLY")
    install.menu("amd-042,dxvk-60")
    assert not (tmp_path / "MangoHud.conf").exists()
    assert "60" in (tmp_path / "dxvk.conf").read_text(encoding="utf8")
    assert progress()[1] == "finished with skips"


def test_retry_adapter_change(monkeypatch):
    monkeypatch.setattr(install, "preflight", lambda s: None)

    def fail(*args):
        monkeypatch.setattr(op.catalog, "detect", lambda: [])
        raise ValueError("No package")

    monkeypatch.setattr(install, "execute", fail)
    respond(monkeypatch, "1", "INSTALL ABABAB", "r")
    with pytest.raises(ValueError, match="adapter changed"):
        install.menu("bios-001")


def test_video_action(monkeypatch, tmp_path):
    def fake(cmd, folder, **kwargs):
        assert "h264_amf" in cmd and "-n" in cmd
        Path(cmd[-1]).write_bytes(b"fixture")

    monkeypatch.setattr(actions, "capture", fake)
    result = guide.execute(plan("amd-116"), CARD, tmp_path, tmp_path)
    assert json.loads(Path(result["result"]).read_bytes())["result"]["size"] == 7
    assert result["status"] == "operation-completed"


def test_no_shell_and_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(actions.shutil, "which", lambda name: name)

    def fake(cmd, **kwargs):
        assert cmd == ["ffmpeg", "-hide_banner", "-encoders"] and not kwargs.get("shell")
        return SimpleNamespace(returncode=1, stdout=b"", stderr=b"fixture")

    monkeypatch.setattr(actions.subprocess, "run", fake)
    with pytest.raises(RuntimeError, match="fixture"):
        actions.capture(["ffmpeg", "-hide_banner", "-encoders"], tmp_path)


def test_sysfs_uses_selected_gpu(tmp_path):
    node = tmp_path / "card1"
    node.mkdir()
    for name, value in dict(
        vendor="0x1002",
        device="0x67df",
        subsystem_device="0x1234",
        subsystem_vendor="0x1002",
        pp_dpm_sclk="fixture",
        **{"class": "0x030000"},
    ).items():
        (node / name).write_text(value, encoding="utf8")
    assert actions.graphics(CARD, tmp_path)[0]["attributes"]["pp_dpm_sclk"] == "fixture"
    with pytest.raises(ValueError):
        actions.graphics(("1002:5678", *CARD[1:]), tmp_path)


def test_chain_previous_rom(monkeypatch, tmp_path):
    original = rom(tmp_path / "in.rom")
    first = rom(tmp_path / "one.rom", 1)
    second = rom(tmp_path / "two.rom", 2)
    respond(
        monkeypatch, "1", "INSTALL ABABAB", str(original), str(first), "d", "p", str(second), "d"
    )
    install.menu("bios-001:steps,bios-002:steps")
    (a, b) = progress()[0]["completed"]
    assert a["candidate_sha256"] == b["original_sha256"]
    assert Path(b["candidate"]).read_bytes() == second.read_bytes()
    assert original.read_bytes()[80] == 0


def test_mpt_copy(tmp_path):
    step = plans.plan("amd-005:steps", "Windows", "AMD", "RDNA1")["steps"][0]
    p = guide.Checkpoint(step, CARD, tmp_path)
    p.prepare(rom(tmp_path / "in.rom"))
    p.saved = tmp_path / "profile.mpt"
    p.saved.write_bytes(b"test profile")
    assert "profile_sha256" in p.finish()
    assert not (tmp_path / "candidate.rom").exists()


def test_steam_launch_options(monkeypatch, tmp_path):
    monkeypatch.setattr(actions, "graphics", lambda _: [{"address": "0000:01:00.0"}])
    result = actions.execute({"value": "amd-065", "action": "steam"}, CARD, tmp_path, tmp_path)
    assert Path(result).exists()
    assert (tmp_path / "launch-options.txt").read_text(
        encoding="utf8"
    ).strip() == "DRI_PRIME=pci-0000_01_00_0 %command%"


def test_offline_instructions_only(monkeypatch):
    monkeypatch.setattr(install, "execute", lambda *args: pytest.fail("No package"))
    respond(monkeypatch, "1", "INSTALL ABABAB", "d")
    install.menu("amd-021")
    assert progress()[0]["completed"][0]["status"] == "user-confirmed"
