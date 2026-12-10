#!/usr/bin/env python3
"""
21.8 round B, step 1 of 2: benchmark scripts, the n430 reference test and the record of round A's green run.
No source change (no rebuild needed). Base: 988d8f5 (branch dev-byte_uint8).
Run from the repository root:  python3 tools/patch_bin6a_bench_baseline.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-6a-bench-baseline", title="round B step 1: bench, n430, round A confirmed")

# ---- run_tests.py: tests/bench is not a test folder ----
p.edit("run_tests.py", "skip tests/bench",
"""    files = [f for f in files if os.sep + "lib" + os.sep not in f]
""",
"""    files = [f for f in files if os.sep + "lib" + os.sep not in f and os.sep + "bench" + os.sep not in f]
""")

# ---- benchmark scripts ----
def int_bench(t):
    return """# bench: sized arithmetic on %(t)s (21.8 round B); run with tools/run_bench.py
proc benchLoop(): %(t)s =
  var acc: %(t)s = 0
  var x: %(t)s = 1
  for i in 0 ..< 3000000:
    acc = acc + x
    acc = acc xor x
    x += 3
  acc

echo benchLoop()
""" % {"t": t}

def float_bench(t):
    return """# bench: arithmetic on %(t)s (21.8 round B); run with tools/run_bench.py
proc benchLoop(): %(t)s =
  var acc: %(t)s = 0.0
  var x: %(t)s = 1.5
  for i in 0 ..< 3000000:
    acc = acc + x
    acc = acc * 0.5
    x += 0.25
  acc

