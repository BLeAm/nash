#!/usr/bin/env python3
"""
Docs only: close L7a (rev 223). Records the maintainer's green run and the binary size.
python3 tools/patch_docs_lsp-7a-close.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-lsp-7a-close", title="L7a confirmed green", requires=["lsp-7a-format-core"])

p.edit("ARCHITECTURE.md", "revision", "**Revision 222** (2026-12-25).", "**Revision 223** (2026-12-25).")

p.edit("docs/roadmaps/28-lsp.md", "status board",
       "| L7a | delivered (rev 222), not built or run by the maintainer | | 28.22, 28.23 |\n",
       "| L7a | done (rev 222, confirmed rev 223) | 3552192 | 28.22, 28.23 |\n")
p.edit("docs/roadmaps/28-lsp.md", "L7b can start",
       "| L7b | not started (after L7a is green) | | 28.22 |\n",
       "| L7b | not started (L7a is green) | | 28.22 |\n")
p.edit("docs/roadmaps/28-lsp.md", "results",
       "* Answers to 28.11 questions 2, 4, 5 are the defaults.\n",
       """* Answers to 28.11 questions 2, 4, 5 are the defaults.

Rev 223 (maintainer, rev 222 built): `run_tests.py` 643, REPL 34, LSP 25, all passed; `check_lsp_recovery.py` 0 failed,
RSS level (~4.6 MB); `check_sync.py` in sync (49 / 384 / 390); `check_fmt.py` OK (7 pairs; 745 corpus files, 736
formatted of which 7 changed, 9 refused because they do not parse). Binary 3552192 bytes (+28744 over L6).
""")

p.edit("docs/STATUS.md", "work board",
       "L7a, L7b, L8 open (L7 protocol: 28.22)",
       "L7a `lsp-7a-format-core` done and confirmed green (rev 223: 643 tests, 34 REPL tests, 25 LSP scenarios, "
       "`check_fmt.py` OK); L7b, L8 open (L7 protocol: 28.22)")

p.edit("docs/HISTORY.md", "history entry",
       "  token-based formatter `src/24e_format.nim`, `nash --fmt` / `--fmt-check`, `tools/check_fmt.py`, `tests/fmt/` (28.23).\n",
       """  token-based formatter `src/24e_format.nim`, `nash --fmt` / `--fmt-check`, `tools/check_fmt.py`, `tests/fmt/` (28.23).
- **Rev 223** (2026-12-25) `docs-lsp-7a-close` (docs only): rev 222 confirmed green by the maintainer: 643 tests,
  34 REPL tests, 25 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync, `check_fmt.py` OK;
  binary 3552192 bytes.
""")

p.run()
