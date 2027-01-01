"""Build the Windows installer from the tested runtime files in dist/.

First run build-exe.ps1 -NoPause on Windows. Supply the verified bare
SharedSetup engine, its license bundle and a fresh output directory:
  python tools/pack_installer.py ENGINE.exe SharedSetup-Licenses.txt OUT
The embedded application and installer have separate stdio MCP servers.
Smoke checks never install software or write to a drive.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
APP = "NVUNLOCKwVENTOY"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]["version"]
ENGINE_SHA256 = "420b94e7f6e7b6cc375b1f53335b1eb13a5089c3cebd5cb325bd35d1d285cd9b"
PROFILE = {
    "Id": "nvunlockwventoy",
    "Name": APP,
    "Version": VERSION,
    "Folder": APP,
    "Entry": APP + ".exe",
    "Licenses": ["LICENSE", "NOTICES.txt"],
    "Preserve": ["Profiles", "Backups", "BIOS-Library", "Downloads"],
    "AllowMove": False,
    "BuildRevision": 1,
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def call(command, folder, stdin=b"", **env):
    report = folder / "report.txt"
    result = subprocess.run(
        [str(f) for f in command],
        input=stdin,
        cwd=folder,
        env=dict(os.environ, SHAREDSETUP_REPORT=str(report), **env),
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=180,
    )
    if result.returncode:
        detail = report.read_text("utf8") if report.exists() else ""
        raise RuntimeError(f"{command[0]} failed. {detail} {result.stderr[:500]!r}")
    return result.stdout


def check_mcp(command, folder, setup):
    name = "setup_plan" if setup else "capabilities"
    requests = [
        (
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "installer-smoke", "version": "1"},
            },
        ),
        ("tools/list", {}),
        ("tools/call", {"name": name, "arguments": {}}),
    ]
    wire = b"".join(
        (json.dumps(dict(jsonrpc="2.0", id=i, method=method, params=params)) + "\n").encode()
        for i, (method, params) in enumerate(requests, start=1)
    )
    env = {} if setup else {"LOCALAPPDATA": str(folder / "appdata")}
    replies = [json.loads(line) for line in call(command, folder, wire, **env).splitlines()]
    check([x["id"] for x in replies] == [1, 2, 3], "Invalid MCP reply order")
    server, listing, answer = [x["result"] for x in replies]
    names = {x["name"] for x in listing["tools"]}
    check(not answer.get("isError"), str(answer["content"][0]["text"])[:300])
    if setup:
        check({"setup_plan", "setup_install", "setup_update"} <= names, "Setup actions missing")
        check(APP in answer["content"][0]["text"], "Wrong application plan")
    else:
        check(server["serverInfo"]["version"] == VERSION, "Stale app runtime")
        check({"capabilities", "studio_usb"} <= names, "Missing app tools")
        check(json.loads(answer["content"][0]["text"])["version"] == VERSION, "Bad version")
    print(command[-1], "verified", len(names), "tools and", name)


def build(engine, licenses, out, update_target=None):
    check(sha(engine) == ENGINE_SHA256, "Unexpected SharedSetup engine")
    check(licenses.is_file() and licenses.stat().st_size > 0, "Missing license bundle")
    out.mkdir(exist_ok=True, parents=True)
    target = out / f"{APP}-{VERSION}-x64.exe"
    check(not target.exists(), "Use a clean output folder")
    with tempfile.TemporaryDirectory(prefix="nv-pack-", dir=out) as stage:
        work = Path(stage)
        catalog = json.loads(call([engine, "--package-dependencies"], work))
        check(catalog["repository"] == "oktay-du/SharedSetup", "Invalid package catalog")
        contract = catalog["apps"][PROFILE["Id"]]
        check(
            contract["Entry"] == PROFILE["Entry"] and contract["Repository"] == APP,
            "Unknown application profile",
        )
        payload = work / "payload"
        payload.mkdir()
        for name in [
            "NVUNLOCKwVENTOY.exe",
            "nvunlock-cli.exe",
            "gpu_bench.py",
            "nvunlock.ps1",
            "LICENSE",
        ]:
            shutil.copyfile(DIST / name, payload / name)
        launcher = ROOT / "NVUNLOCK-USB.ps1"
        shutil.copyfile(launcher, payload / launcher.name)
        notices = payload / "NOTICES.txt"
        notices.write_bytes(
            b"\n\n".join(
                path.name.encode() + b"\n" + path.read_bytes()
                for path in [ROOT / "THIRD-PARTY.md", DIST / "PYTHON-LICENSE.txt", licenses]
            )
        )
        for name in [contract["Entry"], contract["Cli"], *contract["RequiredFiles"]]:
            check((payload / name).is_file(), f"Missing SharedSetup dependency: {name}")
        profile = work / "profile.json"
        profile.write_text(json.dumps(PROFILE, indent=2), encoding="utf8")
        package = work / target.name
        call([engine, "--pack", profile, payload, package], work)
        info = work / "info.json"
        call([package, "--info", info], work)
        manifest = json.loads(info.read_bytes())
        lock = json.loads(Path(str(package) + ".lock.json").read_bytes())
        check(lock["installerDigest"].lower() == sha(package), "Installer digest mismatch")
        check(lock["setupDigest"].lower() == ENGINE_SHA256, "Engine digest mismatch")
        check(manifest["App"]["Id"] == PROFILE["Id"], "App ID mismatch")
        check(manifest["App"]["Version"] == VERSION, "App version mismatch")
        check(manifest["App"]["Entry"] == PROFILE["Entry"], "Missing desktop launcher")
        files = {p.name: sha(p) for p in payload.iterdir()}
        check(files == {k: v.lower() for k, v in manifest["Files"].items()}, "Inventory mismatch")
        with zipfile.ZipFile(package) as archive:
            check(set(archive.namelist()) == set(files) | {".sharedsetup"}, "Extra payload")
            for name, required in files.items():
                with archive.open(name) as stream:
                    check(hashlib.file_digest(stream, "sha256").hexdigest() == required, name)
        call(
            [
                package,
                "--plan",
                "update" if update_target else "install",
                update_target or work / "dry-run",
                "--no-links",
                "--no-path",
                "--no-network",
            ],
            work,
        )
        check(not (work / "dry-run").exists(), "Unexpected install during plan")
        check_mcp([package, "--setup-mcp"], work, True)
        cli = payload / contract["Cli"]
        check_mcp([cli, contract["Mcp"]], work, False)
        args = {"LOCALAPPDATA": str(work / "appdata")}
        check(len(json.loads(call([cli, contract["Check"]], work, **args))) > 0, "Empty CLI list")
        usb = call([cli, "usb", "--help"], work, **args)
        check(b"new" in usb and b"update" in usb, "Missing USB actions")
        check(b"mcpServers" in call([cli, "mcp-config"], work, **args), "Missing MCP configuration")
        for src in (notices, launcher):
            dest = out / src.name
            if dest.exists():
                check(sha(src) == sha(dest), "Use a clean output directory")
            else:
                shutil.copyfile(src, dest)
        package.rename(target)
        print(target.name, sha(target))
        print(cli.name, files[cli.name])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("engine", "licenses", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--plan-update", type=Path, help="Validate an update plan for an existing installation instead of a fresh install")
    opts = parser.parse_args()
    build(opts.engine.resolve(), opts.licenses.resolve(), opts.out.resolve(),
          opts.plan_update.resolve(strict=True) if opts.plan_update else None)
