#!/usr/bin/env python3
"""
`docs-bin-branch-status`: records the green run with n445 and the state of the binary / sized-integer work before the merge to master.
Docs only. Run from the repository root:  python3 tools/patch_docs_bin_branch_status.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-bin-branch-status",
          title="record 367 passed and the pre-merge state of dev-byte_uint8",
          requires=["docs-bin7b-confirm"])

DOC = "ARCHITECTURE.md"

p.edit(DOC, "revision number", "**Revision 105** (2026-12-11).", "**Revision 106** (2026-12-11).")
p.edit(DOC, "history: rev 106",
"test n445 (not yet run). No source change.\n",
"test n445 (not yet run). No source change.\n"
"rev 106 = docs only, `docs-bin-branch-status`: n445 confirmed green by the maintainer (367 passed, 0 failed, 0 skipped; `check_sync.py` in sync: "
"48 lexer words, 322 builtins typed, 328 documented rows); the plan of 21.8 is complete; pre-merge checklist in 21.8.7. No source change.\n")
p.edit(DOC, "last verified state",
"Last verified state (rev 104, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 366 passed",
"Last verified state (rev 105, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 367 passed")
p.edit(DOC, "21.8.7: branch status",
"#### 21.8.8 How to continue",
"""**Branch status (rev 106).** Rounds A, B, C1 and C2 are done and confirmed green (367 passed). The work of section 21 and of 21.8 is complete
for its planned scope; branch `dev-byte_uint8` is NOT yet recorded as merged. Check before the merge to `master`:

* `python3 tools/run_repl_tests.py` (last reported at rev 93).
* `python3 tools/run_bench.py`, compared with 21.8.4 (the seq accessors changed after the last measurement).
* Regenerate `interfaces.txt` (C2 turned accessor templates into procs and added procs).
* The manual (22): correct any statement that a `seq[byte]` costs one `Val` per byte.
* A callback that grows the seq it is mapped over (`xs.map(f)` where `f` calls `xs.add`) is not covered by a test.
* After the merge: build and run all tests again on `master`.

Not in scope (possible later work, 21.8.6): native `crc32` / `sha256` / `md5`, a `b"..."` literal, slice views, packed wider integer seqs,
automatic closing of a `FileStream`.

#### 21.8.8 How to continue""")

p.run()
