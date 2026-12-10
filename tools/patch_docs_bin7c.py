#!/usr/bin/env python3
"""
Docs only: records the green run and the memory measurement of `bin-7c-bytes-sink` (rev 108) in ARCHITECTURE.md (rev 109).
Run from the repository root:  python3 tools/patch_docs_bin7c.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-bin7c-confirm",
          title="records the green run and the memory result of bin-7c-bytes-sink (docs only)",
          requires=["bin-7c-bytes-sink"])

p.edit("ARCHITECTURE.md", "revision number", "**Revision 108** (2026-12-11).", "**Revision 109** (2026-12-11).")

p.edit("ARCHITECTURE.md", "history: rev 109",
r'''expected `mem_after` for the 10 MB script: about 14 MB instead of 24360 KB (not measured).
''',
r'''expected `mem_after` for the 10 MB script: about 14 MB instead of 24360 KB (not measured).
rev 109 = docs only, `docs-bin7c-confirm`: `bin-7c-bytes-sink` (rev 108) confirmed green by the maintainer (368 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); the 10 MB `readBytes` script now needs a maximum RSS of 14024 KB (see 21.8.5). No source change.
''')

p.edit("ARCHITECTURE.md", "Last verified state",
"Last verified state (rev 106, reported by the maintainer):",
"Last verified state (rev 108, reported by the maintainer):")

p.edit("ARCHITECTURE.md", "21.8.5: memory after the sink fix",
r'''the next place to look is `binReadFileSlice` in `03e_binary.nim` (not sent so far).
''',
r'''the next place to look is `binReadFileSlice` in `03e_binary.nim` (not sent so far).
* **Memory after `bin-7c-bytes-sink`** (maintainer, same script and command): maximum RSS 14024 KB (baseline 260232 KB, 18.6 times less; C2 alone 24360 KB), minor page faults 2760 (baseline 64202), elapsed 0.01 s. 14024 KB is the 10240 KiB of input once plus about 3.8 MB for the interpreter, so the transient second copy is gone and `binReadFileSlice` does not add one. The prediction of rev 108 (about 14 MB) held.
''')

p.run()
