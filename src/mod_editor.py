"""Edit a copy. Closing the dialog without Apply never changes the current plan."""
from ui_language import tr
import copy
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import delivery
import mod_steps as ms
from studio_ui import review_text


def edit(root, state, selection, current, save, local=False):
    opts = copy.deepcopy(ms.validate(current))
    win = tk.Toplevel(root)
    win.transient(root)
    win.title("This PC · Registry selection" if local else "Mod plan and target PC")
    win.geometry(f"{min(970, win.winfo_screenwidth()-60)}x{min(650, win.winfo_screenheight()-100)}")
    win.minsize(720, 460)
    body = ttk.Frame(win, padding=14)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text=tr("Registry for this PC" if local else "Order and takeover"),
              style="Header.TLabel").pack(anchor="w")
    bar = ttk.Frame(body)
    bar.pack(fill="x", pady=(7, 4))
    mode = tk.StringVar(value=opts["mode"])
    warning = ttk.Label(body, wraplength=665, style="Warn.TLabel")
    warning.pack(fill="x", pady=(0, 8))
    foot = ttk.Frame(body)
    foot.pack(side="bottom", fill="x", pady=(10, 0))
    book = ttk.Notebook(body)
    book.pack(fill="both", expand=True)

    def page(name, text):
        box = ttk.Frame(book, padding=8)
        book.add(box, text=tr(name))
        lbl = ttk.Label(box, text=tr(text), style="Notice.TLabel")
        lbl.pack(fill="x", pady=(0, 5))
        lbl.bind("<Configure>", lambda e: lbl.configure(wraplength=max(300, e.width - 32)))
        return box

    def grid(box, columns):
        bar = ttk.Frame(box)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        table = ttk.Treeview(box, columns=list(columns), show="headings", selectmode="browse", height=5)
        for title, width in columns.items():
            table.heading(title, text=tr(title), anchor="w")
            table.column(title, width=width, minwidth=65, anchor="w")
        table.tag_configure("muted", foreground="#a0b3c7")
        table.tag_configure("on", foreground="#74e6c3")
        sb = ttk.Scrollbar(box, command=table.yview)
        table.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        table.pack(side="left", fill="both", expand=True)
        return table, bar

    def action(parent, label, fn):
        ttk.Button(parent, text=tr(label), command=fn).pack(side="left", padx=(0, 6))

    def selected(tree):
        return next(iter(tree.selection()), "")

    def focus(tree, key):
        if key and tree.exists(key):
            tree.selection_set(key)
            tree.focus(key)
            tree.see(key)

    def bind(tree, fn):
        tree.bind("<space>", lambda event: (fn(), "break")[1])
        tree.bind("<Double-1>", lambda e: fn() if tree.identify_row(e.y) else None)

    reg_box = page("Windows Values",
        "The space key switches individual values. The performance lines correspond to the common values "
        "from Laptop Performance Plus. A mod switched off in step 4 remains unavailable. "
        "RTD3 follows the device selection.")
    reg, regbar = grid(reg_box, {"Nr.": 65, "Taking over": 145, "Source": 205, "Value": 315})

    def refresh_reg():
        old = selected(reg)
        reg.delete(*reg.get_children())
        actual = {source for source, _, _ in ms.registry(state, opts)[0]}
        for i, key in enumerate(opts["order"], 1):
            mod, target, name = ms.OPS[key]
            status = ("Mod off" if not state["enabled"][mod] else "Off" if key in opts["skip"] else
                      "Apply" if key in actual else "Covered")
            source = "Laptop Performance" if key.startswith("Performance.") else target.split(".")[0]
            reg.insert("", "end", iid=key, values=(i, status, source, name),
                       tags=("on" if key in actual else "muted",))
        focus(reg, old)

    def toggle_reg():
        key = selected(reg)
        if not key:
            return
        if key == "Rtd3" or not state["enabled"][ms.OPS[key][0]]:
            messagebox.showinfo(tr("Mod selection"), tr("Configure this mod in step 4."), parent=win)
            return
        change_skip(opts["skip"], key)
        refresh_reg()

    def move(seq, i, delta):
        if 0 <= i + delta < len(seq):
            seq[i], seq[i+delta] = seq[i+delta], seq[i]
            return i + delta
        return i

    def move_reg(delta):
        key = selected(reg)
        if key:
            move(opts["order"], opts["order"].index(key), delta)
            refresh_reg()

    def change_skip(items, key):
        if key in items:
            items.remove(key)
        else:
            items.append(key)

    action(regbar, "On / Off", toggle_reg)
    action(regbar, "↑ Higher", lambda: move_reg(-1))
    action(regbar, "↓ Deeper", lambda: move_reg(1))
    bind(reg, toggle_reg)
    reg.bind("<Alt-Up>", lambda e: move_reg(-1))
    reg.bind("<Alt-Down>", lambda e: move_reg(1))

    def reset_reg():
        opts.update({k: ms.validate()[k] for k in ("order", "skip")})
        refresh_reg()
    action(regbar, "Standardreihenfolge", reset_reg)

    if not local:
        file_box = page("Mod files",
            "Choose a base folder for each mod and in it the desired UTF-8 files. "
            "The first group is the main mod. Same relative paths compete as whole files. "
            "Content ends up in profile and under GPU tools/ModConfig. Don’t take passwords.")
        tree, controls = grid(file_box, {"Group": 220, "Taking over": 140, "Relative path": 400})

        def file_index():
            return [int(x) for x in selected(tree).split(":")] if selected(tree) else None

        def refresh_files():
            old = selected(tree)
            tree.delete(*tree.get_children())
            seen = set()
            for i, layer in enumerate(opts["layers"]):
                for j, path in enumerate(layer["files"]):
                    chosen = path not in layer["skip"]
                    duplicate = path.casefold() in seen
                    applies = chosen and (not duplicate or opts["mode"] == "chain")
                    status = ("Off" if not chosen else "Covered" if not applies else
                              "Overwritten" if duplicate else "Apply")
                    if chosen:
                        seen.add(path.casefold())
                    tree.insert("", "end", iid=f"{i}:{j}",
                                values=(f"{i+1} · {layer['name']}", status, path),
                                tags=("on" if applies else "muted",))
            focus(tree, old)

        def add_files():
            folder = filedialog.askdirectory(parent=win, title="Basic folder of the mod")
            if not folder:
                return
            paths = filedialog.askopenfilenames(parent=win, initialdir=folder,
                     title="Select individual configurations from this mod",
                     filetypes=[("Textkonfiguration", " ".join("*"+x for x in sorted(ms.EXT)))])
            if not paths:
                return
            try:
                group = ms.load_layer(folder, paths)
                candidate = dict(opts, layers=[*opts["layers"], group])
                ms.overlay(candidate)
                opts.update(candidate)
                refresh_files()
                focus(tree, f"{len(opts['layers'])-1}:0")
            except (OSError, ValueError) as exc:
                messagebox.showerror(tr("Mod files"), str(exc), parent=win)

        def toggle_file():
            picked = file_index()
            if picked:
                i, j = picked
                layer = opts["layers"][i]
                change_skip(layer["skip"], list(layer["files"])[j])
                refresh_files()

        def change_layer(delta):
            picked = file_index()
            if not picked:
                return
            i, j = picked
            if not delta:
                del opts["layers"][i]
                refresh_files()
                return
            new = move(opts["layers"], i, delta)
            refresh_files()
            focus(tree, f"{new}:{j}")

        bind(tree, toggle_file)
        action(controls, "Adding Mod …", add_files)
        action(controls, "Toggle file", toggle_file)
        action(controls, "Mod ↑", lambda: change_layer(-1))
        action(controls, "Mod ↓", lambda: change_layer(1))
        action(controls, "Remove Mod", lambda: change_layer(0))

        pkg_box = page("Programs", "Only selected packages with a known file. USB leaves the file on the stick. "
            "Copy or setup individually on the Windows target Target-PC.txt. "
            "If GitHub is active, the actual version will be checked before writing.")
        pkg, pkgbar = grid(pkg_box, {"Package": 120, "Action at the Goal": 215, "File": 400})

        def refresh_packages():
            old = selected(pkg)
            pkg.delete(*pkg.get_children())
            for k, entry in sorted(selection["packages"].items()):
                value = opts["packages"].get(k, "usb") if selection["os"] == "W" else "usb"
                pkg.insert("", "end", iid=k, values=(k, delivery.LABELS[value], Path(entry["file"]).name))
            focus(pkg, old)

        def change_package(value):
            k = selected(pkg)
            if not k:
                return
            if value == "setup" and delivery.kind(selection["packages"][k]["file"]) != "setup":
                messagebox.showinfo(tr("Package"), tr("No detected setup. Select ”Copy” for archives first."), parent=win)
                return
            opts["packages"][k] = value
            refresh_packages()
        for key, label in delivery.LABELS.items():
            if selection["os"] == "W":
                action(pkgbar, label, lambda v=key: change_package(v))
        refresh_packages()

    preview = page("Result", "Applies after transfer for this profile. Nothing starts here.")
    text = review_text(preview)

    def describe():
        try:
            notes = ms.describe(state, opts)
            if not local:
                notes += "\n\n" + delivery.summary(selection, opts)
        except ValueError as exc:
            notes = str(exc)
        text.configure(state="normal")
        text.delete("1.0", "end")
        text.insert("1.0", notes)
        text.configure(state="disabled")

    def update():
        opts["mode"] = mode.get()
        warning.configure(text=tr("Later steps can nullify the effect of the main mod."
                          if mode.get() == "chain" else "The first hit wins. missing files and values are added."))
        refresh_reg()
        if not local:
            refresh_files()
        describe()

    def accept():
        try:
            ms.overlay(opts)
            if not local:
                delivery.rows(selection, opts)
            if opts["mode"] == "chain" and not messagebox.askyesno(
                    tr("One after the other"), tr("Later steps can replace earlier values?"), parent=win):
                return
            save(ms.validate(opts))
            win.destroy()
        except ValueError as exc:
            messagebox.showerror(tr("Examining the plan"), str(exc), parent=win)

    for value, title in (("fill", "Only supplementary"), ("chain", "Use sequentially")):
        ttk.Radiobutton(bar, text=tr(title), variable=mode, value=value, command=update).pack(side="left", padx=(0, 6))
    ttk.Button(foot, text=tr("Apply"), style="Go.TButton", command=accept).pack(side="right")
    ttk.Button(foot, text=tr("Cancel"), command=win.destroy).pack(side="right", padx=8)
    book.bind("<<NotebookTabChanged>>", lambda e: describe() if book.select() == str(preview) else None)
    win.bind("<Escape>", lambda e: win.destroy())
    update()
    win.grab_set()
    reg.focus_set()
    return win
