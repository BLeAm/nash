#!/usr/bin/env python3
"""
Docs only (no build needed): HTML round 2 (`html-2-select`) confirmed green by the maintainer (155 tests, check_sync in sync).
Run from the repository root:  python3 tools/patch_docs_html2_done.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-html2-done", title="mark HTML round 2 done (rev 34)", requires=["html-2-select"])

p.edit("ARCHITECTURE.md", "revision number",
r"""**Revision 33** (2026-12-01).""",
r"""**Revision 34** (2026-12-01).""")
p.edit("ARCHITECTURE.md", "history entry",
r"""tests n190-n199b. If you were given an older revision""",
r"""tests n190-n199b;
rev 34 = docs only: round `html-2-select` confirmed green by the maintainer (155 tests, check_sync in sync: 211 builtins typed, 217 documented rows). If you were given an older revision""")
p.edit("ARCHITECTURE.md", "last verified state",
r"""Last verified state: all 144 tests""",
r"""Last verified state: all 155 tests""")
p.edit("ARCHITECTURE.md", "work board row",
r"""rounds 1-2 delivered (round 1 green at rev 32, 144 tests), rounds 3-5 planned""",
r"""rounds 1-2 done (rev 34, 155 tests green), rounds 3-5 planned""")
p.edit("ARCHITECTURE.md", "status board",
r"""| 2 | `html-2-select` | delivered (rev 33), waiting for the maintainer's build and test run | n190–n199b | next: round 3 (`html-3-collections`); regenerate `interfaces.txt` first |""",
r"""| 2 | `html-2-select` | done (rev 34, 155 tests green, check_sync in sync) | n190–n199b | next: round 3 (`html-3-collections`); regenerate `interfaces.txt` first |""")
p.run()
