"""Studio application profiles, separate from boot and firmware settings."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import gpu_mods as mods
from ui_language import tr


def open_dialog(root, name, system):
    win = tk.Toplevel(root)
    win.title(tr("GPU app mods"))
    win.geometry(
        f"{min(1100, root.winfo_screenwidth() - 50)}x{min(710, root.winfo_screenheight() - 100)}"
    )
    win.minsize(750, 460)
    win.bind("<Escape>", lambda _e: win.destroy())
    view = ttk.Frame(win, padding=14)
    view.pack(fill="both", expand=True)
    ttk.Label(view, text=tr("GPU app mods"), style="Header.TLabel").pack(anchor="w")
    ttk.Label(view, text=tr("Application profiles only. Your boot settings stay unchanged.")).pack(
        anchor="w"
    )
    filters = ttk.Frame(view)
    filters.pack(fill="x", pady=10)

    def field(label, values, initial):
        frame = ttk.Frame(filters)
        frame.pack(side="left", padx=(0, 8), expand=True, fill="x")
        ttk.Label(frame, text=tr(label)).pack(anchor="w")
        box = ttk.Combobox(frame, values=values, state="readonly", width=15)
        box.set(initial)
        box.pack(fill="x")
        return box

    maker, arch = mods.identify(name)
    vendor = field("Manufacturer", list(mods.GENERATIONS), maker)
    generation = field("Generation", mods.GENERATIONS[maker], arch)
    osbox = field("Operating system", mods.SYSTEMS, system)
    group = field("Application", ["All", *mods.GUIDES], "All")
    bar = ttk.Frame(view)
    bar.pack(fill="x", side="bottom", pady=(10, 0))
    status = tk.StringVar()
    ttk.Label(bar, textvariable=status).pack(side="left")
    enabled = []
    columns = ttk.Panedwindow(view, orient="horizontal")
    columns.pack(fill="both", expand=True)
    left = ttk.Frame(columns)
    right = ttk.Frame(columns, padding=(10, 0, 0, 0))
    columns.add(left, weight=5)
    columns.add(right, weight=4)
    listbar = ttk.Frame(left)
    listbar.pack(fill="x", pady=(0, 6))
    query = tk.StringVar()
    ttk.Label(listbar, text=tr("Search")).pack(side="left")
    search = ttk.Entry(listbar, textvariable=query, width=16)
    search.pack(side="left", expand=True, fill="x", padx=6)
    show_all = tk.BooleanVar(value=False)
    ttk.Checkbutton(listbar, text=tr("Show blocked"), variable=show_all).pack(side="right")
    note = tk.StringVar()
    ttk.Label(left, textvariable=note, wraplength=390, justify="left").pack(
        side="bottom", fill="x", pady=(6, 0)
    )
    tree = ttk.Treeview(
        left, columns=("order", "app", "name"), show="headings", selectmode="browse", height=9
    )
    for key, label, width in (("order", "#", 38), ("app", "App", 90), ("name", "Mod", 282)):
        tree.heading(key, text=label)
        tree.column(key, width=width, minwidth=34, stretch=key == "name")
    tree.tag_configure("enabled", foreground="#67edc7")
    tree.tag_configure("blocked", foreground="#ffa9a1")
    scroll = ttk.Scrollbar(left, command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)
    ttk.Label(right, text=tr("Preview · first selected wins per setting")).pack(
        anchor="w", pady=(0, 6)
    )
    preview = tk.Text(
        right,
        wrap="word",
        bg="#101c29",
        fg="#e2eefb",
        font=("Consolas", 10),
        width=38,
        padx=10,
        pady=9,
        relief="flat",
        height=10,
    )
    vs = ttk.Scrollbar(right, command=preview.yview)
    vs.pack(side="right", fill="y")
    preview.configure(yscrollcommand=vs.set)
    preview.pack(fill="both", expand=True)
    rows = {}

    def args():
        return dict(
            vendor=vendor.get(),
            generation=generation.get(),
            system=osbox.get(),
            mods=",".join(enabled),
        )

    def selected():
        return next(iter(tree.selection()), "")

    def explain(_event=None):
        row = rows.get(selected())
        note.set(
            (row["blocked"] or row["requires"])
            if row
            else tr("Double-click or press Space to toggle a mod.")
        )

    def refresh(*_):
        old = selected()
        pos = tree.yview()[0]
        tree.delete(*tree.get_children())
        rows.clear()
        for r in mods.catalog(vendor.get(), generation.get(), osbox.get()):
            key = r["key"]
            if (r["blocked"] and not show_all.get()) or group.get() not in ("All", r["group"]):
                continue
            if query.get().casefold() not in " ".join([key, r["label"], r["group"]]).casefold():
                continue
            rows[key] = r
            tag = "blocked" if r["blocked"] else "enabled" if key in enabled else "available"
            choice = enabled.index(key) + 1 if key in enabled else "×" if r["blocked"] else "+"
            tree.insert("", "end", iid=key, values=(choice, r["group"], r["label"]), tags=(tag,))
        if old in rows:
            tree.selection_set(old)
            tree.focus(old)
            tree.yview_moveto(pos)
        explain()
        status.set(f"{len(rows)} " + tr("shown") + f"   ·   {len(enabled)} " + tr("selected"))
        save.configure(state="normal" if enabled else "disabled")
        text = tr("Choose a mod to preview the generated files and requirements.")
        if enabled:
            result = mods.plan(**args())
            text = (
                "\n".join(f"[{k}]\n{v}" for k, v in result["files"].items())
                + "\n"
                + mods.instructions(result)
            )
        preview.configure(state="normal")
        preview.delete("1.0", "end")
        preview.insert("1.0", text)
        preview.configure(state="disabled")

    def toggle(event=None):
        key = selected()
        if key and not rows[key]["blocked"]:
            if key in enabled:
                enabled.remove(key)
            else:
                enabled.append(key)
            refresh()
        return "break"

    def move(delta):
        key = selected()
        if key in enabled:
            i = enabled.index(key)
            if 0 <= i + delta < len(enabled):
                enabled.insert(i + delta, enabled.pop(i))
                refresh()

    def reset(event=None):
        if event and event.widget == vendor:
            generation.configure(values=mods.GENERATIONS[vendor.get()])
            generation.set("Unknown")
        enabled.clear()
        refresh()

    def export():
        dest = filedialog.asksaveasfilename(
            parent=win,
            defaultextension=".zip",
            initialfile="GPU-app-mods.zip",
            filetypes=[("ZIP", "*.zip")],
        )
        if dest:
            try:
                mods.export(dest, **args())
            except (ValueError, OSError) as exc:
                messagebox.showerror(tr("GPU app mods"), str(exc), parent=win)
                return
            messagebox.showinfo(
                tr("GPU app mods"),
                tr("Saved. See README.txt inside the ZIP.") + "\n" + dest,
                parent=win,
            )

    save = ttk.Button(bar, text=tr("Export ZIP"), command=export)
    save.pack(side="right")
    for label, fn in (
        ("Clear", reset),
        ("↓", lambda: move(1)),
        ("↑", lambda: move(-1)),
        ("Toggle", toggle),
    ):
        ttk.Button(bar, text=tr(label), width=8, command=fn).pack(side="right", padx=3)
    for fieldbox in (vendor, generation, osbox):
        fieldbox.bind("<<ComboboxSelected>>", reset)
    group.bind("<<ComboboxSelected>>", refresh)
    show_all.trace_add("write", refresh)
    query.trace_add("write", refresh)
    tree.bind("<<TreeviewSelect>>", explain)
    tree.bind("<Double-1>", lambda e: toggle() if tree.identify_row(e.y) else None)
    tree.bind("<space>", toggle)
    tree.bind("<Return>", toggle)
    win.bind("<Control-f>", lambda _e: search.focus_set())
    refresh()
    tree.focus_set()
    return win
