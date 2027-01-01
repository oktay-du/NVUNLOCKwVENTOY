"""UEFI layout for a verified offline target or working image."""

from __future__ import annotations

import hashlib
import lzma
import struct
import zlib
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4
from zipfile import ZipFile

from front_layout import BASIC, MIB, MSR

ARCHIVE = "ventoy-1.1.19-windows.zip"
DIGEST = "08c5b2ffabcb81da89eb24fc3607842cb58ada3ee67579f16682208aef685b00"
HEADER = struct.Struct("<8sIIIIQQQQ16sQIII")
ENTRY = struct.Struct("<16s16sQQQ72s")
BLOCK = 4 * MIB


def read_at(f, offset, size):
    f.seek(offset)
    b = f.read(size)
    if len(b) != size:
        raise OSError("Image incomplete.")
    return b


def put(f, offset, data):
    f.seek(offset)
    if f.write(data) != len(data):
        raise OSError("Incomplete writing process.")


def digest(f, start, length):
    h = hashlib.sha256()
    for n in range(0, length, BLOCK):
        h.update(read_at(f, start + n, min(length - n, BLOCK)))
    return h.digest()


@dataclass(frozen=True)
class Table:
    disk_id: bytes
    entries: tuple
    size: int

    def regions(self):
        return [
            (str(UUID(bytes_le=t)), str(UUID(bytes_le=u)), a * 512, (b - a + 1) * 512)
            for t, u, a, b, flags, name in self.entries
        ]

    def write(self, f):
        table = b"".join(ENTRY.pack(*row) for row in self.entries).ljust(16384, b"\0")
        last = self.size // 512 - 1
        for own, other, where in [(last, 1, last - 32), (1, last, 2)]:
            raw = bytearray(
                HEADER.pack(
                    b"EFI PART",
                    65536,
                    92,
                    0,
                    0,
                    own,
                    other,
                    34,
                    last - 33,
                    self.disk_id,
                    where,
                    128,
                    128,
                    zlib.crc32(table),
                )
            )
            struct.pack_into("<I", raw, 16, zlib.crc32(raw))
            put(f, where * 512, table)
            put(f, own * 512, raw.ljust(512, b"\0"))
        if load(f, self.size) != self:
            raise OSError("GPT read-back error.")


def load(f, size):
    """Only standard GPT with a single protective MBR and two matching tables."""
    last = size // 512 - 1
    mbr = read_at(f, 0, 512)
    if (
        size % 512
        or mbr[510:] != b"\x55\xaa"
        or mbr[450] != 238
        or any(mbr[462:510])
        or struct.unpack_from("<II", mbr, 454) not in ((1, min(last, 0xFFFFFFFF)), (1, 0xFFFFFFFF))
    ):
        raise ValueError("Protective MBR is missing, hybrid layout or size is wrong.")
    copies = []
    for own, other, where in [(1, last, 2), (last, 1, last - 32)]:
        raw = bytearray(read_at(f, own * 512, 92))
        h = HEADER.unpack(raw)
        struct.pack_into("<I", raw, 16, 0)
        if (
            h[:3] != (b"EFI PART", 65536, 92)
            or h[3] != zlib.crc32(raw)
            or h[4:8] != (0, own, other, 34)
            or not last - 2048 <= h[8] <= last - 33
            or not any(h[9])
            or h[10:13] != (where, 128, 128)
        ):
            raise ValueError("GPT head invalid or unsupported.")
        data = read_at(f, where * 512, 16384)
        if zlib.crc32(data) != h[-1]:
            raise ValueError("Invalid GPT checksum.")
        copies.append((h[8], h[9], data))
    if copies[0] != copies[1]:
        raise ValueError("Primary and secondary GPT contradict each other.")
    end, disk_id, data = copies[0]
    rows = []
    prev = 33
    ids = {disk_id}
    for i, row in enumerate(ENTRY.iter_unpack(data)):
        if not any(ENTRY.pack(*row)):
            continue
        t, u, a, b, flags, name = row
        if i != len(rows) or not any(t) or not any(u) or u in ids or not prev < a <= b <= end:
            raise ValueError("Unordered, overlapping or invalid GPT records.")
        ids.add(u)
        prev = b
        rows.append(row)
    return Table(disk_id, tuple(rows), size)


def ventoy(archive):
    b = Path(archive).read_bytes()
    if hashlib.sha256(b).hexdigest() != DIGEST:
        raise ValueError("Ventoy archive does not comply with version 1.1.19.")
    with ZipFile(BytesIO(b)) as z:
        prefix = "ventoy-1.1.19/"
        mbr = z.read(prefix + "boot/boot.img")
        efi = lzma.decompress(z.read(prefix + "ventoy/ventoy.disk.img.xz"))
    if len(efi) != 32 * MIB or len(mbr) != 512 or efi[510:512] != b"\x55\xaa":
        raise ValueError("Ventoy image incomplete.")
    return mbr, efi


