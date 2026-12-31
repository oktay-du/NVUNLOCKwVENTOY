"""Program homepage: Opening Apps and Scripts/start.

Find executable programs and scripts on the USB stick and
This PC (Programs, GPU-Tools, Scripts, Windows-Tools, Downloads,
App folder) and starts it only after confirmation in the UI.
"""
import os, shutil, subprocess, sys
from pathlib import Path

APP_EXTS = (".exe", ".msi", ".appimage", ".deb")
SCRIPT_EXTS = (".ps1", ".bat", ".cmd", ".sh")
SCAN_DIRS = ("Programs", "GPU-Tools", "Scripts", "Windows-Tools",
             "Tools", "Downloads", "LaptopPerformancePlus")
MAX_RESULTS = 400


def pwsh_exe():
    """PowerShell 7 if present, else Windows PowerShell 5.1 fallback."""
    return shutil.which("pwsh") or shutil.which("pwsh.exe") or "powershell.exe"


def scan_programs(roots):
    """[{name,path,kind,root}] kind=App|Script, without duplicates."""
    out, seen = [], set()
    for root in roots or []:
        root = Path(root)
        if not root.is_dir():
            continue
        bases = [root / d for d in SCAN_DIRS if (root / d).is_dir()]
        if not bases:
            bases = [root]
        # App scripts in the root (For example, Fix-PowerShell7.ps1) Also lists.
        for p in sorted(root.glob("*.ps1")):
            key = str(p).lower()
            if p.is_file() and key not in seen and len(out) < MAX_RESULTS:
                seen.add(key)
                out.append({"name": p.name, "path": str(p), "kind": "Script",
                            "root": str(root), "folder": str(p.parent)})
        for base in bases:
            for p in sorted(base.rglob("*")):
                if len(out) >= MAX_RESULTS:
                    return out
                if not p.is_file():
                    continue
                suffix = p.suffix.lower()
                if suffix in APP_EXTS:
                    kind = "App"
                elif suffix in SCRIPT_EXTS:
                    kind = "Script"
                else:
                    continue
                key = str(p).lower()
                if key in seen:
                    continue
                seen.add(key)
                out.append({"name": p.name, "path": str(p), "kind": kind,
                            "root": str(root),
                            "folder": str(p.parent)})
    return out


def launch_command(path):
    """Start command per type/OS, without shell string."""
    p = Path(path)
    suffix = p.suffix.lower()
    if sys.platform == "win32":
        if suffix == ".ps1":
            return [pwsh_exe(), "-NoProfile", "-NoExit", "-ExecutionPolicy",
                    "Bypass", "-File", str(p)]
        if suffix in (".bat", ".cmd"):
            return ["cmd", "/c", str(p)]
        return None  # os.startfile in launch()
    if suffix == ".sh":
        return ["bash", str(p)]
    if suffix == ".ps1":
        return [pwsh_exe(), "-NoProfile", "-NoExit", "-File", str(p)]
    if suffix == ".appimage":
        return [str(p)]
    return ["xdg-open", str(p)]


def launch(path):
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(str(p))
    cmd = launch_command(p)
    if cmd is None:
        os.startfile(str(p))  # Windows App/Installer, user confirmed
    else:
        subprocess.Popen(cmd, cwd=str(p.parent))
    return p


def open_folder(path):
    folder = Path(path)
    if folder.is_file():
        folder = folder.parent
    if sys.platform == "win32":
        os.startfile(str(folder))
    else:
        subprocess.Popen(["xdg-open", str(folder)])
    return folder
