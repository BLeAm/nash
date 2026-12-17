#!/usr/bin/env python3
"""
Round P1 of ARCHITECTURE.md section 24 (performance tune): integer range boundaries (F1, F2, F3),
O(1) `x in a .. b` (F4), index loop in `skCase` (F7).

Run from the repository root:
    python3 tools/patch_perf-1-range-in-case.py --dry-run
    python3 tools/patch_perf-1-range-in-case.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-1-range-in-case",
          title="range boundaries at low/high(int), O(1) `in` over a range, skCase index loop (24, P1)",
          requires=[])

# base commit seen by the author: aab25ed (branch perf-tune-17122026)

# ---------------------------------------------------------------- src/14_vm_eval.nim

p.edit("src/14_vm_eval.nim", "helper: subtraction that cannot wrap (slice bounds)",
"""# ---- bitwise shift helpers: shl/shr are logical (like Nim), ashr is arithmetic ----
""",
"""# a - b for a >= 0 without wrapping: saturates at high(int) when b is very negative (also b == low(int)).
proc subSat(a, b: int): int =
  if b < 0 and a > high(int) + b: high(int)
  else: a - b

# ---- bitwise shift helpers: shl/shr are logical (like Nim), ashr is arithmetic ----
""")

p.edit("src/14_vm_eval.nim", "F2/F4: wrap-free range expression and the O(1) `in` / `notin` fast path",
"""    of fboGeneric:
      let l = vm.evalExpr(fp, curClosure, e.binLeft)
      let r = vm.evalExpr(fp, curClosure, e.binRight)
      case e.binOp
      of "..", "..<":
        let hi = if e.binOp == "..": r.vInt else: r.vInt - 1
        var xs = newSeqOfCap[Val](max(0, hi - l.vInt + 1))
        for n in l.vInt .. hi: xs.add(Val(kind: vkInt, vInt: n))
        return newSeqVal(xs)
""",
"""    of fboGeneric:
      # NOTE(design): `x in a .. b` is a comparison, the range is never built. Decided from the static types (all three
      # operands int), so nothing is evaluated twice; every other shape takes the generic path below unchanged.
      if e.binRight.kind == ekBinary and (e.binOp == "in" or e.binOp == "notin") and
         (e.binRight.binOp == ".." or e.binRight.binOp == "..<") and
         e.binRight.wrapBits == 0 and e.binRight.fastOp == fboGeneric and
         not e.binLeft.typ.isNil and e.binLeft.typ.kind == tkInt and
         not e.binRight.binLeft.typ.isNil and e.binRight.binLeft.typ.kind == tkInt and
         not e.binRight.binRight.typ.isNil and e.binRight.binRight.typ.kind == tkInt:
        let xv = vm.evalExpr(fp, curClosure, e.binLeft)
        let lov = vm.evalExpr(fp, curClosure, e.binRight.binLeft)
        let hiv = vm.evalExpr(fp, curClosure, e.binRight.binRight)
        let inclHi = e.binRight.binOp == ".."
        # no arithmetic on the bounds, so nothing can wrap; uint64 values compare as unsigned
        let inR =
          if xv.vUns or lov.vUns or hiv.vUns:
            cast[uint64](xv.vInt) >= cast[uint64](lov.vInt) and
              (if inclHi: cast[uint64](xv.vInt) <= cast[uint64](hiv.vInt) else: cast[uint64](xv.vInt) < cast[uint64](hiv.vInt))
          else:
            xv.vInt >= lov.vInt and (if inclHi: xv.vInt <= hiv.vInt else: xv.vInt < hiv.vInt)
        return Val(kind: vkBool, vBool: if e.binOp == "in": inR else: not inR)
      let l = vm.evalExpr(fp, curClosure, e.binLeft)
      let r = vm.evalExpr(fp, curClosure, e.binRight)
      case e.binOp
      of "..", "..<":
        # INVARIANT: an empty range never computes `hi`, so `r.vInt - 1` cannot wrap (24.3 D2, D4).
        let inclHi = e.binOp == ".."
        if (if inclHi: l.vInt > r.vInt else: l.vInt >= r.vInt):
          return newSeqVal(@[])
        let hi = if inclHi: r.vInt else: r.vInt - 1
        let span = cast[uint64](hi) - cast[uint64](l.vInt)          # modular, exact because l.vInt <= hi
        # the capacity is only a hint: clamped, an exact preallocation of a gigantic span only moves the failure earlier
        var xs = newSeqOfCap[Val](if span >= uint64(1 shl 24): 1 shl 24 else: int(span) + 1)
        var n = l.vInt
        while true:
          xs.add(Val(kind: vkInt, vInt: n))
          if n == hi: break                              # never increments past hi (hi may be high(int))
          inc n
        return newSeqVal(xs)
