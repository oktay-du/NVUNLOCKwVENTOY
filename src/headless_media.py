"""Target-side media workflow. All device identities come from the target OS."""

import json
from pathlib import Path
import re
import subprocess

import catalog
import headless as op
import profiles


def windows_devices():
    import local_boot

    rows = profiles.disks() + [local_boot.device_id(d) for d in local_boot.inventory()["separate"]]
    return [
        r
        for r in rows
        if len(r.split("|")) in (6, 7)
        and r.split("|")[1].strip()
        and r.split("|")[3].isdigit()
        and r.split("|")[2].isdigit()
        and sum(
            v.split("|")[1].strip().casefold() == r.split("|")[1].strip().casefold()
            for v in rows
            if "|" in v
        )
        == 1
    ]


def windows_layout(identity):
    _, uid, size, number, *_ = identity.split("|")
    if not number.isdigit() or len(number) > 6 or uid.startswith("-") or not uid.isprintable():
        raise ValueError("Invalid disk identity")
    query = (
        "$ErrorActionPreference='Stop';$d=Get-Disk -Number " + str(int(number)) + ";"
        "$p=@(Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue | "
        "Select-Object PartitionNumber,Offset,Size,Guid,Type,DriveLetter,IsSystem,IsBoot);"
        "$os=(Get-Partition -DriveLetter $env:SystemDrive[0]).DiskNumber;"
        "if ($d.Number -eq $os -or $d.IsBoot -or $d.IsSystem -or $d.IsReadOnly -or "
        "$d.IsOffline -or $d.IsClustered -or $d.HealthStatus -ne 'Healthy' -or "
        "$d.NumberOfPartitions -ne $p.Count -or $p.IsBoot -contains $true -or "
        "$p.IsSystem -contains $true -or @((Get-Disk)|Where-Object UniqueId -eq $d.UniqueId).Count -ne 1)"
        "{throw 'Protected, duplicate or unreadable disk'};"
        "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"
        "@{uid=$d.UniqueId;size=$d.Size;bus=[string]$d.BusType;style=[string]$d.PartitionStyle;"
        "partitions=$p}|ConvertTo-Json -Depth 5 -Compress"
    )
    obj = json.loads(
        subprocess.check_output(
            [catalog.pwsh_exe(), "-NoProfile", "-NonInteractive", "-Command", query], timeout=30
        )
    )
    bus = ("NVMe", "SATA", "ATA") if identity.endswith("|internal") else ("USB", "SD", "MMC")
    if obj["uid"] != uid or obj["size"] != int(size) or obj["bus"] not in bus:
        raise ValueError("Disk changed")
    return obj


def modes(identity, layout):
    state = identity.split("|")[4]
    if (
        not layout["partitions"]
        and state in ("plain", "empty")
        and layout["style"] in ("RAW", "GPT")
    ):
        return ["new"]
    if state == "system" and len(layout["partitions"]) >= 3:
        return ["update"]
    if state == "plain" and len(layout["partitions"]) == 1 and layout["style"] == "GPT":
        return ["keep"]
    return []


def windows_args(identity, cfg, keep, data_gib=None):
    root, uid, size, num, *_ = identity.split("|")
    args = [
        catalog.pwsh_exe(),
        "-NoProfile",
        "-NonInteractive",
        "-File",
        str(catalog.ROOT / "Create-USB.ps1"),
        "-DiskNumber",
        num,
        "-AppDir",
        str(catalog.APP_DIR),
        "-ExpectedId",
        uid,
        "-ExpectedSize",
        size,
        "-GpuFamily",
        cfg["maker_family"],
        "-ProfileLetter",
        "D" if cfg["route"] == "tu10x" else "E",
    ]
    if identity.endswith("|internal"):
        args.append("-SeparateDisk")
    if keep is not None:
        if data_gib is not None or not re.fullmatch(r"[A-Z]:\\", root):
            raise ValueError("Invalid keep-data request")
        args += [
            "-PreserveConfirmed",
            "-Letter",
            root[0],
            "-ExpectedPartition",
            keep["Guid"],
            "-ExpectedPartSize",
            str(keep["SizeBefore"]),
            "-ExpectedAfter",
            str(keep["SizeAfter"]),
            "-NeedBytes",
            str(256 * 1024**2),
        ]
    else:
        args.extend(["-RecreateConfirmed", "-RequireEmpty"])
        if data_gib is not None:
            args += ["-Ntfs", "-NtfsGib", str(data_gib)]
    return args


