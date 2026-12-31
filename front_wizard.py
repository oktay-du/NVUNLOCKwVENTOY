"""Create and inspect an independent Windows VHD rehearsal of an SSD migration."""

from ui_language import tr
import json
import os
import queue
import shutil
import stat
import struct
import subprocess
import threading
import urllib.request
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

import front_image as image
import front_layout as geometry
import local_boot
import profiles
import rc7_assets as rc
import settings_model
from catalog import APP_DIR, pwsh_exe, script_path


def collect(d, layout):
    for live in layout.get("front", []):
        fields = ("uid", "number", "bytes", "sector", "parts", "root", "fs", "bus", "safe")
        if all(live[k] == d[k] for k in fields) and live["number"] != layout["number"]:
            return live
    raise ValueError("SSD, partition or drive letter has changed.")


def stage(bundle, cfg, state, esp):
    if not cfg.get("rc7") or not cfg.get("device_exact") or not esp:
        raise ValueError("Local GPU or Windows launch destination missing.")
    state = rc.single_state(state, esp)
    letter = "D" if cfg["route"] == "tu10x" else "E"
    assets = rc.stage(cfg["maker_family"])
    diag = rc.asset(rc.DIAG).read_bytes()
    if rc.sha(diag) != rc.DIAG_SHA:
        raise ValueError("SSDiag verification failed.")
    assets[rc.VENTOY] = assets.pop(rc.DIRECT)
    menu = settings_model.render_ventoy_cfg(letter, state, False)
    cfgfile = settings_model.render_tx_ini(letter, state, 2, device=cfg)
    if rc.WINDOWS not in cfgfile or str(UUID(esp)) not in cfgfile.lower():
        raise ValueError("Windows target has not been adopted.")
    control = [
        {"VTOY_DEFAULT_SEARCH_ROOT": "/YUMI"},
        {"VTOY_DEFAULT_MENU_MODE": "0"},
        {"VTOY_DEFAULT_IMAGE": "F6>0"},
        {"VTOY_MENU_TIMEOUT": "10"},
    ]
    for name, b in {
        **{"P3/" + key: blob for key, blob in assets.items()},
        "P3/tx.ini": cfgfile.encode(),
        "P1/ssdiag.exe": diag,
        "P3/ssdiag.exe": diag,
        "P1/ventoy/ventoy_grub.cfg": profiles.boot_menu(menu, "Windows", 10).encode(),
        "P1/ventoy/ventoy.json": json.dumps({"control": control}, indent=2).encode(),
    }.items():
        profiles.write(profiles.safe(bundle, name), b)
    cache = profiles.safe(APP_DIR, "VentoyInstaller/" + image.ARCHIVE)
    if not cache.exists():
        with urllib.request.urlopen(
            "https://github.com/ventoy/Ventoy/releases/download/v1.1.19/" + image.ARCHIVE,
            timeout=60,
        ) as response:
            data = response.read(20 * geometry.MIB)
        if rc.sha(data) != image.DIGEST:
            raise ValueError("Ventoy checksum invalid.")
        profiles.write(cache, data)
    return image.ventoy(cache)


def run_vhd(action, path, plan, table, bundle):
    if action not in ("Shrink", "Prepare", "Finish"):
        raise ValueError("Unknown VHD step.")
    cmd = [
        pwsh_exe(),
        "-NoProfile",
        "-NonInteractive",
        "-File",
        str(script_path("FrontImage.ps1")),
        "-Image",
        str(path),
        "-DiskGuid",
        str(UUID(bytes_le=table.disk_id)),
        "-DataGuid",
        plan.guid,
        "-Bytes",
        str(plan.disk_size),
        "-Prefix",
        str(plan.regions[2].end),
        "-Action",
        action,
        "-After",
        str(plan.data.size),
        "-Bundle",
        str(bundle),
    ]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode or ("VHD OK " + action).encode() not in result.stdout:
        raise OSError(action + " · " + result.stderr.decode("utf8", "replace")[-800:])


def source_table(f, plan, parts):
    if (
        not stat.S_ISREG(os.fstat(f.fileno()).st_mode)
        or os.fstat(f.fileno()).st_size != plan.disk_size + 512
    ):
        raise ValueError(
            "Only complete fixed VHD files of the selected SSD are accepted."
        )
    footer = bytearray(image.read_at(f, plan.disk_size, 512))
    checksum = struct.unpack_from(">I", footer, 64)[0]
    footer[64:68] = bytes(4)
    if (
        footer[:8] != b"conectix"
        or checksum != (~sum(footer) & 0xFFFFFFFF)
        or struct.unpack_from(">I", footer, 60)[0] != 2
        or struct.unpack_from(">Q", footer, 48)[0] != plan.disk_size
    ):
        raise ValueError("Invalid fixed VHD or different size.")
    table = image.load(f, plan.disk_size)
    image.check_source(table, plan, parts)
    return table


