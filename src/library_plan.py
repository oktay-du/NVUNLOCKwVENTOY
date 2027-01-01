"""Build a deterministic, non-executable description for Studio, SSH, CLI and MCP."""

import re

import gpu_mods
from library_recipes import ASSETS, EXCLUSIVE, HEADERS, RECIPES
from library_steps import WORK, systems

SYSTEMS = ("Windows", "Linux")
MODES = ("fill", "chain")
GENERATIONS = {
    "amd-001": ("RDNA1", "RDNA2", "RDNA3", "RDNA3.5", "RDNA4"),
    "amd-003": ("RDNA1", "RDNA2", "RDNA3", "RDNA3.5"),
    "amd-005": ("RDNA1",),
    "amd-012": ("Polaris",),
    "amd-013": ("Polaris",),
    "nv-013": ("Kepler",),
    "nv-014": ("Maxwell",),
    "amd-002": ("RDNA1",),
    "amd-004": ("RDNA1",),
    "amd-014": ("Polaris",),
    **{key: ("Polaris",) for key in ("amd-008", "amd-009", "bios-001", "bios-002", "bios-003")},
    "bios-004": ("GCN2",),
    **{
        key: ("Turing", "Ampere", "Ada", "Blackwell")
        for key in ("bios-006", "bios-007", "bios-008")
    },
    "intel-001": ("Xe-HPG", "Xe2"),
    "intel-009": ("Gen8", "Gen9", "Gen9.5", "Gen11", "Xe-LP", "Xe-HPG", "Xe-LPG", "Xe2"),
    "intel-010": ("Gen6", "Gen7", "Gen7.5"),
    **{key: ("Vega", "RDNA2", "RDNA3", "RDNA3.5") for key in ("amd-079", "amd-080", "amd-082")},
    **{
        key: ("Vega", *gpu_mods.AMD_MODERN, "CDNA1", "CDNA2", "CDNA3", "CDNA4")
        for key in (
            "amd-122",
            "amd-125",
            "amd-126",
            "amd-127",
            "amd-136",
            "amd-164",
            "amd-165",
            "amd-166",
            "amd-167",
        )
    },
}


def category(method):
    return method if method in ("profile", "registry") else "package"


def options(key):
    return {
        system: [f"{method}/{value}" for method, value in steps]
        for system, steps in RECIPES.get(key, {}).items()
    }


def parse(selection):
    if not isinstance(selection, str) or not 1 <= len(selection) <= 1024:
        raise ValueError("Select 1 to 40 entries")
    entries = selection.split(",")
    if len(entries) > 40 or len(set(entries)) != len(entries):
        raise ValueError("Duplicate entry or more than 40 selections")
    for token in entries:
        if not re.fullmatch("[a-z][a-z0-9-]*(?::(?:package|profile|registry|steps))?", token):
            raise ValueError("Invalid installation ID")
        key, _, part = token.partition(":")
        if key in gpu_mods.MODS and not part:
            continue
        if key in WORK and part in ("", "steps"):
            continue
        if key not in RECIPES or (
            part
            and not any(category(m) == part for steps in RECIPES[key].values() for m, _ in steps)
        ):
            raise ValueError("No installation recipe for " + token)
    return entries


def asset(system, name):
    from payloads import pin

    spec = ASSETS.get((system, name)) or pin(name, system[0], False)
    if not spec or not re.fullmatch("sha256:[a-f0-9]{64}", spec["digest"]):
        raise ValueError("Missing package fingerprint")
    return spec


def plan(selection, system, vendor, generation="Unknown", mode="fill"):
    import mod_library

    if system not in SYSTEMS or vendor not in mod_library.VENDORS or mode not in MODES:
        raise ValueError("Select Windows or Linux, GPU vendor and priority mode")
    choices = parse(selection)
    refs = {r["id"]: r for r in mod_library.entries()}
    presets = {r["key"]: r for r in gpu_mods.catalog(vendor, generation, system)}
    steps = []
    owners = {}
    controllers = {}
    skipped = []
    profiles = []

    def skip(key, why):
        skipped.append({"id": key, "reason": why})

    for token in choices:
        key, _, part = token.partition(":")
        ref = refs.get(key)
        if ref:
            if vendor != ref["vendor"]:
                skip(token, "Requires " + ref["vendor"])
                continue
            supported = GENERATIONS.get(key)
            if supported and generation not in supported:
                skip(token, "Requires one of " + ", ".join(supported))
                continue
            actions = [
                (m, v)
                for m, v in RECIPES.get(key, {}).get(system, [])
                if not part or category(m) == part
            ]
            if key in WORK and part in ("", "steps") and system in systems(ref):
                actions.append(("workflow", key))
        else:
            actions = [("profile", key)]
        if not actions:
            skip(token, "No matching components on " + system)
        for method, value in actions:
            if method == "profile" and presets[value]["blocked"]:
                skip(token, value + " / " + presets[value]["blocked"])
                continue
            group = EXCLUSIVE.get(value)
            if (method, value) in owners:
                skip(token, value + " already provided by " + owners[method, value])
                continue
            if group and group in controllers:
                skip(token, group + " reserved by " + controllers[group])
                continue
            if group:
                controllers[group] = token
            owners[method, value] = token
            step = dict(
                id=token,
                method=method,
                value=value,
                title=ref["title"] if ref else presets[key]["label"],
                risk=ref["risk"] if ref else "profile",
            )
            if method == "workflow":
                work = WORK[key]
                step.update(action=work["action"], manual=work["manual"], guide=work["guide"])
            if method == "python":
                step["source"] = (
                    "https://download.pytorch.org/whl/xpu"
                    if value == "torch-xpu"
                    else "https://pypi.org/simple"
                )
            if method == "profile":
                profiles.append(value)
            elif method == "portable":
                package = asset(system, value)
                step.update(
                    source=package["repo"],
                    version=package["tag"],
                    sha256=package["digest"][7:],
                    bytes=package["size"],
                )
            elif method == "sdk":
                repo, commit, files = HEADERS[value]
                step.update(source=repo, version=commit, bytes=sum(f[1] for f in files))
            steps.append(step)
    result = dict(
        target=dict(system=system, vendor=vendor, generation=generation),
        mode=mode,
        order=choices,
        steps=steps,
        skipped=skipped,
        files={},
        changes=[],
        guides=[],
    )
    if profiles:
        # Render one coherent set of files after package installation. Reversing the
        # priority lets the final owner win without losing independent fields.
        priority = profiles if mode == "fill" else list(reversed(profiles))
        merged = gpu_mods.plan(vendor, generation, system, ",".join(priority))
        changes = {c["key"]: c for c in merged["changes"]}
        result.update(
            files=merged["files"], changes=[changes[k] for k in profiles], guides=merged["guides"]
        )
        for step in steps[:]:
            if step["method"] == "profile" and not changes[step["value"]]["applied"]:
                steps.remove(step)
                skip(
                    step["id"],
                    "All settings covered by "
                    + ", ".join(sorted(set(changes[step["value"]]["skipped"].values()))),
                )
    return result
