#!/usr/bin/env python3
"""
Roadmap 26, round S2 (str-2-borrow-index): borrowed read of a string variable for `s[i]`, `s[a .. b]` and `s.len`.
Run from the repository root:  python3 tools/patch_str-2-borrow-index.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-2-borrow-index",
          title="26 S2: borrowed read of a string variable (index, slice, len)",
          requires=[])

# base commit seen by the author: af59974 (branch perf-string-read)

# ---------------------------------------------------------------- helpers (14)
p.edit("src/14_vm_eval.nim", "S2 borrow helpers before evalExpr",
"""proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
""",
"""# ---- 26 S2 (str-2-borrow-index): borrowed read of a string variable (roadmap 26, option A) ----
# INVARIANT 1: every other operand (index, bounds) is evaluated BEFORE the borrow. The fast paths only run when those operands
#   cannot run user code or assign a variable (`strReadPureInt`), so `s[f()]` keeps today's order via the general path (n674).
# INVARIANT 2: a borrow (`strReadSlot`) lives inside one evalExpr branch; nothing that can run user code, push a frame or grow
#   `vm.regs` / `vm.globals` happens while the pointer is held.
# INVARIANT 3: a borrowed value is never stored or returned; the branches build a fresh `Val` (one char, a slice, an int).
# INVARIANT 4: anything else (captured variable, field, element, converter, call, non-string slot) goes through `evalExpr` as before.
proc strReadVar(e: Expr): bool {.inline.} =
  ## A plain local / global variable: reading it runs no user code and cannot fail.
  e.kind == ekIdent and e.vaKind in {vaLocal, vaGlobal}

proc strReadSlot(vm: VM, fp: int, e: Expr): ptr Val {.inline.} =
  ## Borrow the slot of a `strReadVar` expression without copying its `Val` (INVARIANT 2, 3).
  if e.vaKind == vaLocal: addr vm.regs[fp + e.vaSlot] else: addr vm.globals[e.vaSlot]

proc strReadPureInt(e: Expr): bool =
  ## An index / bound whose evaluation runs no user code and assigns nothing: int literal, variable, built-in int arithmetic.
  case e.kind
  of ekInt: true
  of ekIdent: e.vaKind in {vaLocal, vaGlobal, vaOuterLocal}
  of ekBinary:
    e.wrapBits == 0 and e.fastOp in {fboAddInt, fboSubInt, fboMulInt, fboDivInt, fboModInt} and
      strReadPureInt(e.binLeft) and strReadPureInt(e.binRight)
  else: false

proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
""")

# ---------------------------------------------------------------- s[i]
p.edit("src/14_vm_eval.nim", "S2 borrowed s[i]",
"""  of ekIndex:
    let t = vm.evalExpr(fp, curClosure, e.idxTarget)
    let k = vm.evalExpr(fp, curClosure, e.idxExpr)
""",
"""  of ekIndex:
    # 26 S2: `s[i]` on a string variable with a pure index reads the slot in place (INVARIANT 1-4 above evalExpr).
    if strReadVar(e.idxTarget) and vm.strReadSlot(fp, e.idxTarget)[].kind == vkStr and strReadPureInt(e.idxExpr):
      let k = vm.evalExpr(fp, curClosure, e.idxExpr)
      let p = vm.strReadSlot(fp, e.idxTarget)      # borrowed AFTER the index (INVARIANT 1)
      let idx = if e.idxFromBack: p[].vStr.len - k.vInt else: k.vInt
      if idx < 0 or idx >= p[].vStr.len:
        rfail("String index " & $idx & " out of bounds", e.line, "IndexDefect")
      return Val(kind: vkStr, vStr: $p[].vStr[idx])
    let t = vm.evalExpr(fp, curClosure, e.idxTarget)
    let k = vm.evalExpr(fp, curClosure, e.idxExpr)
""")

# ---------------------------------------------------------------- s[a .. b]
p.edit("src/14_vm_eval.nim", "S2 borrowed s[a .. b]",
"""  of ekSlice:
    let t = vm.evalExpr(fp, curClosure, e.slTarget)
""",
"""  of ekSlice:
    # 26 S2: `s[a .. b]` on a string variable with pure bounds copies only the slice (INVARIANT 1-4 above evalExpr).
    # Bounds logic is the same as the general path below.
    if strReadVar(e.slTarget) and vm.strReadSlot(fp, e.slTarget)[].kind == vkStr and
       strReadPureInt(e.slStart) and strReadPureInt(e.slEnd):
      let sRaw = vm.evalExpr(fp, curClosure, e.slStart).vInt
      let eRaw = vm.evalExpr(fp, curClosure, e.slEnd).vInt
      let p = vm.strReadSlot(fp, e.slTarget)       # borrowed AFTER the bounds (INVARIANT 1)
      let totalLen = p[].vStr.len
      let lo = max(0, if e.slStartBack: subSat(totalLen, sRaw) else: sRaw)
      var hi = if e.slEndBack: subSat(totalLen, eRaw) else: eRaw
      if e.slExcl:
        if hi == low(int): hi = -1
        else: dec hi
      hi = min(totalLen - 1, hi)
      if lo > hi or totalLen == 0: return Val(kind: vkStr, vStr: "")
      return Val(kind: vkStr, vStr: p[].vStr[lo .. hi])
    let t = vm.evalExpr(fp, curClosure, e.slTarget)
""")

# ---------------------------------------------------------------- s.len
p.edit("src/14_vm_eval.nim", "S2 borrowed s.len",
"""    let t = vm.evalExpr(fp, curClosure, e.dotTarget)
    if t.kind == vkVoid:
      rfail("nil dereference: cannot read '." & e.dotField & "' of nil", e.line, "NilAccessDefect")
