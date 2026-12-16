#!/usr/bin/env python3
"""
rand-2-gauss (section 23, round R2): `gauss(mu = 0.0, sigma = 1.0): float` in module `random`.

Run from the repository root:
    python3 tools/patch_rand2_gauss.py --dry-run        then without the flag.
Base: branch math_random_stat, hash 167e0ef (rev 127). Not built or run by the author (the assistant cannot run Nim).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("rand-2-gauss",
          title="random.gauss(mu, sigma): normal distribution (Marsaglia polar method), tests n520-n527, docs rev 128",
          requires=[])

# ---------------------------------------------------------------- engine (src/03g_random.nim)
p.edit("src/03g_random.nim", "state of the cached second value of the polar method",
"""var rngSeeded = false
""",
"""var rngSeeded = false
# The polar method makes two normal values per accepted pair; the second one waits here. INVARIANT: rngSeed clears it, so
# `randomize(s)` always restarts the SAME gauss sequence (D8). The cached value costs no draw from the generator.
var rngSpare = 0.0
var rngHasSpare = false
""")

p.edit("src/03g_random.nim", "rngSeed forgets the cached value",
"""  for i in 0 .. 3: rngState[i] = rngSplitMix(x)
  rngSeeded = true
""",
"""  for i in 0 .. 3: rngState[i] = rngSplitMix(x)
  rngSeeded = true
  rngHasSpare = false
""")

p.edit("src/03g_random.nim", "rngGauss: standard normal value (Marsaglia polar method)",
"""proc rngFloat(): float =
  float(rngNext() shr 11) * (1.0 / 9007199254740992.0)
""",
"""proc rngFloat(): float =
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
""")

# ---------------------------------------------------------------- 08b: the module's name list
p.edit("src/08b_std_modules.nim", "gauss belongs to module random",
"""  NativeRandomBuiltins = ["randomize", "rand", "sample", "shuffle"]""",
"""  NativeRandomBuiltins = ["randomize", "rand", "sample", "shuffle", "gauss"]""")

# ---------------------------------------------------------------- 09: typing
p.edit("src/09_typechecker_builtins.nim", "typing of gauss: 0 to 2 float arguments (int literals convert, D5)",
"""  of "sample":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkSeq or t0.seqElem.isNil:""",
"""  of "gauss":
    reqCount(0, 2)
    for i in 0 ..< args.len: tc.mathFloatArg(name, args, i, line)
    return (true, tFloat)
  of "sample":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkSeq or t0.seqElem.isNil:""")

# ---------------------------------------------------------------- 13: run time
p.edit("src/13_vm_builtins.nim", "run time of gauss",
"""    of "sample":
      let src = av(0)
      let n = sqLen(src.vSeq)""",
"""    of "gauss":
      let mu = (if args.len > 0: av(0).vFloat else: 0.0)
      let sigma = (if args.len > 1: av(1).vFloat else: 1.0)
      if not (sigma >= 0.0) or sigma - sigma != 0.0:
        rfail("gauss: sigma must be a finite number >= 0, got " & $sigma, line, "RangeDefect")
      # The value is drawn even when sigma is 0, so the sequence does not depend on the arguments.
      return (true, Val(kind: vkFloat, vFloat: mu + sigma * rngGauss()))
    of "sample":
      let src = av(0)
      let n = sqLen(src.vSeq)""")

# ---------------------------------------------------------------- 16: docs row and completion list
p.edit("src/16_runner_docs.nim", "BuiltinDocs row for gauss",
"""  BuiltinDoc(name: "shuffle", sig: "shuffle(xs: var seq[T])", category: "Random", desc: "Shuffle xs in place (Fisher-Yates)."),
""",
"""  BuiltinDoc(name: "shuffle", sig: "shuffle(xs: var seq[T])", category: "Random", desc: "Shuffle xs in place (Fisher-Yates)."),
  BuiltinDoc(name: "gauss", sig: "gauss(mu: float = 0.0, sigma: float = 1.0): float", category: "Random", desc: "Normally distributed float with mean mu and standard deviation sigma (Marsaglia polar method). sigma must be finite and >= 0, else RangeDefect. A seed gives the same sequence, but ln comes from libm, so the last digits can differ between machines."),
