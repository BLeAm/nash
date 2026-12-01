#!/usr/bin/env python3
"""
Docs only (rev 36): round `html-3-collections` confirmed green by the maintainer.
Run from the repository root:  python3 tools/patch_docs_html3_green.py --dry-run   then without the flag.
Revert with --revert.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-html3-green",
          title="docs only: html-3-collections confirmed green (164 tests, check_sync in sync)",
          requires=["html-3-collections"])

# base commit seen by the author: not given (ARCHITECTURE.md revision 35 after patch html-3-collections)

A = "ARCHITECTURE.md"

p.edit(A, "revision line", r"""**Revision 35** (2026-12-01).""", r"""**Revision 36** (2026-12-01).""")

p.edit(A, "history entry rev 36",
r"""tests n210-n218. If you were given an older revision, ask the maintainer for the latest.""",
r"""tests n210-n218;
rev 36 = docs only: round `html-3-collections` confirmed green by the maintainer (164 tests, check_sync in sync: 222 builtins typed, 228 documented rows). If you were given an older revision, ask the maintainer for the latest.""")

p.edit(A, "last verified state",
r"""Last verified state: all 155 tests in `tests/` pass""",
r"""Last verified state: all 164 tests in `tests/` pass""")

p.edit(A, "work board row",
r"""rounds 1-2 done (rev 34, 155 tests green), round 3 delivered (rev 35, awaiting a green run), rounds 4-5 planned (status: 18.6)""",
r"""rounds 1-3 done (rev 36, 164 tests green), rounds 4-5 planned (status: 18.6)""")

p.edit(A, "18.6 status board",
r"""| 3 | `html-3-collections` | delivered (rev 35), awaiting the maintainer's green run | n210–n218 | patch `tools/patch_html3_collections.py`; next: round 4 (`html-4-mutate`) after a green run; regenerate `interfaces.txt` first |""",
r"""| 3 | `html-3-collections` | done (rev 36, 164 tests green, check_sync in sync) | n210–n218 | next: round 4 (`html-4-mutate`); regenerate `interfaces.txt` first |""")

p.run()
