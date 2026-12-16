# ==============================================================================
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
