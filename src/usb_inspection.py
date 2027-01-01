"""Read-only USB diagnostics. Never close foreign handles or stop services."""
from ui_language import tr
import ctypes as ct
import queue
import sys
import threading
from pathlib import Path

import profiles
import usb_target


def file_users(path):
    """Ask Windows Restart Manager for processes using this specific file."""
    from ctypes import wintypes as wt

    class Process(ct.Structure):
        _fields_ = [
            ("pid", wt.DWORD), ("start", wt.FILETIME),
            ("name", wt.WCHAR * 256), ("service", wt.WCHAR * 64),
            ("kind", wt.UINT), ("status", wt.ULONG),
            ("session", wt.DWORD), ("restartable", wt.BOOL),
        ]

    rm = ct.WinDLL("rstrtmgr.dll", winmode=0x800)
    session = wt.DWORD()
    if rm.RmStartSession(ct.byref(session), 0, ct.create_unicode_buffer(33)):
        return []
    try:
        files = (wt.LPCWSTR * 1)(str(path))
        if rm.RmRegisterResources(session, 1, files, 0, None, 0, None):
            return []
        count, needed, reasons = wt.UINT(), wt.UINT(), wt.DWORD()
        rows = None
        for _ in range(3):
            code = rm.RmGetList(session, ct.byref(needed), ct.byref(count), rows, ct.byref(reasons))
            if not code:
                return [f"{p.service or p.name or 'Process'} (PID {p.pid})"
                        for p in (rows or [])[:count.value]]
            if code != 234 or not 0 < needed.value <= 1024:
                break
            count.value = needed.value
            rows = (Process * count.value)()
        return []
    finally:
        rm.RmEndSession(session)


def probe(path):
    """Request read access without sharing, then immediately release our handle."""
    from ctypes import wintypes as wt
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID, wt.DWORD, wt.DWORD, wt.HANDLE]
    create.restype = wt.HANDLE
    handle = create(str(path), 0x80000000, 0, None, 3, 0x80, None)
    if handle != ct.c_void_p(-1).value:
        kernel.CloseHandle(wt.HANDLE(handle))
        return "Passed reading test"
    code = ct.get_last_error()
    if code in (32, 33):
        try:
            users = file_users(path)
        except OSError:
            users = []
        return "Occupied · " + (", ".join(users) or "Unknown polluters")
    if code in (2, 3):
        return "File missing"
    return f"Access failed · Windows error {code}"


def inspect(identity):
    fields = identity.split("|")
    if sys.platform != "win32":
        return "Checking the Windows startup files is available on Windows."
    if len(fields) < 5 or not fields[1].strip() or identity not in profiles.media_disks(identity):
        raise ValueError("Stick not clearly recognized. Please update the device list.")
    if fields[4] != "system":
        return ("No complete NVUNLOCK layout detected "
                "Partitions. File verification is currently not possible.")
    live = usb_target.read_target(identity, inspect=True)
    logs = {True: "An earlier start did not find the goal.",
            False: "No indication of a missing target.", None: "No readable protocol."}
    rows = [
        f"Disk {live['diskNumber']}    ·    Ventoy {live['p1Letter']}:    ·    NVUNLOCK {live['nvLetter']}:",
        "Data medium is read-only protected." if live["readOnly"] else "No disk write protection reported.",
        "", "Ventoy start file on P2", live["target"], "GPT-ID   " + live["guid"],
    ]
    if live["problems"]:
        rows.extend(["Check for configuration", *live["problems"]])
    else:
        rows.append("Path and partition ID match.")
    rows.extend(["", "Saved boot log", logs[live["fallback"]], "", "File access"])
    for key, name in (("nvLetter", "tx.ini"), ("p1Letter", "tx.ini"),
                      ("p1Letter", "ventoy/ventoy.json"), ("p1Letter", "ventoy/ventoy_grub.cfg")):
        path = profiles.safe(Path(live[key] + ":\\"), name)
        rows.append(f"{path}    ·    {probe(path)}")
    if identity not in profiles.media_disks(identity):
        raise ValueError("Stick changed during the test. Result discarded.")
    rows.extend(["", "An open read access can affect the test. "
                 "The test does not write anything on the stick and confirms no real booting process."])
    return "\n".join(rows)


def open_report(root, identity, current):
    import tkinter as tk
    from tkinter import ttk
    from studio_ui import review_text
    win = tk.Toplevel(root)
    win.title(tr("Check USB"))
    win.transient(root)
    win.geometry(f"670x{min(625, root.winfo_screenheight()-95)}")
    body = ttk.Frame(win, padding=16)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text=tr("Check USB"), style="Header.TLabel").pack(anchor="w")
    ttk.Label(body, text=tr(profiles.usb_label(identity)), wraplength=590,
              style="Quiet.TLabel").pack(anchor="w", pady=(3, 12))
    bar = ttk.Frame(body)
    bar.pack(side="bottom", fill="x", pady=(12, 0))
    output = review_text(body)

    def display(text):
        output.configure(state="normal")
        output.delete("1.0", "end")
        for line in text.splitlines():
            tag = "heading" if line in ("First boot destination", "Saved boot log", "File access") else ""
            if any(key in line for key in ("Occupied", "missing", "failed", "check", "is write-protected")):
                tag = "alert"
            output.insert("end", line + "\n", tag)
        output.configure(state="disabled")
        output.yview_moveto(0)

    def start():
        if identity != current():
            display("Selection changed or write active. Please reopen.")
            return
        results = queue.SimpleQueue()
        again.state(["disabled"])
        display("Device, boot destination and file access are checked …")

        def work():
            try:
                results.put(inspect(identity))
            except ValueError as exc:
                results.put(str(exc))
            except Exception as exc:
                results.put(f"Test failed ({type(exc).__name__}). "
                            "Re-recognize the stick and check the partitions.")

        def poll():
            try:
                result = results.get_nowait()
            except queue.Empty:
                win.after(120, poll)
                return
            again.state(["!disabled"])
            display(result if current() == identity else "Target changed. Result discarded.")

        threading.Thread(target=work, daemon=True).start()
        win.after(120, poll)

    again = ttk.Button(bar, text=tr("Check again"), command=start)
    again.pack(side="left")
    ttk.Button(bar, text=tr("Close"), style="Go.TButton", command=win.destroy).pack(side="right")
    win.bind("<Escape>", lambda event: win.destroy())
    win.grab_set()
    output.focus_set()
    start()
