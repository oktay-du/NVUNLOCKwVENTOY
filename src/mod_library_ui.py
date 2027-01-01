"""Offline, filterable GPU reference browser."""

import tkinter as tk
from tkinter import ttk
import webbrowser

import mod_library as library
import ui_language
from ui_language import tr


def open_dialog(root):
    win = tk.Toplevel(root)
    win.title(tr("GPU mod library"))
    win.geometry(
        f"{min(1060, root.winfo_screenwidth() - 48)}x{min(710, root.winfo_screenheight() - 96)}"
    )
    win.minsize(720, 490)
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
    footer = ttk.Frame(body)
    footer.pack(side="bottom", fill="x")
    ttk.Label(footer, text=tr(library.NOTICE), wraplength=675).pack(anchor="w", pady=6)
    detail = tk.Text(
        footer,
        height=6,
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
    keys = ("id", "vendor", "title", "kind", "risk", "scope")
    table = ttk.Treeview(grid, columns=keys, show="headings", selectmode="browse", height=6)
    for key, width in zip(keys, (82, 80, 305, 80, 77, 289), strict=True):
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
        rows.clear()
        table.delete(*table.get_children())
        for row in results:
            rows[row["id"]] = row
            table.insert(
                "", "end", iid=row["id"], values=[row[k] for k in keys], tags=(row["risk"],)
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
        query.set("")
        field.focus_set()

    copy_button = ttk.Button(actions, text=tr("Copy link"), command=lambda: use_link(True))
    open_button = ttk.Button(
        actions, text=tr("Open source in browser"), command=lambda: use_link(False)
    )
    copy_button.pack(side="left")
    open_button.pack(side="left", padx=8)
    ttk.Button(actions, text=tr("Close"), command=win.destroy).pack(side="right")
    ttk.Button(filters, text=tr("Reset"), command=reset).grid(row=1, column=5, padx=(4, 0))
    table.bind("<<TreeviewSelect>>", show)
    for box in boxes.values():
        box.bind("<<ComboboxSelected>>", refresh)
    query.trace_add("write", refresh)
    refresh()
    field.focus_set()
    return win
