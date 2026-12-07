#!/usr/bin/env python3
"""
claude-docs-rev81: docs only. Marks rev 80 (`***`, claude-glob-deep) as confirmed green, adds rev 81, updates
"Last verified state" (293 tests) and records that walkFiles skips an unreadable directory. No source change.
File: ARCHITECTURE.md.  Needs claude-glob-deep.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-rev81",
          title="ARCHITECTURE.md: rev 80 confirmed, rev 81, verified state 293 tests",
          requires=["claude-glob-deep"])

p.edit("ARCHITECTURE.md", "rev 80 confirmed green + rev 81 line",
"""tests n369-n370 (not yet run by the maintainer).
""",
"""tests n369-n370 (confirmed green by the maintainer: 293 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 247 builtins typed, 253 documented rows).
rev 81 = docs only: round `claude-glob-deep` (rev 80) confirmed green by the maintainer, \"Last verified state\" updated (293 tests; `check_sync` in sync); checked by hand that `walkFiles(\\"/tmp/gt/***\\")` skips a directory that cannot be read (permission denied) without an error and still lists the other files (Nim's `walkDir` has `checkDir = false`), so no change was needed; no source change.
""")

p.edit("ARCHITECTURE.md", "section 9: unreadable directories",
"""The user-facing guide is in `ManualSource` section 10 (22).""",
"""A directory that cannot be listed (permission denied) is skipped without an error, because `walkDir` is called with its default `checkDir = false` (checked by hand at rev 81; no code of ours handles it, so a Nim change of that default would show up as an `OSError` out of `walkFiles`). The user-facing guide is in `ManualSource` section 10 (22).""")

p.edit("ARCHITECTURE.md", "Last verified state: rev 81, 293 tests",
"""Last verified state (rev 79, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 291 passed,""",
"""Last verified state (rev 81, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 293 passed,""")

p.run()
