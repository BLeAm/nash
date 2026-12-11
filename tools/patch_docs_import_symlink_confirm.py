#!/usr/bin/env python3
"""docs: record the green run of import-symlink."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-import-symlink-confirm", title="record the green run of import-symlink",
          requires=["claude-docs-import-symlink"])

p.edit('ARCHITECTURE.md', 'revision',
'**Revision 111** (2026-12-11).',
'**Revision 112** (2026-12-11).')

p.edit('ARCHITECTURE.md', 'history',
'rev 111 = docs only, `docs-import-symlink-manual`: the manual (22, sections 9 and 13) describes imports through symbolic links. No behaviour change.\n',
'rev 111 = docs only, `docs-import-symlink-manual`: the manual (22, sections 9 and 13) describes imports through symbolic links. No behaviour change.\nrev 112 = docs only, `docs-import-symlink-confirm`: `import-symlink` (rev 110) confirmed green by the maintainer (`run_tests.py`: 368 passed, 0 failed, 0 skipped; `run_symlink_tests.py`: 5 ok; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows). No source change.\n')

p.edit('ARCHITECTURE.md', 'last verified state',
'Last verified state (rev 108, reported by the maintainer):',
'Last verified state (rev 110, reported by the maintainer; `python3 tools/run_symlink_tests.py` 5 ok):')

p.run()
