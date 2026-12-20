#!/usr/bin/env python3
"""
Docs-only confirmation of round T11 (`tmpl-11-do-block`, rev 162): the maintainer's green run is recorded (582 tests, 32 REPL tests,
check_sync 49 / 384 / 390). No code change. Apply from the repository root:  python3 tools/patch_docs_t11_confirm.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-t11-confirm",
          title="record the green run of round T11 (docs only)",
          requires=["tmpl-11-do-block"])

p.edit('docs/roadmaps/25-templates.md', '25.7: T11 row',
'''| delivered (rev 162; base `8bf1b1c` + T8 + T9 + T10); NOT yet run, nothing was compiled in the session that wrote it (no Nim available); expected output written by hand |''',
'''| done, green (rev 162, confirmed rev 163; base `8bf1b1c` + T8 + T9 + T10): 582 passed, 0 failed, 0 skipped; 32 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`); expected output written by hand |''')

p.edit('docs/roadmaps/25-templates.md', '25.9: T11 note heading',
'''base `8bf1b1c` + T8 + T9 + T10; NOT yet run: no Nim in the session, the tests are hand-computed and the three parser edits are checked only by reading).**''',
'''base `8bf1b1c` + T8 + T9 + T10; confirmed green by the maintainer at rev 163: 582 passed, 0 failed, 0 skipped (572 + n640-n649), 32 REPL tests, check_sync 49 / 384 / 390; every hand-computed expected output and the three parser edits held on the first run, including the risks of item (7): n641, n642, n645 and n647 all passed).**''')

p.edit('docs/TESTING.md', 'TESTING: n640-n649 green',
'''expected output written by hand, NOT yet run at rev 162)''',
'''expected output written by hand; all passed on the first run, 582 tests and 32 REPL tests green at rev 163)''')

p.edit('docs/LIMITATIONS.md', 'LIMITATIONS: T11 confirmed',
'''T11 (`do:`, rev 162) is delivered and not yet run; next is''',
'''T11 (`do:`, rev 162, confirmed green at rev 163) is done; next is''')

p.edit('docs/STATUS.md', 'STATUS: work board row',
'''T11 `tmpl-11-do-block` delivered (rev 162, not yet run, 07 only); next: T12''',
'''T11 `tmpl-11-do-block` done (rev 162, confirmed green at rev 163: 582 tests, 32 REPL tests, check_sync 49/384/390; 07 only); next: T12''')

p.edit('docs/HISTORY.md', 'HISTORY: rev 163',
'''. Manual (22) not changed. No VM change.''',
'''. Manual (22) not changed. No VM change.
* **Rev 163** (2026-12-21), `docs-t11-confirm` (docs only): round T11 confirmed green by the maintainer: `run_tests.py` 582 passed, 0 failed, 0 skipped (572 + n640-n649); `run_repl_tests.py` 32 REPL tests, 0 failed; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`). The unrun hand-computed tests and the risks listed in the T11 hand-off (n641 command call, n642 default plus block, n645 UFCS, n647 `let do`) all held; no code change was needed. Still open: the manual (22) does not mention `do:`, and `do` is not highlighted or offered by Tab (contextual word, D18).''')

p.run()
