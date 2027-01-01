"""Firmware transactions are tested only against an in-memory implementation."""

import struct
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest

import gpu_config
import next_start as nextboot
import rc7_assets as rc
import settings_model
import uefi_once as u

ESP = str(uuid4())
VOL = dict(guid=str(uuid4()), sector=512, offset=128 * 1024**3, size=512 * 1024**2, index=5)


def windows():
    fn = (rc.WINDOWS + "\0").encode("utf-16le")
    nodes = struct.pack("<BBHIQQ16sBB", 4, 1, 42, 1, 2048, 262144, UUID(ESP).bytes_le, 2, 2)
    nodes += struct.pack("<BBH", 4, 4, len(fn) + 4) + fn + b"\x7f\xff\x04\x00"
    return struct.pack("<IH", 1, len(nodes)) + "Windows\0".encode("utf-16le") + nodes + b"optional"


class MockFirmware:
    def __init__(self):
        self.data = {"BootOrder": b"\x04\0\x09\0", "Boot0004": b"USB", "Boot0009": windows()}
        self.initial = self.data.copy()
        self.fail = False

    def read(self, key):
        return self.data.get(key)

    def set_checked(self, key, value, expected):
        assert key not in self.initial and self.read(key) == expected
        if self.fail and key == "BootNext" and value is not None:
            raise OSError("blocked")
        if value is None:
            self.data.pop(key)
        else:
            self.data[key] = value


@pytest.mark.parametrize("sector", [512, 4096])
def test_efi_path(sector):
    b = u.option(dict(VOL, sector=sector), "1" * 16)
    start = 6 + len((u.LABEL + "1" * 16 + "\0").encode("utf-16le"))
    assert len(b) - start == u.WORD.unpack_from(b, 4)[0]
    assert b[start + 24 : start + 40] == UUID(VOL["guid"]).bytes_le
    assert struct.unpack_from("<Q", b, start + 8)[0] * sector == VOL["offset"]
    assert b[start + 46 : -4].decode("utf-16le") == r"\EFI\NVUNLOCK\BOOTX64.EFI" + "\0"
    assert b.endswith(b"\x7f\xff\x04\x00")


@pytest.mark.parametrize("consumed", [False, True])
def test_cancel(tmp_path, consumed):
    fw = MockFirmware()
    receipt = tmp_path / "test.json"
    name = u.schedule(fw, receipt, VOL, ESP)
    assert fw.read("BootNext") == u.WORD.pack(int(name[4:], 16))
    assert fw.read("BootOrder") == fw.initial["BootOrder"]
    if consumed:
        fw.data.pop("BootNext")
    u.cancel(fw, receipt)
    assert fw.data == fw.initial and not receipt.exists()


def test_foreign_job(tmp_path):
    fw = MockFirmware()
    receipt = tmp_path / "test.json"
    fw.data["BootNext"] = b"\x04\0"
    with pytest.raises(ValueError):
        u.schedule(fw, receipt, VOL, ESP)
    assert not receipt.exists() and fw.data.pop("BootNext") == b"\x04\0"
    name = u.schedule(fw, receipt, VOL, ESP)
    fw.data["BootNext"] = b"\x09\0"
    fw.data[name] = b"new owner"
    with pytest.raises(ValueError):
        u.cancel(fw, receipt)
    assert fw.data[name] == b"new owner" and fw.data["BootNext"] == b"\x09\0"


def test_failed_firmware_write_rolls_back(tmp_path):
    fw = MockFirmware()
    fw.fail = True
    with pytest.raises(OSError):
        u.schedule(fw, tmp_path / "receipt", VOL, ESP)
    assert fw.data == fw.initial and not (tmp_path / "receipt").exists()


def test_unknown_esp(tmp_path):
    fw = MockFirmware()
    assert not u.matches_windows(windows(), str(uuid4()))
    assert not u.matches_windows(windows().replace(b"b\x00o", b"x\x00x"), ESP)
    with pytest.raises(ValueError):
        u.schedule(fw, tmp_path / "test", dict(VOL, guid=ESP), ESP)
    assert fw.data == fw.initial


def test_confirmed_windows_handoff():
    cfg = gpu_config.resolve(dev="28A0", sub="13B91462", name="RTX 4060 Laptop")
    assert cfg["device_exact"]
    assets = {rc.DIRECT: b"test", "example.bin": b"123"}
    with (
        patch.object(rc, "stage", return_value=assets),
        patch.object(rc, "EFI_SHA", rc.sha(b"test")),
    ):
        files = nextboot.payload(cfg, settings_model.defaults(), ESP)
    assert rc.DIRECT not in files and rc.VENTOY in files
    text = files["tx.ini"].decode()
    assert text.count("chain_target = ") == 1 and "chain_target = " + rc.WINDOWS in text
    assert "chain_target_disk = " + ESP in text
    assert "grub" not in text and "winload" not in text


@pytest.mark.parametrize(
    "change",
    [
        {"secure": "on"},
        {"encrypted": "unknown"},
        {"encrypted": "active"},
        {"esp": ""},
        {"once": None},
    ],
)
def test_closed_on_unknown(change):
    base = dict(
        once=dict(VOL, number=0, kind="free"), number=0, esp=ESP, secure="off", encrypted="off"
    )
    with pytest.raises(ValueError):
        nextboot.check_layout(dict(base, **change))
