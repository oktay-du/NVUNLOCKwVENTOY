"""Keep selection and compatibility visible using a label and color alongside each checkbox."""

from ui_language import tr
ACTIVE_BG = "#69e6c0"   # Saturated green
ACTIVE_FG = "#000000"
OFF_BG = "#35485a"      # grey
OFF_FG = "#deebf5"
ROW_ON_BG = "#183832"   # dark greens behind the whole line
ROW_OFF_BG = "#1b2734"  # Dark grey
INCOMPATIBLE_BG = "#9c3541"  # Saturated red
INCOMPATIBLE_FG = "#ffffff"
ROW_INCOMPATIBLE_BG = "#43232d"  # Dark red behind the whole line
TEXT_FG = "#ffffff"


def badge_state(on, compatible=True):
    """Pure logic, server-testable without Tk.

    compatible=False (GPU cannot perform the mod): red
    INCOMPATIBLE, whether or not selected/Installed
    boot order disabled, is not loaded.
    """
    on = bool(on)
    if not compatible:
        return {
            "on": on, "compatible": False, "disabled": True,
            "text": "✕ INCOMPATIBLE", "check": "✕",
            "badge_bg": INCOMPATIBLE_BG, "badge_fg": INCOMPATIBLE_FG,
            "row_bg": ROW_INCOMPATIBLE_BG,
        }
    return {
        "on": on, "compatible": True, "disabled": False,
        "text": "● ACTIVE" if on else "○ OFF",
        "check": "☑" if on else "☐",
        "badge_bg": ACTIVE_BG if on else OFF_BG,
        "badge_fg": ACTIVE_FG if on else OFF_FG,
        "row_bg": ROW_ON_BG if on else ROW_OFF_BG,
    }


def tree_pick(on, compatible=True):
    s = badge_state(on, compatible)
    if not s["compatible"]:
        return "✕ INCOMPATIBLE"
    return f"{s['check']} {'ACTIVE' if s['on'] else 'OFF'}"


def make_toggle(parent, label, var, command=None, compatible=True):
    """row: [Hook checkbox] Label  [● ACTIVE | ○ OFF | ✕ INCOMPATIBLE].

    compatible may bool or callable() -> bool be (Tab 2:
    GPU-dependent, will be at refresh() Re-evaluated).
    Incompatible: red, checkbox disabled, is not loaded.
    Updated with each var.set(), Also with reset/Conflict Revert.
    """
    import tkinter as tk

    row = tk.Frame(parent, bg=ROW_OFF_BG, padx=6, pady=3)
    cb = tk.Checkbutton(
        row, text=tr(label), variable=var, command=command,
        indicatoron=True, selectcolor=ACTIVE_BG,
        bg=ROW_OFF_BG, fg=TEXT_FG, activebackground=ROW_OFF_BG,
        activeforeground=TEXT_FG, font=("Segoe UI", 10, "bold"),
        bd=0, highlightthickness=2, highlightcolor="#94caff", justify="left", cursor="hand2",
    )

    badge = tk.Label(row, text=tr("○ OFF"), bg=OFF_BG, fg=OFF_FG,
                     font=("Segoe UI", 9, "bold"), padx=8, pady=2)
    badge.pack(side="right", padx=(8, 2))
    cb.pack(side="left")
    def resize(event):
        available = event.width - badge.winfo_reqwidth() - 22
        if str(cb.cget("wraplength")) == "0" and cb.winfo_reqwidth() <= available:
            return
        cb.configure(wraplength=max(110, available - 28))
    row.bind("<Configure>", resize)

    def refresh(*_args):
        ok = compatible() if callable(compatible) else compatible
        s = badge_state(var.get(), ok)
        row.configure(bg=s["row_bg"])
        cb.configure(bg=s["row_bg"], highlightbackground=s["row_bg"], activebackground=s["row_bg"],
                     state=("disabled" if s["disabled"] else "normal"),
                     disabledforeground=TEXT_FG,
                     selectcolor=(INCOMPATIBLE_BG if not s["compatible"] else ACTIVE_BG if s["on"] else OFF_BG))
        badge.configure(text=tr(s["text"]), bg=s["badge_bg"], fg=s["badge_fg"])

    var.trace_add("write", refresh)
    refresh()
    row.badge = badge
    row.checkbutton = cb
    row.refresh = refresh
    return row