""")

p.edit("src/14_vm_eval.nim", "F3: slice bounds that cannot wrap",
"""    let lo = max(0, if e.slStartBack: totalLen - sRaw else: sRaw)
    var hi = if e.slEndBack: totalLen - eRaw else: eRaw
    if e.slExcl: dec hi
    hi = min(totalLen - 1, hi)
""",
"""    let lo = max(0, if e.slStartBack: subSat(totalLen, sRaw) else: sRaw)
    var hi = if e.slEndBack: subSat(totalLen, eRaw) else: eRaw
    if e.slExcl:
      if hi == low(int): hi = -1          # `a ..< low(int)` is empty (lo >= 0 > hi); `dec hi` would wrap
      else: dec hi
    hi = min(totalLen - 1, hi)
""")

# ---------------------------------------------------------------- src/15_vm_exec.nim

p.edit("src/15_vm_exec.nim", "F1: integer range loop that cannot wrap at low/high(int)",
"""    # Fast zero-allocation integer range loop
    if s.forIsRange:
      let lo = vm.callUfcsOrExpr(fp, curClosure, s.forIter.binLeft).vInt
      var hi = vm.callUfcsOrExpr(fp, curClosure, s.forIter.binRight).vInt
      if not s.forRangeIncl: dec hi
      let slot = s.forSlots[0]
      var idx = lo
      while idx <= hi:
        if s.forIsGlobal: vm.globals[slot] = Val(kind: vkInt, vInt: idx)
        else: vm.regs[fp + slot] = Val(kind: vkInt, vInt: idx)
        for st in s.forBody:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind == sigReturn: return sig
          if sig.kind == sigBreak:
            if sig.label.len > 0: return sig
            return ExecSig(kind: sigNone)
          if sig.kind == sigContinue: break
        inc idx
      return ExecSig(kind: sigNone)
""",
"""    # Fast zero-allocation integer range loop
    if s.forIsRange:
      let lo = vm.callUfcsOrExpr(fp, curClosure, s.forIter.binLeft).vInt
      let rawHi = vm.callUfcsOrExpr(fp, curClosure, s.forIter.binRight).vInt
      let hasItems = if s.forRangeIncl: lo <= rawHi else: lo < rawHi
      if hasItems:
        # INVARIANT: `hi` is computed only for a non-empty range (lo < rawHi, so rawHi > low(int)), and idx is
        # compared with hi BEFORE it is incremented, so neither step can wrap (24.3 D2).
        let hi = if s.forRangeIncl: rawHi else: rawHi - 1
        let slot = s.forSlots[0]
        var idx = lo
        while true:
          if s.forIsGlobal: vm.globals[slot] = Val(kind: vkInt, vInt: idx)
          else: vm.regs[fp + slot] = Val(kind: vkInt, vInt: idx)
          for st in s.forBody:
            let sig = vm.execStmt(fp, curClosure, st)
            if sig.kind == sigReturn: return sig
            if sig.kind == sigBreak:
              if sig.label.len > 0: return sig
              return ExecSig(kind: sigNone)
            if sig.kind == sigContinue: break
          if idx == hi: break
          inc idx
      return ExecSig(kind: sigNone)
