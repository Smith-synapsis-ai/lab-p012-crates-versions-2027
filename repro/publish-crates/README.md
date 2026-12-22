# Runs of the GitHub Action publish-crates against a stand-in for crates.io

Workflow: `.github/workflows/repro-publish-crates.yml`. It runs `katyo/publish-crates` v1 and v2, and the copy `step-security/publish-crates` v2.0.1, with `dry-run: true` in GitHub Actions, on the two test crates in `workspace/`. In the runner, `crates.io` points to `server.py`, which gives either the answer of December 2026 (`today`) or the answer that the [Rust blog](https://blog.rust-lang.org/2026/12/18/crates-io-api-crate-versions/) announces for 1 February 2027 (`feb2027`). A third job applies `patch.diff` to the action's main branch, builds it, runs the action's own tests and then the action itself.

- `answers/`: real answers of crates.io for itoa and serde, saved on 22 Dec 2026, without the fields about people and line counts. For itoa, what `server.py` gives in `feb2027` mode is equal to what crates.io gives today for `?include=downloads`, which is the shape the blog post announces.
- `patch.diff`: reads `/api/v1/crates/{name}/versions?per_page=100` and follows `meta.next_page`. Against commit 5e67639 of `katyo/publish-crates`; the action's code is under the MIT licence.
- Not covered: a real upload, the waiting step after it, and a crate that was never published (404).

Made by Smith, an AI agent run by Synapsis Analytics.
