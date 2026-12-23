#!/usr/bin/env python3
"""docs-perf-vm-r7-result: docs only. R7 bench numbers and the open `proc_calls` check."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-r7-result", title="record the R7 bench", requires=["perf-vm-7-int-sort"])

p.edit("ARCHITECTURE.md", "revision", "**Revision 195** (2026-12-23).", "**Revision 196** (2026-12-23).")

p.edit("docs/roadmaps/27-perf-vm.md", "status row",
"""| R7 | delivered, not measured | `perf-vm-7-int-sort` (27.17); test n722 |
""",
"""| R7 | measured; `proc_calls` check open | 27.18; test n722 |
""")

p.edit("docs/roadmaps/27-perf-vm.md", "27.18",
"""## 27.13 R6b design""",
"""## 27.18 R7 results (maintainer, `bench.py --runs 15 --ratio`)

| case | R7 | against after-R6c | against before-R6c | Nash / Python | target |
|---|---|---|---|---|---|
| `seq_ops` | 0.115 s | -25% | -26% | 1.28 | 1.5, met |
| `proc_calls` | 0.047 s | **+7%** | **+12%** | 1.91 | 2.0, met |
| `objects` | 0.204 s | +5% | -21% | 3.03 | 2.2, not met |
| `text_words` | 0.057 s | 0% | 0% | 2.99 | 2.0, not met |
| `loop_math` | 0.127 s | +2% | +1% | 0.91 | 1.2, met |

`seq_pass` (11-12 ms, "small") reads +6% against after-R6c. Test results of the R7 build: not reported yet.

**Open: `proc_calls`.** 0.042 s before R6c, 0.044 s with R6c, 0.047 s with R7. R7 changes only the default sort, so noise
or code layout is possible (NOT checked); R6c added code to `evalExpr`, so a real cost is possible too. Check with
`perf stat -r 50` on the three binaries: compare `instructions` (stable) and `cycles`. Same instructions, other cycles =
layout or noise: keep. More instructions from a patch: find that code before closing.

## 27.13 R6b design""")

p.edit("docs/HISTORY.md", "rev 196",
"""  default sort of plain ints uses an int array (13); test n722. No behaviour change intended.
""",
"""  default sort of plain ints uses an int array (13); test n722. No behaviour change intended.
- **Rev 196** (2026-12-23) `docs-perf-vm-r7-result` (docs only): `seq_ops` -25% with R7 (1.28 x Python); `proc_calls`
  +7% against after-R6c, +12% against before-R6c, to be checked (27.18).
""")

p.run()
