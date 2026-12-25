#!/usr/bin/env python3
"""docs only. base: ec16d05 with lsp-6-extras and lsp-6b-symbols-nil applied"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-lsp-6-close", title="L6 closed")

p.edit('docs/roadmaps/28-lsp.md', 'fix confirmed',
r'''call hierarchy); scenarios 24-25.
''',
r'''call hierarchy); scenarios 24-25.

Rev 220 (maintainer): scenarios 24-25 against the rev 218 binary ended in SIGSEGV; with rev 219 built: `run_tests.py`
643, REPL 34, LSP 25, all passed; recovery check 0 failed, RSS level (~4.3 MB); `check_sync.py` in sync (49 / 384 /
390). Binary 3523448 bytes (unchanged).
''')

p.edit('docs/STATUS.md', 'work board',
r'''done and confirmed green (rev 219: 23 LSP scenarios); L7–L8 open''',
r'''done and confirmed green (rev 220: 25 LSP scenarios); L7–L8 open''')

p.edit('docs/STATUS.md', 'verified state',
r'''`lsp-6-extras` (rev 218, confirmed rev 219), latest verified state:''',
r'''`lsp-6b-symbols-nil` (rev 219, confirmed rev 220), latest verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 25 passed, 0 failed; `check_lsp_recovery.py` 0 failed; binary 3523448 bytes.

`lsp-6-extras` (rev 218, confirmed rev 219), earlier verified state:''')

p.edit('ARCHITECTURE.md', 'revision',
r'''**Revision 219** (2026-12-25).''',
r'''**Revision 220** (2026-12-25).''')

p.edit('docs/HISTORY.md', 'history',
r'''  run): `lspSymbols` read through a nil `semIndex` for files that are only parsed; scenarios 24-25.
''',
r'''  run): `lspSymbols` read through a nil `semIndex` for files that are only parsed; scenarios 24-25.
- **Rev 220** (2026-12-25) `docs-lsp-6-close` (docs only): rev 219 confirmed green by the maintainer: 643 tests,
  34 REPL tests, 25 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync; binary 3523448 bytes.
''')

p.run()
