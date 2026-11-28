#!/usr/bin/env python3
"""Docs only (no build needed): 98 tests green after claude-command-call-lambda. Run `--dry-run` first."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-verified-rev16",
          title="ARCHITECTURE.md: 98 tests green after the paren-lambda command call",
          requires=["docs-verified-rev15", "claude-command-call-lambda"])

p.edit("ARCHITECTURE.md", "revision line",
r"""**Revision 15** (2026-11-28).""",
r"""**Revision 16** (2026-11-28).""")
p.edit("ARCHITECTURE.md", "history entry",
r"""rev 15 = docs only: verified state after revs 12-14 (97 tests). If you were given an older revision""",
r"""rev 15 = docs only: verified state after revs 12-14 (97 tests);
rev 16 = command call with a parenthesised lambda (`xs.filter (x) => x > 4`, 8), 98 tests. If you were given an older revision""")
p.edit("ARCHITECTURE.md", "last verified state",
r"""Last verified state: all 97 tests in `tests/` pass""",
r"""Last verified state: all 98 tests in `tests/` pass""")
p.run()
