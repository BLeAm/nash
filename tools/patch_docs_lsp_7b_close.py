#!/usr/bin/env python3
"""Docs only: close roadmap 28 L7b (rev 224 confirmed green).  Apply after patch_lsp_7b_format_lsp.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-lsp-7b-close", title="record the green run of L7b")

R = "docs/roadmaps/28-lsp.md"
p.edit("ARCHITECTURE.md", "revision", "**Revision 224** (2026-12-25).", "**Revision 225** (2026-12-25).")
p.edit(R, "status board", "| L7b | delivered (rev 224), not run | | 28.24 |",
       "| L7b | done (rev 224, confirmed rev 225) | not reported | 28.24 |")
p.edit(R, "L7b result", "* Scenarios 26-30. Editors: not tried (VSCode needs `editor.formatOnType` for on-type formatting).\n",
       """* Scenarios 26-30. Editors: not tried (VSCode needs `editor.formatOnType` for on-type formatting).

Rev 225 (maintainer, rev 224 built): `run_tests.py` 643, REPL 34, LSP 30, all passed; `check_lsp_recovery.py` 0 failed,
RSS level (~4.3 MB); `check_sync.py` in sync (49 / 384 / 390); `check_fmt.py` OK (7 pairs; 745 corpus files, 736
formatted of which 7 changed, 9 refused because they do not parse). Binary size not reported.
""")
p.edit("docs/STATUS.md", "work board", "L7b `lsp-7b-format-lsp` delivered (rev 224, not run); L8 open",
       "L7b `lsp-7b-format-lsp` done and confirmed green (rev 225: 30 LSP scenarios); L8 open")
p.edit("docs/STATUS.md", "latest verified state",
       "`lsp-6b-symbols-nil` (rev 219, confirmed rev 220), latest verified state:",
       "`lsp-7b-format-lsp` (rev 224, confirmed rev 225), latest verified state: `run_tests.py` 643 passed, 0 failed, "
       "0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); "
       "`run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 30 passed, 0 failed; `check_lsp_recovery.py` "
       "0 failed; `check_fmt.py` OK.\n\n"
       "`lsp-6b-symbols-nil` (rev 219, confirmed rev 220), earlier verified state:")
p.edit("docs/HISTORY.md", "history entry",
       "  `textDocument/formatting`, `rangeFormatting`, `onTypeFormatting` (28.24); 24e is included before 24b; scenarios 26-30.\n",
       """  `textDocument/formatting`, `rangeFormatting`, `onTypeFormatting` (28.24); 24e is included before 24b; scenarios 26-30.
- **Rev 225** (2026-12-25) `docs-lsp-7b-close` (docs only): rev 224 confirmed green by the maintainer: 643 tests,
  34 REPL tests, 30 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync, `check_fmt.py` OK.
""")
p.run()
