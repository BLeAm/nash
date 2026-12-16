#!/usr/bin/env python3
"""
Round M2 (math-2-int) of section 23: integer functions of module `math`, plus the record of the green M1 run.
Base: fb8bb3e (branch math_random_stat) + patch math-1-float.

    python3 tools/patch_math_2_int.py --dry-run     then without the flag
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("math-2-int", title="floorDiv floorMod euclDiv euclMod divmod gcd lcm sgn clamp isqrt")

# ---------------------------------------------------------------- 03f: the pure engine
p.new_file("src/03f_math.nim", "integer math engine",
"""# ==============================================================================
# 3f. Integer math: floored / Euclidean division, gcd, lcm, isqrt, clamp (pure Nim, section 23)
# ==============================================================================
# NOTE(design): like 03e this file knows no Nash type, so it can be compiled and tested on its own. It relies on no overflow or
# range check of the Nim build (-d:danger): every limit is tested explicitly and a negation goes through uint64.

type
  # `excName` is the name of the Nash exception that 13 raises for it: DivByZeroDefect or RangeDefect.
  MathIntError* = object of CatchableError
    excName*: string

proc miFail(excName, msg: string) {.noreturn.} =
  var e = newException(MathIntError, msg)
  e.excName = excName
  raise e

# Two's complement negation: low(int) stays low(int).
proc miNeg(a: int): int = cast[int](0'u64 - cast[uint64](a))

proc miAbs(a: int): uint64 =
  if a < 0: 0'u64 - cast[uint64](a) else: uint64(a)

# The truncating quotient and remainder (what `div` / `mod` give).
# INVARIANT: the divisor -1 never reaches the CPU division: low(int) div -1 traps on x86.
proc miDivMod(a, b: int): (int, int) =
  if b == 0: miFail("DivByZeroDefect", "Integer division by zero")
  if b == -1: return (miNeg(a), 0)
  (a div b, a mod b)

# Quotient rounded toward negative infinity.
proc miFloorDiv(a, b: int): int =
  let (q, r) = miDivMod(a, b)
  if r != 0 and (r < 0) != (b < 0): q - 1 else: q

# The remainder of miFloorDiv: zero or the sign of the divisor.
proc miFloorMod(a, b: int): int =
  let (_, r) = miDivMod(a, b)
  if r != 0 and (r < 0) != (b < 0): r + b else: r

# The quotient that goes with miEuclMod: a == b * q + r.
proc miEuclDiv(a, b: int): int =
  let (q, r) = miDivMod(a, b)
  if r >= 0: q
  elif b > 0: q - 1
  else: q + 1

# The remainder that is never negative.
proc miEuclMod(a, b: int): int =
  let (_, r) = miDivMod(a, b)
  if r >= 0: r
  elif b > 0: r + b
  else: r - b

proc miGcdU(a, b: uint64): uint64 =
  var x = a
  var y = b
  while y != 0'u64:
    let t = x mod y
    x = y
    y = t
  x

proc miGcd(a, b: int): int =
  let g = miGcdU(miAbs(a), miAbs(b))
  if g > uint64(high(int)): miFail("RangeDefect", "'gcd' result does not fit int")
  int(g)

proc miLcm(a, b: int): int =
  if a == 0 or b == 0: return 0
  let ua = miAbs(a)
  let ub = miAbs(b)
  let q = ua div miGcdU(ua, ub)
  if q > uint64(high(int)) div ub: miFail("RangeDefect", "'lcm' result does not fit int")
  int(q * ub)

# Largest r with r * r <= n (integer arithmetic only, exact for every int).
proc miIsqrt(n: int): int =
  if n < 0: miFail("RangeDefect", "'isqrt' of a negative number: " & $n)
  var x = uint64(n)
  var res = 0'u64
  var bit = 1'u64 shl 62
  while bit > x: bit = bit shr 2
  while bit != 0'u64:
    if x >= res + bit:
      x = x - (res + bit)
      res = (res shr 1) + bit
    else:
      res = res shr 1
    bit = bit shr 2
  int(res)

proc miSgn(a: int): int =
  if a > 0: 1 elif a < 0: -1 else: 0

# NaN gives 0, like Nim's sgn.
proc miSgnF(x: float): int =
  if x > 0.0: 1 elif x < 0.0: -1 else: 0

proc miClamp(x, lo, hi: int): int =
  if lo > hi: miFail("RangeDefect", "'clamp' bounds are reversed: " & $lo & " > " & $hi)
  if x < lo: lo elif x > hi: hi else: x

# A NaN bound is rejected; a NaN x stays NaN.
proc miClampF(x, lo, hi: float): float =
  if not (lo <= hi): miFail("RangeDefect", "'clamp' needs low <= high, got " & $lo & " and " & $hi)
  if x < lo: lo elif x > hi: hi else: x
""")

p.edit("nash.nim", "include 03f",
"""include "src/03e_binary.nim"
""",
"""include "src/03e_binary.nim"
include "src/03f_math.nim"
""")

# ---------------------------------------------------------------- 08b: registry
p.edit("src/08b_std_modules.nim", "register the integer functions in math",
""""floor", "ceil", "round", "trunc", "isNaN", "isInf", "degToRad", "radToDeg"
  ]