def copy_source(source, work, plan, parts):
    with source.open("rb") as f:
        table = source_table(f, plan, parts)
        with work.open("xb") as target:
            shutil.copyfileobj(f, target, image.BLOCK)
            target.flush()
            os.fsync(target.fileno())
        with work.open("rb") as target:
            if image.digest(f, 0, plan.disk_size + 512) != image.digest(
                target, 0, plan.disk_size + 512
            ):
                raise ValueError("The working copy does not match the source VHD.")
    return table


def isolated(table):
    # The source disk may still be online. Avoid duplicate GPT identifiers while mounted.
    entries = tuple((row[0], uuid4().bytes_le, *row[2:]) for row in table.entries)
    return image.Table(uuid4().bytes_le, entries, table.size)


def restore_ids(updated, source):
    entries = updated.entries[:3] + tuple(
        (new[0], old[1], *new[2:])
        for new, old in zip(updated.entries[3:], source.entries, strict=True)
    )
    return image.Table(source.disk_id, entries, source.size)


def rehearse(source, destination, d, plan, cfg, state, esp, progress):
    source = source.resolve(strict=True)
    dest = destination.resolve(strict=True)
    if source.suffix.lower() != ".vhd" or not source.is_file() or not dest.is_dir():
        raise ValueError("Select a fixed VHD and your own destination directory.")
    if dest.drive.upper() == d["root"][:2].upper() or source.drive.upper() == d["root"][:2].upper():
        raise ValueError("Store image and working copy outside of the selected SSD.")
    if shutil.disk_usage(dest).free < plan.disk_size + 2 * geometry.GIB:
        raise ValueError("Space required for a full VHD and 2 GiB reserve.")
    path = dest / ("nvfront-" + uuid4().hex + ".vhd")
    with source.open("rb") as f:
        source_table(f, plan, d["parts"])
    with TemporaryDirectory(dir=dest, prefix="nv-stage-") as folder:
        bundle = Path(folder)
        progress("Verify Ventoy and GPU files …")
        stock = stage(bundle, cfg, state, esp)
        progress("Write a copy and compare it completely …")
        original = copy_source(source, path, plan, d["parts"])
        table = isolated(original)
        specs = [
            dict(p, guid=str(UUID(bytes_le=r[1])))
            for p, r in zip(d["parts"], table.entries, strict=True)
        ]
        plan = replace(plan, guid=specs[-1]["guid"])
        with path.open("r+b") as f:
            table.write(f)
        progress("Windows only checks and reduces the NTFS copy …")
        run_vhd("Shrink", path, plan, table, bundle)
        progress("Move NTFS to the rear and compare blocks …")
        with path.open("r+b") as f:
            updated, _ = image.rewrite_copy(f, plan, specs, stock)
            f.flush()
            os.fsync(f.fileno())
        for action, text in [
            ("Prepare", "Format and populate new partitions …"),
            ("Finish", "Windows reads the image again …"),
        ]:
            progress(text)
            run_vhd(action, path, plan, updated, bundle)
        with path.open("r+b") as f:
            if image.load(f, plan.disk_size) != updated:
                raise OSError("GPT changed after hanging.")
            restore_ids(updated, original).write(f)
            f.flush()
            os.fsync(f.fileno())
            progress("SHA-256 of the finished image …")
            checksum = image.digest(f, 0, plan.disk_size + 512).hex()
        with path.with_suffix(".sha256").open("x", encoding="ascii") as out:
            out.write(checksum + "  " + path.name + "\n")
    return path


