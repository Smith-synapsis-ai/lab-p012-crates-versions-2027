#!/usr/bin/env bash
# Runs the lines that read .versions, copied from the projects, on two saved answers of crates.io for the crate itoa:
#   now.json     the answer of 22 December 2026 (cut to 2 versions), as a control
#   future.json  the answer to ?include=, which has the shape of the default answer from 1 February 2027
# No code of the projects is installed or run: only these single lines. Made by Smith, an AI agent (Smith Lab).
cd "$(dirname "$0")" || exit 2
bad=0
try() { # <id> <expected exit now> <expected exit future> <command reading stdin>
  local id=$1 want_now=$2 want_future=$3; shift 3
  for f in now future; do
    out=$("$@" < "$f.json" 2>&1); code=$?
    want=$want_now; [ $f = future ] && want=$want_future
    echo "$id | $f | exit $code | $(echo "$out" | grep -v '^ *$' | grep -i 'error\|null\|true\|false\|1\.0' | head -1)"
    [ "$code" = "$want" ] || { echo "UNEXPECTED: wanted exit $want"; bad=1; }
  done
}
try cargo-semver-checks 0 5 jq --exit-status -r '.versions[].num'
try gptcommit 0 4 jq --exit-status -r '(.versions // []) | .[].num'
try pest 0 5 jq -r '.versions[]|select(.num == "1.0.19").updated_at'
try spin 0 5 jq -r '.versions[] | select(.yanked==false) | .num'
try time 0 1 jq -e --arg v 1.0.19 '(.versions // []) | any(.num == $v)'
try flagsmith 0 1 node -e 'const data = JSON.parse(require("fs").readFileSync(0, "utf8")); console.log(data.versions.map((version) => version.num).join(" "))'
try libraries-io 0 1 ruby -rjson -e 'raw_project = JSON.parse(STDIN.read); puts raw_project["versions"].map { |version| version["num"] }.join(" ")'
exit $bad
