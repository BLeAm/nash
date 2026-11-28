#!/usr/bin/env python3
"""
callProc: no temporary argument list per call.

Before: every argument was evaluated into a freshly allocated `argVals` seq (BEFORE the frame existed, so that nested
calls inside the arguments could not overwrite the frame being built), then copied into the frame.
Now: the callee frame is reserved first (`vm.sp = needed`) and each argument is stored straight into it. A nested call
inside a later argument builds its frame at the new `vm.sp`, i.e. above the reserved frame, so nothing is overwritten.
The frame is pushed on `vm.frames` only when the body starts (closures created inside arguments must not capture it).

Error path: an exception while evaluating an argument now has to undo the reservation: the finally block restores `vm.sp`,
releases the slots and does NOT pop a frame / write back `var` parameters unless the frame was pushed.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-callproc-frame-args",
          title="callProc: evaluate arguments straight into the reserved callee frame",
          requires=["perf-seq-loop-live"])

p.edit("src/12_vm_core.nim", "callProc: frame-first argument evaluation",
r"""  # Evaluate every argument BEFORE the new frame exists: nested calls inside the
  # arguments must not overwrite registers of the frame being built.
  var argVals = newSeqOfCap[Val](fn.params.len)
  for i in 0 ..< fn.params.len:
    let p = fn.params[i]
    if i < argExprs.len:
      let argVal = vm.evalExpr(callerFp, callerClosure, argExprs[i])
      argVals.add(argVal)      # non-var parameters are immutable, so sharing is safe
    else:
      if p.defaultExpr.isNil:
        rfail("Missing argument " & $(i + 1) & " in call", line)
      argVals.add(cloneValueSemantics(vm.evalExpr(callerFp, callerClosure, p.defaultExpr)))

  let newFp = vm.sp
  let needed = newFp + fn.localCount
  if vm.regs.len < needed:
    vm.regs.setLen(max(needed + 1024, vm.regs.len * 2))

  if fn.resultSlot >= 0:
    vm.regs[newFp + fn.resultSlot] = defaultVal(fn.retType)

  let paramOffset = if fn.resultSlot >= 0: 1 else: 0
  var writeBacks: seq[tuple[paramSlot: int, targetExpr: Expr, orig: Val]]
  for i in 0 ..< fn.params.len:
    vm.regs[newFp + paramOffset + i] = argVals[i]
    if fn.params[i].isVar and i < argExprs.len:
      writeBacks.add((paramOffset + i, argExprs[i], argVals[i]))

  vm.sp = needed
  vm.frames.add(ActiveFrame(procId: fn.procId, fp: newFp, localCount: fn.localCount))
  try:
""",
r"""  let newFp = vm.sp
  let needed = newFp + fn.localCount
  if vm.regs.len < needed:
    vm.regs.setLen(max(needed + 1024, vm.regs.len * 2))
  let paramOffset = if fn.resultSlot >= 0: 1 else: 0
  var writeBacks: seq[tuple[paramSlot: int, targetExpr: Expr, orig: Val]]
  var framePushed = false
  # INVARIANT: the callee frame is reserved BEFORE the arguments are evaluated and every argument is stored straight
  # into it. A nested call inside an argument builds its frame at the new vm.sp (above `needed`), so it cannot overwrite
  # this frame. The frame goes on vm.frames only when the body starts.
  vm.sp = needed
  try:
    for i in 0 ..< fn.params.len:
      let p = fn.params[i]
      var argVal: Val
      if i < argExprs.len:
        argVal = vm.evalExpr(callerFp, callerClosure, argExprs[i])   # non-var parameters are immutable, so sharing is safe
      else:
        if p.defaultExpr.isNil:
          rfail("Missing argument " & $(i + 1) & " in call", line)
        argVal = cloneValueSemantics(vm.evalExpr(callerFp, callerClosure, p.defaultExpr))
      vm.regs[newFp + paramOffset + i] = argVal
      if p.isVar and i < argExprs.len:
        writeBacks.add((paramOffset + i, argExprs[i], argVal))
    if fn.resultSlot >= 0:
      vm.regs[newFp + fn.resultSlot] = defaultVal(fn.retType)
    vm.frames.add(ActiveFrame(procId: fn.procId, fp: newFp, localCount: fn.localCount))
    framePushed = true
""")

p.edit("src/12_vm_core.nim", "callProc: finally handles an unpushed frame",
r"""  finally:
    var wbIdx: seq[int]
    var wbVals: seq[Val]
    for wi in 0 ..< writeBacks.len:
      let curVal = vm.regs[newFp + writeBacks[wi].paramSlot]
      if not sameInstance(curVal, writeBacks[wi].orig):
        wbIdx.add(wi)
        wbVals.add(curVal)
    discard vm.frames.pop()
    vm.sp = newFp
    vm.releaseFrame(newFp, fn.localCount)
""",
r"""  finally:
    var wbIdx: seq[int]
    var wbVals: seq[Val]
    if framePushed:
      for wi in 0 ..< writeBacks.len:
        let curVal = vm.regs[newFp + writeBacks[wi].paramSlot]
        if not sameInstance(curVal, writeBacks[wi].orig):
          wbIdx.add(wi)
          wbVals.add(curVal)
      discard vm.frames.pop()
    vm.sp = newFp
    vm.releaseFrame(newFp, fn.localCount)
""")

p.new_file("tests/new/n96_call_args_nested.nash", "nested calls in arguments, defaults, var params, recursion, error in an argument",
r"""proc idn(x: int): int = x

proc add3(a: int, b: int, c: int = 100): int =
  return a * 10000 + b * 100 + c

proc bumpq(x: var int): int =
  x += 1
  return x

proc fib(n: int): int =
  if n < 2:
    return n
  return fib(n - 1) + fib(n - 2)

proc risky(n: int): int =
  if n > 1:
    raise "bad arg"
  return n

echo add3(idn(1), add3(idn(0), idn(0), idn(0)), idn(3))
echo add3(idn(2), idn(3))
var q = 1
echo add3(bumpq(q), bumpq(q), bumpq(q))
echo q
echo fib(10)
try:
  echo add3(idn(1), risky(5), idn(2))
except e:
  echo "caught: " & e
echo add3(idn(4), idn(5), idn(6))
echo fib(7)
""")

p.new_file("tests/new/n96_call_args_nested.expected", "expected output of n96 (hand computed)",
"""10003
20400
20304
4
55
caught: bad arg
40506
13
""")

p.edit("ARCHITECTURE.md", "section 7: callProc description",
r"""evaluates arguments in the caller frame, allocates the callee frame at `vm.sp`, binds
  parameters, runs the body, writes back `var` parameters.""",
r"""reserves the callee frame at `vm.sp` first, then evaluates each argument in the caller
  frame straight into it (a nested call inside an argument builds its frame above the reserved one, so no temporary argument list is
  needed), runs the body, writes back `var` parameters.""")

p.edit("ARCHITECTURE.md", "decision log row",
r"""Nim forbids changing a seq while iterating it |
""",
r"""Nim forbids changing a seq while iterating it |
| `callProc` reserves the callee frame before evaluating the arguments and stores them straight into it | a nested call in an argument then builds its frame above it; removes the per-call `argVals` allocation |
""")

p.edit("ARCHITECTURE.md", "test index",
r"""n95 seq loops.""",
r"""n95 seq loops, n96 nested call arguments.""")

p.run()
