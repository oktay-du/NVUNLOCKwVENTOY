"""Interactive administration over a real terminal. No listener or GUI session."""

import contextlib
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import stat
import subprocess
import sys
import time

import catalog
import profiles

WIN = sys.platform == "win32"
SYSTEM = "Windows" if WIN else "Linux"
HOME = Path.home() / ".nvunlock"
ACTIONS = (
    "inventory",
    "diagnose",
    "partition",
    "bios",
    "mods",
    "library",
    "registry",
    "scripts",
    "history",
    "install",
)


class Cancelled(Exception):
    pass


def clean(value):
    return "".join(c if c.isprintable() else " " for c in str(value))


def pick(title, options, describe=str):
    options = list(options)
    if not options:
        raise ValueError("No matching items. Nothing started.")
    print("\n" + title)
    for i, row in enumerate(options, 1):
        print(f"  {i:2}  {clean(describe(row))}")
    answer = input("Number or Enter to cancel: ").strip()
    if not answer:
        raise Cancelled
    if not answer.isascii() or not answer.isdigit() or not 1 <= int(answer) <= len(options):
        raise ValueError("Invalid selection")
    return options[int(answer) - 1]


def choose_ordered(title, options, label):
    print("\n" + title)
    for n, option in enumerate(options, 1):
        print(f"  {n:2}  {clean(label(option))}")
    raw = input("Numbers in priority order, separated by commas. Enter cancels: ").strip()
    if not raw:
        raise Cancelled
    ids = [int(i.strip()) for i in raw.split(",")]
    if len(set(ids)) != len(ids) or any(i < 1 or i > len(options) for i in ids):
        raise ValueError("Invalid or duplicate selection")
    return [options[i - 1] for i in ids]


def require_admin():
    if WIN:
        import ctypes

        elevated = bool(ctypes.windll.shell32.IsUserAnAdmin())
    else:
        elevated = os.geteuid() == 0
    if not elevated:
        raise PermissionError(
            "This operation needs an authorized administrator session on the target."
        )


def run(args, **kwargs):
    # Inherit the terminal for vendor prompts. No automatic retries or timeouts on writes.
    outcome = subprocess.run([str(arg) for arg in args], **kwargs)
    if outcome.returncode:
        raise RuntimeError(
            f"{Path(args[0]).name} exited with {outcome.returncode}. Check the target before retrying."
        )


def file_hash(path, limit=16 * 1024**2):
    meta = path.lstat()
    if (
        not stat.S_ISREG(meta.st_mode)
        or getattr(meta, "st_file_attributes", 0) & 1024
        or not 0 < meta.st_size <= limit
    ):
        raise ValueError("Unsafe, empty or oversized file")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inside(root, rel):
    root = Path(root)
    if any(
        parent.is_symlink()
        or (parent.exists() and getattr(parent.lstat(), "st_file_attributes", 0) & 1024)
        for parent in (root, *root.parents)
    ):
        raise ValueError("Reparse points are not allowed")
    if Path(rel).anchor or ".." in Path(rel).parts:
        raise ValueError("Invalid relative path")
    target = profiles.safe(root, rel)
    for path in (target, *target.parents):
        if path == root:
            break
        if path.exists() and getattr(path.lstat(), "st_file_attributes", 0) & 1024:
            raise ValueError("Reparse points are not allowed")
    return target


