"""Exercise only temporary images and synthetic log lines."""

import hashlib
from uuid import uuid4
from zipfile import ZipFile

import pytest

import install_methods
from front_layout import MIB
import virtual_start as v


def test_chooser():
    name, text = install_methods.ROUTES[5]
    assert name == "Persistent boot" and "FAT32" in text
    assert r"C:\NVUNLOCK.IMG" in text and "VM" in text and "rc7" in text
    assert "No change in the starting order" not in text


def test_compact_package(tmp_path, monkeypatch):
    source, esp = str(uuid4()), str(uuid4())
    dest = tmp_path / "Staging"
    dest.mkdir()
    archive = tmp_path / "VirtualBoot.zip"
    with ZipFile(archive, "w") as z:
        z.writestr("bridge.efi", b"sample")
        z.writestr("ntfs_x64.efi", b"ntfs")
    monkeypatch.setattr(v, "BRIDGE_SHA", v.rc.sha(b"sample"))
    monkeypatch.setattr(v, "NTFS_SHA", v.rc.sha(b"ntfs"))
    monkeypatch.setattr(v, "PACKAGE", archive)
    monkeypatch.setattr(v, "PACKAGE_SHA", v.rc.sha(archive.read_bytes()))
    monkeypatch.setattr(v.jobs, "folder_for_job", lambda: dest)
    monkeypatch.setattr(
        v.next_start,
        "payload",
        lambda *args: {
            v.rc.VENTOY: b"efi",
            "tx.ini": b"config",
            **{f"long-asset-name-{i}.bin": bytes([i]) * 600 for i in range(32)},
        },
    )
    path = v.export({}, {}, {"osGuid": source, "esp": esp}, lambda s: None)
    image = path / "NVUNLOCK.IMG"
    assert image.stat().st_size == 66 * MIB
    files = path / "Startvolume" / "EFI" / "NVSTUDIO"
    assert (files / "BRIDGE.EFI").read_bytes() == b"sample"
    assert (files / "NTFS.EFI").read_bytes() == b"ntfs"
    original = (files / "IMAGE.DAT").read_bytes()
    assert len(original) == 80 and original == v.manifest(image, source, esp)
    with image.open("r+b") as f:
        first = v.g.load(f, image.stat().st_size).entries[0][1]
        f.seek(0)
        digest = hashlib.file_digest(f, "sha256").digest()
        f.seek(10 * MIB)
        f.write(b"changed")
    assert v.FORMAT.unpack(original)[2:] == (first, digest, 66 * MIB)
    assert original != v.manifest(image, source, esp)
    with pytest.raises(ValueError):
        v.manifest(image, esp, esp)
    archive.write_bytes(b"broken")
    with pytest.raises(ValueError):
        v.bundle(archive)


@pytest.mark.parametrize("issue", ["missing", "reordered", "wrong-esp", "no-marker", "extra"])
def test_no_false_success(issue):
    esp = str(uuid4())
    events = [
        b"Reading NVUNLOCK.IMG from NTFS",
        b"Image SHA-256 OK",
        b"Starting NVUNLOCK from virtual FAT32",
        b"nv-uefi-unlocker v2.3.0-rc7",
        b"tx.ini present and honored",
        f"chain_target_disk '{esp}' narrowed the scan to 1".encode(),
        b"pinned loader found",
        b"\\EFI\\Microsoft\\Boot\\bootmgfw.efi",
        b"CHAIN-BOUNDARY: StartImage enter",
    ]
    marker = b"WINDOWS-TEST-ENTRY\n"
    v.verify_run(b"\n".join(events), marker, esp)
    if issue == "missing":
        events.pop(1)
    if issue == "reordered":
        events.reverse()
    if issue == "wrong-esp":
        esp = str(uuid4())
    if issue == "no-marker":
        marker = b""
    if issue == "extra":
        marker += b"duplicate"
    with pytest.raises(ValueError):
        v.verify_run(b"\n".join(events), marker, esp)


def test_missing_package(tmp_path):
    with pytest.raises(ValueError):
        v.bundle(tmp_path / "absent")


def test_direct_export(tmp_path, monkeypatch):
    import json

    esp = str(uuid4())
    files = {v.rc.VENTOY: b"test", "tx.ini": b"cfg", "example.bin": b"asset"}
    monkeypatch.setattr(v, "PACKAGE", tmp_path / "absent.zip")
    monkeypatch.setattr(v.jobs, "folder_for_job", lambda: tmp_path)
    monkeypatch.setattr(v.next_start, "payload", lambda *a: files)
    monkeypatch.setattr(v.rc, "EFI_SHA", v.rc.sha(b"test"))
    path = v.export_direct({}, {}, {"esp": esp}, lambda s: None)
    record = json.loads((path / "Package.json").read_bytes())
    assert (record["method"], record["status"], record["entry"], record["windows"]) == (
        "fat32",
        "export-only",
        v.rc.VENTOY,
        esp,
    )
    assert record["files"] == {k: v.rc.sha(data) for k, data in files.items()}
    for k, data in files.items():
        assert (path / "Startvolume" / k).read_bytes() == data
    assert not list(path.rglob("*.IMG"))
    files[v.rc.VENTOY] = b"invalid"
    with pytest.raises(ValueError, match="rc7"):
        v.export_direct({}, {}, {"esp": esp}, lambda s: None)
    with pytest.raises(ValueError):
        v.export_direct({}, {}, {}, lambda s: None)


def test_verify_direct_efi_path():
    esp = str(uuid4())
    events = [
        b"starting Boot0046",
        rb"\EFI\NVUNLOCK\BOOTX64.EFI",
        b"nv-uefi-unlocker v2.3.0-rc7",
        b"tx.ini present and honored",
        f"chain_target_disk '{esp}' narrowed the scan to 1".encode(),
        b"pinned loader found",
        rb"\EFI\Microsoft\Boot\bootmgfw.efi",
        b"CHAIN-BOUNDARY: StartImage enter",
    ]
    marker = b"WINDOWS-TEST-ENTRY\n"
    serial = b"\n".join(events)
    v.verify_run(serial, marker, esp, direct=True)
    for bad in (
        b"Image SHA-256 OK\n" + serial,
        serial.replace(b"0046", b"0047"),
        serial.replace(b"NVUNLOCK", b"BOOT"),
    ):
        with pytest.raises(ValueError):
            v.verify_run(bad, marker, esp, direct=True)
    with pytest.raises(ValueError):
        v.verify_run(serial, marker, esp)
