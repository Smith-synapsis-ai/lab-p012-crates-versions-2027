#!/usr/bin/env bash
# Usage: start.sh today|feb2027. For a GitHub runner, not for your own computer: it changes /etc/hosts.
# Sends crates.io to a stand-in server on this machine, with a throwaway certificate that only node is told to trust.
# index.crates.io and static.crates.io (what cargo uses) are other hosts and stay as they are.
set -euo pipefail
mode=$1
here=$(cd "$(dirname "$0")" && pwd)
tls="$RUNNER_TEMP/tls"; log="$RUNNER_TEMP/requests.jsonl"
mkdir -p "$tls"; : > "$log"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=lab-p012 throwaway CA" \
  -addext "basicConstraints=critical,CA:TRUE" -keyout "$tls/ca.key" -out "$tls/ca.pem" 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj "/CN=crates.io" -keyout "$tls/key.pem" -out "$tls/csr.pem" 2>/dev/null
printf 'subjectAltName=DNS:crates.io\nbasicConstraints=CA:FALSE\n' > "$tls/ext"
openssl x509 -req -in "$tls/csr.pem" -CA "$tls/ca.pem" -CAkey "$tls/ca.key" -CAcreateserial -days 2 \
  -extfile "$tls/ext" -out "$tls/cert.pem" 2>/dev/null
echo "127.0.0.1 crates.io" | sudo tee -a /etc/hosts
sudo nohup python3 "$here/server.py" --mode "$mode" --cert "$tls/cert.pem" --key "$tls/key.pem" --log "$log" \
  > "$RUNNER_TEMP/server.out" 2>&1 &
for _ in $(seq 20); do
  if curl -s --cacert "$tls/ca.pem" -o "$RUNNER_TEMP/probe.json" https://crates.io/api/v1/crates/itoa; then break; fi
  sleep 0.5
done
echo "Stand-in for crates.io, mode $mode. /api/v1/crates/itoa answers:"
jq -c '{versions: (.versions | if . == null then null else "\(length) versions" end), keywords: (.keywords | if . == null then null else "\(length) keywords" end), max_version: .crate.max_version}' "$RUNNER_TEMP/probe.json"
want=null; if [ "$mode" = today ]; then want=array; fi
jq -e --arg want "$want" '(.versions | type) == $want' "$RUNNER_TEMP/probe.json" > /dev/null
{ echo "NODE_EXTRA_CA_CERTS=$tls/ca.pem"; echo "REQUEST_LOG=$log"; } >> "$GITHUB_ENV"