""")

p.edit("src/16_runner_docs.nim", "NashBuiltinFuncs knows gauss",
"""    "randomize", "rand", "sample", "shuffle",
""",
"""    "randomize", "rand", "sample", "shuffle", "gauss",
""")

# ---------------------------------------------------------------- 22: manual
p.edit("src/22_pager_manual.nim", "manual: gauss",
"""  supported, and the generator (xoshiro256**) is not for secrets.
""",
"""  supported, and the generator (xoshiro256**) is not for secrets.
  gauss(mu, sigma) is a normally distributed float (defaults 0.0 and 1.0;
  sigma must be finite and >= 0). It uses libm's ln, so its last digits
  can differ between machines, unlike rand.
""")

# ---------------------------------------------------------------- tests n520-n527
p.new_file("tests/new/n520_gauss_vectors.nash", "reference values of gauss (Python mirror of the engine, tolerance by 6 decimals, D13)",
"""# gauss: reference values for seeds 42 and 0 (Python mirror of rngGauss; printed with 6 decimals, D13)
import random
randomize(42)
for i in 1..6:
  echo formatFloat(gauss(), ffDecimal, 6)
randomize(0)
for i in 1..4:
  echo formatFloat(gauss(), ffDecimal, 6)
""")
p.new_file("tests/new/n520_gauss_vectors.expected", "expected output of n520",
"""-0.726219
-0.211197
0.221623
0.522772
0.464177
0.740979
0.598103
1.463460
-0.895053
-0.188063
""")

p.new_file("tests/new/n521_gauss_reseed.nash", "randomize(seed) clears the cached second value",
"""# the polar method caches a second value; randomize(seed) must forget it (D8)
import random
randomize(42)
let a = gauss()
randomize(42)
let b = gauss()
echo a == b
randomize(42)
let t = gauss()
randomize(42)
echo formatFloat(gauss(), ffDecimal, 6)
echo formatFloat(gauss(), ffDecimal, 6)
""")
p.new_file("tests/new/n521_gauss_reseed.expected", "expected output of n521",
"""true
-0.726219
-0.211197
""")

p.new_file("tests/new/n522_gauss_stream.nash", "gauss shares the stream with rand; the cached value costs no draw",
"""# gauss uses 4 draws for the first value of a pair and none for the second
import random
randomize(42)
echo formatFloat(gauss(), ffDecimal, 6)
echo rand(9), " ", rand(9), " ", rand(9)
echo formatFloat(gauss(), ffDecimal, 6)
echo formatFloat(gauss(), ffDecimal, 6)
""")
p.new_file("tests/new/n522_gauss_stream.expected", "expected output of n522",
"""-0.726219
9 3 6
-0.211197
0.935721
""")

p.new_file("tests/new/n523_gauss_args.nash", "mu and sigma, int literals, sigma = 0",
"""import random
randomize(42)
echo formatFloat(gauss(10.0, 2.0), ffDecimal, 6)
randomize(42)
echo formatFloat(gauss(10, 2), ffDecimal, 6)
randomize(42)
echo formatFloat(gauss(10.0), ffDecimal, 6)
randomize(42)
echo formatFloat(gauss(0.0, 0.0), ffDecimal, 6)
""")
p.new_file("tests/new/n523_gauss_args.expected", "expected output of n523",
"""8.547562
8.547562
9.273781
0.000000
""")

p.new_file("tests/new/n524_gauss_named.nash", "named arguments of gauss (names and defaults come from the sig text)",
"""import random
randomize(42)
echo formatFloat(gauss(sigma = 2.0, mu = 10.0), ffDecimal, 6)
randomize(42)
echo formatFloat(gauss(mu = 10.0), ffDecimal, 6)
randomize(42)
echo formatFloat(gauss(sigma = 2.0), ffDecimal, 6)
""")
p.new_file("tests/new/n524_gauss_named.expected", "expected output of n524",
"""8.547562
9.273781
-1.452438
""")

p.new_file("tests/new/n525_gauss_stats.nash", "20000 draws look standard normal (deterministic: seed 7, mean -0.0164, stddev 1.0049)",
"""import random, stats
randomize(7)
var xs: seq[float]
for i in 1..20000:
  xs.add(gauss())
echo abs(mean(xs)) < 0.05
echo abs(stddev(xs) - 1.0) < 0.05
echo max(xs) < 6.0 and min(xs) > -6.0
var inside = 0
for x in xs:
  if abs(x) < 1.0: inside += 1
