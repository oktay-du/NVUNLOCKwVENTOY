"""Interactive workflow checkpoints for Studio, a local terminal and SSH."""

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import headless as op
import headless_bios as bios
import library_actions as actions
import library_plan as plans
import mod_library
import profiles
from library_steps import WORK
from ui_language import LANGUAGE, tr

DESKTOP = False
POLARIS_SHA = "40c3293c7d310a4be7e3142e6ab78cc051d8b2410eac15d828b5cb6b92cdc974"


class Skipped(Exception):
    pass


def validate(path, board):
    path = Path(path).expanduser()
    if (
        not path.is_absolute()
        or str(path).startswith(("\\\\", "//"))
        or path.suffix.lower() not in (".bin", ".rom")
    ):
        raise ValueError("Choose an absolute local ROM or BIN file on this target")
    path = op.inside(path.parent, path.name)
    digest = bios.image(path, board)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("File changed during validation")
    return path, digest, data


def binary(name):
    spec = plans.asset(op.SYSTEM, name)
    folder = op.inside(op.HOME, "apps/" + name + "-" + spec["digest"][7:19])
    file, digest = spec["name"], spec["digest"][7:]
    if name == "polaris-editor":
        file, digest = "PolarisBiosEditor.exe", POLARIS_SHA
    exe = op.inside(folder, file)
    if op.file_hash(exe, 64 * 1024**2) != digest:
        raise ValueError("Reinstall the matching editor before launch")
    return exe


class Checkpoint:
    def __init__(self, step, card, folder):
        self.step = step
        self.key = step["value"]
        self.folder = folder
        self.card = card
        work = WORK[self.key]
        self.action = work["action"]
        self.editor = "editor" if self.action == "memory" else work["editor"]
        self.needs_rom = bool(self.editor or self.action == "compare")
        self.mpt = self.editor == "mpt"
        self.output = self.needs_rom and self.key not in ("bios-005", "bios-007")
        self.previous = None
        self.process = None
        self.working = None
        self.saved = None
        self.report = {}
        self.guide = step["guide"]
        if LANGUAGE == "de":
            self.guide = mod_library.translations().get(self.key, {}).get("guide") or self.guide
        self.info = next(row for row in mod_library.entries() if row["id"] == self.key)
        self.title = step["id"] + "  " + step["title"]

    def load_previous(self):
        path, digest = self.previous
        if op.file_hash(path) != digest:
            raise ValueError("Previous candidate changed")
        self.prepare(path, expected=digest)

    def prepare(self, source, expected=None):
        if self.working:
            raise ValueError("Use Retry to change the original")
        self.board = bios.board([self.card])
        self.source, self.digest, data = validate(source, self.board)
        if expected and self.digest != expected:
            raise ValueError("Previous candidate changed during selection")
        working = op.inside(self.folder, "working.rom")
        profiles.write(working, data)
        self.working = working
        self.report.update(original_sha256=self.digest, board=self.board)
        if self.action == "memory" and not op.WIN:
            text = actions.capture([binary("editor"), "memory", working], self.folder)
            if not text:
                raise ValueError("No memory table returned")
            profiles.write(self.folder / "memory.txt", text.encode())
            self.guide += "\n\n" + op.clean(text)
            print(op.clean(text))

    def launch(self, chosen=None):
        if self.process and self.process.poll() is None:
            raise ValueError("Editor still running")
        if self.needs_rom and not self.working:
            raise ValueError("Choose the original BIOS first")
        if chosen:
            exe = Path(chosen)
            if (
                not exe.is_absolute()
                or str(exe).startswith(("\\\\", "//"))
                or not exe.is_file()
                or (op.WIN and exe.suffix.lower() != ".exe")
            ):
                raise ValueError("Choose a local application")
            cmd = [exe]
        else:
            exe = binary(self.editor)
            cmd = [exe]
            if self.editor == "polaris-editor" and not op.WIN:
                mono = shutil.which("mono")
                if not mono:
                    raise ValueError("Mono is required")
                cmd = [mono, exe]
            if self.editor == "editor":
                if not op.WIN:
                    raise ValueError("Use the Vix CLI from a separate terminal")
                cmd.append(self.working)
        self.process = subprocess.Popen(cmd, cwd=exe.parent, stdin=subprocess.DEVNULL)

    def finish(self):
        if self.process:
            status = self.process.poll()
            if status is None:
                raise ValueError("Close the application first")
            if status:
                raise RuntimeError(f"Application exited with code {status}")
        if self.needs_rom:
            if not self.working:
                raise ValueError("Select a BIOS file first")
            _, digest, original = validate(self.source, self.board)
            if digest != self.digest:
                raise ValueError("Original changed. Check your backup.")
            if self.output:
                if not self.saved:
                    raise ValueError("Select the saved file first")
                if self.mpt:
                    file = Path(self.saved)
                    if (
                        not file.is_absolute()
                        or str(file).startswith(("\\\\", "//"))
                        or file.suffix.lower() != ".mpt"
                    ):
                        raise ValueError("Choose a local MPT profile")
                    path = op.inside(file.parent, file.name)
                    self.report["profile_sha256"] = op.file_hash(path)
                    if path.samefile(self.source) or self.report["profile_sha256"] == digest:
                        raise ValueError("Select the exported profile")
                else:
                    self.check_candidate(original, digest)
        profiles.write(self.folder / "checkpoint.json", json.dumps(self.report, indent=2).encode())
        return self.report

    def check_candidate(self, original, digest):
        path, new, data = validate(self.saved, self.board)
        if path.samefile(self.source) or len(data) != len(original):
            raise ValueError("Choose a separate image of matching size")
        if self.action != "compare" and new == digest:
            raise ValueError("No edits detected in the candidate")
        self.report.update(
            candidate_sha256=new,
            changed_bytes=sum(a != b for a, b in zip(original, data, strict=True)),
        )
        if self.action != "compare":
            profiles.write(self.folder / "candidate.rom", data)
            self.report["candidate"] = str(self.folder / "candidate.rom")
        print("Changed bytes", self.report["changed_bytes"])


