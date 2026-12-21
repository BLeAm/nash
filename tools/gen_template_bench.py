#!/usr/bin/env python3
"""
Writes the two scripts of the D12 bench of roadmap 25 (expansion cost is a CHECK-time cost per call site, never a run-time cost):

    python3 tools/gen_template_bench.py            # writes tests/bench/template_calls.nash and tests/bench/template_calls_hand.nash

template_calls.nash:       10000 call sites of `addOne(1)` (a template).
template_calls_hand.nash:  the same program with the expansion written by hand.
Both print 20000 (hand-computed: 10000 * (1 + 1)). Compare the run times (tools/run_bench.py or `time ./nash <file>`); the difference is
the cost of the expansion (token slice, substitution, re-parse, check) per call site. tests/bench/ is not run by run_tests.py.
"""
import os

N = 10000
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests", "bench")
os.makedirs(root, exist_ok=True)

with open(os.path.join(root, "template_calls.nash"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# D12 bench: %d call sites of a template (expected output: %d)\n" % (N, 2 * N))
    f.write("template addOne(x: untyped): untyped = x + 1\n")
    f.write("var total = 0\n")
    for _ in range(N):
        f.write("total = total + addOne(1)\n")
    f.write("echo total\n")

with open(os.path.join(root, "template_calls_hand.nash"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# D12 bench: the same program with the expansion written by hand (expected output: %d)\n" % (2 * N))
    f.write("var total = 0\n")
    for _ in range(N):
        f.write("total = total + (1 + 1)\n")
    f.write("echo total\n")

print("written: tests/bench/template_calls.nash, tests/bench/template_calls_hand.nash (%d call sites each)" % N)
