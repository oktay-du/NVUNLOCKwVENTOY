"""Presentation and keyboard helpers. No device writes or elevated commands."""
from ui_language import tr
import tkinter as tk
from tkinter import ttk

from look import PANEL, FG

STEPS = ("Device & USB", "Categories", "Packages", "Settings", "Review")
HINTS = (
    "Select your GPU and target drive. Check USB inspects existing boot files. Update keeps the current partitions. A new USB installation erases the drive.",
    "Select a category to toggle its compatible packages. Incompatible boot modules are skipped.",
    "Filter packages by compatibility or selection. Press Space to toggle a single package.",
    "Use Customize to review a mod. Full control allows a paired client to apply changes without further confirmation.",
    "Verify the target, write mode and boot order. Alt+1 returns to the device tab. Preview does not write files.",
)


def help_window(root, index, more):
    win = tk.Toplevel(root)
    win.title(tr("Help"))
    win.transient(root)
    body = ttk.Frame(win, padding=20)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text=tr(f"Step {index + 1}   ·   {STEPS[index]}"), style="Header.TLabel").pack(anchor="w")
    ttk.Label(body, text=tr(HINTS[index]), wraplength=480, style="Notice.TLabel").pack(fill="x", pady=12)
    keys = ttk.Frame(body)
    keys.pack(fill="x")
    for i, (shortcut, action) in enumerate((
        ("Alt + 1 to 5", "Move directly to one step"),
        ("Alt + U", "Jump to USB Selection"),
        ("Ctrl + F", "Search for packages, with Enter to first hit"),
        ("Esc", "Empty search field or close help"),
        ("Tab  /  Shift + Tab", "To the next or previous field"),
        ("Space", "Switch or switch selected packet"),
        ("F1", "Help for the current step"),
    )):
        ttk.Label(keys, text=tr(shortcut), style="Safe.TLabel").grid(row=i, column=0, sticky="w", padx=(0, 18), pady=4)
        ttk.Label(keys, text=tr(action)).grid(row=i, column=1, sticky="w")
    bar = ttk.Frame(body)
    bar.pack(fill="x", pady=(16, 0))
    ttk.Button(bar, text=tr("Folder and boot structure"), command=lambda: (win.destroy(), more())).pack(side="left")
    close = ttk.Button(bar, text=tr("Close"), command=win.destroy, style="Go.TButton")
    close.pack(side="right")
    close.focus_set()
    win.bind("<Escape>", lambda e: win.destroy())
    return win


def reflow(row, limit=4):
    """Grid with equal columns that reflows when font metrics or width change."""
    buttons = row.winfo_children()
    previous = 0

    def arrange(event):
        nonlocal previous
        width = max(b.winfo_reqwidth() for b in buttons) + 8
        cols = min(limit, len(buttons), max(1, event.width // width))
        if cols == previous:
            return
        for c in range(max(cols, previous)):
            row.columnconfigure(c, weight=int(c < cols), uniform="btn" if c < cols else "")
        for i, button in enumerate(buttons):
            button.grid(row=i // cols, column=i % cols, sticky="ew", padx=3, pady=3)
        previous = cols
    row.bind("<Configure>", arrange, add="+")


def field(row, label, widget, *, weight=1, tip=None):
    from header_nav import Tooltip
    col = row.grid_size()[0]
    row.columnconfigure(col, weight=weight)
    caption = ttk.Label(row, text=tr(label), style="Quiet.TLabel")
    caption.grid(row=0, column=col, sticky="w", padx=4, pady=(0, 2))
    caption.bind("<Button-1>", lambda e: widget.focus_set())
    widget.grid(row=1, column=col, sticky="ew", padx=4)
    if tip:
        Tooltip(widget, tip)
    return widget


def review_text(parent):
    container = ttk.Frame(parent)
    container.pack(fill="both", expand=True)
    text = tk.Text(container, wrap="word", bg=PANEL, fg=FG, font=("Segoe UI", 10),
                        padx=16, pady=12, relief="flat", takefocus=True, height=4)
    text.tag_configure("heading", foreground="#69e6c0", font=("Segoe UI", 11, "bold"), spacing1=7)
    text.tag_configure("alert", foreground="#ffb790", font=("Segoe UI", 11, "bold"))
    scroll = ttk.Scrollbar(container, command=text.yview)
    text.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    text.pack(side="left", fill="both", expand=True)
    return text


def mode_text(mode):
    if mode == 'preserve':
        return 'Keep data · Slowly reduce NTFS as needed · Backup Requirements'
    return "Recreate · All data is deleted" if mode == "recreate" else "Update · Partitions are preserved"



def compact_label(label, variable):
    """Hold one line even on small screens. Keep the full text in the source variable."""
    from tkinter import font
    face = font.Font(root=label, font=ttk.Style(label).lookup("TLabel", "font"))

    def fit(*args):
        text = "  ·  ".join(variable.get().splitlines())
        limit = label.winfo_width() - 14
        if limit < 1:
            return
        if face.measure(text) > limit:
            lo, hi = 0, len(text)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if face.measure(text[:mid] + "…") <= limit:
                    lo = mid
                else:
                    hi = mid - 1
            text = text[:lo] + "…"
        label.configure(text=tr(text))

    variable.trace_add("write", fit)
    label.bind("<Configure>", fit, add="+")


def package_counts(visible, selected, family):
    """Match the visible rows, including incompatible packages that were never selected."""
    from incompatible import compatibility
    return (sum(item["key"] in selected for item in visible),
            sum(not compatibility(item, family)[0] for item in visible))


def filter_ids(found, scope, selected, family):
    """Return item identities to match the search index, without altering the selection."""
    from incompatible import compatibility
    if scope == 2:
        return {id(x) for x in found if x["key"] in selected}
    if scope in (1, 3):
        return {id(x) for x in found if compatibility(x, family)[0] == (scope == 1)}
    return {id(x) for x in found}
