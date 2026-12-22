#!/usr/bin/env python3
"""
Roadmap 26: S2 green, measurements after S2, decision flow after S3. Docs only.
Base: perf-string-read after str-2-borrow-index (author saw af59974 + S2).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-str-2-results",
          title="26: S2 green (621), after-S2 bench, gate status, decision after S3",
          requires=["str-2-borrow-index"])

DOC = "docs/roadmaps/26-perf-string-read.md"

# ---------------------------------------------------------------- 26.7 status board
p.edit(DOC, "26.7: S2 green",
"""| S2 | delivered, not run | n680-n684 |""",
"""| S2 | green (621 tests) | n680-n684 |""")

p.edit(DOC, "26.7: add green",
"""| add | in place: delivered, not run | n700-n703 |""",
"""| add | in place: green (616 tests, `&=` too) | n700-n704 |""")

p.edit(DOC, "26.7: str_append confirmed",
"""check that `str_append` scales x2 |""",
"""`str_append` scales x2.0 (confirmed after S1 + in place) |""")

# ---------------------------------------------------------------- 26.3 findings
p.edit(DOC, "26.3: F2 fixed for variables",
"""CONFIRMED (14 `ekIndex` / `ekSlice`: `let t = vm.evalExpr(...)`) |""",
"""CONFIRMED (14 `ekIndex` / `ekSlice`: `let t = vm.evalExpr(...)`); FIXED in S2 for a local / global string with pure operands; field / element / parameter targets open (S3) |""")

p.edit(DOC, "26.3: F3 len fixed",
"""CONFIRMED for `s.len` (14 `ekDot`); builtins CONFIRMED by timing (`str_find`, x4.4) |""",
"""CONFIRMED for `s.len` (14 `ekDot`); builtins CONFIRMED by timing (`str_find`, x4.4). `s.len` of a variable FIXED in S2; `len(s)` and other builtins open (S3) |""")

# ---------------------------------------------------------------- 26.10 notes
p.edit(DOC, "26.10: after-S2 results and decision flow",
"""* (S2) 15 is not touched: its string reads (`for` over a string, `assignLVal` targets) are S3 paths.
""",
"""* (S2) 15 is not touched: its string reads (`for` over a string, `assignLVal` targets) are S3 paths.
* (S2 result) 621 green; repl tests and check_sync green. After S2 (`--scaling --scale 4 --runs 3`): string_read x2.0
  (1.035 s -> 0.071 s), str_index x2.0, str_slice x2.0, str_while_len x2.0, str_for x2.0, str_append x2.0.
  Still quadratic: str_param x4.3 (3.611 s -> 2.189 s: reads inside the body are borrowed now, the copy at the call
  is left, 12 `callProc`), str_field x4.4, str_elem x4.5, str_find x4.4.
* (S2 result) Gate 1 NOT met (4 cases at about x4): S3 is required. The S2 cases now run 0.05-0.08 s, below the 0.2 s
  gate 1 asks for: re-check them with `--scale 40` in S3. Gate 3 (`--compare baseline.json --runs 5`) not reported for S2;
  send it with the S3 input.
* (S2 result) `for` over a string does not copy per step (str_for x2.0 before and after): S3 only needs a guard test for it.
* (decision) After S3, run gates 1-3. All green -> a docs round closes 26 and S4 stays "not planned".
  A case still above x2.5 -> the maintainer answers Q2 (default: no). Yes -> S4 starts with its own plan round
  (`grep` of the string field of `Val` first), no code in that round. No -> the case is written in LIMITATIONS as a
  known cost and 26 closes.
* (S2, for S3) Likely S4 candidate: parameters. A parameter slot lives for the whole call and user code runs while it
  lives, so a borrow (INVARIANT 2) cannot cover it; option A may only remove copies around the call, not the slot copy.
""")

p.run()