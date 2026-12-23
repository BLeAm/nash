#!/usr/bin/env python3
"""
perf-vm-5a-calls (roadmap 27, round R5, part 1 of R5: file 12 only): fewer temporary Vals in callProc.
Base: branch perf-vm with perf-vm-4-typed-eval applied. No behaviour change intended. NOT compiled by the author.
    python3 tools/patch_perf_vm_5a.py --dry-run
    python3 tools/patch_perf_vm_5a.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-vm-5a-calls", title="cheaper user calls: arguments and int return",
          requires=["perf-vm-4-typed-eval"])

F12 = "src/12_vm_core.nim"

p.edit(F12, "forward-declare evalInt",
"""proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig
""",
"""proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig
proc evalInt(vm: VM, fp: int, curClosure: ProcRef, e: Expr): int      # 14 (27, R4)
""")

p.edit(F12, "store simple arguments straight into the slot",
"""      var argVal: Val
      if i < argExprs.len:
""",
"""      # Fast paths (27, R5): no temporary Val. They must store what `evalExpr` would return: an int literal, a plain
      # int `+ - *`, or a copy of a local that holds no ref.
      if i < argExprs.len and not fn.params[i].isVar:
        let a = argExprs[i]
        if a.kind == ekInt or (a.kind == ekBinary and a.wrapBits == 0 and a.fastOp in {fboAddInt, fboSubInt, fboMulInt}):
          let n = vm.evalInt(callerFp, callerClosure, a)   # first: a nested call may grow vm.regs
          vm.regs[newFp + paramOffset + i] = Val(kind: vkInt, vInt: n)
          continue
        if a.kind == ekIdent and a.vaKind == vaLocal and vm.regs[callerFp + a.vaSlot].kind < vkStr:
          vm.regs[newFp + paramOffset + i] = vm.regs[callerFp + a.vaSlot]
          continue
      var argVal: Val
      if i < argExprs.len:
""")

p.edit(F12, "return a plain int op without going through ExecSig",
"""    for st in fn.body:
      let sig = vm.execStmt(newFp, fn, st)
      if sig.kind == sigReturn:
        if sig.hasRetVal:
""",
"""    for st in fn.body:
      # (27, R5) `return a + b` directly in the body. Other expressions keep the execStmt path.
      if st.kind == skReturn and not st.retIsYield and not st.retExpr.isNil:
        let e = st.retExpr
        if e.kind == ekBinary and e.wrapBits == 0 and e.fastOp in {fboAddInt, fboSubInt, fboMulInt}:
          let n = vm.evalInt(newFp, fn, e)
          result = Val(kind: vkInt, vInt: n)
          return
      let sig = vm.execStmt(newFp, fn, st)
      if sig.kind == sigReturn:
        if sig.hasRetVal:
""")

p.new_file("tests/new/n713_call_args.nash", "argument kinds",
'''proc show(a: int, b: int, c: int): int =
  result = a * 100 + b * 10 + c
var g = 3
proc run() =
  var x = 4
  echo show(1, x, g)
  echo show(x + 1, x * 2 - 3, 9 - x)
  echo show(show(0, 0, 1), 2, x - 1)
run()
proc twice(v: var int, n: int) =
  v = v * 2 + n
var y = 5
twice(y, y + 1)
echo y
''')
p.new_file("tests/new/n713_call_args.expected", "expected output",
"""143
555
123
16
""")

p.new_file("tests/new/n714_call_return.nash", "return paths",
'''proc pick(n: int): int =
  result = 99
  if n > 0:
    return n + 1
  return n - 1
echo pick(4)
echo pick(0)
proc fib(n: int): int =
  if n < 2:
    return n
  return fib(n - 1) + fib(n - 2)
echo fib(15)
proc mul(a: int, b: int): int =
  return a * b
echo mul(6, 7)
''')
p.new_file("tests/new/n714_call_return.expected", "expected output",
"""5
-1
610
42
""")

if __name__ == "__main__":
    p.run()
