#!/usr/bin/env python3
"""
docs-perf-vm-r6a-result: docs only. Records that R6a (field position hint) was measured and reverted, and keeps the
R6b design. Apply AFTER `patch_perf_vm_6a_field_hint.py --revert`.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-perf-vm-r6a-result", title="record the R6a measurement (reverted)")

# base commit seen by the author: 9dd7597 (branch perf-vm)

p.edit("ARCHITECTURE.md", "revision", "**Revision 190** (2026-12-23).", "**Revision 191** (2026-12-23).")

p.edit("docs/roadmaps/27-perf-vm.md", "status and result",
"""| R5 | closed, kept | 27.12; `ExecSig` itself is unchanged |
""",
"""| R5 | closed, kept | 27.12; `ExecSig` itself is unchanged |
| R6a | measured, reverted | a position hint from the checker on `ekDot`: `objects` -6% (0.267 s after), RSS 60 MB; below 27.4 rule 3 |
| R6b | design only (27.13) | removes the key from `FieldEntry`; needs the maintainer's yes |

## 27.13 R6b design: entries without a key (not implemented)

Goal: a smaller `FieldEntry` (RSS of `objects`). Do not retry the hint of R6a alone: it saves no memory.

* Layout: every instance holds one slot per field of `typ.objFields`, in that order. Names are read from the type.
  `FieldMap` then is a `seq[Val]`, and an index set by the checker is exact.
* Case objects: inactive fields keep their slot as `vkVoid`. `$`, `==`, JSON output, clone and field access decide
  visibility from the discriminant (`isStaticFieldActive`). A switch resets slots.
* Inheritance: parent fields are flattened first, so an index of the parent type is valid for a child.
* Exceptions: `msg` always has its slot (empty string when not given).
* To verify first: every `ObjRef` has a `typ` whose `objFields` lists all of its fields (`FileStream` in 08, the `times`
  types in 04b, exception values made in 12).
* Cost: a case object with large variants gets bigger; every user of `pairs` / `rawPairs` / `del` changes.
* Size: each entry loses the 8 byte key. With `sizeof(Val)` = 24 (computed, not measured) that is 32 -> 24 bytes per
  field. Measure `sizeof(Val)` (`-d:nashSizeofVal`) before deciding.
""")

p.edit("docs/HISTORY.md", "rev 191",
"""`tools/perf_probe.sh` now keeps the PGO test log.
""",
"""`tools/perf_probe.sh` now keeps the PGO test log.
- **Rev 191** (2026-12-23) `docs-perf-vm-r6a-result` (docs only): `perf-vm-6a-field-hint` measured by the maintainer
  (`objects` -6%, RSS unchanged, no case more than 2% slower) and reverted; R6b design in 27.13.
""")

p.run()
