#!/usr/bin/env python3
"""
perf-vm-4-typed-eval (roadmap 27, round R4): evalInt / evalBool for checked int and bool expressions.
Base: branch perf-vm, 5be7990 (rev 187). No behaviour change.
    python3 tools/patch_perf_vm_4.py --dry-run
    python3 tools/patch_perf_vm_4.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-vm-4-typed-eval", title="typed int/bool evaluation without temporary Vals")

F14 = "src/14_vm_eval.nim"
F15 = "src/15_vm_exec.nim"

# ---- 14: the typed evaluators, defined before evalExpr ----
p.edit(F14, "add evalInt / evalBool",
"""proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
  of ekInt: Val(kind: vkInt, vInt: e.intVal)
""",
"""# The operators whose result is a plain int (vUns = false) and whose operands are read as `.vInt`.
# CONTRACT(14->14,15): `evalInt` handles every member itself; evalExpr delegates these to it, so it must never fall back to
# evalExpr for one of them (endless recursion).
const intFastOps = {fboAddInt, fboSubInt, fboMulInt, fboDivInt, fboModInt, fboAndInt, fboOrInt, fboXorInt,
                    fboShlInt, fboShrInt, fboAshrInt}

proc isPlainIntOp(e: Expr): bool {.inline.} =
  e.kind == ekBinary and e.wrapBits == 0 and e.fastOp in intFastOps

# `evalExpr(e).vInt` for an int expression, without building a temporary Val on the common paths (27, R4).
proc evalInt(vm: VM, fp: int, curClosure: ProcRef, e: Expr): int =
  case e.kind
  of ekInt: return e.intVal
  of ekIdent:
    case e.vaKind
    of vaLocal: return vm.regs[fp + e.vaSlot].vInt
    of vaGlobal: return vm.globals[e.vaSlot].vInt
    else: discard
  of ekBinary:
    if isPlainIntOp(e):
      let l = vm.evalInt(fp, curClosure, e.binLeft)
      let r = vm.evalInt(fp, curClosure, e.binRight)
      case e.fastOp
      of fboAddInt: return l + r
      of fboSubInt: return l - r
      of fboMulInt: return l * r
      of fboDivInt:
        if r == 0: rfail("Integer division by zero", e.line, "DivByZeroDefect")
        return l div r
      of fboModInt:
        if r == 0: rfail("Modulo by zero", e.line, "DivByZeroDefect")
        return l mod r
      of fboAndInt: return l and r
      of fboOrInt: return l or r
      of fboXorInt: return l xor r
      of fboShlInt: return nashShl(l, r, e.line)
      of fboShrInt: return nashShr(l, r, e.line)
      of fboAshrInt: return nashAshr(l, r, e.line)
      else: discard
  else: discard
  vm.evalExpr(fp, curClosure, e).vInt

# `evalExpr(e).vBool` for a bool expression. CONTRACT(14->14): as above, for the six int comparisons.
proc evalBool(vm: VM, fp: int, curClosure: ProcRef, e: Expr): bool =
  case e.kind
  of ekBool: return e.boolVal
  of ekIdent:
    case e.vaKind
    of vaLocal: return vm.regs[fp + e.vaSlot].vBool
    of vaGlobal: return vm.globals[e.vaSlot].vBool
    else: discard
  of ekBinary:
    if e.wrapBits == 0:
      case e.fastOp
      of fboEqInt, fboNeInt, fboLtInt, fboLeInt, fboGtInt, fboGeInt:
        let l = vm.evalInt(fp, curClosure, e.binLeft)
        let r = vm.evalInt(fp, curClosure, e.binRight)
        case e.fastOp
        of fboEqInt: return l == r
        of fboNeInt: return l != r
        of fboLtInt: return l < r
        of fboLeInt: return l <= r
        of fboGtInt: return l > r
        else: return l >= r
      of fboAnd: return vm.evalBool(fp, curClosure, e.binLeft) and vm.evalBool(fp, curClosure, e.binRight)
      of fboOr: return vm.evalBool(fp, curClosure, e.binLeft) or vm.evalBool(fp, curClosure, e.binRight)
      else: discard
  else: discard
  vm.evalExpr(fp, curClosure, e).vBool

proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
  of ekInt: Val(kind: vkInt, vInt: e.intVal)
