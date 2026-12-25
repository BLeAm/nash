#!/usr/bin/env python3
"""
Doc patch docs-lsp-5-close (Revision 217):
  - mark L5 (lsp-5-references + lsp-5b-subst-keys) confirmed green in ARCHITECTURE.md,
    docs/STATUS.md, docs/roadmaps/28-lsp.md, docs/DECISIONS.md, and docs/HISTORY.md.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-lsp-5-close",
          title="docs: confirm L5 (lsp-5-references) green at rev 217",
          requires=["lsp-5-references", "lsp-5b-subst-keys"])

# base: 7b8119f / ec16d05 + lsp-5-references + lsp-5b-subst-keys

p.edit("ARCHITECTURE.md", "bump revision to 217",
"""**Revision 216** (2026-12-24). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.""",
"""**Revision 217** (2026-12-24). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.""")

p.edit("docs/STATUS.md", "record lsp-5-references as latest verified state",
"""`lsp-4-completion` (rev 214, confirmed rev 215), latest verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 15 passed, 0 failed; `check_lsp_recovery.py` 0 failed; binary 3347320 bytes. Completion and signature help are not reported as tried in an editor yet.""",
"""`lsp-5-references` + `lsp-5b-subst-keys` (rev 216, confirmed rev 217), latest verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 18 passed, 0 failed; `check_lsp_recovery.py` 0 failed (RSS level at ~4.6 MB).

`lsp-4-completion` (rev 214, confirmed rev 215), earlier verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 15 passed, 0 failed; `check_lsp_recovery.py` 0 failed; binary 3347320 bytes. Completion and signature help are not reported as tried in an editor yet.""")

p.edit("docs/STATUS.md", "add roadmap 28 row to the work board",
"""| VM speed and memory (plan in section 27) | Claude (planned; any assistant) | perf-vm | per round, 27.5 | R0, R1 closed (rev 187); R4 closed (rev 189); R5 closed (rev 190); R6 closed (rev 193, R6c kept); roadmap closed (rev 199, 27.19) |""",
"""| VM speed and memory (plan in section 27) | Claude (planned; any assistant) | perf-vm | per round, 27.5 | R0, R1 closed (rev 187); R4 closed (rev 189); R5 closed (rev 190); R6 closed (rev 193, R6c kept); roadmap closed (rev 199, 27.19) |
| Built-in language server (`nash --lsp`), editor clients, formatter (plan in section 28) | Claude / Gemini | dev-lsp | L0: 01, 04, 06, 07; L1–L5: 08, 10, 11, 16, 19, 24b–24d, 25 | L0–L4 done (revs 204–215); L5 `lsp-5-references` done and confirmed green (rev 217: 643 tests, 34 REPL tests, 18 LSP scenarios, recovery 0 failed); L6–L8 open; state per round: 28.10 |""")

p.edit("docs/roadmaps/28-lsp.md", "mark L5 done on the status board",
"""| L5 | delivered (rev 216, not yet run) | not reported | 28.20 |""",
"""| L5 | done (rev 216, confirmed rev 217) | not reported | 28.20 |""")

p.edit("docs/roadmaps/28-lsp.md", "append verified run results to 28.20",
"""* Gaps: uninstantiated generic bodies and template bodies have no semantic references; top-level calls outside any proc
  have no caller item in `incomingCalls`; renaming a module file itself is not supported. Scenarios 16-18.

## 28.11 Questions for the maintainer (unanswered = default)""",
"""* Gaps: uninstantiated generic bodies and template bodies have no semantic references; top-level calls outside any proc
  have no caller item in `incomingCalls`; renaming a module file itself is not supported. Scenarios 16-18
  (`lsp-5b-subst-keys` also updated `tools/run_lsp_tests.py` to substitute `${DIR}` in dict keys for `WorkspaceEdit`).

Rev 217: `run_tests.py` 643, REPL 34, LSP 18, all passed; `check_lsp_recovery.py` 0 failed, RSS level (~4.6 MB);
`check_sync.py` in sync (49 / 384 / 390).

## 28.11 Questions for the maintainer (unanswered = default)""")

p.edit("docs/DECISIONS.md", "record workspace-wide .nash scan decision for L5",
"""| (rev 207) Unlike Nim, a non-void value outside tail position (also in a `proc` without a result type and at top level) is dropped without an error; only the tail of a proc / lambda with a result type is checked (rev 206) | intended: the first string of a proc is its docstring, and an interpreter wants bare expressions, e.g. typed at the REPL | do not add a general `has to be used (or discarded)` error |""",
"""| (rev 207) Unlike Nim, a non-void value outside tail position (also in a `proc` without a result type and at top level) is dropped without an error; only the tail of a proc / lambda with a result type is checked (rev 206) | intended: the first string of a proc is its docstring, and an interpreter wants bare expressions, e.g. typed at the REPL | do not add a general `has to be used (or discarded)` error |
| (rev 216, section 28 L5) Cross-file LSP queries (`references`, `rename`, `workspace/symbol`, `callHierarchy`) scan all `.nash` files under the workspace roots from `initialize` (`workspaceFolders` / `rootUri` / `rootPath`, fallback `getCurrentDir()`, skipping hidden and symlinked directories) combined with open buffers (`srv.docs` / `sourceOverlay`), and match symbols across runs by canonical declaration `(file, span)` | scanning only open documents would miss unopened importers during `rename`; independent `TypeChecker` runs assign different global slot numbers so slot keys alone cannot match across runs | workspace-wide check runs on demand per cross-file request; `workspace/symbol` parses outlines without type-checking unopened files |""")

p.edit("docs/HISTORY.md", "append rev 217 entry",
"""- **Rev 216** (2026-12-24) `lsp-5-references` (roadmap 28, L5, base `7b8119f`/`ec16d05`; NOT yet run by the maintainer):
  workspace root discovery in `initialize`, cross-file `references`, `documentHighlight`, `prepareRename`, `rename`,
  `workspace/symbol`, and `callHierarchy` (`prepareCallHierarchy`, `incomingCalls`, `outgoingCalls`) (28.20); scenarios
  16-18.""",
"""- **Rev 216** (2026-12-24) `lsp-5-references` (roadmap 28, L5, base `7b8119f`/`ec16d05`; NOT yet run by the maintainer):
  workspace root discovery in `initialize`, cross-file `references`, `documentHighlight`, `prepareRename`, `rename`,
  `workspace/symbol`, and `callHierarchy` (`prepareCallHierarchy`, `incomingCalls`, `outgoingCalls`) (28.20); scenarios
  16-18.
- **Rev 217** (2026-12-24) `docs-lsp-5-close` (docs only, after test-runner fix `lsp-5b-subst-keys` in
  `tools/run_lsp_tests.py`): L5 (rev 216) confirmed green by the maintainer: 643 tests, 34 REPL tests, 18 LSP
  scenarios, `check_lsp_recovery.py` 0 failed (RSS ~4.6 MB), `check_sync.py` in sync (49 / 384 / 390).""")

p.run()
