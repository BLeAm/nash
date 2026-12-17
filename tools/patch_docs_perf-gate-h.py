#!/usr/bin/env python3
"""
Docs only: record gate H of section 24 (P3 and P4 dropped, roadmap finished). No build needed.

Run from the repository root:
    python3 tools/patch_docs_perf-gate-h.py --dry-run
    python3 tools/patch_docs_perf-gate-h.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-gate-h",
          title="gate H: P3 and P4 dropped, section 24 finished (rev 135)",
          requires=["docs-perf-2-green"])

p.edit("ARCHITECTURE.md", "revision line",
"""**Revision 134** (2026-12-18).""",
"""**Revision 135** (2026-12-18).""")

p.edit("docs/HISTORY.md", "history entry rev 135",
"""Benches in 24.9. Next: gate H.""",
"""Benches in 24.9. Next: gate H.
* **Rev 135** (2026-12-18), `docs-perf-gate-h`: docs only. Gate H: neither threshold is met, P3 and P4 are dropped, section 24 is finished (profile in 24.9).""")

p.edit("docs/STATUS.md", "work board row for the perf tune",
"""next: gate H; P3 and P4 wait for gate H (profile);""",
"""gate H: P3 and P4 dropped (rev 135), section finished;""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.7 status board: gate H",
"""| H | gate | open (maintainer) | — | 24.5 |""",
"""| H | gate | done (rev 135): neither threshold met | — | 24.9 |""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.7 status board: P3",
"""| P3 | `perf-3-call-dispatch` | waiting for gate H |""",
"""| P3 | `perf-3-call-dispatch` | dropped at gate H (rev 135) |""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.7 status board: P4",
"""| P4 | `perf-4-slim-execsig` | waiting for gate H |""",
"""| P4 | `perf-4-slim-execsig` | dropped at gate H (rev 135) |""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.9 gate H",
"""the 5-15% estimate of 24.4 is not confirmed.""",
"""the 5-15% estimate of 24.4 is not confirmed.
* **Gate H (rev 135; maintainer, P2 binary).** `math_loop` 0.505 s, 5268 KB (baseline 0.529 s, 5092 KB); `stats_loop` 0.35 s user, 81080 KB (baseline 0.35 s, 80692 KB); `range_in` 0.149 s, 4880 KB. `perf` self time, `math_loop`: `evalBuiltin` 11.2%, `nmApply1` 2.2%, `hashFarm` 2.1%, `memcmp` 0.4% (15.9%; 19.7% with the `Table[string, ModuleInfo]` lookups 2.4% and the destroy of the `evalBuiltin` closure environment 1.4%), under the 20% of P3. `ExecSig` symbols: 1.8% (`math_loop`), 4.7% (`call_user`), under the 10% of P4; the profile has no call graph, so `Val` destroy / copy time that comes from inside an `ExecSig` is not separated.
* **Seen in the profile, not planned:** `evalBuiltin` has a closure environment (`ref<evalBuiltin::Env...>`), probably one heap allocation per builtin call (13 was not read). Also `Table[string, ModuleInfo]` lookups at run time. A future look starts from these two, with `src/13_vm_builtins.nim`.""")

p.run()
