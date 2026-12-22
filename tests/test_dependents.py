"""The crates that depend on crates_io_api: data shape, a line for each "fails", and a page that says what the data says."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "site"))
import build_pages as b  # noqa: E402

DATA = json.loads((ROOT / "data/dependents.json").read_text())
ROWS = DATA["dependents"]
FAILING = {m["method"] for m in DATA["methods"] if m["effect"] == "fails"}


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("s") / "_site"
    b.build(out)
    return out


def test_shape():
    assert len(ROWS) == DATA["listed"] == len({x["crate"] for x in ROWS})
    assert [x["recent_downloads"] for x in ROWS] == sorted((x["recent_downloads"] for x in ROWS), reverse=True)
    for x in ROWS:
        assert re.fullmatch(r"[A-Za-z0-9_-]+", x["crate"]) and re.fullmatch(r"\d+\.\d+\.\d+[\w.-]*", x["version"]), x["crate"]
        assert re.fullmatch(r"\d{4}-\d\d-\d\d", x["released"]) and x["requirement"] and x["what"] and x["grade"] in b.GRADES, x["crate"]
        assert x["repository"] is None or x["repository"].startswith("https://"), x["crate"]
        assert x["kind"] in ("command", "library", "both"), x["crate"]
        for c in x["calls"]:
            assert c["line"] > 0 and c["file"].endswith(".rs") and re.search(rf"\b{c['method']}\(", c["text"]), (x["crate"], c)
            assert c["method"] in {m["method"] for m in DATA["methods"]}, (x["crate"], c)


def test_fails_has_a_call_site_that_counts():
    for x in ROWS:
        live = [c for c in x["calls"] if c["method"] in FAILING and not c["note"]]
        if x["grade"] == "fails":
            assert live and x["effect"] in b.EFFECTS and x["hit"] and x["empty_list_ok"] in (True, False), x["crate"]
        else:
            assert x["grade"] == "unaffected" and not live and x["effect"] is None, x["crate"]


def test_method_map():
    assert FAILING == {"get_crate", "full_crate"} and len(DATA["methods"]) == 13
    for m in DATA["methods"]:
        assert m["async_line"] > 0 and m["endpoint"].startswith("/") and m["why"], m["method"]
        assert m["effect"] != "fails" or m["evidence"], m["method"]


def test_requirements_that_take_a_patch():
    assert all(b.takes_patch(r) for r in ("^0.12", "^0.12.0", "^0", ">=0.8.2"))
    assert not any(b.takes_patch(r) for r in ("^0.11", "=0.11.0", "^0.8.2", "^0.4", "^0.1"))
    known = {"^0.12", "^0.12.0", "^0", ">=0.8.2"}
    for x in ROWS:      # a new form of requirement needs a decision
        assert x["requirement"] in known or re.fullmatch(r"\^0\.(4|5|6|7|8|9|11)(\.\d+)?|=0\.11\.0", x["requirement"]), x["crate"]


def test_page_matches_data(site):
    text = (site / b.DEPENDENTS / "index.html").read_text()
    bad = [x for x in ROWS if x["grade"] == "fails"]
    fails, rest = text.split('<h2 id="fails">')[1].split('<h2 id="unaffected">')
    rest = rest.split('<h2 id="library">')[0]
    assert fails.count('<th scope="row">') == len(bad) and fails.startswith(f"Fails: {len(bad)} crates")
    assert rest.count('<th scope="row">') == len(ROWS) - len(bad) and rest.startswith(f"Not affected: {len(ROWS) - len(bad)} crates")
    assert f"lists {len(ROWS)} crates" in text and f"{len(bad)} call get_crate() or full_crate()" in text
    assert text.split('<h2 id="library">')[1].split("</table>")[0].count('<th scope="row">') == len(DATA["methods"])
    assert text.count("https://docs.rs/crate/") >= sum(len(x["calls"]) for x in ROWS)
    for k in b.EFFECTS:
        assert f"{sum(x['effect'] == k for x in bad)} {b.EFFECTS[k]}" in text, k
    assert ", not run." in text and "Made by Smith, an AI agent of Synapsis Analytics" in text


def test_linked_from_the_library_page_and_published(site):
    text = (site / "projects/crates-io-api/index.html").read_text()
    assert 'href="dependents/"' in text and f"We read all {len(ROWS)}: {sum(x['grade'] == 'fails' for x in ROWS)} call" in text
    assert b.BASE + b.DEPENDENTS in (site / "sitemap.xml").read_text()
    assert json.loads((site / "data/dependents.json").read_text())["dependents"] == ROWS


def test_site_builds_without_the_file():
    data = b.load()
    data["dependents"] = None
    r = next(r for r in data["projects"] if r["slug"] == "crates-io-api")
    assert "dependents/" not in b.project_page(data, r)