echo benchLoop()
""" % {"t": t}

p.new_file("tests/bench/b0_startup.nash", "bench: start-up cost", "echo 0\n")
for name, t in [("b1_int", "int"), ("b2_byte", "byte"), ("b3_uint32", "uint32"), ("b4_uint64", "uint64")]:
    p.new_file("tests/bench/%s.nash" % name, "bench: %s loop" % t, int_bench(t))
for name, t in [("b5_float", "float"), ("b6_float32", "float32")]:
    p.new_file("tests/bench/%s.nash" % name, "bench: %s loop" % t, float_bench(t))

p.new_file("tools/run_bench.py", "bench runner",
'''#!/usr/bin/env python3
"""Time tests/bench/*.nash. Usage: python3 tools/run_bench.py --nash ./nash [--runs 5]
Prints the best and the median wall time of each script, and its output."""
import argparse
import glob
import os
import subprocess
import sys
import time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", default="./nash")
    ap.add_argument("--runs", type=int, default=5)
    a = ap.parse_args()
    nash = os.path.abspath(a.nash)
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests", "bench")
    print("%-18s %9s %9s  %s" % ("script", "best s", "median s", "output"))
    for f in sorted(glob.glob(os.path.join(root, "*.nash"))):
        times, out = [], ""
        for _ in range(max(1, a.runs)):
            t0 = time.perf_counter()
            r = subprocess.run([nash, os.path.basename(f)], cwd=os.path.dirname(f), capture_output=True, text=True)
            times.append(time.perf_counter() - t0)
            if r.returncode != 0:
                sys.exit("%s failed:\\n%s%s" % (f, r.stdout, r.stderr))
            out = r.stdout.strip()
        times.sort()
        print("%-18s %9.3f %9.3f  %s" % (os.path.basename(f), times[0], times[len(times) // 2], out))


if __name__ == "__main__":
    main()
''')

# ---- n430: reference output comes from the build BEFORE the inline wrap (run_tests.py --record) ----
def block(t, a, b):
    return """proc t_%(t)s() =
  let xs: seq[%(t)s] = %(a)s
  let ys: seq[%(t)s] = %(b)s
  for x in xs:
    for y in ys:
      echo "%(t)s " & $x & " " & $y & " | " & $(x + y) & " " & $(x - y) & " " & $(x * y) & " | " & $(x and y) & " " & $(x or y) & " " & $(x xor y)
    echo "  not " & $(not x) & " shl " & $(x shl 3) & " shr " & $(x shr 3) & " ashr " & $(x ashr 3)
    echo "  chain " & $((x + x) * x - x) & " lit " & $(x + 100) & " " & $(100 - x)
  var acc: %(t)s = 1
  var s: seq[%(t)s] = %(a)s
  for i in 0 ..< 70:
    acc *= 3
    acc += s[0]
    acc -= 7
    s[0] += acc
  echo "  acc " & $acc & " " & $s[0]

t_%(t)s()

""" % {"t": t, "a": a, "b": b}

n430 = "# 21.8 round B: sized arithmetic must give the same results before and after the inline wrap\n"
n430 += block("byte", "@[0, 1, 127, 200, 255]", "@[1, 3, 255]")
n430 += block("int16", "@[0, 1, -1, 30000, -32768]", "@[1, -3, 32767]")
n430 += block("uint32", "@[0, 1, 2147483648, 4294967295]", "@[1, 65537, 4294967295]")
n430 += block("uint64", "@[0'u64, 1'u64, 9223372036854775808'u64, 18446744073709551615'u64]",
              "@[1'u64, 3'u64, 18446744073709551615'u64]")
n430 += """proc n430Negs() =
  let a: seq[int8] = @[0, 1, -1, 127, -128]
  for v in a:
    echo "int8 neg " & $(-v) & " not " & $(not v) & " shr " & $(v shr 1) & " hex " & toHex(v + v)
  let c: seq[int32] = @[2147483647, -2147483648]
  for v in c:
    echo "int32 " & $(v + v) & " " & $(v * v) & " " & $(-v) & " " & $(v shr 4)

n430Negs()

proc n430Floats() =
  let xs: seq[float32] = @[0.1, 1.5, -3.25, 16777216.0]
  for x in xs:
    for y in xs:
      echo "float32 " & $(x + y) & " " & $(x - y) & " " & $(x * y) & " " & $(x / y)
    echo "  chain " & $((x + x) * x - x) & " neg " & $(-x)
  var acc: float32 = 0.1
  for i in 0 ..< 20:
    acc += 0.1
    acc *= 1.1
  echo "  acc " & $acc

n430Floats()
"""
p.new_file("tests/new/n430_sized_ops_table.nash", "reference table of sized operations", n430)

# ---- ARCHITECTURE.md ----
A = "ARCHITECTURE.md"
p.edit(A, "revision", "**Revision 98** (2026-12-10)", "**Revision 99** (2026-12-10)")
p.edit(A, "history",
"""`BuiltinDocs` (16), manual (22), 15, 17, 21.8 updated; tests n422-n428 (not yet run).
""",
"""`BuiltinDocs` (16), manual (22), 15, 17, 21.8 updated; tests n422-n428 (not yet run).
rev 99 = `bin-6a-bench-baseline` (21.8 round B, step 1 of 2, base `988d8f5`): round A (rev 98, with the tests of rev 96) confirmed green by the maintainer (357 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); added `tests/bench/`, `tools/run_bench.py`, the reference test n430; `run_tests.py` skips `tests/bench/`. No source change.
""")
p.edit(A, "last verified state",
"""Last verified state (rev 93, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 336 passed,""",
"""Last verified state (rev 98, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 357 passed,""")
p.edit(A, "test index n422",
"* n422-n428 (21.8 round A, rev 98, not yet run):",
"""* n430 (21.8 round B, rev 99): table of `+ - * and or xor not shl shr ashr`, unary `-` and compound assignment on sized types; its `.golden` is recorded with `run_tests.py n430 --record` on the build BEFORE the inline wrap. `tests/bench/` holds timing scripts, not tests (`tools/run_bench.py`).
* n422-n428 (21.8 round A, rev 98, confirmed green):""")
p.edit(A, "work board",
"| A built, not yet run (rev 98); B, C planned; state per round: 21.8.7 |",
"| A done (rev 98, confirmed green); B step 1 delivered (rev 99); C planned; state per round: 21.8.7 |")
p.edit(A, "status A",
"| A | `bin-5-hardening` | built (rev 98, base `95df045`), not yet run by the maintainer |",
"| A | `bin-5-hardening` | done (rev 98, base `95df045`), confirmed green: 357 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows |")
p.edit(A, "status B",
"| B | `bin-6-inline-wrap` | open (after A) | n430 reserved | 21.8.4; benchmark numbers before and after are part of the hand-off |",
"| B | `bin-6-inline-wrap` | step 1 `bin-6a-bench-baseline` delivered (rev 99); step 2 (code) waits for `src/14_vm_eval.nim`, the bench numbers and the n430 golden | n430 | 21.8.4; benchmark numbers before and after are part of the hand-off |")

p.run()
