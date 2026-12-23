#!/usr/bin/env python3
"""docs-perf-vm-r3-plan: docs only. Plan and handoff of the next perf-vm round (R3), usable from a fresh chat."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-r3-plan", title="plan of round R3 (measure first)", requires=["docs-perf-vm-r6c-close"])

p.edit("ARCHITECTURE.md", "revision", "**Revision 193** (2026-12-23).", "**Revision 194** (2026-12-23).")

p.edit("docs/roadmaps/27-perf-vm.md", "status row",
"""| R6c | closed, kept | 27.15; R6 is closed with it |
""",
"""| R6c | closed, kept | 27.15; R6 is closed with it |
| R3 | planned, at its gate (R3-0) | 27.16: profile `text_words` first |
""")

p.edit("docs/roadmaps/27-perf-vm.md", "27.16",
"""## 27.13 R6b design""",
"""## 27.16 R3 plan and handoff (start here in a fresh chat)

**State** (after R6c): `run_tests.py` 635, REPL 34, `check_sync.py` 49 / 384 / 390. Branch `perf-vm`.

| case | Nash / Python | target (27.6) |
|---|---|---|
| `text_words` | 2.99 | 2.0 |
| `objects` | 2.95 | 2.2 |
| `seq_ops` | 1.92 | 1.5 |
| `proc_calls` | 1.81 | 2.0, met |
| `loop_math` | 0.86 | 1.2, met |

**Known.**
* `evalBuiltin` (13): one proc of about 1260 lines, about 190 labels, `case name` on a string, returns `(bool, Val)`
  (F2). Native frame 2152 bytes, code about 309 KB (27.9).
* R0 profile of `text_words` (27.10, before R4 / R5 / R6c, so stale): `evalBuiltin` 10%, `evalExpr` 17%, value hooks
  18%, memset 10%. It does not yet justify R3.
* Roadmap 24 dropped integer dispatch of hot builtins (P3) at its gate H. Read it before writing R3 code.
* HYPOTHESES, not measured: part of the memset is the large frame of `evalBuiltin`; value copies of arguments and
  receivers cost more in `text_words` than the dispatch by name.

**Steps.**

| Step | Work | Go on when |
|---|---|---|
| R3-0 | Profile `text_words` and `seq_ops` with the current build. No source change | always |
| R3a | One technique for the largest cost the profile shows | the cost can give 10% on a target case |
| R3b | If dispatch or the frame is that cost: resolve the builtin once on the node, hot ones (`len`, `add`) first, then split `evalBuiltin` | same |

If the largest cost is value copies, borrow in place (like 27.14) instead of R3b. If nothing can give 10%, close R3
with no code. Each patch is kept by rule 3 of 27.4. Tests from n722.

**Other candidates** (one patch each, profile first): `add` on a plain variable without the temporary `Val`; object
construction (14) without the temporary `provided` map and the `internField` lookup per field. R6b: design only (27.13).

**Profile** (repository root, `W` = the script of the case in `tools/bench_kit`):

```
nim c -d:danger --opt:speed --passC:"-O3 -march=native -flto -g" --passL:"-flto" -o:/tmp/nash_perf nash.nim
perf record -F 20000 -o /tmp/w.data --call-graph=dwarf -- /tmp/nash_perf $W
perf report -i /tmp/w.data --stdio --no-children -g none | head -60 > w_flat.txt
perf report -i /tmp/w.data --stdio --no-children -G -S <top symbols> > w_callers.txt
```

**Give the new chat:** `ARCHITECTURE.md`, `docs/COLLABORATION.md`, this file, `docs/roadmaps/24-perf-tune.md`,
`interfaces.txt`, `tools.txt`, `src/04`, `05`, `09`, `10`, `12`, `13`, `14`, `15` (pack with the commit hash), the
two scripts, `w_flat.txt`, `w_callers.txt`. First message: "Do R3 of roadmap 27, start at 27.16."

## 27.13 R6b design""")

p.edit("docs/STATUS.md", "work board",
"""next round not chosen (R3 is the candidate) |""",
"""R3 planned, profile first (27.16) |""")

p.edit("docs/HISTORY.md", "rev 194",
"""  `objects` -24%, peak RSS 60 -> 49 MB (27.15). R6 closed.
""",
"""  `objects` -24%, peak RSS 60 -> 49 MB (27.15). R6 closed.
- **Rev 194** (2026-12-23) `docs-perf-vm-r3-plan` (docs only): plan and handoff of round R3 (27.16); `seq_ops` (1.92,
  target 1.5) is also still above its target, which 27.15 did not say.
""")

p.run()
