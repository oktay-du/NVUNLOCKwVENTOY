import io
import struct
from unittest.mock import patch
from uuid import uuid4

import pytest

import boot_review
import front_image as image
import front_layout as layout
import front_wizard as wizard
import local_boot
from front_layout import BASIC, GIB, MIB, MSR


def secondary(msr=True):
    data = dict(
        index=2 if msr else 1,
        offset=16 * MIB,
        size=64 * GIB - 17 * MIB,
        type=BASIC,
        guid=str(uuid4()),
        safe=True,
    )
    reserved = dict(
        index=1, offset=34 * 512, size=16 * MIB - 34 * 512, type=MSR, guid=str(uuid4()), safe=True
    )
    return dict(
        number=1,
        bytes=64 * GIB,
        uid="disk",
        model="SSD",
        bus="NVMe",
        sector=512,
        safe=True,
        fs="NTFS",
        free=40 * GIB,
        min=10 * GIB,
        root="Z:\\",
        parts=[reserved, data] if msr else [data],
    )


@pytest.mark.parametrize("msr", [False, True])
def test_prefix(msr):
    d = secondary(msr)
    p = layout.calculate(d, 0)
    r = p.regions
    assert r[0].offset == MIB and r[0].end == r[1].offset
    assert r[1].size == 32 * MIB and r[1].end == r[2].offset
    assert r[2].size == 512 * MIB and r[2].end == 32 * GIB
    assert all(a.end <= b.offset for a, b in zip(r, r[1:]))
    assert p.data.offset == 32 * GIB + int(msr) * 16 * MIB and p.data.end == 64 * GIB - MIB
    assert p.move == p.shrink and p.guid == d["parts"][-1]["guid"]
    assert "NTFS" in p.report()
    if msr:
        assert r[3].size == d["parts"][0]["size"]


def test_use_tail_space_first():
    d = secondary()
    d["parts"][-1]["size"] = 16 * GIB
    d.update(min=0, free=GIB)
    assert layout.calculate(d, 0).shrink == 0
    d["parts"][-1]["offset"] = 40 * GIB
    assert layout.calculate(d, 0).move == 0


@pytest.mark.parametrize(
    "change",
    [
        dict(safe=False),
        dict(min=0),
        dict(min=48 * GIB),
        dict(free=GIB),
        dict(number=0),
        dict(fs="exFAT"),
        dict(bus="RAID"),
        dict(sector=4096),
    ],
)
def test_reject_unknown(change):
    with pytest.raises(ValueError):
        layout.calculate(dict(secondary(), **change), 0)


def test_layout_swap():
    d = secondary()
    catalog = dict(number=0, front=[d], existing=[], spare=[], separate=[])
    assert list(local_boot.targets(catalog).values())[-1] == ("front", d)
    assert len(local_boot.targets(dict(catalog, number=1))) == 2
    with pytest.raises(ValueError):
        wizard.collect(dict(d, uid="new"), catalog)
    d["parts"][0]["type"] = BASIC
    with pytest.raises(ValueError):
        layout.calculate(d, 0)


def test_overlapping_copy(monkeypatch):
    monkeypatch.setattr(image, "BLOCK", 4)
    f = io.BytesIO(b"ABCDEFGH123456")
    image.move_checked(f, 0, 2, 10)
    assert f.getvalue() == b"ABABCDEFGH1256"
    with pytest.raises(ValueError):
        image.move_checked(f, 3, 1, 2)
    with pytest.raises(OSError):
        image.move_checked(f, 0, 2, 48)


def test_gpt_checks_both_copies():
    size = 8 * MIB
    last = size // 512 - 1
    f = io.BytesIO(bytes(size))
    image.put(f, 450, b"\xee")
    image.put(f, 454, struct.pack("<II", 1, last))
    image.put(f, 510, b"\x55\xaa")
    entry = (uuid4().bytes_le, uuid4().bytes_le, 2048, 4095, 0, bytes(72))
    t = image.Table(uuid4().bytes_le, (entry,), size)
    t.write(f)
    assert image.load(f, size) == t
    for position in (512, 1024, size - 512, size - 1024):
        original = image.read_at(f, position, 1)
        image.put(f, position, bytes([original[0] ^ 1]))
        with pytest.raises(ValueError):
            image.load(f, size)
        image.put(f, position, original)


def test_invalid_vhd_not_mounted(tmp_path):
    d = secondary()
    p = layout.calculate(d, 0)
    src = tmp_path / "wrong.vhd"
    src.write_bytes(b"wrong")
    with patch("front_wizard.run_vhd") as mount, patch("front_wizard.stage") as stage:
        with pytest.raises(ValueError):
            wizard.rehearse(src, tmp_path, d, p, {}, {}, "", print)
        mount.assert_not_called()
        stage.assert_not_called()
    assert src.read_bytes() == b"wrong"


def test_firmware_comparison():
    assert "Detected change" in boot_review.compare("Windows", "Ventoy")
    assert "Entries match the reference" in boot_review.compare("Windows", "Windows")
    assert "could not be read" in boot_review.compare("", "Windows")
    assert "BootNext" in boot_review.GUIDE and "/p" in boot_review.GUIDE


def test_isolated_mount_ids_restored():
    old = (uuid4().bytes_le, uuid4().bytes_le, 2048, 65535, 0, bytes(72))
    src = image.Table(uuid4().bytes_le, (old,), 128 * MIB)
    tmp = wizard.isolated(src)
    assert tmp.disk_id != src.disk_id and tmp.entries[0][1] != old[1]
    moved = (*tmp.entries[0][:2], 4096, 67583, *old[4:])
    dst = image.Table(tmp.disk_id, (old, old, old, moved), src.size)
    restored = wizard.restore_ids(dst, src)
    assert restored.disk_id == src.disk_id and restored.entries[3][1] == old[1]
    assert restored.entries[3][2:4] == (4096, 67583)
