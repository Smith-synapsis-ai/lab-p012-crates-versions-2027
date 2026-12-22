"""The daily scan marks a line that is gone, forgets it when it is back, lists new places, and never changes a grade."""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import rescan  # noqa: E402

URL = 'let u = format!("https://crates.io/api/v1/crates/{n}");'
SITE = {"file": "a.rs", "line": 1, "rule": "null-fields", "grade": "fails", "text": URL, "note": "n", "changed": None,
        "evidence": [{"file": "t.rs", "line": 1, "text": "versions: Vec<V>"}]}
PROJECT = {"repo": "x/y", "grade": "fails", "sites": [SITE], "unread": []}


def write(tmp_path, a=URL + "\nr.versions;", t="  versions: Vec<V>\n"):
    (tmp_path / "a.rs").write_text(a)
    (tmp_path / "t.rs").write_text(t)


def test_same_code_changes_nothing(tmp_path):
    write(tmp_path, a="// moved down\n\n" + URL + "\nr.versions;")
    p = copy.deepcopy(PROJECT)
    assert rescan.compare(p, tmp_path, "2027-01-05") == [] and p == PROJECT


def test_a_changed_type_is_noticed_and_the_grade_stays(tmp_path):
    write(tmp_path, t="  versions: Option<Vec<V>>\n")
    p = copy.deepcopy(PROJECT)
    assert rescan.compare(p, tmp_path, "2027-01-05") == ["changed: a.rs"]
    assert p["sites"][0]["changed"] == "2027-01-05" and p["grade"] == p["sites"][0]["grade"] == "fails"
    rescan.compare(p, tmp_path, "2027-01-06")
    assert p["sites"][0]["changed"] == "2027-01-05"
    write(tmp_path)
    assert rescan.compare(p, tmp_path, "2027-01-07") == ["back: a.rs"] and p["sites"][0]["changed"] is None


def test_a_deleted_file_is_noticed(tmp_path):
    p = copy.deepcopy(PROJECT)
    assert rescan.compare(p, tmp_path, "2027-01-05") == ["changed: a.rs"]


def test_a_new_place_is_listed_once(tmp_path):
    write(tmp_path)
    (tmp_path / "new.py").write_text('get(f"https://crates.io/api/v1/crates/{n}/versions")')
    p = copy.deepcopy(PROJECT)
    assert rescan.compare(p, tmp_path, "2027-01-05") == ["new places to read: 1"]
    assert p["unread"][0]["file"] == "new.py" and p["unread"][0]["since"] == "2027-01-05"
    assert rescan.compare(p, tmp_path, "2027-01-06") == []


def test_links_out_of_the_clone_are_not_read(tmp_path):
    clone, secret = tmp_path / "c", tmp_path / "secret"
    clone.mkdir()
    secret.write_text(URL)
    (clone / "a.rs").symlink_to(secret)
    assert rescan.lines_of(clone, "a.rs") == set() and rescan.lines_of(clone, "../secret") == set()
