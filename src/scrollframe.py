"""Scrollable area: Mouse wheel, dark background, full width.

Fix for truncated pages without full screen: Canvas gets the
Theme colour (No white box), the content is on Canvas-width
Stretched (No white area on the right), Mouse wheel + Visible
Scrollbar scroll, wraplength adapts to the window width.
"""
import tkinter as tk
from tkinter import ttk


def theme_bg(widget):
    try:
        return ttk.Style(widget).lookup("TFrame", "background") or "#10242a"
    except Exception:
        return "#10242a"


class ScrollFrame(ttk.Frame):
    def __init__(self, parent, **kw):
        super().__init__(parent, **kw)
        self.canvas = tk.Canvas(self, highlightthickness=0,
                                bg=theme_bg(self))
        self.bar = ttk.Scrollbar(self, orient="vertical",
                                 command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.inner,
                                              anchor="nw")
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.bar.pack(side="right", fill="y")
        self.inner.bind("<Configure>", self._region)
        self.canvas.bind("<Configure>", self._width)
        self._labels = []
        self._tag = "scroll_" + str(id(self))
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind_class(self._tag, seq, self._wheel)
        self.bind_class(self._tag, "<FocusIn>", self._reveal)
        self.bind("<Destroy>", self._cleanup)
        self.after_idle(self.enable_input)

    def _cleanup(self, event):
        if event.widget is self:
            for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>", "<FocusIn>"):
                self.unbind_class(self._tag, seq)

    def enable_input(self):
        # Widget-specific bindtags keep dialogs and other tabs independent.
        pending = [self.canvas]
        while pending:
            w = pending.pop()
            if isinstance(w, (tk.Toplevel, tk.Text, tk.Listbox, ttk.Treeview)):
                continue
            tags = w.bindtags()
            if self._tag not in tags:
                w.bindtags((tags[0], self._tag, *tags[1:]))
            pending.extend(w.winfo_children())

    def _reveal(self, event):
        w = event.widget
        if not w.winfo_viewable():
            return
        top = w.winfo_rooty() - self.canvas.winfo_rooty()
        bottom = top + w.winfo_height() - self.canvas.winfo_height()
        if top < 0 or bottom > 0:
            offset = top - 8 if top < 0 else bottom + 8
            self.canvas.yview_moveto((self.canvas.canvasy(0) + offset)
                                     / max(1, self.inner.winfo_height()))

    def _region(self, _e=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _width(self, event):
        self.canvas.itemconfigure(self._win, width=event.width)
        for lbl, pad in self._labels:
            lbl.configure(wraplength=max(320, event.width - pad))

    def wrap_label(self, label, pad=60):
        self._labels.append((label, pad))
        w = self.canvas.winfo_width()
        if w > 1:
            label.configure(wraplength=max(320, w - pad))
        return label

    def _wheel(self, event):
        if getattr(event, "num", None) == 4:
            delta = -1
        elif getattr(event, "num", None) == 5:
            delta = 1
        else:
            delta = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(delta * 3, "units")
        return "break"

    def scroll_to(self, widget):
        self.update_idletasks()
        total = max(1, self.inner.winfo_height())
        self.canvas.yview_moveto(max(0.0, widget.winfo_y() / total))
