#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-lsp-4-close", title="close roadmap 28 L4 (docs only)",
          requires=["claude-lsp-4-completion"])

p.edit("ARCHITECTURE.md", "revision 215",
       "**Revision 214** (2026-12-24).", "**Revision 215** (2026-12-24).")
p.edit("ARCHITECTURE.md", "24d contents",
       "# language server: hover, definition, outline, links",
       "# language server: navigation, completion, signature help")

p.edit("docs/STATUS.md", "latest verified state",
       "`lsp-3-navigate` (rev 212, confirmed rev 213), latest verified state:",
       "`lsp-4-completion` (rev 214, confirmed rev 215), latest verified state: `run_tests.py` 643 passed, 0 failed, "
       "0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); "
       "`run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 15 passed, 0 failed; `check_lsp_recovery.py` "
       "0 failed; binary 3347320 bytes. Completion and signature help are not reported as tried in an editor yet.\n\n"
       "`lsp-3-navigate` (rev 212, confirmed rev 213), earlier verified state:")

p.edit("docs/HISTORY.md", "history entry",
       "  completion, completionItem/resolve, signatureHelp (28.19); scenarios 14-15.\n",
       "  completion, completionItem/resolve, signatureHelp (28.19); scenarios 14-15.\n"
       "- **Rev 215** (2026-12-24) `docs-lsp-4-close` (docs only): L4 (rev 214) green: 643 tests, 34 REPL tests, 15 LSP\n"
       "  scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync; binary 3347320 bytes.\n")

p.edit("docs/roadmaps/28-lsp.md", "status board",
       "| L4 | written (rev 214), not yet run | | 28.19 |\n",
       "| L4 | done (rev 214, confirmed rev 215) | 3347320 | 28.19; editors not reported |\n")

p.run()
