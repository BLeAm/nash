#!/usr/bin/env python3
"""
Test-only fix for round P1: Nash has no `low(int)` / `high(int)`, so n530-n534 use `minInt` / `maxInt`
defined from literals. No source change; the .expected files are unchanged.

Run from the repository root:
    python3 tools/patch_perf-1-fix-tests.py --dry-run
    python3 tools/patch_perf-1-fix-tests.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-1-fix-tests",
          title="n530-n534: integer limits from literals instead of low(int) / high(int)",
          requires=["perf-1-range-in-case"])

# ---------------------------------------------------------------- n530

p.edit("tests/new/n530_range_loop_edges.nash", "n530: minInt / maxInt",
"""# n530: integer range loops at the edges of int
for i in 0 ..< low(int):
  echo "never1 ", i
for i in 5 ..< 5:
  echo "never2"
for i in 5 .. 4:
  echo "never3"
for i in (high(int) - 2) .. high(int):
  echo i
for i in low(int) ..< (low(int) + 2):
  echo i
for i in low(int) .. low(int):
  echo i
for i in high(int) ..< high(int):
  echo "never4"
for i in 3 .. 3:
  echo "one ", i
""",
"""# n530: integer range loops at the edges of int
let maxInt = 9223372036854775807
let minInt = -9223372036854775807 - 1
for i in 0 ..< minInt:
  echo "never1 ", i
for i in 5 ..< 5:
  echo "never2"
for i in 5 .. 4:
  echo "never3"
for i in (maxInt - 2) .. maxInt:
  echo i
for i in minInt ..< (minInt + 2):
  echo i
for i in minInt .. minInt:
  echo i
for i in maxInt ..< maxInt:
  echo "never4"
for i in 3 .. 3:
  echo "one ", i
""")

# ---------------------------------------------------------------- n531

p.edit("tests/new/n531_range_loop_flow.nash", "n531: maxInt",
"""# n531: control flow in integer range loops, also at high(int)
for i in 1 .. 5:
""",
"""# n531: control flow in integer range loops, also at the largest int
let maxInt = 9223372036854775807
for i in 1 .. 5:
""")

p.edit("tests/new/n531_range_loop_flow.nash", "n531: nested loop",
"""  for j in (high(int) - 1) .. high(int):
    if j == high(int):
""",
"""  for j in (maxInt - 1) .. maxInt:
    if j == maxInt:
""")

p.edit("tests/new/n531_range_loop_flow.nash", "n531: countTop",
"""  for k in (high(int) - 1) .. high(int):
""",
"""  for k in (maxInt - 1) .. maxInt:
""")

# ---------------------------------------------------------------- n532

p.edit("tests/new/n532_range_expr_edges.nash", "n532: minInt / maxInt",
"""# n532: the range expression a .. b / a ..< b at the edges of int
let e1 = 0 ..< low(int)
""",
"""# n532: the range expression a .. b / a ..< b at the edges of int
let maxInt = 9223372036854775807
let minInt = -9223372036854775807 - 1
let e1 = 0 ..< minInt
""")

p.edit("tests/new/n532_range_expr_edges.nash", "n532: e4",
"""let e4 = (high(int) - 2) .. high(int)
""",
"""let e4 = (maxInt - 2) .. maxInt
""")

p.edit("tests/new/n532_range_expr_edges.nash", "n532: e5",
"""let e5 = low(int) ..< (low(int) + 2)
""",
"""let e5 = minInt ..< (minInt + 2)
""")

p.edit("tests/new/n532_range_expr_edges.nash", "n532: e6",
"""let e6 = low(int) .. low(int)
""",
"""let e6 = minInt .. minInt
""")

# ---------------------------------------------------------------- n533

p.edit("tests/new/n533_slice_edges.nash", "n533: minInt / maxInt",
"""# n533: slices with an excluded bound at low(int) and bounds beyond the length
let s = "hello"
""",
"""# n533: slices with an excluded bound at the smallest int and bounds beyond the length
let maxInt = 9223372036854775807
let minInt = -9223372036854775807 - 1
let s = "hello"
""")

p.edit("tests/new/n533_slice_edges.nash", "n533: string slice, excluded bound",
"""let s1 = s[0 ..< low(int)]
""",
"""let s1 = s[0 ..< minInt]
""")

p.edit("tests/new/n533_slice_edges.nash", "n533: seq slice, excluded bound",
"""let q1 = q[0 ..< low(int)]
""",
"""let q1 = q[0 ..< minInt]
""")

p.edit("tests/new/n533_slice_edges.nash", "n533: bounds beyond the length",
"""echo s[0 .. high(int)]
echo s[low(int) .. 2]
""",
"""echo s[0 .. maxInt]
echo s[minInt .. 2]
""")

p.edit("tests/new/n533_slice_edges.nash", "n533: q2",
"""let q2 = q[1 .. high(int)]
""",
"""let q2 = q[1 .. maxInt]
""")

# ---------------------------------------------------------------- n534

p.edit("tests/new/n534_in_range_fast.nash", "n534: minInt / maxInt",
"""let a1 = 5 in 0 ..< 0
""",
"""let maxInt = 9223372036854775807
let minInt = -9223372036854775807 - 1
let a1 = 5 in 0 ..< 0
""")

p.edit("tests/new/n534_in_range_fast.nash", "n534: tests at the edges",
"""let a3 = 7 in low(int) .. high(int)
echo a3
let a4 = low(int) in low(int) .. high(int)
echo a4
let a5 = high(int) in low(int) ..< high(int)
echo a5
let a6 = low(int) in low(int) ..< high(int)
""",
"""let a3 = 7 in minInt .. maxInt
echo a3
let a4 = minInt in minInt .. maxInt
echo a4
let a5 = maxInt in minInt ..< maxInt
echo a5
let a6 = minInt in minInt ..< maxInt
""")

# ---------------------------------------------------------------- docs

p.edit("ARCHITECTURE.md", "revision line",
"""**Revision 130** (2026-12-18).""",
"""**Revision 131** (2026-12-18).""")

p.edit("docs/HISTORY.md", "history entry rev 131",
"""tests n530-n537. Not built by the author.""",
"""tests n530-n537. Not built by the author.
* **Rev 131** (2026-12-18), `perf-1-fix-tests`: tests only. n530-n534 failed with `Undeclared identifier` because Nash has no `low(int)` / `high(int)`; they now define `minInt` / `maxInt` from literals. Not yet run.""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.9 note for test authors",
"""Measure with `tests/bench/range_in.nash` against `nash_latest` (D8).""",
"""Measure with `tests/bench/range_in.nash` against `nash_latest` (D8).
* **Tests (rev 131).** Nash has no `low(int)` / `high(int)`: in a `.nash` file write `9223372036854775807` and `-9223372036854775807 - 1`.""")

p.run()
