"""Install package on this PC: Installer on stick/Find locally."""
import os, subprocess, sys
from pathlib import Path

EXTS = (".exe", ".msi", ".deb", ".AppImage", ".zip", ".7z")

def find_installer(key, oscode, roots):
    """GPU-Tools/<OS>/<key>/... First, then downloads/<key>."""
    candidates = []
    for root in roots:
        root = Path(root)
        for base in (root / "GPU-Tools" / oscode / key,
                     root / "Downloads" / key,
                     root / "GPU-Tools" / key):
            if base.is_dir():
                candidates += [p for p in base.rglob("*")
                               if p.is_file() and p.suffix in EXTS]
    if not candidates:
        return None
    # Setup/Prefer installer, then largest file
    candidates.sort(key=lambda p: ("setup" in p.name.lower()
                                   or "install" in p.name.lower(),
                                   p.stat().st_size), reverse=True)
    return candidates[0]

def launch(path):
    path = Path(path)
    if sys.platform == "win32":
        os.startfile(str(path))  # noqa: S606 - User has confirmed
    elif path.suffix == ".deb":
        subprocess.Popen(["xdg-open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])
    return path
