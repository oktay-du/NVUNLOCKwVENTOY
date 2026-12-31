"""Named profiles: Save before USB writing, remember standard.

Before USB Writing Select Profile with Names/
And then you save it so that it doesn’t have to choose everything again
Selection is stored as standard and at start/Default values
reloaded.
"""
import json
import re
from pathlib import Path

from catalog import APP_DIR
STANDARD_NAME = "Standard"


def sanitize_name(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", str(name or "")).strip(" .-")
    if not name:
        raise ValueError("Profile name must not be empty")
    return name[:80]


def profiles_dir(base=None):
    return Path(base) / "Profiles" if base else APP_DIR / "Profiles"


def profile_path(name, base=None):
    return profiles_dir(base) / (sanitize_name(name) + ".json")


def _canonical(data):
    d = dict(data or {}); d.pop("profile_name", None)
    return json.dumps(d, ensure_ascii=False, sort_keys=True)

def profile_unchanged(name, data, base=None):
    """True if saved profile is identical (Not stored)."""
    try:
        return _canonical(load_named(name, base)) == _canonical(data)
    except (OSError, ValueError):
        return False

def save_named_if_changed(name, data, base=None):
    """Only save when changed (path, changed)."""
    if profile_unchanged(name, data, base):
        return profile_path(name, base), False
    return save_named(name, data, base), True

def delete_profile(name, base=None):
    """Remove profile (Right-click in the profile list)."""
    path = profile_path(name, base)
    if sanitize_name(name) == STANDARD_NAME:
        (profiles_dir(base) / "standard.txt").unlink(missing_ok=True)
    path.unlink()
    return path

def import_profile(src, name=None, base=None):
    """Import profile JSON; Unchanged is not stored new."""
    src = Path(src)
    data = json.loads(src.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("Profile format: JSON object required")
    name = sanitize_name(name or data.get("profile_name") or src.stem)
    data.pop("profile_name", None)
    path, changed = save_named_if_changed(name, data, base)
    return name, path, changed

def save_named(name, data, base=None):
    """Save profile under name (locally or on stick folder base)."""
    path = profile_path(name, base)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(data)
    payload["profile_name"] = sanitize_name(name)
    from profiles import write
    write(path,json.dumps(payload,ensure_ascii=False,indent=2).encode())
    return path


def load_named(name, base=None):
    path = profile_path(name, base)
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("profile_name", None)
    return data


def list_profiles(base=None):
    folder = profiles_dir(base)
    if not folder.is_dir():
        return []
    return sorted(p.stem for p in folder.glob("*.json"))


def save_standard(data, base=None):
    """Current selection as standard: Standard.json + Pointer file."""
    path = save_named(STANDARD_NAME, data, base)
    (profiles_dir(base) / "standard.txt").write_text(
        STANDARD_NAME, encoding="utf-8")
    return path


def load_standard(base=None):
    """Load standard profile or none (Then, built-in defaults)."""
    try:
        return load_named(STANDARD_NAME, base)
    except (OSError, ValueError):
        return None


def default_profile_name(gpu, letter):
    gpu = re.sub(r"\s+", " ", str(gpu or "")).strip()
    return sanitize_name(f"Standard {gpu} {letter}".strip())

def load_all(base=None):
    """All saved profiles {name: data}; unreadable ones skipped."""
    out = {}
    for name in list_profiles(base):
        try:
            out[name] = load_named(name, base)
        except (OSError, ValueError):
            continue
    return out
