#!/usr/bin/env python3
"""
Docs only (rev 38): round `html-4-mutate` confirmed green by the maintainer (177 tests passed, 0 failed, 0 skipped;
check_sync in sync: 45 lexer words, 240 builtins typed, 246 documented rows). Changes ARCHITECTURE.md only, no build needed.
Run from the repository root:  python3 tools/patch_docs_html4_green.py --dry-run   then without the flag.  Revert with --revert.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-html4-green",
          title="docs: HTML round 4 confirmed green (rev 38)",
          requires=["html-4-mutate"])

# base: ARCHITECTURE.md revision 37 (after patch html-4-mutate)

A = "ARCHITECTURE.md"

p.edit(A, 'revision line',
r"""**Revision 37** (2026-12-01).""",
r"""**Revision 38** (2026-12-01).""")

p.edit(A, 'history entry rev 38',
r"""tests n230-n239d. If you were given an older revision, ask the maintainer for the latest.""",
r"""tests n230-n239d;
rev 38 = docs only: round `html-4-mutate` confirmed green by the maintainer (177 tests, check_sync in sync: 240 builtins typed, 246 documented rows). If you were given an older revision, ask the maintainer for the latest.""")

p.edit(A, 'last verified state',
r"""Last verified state: all 164 tests in `tests/` pass""",
r"""Last verified state: all 177 tests in `tests/` pass""")

p.edit(A, 'work board row',
r"""rounds 1-3 done (rev 36, 164 tests green), round 4 delivered (rev 37, awaiting a green run), round 5 planned (status: 18.6)""",
r"""rounds 1-4 done (rev 38, 177 tests green), round 5 planned (status: 18.6)""")

p.edit(A, '18.6 status board, round 4',
r"""| 4 | `html-4-mutate` | delivered (rev 37), awaiting the maintainer's green run | n230–n239d | patch `tools/patch_html4_mutate.py`; next: round 5 (`html-5-polish`) after a green run |""",
r"""| 4 | `html-4-mutate` | done (rev 38, 177 tests green, check_sync in sync) | n230–n239d | next: round 5 (`html-5-polish`); regenerate `interfaces.txt` first |""")

p.run()
