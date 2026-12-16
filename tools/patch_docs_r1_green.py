#!/usr/bin/env python3
"""
Docs only: record the green run of R1 and F1b (434 passed). Apply after fmt-2-spec.

  python3 tools/patch_docs_r1_green.py --dry-run
  python3 tools/patch_docs_r1_green.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-r1-green", title="record the green run of R1 and F1b", requires=["fmt-2-spec"])
RM = "docs/roadmaps/23-math-random-stats.md"

p.edit("docs/STATUS.md", "F1a is no longer the latest",
r'''and F1a `fmt-1-float` (rev 121), latest verified state:''',
r'''and F1a `fmt-1-float` (rev 121):''')

p.edit("docs/STATUS.md", "verified state",
r'''in sync (48 lexer words, 365 builtins typed, 371 documented rows).

''',
r'''in sync (48 lexer words, 365 builtins typed, 371 documented rows).

R1 `rand-1-xoshiro` (rev 123) and F1b `fmt-2-spec` (rev 124), latest verified state: `run_tests.py` 434 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 370 builtins typed, 376 documented rows).

''')

p.edit(RM, "R1 row",
r'''delivered (rev 123; engine compiled alone, Nash NOT built or run)''',
r'''green (rev 123): 434 passed, 0 failed, 0 skipped''')
p.edit(RM, "F1b row",
r'''delivered (rev 124; NOT built or run)''',
r'''green (rev 124): 434 passed, 0 failed, 0 skipped''')
p.edit(RM, "R1 note",
r'''Nash itself was not built.''',
r'''Nash itself was not built by the author; the maintainer's run is green (434 passed, rev 125).''')
p.edit(RM, "F1b note",
r'''* **F1b (rev 124).** Not compiled.''',
r'''* **F1b (rev 124).** Not compiled by the author; green in the maintainer's run (rev 125).''')

p.edit("docs/HISTORY.md", "history entry",
r'''tests n499c-n499f. Not built by the author.
''',
r'''tests n499c-n499f. Not built by the author.
* **Rev 125** (2026-12-17), `docs-r1-green`: docs only. R1 and F1b are green (434 passed, 0 failed, 0 skipped; check_sync 48 / 370 / 376).
''')

p.edit("ARCHITECTURE.md", "revision", "**Revision 124**", "**Revision 125**")

p.run()