def match_device(before, devices):
    old = before.split("|")
    matches = [
        row
        for row in devices
        if row.split("|")[1:4] == old[1:4]
        and row.endswith("|internal") == before.endswith("|internal")
    ]
    if len(matches) != 1 or matches[0].split("|")[4] != "system":
        raise ValueError("Expected exactly one matching Ventoy and NVUNLOCK disk")
    return matches[0]


def volume_roots(live):
    return tuple(Path(live[key] + ":\\") for key in ("p1Letter", "nvLetter"))


def minimal_files(p1, nv, ini, menu):
    """Keep stock ISO browsing on startup, with the GPU boot path under F6."""
    import rc7_assets as rc
    records = rc.usb_records(nv, ini)
    if not profiles.managed_menu(profiles.safe(p1, profiles.GRUB)):
        raise ValueError("Existing foreign F6 menu")
    control = [{"VTOY_DEFAULT_SEARCH_ROOT": "/YUMI"}, {"VTOY_DEFAULT_MENU_MODE": "0"}]
    records[profiles.GRUB] = (profiles.safe(p1, profiles.GRUB), profiles.boot_menu(menu, "Windows", 10).encode())
    records[profiles.CFG] = (profiles.safe(p1, profiles.CFG), json.dumps({"control": control}, indent=2).encode())
    return records


def create_minimal(identity, layout, cfg, *, keep=None, pause=False):
    """Execute a confirmed removable USB plan. Never fall back from keep to erase."""
    import partitions
    import rc7_assets as rc
    import settings_model as sm
    import usb_modes
    if layout["bus"] != "USB" or not cfg.get("device_exact") or not cfg.get("rc7"):
        raise ValueError("Select a USB device and an exact supported GPU.")
    partitions.plan(layout["size"] / 1024**3, setup="minimal")
    letter = "D" if cfg["route"] == "tu10x" else "E"
    import device_profile
    state = rc.single_state(device_profile.minimal_settings(cfg))
    sm.render_tx_ini(letter, state, 2, device=cfg)
    sm.render_ventoy_cfg(letter, state, False)
    args = windows_args(identity, cfg, keep, None) + ["-Minimal"]
    if pause:
        args.append("-PauseParagon")
    if keep is not None:
        check_keep_paths(identity)
        check = usb_modes.preserve_report(identity, 256 * 1024**2, minimal=True)
        if any(check[k] != v for k, v in keep.items() if k != "Remaining"):
            raise ValueError("Preservation plan changed")
    else:
        if layout["partitions"]:
            args.remove("-RequireEmpty")
        args.extend(["-ExpectedUsbLayout", usb_layout_key(layout)])
    result = op.inside(catalog.APP_DIR, "create-usb-result.json")
    prior = result.stat().st_mtime_ns if result.exists() else None
    if identity not in profiles.disks() or windows_layout(identity) != layout:
        raise ValueError("USB device changed before creation")
    op.run(args)
    if result.stat().st_mtime_ns == prior:
        raise ValueError("Missing new installation receipt")
    created = json.loads(result.read_bytes())
    if created.get("family") != cfg["maker_family"] or created.get("profile") != letter:
        raise ValueError("Unexpected GPU profile")
    fresh = match_device(identity, profiles.disks())
    configure(fresh, cfg, created, minimal=True)
    return fresh


