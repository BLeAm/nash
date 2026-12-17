#!/usr/bin/env python3
"""
Docs only: record the green run and bench of round P5. No build needed.

Run from the repository root:
    python3 tools/patch_docs_perf-5-green.py --dry-run
    python3 tools/patch_docs_perf-5-green.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-5-green",
          title="record the green run and bench of perf P5 (rev 137)",
          requires=["perf-5-builtin-env"])

p.edit("ARCHITECTURE.md", "revision line",
"""**Revision 136** (2026-12-18).""",
"""**Revision 137** (2026-12-18).""")

p.edit("docs/HISTORY.md", "history entry rev 137",
"""a builtin call no longer allocates a closure environment. Tests n542-n543. Not built by the author.""",
"""a builtin call no longer allocates a closure environment. Tests n542-n543. Not built by the author.
* **Rev 137** (2026-12-18), `docs-perf-5-green`: docs only. P5 (rev 136) is green, reported by the maintainer: 466 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows). `math_loop` 0.522 s -> 0.471 s.""")

p.edit("docs/STATUS.md", "P2 is no longer the latest state",
"""P2 `perf-2-vm-types-guard` (rev 133), latest verified state:""",
"""P2 `perf-2-vm-types-guard` (rev 133):""")

p.edit("docs/STATUS.md", "last verified state: P5",
"""P2 `perf-2-vm-types-guard` (rev 133):""",
"""P5 `perf-5-builtin-env` (rev 136), latest verified state: `run_tests.py` 466 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows).

P2 `perf-2-vm-types-guard` (rev 133):""")

p.edit("docs/STATUS.md", "work board row for the perf tune",
"""gate H: P3 and P4 dropped (rev 135), section finished;""",
"""gate H: P3 and P4 dropped (rev 135); P5 done (rev 136, confirmed green), section finished;""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.7 status board: P5",
"""patch delivered (rev 136); not built or run by the author |""",
"""done (rev 136), confirmed green (rev 137, 466 tests) |""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.9 bench of P5",
"""`Table[string, ref]` lookup (NOT checked).""",
"""`Table[string, ref]` lookup (NOT checked).
* **P5 bench (maintainer, one run each, `nash_P2` -> `nash_latest`):** `math_loop` 0.522 s -> 0.471 s (about 10% less), max RSS 5184 -> 5136 KB. The P2 binary gave 0.505 s in the gate H run, so single runs vary by a few percent.""")

p.run()
