"""Unified header navigation: one row, grouped, clear labels, tooltips.

Groups (left to right):
  Mods      - overview + per-area mod pages (Nahimic/Windows, Software, CPU/Mainboard)
  Tools - Driver Mod, BIOS Mod, Registry/Scripts
  Help     - folder structure / help pages
The USB wizard itself stays in Tabs 1-5 below the header.
"""
from ui_language import tr
import tkinter as tk
from tkinter import ttk

NAV_GROUPS = (
    ("Mods", (
        ("app_mods", "GPU app mods", "Build per-application GPU profiles for this device or another system."),
        ("library", "GPU mod library", "Plan GPU tools, application settings and BIOS tutorials for this PC or an SSH target."),
        ("overview", "Overview of Win/Linux",
         "All mods at a glance: What runs on Windows, what runs on Linux, what runs before OS launch."),
        ("nahimic_windows", "Nahimic / Windows",
         "Enable or disable individual Nahimic and Windows settings."),
        ("software", "Software",
         "Programs and tools for Windows and Linux, individually selectable."),
        ("hardware", "CPU / Mainboard",
         "CPU, mainboard, SSD, network and other hardware separate from the GPU mods."),
    )),
    ("Start", (
        ("programs", "Launch programs",
         "Open and launch programs and scripts from the stick or this PC."),
    )),
    ("Tools", (
        ("remote", "Remote PCs & GPU tests", "Connect over SSH, view GPUs and disks or compare local measurements."),
        ("voice", "Rescue voice test", "Practice the key 9 audio prompts in a separate console without flashing."),
        ("driver", "Driver mod",
         "Create NVIDIA drivers: choose the action and review all driver mods on one page."),
        ("bios", "BIOS mod",
         "Read, modify, import and flash GPU BIOS (Only with original backup)."),
        ("registry", "This PC · Registry",
         "Read registry values (OK/missing/incorrect), apply and scripts for the first boot."),
    )),
    ("Help", (
        ("help", "Help / Structure",
         "Folder structure explained figuratively: VTOYEFI, NVUNLOCK, Partition 1, ISO/VHDX, Updates, NTFS."),
    )),
)

HEADER_SUBTITLE = ("Create USB stick: Tabs 1–5 below  ·  Mod pages and tools above  ·  "
                   "Green ACTIVE = on, grey OFF = Of red INCOMPATIBLE = is not loaded")


class Tooltip:
    """Delayed help that never takes focus or stays over a dialog."""
    def __init__(self, widget, text):
        self.widget, self.text = widget, text
        self.tip = self.timer = None
        widget.bind("<Enter>", self.schedule, add="+")
        for seq in ("<Leave>", "<ButtonPress>", "<Destroy>", "<Escape>", "<FocusOut>"):
            widget.bind(seq, self.hide, add="+")

    def schedule(self, event):
        self.hide()
        self.timer = self.widget.after(550, self.show)

    def show(self):
        self.timer = None
        w = self.widget
        if not w.winfo_viewable():
            return
        self.tip = tip = tk.Toplevel(w)
        tip.wm_overrideredirect(True)
        tk.Label(tip, text=tr(self.text), justify="left", wraplength=340,
                 background="#243749", foreground="#f1f6fb", padx=10, pady=7).pack()
        tip.update_idletasks()
        x = min(w.winfo_rootx(), w.winfo_screenwidth() - tip.winfo_reqwidth() - 6)
        y = w.winfo_rooty() + w.winfo_height() + 5
        if y + tip.winfo_reqheight() > w.winfo_screenheight():
            y = w.winfo_rooty() - tip.winfo_reqheight() - 5
        tip.geometry(f"+{max(0,x)}+{max(0,y)}")

    def hide(self, event=None):
        if self.timer:
            self.widget.after_cancel(self.timer)
            self.timer = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


def build_header(parent, callbacks):
    from look import ACCENT, BG, PANEL, FG
    head = ttk.Frame(parent)
    head.pack(fill="x", padx=16, pady=(12, 10))
    mark = tk.Canvas(head, width=34, height=34, background=BG, highlightthickness=0)
    mark.pack(side="left", padx=(0, 9))
    for x in (2, 12, 22):
        mark.create_polygon(x, 28, x + 8, 6, x + 15, 6, x + 7, 28,
                            fill=ACCENT if x < 20 else "#6d9eff")
    ttk.Label(head, text=tr("NVUNLOCK"), style="Title.TLabel").pack(side="left")
    ttk.Label(head, text=tr("VENTOY"), style="Brand.TLabel").pack(side="left", padx=(7, 0))
    buttons = {}
    bar = ttk.Frame(head)
    bar.pack(side="right")
    if "diagnostic_label" in callbacks:
        diagnosis=callbacks["diagnostic_label"]
        short=tk.StringVar(value="Diagnostics")
        health=ttk.Button(head,textvariable=short,command=callbacks["diagnostics"])
        def resize_label(*args):
            short.set(diagnosis.get() if head.winfo_width()>915 else "Diagnostics")
        diagnosis.trace_add("write",resize_label)
        head.bind("<Configure>",resize_label,add="+")
        health.pack(side="left",padx=10)
        Tooltip(health,"SSDiag, device status and measurements per PC and configuration")
    from matrix_rain import Rain
    rain = Rain(parent)
    parent.matrix_rain = rain
    for group, items in NAV_GROUPS:
        if len(items) == 1:
            key, label, tip = items[0]
            btn = ttk.Button(bar, text=tr("Programs" if key == "programs" else "Help  F1"),
                             command=callbacks[key])
            Tooltip(btn, tip if key != "help" else "Operating aid, keyboard shortcuts and folder structure")
        else:
            btn = ttk.Menubutton(bar, text=tr(group), takefocus=True)
            menu = tk.Menu(btn, tearoff=False, background=PANEL, foreground=FG,
                           activebackground=ACCENT, activeforeground=BG, font=("Segoe UI", 10))
            for key, label, tip in items:
                menu.add_command(label=tr(label), command=callbacks[key])
            if group == "Mods" and "plan" in callbacks:
                menu.add_separator()
                menu.add_command(label=tr("Mod order and files …"), command=callbacks["plan"])
            if group == "Tools" and "diagnostics" in callbacks:
                menu.add_separator()
                for key, caption in (("diagnostics", "Diagnosis and course …"),
                                     ("local_package", "Open the selected package locally …"),
                                     ("session_on", "Start at sign-in on this PC …"),
                                     ("session_off", "Remove the sign-in shortcut …")):
                    menu.add_command(label=tr(caption), command=callbacks[key])
            if group == "Tools":
                menu.add_separator()
                from ui_language import language_menu
                language_menu(menu)
                menu.add_checkbutton(label=tr("Matrix effect"), variable=rain.enabled, command=rain.toggle)
            btn.configure(menu=menu)
            Tooltip(btn, "  ·  ".join(item[1] for item in items))
        btn.pack(side="left", padx=(6, 0))
        for key, _, _ in items:
            buttons[key] = btn
    return buttons