def check_source(table, plan, parts, shrunk=False):
    data = table.regions()
    if len(data) != len(parts) or len(data) not in (1, 2):
        raise ValueError("Partition number changed.")
    for i, (t, u, start, size) in enumerate(data):
        p = parts[i]
        length = plan.data.size if shrunk and i == len(data) - 1 else p["size"]
        if (
            t != p["type"]
            or u != str(UUID(p["guid"]))
            or start != p["offset"]
            or size != length
            or t != (BASIC if i == len(data) - 1 else MSR)
        ):
            raise ValueError("Image does not fit the confirmed target.")
    if table.entries[-1][4] or data[-1][1] != plan.guid or table.size != plan.disk_size:
        raise ValueError("Protected or deviant data partition.")


def move_checked(f, old, new, size):
    """Copy backwards after offline validation and backup. Reject any readback mismatch."""
    if new < old or size <= 0:
        raise ValueError("Slide direction or size invalid.")
    expected = digest(f, old, size)
    if old != new:
        pos = size
        while pos:
            n = min(pos, BLOCK)
            pos -= n
            put(f, new + pos, read_at(f, old + pos, n))
        f.flush()
        if digest(f, new, size) != expected:
            raise OSError("Data changed after moving.")
    return expected.hex()


def rewrite_copy(f, plan, parts, stock, *, resized_ntfs=False):
    """Use a detached copy or the verified, backed-up offline volume after resize."""
    source = load(f, plan.disk_size)
    check_source(source, plan, parts, shrunk=not resized_ntfs)
    mbr, efi = stock
    if len(mbr) != 512 or len(efi) != 32 * MIB:
        raise ValueError("Ventoy is missing.")
    old = plan.original.offset
    nt = bytearray(read_at(f, old, 512))
    count = struct.unpack_from("<Q", nt, 40)[0]
    if (
        nt[3:11] != b"NTFS    "
        or nt[510:] != b"\x55\xaa"
        or nt[11:13] != b"\x00\x02"
        or (plan.data.size // 512 - count) not in ((1, nt[13]) if resized_ntfs else (1,))
        or read_at(f, old + plan.data.size - 512, 512) != nt
        or struct.unpack_from("<I", nt, 28)[0] != (old // 512) & 0xFFFFFFFF
    ):
        raise ValueError("NTFS Boot Sectors or File System Size Deviate from Plan.")
    hashes = []
    for p, r in reversed(list(zip(parts, plan.regions[3:]))):
        hashes.append(move_checked(f, p["offset"], r.offset, r.size))
    struct.pack_into("<I", nt, 28, plan.data.offset // 512)
    for at in (plan.data.offset, plan.data.end - 512):
        put(f, at, nt)
        if read_at(f, at, 512) != nt:
            raise OSError("NTFS launch sector not readable.")
    # Discard stale signatures in the new prefix. Never touch the retained data.
    gap = plan.regions[3].offset
    zero = bytes(BLOCK)
    for pos in range(0, gap, BLOCK):
        chunk = zero[:min(BLOCK, gap - pos)]
        if read_at(f,pos,len(chunk))!=chunk:
            put(f,pos,chunk)
    pmbr = bytearray(mbr)
    pmbr[384:400] = uuid4().bytes_le
    pmbr[440:444] = uuid4().bytes_le[:4]
    pmbr[92] = 0x22
    pmbr[446:510] = bytes(64)
    struct.pack_into(
        "<8sII",
        pmbr,
        446,
        b"\0\0\2\0\xee\xff\xff\xff",
        1,
        min(plan.disk_size // 512 - 1, 0xFFFFFFFF),
    )
    pmbr[510:] = b"\x55\xaa"
    put(f, 0, pmbr)
    put(f, plan.regions[1].offset, efi)
    if read_at(f, plan.regions[1].offset, len(efi)) != efi:
        raise OSError("VTOYEFI read-back error.")
    rows = []
    for i, r in enumerate(plan.regions):
        if i < 3:
            t, u = UUID(BASIC).bytes_le, uuid4().bytes_le
            flags = 1 << 63 if i == 1 else 0
            name = r.name.encode("utf-16le").ljust(72, b"\0")
        else:
            t, u, _, _, flags, name = source.entries[i - 3]
        rows.append((t, u, r.offset // 512, r.end // 512 - 1, flags, name))
    table = Table(source.disk_id, tuple(rows), plan.disk_size)
    table.write(f)
    return table, hashes
