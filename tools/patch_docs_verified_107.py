#!/usr/bin/env python3
"""
Documentation only (no build needed): the maintainer reported a green run of all 107 tests after patch
claude-single-quote-strings (tests n140-n142).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-verified-107", title="docs: verified state 107 tests, rev 22",
          requires=["claude-single-quote-strings"])

A = "ARCHITECTURE.md"
p.edit(A, "revision line", "**Revision 21** (2026-11-28).", "**Revision 22** (2026-11-28).")
p.edit(A, "history entry",
"rev 21 = single-quoted strings (8, 12, 17), tests n140-n142. If you were given an older revision",
"rev 21 = single-quoted strings (8, 12, 17), tests n140-n142;\nrev 22 = docs only: verified state after rev 21 (107 tests). If you were given an older revision")
p.edit(A, "last verified state",
"Last verified state: all 104 tests in `tests/`",
"Last verified state: all 107 tests in `tests/`")

p.run()
