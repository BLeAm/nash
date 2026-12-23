#!/usr/bin/env python3
"""docs-str-share-s0-result: docs only. S0 measured and kept."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-str-share-s0-result", title="record the S0 result", requires=["str-share-s0-var-copies"])

p.edit("ARCHITECTURE.md", "revision", "**Revision 201** (2026-12-23).", "**Revision 202** (2026-12-23).")

p.edit("docs/roadmaps/28-str-share.md", "S0 result",
"""## 28.3 Steps""",
"""**S0 result** (maintainer, non-PGO build; 637 tests, 34 REPL tests, `check_sync.py` in sync). Kept.

| string length | value param | `var` param after S0 |
|---|---|---|
| 131072 | 0.060 s | 0.056 s |
| 262144 | 0.105 s | 0.107 s |
| 524288 | 0.213 s | 0.230 s |

Both are still linear in the length (the one copy of the argument). Next: S1.

## 28.3 Steps""")

p.edit("docs/HISTORY.md", "rev 202",
"""  `var string` argument (12); test n723. No behaviour change.
""",
"""  `var string` argument (12); test n723. No behaviour change.
- **Rev 202** (2026-12-23) `docs-str-share-s0-result` (docs only): S0 green (637 tests); a `var string` argument costs
  the same as a value argument (before: about 4 times).
""")

p.run()
