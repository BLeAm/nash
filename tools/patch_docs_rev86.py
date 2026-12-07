#!/usr/bin/env python3
"""
claude-docs-rev86: docs only. Round `claude-multi-var` (rev 85) confirmed green by the maintainer
(308 passed, 0 failed, 0 skipped; check_sync in sync: 48 lexer words, 249 builtins typed, 255 documented rows).
No source change. Run from the repository root:  python3 tools/patch_docs_rev86.py [--dry-run]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-rev86", title="ARCHITECTURE.md: rev 85 confirmed green, verified state updated",
          requires=["claude-multi-var"])

A = "ARCHITECTURE.md"

p.edit(A, "revision number", "**Revision 85** (2026-12-08). History:", "**Revision 86** (2026-12-08). History:")

p.edit(A, "rev 85 line: confirmed",
"(not yet run by the maintainer: expected 302 + 6 = 308 tests; `check_sync.py` unchanged).",
"(confirmed green in rev 86: 308 passed, 0 failed, 0 skipped; `check_sync.py` unchanged).")

p.edit(A, "history line rev 86",
"> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions",
"rev 86 = docs only: round `claude-multi-var` (rev 85) confirmed green by the maintainer (308 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 249 builtins typed, 255 documented rows), \"Last verified state\", the list of completed language features and the test index (12) updated; no source change.\n"
"> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions")

p.edit(A, "verified state: revision",
"Last verified state (rev 84, reported by the maintainer)",
"Last verified state (rev 86, reported by the maintainer)")

p.edit(A, "verified state: test count",
"reports 302 passed, 0 failed, 0 skipped (it includes",
"reports 308 passed, 0 failed, 0 skipped (it includes")

p.edit(A, "completed features",
"untyped lambdas, `mitems`/`mpairs`/`mvalues`, command-call syntax (`foo a, b`).",
"untyped lambdas, `mitems`/`mpairs`/`mvalues`, command-call syntax (`foo a, b`), multi-name declarations (`var a, b: int`).")

p.edit(A, "test index n390-n395",
"n376-n379 are error tests (`let` receiver, objects without a compare proc, a compare proc that returns bool, `sorted` of a string).\n",
"n376-n379 are error tests (`let` receiver, objects without a compare proc, a compare proc that returns bool, `sorted` of a string).\n"
"* n390-n395 (`var` / `let` / `const` with several names): n390 type and/or value, `let`, `const`, seq; n391 inside a proc, indented `var` block, tuple unpacking unchanged, `*` markers; n392 every name has its own value (seq copies, the value expression runs once per name); n393-n395 are error tests (no type and no value, type mismatch, assignment to a `let` name).\n")

p.run()
