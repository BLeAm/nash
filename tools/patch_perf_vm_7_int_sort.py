#!/usr/bin/env python3
"""
perf-vm-7-int-sort (roadmap 27, R7): the default `sort` / `sorted` of a seq of plain ints sorts an int array instead of
moving Vals and calling cmpVals. Same result. Also records the R3-0 profile and closes R3.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-vm-7-int-sort", title="default sort of plain ints; close R3", requires=["docs-perf-vm-r3-plan"])

p.edit("src/13_vm_builtins.nim", "sortDefault",
"""proc sortByProc(vm: VM, items: var seq[Val], sortFn: ProcRef) =
""",
"""# `sort` without a compare proc. 27 R7: plain ints (no uint64 flag) are sorted as an int array; equal ints cannot be
# told apart, so the result is the same as the stable sort with `cmpVals`.
proc sortDefault(items: var seq[Val]) =
  for i in 0 ..< items.len:
    if items[i].kind != vkInt or items[i].vUns:
      items.sort(cmpVals)
      return
  var keys = newSeq[int](items.len)
  for i in 0 ..< items.len: keys[i] = items[i].vInt
  keys.sort()
  for i in 0 ..< items.len: items[i].vInt = keys[i]

proc sortByProc(vm: VM, items: var seq[Val], sortFn: ProcRef) =
""")

p.edit("src/13_vm_builtins.nim", "use it",
"""      else:
        sortItems.sort(cmpVals)
""",
"""      else:
        sortItems.sortDefault()
""")

p.new_file("tests/new/n722_sort_int_fast.nash", "default sort: plain ints and the cases beside them",
"""var xs = @[5, -3, 9, 0, 5, -3, 7]
let ys = sorted(xs)
echo ys
echo xs
xs.sort()
echo xs

var e: seq[int] = @[]
echo sorted(e)

var s = {3, 1, 2}
s.sort()
echo toSeq(s)

var u = @[18446744073709551615'u64, 1'u64]
u.sort()
echo u

var b: seq[byte] = @[200, 3, 10]
b.sort()
echo b
""")

p.new_file("tests/new/n722_sort_int_fast.expected", "expected output",
"""@[-3, -3, 0, 5, 5, 7, 9]
@[5, -3, 9, 0, 5, -3, 7]
@[-3, -3, 0, 5, 5, 7, 9]
@[]
@[1, 2, 3]
@[1, 18446744073709551615]
@[3, 10, 200]
""")

p.edit("ARCHITECTURE.md", "revision", "**Revision 194** (2026-12-23).", "**Revision 195** (2026-12-23).")

p.edit("docs/roadmaps/27-perf-vm.md", "status rows",
"""| R3 | planned, at its gate (R3-0) | 27.16: profile `text_words` first |
""",
"""| R3 | closed at its gate, no code | 27.17 |
| R7 | delivered, not measured | `perf-vm-7-int-sort` (27.17); test n722 |
""")

p.edit("docs/roadmaps/27-perf-vm.md", "27.17",
"""## 27.13 R6b design""",
"""## 27.17 R3-0 results and R7

**Profiles** (maintainer, build after R6c; self time, rounded).

| symbols | `text_words` (1K samples) | `seq_ops` (3K samples) |
|---|---|---|
| `sort` + `cmpVals` | - | 21%, plus part of `=sink` 12% |
| `evalExpr` / `evalInt` / `execStmt` | 15 / 3 / 6% | 11 / 8 / 8% |
| `evalBuiltin` | 10% | 6% |
| `hashString` | 2% | below 1% |
| memset (all symbols) | 7% | 6% |

* R3 closed: all of `evalBuiltin` plus string hashing is about 12% of `text_words`, and resolving the builtin once
  removes only the dispatch part of it. The zeroing seen inside `evalBuiltin` is about 1%. No single technique is
  visible that gives 10% on `text_words`. Do not reopen without a new profile (this agrees with gate H of roadmap 24).
* R7: `seq_ops` spends about a quarter to a third of its time in the default sort (`mergeAlt`, `cmpVals`, moving
  `Val`s). Plain ints are now sorted as an int array (`sortDefault`, 13). ASSUMPTION: the script of `seq_ops` was not
  seen; the gain needs its sort to be on ints.
* Keep R7 if `seq_ops` is at least 10% faster and no case is more than 5% slower (27.4).
* After R7 nothing else is planned: `text_words` and `objects` stay above their targets until a profile shows a
  single cost worth a patch.

## 27.13 R6b design""")

p.edit("docs/STATUS.md", "work board",
"""R3 planned, profile first (27.16) |""",
"""R3 closed without code, R7 delivered (27.17) |""")

p.edit("docs/TESTING.md", "test index",
"""* n719-n721 (""",
"""* n722 (`perf-vm-7-int-sort`): default `sort` / `sorted` on plain ints (value semantics, empty, set), and `uint64` and
  `seq[byte]` beside them.
* n719-n721 (""")

p.edit("docs/HISTORY.md", "rev 195",
"""  target 1.5) is also still above its target, which 27.15 did not say.
""",
"""  target 1.5) is also still above its target, which 27.15 did not say.
- **Rev 195** (2026-12-23) `perf-vm-7-int-sort` (NOT yet run by the maintainer): R3 closed at its gate (27.17); the
  default sort of plain ints uses an int array (13); test n722. No behaviour change intended.
""")

p.run()