def private_folder(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    inside(path, "check")
    if not WIN and (path.stat().st_uid != os.geteuid() or path.stat().st_mode & 0o022):
        raise PermissionError("Use a private folder owned by this login")


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def audit(folder, action, state):
    profiles.write(
        folder / "status.json",
        json.dumps({"action": action, "state": state, "time": now()}, indent=2).encode(),
    )


@contextlib.contextmanager
def lock():
    private_folder(HOME)
    path = inside(HOME, "operator.lock")
    with path.open("a+b") as f:
        f.seek(0)
        try:
            if WIN:
                import msvcrt

                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Another maintenance operation is active.") from exc
        yield


@contextlib.contextmanager
def approved(action, details, *, confirm=None):
    print(
        f"\nTarget: {clean(socket.gethostname())}   Account: {clean(Path.home().name)}   {SYSTEM}"
    )
    print(json.dumps(details, indent=2, ensure_ascii=True))
    challenge = f"{confirm or action.upper()} {secrets.token_hex(3).upper()}"
    started = time.monotonic()
    if (
        input(f"Type {challenge} to continue. Enter cancels: ") != challenge
        or time.monotonic() - started > 180
    ):
        raise Cancelled
    with lock():
        folder = inside(HOME, "jobs/" + time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(5))
        private_folder(folder)
        print("Target job folder:", folder, flush=True)
        profiles.write(folder / "review.json", json.dumps(details, indent=2).encode())
        audit(folder, action, "started")
        try:
            yield folder
        except BaseException:
            audit(folder, action, "incomplete - inspect the target before any retry")
            raise
        state = "finished"
        if action == "library" and (folder / "progress.json").is_file():
            if json.loads((folder / "progress.json").read_bytes()).get("skipped"):
                state = "finished with skips"
        audit(folder, action, state)
        print(state.capitalize() + ". Job", folder.name)


def history():
    root = inside(HOME, "jobs")
    for path in sorted(root.glob("*/status.json"), reverse=True)[:20]:
        path = inside(HOME, path.relative_to(HOME))
        if path.stat().st_size < 1024:
            entry = json.loads(path.read_bytes())
            print(clean(path.parent.name), json.dumps(entry))
    print("A job left in 'started' may have lost its connection. Never retry without checking.")


def registry(values=None, *, preview=False, parent=None, expected=None):
    if not WIN:
        raise ValueError("Registry presets require Windows")
    from studio_control import REGISTRY
    from mod_steps import RISK

    values = values or choose_ordered(
        "Registry presets for this SSH account and PC",
        list(REGISTRY),
        lambda name: name + ("  [risk]" if name in RISK else ""),
    )
    if not all(v in REGISTRY for v in values):
        raise ValueError("Unknown registry preset")
    if any(key not in ("GameMode", "RebarCheck") for key in values):
        require_admin()
    tool = catalog.ROOT / "Apply-RegistryMods.ps1"
    fingerprint = file_hash(tool)
    cmd = [
        catalog.pwsh_exe(),
        "-NoProfile",
        "-NonInteractive",
        "-File",
        tool,
        "-Only",
        ",".join(values),
    ]
    risky = bool(set(values).intersection(RISK))
    if risky:
        cmd.append("-RiskyConfirmed")
    if parent is not None:
        if expected!=fingerprint:
            raise ValueError("Registry script changed")
        if risky and input("Type RISK "+values[0]+" to apply this preset: ")!="RISK "+values[0]:
            raise Cancelled
        run(cmd+["-LogFile",parent/("registry-"+values[0]+".log")])
        return
    run(cmd + ["-WhatIf"])
    if preview:
        return fingerprint
    with approved(
        "registry",
        {"presets": values, "risky": risky, "backup": "Target user local app data / NVUNLOCKwVENTOY / Backups / Registry"},
        confirm="RISK" if risky else "APPLY",
    ) as folder:
        if file_hash(tool) != fingerprint:
            raise ValueError("Registry script changed")
        run(cmd + ["-LogFile", folder / "registry.log"])


def scripts():
    root = inside(HOME, "scripts")
    ext = ".ps1" if WIN else ".sh"
    choices = sorted(
        p.name
        for p in root.glob("*" + ext)
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", p.name) and p.is_file()
    )
    if not choices:
        raise ValueError(
            f"Place reviewed {ext} scripts on the target in {root}. No upload or download occurs."
        )
    name = pick("Scripts already on this PC", choices)
    source = inside(HOME, "scripts/" + name)
    digest = file_hash(source, 2**20)
    print("Review the script on the target. It runs with the SSH account's permissions.")
    for line in source.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        print(" |", clean(line))
    with approved("script", {"file": str(source), "sha256": digest}, confirm="RUN"):
        if file_hash(inside(HOME, "scripts/" + name), 2**20) != digest:
            raise ValueError("Script changed")
        args = [catalog.pwsh_exe(), "-NoProfile", "-File"] if WIN else ["/bin/bash", "--"]
        run([*args, source], cwd=root)


def mod_plan(folder, files):
    folder = Path(folder)
    if not folder.is_absolute() or not folder.is_dir() or folder.resolve() == Path(folder.anchor):
        raise ValueError("Choose an existing application configuration directory")
    result = {}
    for name, content in files.items():
        if name not in (
            "mpv.conf",
            "MangoHud.conf",
            "game-override.cfg",
            "dxvk.conf",
            "vkBasalt.conf",
            "launch-options.txt",
        ):
            raise ValueError("Unknown output file")
        path = inside(folder, name)
        old = None
        if path.exists():
            if not path.is_file() or path.stat().st_size > 1024**2:
                raise ValueError("Unexpected application file")
            old = path.read_bytes()
        result[name] = (old, content.encode("utf8"))
    return result


def install_mods(folder, plan, backup):
    paths = {name: inside(folder, name) for name in plan}
    for name, (old, _) in plan.items():
        if old is not None:
            profiles.write(backup / name, old)
    profiles.write(
        backup / "files.json",
        json.dumps(
            {
                k: {"new": old is None, "installed": hashlib.sha256(new).hexdigest()}
                for k, (old, new) in plan.items()
            }
        ).encode(),
    )
    changed = []
    try:
        for name, (old, new) in plan.items():
            path = inside(folder, name)
            if (path.read_bytes() if path.exists() else None) != old:
                raise ValueError("Application file changed during review")
            if new != old:
                changed.append(name)
                profiles.write(path, new)
    except Exception:
        for name in reversed(changed):
            old, new = plan[name]
            path = paths[name]
            if path.is_file() and path.read_bytes() == new:
                if old is None:
                    path.unlink()
                else:
                    profiles.write(path, old)
        raise


def mods():
    import gpu_mods

    cards = catalog.detect()
    model = pick("Select a GPU", cards, lambda row: " | ".join(row))
    vendor, generation = gpu_mods.identify(model[2])
    if generation == "Unknown":
        vendor = pick("Manufacturer", gpu_mods.GENERATIONS)
        generation = pick("Architecture", gpu_mods.GENERATIONS[vendor])
    rows = [row for row in gpu_mods.catalog(vendor, generation, SYSTEM) if not row["blocked"]]
    selected = choose_ordered(
        "Application settings", rows, lambda r: r["group"] + " / " + r["label"]
    )
    result = gpu_mods.plan(vendor, generation, SYSTEM, ",".join(r["key"] for r in selected))
    print(json.dumps(result, indent=2))
    print(
        "Files with these names will be replaced after backup. Launch options still need an application launcher."
    )
    raw = input("Absolute configuration folder on this PC (Enter cancels): ").strip()
    if not raw:
        raise Cancelled
    folder = Path(raw).expanduser()
    if WIN and str(folder).startswith("\\\\"):
        raise ValueError("Select a local folder")
    plan = mod_plan(folder, result["files"])
    with approved(
        "mods",
        {
            "target": str(folder.resolve()),
            "order": result["order"],
            "replace": [k for k, (old, _) in plan.items() if old is not None],
        },
        confirm="INSTALL",
    ) as job:
        install_mods(folder, plan, job)


def dispatch(action,selection=None,mode="fill"):
    if action == "inventory":
        print(json.dumps(catalog.detect(), indent=2))
        import headless_media

        headless_media.inventory()
    elif action == "diagnose":
        if WIN:
            from host_diagnostics import probe

            verdict, cards = probe()
            print(json.dumps({"verdict": verdict, "gpus": cards}, indent=2))
        else:
            print(json.dumps(catalog.detect(), indent=2))
    elif action == "partition":
        import headless_media

        headless_media.menu()
    elif action == "bios":
        import headless_bios

        headless_bios.menu()
    elif action == "registry":
        registry()
    elif action == "mods":
        mods()
    elif action == "scripts":
        scripts()
    elif action=="install":
        import library_install
        library_install.menu(selection,mode)
    elif action == "library":
        import mod_library

        query = input("Search by GPU, program, OS or ID: ")
        rows = mod_library.matches(query)
        print(mod_library.NOTICE)
        print(
            json.dumps(
                pick(
                    "External references",
                    rows,
                    lambda row: " / ".join(row[k] for k in ("id", "title", "scope", "risk")),
                ),
                indent=2,
            )
        )
    elif action == "history":
        history()
    else:
        raise ValueError("Unsupported operation")


def main(action=None,selection=None,mode="fill"):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError(
            "Open a terminal or connect with remote-manage. Piped confirmations are disabled."
        )
    while True:
        print(f"\nNVUNLOCK   {clean(socket.gethostname())}   {SYSTEM}   {clean(Path.home().name)}")
        try:
            available = [a for a in ACTIONS if WIN or a != "registry"]
            selected = action or pick("Target maintenance", available)
            try:
                dispatch(selected,selection,mode)
            except Cancelled:
                print("Cancelled")
                if action:
                    return 2
        except (EOFError, Cancelled):
            return 0 if not action else 2
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, KeyError) as exc:
            print("Stopped:", clean(exc))
            if action:
                return 1
        if action:
            return 0
