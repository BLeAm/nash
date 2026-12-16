#!/usr/bin/env python3
"""
math-1-float (section 23, round M1): `import math` (constants + float functions) and the scalar core builtins
abs / min / max.  Base: master fb8bb3e (pack), working branch math_random_stat.  NOT built or run by the author.
Run from the repository root:  python3 tools/patch_math_1_float.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("math-1-float",
          title="native module math (constants, float functions), core abs/min/max, tests n480-n489",
          requires=[])

# --------------------------------------------------------------------------------------------------------------------
# Data shared by the generated parts
# --------------------------------------------------------------------------------------------------------------------
UNARY = ["sin", "cos", "tan", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "arcsinh", "arccosh", "arctanh",
         "exp", "ln", "log2", "log10", "sqrt", "cbrt", "floor", "ceil", "round", "trunc", "degToRad", "radToDeg"]
BINARY = ["pow", "arctan2", "hypot", "log"]
PRED = ["isNaN", "isInf"]
MATH_NAMES = UNARY[:12] + ["exp", "ln", "log", "log2", "log10", "pow", "sqrt", "cbrt", "hypot",
                           "arctan2", "floor", "ceil", "round", "trunc", "isNaN", "isInf", "degToRad", "radToDeg"]
CORE_NAMES = ["abs", "min", "max"]


def q(names):
    return ", ".join('"%s"' % n for n in names)


# --------------------------------------------------------------------------------------------------------------------
# 08b: the module registry
# --------------------------------------------------------------------------------------------------------------------
p.edit("src/08b_std_modules.nim", "08b: name tables of module math",
'''  NativeJsonBuiltins = [
    "toJson", "toJsonPretty", "parseJson", "fromJson",
    "getStr", "getInt", "getFloat", "getBool", "toJsonNode"
  ]
''',
'''  NativeJsonBuiltins = [
    "toJson", "toJsonPretty", "parseJson", "fromJson",
    "getStr", "getInt", "getFloat", "getBool", "toJsonNode"
  ]

  # Section 23 (round M1). The functions are documented rows (category "Math"); the constants are not procs: they have no
  # BuiltinDocs row and are turned into float literals by the ekIdent / ekDot branches of 10 (mathConstVal).
  NativeMathBuiltins = [
    "sin", "cos", "tan", "arcsin", "arccos", "arctan", "arctan2", "sinh", "cosh", "tanh",
    "arcsinh", "arccosh", "arctanh", "exp", "ln", "log", "log2", "log10", "pow", "sqrt", "cbrt", "hypot",
    "floor", "ceil", "round", "trunc", "isNaN", "isInf", "degToRad", "radToDeg"
  ]
  NativeMathConsts = ["PI", "E", "TAU", "Inf", "NegInf", "NaN"]
''')

p.edit("src/08b_std_modules.nim", "08b: mathConstVal",
'''proc nativeTypeNames(modName: string): seq[string] =
''',
'''# NOTE(design): Inf / NaN are built from their IEEE bit patterns (no dependency on what `system` exports under these names).
proc mathConstVal(name: string): (bool, float) =
  case name
  of "PI": return (true, 3.14159265358979323846)
  of "E": return (true, 2.71828182845904523536)
  of "TAU": return (true, 6.28318530717958647692)
  of "Inf": return (true, cast[float](0x7FF0000000000000'u64))
  of "NegInf": return (true, cast[float](0xFFF0000000000000'u64))
  of "NaN": return (true, cast[float](0x7FF8000000000000'u64))
  else: return (false, 0.0)

proc nativeTypeNames(modName: string): seq[string] =
''')

p.edit("src/08b_std_modules.nim", "08b: nativeModuleNames",
'''  @["times", "json", "html"]
''',
'''  @["times", "json", "html", "math"]
''')

p.edit("src/08b_std_modules.nim", "08b: nativeMembers",
'''  of "json": @NativeJsonBuiltins
  else: @[]

proc nativeModuleOf(name: string): string =
''',
'''  of "json": @NativeJsonBuiltins
  of "math": @NativeMathBuiltins & @NativeMathConsts
  else: @[]

proc nativeModuleOf(name: string): string =
''')

p.edit("src/08b_std_modules.nim", "08b: nativeModuleOf",
'''  if name in NativeJsonBuiltins: return "json"
  ""
''',
'''  if name in NativeJsonBuiltins: return "json"
  if name in NativeMathBuiltins or name in NativeMathConsts: return "math"
  ""
''')

p.edit("src/08b_std_modules.nim", "08b: resolveNativeModuleName",
'''  if cand in ["times", "json", "html"]: return cand
''',
'''  if cand in ["times", "json", "html", "math"]: return cand
''')

# --------------------------------------------------------------------------------------------------------------------
# 09: typing
# --------------------------------------------------------------------------------------------------------------------
p.edit("src/09_typechecker_builtins.nim", "09: forward declaration + float argument helper",
'''proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int, viaModule = false): (bool, NType) =
''',
'''# CONTRACT(09->10): defined in 10 (included after this file); forward-declared for the numeric builtins (section 23).
proc intLitToFloat(e: Expr): bool

# One float argument of a numeric builtin: a float, or an int LITERAL that is converted in place (`sqrt(16)`, `pow(2, 3)`).
# A non-literal int and a float32 are TypeErrors (D5).
proc mathFloatArg(tc: TypeChecker, name: string, args: seq[Expr], i, line: int) =
  var t = tc.checkExpr(args[i])
  if t.kind == tkInt and intLitToFloat(args[i]): t = tFloat
  if not sameType(t, tFloat):
    cfail("TypeError", "'" & name & "' argument " & $(i + 1) & " must be float, got " & $t, line, tc.curFile)

proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int, viaModule = false): (bool, NType) =
''')

p.edit("src/09_typechecker_builtins.nim", "09: typing branches of the numeric builtins",
'''  # Date & time (types and signatures: 04b_times.nim)
''',
'''  # Numeric core builtins (no import) and the `math` module (section 23, round M1)
  of "abs":
    reqCount(1, 1)
    let t0 = argT(0)
    if not (sameType(t0, tInt) or sameType(t0, tFloat)):
      cfail("TypeError", "'abs' requires an int or a float, got " & $t0, line, tc.curFile)
    return (true, t0)
  of "min", "max":
    reqCount(2, 2)
    var t0 = argT(0)
    var t1 = argT(1)
    if t0.kind == tkFloat and t1.kind == tkInt and intLitToFloat(args[1]): t1 = tFloat
    elif t0.kind == tkInt and t1.kind == tkFloat and intLitToFloat(args[0]): t0 = tFloat
    if not ((sameType(t0, tInt) and sameType(t1, tInt)) or (sameType(t0, tFloat) and sameType(t1, tFloat))):
      cfail("TypeError", "'" & name & "' requires two ints or two floats, got " & $t0 & " and " & $t1, line, tc.curFile)
    return (true, t0)
  of %(UNARY)s:
    reqCount(1, 1)
    tc.mathFloatArg(name, args, 0, line)
    return (true, tFloat)
  of "isNaN", "isInf":
    reqCount(1, 1)
    tc.mathFloatArg(name, args, 0, line)
    return (true, tBool)
  of "pow", "arctan2", "hypot", "log":
    reqCount(2, 2)
    tc.mathFloatArg(name, args, 0, line)
    tc.mathFloatArg(name, args, 1, line)
    return (true, tFloat)
  # Date & time (types and signatures: 04b_times.nim)
''' % {"UNARY": q(UNARY)})

# --------------------------------------------------------------------------------------------------------------------
# 10: constants as float literals
# --------------------------------------------------------------------------------------------------------------------
p.edit("src/10_typechecker_expr.nim", "10: unqualified math constants",
'''    let (ok, info) = tc.scope.lookupSym(e.identName)
    if not ok:
      cfail("TypeError", "Undeclared identifier '" & e.identName & "'" & tc.nativeHint(e.identName), e.line, tc.curFile)
''',
'''    let (ok, info) = tc.scope.lookupSym(e.identName)
    if not ok:
      # NOTE(design): the constants of `math` (PI E TAU Inf NegInf NaN) are not symbols: behind the import gate the node becomes
      # a float literal. A declaration of the same name was found by lookupSym above and wins (finding 4).
      let (isMc, mcv) = mathConstVal(e.identName)
      if isMc and tc.nativeVisible(e.identName):
        let fl = Expr(line: e.line, kind: ekFloat, floatVal: mcv, typ: tFloat)
        e[] = fl[]
        return tFloat
      cfail("TypeError", "Undeclared identifier '" & e.identName & "'" & tc.nativeHint(e.identName), e.line, tc.curFile)
''')

p.edit("src/10_typechecker_expr.nim", "10: qualified math constants (math.PI)",
'''        if nativeModuleOwns(mods, fname):
          let (bOk, bt) = tc.checkBuiltinCall(fname, @[], e.line, true)
''',
'''        if nativeModuleOwns(mods, fname):
          let (isMc, mcv) = mathConstVal(fname)      # `math.PI`: the same literal as the unqualified constant
          if isMc:
            let fl = Expr(line: e.line, kind: ekFloat, floatVal: mcv, typ: tFloat)
            e[] = fl[]
            return tFloat
          let (bOk, bt) = tc.checkBuiltinCall(fname, @[], e.line, true)
''')

# --------------------------------------------------------------------------------------------------------------------
# 13: run time
# --------------------------------------------------------------------------------------------------------------------
LIBM = [("Sin", "sin"), ("Cos", "cos"), ("Tan", "tan"), ("Asin", "asin"), ("Acos", "acos"), ("Atan", "atan"),
        ("Sinh", "sinh"), ("Cosh", "cosh"), ("Tanh", "tanh"), ("Asinh", "asinh"), ("Acosh", "acosh"),
        ("Atanh", "atanh"), ("Exp", "exp"), ("Log", "log"), ("Log2", "log2"), ("Log10", "log10"),
        ("Sqrt", "sqrt"), ("Cbrt", "cbrt"), ("Floor", "floor"), ("Ceil", "ceil"), ("Round", "round"),
        ("Trunc", "trunc"), ("Fabs", "fabs")]
LIBM2 = [("Pow", "pow"), ("Atan2", "atan2"), ("Hypot", "hypot")]
imports = "".join('proc nmc%s(x: cdouble): cdouble {.importc: "%s", header: "<math.h>".}\n' % (a, c) for a, c in LIBM)
imports += "".join('proc nmc%s(x, y: cdouble): cdouble {.importc: "%s", header: "<math.h>".}\n' % (a, c) for a, c in LIBM2)
U = {"sin": "Sin", "cos": "Cos", "tan": "Tan", "arcsin": "Asin", "arccos": "Acos", "arctan": "Atan", "sinh": "Sinh",
     "cosh": "Cosh", "tanh": "Tanh", "arcsinh": "Asinh", "arccosh": "Acosh", "arctanh": "Atanh", "exp": "Exp",
     "ln": "Log", "log2": "Log2", "log10": "Log10", "sqrt": "Sqrt", "cbrt": "Cbrt", "floor": "Floor",
     "ceil": "Ceil", "round": "Round", "trunc": "Trunc"}
apply1 = "".join('  of "%s": nmc%s(x)\n' % (n, U[n]) for n in UNARY if n in U)
helpers = '''# Numeric core builtins and the `math` module (section 23, round M1): bindings of the C99 libm functions, as std/math itself
# does. NOTE(design): `std/math` is NOT imported (its many exported names would join the one compilation unit); `round` is the
# C function (half away from zero) and nothing here raises: the results follow IEEE 754 (D4). `-lm` is requested here so that the
# link does not depend on another module having imported std/math.
when not defined(windows): {.passL: "-lm".}
''' + imports + '''
proc nmApply1(name: string, x: float): float =
  case name
''' + apply1 + '''  of "degToRad": x * (3.14159265358979323846 / 180.0)
  of "radToDeg": x * (180.0 / 3.14159265358979323846)
  else: x      # unreachable: the type checker lets only the names above through

proc nmApply2(name: string, a, b: float): float =
  case name
  of "pow": nmcPow(a, b)
  of "arctan2": nmcAtan2(a, b)
  of "hypot": nmcHypot(a, b)
  of "log": nmcLog(a) / nmcLog(b)
  else: a      # unreachable

'''
p.edit("src/13_vm_builtins.nim", "13: libm bindings and the two apply helpers",
'''# Evaluates a builtin's argument; the receiver (first argument) may not be nil.
''',
helpers + '''# Evaluates a builtin's argument; the receiver (first argument) may not be nil.
''')

p.edit("src/13_vm_builtins.nim", "13: run-time branches of the numeric builtins",
'''    # ---- Date & time (04b_times.nim) ----
''',
'''    # ---- Numeric core builtins and the `math` module (section 23) ----
    of %(UNARY)s:
      return (true, Val(kind: vkFloat, vFloat: nmApply1(name, av(0).vFloat)))
    of "pow", "arctan2", "hypot", "log":
      let a = av(0).vFloat
      let b = av(1).vFloat
      return (true, Val(kind: vkFloat, vFloat: nmApply2(name, a, b)))
    of "isNaN":
      let x = av(0).vFloat
      return (true, Val(kind: vkBool, vBool: x != x))
    of "isInf":
      let x = av(0).vFloat
      let inf = mathConstVal("Inf")[1]
      return (true, Val(kind: vkBool, vBool: x == inf or x == -inf))
    of "abs":
      let v = av(0)
      if v.kind == vkFloat: return (true, Val(kind: vkFloat, vFloat: nmcFabs(v.vFloat)))
      return (true, Val(kind: vkInt, vInt: (if v.vInt < 0: 0 - v.vInt else: v.vInt)))
    of "min", "max":
      let a = av(0)
      let b = av(1)
      if a.kind == vkFloat:
        let x = a.vFloat
        let y = b.vFloat
        if x != x or y != y: return (true, Val(kind: vkFloat, vFloat: mathConstVal("NaN")[1]))
        let takeA = (if name == "min": x <= y else: x >= y)
        return (true, Val(kind: vkFloat, vFloat: (if takeA: x else: y)))
      let takeFirst = (if name == "min": a.vInt <= b.vInt else: a.vInt >= b.vInt)
      return (true, (if takeFirst: a else: b))
    # ---- Date & time (04b_times.nim) ----
''' % {"UNARY": q(UNARY)})

# --------------------------------------------------------------------------------------------------------------------
# 16: docs rows and the REPL name list
# --------------------------------------------------------------------------------------------------------------------
ROWS = [
    ("abs", "abs(x: int | float): int | float", "Numbers", "Absolute value of an int or a float (no import). abs(low(int)) is not defined."),
    ("min", "min(a: int | float, b: int | float): int | float", "Numbers", "Smaller of two ints or two floats (an int literal converts to float); NaN if an argument is NaN."),
    ("max", "max(a: int | float, b: int | float): int | float", "Numbers", "Larger of two ints or two floats (an int literal converts to float); NaN if an argument is NaN."),
    ("sin", "sin(x: float): float", "Math", "Sine of x (radians)."),
    ("cos", "cos(x: float): float", "Math", "Cosine of x (radians)."),
    ("tan", "tan(x: float): float", "Math", "Tangent of x (radians)."),
    ("arcsin", "arcsin(x: float): float", "Math", "Inverse sine in radians; NaN outside [-1, 1]."),
    ("arccos", "arccos(x: float): float", "Math", "Inverse cosine in radians; NaN outside [-1, 1]."),
    ("arctan", "arctan(x: float): float", "Math", "Inverse tangent in radians."),
    ("arctan2", "arctan2(y: float, x: float): float", "Math", "Angle of the point (x, y) in radians, in [-PI, PI]; uses the signs of both arguments."),
    ("sinh", "sinh(x: float): float", "Math", "Hyperbolic sine."),
    ("cosh", "cosh(x: float): float", "Math", "Hyperbolic cosine."),
    ("tanh", "tanh(x: float): float", "Math", "Hyperbolic tangent."),
    ("arcsinh", "arcsinh(x: float): float", "Math", "Inverse hyperbolic sine."),
    ("arccosh", "arccosh(x: float): float", "Math", "Inverse hyperbolic cosine; NaN below 1."),
    ("arctanh", "arctanh(x: float): float", "Math", "Inverse hyperbolic tangent; NaN outside [-1, 1]."),
    ("exp", "exp(x: float): float", "Math", "e raised to x."),
    ("ln", "ln(x: float): float", "Math", "Natural logarithm; -Inf for 0.0, NaN for a negative x."),
    ("log", "log(x: float, base: float): float", "Math", "Logarithm of x to the given base, computed as ln(x) / ln(base)."),
    ("log2", "log2(x: float): float", "Math", "Base-2 logarithm."),
    ("log10", "log10(x: float): float", "Math", "Base-10 logarithm."),
    ("pow", "pow(x: float, y: float): float", "Math", "x raised to y (IEEE: pow(0.0, -1.0) is Inf, no error)."),
    ("sqrt", "sqrt(x: float): float", "Math", "Square root; NaN for a negative x, no error."),
    ("cbrt", "cbrt(x: float): float", "Math", "Cube root (also of a negative x)."),
    ("hypot", "hypot(x: float, y: float): float", "Math", "sqrt(x*x + y*y) without intermediate overflow."),
    ("floor", "floor(x: float): float", "Math", "Largest whole number <= x, as a float."),
    ("ceil", "ceil(x: float): float", "Math", "Smallest whole number >= x, as a float."),
    ("round", "round(x: float): float", "Math", "Nearest whole number as a float; halves go away from zero (round(2.5) is 3.0, round(-2.5) is -3.0)."),
    ("trunc", "trunc(x: float): float", "Math", "x without its fractional part (toward zero), as a float."),
    ("isNaN", "isNaN(x: float): bool", "Math", "True when x is NaN."),
    ("isInf", "isInf(x: float): bool", "Math", "True when x is Inf or NegInf."),
    ("degToRad", "degToRad(x: float): float", "Math", "Degrees to radians."),
    ("radToDeg", "radToDeg(x: float): float", "Math", "Radians to degrees."),
]
assert len(ROWS) == len(CORE_NAMES) + len(MATH_NAMES) == 33, (len(ROWS), len(MATH_NAMES))
assert sorted(r[0] for r in ROWS if r[2] == "Math") == sorted(MATH_NAMES)
rows_txt = "".join(',\n  BuiltinDoc(name: "%s", sig: "%s", category: "%s", desc: "%s")' % r for r in ROWS)
LAST = 'Parse ISO 8601: 2024-03-05, 2024-03-05T14:30[:15[.fff]][Z|+07:00|+0700]; a space may replace the T.")\n]\n'
p.edit("src/16_runner_docs.nim", "16: BuiltinDocs rows (Numbers, Math)",
       LAST, LAST.replace('")\n]\n', '")') + rows_txt + "\n]\n")

p.edit("src/16_runner_docs.nim", "16: NashBuiltinFuncs (highlighter / completion)",
'''"readStreamAllBytes", "writeStreamBytes", "writeStreamStr"
  ]
''',
'''"readStreamAllBytes", "writeStreamBytes", "writeStreamStr",
    %s
  ]
''' % q(CORE_NAMES + MATH_NAMES))

# --------------------------------------------------------------------------------------------------------------------
# check_sync (check 7), manual (22)
# --------------------------------------------------------------------------------------------------------------------
p.edit("tools/check_sync.py", "check_sync: category Math is the module math",
'''        "JSON": ("json", "NativeJsonBuiltins"),
    }
''',
'''        "JSON": ("json", "NativeJsonBuiltins"),
        "Math": ("math", "NativeMathBuiltins"),
    }
''')

p.edit("tools/check_sync.py", "check_sync: docstring of check 7",
'''  7. stdlib modules   : every BuiltinDocs row of category "HTML", "Date/Time", "JSON" is in the corresponding table in''',
'''  7. stdlib modules   : every BuiltinDocs row of category "HTML", "Date/Time", "JSON", "Math" is in the corresponding table in''')

p.edit("src/22_pager_manual.nim", "22: manual, numbers and math",
'''  .utcOffset (seconds WEST, as in Nim) .zone. echo dt prints ISO 8601.
''',
'''  .utcOffset (seconds WEST, as in Nim) .zone. echo dt prints ISO 8601.
  Numbers: abs(x), min(a, b) and max(a, b) take ints or floats (two of
  the same kind; an int literal beside a float converts: max(x, 0)) and
  need no import. `import math` adds the constants PI E TAU Inf NegInf
  NaN and, on floats: sin cos tan arcsin arccos arctan arctan2 sinh cosh
  tanh arcsinh arccosh arctanh exp ln log(x, base) log2 log10 pow sqrt
  cbrt hypot floor ceil round trunc isNaN isInf degToRad radToDeg. IEEE
  rules, nothing raises: sqrt(-1.0) is NaN, ln(0.0) is -Inf. floor, ceil,
  round (halves away from zero) and trunc return floats. An int literal
  converts (sqrt(16)); an int variable does not (sqrt(float(n))). div and
  mod are unchanged.
''')

p.edit("src/22_pager_manual.nim", "22: manual, native modules paragraph",
'''  Native         times, json and html are native modules: no file is
''',
'''  Native         times, json, html and math are native modules: no file is
''')

# --------------------------------------------------------------------------------------------------------------------
# Tests n480-n489 (hand-computed). Floats print as in Nim: 4.0, -3.0, 1024.0.
# --------------------------------------------------------------------------------------------------------------------
T = "tests/new/"
p.new_file(T + "n480_math_consts.nash", "constants of math", '''import math
echo PI > 3.14159 and PI < 3.1416
echo TAU == 2.0 * PI
echo E > 2.71828 and E < 2.71829
echo isInf(Inf), " ", isInf(NegInf), " ", isInf(PI)
echo isNaN(NaN), " ", NaN == NaN
echo math.PI == PI
echo NegInf < 0.0 and Inf > 0.0
''')
p.new_file(T + "n480_math_consts.expected", "expected", '''true
true
true
true true false
true false
true
true
''')

p.new_file(T + "n481_math_exact.nash", "exact results and tolerances (D13)", '''import math
echo sqrt(16.0)
echo hypot(3.0, 4.0)
echo pow(2.0, 10.0)
echo exp(0.0), " ", ln(1.0), " ", log2(8.0)
echo sin(0.0), " ", cos(0.0), " ", tan(0.0)
echo arctan2(0.0, 1.0)
echo abs(cbrt(27.0) - 3.0) < 1e-12
echo abs(log10(1000.0) - 3.0) < 1e-12
echo abs(log(8.0, 2.0) - 3.0) < 1e-12
echo abs(degToRad(180.0) - PI) < 1e-12
echo abs(radToDeg(PI) - 180.0) < 1e-12
echo abs(sin(PI / 6.0) - 0.5) < 1e-12
echo abs(arcsin(1.0) - PI / 2.0) < 1e-12
echo abs(tanh(0.0)) < 1e-12 and abs(sinh(0.0)) < 1e-12 and abs(cosh(0.0) - 1.0) < 1e-12
echo abs(arctan(1.0) * 4.0 - PI) < 1e-12
echo abs(arccos(1.0)) < 1e-12 and abs(arcsinh(0.0)) < 1e-12 and abs(arctanh(0.0)) < 1e-12 and abs(arccosh(1.0)) < 1e-12
''')
p.new_file(T + "n481_math_exact.expected", "expected", '''4.0
5.0
1024.0
1.0 0.0 3.0
0.0 1.0 0.0
0.0
true
true
true
true
true
true
true
true
true
true
''')

p.new_file(T + "n482_math_rounding.nash", "floor ceil round trunc", '''import math
echo floor(2.7), " ", floor(-2.7)
echo ceil(2.1), " ", ceil(-2.1)
echo round(2.5), " ", round(-2.5), " ", round(2.4), " ", round(0.5)
echo trunc(2.7), " ", trunc(-2.7)
echo floor(5.0)
''')
p.new_file(T + "n482_math_rounding.expected", "expected", '''2.0 -3.0
3.0 -2.0
3.0 -3.0 2.0 1.0
2.0 -2.0
5.0
''')

p.new_file(T + "n483_math_domain.nash", "IEEE results, no exceptions (D4)", '''import math
echo isNaN(sqrt(-1.0)), " ", isNaN(ln(-1.0)), " ", isNaN(arcsin(2.0))
echo isInf(ln(0.0)), " ", ln(0.0) < 0.0
echo isInf(pow(0.0, -1.0)), " ", pow(0.0, -1.0) > 0.0
echo isInf(exp(1000.0))
echo isNaN(Inf - Inf), " ", isNaN(0.0 * Inf)
echo isNaN(PI), " ", isInf(1.0)
''')
p.new_file(T + "n483_math_domain.expected", "expected", '''true true true
true true
true true
true
true true
false false
''')

p.new_file(T + "n484_math_intlit_core.nash", "int literals convert; abs / min / max", '''import math
echo sqrt(16), " ", pow(2, 3), " ", hypot(3, -4)
echo abs(-3), " ", abs(2.5), " ", abs(-2.5)
echo min(3, 7), " ", max(3, 7), " ", min(2.5, 1), " ", max(2.5, 1)
echo isNaN(min(1.0, sqrt(-1.0))), " ", isNaN(max(sqrt(-1.0), 1.0))
let x = 9.0
echo sqrt(x) + sqrt(4)
''')
p.new_file(T + "n484_math_intlit_core.expected", "expected", '''4.0 8.0 5.0
3 2.5 2.5
3 7 1.0 2.5
true true
5.0
''')

p.new_file(T + "n485_math_err_int_var.nash", "a non-literal int is a TypeError (D5)", '''# expect-error: argument 1 must be float, got int
import math
let n = 16
echo sqrt(n)
''')
p.new_file(T + "n486_math_err_float32.nash", "float32 is not accepted (Q4)", '''# expect-error: argument 1 must be float, got float32
import math
let f: float32 = 2.0
echo sqrt(f)
''')
p.new_file(T + "n487_math_err_no_import_func.nash", "the gate: a function needs the import", '''# expect-error: add 'import math'
echo sqrt(16.0)
''')
p.new_file(T + "n488_math_err_no_import_const.nash", "the gate: a constant needs the import", '''# expect-error: add 'import math'
echo PI
''')

p.new_file(T + "n489_math_user_wins.nash", "a user proc / let of the same name wins; qualified names", '''import math
proc sqrt(x: float): float = 42.0
let E = 5
echo sqrt(16.0)
echo E
echo math.sqrt(16.0)
echo math.PI > 3.14 and math.E < 2.72
''')
p.new_file(T + "n489_math_user_wins.expected", "expected", '''42.0
5
4.0
true
''')
p.new_file(T + "n489b_math_core_noimport.nash", "abs / min / max need no import", '''echo abs(-4), " ", min(2, 9), " ", max(2, 9), " ", max(1.5, 0)
''')
p.new_file(T + "n489b_math_core_noimport.expected", "expected", '''4 2 9 1.5
''')
p.new_file(T + "n489c_math_from_import.nash", "from math import / import math as", '''from math import sqrt, PI
echo sqrt(25.0)
echo PI > 3.14
''')
p.new_file(T + "n489c_math_from_import.expected", "expected", '''5.0
true
''')
p.new_file(T + "n489d_math_alias.nash", "import math as m", '''import math as m
echo m.sqrt(9.0)
echo m.TAU > 6.28
''')
p.new_file(T + "n489d_math_alias.expected", "expected", '''3.0
true
''')

p.new_file("tests/bench/math_loop.nash", "bench: 1000000 iterations of sqrt, sin, floor (report the seconds)", '''import math
import times
let t0 = epochTime()
var acc = 0.0
var i = 0
while i < 1000000:
  let x = float(i) * 0.001
  acc += sqrt(x) + sin(x) + floor(x)
  i += 1
echo acc > 0.0
echo "seconds: ", epochTime() - t0
''')

# --------------------------------------------------------------------------------------------------------------------
# Docs (R8): revision, history, section 23
# --------------------------------------------------------------------------------------------------------------------
R23 = "docs/roadmaps/23-math-random-stats.md"
p.edit("ARCHITECTURE.md", "revision line", "**Revision 118** (2026-12-16).", "**Revision 119** (2026-12-16).")

HIST_LAST = "tests n480-n529 reserved; new tool `tools/scan_math_names.py`. Nothing compiled or run.\n"
p.edit("docs/HISTORY.md", "history entry rev 119", HIST_LAST,
HIST_LAST + "- **Rev 119** (2026-12-16) `math-1-float` (section 23 round M1; branch `math_random_stat`, pack base `fb8bb3e`; NOT built or run by the author): native module `math` (08b registry: `NativeMathBuiltins`, `NativeMathConsts`, `mathConstVal`): constants `PI E TAU Inf NegInf NaN` (turned into float literals by 10, also as `math.PI`) and the float functions of 23.4 (typing in 09 with `mathFloatArg` and a forward declaration of `intLitToFloat`; run time in 13 through libm bindings `nmc*` and `nmApply1/2`, no `std/math` import); decision D15: scalar `abs`, `min`, `max` (int or float) are CORE builtins (they did not exist); `BuiltinDocs` rows (categories `Math` and `Numbers`), `NashBuiltinFuncs`, `check_sync.py` check 7 knows category `Math`, manual (22); tests n480-n489d, bench `tests/bench/math_loop.nash`. `round(x, places)`, `formatFloat` and the integer functions are rounds F1 / M2.\n")

p.edit(R23, "finding 3 status",
"is a conflict with the per-name gate | UNVERIFIED | M1, S1 |",
"is a conflict with the per-name gate | SEEN (M1, rev 119): none of these names exists in 09 / 13 / 16; `abs`, `min`, `max` do not exist even for scalars (D15) | M1, S1 |")
p.edit(R23, "finding 4 status",
"| scanner tested on a small fixture only; NOT yet run on the repository | M1 (before) |",
"| scanner run on tests / lib / src: 0 hits (REPORTED); a user proc wins: `userProcAccepts` is asked before the builtin (10), a user `let E` is found by `lookupSym` before the constant (SEEN, M1) | M1 (before) |")
p.edit(R23, "finding 7 status",
"not for call arguments | UNVERIFIED | M1 |",
"not for call arguments | SEEN (M1, rev 119): only operators use it; M1 calls it from 09 (`mathFloatArg`, `min` / `max`) through a forward declaration, because 10 is included after 09 | M1 |")

p.edit(R23, "decision D15",
"\n**Questions for the maintainer** (answer in the task brief",
"* **D15 — scalar `abs`, `min`, `max` are core builtins (round M1; maintainer decision, rev 119).** They did not exist at all (finding 3), and the tests of D13 need `abs`. `abs(x)` takes an int or a float; `min(a, b)` / `max(a, b)` take two ints or two floats (an int literal beside a float converts). No `import`. A float `min` / `max` returns NaN when an argument is NaN; `abs(low(int))` is not defined. Consequence for S1: the `seq` overloads of `min` / `max` / `sum` must be typed in the same core branch (NOT listed in `NativeStatsBuiltins`), otherwise the per-name gate of 08b would hide the scalar `min` behind `import stats`; S1 re-confirms this with the maintainer. `sgn`, `clamp`, `isqrt` stay in M2 (Q6). Only the scalar `int` and `float` kinds are accepted (a sized integer needs `int(x)`).\n\n**Questions for the maintainer** (answer in the task brief")

p.edit(R23, "API summary row",
"| `math` constants | `PI E TAU Inf NegInf NaN` | M1 |",
"| core numeric | `abs min max` (scalar `int` / `float`, no import; D15) | M1 |\n| `math` constants | `PI E TAU Inf NegInf NaN` | M1 |")

p.edit(R23, "status board M1",
"| M1 | `math-1-float` | not started | n480-n489 | 23.5 |",
"| M1 | `math-1-float` | delivered (rev 119, base `fb8bb3e`, branch `math_random_stat`; NOT built or run) | n480-n489d | 23.5, D15; bench `tests/bench/math_loop.nash` |")

NOTE_OLD = "say whether `abs` / `min` / `max` / `sum` exist as core builtins.\n"
p.edit(R23, "notes 23.9", NOTE_OLD, NOTE_OLD +
"* **M1 (rev 119).** Nothing was compiled. Maintainer answers: Q1-Q9 = defaults; scanner 0 hits; grep empty; `abs` / `min` / `max` core (D15). Facts the next rounds rely on: `math` constants are float literals produced in 10 (ekIdent when `lookupSym` fails and the import gate allows it; `math.PI` in the ekDot branch) and have no `BuiltinDocs` row; the libm functions are bound with `importc` in 13 (`nmc*`), `std/math` is not imported (decision for F1 / M2: the same style, or an include of a pure file); `round(x, places)` is NOT in M1 (F1); `log(x, base)` is `ln(x) / ln(base)`. Unverified assumptions to check at the first build: (1) float printing is Nim's (`4.0`, `-3.0`, `1024.0`) because `valToStr` (05) was not in the pack; (2) `let f: float32 = 2.0` is accepted (test n486); (3) `proc sqrt(x: float)` at top level next to the gate is accepted and `math.sqrt` still reaches the builtin (n489); (4) `import math as m` + `m.PI` reaches the ekDot branch of 10 (n489d); (5) `1e-12` is a valid float literal; (6) `-d:release` overflow checking for `abs(int)`.\n")

p.run()
