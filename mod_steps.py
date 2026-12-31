"""Ordered Windows operations and portable configuration overlays.

Profiles contain data, never shell commands, executable paths or source directories.
"""
import hashlib
import json
import re
from pathlib import Path

# Keep the order of individual values aligned with Get-Mods in Apply-RegistryMods.ps1.
REG = {
    "reg_rtd3": ("Rtd3", ["EnableRuntimePowerManagement"]),
    "reg_game_mode": ("GameMode", ["AllowAutoGameMode", "AutoGameModeEnabled"]),
    "reg_hags": ("Hags", ["HwSchMode"]),
    "reg_mmcss_cpu_affinity": ("Mmcss", ["SystemResponsiveness", "Scheduling Category", "Priority", "Affinity"]),
    "reg_cpu_priority": ("CpuPriority", ["Win32PrioritySeparation"]),
    "reg_rebar_profile": ("RebarCheck", ["Testing ReBAR"]),
    "reg_power_throttling_off": ("PowerThrottling", ["PowerThrottlingOff"]),
    "reg_nvidia_sharpen_legacy": ("Sharpen", ["FTS/EnableGR535", "Parameters/FTS/EnableGR535"]),
    "reg_cache_large_system": ("CacheRisky", ["LargeSystemCache", "DisablePagingExecutive"]),
    "reg_tdr_delay": ("Tdr", ["TdrDelay"]),
    "reg_mpo_off": ("Mpo", ["OverlayTestMode"]),
}
RISK = {"CacheRisky", "Tdr", "Mpo"}
EXT = {".ini", ".cfg", ".conf", ".txt", ".toml", ".json", ".yaml", ".yml"}
# Common subset of LaptopPerformancePlus/Performance.ps1. No full script invocation.
PERF = {"GameMode", "Hags", "Mmcss", "CpuPriority"}


def operations():
    out = {}
    for key, (preset, names) in REG.items():
        for n, name in enumerate(names, 1):
            token = preset + (f".{n}" if len(names) > 1 else "")
            out[token] = (key, token, name)
    for token, row in list(out.items()):
        if token.split(".")[0] in PERF and token != "Mmcss.2" and token not in ("Mmcss.3", "Mmcss.4"):
            out["Performance." + token] = row
    return out


OPS = operations()


def valid_path(name):
    if not isinstance(name, str) or len(name) > 144 or Path(name).suffix.lower() not in EXT:
        raise ValueError("Only relative text configurations allowed.")
    parts = name.split("/")
    if len(parts) > 8 or any(
            not re.fullmatch(r"[\w-][\w .-]{0,75}", x) or x.endswith((" ", "."))
            or re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", x.split(".")[0])
            for x in parts):
        raise ValueError("Invalid file name for a mod profile.")
    return name


def load_layer(folder, paths):
    files = {}
    for path in paths:
        from profiles import safe
        name = valid_path(Path(path).relative_to(folder).as_posix())
        src = safe(Path(folder), name)
        if src.stat().st_size > 65536:
            raise ValueError("Configuration file over 64 KiB.")
        files[name] = src.read_bytes().decode("utf-8")
    return {"name": Path(folder).name, "files": files, "skip": []}


