#!/usr/bin/env python3
"""Fix for str-add: assignLVal has no `+=` for strings; build the new text and store it with `=` (like insert)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-add-fix", title="string add stores with `=`", requires=["str-add"])

p.edit("src/13_vm_builtins.nim", "store the concatenation with =",
'''        # INVARIANT: do not evaluate args[0] here: `av(0)` would copy the whole string on every append.
        vm.assignLVal(fp, curClosure, args[0], "+=", av(1), line)''',
'''        # NOTE(perf): copies the string on every append; `assignLVal` has no string `+=`. In-place append needs 14.
        let piece = av(1).vStr          # first: the argument may assign the target
        vm.assignLVal(fp, curClosure, args[0], "=", Val(kind: vkStr, vStr: av(0).vStr & piece), line)''')

p.edit("ARCHITECTURE.md", "revision", "**Revision 176** (2026-12-21).", "**Revision 177** (2026-12-21).")
last = "tests n700-n702."
p.edit("docs/HISTORY.md", "history", last,
       last + "\n* **Rev 177**, `str-add-fix`: the `+=` route printed garbage floats (n700); string `add` now stores with `=`. Correct but still copies; in-place append is open.")

p.run()
