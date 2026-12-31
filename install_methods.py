"""Studio installation chooser. Choosing a route does not enqueue an operation."""

from ui_language import tr
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
import threading
import queue

import local_boot
import maintenance_jobs as jobs
import next_start
from scroll_dialog import ask_scroll, show_scroll

ROUTES = (
    ("New installation", "Erase a USB drive or set up an empty internal SSD."),
    ("Update", "Update files on USB drives and SSDs with Ventoy and NVUNLOCK."),
    ("Keep Data · USB", "Move partitions on the USB drive."),
    ("Keep Data · SSD", "Move partitions on the second internal SSD."),
    (
        "Temporary Start",
        "Run once before Windows. Then resume normal boot order.",
    ),
    (
        "Persistent boot",
        "rc7 directly from FAT32 or via C:\\NVUNLOCK.IMG. Both paths tested in a VM.",
    ),
)


def media_options(number, removable, layout):
    """Keep the real identity separate from the display label and from USB automation."""
    if number not in (1, 2):
        raise ValueError("Unknown installation type.")
    result = []
    for identity in removable:
        fields = identity.split("|")
        if (
            len(fields) < 5
            or len(fields) > 6
            or not fields[1].strip()
            or not fields[3].isdigit()
            or not fields[2].isdigit()
            or int(fields[3]) == layout.get("number")
            or fields[4] not in ("plain", "ventoy", "system")
            or (number == 2 and fields[4] != "system")
        ):
            continue
        result.append(("USB", identity))
    for disk in layout.get("separate", []):
        if (
            disk["number"] == layout["number"]
            or disk.get("bus") == "USB"
            or disk["state"] != ("empty" if number == 1 else "system")
        ):
            continue
        result.append(("Internal SSD", local_boot.device_id(disk)))
    return result


def pick_media(parent, number, read_usb, accept):
    title = ROUTES[number - 1][0]
    w, body = window(parent, title)
    ttk.Label(body, text=tr(title), style="Header.TLabel").pack(anchor="w")
    hint = (
        "When setup, all data on the selected USB stick is lost. Internal SSDs must be empty."
        if number == 1
        else "Only drives with Ventoy and NVUNLOCK."
    )
    ttk.Label(body, text=tr(hint), wraplength=650).pack(anchor="w", pady=(5, 12))
    columns = ("Art", "Disk", "Model", "Size", "Status")
    frame = ttk.Frame(body)
    frame.pack(fill="x")
    tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse", height=6)
    for name, width in zip(columns, (99, 78, 211, 94, 161)):
        tree.heading(name, text=tr(name), anchor="w")
        tree.column(name, width=width, minwidth=50)
    tree.pack(side="left", fill="x", expand=True)
    scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    scroll.pack(side="right", fill="y")
    tree.configure(yscrollcommand=scroll.set)
    status = tk.StringVar(value="USB sticks and internal SSDs are sought …")
    ttk.Label(body, textvariable=status, wraplength=640, style="Notice.TLabel").pack(
        anchor="w", pady=10
    )
    devices = {}
    state = {}

    def apply(*args):
        choice = tree.selection()
        if not choice or choice[0] not in devices:
            return
        kind, identity = devices[choice[0]]
        w.destroy()
        accept(number, kind, identity, state["layout"])

    def ready(value, error):
        if error:
            status.set(error)
            return
        entries, layout, notes = value
        state["layout"] = layout
        for kind, identity in entries:
            fields = identity.split("|")
            model = fields[5] if len(fields) > 5 else ""
            disk = fields[3] + "   " + fields[0].rstrip("\\")
            description = {
                "system": "Ventoy + NVUNLOCK",
                "empty": "Empty",
                "plain": "Without Ventoy",
                "ventoy": "Ventoy",
            }[fields[4]]
            item = tree.insert(
                "",
                "end",
                values=(kind, disk, model, f"{int(fields[2]) / jobs.GIB:.1f} GiB", description),
            )
            devices[item] = (kind, identity)
        status.set(
            (
                "Select drive. Nothing’s written yet."
                if entries
                else "No suitable drive found."
            )
            + "  "
            + "  ".join(notes)
        )
        tree.focus_set()
        if devices:
            tree.focus(next(iter(devices)))

    def scan():
        notes = []
        try:
            removable = read_usb()
        except Exception as exc:
            notes.append("USB test failed. " + str(exc)[:100])
            removable = []
        try:
            layout = local_boot.inventory()
        except Exception as exc:
            notes.append("SSD test failed. " + str(exc)[:100])
            layout = {}
        return media_options(number, removable, layout), layout, notes

    proceed = ttk.Button(body, text=tr("Use target"), command=apply, state="disabled")
    proceed.pack(side="right")
    ttk.Button(body, text=tr("Cancel"), command=w.destroy).pack(side="right", padx=8)
    tree.bind(
        "<<TreeviewSelect>>",
        lambda e: proceed.configure(state="normal" if tree.selection() else "disabled"),
    )
    tree.bind("<Return>", apply)
    async_run(w, scan, ready)


