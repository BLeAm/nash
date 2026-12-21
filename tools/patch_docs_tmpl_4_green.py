#!/usr/bin/env python3
"""
docs-tmpl-4-green: docs-only patch recording the green run of round T4 (`tmpl-4-block-args` + `tmpl-4b-stmt-expand` + `tmpl-4c-fix-n583b`).
Run from the repository root (documentation only - no rebuild needed):

    python3 tools/patch_docs_tmpl_4_green.py --dry-run
    python3 tools/patch_docs_tmpl_4_green.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-tmpl-4-green",
          title="docs: mark round T4 green (rev 147, 509 passed)",
          requires=["tmpl-4c-fix-n583b"])

p.edit("ARCHITECTURE.md", "revision number 146 -> 147",
r"""**Revision 146** (2026-12-19).""",
r"""**Revision 147** (2026-12-19).""")

p.edit("docs/STATUS.md", "latest verified state: T4 green at 509 passed",
r"""T3 `tmpl-3-hygiene` (rev 145, confirmed rev 146), latest verified state: `run_tests.py` 500 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).""",
r"""T4 `tmpl-4-block-args` (rev 146, confirmed rev 147), latest verified state: `run_tests.py` 509 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).

T3 `tmpl-3-hygiene` (rev 145, confirmed rev 146), earlier verified state: `run_tests.py` 500 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).""")

p.edit("docs/STATUS.md", "work board state column: T4 confirmed green",
r"""T4 `tmpl-4-block-args` delivered (rev 146, not yet run); state per round: 25.7""",
r"""T4 `tmpl-4-block-args` done (rev 146, confirmed green at rev 147: 509 tests); state per round: 25.7""")

p.edit("docs/HISTORY.md", "rev 147 entry",
r"""Tests n582-n587, n586b, n587b (expected: 500 + 8 = 508 passed).""",
r"""Tests n582-n587, n586b, n587b (expected: 500 + 8 = 508 passed).
* **Rev 147** (2026-12-19), `docs-tmpl-4-green`: docs only. T4 (`tmpl-4-block-args` + `tmpl-4b-stmt-expand` + test fix `tmpl-4c-fix-n583b`) is green, reported by the maintainer: 509 passed, 0 failed, 0 skipped (500 + 9: n582, n583, n583b, n584, n585, n586, n586b, n587, n587b); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows). `tmpl-4b-stmt-expand` fixed n583 (`'return' cannot leave a block expression`) by expanding statement-position template calls (`of skExpr:` in 11, and trailing template calls of `skProc` / `ekLambda`) directly into `skGroup` (`tryExpandTemplateStmt`, 10) instead of `ekBlock{blkNoScope}`, with `stmtsTailType` / `tailValueKind` / `applyTailReturn` / `tailMismatch` + `coerceTailGroup` stepping into `skGroup`. T4 is the base of T5.""")

p.edit("docs/roadmaps/25-templates.md", "25.7 row T4 marked done, green",
r"""| T4 | `tmpl-4-block-args` + `tmpl-4b-stmt-expand` | delivered (rev 146, base `f0176d3` + T1..T3); expected 509 tests | n582-n587, n583b, n586b, n587b | 04 (`callBlkLo`/`callBlkHi`), 07 (`parseStmt` trailing `:`), 10 + 11 (block arg + stmt-level `skGroup` expansion); hand-off: 25.9 |""",
r"""| T4 | `tmpl-4-block-args` + `tmpl-4b-stmt-expand` + `tmpl-4c-fix-n583b` | done, green (rev 146, confirmed rev 147; base `f0176d3` + T1..T3): 509 passed, 0 failed, 0 skipped; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows) | n582-n587, n583b, n586b, n587b | 04 (`callBlkLo`/`callBlkHi`), 07 (`parseStmt` trailing `:`), 10 + 11 (block arg + stmt-level `skGroup` expansion); hand-off: 25.9 |""")

p.edit("docs/roadmaps/25-templates.md", "25.9 T4 note marked confirmed green",
r"""* **T4 (rev 146, NOT yet run).**""",
r"""* **T4 (rev 146, confirmed green at rev 147: 509 passed, 0 failed, 0 skipped; check_sync 49 / 384 / 390).**""")

p.run()
