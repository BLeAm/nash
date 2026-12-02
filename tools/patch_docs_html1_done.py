#!/usr/bin/env python3
"""
ARCHITECTURE.md: HTML round 1 confirmed (144 tests green, check_sync in sync); DateTime row confirmed (docs only)
Run from the repository root:  python3 tools/patch_docs_html1_done.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch('docs-html1-done',
          title='ARCHITECTURE.md: HTML round 1 confirmed (144 tests green, check_sync in sync); DateTime row confirmed (docs only)',
          requires=['html-1-dom'])

# base: ARCHITECTURE.md rev 28 sources (master, rev 31)

p.edit('ARCHITECTURE.md', 'revision',
r"""**Revision 31** (2026-12-01).""",
r"""**Revision 32** (2026-12-01).""")

p.edit('ARCHITECTURE.md', 'history',
r"""rev 31 = HTML round 1: `HtmlNode` type, DOM + lenient parser (03b), accessors (2, 9, 18), tests n180-n184.""",
r"""rev 31 = HTML round 1: `HtmlNode` type, DOM + lenient parser (03b), accessors (2, 9, 18), tests n180-n184;
rev 32 = docs only: rounds `claude-native-times` and `html-1-dom` confirmed green by the maintainer (144 tests, check_sync in sync: 207 builtins typed, 213 documented rows).""")

p.edit('ARCHITECTURE.md', 'last verified',
r"""Last verified state: all 132 tests in `tests/` pass""",
r"""Last verified state: all 144 tests in `tests/` pass""")

p.edit('ARCHITECTURE.md', 'date/time board row',
r"""| delivered, not compiled yet |""",
r"""| done (rev 32, 144 tests green) |""")

p.edit('ARCHITECTURE.md', 'html work board row',
r"""| round 1 delivered, rounds 2-5 planned (status: 18.6) |""",
r"""| round 1 done (rev 32, 144 tests green), rounds 2-5 planned (status: 18.6) |""")

p.edit('ARCHITECTURE.md', 'html status row',
r"""| 1 | `html-1-dom` | delivered (rev 31), waiting for the maintainer's build + test report | n180–n184 | needs `python3 tools/check_sync.py`; `interfaces.txt` must be regenerated (new file 03b, new builtins) |""",
r"""| 1 | `html-1-dom` | done (rev 32, 144 tests green, check_sync in sync) | n180–n184 | next: round 2 (`html-2-select`, new `src/03c_css_select.nim`); regenerate `interfaces.txt` before starting it |""")

p.run()
