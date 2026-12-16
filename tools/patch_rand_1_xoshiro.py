#!/usr/bin/env python3
"""
R1 `rand-1-xoshiro` (section 23): module `random` (randomize, rand, sample, shuffle) on xoshiro256**.
Base: branch math_random_stat, pack hash 167e0ef + fmt-1-float + docs-f1a-green.

Run from the repository root:
  python3 tools/patch_rand_1_xoshiro.py --dry-run
  python3 tools/patch_rand_1_xoshiro.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("rand-1-xoshiro", title="module random", requires=["docs-f1a-green"])


# nash.nim was not in the pack: copy its `03f_math` include line, whatever its form, and rename it.
def include_03g():
    if not os.path.isfile("nash.nim"):
        sys.exit("nash.nim not found: run from the repository root")
    with open("nash.nim", encoding="utf-8") as f:
        lines = f.read().split("\n")
    if any("03g_random" in l for l in lines):
        return
    hits = [l for l in lines if "03f_math" in l]
    if len(hits) != 1 or len(re.findall(r"\b\d\d[a-z]?_[a-z]", hits[0])) != 1:
        sys.exit("nash.nim: cannot place the include. Add 03g_random after 03f_math by hand, then run again.")
    p.edit("nash.nim", "include 03g_random after 03f_math", hits[0],
           hits[0] + "\n" + hits[0].replace("03f_math", "03g_random"))


include_03g()

p.new_file("src/03g_random.nim", "generator engine", r'''# ==============================================================================
# 3g. Random numbers: xoshiro256** seeded through SplitMix64 (pure Nim, section 23)
# ==============================================================================
# NOTE(design): like 03e / 03f this file knows no Nash type. A seeded sequence is part of the language (tests n500-n503): changing
# any step here changes what `randomize(seed)` gives. std/random is not used. Not cryptographic.

var rngState: array[4, uint64]     # INVARIANT: never all zero once seeded (four SplitMix64 outputs)
var rngSeeded = false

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
''')

# ---- 08b: register module `random` ----
F = "src/08b_std_modules.nim"
p.edit(F, "name list",
r'''  NativeMathConsts = ["PI", "E", "TAU", "Inf", "NegInf", "NaN"]''',
r'''  NativeMathConsts = ["PI", "E", "TAU", "Inf", "NegInf", "NaN"]
  # Section 23 (round R1), BuiltinDocs category "Random".
  NativeRandomBuiltins = ["randomize", "rand", "sample", "shuffle"]''')
p.edit(F, "module names",
r'''  @["times", "json", "html", "math"]''',
r'''  @["times", "json", "html", "math", "random"]''')
p.edit(F, "members",
r'''  of "math": @NativeMathBuiltins & @NativeMathConsts
''',
r'''  of "math": @NativeMathBuiltins & @NativeMathConsts
  of "random": @NativeRandomBuiltins
''')
p.edit(F, "owner",
r'''return "math"
''',
r'''return "math"
  if name in NativeRandomBuiltins: return "random"
''')
p.edit(F, "resolve",
r'''  if cand in ["times", "json", "html", "math"]: return cand''',
r'''  if cand in ["times", "json", "html", "math", "random"]: return cand''')

# ---- 09: typing ----
p.edit("src/09_typechecker_builtins.nim", "type the random builtins",
r'''  of "formatFloat":
    reqCount(1, 3)''',
r'''  of "randomize":
    reqCount(0, 1)
    if args.len == 1: tc.mathIntArg(name, args, 0, line)
    return (true, tVoid)
  of "rand":
    reqCount(1, 2)
    if args.len == 2:
      tc.mathIntArg(name, args, 0, line)
      tc.mathIntArg(name, args, 1, line)
      return (true, tInt)
    let t0 = argT(0)
    if sameType(t0, tFloat): return (true, tFloat)
    if not sameType(t0, tInt):
      cfail("TypeError", "'rand' argument 1 must be int or float, got " & $t0, line, tc.curFile)
    return (true, tInt)
  of "sample":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkSeq or t0.seqElem.isNil:
      cfail("TypeError", "'sample' requires seq[T], got " & $t0, line, tc.curFile)
    return (true, t0.seqElem)
  of "shuffle":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkSeq:
      cfail("TypeError", "'shuffle' requires var seq[T], got " & $t0, line, tc.curFile)
    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'shuffle' on immutable seq; declare with 'var'", line, tc.curFile)
    return (true, tVoid)
  of "formatFloat":
    reqCount(1, 3)''')

# ---- 10: not allowed in a func ----
p.edit("src/10_typechecker_expr.nim", "impure builtins",
r'''"writeStreamBytes", "writeStreamStr"]''',
r'''"writeStreamBytes", "writeStreamStr",
  "randomize", "rand", "sample", "shuffle"]''')

# ---- 13: runtime ----
p.edit("src/13_vm_builtins.nim", "run the random builtins",
r'''    of "formatFloat":
      let x = av(0).vFloat''',
r'''    # ---- random (section 23; the engine is 03g_random.nim) ----
    of "randomize":
      if args.len == 0: rngSeedFromClock()
      else: rngSeed(cast[uint64](av(0).vInt))
      return (true, Val(kind: vkVoid))
    of "rand":
      let a = av(0)
      if args.len == 2:
        let hi = av(1).vInt
        if hi < a.vInt:
          rfail("rand: the upper bound is below the lower one (" & $a.vInt & ", " & $hi & ")", line, "RangeDefect")
        return (true, Val(kind: vkInt, vInt: rngRange(a.vInt, hi)))
      if a.kind == vkFloat:
        if not (a.vFloat >= 0.0) or a.vFloat - a.vFloat != 0.0:
          rfail("rand: max must be a finite number >= 0, got " & $a.vFloat, line, "RangeDefect")
        return (true, Val(kind: vkFloat, vFloat: a.vFloat * rngFloat()))
      if a.vInt < 0: rfail("rand: max must be >= 0, got " & $a.vInt, line, "RangeDefect")
      return (true, Val(kind: vkInt, vInt: rngRange(0, a.vInt)))
    of "sample":
      let src = av(0)
      let n = sqLen(src.vSeq)
      if n == 0: rfail("sample: empty seq", line, "IndexDefect")
      return (true, cloneValueSemantics(sqGet(src.vSeq, rngRange(0, n - 1))))
    of "shuffle":
      # INVARIANT: the draw order (i from the end, j in 0 .. i) is part of the seeded sequence.
      let src = av(0)
      var items = sqCopyElems(src.vSeq)
      for i in countdown(items.len - 1, 1):
        swap(items[i], items[rngRange(0, i)])
      sqAssign(src.vSeq, items)
      return (true, Val(kind: vkVoid))
    of "formatFloat":
      let x = av(0).vFloat''')

# ---- 16: docs and names ----
F = "src/16_runner_docs.nim"
p.edit(F, "NashBuiltinFuncs",
r'''    "formatFloat"
  ]''',
r'''    "formatFloat",
    "randomize", "rand", "sample", "shuffle"
  ]''')
p.edit(F, "doc rows",
r'''  BuiltinDoc(name: "formatFloat",''',
r'''  BuiltinDoc(name: "randomize", sig: "randomize(seed: int)", category: "Random", desc: "Seed the generator: the same seed gives the same sequence on every machine. randomize() seeds from the clock, which also happens by itself on first use."),
  BuiltinDoc(name: "rand", sig: "rand(max: int | float): int | float", category: "Random", desc: "int: 0 .. max inclusive; float: 0.0 up to but not max. rand(a, b) is an int in a .. b inclusive. Not cryptographic; not the sequence of Nim std/random."),
  BuiltinDoc(name: "sample", sig: "sample(xs: seq[T]): T", category: "Random", desc: "One element of xs, chosen uniformly; an empty seq raises IndexDefect."),
  BuiltinDoc(name: "shuffle", sig: "shuffle(xs: var seq[T])", category: "Random", desc: "Shuffle xs in place (Fisher-Yates)."),
  BuiltinDoc(name: "formatFloat",''')

p.edit("tools/check_sync.py", "check 7 covers category Random",
r'''        "Math": ("math", "NativeMathBuiltins"),
''',
r'''        "Math": ("math", "NativeMathBuiltins"),
        "Random": ("random", "NativeRandomBuiltins"),
''')

# ---- 22: manual ----
F = "src/22_pager_manual.nim"
p.edit(F, "random paragraph",
r'''  Float text (no import): formatFloat(x, mode, precision) with ffDefault''',
r'''  Random numbers (`import random`): randomize(seed) or randomize();
  rand(max) is 0 .. max inclusive for an int and 0.0 up to max for a
  float; rand(a, b) is a .. b inclusive; sample(xs); shuffle(xs) on a
  `var` seq. A seed gives the same sequence on every machine. Without
  randomize the seed comes from the clock (unlike Nim). rand(1..6) is not
  supported, and the generator (xoshiro256**) is not for secrets.
  Float text (no import): formatFloat(x, mode, precision) with ffDefault''')
p.edit(F, "native module list",
r'''  Native         times, json, html and math are native modules: no file is''',
r'''  Native         times, json, html, math and random are native: no file is''')

# ---- tests ----
def t(name, src, out=None):
    p.new_file("tests/new/" + name + ".nash", name, src)
    if out is not None:
        p.new_file("tests/new/" + name + ".expected", name + " expected", out)


def vec(*xs):
    return "".join(str(x) + "\n" for x in xs)


SEQ = """import random
randomize(%d)
for i in 1..8: echo rand(9)
randomize(%d)
for i in 1..6: echo rand(-5, 5)
"""
t("n500_random_seed42", SEQ % (42, 42) + """randomize(42)
for i in 1..3: echo formatFloat(rand(1.0), ffDecimal, 6)
""", vec(2, 2, 9, 3, 6, 4, 4, 7, -5, 2, -3, 0, 0, 0, "0.083863", "0.378980", "0.680043"))
t("n501_random_seed0", SEQ % (0, 0), vec(0, 2, 8, 2, 7, 8, 4, 3, -3, 5, -2, -3, -1, 2))
t("n502_random_shuffle", """import random
for seed in @[42, 0]:
  var xs = @[0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
  randomize(seed)
  xs.shuffle()
  echo xs
""", "@[7, 3, 8, 9, 5, 6, 4, 1, 0, 2]\n@[4, 2, 1, 7, 5, 6, 3, 9, 8, 0]\n")
t("n503_random_sample", """import random
let xs = @["a", "b", "c", "d"]
randomize(42)
for i in 1..6: echo sample(xs)
""", vec("c", "c", "b", "b", "a", "a"))
t("n504_random_properties", """import random
randomize()
echo rand(0)
randomize(7)
let a = @[rand(1000), rand(1000), rand(1000)]
randomize(7)
let b = @[rand(1000), rand(1000), rand(1000)]
echo a == b
var ok = true
for i in 1..10000:
  let r = rand(6)
  if r < 0 or r > 6: ok = false
  let f = rand(2.0)
  if f < 0.0 or f >= 2.0: ok = false
echo ok
var xs = @[1, 2, 3, 4, 5]
shuffle(xs)
echo len(xs)
echo sorted(xs)
echo sample(@[9])
echo rand(7, 7)
""", vec(0, "true", "true", 5, "@[1, 2, 3, 4, 5]", 9, 7))
t("n505_err_rand_negative", "# expect-error: max must be >= 0\nimport random\necho rand(-1)\n")
t("n506_err_sample_empty", "# expect-error: sample: empty seq\nimport random\nvar xs: seq[int] = @[]\necho sample(xs)\n")
t("n507_err_shuffle_let", "# expect-error: Cannot call 'shuffle' on immutable seq\nimport random\nlet xs = @[1, 2]\nshuffle(xs)\n")
t("n508_err_random_no_import", "# expect-error: add 'import random'\necho rand(5)\n")
t("n508b_random_user_proc", "proc sample(x: int): int = x + 1\necho sample(3)\n", "4\n")
t("n509_err_rand_range", "# expect-error: the upper bound is below\nimport random\necho rand(5, 1)\n")

# ---- docs ----
p.edit("ARCHITECTURE.md", "file list",
r'''src/03f_math.nim              # integer math: floored / Euclidean division, gcd, lcm, isqrt, clamp (pure Nim, section 23)
''',
r'''src/03f_math.nim              # integer math: floored / Euclidean division, gcd, lcm, isqrt, clamp (pure Nim, section 23)
src/03g_random.nim            # xoshiro256** / SplitMix64 behind module `random` (pure Nim, process-global state, section 23)
''')
p.edit("ARCHITECTURE.md", "revision", "**Revision 122**", "**Revision 123**")
RM = "docs/roadmaps/23-math-random-stats.md"
p.edit(RM, "status row",
r'''| R1 | `rand-1-xoshiro` | not started |''',
r'''| R1 | `rand-1-xoshiro` | delivered (rev 123; engine compiled alone, Nash NOT built or run) |''')
p.edit(RM, "R1 note",
r'''either may go first, one at a time.''',
r'''either may go first, one at a time.
* **R1 (rev 123).** `src/03g_random.nim` compiled alone with Nim 2.2.16 (`-d:release`, `-d:danger`) and matched the vectors of 23.5. Nash itself was not built. `random` names need `import random` (same gate as `math`); they are not allowed in a `func`. `rand(max: float)` raises `RangeDefect` for a negative, NaN or infinite max (not specified by D10). A file `random.nash` imported as `random` is now shadowed by the native module (use `./random.nash`).''')
p.edit("docs/HISTORY.md", "history entry",
r'''came from testing a wrong binary.
''',
r'''came from testing a wrong binary.
* **Rev 123** (2026-12-17), `rand-1-xoshiro` (round R1): module `random` (`randomize rand sample shuffle`), new file `src/03g_random.nim`, check 7 covers category Random, tests n500-n509. Engine compiled alone; Nash not built by the author.
''')

p.run()
