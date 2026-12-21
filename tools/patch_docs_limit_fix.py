#!/usr/bin/env python3
"""Docs only (rev 172): remove the stale 'no block in an expression' sentence left after rev 170."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-limit-value-block", title="fix stale limitation text",
          requires=["docs-tmpl13-confirm"])

p.edit("docs/LIMITATIONS.md", "stale sentence",
       "no block in an expression (`let x = f do:` is a ParseError)",
       "a block as a value only after `=`, `return`, `yield`, `discard` (rev 170)")

p.edit("ARCHITECTURE.md", "revision", "**Revision 171**", "**Revision 172**")

p.edit("docs/HISTORY.md", "history entry",
       "`run_repl_tests.py` 34 tests, 0 failed.",
       "`run_repl_tests.py` 34 tests, 0 failed.\n"
       "* **Rev 172**, `docs-limit-value-block` (docs only): LIMITATIONS no longer says `let x = f do:` is a ParseError.")

p.run()
