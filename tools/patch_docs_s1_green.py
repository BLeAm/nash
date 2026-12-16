#!/usr/bin/env python3
"""
Docs only: S1 `stats-1-seq` is green; gate G is decided: P1 `pack-1-float` and P2 `pack-2-int` are dropped.
Base: branch math_random_stat, 167e0ef + stats-1-seq.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-s1-green", title="S1 green, gate G: packed seq[float] / seq[int] dropped", requires=["stats-1-seq"])

p.edit("ARCHITECTURE.md", "revision", "**Revision 126** (2026-12-17).", "**Revision 127** (2026-12-17).")
p.edit("docs/HISTORY.md", "history",
"tests n510-n519, bench `tests/bench/stats_loop.nash`. Not built by the author.\n",
"tests n510-n519, bench `tests/bench/stats_loop.nash`. Not built by the author.\n* **Rev 127** (2026-12-17), `docs-s1-green`: docs only. S1 is green (444 passed, 0 failed, 0 skipped; check_sync 48 / 383 / 389; 16 REPL tests). Gate G: P1 and P2 are dropped (23.9).\n")
p.edit("docs/STATUS.md", "verified state",
"F1b `fmt-2-spec` (rev 124), latest verified state:",
"F1b `fmt-2-spec` (rev 124):")
p.edit("docs/STATUS.md", "S1 state",
"370 builtins typed, 376 documented rows).\n",
"370 builtins typed, 376 documented rows).\n\nS1 `stats-1-seq` (rev 126), latest verified state: `run_tests.py` 444 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 383 builtins typed, 389 documented rows); `run_repl_tests.py` 16 tests, 0 failed.\n")

F = "docs/roadmaps/23-math-random-stats.md"
p.edit(F, "goal item 5", "5. **Packed `seq[float]`** (optional, only after a measurement):", "5. **Packed `seq[float]`** (DROPPED at gate G, 23.9; it was optional, only after a measurement):")
p.edit(F, "D14", "* **D14 — Packed floats are a representation, not a type (round P1).**", "* **D14 (not used, P1 dropped) — Packed floats are a representation, not a type (round P1).**")
p.edit(F, "Q8", "| decided at the gate of 23.5 (P2), not before |", "| no: P2 dropped at gate G (23.9) |")
p.edit(F, "P1 bullet", "* **P1 — `pack-1-float` (", "* **P1 (DROPPED, 23.9) — `pack-1-float` (")
p.edit(F, "P2 bullet", "* **P2 — `pack-2-int` (decision, NOT planned).**", "* **P2 (DROPPED, 23.9) — `pack-2-int` (it was a decision, not planned).**")
p.edit(F, "board S1",
"| delivered (rev 126), not yet confirmed green | n510-n519 |",
"| green (rev 127): 444 passed, 0 failed, 0 skipped; check_sync 48 / 383 / 389; 16 REPL tests | n510-n519 |")
p.edit(F, "board G P1 P2",
"""| G | gate | not started | — | maintainer sends bench numbers |
| P1 | `pack-1-float` | decision after G | n520-n529 | |
| P2 | `pack-2-int` | not planned | — | 23.5 |
""",
"""| G | gate | done (rev 127): P1 and P2 dropped | — | 23.9 |
| P1 | `pack-1-float` | dropped | n520-n529 not used | 23.9 |
| P2 | `pack-2-int` | dropped | — | 23.9 |
""")
p.edit(F, "gate note",
"Expected `check_sync`: 48 / 383 / 389.\n",
"""Expected `check_sync`: 48 / 383 / 389.
* **Gate G (rev 127): P1 and P2 are DROPPED** (maintainer, on the assistant's recommendation, judged by practical use). Measured by the maintainer: `math_loop` 0.53 s, max RSS 5092 KB; `stats_loop` (20 x `sum` + `mean` over 1000000 floats, including building the seq) 0.38 s, max RSS 80692 KB. The stats speed is already sufficient and packing could save only a fraction of 0.38 s. The remaining benefit is memory, which matters only for scripts holding millions of numbers; the cost is a change at every seq accessor and `sqElems` site. P2 is riskier still (`seq[int]` is the most common container) and no int bench was run. Reopen only if a real script runs out of memory or is too slow because of a large numeric seq; measure that script first.
""")

p.run()