""")

p.edit("src/15_vm_exec.nim", "F7: skCase iterates by index (no tuple copy), like skIf",
"""    for br in s.caseBranches:
      var matched = false
      for pat in br.pats:
        let pv = vm.callUfcsOrExpr(fp, curClosure, pat.val)
        if pat.isRange:
          let hv = vm.callUfcsOrExpr(fp, curClosure, pat.hiVal)
          case cv.kind
          of vkInt: matched = cv.vInt >= pv.vInt and cv.vInt <= hv.vInt
          of vkEnum: matched = cv.vEnumOrd >= pv.vEnumOrd and cv.vEnumOrd <= hv.vEnumOrd
          of vkStr: matched = cv.vStr >= pv.vStr and cv.vStr <= hv.vStr
          else: discard
        else:
          matched = (cv == pv)
        if matched: break
      if matched:
        for st in br.body:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind != sigNone: return sig
        return ExecSig(kind: sigNone)
""",
"""    # NOTE(design): index access on purpose, like skIf: `for br in s.caseBranches` binds a COPY of the (pats, body) tuple.
    for bi in 0 ..< s.caseBranches.len:
      var matched = false
      for pj in 0 ..< s.caseBranches[bi].pats.len:
        let pv = vm.callUfcsOrExpr(fp, curClosure, s.caseBranches[bi].pats[pj].val)
        if s.caseBranches[bi].pats[pj].isRange:
          let hv = vm.callUfcsOrExpr(fp, curClosure, s.caseBranches[bi].pats[pj].hiVal)
          case cv.kind
          of vkInt: matched = cv.vInt >= pv.vInt and cv.vInt <= hv.vInt
          of vkEnum: matched = cv.vEnumOrd >= pv.vEnumOrd and cv.vEnumOrd <= hv.vEnumOrd
          of vkStr: matched = cv.vStr >= pv.vStr and cv.vStr <= hv.vStr
          else: discard
        else:
          matched = (cv == pv)
        if matched: break
      if matched:
        for si in 0 ..< s.caseBranches[bi].body.len:
          let sig = vm.execStmt(fp, curClosure, s.caseBranches[bi].body[si])
          if sig.kind != sigNone: return sig
        return ExecSig(kind: sigNone)
""")

# ---------------------------------------------------------------- tests (hand-computed)

p.new_file("tests/new/n530_range_loop_edges.nash", "for-range loops at the edges of int",
"""# n530: integer range loops at the edges of int
for i in 0 ..< low(int):
  echo "never1 ", i
for i in 5 ..< 5:
  echo "never2"
for i in 5 .. 4:
  echo "never3"
for i in (high(int) - 2) .. high(int):
  echo i
for i in low(int) ..< (low(int) + 2):
  echo i
for i in low(int) .. low(int):
  echo i
for i in high(int) ..< high(int):
  echo "never4"
for i in 3 .. 3:
  echo "one ", i
""")
p.new_file("tests/new/n530_range_loop_edges.expected", "expected output of n530",
"""9223372036854775805
9223372036854775806
9223372036854775807
-9223372036854775808
-9223372036854775807
-9223372036854775808
one 3
""")

p.new_file("tests/new/n531_range_loop_flow.nash", "break / continue / return in range loops",
"""# n531: control flow in integer range loops, also at high(int)
for i in 1 .. 5:
  if i == 2:
    continue
  if i == 4:
    break
  echo "a", i
for i in 1 .. 2:
  for j in (high(int) - 1) .. high(int):
    if j == high(int):
      continue
    echo i, ":", j
proc firstOver(n: int): int =
  for k in 1 .. 100:
    if k * k > n:
      return k
  return -1
echo firstOver(10)
echo firstOver(100000)
proc countTop(): int =
  var s = 0
  for k in (high(int) - 1) .. high(int):
    s += 1
  return s
echo countTop()
var total = 0
for i in 0 ..< 4:
  for j in 0 ..< 4:
    total += i * j
