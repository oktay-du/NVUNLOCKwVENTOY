"""Check a public Git tree before building or publishing. Never print matched secrets."""

import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
JSON_FILES = {
    "tools/.jscpd.json", "boards.json", "bundles.json", "models.json", "catalog.json",
    "mod_library.json", "locales/mod_library.de.json",
    "locales/ar.json", "locales/de.json", "locales/fa.json", "locales/tr.json",
}
MEDIA = {"Matrix/matrix.png", "Matrix/focus_c.png", "docs/images/cover.png",
         "docs/images/matrix.gif", "docs/images/studio-tour.gif",
         *(f"docs/images/studio-{index}.png" for index in range(5))}
TEXT = {".py", ".sh", ".ps1", ".psd1", ".cmd", ".c", ".h", ".toml", ".md",
        ".yml", ".yaml", ".html", ".css"}
SPECIAL = {"LICENSE", "nvunlock", "maintenance/init", ".editorconfig", ".gitattributes",
           ".gitignore", "docs/.nojekyll", "version-info.txt", "Matrix/theme.txt", "docs/verify.js", "docs/favicon.svg"}
PRIVATE = {"bios", "bios-library", "backup", "backups", "profiles", "original", "private",
           "downloads", "dist", "build", "history", "logs", "originals", ".ssh", ".env"}
PATTERNS = {
    "home directory": r"(?i)(?:[a-z]:[\\/]+users[\\/]+|/(?:home|Users)/)[a-z0-9_.-]+",
    "LAN address": r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b",
    "credential": r"(?i)(?:github_pat_|gh[pousr]_|sk-(?:proj-)?)[a-z0-9_-]{20,}",
    "key material": r"-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----",
    "credential URL": r"(?i)https?://[^/\s'\x22<>]+:[^/\s'\x22<>]+@",
}


def inspect(name, data):
    path = PurePosixPath(name)
    if path.is_absolute() or "\\" in name or ".." in path.parts or PRIVATE.intersection(name.lower().split("/")):
        return "private or unsafe path"
    if name.startswith("src/"):
        name = name[4:]
    if name in MEDIA:
        if not data.startswith(b"\x89PNG\r\n\x1a\n" if name.endswith(".png") else b"GIF8"):
            return "unexpected media format"
        return None
    if not (name in SPECIAL or name in JSON_FILES or path.suffix in TEXT
            or re.fullmatch(r"LaptopPerformancePlus/Options/\d\d-[A-Za-z0-9]+\.txt", name)):
        return "unexpected file type"
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError:
        return "unexpected binary data"
    if "\0" in text:
        return "binary data"
    for kind, pattern in PATTERNS.items():
        if re.search(pattern, text):
            return kind
    return None


def main():
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")[:-1]
    problems = 0
    for name in files:
        path = ROOT / name
        problem = "symlink" if path.is_symlink() else inspect(name, path.read_bytes())
        if problem:
            print(f"{name}: {problem}", file=sys.stderr)
            problems += 1
    print(f"Public source check: {len(files)} paths, {problems} findings")
    return int(problems > 0)


if __name__ == "__main__":
    sys.exit(main())
