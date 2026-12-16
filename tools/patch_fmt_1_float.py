#!/usr/bin/env python3
"""
F1a `fmt-1-float` (section 23): formatFloat + FloatFormatMode, round(x, places).
The fmt spec `{x:.3f}` needs src/07_parser.nim and is round F1b.
Base: branch math_random_stat, pack hash 167e0ef.

  python3 tools/patch_fmt_1_float.py --dry-run
  python3 tools/patch_fmt_1_float.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("fmt-1-float", title="formatFloat and round(x, places)")

# ---- 08: the enum FloatFormatMode (registered like Month, visible without import) ----
p.edit("src/08_typechecker_core.nim", "define tFloatFormatMode",
r'''# A fresh module context. Without `scope`''',
r'''# The enum of `formatFloat`. INVARIANT: same member order as Nim's strutils.FloatFormatMode (13 converts by ordinal).
let tFloatFormatMode = NType(kind: tkEnum, enumName: "FloatFormatMode",
                             enumMembers: @["ffDefault", "ffDecimal", "ffScientific"])

# A fresh module context. Without `scope`''')

p.edit("src/08_typechecker_core.nim", "seed the constants in every module",
r'''    for tt in [tMonth, tWeekDay]:
      for idx, mem in tt.enumMembers:''',
r'''    for tt in [tMonth, tWeekDay, tFloatFormatMode]:
      for idx, mem in tt.enumMembers:''')

p.edit("src/08_typechecker_core.nim", "register the type and seed the global scope",
r'''  for tt in [tMonth, tWeekDay]:
    for idx, m in tt.enumMembers:
      g.syms[m]''',
r'''  result.types["FloatFormatMode"] = tFloatFormatMode
  for tt in [tMonth, tWeekDay, tFloatFormatMode]:
    for idx, m in tt.enumMembers:
      g.syms[m]''')

# ---- 09: typing ----
p.edit("src/09_typechecker_builtins.nim", "round leaves the one-argument group",
r'''"floor", "ceil", "round", "trunc", "degToRad", "radToDeg":
    reqCount(1, 1)''',
r'''"floor", "ceil", "trunc", "degToRad", "radToDeg":
    reqCount(1, 1)''')

p.edit("src/09_typechecker_builtins.nim", "type round(x, places) and formatFloat",
r'''  of "isNaN", "isInf":
    reqCount(1, 1)''',
r'''  of "round":
    reqCount(1, 2)
    tc.mathFloatArg(name, args, 0, line)
    if args.len > 1: tc.mathIntArg(name, args, 1, line)
    return (true, tFloat)
  of "formatFloat":
    reqCount(1, 3)
    tc.mathFloatArg(name, args, 0, line)
    if args.len > 1:
      let tm = argT(1)
      if tm.kind != tkEnum or tm.enumMembers != tFloatFormatMode.enumMembers:
        cfail("TypeError", "'formatFloat' argument 2 must be FloatFormatMode, got " & $tm, line, tc.curFile)
    if args.len > 2: tc.mathIntArg(name, args, 2, line)
    return (true, tStr)
  of "isNaN", "isInf":
    reqCount(1, 1)''')

# ---- 13: runtime ----
p.edit("src/13_vm_builtins.nim", "helpers for round(x, places) and formatFloat",
r'''proc nmApply2(name: string, a, b: float): float =''',
r'''# round(x * 10^places) / 10^places, as Nim's math.round(x, places). Unlike Nim, an overflowing scale returns x
# and a vanishing one returns a signed zero (Nim would give NaN).
proc nmRoundPlaces(x: float, places: int): float =
  if x - x != 0.0 or places == 0: return nmcRound(x)     # NaN / Inf pass through nmcRound unchanged
  let mult = nmcPow(10.0, float(places))
  if mult == 0.0: return x * 0.0
  let y = x * mult
  if y - y != 0.0: return x
  nmcRound(y) / mult

# NaN / Inf are spelled as `$` spells them: C printf may give "-nan" for a NaN with the sign bit set.
proc nmFormatFloat(x: float, mode, precision: int): string =
  if x != x: return "nan"
  if x - x != 0.0: return (if x > 0.0: "inf" else: "-inf")
  strutils.formatFloat(x, FloatFormatMode(mode), precision)

proc nmApply2(name: string, a, b: float): float =''')

p.edit("src/13_vm_builtins.nim", "dispatch round and formatFloat",
r'''"floor", "ceil", "round", "trunc", "degToRad", "radToDeg":
      return (true, Val(kind: vkFloat, vFloat: nmApply1(name, av(0).vFloat)))''',
r'''"floor", "ceil", "trunc", "degToRad", "radToDeg":
      return (true, Val(kind: vkFloat, vFloat: nmApply1(name, av(0).vFloat)))
    of "round":
      let x = av(0).vFloat
      let places = (if args.len > 1: av(1).vInt else: 0)
      return (true, Val(kind: vkFloat, vFloat: nmRoundPlaces(x, places)))
    of "formatFloat":
      let x = av(0).vFloat
      let mode = (if args.len > 1: av(1).vEnumOrd else: 0)
      let precision = (if args.len > 2: av(2).vInt else: 16)
      if precision < -1 or precision > 32:
        rfail("formatFloat: precision must be in -1..32, got " & $precision, line, "RangeDefect")
      return (true, Val(kind: vkStr, vStr: nmFormatFloat(x, mode, precision)))''')

# ---- 16: docs and name lists ----
p.edit("src/16_runner_docs.nim", "type name list",
r'''"Month", "WeekDay", "FileStream"''',
r'''"Month", "WeekDay", "FileStream", "FloatFormatMode"''')

p.edit("src/16_runner_docs.nim", "NashBuiltinFuncs",
r'''"sgn", "clamp", "isqrt"
  ]''',
r'''"sgn", "clamp", "isqrt",
    "formatFloat"
  ]''')

p.edit("src/16_runner_docs.nim", "round and formatFloat rows",
r'''  BuiltinDoc(name: "round", sig: "round(x: float): float", category: "Math", desc: "Nearest whole number as a float; halves go away from zero (round(2.5) is 3.0, round(-2.5) is -3.0)."),''',
r'''  BuiltinDoc(name: "round", sig: "round(x: float, places: int = 0): float", category: "Math", desc: "Round to places decimals (negative: tens, hundreds); halves go away from zero. Binary floats apply: round(2.675, 2) is 2.68 but formatFloat gives 2.67."),
  BuiltinDoc(name: "formatFloat", sig: "formatFloat(x: float, mode: FloatFormatMode = ffDefault, precision: int = 16): string", category: "Numbers", desc: "Float as text (no import): ffDefault, ffDecimal or ffScientific; precision -1..32, else RangeDefect."),''')

# ---- 19: the constants are not module members ----
p.edit("src/19_completion.nim", "hide FloatFormatMode constants from module members",
r'''$info.typ in ["Month", "WeekDay"]''',
r'''$info.typ in ["Month", "WeekDay", "FloatFormatMode"]''')

# ---- 22: manual ----
p.edit("src/22_pager_manual.nim", "float formatting paragraph",
r'''  or clamp bounds with a > b raise RangeDefect.
''',
r'''  or clamp bounds with a > b raise RangeDefect.
  Float text (no import): formatFloat(x, mode, precision) with ffDefault
  (C %g), ffDecimal or ffScientific; precision -1..32, default 16. So
  formatFloat(3.14159, ffDecimal, 2) is 3.14, and ffDecimal with 0 keeps
  the dot (3.). `import math` also has round(x, places). echo and $ print
  floats as before. fmt"{x}" takes no format spec yet.
''')

# ---- tests ----
p.new_file("tests/new/n495_format_float.nash", "formatFloat modes", r'''# formatFloat needs no import
let x = 3.14159
echo formatFloat(x, ffDecimal, 2)
echo formatFloat(x, ffDecimal, 4)
echo formatFloat(12345.678, ffScientific, 3)
echo formatFloat(1.5)
echo formatFloat(1.5, ffDefault, -1)
echo formatFloat(3.0, ffDecimal, 0)
echo formatFloat(2, ffDecimal, 1)
echo formatFloat(x, precision = 2)
echo x.formatFloat(ffDecimal, 3)
echo formatFloat(x, FloatFormatMode.ffDecimal, 1)
''')
p.new_file("tests/new/n495_format_float.expected", "expected", r'''3.14
3.1416
1.235e+04
1.500000000000000
1.5
3.
2.0
3.1
3.142
3.1
''')

p.new_file("tests/new/n496_format_float_special.nash", "inf, nan, -0.0, binary edge", r'''import math
echo formatFloat(Inf, ffDecimal, 2)
echo formatFloat(NegInf, ffScientific, 2)
echo formatFloat(NaN, ffDecimal, 2)
echo formatFloat(round(-0.4), ffDecimal, 2)
# 2.675 is stored slightly below 2.675
echo formatFloat(2.675, ffDecimal, 2)
''')
p.new_file("tests/new/n496_format_float_special.expected", "expected", r'''inf
-inf
nan
-0.00
2.67
''')

p.new_file("tests/new/n497_round_places.nash", "round with places", r'''import math
let x = 3.14159
echo round(x)
echo round(x, 2)
echo x.round(3)
echo round(x, places = 1)
echo round(-2.5, 0)
echo round(1234.0, -2)
echo round(7, 2)
echo round(2.675, 2)
echo round(Inf, 2)
echo round(1.5, 400)
echo round(1234.5, -400)
''')
p.new_file("tests/new/n497_round_places.expected", "expected", r'''3.0
3.14
3.142
3.1
-3.0
1200.0
7.0
2.68
inf
1.5
0.0
''')

p.new_file("tests/new/n498_err_precision.nash", "precision range",
           "# expect-error: precision must be in -1..32\necho formatFloat(1.0, ffDecimal, 33)\n")
p.new_file("tests/new/n498b_err_mode.nash", "mode type",
           "# expect-error: must be FloatFormatMode\necho formatFloat(1.0, 2)\n")
p.new_file("tests/new/n499_err_places.nash", "places type",
           "# expect-error: 'round' argument 2 must be int\nimport math\necho round(1.5, 2.0)\n")
p.new_file("tests/new/n499b_user_format_float.nash", "a user proc wins",
           'proc formatFloat(x: float): string = "mine"\necho formatFloat(1.0)\n')
p.new_file("tests/new/n499b_user_format_float.expected", "expected", "mine\n")

# ---- docs ----
RM = "docs/roadmaps/23-math-random-stats.md"
p.edit(RM, "finding 6",
r'''not seen | UNVERIFIED | F1 |''',
r'''not seen | PARTLY SEEN (F1a): `valToStr` prints `$v.vFloat`; 06 makes `tokFmtStr`, 07 splits `{...}` (not sent); no spec formatter in 13 / 14 | F1b |''')
p.edit(RM, "D12 default precision",
r'''mode: FloatFormatMode = ffDefault, precision: int = 0): string`''',
r'''mode: FloatFormatMode = ffDefault, precision: int = 16): string` (16 as in Nim's strutils; changed from 0 in F1a)''')
p.edit(RM, "status rows",
r'''| M2 | `math-2-int` | delivered (rev 120; NOT built or run) | n490-n494b | 23.9 |
| F1 | `fmt-1-float` | not started | n495-n499 | finding 6 first |''',
r'''| M2 | `math-2-int` | NOT green (rev 120): built; 392 passed, 20 failed, 0 skipped (reported); check_sync in sync (48 / 365 / 371); cause not examined | n490-n494b | 23.9 |
| F1a | `fmt-1-float` | delivered (rev 121; NOT built or run): `formatFloat`, `round(x, places)` | n495-n499b | 23.9 |
| F1b | (spec of `fmt` / `&`) | not started: needs `src/07_parser.nim` | n499c-n499f | `{x:.3f}` |''')
p.edit(RM, "F1a notes",
r'''Not checked: how the operators `div` / `mod` treat `low(int)` with -1 (14 was not in the pack).''',
r'''Not checked: how the operators `div` / `mod` treat `low(int)` with -1 (14 was not in the pack).
* **F1a (rev 121).** Not compiled. F1 was split because the spec needs the parser. `FloatFormatMode` is defined in 08 and seeded like `Month`; `formatFloat` is a core builtin. `round(x, places)` is `round(x * 10^places) / 10^places`; an overflowing scale returns `x`, a vanishing one a signed zero. M2 was not green when this patch was written.''')

p.edit("docs/STATUS.md", "record the M2 run",
r'''355 builtins typed, 361 documented rows).
''',
r'''355 builtins typed, 361 documented rows).

M2 `math-2-int` (rev 120), NOT green: `run_tests.py` 392 passed, 20 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 365 builtins typed, 371 documented rows).
''')

p.edit("docs/HISTORY.md", "history entry",
r'''tests n490-n494b); records the green M1 run (405 passed).
''',
r'''tests n490-n494b); records the green M1 run (405 passed).
* **Rev 121** (2026-12-16), `fmt-1-float` (round F1a; base `167e0ef`; not built or run by the author): `formatFloat`, `FloatFormatMode`, `round(x, places)`, tests n495-n499b. The `fmt` spec is now round F1b. Records the M2 run: 392 passed, 20 failed (not green).
''')
p.edit("ARCHITECTURE.md", "revision", "**Revision 120**", "**Revision 121**")

p.run()