echo total
""")
p.new_file("tests/new/n531_range_loop_flow.expected", "expected output of n531",
"""a1
a3
1:9223372036854775806
2:9223372036854775806
4
-1
2
36
""")

p.new_file("tests/new/n532_range_expr_edges.nash", "range expression at the edges of int",
"""# n532: the range expression a .. b / a ..< b at the edges of int
let e1 = 0 ..< low(int)
echo e1.len
let e2 = 5 .. 4
echo e2.len
let e3 = 5 ..< 5
echo e3.len
let e4 = (high(int) - 2) .. high(int)
echo e4.len
echo e4[0]
echo e4[2]
let e5 = low(int) ..< (low(int) + 2)
echo e5.len
echo e5[0]
echo e5[1]
let e6 = low(int) .. low(int)
echo e6.len
echo e6[0]
let e7 = 1 .. 4
echo e7.len
""")
p.new_file("tests/new/n532_range_expr_edges.expected", "expected output of n532",
"""0
0
0
3
9223372036854775805
9223372036854775807
2
-9223372036854775808
-9223372036854775807
1
-9223372036854775808
4
""")

p.new_file("tests/new/n533_slice_edges.nash", "slices with an excluded bound at low(int)",
"""# n533: slices with an excluded bound at low(int) and bounds beyond the length
let s = "hello"
let q = @[1, 2, 3]
let s1 = s[0 ..< low(int)]
echo "[", s1, "]"
let q1 = q[0 ..< low(int)]
echo q1.len
echo s[1 ..< 3]
echo s[0 .. high(int)]
echo s[low(int) .. 2]
echo s[^3 .. ^1]
let q2 = q[1 .. high(int)]
echo q2.len
echo q2[0]
""")
p.new_file("tests/new/n533_slice_edges.expected", "expected output of n533",
"""[]
0
el
hello
hel
llo
2
2
""")

p.new_file("tests/new/n534_in_range_fast.nash", "x in a .. b without building the range",
"""# n534: `x in a .. b` / `x notin a .. b` with integer operands (the range is not built)
let a1 = 5 in 0 ..< 0
echo a1
let a2 = 5 in 5 .. 5
echo a2
let a3 = 7 in low(int) .. high(int)
echo a3
let a4 = low(int) in low(int) .. high(int)
echo a4
let a5 = high(int) in low(int) ..< high(int)
echo a5
let a6 = low(int) in low(int) ..< high(int)
echo a6
let n1 = -3
let a7 = n1 in (-5) .. (-1)
echo a7
let a8 = n1 notin (-5) .. (-1)
echo a8
let a9 = 10 notin 0 ..< 10
echo a9
let b1 = 9 notin 0 ..< 10
echo b1
let b2 = 0 in 0 ..< 1000
echo b2
proc px(): int =
  echo "x"
  return 5
proc plo(): int =
  echo "lo"
  return 1
proc phi(): int =
  echo "hi"
  return 9
let t = px() in plo() .. phi()
echo t
""")
p.new_file("tests/new/n534_in_range_fast.expected", "expected output of n534",
"""false
true
true
true
false
true
true
false
true
false
true
x
lo
hi
true
""")

p.new_file("tests/new/n535_in_range_user_contains.nash", "a user contains still wins",
"""# n535: a user-defined `contains` still wins over the range fast path (the call is rewritten before the VM)
proc contains(s: seq[int], x: int): bool =
  echo "user contains"
  return true
let b = 100 in 1 .. 3
echo b
""")
p.new_file("tests/new/n535_in_range_user_contains.expected", "expected output of n535",
"""user contains
true
""")

p.new_file("tests/new/n536_case_branches.nash", "case statements after the index-loop change",
"""# n536: case statements: ranges, several labels, strings, enums, and a case inside a loop
type Color = enum
  red, green, blue
proc kind(n: int): string =
  case n
  of 1 .. 3:
    return "low"
  of 4, 5:
    return "mid"
  of 6:
    return "six"
  else:
    return "other"
for i in 0 .. 7:
  echo i, " ", kind(i)
proc word(s: string): int =
  case s
  of "a", "b":
    return 1
  of "c":
    return 2
  else:
    return 0
echo word("a"), word("c"), word("z")
proc name(c: Color): string =
  case c
  of red, green:
    return "RG"
  else:
    return "B"
echo name(red), name(green), name(blue)
var n = 0
for i in 0 ..< 6:
  case i
  of 0, 2, 4:
    n += 1
  of 1 .. 3:
    n += 10
  else:
    n += 100
