#!/usr/bin/env python3
"""
Docs only: records the green run of 21.8 round B (`bin-6-inline-wrap`) and its benchmark. No rebuild needed.
Run from the repository root:  python3 tools/patch_docs_bin6_confirm.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-bin6-confirm", title="round B confirmed green", requires=["bin-6-inline-wrap"])
A = "ARCHITECTURE.md"

p.edit(A, "revision", "**Revision 100** (2026-12-10)", "**Revision 101** (2026-12-10)")
p.edit(A, "history",
"no behaviour change; tests n430b, n430c.\n",
"no behaviour change; tests n430b, n430c.\n"
"rev 101 = docs only, `docs-bin6-confirm`: `bin-6-inline-wrap` (rev 100) confirmed green by the maintainer (360 passed, 0 failed, "
"0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows), benchmark recorded in 21.8.4. No source change.\n")
p.edit(A, "last verified state",
"""Last verified state (rev 98, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 357 passed,""",
"""Last verified state (rev 100, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 360 passed,""")
p.edit(A, "test index",
"on the build BEFORE the inline wrap. `tests/bench/`",
"on the build BEFORE the inline wrap; n430b `div` / `mod` and wrap edges, n430c (error) division by zero on a `byte`; confirmed green "
"(rev 101). `tests/bench/`")
p.edit(A, "bench after",
"uint32 1.662, uint64 1.684, float 0.635, float32 1.609.\n",
"uint32 1.662, uint64 1.684, float 0.635, float32 1.609.\n"
"* **After (rev 100, same conditions):** int 0.648, byte 0.845, uint32 0.845, uint64 0.844, float 0.647, float32 0.795. The sized integer "
"loops take about half the time (2.6-2.7 times the `int` loop before, 1.3 times now), `float32` went from 2.5 to 1.2 times `float`; "
"`int` / `float` differ by under 2 percent.\n")
p.edit(A, "work board", "B built, not yet run (rev 100);", "B done (rev 100, confirmed green);")
p.edit(A, "status B",
"| built (rev 100), not yet run by the maintainer; step 1 = `bin-6a-bench-baseline` (rev 99) |",
"| done (rev 100), confirmed green: 360 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows; step 1 = `bin-6a-bench-baseline` (rev 99) |")
p.edit(A, "status C1", "| C1 | `bin-7a-seq-accessors` | open (after B) |", "| C1 | `bin-7a-seq-accessors` | open (next) |")

p.run()
