"""The data files: each grade has the line that shows it."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "site"))
import build_pages as b  # noqa: E402

ROWS = {f.stem: json.loads(f.read_text()) for f in (ROOT / "data/projects").glob("*.json")}


def test_shape():
    assert len(ROWS) >= 10
    for slug, r in ROWS.items():
        assert re.fullmatch(r"[a-z0-9-]+", slug) and re.fullmatch(r"[0-9a-f]{40}", r["commit"]), slug
        assert r["grade"] in b.GRADES and r["summary"] and r["fix"] and r["stars"] > 0, slug
        for s in r["sites"]:
            assert s["grade"] in b.GRADES and s["rule"] in b.RULES and s["text"] and s["note"] and s["line"] > 0, slug
        for x in r["links"]:
            assert x["url"].startswith(f"https://github.com/{r['repo']}/"), slug


def test_project_grade_is_the_worst_site():
    order = list(b.GRADES)
    for slug, r in ROWS.items():
        if r["grade"] == "fixed":
            assert r["fixed"] and r["proof"] and r["links"] and not b.hits(r), slug
            continue
        worst = min((s["grade"] for s in r["sites"]), key=order.index)
        assert r["grade"] == worst or r["grade_reason"], slug


def test_fails_has_the_line():
    for slug, r in ROWS.items():
        if r["grade"] == "fails":
            first = [s for s in r["sites"] if s["grade"] == "fails"]
            assert any(s["evidence"] for s in first), f"{slug}: no line that shows why it fails"


def test_repro_names_exist():
    results = json.loads((ROOT / "data/repro.json").read_text())["results"]
    for slug, r in ROWS.items():
        assert not r["repro"] or r["repro"] in results, slug


def test_repro_covers_each_named_project():
    """A page that says "we ran it" needs a line in repro/ that names the project, or a type or line that it shares."""
    shared = {"crates_io_api", "js:map", "ruby:map", "tombi"}
    text = (ROOT / "repro/shell.sh").read_text() + (ROOT / "repro/rust/src/lib.rs").read_text()
    for slug, r in ROWS.items():
        if r["repro"] and r["repro"] not in shared:
            assert re.search(rf"\b{re.escape(slug)}\b", text), slug


def test_library_users_share_the_library_result():
    for slug, r in ROWS.items():
        if any(s["rule"] == "library" and s["grade"] == "fails" for s in r["sites"]):
            assert r["repro"] == "crates_io_api", slug


def test_dormant_code_is_named_in_the_table():
    """Code that is hit but not in use: the table row or the note must say so."""
    assert ROWS["llm-agents-nix"]["grade"] == "unaffected"
    assert "not in use yet" in ROWS["llm-agents-nix"]["where"]
    assert "no entry from crates.io" in next(s for s in ROWS["copper-rs"]["sites"] if s["file"].startswith("support/cu_catalog"))["note"]
