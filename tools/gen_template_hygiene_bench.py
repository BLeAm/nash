#!/usr/bin/env python3
"""
Writes the two scripts of the T3 bench of roadmap 25 (D12): the cost of the hygiene renaming per call site.

    python3 tools/gen_template_hygiene_bench.py     # writes tests/bench/template_hygiene.nash and tests/bench/template_hygiene_hand.nash

template_hygiene.nash:       10000 call sites of `bumpBy(1)`, a template whose body declares a local (renamed per expansion).
template_hygiene_hand.nash:  the same program with the expansion written by hand (a different local name at every site).
Both print 20000 (hand-computed: 10000 * (1 + 1)). Compare the run times (tools/run_bench.py or `time ./nash <file>`); the difference is
the cost of expansion plus renaming. Compare also with tests/bench/template_calls.nash (no local, tools/gen_template_bench.py).
tests/bench/ is not run by run_tests.py.
"""
import os

N = 10000
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests", "bench")
os.makedirs(root, exist_ok=True)

with open(os.path.join(root, "template_hygiene.nash"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# T3 bench: %d call sites of a template that declares a local (expected output: %d)\n" % (N, 2 * N))
    f.write("var total = 0\n")
    f.write("template bumpBy(x: untyped) =\n")
    f.write("  var t = x\n")
    f.write("  t = t + x\n")
    f.write("  total = total + t\n")
    for _ in range(N):
        f.write("bumpBy(1)\n")
    f.write("echo total\n")

with open(os.path.join(root, "template_hygiene_hand.nash"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# T3 bench: the same program with the expansion written by hand (expected output: %d)\n" % (2 * N))
    f.write("var total = 0\n")
    for i in range(N):
        f.write("var h%d = 1\n" % i)
        f.write("h%d = h%d + 1\n" % (i, i))
        f.write("total = total + h%d\n" % i)
    f.write("echo total\n")

print("written: tests/bench/template_hygiene.nash, tests/bench/template_hygiene_hand.nash (%d call sites each)" % N)
