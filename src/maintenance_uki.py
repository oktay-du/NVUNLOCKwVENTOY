"""Assemble a local systemd-stub UKI and an independent firmware-readable GPT image."""

from pathlib import Path
from uuid import uuid4, UUID
from zipfile import ZipFile
import gzip
import hashlib
import io
import struct
import os
import json
import shutil

import front_image as g

BASE_SHA = "5dbad5a8e9f771db6aa679dca69c81e8e928e89ffa15c0c0b2e47ae9d1f85626"
MIB = 1024**2


def align(n, k):
    return (n + k - 1) // k * k


def archive(files):
    data = bytearray()
    for i, (name, b) in enumerate([*files.items(), ("TRAILER!!!", b"")], 1):
        if name.startswith("/") or ".." in name or "\\" in name or "\0" in name:
            raise ValueError("Invalid file name.")
        raw = name.encode() + b"\0"
        values = (i, 0o100600, 0, 0, 1, 0, len(b), 0, 0, 0, 0, len(raw), 0)
        data.extend(b"070701" + "".join(f"{v:08x}" for v in values).encode() + raw)
        data.extend(bytes(-len(data) % 4))
        data.extend(b)
        data.extend(bytes(-len(data) % 4))
    return gzip.compress(data, compresslevel=1, mtime=0)


def add_sections(stub, sections):
    pe = bytearray(stub)
    off = struct.unpack_from("<I", pe, 60)[0]
    if pe[off : off + 6] != b"PE\0\0\x64\x86":
        raise ValueError("Expected x64 stub")
    count = struct.unpack_from("<H", pe, off + 6)[0]
    opt = off + 24
    first = opt + struct.unpack_from("<H", pe, off + 20)[0]
    virtual, file = struct.unpack_from("<II", pe, opt + 32)
    size, header = struct.unpack_from("<II", pe, opt + 56)
    if first + 40 * (count + len(sections)) > header:
        raise ValueError("UEFI section space")
    initialized = struct.unpack_from("<I", pe, opt + 8)[0]
    for name, content in sections.items():
        start = align(len(pe), file)
        rawsize = align(len(content), file)
        size = align(size, virtual)
        struct.pack_into(
            "<8sIIIIIIHHI",
            pe,
            first + 40 * count,
            name.encode(),
            len(content),
            size,
            rawsize,
            start,
            0,
            0,
            0,
            0,
            0x40000040,
        )
        pe.extend(bytes(start - len(pe)))
        pe.extend(content)
        pe.extend(bytes(rawsize - len(content)))
        size += len(content)
        count += 1
        initialized += rawsize
    struct.pack_into("<H", pe, off + 6, count)
    struct.pack_into("<I", pe, opt + 8, initialized)
    struct.pack_into("<I", pe, opt + 56, align(size, virtual))
    struct.pack_into("<I", pe, opt + 64, 0)
    return bytes(pe)


def make(base, files, job, serial=False):
    raw = Path(base).read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA:
        raise ValueError("Linux package not released for this build.")
    with ZipFile(io.BytesIO(raw)) as z:
        payload = {**files, "work/job.json": json.dumps(job, sort_keys=True).encode()}
        initrd = z.read("base.gz")
        initrd += bytes(-len(initrd) % 4) + archive(payload)
        args = b"quiet loglevel=3 panic=20 console=tty0" + (
            b" console=ttyS0,115200" if serial else b""
        )
        uki = add_sections(
            z.read("stub"),
            {
                ".osrel": b'ID=nvmaintenance\nNAME="NVUNLOCK Maintenance"\n',
                ".cmdline": args + b"\0",
                ".linux": z.read("kernel"),
                ".initrd": initrd,
            },
        )
    if len(uki) > 400 * MIB:
        raise ValueError("Maintenance image too large.")
    return uki


