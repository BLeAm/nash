#!/usr/bin/env python3
"""
Docs only: fixes three leftovers in docs/roadmaps/25-templates.md after docs-t7-confirm and docs-plan-t8-t12. Run from the repository root:
    python3 tools/patch_docs_status_board_fix.py --dry-run     then without the flag.

1. 25.7, row T6: the state started with "delivered (...); done, green (...)": it now starts with "done, green" like T1..T5.
2. 25.7, row T7: the same.
3. 25.9: the heading of the T6 note still said "NOT yet run by the maintainer" (T6 is confirmed green at rev 152).
No revision bump: the revision line of ARCHITECTURE.md and the last entry of docs/HISTORY.md stay as they are (they agree). No code change.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-status-board-fix",
          title="docs: 25.7 rows T6 and T7 start with done, green; 25.9 T6 note no longer 'not yet run'")

p.edit("docs/roadmaps/25-templates.md", "docs 25.7: T6 row starts with done, green",
'''delivered (rev 150, base `f0176d3` + T1..T5); done, green (rev 150, fixed at rev 151''',
'''done, green (rev 150, base `f0176d3` + T1..T5; fixed at rev 151''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.7: T7 row starts with done, green",
'''delivered (rev 153, base `f0176d3` + T1..T6); done, green (confirmed rev 154): 545 passed''',
'''done, green (rev 153, confirmed rev 154; base `f0176d3` + T1..T6): 545 passed''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.9: T6 note confirmed",
'''* **T6 (rev 150; NOT yet run by the maintainer).** (1) Where:''',
'''* **T6 (rev 150, confirmed green at rev 152: 536 passed, 0 failed, 0 skipped; 28 REPL tests, 0 failed; see the first-run note below).** (1) Where:''')

p.run()
