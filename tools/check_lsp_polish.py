#!/usr/bin/env python3
"""Roadmap 28 L8: completion of `result` and no completion inside triple-quoted strings.

    python3 tools/check_lsp_polish.py --nash <binary>
"""
import argparse
import json
import os
import pathlib
import queue
import subprocess
import sys
import tempfile
import threading


class Lsp:
    def __init__(self, nash, timeout=30):
        self.p = subprocess.Popen([os.path.abspath(nash), "--lsp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.q = queue.Queue()
        self.timeout = timeout
        self.seq = 0
        self.dir = tempfile.TemporaryDirectory()
        threading.Thread(target=self._read, daemon=True).start()
        self.request("initialize", {"rootUri": pathlib.Path(self.dir.name).as_uri(),
                                    "capabilities": {"general": {"positionEncodings": ["utf-8"]}}})
        self.notify("initialized", {})

    def _read(self):
        out = self.p.stdout
        while True:
            length = None
            while True:
                line = out.readline()
                if not line:
                    self.q.put(None)
                    return
                if not line.strip():
                    break
                key, _, value = line.decode().partition(":")
                if key.lower() == "content-length":
                    length = int(value)
            self.q.put(json.loads(out.read(length)))

    def send(self, msg):
        body = json.dumps(dict(msg, jsonrpc="2.0")).encode()
        self.p.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        self.p.stdin.flush()

    def notify(self, method, params):
        self.send({"method": method, "params": params})

    def wait(self, match):
        while True:
            msg = self.q.get(timeout=self.timeout)
            if msg is None:
                raise RuntimeError("the server ended")
            if match(msg):
                return msg

    def request(self, method, params):
        self.seq += 1
        seq = self.seq
        self.send({"id": seq, "method": method, "params": params})
        msg = self.wait(lambda m: m.get("id") == seq and "method" not in m)
        if "error" in msg:
            raise RuntimeError("%s: %s" % (method, msg["error"]))
        return msg.get("result")

    def diagnostics(self, uri):
        return self.wait(lambda m: m.get("method") == "textDocument/publishDiagnostics"
                         and m["params"]["uri"] == uri)["params"]["diagnostics"]

    def open(self, name, text):
        uri = pathlib.Path(self.dir.name, name).as_uri()
        self.notify("textDocument/didOpen",
                    {"textDocument": {"uri": uri, "languageId": "nash", "version": 1, "text": text}})
        self.diagnostics(uri)
        return uri

    def close(self):
        try:
            self.request("shutdown", None)
            self.notify("exit", None)
            self.p.wait(timeout=10)
        finally:
            self.p.kill()
            self.dir.cleanup()


Q = '"' * 3
# (name, source with | at the cursor, label, expected detail or None when the label must be absent)
CASES = [
    ("result in a proc", "proc f(a: int): string =\n  res|\n", "result", "string"),
    ("result in a nested block", "proc f(a: int): int =\n  if a > 0:\n    res|\n", "result", "int"),
    ("no result in a void proc", "proc g(a: int) =\n  res|\n", "result", None),
    ("no result at top level", "proc f(): int = 1\nres|\n", "result", None),
    ("member of result", "proc f(): string =\n  result.l|\n", "len", ""),
    ("inside a long string", "let alpha = 1\nlet s = " + Q + "\nalp|\n" + Q + "\n", "alpha", None),
    ("after a long string", "let s = " + Q + "\nx\n" + Q + "\nlet alpha = 1\nalp|\n", "alpha", ""),
    ("after a quote char literal", "let c = '\"'\nlet alpha = 1\nalp|\n", "alpha", ""),
    ("quotes in a comment", "# " + Q + "\nlet alpha = 1\nalp|\n", "alpha", ""),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", required=True)
    args = ap.parse_args()
    lsp = Lsp(args.nash)
    failed = 0
    try:
        for n, (name, marked, label, detail) in enumerate(CASES):
            before, after = marked.split("|")
            uri = lsp.open("case%d.nash" % n, before + after)
            pos = {"line": before.count("\n"), "character": len(before.rsplit("\n", 1)[-1])}
            res = lsp.request("textDocument/completion", {"textDocument": {"uri": uri}, "position": pos})
            found = {i["label"]: i.get("detail", "") for i in (res or {}).get("items", [])}
            if detail is None:
                ok = label not in found
            else:
                ok = label in found and (detail == "" or found[label] == detail)
            if not ok:
                failed += 1
                print("FAIL %s: %s = %r, labels %s" % (name, label, found.get(label), sorted(found)[:15]))
    finally:
        lsp.close()
    print("%d cases, %d failed" % (len(CASES), failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