def terminal(point):
    print("\n", point.title, "\n", point.guide, "\n", point.info["url"])
    while True:
        if point.needs_rom and not point.working:
            if point.previous:
                print("[P] Use previous candidate", point.previous[0])
            raw = input(
                "Original ROM on target (absolute path) | [S] Continue anyway | Enter stops: "
            ).strip()
            if raw.lower() == "s":
                raise Skipped
            if not raw:
                raise op.Cancelled
            if point.previous and raw.lower() == "p":
                point.load_previous()
            else:
                point.prepare(raw.strip('"'))
            print("Working copy on target", point.working)
            if point.editor and point.action != "memory":
                print(
                    "Open the copy in a desktop session or transfer it with SFTP. Save separately and close the editor."
                )
        if point.output and not point.saved:
            raw = input(
                ("Saved MPT profile" if point.mpt else "Saved ROM")
                + " on target (absolute path) | [S] Continue anyway | Enter stops: "
            ).strip()
            if raw.lower() == "s":
                raise Skipped
            if not raw:
                raise op.Cancelled
            point.saved = raw.strip('"')
        answer = (
            input("[D] Done and continue | [S] Continue anyway (skip) | Enter stops: ")
            .strip()
            .lower()
        )
        if answer == "d":
            return point.finish()
        if answer == "s":
            raise Skipped
        if not answer:
            raise op.Cancelled


