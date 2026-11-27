#!/usr/bin/env python3
"""
ARCHITECTURE.md rev 7 (documentation only): sessions mostly run one after another (a quota ends and work
continues in another account/chat), not in parallel. Replaces the heavy "parallel feature branches" rules of
14.10 by a short "switching sessions" section; the parallel-work rules shrink to one optional bullet.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-rev7",
          title="ARCHITECTURE.md rev 7: sessions are sequential; simplify 14.10",
          requires=["claude-docs-rev6"])

# base commit seen by the author: unknown (ARCHITECTURE.md revision 6)

A = "ARCHITECTURE.md"

p.edit(A, "revision header", "**Revision 6** (2026-11-27).", "**Revision 7** (2026-11-27).")

p.edit(A, "revision history",
"(R10, section 14).",
"(R10, section 14);\nrev 7 = sessions are mostly sequential (14.1, 14.10 simplified).")

p.edit(A, "14.1: sessions are mostly sequential",
"""* Sessions work on different topics at the same time only when the topics touch as few shared files as possible
  (14.8, 14.10).
""",
"""* Sessions normally run one after another: when a quota or the context runs out, the work continues in another
  account or a fresh chat. Parallel work on several branches is possible but the exception (14.10).
""")

p.edit(A, "14.3 step 6: no special header rule",
"update the shared parts of this file (work board, revision line, test\n   count, 14.10)",
"update the shared parts of this file (work board, revision line, test\n   count)")

p.edit(A, "14.5: no reserved ids in the normal brief",
"""Reserved ids:    tests nXX–nYY, patch-id prefix <topic>-   (so parallel branches cannot collide, 14.10)
""",
"")

p.edit(A, "14.10: rewrite",
"""### 14.10 Parallel feature branches (several sessions at once)

* **Reserve identifiers in the task brief:** a range of test numbers (e.g. `n71–n79`) and a patch-id prefix (e.g.
  `named-args-`). Otherwise two branches create the same `tests/new/n71_*` or the same patch id and collide at
  merge.
* **The shared parts of this file belong to the maintainer at merge time:** a feature patch edits only the section
  it concerns (R8). The revision/history line, "Last verified state", test counts and the work board are updated
  when merging; every branch that edited them would conflict.
* **Hotspots:** at most one *unmerged* branch may touch each hotspot (14.2); sequence the others after the merge.
* **Patch bookkeeping:** `.nash_patches_applied` and `.patch_backup/` describe one working tree. Recommended: keep
  them out of git (`.gitignore`), and remember that `requires=[...]` is checked against the patches applied in the
  current working tree only; after a branch is merged its patches are part of the sources and are not applied again.
""",
"""### 14.10 Switching sessions, and occasional parallel work

Sessions mostly run one after another. What makes the switch seamless is the hand-off:

* **Ask for a hand-off note before a session ends** (14.5), even in the middle of a task: branch, base hash, which
  patch scripts were delivered and applied, what is committed and what is not, and the next step. The next session
  gets this note, the current files (R10) and the failing output, if there is any.
* **Patch bookkeeping:** `.nash_patches_applied` and `.patch_backup/` describe one working tree and are
  git-ignored. `requires=[...]` is checked against the patches applied in the current working tree only; after a
  branch is merged its patches are part of the sources and are not applied again.
* **If two branches ever do run at the same time** (not the normal case): give each a different range of test
  numbers in its task brief, and do not let both edit the shared header lines of this file (revision line, "Last
  verified state", work board). Hotspots (14.2) stay at one unmerged branch each.
""")

p.edit(A, "work board: lambdas/named args can start",
"| waits until the above is merged and green |",
"| ready (touches different files than the row above, so it need not wait) |")

p.edit(A, "decision log: sessions are sequential",
"| Collaboration: independent Claude sessions, one feature branch per task",
"| Collaboration: independent Claude sessions (mostly one after another, e.g. when a quota runs out), one feature branch per task")

p.run()
