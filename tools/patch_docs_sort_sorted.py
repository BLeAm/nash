#!/usr/bin/env python3
"""
Docs-only patch `docs-sort-sorted-green`: round `sort-sorted` (rev 83) confirmed green by the maintainer.
Bumps the revision line, adds the history entry rev 84 and updates "Last verified state".
No source change, no build needed. Requires: sort-sorted.
Run from the repository root:  python3 tools/patch_docs_sort_sorted.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-sort-sorted-green",
          title="docs only: round sort-sorted confirmed green (302 tests)",
          requires=["sort-sorted"])

p.edit("ARCHITECTURE.md", "revision line",
r"""**Revision 83** (2026-12-08). History:""",
r"""**Revision 84** (2026-12-08). History:""")

p.edit("ARCHITECTURE.md", "history entry rev 84",
r"""247 + 2 = 249 builtins typed, 253 + 2 = 255 documented rows).
> Audience:""",
r"""247 + 2 = 249 builtins typed, 253 + 2 = 255 documented rows);
rev 84 = docs only: round `sort-sorted` (rev 83) confirmed green by the maintainer (302 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 249 builtins typed, 255 documented rows; `sort` / `sorted` also appear in the REPL completion of seqs and sets), \"Last verified state\" updated; `interfaces.txt` still lacks `cmpVals` (05) and `sortableType` (09) until the maintainer regenerates it; no source change in this rev.
> Audience:""")

p.edit("ARCHITECTURE.md", "last verified state",
r"""Last verified state (rev 82, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 293 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 247 builtins typed, 253 documented rows);""",
r"""Last verified state (rev 84, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 302 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 249 builtins typed, 255 documented rows);""")

p.edit("ARCHITECTURE.md", "rev 83 entry: no longer unverified",
r"""tests n371-n379 (9 tests, not yet run by the maintainer: expected `run_tests.py` 293 + 9 = 302 passed;""",
r"""tests n371-n379 (9 tests, confirmed green in rev 84: `run_tests.py` 293 + 9 = 302 passed;""")

p.run()
