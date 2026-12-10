#!/usr/bin/env python3
"""
21.8 round B, step 2 of 2 (`bin-6-inline-wrap`): sized arithmetic wraps in the AST node, not through a builtin call.
Base: 988d8f5 (branch dev-byte_uint8) + bin-6a-bench-baseline. Rebuild after applying.
Run from the repository root:  python3 tools/patch_bin6b_inline_wrap.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-6-inline-wrap", title="inline wrap of sized arithmetic", requires=["bin-6a-bench-baseline"])

T = "src/04_types_ast.nim"
C = "src/10_typechecker_expr.nim"
V = "src/14_vm_eval.nim"
A = "ARCHITECTURE.md"

# ---- 04: two fields on Expr ----
p.edit(T, "Expr.wrapBits / wrapUns",
"""  Expr = ref object
    line: int
    typ: NType
""",
"""  Expr = ref object
    line: int
    typ: NType
    # 21.8 round B: set by `wrapSized` (10) on an ekUnary / ekBinary node of a sized type, applied by the VM (14).
    wrapBits: int8              # 0 = no wrap; 8, 16, 32 = integer width; 64 = uint64 (flag only); -32 = float32
    wrapUns: bool               # integer wraps only: the type is unsigned
""")

# ---- 10: mark the node instead of building a call ----
p.edit(C, "wrapSized marks the node",
'''# The conversion builtin (09, 13) that wraps a value back into the sized type `t`.
proc sizedConvName(t: NType): string =
  if t.kind == tkFloat: return "float32"
  if t.isUnsigned:
    case t.intBits
    of 8: return "uint8"
    of 16: return "uint16"
    of 32: return "uint32"
    else: return "uint64"
  case t.intBits
  of 8: "int8"
  of 16: "int16"
  else: "int32"

# NOTE(design): arithmetic on a sized type is computed with the ordinary fast op on the 64-bit slot and the node is then wrapped in a call of
# the conversion builtin (`byte(a + b)`), so the result wraps around like Nim's `-d:danger` build and the VM needs no change (R9). The inner
# node keeps the plain `typ` the caller set (tInt / tFloat); `e` becomes the call, typed `t`.
proc wrapSized(e: Expr, t: NType) =
  let inner = Expr()
  inner[] = e[]
  let callee = Expr(line: e.line, kind: ekIdent, identName: sizedConvName(t))
  e[] = Expr(line: e.line, kind: ekCall, callTarget: callee, callArgs: @[inner], typ: t)[]
''',
'''# NOTE(design) (21.8 round B): arithmetic on a sized type is computed on the 64-bit slot and the result is wrapped back into the type, like
# Nim's `-d:danger` build. The node stays ekUnary / ekBinary, typed `t`; `wrapBits` / `wrapUns` tell the VM (`evalWrapped`, 14) how to
# wrap. checkExpr clears `wrapBits` before it checks such a node again.
proc wrapSized(e: Expr, t: NType) =
  e.typ = t
  if t.kind == tkFloat:
    e.wrapBits = -32'i8
    e.wrapUns = false
  else:
    e.wrapBits = int8(t.intBits)
    e.wrapUns = t.isUnsigned
''')

p.edit(C, "reset on re-check (unary)",
"""  of ekUnary:
    let sub = tc.checkExpr(e.unExpr)
""",
"""  of ekUnary:
    e.wrapBits = 0
    let sub = tc.checkExpr(e.unExpr)
""")

p.edit(C, "reset on re-check (binary)",
"""  of ekBinary:
    if e.binOp == "of":
""",
"""  of ekBinary:
    e.wrapBits = 0
    if e.binOp == "of":
""")

# ---- 14: evaluate wrapped nodes ----
p.edit(V, "evalWrapped",
"""proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
""",
'''# 21.8 round B: an ekUnary / ekBinary node of a sized type (`e.wrapBits != 0`, set by `wrapSized`, 10). Only the operators that the
# checker marks are handled here. The result is the same as the conversion builtin (13) of the type applied to the plain operation.
proc evalWrapped(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  var n = 0
  if e.kind == ekUnary:
    let v = vm.evalExpr(fp, curClosure, e.unExpr).vInt
    n = (if e.unOp == "not": not v else: -v)
  else:
    case e.fastOp
    of fboAddFloat, fboSubFloat, fboMulFloat:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vFloat
      let r = vm.evalExpr(fp, curClosure, e.binRight).vFloat
      var f = 0.0
      if e.fastOp == fboAddFloat: f = l + r
      elif e.fastOp == fboSubFloat: f = l - r
      else: f = l * r
      return Val(kind: vkFloat, vFloat: float(float32(f)))
    of fboDivFloat:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      let rv = vm.evalExpr(fp, curClosure, e.binRight)
      let lf = if lv.kind == vkInt: float(lv.vInt) else: lv.vFloat
      let rf = if rv.kind == vkInt: float(rv.vInt) else: rv.vFloat
      if rf == 0.0: rfail("Division by zero", e.line, "DivByZeroDefect")
      return Val(kind: vkFloat, vFloat: float(float32(lf / rf)))
    else:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      case e.fastOp
      of fboAddInt: n = l + r
      of fboSubInt: n = l - r
      of fboMulInt: n = l * r
      of fboDivInt:
        if r == 0: rfail("Integer division by zero", e.line, "DivByZeroDefect")
        n = l div r
      of fboModInt:
        if r == 0: rfail("Modulo by zero", e.line, "DivByZeroDefect")
        n = l mod r
      of fboAndInt: n = l and r
      of fboOrInt: n = l or r
      of fboXorInt: n = l xor r
      of fboShlInt: n = nashShl(l, r, e.line)
      of fboShrInt: n = nashShr(l, r, e.line)
      of fboAshrInt: n = nashAshr(l, r, e.line)
      else: rfail("internal error: operator '" & e.binOp & "' cannot be wrapped", e.line)
  # wrapToBits (13) leaves 64 bits unchanged; only uint64 has that width here, and its result carries the flag
  Val(kind: vkInt, vInt: wrapToBits(n, int(e.wrapBits), e.wrapUns), vUns: e.wrapBits == 64)

proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
''')

p.edit(V, "unary entry",
"""  of ekUnary:
    let v = vm.evalExpr(fp, curClosure, e.unExpr)
