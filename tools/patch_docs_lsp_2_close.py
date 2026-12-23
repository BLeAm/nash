#!/usr/bin/env python3
"""
docs-lsp-2-close (docs only): roadmap 28 L2 is green. No build needed; --dry-run first.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-lsp-2-close", title="docs: LSP L2 green", requires=["claude-lsp-2b-overlay-merge"])

p.edit("ARCHITECTURE.md", "revision",
       "**Revision 210** (2026-12-24)", "**Revision 211** (2026-12-24)")

p.edit("docs/HISTORY.md", "history entry",
"""  (28.16); scenarios 08-09.
""",
"""  (28.16); scenarios 08-09.
- **Rev 211** (2026-12-24) `docs-lsp-2-close` (docs only): L2 (revs 209-210) green: 643 tests, 34 REPL tests,
  9 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync.
""")

p.edit("docs/STATUS.md", "last verified state",
"`lsp-1-server` (rev 208), latest verified state: ",
"""`lsp-2b-overlay-merge` (rev 210), latest verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 9 passed, 0 failed; `check_lsp_recovery.py` 0 failed.

`lsp-1-server` (rev 208), earlier verified state: """)

p.edit("docs/roadmaps/28-lsp.md", "status board",
"""| L2a | run (rev 209), memory check failed | | 28.15 |
| L2b | delivered (rev 210), not run yet | | 28.16 |
""",
"""| L2 | done (rev 210, confirmed rev 211) | not reported | 28.15, 28.16 |
""")

p.edit("docs/roadmaps/28-lsp.md", "memory result",
"""* Memory: cause not yet known. `GC_fullCollect` after each analysis rules out late cycle collection; the check
  prints a series per kind of document.
""",
"""* Memory: without a collect, RSS went from 5504 to 12304 KB over 1000 changes (rev 209). With `GC_fullCollect`
  after each analysis it stays level (about 4.3 MB over 2000 changes of each kind of document): the growth was
  garbage waiting for the cycle collector. The cost of the collect on a large document is not measured.
""")

p.edit("docs/roadmaps/28-lsp.md", "L3 also needs 24b",
"| 04, 08, 10, 11, 16, 24c, 24d |", "| 04, 08, 10, 11, 16, 24b, 24c, 24d (new) |")

p.run()