""",
""""floor", "ceil", "round", "trunc", "isNaN", "isInf", "degToRad", "radToDeg",
    "floorDiv", "floorMod", "euclDiv", "euclMod", "divmod", "gcd", "lcm", "sgn", "clamp", "isqrt"
  ]
""")

# ---------------------------------------------------------------- 09: typing
p.edit("src/09_typechecker_builtins.nim", "int argument helper",
"""proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int, viaModule = false): (bool, NType) =
""",
"""# One plain `int` argument of an integer math function (a sized integer needs int(x)).
proc mathIntArg(tc: TypeChecker, name: string, args: seq[Expr], i, line: int) =
  let t = tc.checkExpr(args[i])
  if not sameType(t, tInt):
    cfail("TypeError", "'" & name & "' argument " & $(i + 1) & " must be int, got " & $t, line, tc.curFile)

proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int, viaModule = false): (bool, NType) =
""")

p.edit("src/09_typechecker_builtins.nim", "type the integer functions",
"""  # Date & time (types and signatures: 04b_times.nim)
  of "now",""",
"""  of "floorDiv", "floorMod", "euclDiv", "euclMod", "gcd", "lcm":
    reqCount(2, 2)
    tc.mathIntArg(name, args, 0, line)
    tc.mathIntArg(name, args, 1, line)
    return (true, tInt)
  of "divmod":
    reqCount(2, 2)
    tc.mathIntArg(name, args, 0, line)
    tc.mathIntArg(name, args, 1, line)
    return (true, NType(kind: tkTuple, tupFields: @[("", tInt), ("", tInt)]))
  of "isqrt":
    reqCount(1, 1)
    tc.mathIntArg(name, args, 0, line)
    return (true, tInt)
  of "sgn":
    reqCount(1, 1)
    let t0 = argT(0)
    if not (sameType(t0, tInt) or sameType(t0, tFloat)):
      cfail("TypeError", "'sgn' requires an int or a float, got " & $t0, line, tc.curFile)
    return (true, tInt)
  of "clamp":
    reqCount(3, 3)
    var ts = @[argT(0), argT(1), argT(2)]
    if ts[0].kind == tkFloat or ts[1].kind == tkFloat or ts[2].kind == tkFloat:
      for i in 0 .. 2:
        if ts[i].kind == tkInt and intLitToFloat(args[i]): ts[i] = tFloat
    let want = (if ts[0].kind == tkFloat: tFloat else: tInt)
    for t in ts:
      if not sameType(t, want):
        cfail("TypeError", "'clamp' requires three ints or three floats, got " & $ts[0] & ", " & $ts[1] & " and " & $ts[2],
              line, tc.curFile)
    return (true, want)
  # Date & time (types and signatures: 04b_times.nim)
  of "now",""")

# ---------------------------------------------------------------- 13: run time
p.edit("src/13_vm_builtins.nim", "run the integer functions",
"""    # ---- Date & time (04b_times.nim) ----
    of "now",""",
"""    # ---- Integer math (section 23; the engine is 03f_math.nim, its MathIntError is caught at the end of evalBuiltin) ----
    of "floorDiv", "floorMod", "euclDiv", "euclMod", "gcd", "lcm":
      let a = av(0).vInt
      let b = av(1).vInt
      let n = case name
        of "floorDiv": miFloorDiv(a, b)
        of "floorMod": miFloorMod(a, b)
        of "euclDiv": miEuclDiv(a, b)
        of "euclMod": miEuclMod(a, b)
        of "gcd": miGcd(a, b)
        else: miLcm(a, b)
      return (true, Val(kind: vkInt, vInt: n))
    of "divmod":
      let a = av(0).vInt
      let b = av(1).vInt
      let (q, r) = miDivMod(a, b)
      return (true, Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: q)), ("", Val(kind: vkInt, vInt: r))])))
    of "isqrt":
      return (true, Val(kind: vkInt, vInt: miIsqrt(av(0).vInt)))
    of "sgn":
      let v = av(0)
      return (true, Val(kind: vkInt, vInt: (if v.kind == vkFloat: miSgnF(v.vFloat) else: miSgn(v.vInt))))
    of "clamp":
      let x = av(0)
      let lo = av(1)
      let hi = av(2)
      if x.kind == vkFloat: return (true, Val(kind: vkFloat, vFloat: miClampF(x.vFloat, lo.vFloat, hi.vFloat)))
      return (true, Val(kind: vkInt, vInt: miClamp(x.vInt, lo.vInt, hi.vInt)))
    # ---- Date & time (04b_times.nim) ----
    of "now",""")

p.edit("src/13_vm_builtins.nim", "turn MathIntError into the Nash exception",
"""  except BinError as be:
    rfail(be.msg, line, be.excName)
