"""No host package managers, remote sessions, or actual hardware."""

import hashlib
import io
import json
from pathlib import Path
import zipfile

import pytest
import cli
import headless as op
import library_install as install
import library_plan as plans
import library_portable as portable
import mcp_server
import mod_library
import remote_pc


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(op, "HOME", tmp_path / "operator")
    monkeypatch.setattr(op, "run", lambda *_a, **_k: pytest.fail("Unexpected execution"))
    monkeypatch.setattr(op, "require_admin", lambda: None)
    monkeypatch.setattr(
        op.catalog, "detect", lambda: [("1002:67DF", "12341002", "Radeon RX 570", "")]
    )
    monkeypatch.setattr(op.secrets, "token_hex", lambda n: "ab" * n)


def respond(monkeypatch, *lines):
    answers = iter(lines)
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))


def test_every_install_path_is_reachable():
    counts = {}
    for item in mod_library.entries():
        key = item["id"]
        for system, components in item["install"].items():
            assert system in item["scope"].split(",")[0]
            generation = plans.GENERATIONS.get(
                key, {"AMD": ["Polaris"], "Intel": ["Xe-HPG"], "NVIDIA": ["Ada"]}[item["vendor"]]
            )[0]
            steps = plans.plan(key, system, item["vendor"], generation)["steps"]
            assert components == [
                s["method"] + "/" + s["value"] for s in steps if s["method"] != "workflow"
            ], key
            counts[key] = True
    assert len(counts) == 244
    assert len([key for key in counts if not key.startswith("bios-")]) == 237


def test_plan_mix_and_skip():
    p = plans.plan(
        "amd-031,amd-032,amd-033,amd-125,amd-042,amd-045,dxvk-30,nv-117", "Linux", "AMD", "Polaris"
    )
    assert [s["value"] for s in p["steps"]] == [
        "io.github.ilya_zlobintsev.LACT",
        "mangohud",
        "hud-time",
        "hud-gpu",
        "gamescope",
        "scope-60",
    ]
    assert {s["id"] for s in p["skipped"]} == {"amd-032", "amd-033", "amd-125", "dxvk-30", "nv-117"}
    assert "gpu_stats" in p["files"]["MangoHud.conf"]
    assert "gamescope -r 60" in p["files"]["launch-options.txt"]


def test_order_profiles_and_packages():
    p = plans.plan(
        "amd-033,amd-031,amd-042:package,amd-117:profile,decode-cpu,video-detail",
        "Linux",
        "AMD",
        "Polaris",
        "chain",
    )
    assert [s["value"] for s in p["steps"]] == [
        "corectrl",
        "mangohud",
        "decode-cpu",
        "video-detail",
    ]
    assert "hwdec=no" in p["files"]["mpv.conf"]
    assert "lanczos" in p["files"]["mpv.conf"]
    assert "MangoHud.conf" not in p["files"]
    assert plans.plan("amd-117:profile,decode-cpu", "Linux", "AMD", "Polaris")["files"] == {
        "mpv.conf": "hwdec=vaapi\n"
    }


def test_bios_editor_shared_independent_steps():
    assert not plans.plan("amd-008", "Windows", "AMD", "RDNA3")["steps"]
    p = plans.plan("bios-001,bios-002,amd-008,amd-009", "Windows", "AMD", "Polaris")
    assert len(p["steps"]) == 5 and p["steps"][0]["value"] == "polaris-editor"
    assert p["steps"][0]["bytes"] == 24759
    assert len(p["skipped"]) == 3 and not p["files"]
    assert "ONE CLICK TIMING PATCH" in mod_library.search("bios-001")["items"][0]["guide"]


@pytest.mark.parametrize(
    "invalid",
    [
        "nv-102",
        "amd-042;whoami",
        "amd-042,amd-042",
        "-oProxyCommand",
        "amd-042:exe",
        "amd-042\n",
        "nv-141",
        "unknown",
        "../x",
    ],
)
def test_fixed_ids_only(invalid):
    with pytest.raises(ValueError):
        remote_pc.manage_command("lab", "Linux", action="install", selection=invalid)


