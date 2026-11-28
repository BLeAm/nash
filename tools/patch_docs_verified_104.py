#!/usr/bin/env python3
"""
Documentation only (no build needed): the maintainer reported a green run of all 104 tests after the patches
claude-builtin-named-args, claude-bang-completion, claude-full-help and claude-fix-n76 (rev 17-19 + n76 header).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-verified-104", title="docs: verified state 104 tests, rev 20",
          requires=["claude-full-help", "claude-fix-n76"])

A = "ARCHITECTURE.md"
p.edit(A, "revision line", "**Revision 19** (2026-11-28).", "**Revision 20** (2026-11-28).")
p.edit(A, "history entry",
"rev 19 = complete `:full_help` manual (13, 15). If you were given an older revision",
"rev 19 = complete `:full_help` manual (13, 15);\nrev 20 = docs only: verified state after revs 17-19 (104 tests; n76 now expects the unknown-parameter error of a builtin). If you were given an older revision")
p.edit(A, "last verified state",
"Last verified state: all 98 tests in `tests/`",
"Last verified state: all 104 tests in `tests/`")

p.run()