""",
"""  except BinError as be:
    rfail(be.msg, line, be.excName)
  except MathIntError as me:
    rfail(me.msg, line, me.excName)
""")

# ---------------------------------------------------------------- 16: names and docs
p.edit("src/16_runner_docs.nim", "NashBuiltinFuncs",
""""isNaN", "isInf", "degToRad", "radToDeg"
  ]
""",
""""isNaN", "isInf", "degToRad", "radToDeg",
    "floorDiv", "floorMod", "euclDiv", "euclMod", "divmod", "gcd", "lcm", "sgn", "clamp", "isqrt"
  ]
""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs rows",
"""desc: "Radians to degrees.")
]
""",
"""desc: "Radians to degrees."),
  BuiltinDoc(name: "floorDiv", sig: "floorDiv(a: int, b: int): int", category: "Math", desc: "Quotient rounded down: floorDiv(-7, 2) is -4. A zero divisor raises DivByZeroDefect."),
  BuiltinDoc(name: "floorMod", sig: "floorMod(a: int, b: int): int", category: "Math", desc: "Remainder of floorDiv, with the sign of the divisor: floorMod(-7, 2) is 1."),
  BuiltinDoc(name: "euclDiv", sig: "euclDiv(a: int, b: int): int", category: "Math", desc: "Euclidean quotient: a == b * euclDiv(a, b) + euclMod(a, b)."),
  BuiltinDoc(name: "euclMod", sig: "euclMod(a: int, b: int): int", category: "Math", desc: "Euclidean remainder, never negative: euclMod(-7, -2) is 1."),
  BuiltinDoc(name: "divmod", sig: "divmod(a: int, b: int): (int, int)", category: "Math", desc: "(a div b, a mod b): truncates toward zero like the operators, unlike Python: divmod(-7, 2) is (-3, -1)."),
  BuiltinDoc(name: "gcd", sig: "gcd(a: int, b: int): int", category: "Math", desc: "Greatest common divisor, never negative; gcd(0, 0) is 0. RangeDefect when it does not fit int."),
  BuiltinDoc(name: "lcm", sig: "lcm(a: int, b: int): int", category: "Math", desc: "Least common multiple, never negative; 0 when an argument is 0. RangeDefect when it does not fit int."),
  BuiltinDoc(name: "sgn", sig: "sgn(x: int | float): int", category: "Math", desc: "-1, 0 or 1 by the sign of x (0 for NaN)."),
  BuiltinDoc(name: "clamp", sig: "clamp(x: int | float, a: int | float, b: int | float): int | float", category: "Math", desc: "x limited to a .. b (three ints or three floats). RangeDefect when a > b."),
  BuiltinDoc(name: "isqrt", sig: "isqrt(n: int): int", category: "Math", desc: "Integer square root, rounded down. RangeDefect for a negative n.")
]
""")

