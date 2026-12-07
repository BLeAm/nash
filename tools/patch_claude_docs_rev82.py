#!/usr/bin/env python3
"""
claude-docs-rev82: docs only. Brings ARCHITECTURE.md in line with the code after claude-glob-skip-unreadable and
claude-glob-fix-unpack (`globList` in src/03d_glob.nim), fixes stray backslashes in the rev 81 line, and
sets "Last verified state" to rev 82 (293 tests, unchanged). File: ARCHITECTURE.md.  Needs claude-docs-rev81.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-rev82",
          title="ARCHITECTURE.md: rev 82 (globList), fix the rev 81 line, verified state rev 82",
          requires=["claude-docs-rev81"])

p.edit("ARCHITECTURE.md", "rev 81 line: clean quotes, no more 'no change was needed'; add rev 82",
r"""checked by hand that `walkFiles(\"/tmp/gt/***\")` skips a directory that cannot be read (permission denied) without an error and still lists the other files (Nim's `walkDir` has `checkDir = false`), so no change was needed; no source change.
""",
"""checked by hand (with a `./nash_latest` build) that `walkFiles("/tmp/gt/***")` skips a directory that cannot be read (permission denied) without an error and still lists the other files (Nim's `walkDir` has `checkDir = false`); no source change in this rev.
rev 82 = `claude-glob-skip-unreadable` + `claude-glob-fix-unpack` (confirmed green by the maintainer: 293 passed, 0 failed, 0 skipped): `src/03d_glob.nim` gets `globList(dir)`, which lists a directory once, catches `OSError` and returns an empty (or partial) listing, so `walkFiles` can never fail on an unreadable or vanished directory whatever `walkDir` does; the three `walkDir` loops of `globWalk` use it (the `**` / `***` branch no longer lists a directory twice) and unpack the entries with `for (kind, name) in ...`, because `for kind, name in aSeq` is `pairs` (index, element), which was a compile error in the first version of the patch; `:full_help` section 10 part 6 (22) says that an unreadable directory is skipped; no new test (`chmod 000` has no effect when the tests run as root); `interfaces.txt` lacks the new `globStarOk` / `globList` lines and the `deep` field of `GlobSeg` until the maintainer regenerates it.
""")

p.edit("ARCHITECTURE.md", "section 9: globList",
"""A directory that cannot be listed (permission denied) is skipped without an error, because `walkDir` is called with its default `checkDir = false` (checked by hand at rev 81; no code of ours handles it, so a Nim change of that default would show up as an `OSError` out of `walkFiles`).""",
"""A directory that cannot be listed (permission denied, or removed while the walk runs) is skipped without an error: `globList` (rev 82) lists every directory once, catches `OSError` and returns an empty or partial listing, and `globWalk` loops over it with `for (kind, name) in entries` (a plain `for kind, name in aSeq` is `pairs`: index and tuple). Nim's `walkDir` already does not raise with its default `checkDir = false` (checked by hand at rev 81), so the `try` is a safety net.""")

p.edit("ARCHITECTURE.md", "Last verified state: rev 82",
"""Last verified state (rev 81, reported by the maintainer)""",
"""Last verified state (rev 82, reported by the maintainer)""")

p.run()
