# ==============================================================================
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
