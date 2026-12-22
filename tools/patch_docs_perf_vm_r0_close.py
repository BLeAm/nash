#!/usr/bin/env python3
"""Docs only: roadmap 27, record the R0 perf results, close R0 and R1, choose R4 as the next round."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-r0-close", title="close roadmap 27 R0/R1, next R4")
R = "docs/roadmaps/27-perf-vm.md"

p.edit(R, "board",
       "| R0 | done except `perf` (blocked by `perf_event_paranoid`) | 27.9 |\n| R1 | delivered | `tools/build_release.sh` |\n",
       """| R0 | closed | 27.9, 27.10 |
| R1 | closed | `tools/build_release.sh`; the same PGO steps in `perf_probe.sh` passed 626 tests |
| R4 | next | chosen from 27.10 |

## 27.10 R0 `perf` results (non-PGO `-g` build; percent of samples, sums of the listed symbols)

| case | `evalExpr` | `execStmt` | `=destroy/copy/sink/wasMoved` | memset | other |
|---|---|---|---|---|---|
| `loop_math` | 33 | 18 | 23 | 17 | |
| `proc_calls` | 24 | 14 | 30 | 10 | `callProc` 12 |
| `seq_ops` | 20 | 7 | 28 | 11 | `sort` 12, `evalBuiltin` 4 |
| `objects` | 17 | 4 | 13 | 6 | cycle collector about 16 |
| `text_words` | 17 | 6 | 18 | 10 | `evalBuiltin` 10 |

* Next round: R4. `loop_math` spends about 40% in value hooks and memset. HYPOTHESIS: many of them come from
  temporary `Val`s of int / bool expressions. Check in 14 / 15 first; if they come from the statement signal, do R5.
* R2 stays low priority (640 byte frame). R3 has weak evidence (`evalBuiltin` 4-10%).
""")

p.edit("ARCHITECTURE.md", "revision", "**Revision 186** (2026-12-23)", "**Revision 187** (2026-12-23)")
p.edit("docs/HISTORY.md", "history", "`tools/build_release.sh` (gcc PGO). No change in `src/`.",
       "`tools/build_release.sh` (gcc PGO). No change in `src/`.\n- **Rev 187** (2026-12-23) `docs-perf-vm-r0-close` (docs only): `perf` results (27.10); R0 and R1 closed; next round R4.")
p.edit("docs/STATUS.md", "work board", "R0 measured (rev 186, `perf` pending); R1 PGO script delivered", "R0, R1 closed (rev 187); next R4")
p.run()
