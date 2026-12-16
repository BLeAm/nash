# ==============================================================================
# 3g. Random numbers: xoshiro256** seeded through SplitMix64 (pure Nim, section 23)
# ==============================================================================
# NOTE(design): like 03e / 03f this file knows no Nash type. A seeded sequence is part of the language (tests n500-n503): changing
# any step here changes what `randomize(seed)` gives. std/random is not used. Not cryptographic.

var rngState: array[4, uint64]     # INVARIANT: never all zero once seeded (four SplitMix64 outputs)
var rngSeeded = false
# The polar method makes two normal values per accepted pair; the second one waits here. INVARIANT: rngSeed clears it, so
# `randomize(s)` always restarts the SAME gauss sequence (D8). The cached value costs no draw from the generator.
var rngSpare = 0.0
var rngHasSpare = false

proc rngSplitMix(x: var uint64): uint64 =
  x = x + 0x9E3779B97F4A7C15'u64
  var z = x
  z = (z xor (z shr 30)) * 0xBF58476D1CE4E5B9'u64
  z = (z xor (z shr 27)) * 0x94D049BB133111EB'u64
  z xor (z shr 31)

proc rngSeed(seed: uint64) =
  var x = seed
  for i in 0 .. 3: rngState[i] = rngSplitMix(x)
  rngSeeded = true
  rngHasSpare = false

# The default seed: wall clock, monotonic clock and process id, each mixed through SplitMix64.
proc rngSeedFromClock() =
  let t = times.getTime()
  var x = cast[uint64](t.toUnix) * 1_000_000_000'u64 + uint64(t.nanosecond)
  x = rngSplitMix(x) xor cast[uint64](monotimes.getMonoTime().ticks)
  x = rngSplitMix(x) xor uint64(os.getCurrentProcessId())
  rngSeed(rngSplitMix(x))

proc rngRotl(x: uint64, k: int): uint64 {.inline.} = (x shl k) or (x shr (64 - k))

proc rngNext(): uint64 =
  if not rngSeeded: rngSeedFromClock()
  result = rngRotl(rngState[1] * 5'u64, 7) * 9'u64
  let t = rngState[1] shl 17
  rngState[2] = rngState[2] xor rngState[0]
  rngState[3] = rngState[3] xor rngState[1]
  rngState[1] = rngState[1] xor rngState[2]
  rngState[0] = rngState[0] xor rngState[3]
  rngState[2] = rngState[2] xor t
  rngState[3] = rngRotl(rngState[3], 45)

# Uniform in [0, n) by rejection (no modulo bias). `n == 0` stands for 2^64: every draw.
proc rngBelow(n: uint64): uint64 =
  if n == 0'u64: return rngNext()
  let threshold = (0'u64 - n) mod n
  while true:
    let r = rngNext()
    if r >= threshold: return r mod n

# Uniform in the closed range a .. b (the caller checks a <= b); the width is computed in uint64, so low(int) .. high(int) works.
proc rngRange(a, b: int): int =
  let n = cast[uint64](b) - cast[uint64](a) + 1'u64
  cast[int](cast[uint64](a) + rngBelow(n))

# Uniform in [0, 1): the top 53 bits of one draw.
proc rngFloat(): float =
  float(rngNext() shr 11) * (1.0 / 9007199254740992.0)

# libm, bound here under their own names (13 binds the same C functions as nmcLog / nmcSqrt, but 13 comes after this file).
proc rngLog(x: cdouble): cdouble {.importc: "log", header: "<math.h>".}
proc rngSqrt(x: cdouble): cdouble {.importc: "sqrt", header: "<math.h>".}

# Standard normal value, Marsaglia polar method. INVARIANT (part of the seeded sequence, like the draw order of shuffle):
# one accepted pair is u = 2 * rngFloat() - 1 then v = 2 * rngFloat() - 1 with 0 < u*u + v*v < 1; the first call returns u * m,
# the next call returns the cached v * m without drawing, with m = sqrt(-2 * ln(s) / s). `ln` comes from libm, so the last
# digits may differ between machines (sqrt is exact); the generator itself stays bit-reproducible.
proc rngGauss(): float =
  if rngHasSpare:
    rngHasSpare = false
    return rngSpare
  var u, v, s: float
  while true:
    u = 2.0 * rngFloat() - 1.0
    v = 2.0 * rngFloat() - 1.0
    s = u * u + v * v
    if s > 0.0 and s < 1.0: break
  let m = float(rngSqrt(-2.0 * float(rngLog(s)) / s))
  rngSpare = v * m
  rngHasSpare = true
  u * m
