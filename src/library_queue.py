"""Ordered Studio queue. All device selection and approvals happen in the target CLI."""

import os
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox

import gpu_mods
import library_plan as plans
import mod_library
import remote_pc
from ui_language import tr


def command(selection, system, mode, host="", fleet=False):
    plans.parse(selection)
    if system not in plans.SYSTEMS or mode not in plans.MODES:
        raise ValueError("Unknown system or priority mode")
    if getattr(sys, "frozen", False):
        cli = Path(sys.executable).with_name("nvunlock-cli.exe")
        if not cli.is_file():
            raise ValueError("Place nvunlock-cli.exe beside Studio")
        args = [str(cli)]
    else:
        args = [sys.executable, str(Path(__file__).with_name("cli.py"))]
    if host:
        remote_pc.manage_command(
            host, system, fleet, action="install", selection=selection, mode=mode
        )
        args += ["remote-manage", host, "--system", system]
        if fleet:
            args += ["--fleet"]
    else:
        if fleet or system != ("Windows" if remote_pc.WIN else "Linux"):
            raise ValueError("Choose this system or enter a remote SSH target")
        args += ["manage"]
    return [*args, "--action", "install", "--selection", selection, "--mode", mode, "--hold"]


def open_queue(parent, queue, changed, system):
    if not queue:
        messagebox.showinfo(
            tr("Installation queue"), tr("Add an installable entry first."), parent=parent
        )
        return
    dialog = tk.Toplevel(parent)
    dialog.title(tr("Installation queue"))
    dialog.geometry(
        f"{min(1060, parent.winfo_screenwidth() - 50)}x{min(690, parent.winfo_screenheight() - 90)}"
    )
    dialog.minsize(760, 475)
    dialog.bind("<Escape>", lambda _: dialog.destroy())
    dialog.transient(parent)
    dialog.grab_set()
    body = ttk.Frame(dialog, padding=12)
    body.pack(fill="both", expand=True)
    rows = {r["id"]: r for r in mod_library.entries()}
    initial = next((rows[t.split(":")[0]] for t in queue if t.split(":")[0] in rows), None)

    def combo(frame, label, values, default, width=12):
        ttk.Label(frame, text=tr(label)).pack(side="left", padx=(6, 3))
        box = ttk.Combobox(frame, width=width, state="readonly", values=values)
        box.set(default)
        box.pack(side="left")
        return box

    top = ttk.Frame(body)
    top.pack(fill="x")
    osbox = combo(top, "System", plans.SYSTEMS, system, 10)
    vendor = combo(top, "Vendor", mod_library.VENDORS, initial["vendor"] if initial else "AMD", 9)
    known = plans.GENERATIONS.get(initial["id"], ()) if initial else ()
    arch = combo(
        top,
        "GPU",
        gpu_mods.GENERATIONS[vendor.get()],
        known[0] if len(known) == 1 else "Unknown",
        12,
    )
    mode = combo(top, "Priority", plans.MODES, "fill", 7)
    ttk.Label(
        body,
        text=tr(
            "Fill keeps earlier settings. Chain keeps the last value. Exclusive tools always use the first choice."
        ),
        wraplength=705,
    ).pack(anchor="w", pady=8)
    bottom = ttk.Frame(body)
    bottom.pack(side="bottom", fill="x", pady=8)
    remote = tk.BooleanVar(dialog)
    fleet = tk.BooleanVar(dialog)
    ttk.Checkbutton(bottom, text="SSH", variable=remote).pack(side="left")
    host = ttk.Combobox(bottom, values=remote_pc.hosts(), width=20)
    host.pack(side="left", padx=6)

    def fleet_changed():
        host.set("")
        host.configure(values=remote_pc.hosts(fleet.get()))

    ttk.Checkbutton(bottom, text="Mining Fleet", variable=fleet, command=fleet_changed).pack(
        side="left"
    )
    ttk.Button(bottom, text=tr("Back"), command=dialog.destroy).pack(side="right")
    panes = ttk.Panedwindow(body, orient="horizontal")
    panes.pack(fill="both", expand=True)
    left = ttk.Frame(panes)
    right = ttk.Frame(panes)
    panes.add(left, weight=2)
    panes.add(right, weight=3)
    colors = dict(bg="#101b25", fg="#e0f4fb", borderwidth=0, highlightthickness=0)
    listing = tk.Listbox(
        left, width=38, height=8, exportselection=False, selectbackground="#22536c", **colors
    )
    listing.pack(fill="both", expand=True)
    tools = ttk.Frame(left)
    tools.pack(fill="x", pady=6)
    extras = ttk.Frame(left)
    extras.pack(fill="x")
    preset = ttk.Combobox(extras, width=15, state="readonly", values=list(gpu_mods.MODS))
    preset.pack(side="left", fill="x", expand=True)
    preset.current(0)
    preview = tk.Text(right, padx=10, pady=8, width=42, height=12, wrap="word", **colors)
    bar = ttk.Scrollbar(right, command=preview.yview)
    bar.pack(side="right", fill="y")
    preview.configure(yscrollcommand=bar.set)
    preview.pack(fill="both", expand=True)

    def render(index=0):
        listing.delete(0, "end")
        for i, t in enumerate(queue, 1):
            key = t.partition(":")[0]
            label = rows[key]["title"] if key in rows else gpu_mods.MODS[key].label
            listing.insert("end", f"{i}. {t}  {label}")
        if queue:
            index = min(max(index, 0), len(queue) - 1)
            listing.selection_set(index)
            listing.see(index)
        changed()
        lines = []
        try:
            plan = plans.plan(",".join(queue), osbox.get(), vendor.get(), arch.get(), mode.get())
            lines.append(tr("Estimated plan · target rechecks the GPU"))
            lines.extend(
                f"{s['id']}  ·  {s['method']}  /  {s['value']}  [{s['risk']}]"
                for s in plan["steps"]
            )
            for step in plan["steps"]:
                if step["method"] == "workflow":
                    lines.extend(["", step["title"], step["guide"]])
            lines.extend(f"×  {s['id']}   {s['reason']}" for s in plan["skipped"])
            for c in plan["changes"]:
                lines.extend(
                    f"×  {c['key']} · {field} → {owner}" for field, owner in c["skipped"].items()
                )
            for name, data in plan["files"].items():
                lines.extend(["", name, data])
            lines.extend(["", *plan["guides"]])
        except ValueError as exc:
            lines = [str(exc)]
        preview.configure(state="normal")
        preview.delete("1.0", "end")
        preview.insert("end", "\n".join(lines))
        preview.configure(state="disabled")

    def edit(delta):
        if listing.curselection():
            i = listing.curselection()[0]
            j = i + delta
            if delta == 0:
                queue.pop(i)
            elif 0 <= j < len(queue):
                queue.insert(j, queue.pop(i))
            render(j)

    def add():
        if preset.get() not in queue and len(queue) < 40:
            queue.append(preset.get())
            render(len(queue) - 1)

    def launch():
        try:
            target = host.get().strip()
            if remote.get() != bool(target):
                raise ValueError(
                    "For SSH, enable SSH and specify the host. For local use, clear both."
                )
            args = command(",".join(queue), osbox.get(), mode.get(), target, fleet.get())
            env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
            if remote_pc.WIN:
                subprocess.Popen(args, creationflags=subprocess.CREATE_NEW_CONSOLE, env=env)
            else:
                subprocess.Popen(["x-terminal-emulator", "-e", *args], env=env)
        except (OSError, ValueError) as exc:
            messagebox.showerror(tr("Installation queue"), str(exc), parent=dialog)

    def change_vendor(_):
        arch.configure(values=gpu_mods.GENERATIONS[vendor.get()])
        arch.set("Unknown")
        render()

    vendor.bind("<<ComboboxSelected>>", change_vendor)
    for box in (osbox, arch, mode):
        box.bind("<<ComboboxSelected>>", lambda _: render())
    for label, delta in (("↑", -1), ("↓", 1), ("Remove", 0)):
        ttk.Button(tools, text=tr(label), width=9, command=lambda d=delta: edit(d)).pack(
            side="left", padx=2
        )
    ttk.Button(extras, text=tr("Add preset"), command=add).pack(side="left")
    ttk.Button(bottom, text=tr("Review in terminal"), command=launch).pack(side="right", padx=5)
    render()
    return dialog