def configure(identity, cfg, created=None, *, reviewed=None, data=None, minimal=False):
    import rc7_assets as rc
    import settings_model as sm
    from usb_target import read_target, validate_target

    live = read_target(identity)
    validate_target(live, int(identity.split("|")[3]), identity.split("|")[0], created)
    snapshot = windows_layout(identity)
    if reviewed is not None and snapshot != reviewed:
        raise ValueError("Partition layout changed since review")
    p1, nv = volume_roots(live)
    for root in (p1, nv):
        if any(
            profiles.safe(root, name).exists()
            for name in ("chain-target.txt", "chain-target-disk.txt")
        ):
            raise ValueError("Check conflicting boot markers")

    def guard():
        if (
            identity not in profiles.media_disks(identity)
            or windows_layout(identity) != snapshot
            or read_target(identity) != live
        ):
            raise ValueError("Disk identity or layout changed")

    guard()
    if created is None:
        # A file update keeps the existing boot settings, profiles and rescue ISO intact.
        ini = profiles.safe(nv, "tx.ini")
        if not ini.is_file() or ini.stat().st_size > 262144:
            raise ValueError("No valid NVUNLOCK configuration to preserve")
        grub = profiles.safe(p1, profiles.GRUB)
        if (
            not grub.is_file()
            or not profiles.managed_menu(grub)
            or "($vtoydev,3)/" + rc.VENTOY not in grub.read_text(encoding="utf-8-sig")
            or not rc.installed(profiles.safe(nv, rc.VENTOY))
            or profiles.safe(nv, rc.DIRECT).exists()
        ):
            raise ValueError("Review this boot layout in Studio before migrating loaders")
        original = ini.read_bytes()
        text = original.decode("utf-8-sig")
        assets = rc.stage(cfg["maker_family"])
        assets["ssdiag.exe"] = rc.asset(rc.DIAG).read_bytes()
        records = rc.usb_records(nv, text, assets)
        # Preserve the exact encoding, line breaks and all custom settings.
        records["P3/tx.ini"] = (ini, original)
        if ini.read_bytes() != original:
            raise ValueError("Configuration changed during preparation")
        stored = profiles.commit_files(p1, records, guard)
        bins = [key for key in assets if key.endswith(".bin")]
    else:
        import device_profile
        state = rc.single_state(device_profile.minimal_settings(cfg) if minimal else sm.defaults())
        letter = "D" if cfg["route"] == "tu10x" else "E"
        ini = sm.render_tx_ini(letter, state, 2, device=cfg)
        menu = sm.render_ventoy_cfg(letter, state, False)
        if minimal:
            stored = profiles.commit_files(p1, minimal_files(p1, nv, ini, menu), guard)
        else:
            stored = profiles.apply(
                p1,
                "Windows",
                10,
                cfg["name"],
                "W",
                set(),
                False,
                identity=identity,
                installer_settings=state,
                ntfs_partition={"enabled": data is not None, "gib": data or 0},
                deploy=True,
                boot_files=(nv, ini, menu, None),
                guard=guard,
            )
        bins = created["bins"]
    guard()
    if (
        not rc.verified(nv / rc.VENTOY, rc.EFI_SHA)
        or not rc.verified(nv / "ssdiag.exe", rc.DIAG_SHA)
        or not bins
        or not all(profiles.safe(nv, f).stat().st_size for f in bins)
    ):
        raise ValueError("Media verification failed. Keep it connected.")
    print("Verified the disk identity, boot files and payload. Backup:", stored)


def check_keep_paths(identity):
    root = Path(identity.split("|")[0])
    for name in ("ventoy", "Profiles", "chain-target.txt", "chain-target-disk.txt"):
        if profiles.safe(root, name).exists():
            raise ValueError("Existing media files need separate review: " + name)