def window(parent, title):
    w = tk.Toplevel(parent)
    w.title(title)
    w.transient(parent)
    w.resizable(False, False)
    w.bind("<Escape>", lambda e: w.destroy())
    w.grab_set()
    panel = ttk.Frame(w, padding=16)
    panel.pack(fill="both", expand=True)
    return w, panel


def choose(parent, select):
    w, body = window(parent, "Choose installation")
    ttk.Label(body, text=tr("Where should NVUNLOCK start?"), style="Header.TLabel").pack(anchor="w")
    ttk.Label(body, text=tr("1–6 select   ·   Esc closes the selection"), style="Notice.TLabel").pack(
        anchor="w", pady=(4, 10)
    )

    def pick(number):
        w.destroy()
        select(number)

    for i, (title, text) in enumerate(ROUTES, 1):
        row = ttk.Frame(body)
        row.pack(fill="x", pady=4)
        button = ttk.Button(row, text=tr(f"{i}   {title}"), width=27, command=lambda n=i: pick(n))
        button.pack(side="left", fill="y")
        ttk.Label(row, text=tr(text), wraplength=348).pack(side="left", padx=12)
        w.bind(str(i), lambda event, n=i: pick(n))
        if i == 2:
            button.focus_set()
    ttk.Separator(body).pack(fill="x", pady=10)
    ttk.Label(body, text=tr("Selecting an option does not write boot files.")).pack(side="left")
    ttk.Button(body, text=tr("Close"), command=w.destroy).pack(side="right")


def async_run(w, task, finish):
    result = queue.Queue()

    def work():
        try:
            result.put((task(), None))
        except Exception as e:
            result.put((None, str(e)))

    def poll():
        try:
            value, error = result.get_nowait()
        except queue.Empty:
            w.after(120, poll)
            return
        finish(value, error)

    threading.Thread(target=work, daemon=True).start()
    w.after(120, poll)


