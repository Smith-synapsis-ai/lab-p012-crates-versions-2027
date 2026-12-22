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
    assert "so the real number is very likely higher" in table and "not updated by the daily scan" in table and "22 December 2026, 21:38 UTC" in table
    assert f"workflows of {len(ROWS)} repositories" in (site / "index.html").read_text()
    assert len(json.loads((site / "data/publish-crates-users.json").read_text())["users"]) == len(ROWS)


def test_page_says_what_helps_and_what_does_not(site):
    text = (site / "projects/publish-crates/index.html").read_text()
    assert "Error: TypeError: Cannot read properties of null (reading &#x27;map&#x27;)" in text
    assert "No input avoids it." in text and "It does not skip a version that is already on crates.io." in text
    assert "cargo publish --workspace" in text and "not in any of the projects below" in text


def test_versions_that_cannot_start():
    """Read on 22 December 2026: these commits of the action have dist/index.js with data.versions.map in line 49."""
    built = {"02cc2f1ad653fb25c7d1ff9eb590a8a50d06186b", "141b2ec132c90c9108452db8e5d05c938bb05d16", "5ea6cad5f1202323f7c7da183018fe8c79b86be4",
             "c9f6fdb4620c98d491ffaa6e563cb87388bd6ece", "e83e72af4fbc5013e7fc275ad55828623e854858"}
    files = [(r["repo"], f) for r in ROWS for f in r["files"]]
    assert all(f["has_line"] == (f["ref"] in built | {"v1", "v2"}) for _, f in files)
    assert {f["ref"][:10]: f["problem"] for _, f in files if not f["has_line"]} == {"5e67639f17": "commit without dist/index.js", "v3": "no such version"}
    assert not any("problem" in f for _, f in files if f["has_line"])


def test_sentences_corrected_by_the_second_reader(site):
    text = (site / "projects/publish-crates/index.html").read_text()
    assert "In the other 2 the action cannot start" in text and "one names v3, which does not exist" in text and "The other 5" not in text
    assert "if no crate of your workspace is on crates.io yet, and none has a dependency from outside" in text and "a new crate without dependencies" not in text
    assert "each crate that it may publish" in text and "each crate in the workspace" not in text
    assert "next_page holds only the query string" in text
    assert "without those that have <code>publish = false</code>" in text and "Do not use cargo 1.96 for a workspace" in text
    assert "add <code>--dry-run</code>" in text and "gives only a warning" in text
    assert "switched off with <code>if: false</code>" in text and "we link the first place" in text


def test_the_run_the_patch_and_their_limits(site):
    text = (site / "projects/publish-crates/index.html").read_text()
    run = text.split('id="run"')[1].split("<h2")[0]
    assert "actions/runs/51187435628" in run and "With the answer of that day both passed" in run and "##[error]TypeError" in run
    assert "dry runs on two small test crates" in run and "We did not upload anything" in run and "stand-in server" in run
    patch = text.split('id="patch"')[1].split("<h2")[0]
    assert "repro/publish-crates/patch.diff" in patch and "its own 8 tests pass with both answers" in patch and "2 of the 8 tests fail" in patch and "did not test a real upload" in patch
    assert (ROOT / "repro/publish-crates/patch.diff").exists()
    for old in (", not run.", "This is not a run of", "We have not tested it in the project"):
        assert old not in text, old
    assert "not run, except the GitHub Action publish-crates" in (site / "index.html").read_text()
    about = (site / "about/index.html").read_text()
    assert "One project we did build and run" in about and "We never installed or built a project" not in about and "except <a href=" in about
    assert ", not run." in (site / "projects/hermes/index.html").read_text()


def test_what_to_switch_to(site):
    part = (site / "projects/publish-crates/index.html").read_text().split('id="switch"')[1].split("<h2")[0]
    good, bad = part.split("Do not switch to these two")
    for name, repo, commit, _, lines in b.TOOLS:
        assert re.fullmatch(r"[0-9a-f]{40}", commit) and name in good
        for f, n in lines:
            assert f"https://github.com/{repo}/blob/{commit}/{f}#L{n}" in good
    assert "did not run them" in good and "We did not check whether it skips published versions" in good
    assert "step-security/publish-crates" in bad and "stopped with the same error" in bad
    assert "romnn/publish-crates" in bad and "We read it and did not run it" in bad


def test_the_scanner_limit_is_named_and_hermes_links_here(site):
    assert "does not read the <code>uses:</code> lines" in (site / "check/index.html").read_text()
    assert '<a href="../publish-crates/">' in (site / "projects/hermes/index.html").read_text()
