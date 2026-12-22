#!/usr/bin/env python3
"""
docs-perf-vm-r5-close (docs and tools only): roadmap 27 round R5 closed; perf_probe keeps the PGO test log.
    python3 tools/patch_docs_perf_vm_r5_close.py --dry-run
    python3 tools/patch_docs_perf_vm_r5_close.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-r5-close", title="close roadmap 27 R5",
          requires=["docs-perf-vm-r4-close", "perf-vm-5b-callee"])

p.edit("ARCHITECTURE.md", "revision 190", "**Revision 189**", "**Revision 190**")

p.edit("docs/HISTORY.md", "history entry",
"""numbers in 27.11.
  Next round R5.
""",
"""numbers in 27.11.
  Next round R5.
- **Rev 190** (2026-12-23) `perf-vm-5a-calls` + `perf-vm-5b-callee`, closed by `docs-perf-vm-r5-close`: simple arguments go
  straight into their slot and `return` of an int `+ - *` skips `ExecSig` (12); a global callee is read without copying its
  `Val` (14). Tests n713-n715. 632 passed; kept, numbers in 27.12. `tools/perf_probe.sh` now keeps the PGO test log.
""")

p.edit("docs/STATUS.md", "latest verified state",
"""`perf-vm-4-typed-eval` (rev 188, confirmed rev 189), latest verified state: """,
"""`perf-vm-5a-calls` + `perf-vm-5b-callee` (rev 190), latest verified state: `run_tests.py` 632 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` not reported for this round.

`perf-vm-4-typed-eval` (rev 188, confirmed rev 189), earlier verified state: """)

p.edit("docs/STATUS.md", "work board",
"R4 closed (rev 189); next R5 |",
"R4 closed (rev 189); R5 closed (rev 190); next round not chosen (R3 or R6) |")

p.edit("docs/TESTING.md", "test index",
"""  short circuit; division by zero.
""",
"""  short circuit; division by zero.
* n713-n715 (`perf-vm-5a-calls`, `perf-vm-5b-callee`; green at 632): argument kinds, `var` parameters, return paths, calls
  through global proc variables.
""")

p.edit("docs/roadmaps/27-perf-vm.md", "status board",
"""| R5 | next | read roadmap 24: `ExecSig` slimming was dropped there at gate H |
""",
"""| R5 | closed, kept | 27.12; `ExecSig` itself is unchanged |
""")

p.edit("docs/roadmaps/27-perf-vm.md", "R5 results",
"""## 27.10 R0 `perf` results""",
"""## 27.12 R5 results (maintainer, same machine and probe as 27.9)

| case | base s before -> after | PGO s before -> after |
|---|---|---|
| `loop_math` | 0.129 -> 0.127 (-2%) | 0.107 -> 0.102 (-5%) |
| `proc_calls` | 0.071 -> 0.042 (-41%) | 0.063 -> 0.036 (-43%) |
| `seq_ops` | 0.156 -> 0.156 (0%) | 0.174 -> 0.170 (-2%) |
| `objects` | 0.268 -> 0.266 (-1%) | 0.262 -> 0.259 (-1%) |
| `text_words` | 0.057 -> 0.057 (0%) | 0.051 -> 0.050 (-2%) |
| `str_param` | 0.085 -> 0.084 (-1%) | 0.083 -> 0.080 (-4%) |

5a and 5b were measured together, so the share of each is unknown.
Nash / Python (base): `loop_math` 0.87 and `proc_calls` 1.69 meet the targets of 27.6; `seq_ops` 2.02, `text_words` 2.98 and
`objects` 3.94 do not.
Open: the PGO training run of the probe again reported one failure (631 passed, 1 failed; name not captured), while
`run_tests.py` on the normal build passed 632. The probe now writes `pgo_tests.log`.

## 27.10 R0 `perf` results""")

p.edit("tools/perf_probe.sh", "keep the PGO test log and print the failures",
"""  python3 run_tests.py --nash "$OUT/nash_pgo" 2>&1 | tail -3 | tee -a "$R"
""",
"""  python3 run_tests.py -v --nash "$OUT/nash_pgo" >"$OUT/pgo_tests.log" 2>&1
  grep '^FAIL' "$OUT/pgo_tests.log" | tee -a "$R"
  tail -3 "$OUT/pgo_tests.log" | tee -a "$R"
""")

if __name__ == "__main__":
    p.run()
