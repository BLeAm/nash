#!/usr/bin/env python3
"""
Docs only: record the green run and benches of round P2. No build needed.

Run from the repository root:
    python3 tools/patch_docs_perf-2-green.py --dry-run
    python3 tools/patch_docs_perf-2-green.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-2-green",
          title="record the green run and benches of perf P2 (rev 134)",
          requires=["perf-2-vm-types-guard"])

p.edit("ARCHITECTURE.md", "revision line",
"""**Revision 133** (2026-12-18).""",
"""**Revision 134** (2026-12-18).""")

p.edit("docs/HISTORY.md", "history entry rev 134",
"""benches `call_user`, `dot_len`. Not built by the author.""",
"""benches `call_user`, `dot_len`. Not built by the author.
* **Rev 134** (2026-12-18), `docs-perf-2-green`: docs only. P2 (rev 133) is green, reported by the maintainer: 464 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows). Benches in 24.9. Next: gate H.""")

p.edit("docs/STATUS.md", "P1 is no longer the latest state",
"""P1 `perf-1-range-in-case` (rev 130, test fix rev 131), latest verified state:""",
"""P1 `perf-1-range-in-case` (rev 130, test fix rev 131):""")

p.edit("docs/STATUS.md", "last verified state: P2",
"""(48 lexer words, 384 builtins typed, 390 documented rows).
""",
"""(48 lexer words, 384 builtins typed, 390 documented rows).

P2 `perf-2-vm-types-guard` (rev 133), latest verified state: `run_tests.py` 464 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows).
""")

p.edit("docs/STATUS.md", "work board row for the perf tune",
"""P2 patch delivered (rev 133, not yet built or run);""",
"""P2 done (rev 133, confirmed green); next: gate H;""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.7 status board: P2",
"""patch delivered (rev 133); not built or run by the author |""",
"""done (rev 133), confirmed green (rev 134, 464 tests) |""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.9 benches of P2",
"""Keep the P1 binary as `nash_latest` before building P2.""",
"""Keep the P1 binary as `nash_latest` before building P2.
* **P2 benches (maintainer, one run each, P1 binary `nash_P1` -> P2 binary `nash_latest`):** `call_user` 0.127 s -> 0.122 s, max RSS 4884 -> 4824 KB; `dot_len` 0.243 s -> 0.236 s, 4908 -> 4968 KB. A difference of 3-4% from single runs cannot be told apart from noise; the 5-15% estimate of 24.4 is not confirmed.""")

p.run()