def usb_command(action, *, setup="minimal"):
    import sys

    if not op.WIN:
        print("USB setup requires a Windows target. No changes made.", file=sys.stderr)
        return 1
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Use an interactive administrator terminal. Piped input is disabled.", file=sys.stderr)
        return 1
    try:
        op.require_admin()
        windows_menu(action, setup=setup)
        return 0
    except (EOFError, op.Cancelled):
        print("Cancelled.")
        return 2
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, KeyError) as exc:
        print("Stopped:", op.clean(exc), file=sys.stderr)
        return 1


def usb_selection(action):
    if action not in ("new", "update"):
        raise ValueError("Choose new or update")
    eligible = {}
    for identity in profiles.disks():
        if len(identity.split("|")) != 6 or not identity.split("|")[1].strip():
            continue
        try:
            layout = windows_layout(identity)
        except (ValueError, OSError, subprocess.SubprocessError):
            continue
        if layout["bus"] != "USB":
            continue
        if action == "update" and action not in modes(identity, layout):
            continue
        eligible[identity] = layout
    if not eligible:
        raise ValueError("No eligible USB drive. Update requires a compatible NVUNLOCK installation.")
    identity = op.pick("USB drive", eligible, profiles.usb_label)
    return identity, eligible[identity]


def usb_layout_key(layout):
    if layout["bus"] != "USB" or layout["style"] not in ("GPT", "MBR", "RAW"):
        raise ValueError("Unexpected USB layout")
    parts = sorted(layout["partitions"], key=lambda item: item["PartitionNumber"])
    return layout["style"] + "".join(
        "_{PartitionNumber}-{Offset}-{Size}".format(**item) for item in parts
    )


def windows_menu(shortcut=None, *, setup="standard"):
    import gpu_config
    import partitions
    import usb_modes

    if shortcut:
        identity, layout = usb_selection(shortcut)
        mode = shortcut
        devices = profiles.disks
    else:
        devices = windows_devices
        identity = op.pick("USB or separate internal disk", devices(), profiles.usb_label)
        layout = windows_layout(identity)
        mode = op.pick(
            "Eligible operation",
            modes(identity, layout),
            lambda m: {
                "new": "Initialize empty disk, install Ventoy and NVUNLOCK",
                "keep": "Keep data on P1, use free space or shrink supported NTFS",
                "update": "Refresh verified rc7 files only, preserve existing configuration",
            }[m],
        )
    card = op.pick(
        "NVIDIA target for NVUNLOCK",
        [
            c
            for c in catalog.detect()
            if re.fullmatch("[0-9A-F]{4}", c[0]) and gpu_config.route_for(c[0])[0]
        ],
    )
    cfg = gpu_config.resolve(card[0], card[1], card[2])
    if mode != "update":
        import rc7_assets as rc
        import settings_model as sm

        state = rc.single_state(sm.defaults())
        letter = "D" if cfg["route"] == "tu10x" else "E"
        sm.render_tx_ini(letter, state, 2, device=cfg)
        sm.render_ventoy_cfg(letter, state, False)
    details = dict(
        disk=profiles.usb_label(identity),
        layout=layout,
        gpu=card,
        operation=mode,
        downloads="Verified provider assets on this PC",
    )
    minimal = shortcut == "new" and setup == "minimal"
    data = keep = None
    if mode == "keep":
        check_keep_paths(identity)
        keep = usb_modes.preserve_report(identity, 256 * 1024**2)
        print(usb_modes.describe_plan(keep))
        details["warning"] = (
            "Partition table and boot area will change. Verify an independent backup first."
        )
    if mode == "new":
        if not shortcut:
            value = input("Optional DATA partition in GiB (0 for remainder, Enter for none): ").strip()
            data = int(value) if value else None
        details["create"] = partitions.plan(
            layout["size"] / 1024**3, {"enabled": data is not None, "gib": data or 0}, setup=setup
        )
        details["warning"] = (
            "ERASE ALL partitions and files on this USB drive. Confirm the disk and your backup."
            if shortcut else "This initializes the entire empty disk. Check the identity and your backup."
        )
    verb = "ERASE" if shortcut == "new" else mode.upper()
    with op.approved("media", details, confirm=verb + " DISK " + identity.split("|")[3]):
        if (
            identity not in devices()
            or windows_layout(identity) != layout
            or card not in catalog.detect()
        ):
            raise ValueError("Disk or GPU changed")
        if minimal:
            create_minimal(identity, layout, cfg)
            return
        created = None
        if mode != "update":
            if keep is not None:
                check_keep_paths(identity)
                check = usb_modes.preserve_report(identity, 256 * 1024**2)
                if any(check[k] != v for k, v in keep.items() if k != "Remaining"):
                    raise ValueError("Preservation plan changed")
            result = op.inside(catalog.APP_DIR, "create-usb-result.json")
            prior = result.stat().st_mtime_ns if result.exists() else None
            args = windows_args(identity, cfg, keep, data)
            if shortcut == "new":
                if layout["partitions"]:
                    args.remove("-RequireEmpty")
                args.extend(["-ExpectedUsbLayout", usb_layout_key(layout)])
            op.run(args)
            if result.stat().st_mtime_ns == prior:
                raise ValueError("No fresh installation receipt")
            created = json.loads(result.read_bytes())
            if created.get("family") != cfg["maker_family"]:
                raise ValueError("Creation receipt has a different GPU family")
            identity = match_device(identity, devices())
        configure(identity, cfg, created, reviewed=layout if mode == "update" else None, data=data)


