"""Static checks for the download page. No network or disk inventory access."""
import json
import hashlib
import base64
from html.parser import HTMLParser
from pathlib import Path
import re
import tomllib

DOCS = (Path(__file__).resolve().parents[1]) / "docs"
VERSION = tomllib.loads((DOCS.parent / "pyproject.toml").read_text("utf8"))["project"]["version"]


class Site(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = set()
        self.ids = set()
        self.policy = ""
        self.feed((DOCS / "index.html").read_text("utf8"))

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if "id" in attrs:
            assert attrs["id"] not in self.ids
            self.ids.add(attrs["id"])
        for attribute in ("src", "href", "srcset"):
            if attribute in attrs:
                link, _, revision = attrs[attribute].partition("?v=")
                self.refs.add(link)
                if link in ("verify.js", "style.css"):
                    data = (DOCS / link).read_bytes()
                    assert revision == hashlib.sha256(data).hexdigest()[:12]
                    assert attrs["integrity"] == "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode()
        if attrs.get("http-equiv") == "Content-Security-Policy":
            self.policy = attrs["content"]


def test_local_site_links():
    page = Site()
    for ref in page.refs:
        if ref.startswith("#"):
            assert ref[1:] in page.ids
        elif not ref.startswith("https://"):
            target = (DOCS / ref).resolve()
            assert target.is_relative_to(DOCS) and target.is_file()


def test_checker_is_local_and_release_specific():
    page = Site()
    assert "connect-src 'none'" in page.policy and "form-action 'none'" in page.policy
    assert "verify.js" in page.refs and "verify" in page.ids
    code = (DOCS / "verify.js").read_text("utf8")
    assert "crypto.subtle.digest" in code
    entries = json.loads(code.split("new Map(", 1)[1].split(");", 1)[0])
    files = dict(entries)
    assert len(files) == len(entries) and len(files) >= 5
    for name, metadata in files.items():
        assert "/" not in name and "\\" not in name
        assert re.fullmatch("[a-f0-9]{64}", metadata["sha256"])
        assert 0 < metadata["bytes"] < 100_000_000
    for link in page.refs:
        if "/releases/download/" in link:
            assert link.split("/releases/download/")[1].split("/")[0] == "v" + VERSION
            assert link.rsplit("/", 1)[1] in files
    assert {
        f"NVUNLOCKwVENTOY-{VERSION}-x64.exe",
        f"NVUNLOCKwVENTOY-{VERSION}.deb",
        "NVUNLOCK-USB.ps1",
        "NOTICES.txt",
        "SHA256SUMS.txt",
    } <= set(files)
