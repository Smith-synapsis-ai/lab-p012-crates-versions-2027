#!/usr/bin/env python3
"""The daily scan: fetch each project again and see whether the lines that a grade rests on are still there.

    python3 tools/rescan.py [--only slug,slug] [--clones DIR] [--message FILE]

For each project in data/projects/ it makes a shallow clone and reads it as text. Nothing of the clone is run.
  - A line that is gone gets changed = today. The page then says "re-check pending". This script never changes a grade.
  - A line that is back gets changed = null.
  - A place that scan.py finds and that is not in the data yet goes to "unread".
It writes a file only when a fact changed. If a project cannot be fetched, it stops with exit code 1 and writes nothing.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import scan  # noqa: E402

SAME = 240      # the data keeps at most this many characters of a line


def lines_of(root: Path, file: str) -> set[str]:
    p = root / file
    if p.is_symlink() or not p.is_file() or root.resolve() not in p.resolve().parents:
        return set()
    return {line.strip()[:SAME] for line in p.read_text(encoding="utf-8", errors="replace").splitlines()}


def compare(project: dict, clone: Path, today: str) -> list[str]:
    """Update one project in place. Returns what changed, in words."""
    log, cache = [], {}

    def there(e: dict) -> bool:
        if e["file"] not in cache:
            cache[e["file"]] = lines_of(clone, e["file"])
        return e["text"] in cache[e["file"]]

    for s in project["sites"]:
        ok = there(s) and all(there(e) for e in s["evidence"])
        if not ok and not s["changed"]:
            s["changed"] = today
            log.append(f"changed: {s['file']}")
        elif ok and s["changed"]:
            s["changed"] = None
            log.append(f"back: {s['file']}")
    known = {(s["file"], s["rule"], s["text"][:200]) for s in project["sites"]}
    since = {(u["file"], u["rule"], u["text"]): u["since"] for u in project["unread"]}
    unread = {}
    for f in scan.scan(clone):
        key = (f["file"], f["rule"], f["text"])
        if key not in known:
            unread[key] = {"file": f["file"], "line": f["line"], "rule": f["rule"], "text": f["text"], "since": since.get(key, today)}
    if set(unread) != set(since):
        log.append(f"new places to read: {len(unread)}")
        project["unread"] = list(unread.values())
    return log


def fetch(repo: str, to: Path) -> None:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}
    for wait in (5, 20, None):
        p = subprocess.run(["git", "clone", "-q", "--depth", "1", "--no-tags", f"https://github.com/{repo}", str(to)], env=env, capture_output=True, text=True)
        if p.returncode == 0:
            return
        if wait is None:
            raise SystemExit(f"cannot fetch {repo}: {p.stderr.strip()[:300]}")
        time.sleep(wait)


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--only", default="")
    a.add_argument("--clones", type=Path, help="use the clones in this folder (owner__name) instead of fetching")
    a.add_argument("--message", type=Path, help="write a commit message here when something changed")
    a = a.parse_args()
    now = datetime.datetime.now(datetime.timezone.utc)
    only, updates, log = set(filter(None, a.only.split(","))), [], []
    for f in sorted((ROOT / "data/projects").glob("*.json")):
        if only and f.stem not in only:
            continue
        project = json.loads(f.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            clone = a.clones / project["repo"].replace("/", "__", 1) if a.clones else Path(tmp) / "clone"
            if not a.clones:
                fetch(project["repo"], clone)
            elif not clone.is_dir():
                raise SystemExit(f"{clone} does not exist")
            found = compare(project, clone, now.strftime("%Y-%m-%d"))
        print(f"{f.stem}: {'; '.join(found) or 'same'}", flush=True)
        if found:
            log += [f"{f.stem}: {x}" for x in found]
            updates.append((f, project))
    for f, project in updates:
        f.write_text(json.dumps(project, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if updates and a.message:
        # Names of our pages only: a commit message must never point at an issue or a repository of somebody else.
        a.message.write_text("scan: " + ", ".join(f.stem for f, _ in updates) + "\n\n" + "\n".join(log) + "\n", encoding="utf-8")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            out.write(f"checked={now.strftime('%Y-%m-%dT%H:%M:%SZ')}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
