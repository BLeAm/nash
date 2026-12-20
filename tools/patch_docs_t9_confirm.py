#!/usr/bin/env python3
"""
docs-t9-confirm (Rev 160, docs only): round T9 `tmpl-9-constraint` (Rev 159) confirmed green by the maintainer.
Requires tmpl-9-constraint. Run from the repository root:
    python3 tools/patch_docs_t9_confirm.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-t9-confirm", title="round T9 confirmed green (Rev 160, docs only)", requires=["tmpl-9-constraint"])

p.edit("ARCHITECTURE.md", "revision 160", '''**Revision 159** (2026-12-21).''', '''**Revision 160** (2026-12-21).''')

p.edit("docs/HISTORY.md", "Rev 159 is confirmed",
'''base `8bf1b1c` + T8; NOT yet run by the maintainer): constraints''',
'''base `8bf1b1c` + T8; confirmed green at rev 160): constraints''')
p.edit("docs/HISTORY.md", "Rev 160 entry",
'''REPL transcript n627. No VM change.
''',
'''REPL transcript n627. No VM change.
* **Rev 160** (2026-12-21), `docs-t9-confirm` (docs only): round T9 confirmed green by the maintainer: `run_tests.py` 563 passed, 0 failed, 0 skipped (555 + n620-n626 and n624b; n606 rewritten); `run_repl_tests.py` 31 REPL tests, 0 failed (n627); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`). The unverified assumptions of the T9 hand-off about n620 (output of `true` and `2.5`) and n627 (the `Signature:` line of `?name`) held; no code change was needed. `[T: int | string]` is still untested (n622 uses user types).
''')

p.edit("docs/STATUS.md", "T9 line confirmed",
'''(rev 159, NOT yet run by the maintainer), expected:''',
'''(rev 159, confirmed rev 160), latest verified state:''')
p.edit("docs/STATUS.md", "T8 line is now the earlier state",
'''`run_repl_tests.py` 31 tests, 0 failed (30 + n627).''',
'''`run_repl_tests.py` 31 tests, 0 failed (30 + n627); the note of `check_sync.py` lists only `false`, `true`.''')
p.edit("docs/STATUS.md", "templates row",
'''`tmpl-9-constraint` written (rev 159, NOT yet run by the maintainer)''',
'''`tmpl-9-constraint` done (rev 159, confirmed green at rev 160: 563 tests, 31 REPL tests)''')

p.edit("docs/LIMITATIONS.md", "planned order",
'''(section 25; T9 not yet run by the maintainer)''', '''(section 25)''')
p.edit("docs/TESTING.md", "n620-n627 are green",
'''expected output written by hand, NOT yet run)''',
'''expected output written by hand, green at rev 160: 563 tests, 31 REPL tests)''')

p.edit("docs/roadmaps/25-templates.md", "25.7 row T9",
'''written (rev 159; base `8bf1b1c` + T8), NOT yet run by the maintainer: expected `run_tests.py` 563''',
'''done, green (rev 159, confirmed rev 160; base `8bf1b1c` + T8): `run_tests.py` 563''')
p.edit("docs/roadmaps/25-templates.md", "25.9 T9 heading",
'''`tmpl-9-constraint`, written, NOT yet run by the maintainer: expect 563 passed / 31 REPL tests / check_sync 49 / 384 / 390).''',
'''`tmpl-9-constraint`, confirmed green at rev 160: 563 passed, 0 failed, 0 skipped; 31 REPL tests, 0 failed; check_sync 49 / 384 / 390).''')
p.edit("docs/roadmaps/25-templates.md", "25.9 T9 assumptions held",
'''(4) Assumptions NOT verified in the sources: whether''',
'''(4) At rev 160 the assumptions about n620 and n627 held; still NOT verified in the sources: whether''')

p.run()
