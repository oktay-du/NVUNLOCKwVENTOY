"""No graphics API or hardware is required for these export tests."""

import json
import zipfile

import pytest

import gpu_mods as gm
import incompatible
import mcp_server


def test_catalog_reachability():
    reached = set()
    for maker, generations in gm.GENERATIONS.items():
        for gen in generations:
            for os in gm.SYSTEMS:
                rows = gm.catalog(maker, gen, os)
                assert len(rows) == len(gm.MODS)
                assert all(r["requires"] for r in rows)
                reached.update(r["key"] for r in rows if not r["blocked"])
    assert reached == set(gm.MODS)


@pytest.mark.parametrize(
    "model,target",
    [
        ("NVIDIA GeForce RTX 4060 Laptop GPU", ("NVIDIA", "Ada")),
        ("AMD Radeon RX 7900 XT", ("AMD", "RDNA3")),
        ("Intel Arc B580", ("Intel", "Xe2")),
        ("AMD Radeon RX 400", ("AMD", "Polaris")),
        ("GTX 1650 Ti", ("NVIDIA", "Turing")),
        ("Intel Graphics", ("Intel", "Unknown")),
        ("", ("Other", "Unknown")),
    ],
)
def test_infer(model, target):
    assert gm.identify(model) == target


def test_unknown_never_enables_boot():
    for gpu in ("Unknown", "Other", "", "Apple M2", "Qualcomm"):
        assert not incompatible.boot_module_compatibility("usb", gpu)[0]
        assert not incompatible.compatibility({"key": "usb"}, gpu)[0]
        assert incompatible.compatibility({"key": "ff"}, gpu)[0]
    assert incompatible.gpu_family("1002:1234") == "AMD"
    assert incompatible.gpu_family("8086:1234") == "Intel"


def test_partial_merge_and_reverse():
    a = gm.plan("AMD", "RDNA2", "Linux", "video-deband,video-light")
    assert a["changes"][1]["skipped"] == {"deband": "video-deband"}
    assert a["files"]["mpv.conf"] == "deband=yes\nscale=bilinear\ncscale=bilinear\n"
    b = gm.plan("AMD", "RDNA2", "Linux", "video-light,video-deband")
    assert b["changes"][1]["applied"] == [] and "deband=no" in b["files"]["mpv.conf"]


def test_shared_fps_cap_and_composition():
    a = gm.plan(
        "AMD", "RDNA2", "SteamOS", "scale-deck,scope-40,dxvk-60,hud-time,cas,fxaa,dxvk-gpu,dxvk-hud"
    )
    assert "gamescope -h 540 -H 800 -F fsr -r 40" in a["files"]["launch-options.txt"]
    assert a["files"]["launch-options.txt"].count("%command%") == 1
    assert "effects = fxaa:cas" in a["files"]["vkBasalt.conf"]
    assert a["files"]["dxvk.conf"] == "dxvk.hud = devinfo,gpuload,memory,fps,frametimes,compiler\n"
    assert not a["changes"][2]["applied"]
    b = gm.plan("Intel", "Xe2", "Linux", "dxvk-90,scope-60")
    assert "launch-options.txt" not in b["files"]
    assert "d3d9.maxFrameRate = 90" in b["files"]["dxvk.conf"]


def test_pack_round_trip(tmp_path):
    dest = tmp_path / "new.zip"
    a = gm.export(
        dest, vendor="Apple", generation="M2", system="macOS", mods="decode-mac,retro-pixel"
    )
    with zipfile.ZipFile(dest) as z:
        assert set(z.namelist()) == {
            "mpv.conf",
            "game-override.cfg",
            "README.txt",
            "selection.json",
        }
        assert gm.plan(**json.loads(z.read("selection.json"))) == a
        assert z.read("mpv.conf") == b"hwdec=videotoolbox\n"
    original = dest.read_bytes()
    with pytest.raises(FileExistsError):
        gm.export(dest, mods="retro-sync")
    assert dest.read_bytes() == original
    with pytest.raises(ValueError):
        gm.export(tmp_path / "a.zip", mods="decode-amd")
    assert not (tmp_path / "a.zip").exists()


@pytest.mark.parametrize(
    "vendor,gen,system,mods",
    [
        ("AMD", "RDNA4", "Linux", "nv-offload"),
        ("NVIDIA", "Turing", "Windows", "nv-offload"),
        ("Intel", "Xe2", "Android", "decode-intel"),
        ("Other", "Unknown", "Linux", "decode-nvidia"),
        ("NVIDIA", "Kepler", "Windows", "dxvk-60"),
        ("NVIDIA", "RDNA2", "Linux", "decode-auto"),
        ("NVIDIA", "Ada", "Linux", "../../not-a-mod"),
        ("NVIDIA", "Ada", "Linux", "cas,cas"),
    ],
)
def test_rejections(vendor, gen, system, mods):
    with pytest.raises(ValueError):
        gm.plan(vendor, gen, system, mods)


def test_mcp_matches_cli(capsys):
    import cli

    args = dict(
        vendor="NVIDIA", generation="Ada", system="Linux", mods="nv-offload,mesa-prime,hud-time"
    )
    cli.main(["gpu-mods", *[word for k, v in args.items() for word in ("--" + k, v)]])
    result = json.loads(capsys.readouterr().out)
    assert result == mcp_server.call("gpu_mods", args)
    assert "DRI_PRIME" not in result["files"]["launch-options.txt"]
    with pytest.raises(ValueError):
        mcp_server.call("gpu_mods", dict(args, export="forbidden.zip"))
    assert mcp_server.BY_NAME["gpu_mods"]["annotations"]["readOnlyHint"]