""")

p.edit(F14, "if-expression condition",
"""    if vm.evalExpr(fp, curClosure, e.ifeCond).vBool: vm.evalExpr(fp, curClosure, e.ifeThen)
""",
"""    if vm.evalBool(fp, curClosure, e.ifeCond): vm.evalExpr(fp, curClosure, e.ifeThen)
""")

# int arithmetic in evalExpr -> evalInt
p.edit(F14, "int arithmetic delegates to evalInt",
"""    of fboAddInt:
      return Val(kind: vkInt, vInt: vm.evalExpr(fp, curClosure, e.binLeft).vInt + vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboSubInt:
      return Val(kind: vkInt, vInt: vm.evalExpr(fp, curClosure, e.binLeft).vInt - vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboMulInt:
      return Val(kind: vkInt, vInt: vm.evalExpr(fp, curClosure, e.binLeft).vInt * vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboDivInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      if r == 0: rfail("Integer division by zero", e.line, "DivByZeroDefect")
      return Val(kind: vkInt, vInt: l div r)
    of fboModInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      if r == 0: rfail("Modulo by zero", e.line, "DivByZeroDefect")
      return Val(kind: vkInt, vInt: l mod r)
""",
"""    of fboAddInt, fboSubInt, fboMulInt, fboDivInt, fboModInt, fboAndInt, fboOrInt, fboXorInt,
       fboShlInt, fboShrInt, fboAshrInt:
      return Val(kind: vkInt, vInt: vm.evalInt(fp, curClosure, e))
""")

p.edit(F14, "int comparisons delegate to evalBool",
"""    of fboEqInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt == vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboNeInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt != vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboLtInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt < vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboLeInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt <= vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboGtInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt > vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboGeInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt >= vm.evalExpr(fp, curClosure, e.binRight).vInt)
""",
"""    of fboEqInt, fboNeInt, fboLtInt, fboLeInt, fboGtInt, fboGeInt:
      return Val(kind: vkBool, vBool: vm.evalBool(fp, curClosure, e))
""")

# the separate int bit-operator branches are now covered by the delegating branch above
p.edit(F14, "remove the old and / or / xor int branches",
"""    of fboAndInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: l and r)
    of fboOrInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: l or r)
    of fboXorInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: l xor r)
""",
"")

p.edit(F14, "remove the old shift branches",
"""    of fboShlInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: nashShl(l, r, e.line))
    of fboShrInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: nashShr(l, r, e.line))
    of fboAshrInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: nashAshr(l, r, e.line))
""",
"")

# ---- 15: statements ----
p.edit(F15, "add tryAssignInt",
"""proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
  case s.kind
""",
"""# `x = <int op>`, `x += <int>`, `x -= <int>` on an int local / global: the slot is updated in place (27, R4).
# INVARIANT: returns false only BEFORE anything is evaluated, so the general path never evaluates twice.
proc tryAssignInt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): bool =
  let target = s.asgnTarget
  if target.kind != ekIdent or target.vaKind notin {vaLocal, vaGlobal}: return false
  let rhs = s.asgnVal
  if rhs.typ.isNil or rhs.typ.kind != tkInt: return false
  var op = 0
  if s.asgnOp == "=":
    if not isPlainIntOp(rhs): return false
  elif s.asgnOp == "+=": op = 1
  elif s.asgnOp == "-=": op = 2
  else: return false
  let isLocal = target.vaKind == vaLocal
  let kind = if isLocal: vm.regs[fp + target.vaSlot].kind else: vm.globals[target.vaSlot].kind
  if kind != vkInt: return false
  let n = vm.evalInt(fp, curClosure, rhs)
  # the address is taken AFTER the evaluation: a call in `rhs` may grow `vm.regs`
  let p = if isLocal: addr vm.regs[fp + target.vaSlot] else: addr vm.globals[target.vaSlot]
  case op
  of 1: p[].vInt += n
  of 2: p[].vInt -= n
  else:
    p[].vInt = n
    p[].vUns = false
  true

proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
  case s.kind
""")

p.edit(F15, "assignment fast path",
"""  of skAssign:
    var rhs = vm.callUfcsOrExpr(fp, curClosure, s.asgnVal)
""",
"""  of skAssign:
    if vm.tryAssignInt(fp, curClosure, s): return
    var rhs = vm.callUfcsOrExpr(fp, curClosure, s.asgnVal)
