#!/usr/bin/env python3
"""Docs only: close roadmap 28 round L8 with the maintainer's green report."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-lsp-8-close", title="docs: L8 confirmed green", requires=["claude-lsp-8-polish"])

# base: be610c5 + claude-lsp-8-polish (rev 226)

RESULT = ("`run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins "
          "typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 30 passed, "
          "0 failed; `check_lsp_recovery.py` 0 failed; `check_fmt.py` OK; `check_lsp_polish.py` 9 cases, 0 failed; "
          "binary 3576768 bytes.")

p.edit("ARCHITECTURE.md", "revision",
       "**Revision 226** (2026-12-25).", "**Revision 227** (2026-12-25).")

p.edit("docs/HISTORY.md", "history",
       "  `tools/bench_lsp.py` (28.25).\n",
       """  `tools/bench_lsp.py` (28.25).
- **Rev 227** (2026-12-25) `docs-lsp-8-close` (docs only): rev 226 confirmed green by the maintainer (build
  `nash_dev-lsp_251226_1639`): 643 tests, 34 REPL tests, 30 LSP scenarios, recovery 0 failed, `check_fmt.py` OK,
  `check_lsp_polish.py` 9 cases; binary 3576768 bytes; latency in 28.26.
""")

p.edit("docs/STATUS.md", "verified state",
       "`lsp-7b-format-lsp` (rev 224, confirmed rev 225), latest verified state:",
       "`lsp-8-polish` (rev 226, confirmed rev 227), latest verified state: " + RESULT +
       "\\n\\n`lsp-7b-format-lsp` (rev 224, confirmed rev 225), earlier verified state:")

p.edit("docs/STATUS.md", "work board",
       "L8 `lsp-8-polish` delivered, not yet run (28.25)",
       "L8 `lsp-8-polish` done and confirmed green (rev 227); all rounds done; open: editor checks, latency (28.26)")

p.edit("docs/roadmaps/28-lsp.md", "status row",
       "| L8 | patch `lsp-8-polish` delivered, not yet built or run | not reported | 28.25 |",
       "| L8 | done (rev 226, confirmed rev 227) | 3576768 | 28.25, 28.26 |")

p.edit("docs/roadmaps/28-lsp.md", "results",
       "## 28.11 Questions for the maintainer (unanswered = default)",
       """## 28.26 L8 results (rev 227)

""" + RESULT + """

`bench_lsp.py`, median ms:

| Case | 303 lines | 1203 lines | 4803 lines |
|---|---|---|---|
| change -> diagnostics | 1.5 | 12.8 | 177.7 |
| change + completion | 3.0 | 26.2 | 373.2 |
| completion | 1.6 | 13.1 | 193.4 |
| hover | 0.1 | 0.1 | 0.3 |
| semanticTokens/full | 0.3 | 0.8 | 4.0 |
| formatting | 0.5 | 1.9 | 8.2 |

* Analysis grows faster than the file: 4 times the lines take about 14 times as long. Cause not profiled.
* A change followed at once by completion costs two analyses.
* Open: Neovim not reported; underline after Thai text not reported; L4, L6 and L7b features not reported as tried in
  an editor.

## 28.11 Questions for the maintainer (unanswered = default)""")

p.run()
