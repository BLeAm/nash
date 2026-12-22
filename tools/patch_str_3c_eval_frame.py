#!/usr/bin/env python3
"""Roadmap 26 gate 3: move the string fast paths out of evalExpr (loop_math +12%)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-3c-eval-frame", title="26: string fast paths in noinline procs", requires=["str-3b-borrow-exec"])

F = "src/14_vm_eval.nim"

p.edit(F, 'new procs before evalExpr',
r"""proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
""",
r"""# NOTE(design): the string fast paths of `evalExpr` are separate `noinline` procs, so that their locals do not add to the
# native frame of `evalExpr`, which every expression pays for. Each returns false when the general path must run.
proc strFastIndex(vm: VM, fp: int, curClosure: ProcRef, e: Expr, res: var Val): bool {.noinline.} =
  # 26 S2 / S3a: `x[i]` with a borrowable string `x` and a pure index reads it in place (INVARIANT 1-4 in 13).
  if e.idxTarget.kind in {ekIdent, ekDot, ekIndex} and strReadPureInt(e.idxExpr) and
     not vm.strOperand(fp, curClosure, e.idxTarget).isNil:
    let k = vm.evalExpr(fp, curClosure, e.idxExpr)
    let p = vm.strOperand(fp, curClosure, e.idxTarget)    # borrowed AFTER the index (INVARIANT 1)
    let idx = if e.idxFromBack: p[].vStr.len - k.vInt else: k.vInt
    if idx < 0 or idx >= p[].vStr.len:
      rfail("String index " & $idx & " out of bounds", e.line, "IndexDefect")
    res = Val(kind: vkStr, vStr: $p[].vStr[idx])
    return true

proc strFastSlice(vm: VM, fp: int, curClosure: ProcRef, e: Expr, res: var Val): bool {.noinline.} =
  # 26 S2 / S3a: `x[a .. b]` with a borrowable string `x` and pure bounds copies only the slice (INVARIANT 1-4 in 13).
  # Bounds logic is the same as the general path below.
  if e.slTarget.kind in {ekIdent, ekDot, ekIndex} and strReadPureInt(e.slStart) and strReadPureInt(e.slEnd) and
     not vm.strOperand(fp, curClosure, e.slTarget).isNil:
    let sRaw = vm.evalExpr(fp, curClosure, e.slStart).vInt
    let eRaw = vm.evalExpr(fp, curClosure, e.slEnd).vInt
    let p = vm.strOperand(fp, curClosure, e.slTarget)     # borrowed AFTER the bounds (INVARIANT 1)
    let totalLen = p[].vStr.len
    let lo = max(0, if e.slStartBack: subSat(totalLen, sRaw) else: sRaw)
    var hi = if e.slEndBack: subSat(totalLen, eRaw) else: eRaw
    if e.slExcl:
      if hi == low(int): hi = -1
      else: dec hi
    hi = min(totalLen - 1, hi)
    if lo > hi or totalLen == 0:
      res = Val(kind: vkStr, vStr: "")
      return true
    res = Val(kind: vkStr, vStr: p[].vStr[lo .. hi])
    return true

proc strFastLen(vm: VM, fp: int, curClosure: ProcRef, e: Expr, res: var Val): bool {.noinline.} =
  # 26 S2 / S3a: `x.len` of a borrowable string reads it in place (same result as the `len` branch below; INVARIANT 2, 3).
  if e.dotField == "len" and e.dotTarget.kind in {ekIdent, ekDot, ekIndex}:
    let p = vm.strOperand(fp, curClosure, e.dotTarget)
    if not p.isNil:
      res = Val(kind: vkInt, vInt: p[].vStr.len)
      return true

proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
""")

p.edit(F, 'ekIndex: call strFastIndex',
r"""    # 26 S2 / S3a: `x[i]` with a borrowable string `x` and a pure index reads it in place (INVARIANT 1-4 in 13).
    if e.idxTarget.kind in {ekIdent, ekDot, ekIndex} and strReadPureInt(e.idxExpr) and
       not vm.strOperand(fp, curClosure, e.idxTarget).isNil:
      let k = vm.evalExpr(fp, curClosure, e.idxExpr)
      let p = vm.strOperand(fp, curClosure, e.idxTarget)    # borrowed AFTER the index (INVARIANT 1)
      let idx = if e.idxFromBack: p[].vStr.len - k.vInt else: k.vInt
      if idx < 0 or idx >= p[].vStr.len:
        rfail("String index " & $idx & " out of bounds", e.line, "IndexDefect")
      return Val(kind: vkStr, vStr: $p[].vStr[idx])
""",
r"""    if vm.strFastIndex(fp, curClosure, e, result): return
""")

p.edit(F, 'ekSlice: call strFastSlice',
r"""    # 26 S2 / S3a: `x[a .. b]` with a borrowable string `x` and pure bounds copies only the slice (INVARIANT 1-4 in 13).
    # Bounds logic is the same as the general path below.
    if e.slTarget.kind in {ekIdent, ekDot, ekIndex} and strReadPureInt(e.slStart) and strReadPureInt(e.slEnd) and
       not vm.strOperand(fp, curClosure, e.slTarget).isNil:
      let sRaw = vm.evalExpr(fp, curClosure, e.slStart).vInt
      let eRaw = vm.evalExpr(fp, curClosure, e.slEnd).vInt
      let p = vm.strOperand(fp, curClosure, e.slTarget)     # borrowed AFTER the bounds (INVARIANT 1)
      let totalLen = p[].vStr.len
      let lo = max(0, if e.slStartBack: subSat(totalLen, sRaw) else: sRaw)
      var hi = if e.slEndBack: subSat(totalLen, eRaw) else: eRaw
      if e.slExcl:
        if hi == low(int): hi = -1
        else: dec hi
      hi = min(totalLen - 1, hi)
      if lo > hi or totalLen == 0: return Val(kind: vkStr, vStr: "")
      return Val(kind: vkStr, vStr: p[].vStr[lo .. hi])
""",
r"""    if vm.strFastSlice(fp, curClosure, e, result): return
""")

p.edit(F, 'ekDot: call strFastLen',
r"""    # 26 S2 / S3a: `x.len` of a borrowable string reads it in place (same result as the `len` branch below; INVARIANT 2, 3).
    if e.dotField == "len" and e.dotTarget.kind in {ekIdent, ekDot, ekIndex}:
      let p = vm.strOperand(fp, curClosure, e.dotTarget)
      if not p.isNil: return Val(kind: vkInt, vInt: p[].vStr.len)
""",
r"""    if vm.strFastLen(fp, curClosure, e, result): return
""")

p.edit("docs/roadmaps/26-perf-string-read.md", 'status',
r"""| S3b | delivered, not run |""",
r"""| S3b | green (626 tests) |""")

p.edit("docs/roadmaps/26-perf-string-read.md", 'notes',
r"""at most as much as writing it did (no growth in order).
""",
r"""at most as much as writing it did (no growth in order).
* (S3b result) 626 green; `str_param` 1.223 s, x4.1. `loop_math`, 15 runs: the commit before S2 is +1% against the
  baseline, S3b is +12%, so the borrow work causes it. Hypothesis: the new locals enlarge the native frame of
  `evalExpr`. `str-3c-eval-frame` moves the fast paths into `noinline` procs; not yet measured.
""")

p.edit("ARCHITECTURE.md", 'revision',
r"""**Revision 183**""",
r"""**Revision 184**""")

p.edit("docs/HISTORY.md", 'history',
r"""moves the argument into the callee slot (one string copy less); tests n688-n689.
""",
r"""moves the argument into the callee slot (one string copy less); tests n688-n689.
- **Rev 184** (2026-12-22) `str-3c-eval-frame` (roadmap 26 gate 3; NOT yet run by the maintainer): the string fast paths of
  `evalExpr` moved into `noinline` procs; no behaviour change intended.
""")

p.run()