# ---------------------------------------------------------------- 22: manual
p.edit("src/22_pager_manual.nim", "manual text",
"""  converts (sqrt(16)); an int variable does not (sqrt(float(n))). div and
  mod are unchanged.
""",
"""  converts (sqrt(16)); an int variable does not (sqrt(float(n))). div and
  mod are unchanged.
  Integers (also `import math`): floorDiv floorMod (round down), euclDiv
  euclMod (remainder >= 0), divmod(a, b) = (a div b, a mod b) (truncates,
  unlike Python), gcd lcm (never negative), isqrt, and on ints or floats
  sgn(x) (an int) and clamp(x, a, b). A zero divisor raises
  DivByZeroDefect; a result that does not fit, a negative isqrt argument
  or clamp bounds with a > b raise RangeDefect.
""")

# ---------------------------------------------------------------- tests
def test(name, desc, src, expected=None):
    p.new_file("tests/new/%s.nash" % name, desc, src)
    if expected is not None:
        p.new_file("tests/new/%s.expected" % name, desc + " (expected)", expected)


test("n490_math_division", "division sign tables",
"""import math

proc show(a: int, b: int) =
  echo a, " ", b, " | ", floorDiv(a, b), " ", floorMod(a, b), " | ", euclDiv(a, b), " ", euclMod(a, b)
  let (q, r) = divmod(a, b)
  echo "divmod ", q, " ", r

show(7, 2)
show(-7, 2)
show(7, -2)
show(-7, -2)
show(-6, 3)
show(0, -5)
show(5, -1)

let lo = -9223372036854775807 - 1
echo floorDiv(lo, -1), " ", floorMod(lo, -1)
echo euclDiv(-1, lo), " ", euclMod(-1, lo)
let seven = 7
echo seven.floorMod(-3)
""",
"""7 2 | 3 1 | 3 1
divmod 3 1
-7 2 | -4 1 | -4 1
divmod -3 -1
7 -2 | -4 -1 | -3 1
divmod -3 1
-7 -2 | 3 -1 | 4 1
divmod 3 -1
-6 3 | -2 0 | -2 0
divmod -2 0
0 -5 | 0 0 | 0 0
divmod 0 0
5 -1 | -5 0 | -5 0
divmod -5 0
-9223372036854775808 0
1 9223372036854775807
-2
""")

