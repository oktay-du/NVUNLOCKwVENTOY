"""Install checksum-pinned tools into fresh user-owned directories without executing them."""

import hashlib
import subprocess
import json
from pathlib import Path
import re
import shutil
import stat
import tarfile
import tempfile
import urllib.request
import zipfile

import headless as op
from library_plan import asset
from library_recipes import HEADERS

LIMIT = 768 * 1024**2


def unpack(src, folder):
    seen = set()
    total = 0

    def copy(name, size, source, executable=False):
        nonlocal total
        name = name.removeprefix("./")
        parts = name.split("/")
        if (
            len(parts) > 24
            or len(seen) >= 8192
            or name.casefold() in seen
            or any(
                not p
                or p.endswith((" ", "."))
                or re.search(r'[\x00-\x1f:<>|?*"\\]', p)
                or re.fullmatch("con|prn|aux|nul|com[0-9]|lpt[0-9]", p.partition(".")[0], re.I)
                for p in parts
            )
        ):
            raise ValueError("Unsafe or duplicate portable file")
        seen.add(name.casefold())
        total += size
        if size < 0 or total > LIMIT:
            raise ValueError("Portable installation exceeds the extraction limit")
        path = op.inside(folder, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with source as reader, path.open("xb") as out:
            shutil.copyfileobj(reader, out)
        if path.stat().st_size != size:
            raise ValueError("Incomplete portable file")
        if executable and not op.WIN:
            path.chmod(0o700)

    if src.suffix.lower() == ".deb":
        # Install the standalone monitor only. No maintainer scripts or system files.
        with subprocess.Popen(
            ["/usr/bin/dpkg-deb", "--fsys-tarfile", src], stdout=subprocess.PIPE
        ) as proc:
            try:
                with tarfile.open(fileobj=proc.stdout, mode="r|") as archive:
                    for member in archive:
                        if (
                            member.name.removeprefix("./") == "usr/bin/amdgpu_top"
                            and member.isfile()
                        ):
                            copy("amdgpu_top", member.size, archive.extractfile(member), True)
            finally:
                proc.stdout.close()
            if proc.wait() != 0:
                raise ValueError("Unable to read the Debian archive")
    elif not src.suffix or src.name.endswith("-linux-x86_64"):
        with src.open("rb") as stream:
            copy(src.name, src.stat().st_size, stream, True)
    elif src.suffix.lower() == ".exe":
        with src.open("rb") as stream:
            copy(src.name, src.stat().st_size, stream)
    elif src.suffix.lower() == ".zip":
        with zipfile.ZipFile(src) as archive:
            for member in archive.infolist():
                if stat.S_ISLNK(member.external_attr >> 16):
                    raise ValueError("Unexpected archive link")
                if not member.is_dir():
                    with archive.open(member) as stream:
                        copy(member.orig_filename, member.file_size, stream)
    else:
        with tarfile.open(src, mode="r|*") as archive:
            for member in archive:
                if member.isdir():
                    continue
                if not member.isfile() or member.issparse():
                    raise ValueError("Unexpected archive member")
                copy(member.name, member.size, archive.extractfile(member), member.mode & 0o111)
    if not total:
        raise ValueError("Empty portable package")


def install(method, value):
    base = op.inside(op.HOME, "apps")
    op.private_folder(base)
    if method == "sdk":
        repo, commit, files = HEADERS[value]
        label = repo.split("/")[-1] + "-" + commit[:12]
        required = 2 * sum(size for _, size, _ in files)
    else:
        package = asset(op.SYSTEM, value)
        label = value + "-" + package["digest"][7:19]
        required = package["size"] + LIMIT
    target = op.inside(base, label)
    if target.exists():
        manifest = op.inside(target, ".nvunlock-files.json")
        if manifest.is_file() and manifest.stat().st_size < 2**20:
            saved = json.loads(manifest.read_bytes())
            if (
                isinstance(saved, dict)
                and saved
                and all(
                    op.file_hash(op.inside(target, name), LIMIT) == digest
                    for name, digest in saved.items()
                )
            ):
                print("Already installed:", target)
                return str(target)
        raise FileExistsError("Existing installation protected. Review " + str(target))
    if shutil.disk_usage(base).free < required + 64 * 1024**2:
        raise ValueError("Insufficient space to unpack " + label)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        folder = Path(tmp) / "content"
        folder.mkdir()
        if method == "sdk":
            for name, size, sha in files:
                url = f"https://raw.githubusercontent.com/{repo}/{commit}/{name}"
                with urllib.request.urlopen(url, timeout=35) as stream:
                    data = stream.read(size + 1)
                    if (
                        not stream.url.startswith("https://")
                        or len(data) != size
                        or hashlib.sha256(data).hexdigest() != sha
                    ):
                        raise ValueError("SDK checksum mismatch")
                op.profiles.write(op.inside(folder, name), data)
        else:
            from packages import verify

            src = op.inside(Path(tmp), package["name"])
            url = "https://github.com/{repo}/releases/download/{tag}/{name}".format(**package)
            with urllib.request.urlopen(url, timeout=60) as stream:
                if not stream.url.startswith("https://"):
                    raise ValueError("Insecure download")
                verify(src, package["digest"], package["size"], stream, limit=128 * 1024**2)
            try:
                unpack(src, folder)
            except (tarfile.TarError, zipfile.BadZipFile) as error:
                raise ValueError(
                    "Unsupported archive. Zstandard archives require Python 3.14 or newer."
                ) from error
        if target.exists():
            raise FileExistsError(target)
        fingerprints = {
            str(p.relative_to(folder)): op.file_hash(p, LIMIT)
            for p in folder.rglob("*")
            if p.is_file() and p.stat().st_size
        }
        with (folder / ".nvunlock-files.json").open("xb") as marker:
            marker.write(json.dumps(fingerprints).encode())
        folder.rename(target)
    print("Installed in", target)
    return str(target)
