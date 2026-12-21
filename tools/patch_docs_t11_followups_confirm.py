#!/usr/bin/env python3
"""
Docs-only confirmation of revs 164 and 165 (`do` highlight, Tab and manual): 582 tests, 32 REPL tests, check_sync 49 / 384 / 390.
Apply from the repository root:  python3 tools/patch_docs_t11_followups_confirm.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-t11-followups-confirm",
          title="record the green run of the T11 follow-ups (docs only)",
          requires=["tmpl-11c-do-tab-manual"])

p.edit('docs/roadmaps/25-templates.md', '25.9: rev 164 note confirmed',
'''* **T11 follow-up (rev 164, `tmpl-11b-do-highlight`; NOT yet run).**''',
'''* **T11 follow-up (rev 164, `tmpl-11b-do-highlight`; confirmed green at rev 166 together with rev 165: 582 passed, 32 REPL tests, check_sync 49 / 384 / 390; the colours themselves are still checked by hand only).**''')

p.edit('docs/roadmaps/25-templates.md', '25.9: rev 165 note confirmed',
'''* **T11 follow-up 2 (rev 165, `tmpl-11c-do-tab-manual`; NOT yet run).**''',
'''* **T11 follow-up 2 (rev 165, `tmpl-11c-do-tab-manual`; confirmed green at rev 166: 582 passed, 0 failed, 0 skipped; 32 REPL tests, 0 failed; check_sync in sync, so check 6 (manual width) and the existing `:complete` transcripts held).**''')

p.edit('docs/HISTORY.md', 'HISTORY: rev 166',
'''IONS. No REPL transcript yet (see 25.9).''',
'''IONS. No REPL transcript yet (see 25.9).
* **Rev 166** (2026-12-21), `docs-t11-followups-confirm` (docs only): revs 164 (`tmpl-11b-do-highlight`) and 165 (`tmpl-11c-do-tab-manual`) confirmed green by the maintainer: `run_tests.py` 582 passed, 0 failed, 0 skipped; `run_repl_tests.py` 32 REPL tests, 0 failed; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`). No code change. Still by hand only: the colour of `do` before `:` and `:complete "twice d"`; a REPL transcript for the Tab rule (n649b) waits for an example `.repl` file.''')

p.run()
