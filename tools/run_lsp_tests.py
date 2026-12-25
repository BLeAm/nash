#!/usr/bin/env python3
"""
Language server tests (roadmap 28.7).  python3 tools/run_lsp_tests.py --nash <binary> [filter]

A scenario is tests/lsp/*.json:
  {"files": {"name": "content"},          optional, written to a temporary directory
   "steps": [{"send": {...}},             a JSON-RPC message ("jsonrpc" is added)
             {"raw": "text"},             a message body sent as it is
             {"expect": {...}}],          the next message of the server must contain this
   "exit": 0}                             expected exit status (default 0)
Objects match as subsets, arrays need the same length, {"$contains": "x"} matches a string holding x.
${DIR} in any string is the URI of the temporary directory.
"""
import argparse
import glob
import json
import os
import pathlib
import queue
import subprocess
import sys
import tempfile
import threading

TIMEOUT = 10


def subst(v, d):
    if isinstance(v, str):
        return v.replace("${DIR}", d)
    if isinstance(v, list):
        return [subst(x, d) for x in v]
    if isinstance(v, dict):
        return {subst(k, d): subst(x, d) for k, x in v.items()}
    return v


def matches(want, got):
    if isinstance(want, dict):
        if "$contains" in want:
            return isinstance(got, str) and want["$contains"] in got
        return isinstance(got, dict) and all(k in got and matches(v, got[k]) for k, v in want.items())
    if isinstance(want, list):
        return isinstance(got, list) and len(want) == len(got) and all(map(matches, want, got))
    return type(want) is type(got) and want == got


def reader(stream, out):
    while True:
        length = None
        while True:
            line = stream.readline()
            if not line:
                return out.put(None)
            if line == b"\r\n":
                break
            name, _, value = line.partition(b":")
            if name.lower() != b"content-length":
                return out.put({"not a protocol header": repr(line)})
            length = int(value)
        out.put(json.loads(stream.read(length).decode("utf-8")))


def run(nash, path):
    """Returns None on success, else a description of the failure."""
    with open(path, encoding="utf-8") as f:
        sc = json.load(f)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = os.path.realpath(tmp)
        for name, content in sc.get("files", {}).items():
            with open(os.path.join(tmp, name), "w", encoding="utf-8", newline="") as f:
                f.write(content)
        uri = pathlib.Path(tmp).as_uri()
        p = subprocess.Popen([nash, "--lsp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=tmp)
        out = queue.Queue()
        threading.Thread(target=reader, args=(p.stdout, out), daemon=True).start()
        try:
            for i, step in enumerate(sc["steps"], 1):
                if "expect" in step:
                    want = subst(step["expect"], uri)
                    try:
                        got = out.get(timeout=TIMEOUT)
                    except queue.Empty:
                        return "step %d: no answer" % i
                    if not matches(want, got):
                        return "step %d:\n  want %s\n  got  %s" % (
                            i, json.dumps(want, ensure_ascii=False), json.dumps(got, ensure_ascii=False))
                    continue
                if "raw" in step:
                    body = step["raw"]
                else:
                    body = json.dumps(subst(dict(step["send"], jsonrpc="2.0"), uri), ensure_ascii=False)
                data = body.encode("utf-8")
                p.stdin.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
                p.stdin.flush()
            p.stdin.close()
            code = p.wait(timeout=TIMEOUT)
            if code != sc.get("exit", 0):
                return "exit status %d, expected %d" % (code, sc.get("exit", 0))
            extra = out.get(timeout=TIMEOUT)
            if extra is not None:
                return "unexpected message: %s" % json.dumps(extra, ensure_ascii=False)
        except (BrokenPipeError, subprocess.TimeoutExpired, queue.Empty) as e:
            return "server %s" % type(e).__name__
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", required=True)
    ap.add_argument("filter", nargs="?", default="")
    args = ap.parse_args()
    nash = os.path.abspath(args.nash)
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests", "lsp")
    paths = [p for p in sorted(glob.glob(os.path.join(root, "*.json"))) if args.filter in os.path.basename(p)]
    failed = 0
    for path in paths:
        err = run(nash, path)
        if err:
            failed += 1
            print("FAIL %s: %s" % (os.path.basename(path), err))
    print("%d passed, %d failed" % (len(paths) - failed, failed))
    sys.exit(1 if failed or not paths else 0)


if __name__ == "__main__":
    main()
