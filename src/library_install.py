"""Interactive target-side installation. Input consists solely of bundled recipe IDs."""

import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

import catalog
import gpu_mods
import headless as op
import library_plan as plans
import mod_library


def executable(name):
    path = shutil.which(name)
    if not path:
        raise ValueError(f"{name} is unavailable to this account on the target")
    return path


def apt_command(value, simulate):
    cmd = ["/usr/bin/apt-get", "--no-remove", "--no-upgrade", "--no-install-recommends"]
    if simulate:
        cmd += ["--simulate"]
    elif os.geteuid() != 0:
        cmd = [executable("sudo"), "--", *cmd]
    return [*cmd, "install", value]


def winget(action, value):
    return [
        executable("winget.exe"),
        action,
        "--id",
        value,
        "--source",
        "winget",
        "--exact",
        *(["--no-upgrade", "--silent"] if action == "install" else []),
    ]


def preflight(step):
    method, value = step["method"], step["value"]
    if method == "winget":
        op.run(winget("show", value))
    elif method == "apt":
        # Do not implicitly upgrade other installed components during a mod install.
        try:
            report = subprocess.check_output(
                apt_command(value, True), env={**os.environ, "LC_ALL": "C"}, text=True, timeout=90
            )
        except subprocess.CalledProcessError as exc:
            raise ValueError(
                "APT cannot prepare "
                + value
                + ". Check configured sources or select the profile alone."
            ) from exc
        print(report)
        if any(
            line.startswith("Remv ") or (line.startswith("Inst ") and " [" in line.split(" (")[0])
            for line in report.splitlines()
        ):
            raise ValueError("Review dependency upgrades separately before installing " + value)
    elif method == "flathub":
        op.run([executable("flatpak"), "remote-info", "--user", "flathub", value])
    elif method == "portable":
        if platform.machine().lower() not in ("amd64", "x86_64"):
            raise ValueError("Portable binaries need an x86-64 system")
        if value == "polaris-editor" and not op.WIN:
            print("Use mono PolarisBiosEditor.exe in a graphical Linux session after installation.")
        if value == "amdgpu":
            executable("/usr/bin/dpkg-deb")
        if value == "vkd3d" and sys.version_info < (3, 14):
            raise ValueError("This archive requires Python 3.14 or newer")
    elif method == "python":
        python_exe()
        print(
            "New isolated environment from PyPI. Binary wheels and dependencies can require several GiB."
        )
    elif method == "registry":
        op.require_admin()
        step["script_hash"] = op.registry([value], preview=True)
    elif method not in ("profile", "sdk"):
        raise ValueError("Unsupported method")


def python_exe():
    if getattr(sys, "frozen", False):
        return executable("python.exe")
    return sys.executable


def python_package(value, job):
    folder = op.inside(job, "python-" + value)
    if folder.exists():
        raise FileExistsError(folder)
    if shutil.disk_usage(job).free < 4 * 1024**3:
        raise ValueError("Keep at least 4 GiB free before preparing a Python environment")
    op.run([python_exe(), "-I", "-m", "venv", folder])
    python = folder / ("Scripts/python.exe" if op.WIN else "bin/python")
    base = [python, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check"]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PIP_")}
    env["PIP_CONFIG_FILE"] = os.devnull
    op.run(
        [
            *base,
            "install",
            "--index-url",
            "https://pypi.org/simple",
            "--only-binary=:all:",
            "--no-cache-dir",
            "--report",
            folder / "installed.json",
            value,
        ],
        env=env,
    )
    op.run([*base, "check"], env=env)
    print("Python environment:", folder)
    return str(folder)


def execute(step, job):
    method, value = step["method"], step["value"]
    if method == "winget":
        if subprocess.run(winget("list", value)).returncode != 0:
            op.run(winget("install", value))
            op.run(winget("list", value))
    elif method == "apt":
        preflight(step)
        op.run(apt_command(value, False))
        status = subprocess.check_output(
            ["/usr/bin/dpkg-query", "-W", "-f=" + chr(36) + "{Status}", value], text=True
        )
        if not status.endswith(" ok installed"):
            raise ValueError("Package not installed: " + value)
    elif method == "flathub":
        tool = executable("flatpak")
        if subprocess.run([tool, "info", "--user", value]).returncode:
            op.run([tool, "install", "--user", "flathub", value])
        op.run([tool, "info", "--user", value])
    elif method == "python":
        return python_package(value, job)
    elif method in ("portable", "sdk"):
        import library_portable

        return library_portable.install(method, value)
    elif method == "registry":
        op.registry([value], parent=job, expected=step["script_hash"])
    else:
        raise ValueError("Unrecognized component")
    return value