def virtual_window(parent, get_cfg, get_state):
    from tkinter import filedialog
    from pathlib import Path
    import shutil
    import virtual_start as virtual

    w, body = window(parent, "Persistent boot before Windows")
    ttk.Label(body, text=tr("Persistent boot before Windows"), style="Header.TLabel").pack(anchor="w")
    ttk.Label(body, text=tr("Both methods tested with rc7 in QEMU"), style="Safe.TLabel").pack(
        anchor="w", pady=(4, 12)
    )
    method = tk.StringVar(value="fat32")
    selectors = []
    for key, title, description in (
        (
            "fat32",
            "Direct from FAT32  ·  Recommended",
            "rc7, tx.ini and GPU files are located together on their own FAT32 partition.",
        ),
        (
            "image",
            "Virtual drive on C",
            r"A small FAT32 starter checks C:\NVUNLOCK.IMG and loads the image into memory. GPU files remain on C.",
        ),
    ):
        b = ttk.Radiobutton(body, text=tr(title), variable=method, value=key)
        b.pack(anchor="w", pady=(6, 2))
        selectors.append(b)
        detail = ttk.Label(body, text=tr(description), wraplength=500)
        detail.pack(anchor="w", padx=(25, 8), pady=(0, 7))
        detail.bind("<Button-1>", lambda e, button=b: button.invoke())
    ttk.Separator(body).pack(fill="x", pady=10)
    ttk.Label(
        body,
        wraplength=545,
        text=tr("The Windows EFI partition stays separate. The VM test runs twice with a test loader. Export saves your files locally without changing this PC’s boot order."),
    ).pack(anchor="w")
    status = tk.StringVar(value="The test requires QEMU x86_64.")
    ttk.Label(body, textvariable=status, wraplength=545, style="Notice.TLabel").pack(
        anchor="w", pady=10
    )
    row = ttk.Frame(body)
    row.pack(fill="x")

    def run(test):
        direct = method.get() == "fat32"
        selected = "FAT32 Directly" if direct else "Virtual drive"
        if test:
            candidate = shutil.which("qemu-system-x86_64")
            if not candidate:
                candidate = filedialog.askopenfilename(
                    title=tr("Select QEMU x86_64"),
                    parent=w,
                    filetypes=[("QEMU", "qemu-system-x86_64.exe")],
                )
            if not candidate:
                return
            exe = Path(candidate).resolve()
            if not messagebox.askokcancel(
                tr("Run VM test"),
                f"{selected}\n\nDieses Run local QEMU program for two virtual launches?\n\n{exe}\n\nNur Continue with a trusted QEMU installation. No device sharing, no network.",
                parent=w,
                default="cancel",
            ):
                return
        else:
            try:
                cfg, state = get_cfg(), get_state()
            except Exception as exc:
                messagebox.showwarning(tr("Startpaket"), str(exc), parent=w)
                return
        events = queue.Queue()

        def work():
            if test:
                return virtual.run_vm(exe, events.put, direct=direct)
            layout = local_boot.inventory()
            if direct:
                dest = virtual.export_direct(cfg, state, layout, events.put)
                details = "Starting volume contains rc7, tx.ini Direct startup requires its own FAT32 partition and a matching UEFI launch entry before Windows."
            else:
                dest = virtual.export(cfg, state, layout, events.put)
                details = "NVUNLOCK.IMG Includes rc7 and your GPU profile. Start volume includes the FAT32 starter. The firmware requires a RAM disk service and access to the NTFS partition."
            return f"{selected} · Starting package created\n{dest}\n\n{details}\n\nNur Export. The PC has not been converted.\n\nSecure Boot · {layout['secure']}    Encryption · {layout['encrypted']}"

        def done(value, error):
            w.destroy()
            if error:
                messagebox.showerror(tr("Virtual drive"), error, parent=parent)
            else:
                show_scroll(parent, "VM-Test" if test else "Startpaket", value)

        for b in [*selectors, *row.winfo_children()]:
            b.configure(state="disabled")
        w.protocol("WM_DELETE_WINDOW", lambda: None)
        w.unbind("<Escape>")

        def progress():
            while not events.empty():
                status.set(events.get())
            w.after(150, progress)

        status.set("Preparation of the test …" if test else "Read Windows Starting Destination …")
        progress()
        async_run(w, work, done)

    ttk.Button(row, text=tr("Run VM test …"), command=lambda: run(True), style="Go.TButton").pack(
        side="left"
    )
    ttk.Button(row, text=tr("Export boot package"), command=lambda: run(False)).pack(
        side="left", padx=8
    )
    ttk.Button(row, text=tr("Close"), command=w.destroy).pack(side="right")


