#!/usr/bin/env python3
"""
F1b `fmt-2-spec` (section 23): the format spec {x:.Nf} / {x:.Ne} / {x:.Ng} in fmt"..." and &"...".
Base: pack hash 167e0ef + fmt-1-float + docs-f1a-green + rand-1-xoshiro.

  python3 tools/patch_fmt_2_spec.py --dry-run
  python3 tools/patch_fmt_2_spec.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("fmt-2-spec", title="format spec in fmt strings", requires=["rand-1-xoshiro"])

# ---- 07: split the spec off and lower it to the internal builtin "fmt:float" ----
F = "src/07_parser.nim"
p.edit(F, "splitFormatSpec",
r'''proc parseInterpolatedParts(raw: string, line: int, file: string, keepBashDollar: bool): seq[Expr] =''',
r'''# `{expr:.Nf}` / `.Ne` / `.Ng` (section 23): the spec is only ever the END of the braces, so a `:` inside the expression
# (`if a: 1 else: 2`, `t["a:b"]`) is not mistaken for it. Returns (expression source, FloatFormatMode ordinal, precision);
# mode -1: no spec.
proc splitFormatSpec(code: string, line: int, file: string): (string, int, int) =
  result = (code, -1, 0)
  if code.len < 4: return
  let mode = case code[^1]
    of 'g': 0
    of 'f': 1
    of 'e': 2
    else: -1
  if mode < 0: return
  var i = code.len - 2
  while i >= 0 and code[i] in {'0'..'9'}: dec i
  if i == code.len - 2 or i < 1 or code[i] != '.' or code[i-1] != ':': return
  let digits = code[i+1 ..< code.len-1]
  if digits.len > 2 or parseInt(digits) > 32:
    cfail("ParseError", "format spec precision must be 0..32, got " & digits, line, file)
  result = (code[0 ..< i-1].strip(), mode, parseInt(digits))

proc parseInterpolatedParts(raw: string, line: int, file: string, keepBashDollar: bool): seq[Expr] =''')

p.edit(F, "lower the spec",
r'''      var subParser = Parser(toks: tokenize(innerCode, file, innerLine), pos: 0, file: file)
      let subExpr = subParser.parseExpr()
      result.add(Expr(line: line, kind: ekUnary, unOp: "$", unExpr: subExpr))''',
r'''      # shell interpolation (keepBashDollar) has no format specs
      let (exprSrc, fmtMode, fmtPrec) = if keepBashDollar: (innerCode, -1, 0)
                                        else: splitFormatSpec(innerCode, innerLine, file)
      var subParser = Parser(toks: tokenize(exprSrc, file, innerLine), pos: 0, file: file)
      let subExpr = subParser.parseExpr()
      if not keepBashDollar and subParser.cur.kind == tokColon:
        cfail("ParseError", "Unsupported format spec in string interpolation (only {x:.Nf}, {x:.Ne}, {x:.Ng})",
              innerLine, file)
      if fmtMode < 0:
        result.add(Expr(line: line, kind: ekUnary, unOp: "$", unExpr: subExpr))
      else:
        # CONTRACT(07->09,13): "fmt:float" is not a valid identifier, so no user proc can take its place
        result.add(Expr(line: line, kind: ekCall, callTarget: Expr(line: line, kind: ekIdent, identName: "fmt:float"),
                        callArgs: @[subExpr, Expr(line: line, kind: ekInt, intVal: fmtMode),
                                    Expr(line: line, kind: ekInt, intVal: fmtPrec)]))''')

# ---- 09 / 13 ----
p.edit("src/09_typechecker_builtins.nim", "type fmt:float",
r'''  if not viaModule and not tc.nativeVisible(name): return (false, nil)
''',
r'''  if not viaModule and not tc.nativeVisible(name): return (false, nil)

  if name == "fmt:float":      # `{x:.3f}`, built by 07 (not a documented builtin)
    let t0 = argT(0)
    if not sameType(t0, tFloat):
      cfail("TypeError", "the format spec .Nf / .Ne / .Ng needs a float, got " & $t0, line, tc.curFile)
    discard argT(1)
    discard argT(2)
    return (true, tStr)
''')

p.edit("src/13_vm_builtins.nim", "run fmt:float",
r'''    of "formatFloat":
      let x = av(0).vFloat''',
r'''    of "fmt:float":
      return (true, Val(kind: vkStr, vStr: nmFormatFloat(av(0).vFloat, av(1).vInt, av(2).vInt)))
    of "formatFloat":
      let x = av(0).vFloat''')

# ---- 22: manual ----
F = "src/22_pager_manual.nim"
p.edit(F, "drop the no-spec sentence",
r'''floats as before. fmt"{x}" takes no format spec yet.''',
r'''floats as before. In fmt"..." write {x:.3f} (also .Ne, .Ng) for a float.''')
p.edit(F, "interpolation example",
r'''&"x = {x + 1}"                                # interpolation, {{ }}''',
r'''&"x = {x + 1}"                                # interpolation, {{ }}
&"{ratio:.2f}"                                # float spec .Nf .Ne .Ng''')

# ---- tests ----
p.new_file("tests/new/n499c_fmt_spec.nash", "format specs", r'''let x = 3.14159
echo fmt"{x:.3f}"
echo &"pi = {x:.2f}!"
echo fmt"{x :.0f}"
echo fmt"{12345.678:.3e}"
echo fmt"{x:.3g}"
echo fmt"{x * 2.0:.1f}"
let xs = @[1.5, 2.0]
echo fmt"{xs[0]:.2f} and {xs[1]:.1f}"
echo fmt"{if x > 3.0: x else: 0.0:.4f}"
echo fmt"{{x:.3f}}"
echo fmt"{x}"
''')
p.new_file("tests/new/n499c_fmt_spec.expected", "expected", r'''3.142
pi = 3.14!
3.
1.235e+04
3.14
6.3
1.50 and 2.0
3.1416
{x:.3f}
3.14159
''')
p.new_file("tests/new/n499d_err_fmt_spec.nash", "unsupported spec",
           '# expect-error: Unsupported format spec\nlet x = 1.5\necho fmt"{x:>8}"\n')
p.new_file("tests/new/n499e_err_fmt_int.nash", "int value",
           '# expect-error: needs a float, got int\nlet n = 5\necho fmt"{n:.2f}"\n')
p.new_file("tests/new/n499f_err_fmt_precision.nash", "precision range",
           '# expect-error: format spec precision must be 0..32\nlet x = 1.5\necho fmt"{x:.40f}"\n')

# ---- docs ----
p.edit("ARCHITECTURE.md", "revision", "**Revision 123**", "**Revision 124**")
RM = "docs/roadmaps/23-math-random-stats.md"
p.edit(RM, "status row",
r'''| F1b | (spec of `fmt` / `&`) | not started: needs `src/07_parser.nim` |''',
r'''| F1b | `fmt-2-spec` | delivered (rev 124; NOT built or run) |''')
p.edit(RM, "F1b note",
r'''(use `./random.nash`).''',
r'''(use `./random.nash`).
* **F1b (rev 124).** Not compiled. 07 splits a trailing `:.Nf|e|g` and calls the internal builtin `fmt:float` (typed in 09, run in 13 by `nmFormatFloat`; no BuiltinDocs row). Before, text after the expression (`{x:.3f}`) was silently ignored; now a left-over `:` is a ParseError. Width and alignment specs are not supported. Shell interpolation is unchanged.''')
p.edit("docs/HISTORY.md", "history entry",
r'''Engine compiled alone; Nash not built by the author.
''',
r'''Engine compiled alone; Nash not built by the author.
* **Rev 124** (2026-12-17), `fmt-2-spec` (round F1b): `{x:.Nf}` / `.Ne` / `.Ng` in `fmt` strings, tests n499c-n499f. Not built by the author.
''')

p.run()