def validate(raw=None):
    if raw is None:
        raw = {}
    allowed = {"order", "skip", "mode", "layers", "packages", "other"}
    if not isinstance(raw, dict) or set(raw) - allowed:
        raise ValueError("Invalid mod plan")
    order = raw.get("order", [])
    skip = raw.get("skip", [k for k in OPS if k.startswith("Performance.")])
    for entries in (order, skip):
        if (type(entries) is not list or not all(isinstance(x, str) and x in OPS for x in entries)
                or len(set(entries)) != len(entries)):
            raise ValueError("Unknown or double mod step")
    if "Rtd3" in skip:
        raise ValueError("Configure RTD3 in the associated mod.")
    mode = raw.get("mode", "fill")
    other = raw.get("other", False)
    if mode not in ("fill", "chain") or type(other) is not bool:
        raise ValueError("Invalid execution mode")
    packages = raw.get("packages", {})
    if not isinstance(packages, dict) or any(
            not re.fullmatch("[a-z0-9_-]{1,45}", k) or v not in ("usb", "copy", "setup")
            for k, v in packages.items()):
        raise ValueError("Invalid Package Action")
    layers = raw.get("layers", [])
    if not isinstance(layers, list) or len(layers) > 20 or len(json.dumps(layers, ensure_ascii=False).encode()) > 65536:
        raise ValueError("Maximum 20 file groups and 64 KiB configuration data per profile.")
    for layer in layers:
        if (not isinstance(layer, dict) or set(layer) != {"name", "files", "skip"}
                or not isinstance(layer["name"], str) or not re.fullmatch(r"[\w .()+-]{1,80}", layer["name"])
                or not isinstance(layer["files"], dict) or not layer["files"]
                or not isinstance(layer["skip"], list)
                or any(not isinstance(x, str) or x not in layer["files"] for x in layer["skip"])):
            raise ValueError("Incorrect mod file group")
        seen = set()
        for path, text in layer["files"].items():
            key = valid_path(path).casefold()
            if key in seen or not isinstance(text, str) or "\0" in text:
                raise ValueError("Duplicate path or invalid text format")
            seen.add(key)
    return dict(order=order + [k for k in OPS if k not in order], skip=list(skip),
                mode=mode, other=other, layers=layers, packages=dict(packages))


def resolve(rows, mode):
    """First owner fills each slot. In chain mode preserve repeated steps and last value."""
    selected, notes, owners = [], [], {}
    for source, slot, value in rows:
        key = slot.casefold()
        if key in owners:
            prior, previous = owners[key]
            why = "identical" if value == previous else "different"
            if mode == "fill":
                notes.append(f"{source} · {slot} Skipped ({why}, Already through {prior})")
                continue
            notes.append(f"{source} · {slot} after {prior} ({why}, last value applies)")
        owners[key] = (source, value)
        selected.append((source, slot, value))
    return selected, notes


def registry(state, options=None):
    opts = validate(options)
    rows = [(step, OPS[step][1], OPS[step][2]) for step in opts["order"]
            if step not in opts["skip"] and state["enabled"].get(OPS[step][0])]
    return resolve(rows, opts["mode"])


def tokens(state, options=None):
    return [slot for _, slot, _ in registry(state, options)[0]]


def overlay(options):
    opts = validate(options)
    steps, notes = resolve(((f"{n}. {layer['name']}", path, value)
                            for n, layer in enumerate(opts["layers"], 1)
                            for path, value in layer["files"].items() if path not in layer["skip"]), opts["mode"])
    files = {}
    names = {}
    for source, path, value in steps:
        name = names.setdefault(path.casefold(), path)
        files[name] = value.encode("utf8")
    for path in names:
        if any(parent.as_posix() in names for parent in Path(path).parents):
            raise ValueError("File and folders have the same name.")
    digest = hashlib.sha256(json.dumps(
        {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}, sort_keys=True
    ).encode()).hexdigest()[:16]
    base = "GPU-Tools/ModConfig/" + digest
    return {base + "/" + k: v for k, v in files.items()}, steps, notes


def describe(state, options):
    opts = validate(options)
    registry_rows, reg_notes = registry(state, opts)
    files, file_rows, file_notes = overlay(opts)
    lines = ["Order · " + ("Fill missing files. The first matching file takes precedence." if opts["mode"] == "fill" else
             "One after the other · Subsequent values may cancel previous changes"),
             "Windows · only at the conscious start on the target PC"]
    lines.extend(f"{i}. {source}   ·   {value}" for i, (source, _, value) in enumerate(registry_rows, 1))
    if not registry_rows:
        lines.append("No registry values selected.")
    if files:
        lines.append("Portable configuration · Final status on the stick")
        lines.extend(f"{source} → {name}" for source, name, _ in file_rows)
        lines.append("Folder  " + next(iter(files)).rsplit("/", 1)[0])
    return "\n".join(lines + reg_notes + file_notes)