def linux_devices():
    args = ["lsblk", "-bJ", "-o", "NAME,TYPE,TRAN,SIZE,RO,MODEL,SERIAL,MOUNTPOINTS,FSTYPE,PTTYPE"]
    return json.loads(subprocess.check_output(args, timeout=15))["blockdevices"]


def linux_blank(row):
    return (
        row.get("type") == "disk"
        and row.get("tran") in ("usb", "nvme", "sata")
        and re.fullmatch(r"(sd[a-z]+|nvme\d+n\d+)", row.get("name", "")) is not None
        and row.get("ro") in (False, 0)
        and bool(str(row.get("serial") or "").strip())
        and all(key in row for key in ("fstype", "pttype", "mountpoints"))
        and isinstance(row["mountpoints"], list)
        and isinstance(row.get("size"), int)
        and row["size"] > 0
        and not row.get("children")
        and not row.get("fstype")
        and not row.get("pttype")
        and not any(row.get("mountpoints") or [])
    )


def linux_check(row):
    if not linux_blank(row):
        raise ValueError("Select a blank, identifiable, unmounted drive")
    current = [d for d in linux_devices() if d.get("serial") == row["serial"]]
    if current != [row] or any((Path("/sys/class/block") / row["name"] / "holders").iterdir()):
        raise ValueError("Disk busy or changed")
    dev = "/dev/" + row["name"]
    if subprocess.check_output(["wipefs", "--no-act", "--noheadings", dev], timeout=15).strip():
        raise ValueError("Disk has existing signatures")
    return dev


def inventory():
    if op.WIN:
        for identity in windows_devices():
            print(op.clean(profiles.usb_label(identity)))
            print(json.dumps(windows_layout(identity), indent=2))
    else:
        print(json.dumps(linux_devices(), indent=2))


def menu():
    op.require_admin()
    if op.WIN:
        return windows_menu()
    row = op.pick("Blank Linux disks", [d for d in linux_devices() if linux_blank(d)])
    dev = linux_check(row)
    with op.approved(
        "partition",
        {
            "disk": row,
            "editor": "cfdisk on a blank disk. Write commits the partition table. "
            "This does not install Windows Ventoy assets.",
        },
        confirm="PARTITION",
    ):
        if linux_check(row) != dev:
            raise ValueError("Target changed")
        op.run(["cfdisk", "--lock=yes", dev])
        after = [
            d
            for d in linux_devices()
            if d.get("serial") == row["serial"] and d.get("name") == row["name"]
        ]
        if len(after) != 1:
            raise ValueError("Cannot verify disk after editor")
        print(json.dumps(after[0], indent=2))