def test_ssh_command_and_cli(monkeypatch, capsys):
    cmd = remote_pc.manage_command(
        "rig", "Linux", action="install", selection="amd-042:profile,dxvk-60", mode="chain"
    )
    assert cmd[-8:] == [
        "nvunlock",
        "manage",
        "--action",
        "install",
        "--selection",
        "amd-042:profile,dxvk-60",
        "--mode",
        "chain",
    ]
    assert "StrictHostKeyChecking=yes" in cmd
    assert (
        cli.main(
            [
                "mod-plan",
                "amd-042",
                "--system",
                "Linux",
                "--vendor",
                "AMD",
                "--generation",
                "Polaris",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out) == mcp_server.call(
        "mod_plan", dict(selection="amd-042", system="Linux", vendor="AMD", generation="Polaris")
    )


def test_config_install_and_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(op, "SYSTEM", "Linux")
    app = tmp_path / "app"
    app.mkdir()
    old = b"\xef\xbb\xbf# preserve\r\nvolume=90\r\nhwdec=no\r\n[other]\r\nhwdec=no\r\n"
    (app / "mpv.conf").write_bytes(old)
    respond(monkeypatch, "1", str(app), "INSTALL ABABAB")
    install.menu("amd-117:profile")
    assert (app / "mpv.conf").read_bytes() == old.replace(b"hwdec=no", b"hwdec=vaapi", 1)
    job = next((op.HOME / "jobs").iterdir())
    assert (job / "mpv.conf").read_bytes() == old
    assert json.loads((job / "status.json").read_bytes())["state"] == "finished"


def test_apt_dry_run_and_interruption(monkeypatch):
    monkeypatch.setattr(op, "SYSTEM", "Linux")
    calls = []

    def simulate(command, **kw):
        assert "--no-remove" in command and "--simulate" in command
        calls.append(command[-1])
        return "Inst test [1.2] (1.3 unstable)"

    monkeypatch.setattr(install.subprocess, "check_output", simulate)
    respond(monkeypatch, "1", "")
    with pytest.raises(ValueError, match="dependency"):
        install.menu("amd-041")
    assert calls == ["radeontop"] and not op.HOME.exists()


def test_stop_on_failed_component(monkeypatch):
    monkeypatch.setattr(op, "SYSTEM", "Linux")
    monkeypatch.setattr(install, "preflight", lambda _: None)
    calls = []

    def execute(step, job):
        calls.append(step["value"])
        if len(calls) == 2:
            raise RuntimeError("fixture")
        return step["value"]

    monkeypatch.setattr(install, "execute", execute)
    respond(monkeypatch, "1", "INSTALL ABABAB", "")
    with pytest.raises(RuntimeError, match="fixture"):
        install.menu("amd-041,amd-043,amd-191")
    assert calls == ["radeontop", "goverlay"]
    progress = json.loads(next(op.HOME.glob("jobs/*/progress.json")).read_bytes())
    assert progress["current"]["value"] == "goverlay" and len(progress["completed"]) == 1


def test_changed_adapter(monkeypatch):
    monkeypatch.setattr(op, "SYSTEM", "Windows")
    monkeypatch.setattr(install, "preflight", lambda _: None)
    monkeypatch.setattr(install, "execute", lambda *args: pytest.fail("Target changed"))
    calls = iter([op.catalog.detect(), []])
    monkeypatch.setattr(op.catalog, "detect", lambda: next(calls))
    respond(monkeypatch, "1", "INSTALL ABABAB")
    with pytest.raises(ValueError, match="adapter changed"):
        install.menu("amd-024")


def test_commands(monkeypatch):
    monkeypatch.setattr(install, "executable", lambda name: name)
    assert install.winget("install", "TechPowerUp.GPU-Z") == [
        "winget.exe",
        "install",
        "--id",
        "TechPowerUp.GPU-Z",
        "--source",
        "winget",
        "--exact",
        "--no-upgrade",
        "--silent",
    ]
    assert "--no-remove" in install.apt_command("mpv", True)


@pytest.mark.parametrize("path", ["../a", "/absolute", "folder/CON.txt", "a\\b", "a:stream"])
def test_archive_paths(path, tmp_path):
    archive = tmp_path / "tool.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(path, b"file")
    if "\\" in path:
        archive.write_bytes(archive.read_bytes().replace(b"a/b", b"a\\b"))
    with pytest.raises(ValueError):
        portable.unpack(archive, tmp_path / "out")


def test_portable_install(monkeypatch):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("bin/tool.txt", b"portable")
    raw = data.getvalue()
    spec = dict(
        repo="owner/repo",
        tag="v1",
        name="fixture.zip",
        digest="sha256:" + hashlib.sha256(raw).hexdigest(),
        size=len(raw),
    )
    monkeypatch.setattr(portable, "asset", lambda *_: spec)

    class File(io.BytesIO):
        url = "https://example.invalid/fixture.zip"

    monkeypatch.setattr(portable.urllib.request, "urlopen", lambda *a, **kw: File(raw))
    dest = Path(portable.install("portable", "example"))
    assert (dest / "bin/tool.txt").read_bytes() == b"portable"
    assert portable.install("portable", "example") == str(dest)
    spec["digest"] = "sha256:" + "1" * 64
    with pytest.raises(ValueError, match="Integrity"):
        portable.install("portable", "example")
    assert list((op.HOME / "apps").iterdir()) == [dest]