def open_dialog(parent, selected, get_cfg, get_state, local_windows):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    window = tk.Toplevel(parent)
    window.title(tr("SSD · Place at the beginning"))
    window.transient(parent)
    window.geometry("810x610")
    window.minsize(680, 480)
    window.grab_set()
    body = ttk.Frame(window, padding=15)
    body.pack(fill="both", expand=True)
    ttk.Label(
        body,
        text=tr(f"Disk {selected['number']}   ·   {selected['model']}   ·   {selected['root']}   ·   NTFS"),
        style="Header.TLabel",
    ).pack(anchor="w")
    bar = ttk.Frame(body)
    bar.pack(fill="x", pady=10)
    ttk.Label(bar, text=tr("Place at the beginning in GiB")).pack(side="left")
    size = tk.StringVar(value="32")
    field = ttk.Spinbox(bar, from_=8, to=128, width=6, textvariable=size)
    field.pack(side="left", padx=10)
    progress = tk.StringVar()
    row = ttk.Frame(body)
    row.pack(side="bottom", fill="x", pady=4)
    status = ttk.Label(body, textvariable=progress, wraplength=640)
    status.pack(side="bottom", anchor="w", pady=6)
    text = tk.Text(
        body, bg="#0b1f22", fg="#eef9fa", padx=12, pady=12, wrap="word", font=("Consolas", 10)
    )
    scroll = ttk.Scrollbar(body, command=text.yview)
    text.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    text.pack(fill="both", expand=True)
    active = {}
    events = queue.Queue()

    def display(value):
        text.configure(state="normal")
        text.delete("1.0", "end")
        text.insert("1.0", value)
        text.configure(state="disabled")

    def lock(value):
        active["busy"] = value
        for btn in (field, check, close):
            btn.configure(state="disabled" if value else "normal")
        create.configure(state="normal" if not value and active.get("plan") else "disabled")

    def changed(*args):
        active.pop("plan", None)
        create.configure(state="disabled")
        display("Size changed. Please check again.")

    def run(work, on_done):
        lock(True)

        def job():
            try:
                events.put(("ok", work()))
            except Exception as exc:
                events.put(("error", str(exc)))

        def poll():
            try:
                kind, result = events.get_nowait()
            except queue.Empty:
                window.after(150, poll)
                return
            if kind == "status":
                progress.set(result)
                window.after(75, poll)
                return
            lock(False)
            if kind == "ok":
                on_done(result)
            else:
                progress.set("Process stopped. Physical SSD unchanged.")
                display(result)

        threading.Thread(target=job, daemon=False).start()
        window.after(100, poll)

    def inspect():
        changed()
        if not size.get().isdigit() or not 8 <= int(size.get()) <= 128:
            display("Please choose between 8 and 128 GiB.")
            return
        gib = int(size.get())
        progress.set("Windows determines the possible NTFS reduction …")

        def ready(layout):
            try:
                disk = collect(selected, layout)
                plan = geometry.calculate(disk, layout["number"], gib)
                active.update(disk=disk, plan=plan, esp=layout["esp"])
                display(
                    plan.report()
                    + "\n\nTest with fixed VHD\nSelect a full, posted backup in the fixed VHD format. Studio creates a new working copy, reduces its NTFS and checks the new layout. This feature does not write real SSD. Dynamic VHDs and VHDX are excluded."
                )
                progress.set(
                    "Plan checked. For copying further %.1f Keep GiB free."
                    % (plan.disk_size / geometry.GIB + 2)
                )
            except (KeyError, ValueError, TypeError) as exc:
                display(str(exc))
                progress.set("No release.")
            lock(False)

        run(lambda: local_boot.inventory(full=True), ready)

    def start():
        if not local_windows() or not active.get("esp"):
            messagebox.showwarning(
                tr("Check"),
                tr("Local GPU, Windows launch destination and readable Windows EFI required."),
                parent=window,
            )
            return
        src = filedialog.askopenfilename(
            parent=window,
            title=tr("Complete fixed VHD of the SSD"),
            filetypes=[("Fixed VHD", "*.vhd")],
        )
        if not src:
            return
        dest = filedialog.askdirectory(
            parent=window, title="Aim for the new VHD on a different drive"
        )
        if not dest:
            return
        if not messagebox.askokcancel(
            tr("Create a working copy"),
            f"Source is preserved.\nDestination folder {dest}\n\nVentoy and load rc7 as needed, only the working copy will be edited.",
            parent=window,
            default="cancel",
        ):
            return
        cfg, state = get_cfg(), get_state()

        def done(path):
            progress.set("Copy checked. No transfer to SSD.")
            display("Finished test copy\n" + str(path) + "\n\n" + active["plan"].report())

        run(
            lambda: rehearse(
                Path(src),
                Path(dest),
                active["disk"],
                active["plan"],
                cfg,
                state,
                active["esp"],
                lambda msg: events.put(("status", msg)),
            ),
            done,
        )

    def quit_dialog(*args):
        if not active.get("busy"):
            window.destroy()

    close = ttk.Button(row, text=tr("Close"), command=quit_dialog)
    close.pack(side="left")
    create = ttk.Button(row, text=tr("Create a test copy from VHD …"), command=start)
    create.pack(side="right")
    check = ttk.Button(bar, text=tr("Checking the location"), command=inspect)
    check.pack(side="left")
    size.trace_add("write", changed)
    window.bind("<Escape>", quit_dialog)
    window.protocol("WM_DELETE_WINDOW", quit_dialog)
    inspect()
    parent.wait_window(window)
