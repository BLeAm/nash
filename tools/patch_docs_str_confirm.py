#!/usr/bin/env python3
"""Roadmap 26 closed (docs only): S3b results, Q2 = no S4, known costs."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-str-confirm", title="close roadmap 26 (docs only)", requires=["str-3b-borrow-exec"])

R = "docs/roadmaps/26-perf-string-read.md"
p.edit(R, "closed banner",
"> Suggested branch: `perf-string-read`, from `master`.\n",
"""> Suggested branch: `perf-string-read`, from `master`.
>
> **CLOSED at rev 184** (2026-12-22). S4 is not planned (Q2: no). Open this file again only for the case in the last note of 26.10.
""")
p.edit(R, "S3b row",
"| S3b | delivered, not run | n688-n689 | 12: `move` into the slot. `str_param` stays quadratic (Q2); gate 3 open |\n",
"| S3b | green (626 tests) | n688-n689 | 12: `move` into the slot. `str_param` stays quadratic |\n")
p.edit(R, "S4 row",
"| S4 | not planned unless the gate fails | n690-n699 | |\n",
"| S4 | not planned (maintainer, Q2: no) | n690-n699 unused | |\n")
p.edit(R, "closing notes",
"each stored string is overwritten at most once, so this costs at most as much as writing it did (no growth in order).\n",
"""each stored string is overwritten at most once, so this costs at most as much as writing it did (no growth in order).
* (S3b result) 626 passed, check_sync in sync (49 / 384 / 390); REPL tests not reported for this round.
  `str_param --scale 4`: 1.223 s, x4.1 (2.189 s after S2). `str_for --scale 40`: x2.0.
* (close, gate 1) Met except `str_param`: accepted as a known cost (section 15).
* (close, gate 3) `loop_math` is over the 5% limit and is accepted. 15 runs on the same baseline: commit before S2 +1%, S3b +12%,
  so S2-S3b cause it; the round and the mechanism are NOT known. `proc_calls` +0%, `seq_ops` -0%.
* (close, do NOT retry blindly) Moving the fast paths of `evalExpr` into `noinline` procs with a `var Val` result passed
  626 tests but was much worse: loop_math +45%, proc_calls +28%, seq_ops +17%. Reverted. The speed of `evalExpr` is very
  sensitive to its shape; measure every change to it.
* (reopen) If real scripts pass large strings (hundreds of KB or more) into procs inside loops, for example a hand-written
  lexer `peek(src, pos)`, plan S4 (option B) again. Workaround until then: read a global string directly.
""")

p.edit("docs/LIMITATIONS.md", "known costs",
"""string with pure operands read in place, and `add` / `&=` append in place; parameters, `len(s)`, other builtins and
field / element strings still copy, see roadmap 26);""",
"""string with pure operands read in place, and `add` / `&=` append in place; since S3a so do `len`, `ord`, `find`, `contains`, `count`,
`startsWith`, `endsWith` and `obj.field` / `xs[i]` strings. Deeper targets (`a.b.c`), tuple fields, table values and captured
variables still copy. A by-value `string` argument is still copied once per call, so passing a long string to a proc in a
loop is quadratic. Accepted when roadmap 26 closed, as was `loop_math` being about 12% slower than before S2);""")

p.edit("docs/STATUS.md", "latest state",
"`str-3a-borrow-operands` (rev 181, confirmed rev 182), latest verified state:",
"""`str-3b-borrow-exec` (rev 183, confirmed rev 184; roadmap 26 closed), latest verified state: `run_tests.py` 626 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` not reported for this round.

`str-3a-borrow-operands` (rev 181, confirmed rev 182), earlier verified state:""")

p.edit("ARCHITECTURE.md", "revision", "**Revision 183** (2026-12-22)", "**Revision 184** (2026-12-22)")
p.edit("ARCHITECTURE.md", "section map",
"| 26 | Cheap string reads (performance) — roadmap and status |",
"| 26 | Cheap string reads (performance) — roadmap and status (closed) |")

p.edit("docs/HISTORY.md", "history",
"moves the argument into the callee slot (one string copy less); tests n688-n689.\n",
"""moves the argument into the callee slot (one string copy less); tests n688-n689.
- **Rev 184** (2026-12-22) `docs-str-confirm` (docs only): S3b green (626 tests); roadmap 26 closed, S4 not planned.
  Accepted: `str_param` quadratic, `loop_math` about +12%. A `noinline` experiment was slower and was reverted.
""")

p.run()
