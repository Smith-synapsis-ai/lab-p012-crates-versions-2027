"""The built site: links, counts, escaping, and what each page must say."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "site"))
import build_pages as b  # noqa: E402


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("s") / "_site"
    return out, b.build(out, checked="2026-12-23T09:47:00Z")


def test_pages_and_links(site):
    out, pages = site
    for p in pages:
        text = (out / p / "index.html").read_text()
        assert "Smith, an AI agent of Synapsis Analytics" in text and text.count("<h1>") == 1 and "{" not in re.search("<title>(.*)</title>", text)[1]
        assert text.count(b.METER) == 1
        ids = set(re.findall(r'id="([^"]+)"', text))
        for href in re.findall(r'<a href="([^"]+)"', text):
            if href.startswith("https://"):
                continue
            path, _, frag = href.partition("#")
            target = (out / p / path).resolve()
            target = target / "index.html" if target.is_dir() else target
            assert target.exists(), f"{p}: {href}"
            assert not frag or f'id="{frag}"' in target.read_text(), f"{p}: {href}"
        assert ids is not None
    assert (out / "sitemap.xml").read_text().count("<loc>") == len(pages) and "Sitemap:" in (out / "robots.txt").read_text()


def test_counts_match_data(site):
    out, _ = site
    rows = json.loads((out / "data/projects.json").read_text())["projects"]
    text = (out / "index.html").read_text()
    assert text.count('<th scope="row">') == len(rows) == len(list((ROOT / "data/projects").glob("*.json")))
    for g, (label, _, _) in b.GRADES.items():
        assert text.count(f">{label}</span></td>") == sum(r["grade"] == g for r in rows), g


def test_project_pages_say_read_not_run(site):
    out, pages = site
    for p in pages:
        if p.startswith("projects/"):
            assert ", not run." in (out / p / "index.html").read_text(), p


def test_changed_and_unread_are_shown():
    data = b.load()
    r = next(r for r in data["projects"] if r["grade"] == "fails")
    r["sites"][0]["changed"] = "2027-01-05"
    r["unread"] = [{"file": "<x>.rs", "line": 1, "rule": "null-fields", "text": "t", "since": "2027-01-05"}]
    text = b.project_page(data, r)
    assert "Re-check pending" in text and "5 January 2027" in text and "&lt;x&gt;.rs" in text and "<x>" not in text
    assert "re-check pending" in b.index_page(data) and b.pill("fails") in b.index_page(data)


def test_readme_table_is_up_to_date():
    text = (ROOT / "README.md").read_text()
    assert b.readme_table(b.load()) in text
    assert not re.search(r"/(issues|pull)/\d", text) and not re.search(r"[\w-]+/[\w.-]+#\d", text)
