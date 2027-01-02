"""All device and vendor calls are mocked. No network or elevated operations."""

import hashlib
import json
import pytest

import headless as op
import headless_bios as bios
import headless_media as media
import remote_pc


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(op, "HOME", tmp_path / "account")
    monkeypatch.setattr(op, "require_admin", lambda: None)
    monkeypatch.setattr(op, "run", lambda *a, **k: pytest.fail("Unexpected command"))
    monkeypatch.setattr(remote_pc, "system", lambda name: "ssh")
    monkeypatch.setattr(op.secrets, "token_hex", lambda n: "ab" * n)


def answer(monkeypatch, *values):
    it = iter(values)
    monkeypatch.setattr("builtins.input", lambda prompt: next(it))


def test_ssh_terminal():
    cmd = remote_pc.manage_command("owner@rig", "Windows", action="partition")
    assert cmd[-5:] == ["owner@rig", "nvunlock-cli.exe", "manage", "--action", "partition"]
    assert "-t" in cmd and "StrictHostKeyChecking=yes" in cmd and "ForwardAgent=no" in cmd
    assert remote_pc.manage_command("rig", "Linux", persist=True)[-7:] == [
        "tmux",
        "new-session",
        "-A",
        "-s",
        "nvunlock-maintenance",
        "nvunlock",
        "manage",
    ]
    for host, action in [("-F", "bios"), ("rig", "bios | cmd"), ("a b", None)]:
        with pytest.raises(ValueError):
            remote_pc.manage_command(host, "Linux", action=action)
    with pytest.raises(ValueError):
        remote_pc.manage_command("rig", "Windows", persist=True)


def test_tty_only(monkeypatch):
    monkeypatch.setattr(op.sys.stdin, "isatty", lambda: False)
    with pytest.raises(ValueError, match="terminal"):
        op.main("history")


def test_unsafe_path(tmp_path):
    with pytest.raises(ValueError):
        op.inside(tmp_path, "../bad")


def test_cancelled(monkeypatch):
    answer(monkeypatch, "YES")
    with pytest.raises(op.Cancelled), op.approved("mods", {}):
        pytest.fail("Must never start")
    assert not op.HOME.exists()


def test_script_changed(monkeypatch):
    name = "check.ps1" if op.WIN else "check.sh"
    script = op.HOME / "scripts" / name
    script.parent.mkdir(parents=True)
    script.write_text("# reviewed")

    def reply(prompt):
        if prompt.startswith("Type"):
            script.write_text("# changed")
            return "RUN ABABAB"
        return "1"

    monkeypatch.setattr("builtins.input", reply)
    with pytest.raises(ValueError, match="Script changed"):
        op.scripts()
    assert "incomplete" in next(op.HOME.glob("jobs/*/status.json")).read_text(encoding="utf-8")


def test_registry(monkeypatch):
    import studio_control

    calls = []
    monkeypatch.setattr(op, "WIN", True)
    monkeypatch.setattr(op, "run", lambda args: calls.append(args))
    answer(monkeypatch, str(studio_control.REGISTRY.index("GameMode") + 1), "")
    with pytest.raises(op.Cancelled):
        op.registry()
    assert len(calls) == 1 and "GameMode" in calls[0] and calls[0][-1] == "-WhatIf"


def test_mod_rollback(tmp_path):
    folder = tmp_path / "app"
    folder.mkdir()
    (folder / "mpv.conf").write_bytes(b"old")
    plan = op.mod_plan(folder, {"mpv.conf": "new", "dxvk.conf": "value"})
    (folder / "dxvk.conf").write_bytes(b"edited")
    with pytest.raises(ValueError, match="changed"):
        op.install_mods(folder, plan, tmp_path / "job")
    assert (folder / "mpv.conf").read_bytes() == (tmp_path / "job/mpv.conf").read_bytes() == b"old"
    assert (folder / "dxvk.conf").read_bytes() == b"edited"


def test_unique_gpu():
    one = ("1002:67DF", "12341002")
    assert bios.board([one, ("8086:1122", "Unknown")]) == "1002-67DF-12341002"
    for cards in [[one, one], [], [("AAAA", "Unknown")], [(None, None)], [("AAAA", "00000000")]]:
        with pytest.raises(ValueError):
            bios.board(cards)


