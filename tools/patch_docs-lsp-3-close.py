#!/usr/bin/env python3
"""
docs-lsp-3-close (docs only): results of roadmap 28 L3 and the first check in VSCode and ned.
Apply after lsp-3-navigate. From the repository root:
  python3 tools/patch_docs-lsp-3-close.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-lsp-3-close", title="docs: close roadmap 28 L3, editor notes")

ROAD = "docs/roadmaps/28-lsp.md"
HIST = "docs/HISTORY.md"

p.edit("ARCHITECTURE.md", "revision", "**Revision 212**", "**Revision 213**")

p.edit("docs/STATUS.md", "verified state",
       "`lsp-2b-overlay-merge` (rev 210), latest verified state:",
       "`lsp-3-navigate` (rev 212, confirmed rev 213), latest verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; "
       "`check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, "
       "0 failed; `run_lsp_tests.py` 13 passed, 0 failed; `check_lsp_recovery.py` 0 failed. The language server works in "
       "VSCode and ned.\n\n"
       "`lsp-2b-overlay-merge` (rev 210), earlier verified state:")

p.edit(ROAD, "board L1",
       "| L1 | tests green (rev 208); check in the three editors pending | 3175200 | 28.14 |",
       "| L1 | tests green (rev 208); works in VSCode and ned (rev 213); Neovim not reported | 3175200 | 28.14 |")
p.edit(ROAD, "board L3",
       "| L3 | patch `lsp-3-navigate` (rev 212), not yet run | to report | 28.17 |",
       "| L3 | done (rev 212, confirmed rev 213) | 3273592 | 28.17, 28.18 |")

p.edit(ROAD, "L1 editor check",
       """* Open: the editor check (underline at the right place, also after Thai text).""",
       """* Editors (rev 213): the server works in VSCode and ned (28.18). Open: Neovim; the underline after Thai text.""")

p.edit(ROAD, "L3 results and editor notes",
       """## 28.11 Questions for the maintainer""",
       """Rev 213: `run_tests.py` 643, REPL 34, LSP 13, all passed; recovery check 0 failed, RSS level (about 4.4 MB);
`check_sync.py` in sync. Binary 3273592 bytes (+98392 over L1; L2 was not reported).

## 28.18 Editors in practice (rev 213)

* ned asks before a plugin may run programs (permission "shell"): the server, `--check` and F5 all need it. The plugin
  says why with `permission("shell", "runs nash: the language server, --check and F5")`, on one line at top level.
* **Install `plugin.nims` as a regular file, not a symlink** (`~/.config/ned/plugins/nash/plugin.nims`). ned (seen in
  source commit `b7473a0`) loads a symlinked file, but its permission scan walks the folder with `walkDirRec`, which
  does not yield symlinked files: nothing is asked, nash is missing from *Plugins: permissions…*, and the plugin log
  says `refused its language server`.
* Trying a development build without installing it: a symlink named `nash` in a directory of its own, put first on
  PATH for that editor process only; or the plugin setting `plugins.nash.path` (ned), `nash.path` (VSCode).
  On Linux, `readlink /proc/<pid>/exe` of the `nash --lsp` process shows which binary is running.

## 28.11 Questions for the maintainer""")

p.edit(HIST, "history",
       """index, hover, definition, declaration, typeDefinition, documentSymbol, documentLink (28.17); scenarios 10-13.""",
       """index, hover, definition, declaration, typeDefinition, documentSymbol, documentLink (28.17); scenarios 10-13.
- **Rev 213** (2026-12-24) `docs-lsp-3-close` (docs only): L3 (rev 212) green: 643 tests, 34 REPL tests, 13 LSP
  scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync; binary 3273592 bytes. The server works in VSCode
  and ned; in ned the plugin file must not be a symlink, and it now declares its "shell" permission (28.18).""")

p.run()
