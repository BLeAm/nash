#!/usr/bin/env python3
"""
docs-tmpl-2a-green: docs only. Records that T2a (`tmpl-2a-declare-capture`, rev 141) is green (reported by the maintainer):
481 passed, 0 failed, 0 skipped; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows).
Apply BEFORE `tmpl-2b-expand`. Run from the repository root:  python3 tools/patch_docs_tmpl_2a_green.py --dry-run
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-tmpl-2a-green",
          title="rev 142: T2a confirmed green (481 passed)",
          requires=[])

# base commit seen by the author: f0176d3 + T1 + T2a

p.edit("ARCHITECTURE.md", "revision number 141 -> 142",
       "**Revision 141** (2026-12-19).",
       "**Revision 142** (2026-12-19).")

p.edit("docs/HISTORY.md", "rev 142 entry",
       "(expected: 477 + 4 = 481 passed). Behaviour change: `template` is no longer an identifier.",
       "(expected: 477 + 4 = 481 passed). Behaviour change: `template` is no longer an identifier.\n"
       "* **Rev 142** (2026-12-19), `docs-tmpl-2a-green`: docs only. T2a (rev 141) is green, reported by the maintainer: 481 passed, "
       "0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows). 481 = 477 + 4 as "
       "expected; the lexer words went from 48 to 49 because of the `template` keyword. The numbers of the `tests/bench/parse_calls.nash` "
       "run (D3, D12) are still to be written into 25.9 by the maintainer. T2a is the base of T2b.")

p.edit("docs/STATUS.md", "verified state after T2a",
       "T1 `tmpl-1-pragma-syntax` (rev 139), latest verified state:",
       "T2a `tmpl-2a-declare-capture` (rev 141, confirmed rev 142), latest verified state: `run_tests.py` 481 passed, 0 failed, 0 skipped; "
       "`check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).\n\n"
       "T1 `tmpl-1-pragma-syntax` (rev 139), earlier verified state:")

p.edit("docs/STATUS.md", "work board: T2a done",
       "T2a `tmpl-2a-declare-capture` delivered (rev 141, not yet run); state per round: 25.7",
       "T2a `tmpl-2a-declare-capture` done (rev 141, confirmed green at rev 142); state per round: 25.7")

p.edit("docs/roadmaps/25-templates.md", "25.7 row T2a",
       "delivered (rev 141, base `f0176d3` + T1), NOT yet run; expected 481 tests",
       "done, green (rev 141, confirmed rev 142; base `f0176d3` + T1): 481 passed, 0 failed, 0 skipped; check_sync in sync "
       "(49 lexer words, 384 builtins typed, 390 documented rows)")

p.edit("docs/roadmaps/25-templates.md", "25.9 T2a header",
       "* **T2a (rev 141, NOT yet run).** Done as planned",
       "* **T2a (rev 141, confirmed green at rev 142: 481 passed).** Done as planned")

p.run()
