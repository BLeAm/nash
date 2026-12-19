#!/usr/bin/env python3
"""docs-only: records the green run of T1 (tmpl-1-pragma-syntax). Run from the repository root."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-tmpl-1-green", title="record the green run of T1 (rev 140)", requires=["tmpl-1-pragma-syntax"])

# base commit seen by the author: f0176d3 + patch tmpl-1-pragma-syntax

p.edit("ARCHITECTURE.md", "revision line",
r'''**Revision 139** (2026-12-19).''',
r'''**Revision 140** (2026-12-19).''')

p.edit("docs/HISTORY.md", "history entry rev 140",
r'''(expected: 466 + 10 = 476 passed if the baseline is still 466).
''',
r'''(expected: 466 + 10 = 476 passed if the baseline is still 466).
* **Rev 140** (2026-12-19), `docs-tmpl-1-green`: docs only. T1 (rev 139) is green, reported by the maintainer: 477 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows). 477 = 467 + 10, so the baseline before T1 was 467, not the 466 of rev 137.
''')

p.edit("docs/STATUS.md", "last verified state: T1",
r'''P5 `perf-5-builtin-env` (rev 136), latest verified state:''',
r'''T1 `tmpl-1-pragma-syntax` (rev 139), latest verified state: `run_tests.py` 477 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows).

P5 `perf-5-builtin-env` (rev 136), earlier verified state:''')

p.edit("docs/roadmaps/25-templates.md", "25.7 status row T1",
r'''| delivered (rev 139, base `f0176d3`); NOT yet run by the maintainer | n550-n559 (expected 476 = 466 + 10) |''',
r'''| done, green (rev 139, confirmed rev 140; base `f0176d3`): 477 passed, 0 failed, 0 skipped | n550-n559 |''')

p.edit("docs/roadmaps/25-templates.md", "25.9: T1 is confirmed",
r'''* **T1 (rev 139, not yet run).**''',
r'''* **T1 (rev 139, confirmed green at rev 140; the baseline before T1 was 467 tests).**''')

p.run()
