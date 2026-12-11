#!/usr/bin/env python3
"""docs: the :full_help manual describes imports through symbolic links."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-import-symlink", title="manual: imports and symbolic links",
          requires=["claude-import-symlink"])

p.edit('src/22_pager_manual.nim', 'section 9: where imports are searched',
'                 are relative to the importing file only, an absolute path\n                 is used as is. `Module not found` lists the directories.\n',
'                 are relative to the importing file only, an absolute path\n                 is used as is. `Module not found` lists the directories.\n  Symlinks       a script or module reached through a symbolic link imports\n                 from the directory of the REAL file: a script linked into\n                 ~/bin finds the lib/ next to its target, not ~/bin/lib.\n                 `include` does the same. Several links to one file are one\n                 module, usable under each name written in an import.\n')

p.edit('src/22_pager_manual.nim', 'known limits: links are resolved now',
'  the first. `./` and `../` need `/`; symbolic links are not resolved. In\n  the REPL, `from M import <Tab>` knows only loaded modules, and a\n',
'  the first. `./` and `../` need `/`. Symbolic links are not followed on\n  Windows (not tested). In the REPL, `from M import <Tab>` knows only\n  loaded modules, and a\n')

p.edit('ARCHITECTURE.md', 'revision',
'**Revision 110** (2026-12-11).',
'**Revision 111** (2026-12-11).')

p.edit('ARCHITECTURE.md', 'history',
'rev 110 = `import-symlink` (NOT yet run by the maintainer): `import` / `include` search next to the real file when the script or module was reached through a symbolic link; one file is one module however it is linked (19.4); `tools/run_symlink_tests.py`.\n',
'rev 110 = `import-symlink` (`run_tests.py`: 368 passed, 0 failed, 0 skipped; symlink tests and `check_sync.py` not yet reported): `import` / `include` search next to the real file when the script or module was reached through a symbolic link; one file is one module however it is linked (19.4); `tools/run_symlink_tests.py`.\nrev 111 = docs only, `docs-import-symlink-manual`: the manual (22, sections 9 and 13) describes imports through symbolic links. No behaviour change.\n')

p.run()