""",
"""  of ekUnary:
    if e.wrapBits != 0: return vm.evalWrapped(fp, curClosure, e)
    let v = vm.evalExpr(fp, curClosure, e.unExpr)
""")

p.edit(V, "binary entry",
"""  of ekBinary:
    case e.fastOp
""",
"""  of ekBinary:
    if e.wrapBits != 0: return vm.evalWrapped(fp, curClosure, e)
    case e.fastOp
""")

# ---- tests: div / mod are wrapped too and n430 does not cover them ----
p.new_file("tests/new/n430b_sized_div_mod.nash", "div / mod / edges of sized types",
"""# 21.8 round B: div, mod and the wrap edges of sized types
var a: int8 = -128
var m: int8 = -1
echo a div m
echo a mod m
var b: byte = 200
var s: byte = 7
echo b div s
echo b mod s
var c: int16 = -7
echo c div 2
echo c mod 2
var u: uint32 = 4294967295
echo u div 2
echo u mod 2
var d: int32 = -2147483648
var n: int32 = -1
echo d div n
var q: int8 = 127
echo q + 1
var r: int8 = 100
echo r * 3
echo (b + 100) == 44
echo int(b + b)
""")
p.new_file("tests/new/n430b_sized_div_mod.expected", "expected output",
"""-128
0
28
4
-3
-1
2147483647
1
-2147483648
-128
44
true
144
""")
p.new_file("tests/new/n430c_sized_div_zero.nash", "division by zero on a sized type",
"""# expect-error: Integer division by zero
var b: byte = 5
var z: byte = 0
echo b div z
""")

# ---- ARCHITECTURE.md ----
p.edit(A, "revision", "**Revision 99** (2026-12-10)", "**Revision 100** (2026-12-10)")
p.edit(A, "history",
"`run_tests.py` skips `tests/bench/`. No source change.\n",
"`run_tests.py` skips `tests/bench/`. No source change.\n"
"rev 100 = `bin-6-inline-wrap` (21.8 round B, NOT yet run by the maintainer): sized arithmetic keeps its `ekUnary` / `ekBinary` node with "
"`Expr.wrapBits` / `wrapUns` (04), `wrapSized` (10) sets them, `evalWrapped` (14) applies the wrap; no behaviour change; tests n430b, n430c.\n")
p.edit(A, "known limitations: cost",
"and costs one extra builtin call per operation, so use them for data layout, not for hot loops;",
"and is a little slower than `int` arithmetic (the wrap is done in the VM node, rev 100);")
p.edit(A, "decision log",
"| (rev 98, section 21.8) `unpackU64LE` / `unpackU64BE` return `uint64`",
"| (rev 100, section 21.8) Sized arithmetic is no longer wrapped in a call of the conversion builtin (replaces that clause of the rev 88 row): "
"the node carries `Expr.wrapBits` / `wrapUns` and `evalWrapped` (14) applies the wrap | the builtin dispatch made a sized loop about 2.6 times "
"slower than the `int` loop | A new operator on sized types needs a branch in `evalWrapped`; a pass that rebuilds a checked node must copy "
"both fields |\n"
"| (rev 98, section 21.8) `unpackU64LE` / `unpackU64BE` return `uint64`")
p.edit(A, "round B notes",
"* **Note from round A (rev 98):** the signed `shr`",
"* **Baseline (before the change, maintainer, `-d:danger`, best of the runs, seconds, 3000000 iterations):** int 0.638, byte 1.688, "
"uint32 1.662, uint64 1.684, float 0.635, float32 1.609.\n"
"* **Implementation notes (rev 100):** `evalExpr` (14) tests `e.wrapBits != 0` at the entry of the `ekUnary` / `ekBinary` cases and "
"hands the node to `evalWrapped`; the plain fast ops are unchanged. checkExpr (10) clears `wrapBits` before it checks a node again. "
"Seen while reading, NOT fixed and not verified by running: a compound assignment checks its target twice, and a second check of a signed "
"`shr` mask or of a rewritten uint64 comparison inside the target (`s[int(x shr 1)] += 1` with `x: int8`) looks as if it raises a "
"TypeError for an out-of-range literal.\n"
"* **Note from round A (rev 98):** the signed `shr`")
p.edit(A, "status B",
"| step 1 `bin-6a-bench-baseline` delivered (rev 99); step 2 (code) waits for `src/14_vm_eval.nim`, the bench numbers and the n430 golden | n430 |",
"| built (rev 100), not yet run by the maintainer; step 1 = `bin-6a-bench-baseline` (rev 99) | n430, n430b, n430c |")
p.edit(A, "work board",
"B step 1 delivered (rev 99);",
"B built, not yet run (rev 100);")

p.run()