def rom(key, tag):
    data = bytearray(512)
    data[:2] = b"\x55\xaa"
    data[24] = 32
    data[32:36] = b"PCIR"
    data[36:38] = int(key[:4], 16).to_bytes(2, "little")
    data[38:40] = int(key[5:9], 16).to_bytes(2, "little")
    data[100] = tag
    return bytes(data)


@pytest.mark.parametrize("key", ["1002-67DF-12341002", "10DE-28A0-456710DE"])
@pytest.mark.parametrize(
    "case", ["ok", "cancel", "bad_backup", "changed", "wrong_rom", "same", "readback"]
)
def test_bios_sequence(tmp_path, monkeypatch, key, case):
    tool = tmp_path / "vendor"
    tool.write_bytes(b"fake")
    images = op.HOME / "images"
    images.mkdir(parents=True)
    new = rom("1002-1234" if case == "wrong_rom" else key, 2)
    digest = hashlib.sha256(new).hexdigest()
    (images / (key + ".rom")).write_bytes(new)
    (images / (key + ".sha256")).write_text(digest)
    calls = []
    monkeypatch.setattr(bios, "identity", lambda: "changed" if calls and case == "changed" else key)
    monkeypatch.setattr(bios, "utility", lambda vendor: (tool, op.file_hash(tool)))

    def fake(args, cwd):
        assert args[0] == tool
        name = args[-1]
        calls.append(name)
        if name == "candidate.rom":
            assert (cwd / "before.sha256").is_file()
            assert (cwd / name).read_bytes() == new
            assert args[1:-1] == ([] if key.startswith("10DE") else ["-p", "0"])
        else:
            assert args[1:-1] == (["--save"] if key.startswith("10DE") else ["-s", "0"])
            data = (
                new
                if case == "same" or (name == "after.rom" and case != "readback")
                else rom(key, 1)
            )
            (cwd / name).write_bytes(b"bad" if case == "bad_backup" else data)

    monkeypatch.setattr(op, "run", fake)
    answer(
        monkeypatch,
        "3",
        "BACKUP ABABAB",
        "" if case == "cancel" else "FLASH " + key + " " + digest[:12],
    )
    if case in ("changed", "wrong_rom", "bad_backup", "readback"):
        with pytest.raises(ValueError):
            bios.menu()
    else:
        bios.menu()
    assert calls == (
        []
        if case == "wrong_rom"
        else ["before.rom", "candidate.rom", "after.rom"]
        if case in ("ok", "readback")
        else ["before.rom"]
    )


DISK = "E:\\|fixture|12345|7|plain|Example"


def test_disk_modes():
    cfg = {"route": "tu10x", "maker_family": "20"}
    empty = {"style": "GPT", "partitions": []}
    assert media.modes(DISK, empty) == ["new"]
    assert media.modes(DISK, dict(empty, partitions=[{}])) == ["keep"]
    assert media.modes(DISK, dict(empty, partitions=[{}, {}])) == []
    system = DISK.replace("plain", "system")
    assert media.modes(system, dict(empty, partitions=[{}] * 3)) == ["update"]
    create = media.windows_args(DISK + "|internal", cfg, None)
    assert {"-RequireEmpty", "-RecreateConfirmed", "-SeparateDisk"} <= set(create)
    keep = media.windows_args(DISK, cfg, dict(Guid="id", SizeBefore=123, SizeAfter=100))
    assert "-PreserveConfirmed" in keep and "-RecreateConfirmed" not in keep
    assert media.match_device(DISK, [system]) == system
    for rows in [[system + "|internal"], [system, system], [system.replace("12345", "44444")]]:
        with pytest.raises(ValueError):
            media.match_device(DISK, rows)


