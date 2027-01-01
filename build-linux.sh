#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p dist
python3 - <<'PY'
from pathlib import Path
import shutil,subprocess,tempfile
with tempfile.TemporaryDirectory(prefix="nvunlock-") as temp:
    base=Path(temp)
    lib=base/"usr/lib/nvunlockwventoy"
    lib.mkdir(parents=True)
    for file in [*Path("src").glob("*.py"), *map(Path,("src/catalog.json","src/mod_library.json","src/models.json","src/boards.json","src/bundles.json","nvunlock","start.sh"))]:
        if file.name.startswith("test_"):
            continue
        shutil.copyfile(file,lib/file.name)
    shutil.copytree("src/locales",lib/"locales")
    for name in ("nvunlock","start.sh"):
        (lib/name).chmod(0o755)
    for name in ("nvmod","nvunlock"):
        path=base/"usr/bin"/name
        path.parent.mkdir(exist_ok=True)
        path.write_text('#!/bin/sh\nexec /usr/lib/nvunlockwventoy/nvunlock "$@"\n')
        path.chmod(0o755)
    doc=base/"usr/share/doc/nvunlockwventoy"
    doc.mkdir(parents=True)
    shutil.copyfile("LICENSE",doc/"copyright")
    shutil.copyfile("THIRD-PARTY.md",doc/"THIRD-PARTY.md")
    shutil.copyfile("src/Remote-maintenance.md",doc/"Remote-maintenance.md")
    (base/"DEBIAN").mkdir()
    (base/"DEBIAN/control").write_text("""Package: nvunlockwventoy
Version: 0.78.8
Architecture: all
Maintainer: NVUNLOCKwVENTOY
Depends: python3 (>= 3.11)
Description: NVUNLOCK configuration previews and MCP stdio server
""")
    subprocess.run(["dpkg-deb","--root-owner-group","--build",temp,"dist/NVUNLOCKwVENTOY.deb"],check=True)
PY
