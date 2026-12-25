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
    # The daily scan adds this mark by itself, in the same cell as the grade. It must not stop the publication.
    mark = " <span class=soft>code changed, re-check pending</span></td>"
    assert text.count(mark) == sum(bool(b.changed(r)) for r in rows)
    text = text.replace(mark, "</td>")
    for g in b.GRADES:
        for label in {b.grade_label(r) for r in rows if r["grade"] == g} | {b.GRADES[g][0]}:
            want = sum(r["grade"] == g and b.grade_label(r) == label for r in rows)
            assert text.count(f">{label}</span></td>") == want, (g, label)


def test_project_pages_say_read_not_run(site):
    out, pages = site
    for p in pages:
        if p.startswith("projects/"):
            want = 'and v1 and v2 <a href="#run">run as a test</a>.' if p == "projects/publish-crates/" else ", not run."
            assert want in (out / p / "index.html").read_text(), p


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


# Sentences that a fact-check found wrong or too strong on 22 December 2026.
WRONG_PHRASES = ("about the number of requests from the same function", "Issue 6064, about the number of requests", "Related issue open",
                 "First runs are not affected", "two busy API endpoints", "only the newest version, use", "takes the first version keeps working",
                 "lists only 10 per page.", "versions per page ([", "When a version is given, ask for",
                 # and in the blind check of the 16 projects added later that day
                 "One exception is marked", "a part of the package updater that no package uses yet", "{name}?include= and for", "is also the highest version",
                 "asks about. Its own health check", "runs for pull requests, for pushes",
                 # and in the blind check of the other 8 projects, in the evening
                 "This hits the release script, not the relayer", "This hits the release workflow, not the server", "The Docker job that needs it does not run",
                 "With --update it also saves", "The other packages take the date from npm.", "?include=. The newest release",
                 "goes on to cargo publish. On 22 December")


def test_wrong_phrases_do_not_come_back(site):
    out, pages = site
    texts = {p: (out / p / "index.html").read_text() for p in pages}
    texts.update({"README": (ROOT / "README.md").read_text(), "data": (out / "data/projects.json").read_text()})
    for name, text in texts.items():
        for phrase in WRONG_PHRASES:
            assert phrase not in text, (name, phrase)
    assert "this change will stop the update check from finding updates" in texts["projects/unigetui/"]
    assert "Keep the first request for recent_downloads" in texts["projects/gsd-core/"]
    assert "?include=downloads (the site shows recent_downloads" in texts["projects/are-we-learning-yet/"]
    assert "is the highest version that is not yanked" in texts["projects/fluvio/"]
    assert "finds no newer version for Cargo and skips the crate" in texts["projects/raptor/"]
    assert "for pull requests to main, for pushes to main" in texts["projects/microclaw/"]
    assert "daily workflow, released-templates.yml, that installs the published cargo-cunew" in texts["projects/copper-rs/"]
    assert "two publish workflows, not the relayer" in texts["projects/hermes/"] and "katyo/publish-crates@v2" in texts["projects/hermes/"]
    assert "make publish runs cargo publish also for a version that exists" in texts["projects/bayard/"]
    assert "that workflow should stop earlier today" in texts["projects/bayard/"]
    assert "or when there is no cache yet, it also saves" in texts["projects/oak/"]
    assert "74 older versions of 25 plugins are on crates.io only" in texts["projects/tauri-docs/"]
    assert "Set a User-Agent: crates.io asks for one" in texts["projects/rust-web-framework-comparison/"]
    assert "which crates.io refuses because the version exists" in texts["projects/nearcore/"]


def test_hermes_names_both_ways_to_publish():
    """The script and the two workflows are hit: the workflows through an action, so scan.py cannot see them."""
    r = json.loads((ROOT / "data/projects/hermes.json").read_text())
    assert [(s["file"], s["line"], s["grade"]) for s in r["sites"]] == [
        ("scripts/release.sh", 35, "fails"), (".github/workflows/publish.yml", 19, "fails"), (".github/workflows/publish-dry-run.yml", 15, "fails")]


def test_the_exceptions_are_named_on_the_index(site):
    """A project that is not affected although one of its places is hit: the index names each of them, and no other."""
    out, _ = site
    rows = json.loads((out / "data/projects.json").read_text())["projects"]
    names = {r["name"] for r in rows if r["grade"] == "unaffected" and any(s["grade"] != "unaffected" for s in r["sites"])}
    sentence = re.search(r"Two exceptions are marked on their pages:[^<]*", (out / "index.html").read_text())[0]
    assert names == {"cargo-binstall", "llm-agents.nix"} and all(n in sentence for n in names)
    assert all(r["grade_reason"] for r in rows if r["name"] in names)


def test_vscode_headline_says_only_what_its_page_supports(tmp_path):
    """The bare word "Fails" next to the editor's name read as "the editor fails"."""
    b.build(tmp_path)
    for text in ((tmp_path / "index.html").read_text(), (tmp_path / "projects/vscode/index.html").read_text()):
        assert "Licence lookups fail</span>" in text
    row = next(line for line in (ROOT / "README.md").read_text().splitlines() if line.startswith("| [Visual Studio Code]"))
    r = json.loads((ROOT / "data/projects/vscode.json").read_text())
    mark = " (code changed, re-check pending)" if b.changed(r) else ""      # added by the daily scan
    assert f"| Licence lookups fail{mark} |" in row and "licence scan of the build" in row
