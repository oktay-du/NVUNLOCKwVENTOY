from collections import Counter
import json

import pytest

import cli
import mcp_server
import mod_library as library


def test_catalog():
    rows = library.entries()[:500]
    assert Counter(row["vendor"] for row in rows) == {"AMD": 200, "NVIDIA": 200, "Intel": 100}
    assert Counter(row["kind"] for row in rows) == {
        "Config": 172,
        "Mod": 208,
        "Tutorial": 73,
        "Fix": 47,
    }
    assert len({row["id"] for row in rows}) == 500
    rows = library.entries()
    assert len(rows) == 508
    assert {row["id"] for row in rows} == library.translations().keys()
    for row in rows:
        assert all(row[k] for k in ("scope", "title", "effect"))
        assert row["risk"] in library.RISKS
        assert library.checked_url(row["url"])
        assert set(row["related"]) == {
            other["id"] for other in rows if other["url"] == row["url"]
        } - {row["id"]}
    assert library.search()["sources"] == 446
    assert (
        library.matches("amd-008", language="de")[0]["effect"]
        != library.matches("amd-008")[0]["effect"]
    )


@pytest.mark.parametrize("q", ["RX470", "rx 570", "RX 580"])
def test_polaris(q):
    rows = library.matches(q)
    assert "Polaris BIOS Editor" in [row["title"] for row in rows]
    assert all(row["vendor"] == "AMD" and "5700" not in row["scope"] for row in rows)


def test_cli_mcp(capsys):
    args = dict(query="Polaris", vendor="AMD", system="Windows", limit=2, offset=1)
    assert (
        cli.main(
            [
                "mod-library",
                "Polaris",
                "--vendor",
                "AMD",
                "--system",
                "Windows",
                "--limit",
                "2",
                "--offset",
                "1",
            ]
        )
        == 0
    )
    data = json.loads(capsys.readouterr().out)
    assert data == mcp_server.call("mod_library", args)
    assert len(data["items"]) == 2 and data["next_offset"] == 3
    assert library.search("dxvk", vendor="Intel")["total"]
    assert library.search(kind="Fix", risk="low")["total"]
    assert library.search(offset=499)["next_offset"] is None


@pytest.mark.parametrize(
    "kwargs", [{"offset": -1}, {"limit": 51}, {"limit": True}, {"system": "all"}, {"url": "abc"}]
)
def test_invalid_request(kwargs):
    with pytest.raises(ValueError):
        mcp_server.call("mod_library", kwargs)


@pytest.mark.parametrize(
    "url",
    [
        "file:///foo",
        "https://test.invalid@host.invalid",
        "https://test.invalid\n",
        "https://a.invalid/a b",
        "https://a.invalid/\\other",
    ],
)
def test_bad_link(url):
    with pytest.raises(ValueError):
        library.checked_url(url)
