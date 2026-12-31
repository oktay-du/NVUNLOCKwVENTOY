"""Non-interactive Matrix animation on dark Studio backgrounds."""

import os
import sys
import tkinter as tk
from tkinter import ttk
from pathlib import Path

GLYPHS = "01ABCDEF23456789<>+/"
COLORS = ("#359b85", "#267960", "#205c50", "#18483e", "#16382f")


def motion_allowed():
    if sys.platform != "win32":
        return True
    import ctypes as c

    class Contrast(c.Structure):
        _fields_ = [("size", c.c_uint), ("flags", c.c_uint), ("scheme", c.c_void_p)]

    spi = c.windll.user32.SystemParametersInfoW
    enabled = c.c_int()
    contrast = Contrast(c.sizeof(Contrast))
    return bool(
        spi(0x1042, 0, c.byref(enabled), 0)
        and enabled.value
        and spi(0x42, contrast.size, c.byref(contrast), 0)
        and not contrast.flags & 1
    )


def glyph(column, row, tick):
    step = tick // (2 + column % 3) + 19 * column + column * column
    age = (step - row) % 13
    if 0 <= age < len(COLORS):
        return GLYPHS[(column * 7 + step - age) % len(GLYPHS)], COLORS[age]
    return "", COLORS[-1]


class Rain:
    """Draw only behind opaque widgets, with one timer per application."""

    def __init__(self, root):
        self.root = root
        self.pref = (
            Path(os.getenv("LOCALAPPDATA") or Path.home()) / "NVUNLOCKwVENTOY" / "matrix.off"
        )
        self.enabled = tk.BooleanVar(root, not self.pref.exists())
        self.tick = 0
        self.layers = {}
        self.timer = None
        self.pending = None
        root.bind_all("<Map>", self.mapped, add="+")
        root.bind_all("<Configure>", self.mapped, add="+")
        root.bind("<Destroy>", self.stop, add="+")
        self.refresh()

    def toggle(self):
        try:
            if self.enabled.get():
                self.pref.unlink(missing_ok=True)
            else:
                self.pref.parent.mkdir(parents=True, exist_ok=True)
                self.pref.touch()
        except OSError:
            pass
        self.refresh()

    def mapped(self, event):
        if (
            self.pending is None
            and self.enabled.get()
            and isinstance(event.widget, (tk.Toplevel, tk.Frame, ttk.Frame, ttk.LabelFrame, tk.Tk))
        ):
            self.pending = self.root.after(130, self.layout)

    def stop(self, event=None):
        if event is not None and event.widget is not self.root:
            return
        for job in (self.timer, self.pending):
            if job:
                self.root.after_cancel(job)
        self.timer = self.pending = None

    def layout(self):
        self.pending = None
        if not self.enabled.get() or not motion_allowed():
            return
        for parent, (layer, _) in list(self.layers.items()):
            if not layer.winfo_exists():
                del self.layers[parent]
        stack = [self.root]
        while stack:
            parent = stack.pop()
            if not parent.winfo_ismapped():
                continue
            children = [w for w in parent.winfo_children() if not isinstance(w, Backdrop)]
            stack.extend(children)
            if not isinstance(parent, (tk.Toplevel, tk.Frame, ttk.Frame, ttk.LabelFrame, tk.Tk)):
                continue
            if isinstance(parent, (ttk.Frame, ttk.LabelFrame)):
                color = ttk.Style(parent).lookup(
                    parent.cget("style") or parent.winfo_class(), "background"
                )
            else:
                color = parent.cget("background")
            if color.lower() not in ("#10171f", "#192430", "#15282b", "#10242a"):
                continue
            width, height = parent.winfo_width(), parent.winfo_height()
            if width < 12 or height < 11:
                continue
            # Opaque child windows cover their whole rectangle. Only draw
            # glyphs fully outside it. Frame padding belongs to the background.
            boxes = [
                (
                    c.winfo_x(),
                    c.winfo_y(),
                    c.winfo_x() + c.winfo_width(),
                    c.winfo_y() + c.winfo_height(),
                )
                for c in children
                if c.winfo_ismapped() and not isinstance(c, tk.Toplevel)
            ]
            points = []
            for x in range(8, min(width - 4, 3000), 21):
                for y in range(8, min(height - 4, 2000), 15):
                    if not any(l - 6 < x < r + 6 and top - 7 < y < b + 7 for l, top, r, b in boxes):
                        points.append((x, y))
            old = self.layers.get(parent)
            if not points:
                if old:
                    old[0].destroy()
                    del self.layers[parent]
                continue
            if old and old[0].points == points:
                continue
            layer = (
                old[0]
                if old
                else Backdrop(parent, bg=color, bd=0, highlightthickness=0, takefocus=0)
            )
            if not old:
                layer.place(x=0, y=0, relwidth=1, relheight=1, bordermode="inside")
                layer.tk.call("lower", layer._w)
            layer.delete("all")
            layer.points = points
            cells = [
                (x // 21, y // 15, layer.create_text(x, y, font=("Consolas", -11)))
                for x, y in points
            ]
            self.layers[parent] = (layer, cells)

    def refresh(self):
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None
        if not self.enabled.get() or not motion_allowed():
            for layer, _ in self.layers.values():
                if layer.winfo_exists():
                    layer.destroy()
            self.layers.clear()
            if self.enabled.get():
                self.timer = self.root.after(1500, self.refresh)
            return
        if self.root.winfo_ismapped():
            if not self.layers:
                self.layout()
            for parent, (layer, cells) in list(self.layers.items()):
                if not layer.winfo_exists():
                    del self.layers[parent]
                    continue
                if not layer.winfo_viewable():
                    continue
                for col, row, cell in cells:
                    label, color = glyph(col, row, self.tick)
                    if (label, color) != glyph(col, row, self.tick - 1) or self.tick % 12 == 0:
                        layer.itemconfigure(cell, text=label, fill=color)
            self.tick += 1
        self.timer = self.root.after(135, self.refresh)


class Backdrop(tk.Canvas):
    """Non-focusable layer below the controls of one dark panel."""
