#!/usr/bin/env python3
"""
Docs only: rev 206 confirmed green; records why unused values outside the tail stay silent.
Run from the repository root:  python3 tools/patch_docs_tail_value_green.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-tail-value-green",
          title="rev 206 green, decision on unused values",
          requires=["claude-tail-value"])

p.edit("docs/STATUS.md", "latest verified state",
"""`lsp-0-positions` (rev 204, confirmed rev 205), latest verified state:""",
"""`claude-tail-value` (rev 206, confirmed rev 207), latest verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped (638 + n725-n729); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.

`lsp-0-positions` (rev 204, confirmed rev 205), earlier verified state:""")

p.edit("docs/DECISIONS.md", "decision: unused values stay silent outside the tail",
'| (rev 170, `tmpl-13-for-inject-value-block`; widens D18) A trailing `:` / `do:` block is also parsed after `=`, `return`, `yield` and `discard`; other expression positions and `if` / `while` / `for` headers do not take it | Nim accepts `var r = g:`; in a header the `:` belongs to the statement | a non-template callee there reports `is not a template` instead of a ParseError |\n',
'| (rev 170, `tmpl-13-for-inject-value-block`; widens D18) A trailing `:` / `do:` block is also parsed after `=`, `return`, `yield` and `discard`; other expression positions and `if` / `while` / `for` headers do not take it | Nim accepts `var r = g:`; in a header the `:` belongs to the statement | a non-template callee there reports `is not a template` instead of a ParseError |\n| (rev 207) Unlike Nim, a non-void value outside tail position (also in a `proc` without a result type and at top level) is dropped without an error; only the tail of a proc / lambda with a result type is checked (rev 206) | intended: the first string of a proc is its docstring, and an interpreter wants bare expressions, e.g. typed at the REPL | do not add a general `has to be used (or discarded)` error |\n')

p.edit("ARCHITECTURE.md", "revision 207", "**Revision 206** (2026-12-24).", "**Revision 207** (2026-12-24).")

p.edit("docs/HISTORY.md", "history entry",
"""  `if` / `case` / `try` that would be silently dropped is a `TypeError`; tests n725-n729.
""",
"""  `if` / `case` / `try` that would be silently dropped is a `TypeError`; tests n725-n729.
- **Rev 207** (2026-12-24) `docs-tail-value-green` (docs only): rev 206 green (643 tests, 34 REPL tests,
  `check_sync.py` in sync); decision recorded: other unused values stay silent on purpose (17).
""")

p.run()
