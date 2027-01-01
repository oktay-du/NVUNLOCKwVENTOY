"""Remote inventory and local GPU result review in Studio."""
import json
import queue
import re
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import gpu_bench
import remote_pc as remote
from ui_language import tr


def open_dialog(parent):
    win = tk.Toplevel(parent)
    win.title(tr("Remote PCs and GPU tests"))
    win.geometry("880x610")
    win.minsize(750, 480)
    body = ttk.Frame(win, padding=16)
    body.pack(fill="both", expand=True)
    row = ttk.Frame(body)
    row.pack(fill="x")
    fleet = tk.BooleanVar(win)
    host = ttk.Combobox(row, values=remote.hosts(), width=28)
    host.pack(side="left", padx=4)
    platform = ttk.Combobox(row, values=("Windows", "Linux"), width=10, state="readonly")
    platform.current(0)
    platform.pack(side="left", padx=4)

    def refresh():
        host.set("")
        host.configure(values=remote.hosts(fleet.get()))

    ttk.Checkbutton(row, text=tr("Mining Fleet aliases"), variable=fleet, command=refresh).pack(side="left")
    note = ttk.Label(body, text=tr("Select a known SSH host or type user@host. Nearby lists cached addresses only. Verify the fingerprint on the target before accepting a new key."), wraplength=720)
    note.pack(anchor="w", pady=10)
    actions = ttk.Frame(body)
    actions.pack(fill="x")
    panel = ttk.Frame(body)
    panel.pack(fill="both", expand=True, pady=10)
    box = tk.Text(panel, wrap="word", background="#101821", foreground="#e0fcf7",
                  font="TkFixedFont", padx=12, pady=10, height=11)
    scroll = ttk.Scrollbar(panel, command=box.yview)
    box.configure(yscrollcommand=scroll.set, state="disabled")
    scroll.pack(side="right", fill="y")
    box.pack(side="left", fill="both", expand=True)

    def show(data):
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", data if isinstance(data,str) else json.dumps(data, indent=2, ensure_ascii=False))
        box.configure(state="disabled")

    show(tr("Connect reads the selected PC's GPUs and drives. Remote drives cannot become local write targets.\n\nManage via SSH opens a terminal on the target. Its CLI must be on PATH. No Studio session is needed. Check the target name and device before confirming. Losing the connection during a flash can damage the card.\n\nFor Linux, inventory includes the PCI bus address and available AMD sensor readings. Temperature uses millidegrees Celsius and power uses microwatts."))
    pending = queue.Queue()
    busy = False

    def poll():
        nonlocal busy
        try:
            message = pending.get_nowait()
        except queue.Empty:
            win.after(150, poll)
            return
        busy = False
        show(message)

    def launch(action):
        nonlocal busy
        if busy:
            return
        target, os_name, use_fleet = host.get().strip(), platform.get(), fleet.get()
        try:
            if action == "nearby":
                if use_fleet:
                    raise ValueError("Switch off Mining Fleet aliases to see cached addresses.")
                hosts = remote.neighbors()
                host.configure(values=hosts)
                show({"cached_addresses_only":hosts})
                return
            if action == "desktop":
                if os_name != "Windows" or not remote.WIN or use_fleet:
                    raise ValueError("Use a Windows hostname or IP address, without a Fleet alias.")
                if not re.fullmatch(remote.HOST, target):
                    raise ValueError("Enter the Windows hostname or IP address without a user name.")
                subprocess.Popen([remote.system("mstsc.exe"), "/v:"+target])
                return
            if action in ("manage","resume","install"):
                cmd = remote.manage_command(target,os_name,use_fleet,persist=action=="resume",action="install" if action=="install" else None)
                if remote.WIN:
                    subprocess.Popen(cmd,creationflags=subprocess.CREATE_NEW_CONSOLE)
                else:
                    subprocess.Popen(["x-terminal-emulator","-e",*cmd])
                return
            if action == "shell":
                if not remote.WIN:
                    raise ValueError("Open SSH in your terminal.")
                subprocess.Popen(remote.ssh(target, use_fleet, interactive=True),
                                 creationflags=subprocess.CREATE_NEW_CONSOLE)
                return
            args = remote.ssh(target, use_fleet, enroll=True)
            if action == "trust":
                if not remote.WIN:
                    raise ValueError("Use the local SSH client to verify the host key.")
                subprocess.Popen([*args, "exit"], creationflags=subprocess.CREATE_NEW_CONSOLE)
                return
            if action == "mcp":
                show({"command":"nvunlock-cli.exe", "args":["remote-mcp",target,"--system",os_name]
                      + (["--fleet"] if use_fleet else [])})
                return
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            show(str(exc))
            return

        def work():
            try:
                pending.put(remote.inspect(target, os_name, use_fleet, action=="diagnose"))
            except Exception as exc:
                pending.put(f"{target} · {exc}")

        busy = True
        show(f"{target} · {os_name} · SSH …")
        threading.Thread(target=work, daemon=True).start()
        win.after(150, poll)

    for key, title in (("nearby","Nearby"), ("trust","Verify SSH"), ("connect","Connect"),
                       ("shell","SSH terminal"), ("diagnose","SSDiag"),("mcp","Jarvis config"),("desktop","Remote Desktop")):
        ttk.Button(actions, text=tr(title), command=lambda k=key: launch(k)).pack(side="left", padx=3)

    management = ttk.Frame(body)
    management.pack(fill="x",pady=(0,10))
    ttk.Button(management,text=tr("Manage via SSH"),command=lambda:launch("manage")).pack(side="left")
    ttk.Button(management,text=tr("Linux tmux · open or resume"),command=lambda:launch("resume")).pack(side="left",padx=6)
    ttk.Button(management,text=tr("Install library mods"),command=lambda:launch("install")).pack(side="left")

    def compare():
        try:
            paths = []
            for title in ("Baseline measurement","Candidate measurement"):
                path = filedialog.askopenfilename(parent=win,title=tr(title),filetypes=[("GPU report","*.json")])
                if not path:
                    return
                paths.append(gpu_bench.read(path))
            show(gpu_bench.compare(*paths))
        except (ValueError, OSError, RecursionError) as exc:
            messagebox.showerror(tr("GPU comparison"),str(exc),parent=win)

    footer = ttk.Frame(body)
    footer.pack(fill="x")
    ttk.Button(footer,text=tr("Compare GPU reports"),command=compare).pack(side="right")
    ttk.Label(footer,wraplength=570,text=tr("Run gpu_bench.py outside Studio on the GPU owner. Use opencl for Polaris or cuda for RTX. Select the baseline first, then the candidate.")).pack(side="left")
    host.focus_set()
