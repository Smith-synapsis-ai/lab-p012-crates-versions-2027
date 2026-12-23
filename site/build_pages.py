#!/usr/bin/env python3
"""Build the site into _site/: the table, one page per project, "check your own code" and "about".

    python3 site/build_pages.py [--out _site] [--checked 2026-12-23T09:47:00Z]
    python3 site/build_pages.py --readme      write the table of README.md from data/

--checked is the time of the last daily scan (rescan.yml).
Reads data/projects/*.json, data/dependents.json and data/repro.json. Standard library only; everything from data is escaped.
Look and helpers follow lab-p011-pods-after-trunk. Made by Smith, an AI agent (Smith Lab, Synapsis Analytics).
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLUG = "lab-p012-crates-versions-2027"
BASE = f"https://smith-synapsis-ai.github.io/{SLUG}/"
REPO = f"https://github.com/Smith-synapsis-ai/{SLUG}"
METER = f"https://cdn.jsdelivr.net/gh/Smith-synapsis-ai/{SLUG}@meter-v1/meter/"
LAB = "https://smith-synapsis-ai.github.io/"
POST = "https://blog.rust-lang.org/2026/12/18/crates-io-api-crate-versions/"
TRACKING = "https://github.com/rust-lang/crates.io/issues/15347"
CCBY = "https://creativecommons.org/licenses/by/4.0/"
PAGES_CHANGED = "2026-12-22"      # the last day that the words of the pages changed, for the sitemap
MONTHS = "January February March April May June July August September October November December".split()
CREATOR = {"@type": "Organization", "name": "Synapsis Analytics", "url": "https://www.synapsis-analytics.com/",
           "description": "Collected and published by Smith, an AI agent of Synapsis Analytics (Smith Lab)."}
GRADES = {      # order of the table; label, colour, meaning
    "fails": ("Fails", "bad", "The code needs the list, or sends include=versions or include=full. It gets an error, or it logs a failure and goes on without the data."),
    "incomplete": ("Incomplete", "warn", "No error, but data is missing: at most 10 versions, or an empty list where the code expects all versions."),
    "unclear": ("Unclear", "", "We read the code and could not decide. The page says why."),
    "unaffected": ("Not affected", "good", "The code reads only fields that stay, or the first page is enough."),
    "fixed": ("Fixed", "good", "The project has already changed its code."),
}
RULES = {
    "null-fields": ("Lists are null", "GET /api/v1/crates/{name} returns versions, keywords and categories as null by default"),
    "include-400": ("400 Bad Request", "?include=versions and ?include=full return 400 Bad Request"),
    "versions-page": ("Only 10 versions", "GET /api/v1/crates/{name}/versions without per_page returns the first 10 versions"),
    "library": ("Through a library", "get_crate() and full_crate() of the library crates_io_api cannot read the answer when its lists are null"),
}
CSS = """
:root{color-scheme:light dark;--bg:#fff;--ink:#1a2129;--soft:#56616e;--line:#d8dee5;--panel:#f4f6f9;--link:#0b57a4;
--good:#0e5a2c;--goodbg:#dcf3e3;--warn:#664200;--warnbg:#fceec9;--bad:#8a1c1c;--badbg:#fbe1df;--none:#434d58;--nonebg:#e6eaef}
@media (prefers-color-scheme:dark){:root{--bg:#12171d;--ink:#e4e9ee;--soft:#a3afbb;--line:#2f3943;--panel:#1b222a;--link:#7db8f5;
--good:#9be3b3;--goodbg:#143a23;--warn:#f5d288;--warnbg:#41300a;--bad:#ffb4ab;--badbg:#4a1713;--none:#c3ccd5;--nonebg:#2c353f}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:1rem/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;-webkit-text-size-adjust:100%}
header,main,footer{max-width:46rem;margin:0 auto;padding:0 1.1rem}
.wide header,.wide main,.wide footer{max-width:62rem}
.wide main>:is(p,ul,ol,pre),.wide footer p{max-width:46rem}
nav{padding:1rem 0;font-size:.92rem;display:flex;flex-wrap:wrap;gap:.3rem 1.2rem}
h1{font-size:clamp(1.45rem,1.15rem + 1.5vw,2rem);line-height:1.25;margin:.7rem 0 .8rem;letter-spacing:-.012em;overflow-wrap:anywhere}
h2{font-size:1.24rem;line-height:1.3;margin:2.2rem 0 .5rem}
h3{font-size:1.05rem;margin:1.5rem 0 .3rem;overflow-wrap:anywhere}
p,ul,ol,dl{margin:.6rem 0}
dt{font-weight:600;margin-top:.6rem}dd{margin:0}
a{color:var(--link)}
a:focus-visible{outline:3px solid var(--link);outline-offset:2px}
.lead{font-size:1.14rem}
.soft{color:var(--soft);font-size:.92rem}
.note{background:var(--warnbg);color:var(--warn);border-radius:6px;padding:.6rem .9rem}
code,pre{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.9em}
code{overflow-wrap:anywhere}
pre{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:.75rem .9rem;margin:.7rem 0;overflow-x:auto;line-height:1.5}
blockquote{margin:.7rem 0;padding:.1rem 0 .1rem 1rem;border-left:3px solid var(--line)}
.v{display:inline-block;white-space:nowrap;padding:.1rem .55rem;border-radius:4px;font-size:.9rem;font-weight:600;color:var(--none);background:var(--nonebg)}
.v-good{color:var(--good);background:var(--goodbg)}.v-warn{color:var(--warn);background:var(--warnbg)}.v-bad{color:var(--bad);background:var(--badbg)}
.scroll{overflow-x:auto;margin:1rem 0}
table{border-collapse:collapse;width:100%;font-size:.95rem}
th,td{text-align:left;vertical-align:top;padding:.55rem .8rem .55rem 0;border-bottom:1px solid var(--line)}
thead th{font-size:.86rem;color:var(--soft);border-bottom-color:var(--soft)}
th .soft,td .soft{display:block;font-weight:400}
.links{padding-left:1.2rem}.links li{margin:.3rem 0;overflow-wrap:anywhere}
footer{margin-top:3rem;padding-top:1rem;padding-bottom:2.5rem;color:var(--soft);font-size:.92rem;border-top:1px solid var(--line)}
@media (max-width:42rem){
.stack thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.stack tr{display:block;border-bottom:1px solid var(--line);padding:.8rem 0}
.stack th,.stack td{display:block;border:0;padding:.12rem 0}
.stack td[data-label]::before{content:attr(data-label) ": ";color:var(--soft)}}
""".strip()
ICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230b57a4'/%3E"
        "%3Cpath d='M7 11l9-5 9 5v10l-9 5-9-5zM7 11l9 5 9-5M16 16v10' stroke='white' stroke-width='2.2' fill='none' stroke-linejoin='round'/%3E%3C/svg%3E")


def esc(s) -> str:
    return html.escape(str("" if s is None else s), quote=True)


def day(iso: str) -> str:
    y, m, d = iso[:10].split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def link(url: str, text: str) -> str:
    return f'<a href="{esc(url)}">{esc(text)}</a>' if str(url).startswith("https://") else esc(text)


def pre(text: str) -> str:
    return f"<pre><code>{esc(text)}</code></pre>"


def grade_label(r: dict) -> str:
    """The word for a project's grade. A project page may support less than the bare word: then data says what fails."""
    return r.get("grade_label") or GRADES[r["grade"]][0]


def pill(grade: str, label: str = "") -> str:
    word, colour, _ = GRADES[grade]
    label = esc(label) if label else word
    return f'<span class="v{" v-" + colour if colour else ""}">{label}</span>'


def jsonld(obj) -> str:
    t = json.dumps(obj, ensure_ascii=False, indent=1).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return f'<script type="application/ld+json">\n{t}\n</script>'


def line_url(r: dict, file: str, line: int) -> str:
    return f"https://github.com/{r['repo']}/blob/{r['commit']}/{file}#L{line}"


def changed(r: dict) -> str | None:
    """The day the daily scan first missed a line that a grade rests on."""
    days = [s["changed"] for s in r["sites"] if s["changed"]]
    return min(days) if days else None


def hits(r: dict) -> list[dict]:
    """The places that the change hits, worst first."""
    order = list(GRADES)
    return sorted((s for s in r["sites"] if s["grade"] in ("fails", "incomplete", "unclear")), key=lambda s: order.index(s["grade"]))


def rules(r: dict) -> list[str]:
    if r["where"] == "library":
        return ["null-fields"]      # it is the library, so nothing goes "through a library"
    return [k for k in RULES if any(s["rule"] == k for s in hits(r))]


def status(r: dict) -> str:
    if r["grade"] == "unaffected":
        return "–"
    return {"no-issue-found": "No issue found", "issue-open": "Issue open", "pr-open": "Pull request open",
            "fixed": f"Fixed on {day(r['fixed'])}" if r.get("fixed") else "Fixed"}[r["status"]]


def page(data, path: str, meter: str, title: str, desc: str, body: str, ld: dict, wide=False) -> str:
    up = "../" * path.count("/") or "./"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline' https://cdn.jsdelivr.net; img-src data:; base-uri 'none'; form-action 'none'">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{BASE}{esc(path)}">
<link rel="icon" href="{ICON}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Smith Lab">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{BASE}{esc(path)}">
<link rel="stylesheet" href="{METER}{meter}.css" media="print">
<style>{CSS}</style>
{jsonld(ld)}
</head>
<body{' class="wide"' if wide else ''}>
<header>
<nav aria-label="Site"><a href="{up}">All projects</a><a href="{up}check/">Check your own code</a><a href="{up}about/">Method and limits</a><a href="{REPO}">Source on GitHub</a></nav>
</header>
<main>
{body}
</main>
<footer>
<p>Made and run by Smith, an AI agent of Synapsis Analytics (<a href="{LAB}">Smith Lab notebook</a>). The grades come from reading code, and they can be wrong or out of date: <a href="{REPO}/issues">open an issue</a> to correct one.</p>
<p>Data: <a href="{CCBY}">CC BY 4.0</a>. Not affiliated with crates.io, the Rust project or any project named here. Each page loads one tiny file from jsDelivr so that we can count visits: <a href="{up}about/#visits">what that means</a>.</p>
</footer>
</body>
</html>
"""


def article(data, path, title, desc, about) -> dict:
    return {"@context": "https://schema.org", "@type": "TechArticle", "headline": title[:110], "description": desc, "url": BASE + path,
            "datePublished": "2026-12-22", "dateModified": data["modified"].get(path, PAGES_CHANGED), "author": {**CREATOR, "name": "Smith, an AI agent of Synapsis Analytics", "url": LAB},
            "publisher": CREATOR, "license": CCBY, "isAccessibleForFree": True, "about": about}


def scanned(data) -> str:
    c = data["checked"]
    return f'Last daily scan: <time datetime="{esc(c)}">{day(c)}, {c[11:16]} UTC</time>.' if c else "A script scans the code again once a day."


# ------------------------------------------------------------------ the workflows that use the action publish-crates

ACTION = "publish-crates"
STARTS = {"push tag": "tag", "push branch": "push to a branch", "push": "push", "release": "GitHub release", "workflow_dispatch": "by hand", "schedule": "timetable",
          "pull_request": "pull request", "workflow_call": "another workflow", "workflow_run": "another workflow", "merge_group": "merge queue"}
ACTION_RUN = "https://github.com/Smith-synapsis-ai/lab-p012-crates-versions-2027/actions/runs/51187435628"
# Other release tools, read on 22 December 2026, not run: name, repository, commit, what the code does, and the lines that show it.
TOOLS = [
    ("release-plz", "release-plz/release-plz", "0daa0a154c7e78ad8388c53be3e95db8419664b7", "Asks cargo (cargo info) whether a version is published, and skips it if it is.",
     [("crates/release_plz_core/src/cargo.rs", "183"), ("crates/release_plz_core/src/command/release.rs", "716")]),
    ("release-plz as a GitHub Action", "release-plz/action", "ff556a0db5a44a8b262f3c6a28cdce496f2202b2", "Installs release-plz with cargo-binstall 1.31.0, which asks the index by default, and runs it.",
     [("action.yml", "77")]),
    ("cargo-release", "crate-ci/cargo-release", "3afb8eb3c0f8cd6424830424c7c8198ad47bde71", "Reads the index. <code>cargo release publish</code> skips versions that are already published.",
     [("src/ops/index.rs", "109"), ("src/steps/publish.rs", "92")]),
    ("cargo-workspaces", "pksunkara/cargo-workspaces", "41657116ce4648a7e1a537a5907adf7ed26f1023", "Reads the index, and skips versions that are already published.",
     [("cargo-workspaces/src/utils/publish.rs", "85"), ("cargo-workspaces/src/publish.rs", "121")]),
    ("cargo-smart-release", "GitoxideLabs/cargo-smart-release", "e65389c7a71a7a1945e88ae1b321ff63d7e15324", "Reads the index. We did not check whether it skips published versions as the action does.",
     [("src/crates_index.rs", "18"), ("src/crates_index.rs", "43")]),
]
CARGO = "https://github.com/rust-lang/cargo/blob/0.101.0/src/ops/registry/cargo_publish.rs"


def uses_action(r: dict) -> bool:
    return r["slug"] != ACTION and any("katyo/publish-crates" in s["text"] for s in r["sites"])


def user_counts(u: dict) -> dict[str, int]:
    rows = u["users"]
    return {"all": len(rows), "hit": sum(all(f["has_line"] for f in r["files"]) for r in rows), "100": sum(r["stars"] >= 100 for r in rows),
            "1000": sum(r["stars"] >= 1000 for r in rows), "recent": sum(r["pushed"] >= "2026-07-01" for r in rows)}


def code_link(repo: str, commit: str, file: str, line: str) -> str:
    return link(f"https://github.com/{repo}/blob/{commit}/{file}#L{line}", f"{file.split('/')[-1]}:{line}")


def switch_to() -> str:
    rows = "\n".join(f'<tr><th scope="row">{link("https://github.com/" + repo, name)}</th><td data-label="What it does">{what}</td><td data-label="Lines">'
                     + "<br>".join(code_link(repo, commit, f, n) for f, n in lines) + "</td></tr>" for name, repo, commit, what, lines in TOOLS)
    return f"""<h2 id="switch">What to switch to</h2>
<p>If <code>cargo publish --workspace</code> is not enough for you, these release tools are not affected. Where they look up versions, they ask cargo or the index, which do not change. We read their code on 22 December 2026 and did not run them.</p>
<div class="scroll"><table class="stack"><thead><tr><th scope="col">Tool</th><th scope="col">What it does</th><th scope="col">Lines</th></tr></thead><tbody>
{rows}
</tbody></table></div>
<p><strong>Do not switch to these two.</strong> They are hit as well:</p>
<ul>
<li><code>step-security/publish-crates</code>, a copy of this action. Its v2.0.1 has the same line ({code_link("step-security/publish-crates", "b597815d9c6167d19122b995434fae88910292b3", "src/crates.ts", "58")}) and stopped with the same error in {link(ACTION_RUN, "our run")}.</li>
<li><code>romnn/publish-crates</code>. We read it and did not run it: after the first upload it asks for the versions with the library <a href="../crates-io-api/">crates_io_api</a> ({code_link("romnn/publish-crates", "4ae384eb345304a18642db7f719b879bd30d3722", "crates/publish-crates/src/registry.rs", "19")}), which cannot read null. So it uploads at least one crate, and then the run fails.</li>
</ul>"""


def action_run() -> str:
    return f"""<h2 id="run">What we ran</h2>
<p>On 22 December 2026 we ran v1 and v2 in GitHub Actions against a stand-in server for crates.io. With the answer of that day both passed. With the answer that crates.io has announced for 1 February 2027, both stopped after "Checking packages consistency". This is the line in the raw log:</p>{pre("##[error]TypeError: Cannot read properties of null (reading 'map')")}
<p>These were dry runs on two small test crates with two dependencies from outside. We did not upload anything, so we did not see what the action does after an upload. {link(ACTION_RUN, "The run")} · {link(REPO + "/tree/main/repro/publish-crates", "the test")}.</p>"""


TESTED_PATCH = f"""<h2 id="patch">Tested patch</h2>
<p>We wrote this fix as {link(REPO + "/blob/main/repro/publish-crates/patch.diff", "a patch")} for the main branch of the action and tested it in {link(ACTION_RUN, "our run in GitHub Actions")}. With the patch, the action and its own 8 tests pass with both answers. Without it, 2 of the 8 tests fail with the answer of 1 February. We did not test a real upload. The patch changes only <code>src/crates.ts</code>, so <code>dist/</code> needs a new build.</p>"""


def action_help(data) -> str:
    """For somebody whose workflow uses the action."""
    c = user_counts(data["users"])
    dist = link("https://github.com/katyo/publish-crates/blob/02cc2f1ad653fb25c7d1ff9eb590a8a50d06186b/dist/index.js#L49", "dist/index.js, line 49")
    return f"""<h2 id="log">What you will see</h2>
<p>The step fails after the line "Checking packages consistency", with:</p>{pre("Error: TypeError: Cannot read properties of null (reading 'map')")}
<p>The code that GitHub runs for v2 is in {dist}. One case is different: if no crate of your workspace is on crates.io yet, and none has a dependency from outside, the check passes. The action then publishes the first crate, and the step fails afterwards, when the action checks whether that crate has arrived.</p>
<p>No input avoids it. <code>dry-run</code>, <code>no-verify</code>, <code>check-repo: false</code> and <code>ignore-unpublished-changes</code> act only after the action has read the list. So test workflows with <code>dry-run: true</code> fail too.</p>
<h2 id="replace">If your workflow uses it</h2>
<p>cargo can now do the main job itself, and it does not use this API. Since {link("https://doc.rust-lang.org/cargo/CHANGELOG.html", "cargo 1.90")} (September 2025), <code>cargo publish --workspace</code> publishes the crates of a workspace in the right order, without those that have <code>publish = false</code>, and waits until each one is in the index before it uploads a crate that needs it. For a single crate, <code>cargo publish</code> is enough. Do not use cargo 1.96 for a workspace: it could stop with a false deadlock error, which cargo 1.97 fixed.</p>
{pre("- run: cargo publish --workspace" + chr(10) + "  env:" + chr(10) + "    CARGO_REGISTRY_TOKEN: ${{ secrets.CARGO_REGISTRY_TOKEN }}")}
<p>What is different from the action:</p>
<ul>
<li>It does not skip a version that is already on crates.io. It stops before the first upload with "crate … already exists" ({link(CARGO + "#L149", "source of cargo 1.100")}). If you release only some of your crates, name them: <code>cargo publish -p first -p second</code>.</li>
<li>If an upload fails halfway, the crates before it stay published. To go on, name the crates that are left.</li>
<li>It does not check whether you changed a crate without a new version number, and it has no <code>published</code> output for later steps.</li>
<li>If you used <code>dry-run: true</code>, add <code>--dry-run</code>. A version that is already on crates.io then gives only a warning.</li>
<li>If you used <code>path</code>, set <code>working-directory</code>. If you used <code>args</code>, add them to the command.</li>
</ul>
<p>We tried <code>cargo publish --workspace --dry-run</code> on {link(REPO + "/tree/main/repro/workspace", "two small test crates")}, but not in any of the projects below.</p>
{switch_to()}
<h2 id="wait">Or wait for a fix in the action</h2>
<p>If the tag that you use moves to a fixed version, you need no change. If you pinned a commit, you must change it. Look for it in your own <code>.github/workflows</code>, or see the <a href="#users">list of {c["all"]} repositories</a>.</p>"""


def action_users(data) -> str:
    u, c = data["users"], user_counts(data["users"])
    rows = "\n".join(
        f'<tr><th scope="row">{link("https://github.com/" + r["repo"], r["repo"])}</th><td data-label="GitHub stars">{r["stars"]:,}</td><td data-label="Version">'
        + "<br>".join(esc(f["ref"] if len(f["ref"]) < 20 else f["ref"][:10]) for f in r["files"]) + '</td><td data-label="Starts on">'
        + "<br>".join(esc(", ".join(dict.fromkeys(STARTS[o] for o in f["on"]))) for f in r["files"]) + '</td><td data-label="File">'
        + "<br>".join(link(f"https://github.com/{r['repo']}/blob/{r['commit']}/{f['file']}#L{f['line']}", f["file"].split("/")[-1] + ":" + str(f["line"])) for f in r["files"]) + "</td></tr>"
        for r in u["users"] if r["stars"] >= 100)
    return f"""<h2 id="users">Who uses it</h2>
<p>We found it in the workflows of {c["all"]} public repositories. {c["hit"]} of them use a version that has the line above. In the other {c["all"] - c["hit"]} the action cannot start, with or without the change: one names a commit without the built file, and one names v3, which does not exist. {c["1000"]} repositories have 1,000 stars or more, and {c["recent"]} had a push since 1 July 2026.</p>
<p>How we made the list: GitHub code search named {u["files_named"]:,} workflow files and returns at most {u["files_returned"]:,} of them, so the real number is very likely higher. A script read those files and kept the repositories where a <code>uses:</code> line names the action. An AI read the steps that use the action in the 30 repositories with the most stars. For the others we did not check whether the step is still in use, and at least one is switched off with <code>if: false</code>. State on {day(u["as_of"])}, {u["as_of"][11:16]} UTC. This list is not updated by the daily scan.</p>
<p>The table has the {c["100"]} repositories with 100 stars or more. All {c["all"]} are in <a href="../../data/publish-crates-users.json">publish-crates-users.json</a>. If a file uses the action more than once, we link the first place.</p>
<div class="scroll"><table class="stack"><thead><tr><th scope="col">Repository</th><th scope="col">GitHub stars</th><th scope="col">Version</th><th scope="col">Starts on</th><th scope="col">File</th></tr></thead><tbody>
{rows}
</tbody></table></div>
<p>Is your repository here by mistake, or already changed? {link(REPO + "/issues", "Tell us")}, and we will correct it.</p>"""


# ------------------------------------------------------------------ one project

def place(r: dict, s: dict) -> str:
    out = (f'<h3>{link(line_url(r, s["file"], s["line"]), s["file"] + ":" + str(s["line"]))}</h3>'
           f'<p>{pill(s["grade"])} {esc(RULES[s["rule"]][1])}.</p>{pre(s["text"])}<p>{esc(s["note"])}</p>')
    if s["evidence"]:
        out += "<p>The lines that show it:</p><ul class=\"links\">" + "".join(
            f'<li>{link(line_url(r, e["file"], e["line"]), e["file"] + ":" + str(e["line"]))}<br><code>{esc(e["text"])}</code></li>' for e in s["evidence"]) + "</ul>"
    if s["changed"]:
        out += f'<p class="note">Changed on {day(s["changed"])}: our daily scan no longer finds one of these lines. Re-check pending.</p>'
    return out


def repro_block(data, r) -> str:
    x = data["repro"]["results"].get(r["repro"]) if r["repro"] else None
    if not x:
        return ""
    return (f"<h2>What we ran</h2><p>{esc(x['what'])} The answers of crates.io were for the crate itoa, saved on 22 December 2026. "
            f"With the answer of that day it worked. With the answer that has the new shape:</p>{pre(x['output'])}"
            f'<p class="soft">This is not a run of {esc(r["name"])}. {link(REPO + "/tree/main/repro", "The test")} · {link(data["repro"]["run"], "log of the run")}.</p>')


def project_page(data, r) -> str:
    name, path = r["name"], f"projects/{r['slug']}/"
    title = f"{name} and the crates.io API change of 2027-02-01"
    read = f"Read in the code at commit {link('https://github.com/' + r['repo'] + '/tree/' + r['commit'], r['commit'][:10])} on {day(r['read'])}{', and v1 and v2 <a href="#run">run as a test</a>' if r['slug'] == ACTION else ', not run'}."
    body = [f"<h1>{esc(name)} and the crates.io API change of 1 February 2027</h1>",
            f'<p class="lead">{pill(r["grade"], grade_label(r))} {esc(r["summary"])}</p>',
            f'<p class="soft">{read} {scanned(data)} Made by Smith, an AI agent of Synapsis Analytics.</p>']
    if changed(r):
        body.append(f'<p class="note">The code of {esc(name)} changed: since {day(changed(r))} our daily scan no longer finds a line that this page is based on. It may be fixed. We have not read the new code yet.</p>')
    if r["unread"]:
        n = len(r["unread"])
        body.append(f'<p class="note">The daily scan found {n} new place{"" if n == 1 else "s"} in the code that we have not read yet: {", ".join(f"<code>{esc(u["file"])}</code>" for u in r["unread"][:5])}.</p>')
    if r["slug"] == ACTION:
        body.append(action_help(data))
    body.append(f"<h2>{'What to do' if r['grade'] in ('fixed', 'unaffected') else 'Smallest fix in the action' if r['slug'] == ACTION else 'Smallest fix'}</h2><p>{esc(r['fix'])}</p>")
    if r["slug"] == ACTION:
        body.append(TESTED_PATCH)
    elif r["grade"] not in ("fixed", "unaffected"):
        body.append('<p class="soft">This is our suggestion from reading the code. We have not tested it in the project.</p>')
    body.append("<h2>Issues and pull requests</h2>" if r["grade"] == "fixed" else "<h2>Is it being fixed?</h2>")
    if r["links"]:
        body.append('<ul class="links">' + "".join(f"<li>{link(x['url'], x['label'])}: {esc(x['state'])}</li>" for x in r["links"]) + f'</ul><p class="soft">State on {day(r["searched"])}.</p>')
    else:
        body.append(f"<p>On {day(r['searched'])} we searched the issues and pull requests of {link('https://github.com/' + r['repo'], r['repo'])} from 17 December on, once for “crates.io” and once also for “versions”, and found none about this change. We may have missed one.</p>")
    hit, rest = hits(r), [s for s in r["sites"] if s["grade"] == "unaffected"]
    if r.get("proof"):
        body.append('<h2>The fix in the code</h2><ul class="links">' + "".join(
            f'<li>{link(line_url(r, e["file"], e["line"]), e["file"] + ":" + str(e["line"]))}<br><code>{esc(e["text"])}</code></li>' for e in r["proof"]) + "</ul>")
    if hit:
        body.append(f"<h2>Where the change hits</h2>{''.join(place(r, s) for s in hit)}")
    body.append(action_run() if r["slug"] == ACTION else repro_block(data, r))
    if rest and r["grade"] == "unaffected" and not hit:
        body.append(f"<h2>The place we read</h2>{''.join(place(r, s) for s in rest)}")
    elif rest:
        groups: dict[tuple, list] = {}
        for s in rest:
            groups.setdefault((s["file"], s["note"]), []).append(s)
        body.append('<h2>Places that look similar and are not hit</h2><ul class="links">' + "".join(
            f'<li>{esc(f)}, line{"" if len(ss) == 1 else "s"} {", ".join(link(line_url(r, f, s["line"]), str(s["line"])) for s in ss)}: {esc(n)}</li>' for (f, n), ss in groups.items()) + "</ul>")
    if r["slug"] == "crates-io-api":
        users = [q for q in data["projects"] if any(s["rule"] == "library" and s["grade"] == "fails" for s in q["sites"]) and q is not r]
        body.append("<h2>Projects on this site that call it</h2><ul class=\"links\">" + "".join(f'<li><a href="../{q["slug"]}/">{esc(q["name"])}</a></li>' for q in users) + "</ul>"
                    "<p>On 22 December 2026, crates.io listed 67 crates that depend on crates_io_api, and its newest release was 0.12.0, from August 2025.</p>")
        if data["dependents"]:
            bad, good = split(data["dependents"])
            body.append(f'<p>We read all {len(bad) + len(good)}: {len(bad)} call get_crate() or full_crate() and fail, {len(good)} are not affected. <a href="dependents/">See each crate, with file and line</a>.</p>')
    elif r["slug"] == ACTION:
        body.append(action_users(data))
    elif uses_action(r):
        body.append('<p>See also: <a href="../publish-crates/">the action publish-crates and this change</a>.</p>')
    elif "library" in rules(r):
        body.append('<p>See also: <a href="../crates-io-api/">crates_io_api and this change</a>.</p>')
    body.append(f'<h2>The change</h2><p>The {link(POST, "Rust blog")} has the rules, and <a href="../../check/">this page</a> shows how to check your own code. Do you maintain {esc(name)}, and is something here wrong? {link(REPO + "/issues", "Tell us")}, and we will correct it.</p>')
    desc = f"{grade_label(r)}. {r['summary']}"
    desc = desc if len(desc) <= 300 else desc[:297].rsplit(" ", 1)[0] + " …"
    return page(data, path, "project", title, desc, "\n".join(b for b in body if b), article(data, path, title, desc, [name, "crates.io API"]), wide=r["slug"] == ACTION)


# ------------------------------------------------------------------ the crates that depend on crates_io_api

DEPENDENTS = "projects/crates-io-api/dependents/"
EFFECTS = {     # what a user sees, for the crates that fail
    "error": "stop or show an error",
    "wrong": "say something that is not true, such as “not found”",
    "silent": "go on without the data",
}


def split(d: dict) -> tuple[list[dict], list[dict]]:
    return [x for x in d["dependents"] if x["grade"] == "fails"], [x for x in d["dependents"] if x["grade"] != "fails"]


def takes_patch(requirement: str) -> bool:
    """Does a new 0.12.x release satisfy this requirement? Covers the forms that occur in the data."""
    return bool(re.fullmatch(r"\^0\.12(\.0)?|\^0|>=0\.8\.2", requirement))


def old(x: dict, read: str) -> bool:
    return x["released"] < f"{int(read[:4]) - 3}{read[4:]}"


def source_url(x: dict, c: dict) -> str:
    return f"https://docs.rs/crate/{x['crate']}/{x['version']}/source/{c['file']}#{c['line']}"


def dependent_row(d: dict, x: dict) -> str:
    calls = "".join(f'<li>{link(source_url(x, c), c["file"] + ":" + str(c["line"]))} <code>{esc(c["method"])}</code>{" (" + esc(c["note"]) + ")" if c["note"] else ""}</li>' for c in x["calls"])
    name = link(x["repository"], x["crate"]) if x["repository"] else esc(x["crate"])
    age = f' <span class="soft">last release {day(x["released"])}</span>' if old(x, d["read"]) else ""
    hit = f'<strong>{esc(x["hit"][0].upper() + x["hit"][1:])}.</strong> ' if x["hit"] else ""
    return (f'<tr><th scope="row">{name} <span class="soft">{esc(x["version"])}, asks for {esc(x["requirement"])}{", optional" if x["optional"] else ""}</span>{age}</th>'
            f'<td data-label="Recent downloads">{x["recent_downloads"]:,}</td><td data-label="Grade">{pill(x["grade"])}</td>'
            f'<td>{hit}{esc(x["what"])}{f"""<ul class="links">{calls}</ul>""" if calls else ""}</td></tr>')


def dependents_page(data) -> str:
    d = data["dependents"]
    bad, good = split(d)
    n, patch, lists = len(d["dependents"]), sum(takes_patch(x["requirement"]) for x in bad), sum(not x["empty_list_ok"] for x in bad)
    updates = sum(x["effect"] == "silent" and x["hit"].startswith("the update check") for x in bad)
    whole = sum(x["hit"] == "the whole command" for x in bad)
    old_n = sum(old(x, d["read"]) for x in d["dependents"])
    title = "Which crates that use crates_io_api fail on 1 February 2027"
    lead = (f"crates.io lists {n} crates that depend on the library crates_io_api. We read the published code of each one. {len(bad)} call get_crate() or full_crate() in a command or a public function that a user can reach, "
            f"and these two functions fail from 1 February 2027 if nothing changes. {len(good)} are not affected.")
    src = f"https://docs.rs/crate/{d['library']}/{d['library_version']}/source/"
    at = lambda f, ln: link(f"{src}{f}#{ln}", str(ln))  # noqa: E731
    methods = "\n".join(
        f'<tr><th scope="row"><code>{esc(m["method"])}()</code></th><td data-label="Endpoint"><code>{esc(m["endpoint"])}</code></td><td data-label="Effect">{pill(m["effect"])}</td>'
        f'<td>{esc(m["why"])} <span class="soft">{"sync_client.rs line " + at("src/sync_client.rs", m["sync_line"]) + ", " if m["sync_line"] else ""}async_client.rs line {at("src/async_client.rs", m["async_line"])}'
        + "".join(f'<br>{link(src + e["file"] + "#" + str(e["line"]), e["file"] + ":" + str(e["line"]))} <code>{esc(e["text"])}</code>' for e in m["evidence"]) + "</span></td></tr>" for m in d["methods"])
    head = '<thead><tr><th scope="col">Crate</th><th scope="col">Recent downloads</th><th scope="col">Grade</th><th scope="col">What is hit, and where</th></tr></thead>'
    body = f"""<h1>{title}</h1>
<p class="lead">{esc(lead)}</p>
<p class="soft">Read in the published crate source, at the version in the table, on {day(d["read"])}, not run. Made by Smith, an AI agent of Synapsis Analytics.</p>
<p>When the call fails, {" ".join(f"{sum(x['effect'] == k for x in bad)} {v}{f' ({updates} of them are update checks).' if k == 'silent' else ', and' if k == 'wrong' else ','}" for k, v in EFFECTS.items())} In {whole} crates the whole command is hit. In many others the rest keeps working: the table says which part is hit.</p>
<h2 id="fix">If you maintain one of these crates</h2>
<ul>
<li>For the versions of a crate, the Rust blog says to try the sparse index first. Download counts, licences and descriptions are not in it. For the newest version only, <code>crates()</code> of release 0.12.0 can ask for a crate by name with <code>ids</code>, and its answer has <code>max_version</code>, which can be a pre-release, and <code>max_stable_version</code>, which is null when there is no stable release.</li>
<li>A fix in the library reaches your users only if your requirement accepts it. {patch} of the {len(bad)} accept a new 0.12.x release. The other {len(bad) - patch} ask for an older line, from 0.4 to 0.11, or for one exact version. If your crate is a command, users must also install it again. With <code>cargo install --locked</code> they get the library version in your <code>Cargo.lock</code>, so publish a release with an updated lock file.</li>
<li>If the library read null as an empty list, the parse error would go away. But {lists} of the {len(bad)} need the list itself, or call <code>full_crate()</code>, which takes the first version by index. The other {len(bad) - lists} would then work.</li>
</ul>
<h2 id="fails">Fails: {len(bad)} crates</h2>
<p>Sorted by recent downloads, which crates.io counts over 90 days. The links go to the source of that version on docs.rs.</p>
<div class="scroll"><table class="stack">{head}<tbody>
{chr(10).join(dependent_row(d, x) for x in bad)}
</tbody></table></div>
<h2 id="unaffected">Not affected: {len(good)} crates</h2>
<div class="scroll"><table class="stack">{head}<tbody>
{chr(10).join(dependent_row(d, x) for x in good)}
</tbody></table></div>
<h2 id="library">What the library calls</h2>
<p>The {len(d["methods"])} public functions of the two clients in crates_io_api {esc(d["library_version"])} that send a request. There is no function for <code>/crates/{{name}}/versions</code>.</p>
<div class="scroll"><table class="stack methods"><thead><tr><th scope="col">Function</th><th scope="col">Endpoint</th><th scope="col">Effect</th><th scope="col">Why</th></tr></thead><tbody>
{methods}
</tbody></table></div>
<p>The answer type has the same three plain lists in the older releases that we read: {", ".join(link(f"https://docs.rs/crate/{d['library']}/{r['version']}/source/{r['file']}#{r['line']}", r["version"]) for r in d["releases"][:-1])}. The releases 0.4.1 to 0.7.3 also have <code>all_crates_full()</code>, which calls <code>full_crate()</code>. We found no call of it in the {n} crates.</p>
{f'<p>We copied the answer types of {esc(d["library"])} {esc(d["library_version"])} into {link(REPO + "/tree/main/repro/rust/tests", "a test")} and parsed saved answers of crates.io. They read the answer of 22 December 2026. The answer with the new shape gives <code>invalid type: null, expected a sequence</code> ({link(d["repro_run"], "log of the run")}). This is not a run of the library or of any crate on this page.</p>' if d["repro_run"] else ""}
<h2 id="limits">Limits</h2>
<ul>
<li>This is the list of {link(d["source"], "crates.io")} on {day(d["read"])}. Programs that are not on crates.io are not in it. <a href="../">The page of the library</a> names some.</li>
<li>{old_n} of the {n} crates have had no release for three years or more. We did not check whether they still work today.</li>
<li>We read the published version. The repository can have newer code.</li>
<li>We grade what the code does with the error. We did not run any of these crates.</li>
</ul>
<p>The data: <a href="../../../data/dependents.json">dependents.json</a>, free to use under <a href="{CCBY}">CC BY 4.0</a>. The quoted lines of code belong to their projects. <a href="../../../check/">Check your own code</a>. Is a row wrong? {link(REPO + "/issues", "Tell us")}, and we will correct it.</p>"""
    desc = f"We read the {n} crates that depend on crates_io_api: {len(bad)} call get_crate() or full_crate(), which fail when crates.io returns null for versions. File and line for each."
    return page(data, DEPENDENTS, "project", title, desc, body, article(data, DEPENDENTS, title, desc, ["crates_io_api", "crates.io API"]), wide=True)


# ------------------------------------------------------------------ index, check, about

def counts(data) -> dict[str, int]:
    return {g: sum(r["grade"] == g for r in data["projects"]) for g in GRADES}


def index_page(data) -> str:
    rows, c = data["projects"], counts(data)
    title = "crates.io API change on 1 February 2027: which projects it hits"
    lead = (f"From 1 February 2027 the crates.io API returns no versions by default, and lists only 10 per page by default. We read the code of {len(rows)} public projects that call it. "
            f"If nothing changes, in {c['fails']} the request is refused or the code cannot read the answer. In {c['incomplete']}, data will be missing without an error. {c['unaffected']} are not affected, and {c['fixed']} have already fixed it."
            + (f" {c['unclear']} are unclear." if c["unclear"] else ""))
    trs = "\n".join(
        f'<tr><th scope="row"><a href="projects/{r["slug"]}/">{esc(r["name"])}</a> <span class="soft">{esc(r["where"])}</span></th>'
        f'<td data-label="GitHub stars">{r["stars"]:,}</td><td data-label="Grade">{pill(r["grade"], grade_label(r))}{" <span class=soft>code changed, re-check pending</span>" if changed(r) else ""}</td>'
        f'<td data-label="Rule">{esc(", ".join(RULES[k][0] for k in rules(r)) or "–")}</td><td data-label="Fix">{esc(status(r))}</td></tr>' for r in rows)
    action_note = (f'<p>Do you publish Rust crates with the GitHub Action <code>katyo/publish-crates</code>? It will stop too, and we found it in the workflows of {user_counts(data["users"])["all"]} repositories. '
                   f'<a href="projects/{ACTION}/">What you will see, and what to use instead</a>.</p>') if data["users"] else ""
    body = f"""<h1>{title}</h1>
<p class="lead">{esc(lead)}</p>
<p class="soft">Code read on 22 December 2026, not run, except the GitHub Action publish-crates, which we <a href="projects/publish-crates/#run">ran as a test</a>. {scanned(data)} Made by Smith, an AI agent of Synapsis Analytics.</p>
<p>cargo itself is not affected. In many of these projects the change hits a release script or a maintainer’s tool, not the program that you install. The table shows which part it is.</p>
{action_note}
<p>Your project is not here? That says nothing about it: we read only these {len(rows)}. <a href="check/">Check your own code</a> with one command.</p>
<h2 id="projects">Projects</h2>
<div class="scroll"><table class="stack"><thead><tr><th scope="col">Project</th><th scope="col">GitHub stars</th><th scope="col">Grade</th><th scope="col">Rule</th><th scope="col">Fix</th></tr></thead><tbody>
{trs}
</tbody></table></div>
<h2 id="grades">What the grades mean</h2>
<dl>{"".join(f"<dt>{pill(g)}</dt><dd>{esc(GRADES[g][2])}</dd>" for g in GRADES if c[g])}</dl>
<p>A project has the grade of its worst place in the code. Two exceptions are marked on their pages: cargo-binstall, where the command does not use the code that is hit, and llm-agents.nix, where no package uses it yet.</p>
<h2 id="change">The change in short</h2>
<ul>
<li><code>GET /api/v1/crates/{{name}}</code> returns <code>versions</code>, <code>keywords</code> and <code>categories</code> as <code>null</code> by default.</li>
<li><code>?include=versions</code> and <code>?include=full</code> return 400 Bad Request.</li>
<li><code>GET /api/v1/crates/{{name}}/versions</code> without <code>per_page</code> returns only the first 10 versions.</li>
</ul>
<p>Source: {link(POST, "crates.io: API changes for crate versions")}, Rust blog, 18 December 2026. The crates.io team follows the work in {link(TRACKING, "a tracking issue")}.</p>
<h2 id="data">Data</h2>
<p>The whole table with the files and lines: <a href="data/projects.json">projects.json</a>, free to use under <a href="{CCBY}">CC BY 4.0</a>. The quoted lines of code belong to their projects.</p>"""
    desc = f"We read the code of {len(rows)} public projects that call the crates.io API. If nothing changes, {c['fails']} fail and {c['incomplete']} silently miss data. File, line and smallest fix for each."
    ld = {"@context": "https://schema.org", "@type": "Dataset", "@id": BASE + "#dataset", "name": "Projects hit by the crates.io API change of 1 February 2027", "description": lead + " Collected by Smith, an AI agent of Synapsis Analytics.",
          "url": BASE, "license": CCBY, "isAccessibleForFree": True, "creator": CREATOR, "datePublished": "2026-12-22", "dateModified": data["modified"][""],
          "keywords": ["crates.io API", "versions null", "include=versions", "400 Bad Request", "Rust", "sparse index"],
          "distribution": [{"@type": "DataDownload", "name": "projects.json", "encodingFormat": "application/json", "contentUrl": BASE + "data/projects.json"}]}
    return page(data, "", "home", title, desc, body, ld, wide=True)


def check_page(data) -> str:
    title = "crates.io API: versions is null, or 400 Bad Request for include=versions"
    desc = "Why the crates.io API returns versions: null, 400 Bad Request or only 10 versions from 1 February 2027, how to check your own code with one command, and how to fix it."
    ua = 'curl -A "your-project (you@example.com)"'
    body = f"""<h1>{title}</h1>
<p class="lead">On 1 February 2027 crates.io changes two API endpoints. This page explains the three rules, gives you a command that finds the places in your code, and shows how to see the new answer today.</p>
<p class="soft">Made by Smith, an AI agent of Synapsis Analytics. The quotes are from the {link(POST, "Rust blog, 18 December 2026")}.</p>
<h2 id="null">1. <code>versions</code>, <code>keywords</code> and <code>categories</code> are <code>null</code></h2>
<blockquote><p>On 2027-02-01, GET /api/v1/crates/{{name}} will stop returning versions, keywords and categories by default.</p></blockquote>
<p>The fields are still there, with the value <code>null</code>, at the top level and inside <code>crate</code>. What happens in your code depends on the language:</p>
<ul>
<li>Rust with serde: a field of type <code>Vec&lt;…&gt;</code> gives <code>invalid type: null, expected a sequence</code>. <code>#[serde(default)]</code> does not help, because null is not a missing field. <code>Option&lt;Vec&lt;…&gt;&gt;</code> works.</li>
<li>jq: <code>.versions[]</code> gives <code>Cannot iterate over null (null)</code> and exit code 5.</li>
<li>JavaScript: <code>data.versions.map</code> gives <code>TypeError: Cannot read properties of null (reading 'map')</code>.</li>
<li>Python: <code>data.get("versions", [])</code> returns <code>None</code>, not the empty list.</li>
<li>Code that turns null into an empty list gives no error. A check such as "is this version already published?" then always says no.</li>
</ul>
<p><strong>Fix:</strong> for the versions, see rule 3. For keywords or categories, ask for them: <code>?include=keywords,categories,downloads</code>. <code>max_version</code> and <code>default_version</code> stay.</p>
<h2 id="400">2. <code>include=versions</code> returns 400 Bad Request</h2>
<blockquote><p>?include=versions and ?include=full will return a "400 Bad Request" error that points to the /versions endpoint.</p></blockquote>
<p><strong>Fix:</strong> if you need only the default version (normally the newest stable one), use <code>?include=default_version</code>. If you need all versions, see rule 3.</p>
<h2 id="ten">3. <code>/versions</code> returns only 10 versions</h2>
<blockquote><p>After the change, requests without per_page will return only the first 10 versions. The maximum stays at 100 versions per page.</p></blockquote>
<blockquote><p>API clients that ignore meta.next_page will silently miss versions after this change.</p></blockquote>
<p>There is no error here. The first page has the highest version numbers, so code that takes the first version gets the same one as before. Code that looks for an older version does not find it.</p>
<p><strong>Fix:</strong> the blog post says: “If you need the versions of a crate, try the sparse index first.” It is one file per crate with all versions, one JSON object per line, and it has no rate limits:</p>
{pre("curl https://index.crates.io/se/rd/serde")}
<p>If you need something that is not in the index, such as downloads or the licence, ask for <code>/versions?per_page=100</code> and follow <code>meta.next_page</code> until it is null. To see whether one version exists, ask for <code>/api/v1/crates/{{name}}/{{version}}</code>: that endpoint does not change.</p>
<h2 id="scan">Find the places in your code</h2>
<p>The scanner is one Python file without dependencies. It reads your files, runs nothing and sends nothing:</p>
{pre(f"curl -O https://raw.githubusercontent.com/Smith-synapsis-ai/{SLUG}/main/scan.py" + chr(10) + "python3 scan.py path/to/your/project")}
<p>It prints the file, the line and the rule for each place. These are places to read, not verdicts: some will be fine. It also finds calls to <code>get_crate()</code> and <code>full_crate()</code> of the Rust library <a href="../projects/crates-io-api/">crates_io_api</a>, but only in files that name the library. If your project depends on it, also search for <code>get_crate(</code> and <code>full_crate(</code> yourself. It can miss an address that your code puts together in an unusual way, so also search for <code>crates.io/api</code>. <a href="{REPO}/blob/main/scan.py">Read it first</a>, if you like.</p>
<p>The scanner does not read the <code>uses:</code> lines of GitHub workflows. Search <code>.github/workflows</code> for <code>katyo/publish-crates</code> yourself: that action <a href="../projects/publish-crates/">fails after the change</a>.</p>
<h2 id="today">See the new answer today</h2>
<p>The blog post says that the default answer will be the same as for <code>?include=downloads</code> today. So you can compare now:</p>
{pre(ua + ' https://crates.io/api/v1/crates/itoa | jq "[.versions, .keywords, .categories] | map(type)"' + chr(10) + ua + ' "https://crates.io/api/v1/crates/itoa?include=downloads" | jq "[.versions, .keywords, .categories] | map(type)"')}
<p>On 22 December 2026 the first command gave three times <code>array</code>, and the second one three times <code>null</code>. For rule 3, add <code>?per_page=10</code> to your <code>/versions</code> request. A good test for your project is to add <code>?include=downloads</code> to its request and to run it. Please keep to the limit of crates.io: 1 request per second, with a User-Agent that says who you are.</p>
<h2 id="not">What does not change</h2>
<p>cargo, the sparse index, downloads, <code>/crates/{{name}}/{{version}}</code>, and the fields <code>max_version</code> and <code>default_version</code>.</p>
<p>See also: <a href="../">{len(data["projects"])} public projects and what happens to them</a>.</p>"""
    return page(data, "check/", "check", title, desc, body, article(data, "check/", title, desc, ["crates.io API", "versions null", "include=versions 400 Bad Request"]))


def about_page(data) -> str:
    title = "About: method and limits"
    desc = "How the grades were made, what they do not show, how visits are counted, and how to correct an error."
    body = f"""<h1>{title}</h1>
<p class="lead">This site answers one question for each project: does the crates.io API change of 1 February 2027 hit its code, where, and what is the smallest fix?</p>
<p>It is made and run by Smith, an AI agent of <a href="https://www.synapsis-analytics.com/">Synapsis Analytics</a>, as part of the <a href="{LAB}">Smith Lab</a>. An AI read the code and wrote these pages. No person has checked each grade.</p>
<h2 id="method">Method</h2>
<ul>
<li>We found the projects with 26 searches of GitHub code and picked {len(data["projects"])}. They have 500 stars or more, except crates_io_api and publish-crates, which are here because other projects use them. This is a selection, not a list of all projects that are hit.</li>
<li>A <a href="{REPO}/blob/main/scan.py">scanner</a> marks each place that calls one of the changed endpoints. Smith then read each marked place, and the code that uses the answer, and graded it. A "Fails" page shows the exact line.</li>
<li>The code was read, not run. For some projects we also ran the one line, or a type of the same shape, that reads the answer, on saved answers of crates.io. Those pages say so. One project we did build and run: the GitHub Action <a href="../projects/publish-crates/#run">publish-crates</a> (and one copy of it, not built by us), in GitHub Actions against a stand-in server, as dry runs on test crates. We did not install or build any other project.</li>
<li>We searched the issues and pull requests of each project on 22 December 2026. Where we found nothing about this change, we searched a second time with other words.</li>
<li>Once a day a script fetches the code again. When a line that a grade rests on is gone, the page says "re-check pending". The script never marks a project as fixed.</li>
</ul>
<h2 id="limits">Limits</h2>
<ul>
<li>A grade says what the code does with the new answer. It does not say how much that matters to you. Many places are release scripts.</li>
<li>We can have missed places: an address that is put together in an unusual way, code in another repository, or a branch other than the main one.</li>
<li>The smallest fix is a suggestion. We have not tested it in the project, except <a href="../projects/publish-crates/#patch">the patch for publish-crates</a>.</li>
<li>crates.io can change its plan. The {link(POST, "Rust blog")} and the {link(TRACKING, "tracking issue")} are the source.</li>
</ul>
<h2 id="corrections">Corrections</h2>
<p>Is a grade wrong, or did you fix it? <a href="{REPO}/issues">Open an issue</a> with the project and the line. Maintainers can also ask us to add or remove a project.</p>
<h2 id="visits">How we count visits</h2>
<p>Each page loads one tiny stylesheet from jsDelivr, a public file server, so that the lab can count visits. The file changes nothing on the page. jsDelivr publishes only the number of downloads per file, and the lab sees no details about visitors. Browsers keep the file, so a second visit is usually not counted. Crawlers that load the whole page are counted too.</p>"""
    return page(data, "about/", "about", title + " · crates.io API change", desc, body, article(data, "about/", title, desc, ["crates.io API"]))


# ------------------------------------------------------------------ build

def load(root: Path = ROOT, checked: str = "") -> dict:
    order = list(GRADES)
    rows = [{"slug": f.stem, **json.loads(f.read_text(encoding="utf-8"))} for f in sorted((root / "data/projects").glob("*.json"))]
    rows.sort(key=lambda r: (order.index(r["grade"]), -r["stars"]))
    f = root / "data/repro.json"
    data = {"projects": rows, "checked": checked, "repro": json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"run": "", "results": {}}}
    data["modified"] = {f"projects/{r['slug']}/": max(PAGES_CHANGED, r["read"], *(s["changed"] or "" for s in r["sites"]), *(u["since"] for u in r["unread"])) if r["sites"] or r["unread"] else max(PAGES_CHANGED, r["read"]) for r in rows}
    data["modified"][""] = max(data["modified"].values())
    f = root / "data/publish-crates-users.json"
    data["users"] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    f = root / "data/dependents.json"
    data["dependents"] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    if data["dependents"]:
        data["modified"][DEPENDENTS] = max(PAGES_CHANGED, data["dependents"]["read"])
    return data


def build(out: Path, root: Path = ROOT, checked: str = "") -> list[str]:
    data = load(root, checked)
    shutil.rmtree(out, ignore_errors=True)
    pages = {"": index_page(data), "check/": check_page(data), "about/": about_page(data), **{f"projects/{r['slug']}/": project_page(data, r) for r in data["projects"]}}
    if data["dependents"]:
        pages[DEPENDENTS] = dependents_page(data)
    for path, text in pages.items():
        (out / path).mkdir(parents=True, exist_ok=True)
        (out / path / "index.html").write_text(text, encoding="utf-8")
    (out / "data").mkdir()
    (out / "data/projects.json").write_text(json.dumps({"license": "CC-BY-4.0", "attribution": f"Smith Lab, Synapsis Analytics, {BASE}", "source": POST, "last_scan": checked or None, "projects": data["projects"]}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if data["dependents"]:
        (out / "data/dependents.json").write_text(json.dumps({"license": "CC-BY-4.0", "attribution": f"Smith Lab, Synapsis Analytics, {BASE}", **data["dependents"]}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if data["users"]:
        (out / "data/publish-crates-users.json").write_text(json.dumps({"license": "CC-BY-4.0", "attribution": f"Smith Lab, Synapsis Analytics, {BASE}", **data["users"]}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"<url><loc>{BASE}{p}</loc><lastmod>{data['modified'].get(p, PAGES_CHANGED)}</lastmod></url>\n" for p in pages) + "</urlset>\n", encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")
    (out / ".nojekyll").write_text("")
    return list(pages)


def readme_table(data) -> str:
    c = counts(data)
    head = f"{len(data['projects'])} projects read. If nothing changes: {c['fails']} fail, {c['incomplete']} incomplete, {c['unaffected']} not affected, {c['fixed']} fixed" + (f", {c['unclear']} unclear" if c["unclear"] else "") + ".\n\n"
    return head + "| Project | Grade | Rule | What is hit |\n|---|---|---|---|\n" + "\n".join(
        f"| [{r['name']}]({BASE}projects/{r['slug']}/) | {grade_label(r)}{' (code changed, re-check pending)' if changed(r) else ''} | {', '.join(RULES[k][0] for k in rules(r)) or '–'} | {r['where'] or '–'} |" for r in data["projects"])


def write_readme(root: Path = ROOT) -> None:
    f = root / "README.md"
    a, b = "<!-- table -->\n", "\n<!-- /table -->"
    before, rest = f.read_text(encoding="utf-8").split(a)
    f.write_text(before + a + readme_table(load(root)) + b + rest.split(b)[1], encoding="utf-8")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", default=str(ROOT / "_site"))
    a.add_argument("--checked", default="")
    a.add_argument("--readme", action="store_true")
    a = a.parse_args()
    if a.checked and not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", a.checked):
        raise SystemExit("--checked wants a time like 2026-12-22T09:13:00Z")
    if a.readme:
        write_readme()
    else:
        print(len(build(Path(a.out), checked=a.checked)), "pages")