def merge(old, new, name):
    if not old or name == "launch-options.txt":
        return new
    text = old.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in text else "\n"

    def field(line):
        return line.partition("=")[0].strip().lower()

    fields = {field(line) for line in new.decode().splitlines()}
    kept = []
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.lstrip().startswith("["):
            break
        if field(line) not in fields:
            kept.append(line)
    else:
        index = len(lines)
    prefix = "".join(kept)
    if prefix and not prefix.endswith(("\n", "\r")):
        prefix += newline
    content = prefix + new.decode().replace("\n", newline) + "".join(lines[index:])
    return content.encode("utf-8-sig" if old.startswith(b"\xef\xbb\xbf") else "utf-8")


def target():
    card = op.pick("Target adapter", catalog.detect(), lambda c: " | ".join(c))
    device = card[0]
    vendor = (
        "AMD" if device.startswith("1002:") else "Intel" if device.startswith("8086:") else "NVIDIA"
    )
    detected, generation = gpu_mods.identify(card[2])
    if vendor != detected or generation == "Unknown":
        generation = op.pick("Confirm architecture for " + vendor, gpu_mods.GENERATIONS[vendor])
    return card, vendor, generation


def menu(selection=None, mode="fill"):
    card, vendor, generation = target()
    if selection is None:
        query = input("Filter library by name or ID (Enter shows all available): ")
        items = [r for r in mod_library.matches(query, vendor) if op.SYSTEM in r["install"]]
        if not items:
            raise ValueError("No matching installation for this system")
        ordered = op.choose_ordered(
            "Select components in priority order",
            items,
            lambda r: " | ".join([r["id"], r["title"], r["scope"], *r["install"][op.SYSTEM]]),
        )
        selection = ",".join(r["id"] for r in ordered)
        mode = op.pick("Priority", plans.MODES)
    result = plans.plan(selection, op.SYSTEM, vendor, generation, mode)
    print(mod_library.NOTICE)
    for token in result["order"]:
        key = token.partition(":")[0]
        guide = mod_library.GUIDES.get(key)
        if guide:
            print(key, guide)
    print(json.dumps(result, indent=2))
    if not result["steps"]:
        raise ValueError("No applicable components")
    print(
        "Packages run in the displayed order. Merged profile files are committed last. "
        "Package installations are not rolled back if another component fails."
    )
    result["adapter"] = card
    file_plan = {}
    if result["files"]:
        print(
            "Existing settings outside the selected keys are preserved. launch-options.txt is replaced after backup."
        )
        raw = input("Absolute application profile folder on this target (Enter cancels): ").strip()
        if not raw:
            raise op.Cancelled
        folder = Path(raw).expanduser()
        if op.WIN and str(folder).startswith("\\\\"):
            raise ValueError("Select a local profile directory")
        file_plan = {
            name: (old, merge(old, new, name))
            for name, (old, new) in op.mod_plan(folder, result["files"]).items()
        }
        result["folder"] = str(folder.resolve())
    for step in result["steps"]:
        preflight(step)
    with op.approved("library", result, confirm="INSTALL") as job:
        completed = []

        def record(current):
            op.profiles.write(
                job / "progress.json",
                json.dumps(dict(completed=completed, current=current), indent=2).encode(),
            )

        for step in result["steps"]:
            if step["method"] == "profile":
                continue
            if card not in catalog.detect():
                raise ValueError("Target adapter changed")
            record(step)
            print("Installing", step["id"], step["value"], flush=True)
            completed.append({"id": step["id"], "installed": execute(step, job)})
            record(None)
        if file_plan:
            if card not in catalog.detect() or str(folder.resolve()) != result["folder"]:
                raise ValueError("Target changed")
            record("Application profiles")
            op.install_mods(folder, file_plan, job)
            completed.append({"files": list(file_plan)})
            record(None)
        print(json.dumps(completed, indent=2))