def dialog(title, message, point=None):
    if not DESKTOP or os.getenv("SSH_CONNECTION") or os.getenv("SSH_TTY"):
        return None
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
        from tkinter.scrolledtext import ScrolledText
    except ImportError:
        return None
    try:
        root = tk.Tk()
    except tk.TclError:
        return None
    root.title("NVUNLOCK  ·  " + tr("Installation queue"))
    root.geometry("770x510")
    root.minsize(660, 410)
    root.configure(bg="#101a24")
    result = ["stop"]
    timer = None

    def end(value):
        result[0] = value
        if timer is not None:
            root.after_cancel(timer)
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", lambda: end("stop"))

    def button(parent, text, fn, side="left"):
        def guarded():
            try:
                fn()
            except Exception as exc:
                messagebox.showerror(title, op.clean(exc), parent=root)

        b = ttk.Button(parent, text=tr(text), command=guarded)
        b.pack(side=side, padx=4, pady=4)
        return b

    tk.Label(
        root,
        text=title,
        font=("TkDefaultFont", 13, "bold"),
        fg="#64f5dc",
        bg="#101a24",
        anchor="w",
        wraplength=730,
        justify="left",
    ).pack(fill="x", padx=16, pady=10)
    bottom = ttk.Frame(root, padding=8)
    bottom.pack(side="bottom", fill="x")
    button(bottom, "Stop queue", lambda: end("stop"))
    button(bottom, "Continue anyway", lambda: end("skip"), "right")
    button(bottom, "Retry", lambda: end("retry"), "right")
    body = ScrolledText(
        root,
        bg="#162635",
        fg="#f3f8fb",
        wrap="word",
        font=("TkDefaultFont", 11),
        padx=12,
        pady=12,
        height=7,
    )
    body.pack(fill="both", expand=True, padx=16, pady=6)

    def show(text):
        body.configure(state="normal")
        body.delete("1.0", "end")
        body.insert("1.0", text)
        body.configure(state="disabled")

    show(message)
    if point:
        bar = ttk.Frame(root)
        bar.pack(fill="x", padx=14, pady=7)
        status = tk.StringVar(value=str(point.folder))
        ttk.Entry(root, textvariable=status, state="readonly").pack(fill="x", padx=16, pady=8)

        def finish():
            point.finish()
            end("done")

        done = button(bottom, "Done and continue", finish, "right")

        def busy():
            return point.process and point.process.poll() is None

        def poll():
            nonlocal timer
            waiting = (
                busy()
                or (point.needs_rom and not point.working)
                or (point.output and not point.saved)
            )
            done.configure(state="disabled" if waiting else "normal")
            if point.process and not busy() and point.process.returncode:
                status.set("Exit code " + str(point.process.returncode) + " · " + tr("Retry"))
            timer = root.after(200, poll)

        def choose(saved=False):
            raw = filedialog.askopenfilename(
                parent=root,
                title=tr(
                    ("Select saved profile" if point.mpt else "Select saved ROM")
                    if saved
                    else "Select original BIOS"
                ),
                initialdir=str(point.folder) if saved else None,
                filetypes=[("MPT", "*.mpt *.MPT")]
                if saved and point.mpt
                else [("BIOS", "*.rom *.bin *.ROM *.BIN")],
            )
            if not raw:
                return
            if saved:
                point.saved = raw
                status.set(raw)
                return
            point.prepare(raw)
            prepared()

        def use_previous():
            point.load_previous()
            prepared()

        def prepared():
            status.set(str(point.working))
            show(
                point.guide
                + "\n\n"
                + tr("Open the working copy. Save separately and close the editor.")
                + "\n"
                + str(point.working)
            )
            if point.editor in ("polaris-editor", "hawaii-reader") or (
                point.editor == "editor" and op.WIN
            ):
                point.launch()

        def launch():
            if point.editor in ("polaris-editor", "hawaii-reader") or (
                point.editor == "editor" and op.WIN
            ):
                point.launch()
            else:
                chosen = filedialog.askopenfilename(
                    parent=root,
                    title=tr("Open application"),
                    filetypes=[("Application", "*.exe" if op.WIN else "*")],
                )
                if chosen and messagebox.askyesno(
                    tr("Open application"),
                    tr("Run with this account?") + "\n" + chosen,
                    parent=root,
                ):
                    point.launch(chosen)

        def copy():
            if point.working:
                root.clipboard_clear()
                root.clipboard_append(str(point.working))

        if point.needs_rom:
            button(bar, "Select original BIOS", choose)
            button(bar, "Copy working path", copy)
            if point.previous:
                button(bar, "Previous ROM", use_previous)
            if point.output:
                button(
                    bar,
                    "Select saved profile" if point.mpt else "Select saved ROM",
                    lambda: choose(True),
                )
        if point.action != "compare":
            button(bar, "Open application", launch)

        def reference():
            import webbrowser

            webbrowser.open(mod_library.checked_url(point.info["url"]))

        button(bar, "Source", reference)
        poll()
    root.mainloop()
    return result[0]


def failure(step, exc):
    title = step["id"] + "  " + step.get("title", "")
    message = op.clean(f"{type(exc).__name__} · {exc}")[:1000]
    print(title, message, flush=True)
    answer = dialog(
        title,
        message
        + "\n\n"
        + tr("Continue anyway skips this step. Check for partial changes before retrying."),
    )
    if answer:
        return answer
    answer = input("[R] Retry | [S] Continue anyway (skip) | Enter stops: ").strip().lower()
    return {"s": "skip", "r": "retry"}.get(answer, "stop")


def execute(step, card, folder, job, previous=None):
    action = step["action"]
    report = {"id": step["id"], "folder": str(folder)}
    print(step["guide"], flush=True)
    if action and action not in ("memory", "compare"):
        report["result"] = actions.execute(step, card, folder, job)
    if step["manual"] or action in ("compare", "memory"):
        point = Checkpoint(step, card, folder)
        if point.editor and point.action != "memory":
            point.previous = previous
        if "result" in report:
            result = json.loads(Path(report["result"]).read_bytes())["result"]
            preview = json.dumps(result, ensure_ascii=True, indent=2)[:3200]
            point.guide += "\n\n" + str(report["result"]) + "\n" + preview
        answer = dialog(
            point.title,
            point.guide
            + "\n\n"
            + point.info["url"]
            + "\n\n"
            + tr("Continue anyway skips this step."),
            point,
        )
        if answer is None:
            terminal(point)
        elif answer == "skip":
            raise Skipped
        elif answer == "retry":
            return None
        elif answer != "done":
            raise op.Cancelled
        report.update(point.report)
        report["status"] = "compared" if action == "compare" else "user-confirmed"
    else:
        report["status"] = "operation-completed"
    return report
