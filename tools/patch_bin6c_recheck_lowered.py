#!/usr/bin/env python3
"""
Fix: a second check of a node that the checker had rewritten raised an error (`s[int(x shr 1)] += 1`, x: int8).
Base: 988d8f5 (branch dev-byte_uint8) + bin-6a, bin-6b, docs-bin6-confirm. Rebuild after applying.
Run from the repository root:  python3 tools/patch_bin6c_recheck_lowered.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-6c-recheck-lowered", title="do not check lowered nodes twice", requires=["docs-bin6-confirm"])

T = "src/04_types_ast.nim"
C = "src/10_typechecker_expr.nim"
A = "ARCHITECTURE.md"

p.edit(T, "Expr.lowered",
"""    wrapUns: bool               # integer wraps only: the type is unsigned
""",
"""    wrapUns: bool               # integer wraps only: the type is unsigned
    # INVARIANT: set by the checker (10) on a node it rewrote into a form that must not be checked again (a synthesized literal or a call
    # of an internal builtin); `typ` is final. A compound assignment checks its target more than once.
    lowered: bool
""")

p.edit(C, "early return",
"""proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
""",
"""proc checkExpr(tc: TypeChecker, e: Expr): NType =
  if e.lowered: return e.typ
  case e.kind
  of ekInt: e.typ = tInt
""")

p.edit(C, "timeNeg",
"""                   callArgs: @[e.unExpr], typ: timeNegT)[]
        return e.typ
""",
"""                   callArgs: @[e.unExpr], typ: timeNegT)[]
        e.lowered = true
        return e.typ
""")

p.edit(C, "u64div / u64mod",
"""                   callArgs: @[e.binLeft, e.binRight], typ: lt)[]
        return e.typ
""",
"""                   callArgs: @[e.binLeft, e.binRight], typ: lt)[]
        e.lowered = true
        return e.typ
""")

p.edit(C, "signed shr mask",
"""      e.fastOp = (if e.binOp == "shl": fboShlInt elif e.binOp == "shr": fboShrInt else: fboAshrInt)
      e.typ = tInt
      wrapSized(e, lt)
      return e.typ
""",
"""      e.fastOp = (if e.binOp == "shl": fboShlInt elif e.binOp == "shr": fboShrInt else: fboAshrInt)
      e.typ = tInt
      wrapSized(e, lt)
      e.lowered = true          # the mask literal of a signed `shr` would be out of range on a second check
      return e.typ
""")

p.edit(C, "uint64 comparison",
"""        else: fboGeInt
      e.typ = tBool
      return e.typ
""",
"""        else: fboGeInt
      e.typ = tBool
      e.lowered = true
      return e.typ
""")

p.edit(C, "time operators",
"""      else: e[] = timeCall[]
      return e.typ
""",
"""      else: e[] = timeCall[]
      e.lowered = true
      return e.typ
""")

p.edit(C, "uint64 '/'",
"""        if isU64(rt): e.binRight = u64ToFloatNode(e.binRight)
        e.fastOp = fboDivFloat; e.typ = tFloat
""",
"""        if isU64(rt): e.binRight = u64ToFloatNode(e.binRight)
        e.fastOp = fboDivFloat; e.typ = tFloat
        if isU64(lt) or isU64(rt): e.lowered = true
""")

p.new_file("tests/new/n431_recheck_lowered.nash", "rewritten nodes inside a compound assignment target",
"""# a compound assignment checks its target again; nodes the checker rewrote must survive that
import times
var s: seq[int] = @[0, 0, 0, 0]
var x: int8 = 2
s[int(x shr 1)] += 1
var neg: int8 = -1
s[int(neg shr 6)] += 10
let a: uint64 = 5
let b: uint64 = 18446744073709551615'u64
s[(if a < b: 1 else: 0)] += 100
s[(if a > b: 1 else: 0)] += 1000
s[(if a <= b: 1 else: 0)] += 1
s[(if a >= b: 1 else: 0)] += 1
s[int(a div 2)] += 5
s[int(a mod 2)] += 7
s[int(b / b)] += 2
let t = now()
s[(if t <= t: 1 else: 0)] += 20
s[(if t != t: 1 else: 0)] += 30
echo $s[0] & " " & $s[1] & " " & $s[2] & " " & $s[3]
""")
p.new_file("tests/new/n431_recheck_lowered.expected", "expected output", "1031 131 5 10\n")

# ---- ARCHITECTURE.md ----
p.edit(A, "revision", "**Revision 101** (2026-12-10)", "**Revision 102** (2026-12-10)")
p.edit(A, "history",
"benchmark recorded in 21.8.4. No source change.\n",
"benchmark recorded in 21.8.4. No source change.\n"
"rev 102 = `bin-6c-recheck-lowered` (NOT yet run by the maintainer): `Expr.lowered` (04) stops checkExpr (10) from checking a rewritten "
"node twice; fixes `s[int(x shr 1)] += 1` with `x: int8` (TypeError, confirmed by the maintainer) and the same pattern for uint64 "
"`<` `<=` `>` `>=` `div` `mod` `/` and the time operators (found by reading); test n431.\n")
p.edit(A, "test index",
"* n430 (21.8 round B, rev 99):",
"* n431 (rev 102): the checker's rewritten nodes (signed `shr`, uint64 comparisons / `div` / `mod` / `/`, time operators) inside the "
"target of a compound assignment.\n"
"* n430 (21.8 round B, rev 99):")
p.edit(A, "round B note",
"Seen while reading, NOT fixed and not verified by running: a compound assignment checks its target twice, and a second check of a signed "
"`shr` mask or of a rewritten uint64 comparison inside the target (`s[int(x shr 1)] += 1` with `x: int8`) looks as if it raises a "
"TypeError for an out-of-range literal.",
"A compound assignment checks its target more than once: a checker rewrite that adds a literal or calls an internal builtin must set "
"`Expr.lowered` (rev 102).")

p.run()