""")

p.edit(F15, "if condition",
"""      if vm.callUfcsOrExpr(fp, curClosure, s.ifBranches[bi].cond).vBool:
""",
"""      if vm.evalBool(fp, curClosure, s.ifBranches[bi].cond):
""")

p.edit(F15, "while condition",
"""    while vm.callUfcsOrExpr(fp, curClosure, s.whileCond).vBool:
""",
"""    while vm.evalBool(fp, curClosure, s.whileCond):
""")

p.edit(F15, "countup / countdown bounds",
"""      let a0 = vm.callUfcsOrExpr(fp, curClosure, ca[0]).vInt
      let b0 = vm.callUfcsOrExpr(fp, curClosure, ca[1]).vInt
      let step = if ca.len == 3: vm.callUfcsOrExpr(fp, curClosure, ca[2]).vInt else: 1
""",
"""      let a0 = vm.evalInt(fp, curClosure, ca[0])
      let b0 = vm.evalInt(fp, curClosure, ca[1])
      let step = if ca.len == 3: vm.evalInt(fp, curClosure, ca[2]) else: 1
""")

p.edit(F15, "range bounds",
"""      let lo = vm.callUfcsOrExpr(fp, curClosure, s.forIter.binLeft).vInt
      let rawHi = vm.callUfcsOrExpr(fp, curClosure, s.forIter.binRight).vInt
""",
"""      let lo = vm.evalInt(fp, curClosure, s.forIter.binLeft)
      let rawHi = vm.evalInt(fp, curClosure, s.forIter.binRight)
""")

# ---- docs ----
p.edit("ARCHITECTURE.md", "revision 188",
"**Revision 187** (2026-12-23).",
"**Revision 188** (2026-12-23).")

p.edit("docs/HISTORY.md", "history entry",
"""- **Rev 187** (2026-12-23) `docs-perf-vm-r0-close` (docs only): `perf` results (27.10); R0 and R1 closed; next round R4.
""",
"""- **Rev 187** (2026-12-23) `docs-perf-vm-r0-close` (docs only): `perf` results (27.10); R0 and R1 closed; next round R4.
- **Rev 188** (2026-12-23) `perf-vm-4-typed-eval` (base `5be7990`, NOT yet run by the maintainer): `evalInt` / `evalBool` (14) and
  `tryAssignInt` (15); conditions, range bounds, int operators and int assignments build no temporary `Val`. Tests n710-n712.
""")

p.edit("docs/roadmaps/27-perf-vm.md", "status board",
"""| R4 | next | chosen from 27.10 |
""",
"""| R4 | delivered, not measured | `perf-vm-4-typed-eval`; keep or revert by rule 3 of 27.4 |
""")

p.edit("docs/STATUS.md", "work board",
"""R0, R1 closed (rev 187); next R4 |""",
"""R0, R1 closed (rev 187); R4 delivered (rev 188), waiting for tests and bench |""")

# ---- tests: hand-computed, and they must pass on the OLD binary too ----
p.new_file("tests/new/n710_typed_eval_ops.nash", "int operators, conditions and assignments",
'''var total = 0
var i = 0
while i < 10:
  if i mod 3 == 0 and i > 2:
    total += i * 2
  elif i == 1 or i == 2:
    total -= 1
  else:
    total = total + 1
  i += 1
echo total
proc work(n: int): int =
  var acc = 0
  var k = 0
  while k < n:
    acc = (acc + k * k) mod 1000
    k += 1
  result = acc
echo work(20)
var s = 0
for a in 2 * 1 ..< 3 + 2:
  s += a
for b in 1 .. 2 + 1:
  s = s * 10 + b
echo s
var bits = 1
bits = bits shl 4
bits = bits or 3
bits = bits xor 1
bits = bits and 30
echo bits
echo 17 div 5 - 17 mod 5
''')
p.new_file("tests/new/n710_typed_eval_ops.expected", "expected output",
"""39
470
9123
18
1
""")

p.new_file("tests/new/n711_typed_eval_order.nash", "evaluation order and short circuit",
'''var g = 1
proc bump(): int =
  g = g * 10
  result = g
var x = 0
x = g + bump()
echo x
x += bump()
echo x
x = bump() - g
echo x
var calls = 0
proc yes(): bool =
  calls += 1
  result = true
if 1 > 2 and yes():
  echo "no"
if 1 < 2 or yes():
  echo "short"
echo calls
''')
p.new_file("tests/new/n711_typed_eval_order.expected", "expected output",
"""11
111
0
short
0
""")

p.new_file("tests/new/n712_typed_eval_divzero.nash", "division by zero still reported",
'''# expect-error: Integer division by zero
var d = 0
var q = 0
q = 10 div d
echo q
''')

p.run()
