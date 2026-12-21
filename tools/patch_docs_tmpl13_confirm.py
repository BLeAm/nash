#!/usr/bin/env python3
"""Docs only (rev 171): record the green run of tmpl-13-for-inject-value-block."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-tmpl13-confirm", title="rev 170 confirmed green",
          requires=["tmpl-13-for-inject-value-block"])

RESULT = ("`run_tests.py` 601 passed, 0 failed, 0 skipped (597 + n665-n668); `check_sync.py` in sync (49 lexer words, "
          "384 builtins typed, 390 documented rows; note lists only `false`, `true`); `run_repl_tests.py` 34 tests, 0 failed")

p.edit("ARCHITECTURE.md", "revision", "**Revision 170**", "**Revision 171**")

p.edit("docs/HISTORY.md", "history entry",
"`discard`. Tests n665-n668.",
"`discard`. Tests n665-n668.\n"
"* **Rev 171**, `docs-tmpl13-confirm` (docs only): rev 170 confirmed green by the maintainer: " + RESULT + ".")

p.edit("docs/STATUS.md", "latest verified state",
"T12 + T12b + T12c (`tmpl-12-typedesc`, `tmpl-12b-type-conv`, `tmpl-12c-fix-generic-explicit`, confirmed rev 169), latest verified state:",
"`tmpl-13-for-inject-value-block` (rev 170, confirmed rev 171), latest verified state: " + RESULT + ".\n\n"
"T12 + T12b + T12c (`tmpl-12-typedesc`, `tmpl-12b-type-conv`, `tmpl-12c-fix-generic-explicit`, confirmed rev 169), earlier verified state:")

p.edit("docs/roadmaps/25-templates.md", "25.7 row", "\n| T12b + T12c |",
"\n| follow-up (not planned) | `tmpl-13-for-inject-value-block` | done, green (rev 170, confirmed rev 171): 601 passed; 34 REPL tests | "
"n665-n668 | 07, 10, 22; `for x {.inject.}`, trailing block as a value; 25.9 |\n| T12b + T12c |")

p.edit("docs/roadmaps/25-templates.md", "25.9 state",
"(`tmpl-13-for-inject-value-block`, not yet run).**", "(`tmpl-13-for-inject-value-block`, confirmed green at rev 171).**")

p.edit("docs/DECISIONS.md", "decision row",
"fails cleanly instead of slicing extra type arguments |\n",
"fails cleanly instead of slicing extra type arguments |\n"
"| (rev 170, `tmpl-13-for-inject-value-block`; widens D18) A trailing `:` / `do:` block is also parsed after `=`, `return`, `yield` "
"and `discard`; other expression positions and `if` / `while` / `for` headers do not take it | Nim accepts `var r = g:`; in a header "
"the `:` belongs to the statement | a non-template callee there reports `is not a template` instead of a ParseError |\n")

p.edit("docs/TESTING.md", "test index",
"* n550-n599 (section 25, templates;",
"* n665-n668 (section 25 follow-up, rev 170): `for x {.inject.}` (n665; n666 is the hygienic error case), a trailing block as a value "
"(n667; n668 is the error for a non-template callee).\n* n550-n599 (section 25, templates;")

p.run()
