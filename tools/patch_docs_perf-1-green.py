#!/usr/bin/env python3
"""
Docs only: record the green run of round P1 (rev 130 + the test fix of rev 131). No build needed.

Run from the repository root:
    python3 tools/patch_docs_perf-1-green.py --dry-run
    python3 tools/patch_docs_perf-1-green.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-1-green",
          title="record the green run of perf P1 (rev 132)",
          requires=["perf-1-range-in-case", "perf-1-fix-tests"])

p.edit("ARCHITECTURE.md", "revision line",
"""**Revision 131** (2026-12-18).""",
"""**Revision 132** (2026-12-18).""")

p.edit("docs/HISTORY.md", "history entry rev 132",
"""they now define `minInt` / `maxInt` from literals. Not yet run.""",
"""they now define `minInt` / `maxInt` from literals. Not yet run.
* **Rev 132** (2026-12-18), `docs-perf-1-green`: docs only. P1 (rev 130, with the test fix of rev 131) is green, reported by the maintainer: 460 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows). The count matches 444 + n520-n527 (rev 128) + n530-n537. Bench `range_in` not reported.""")

p.edit("docs/STATUS.md", "S1 is no longer the latest state",
"""S1 `stats-1-seq` (rev 126), latest verified state:""",
"""S1 `stats-1-seq` (rev 126):""")

p.edit("docs/STATUS.md", "last verified state: P1",
"""`run_repl_tests.py` 16 tests, 0 failed.
""",
"""`run_repl_tests.py` 16 tests, 0 failed.

P1 `perf-1-range-in-case` (rev 130, test fix rev 131), latest verified state: `run_tests.py` 460 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows).
""")

p.edit("docs/STATUS.md", "work board row for the perf tune",
"""P1 patch delivered (rev 130, not yet built or run); P2 open;""",
"""P1 done (rev 131, confirmed green; bench not reported); P2 open;""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.7 status board: P1",
"""| P1 | `perf-1-range-in-case` | patch delivered (rev 130, base `aab25ed`); not built or run by the author |""",
"""| P1 | `perf-1-range-in-case` | done: rev 130 (base `aab25ed`) + test fix rev 131, confirmed green (rev 132, 460 tests) |""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.9 result of P1",
"""in a `.nash` file write `9223372036854775807` and `-9223372036854775807 - 1`.""",
"""in a `.nash` file write `9223372036854775807` and `-9223372036854775807 - 1`.
* **P1 green (rev 132).** 460 passed, 0 failed, 0 skipped. Still open: the `range_in` numbers (seconds and max RSS, this build against `nash_latest`, `/usr/bin/time -v`); gate H needs them.""")

p.run()
