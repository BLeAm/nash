#!/usr/bin/env python3
"""docs-perf-vm-r6c-close: docs only. R6c measured green and kept; round R6 closed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-r6c-close", title="record the R6c result, close R6",
          requires=["perf-vm-6c-borrow-field"])

p.edit("ARCHITECTURE.md", "revision", "**Revision 192** (2026-12-23).", "**Revision 193** (2026-12-23).")

p.edit("docs/roadmaps/27-perf-vm.md", "status row",
"""| R6c | delivered, not measured | `perf-vm-6c-borrow-field` (27.14); tests n719-n721 |
""",
"""| R6c | closed, kept | 27.15; R6 is closed with it |
""")

p.edit("docs/roadmaps/27-perf-vm.md", "results",
"""## 27.13 R6b design""",
"""## 27.15 R6c results (maintainer, `bench.py --runs 15 --ratio`, against a run without R6c)

| case | after | change | Nash / Python | peak RSS |
|---|---|---|---|---|
| `objects` | 0.197 s | -24% | 2.95 | 60 -> 49 MB |
| `proc_calls` | 0.044 s | +5% (at the limit of 27.4, not over it) | 1.81 | 17 MB |
| `seq_ops` | 0.154 s | -2% | 1.92 | 30 MB |
| `text_words` | 0.057 s | -2% | 2.99 | 17 MB |
| `loop_math` | 0.126 s | 0% | 0.86 | 17 MB |

The other cases are within -4% .. +1% (`startup`, about 1 ms, reads +6%).
Tests: `run_tests.py` 635 passed, `run_repl_tests.py` 34 passed, `check_sync.py` in sync (49 / 384 / 390).
Targets of 27.6: the RSS target of `objects` (50 MB) is met; the time target (2.2) and `text_words` (2.0) are not.
R6b stays a design only: the RSS target that motivated it is met.

## 27.13 R6b design""")

p.edit("docs/STATUS.md", "latest verified state",
"""`perf-vm-5a-calls` + `perf-vm-5b-callee` (rev 190), latest verified state:""",
"""`perf-vm-6c-borrow-field` (rev 192, confirmed rev 193), latest verified state: `run_tests.py` 635 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.

`perf-vm-5a-calls` + `perf-vm-5b-callee` (rev 190), earlier verified state:""")

p.edit("docs/STATUS.md", "work board",
"""next round not chosen (R3 or R6) |""",
"""R6 closed (rev 193, R6c kept); next round not chosen (R3 is the candidate) |""")

p.edit("docs/HISTORY.md", "rev 193",
"""  No behaviour change intended; tests n719-n721.
""",
"""  No behaviour change intended; tests n719-n721.
- **Rev 193** (2026-12-23) `docs-perf-vm-r6c-close` (docs only): R6c green (635 tests, 34 REPL tests) and kept:
  `objects` -24%, peak RSS 60 -> 49 MB (27.15). R6 closed.
""")

p.run()