test("n491_math_int_errors", "exception types",
"""import math

let lo = -9223372036854775807 - 1
let hi = 9223372036854775807

try:
  discard floorDiv(1, 0)
except DivByZeroDefect:
  echo "floorDiv zero"
try:
  discard floorMod(1, 0)
except DivByZeroDefect:
  echo "floorMod zero"
try:
  discard euclDiv(1, 0)
except DivByZeroDefect:
  echo "euclDiv zero"
try:
  discard euclMod(1, 0)
except DivByZeroDefect:
  echo "euclMod zero"
try:
  discard divmod(1, 0)
except DivByZeroDefect:
  echo "divmod zero"
try:
  discard gcd(lo, 0)
except RangeDefect:
  echo "gcd overflow"
try:
  discard gcd(lo, lo)
except RangeDefect:
  echo "gcd overflow 2"
try:
  discard lcm(hi, 2)
except RangeDefect:
  echo "lcm overflow"
try:
  discard lcm(lo, 1)
except RangeDefect:
  echo "lcm overflow 2"
try:
  discard isqrt(-1)
except RangeDefect:
  echo "isqrt negative"
try:
  discard clamp(1, 5, 0)
except RangeDefect:
  echo "clamp reversed"
try:
  discard clamp(1.0, NaN, 2.0)
except RangeDefect:
  echo "clamp NaN bound"
""",
"""floorDiv zero
floorMod zero
euclDiv zero
euclMod zero
divmod zero
gcd overflow
gcd overflow 2
lcm overflow
lcm overflow 2
isqrt negative
clamp reversed
clamp NaN bound
""")

test("n492_math_gcd_clamp", "gcd lcm isqrt sgn clamp",
"""import math

echo gcd(12, 18), " ", gcd(-12, 18), " ", gcd(12, -18), " ", gcd(0, 5), " ", gcd(-7, 0), " ", gcd(0, 0), " ", gcd(17, 5)
echo lcm(4, 6), " ", lcm(-4, 6), " ", lcm(0, 5), " ", lcm(7, 7), " ", lcm(21, 6)
let lo = -9223372036854775807 - 1
echo gcd(lo, 2)
echo isqrt(0), " ", isqrt(1), " ", isqrt(3), " ", isqrt(4), " ", isqrt(15), " ", isqrt(16)
echo isqrt(1000000000000000000), " ", isqrt(9223372036854775807)
echo sgn(-5), " ", sgn(0), " ", sgn(9), " ", sgn(-2.5), " ", sgn(NaN), " ", sgn(NegInf)
echo clamp(5, 0, 10), " ", clamp(-5, 0, 10), " ", clamp(15, 0, 10), " ", clamp(3, 3, 3)
echo clamp(2.5, 0, 1), " ", clamp(0.5, 0.0, 1.0), " ", isNaN(clamp(NaN, 0.0, 1.0))
""",
"""6 6 6 5 7 0 1
12 12 0 7 42
2
0 1 1 2 3 4
1000000000 3037000499
-1 0 1 -1 0 -1
5 0 10 3
1.0 0.5 true
""")

test("n493_math_int_float_arg", "float argument of an integer function",
"""# expect-error: 'floorDiv' argument 1 must be int, got float
import math
echo floorDiv(7.0, 2)
""")

test("n493b_math_clamp_mixed", "clamp with a non-literal int beside floats",
"""# expect-error: 'clamp' requires three ints or three floats
import math
let n = 3
echo clamp(n, 0.0, 1.0)
""")

test("n494_math_int_gate", "needs import math",
"""# expect-error: builtin of module 'math'
echo gcd(4, 6)
""")

test("n494b_math_int_user_proc", "a user proc of the same name wins",
"""import math

proc gcd(a: int, b: int): string = "mine"

echo gcd(1, 2)
echo math.gcd(12, 18)
""",
"""mine
6
""")

# ---------------------------------------------------------------- docs
p.edit("ARCHITECTURE.md", "revision", "**Revision 119** (2026-12-16).", "**Revision 120** (2026-12-16).")
p.edit("ARCHITECTURE.md", "repository layout: 03f",
"""src/04_types_ast.nim          # NType""",
"""src/03f_math.nim              # integer math: floored / Euclidean division, gcd, lcm, isqrt, clamp (pure Nim, section 23)
src/04_types_ast.nim          # NType""")

