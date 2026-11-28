#!/usr/bin/env python3
"""
Docs only (no build needed): records the green run after the patches claude-untyped-lambda, claude-mitems and
claude-command-call (97 tests passed, reported by the maintainer) in "Last verified state", the feature list and the work board.
Run `--dry-run` first.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-verified-rev15",
          title="ARCHITECTURE.md: 97 tests green, rev 14 features recorded",
          requires=["claude-untyped-lambda", "claude-mitems", "claude-command-call"])

p.edit("ARCHITECTURE.md", "revision line",
r"""**Revision 14** (2026-11-28).""",
r"""**Revision 15** (2026-11-28).""")
p.edit("ARCHITECTURE.md", "history entry",
r"""rev 14 = command-call syntax (8, 10, 15, 17). If you were given an older revision""",
r"""rev 14 = command-call syntax (8, 10, 15, 17);
rev 15 = docs only: verified state after revs 12-14 (97 tests). If you were given an older revision""")
p.edit("ARCHITECTURE.md", "last verified state",
r"""Last verified state: all 71 tests in `tests/` pass""",
r"""Last verified state: all 97 tests in `tests/` pass""")
p.edit("ARCHITECTURE.md", "feature list",
r"""named arguments for procs, sets (`HashSet[T]`).""",
r"""named arguments for procs, sets (`HashSet[T]`),
untyped lambdas, `mitems`/`mpairs`/`mvalues`, command-call syntax (`foo a, b`).""")
p.edit("ARCHITECTURE.md", "work board: untyped lambdas",
r"""delivered (rev 12), waiting for the maintainer's build and test run |
| `mitems`""",
r"""done (rev 12, 97 tests green) |
| `mitems`""")
p.edit("ARCHITECTURE.md", "work board: mitems",
r"""delivered (rev 13), waiting for the maintainer's build and test run |
| Command-call""",
r"""done (rev 13, 97 tests green) |
| Command-call""")
p.edit("ARCHITECTURE.md", "work board: command call",
r"""| 06, 07 | delivered (rev 14), waiting for the maintainer's build and test run |""",
r"""| 06, 07 | done (rev 14, 97 tests green) |""")

p.run()