echo n
""")
p.new_file("tests/new/n536_case_branches.expected", "expected output of n536",
"""0 other
1 low
2 low
3 low
4 mid
5 mid
6 six
7 other
120
RGRGB
123
""")

p.new_file("tests/new/n537_in_other_containers.nash", "in / notin on other containers (regression)",
"""# n537: `in` / `notin` on a seq, a range stored in a variable and a string still use the generic path
let xs = @[1, 2, 3]
let r = 1 .. 3
let c1 = 2 in xs
echo c1
let c2 = 5 in xs
echo c2
let c3 = 2 in r
echo c3
let c4 = 4 notin r
echo c4
let c5 = "ell" in "hello"
echo c5
""")
p.new_file("tests/new/n537_in_other_containers.expected", "expected output of n537",
"""true
false
true
true
true
""")

# ---------------------------------------------------------------- bench

p.new_file("tests/bench/range_in.nash", "bench: 1000000 tests of `i in 0 ..< 1000`",
"""import times
let t0 = epochTime()
var hits = 0
var i = 0
while i < 1000000:
  if i in 0 ..< 1000:
    hits += 1
  i += 1
echo hits
echo "seconds: ", epochTime() - t0
""")

# ---------------------------------------------------------------- docs (R8)

p.edit("ARCHITECTURE.md", "revision line",
"""**Revision 129** (2026-12-18).""",
"""**Revision 130** (2026-12-18).""")

p.edit("docs/HISTORY.md", "history entry rev 130",
"""baseline `math_loop` 0.529 s / 5092 KB, `stats_loop` 0.35 s / 80692 KB. Nothing compiled or run.""",
"""baseline `math_loop` 0.529 s / 5092 KB, `stats_loop` 0.35 s / 80692 KB. Nothing compiled or run.
* **Rev 130** (2026-12-18), `perf-1-range-in-case` (round P1; base `aab25ed`): wrap-free integer range loop (`skFor`), range expression and slice bounds at `low(int)` / `high(int)`; `x in a .. b` / `x notin a .. b` is an O(1) comparison for int operands (no seq is built); `skCase` iterates its branches by index; new bench `tests/bench/range_in.nash`; tests n530-n537. Not built by the author.""")

p.edit("docs/STATUS.md", "work board row for the perf tune",
"""plan delivered (rev 129); P1, P2 open; P3 and P4 wait for gate H (profile); state per round: 24.7""",
"""plan delivered (rev 129); P1 patch delivered (rev 130, not yet built or run); P2 open; P3 and P4 wait for gate H (profile); state per round: 24.7""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.7 status board: P1",
"""| P1 | `perf-1-range-in-case` | open | n530-n537 | bench `range_in` |""",
"""| P1 | `perf-1-range-in-case` | patch delivered (rev 130, base `aab25ed`); not built or run by the author | n530-n537 | bench `range_in` |""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.9 notes of P1",
"""whether `perf` or `valgrind` is installed (gate H says which is used; any other profiler that shows symbols is fine).""",
"""whether `perf` or `valgrind` is installed (gate H says which is used; any other profiler that shows symbols is fine).
* **P1 (rev 130).** Delivered from the code of `aab25ed`, nothing compiled or run. Decisions made while coding (all inside D2-D4): (1) the `in` fast path also requires `e.binRight.wrapBits == 0` and `e.binRight.fastOp == fboGeneric`, and compares as `uint64` when any operand value has `vUns` (a `uint64` range used to be built from signed values); (2) the capacity hint of `a .. b` is clamped to 2^24 elements; (3) slice bounds use `subSat(totalLen, bound)` (14, saturates at `high(int)`) for the `^` forms and an excluded bound at `low(int)` becomes an empty slice; (4) `skCase` indexes `s.caseBranches[bi].pats[pj]` directly (no tuple copy), like `skIf`. NOT verified (R7): F4 says to re-check in 10 that `in` / `notin` with a `..` right side is typed `(int, int)` and that `tryUserBinary` cannot rewrite it; the grep excerpt that was sent stops before that code. The fast path is guarded by the static types of the three operands, so a different typing only means that it never triggers (tests n534 and n535 show it). Measure with `tests/bench/range_in.nash` against `nash_latest` (D8).""")

p.run()
