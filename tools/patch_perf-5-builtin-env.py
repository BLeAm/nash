#!/usr/bin/env python3
"""
Section 24, round P5: `evalBuiltin` allocates no closure environment. The only closure in it (the compare proc of
`sort` / `sorted`) captured the parameter `vm`, so Nim built the environment on the heap at every builtin call.

Run from the repository root:
    python3 tools/patch_perf-5-builtin-env.py --dry-run
    python3 tools/patch_perf-5-builtin-env.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-5-builtin-env",
          title="no closure environment per builtin call (24, P5)",
          requires=["docs-perf-gate-h"])

# ---------------------------------------------------------------- src/13_vm_builtins.nim

p.edit("src/13_vm_builtins.nim", "helper: sort with a user compare proc",
"""proc evalBuiltin(vm: VM, fp: int, curClosure: ProcRef, name: string, args: seq[Expr], line: int): (bool, Val) =
""",
"""# CONTRACT(evalBuiltin): no closure inside `evalBuiltin`. A closure that captures one of its parameters or locals makes Nim
# allocate the environment on the heap at EVERY builtin call; put it in a proc of its own, like this one (24, P5).
proc sortByProc(vm: VM, items: var seq[Val], sortFn: ProcRef) =
  items.sort(proc (x, y: Val): int = vm.callProcVals(sortFn, @[x, y]).vInt)

proc evalBuiltin(vm: VM, fp: int, curClosure: ProcRef, name: string, args: seq[Expr], line: int): (bool, Val) =
""")

p.edit("src/13_vm_builtins.nim", "sort / sorted use the helper",
"""      if args.len == 2:
        let sortFn = av(1).vProc
        sortItems.sort(proc (x, y: Val): int = vm.callProcVals(sortFn, @[x, y]).vInt)
      else:
""",
"""      if args.len == 2:
        vm.sortByProc(sortItems, av(1).vProc)
      else:
""")

# ---------------------------------------------------------------- tests (hand-computed)

p.new_file("tests/new/n542_sort_user_compare.nash", "sort / sorted with a user compare proc",
"""# n542: sort / sorted with a user compare proc after it moved out of evalBuiltin
proc desc(a: int, b: int): int =
  return b - a
var xs = @[3, 1, 4, 1, 5]
let ys = sorted(xs, desc)
echo ys[0], ys[1], ys[2], ys[3], ys[4]
echo xs[0], xs[1], xs[2]
sort(xs, desc)
echo xs[0], xs[1], xs[2], xs[3], xs[4]
sort(xs)
echo xs[0], xs[4]
proc dist(a: int): int =
  if a < 10:
    return 10 - a
  return a - 10
proc near(a: int, b: int): int =
  return dist(a) - dist(b)
let zs = sorted(@[1, 12, 9, 20], near)
echo zs[0], " ", zs[1], " ", zs[2], " ", zs[3]
""")
p.new_file("tests/new/n542_sort_user_compare.expected", "expected output of n542",
"""54311
314
54311
15
9 12 1 20
""")

p.new_file("tests/new/n543_sort_compare_raises.nash", "a compare proc that raises leaves the seq unchanged",
"""# n543: a compare proc that raises leaves the container as it was
proc bad(a: int, b: int): int =
  raise newException(ValueError, "boom")
var xs = @[2, 3, 1]
try:
  sort(xs, bad)
except ValueError:
  echo "caught"
echo xs[0], xs[1], xs[2]
""")
p.new_file("tests/new/n543_sort_compare_raises.expected", "expected output of n543",
"""caught
231
""")

# ---------------------------------------------------------------- docs (R8)

p.edit("ARCHITECTURE.md", "revision line",
"""**Revision 135** (2026-12-18).""",
"""**Revision 136** (2026-12-18).""")

p.edit("docs/HISTORY.md", "history entry rev 136",
"""P3 and P4 are dropped, section 24 is finished (profile in 24.9).""",
"""P3 and P4 are dropped, section 24 is finished (profile in 24.9).
* **Rev 136** (2026-12-18), `perf-5-builtin-env` (round P5): the compare closure of `sort` / `sorted` moved out of `evalBuiltin` into `sortByProc` (13), so a builtin call no longer allocates a closure environment. Tests n542-n543. Not built by the author.""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.7 status board: P5",
"""| P4 | `perf-4-slim-execsig` | dropped at gate H (rev 135) |""",
"""| P5 | `perf-5-builtin-env` | patch delivered (rev 136); not built or run by the author | n542-n543 | benches `math_loop`, `call_user` |
| P4 | `perf-4-slim-execsig` | dropped at gate H (rev 135) |""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.9 notes of P5",
"""A future look starts from these two, with `src/13_vm_builtins.nim`.""",
"""A future look starts from these two, with `src/13_vm_builtins.nim`.
* **P5 (rev 136).** Cause of the first one, seen in 13: the only closure of `evalBuiltin` (compare proc of `sort`) captured the parameter `vm`. Fixed by `sortByProc`. It takes n542-n543 from the numbers of the dropped P3. Compare `math_loop` with the P2 binary; `call_user` should not change if it calls no builtin. The `Table[string, ModuleInfo]` symbol is still open: 13 and 14 do not use such a table, so it may be identical-code folding of another `Table[string, ref]` lookup (NOT checked).""")

p.run()
