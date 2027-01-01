"""Calculate a Ventoy prefix on a separate GPT data disk. All offsets are bytes."""

from dataclasses import dataclass
from uuid import UUID

MIB = 1 << 20
GIB = 1024 * MIB
BASIC = "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7"
MSR = "e3c9e316-0b5c-4db8-817d-f92df00215ae"


@dataclass(frozen=True)
class Region:
    name: str
    offset: int
    size: int

    @property
    def end(self):
        return self.offset + self.size


@dataclass(frozen=True)
class Plan:
    regions: tuple[Region, ...]
    original: Region
    guid: str
    disk_size: int

    @property
    def data(self):
        return self.regions[-1]

    @property
    def shrink(self):
        return self.original.size - self.data.size

    @property
    def move(self):
        return self.data.offset - self.original.offset

    def report(self):
        rows = [
            "Disk · New partitions at the beginning",
            f"Previous data from {self.original.offset / MIB:g} MiB · {self.original.size / GIB:.2f} GiB",
            f"Reduction to {self.shrink / MIB:g} MiB · shifting to {self.move / MIB:g} MiB",
            "",
            "Target                 Start (MiB)         Size (MiB)",
        ]
        for index, r in enumerate(self.regions, 1):
            rows.append(
                f"P{index} {r.name:<15} {r.offset / MIB:12,.1f}        {r.size / MIB:12,.1f}"
            )
        rows += [
            "",
            f"Data partition to be moved, including free blocks up to {self.data.size / GIB:.2f} GiB.",
            "The previous NTFS partition retains its GPT identifier. An existing Microsoft reserve remains before the NTFS partition.",
            "Free space at the end is counted first. A mere reduction does not postpone the beginning.",
            "Risk of power failure or reading errors. Have a tested external image and rescue device ready.",
        ]
        return "\n".join(rows)


def calculate(disk, system_number, gib=32, *, offline=False):
    if (
        type(gib) is not int
        or not 8 <= gib <= 128
        or type(disk["number"]) is not int
        or disk["number"] < 0
        or disk["number"] == system_number
        or not disk["uid"].strip()
        or disk["bus"] not in ("NVMe", "SATA", "ATA", "USB")
        or disk["sector"] != 512
        or disk["bytes"] % 512
        or disk["bytes"] < 16 * GIB
        or disk["safe"] is not True
    ):
        raise ValueError(
            "Choose a separate, healthy GPT drive with 512 byte sectors and 8 to 128 GiB target size."
        )
    parts = disk["parts"]
    if len(parts) not in (1, 2) or parts[-1]["type"] != BASIC:
        raise ValueError(
            "Exactly one NTFS data partition and optionally a Microsoft reserve are supported."
        )
    last = 34 * 512
    ids = set()
    for i, p in enumerate(parts, 1):
        uid = UUID(p["guid"])
        if (
            p["index"] != i
            or not uid.int
            or uid in ids
            or p["offset"] < last
            or (p["offset"] % MIB and not (p["type"] == MSR and p["offset"] == 34 * 512))
            or p["size"] % 512
            or p["size"] <= 0
            or p["safe"] is not True
        ):
            raise ValueError("Partition identifier, orientation or protection status not permitted.")
        ids.add(uid)
        last = p["offset"] + p["size"]
    end = (disk["bytes"] - 33 * 512) // MIB * MIB
    if last > disk["bytes"] - 33 * 512 or disk["fs"] != "NTFS":
        raise ValueError("Invalid GPT border or no NTFS. exFAT is not reduced.")
    boundary = gib * GIB
    regions = [
        Region("Ventoy", MIB, boundary - 545 * MIB),
        Region("VTOYEFI", boundary - 544 * MIB, 32 * MIB),
        Region("NVUNLOCK", boundary - 512 * MIB, 512 * MIB),
    ]
    if len(parts) == 2:
        msr = parts[0]
        padding = (-msr["size"]) % MIB
        if (
            msr["type"] != MSR
            or padding not in (0, 34 * 512)
            or msr["size"] + padding not in (16 * MIB, 128 * MIB)
        ):
            raise ValueError("Unknown additional partition. No moving possible.")
        regions.append(Region("MSR", boundary + padding, msr["size"]))
    original = Region("NTFS", parts[-1]["offset"], parts[-1]["size"])
    start = max(original.offset, regions[-1].end)
    size = min(original.size, end - start)
    if size < 2 * GIB or disk["free"] < original.size - size + 512 * MIB:
        raise ValueError(
            "At least 2 GiB NTFS and 512 MiB free reserve are required."
        )
    if size < original.size and not offline and (disk["min"] <= 0 or size < disk["min"]):
        raise ValueError(
            "NTFS can not safely be reduced far enough according to Windows or the limit is unknown."
        )
    regions.append(Region("NTFS", start, size))
    return Plan(tuple(regions), original, str(UUID(parts[-1]["guid"])), disk["bytes"])
