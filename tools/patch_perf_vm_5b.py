#!/usr/bin/env python3
"""
perf-vm-5b-callee (roadmap 27, round R5, part 2): call a global proc without copying its Val.
Base: branch perf-vm with perf-vm-5a-calls applied. No behaviour change intended. NOT compiled by the author.
    python3 tools/patch_perf_vm_5b.py --dry-run
    python3 tools/patch_perf_vm_5b.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-vm-5b-callee", title="call a global proc without copying its Val",
          requires=["perf-vm-5a-calls"])

p.edit("src/14_vm_eval.nim", "take only the ProcRef of a global callee",
"""    let fnVal = vm.evalExpr(fp, curClosure, e.callTarget)
    vm.callProc(fp, curClosure, fnVal.vProc, e.callArgs, e.line)

# UFCS entry point""",
"""    # (27, R5) a proc named by a global: take the ProcRef alone, not a copy of the whole Val. `callee` keeps the proc
    # alive even if the global is reassigned during the call.
    if e.callTarget.kind == ekIdent and e.callTarget.vaKind == vaGlobal:
      let callee = vm.globals[e.callTarget.vaSlot].vProc
      return vm.callProc(fp, curClosure, callee, e.callArgs, e.line)

    let fnVal = vm.evalExpr(fp, curClosure, e.callTarget)
    vm.callProc(fp, curClosure, fnVal.vProc, e.callArgs, e.line)

# UFCS entry point""")

p.new_file("tests/new/n715_call_callee.nash", "calls through globals",
'''var f = (x: int) => x + 1
echo f(2)
f = (x: int) => x * 10
echo f(2)
proc down(n: int): int =
  if n == 0:
    return 0
  return down(n - 1) + 2
echo down(50)
var total = 0
for i in 0 ..< 100:
  total += f(i)
echo total
''')
p.new_file("tests/new/n715_call_callee.expected", "expected output",
"""3
20
100
49500
""")

if __name__ == "__main__":
    p.run()
