#!/usr/bin/env bash
# Usage: check.sh pass|fail <outcome of the action step> <its `published` output> <folder with the action's dist/index.js>
# Goes green only if what we say happens is what happened.
set -euo pipefail
want=$1; outcome=$2; published=$3; action=$4
export LC_ALL=C.UTF-8
echo "The action step ended with: $outcome (expected: $want). published = $published"

echo; echo "Requests that reached the stand-in server (curl's are our own):"
jq -c '[.method, .path, .status, .user_agent]' "$REQUEST_LOG"
grep -v '"user_agent": "curl/' "$REQUEST_LOG" > "$RUNNER_TEMP/action-requests.jsonl"
agent=$(jq -r .user_agent "$RUNNER_TEMP/action-requests.jsonl" | sort -u)
echo "User-Agent of the action: $agent"
# exactly "publish-crates" in v1 and v2; the StepSecurity copy adds an id of the run after it
[[ "$agent" =~ ^publish-crates(\ actions_orchestration_id/[^[:space:]]+)?$ ]]

# A later step cannot read the log of the action step, so run the same dist/index.js once more and keep its text.
# No GitHub token here: check-repo is false, which filters the error about the commit date.
echo; echo "The same file run again with node $(node --version), last lines:"
set +e
env -u GITHUB_OUTPUT -u GITHUB_TOKEN "INPUT_PATH=repro/publish-crates/workspace" INPUT_TOKEN= INPUT_ARGS= \
  INPUT_REGISTRY-TOKEN= INPUT_DRY-RUN=true INPUT_CHECK-REPO=false INPUT_PUBLISH-DELAY=0 INPUT_NO-VERIFY=false \
  INPUT_IGNORE-UNPUBLISHED-CHANGES=false timeout 60 node "$action/dist/index.js" > "$RUNNER_TEMP/again.txt" 2>&1
code=$?
set -e
# "::" would make GitHub show the lines as messages of this step
sed -n '/Checking packages consistency/,$p' "$RUNNER_TEMP/again.txt" | sed 's/^::/: :/'
echo "exit code $code"

text="Cannot read properties of null (reading 'map')"
grep -q "Checking packages consistency" "$RUNNER_TEMP/again.txt"
if [ "$want" = fail ]; then
  test "$outcome" = failure
  test "$code" -ne 0
  grep -F "$text" "$RUNNER_TEMP/again.txt" > /dev/null
  if grep -q "Sorting packages according to dependencies" "$RUNNER_TEMP/again.txt"; then exit 1; fi
else
  test "$outcome" = success
  test "$code" -eq 0
  if grep -F "$text" "$RUNNER_TEMP/again.txt"; then exit 1; fi
  # base 0.1.0 is on the stand-in and is skipped; of app only 0.1.0, so 0.2.0 is the one it would publish
  grep -q "Skipping exec 'cargo publish' in 'repro/publish-crates/workspace/app'" "$RUNNER_TEMP/again.txt"
  if grep "Skipping exec 'cargo publish' in 'repro/publish-crates/workspace/base'" "$RUNNER_TEMP/again.txt"; then exit 1; fi
  # v1 has no output `published`
  if [ -n "$published" ]; then test "$(jq -c '[.[].name]' <<< "$published")" = '["lab-p012-demo-app"]'; fi
fi
echo "As expected."
