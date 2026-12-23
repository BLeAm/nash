#!/usr/bin/env python3
"""docs-perf-vm-close: docs only. Final probe of roadmap 27, R2 dropped, roadmap closed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-close", title="close roadmap 27", requires=["docs-perf-vm-r7-tests"])

p.edit("ARCHITECTURE.md", "revision", "**Revision 198** (2026-12-23).", "**Revision 199** (2026-12-23).")

p.edit("docs/roadmaps/27-perf-vm.md", "status rows",
"""| R7 | closed, kept | 27.18; test n722 |
""",
"""| R7 | closed, kept | 27.18; test n722 |
| R2 | dropped | 27.19: the `evalExpr` frame is still 640 bytes |
| roadmap | CLOSED (rev 199) | 27.19 |
""")

p.edit("docs/roadmaps/27-perf-vm.md", "27.19",
"""## 27.13 R6b design""",
"""## 27.19 Final state (roadmap closed)

`tools/perf_probe.sh` after R7 (maintainer, Nim 2.4.5, gcc 15.2.0); Nash / Python in brackets.

| case | base s | PGO s | target (27.6) |
|---|---|---|---|
| `loop_math` | 0.125 (0.86) | 0.097 (0.68) | 1.2, met |
| `proc_calls` | 0.047 (1.90) | 0.038 (1.58) | 2.0, met |
| `seq_ops` | 0.113 (1.51) | 0.098 (1.30) | 1.5, met with PGO; base varies 1.28 - 1.51 with the Python time |
| `objects` | 0.201 (2.89) | 0.189 (2.78) | 2.2, not met; RSS 48-49 MB meets 50 MB |
| `text_words` | 0.057 (2.98) | 0.052 (2.72) | 2.0, not met |

PGO training run: 636 passed, 0 failed (the unnamed failure of 27.11 / 27.12 did not show up; cause never found).
Frames (bytes): `evalBuiltin` 2152, `execStmt` 704, `evalExpr` 640, `assignLVal` 472, `callProc` 368.

**If someone reopens it.** One candidate is visible: on `objects`, name lookup and object construction (`memcmp`,
`[]=`, `[]`, `internField`, `hashFarm`, `contains`) sum to about 15% self time. The report has no call graph, so how
much of it belongs to construction (14: temporary `provided` map, `internField` per field) is NOT known: take a call
graph first. It would not reach 2.2 alone. `text_words` shows no single cost.

## 27.13 R6b design""")

p.edit("docs/STATUS.md", "work board",
"""R3 closed without code, R7 closed and kept (27.18); no round planned |""",
"""roadmap closed (rev 199, 27.19) |""")

p.edit("docs/HISTORY.md", "rev 199",
"""- **Rev 198** (2026-12-23) `docs-perf-vm-r7-tests` (docs only): R7 green: 636 tests, 34 REPL tests, `check_sync.py`
  in sync.
""",
"""- **Rev 198** (2026-12-23) `docs-perf-vm-r7-tests` (docs only): R7 green: 636 tests, 34 REPL tests, `check_sync.py`
  in sync.
- **Rev 199** (2026-12-23) `docs-perf-vm-close` (docs only): final probe, PGO training run green (636), R2 dropped,
  roadmap 27 closed (27.19).
""")

p.run()
