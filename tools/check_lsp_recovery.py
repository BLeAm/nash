#!/usr/bin/env python3
# Test of roadmap 28 L2a: several diagnostics, no state left over, memory over 1000 changes (RSS: Linux only).
import argparse
import json
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("--nash", required=True)
args = ap.parse_args()
srv = subprocess.Popen([args.nash, "--lsp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def send(msg):
    body = json.dumps(dict(msg, jsonrpc="2.0")).encode()
    srv.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    srv.stdin.flush()


def recv():
    length = 0
    while True:
        line = srv.stdout.readline()
        if not line:
            sys.exit("FAIL: the server ended")
        if line == b"\r\n":
            return json.loads(srv.stdout.read(length))
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":")[1])


def diagnostics():
    while True:
        msg = recv()
        if msg.get("method") == "textDocument/publishDiagnostics":
            return msg["params"]["diagnostics"]


uri = "file:///tmp/nash_lsp_l2.nash"
version = 1


def change(text):
    global version
    version += 1
    send({"method": "textDocument/didChange", "params": {
        "textDocument": {"uri": uri, "version": version}, "contentChanges": [{"text": text}]}})
    return diagnostics()


failures = 0


def expect(name, text, lines):
    global failures
    got = change(text)
    found = sorted(d["range"]["start"]["line"] for d in got)
    if found == lines:
        print("ok  ", name)
    else:
        failures += 1
        print("FAIL", name, "expected lines", lines, "got", [(d["range"]["start"]["line"], d["message"]) for d in got])


send({"id": 1, "method": "initialize", "params": {"capabilities": {"general": {"positionEncodings": ["utf-8"]}}}})
recv()
send({"method": "initialized", "params": {}})
send({"method": "textDocument/didOpen", "params": {
    "textDocument": {"uri": uri, "languageId": "nash", "version": 1, "text": "echo 1\n"}}})
diagnostics()

expect("two type errors", 'var a: int = "x"\nvar b: string = 2\n', [0, 1])
expect("two parse errors", 'var = 1\necho 2\nvar = 3\n', [0, 2])
expect("parse and type error", 'var = 1\nvar b: string = 2\n', [0, 1])
expect("error inside a proc", 'proc f() =\n  var a: int = "x"\nreturn\necho 1\n', [1, 2])
expect("no cascade", 'var a: int = "x"\necho a\nvar b = a\necho b\n', [0])
expect("clean after errors", 'proc id[T](x: T): T = x\necho id(1)\necho id("s")\n', [])


def rss():
    try:
        with open("/proc/%d/status" % srv.pid) as f:
            return next(int(s.split()[1]) for s in f if s.startswith("VmRSS:"))
    except OSError:
        return 0


# Memory may rise at first; after 500 changes it has to stay level for another 2000.
docs = {
    "plain": "echo 1\n",
    "type error": 'var a: int = "x"\n',
    "generic": "proc id[T](x: T): T = x\necho id(1)\n",
    "template": "template twice(x: untyped) =\n  x\n  x\ntwice:\n  echo 1\n",
}
for name, doc in docs.items():
    for _ in range(500):
        change(doc)
    seen = [rss()]
    for _ in range(4):
        for _ in range(500):
            change(doc)
        seen.append(rss())
    print("RSS (%s), every 500 changes, KB: %s" % (name, seen))
    if seen[-1] - seen[0] > 1024:
        failures += 1
        print("FAIL memory grows:", name)

# Changes that arrive together are analysed together.
many = b""
for i in range(20):
    body = json.dumps({"jsonrpc": "2.0", "method": "textDocument/didChange", "params": {
        "textDocument": {"uri": uri, "version": 100000 + i}, "contentChanges": [{"text": "echo %d\n" % i}]}}).encode()
    many += b"Content-Length: %d\r\n\r\n" % len(body) + body
srv.stdin.write(many)
srv.stdin.flush()
send({"id": 2, "method": "shutdown"})
published = 0
while recv().get("id") != 2:
    published += 1
if 1 <= published <= 2:
    print("ok   merged changes (%d answer(s) for 20)" % published)
else:
    failures += 1
    print("FAIL merged changes: %d answers for 20" % published)

srv.kill()
print("%d failed" % failures)
sys.exit(1 if failures else 0)
