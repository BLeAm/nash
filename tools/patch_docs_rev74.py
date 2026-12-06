#!/usr/bin/env python3
r"""
Docs-only patch `docs-rev74-command-call-confirmed` (ARCHITECTURE.md rev 73 -> rev 74): no source change, no build needed.
Records the maintainer's green run of patch `claude-command-call-operands` (278 passed, check_sync in sync).
Run from the repository root:  python3 tools/patch_docs_rev74.py --dry-run
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-rev74-command-call-confirmed",
          title="docs only: rev 73 confirmed green (278 tests)",
          requires=["claude-command-call-operands"])

p.edit("ARCHITECTURE.md", "revision line",
r"""**Revision 73** (2026-12-07).""",
r"""**Revision 74** (2026-12-07).""")

p.edit("ARCHITECTURE.md", "rev 73 entry: confirmed; add rev 74 entry",
r"""manual (22); n354-n355 (not yet run).
""",
r"""manual (22); n354-n355 (confirmed green: 278 passed, 0 failed, 0 skipped; `check_sync` in sync).
rev 74 = docs only: rev 73 confirmed green by the maintainer, "Last verified state" updated (278 tests; REPL checked by hand: `mirror"test"`, `if "test" == mirror"test": ...`, `for m in mirror "test": ...`, `if 2 == plusOne 1: ...`); no source change.
""")

p.edit("ARCHITECTURE.md", "last verified state",
r"""Last verified state (rev 68, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 267 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/run_repl_tests.py` reports 11 tests, 0 failed; `python3 tools/check_sync.py` is in sync (48 lexer words, 245 builtins typed, 251 documented rows).""",
r"""Last verified state (rev 73, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 278 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 245 builtins typed, 251 documented rows); `python3 tools/run_repl_tests.py` was last reported at rev 72 (13 tests, 0 failed) and has not changed since.""")

p.run()
