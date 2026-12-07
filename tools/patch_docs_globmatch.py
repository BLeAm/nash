#!/usr/bin/env python3
"""
Docs only: round `globmatch` confirmed green by the maintainer (291 passed, 0 failed, 0 skipped;
check_sync in sync: 48 lexer words, 247 builtins typed, 253 documented rows). No build needed.

Run from the repository root:  python3 tools/patch_docs_globmatch.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-globmatch",
          title="ARCHITECTURE.md rev 79: globmatch confirmed green",
          requires=["claude-globmatch"])

p.edit("ARCHITECTURE.md", "revision line", r'''**Revision 78** (2026-12-07).''', r'''**Revision 79** (2026-12-07).''')

p.edit("ARCHITECTURE.md", "rev 78 entry: confirmed + history entry rev 79",
r'''(not yet run by the maintainer: expected previous count + 5 tests passed; `check_sync.py`: 48 lexer words, 247 builtins typed, 253 documented rows).
''',
r'''(confirmed green by the maintainer: 291 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 247 builtins typed, 253 documented rows).
rev 79 = docs only: round `globmatch` (rev 78) confirmed green by the maintainer, "Last verified state" updated (291 tests; `check_sync` in sync); no source change.
''')

p.edit("ARCHITECTURE.md", "last verified state",
r'''Last verified state (rev 77, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 286 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 245 builtins typed, 251 documented rows);''',
r'''Last verified state (rev 79, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 291 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 247 builtins typed, 253 documented rows);''')

p.run()
