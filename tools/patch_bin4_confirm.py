#!/usr/bin/env python3
"""
docs-bin4-confirm: docs-only patch. Records that `bin-4-repl-manual` was confirmed green by the maintainer
(336 passed, 0 failed, 0 skipped; check_sync in sync) and closes section 21. ARCHITECTURE.md rev 93 -> 94.

Run from the repository root:
    python3 tools/patch_bin4_confirm.py --dry-run
    python3 tools/patch_bin4_confirm.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-bin4-confirm",
          title="Docs: bin-4-repl-manual confirmed green (336 passed), section 21 finished",
          requires=["bin-4-repl-manual", "bin-4-fix-n420"])

# base commit seen by the author: ef865ea + bin-4-repl-manual (rev 93) + bin-4-fix-n420

A = "ARCHITECTURE.md"

p.edit(A, "revision line", r"""**Revision 93** (2026-12-09).""", r"""**Revision 94** (2026-12-09).""")

p.edit(A, "history entry rev 94",
r"""`check_sync.py` unchanged: 48 lexer words, 322 builtins typed, 328 documented rows).""",
r"""`check_sync.py` unchanged: 48 lexer words, 322 builtins typed, 328 documented rows).
rev 94 = docs only, `docs-bin4-confirm`: `bin-4-repl-manual` confirmed green by the maintainer (`run_tests.py`: 336 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows; `run_repl_tests.py`: 14 tests, 0 failed, after the test-only fix `bin-4-fix-n420`: the expected file of n420 listed the sorted base64 completions in the wrong order). The two assumptions of rev 93 held (n419b's `openStream` substring, `readBytes` of a missing file raising IOError). Section 21 is finished; no source change.""")

p.edit(A, "last verified state",
r"""Last verified state (rev 92, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 333 passed""",
r"""Last verified state (rev 93, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 336 passed""")

p.edit(A, "last verified REPL tests",
r"""`python3 tools/run_repl_tests.py` was last reported at rev 72 (13 tests, 0 failed) and has not changed since.""",
r"""`python3 tools/run_repl_tests.py` was last reported at rev 93 (14 tests, 0 failed, n420 included).""")

p.edit(A, "21.4 round 4 status",
r"""delivered in rev 93 (not yet run by the maintainer). Tests: n418""",
r"""done (rev 93 source, confirmed green in rev 94: 336 passed, 0 failed, 0 skipped; check_sync in sync). Tests: n418""")

p.edit(A, "21.6 row 4 state",
r"""delivered (rev 93, base `ef865ea`, branch `dev-byte_uint8`; expected: 336 passed in `run_tests.py`, one more REPL test, `check_sync.py` in sync with 322 typed / 328 rows)""",
r"""done (rev 93 source, confirmed green in rev 94: 336 passed, 0 failed, 0 skipped; check_sync in sync with 322 typed / 328 rows; base `ef865ea`, branch `dev-byte_uint8`)""")

p.edit(A, "21.6 row 4 assumptions",
r"""Assumptions to verify: n419b's substring `openStream`, and that `readBytes` of a missing file is an IOError. Section 21 is finished after this round""",
r"""Assumptions (n419b's substring `openStream`; `readBytes` of a missing file is an IOError) held in the green run. Section 21 is finished""")

p.edit(A, "work board 14.9",
r"""round 4 `bin-4-repl-manual` delivered (rev 93, not yet run: expected 336 tests)""",
r"""round 4 `bin-4-repl-manual` done (rev 94, 336 tests green); section 21 finished""")

if __name__ == "__main__":
    p.run()
