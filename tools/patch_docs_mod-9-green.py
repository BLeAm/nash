#!/usr/bin/env python3
"""
Docs only (no build needed): round mod-9-repl confirmed green by the maintainer (rev 56).
Run from the repository root:  python3 tools/patch_docs_mod-9-green.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-mod-9-green", title="status board: round mod-9-repl confirmed green", requires=[])

# base commit seen by the author: d47e179 + patch mod-9-repl (rev 55)

p.edit("ARCHITECTURE.md", "revision number", """**Revision 55** (2026-12-04). History:""", """**Revision 56** (2026-12-04). History:""")

p.edit("ARCHITECTURE.md", "rev 55 entry: no longer 'not yet run'",
"""(not yet run by the maintainer: the `run_tests.py` count stays 227, the REPL runner has 2 tests; `check_sync.py` expected unchanged: 48 lexer words, 242 builtins typed, 248 documented rows).""",
"""(confirmed green in rev 56).""")

p.edit("ARCHITECTURE.md", "history entry rev 56",
"""> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
""",
"""rev 56 = docs only: round `mod-9-repl` confirmed green by the maintainer (228 tests passed, 0 failed, 0 skipped in `run_tests.py`; `tools/run_repl_tests.py`: n298, n299 ok; check_sync in sync: 48 lexer words, 242 builtins typed, 248 documented rows). `run_tests.py` reports 228 = 227 + `tests/repl/_start.nash`: the empty start script of the REPL transcript tests (`nash -i _start.nash`) is run as an ordinary test and passes (`python3 run_tests.py --nash <binary> repl`: 1 passed); the expected count after round 9 is therefore 228.
> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
""")

p.edit("ARCHITECTURE.md", "19.6 row 9: state",
"""delivered (rev 55, base `d47e179`) — not yet run by the maintainer (expected: `run_tests.py` still 227 tests; `python3 tools/run_repl_tests.py --nash <binary>`: 2 tests; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows)""",
"""done (rev 55, base `d47e179`) — (228 passed, 0 failed, 0 skipped; `tools/run_repl_tests.py`: 2 REPL tests ok; in sync: 48 lexer words, 242 builtins typed, 248 documented rows; green) (`run_tests.py`: 228 = 227 + `tests/repl/_start.nash`, the empty start script of the REPL tests, which `run_tests.py` counts as a test)""")

p.run()
