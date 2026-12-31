"""Fixtures only. Never open a real drive or firmware variable."""

from uuid import uuid4
import pytest
import install_methods
import maintenance_jobs as jobs
import maintenance_uki as uki
import front_image
from front_layout import GIB, MIB, calculate
from test_front_ssd import secondary
from test_uefi_once import MockFirmware, VOL, ESP
import uefi_once
import next_start
import local_boot


def fixture(bus="USB"):
    data = dict(secondary(False), diskGuid=str(uuid4()), bus=bus, min=0)
    archive = dict(
        secondary(False),
        uid="other",
        diskGuid=str(uuid4()),
        number=3,
        free=88 * GIB,
        bytes=96 * GIB,
        root="Q:\\",
    )
    archive["parts"][0]["size"] = archive["bytes"] - 17 * MIB
    return (
        dict(
            miniTool="clear",
            esp=ESP,
            osGuid=str(uuid4()),
            number=0,
            front=[data, archive],
            separate=[],
            spare=[],
            existing=[],
        ),
        data,
        archive,
    )


@pytest.mark.parametrize("bus", ["USB", "NVMe", "SATA"])
def test_plan(bus):
    layout, disk, archive = fixture(bus)
    assert len(install_methods.ROUTES) == 6
    assert (("front", disk) in local_boot.targets(layout).values()) == (bus != "USB")
    with pytest.raises(ValueError):
        calculate(disk, 0)
    job, g = jobs.plan(layout, disk, archive, 32)
    assert "lab" not in job
    assert g.move == g.shrink > 0 and g.data.offset == 32 * GIB
    assert [r.name for r in g.regions] == ["Ventoy", "VTOYEFI", "NVUNLOCK", "NTFS"]


@pytest.mark.parametrize(
    "case",
    [
        "pending",
        "unknown",
        "swap",
        "clone",
        "busy",
        "backup",
        "windows",
        "alias",
        "same",
        "usb-exfat",
        "efi",
        "free",
    ],
)
def test_refuse_unsafe_job(case):
    layout, t, a = fixture()
    if case in ("pending", "unknown"):
        layout["miniTool"] = case
    if case == "swap":
        t = dict(t, diskGuid=str(uuid4()))
    if case == "clone":
        a["diskGuid"] = t["diskGuid"]
    if case == "busy":
        t["parts"][0]["safe"] = False
    if case == "backup":
        a["safe"] = False
    if case == "windows":
        layout["number"] = t["number"]
    if case == "alias":
        a["uid"] = t["uid"]
    if case == "same":
        a = t
    if case == "usb-exfat":
        t["fs"] = "exFAT"
    if case == "efi":
        layout["esp"] = a["parts"][0]["guid"]
    if case == "free":
        a["free"] = t["bytes"]
    with pytest.raises(ValueError):
        jobs.plan(layout, t, a, 32)


def test_linux_cancel_and_ownership(tmp_path):
    receipt = tmp_path / "receipt"
    fw = MockFirmware()
    key = uefi_once.schedule(fw, receipt, VOL, ESP, maintenance=True)
    assert "\\EFI\\NVUNLOCK\\LINUX.EFI".encode("utf-16le") in fw.read(key)
    assert uefi_once.record(receipt)[1] == fw.read(key)
    uefi_once.cancel(fw, receipt)
    assert fw.initial == fw.data
    import json
    import rc7_assets as rc

    path = tmp_path / uefi_once.LINUX
    path.parent.mkdir(parents=True)
    path.write_bytes(b"test")
    hashes = {uefi_once.LINUX: rc.sha(b"test")}
    (tmp_path / next_start.MARKER).write_text(json.dumps({"guid": VOL["guid"], "files": hashes}))
    assert next_start.owned(tmp_path, VOL) == hashes
    path.write_bytes(b"modified")
    with pytest.raises(ValueError):
        next_start.owned(tmp_path, VOL)


def test_uki_rejects_changed_zip(tmp_path):
    path = tmp_path / "Maintenance.zip"
    path.write_bytes(b"test")
    with pytest.raises(ValueError):
        uki.make(path, {}, {})


def test_new_image_gpt(tmp_path):
    path = tmp_path / "disk.img"
    files = {
        "EFI/BOOT/BOOTX64.EFI": b"MZ-test",
        "tx.ini": b"test",
        "long-filename-model.bin": b"data",
    }
    uki.disk_image(path, files)
    with path.open("rb") as f:
        table = front_image.load(f, path.stat().st_size)
        assert table.regions()[0][2:] == (MIB, 512 * MIB)
        assert front_image.read_at(f, MIB + 82, 8) == b"FAT32   "
        assert front_image.read_at(f, MIB, 1024) == front_image.read_at(f, MIB + 3072, 1024)
    with pytest.raises(FileExistsError):
        uki.disk_image(path, files)


def test_joint_media_picker():
    layout = {
        "number": 0,
        "separate": [
            dict(number=n, state=state, model="SSD", uid=str(n), root="", bytes=64 * GIB)
            for n, state in enumerate(("empty", "plain", "empty", "system"))
        ],
    }
    usb = [f"|id{n}|{32 * GIB}|{n}|{s}|USB" for n, s in enumerate(("plain", "ventoy", "system"), 4)]
    usb.append("bad")

    def options(mode):
        return [(k, i.split("|")[3]) for k, i in install_methods.media_options(mode, usb, layout)]

    assert options(1) == [("USB", "4"), ("USB", "5"), ("USB", "6"), ("Internal SSD", "2")]
    assert options(2) == [("USB", "6"), ("Internal SSD", "3")]
    assert all(
        desc.startswith("Move partitions") and ("drive" in desc or "SSD" in desc)
        for title, desc in install_methods.ROUTES[2:4]
    )
    assert install_methods.ROUTES[4][0] == "Temporary Start"
    with pytest.raises(ValueError):
        options(3)