def test_windows_disk_changed(monkeypatch):
    monkeypatch.setattr(media, "windows_devices", lambda: [DISK])
    monkeypatch.setattr(media.catalog, "detect", lambda: [("28A0", "123410DE", "RTX", "")])
    layouts = iter([{"style": "GPT", "partitions": [], "size": 64 * 1024**3}, {"partitions": [1]}])
    monkeypatch.setattr(media, "windows_layout", lambda _: next(layouts))
    answer(monkeypatch, "1", "1", "1", "", "NEW DISK 7 ABABAB")
    with pytest.raises(ValueError, match="Disk or GPU changed"):
        media.windows_menu()


def test_protected_disk(monkeypatch):
    monkeypatch.setattr(
        media.subprocess,
        "check_output",
        lambda *a, **kw: json.dumps(dict(uid="other", size=12345, bus="USB")),
    )
    with pytest.raises(ValueError, match="changed"):
        media.windows_layout(DISK)


def test_linux_blank():
    row = dict(
        name="sdb",
        serial="fixture",
        type="disk",
        tran="usb",
        size=12345,
        ro=False,
        fstype=None,
        pttype=None,
        mountpoints=[None],
    )
    assert media.linux_blank(row)
    for key, value in dict(
        name="sdb1",
        serial="",
        ro=True,
        children=[{}],
        pttype="gpt",
        fstype="ext4",
        mountpoints=["/"],
    ).items():
        assert not media.linux_blank(dict(row, **{key: value}))
    for key in row:
        assert not media.linux_blank({k: v for k, v in row.items() if k != key})


def test_windows_boot_round_trip(tmp_path, monkeypatch):
    import gpu_config
    import rc7_assets as rc
    import usb_target
    import profiles

    p1, nv = tmp_path / "p1", tmp_path / "p3"
    p1.mkdir()
    nv.mkdir()
    identity = DISK.replace("plain", "system")
    live = dict(
        p1Letter="E",
        nvLetter="F",
        diskNumber=7,
        guid="00000000-0000-0000-0000-000000000007",
        target=r"\efi\boot\grubx64.efi",
    )
    cfg = gpu_config.resolve("28A0", "123410DE", "RTX")
    monkeypatch.setattr(media, "volume_roots", lambda _: (p1, nv))
    monkeypatch.setattr(media, "windows_layout", lambda _: {"snapshot": 1})
    monkeypatch.setattr(usb_target, "read_target", lambda _: live.copy())
    monkeypatch.setattr(profiles, "media_disks", lambda _: [identity])
    apply = profiles.apply

    def temporary(*args, **kwargs):
        assert kwargs.pop("identity") == identity
        return apply(*args, **kwargs)

    monkeypatch.setattr(profiles, "apply", temporary)
    monkeypatch.setattr(rc, "EFI_SHA", rc.sha(b"loader"))
    monkeypatch.setattr(rc, "DIAG_SHA", rc.sha(b"diag"))
    profiles.write(nv / rc.VENTOY, b"loader")
    profiles.write(nv / "ssdiag.exe", b"diag")
    profiles.write(nv / "payload.bin", b"old")
    media.configure(identity, cfg, dict(live, bins=["payload.bin"]), data=10)
    menu = (p1 / profiles.GRUB).read_bytes()
    assert rc.VENTOY.encode() in menu
    ini = nv / "tx.ini"
    assert rc.WINDOWS.encode() in ini.read_bytes()
    assert json.loads((p1 / profiles.PLAN).read_bytes())["ntfs_partition"]["gib"] == 10
    original = b"\xef\xbb\xbf" + ini.read_bytes() + b"\r\n; saved settings\r\n"
    ini.write_bytes(original)
    monkeypatch.setattr(rc, "asset", lambda name: nv / "ssdiag.exe")
    monkeypatch.setattr(rc, "stage", lambda family: {rc.DIRECT: b"loader", "payload.bin": b"new"})
    with pytest.raises(ValueError, match="since review"):
        media.configure(identity, cfg, reviewed={"snapshot": 2})
    media.configure(identity, cfg, reviewed={"snapshot": 1})
    assert ini.read_bytes() == original and (p1 / profiles.GRUB).read_bytes() == menu
    assert (nv / "payload.bin").read_bytes() == b"new"
    assert next(p1.glob("Backup/*/P3/payload.bin")).read_bytes() == b"old"
    (p1 / profiles.GRUB).write_bytes(b"foreign")
    with pytest.raises(ValueError, match="migrating"):
        media.configure(identity, cfg)


