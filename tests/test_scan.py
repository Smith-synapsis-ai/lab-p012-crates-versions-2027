"""Controls for each rule of scan.py: code that must be found, and similar code that must not."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import scan  # noqa: E402


def found(text):
    return [(s["rule"], s["line"]) for s in scan.scan_text(text)]


HIT = {
    "rust-null": ("null-fields", 'let u = format!("https://crates.io/api/v1/crates/{name}");\nstruct R { versions: Vec<V> }'),
    "rust-base": ("null-fields", 'const API: &str = "https://crates.io/api/v1";\nlet u = format!("{API}/crates/{name}");\nlet v = data["versions"];'),
    "python-null": ("null-fields", 'r = get(f"https://crates.io/api/v1/crates/{name}")\nfor v in r.get("versions", []):\n    pass'),
    "js-null": ("null-fields", 'const r = await get(`https://crates.io/api/v1/crates/${encodeURIComponent(name)}`);\nr.versions.map(f);'),
    "js-keywords": ("null-fields", 'const r = await get(`https://crates.io/api/v1/crates/${name}`);\nshow(r.crate.keywords);'),
    "ruby-null": ("null-fields", 'get("https://crates.io/api/v1/crates/#{name}")\nraw["versions"].map'),
    "go-null": ("null-fields", 'u := "https://crates.io/api/v1/crates/" + name\ntype T struct { V []V `json:"versions"` }'),
    "csharp-null": ("null-fields", 'const string ApiUrl = "https://crates.io/api/v1";\nnew Uri($"{GetApiUrl()}/crates/{packageId}");\nmanifest.versions.Any();'),
    "shell-null": ("null-fields", "curl -s \"https://crates.io/api/v1/crates/$CRATE\" | jq -r '.versions[].num'"),
    "yaml-null": ("null-fields", "run: curl https://crates.io/api/v1/crates/foo | jq '.versions[0].num'"),
    "include-url": ("include-400", 'fetch(`https://crates.io/api/v1/crates/${c}?include=versions,downloads`)'),
    "include-full": ("include-400", 'get("https://crates.io/api/v1/crates/serde?include=full")'),
    "include-params": ("include-400", 'API = "https://crates.io/api/v1"\nget(API + "/crates/" + n, params={"include": "keywords,versions"})'),
    "page-rust": ("versions-page", 'format!("https://crates.io/api/v1/crates/{name}/versions")'),
    "page-go": ("versions-page", 'fmt.Sprintf("https://crates.io/api/v1/crates/%s/versions", c)'),
    "page-join": ("versions-page", 'u = "https://crates.io/api/v1/crates/" + name + "/versions"'),
    "page-shell": ("versions-page", "curl https://crates.io/api/v1/crates/$P/versions | jq '.versions[]'"),
    "library-get": ("library", "use crates_io_api::SyncClient;\nlet k = client.get_crate(name)?;"),
    "library-full": ("library", "let c = crates_io_api::AsyncClient::new(a, d)?;\nc.full_crate(n, true).await?;"),
}
MISS = {
    "max-version-only": 'r = get(f"https://crates.io/api/v1/crates/{name}")\nprint(r["crate"]["max_version"])',
    "one-version": 'get(f"https://crates.io/api/v1/crates/{name}/{version}")\nr["versions"]',
    "one-version-ruby": 'get("https://crates.io/api/v1/crates/#{name}/#{version}/download")\nr["versions"]',
    "download": 'get(f"https://crates.io/api/v1/crates/{name}/{version}/download")\nr["versions"]',
    "empty-include": 'get(f"https://crates.io/api/v1/crates/{name}?include=")\nr["versions"]',
    "default-version": 'get(f"https://crates.io/api/v1/crates/{name}?include=default_version,downloads")\nr["versions"]',
    "include-other-endpoint": 'get("https://crates.io/api/v1/crates/serde/downloads?include=versions")',
    "paged": 'get(f"https://crates.io/api/v1/crates/{name}/versions?per_page=100")',
    "paged-params": 'get(f"https://crates.io/api/v1/crates/{name}/versions",\n    params={"per_page": 100})',
    "search": 'get(f"https://crates.io/api/v1/crates?q={q}&per_page=10")\nr["versions"]',
    "web-page": 'API = "https://crates.io/api/v1/summary"\nlink = f"https://crates.io/crates/{name}"\nr["versions"]',
    "folder": 'API = "https://crates.io/api/v1/summary"\npath = "crates/core/src"\nr["versions"]',
    "other-registry": 'get(f"https://registry.npmjs.org/{name}")\nr["versions"]',
    "library-other-call": "use crates_io_api::SyncClient;\nclient.crate_downloads(name)?;",
    "get-crate-elsewhere": "repo.get_crate(&id)?;",
}


@pytest.mark.parametrize("name", HIT)
def test_found(name):
    rule, text = HIT[name]
    assert rule in [r for r, _ in found(text)], found(text)


@pytest.mark.parametrize("name", MISS)
def test_not_found(name):
    assert found(MISS[name]) == []


def test_command(tmp_path):
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules/x.js").write_text(HIT["page-rust"][1])
    (tmp_path / "a.rs").write_text("\n\n" + HIT["page-rust"][1])
    (tmp_path / "b.png").write_bytes(b"\x89PNG\0")
    out = subprocess.run([sys.executable, str(ROOT / "scan.py"), str(tmp_path)], capture_output=True, text=True)
    assert out.returncode == 0 and "a.rs:3" in out.stdout and "node_modules" not in out.stdout and "1 place(s) to read" in out.stdout
    assert subprocess.run([sys.executable, str(ROOT / "scan.py"), str(tmp_path / "none")], capture_output=True).returncode == 2
