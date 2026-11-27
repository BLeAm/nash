#!/usr/bin/env python3
"""
ARCHITECTURE.md rev 8 (documentation only): this file is itself updated by patch scripts (p.edit on
ARCHITECTURE.md), never by sending the whole file. States the rule in R8 and 14.4.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-rev8",
          title="ARCHITECTURE.md rev 8: the document is updated by patch, not by full file",
          requires=["claude-docs-rev7"])

# base commit seen by the author: unknown (ARCHITECTURE.md revision 7)

A = "ARCHITECTURE.md"

p.edit(A, "revision header", "**Revision 7** (2026-11-27).", "**Revision 8** (2026-11-27).")

p.edit(A, "revision history",
"(14.1, 14.10 simplified).",
"(14.1, 14.10 simplified);\nrev 8 = this file is updated by patch (R8, 14.4).")

p.edit(A, "R8: docs are updated by patch",
"""update the relevant section of this file in the same change.
""",
"""update the relevant section of this file in the same change. Do it with a patch (`p.edit("ARCHITECTURE.md", ...)`),
never by sending the whole file (14.4).
""")

p.edit(A, "14.4: docs by patch",
"""  exactly once, all-or-nothing, `--dry-run`, `--revert`, patch ids and `requires`.
""",
"""  exactly once, all-or-nothing, `--dry-run`, `--revert`, patch ids and `requires`.
* **This file is updated the same way**, with `p.edit("ARCHITECTURE.md", ...)`, never by sending it whole. A code
  change that needs a doc change (R8) puts both in ONE patch script; a doc-only change gets its own
  `tools/patch_docs_<topic>.py` (documentation only: no build needed, but `--dry-run` first). Anchors are copied from
  the current file, and a docs patch bumps the `Revision` line and adds one history entry. The test count in
  "Last verified state" changes only after the maintainer has reported a green run.
""")

p.run()