@pytest.fixture
def usb_shortcut(monkeypatch, tmp_path):
    disk = DISK.replace("12345", str(64 * 1024**3))
    ready = disk.replace("plain", "system")
    layout = {
        "style": "GPT", "bus": "USB", "size": 64 * 1024**3,
        "partitions": [{"PartitionNumber": 1, "Offset": 1048576, "Size": 12288}],
    }
    seen = []

    # Simulate the Windows USB menu only. Keep the real host's file locking
    # and private-directory checks in headless.approved on both CI platforms.
    class WindowsUsbOps:
        WIN = True

        def __getattr__(self, name):
            return getattr(op, name)

    monkeypatch.setattr(media, "op", WindowsUsbOps())
    monkeypatch.setattr(op.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(op.sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr(media.catalog, "APP_DIR", tmp_path)
    monkeypatch.setattr(media.catalog, "detect", lambda: [("28A0", "123410DE", "RTX", "")])
    monkeypatch.setattr(media.profiles, "disks", lambda: [disk])
    monkeypatch.setattr(media, "windows_layout", lambda _: layout)
    monkeypatch.setattr(media, "configure", lambda *a, **kw: seen.append((a, kw)))
    return disk, ready, layout, seen


@pytest.mark.parametrize("setup", [None, "standard"])
def test_usb_new_uses_reviewed_disk(monkeypatch, usb_shortcut, setup):
    disk, ready, _, seen = usb_shortcut
    connected = [disk]
    monkeypatch.setattr(media.profiles, "disks", lambda: connected.copy())
    answer(monkeypatch, "1", "1", "ERASE DISK 7 ABABAB")

    def run(args):
        assert "-RequireEmpty" not in args
        assert ("-Minimal" in args) == (setup is None)
        assert "-RecreateConfirmed" in args
        assert "-SeparateDisk" not in args
        assert args[args.index("-ExpectedId") + 1] == "fixture"
        assert args[args.index("-ExpectedUsbLayout") + 1] == "GPT_1-1048576-12288"
        path = media.catalog.APP_DIR / "create-usb-result.json"
        path.write_text(json.dumps({"family": args[args.index("-GpuFamily") + 1], "profile": args[args.index("-ProfileLetter") + 1]}))
        connected[0] = ready

    monkeypatch.setattr(op, "run", run)
    assert media.usb_command("new", **({"setup":setup} if setup else {})) == 0
    assert seen[0][1].get("minimal", False) == (setup is None)
    assert seen[0][0][0] == ready and seen[0][0][2] is not None


def test_usb_update_never_formats(monkeypatch, usb_shortcut):
    _, ready, layout, seen = usb_shortcut
    layout["partitions"] *= 3
    monkeypatch.setattr(media.profiles, "disks", lambda: [ready])
    answer(monkeypatch, "1", "1", "UPDATE DISK 7 ABABAB")
    assert media.usb_command("update") == 0
    assert seen[0][0][0] == ready and seen[0][0][2] is None
    assert seen[0][1]["reviewed"] == layout


def test_usb_rejects_unsupported_and_cancellation(monkeypatch, usb_shortcut):
    _, _, layout, seen = usb_shortcut
    assert media.usb_command("update") == 1
    answer(monkeypatch, "1", "1", "")
    assert media.usb_command("new") == 2
    layout["bus"] = "SD"
    assert media.usb_command("new") == 1
    monkeypatch.setattr(op.sys.stdin, "isatty", lambda: False)
    assert media.usb_command("new") == 1
    assert not seen


def test_usb_rejects_changed_disk(monkeypatch, usb_shortcut):
    _, _, layout, seen = usb_shortcut
    layouts = iter([layout, {**layout, "partitions": []}])
    monkeypatch.setattr(media, "windows_layout", lambda _: next(layouts))
    answer(monkeypatch, "1", "1", "ERASE DISK 7 ABABAB")
    assert media.usb_command("new") == 1
    assert not seen
