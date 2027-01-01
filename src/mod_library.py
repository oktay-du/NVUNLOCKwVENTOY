"""Search bundled references offline. Never download or execute a catalog item."""

import json
import re
from functools import lru_cache
from urllib.parse import urlsplit

from catalog import ROOT
from library_bios import EXTRA_ROWS, GUIDES
from library_steps import describe, WORK
from library_plan import options

VENDORS = ("NVIDIA", "AMD", "Intel")
KINDS = ("Mod", "Config", "Fix", "Tutorial")
RISKS = ("low", "medium", "high")
SYSTEMS = ("Windows", "Linux", "macOS", "UEFI", "FreeBSD", "SteamOS", "Proxmox", "HiveOS")
NOTICE = "Review each package, operation and manual checkpoint. A diagnostic report alone cannot confirm a modification. No tutorial flashes firmware."
FILTERS = {"vendor": VENDORS, "kind": KINDS, "risk": RISKS, "system": SYSTEMS}


def checked_url(url):
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.netloc != parts.hostname
        or "." not in parts.hostname
        or not re.fullmatch("[a-z0-9.-]+", parts.hostname)
        or not re.fullmatch(r"https://[A-Za-z0-9.:/_#+%=()-]+", url)
    ):
        raise ValueError("Invalid external reference")
    return url


@lru_cache(maxsize=1)
def entries():
    items = json.loads((ROOT / "mod_library.json").read_bytes())
    items.extend(EXTRA_ROWS)
    sources = {}
    for item in items:
        sources.setdefault(checked_url(item["url"]), []).append(item["id"])
    return tuple(
        {
            **item,
            "install": options(item["id"]),
            "workflow": describe(item),
            "guide": GUIDES.get(item["id"], WORK.get(item["id"], {}).get("guide", "")),
            "related": [key for key in sources[item["url"]] if key != item["id"]],
        }
        for item in items
    )


@lru_cache(maxsize=1)
def translations():
    return json.loads((ROOT / "locales" / "mod_library.de.json").read_bytes())


def matches(query="", vendor=None, kind=None, risk=None, system=None, *, language="en"):
    if not isinstance(query, str) or len(query) > 256:
        raise ValueError("Use up to 256 characters")
    for name, value in dict(vendor=vendor, kind=kind, risk=risk, system=system).items():
        if value is not None and value not in FILTERS[name]:
            raise ValueError("Invalid " + name)
    localized = translations() if language == "de" else {}
    q = query.casefold()
    polaris = re.search(r"\brx\s*(470|480|570|580)\b", q)
    words = (q[: polaris.start()] + " " + q[polaris.end() :] if polaris else q).split()
    result = []
    for item in entries():
        if (
            (vendor and item["vendor"] != vendor)
            or (kind and item["kind"] != kind)
            or (risk and item["risk"] != risk)
            or (
                system
                and system not in item["scope"].split(",")[0]
                and system not in item["workflow"].get("systems", [])
            )
        ):
            continue
        local = localized.get(item["id"], {})
        text = " ".join(
            [*(v for v in item.values() if isinstance(v, str)), *local.values()]
        ).casefold()
        if polaris:
            family = text.replace(" ", "")
            if item["vendor"] != "AMD" or not (
                re.search(r"rx" + polaris[1] + r"(?!\d)", family)
                or any(
                    part in family
                    for part in (
                        "polaris",
                        "gcn4",
                        "rx400/500",
                        "rx470-580",
                        "rx460-590",
                        "rx470/480/570/580",
                    )
                )
            ):
                continue
        if all(word in text for word in words):
            result.append({**item, **local, "related": list(item["related"])})
    return result


def search(
    query="", vendor=None, kind=None, risk=None, system=None, offset=0, limit=20, installable=False
):
    if (
        type(limit) != int
        or not 1 <= limit <= 50
        or type(offset) != int
        or not 0 <= offset <= 10000
    ):
        raise ValueError("Use a non-negative offset up to 10000 and a limit of 1 to 50")
    rows = matches(query, vendor, kind, risk, system)
    if type(installable) is not bool:
        raise ValueError("installable must be a boolean")
    if installable:
        rows = [r for r in rows if (system in r["install"] if system else r["install"])]
    end = offset + limit
    return {
        "notice": NOTICE,
        "total": len(rows),
        "sources": len({r["url"] for r in rows}),
        "offset": offset,
        "next_offset": end if end < len(rows) else None,
        "items": rows[offset:end],
    }
