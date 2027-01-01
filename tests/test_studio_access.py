"""Device-free regression tests for inspection and Studio navigation."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import usb_inspection as check


class Inspection(unittest.TestCase):
    identity = "J:\\|sample-id|20000000000|3|system|Sample"

    def test_history_is_separate(self):
        target = dict(p1Letter="J", nvLetter="K", diskNumber=3, target="BOOTX64.EFI",
                      guid="sample", readOnly=False, fallback=True, problems=[])
        with (patch.object(sys, "platform", "win32"),
              patch.object(check.profiles, "disks", return_value=[self.identity]),
              patch.object(check.profiles, "safe", side_effect=lambda root, name: root/name),
              patch.object(check.usb_target, "read_target", return_value=target),
              patch.object(check, "probe", return_value="Passed reading test") as probe):
            report = check.inspect(self.identity)
        self.assertIn("Path and partition ID match", report)
        self.assertIn("earlier start", report)
        self.assertEqual(probe.call_count, 4)

    def test_swapped_target(self):
        with (patch.object(sys, "platform", "win32"),
              patch.object(check.profiles, "disks", return_value=[]),
              patch.object(check.usb_target, "read_target") as target):
            with self.assertRaises(ValueError):
                check.inspect(self.identity)
            target.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows file sharing")
    def test_handle_is_not_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.ini"
            path.write_bytes(b"still here")
            with path.open("rb") as f:
                self.assertIn("Occupied", check.probe(path))
                self.assertEqual(f.read(), b"still here")
            self.assertEqual(check.probe(path), "Passed reading test")
            self.assertEqual(path.read_bytes(), b"still here")


class StudioAccess(unittest.TestCase):
    def test_filter_is_read_only(self):
        from studio_ui import filter_ids
        items = [{"key": "a"}, {"key": "b"}]
        active = {"b"}
        with patch("incompatible.compatibility", side_effect=lambda x, f: (x["key"] == "a", "")):
            self.assertEqual(filter_ids(items, 1, active, "RTX"), {id(items[0])})
            self.assertEqual(filter_ids(items, 2, active, "RTX"), {id(items[1])})
            self.assertEqual(filter_ids(items, 3, active, "RTX"), {id(items[1])})
            self.assertEqual(filter_ids(items[:1], 2, active, "RTX"), set())
        self.assertEqual(active, {"b"})

    def test_ui(self):
        try:
            import tkinter as tk
            from tkinter import ttk
        except ImportError:
            self.skipTest("Tk unavailable")
        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
            self.skipTest("No display")
        import Studio
        errors = []

        def exercise(root):
            def widgets(w):
                for child in w.winfo_children():
                    yield child
                    yield from widgets(child)
            def button(text):
                return next(w for w in widgets(root) if isinstance(w, ttk.Button)
                            and w.cget("text") == text and w.winfo_viewable())
            def press(seq):
                root.focus_get().event_generate(seq)
                root.update()
            def click(w):
                for event in ("<Enter>", "<ButtonPress-1>", "<ButtonRelease-1>"):
                    w.event_generate(event, x=5, y=5)
                root.update()
            try:
                root.report_callback_exception = lambda kind, exc, tb: errors.append(exc)
                root.geometry("820x540")
                root.update()
                root.focus_force()
                root.update()
                book = next(w for w in widgets(root) if isinstance(w, ttk.Notebook))
                if not root.winfo_viewable() and os.environ.get("SSH_CONNECTION") and sys.platform=="win32":
                    self.skipTest("Windows SSH session has no mapped desktop for mouse and keyboard events")
                click(button("Next  →  Categories"))
                self.assertEqual(book.index("current"), 1)
                press("<Control-f>")
                self.assertEqual(book.index("current"), 2)
                entry = root.focus_get()
                self.assertIsInstance(entry, ttk.Entry)
                entry.insert(0, "unlocker")
                press("<Return>")
                tree = root.focus_get()
                self.assertIsInstance(tree, ttk.Treeview)
                self.assertTrue(tree.selection())
                self.assertGreater(tree.winfo_height(), 114)
                press("<Control-f>")
                press("<Escape>")
                self.assertEqual(entry.get(), "")
                press("<Alt-Key-4>")
                self.assertEqual(book.index("current"), 3)
                press("<F1>")
                help_win = next(w for w in root.winfo_children() if isinstance(w, tk.Toplevel)
                                and w.title() == "Help")
                help_win.event_generate("<Escape>")
                root.update()
                self.assertFalse(help_win.winfo_exists())
                root.focus_force()
                root.update()
                press("<Alt-u>")
                self.assertEqual(book.index("current"), 0)
                self.assertIsInstance(root.focus_get(), ttk.Combobox)
                press("<Alt-Key-5>")
                self.assertEqual(book.index("current"), 4)
                click(button("Select drive"))
                self.assertEqual(book.index("current"), 0)
                self.assertEqual(errors, [])
            finally:
                root.destroy()

        with (patch.object(Studio, "_ensure_admin", return_value=True),
              patch.object(Studio, "disks", return_value=[]),
              patch.object(Studio, "detect", return_value=[]),
              patch.object(Studio, "board_ids", return_value={}),
              patch.object(tk.Tk, "mainloop", exercise)):
            Studio.main()