ROADMAP = "docs/roadmaps/23-math-random-stats.md"
p.edit(ROADMAP, "status: M1 green",
"""delivered (rev 119, base `fb8bb3e`, branch `math_random_stat`; NOT built or run) | n480-n489d |""",
"""green (rev 119, base `fb8bb3e`, branch `math_random_stat`): built, 405 passed, 0 failed, check_sync in sync (48 / 355 / 361) | n480-n489d |""")
p.edit(ROADMAP, "status: M2 delivered",
"""| M2 | `math-2-int` | not started | n490-n494 | |""",
"""| M2 | `math-2-int` | delivered (rev 120; NOT built or run) | n490-n494b | 23.9 |""")
p.edit(ROADMAP, "notes for the next sessions",
"""(6) `-d:release` overflow checking for `abs(int)`.
""",
"""(6) `-d:release` overflow checking for `abs(int)`.
* **M1 result.** Built and green (405 passed): the assumptions (1) to (4) above held as far as the n480-n489d tests cover them.
* **M2 (rev 120).** Not compiled as part of Nash. The engine is `src/03f_math.nim` (`mi*` procs, `MathIntError` turned into the Nash exception at the end of `evalBuiltin`); F1 / S1 may follow the same pattern. Names added to `math`: `floorDiv floorMod euclDiv euclMod divmod gcd lcm sgn clamp isqrt`. Decisions: `sgn` returns int (0 for NaN); `clamp` takes three ints or three floats, raises `RangeDefect` when `a > b` or a float bound is NaN, and keeps a NaN `x`; `isqrt` of a negative number raises `RangeDefect`; a divisor of -1 is handled without the CPU division (`low(int)` wraps). Not checked: how the operators `div` / `mod` treat `low(int)` with -1 (14 was not in the pack).
""")


# docs/STATUS.md and docs/HISTORY.md were not in the pack: their anchors are taken from the files as they are now.
def read_text(path):
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read()


def root_dir():
    for i, a in enumerate(sys.argv):
        if a == "--root" and i + 1 < len(sys.argv):
            return sys.argv[i + 1]
        if a.startswith("--root="):
            return a[7:]
    return "."


def unique_tail(text):
    lines = text.splitlines(True)
    for n in range(1, len(lines) + 1):
        tail = "".join(lines[-n:])
        if tail.strip() and text.count(tail) == 1:
            return tail
    return text


def append_to(path, desc, block):
    text = read_text(os.path.join(root_dir(), path))
    tail = unique_tail(text)
    if not tail:
        sys.exit("%s is missing or empty (run from the repository root)" % path)
    p.edit(path, desc, tail, tail + ("" if tail.endswith("\n") else "\n") + block)


VERIFIED = ("M1 `math-1-float` (rev 119): `run_tests.py` 405 passed, 0 failed, 0 skipped; `check_sync.py` in sync "
            "(48 lexer words, 355 builtins typed, 361 documented rows).")
status_text = read_text(os.path.join(root_dir(), "docs/STATUS.md"))
heading = re.search(r"^.*Last verified state.*\n", status_text, re.M | re.I)
if heading and status_text.count(heading.group(0)) == 1:
    h = heading.group(0)
    p.edit("docs/STATUS.md", "last verified state", h, h + "\n" + VERIFIED + "\n\n")
else:
    append_to("docs/STATUS.md", "last verified state (appended)", "\n## Last verified state\n\n" + VERIFIED + "\n")

append_to("docs/HISTORY.md", "history entry",
          "\n* **Rev 120** (2026-12-16), `math-2-int`: integer functions of `math` (`floorDiv floorMod euclDiv euclMod divmod gcd "
          "lcm sgn clamp isqrt`, new file `src/03f_math.nim`, tests n490-n494b); records the green M1 run (405 passed).\n")

p.run()
