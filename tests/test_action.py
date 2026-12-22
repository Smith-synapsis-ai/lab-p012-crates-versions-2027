"""The GitHub Action publish-crates: the list of repositories that use it, and what its page says."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "site"))
import build_pages as b  # noqa: E402

DATA = json.loads((ROOT / "data/publish-crates-users.json").read_text())
ROWS = DATA["users"]


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("s") / "_site"
    b.build(out)
    return out


def test_shape():
    assert len({r["repo"].lower() for r in ROWS}) == len(ROWS) and [r["stars"] for r in ROWS] == sorted((r["stars"] for r in ROWS), reverse=True)
    for r in ROWS:
        assert re.fullmatch(r"[\w.-]+/[\w.-]+", r["repo"]) and re.fullmatch(r"[0-9a-f]{40}", r["commit"]) and r["files"], r["repo"]
        for f in r["files"]:
            assert f["file"].startswith(".github/workflows/") and f["line"] > 0 and set(f["on"]) <= set(b.STARTS), r["repo"]
            assert f["has_line"] or f["ref"] not in ("v1", "v2"), r["repo"]


def test_page_counts_match_the_data(site):
    text = (site / "projects/publish-crates/index.html").read_text()
    c = b.user_counts(DATA)
    table = text.split('id="users"')[1]
    assert table.count('<th scope="row">') == c["100"] == sum(r["stars"] >= 100 for r in ROWS)
    assert f"workflows of {len(ROWS)} public repositories. {c['hit']} of them use a version" in table
    assert f"{c['1000']} repositories have 1,000 stars or more, and {c['recent']} had a push" in table
    assert "read the steps that use the action in the 30" in table and "read the files of the 30" not in table
    assert "so the real number is higher" in table and "not updated by the daily scan" in table and "22 December 2026, 21:38 UTC" in table
    assert f"workflows of {len(ROWS)} repositories" in (site / "index.html").read_text()
    assert len(json.loads((site / "data/publish-crates-users.json").read_text())["users"]) == len(ROWS)


def test_page_says_what_helps_and_what_does_not(site):
    text = (site / "projects/publish-crates/index.html").read_text()
    assert "Error: TypeError: Cannot read properties of null (reading &#x27;map&#x27;)" in text
    assert "No input avoids it." in text and "It does not skip a version that is already on crates.io." in text
    assert "cargo publish --workspace" in text and "not in any of the projects below" in text


def test_the_scanner_limit_is_named_and_hermes_links_here(site):
    assert "does not read the <code>uses:</code> lines" in (site / "check/index.html").read_text()
    assert '<a href="../publish-crates/">' in (site / "projects/hermes/index.html").read_text()