def storage(parent, number, get_cfg, get_state):
    if number == 6:
        return virtual_window(parent, get_cfg, get_state)
    if number not in (3, 4):
        raise ValueError("Unknown installation path.")
    title = ROUTES[number - 1][0] + " · Move partitions"
    w, body = window(parent, title)
    ttk.Label(body, text=tr(title), style="Header.TLabel").pack(anchor="w")
    text = "Experimental · GPT, 512-byte sectors and an NTFS data partition, optionally with Microsoft reserve. Linux checks the file system offline and creates a full backup before moving it."
    ttk.Label(body, text=tr(text), wraplength=624).pack(anchor="w", pady=10)
    layout = {}
    targets = {}
    backups = {}
    limit = tk.StringVar(value="32")
    status = tk.StringVar(value="Drives are read …")

    def box(caption):
        ttk.Label(body, text=tr(caption)).pack(anchor="w")
        c = ttk.Combobox(body, state="readonly", width=78)
        c.pack(fill="x", pady=(2, 10))
        return c

    target = box("Data drive")
    archive = box("Backup on another NTFS drive")

    def changed(*args):
        archive.set("")
        disk = targets[target.get()]
        archive["values"] = [
            k
            for k, d in backups.items()
            if d["number"] != disk["number"] and d["free"] > jobs.required(disk)
        ]
        status.set(
            f"For the backup, more than {jobs.required(disk) / jobs.GIB:.2f} GiB free memory required."
            if archive["values"]
            else f"No suitable safety drive with more than {jobs.required(disk) / jobs.GIB:.2f} GiB free."
        )
        limit.set(str(min(32, max(8, disk["bytes"] // jobs.GIB - 3))))

    target.bind("<<ComboboxSelected>>", changed)
    line = ttk.Frame(body)
    line.pack(fill="x")
    ttk.Label(line, text=tr("First place for Ventoy, VTOYEFI and NVUNLOCK (GiB)")).pack(side="left")
    size = ttk.Spinbox(line, textvariable=limit, from_=8, to=128, width=6)
    size.pack(side="right")
    ttk.Label(body, textvariable=status, wraplength=620, style="Notice.TLabel").pack(
        anchor="w", pady=12
    )
    row = ttk.Frame(body)
    row.pack(fill="x")
    cancel = ttk.Button(row, text=tr("Close"), command=w.destroy)
    cancel.pack(side="right")

    def start(schedule=False):
        try:
            cfg, state = get_cfg(), get_state()
            if not layout["esp"]:
                raise ValueError("Windows EFI not clearly recognized.")
            if not target.get() or not archive.get():
                raise ValueError("Select destination and security drive.")
            a, b = targets[target.get()], backups[archive.get()]
            n = int(limit.get())
            _, plan = jobs.plan(layout, a, b, n)
            summary = f"Target   {jobs.label(a)}\nBackup   {jobs.label(b)}\n\n" + plan.report()
            if schedule:
                part = next_start.check_layout(layout)
                summary += (
                    "\n\nNVONCE Recreate and format with 512 MiB in the free space of the Windows SSD."
                    if part["kind"] == "free"
                    else "\n\nEigene Update NVONCE partition."
                )
                summary += "\nNote Linux for a startup. Don’t change it to Windows EFI or BCD. Check external backup beforehand. Linux restarts automatically after completion or error. After manual reboot, a second confirmation is required in Linux. Power outage may cause data loss."
            else:
                summary += "\n\nNur LINUX.EFI and save job locally. No partitioning and no change of starting destination."
            accepted = ask_scroll(
                w, title, summary, yes="Next" if schedule else "Save image", no="Back"
            )
            w.grab_set()
            if not accepted:
                return
            if schedule:
                token = f"LINUX {a['number']} BACKUP {b['number']}"
                if (
                    simpledialog.askstring(title, "Enter for pre-recording\n" + token, parent=w)
                    != token
                ):
                    return
            task = lambda: jobs.build(layout, a, b, n, cfg, state, schedule, events.put)
        except Exception as exc:
            messagebox.showwarning(title, str(exc), parent=w)
            return
        w.grab_set()
        for item in row.winfo_children():
            item.configure(state="disabled")
        for c in (target, archive, size):
            c.configure(state="disabled")
        w.protocol("WM_DELETE_WINDOW", lambda: None)
        w.unbind("<Escape>")
        status.set("Examine files and create image …")
        events = queue.Queue()

        def progress():
            while not events.empty():
                status.set(events.get())
            w.after(200, progress)

        def done(value, error):
            w.destroy()
            if error:
                messagebox.showerror(title, error, parent=parent)
            else:
                show_scroll(parent, title, str(value))

        progress()
        async_run(w, task, done)

    buttons = [ttk.Button(row, text=tr("Preview and file …"), command=start)]
    buttons.append(ttk.Button(row, text=tr("Check one-time start …"), command=lambda: start(True)))
    for button in buttons:
        button.configure(state="disabled")
        button.pack(side="left", padx=3)

    def ready(data, error):
        if error:
            status.set(error)
            return
        layout.update(data)
        for d in data["front"]:
            if d["number"] == data["number"]:
                continue
            backups[jobs.label(d)] = d
            if (number == 3) == (d["bus"] == "USB"):
                targets[jobs.label(d)] = d
        target["values"] = list(targets)
        if not targets:
            status.set(
                "No suitable GPT data drive is detected, at least 16 GiB and NTFS with drive letters are required."
            )
            return
        status.set("Select goal and backup.")
        for b in buttons:
            b.configure(state="normal")

    async_run(w, local_boot.inventory, ready)
