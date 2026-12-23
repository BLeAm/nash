#!/usr/bin/env python3
"""docs-perf-vm-r7-tests: docs only. Records the green test run of R7."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-r7-tests", title="record the green run of R7", requires=["docs-perf-vm-r7-close"])

p.edit("ARCHITECTURE.md", "revision", "**Revision 197** (2026-12-23).", "**Revision 198** (2026-12-23).")

p.edit("docs/roadmaps/27-perf-vm.md", "test results",
"""Test results of the R7 build: not reported yet.""",
"""R7 build: `run_tests.py` 636 passed, 0 failed, 0 skipped; `run_repl_tests.py` 34 passed; `check_sync.py` in sync
(49 / 384 / 390).""")

p.edit("docs/STATUS.md", "latest verified state",
"""`perf-vm-6c-borrow-field` (rev 192, confirmed rev 193), latest verified state:""",
"""`perf-vm-7-int-sort` (rev 195, confirmed rev 198), latest verified state: `run_tests.py` 636 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.

`perf-vm-6c-borrow-field` (rev 192, confirmed rev 193), earlier verified state:""")

p.edit("docs/HISTORY.md", "rev 198",
"""  `proc_calls` with and without R7; R7 kept (27.18).
""",
"""  `proc_calls` with and without R7; R7 kept (27.18).
- **Rev 198** (2026-12-23) `docs-perf-vm-r7-tests` (docs only): R7 green: 636 tests, 34 REPL tests, `check_sync.py`
  in sync.
""")

p.run()
