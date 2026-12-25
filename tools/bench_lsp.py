#!/usr/bin/env python3
"""Latency of `nash --lsp` requests on generated documents (roadmap 28 L8).

    python3 tools/bench_lsp.py --nash <binary> [--procs 50 200 800] [--runs 10]
"""
import argparse
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_lsp_polish import Lsp


def source(procs):
    out = []
    for i in range(procs):
        out.append("proc work%d(n: int): int =\n  var total = 0\n  for k in 0 ..< n:\n"
                   "    total += k * %d\n  result = total\n\n" % (i, i))
    out.append("let value = work0(10)\necho value\n")
    return "".join(out)


def timed(runs, action):
    ms = []
    for i in range(runs):
        start = time.perf_counter()
        action(i)
        ms.append((time.perf_counter() - start) * 1000)
    return "%8.1f %8.1f" % (statistics.median(ms), max(ms))


def bench(nash, procs, runs):
    text = source(procs)
    lsp = Lsp(nash, timeout=300)
    try:
        uri = lsp.open("bench.nash", text)
        doc = {"textDocument": {"uri": uri}}
        line = text.count("\n") - 1
        at = dict(doc, position={"line": line, "character": 7})

        def change(i):
            lsp.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": i + 2},
                                                  "contentChanges": [{"text": text + "# %d\n" % i}]})

        def diagnose(i):
            change(i)
            lsp.diagnostics(uri)

        def type_and_complete(i):
            change(i)
            lsp.request("textDocument/completion", at)

        cases = [("change -> diagnostics", diagnose),
                 ("change + completion", type_and_complete),
                 ("completion", lambda i: lsp.request("textDocument/completion", at)),
                 ("hover", lambda i: lsp.request("textDocument/hover", at)),
                 ("semanticTokens/full", lambda i: lsp.request("textDocument/semanticTokens/full", doc)),
                 ("formatting", lambda i: lsp.request("textDocument/formatting", dict(doc, options={})))]
        print("\n%d procs, %d lines (ms)" % (procs, line + 2))
        print("  %-24s %8s %8s" % ("case", "median", "max"))
        for name, action in cases:
            print("  %-24s %s" % (name, timed(runs, action)))
    finally:
        lsp.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", required=True)
    ap.add_argument("--procs", type=int, nargs="+", default=[50, 200, 800])
    ap.add_argument("--runs", type=int, default=10)
    args = ap.parse_args()
    for procs in args.procs:
        bench(args.nash, procs, args.runs)


if __name__ == "__main__":
    main()
