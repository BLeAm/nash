#!/usr/bin/env python3
"""
Docs only: round `walkfiles-glob` confirmed green by the maintainer (286 passed, 0 failed, 0 skipped;
check_sync in sync: 48 lexer words, 245 builtins typed, 251 documented rows). No build needed.

Run from the repository root:  python3 tools/patch_docs_walkfiles_glob.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-walkfiles-glob",
          title="ARCHITECTURE.md rev 77: walkfiles-glob confirmed green",
          requires=["claude-walkfiles-glob"])

p.edit("ARCHITECTURE.md", "revision line", r'''**Revision 76** (2026-12-07).''', r'''**Revision 77** (2026-12-07).''')

p.edit("ARCHITECTURE.md", "rev 76 entry: confirmed",
r'''(not yet run by the maintainer: expected previous count + 6 tests passed; `check_sync.py` unchanged: 48 lexer words, 245 builtins typed, 251 documented rows).''',
r'''(confirmed green by the maintainer: 286 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 245 builtins typed, 251 documented rows).''')

p.edit("ARCHITECTURE.md", "history entry rev 77",
r'''`check_sync.py` in sync: 48 lexer words, 245 builtins typed, 251 documented rows).
''',
r'''`check_sync.py` in sync: 48 lexer words, 245 builtins typed, 251 documented rows).
rev 77 = docs only: round `walkfiles-glob` (rev 76) confirmed green by the maintainer, "Last verified state" updated (286 tests; `check_sync` in sync); no source change.
''')

p.edit("ARCHITECTURE.md", "last verified state",
r'''Last verified state (rev 75, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 280 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 245 builtins typed, 251 documented rows);''',
r'''Last verified state (rev 77, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 286 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 245 builtins typed, 251 documented rows);''')

p.run()
