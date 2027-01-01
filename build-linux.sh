#!/bin/sh
set -eu
# Set SHAREDSETUP_COMMIT, optionally SHAREDSETUP_LOCAL_REPO for offline use.
# --check-catalog FILE checks a draft without building.
NV_BUILD_ROOT="$(dirname "$0")" python3 -IB - "$@" <<'PY'
from pathlib import Path
import json, os, re, shutil, subprocess, sys, tempfile, urllib.request

header = """Package: nvunlockwventoy
Version: 0.80.0
Architecture: all
"""
package, version, arch = [line.split(": ", 1)[1] for line in header.splitlines()]
repo = "NVUNLOCKwVENTOY"
app_id = "nvunlockwventoy"
cli = "/usr/bin/nvunlock"
check = "capabilities"
mcp = [cli, "mcp"]
filename = f"{repo}-{version}.deb"



# SharedSetup is the dependency authority. A draft can be inspected but never packaged.
def sharedsetup():
    draft = os.environ.get("SHAREDSETUP_CATALOG_CHECK")
    if sys.argv[1:2] == ["--check-catalog"]:
        if len(sys.argv) != 3:
            raise SystemExit("Usage: --check-catalog PATH")
        draft = sys.argv[2]
    if draft:
        raw = Path(draft).read_bytes()
    else:
        pin = os.environ.get("SHAREDSETUP_COMMIT", "")
        if not re.fullmatch("[0-9a-f]{40}", pin):
            raise SystemExit("Set SHAREDSETUP_COMMIT to a full SharedSetup commit SHA.")
        local = os.environ.get("SHAREDSETUP_LOCAL_REPO")
        if local:
            raw = subprocess.check_output(
                ["git", "--no-replace-objects", "-C", local, "show", pin + ":catalog/debian.json"]
            )
        else:
            url = f"https://raw.githubusercontent.com/oktay-du/SharedSetup/{pin}/catalog/debian.json"
            with urllib.request.urlopen(url, timeout=30) as response:
                if response.geturl() != url:
                    raise SystemExit("Unexpected catalog redirect")
                raw = response.read(262145)
    if len(raw) > 262144:
        raise SystemExit("Oversized catalog")
    catalog = json.loads(raw)
    if catalog["Schema"] != 1 or catalog["Revision"] < 1:
        raise SystemExit("Unsupported SharedSetup Debian catalog")
    entry = catalog["Apps"][app_id]
    expected = dict(Repository=repo, Package=package, Version=version,
                    Architecture=arch, Filename=filename, Cli=cli, Check=check, Mcp=mcp,
                    ReleaseTag="v" + version.replace("-", "-build.", 1))
    for key, value in expected.items():
        if entry[key] != value:
            raise SystemExit("SharedSetup mismatch: " + key)
    for field in ("Depends", "Recommends", "Suggests"):
        if not re.fullmatch(r"[a-zA-Z0-9+._:,()~<>= |\-]*", entry[field]):
            raise SystemExit("Invalid Debian relationship field: " + field)
    if not entry["Depends"].strip():
        raise SystemExit("Missing Debian dependencies")
    if draft or os.environ.get("SHAREDSETUP_CHECK_ONLY") == "1":
        print(filename, "catalog revision", catalog["Revision"], entry["Depends"])
        raise SystemExit(0)
    return "".join(f"{key}: {entry[key]}\n" for key in
                   ("Depends", "Recommends", "Suggests") if entry[key])



relations = sharedsetup()
os.chdir(os.environ["NV_BUILD_ROOT"])
Path("dist").mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix="nvunlock-") as temp:
    base=Path(temp)
    lib=base/"usr/lib/nvunlockwventoy"
    lib.mkdir(parents=True)
    for file in [*Path("src").glob("*.py"), *map(Path,("src/catalog.json","src/mod_library.json","src/models.json","src/boards.json","src/bundles.json","nvunlock","start.sh"))]:
        if file.name.startswith("test_"):
            continue
        shutil.copyfile(file,lib/file.name)
    shutil.copytree("src/locales",lib/"locales")
    shutil.copyfile("tools/debian_usb.py",lib/"debian_usb.py")
    wrapper=lib/"nvunlock"
    wrapper.write_text(wrapper.read_text().replace('python3 "$root/cli.py"', 'python3 -I -B "$root/debian_usb.py"'))
    for name in ("nvunlock","start.sh"):
        (lib/name).chmod(0o755)
    for name in ("nvmod","nvunlock","nvunlock-mcp"):
        path=base/"usr/bin"/name
        path.parent.mkdir(exist_ok=True)
        mode = " mcp" if name == "nvunlock-mcp" else ""
        path.write_text('#!/bin/sh\nexec /usr/lib/nvunlockwventoy/nvunlock' + mode + ' "$@"\n')
        path.chmod(0o755)
    doc=base/"usr/share/doc/nvunlockwventoy"
    doc.mkdir(parents=True)
    shutil.copyfile("LICENSE",doc/"copyright")
    shutil.copyfile("THIRD-PARTY.md",doc/"THIRD-PARTY.md")
    shutil.copyfile("src/Remote-maintenance.md",doc/"Remote-maintenance.md")
    (base/"DEBIAN").mkdir()
    (base/"DEBIAN/control").write_text(f"""{header}Maintainer: NVUNLOCKwVENTOY
{relations}Description: NVUNLOCK command-line tools and local MCP server
 Run nvunlock manage for interactive package and profile maintenance.
 Run nvunlock-mcp or nvunlock mcp for a local stdio connection.
 To update a recognized loader on a mounted USB stick, use nvunlock usb.
 Creating a new NVUNLOCK installation still requires Windows.
""")
    subprocess.run(["dpkg-deb","--root-owner-group","--build",temp,"dist/NVUNLOCKwVENTOY.deb"],check=True)
PY
