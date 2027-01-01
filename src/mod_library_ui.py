"""Offline, filterable GPU reference browser."""

import tkinter as tk
from tkinter import ttk
import webbrowser
import sys
import library_queue
from tkinter import messagebox

import mod_library as library
import ui_language
from ui_language import tr


def open_dialog(root):
    queue = []
    win = tk.Toplevel(root)
    win.title(tr("GPU mod library"))
    win.geometry(
        f"{min(1060, root.winfo_screenwidth() - 48)}x{min(710, root.winfo_screenheight() - 96)}"
    )
    win.minsize(800, 540)
    win.bind("<Escape>", lambda _: win.destroy())
    body = ttk.Frame(win, padding=14)
    body.pack(fill="both", expand=True)
    header = ttk.Frame(body)
    header.pack(fill="x")
    ttk.Label(header, text=tr("GPU mod library"), style="Header.TLabel").pack(side="left")
    count = tk.StringVar(win)
    ttk.Label(header, textvariable=count).pack(side="right")
    filters = ttk.Frame(body)
    filters.pack(fill="x", pady=10)
    filters.columnconfigure(0, weight=1)
    query = tk.StringVar(win)
    ttk.Label(filters, text=tr("Search GPU, tool or ID")).grid(row=0, column=0, sticky="w")
    field = ttk.Entry(filters, textvariable=query, width=17)
    field.grid(row=1, column=0, sticky="ew")
    win.bind("<Control-f>", lambda _: field.focus_set())
    boxes = {}
    for i, (key, options) in enumerate(library.FILTERS.items(), 1):
        ttk.Label(filters, text=tr(key.title())).grid(row=0, column=i, padx=4, sticky="w")
        box = ttk.Combobox(filters, values=[tr("All"), *options], state="readonly", width=11)
        box.current(0)
        box.grid(row=1, column=i, padx=4)
        boxes[key] = box
    installable = tk.BooleanVar(win)
    ttk.Checkbutton(
        header, text=tr("Installable only"), variable=installable, command=lambda: refresh()
    ).pack(side="left", padx=16)
    footer = ttk.Frame(body)
    footer.pack(side="bottom", fill="x")
    ttk.Label(footer, text=tr(library.NOTICE), wraplength=675).pack(anchor="w", pady=6)
    detail = tk.Text(
        footer,
        height=7,
        wrap="word",
        background="#101b25",
        foreground="#e0f4fb",
        padx=10,
        pady=6,
        borderwidth=0,
        relief="flat",
        state="disabled",
        width=50,
    )
    detail.pack(fill="x")
    actions = ttk.Frame(footer)
    actions.pack(fill="x", pady=(9, 0))
    grid = ttk.Frame(body)
    grid.pack(fill="both", expand=True)
    actions_only = tk.BooleanVar(win)
    ttk.Checkbutton(
        header, text=tr("Tutorial steps"), variable=actions_only, command=lambda: refresh()
    ).pack(side="left")
    keys = ("id", "vendor", "title", "kind", "risk", "install", "scope")
    table = ttk.Treeview(grid, columns=keys, show="headings", selectmode="browse", height=6)
    for key, width in zip(keys, (82, 80, 265, 80, 77, 116, 235), strict=True):
        table.heading(key, text=tr("ID" if key == "id" else key.title()), anchor="w")
        table.column(key, width=width, minwidth=68, stretch=key in ("scope", "title"))
    scroll = ttk.Scrollbar(grid, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)
    table.tag_configure("high", foreground="#ff987d")
    rows = {}

    def selected():
        return rows.get(table.focus()) if table.selection() else None

    def show(_=None):
        row = selected()
        for button in (copy_button, open_button):
            button.configure(state="normal" if row else "disabled")
        text = tr("No matching entries")
        if row:
            text = f"{row['title']}   ·   {row['risk'].upper()}\n{row['effect']}\n{row['scope']}\n{row['url']}"
            if row["related"]:
                text += "\n" + tr("Same source") + "   " + ", ".join(row["related"])
            for platform, steps in row["install"].items():
                text += "\n" + platform + "   " + " · ".join(steps)
            if row["workflow"]["type"] == "reference":
                text += "\n" + row["workflow"]["reason"]
            elif row["workflow"]["type"] != "component":
                text += "\n" + row["workflow"]["type"] + "  ·  " + row["workflow"]["action"]
            if row["guide"]:
                text += "\n\n" + row["guide"]
        methods = (
            {x.split("/")[0] for group in row["install"].values() for x in group} if row else set()
        )
        choices = ["all"]
        if "profile" in methods and len(methods) > 1:
            choices += ["profile", "package"]
        guided = row and row["workflow"]["type"] in ("guided", "action")
        if guided and methods:
            choices += ["steps"]
            if "package" not in choices and methods - {"profile", "registry"}:
                choices += ["package"]
        part.configure(values=choices)
        part.current(0)
        add_button.configure(state="normal" if methods or guided else "disabled")
        guide_button.configure(state="normal" if row and row["guide"] else "disabled")
        detail.configure(state="normal")
        detail.delete("1.0", "end")
        detail.insert("1.0", text)
        detail.configure(state="disabled")

    def use_link(copy):
        row = selected()
        if row:
            url = library.checked_url(row["url"])
            if copy:
                win.clipboard_clear()
                win.clipboard_append(url)
            else:
                webbrowser.open_new_tab(url)

    def refresh(*_):
        filters = {k: b.get() for k, b in boxes.items() if b.current() > 0}
        results = (
            library.matches(query.get(), language=ui_language.LANGUAGE, **filters)
            if len(query.get()) <= 256
            else []
        )
        if installable.get():
            results = [
                r
                for r in results
                if (filters["system"] in r["install"] if "system" in filters else r["install"])
            ]
        if actions_only.get():
            results = [
                r
                for r in results
                if r["workflow"].get("systems")
                and ("system" not in filters or filters["system"] in r["workflow"]["systems"])
            ]
        rows.clear()
        table.delete(*table.get_children())
        for row in results:
            rows[row["id"]] = row
            table.insert(
                "",
                "end",
                iid=row["id"],
                values=[
                    (" / ".join(row[k]) or row["workflow"]["type"]) if k == "install" else row[k]
                    for k in keys
                ],
                tags=(row["risk"],),
            )
        count.set(
            f"{len(rows)} / {len(library.entries())}    ·    {len({r['url'] for r in results})} "
            + tr("sources")
        )
        if rows:
            first = next(iter(rows))
            table.focus(first)
            table.selection_set(first)
            table.see(first)
        show()

    def reset():
        for box in boxes.values():
            box.current(0)
        installable.set(False)
        actions_only.set(False)
        query.set("")
        field.focus_set()

    copy_button = ttk.Button(actions, text=tr("Copy link"), command=lambda: use_link(True))
    open_button = ttk.Button(
        actions, text=tr("Open source in browser"), command=lambda: use_link(False)
    )
    copy_button.pack(side="left")
    open_button.pack(side="left", padx=8)

    def target_system():
        value = boxes["system"].get()
        return (
            value
            if value in ("Linux", "Windows")
            else "Windows"
            if sys.platform == "win32"
            else "Linux"
        )

    def changed():
        queue_button.configure(text=tr("Queue") + " (" + str(len(queue)) + ")")

    def add():
        row = selected()
        if row and (row["install"] or row["workflow"]["type"] in ("guided", "action")):
            token = row["id"] + (":" + part.get() if part.get() != "all" else "")
            if token not in queue and len(queue) < 40:
                queue.append(token)
                changed()
            else:
                win.bell()

    def guide():
        row = selected()
        if row and row["guide"]:
            messagebox.showinfo(row["title"], row["guide"], parent=win)

    guide_button = ttk.Button(actions, text=tr("Guide"), command=guide)
    guide_button.pack(side="left")
    part = ttk.Combobox(actions, state="readonly", width=8)
    part.pack(side="left", padx=6)
    add_button = ttk.Button(actions, text=tr("Add"), command=add)
    add_button.pack(side="left")
    queue_button = ttk.Button(
        actions, command=lambda: library_queue.open_queue(win, queue, changed, target_system())
    )
    queue_button.pack(side="left", padx=5)
    changed()
    ttk.Button(actions, text=tr("Close"), command=win.destroy).pack(side="right")
    ttk.Button(filters, text=tr("Reset"), command=reset).grid(row=1, column=5, padx=(4, 0))
    table.bind("<<TreeviewSelect>>", show)
    for box in boxes.values():
        box.bind("<<ComboboxSelected>>", refresh)
    query.trace_add("write", refresh)
    refresh()
    field.focus_set()
    return win
