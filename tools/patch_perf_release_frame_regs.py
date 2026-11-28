#!/usr/bin/env python3
"""
Release the register frame when a call ends (fixes the "memory is never returned" retention).

Cause: callProc / callProcVals / runIterator only moved `vm.sp` back. The slots `vm.regs[fp ..< fp+localCount]`
kept their values, so a local `seq`/object/string of a finished call stayed reachable from `vm.regs`
(a root) until some later call reused exactly those slots.

Fix: clear the managed slots (kind >= vkStr) of the frame when the call ends (also on exceptions).
Base: sources of code.txt as uploaded (no tools/pack.py hash header present).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-release-frame-regs",
          title="release the register frame of a finished call (retention fix)",
          requires=[])

# ---------------------------------------------------------------- code
p.edit("src/12_vm_core.nim", "releaseFrame helper (before the stack-depth note)",
r"""# NOTE(design): Nash calls recurse on the native Nim stack (callProc -> execStmt -> evalExpr -> callProc), so
""",
r"""# INVARIANT: a frame's register slots are released when its call ends. Otherwise the values of a finished call
# (seqs, objects, strings) stay reachable from vm.regs until a later call happens to reuse the same slots.
proc releaseFrame(vm: VM, fp, count: int) {.inline.} =
  for i in fp ..< fp + count:
    if vm.regs[i].kind >= vkStr:
      vm.regs[i] = Val(kind: vkVoid)

# NOTE(design): Nash calls recurse on the native Nim stack (callProc -> execStmt -> evalExpr -> callProc), so
""")

p.edit("src/12_vm_core.nim", "callProc: release the frame after the write-back values were read",
r"""    discard vm.frames.pop()
    vm.sp = newFp
    for j in 0 ..< wbIdx.len:
""",
r"""    discard vm.frames.pop()
    vm.sp = newFp
    vm.releaseFrame(newFp, fn.localCount)
    for j in 0 ..< wbIdx.len:
""")

p.edit("src/12_vm_core.nim", "callProcVals: release the frame",
r"""  finally:
    discard vm.frames.pop()
    vm.sp = newFp
""",
r"""  finally:
    discard vm.frames.pop()
    vm.sp = newFp
    vm.releaseFrame(newFp, fn.localCount)
""")

p.edit("src/15_vm_exec.nim", "runIterator: release the iterator frame",
r"""    outSig = vm.yieldStack.pop().outSig
    discard vm.frames.pop()
    vm.sp = newFp
""",
r"""    outSig = vm.yieldStack.pop().outSig
    discard vm.frames.pop()
    vm.sp = newFp
    vm.releaseFrame(newFp, fn.localCount)
""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n92_frame_release.nash", "calls still return correct values after frames are released",
r"""proc fact(n: int): int =
  if n <= 1:
    return 1
  return n * fact(n - 1)

proc bump(x: var int, by: int) =
  x += by

proc label(i: int): string =
  var s = "item"
  var xs = @[i, i + 1]
  s = s & $xs[1]
  return s

proc boom(n: int): int =
  var big = @[1, 2, 3]
  if n > 2:
    raise "too big"
  return big[n]

proc fill() =
  var a = @[1, 2, 3]
  var s = "hello"
  echo a.len
  echo s

proc fresh() =
  var a: seq[int]
  var s: string
  echo a.len
  echo s.len

proc mk(n: int): seq[int] =
  var r: seq[int] = @[]
  for i in 0 ..< n:
    r.add(i)
  return r

proc grab(): string =
  var parts = @["x", "y"]
  var s = ""
  for p in parts:
    s = s & p
  return s

proc sq(n: int): seq[int] =
  result = @[n, n * n]

iterator countTo(n: int): int =
  var i = 1
  while i <= n:
    yield i
    i += 1

var total = 0
bump(total, 5)
bump(total, 7)
echo total
echo fact(5)
echo label(3)
echo boom(1)
try:
  echo boom(5)
except e:
  echo "caught: " & e
echo boom(0)
echo label(9)
var acc = 0
for v in countTo(4):
  acc += v
echo acc
fill()
fresh()
echo mk(4)
echo grab()
echo sq(3)
""")

p.new_file("tests/new/n92_frame_release.expected", "expected output of n92 (hand computed)",
"""12
120
item4
2
caught: too big
1
item10
10
3
hello
0
0
@[0, 1, 2, 3]
xy
@[3, 9]
""")

# ---------------------------------------------------------------- docs (R8)
p.edit("ARCHITECTURE.md", "revision number",
r"""**Revision 9** (2026-11-28). History:""",
r"""**Revision 10** (2026-11-28). History:""")

p.edit("ARCHITECTURE.md", "history entry",
r"""test index. If you were given an older revision""",
r"""test index;
rev 10 = performance round: frame release, compact object fields, UFCS argument cache, live seq loops, callProc frame-first arguments (5, 7, 10, 15, 17). If you were given an older revision""")

p.edit("ARCHITECTURE.md", "invariant 13: frames are released",
r"""   VM never sees named arguments except for object construction.
""",
r"""   VM never sees named arguments except for object construction.
13. A finished call releases its register frame (`releaseFrame`, 12): `callProc`, `callProcVals` and `runIterator` clear the
   managed slots of their frame when they end (also on exceptions). Any new way to run a body in a fresh frame must do the same,
   otherwise the values of the finished call stay reachable from `vm.regs` and the memory is never freed.
""")

p.edit("ARCHITECTURE.md", "known performance costs (not done)",
r"""Planned order (language side): untyped lambdas,""",
r"""Known performance costs (found by reading the code, NOT profiled; profile before changing them): every read of a `string` variable
copies the buffer (`Val` holds a Nim `string`, string literals are copied on each evaluation); `return <local>` deep-copies the value
(`cloneFor`); `execStmt` returns an `ExecSig` (about 48 bytes, with a `string` and a `Val`) for every statement; builtins are dispatched
by `case name` at run time; `captureActiveFrames` copies the slots of every active frame when a closure is created; a local declared
inside a block keeps its slot until the proc ends (only the end of a call releases it, section 10 item 13); object fields are found by
NAME (linear `FieldMap` lookup), a typechecker-assigned slot index would remove the lookup but has to cope with case objects,
inheritance and the optional `msg` of exceptions.

Planned order (language side): untyped lambdas,""")

p.edit("ARCHITECTURE.md", "decision log row",
r"""VM unchanged; overload resolution stays the single choke point |
""",
r"""VM unchanged; overload resolution stays the single choke point |
| A call releases its register frame when it ends (`releaseFrame`) | values of finished calls stayed reachable from `vm.regs`, so memory was never returned |
""")

p.edit("ARCHITECTURE.md", "test index",
r"""  n91 are error tests).""",
r"""  n91 are error tests), n92 frame release.""")

p.run()