def disk_image(path, files, *, compact=False):
    """New sparse GPT disk file with one FAT32 ESP. Never opens an existing path."""
    path = Path(path)
    if path.suffix.lower() != ".img" or not files or "EFI/BOOT/BOOTX64.EFI" not in files:
        raise ValueError("A new .img file and an EFI launcher are required.")
    capacity = 512
    if compact:
        used = sum(len(b) for b in files.values()) + 3 * MIB
        capacity = next((n for n in (64, 128, 256, 512) if used <= n * MIB), 512)
    size = (capacity + 2) * MIB
    if shutil.disk_usage(path.parent).free < size + 6 * MIB:
        raise ValueError(f"At least {capacity + 8} Keep MiB free.")
    sectors = capacity * MIB // 512
    cluster = capacity * 8
    fatsz = 1024
    first = MIB + (32 + 2 * fatsz) * 512
    limit = (sectors - 32 - 2 * fatsz) // (cluster // 512) + 2
    fat = bytearray(fatsz * 512)
    struct.pack_into("<II", fat, 0, 0xFFFFFF8, 0xFFFFFFF)
    nxt = 2
    directories = {"": (2, 2, bytearray())}

    def alloc(count):
        nonlocal nxt
        start = nxt
        if nxt + count > limit:
            raise ValueError("FAT32 full.")
        for i in range(count):
            struct.pack_into("<I", fat, nxt * 4, nxt + 1 if i + 1 < count else 0xFFFFFFF)
            nxt += 1
        return start

    def pos(c):
        return first + (c - 2) * cluster

    def entry(alias, flag, c, n):
        item = bytearray(32)
        item[:11] = alias
        item[11] = flag
        struct.pack_into("<H", item, 20, c >> 16)
        struct.pack_into("<HI", item, 26, c & 65535, n)
        return item

    def add(parent, name, flag, c, n):
        buf = directories[parent][2]
        if not name or any(x in name for x in ("/", "\\", ":", "\0")) or name in (".", ".."):
            raise ValueError(name)
        short = name.upper().split(".")
        regular = (
            len(short) <= 2
            and len(short[0]) <= 8
            and (len(short) == 1 or len(short[1]) <= 3)
            and all(t.isascii() and t.replace("_", "").replace("-", "").isalnum() for t in short)
        )
        if regular:
            alias = (short[0].ljust(8) + (short[1] if len(short) == 2 else "").ljust(3)).encode()
        else:
            alias = f"NV{len(buf) // 32:06}BIN".encode()
            cs = 0
            for ch in alias:
                cs = (((cs & 1) << 7) + (cs >> 1) + ch) & 255
            text = (name + "\0").encode("utf-16le")
            text += b"\xff" * (-len(text) % 26)
            for j in reversed(range(len(text) // 26)):
                part = text[j * 26 : (j + 1) * 26]
                buf.extend(
                    bytes([j + 1 + (64 if (j + 1) * 26 == len(text) else 0)])
                    + part[:10]
                    + bytes([15, 0, cs])
                    + part[10:22]
                    + bytes(2)
                    + part[22:]
                )
        buf.extend(entry(alias, flag, c, n))
        if len(buf) > cluster * (1 if parent else root_clusters):
            raise ValueError("Too many FAT files.")

    # Reserve a contiguous root directory for long GPU asset names on small volumes.
    root_slots = sum(1 + (len(name.encode("utf-16le")) + 27) // 26 for name in files)
    root_clusters = max(1, align(root_slots * 32, cluster) // cluster)
    alloc(root_clusters)
    with path.open("xb+") as f:
        f.truncate(size)
        mbr = bytearray(512)
        struct.pack_into("<8sII", mbr, 446, b"\0\0\2\0\xee\xff\xff\xff", 1, size // 512 - 1)
        mbr[510:] = b"\x55\xaa"
        g.put(f, 0, mbr)
        row = (
            UUID("c12a7328-f81f-11d2-ba4b-00a0c93ec93b").bytes_le,
            uuid4().bytes_le,
            2048,
            2048 + sectors - 1,
            0,
            "NVIMAGE".encode("utf-16le").ljust(72, b"\0"),
        )
        g.Table(uuid4().bytes_le, (row,), size).write(f)
        for name, data in files.items():
            parent = ""
            pieces = name.split("/")
            for part in pieces[:-1]:
                key = parent + "/" + part
                if key not in directories:
                    c = alloc(1)
                    up = directories[parent][0] if parent else 0
                    directories[key] = (
                        c,
                        up,
                        entry(b".          ", 16, c, 0) + entry(b"..         ", 16, up, 0),
                    )
                    add(parent, part, 16, c, 0)
                parent = key
            c = alloc(align(len(data), cluster) // cluster)
            add(parent, pieces[-1], 32, c, len(data))
            g.put(f, pos(c), data)
            if g.digest(f, pos(c), len(data)) != hashlib.sha256(data).digest():
                raise IOError(name)
        for c, _, buf in directories.values():
            g.put(f, pos(c), buf)
        boot = bytearray(512)
        boot[:11] = b"\xeb\x58\x90MSWIN4.1"
        struct.pack_into(
            "<HBHBHHBHHHIIIHHIHH",
            boot,
            11,
            512,
            cluster // 512,
            32,
            2,
            0,
            0,
            248,
            0,
            63,
            255,
            2048,
            sectors,
            fatsz,
            0,
            0,
            2,
            1,
            6,
        )
        boot[64:67] = b"\x80\0\x29"
        boot[67:71] = uuid4().bytes[:4]
        boot[71:90] = b"NO NAME    FAT32   "
        boot[510:] = b"\x55\xaa"
        info = bytearray(512)
        info[:4] = b"RRaA"
        info[484:488] = b"rrAa"
        struct.pack_into("<II", info, 488, limit - nxt, nxt)
        info[510:] = b"\x55\xaa"
        for idx in (0, 6):
            g.put(f, MIB + idx * 512, boot + info)
        for idx in (0, 1):
            g.put(f, MIB + (32 + idx * fatsz) * 512, fat)
        f.flush()
        os.fsync(f.fileno())
    return path
