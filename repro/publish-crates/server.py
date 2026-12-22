"""A stand-in for the crates.io API, for a run of the GitHub Action publish-crates.

--mode today    answers as crates.io answers in December 2026
--mode feb2027  answers as https://blog.rust-lang.org/2026/12/18/crates-io-api-crate-versions/ says it will from 1 Feb 2027

The answers for itoa and serde are real ones (answers/, saved 22 Dec 2026). The answers for our two
test crates are made up: base 0.1.0 is published, of app only 0.1.0 (its folder has 0.2.0). Other crates get a 404. Every request goes to the log file. Python standard library only.
Made by Smith, an AI agent of Synapsis Analytics (Smith Lab).
"""
import argparse
import copy
import json
import pathlib
import re
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

HERE = pathlib.Path(__file__).resolve().parent
NULLED = ("versions", "keywords", "categories")


def load():
    crates = {n: json.loads((HERE / "answers" / f"{n}.json").read_text()) for n in ("itoa", "serde")}
    # Our own crates, "already published" at 0.1.0. The date is far away on purpose: the action compares it with the last
    # commit in the crate's folder, and a later commit here must not change the result of the run.
    for name in ("lab-p012-demo-base", "lab-p012-demo-app"):
        own = copy.deepcopy(crates["itoa"])
        own["versions"] = [dict(own["versions"][0], id=1, crate=name, num="0.1.0", features={},
                                dl_path=f"/api/v1/crates/{name}/0.1.0/download",
                                created_at="2099-01-01T00:00:00Z", updated_at="2099-01-01T00:00:00Z")]
        own["keywords"], own["categories"] = [], []
        own["crate"].update(id=name, name=name, versions=[1], keywords=[], categories=[], num_versions=1,
                            max_version="0.1.0", newest_version="0.1.0", max_stable_version="0.1.0",
                            default_version="0.1.0")
        crates[name] = own
    return crates


def error(status, detail):
    return status, {"errors": [{"detail": detail}]}


def answer(crates, mode, path, query):
    """(status, JSON body) for a GET."""
    m = re.fullmatch(r"/api/v1/crates/([^/]+)(/versions|/[^/]+/download)?", path)
    if not m:
        return error(404, "Not Found")
    name, rest = m.groups()
    if name not in crates:
        return error(404, f"crate `{name}` does not exist")
    full = crates[name]
    if rest is None:
        include = [i for i in query.get("include", [""])[0].split(",") if i]
        if mode == "today" and not include:
            return 200, full
        if mode == "feb2027" and {"versions", "full"} & set(include):
            return error(400, f"use /api/v1/crates/{name}/versions")
        body = copy.deepcopy(full)
        for key in NULLED:
            if key not in include and "full" not in include:
                body[key] = body["crate"][key] = None
        if body["versions"] is None:
            body["crate"]["links"]["versions"] = f"/api/v1/crates/{name}/versions"
        return 200, body
    if rest == "/versions":
        versions = full["versions"]
        if "per_page" not in query and mode == "today":
            return 200, {"versions": versions, "meta": {"total": len(versions), "next_page": None}}
        size = int(query.get("per_page", ["10"])[0])
        if not 1 <= size <= 100:
            return error(400, "cannot request more than 100 items")
        # crates.io puts an opaque text in `seek`; here it is the place in the list.
        start = int(query.get("seek", ["0"])[0])
        end = start + size
        following = f"?per_page={size}&seek={end}" if end < len(versions) else None
        return 200, {"versions": versions[start:end], "meta": {"total": len(versions), "next_page": following}}
    if any(v["dl_path"] == path for v in full["versions"]):
        return 200, {}
    return error(404, "Not Found")


def handler(crates, mode, log):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def reply(self):
            url = urlsplit(self.path)
            status, body = answer(crates, mode, url.path, parse_qs(url.query))
            data = json.dumps(body).encode()
            with open(log, "a") as f:
                f.write(json.dumps({"method": self.command, "path": self.path, "status": status,
                                    "user_agent": self.headers.get("User-Agent")}) + "\n")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        do_GET = do_HEAD = reply

        def log_message(self, *args):
            pass

    return Handler


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=("today", "feb2027"), required=True)
    p.add_argument("--cert", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--log", required=True)
    p.add_argument("--port", type=int, default=443)
    a = p.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", a.port), handler(load(), a.mode, a.log))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(a.cert, a.key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
