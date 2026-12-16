#!/usr/bin/env python3
"""
Docs only: record the green run of M2 and F1a (419 passed). Apply after fmt-1-float.

  python3 tools/patch_docs_f1a_green.py --dry-run
  python3 tools/patch_docs_f1a_green.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-f1a-green", title="record the green run of M2 and F1a")
RM = "docs/roadmaps/23-math-random-stats.md"

p.edit("docs/STATUS.md", "verified state",
r'''M2 `math-2-int` (rev 120), NOT green: `run_tests.py` 392 passed, 20 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 365 builtins typed, 371 documented rows).
''',
r'''M2 `math-2-int` (rev 120) and F1a `fmt-1-float` (rev 121), latest verified state: `run_tests.py` 419 passed, 0 failed, 0 skipped. (The 20 failures reported for M2 came from testing a wrong binary.) Last reported `check_sync.py`, before F1a: in sync (48 lexer words, 365 builtins typed, 371 documented rows).
''')

p.edit(RM, "M2 row",
r'''NOT green (rev 120): built; 392 passed, 20 failed, 0 skipped (reported); check_sync in sync (48 / 365 / 371); cause not examined''',
r'''green (rev 120): confirmed by the 419-passed run; check_sync in sync (48 / 365 / 371)''')

p.edit(RM, "F1a row",
r'''delivered (rev 121; NOT built or run): `formatFloat`, `round(x, places)`''',
r'''green (rev 121): 419 passed, 0 failed, 0 skipped; `formatFloat`, `round(x, places)`''')

p.edit(RM, "F1a note",
r'''M2 was not green when this patch was written.''',
r'''Built and green (419 passed; rev 122). F1b and R1 do not depend on each other: either may go first, one at a time.''')

p.edit("docs/HISTORY.md", "history entry",
r'''Records the M2 run: 392 passed, 20 failed (not green).
''',
r'''Records the M2 run: 392 passed, 20 failed (not green).
* **Rev 122** (2026-12-16), `docs-f1a-green`: docs only. M2 and F1a are green (419 passed, 0 failed, 0 skipped); the 20 failures recorded in rev 121 came from testing a wrong binary.
''')

p.edit("ARCHITECTURE.md", "revision", "**Revision 121**", "**Revision 122**")

p.run()
