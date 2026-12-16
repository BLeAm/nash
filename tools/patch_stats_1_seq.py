#!/usr/bin/env python3
"""
Section 23 round S1 `stats-1-seq`: native module `stats`; `sum`, `min`, `max` over a seq are core (D15, confirmed).
Base: branch math_random_stat, hash 167e0ef.
Run from the repository root:  python3 tools/patch_stats_1_seq.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("stats-1-seq", title="module stats: numeric functions over seq[int] / seq[float]")

# ---- engine ----
p.new_file("src/05b_stats.nim", "numeric loops over seqs", r'''# ==============================================================================
# 3b. Numeric loops over seq[int] / seq[float] (section 23, round S1; module `stats`)
# ==============================================================================
# CONTRACT(05b->13): elements are read through the seq accessors of 05 only (invariant 17); 09 admits exactly seq[int] and seq[float].
# INVARIANT(D11): summation is plain left to right; int results wrap like the operators.
# NOTE(design): before 13 in the include order, because evalBuiltin calls these (section 3).

proc stNum(v: Val): float {.inline.} =
  if v.kind == vkFloat: v.vFloat else: float(v.vInt)

proc stAdd(a, b: int): int {.inline.} = cast[int](cast[uint](a) + cast[uint](b))
proc stMul(a, b: int): int {.inline.} = cast[int](cast[uint](a) * cast[uint](b))
proc stFloatVal(x: float): Val {.inline.} = Val(kind: vkFloat, vFloat: x)
proc stIntVal(x: int): Val {.inline.} = Val(kind: vkInt, vInt: x)

# The static element type decides between int and float, so an empty seq[float] gives 0.0.
proc stIsFloat(e: Expr): bool =
  not e.typ.isNil and e.typ.kind == tkSeq and not e.typ.seqElem.isNil and e.typ.seqElem.kind == tkFloat

proc stNeedItems(s: SeqRef, name: string, line: int) =
  if sqLen(s) == 0: rfail(name & " of an empty seq", line, "ValueError")

proc stSum(s: SeqRef, isFloat: bool): Val =
  if isFloat:
    var t = 0.0
    sqEach(s, x): t = t + stNum(x)
    return stFloatVal(t)
  var n = 0
  sqEach(s, x): n = stAdd(n, x.vInt)
  stIntVal(n)

proc stProd(s: SeqRef, isFloat: bool): Val =
  if isFloat:
    var t = 1.0
    sqEach(s, x): t = t * stNum(x)
    return stFloatVal(t)
  var n = 1
  sqEach(s, x): n = stMul(n, x.vInt)
  stIntVal(n)

# Index of the first minimum / maximum. For floats the first NaN wins, so min / max / argmin / argmax propagate NaN.
proc stExtreme(s: SeqRef, isFloat, wantMax: bool, name: string, line: int): int =
  stNeedItems(s, name, line)
  result = 0
  if isFloat:
    var best = stNum(sqGet(s, 0))
    for i in 1 ..< sqLen(s):
      if best != best: return
      let x = stNum(sqGet(s, i))
      if x != x or (if wantMax: x > best else: x < best):
        best = x
        result = i
  else:
    var best = sqGet(s, 0).vInt
    for i in 1 ..< sqLen(s):
      let x = sqGet(s, i).vInt
      if (if wantMax: x > best else: x < best):
        best = x
        result = i

proc stMean(s: SeqRef, line: int): float =
  stNeedItems(s, "mean", line)
  var t = 0.0
  sqEach(s, x): t = t + stNum(x)
  t / float(sqLen(s))

# Sorts a copy: the argument is not changed. A NaN element gives NaN (a sort with NaN has no defined order).
proc stMedian(s: SeqRef, line: int): float =
  stNeedItems(s, "median", line)
  var xs = newSeqOfCap[float](sqLen(s))
  sqEach(s, x):
    let f = stNum(x)
    if f != f: return f
    xs.add(f)
  xs.sort()
  let m = xs.len div 2
  if (xs.len and 1) == 1: result = xs[m]
  else: result = xs[m - 1] / 2.0 + xs[m] / 2.0      # halves first: no overflow

# Welford's one-pass update; `sample` divides by n - 1.
proc stVariance(s: SeqRef, sample: bool, name: string, line: int): float =
  stNeedItems(s, name, line)
  if sample and sqLen(s) < 2: rfail(name & " needs at least two elements", line, "ValueError")
  var n = 0
  var mean = 0.0
  var m2 = 0.0
  sqEach(s, x):
    inc n
    let f = stNum(x)
    let d = f - mean
    mean = mean + d / float(n)
    m2 = m2 + d * (f - mean)
  m2 / float(if sample: n - 1 else: n)

proc stDot(a, b: SeqRef, isFloat: bool, line: int): Val =
  if sqLen(a) != sqLen(b):
    rfail("dot: the lengths differ (" & $sqLen(a) & " and " & $sqLen(b) & ")", line, "ValueError")
  if isFloat:
    var t = 0.0
    for i in 0 ..< sqLen(a): t = t + stNum(sqGet(a, i)) * stNum(sqGet(b, i))
    return stFloatVal(t)
  var n = 0
  for i in 0 ..< sqLen(a): n = stAdd(n, stMul(sqGet(a, i).vInt, sqGet(b, i).vInt))
  stIntVal(n)

proc stCumsum(s: SeqRef, isFloat: bool): Val =
  var res = newSeqOfCap[Val](sqLen(s))
  if isFloat:
    var t = 0.0
    sqEach(s, x):
      t = t + stNum(x)
      res.add(stFloatVal(t))
  else:
    var n = 0
    sqEach(s, x):
      n = stAdd(n, x.vInt)
      res.add(stIntVal(n))
  newSeqVal(res)

proc stLinspace(a, b: float, n: int, endpoint: bool, line: int): Val =
  if n < 0: rfail("linspace: n must be >= 0, got " & $n, line, "ValueError")
  var res = newSeqOfCap[Val](n)
  if n == 1: res.add(stFloatVal(a))
  elif n > 1:
    let step = (b - a) / float(if endpoint: n - 1 else: n)
    for i in 0 ..< n: res.add(stFloatVal(a + float(i) * step))
    if endpoint: res[n - 1] = stFloatVal(b)
  newSeqVal(res)
''')

p.edit("nash.nim", "include the engine",
'include "src/05_values_json.nim"\n',
'include "src/05_values_json.nim"\ninclude "src/05b_stats.nim"\n')

# ---- registry (08b) ----
F = "src/08b_std_modules.nim"
p.edit(F, "stats table",
'  NativeRandomBuiltins = ["randomize", "rand", "sample", "shuffle"]\n',
'''  NativeRandomBuiltins = ["randomize", "rand", "sample", "shuffle"]
  # Section 23 (round S1), BuiltinDocs category "Stats". `sum`, `min`, `max` over a seq are core on purpose (D15): listing them
  # here would hide the scalar `min` / `max` behind `import stats`.
  NativeStatsBuiltins = ["prod", "mean", "median", "variance", "varianceS", "stddev", "stddevS", "dot", "cumsum",
                         "linspace", "argmin", "argmax"]
''')
p.edit(F, "module names", '  @["times", "json", "html", "math", "random"]\n', '  @["times", "json", "html", "math", "random", "stats"]\n')
p.edit(F, "members", '  of "random": @NativeRandomBuiltins\n', '  of "random": @NativeRandomBuiltins\n  of "stats": @NativeStatsBuiltins\n')
p.edit(F, "owner", '  if name in NativeRandomBuiltins: return "random"\n',
       '  if name in NativeRandomBuiltins: return "random"\n  if name in NativeStatsBuiltins: return "stats"\n')
p.edit(F, "resolve", '  if cand in ["times", "json", "html", "math", "random"]: return cand\n',
       '  if cand in ["times", "json", "html", "math", "random", "stats"]: return cand\n')

# ---- typing (09) ----
F = "src/09_typechecker_builtins.nim"
p.edit(F, "seq argument helper",
'proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int, viaModule = false): (bool, NType) =\n',
'''# The element type (int or float) of a seq argument of the numeric seq builtins (section 23, round S1).
proc statsSeqArg(tc: TypeChecker, name: string, args: seq[Expr], i, line: int): NType =
  let t = tc.checkExpr(args[i])
  if t.kind == tkSeq and not t.seqElem.isNil:
    if sameType(t.seqElem, tInt): return tInt
    if sameType(t.seqElem, tFloat): return tFloat
  cfail("TypeError", "'" & name & "' requires seq[int] or seq[float], got " & $t, line, tc.curFile)

proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int, viaModule = false): (bool, NType) =
''')
p.edit(F, "min / max of a seq",
'''  of "min", "max":
    reqCount(2, 2)
    var t0 = argT(0)
''',
'''  of "min", "max":
    reqCount(1, 2)
    if args.len == 1: return (true, tc.statsSeqArg(name, args, 0, line))
    var t0 = argT(0)
''')
p.edit(F, "stats builtins",
'  # Date & time (types and signatures: 04b_times.nim)\n',
'''  # Numeric seq builtins (section 23, round S1): `sum` is core, the others belong to module `stats`
  of "sum", "prod", "cumsum", "argmin", "argmax", "mean", "median", "variance", "varianceS", "stddev", "stddevS":
    reqCount(1, 1)
    let elemT = tc.statsSeqArg(name, args, 0, line)
    if name == "sum" or name == "prod": return (true, elemT)
    if name == "cumsum": return (true, NType(kind: tkSeq, seqElem: elemT))
    if name == "argmin" or name == "argmax": return (true, tInt)
    return (true, tFloat)
  of "dot":
    reqCount(2, 2)
    let t0 = tc.statsSeqArg(name, args, 0, line)
    let t1 = tc.statsSeqArg(name, args, 1, line)
    if not sameType(t0, t1):
      cfail("TypeError", "'dot' requires two seqs of the same element type, got " & $t0 & " and " & $t1, line, tc.curFile)
    return (true, t0)
  of "linspace":
    reqCount(3, 4)
    tc.mathFloatArg(name, args, 0, line)
    tc.mathFloatArg(name, args, 1, line)
    tc.mathIntArg(name, args, 2, line)
    if args.len == 4 and not sameType(argT(3), tBool):
      cfail("TypeError", "'linspace' endpoint must be bool", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tFloat))
  # Date & time (types and signatures: 04b_times.nim)
''')

# ---- runtime (13) ----
F = "src/13_vm_builtins.nim"
p.edit(F, "min / max of a seq",
'''    of "min", "max":
      let a = av(0)
      let b = av(1)
''',
'''    of "min", "max":
      if args.len == 1:
        let s = av(0).vSeq
        return (true, sqGet(s, stExtreme(s, stIsFloat(args[0]), name == "max", name, line)))
      let a = av(0)
      let b = av(1)
''')
p.edit(F, "stats runtime",
'    # ---- Integer math (section 23; the engine is 03f_math.nim, its MathIntError is caught at the end of evalBuiltin) ----\n',
'''    # ---- numeric seq builtins (section 23, round S1; the engine is 05b_stats.nim) ----
    of "sum":
      return (true, stSum(av(0).vSeq, stIsFloat(args[0])))
    of "prod":
      return (true, stProd(av(0).vSeq, stIsFloat(args[0])))
    of "cumsum":
      return (true, stCumsum(av(0).vSeq, stIsFloat(args[0])))
    of "argmin", "argmax":
      return (true, stIntVal(stExtreme(av(0).vSeq, stIsFloat(args[0]), name == "argmax", name, line)))
    of "mean":
      return (true, stFloatVal(stMean(av(0).vSeq, line)))
    of "median":
      return (true, stFloatVal(stMedian(av(0).vSeq, line)))
    of "variance", "varianceS":
      return (true, stFloatVal(stVariance(av(0).vSeq, name == "varianceS", name, line)))
    of "stddev", "stddevS":
      return (true, stFloatVal(nmcSqrt(stVariance(av(0).vSeq, name == "stddevS", name, line))))
    of "dot":
      let a = av(0)
      let b = av(1)
      return (true, stDot(a.vSeq, b.vSeq, stIsFloat(args[0]) or stIsFloat(args[1]), line))
    of "linspace":
      let a = av(0).vFloat
      let b = av(1).vFloat
      let n = av(2).vInt
      let endpoint = args.len < 4 or av(3).vBool
      return (true, stLinspace(a, b, n, endpoint, line))
    # ---- Integer math (section 23; the engine is 03f_math.nim, its MathIntError is caught at the end of evalBuiltin) ----
''')

# ---- docs rows (16) ----
F = "src/16_runner_docs.nim"
p.edit(F, "completion names",
'    "randomize", "rand", "sample", "shuffle"\n  ]\n',
'''    "randomize", "rand", "sample", "shuffle",
    "sum", "prod", "mean", "median", "variance", "varianceS", "stddev", "stddevS", "dot", "cumsum", "linspace", "argmin", "argmax"
  ]
''')
p.edit(F, "min row",
'  BuiltinDoc(name: "min", sig: "min(a: int | float, b: int | float): int | float", category: "Numbers", desc: "Smaller of two ints or two floats (an int literal converts to float); NaN if an argument is NaN."),\n',
'  BuiltinDoc(name: "min", sig: "min(a: int | float | seq[T], b: int | float): int | float", category: "Numbers", desc: "Smaller of two ints or two floats (an int literal converts to float), or min(xs) of a seq[int] / seq[float] (empty: ValueError). NaN if a value is NaN. No import."),\n')
p.edit(F, "max and sum rows",
'  BuiltinDoc(name: "max", sig: "max(a: int | float, b: int | float): int | float", category: "Numbers", desc: "Larger of two ints or two floats (an int literal converts to float); NaN if an argument is NaN."),\n',
'''  BuiltinDoc(name: "max", sig: "max(a: int | float | seq[T], b: int | float): int | float", category: "Numbers", desc: "Larger of two ints or two floats (an int literal converts to float), or max(xs) of a seq[int] / seq[float] (empty: ValueError). NaN if a value is NaN. No import."),
  BuiltinDoc(name: "sum", sig: "sum(xs: seq[int] | seq[float]): int | float", category: "Numbers", desc: "Sum from left to right (no import); 0 or 0.0 for an empty seq. An int sum wraps like +."),
''')
p.edit(F, "stats rows",
'desc: "Integer square root, rounded down. RangeDefect for a negative n.")\n]\n',
'''desc: "Integer square root, rounded down. RangeDefect for a negative n."),
  BuiltinDoc(name: "prod", sig: "prod(xs: seq[int] | seq[float]): int | float", category: "Stats", desc: "Product of the elements; 1 or 1.0 for an empty seq. An int product wraps like *."),
  BuiltinDoc(name: "mean", sig: "mean(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Arithmetic mean. ValueError for an empty seq."),
  BuiltinDoc(name: "median", sig: "median(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Middle value of a sorted copy (xs is not changed); the average of the two middle values for an even length. NaN if an element is NaN. ValueError for an empty seq."),
  BuiltinDoc(name: "variance", sig: "variance(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Population variance (divides by n). ValueError for an empty seq."),
  BuiltinDoc(name: "varianceS", sig: "varianceS(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Sample variance (divides by n - 1). ValueError for fewer than two elements."),
  BuiltinDoc(name: "stddev", sig: "stddev(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Population standard deviation. ValueError for an empty seq."),
  BuiltinDoc(name: "stddevS", sig: "stddevS(xs: seq[int] | seq[float]): float", category: "Stats", desc: "Sample standard deviation. ValueError for fewer than two elements."),
  BuiltinDoc(name: "dot", sig: "dot(a: seq[int] | seq[float], b: seq[int] | seq[float]): int | float", category: "Stats", desc: "Sum of a[i] * b[i]; both seqs have the same element type. ValueError when the lengths differ."),
  BuiltinDoc(name: "cumsum", sig: "cumsum(xs: seq[int] | seq[float]): seq[int] | seq[float]", category: "Stats", desc: "Running sums as a new seq of the same element type."),
  BuiltinDoc(name: "linspace", sig: "linspace(a: float, b: float, n: int, endpoint: bool = true): seq[float]", category: "Stats", desc: "n evenly spaced values from a to b; with endpoint the last one is exactly b, without it b is left out. n = 1 gives @[a]; a negative n is a ValueError."),
  BuiltinDoc(name: "argmin", sig: "argmin(xs: seq[int] | seq[float]): int", category: "Stats", desc: "Index of the first smallest element (of the first NaN if there is one). ValueError for an empty seq."),
  BuiltinDoc(name: "argmax", sig: "argmax(xs: seq[int] | seq[float]): int", category: "Stats", desc: "Index of the first largest element (of the first NaN if there is one). ValueError for an empty seq.")
]
''')

# ---- check 7 ----
F = "tools/check_sync.py"
p.edit(F, "Stats category",
'        "Random": ("random", "NativeRandomBuiltins"),\n',
'        "Random": ("random", "NativeRandomBuiltins"),\n        "Stats": ("stats", "NativeStatsBuiltins"),\n')
p.edit(F, "docstring", '"JSON", "Math" is in the corresponding table in', '"JSON", "Math", "Random", "Stats" is in the corresponding table in')

# ---- manual (22) ----
F = "src/22_pager_manual.nim"
p.edit(F, "stats paragraph",
'  supported, and the generator (xoshiro256**) is not for secrets.\n',
'''  supported, and the generator (xoshiro256**) is not for secrets.
  Statistics on a seq[int] or seq[float]: sum(xs), min(xs) and max(xs)
  need no import. `import stats` adds prod cumsum (same element type),
  dot(a, b), argmin argmax (an index), linspace(a, b, n, endpoint = true)
  and, as floats, mean median variance stddev (population) and varianceS
  stddevS (sample, n - 1). An empty seq is a ValueError, except for sum
  (0), prod (1) and cumsum (empty). int sums wrap. A NaN element makes
  min, max and median NaN; argmin and argmax give its index.
''')
p.edit(F, "native list",
'''  Native         times, json, html, math and random are native: no file is
                 read. Their builtins, types and constants need an import.
''',
'''  Native         times, json, html, math, random and stats are native: no
                 file is read. Their builtins, types and constants need an
                 import.
''')

# ---- tests ----
def test(name, src, expected=None):
    p.new_file("tests/new/%s.nash" % name, "test", src)
    if expected is not None:
        p.new_file("tests/new/%s.expected" % name, "expected output", expected)

test("n510_stats_basic", '''import stats
let xs = @[1.0, 2.0, 3.0, 4.0]
echo mean(xs), " ", median(xs), " ", variance(xs)
echo formatFloat(varianceS(xs), ffDecimal, 6)
echo sum(xs), " ", prod(xs), " ", min(xs), " ", max(xs)
''', '''2.5 2.5 1.25
1.666667
10.0 24.0 1.0 4.0
''')

test("n511_stats_spread", '''import stats
let xs = @[2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
echo stddev(xs)
echo formatFloat(stddevS(xs), ffDecimal, 6)
echo variance(@[7.0]), " ", median(@[3.0, 1.0, 2.0])
''', '''2.0
2.138090
0.0 2.0
''')

test("n512_stats_int", '''import stats
let ys = @[3, 1, 2]
echo sum(ys), " ", prod(ys), " ", min(ys), " ", max(ys)
echo mean(ys), " ", median(ys), " ", ys
echo cumsum(@[1, 2, 3]), " ", cumsum(@[0.5, 0.25])
echo dot(@[1, 2, 3], @[4, 5, 6]), " ", dot(@[1.5, 2.0], @[2.0, 0.5])
echo sum(@[9223372036854775807, 1])
''', '''6 6 1 3
2.0 2.0 @[3, 1, 2]
@[1, 3, 6] @[0.5, 0.75]
32 4.0
-9223372036854775808
''')

test("n513_stats_linspace", '''import stats
echo linspace(0.0, 1.0, 5)
echo linspace(0.0, 1.0, 4, endpoint = false)
echo linspace(2.0, 9.0, 1), " ", len(linspace(0.0, 1.0, 0))
echo linspace(0, 10, 3)
''', '''@[0.0, 0.25, 0.5, 0.75, 1.0]
@[0.0, 0.25, 0.5, 0.75]
@[2.0] 0
@[0.0, 5.0, 10.0]
''')

test("n514_stats_arg_nan", '''import math, stats
echo argmin(@[3, 1, 2, 1]), " ", argmax(@[3, 1, 3])
let ws = @[1.0, NaN, 0.5]
echo min(ws), " ", max(ws), " ", median(ws)
echo argmin(ws), " ", argmax(ws)
''', '''1 0
nan nan nan
1 1
''')

test("n515_stats_empty", '''import stats
var e: seq[float] = @[]
var ei: seq[int] = @[]
echo sum(e), " ", sum(ei), " ", prod(e), " ", prod(ei), " ", len(cumsum(e))
try:
  echo mean(e)
except ValueError as err:
  echo err.msg
try:
  echo min(ei)
except ValueError as err:
  echo err.msg
try:
  echo varianceS(@[1.0])
except ValueError as err:
  echo err.msg
try:
  echo dot(@[1, 2], @[1])
except ValueError as err:
  echo err.msg
try:
  echo linspace(0.0, 1.0, -1)
except ValueError as err:
  echo err.msg
''', '''0.0 0 1.0 1 0
mean of an empty seq
min of an empty seq
varianceS needs at least two elements
dot: the lengths differ (2 and 1)
linspace: n must be >= 0, got -1
''')

test("n516_stats_user_proc", '''import stats
proc mean(xs: seq[float]): string = "mine"
let xs = @[1.0, 3.0]
echo mean(xs), " ", stats.mean(xs)
echo xs.sum(), " ", xs.median()
''', '''mine 2.0
4.0 2.0
''')

test("n517_stats_gate", '''# expect-error: builtin of module 'stats': add 'import stats'
echo mean(@[1.0])
''')
test("n518_stats_type", '''# expect-error: requires seq[int] or seq[float]
echo sum(@["a"])
''')
test("n519_stats_dot_type", '''# expect-error: two seqs of the same element type
import stats
echo dot(@[1], @[1.0])
''')

p.new_file("tests/bench/stats_loop.nash", "bench: sum and mean over 1000000 floats", '''import stats
var xs: seq[float] = @[]
for i in 0..<1000000:
  xs.add(float(i))
var total = 0.0
for k in 0..<20:
  total += sum(xs) + mean(xs)
echo total
''')

# ---- docs ----
p.edit("ARCHITECTURE.md", "revision", "**Revision 125** (2026-12-16).", "**Revision 126** (2026-12-17).")
p.edit("ARCHITECTURE.md", "layout",
"src/05_values_json.nim        # value helpers, valToStr, cloning, JSON\n",
"src/05_values_json.nim        # value helpers, valToStr, cloning, JSON\nsrc/05b_stats.nim             # numeric loops over seq[int] / seq[float] (module `stats`, section 23)\n")
p.edit("docs/HISTORY.md", "history",
"R1 and F1b are green (434 passed, 0 failed, 0 skipped; check_sync 48 / 370 / 376).\n",
"R1 and F1b are green (434 passed, 0 failed, 0 skipped; check_sync 48 / 370 / 376).\n* **Rev 126** (2026-12-17), `stats-1-seq` (round S1; base `167e0ef`): module `stats`, new file `src/05b_stats.nim`; `sum` and one-argument `min` / `max` are core; tests n510-n519, bench `tests/bench/stats_loop.nash`. Not built by the author.\n")
F = "docs/roadmaps/23-math-random-stats.md"
p.edit(F, "status",
"| S1 | `stats-1-seq` | not started | n510-n519 | |\n",
"| S1 | `stats-1-seq` | delivered (rev 126), not yet confirmed green | n510-n519 | 23.9; bench `tests/bench/stats_loop.nash` |\n")
p.edit(F, "notes",
"Shell interpolation is unchanged.\n",
"""Shell interpolation is unchanged.
* **S1 (rev 126).** Maintainer confirmed D15: `sum`, `min(xs)`, `max(xs)` are core and are NOT members of `stats` (so `stats.sum` does not exist). The engine is `src/05b_stats.nim`, not `13b`: `evalBuiltin` (13) calls it, so it must be included before 13. Choices D11 did not cover: `dot` of two int seqs is an int; `median` is NaN if an element is NaN; `argmin` / `argmax` give the index of the first NaN. `min(x)` with one non-seq argument is now a TypeError about the seq type (before: argument count). A named call of the seq form (`min(a = xs)`) is not supported or tested. Expected `check_sync`: 48 / 383 / 389.
""")

p.run()
