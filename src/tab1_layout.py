"""Tab 1 layout: grouped, described, redistributed.

Order on Tab 1 (top to bottom):
  1 GPU and target PC   - which GPU gets the mods
  2 Profile            - load/save/export, directly under the GPU choice
  3 USB stick and start - target stick, boot target, timer, ISO
  4 Partitions       - NVUNLOCK own partition, optional NTFS at the end
"""
from ui_language import tr
import tkinter as tk
from tkinter import ttk

from header_nav import Tooltip

GROUPS = (
    ("gpu", "GPU and target PC",
     "Use the detected GPU for this PC or select a GPU for another PC."),
    ("profile", "Profile",
     "Select a device to load its profile. Save it as the default or export a JSON copy."),
    ("usb", "Drive and boot options",
     "“Local” shows internal drives and the comparison for the Windows SSD. USB loads the profile from the stick."),
    ("partitions", "Write mode",
     "Update only modifies files. Data retention requires a backup. Delete removes all partitions."),
)

# key -> (label, tooltip)
BUTTONS = {
    "flow": ("Preview",
             "Shows the summary: boot chain, mods, partitions. "
             "Don’t write anything on the stick yet."),
    "load": ("Load profile …",
             "JSON profile of file or stick load and the whole selection "
             "(GPU, Mods, Timer) Restoration."),
    "export": ("Export profile …",
               "Save current selection as a JSON file, e.g. as a backup "
               "Or for another PC."),
    "save": ("Save profile (Name)",
             "Save choices with names and remember them as your standard. "
             "The profile is also saved on the drive when you write it."),
    "standard": ("Load my default",
                 "Load your last saved selection, without everything "
                 "Having to choose again."),
    "defaults": ("Reset",
                 "All to the recommended default values: Default+Optional "
                 "On, button 9 on, preview on, unlocker 0 s, ventoy 10 s."),
    "repair": ("Repair Ventoy menu",
               "Rewriting the Ventoy Menu on the Stick (Maintain profile "
               "or Windows/10 s new). This keeps the existing partitions."),
    "rescan": ("Rescan",
               "Re-detect USB sticks and local GPUs, for example after "
               "Plugging in a stick."),
    "clear_gpu": ("Select manually",
                  "Reset GPU fields and manually reset another "
                  "Family/Select the option."),
}

PROFILE_ORDER = ("flow", "load", "export", "save", "standard", "defaults", "repair")


def group(parent, key):
    """LabelFrame for one Tab-1 group with its description line inside."""
    title = next(t for k, t, _ in GROUPS if k == key)
    desc = next(d for k, _, d in GROUPS if k == key)
    frame = ttk.LabelFrame(parent, text=tr("  " + title + "  "), padding=(12, 5, 12, 9))
    frame.pack(fill="x", pady=(3, 9))
    hint = ttk.Label(frame, text=tr(desc), style="Quiet.TLabel", justify="left")
    hint.pack(fill="x", pady=(1, 4))
    hint.bind("<Configure>", lambda e: hint.configure(wraplength=max(240, e.width - 8)))
    return frame


def action_button(parent, key, command):
    label, tip = BUTTONS[key]
    btn = ttk.Button(parent, text=tr(label), command=command)
    if key in PROFILE_ORDER:
        btn.grid(row=0, column=PROFILE_ORDER.index(key), sticky="ew")
    else:
        btn.pack(side="right", padx=3, pady=2)
    Tooltip(btn, tip)
    return btn