echo inside > 13200 and inside < 14000
""")
p.new_file("tests/new/n525_gauss_stats.expected", "expected output of n525",
"""true
true
true
true
""")

p.new_file("tests/new/n526_gauss_neg_sigma.nash", "a negative sigma is a RangeDefect",
"""# expect-error: gauss: sigma must be a finite number
import random
randomize(1)
echo gauss(0.0, -1.0)
""")

p.new_file("tests/new/n527_gauss_type.nash", "a string argument is a TypeError",
"""# expect-error: argument 1 must be float
import random
echo gauss("a")
""")

# ---------------------------------------------------------------- docs (rule R8)
p.edit("ARCHITECTURE.md", "revision number",
"""**Revision 127** (2026-12-17)""",
"""**Revision 128** (2026-12-17)""")

p.edit("docs/HISTORY.md", "history entry rev 128",
"""16 REPL tests). Gate G: P1 and P2 are dropped (23.9).""",
"""16 REPL tests). Gate G: P1 and P2 are dropped (23.9).
* **Rev 128** (2026-12-17), `rand-2-gauss` (round R2; base `167e0ef`): `random.gauss(mu = 0.0, sigma = 1.0)` (Marsaglia polar method; the second value of a pair is cached and cleared by `randomize`), engine in `src/03g_random.nim`, tests n520-n527. No `Rand` object (Q7 stays \"not now\"). Not built by the author.""")

p.edit("docs/roadmaps/23-math-random-stats.md", "D10: gauss is no longer optional",
"""optional `gauss(mu = 0.0, sigma = 1.0): float` (round R2)""",
"""`gauss(mu = 0.0, sigma = 1.0): float` (round R2, rev 128: `sigma` finite and >= 0, else `RangeDefect`)""")

p.edit("docs/roadmaps/23-math-random-stats.md", "module table row",
"""| `random` | `randomize rand sample shuffle` (+ `gauss` in R2) | R1 |""",
"""| `random` | `randomize rand sample shuffle gauss` | R1, R2 |""")

p.edit("docs/roadmaps/23-math-random-stats.md", "R2 round description",
"""* **R2 — `rand-2-gauss` (optional, small).** `gauss(mu, sigma)` (Marsaglia polar method; libm `ln` / `sqrt`, so tests use tolerances) and, if Q7 says yes, the `Rand` handle type as in FileStream (handle table, ids never reused). Not planned unless asked.""",
"""* **R2 — `rand-2-gauss` (small; delivered rev 128).** `gauss(mu, sigma)` (Marsaglia polar method; libm `ln` / `sqrt`, so tests use tolerances). The `Rand` handle type (Q7) was NOT done: it stays "not now" until a script needs several independent streams (a handle table as in FileStream, ids never reused). Tests n520-n527.""")

p.edit("docs/roadmaps/23-math-random-stats.md", "status board row R2",
"""| R2 | `rand-2-gauss` | optional | — | |""",
"""| R2 | `rand-2-gauss` | delivered (rev 128, base `167e0ef`); not built or run by the author | n520-n527 | 23.9 |""")

p.edit("docs/roadmaps/23-math-random-stats.md", "23.9 note for R2",
"""measure that script first.
""",
"""measure that script first.
* **R2 (rev 128).** Not compiled (the Python mirror of the engine reproduced the R1 vectors first: `rand(9)` of seed 42 and the three `rand(1.0)` values, then produced the gauss vectors of n520-n525). Engine: `rngGauss` in `src/03g_random.nim`; each accepted pair costs exactly 4 draws (`u`, `v`, both from `rngFloat`; rejected pairs cost 4 more each), the second value of a pair is cached in `rngSpare` and returns on the next call WITHOUT a draw; `rngSeed` clears the cache, so `randomize(s)` restarts the sequence (n521). `gauss` is part of the seeded sequence from now on: changing the draw order changes the outputs of n520-n525. Decisions the roadmap did not cover: `sigma` must be finite and >= 0 (`RangeDefect`, like `rand(max: float)`), `mu` may be any float; the value is drawn even when `sigma` is 0; int literals convert to float (D5, `mathFloatArg`). libm `log` is bound again in 03g as `rngLog` / `rngSqrt` because 13 (with `nmcLog`) comes after 03g. `ln` is not guaranteed to agree to the last bit between libms, so a `gauss` value is not bit-identical across machines (the uniform stream still is); tests print 6 decimals (D13). Named arguments (n524) rely on the `sig` text of the BuiltinDocs row (`mu: float = 0.0, sigma: float = 1.0`). Expected `check_sync.py`: 48 / 384 / 390 (one builtin, one row more than rev 127).
""")

p.run()
