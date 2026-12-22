#!/usr/bin/env python3
"""Find the places in a checkout that the crates.io API change of 1 February 2027 can hit.

    python3 scan.py <dir> [--json]

It reads text files only: it runs nothing and sends nothing. Standard library, Python 3.9+.

It reports places to read, not verdicts. Three rules, from https://blog.rust-lang.org/2026/12/18/crates-io-api-crate-versions/ :
  null-fields     GET /api/v1/crates/{name}: versions, keywords and categories will be null by default
  include-400     ?include=versions and ?include=full will answer 400 Bad Request
  versions-page   GET /api/v1/crates/{name}/versions without per_page will return only the first 10 versions
and one for code that calls the API through a Rust library:
  library         get_crate / full_crate of the crate crates_io_api (its types need the lists of null-fields)

Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

POST = "https://blog.rust-lang.org/2026/12/18/crates-io-api-crate-versions/"
RULES = {
    "null-fields": "GET /crates/{name} will return versions, keywords and categories as null",
    "include-400": "include=versions and include=full will answer 400 Bad Request",
    "versions-page": "GET /crates/{name}/versions without per_page will return only 10 versions",
    "library": "crates_io_api: this call needs the lists that will be null",
}
SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", "target", "dist", "vendor", "third_party", ".venv", "venv", "__pycache__", ".next"}
SKIP_EXT = {"png", "jpg", "jpeg", "gif", "webp", "ico", "svg", "pdf", "zip", "gz", "xz", "bz2", "zst", "tar", "jar", "class", "o", "a", "so",
            "dylib", "dll", "exe", "wasm", "woff", "woff2", "ttf", "otf", "mp3", "mp4", "mov", "lock", "map", "snap"}
MAX_BYTES = 2_000_000
NEAR = 40           # lines after a request in which a read of the lists counts as "near"

API = re.compile(r"crates\.io/api/v1", re.I)
# One part of a path: a name, or a placeholder such as {name}, ${name}, #{name}, $name, $(name), %s, <name>, :name
PART = r"(?:[$#]?\{\{?[^{}\n]*\}?\}|\$\([^()\n]*\)|<[\w-]+>|%\w|[\w.:$@%~+-])+"
# "crates/<name>" after the base, or in a file that has the base in a constant
CRATE = re.compile(r"""(?:crates\.io/api/v1/|(?<![\w.-])/?|[}"'`)]/?)crates/(?P<name>%s)?(?P<rest>/%s)?(?P<more>/[\w/{}$-]+)?(?P<query>/?\?[^\s"'`]*)?""" % (PART, PART))
INCLUDE = re.compile(r"""\binclude\b["']?\]?\s*(?:=|:|,|=>)\s*["'`]?(?P<value>[\w,%$ ]*)""")
READS = re.compile(r"""\.(?:versions|keywords|categories)\b|\[\s*:?["'](?:versions|keywords|categories)["']\s*\]|["'](?:versions|keywords|categories)["']\s*(?:in\b|\)|,)|\b(?:pub(?:\([^)]*\))?\s+)?(?:versions|keywords|categories)\??\s*:\s*(?:Vec|Option|Array|\[|\{|\w+\[\]|z\.)|`json:"(?:versions|keywords|categories)""")
PAGES = re.compile(r"per_page|next_page")
LIBRARY = re.compile(r"\bcrates_io_api\b")
LIBRARY_CALL = re.compile(r"\.\s*(get_crate|full_crate)\s*\(")
OTHER_ENDPOINTS = {"new", "download", "downloads", "owners", "owner_team", "owner_user", "reverse_dependencies", "follow", "following", "readme", "authors", "dependencies"}

OTHER_PATH = re.compile(r"/(?:downloads|owners|reverse_dependencies|versions)\?")      # these have an include of their own


def is_text(path: Path) -> bool:
    if path.suffix.lower().lstrip(".") in SKIP_EXT:
        return False
    try:
        if path.stat().st_size > MAX_BYTES:
            return False
        with path.open("rb") as f:
            return b"\0" not in f.read(4096)
    except OSError:
        return False


def files(root: Path):
    if root.is_file():
        yield root
        return
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for n in sorted(names):
            p = Path(folder) / n
            if not p.is_symlink() and is_text(p):
                yield p


def bad_include(text: str) -> bool:
    return any(re.search(r"\b(?:versions|full)\b", m["value"].replace("%2C", ",")) for m in INCLUDE.finditer(text))


def scan_text(text: str) -> list[dict]:
    """The places in one file: [{line, rule, near, text}]."""
    uses_library, has_api = bool(LIBRARY.search(text)), bool(API.search(text))
    if not (uses_library or has_api):
        return []
    lines, out, seen = text.splitlines(), [], set()

    def add(i: int, rule: str, near: str = "") -> None:
        if (i, rule) not in seen:
            seen.add((i, rule))
            out.append({"line": i + 1, "rule": rule, "near": near, "text": lines[i].strip()[:200]})

    read_at = [k for k, l in enumerate(lines) if READS.search(l)]
    for i, line in enumerate(lines):
        if uses_library:
            for m in LIBRARY_CALL.finditer(line):
                add(i, "library", m[1])
        if not has_api:
            continue
        if INCLUDE.search(line) and bad_include(line) and not OTHER_PATH.search(line):
            add(i, "include-400")
        for m in CRATE.finditer(line):
            if not m[0].lower().startswith("crates.io/api/v1/"):
                other_site = re.search(r"https?://[^\s\"'`{}$]*$|crates\.io/?$", line[:m.start()])     # also the web page crates.io/crates/<name>
                placeholder = m["name"] and re.search(r"[{$%<]", m["name"])
                joined = not m["name"] and line[m.end():m.end() + 1] in ('"', "'", "`")
                if other_site or not (placeholder or joined):
                    continue        # a folder called crates/, or a page of another site
            rest = (m["rest"] or "").strip("/")
            tail = line[m.end():m.end() + 80]
            if not rest and re.search(r"""["'`]/versions\b""", tail):
                rest = "versions"       # ".../crates/" + name + "/versions"
            if rest == "versions" and not m["more"]:
                if not PAGES.search("\n".join(lines[max(0, i - 1):i + 8])):
                    add(i, "versions-page")
            elif rest or m["name"] in OTHER_ENDPOINTS:
                continue                # one version, download, owners ...: no change
            elif "include=" in (m["query"] or "") + tail[:30]:
                continue                # asks for named data; include-400 looks at the value
            else:
                near = [k + 1 for k in read_at if i - 6 <= k < i + NEAR]
                if near:
                    add(i, "null-fields", "reads a list at line " + ", ".join(map(str, near[:4])))
                elif read_at:
                    add(i, "null-fields", "this file reads a list at line " + ", ".join(str(k + 1) for k in read_at[:4]))
    return out


def scan(root: Path) -> list[dict]:
    found = []
    for p in files(root):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = p.name if root.is_file() else p.relative_to(root).as_posix()
        found += [{"file": rel, **s} for s in scan_text(text)]
    return found


def main() -> int:
    a = argparse.ArgumentParser(description="Find code that the crates.io API change of 1 February 2027 can hit.")
    a.add_argument("dir", type=Path)
    a.add_argument("--json", action="store_true", help="print JSON")
    a = a.parse_args()
    if not a.dir.exists():
        print(f"{a.dir} does not exist", file=sys.stderr)
        return 2
    found = scan(a.dir)
    if a.json:
        print(json.dumps(found, indent=1, ensure_ascii=False))
        return 0
    for rule, what in RULES.items():
        hits = [s for s in found if s["rule"] == rule]
        if hits:
            print(f"\n{rule}: {what}")
            for s in hits:
                print(f"  {s['file']}:{s['line']}{'  (' + s['near'] + ')' if s['near'] else ''}\n      {s['text']}")
    end = (f" What changes and how to fix it: {POST}" if found else
           " This does not prove that nothing breaks: the scanner reads text, and can miss a URL that is put together in another way.")
    print(f"\n{len(found)} place(s) to read.{end}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
