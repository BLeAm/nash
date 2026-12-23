#!/usr/bin/env python3
"""
docs-perf-vm-r4-close: record the R4 results and close the round. Documentation only, no build needed.
    python3 tools/patch_docs_perf_vm_r4_close.py --dry-run
    python3 tools/patch_docs_perf_vm_r4_close.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-r4-close", title="close round R4", requires=["perf-vm-4-typed-eval"])

p.edit("ARCHITECTURE.md", "revision 189",
"**Revision 188** (2026-12-23).",
"**Revision 189** (2026-12-23).")

p.edit("docs/HISTORY.md", "history entry",
"""  `tryAssignInt` (15); conditions, range bounds, int operators and int assignments build no temporary `Val`. Tests n710-n712.
""",
"""  `tryAssignInt` (15); conditions, range bounds, int operators and int assignments build no temporary `Val`. Tests n710-n712.
- **Rev 189** (2026-12-23) `docs-perf-vm-r4-close` (docs only): rev 188 confirmed green (629 passed) and kept; numbers in 27.11.
  Next round R5.
""")

p.edit("docs/roadmaps/27-perf-vm.md", "status board",
"""| R4 | delivered, not measured | `perf-vm-4-typed-eval`; keep or revert by rule 3 of 27.4 |
""",
"""| R4 | closed, kept | 27.11 |
| R5 | next | read roadmap 24: `ExecSig` slimming was dropped there at gate H |
""")

p.edit("docs/roadmaps/27-perf-vm.md", "R4 results",
"""## 27.10 R0 `perf` results""",
"""## 27.11 R4 results (maintainer, same machine and probe as 27.9)

| case | base s before -> after | PGO s before -> after |
|---|---|---|
| `loop_math` | 0.311 -> 0.129 (-59%) | 0.239 -> 0.107 (-55%) |
| `proc_calls` | 0.089 -> 0.071 (-20%) | 0.076 -> 0.063 (-17%) |
| `seq_ops` | 0.186 -> 0.156 (-16%) | 0.194 -> 0.174 (-10%) |
| `objects` | 0.265 -> 0.268 (+1%) | 0.256 -> 0.262 (+2%) |
| `text_words` | 0.058 -> 0.057 (-2%) | 0.051 -> 0.051 (0%) |
| `str_param` | 0.085 -> 0.085 (0%) | 0.082 -> 0.083 (+1%) |

Tests: `run_tests.py` 629 passed, `check_sync.py` in sync (49 / 384 / 390).
Open: the PGO training run of this probe reported 628 passed, 1 failed (test name not captured). A separate run with an
instrumented build passed 629. If it shows up again, capture the name before anything else.

## 27.10 R0 `perf` results""")

p.edit("docs/STATUS.md", "work board",
"""R0, R1 closed (rev 187); R4 delivered (rev 188), waiting for tests and bench |""",
"""R0, R1 closed (rev 187); R4 closed (rev 189); next R5 |""")

p.edit("docs/STATUS.md", "last verified state",
"""`str-3b-borrow-exec` (rev 183, confirmed rev 184; roadmap 26 closed), latest verified state:""",
"""`perf-vm-4-typed-eval` (rev 188, confirmed rev 189), latest verified state: `run_tests.py` 629 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).

`str-3b-borrow-exec` (rev 183, confirmed rev 184; roadmap 26 closed), earlier verified state:""")

p.edit("docs/TESTING.md", "test index",
"""* n703 (`str-add-inplace`; green at 616):""",
"""* n710-n712 (`perf-vm-4-typed-eval`; green at 629): int operators, conditions, range bounds and assignments; evaluation order and
  short circuit; division by zero.
* n703 (`str-add-inplace`; green at 616):""")

p.run()
