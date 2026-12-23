#!/usr/bin/env python3
"""docs-perf-vm-r7-close: docs only. `proc_calls` explained by perf stat; R7 kept."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-r7-close", title="close R7", requires=["docs-perf-vm-r7-result"])

p.edit("ARCHITECTURE.md", "revision", "**Revision 196** (2026-12-23).", "**Revision 197** (2026-12-23).")

p.edit("docs/roadmaps/27-perf-vm.md", "status row",
"""| R7 | measured; `proc_calls` check open | 27.18; test n722 |
""",
"""| R7 | closed, kept | 27.18; test n722 |
""")

p.edit("docs/roadmaps/27-perf-vm.md", "check result",
"""layout or noise: keep. More instructions from a patch: find that code before closing.
""",
"""layout or noise: keep. More instructions from a patch: find that code before closing.

**Checked** (maintainer, `perf stat -r 50`, `proc_calls`):

| binary | instructions | cycles | time |
|---|---|---|---|
| R6c | 686,535,700 | 182,774,951 | 42.1 ms |
| R7 | 686,534,169 | 205,017,110 | 46.9 ms |

Same instructions, about 12% more cycles: R7 adds no work here; code layout is the likely reason (NOT proven). R6c itself
is at the 0.042 s from before R6c. R7 is kept as an exception to the 5% limit of 27.4, for `seq_ops` -27%. If a later
build still shows it, compare `perf stat` front-end and branch events first.
""")

p.edit("docs/STATUS.md", "work board",
"""R3 closed without code, R7 delivered (27.17) |""",
"""R3 closed without code, R7 closed and kept (27.18); no round planned |""")

p.edit("docs/HISTORY.md", "rev 197",
"""  +7% against after-R6c, +12% against before-R6c, to be checked (27.18).
""",
"""  +7% against after-R6c, +12% against before-R6c, to be checked (27.18).
- **Rev 197** (2026-12-23) `docs-perf-vm-r7-close` (docs only): `perf stat` shows equal instruction counts for
  `proc_calls` with and without R7; R7 kept (27.18).
""")

p.run()
