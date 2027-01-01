"""Shared dark palette, keyboard focus and state styles for Studio."""
from tkinter import ttk

BG, PANEL, EDGE = "#10171f", "#192430", "#344556"
FG, SUBTLE, ACCENT = "#f1f6fb", "#b9cadb", "#69e6c0"
FOCUS, WARN = "#94caff", "#ffb790"


def theme(root):
    root.configure(bg=BG)
    st = ttk.Style(root)
    st.theme_use("clam")
    root.option_add("*TCombobox*Listbox.background", PANEL)
    root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.selectBackground", "#26554f")
    st.configure(".", background=BG, foreground=FG, font=("Segoe UI", 10),
                 bordercolor=EDGE, lightcolor=EDGE, darkcolor=EDGE,
                 fieldbackground=PANEL, arrowcolor=ACCENT, focuscolor=FOCUS)
    st.configure("TNotebook", borderwidth=0, tabmargins=(0, 0, 0, 5))
    st.configure("TLabelframe", relief="solid", borderwidth=1)
    st.configure("TLabelframe.Label", foreground=FG, font=("Segoe UI", 11, "bold"))
    st.configure("TScrollbar", troughcolor=BG, background=EDGE, arrowsize=14)
    st.map("TScrollbar", background=[("active", "#516c81")])
    for name in ("TCombobox", "TSpinbox", "TEntry"):
        st.configure(name, padding=5, insertcolor=FG)
        st.map(name, fieldbackground=[("disabled", BG), ("readonly", PANEL)],
               foreground=[("disabled", "#8799ad"), ("readonly", FG)],
               bordercolor=[("focus", FOCUS)], background=[("active", EDGE)])
    for name in ("TButton", "TMenubutton", "TNotebook.Tab", "TCheckbutton", "TRadiobutton"):
        st.configure(name, padding=(9, 6), background=PANEL, indicatorbackground=BG)
        st.map(name, background=[("disabled", BG), ("pressed", "#33516a"),
                                ("selected", "#17463f"), ("active", "#31465b")],
               foreground=[("disabled", "#8799ad"), ("selected", ACCENT)],
               bordercolor=[("focus", FOCUS), ("selected", ACCENT), ("active", "#6184a0")],
               indicatorbackground=[("selected", ACCENT)])
    st.configure("TNotebook.Tab", padding=(13, 9), font=("Segoe UI", 10, "bold"), lightcolor=EDGE)
    st.map("TNotebook.Tab", padding=[("selected", (13, 9))], expand=[("selected", (0, 0, 0, 0))],
           lightcolor=[("selected", ACCENT), ("!selected", EDGE)])
    for name, color, hover in (("Go.TButton", ACCENT, "#acffe3"),
                               ("Danger.TButton", WARN, "#ffd6be")):
        st.configure(name, background=color, foreground=BG, font=("Segoe UI", 10, "bold"),
                     focuscolor=BG, bordercolor=color, lightcolor=color, darkcolor=color)
        st.map(name, background=[("disabled", EDGE), ("active", hover)],
               foreground=[("disabled", SUBTLE)], bordercolor=[("focus", FG)])
    st.configure("Treeview", background=PANEL, rowheight=32, fieldbackground=PANEL)
    st.configure("Treeview.Heading", background=EDGE, foreground=FG, padding=6)
    st.map("Treeview", background=[("selected", "#285775")],
           foreground=[("selected", FG)], bordercolor=[("focus", FOCUS)])
    st.map("Treeview.Heading", background=[("active", "#305170")])
    st.configure("Header.TLabel", foreground=ACCENT, font=("Segoe UI", 13, "bold"))
    st.configure("Title.TLabel", foreground=FG, font=("Segoe UI", 15, "bold"))
    st.configure("Quiet.TLabel", foreground=SUBTLE)
    st.configure("Notice.TLabel", background=PANEL, foreground=SUBTLE,
                 padding=(10, 7), wraplength=680, justify="left")
    st.configure("Safe.TLabel", foreground=ACCENT, font=("Segoe UI", 10, "bold"))
    st.configure("Warn.TLabel", foreground=WARN, font=("Segoe UI", 10, "bold"))
    st.configure("Brand.TLabel", foreground=ACCENT, font=("Segoe UI", 10, "bold"))