""",
"""    # 26 S2: `s.len` of a string variable reads the slot in place (same result as the `len` branch below; INVARIANT 2, 3).
    if e.dotField == "len" and strReadVar(e.dotTarget):
      let p = vm.strReadSlot(fp, e.dotTarget)
      if p[].kind == vkStr: return Val(kind: vkInt, vInt: p[].vStr.len)
    let t = vm.evalExpr(fp, curClosure, e.dotTarget)
    if t.kind == vkVoid:
      rfail("nil dereference: cannot read '." & e.dotField & "' of nil", e.line, "NilAccessDefect")
""")

# ---------------------------------------------------------------- tests n680-n684
p.new_file("tests/new/n680_str_borrow_index.nash", "S2: s[i] on a global string, pure index",
"""# 26 S2: s[i] on a string variable with pure index operands
var s = "hello"
echo s[0]
echo s[4]
echo s[^1]
echo s[^5]
let i = 1
echo s[i + 1]
echo s[i * 2 + 1]
var n = 0
var j = 0
while j < s.len:
  if s[j .. j] == "l":
    n = n + 1
  j = j + 1
echo n
""")
p.new_file("tests/new/n680_str_borrow_index.expected", "expected output",
"h\no\no\nh\nl\nl\n2\n")

p.new_file("tests/new/n681_str_borrow_slice.nash", "S2: s[a .. b] bounds on a string variable",
"""# 26 S2: slices of a string variable, every bound form
var s = "abcdef"
echo s[1 .. 3]
echo s[1 ..< 3]
echo s[2 .. ^1]
echo s[0 .. ^2]
echo s[4 .. 99]
echo "[" & s[3 .. 1] & "]"
let k = 2
echo s[k .. k]
echo s[k - 1 .. k + 1]
var emp = ""
echo "[" & emp[0 .. 5] & "]"
""")
p.new_file("tests/new/n681_str_borrow_slice.expected", "expected output",
"bcd\nbc\ncdef\nabcde\nef\n[]\nc\nbcd\n[]\n")

p.new_file("tests/new/n682_str_borrow_len.nash", "S2: len / index of locals, params and globals",
"""# 26 S2: s.len and s[i .. i] on a proc local, a parameter and a global; s[s.len - 1] takes the general path
var g = "abc"
proc countA(): int =
  var t = "banana"
  var n = 0
  var i = 0
  while i < t.len:
    if t[i .. i] == "a":
      n = n + 1
    i = i + 1
  return n
proc firstLast(p: string): string =
  return p[0 .. 0] & p[^1 .. ^1]
echo g.len
echo countA()
echo firstLast("xyz")
g = g & "de"
echo g.len
echo g[g.len - 1]
var empty = ""
echo empty.len
""")
p.new_file("tests/new/n682_str_borrow_len.expected", "expected output",
"3\n3\nxz\n5\ne\n0\n")

p.new_file("tests/new/n683_str_borrow_bounds.nash", "S2: out-of-bounds message unchanged on the borrowed path",
"""# expect-error: String index 5 out of bounds
var s = "hello"
let i = 5
echo s[i]
""")

p.new_file("tests/new/n684_str_borrow_mixed.nash", "S2: non-string targets unchanged; borrow sees the current value after add",
"""# 26 S2: seq targets keep the general path; a string read after add sees the new value
var xs = @[10, 20, 30]
let i = 1
echo xs[i]
echo xs[i + 1]
echo xs.len
echo xs[0 .. 1].len
var s = "ab"
var j = 0
while j < 3:
  add(s, "c")
  echo s.len
  echo s[j + 2]
  j = j + 1
echo s
""")
p.new_file("tests/new/n684_str_borrow_mixed.expected", "expected output",
"20\n30\n3\n2\n3\nc\n4\nc\n5\nc\nabccc\n")

# ---------------------------------------------------------------- docs (R8)
p.edit("docs/roadmaps/26-perf-string-read.md", "26.7: S2 delivered",
"""| S2 | open | n680-n684 | |
""",
"""| S2 | delivered, not run | n680-n684 | 14: `strReadVar` / `strReadSlot` / `strReadPureInt`; `s[i]`, `s[a .. b]`, `s.len` of a local / global string |
""")

p.edit("docs/roadmaps/26-perf-string-read.md", "26.10: S2 notes",
"""* (plan) `seq_pass` is too short at `--scale 4` to prove F4; use `--scale 40` in S1.
""",
"""* (plan) `seq_pass` is too short at `--scale 4` to prove F4; use `--scale 40` in S1.
* (S2) Before S2 (`nash_latest`, `--scaling --scale 4 --runs 3`): string_read x4.5, str_index x4.5, str_slice x4.6,
  str_while_len x4.4, str_param x4.1, str_field x4.4, str_elem x4.6, str_find x4.7; str_for x2.0 and str_append x1.9 are linear.
  616 tests green = S1 (611) + n700-n703 + n704, so `add` / `&=` in place are confirmed.
* (S2) The fast path is taken only for a pure index / bound (int literal, variable, `+ - * div mod` on int without `wrapBits`).
  `s[s.len - 1]`, `s[f()]`, `s[obj.i]` still copy (general path). Widening `strReadPureInt` to `x.len` of a string variable needs
  the NType kind of `string` (not in the S2 files): S3 candidate.
* (S2) `len(s)` in call form goes through `evalBuiltin` (13) and still copies: S3 (read-only builtins).
* (S2) 15 is not touched: its string reads (`for` over a string, `assignLVal` targets) are S3 paths.
""")

p.run()