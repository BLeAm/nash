#!/usr/bin/env python3
"""
docs-bin2-confirmed: documentation only (no build needed). Round `bin-2-bytes-pack` (rev 90) confirmed green by the maintainer.
Run from the repository root:  python3 tools/patch_docs_bin2_confirmed.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-bin2-confirmed",
          title="ARCHITECTURE.md rev 91: round bin-2-bytes-pack confirmed green (327 tests)",
          requires=["bin-2-bytes-pack"])

A = "ARCHITECTURE.md"

p.edit(A, "revision number",
"**Revision 89** (2026-12-09). History:",
"**Revision 91** (2026-12-09). History:")

p.edit(A, "history entry rev 91",
"312 documented rows, 48 lexer words).\n> Audience:",
"""312 documented rows, 48 lexer words).
rev 91 = docs only: round `bin-2-bytes-pack` (rev 90) confirmed green by the maintainer (327 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 306 builtins typed, 312 documented rows); the expected count in rev 90 (328) was a miscount: the round adds 10 tests (n406, n407, n408, n409, n410, n411, n411b, n411c, n411d, n411e), so 317 + 10 = 327; \"Last verified state\", the work board (14.9) and the status board (21.6) updated; no source change.
> Audience:""")

p.edit(A, "last verified state",
"Last verified state (rev 88, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 317 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 261 builtins typed, 267 documented rows);",
"Last verified state (rev 90, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 327 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 306 builtins typed, 312 documented rows);")

p.edit(A, "work board row",
"round 2 `bin-2-bytes-pack` delivered (rev 90, not yet run); rounds 3-4 planned (section 21) |",
"round 2 `bin-2-bytes-pack` done (rev 91, 327 tests green); round 3 next, round 4 planned (section 21) |")

p.edit(A, "status board 21.6 round 2",
"delivered (rev 90, base `8818ca2`, branch `dev-byte_uint8`; not yet run by the maintainer: expected 328 tests, check_sync 306 typed / 312 rows)",
"done (rev 90 source, confirmed green in rev 91: 327 passed, check_sync in sync with 306 typed / 312 rows; base `8818ca2`, branch `dev-byte_uint8`)")

p.run()
