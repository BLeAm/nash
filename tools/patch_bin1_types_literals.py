#!/usr/bin/env python3
"""
Round 1 of section 21: `bin-1-types-literals`.

byte / uint8 and the sized numeric types (int8 .. uint64, float32), `\\xHH` string escapes, Nim literal suffixes
(`0xFF'u8`, `42'i32`, `1.5'f32`) and the explicit conversion builtins `byte(x)`, `int16(x)`, `float32(x)` ...

Run from the repository root:   python3 tools/patch_bin1_types_literals.py --dry-run    then without the flag.
Base commit seen by the author: cae66d0 (rev 87, branch dev-byte_uint8).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-1-types-literals",
          title="byte/uint8 + sized numeric types, \\xHH escapes, literal suffixes, conversion builtins (section 21, round 1)",
          requires=[])

# =====================================================================================================================
# 04_types_ast.nim: NType gets `intBits` / `isUnsigned`; the canonical sized types; `$`
# =====================================================================================================================
p.edit("src/04_types_ast.nim", "NType: intBits / isUnsigned (top-level fields, like isRef)",
r"""  NType = ref object
    isRef: bool
    case kind: TypeKind
""",
r"""  NType = ref object
    isRef: bool
    intBits: int                  # tkInt / tkFloat only (section 21): 0 = the default 64-bit `int` / `float`; 8, 16, 32, 64 = a sized type
    isUnsigned: bool              # tkInt only: byte (= uint8), uint16, uint32, uint64
    case kind: TypeKind
""")

p.edit("src/04_types_ast.nim", "canonical sized numeric types + predicates",
r"""  tNil = NType(kind: tkNil)
""",
r"""  tNil = NType(kind: tkNil)
  # Sized numeric types (section 21). INVARIANT: no new TypeKind / ValKind (R9): at run time they are plain vkInt / vkFloat values;
  # only the checker tells them apart (`sameType` compares intBits / isUnsigned). `byte` is the same type as `uint8`, `int64` is `int`,
  # `float64` is `float`, `uint` is `uint64` (registered in newTypeChecker, 08).
  tInt8    = NType(kind: tkInt, intBits: 8)
  tUInt8   = NType(kind: tkInt, intBits: 8, isUnsigned: true)
  tInt16   = NType(kind: tkInt, intBits: 16)
  tUInt16  = NType(kind: tkInt, intBits: 16, isUnsigned: true)
  tInt32   = NType(kind: tkInt, intBits: 32)
  tUInt32  = NType(kind: tkInt, intBits: 32, isUnsigned: true)
  tUInt64  = NType(kind: tkInt, intBits: 64, isUnsigned: true)
  tFloat32 = NType(kind: tkFloat, intBits: 32)

# true for byte / int8 .. uint64 (not for the plain 64-bit `int`)
proc isSizedInt(t: NType): bool = not t.isNil and t.kind == tkInt and (t.intBits != 0 or t.isUnsigned)
# true for float32 (not for the plain `float`)
proc isSizedFloat(t: NType): bool = not t.isNil and t.kind == tkFloat and t.intBits != 0
proc isSizedNum(t: NType): bool = isSizedInt(t) or isSizedFloat(t)
""")

p.edit("src/04_types_ast.nim", "$ on NType prints the sized names",
r"""  of tkInt: result = "int"
  of tkFloat: result = "float"
""",
r"""  of tkInt:
    if t.intBits == 0: result = "int"
    elif t.isUnsigned and t.intBits == 8: result = "byte"
    elif t.isUnsigned: result = "uint" & $t.intBits
    else: result = "int" & $t.intBits
  of tkFloat: result = (if t.intBits == 32: "float32" else: "float")
""")

# =====================================================================================================================
# 06_lexer.nim: \xHH escape, literal suffixes, type names
# =====================================================================================================================
p.edit("src/06_lexer.nim", "\\xHH hex byte escape in readEscapedStr",
r"""      of '\'': result.add('\'')
      else: result.add(src[i])
""",
r"""      of '\'': result.add('\'')
      of 'x', 'X':
        # `\xHH`: one raw byte, exactly two hex digits (section 21.2 item 3), e.g. "\x89PNG\r\n\x1a\n"
        if i + 2 >= src.len or src[i+1] notin HexDigits or src[i+2] notin HexDigits:
          cfail("LexerError", "'\\x' needs exactly two hex digits (\\xHH)", line, file)
        result.add(chr(parseHexInt(src[i+1 .. i+2])))
        i += 2
      else: result.add(src[i])
""")

p.edit("src/06_lexer.nim", "numSuffixAt: Nim literal type suffix",
r"""proc readRawStr(src: string, i: var int, line: int, file = "", q = '"'): string =
""",
r"""# Nim's literal type suffix after a number: `'u8`, `'i32`, `'f32` (the apostrophe is optional: `255u8`, `1.5f32`).
# Returns (length of the suffix, name of the conversion builtin it stands for) or (0, "") when there is none.
# NOTE(design): `tokenize` rewrites `0xFF'u8` into the four tokens `uint8 ( 0xFF )`, exactly like `f"x"` becomes `f ( "x" )`, so the parser,
# the checker and the VM need no new syntax (section 21.2 item 3). `allowBareF` is false after a hex / binary / octal literal, where a
# suffix without the apostrophe could be mistaken for digits.
proc numSuffixAt(src: string, i: int, allowBareF: bool): (int, string) =
  var j = i
  let quoted = j < src.len and src[j] == '\''
  if quoted: inc j
  if j >= src.len or src[j] notin {'u', 'i', 'f'}: return (0, "")
  let tag = src[j]
  var k = j + 1
  var width = ""
  while k < src.len and src[k] in {'0'..'9'}:
    width.add(src[k])
    inc k
  if k < src.len and src[k] in {'a'..'z', 'A'..'Z', '_'}: return (0, "")     # `5u8x`: the start of a longer word, not a suffix
  if tag == 'f' and not quoted and not allowBareF: return (0, "")
  var name = ""
  case tag
  of 'u':
    if width in ["8", "16", "32", "64"]: name = "uint" & width
  of 'i':
    if width in ["8", "16", "32", "64"]: name = "int" & width
  else:
    if width in ["32", "64"]: name = "float" & width
  if name.len == 0: return (0, "")
  (k - i, name)

proc readRawStr(src: string, i: var int, line: int, file = "", q = '"'): string =
""")

p.edit("src/06_lexer.nim", "radix literals: stop at a bare suffix, emit <type>(<number>)",
r"""        while i < src.len and src[i] in {'0'..'9', 'a'..'z', 'A'..'Z', '_'}: inc i
        let digits = src[dStart ..< i].replace("_", "")
""",
r"""        while i < src.len and src[i] in {'0'..'9', 'a'..'z', 'A'..'Z', '_'}:
          if src[i] in {'u', 'i'} and numSuffixAt(src, i, false)[0] > 0: break      # `0xFFu8`: the suffix is not a digit
          inc i
        let digits = src[dStart ..< i].replace("_", "")
""")

p.edit("src/06_lexer.nim", "radix literals: suffix -> conversion call tokens",
r"""        result.add(Token(kind: tokInt, lexeme: $litVal, line: line))
        continue
""",
r"""        let (hexSufLen, hexSufName) = numSuffixAt(src, i, false)
        if hexSufLen > 0:
          if hexSufName.startsWith("float"):
            cfail("LexerError", "a float suffix cannot follow the integer literal '" & src[start ..< i] & "'", line, file)
          i += hexSufLen
          result.add(Token(kind: tokIdent, lexeme: hexSufName, line: line))
          result.add(Token(kind: tokLParen, lexeme: "(", line: line))
          result.add(Token(kind: tokInt, lexeme: $litVal, line: line))
          result.add(Token(kind: tokRParen, lexeme: ")", line: line))
          continue
        result.add(Token(kind: tokInt, lexeme: $litVal, line: line))
        continue
""")

p.edit("src/06_lexer.nim", "decimal literals: suffix -> conversion call tokens",
r"""      let numStr = src[start ..< i].replace("_", "")
      result.add(Token(kind: (if isFloat: tokFloat else: tokInt), lexeme: numStr, line: line))
""",
r"""      let numStr = src[start ..< i].replace("_", "")
      let (decSufLen, decSufName) = numSuffixAt(src, i, true)
      if decSufLen > 0:
        if isFloat and not decSufName.startsWith("float"):
          cfail("LexerError", "an integer suffix cannot follow the float literal '" & numStr & "'", line, file)
        i += decSufLen
        result.add(Token(kind: tokIdent, lexeme: decSufName, line: line))
        result.add(Token(kind: tokLParen, lexeme: "(", line: line))
        result.add(Token(kind: (if isFloat: tokFloat else: tokInt), lexeme: numStr, line: line))
        result.add(Token(kind: tokRParen, lexeme: ")", line: line))
        continue
      result.add(Token(kind: (if isFloat: tokFloat else: tokInt), lexeme: numStr, line: line))
""")

p.edit("src/06_lexer.nim", "nashTypeNames: the sized numeric types",
r"""    "HashSet", "OrderedSet", "set", "Rune"]
""",
r"""    "HashSet", "OrderedSet", "set", "Rune",
    "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint", "float32", "float64"]
""")

# =====================================================================================================================
# 08_typechecker_core.nim: sameType + registration
# =====================================================================================================================
p.edit("src/08_typechecker_core.nim", "sameType compares intBits / isUnsigned for int and float",
r"""  of tkAny, tkVoid, tkInt, tkFloat, tkBool, tkStr, tkJson, tkRegex, tkProcess, tkNil, tkHtml: true
  of tkSeq: sameType(a.seqElem, b.seqElem)
""",
r"""  of tkAny, tkVoid, tkBool, tkStr, tkJson, tkRegex, tkProcess, tkNil, tkHtml: true
  of tkInt, tkFloat: a.intBits == b.intBits and a.isUnsigned == b.isUnsigned      # section 21: byte, int16 ... float32 are distinct types
  of tkSeq: sameType(a.seqElem, b.seqElem)
""")

p.edit("src/08_typechecker_core.nim", "register the sized numeric type names",
r"""  result.types["HtmlNode"] = tHtml
""",
r"""  result.types["HtmlNode"] = tHtml
  # Sized numeric types (section 21): `byte` = `uint8`, `int64` = `int`, `float64` = `float`, `uint` = `uint64`
  result.types["byte"] = tUInt8
  result.types["uint8"] = tUInt8
  result.types["int8"] = tInt8
  result.types["int16"] = tInt16
  result.types["uint16"] = tUInt16
  result.types["int32"] = tInt32
  result.types["uint32"] = tUInt32
  result.types["int64"] = tInt
  result.types["uint64"] = tUInt64
  result.types["uint"] = tUInt64
  result.types["float32"] = tFloat32
  result.types["float64"] = tFloat
""")

# =====================================================================================================================
# 09_typechecker_builtins.nim: the conversion builtins
# =====================================================================================================================
p.edit("src/09_typechecker_builtins.nim", "conversion builtins byte(x) .. float64(x)",
r"""  of "int", "parseInt":
    reqCount(1, 1)
    let t0 = argT(0)
""",
r"""  of "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint", "float32", "float64":
    # INVARIANT(21.2): the explicit conversions to the sized numeric types. They are also what a literal suffix stands for (the lexer turns
    # `0xFF'u8` into `uint8(0xFF)`) and the wrap-around step of sized arithmetic (`wrapSized`, 10). The result type is the registered type.
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind notin {tkInt, tkFloat, tkBool, tkEnum, tkStr, tkAny}:
      cfail("TypeError", "'" & name & "' requires int, float, bool, enum or string, got " & $t0, line, tc.curFile)
    return (true, tc.types[name])
  of "int", "parseInt":
    reqCount(1, 1)
    let t0 = argT(0)
""")

# =====================================================================================================================
# 10_typechecker_expr.nim: literal coercion, wrapping, overload acceptance, operators
# =====================================================================================================================
p.edit("src/10_typechecker_expr.nim", "helpers: literal coercion to sized types, wrapSized",
r"""# index into tc.convs of a converter `actual -> expected`, or -1
""",
r"""# ---- sized numeric types (section 21): literal coercion and wrap-around ----
# NOTE(design): like intLitToFloat, an int LITERAL (`5`, `-5`, `0xFF`) converts where a sized integer is expected (`var b: byte = 255`,
# `b + 1`, `b == 0xFF`, `f(255)`), and an int or float literal where a float32 is expected; a non-literal never converts (`int(b)`, `byte(i)`
# are explicit). An int literal outside the range of the type is a TypeError. `litFitsDeep` is pure (used while an overload is chosen, rule 4
# of section 10); `litToSized` rewrites the literal in place and is called only after the choice.
proc intLitValue(e: Expr): (bool, int) =
  if e.kind == ekInt: return (true, e.intVal)
  if e.kind == ekUnary and e.unOp == "-" and e.unExpr.kind == ekInt: return (true, -e.unExpr.intVal)
  (false, 0)

proc sizedIntRange(t: NType): (int, int) =
  if t.intBits >= 64:
    # uint64: an int literal reaches high(int) only; the value lives in an int slot
    if t.isUnsigned: return (0, high(int))
    return (low(int), high(int))
  if t.isUnsigned: return (0, (1 shl t.intBits) - 1)
  (-(1 shl (t.intBits - 1)), (1 shl (t.intBits - 1)) - 1)

proc floatLitShape(e: Expr): bool =
  e.kind in {ekInt, ekFloat} or (e.kind == ekUnary and e.unOp == "-" and e.unExpr.kind in {ekInt, ekFloat})

proc litFitsDeep(e: Expr, t: NType): bool =
  if e.isNil or t.isNil: return false
  if isSizedInt(t):
    let (ok, v) = intLitValue(e)
    if not ok: return false
    let (lo, hi) = sizedIntRange(t)
    return v >= lo and v <= hi
  if isSizedFloat(t): return floatLitShape(e)
  if t.kind == tkSeq and e.kind == ekSeqLit:
    for it in e.seqItems:
      if not litFitsDeep(it, t.seqElem): return false
    return true
  false

# the literal `x` (int or float) becomes a float32 literal
proc f32Lit(x: Expr, t: NType) =
  let fv = (if x.kind == ekInt: float(x.intVal) else: x.floatVal)
  let fl = Expr(line: x.line, kind: ekFloat, floatVal: float(float32(fv)), typ: t)
  x[] = fl[]

# Rewrites literal `e` (in place) to the sized type `t`; false when `e` is not such a literal. A seq literal converts item by item.
proc litToSized(tc: TypeChecker, e: Expr, t: NType): bool =
  if e.isNil or t.isNil: return false
  if isSizedInt(t):
    let (ok, v) = intLitValue(e)
    if not ok: return false
    let (lo, hi) = sizedIntRange(t)
    if v < lo or v > hi:
      cfail("TypeError", "integer literal " & $v & " is out of range for " & $t & " (" & $lo & ".." & $hi & ")", e.line, tc.curFile)
    e.typ = t
    if e.kind == ekUnary: e.unExpr.typ = t
    return true
  if isSizedFloat(t):
    if not floatLitShape(e): return false
    if e.kind == ekUnary:
      f32Lit(e.unExpr, t)
      e.typ = t
    else:
      f32Lit(e, t)
    return true
  if t.kind == tkSeq and e.kind == ekSeqLit:
    if not litFitsDeep(e, t): return false
    for it in e.seqItems: discard tc.litToSized(it, t.seqElem)
    e.typ = t
    return true
  false

# The conversion builtin (09, 13) that wraps a value back into the sized type `t`.
proc sizedConvName(t: NType): string =
  if t.kind == tkFloat: return "float32"
  if t.isUnsigned:
    case t.intBits
    of 8: return "uint8"
    of 16: return "uint16"
    of 32: return "uint32"
    else: return "uint64"
  case t.intBits
  of 8: "int8"
  of 16: "int16"
  else: "int32"

# NOTE(design): arithmetic on a sized type is computed with the ordinary fast op on the 64-bit slot and the node is then wrapped in a call of
# the conversion builtin (`byte(a + b)`), so the result wraps around like Nim's `-d:danger` build and the VM needs no change (R9). The inner
# node keeps the plain `typ` the caller set (tInt / tFloat); `e` becomes the call, typed `t`.
proc wrapSized(e: Expr, t: NType) =
  let inner = Expr()
  inner[] = e[]
  let callee = Expr(line: e.line, kind: ekIdent, identName: sizedConvName(t))
  e[] = Expr(line: e.line, kind: ekCall, callTarget: callee, callArgs: @[inner], typ: t)[]

# index into tc.convs of a converter `actual -> expected`, or -1
""")

p.edit("src/10_typechecker_expr.nim", "checkProcCallSig: a literal may fill a sized parameter",
r"""    if not sameType(fnT.procParams[i].typ, at) and
       (fnT.procParams[i].isVar or tc.findConverter(at, fnT.procParams[i].typ) < 0):
""",
r"""    if not sameType(fnT.procParams[i].typ, at) and
       (fnT.procParams[i].isVar or (tc.findConverter(at, fnT.procParams[i].typ) < 0 and
                                    not litFitsDeep(a, fnT.procParams[i].typ))):
""")

p.edit("src/10_typechecker_expr.nim", "coerceTo: literal -> sized type",
r"""proc coerceTo(tc: TypeChecker, e: Expr, actual, expected: NType): bool =
  if sameType(expected, actual): return true
""",
r"""proc coerceTo(tc: TypeChecker, e: Expr, actual, expected: NType): bool =
  if sameType(expected, actual): return true
  if tc.litToSized(e, expected): return true         # section 21: `var b: byte = 255`, `var xs: seq[byte] = @[1, 2]`
""")

p.edit("src/10_typechecker_expr.nim", "applyArgConversions: rewrite the literal arguments of the chosen overload",
r"""      let ci = tc.findConverter(at, pt.typ)
      if ci >= 0: tc.wrapConversion(args[i], ci, pt.typ)

# ---- explicit type arguments""",
r"""      let ci = tc.findConverter(at, pt.typ)
      if ci >= 0: tc.wrapConversion(args[i], ci, pt.typ)
      else: discard tc.litToSized(args[i], pt.typ)       # section 21: `f(255)` for `f(b: byte)`

# ---- explicit type arguments""")

p.edit("src/10_typechecker_expr.nim", "unary not on a sized integer: complement within the width",
r"""      if sub.kind == tkInt: e.typ = tInt
""",
r"""      if isSizedInt(sub):
        e.typ = tInt
        wrapSized(e, sub)
        return e.typ
      elif sub.kind == tkInt: e.typ = tInt
""")

p.edit("src/10_typechecker_expr.nim", "unary minus on a sized integer",
r"""      if sub.kind notin {tkInt, tkFloat}: cfail("TypeError", "Unary '-' requires int or float", e.line, tc.curFile)
      e.typ = sub
""",
r"""      if sub.kind notin {tkInt, tkFloat}: cfail("TypeError", "Unary '-' requires int or float", e.line, tc.curFile)
      if isSizedInt(sub):
        if sub.isUnsigned: cfail("TypeError", "Unary '-' is not defined for " & $sub & " (use a signed type)", e.line, tc.curFile)
        e.typ = tInt
        wrapSized(e, sub)
        return e.typ
      e.typ = sub
""")

p.edit("src/10_typechecker_expr.nim", "binary operators on sized numeric types",
r"""    if e.binOp in ["+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!="]:
      if lt.kind == tkFloat and rt.kind == tkInt and intLitToFloat(e.binRight): rt = tFloat
""",
r"""    # Sized numeric types (section 21): a literal takes the type of the other operand, same-typed operands compute on the 64-bit slot and the
    # result is wrapped back into the type (wrapSized); two different int types (or float32 and float) never mix silently.
    if (isSizedNum(lt) or isSizedNum(rt)) and
       e.binOp in ["+", "-", "*", "/", "div", "mod", "and", "or", "xor", "<", "<=", ">", ">=", "==", "!="]:
      if isSizedNum(lt) and not sameType(lt, rt) and tc.litToSized(e.binRight, lt): rt = lt
      elif isSizedNum(rt) and not sameType(lt, rt) and tc.litToSized(e.binLeft, rt): lt = rt
    if isSizedNum(lt) and sameType(lt, rt) and not (e.binOp == "/" and lt.kind == tkInt) and
       e.binOp in ["+", "-", "*", "/", "div", "mod", "and", "or", "xor"]:
      let isF = lt.kind == tkFloat
      case e.binOp
      of "+": e.fastOp = (if isF: fboAddFloat else: fboAddInt)
      of "-": e.fastOp = (if isF: fboSubFloat else: fboSubInt)
      of "*": e.fastOp = (if isF: fboMulFloat else: fboMulInt)
      of "/": e.fastOp = fboDivFloat
      else:
        if isF: cfail("TypeError", "'" & e.binOp & "' requires integers, got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
        e.fastOp = case e.binOp
          of "div": fboDivInt
          of "mod": fboModInt
          of "and": fboAndInt
          of "or": fboOrInt
          else: fboXorInt
      e.typ = (if isF: tFloat else: tInt)
      wrapSized(e, lt)
      return e.typ
    if isSizedInt(lt) and rt.kind == tkInt and e.binOp in ["shl", "shr", "ashr"]:
      e.fastOp = (if e.binOp == "shl": fboShlInt elif e.binOp == "shr": fboShrInt else: fboAshrInt)
      e.typ = tInt
      wrapSized(e, lt)
      return e.typ
    if lt.kind == rt.kind and lt.kind in {tkInt, tkFloat} and not sameType(lt, rt) and
       (e.binOp in ["+", "-", "*", "div", "mod", "and", "or", "xor", "<", "<=", ">", ">=", "==", "!="] or
        (e.binOp == "/" and lt.kind == tkFloat)):
      cfail("TypeError", "'" & e.binOp & "' needs operands of the same type, got (" & $lt & ", " & $rt &
            "); convert explicitly, e.g. int(x) or byte(x)", e.line, tc.curFile)
    if e.binOp in ["+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!="]:
      if lt.kind == tkFloat and rt.kind == tkInt and intLitToFloat(e.binRight): rt = tFloat
""")

p.edit("src/10_typechecker_expr.nim", "seq literal: a literal after a sized first item takes its type",
r"""        let it = tc.checkExpr(e.seqItems[i])
        if not sameType(first, it):
""",
r"""        var it = tc.checkExpr(e.seqItems[i])
        if isSizedNum(first) and not sameType(first, it) and tc.litToSized(e.seqItems[i], first): it = first
        if not sameType(first, it):
""")

# =====================================================================================================================
# 11_typechecker_stmt.nim: case patterns, default values, compound assignment
# =====================================================================================================================
p.edit("src/11_typechecker_stmt.nim", "case: literal patterns of a sized selector",
r"""        let vt = tc.checkExpr(pat.val)
        if not sameType(ct, vt):
          cfail("TypeError", "'of' branch value " & $vt & " does not match 'case' type " & $ct, s.line, tc.curFile)
        if pat.isRange:
          let ht = tc.checkExpr(pat.hiVal)
""",
r"""        var vt = tc.checkExpr(pat.val)
        if isSizedNum(ct) and not sameType(ct, vt) and tc.litToSized(pat.val, ct): vt = ct
        if not sameType(ct, vt):
          cfail("TypeError", "'of' branch value " & $vt & " does not match 'case' type " & $ct, s.line, tc.curFile)
        if pat.isRange:
          var ht = tc.checkExpr(pat.hiVal)
          if isSizedNum(ct) and not sameType(ct, ht) and tc.litToSized(pat.hiVal, ct): ht = ct
""")

p.edit("src/11_typechecker_stmt.nim", "default parameter value: literal -> sized parameter type",
r"""        if not sameType(pt, tc.checkExpr(p.defaultExpr)):
          cfail("TypeError", "Default value type mismatch for '" & p.name & "'", s.line, tc.curFile)
""",
r"""        let defT = tc.checkExpr(p.defaultExpr)
        if not sameType(pt, defT) and not tc.litToSized(p.defaultExpr, pt):
          cfail("TypeError", "Default value type mismatch for '" & p.name & "'", s.line, tc.curFile)
""")

p.edit("src/11_typechecker_stmt.nim", "compound assignment on a sized type = `a = a op b` (wraps)",
r"""      if userTarget or lt0.kind notin {tkInt, tkFloat, tkStr, tkSeq, tkJson}:
""",
r"""      if userTarget or lt0.kind notin {tkInt, tkFloat, tkStr, tkSeq, tkJson} or isSizedNum(lt0):    # sized: `b += 1` is `b = b + 1` (wrapSized, 10)
""")

# =====================================================================================================================
# 13_vm_builtins.nim: runtime of the conversions
# =====================================================================================================================
p.edit("src/13_vm_builtins.nim", "wrapToBits helper",
r"""proc evalBuiltin(vm: VM, fp: int, curClosure: ProcRef, name: string, args: seq[Expr], line: int): (bool, Val) =
""",
r"""# Two's complement wrap of `n` to `bits` bits (sized numeric types, section 21). 64 bits keep the int unchanged.
proc wrapToBits(n, bits: int, unsigned: bool): int =
  if bits >= 64: return n
  let m = n and ((1 shl bits) - 1)
  if unsigned or m < (1 shl (bits - 1)): result = m
  else: result = m - (1 shl bits)

proc evalBuiltin(vm: VM, fp: int, curClosure: ProcRef, name: string, args: seq[Expr], line: int): (bool, Val) =
""")

p.edit("src/13_vm_builtins.nim", "runtime: byte(x) .. float64(x)",
r"""    of "int", "parseInt":
      let v = av(0)
      case v.kind
      of vkInt: return (true, v)
""",
r"""    of "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint":
      # section 21: an integer wraps to the width of the type (two's complement); a string is parsed and range-checked
      let v = av(0)
      var n = 0
      case v.kind
      of vkInt: n = v.vInt
      of vkFloat: n = int(v.vFloat)
      of vkBool: n = ord(v.vBool)
      of vkEnum: n = v.vEnumType.enumOrdinal(v.vEnumOrd)
      of vkStr:
        try: n = parseInt(v.vStr.strip())
        except ValueError: rfail("Cannot parse " & name & " from '" & v.vStr & "'", line, "ValueError")
      else: discard
      var bits = 64
      var uns = false
      case name
      of "byte", "uint8": bits = 8; uns = true
      of "int8": bits = 8
      of "int16": bits = 16
      of "uint16": bits = 16; uns = true
      of "int32": bits = 32
      of "uint32": bits = 32; uns = true
      else: discard
      if v.kind == vkStr and wrapToBits(n, bits, uns) != n:
        rfail("'" & v.vStr.strip() & "' is out of range for " & name, line, "RangeDefect")
      return (true, Val(kind: vkInt, vInt: wrapToBits(n, bits, uns)))
    of "float32", "float64":
      let v = av(0)
      var f = 0.0
      case v.kind
      of vkFloat: f = v.vFloat
      of vkInt: f = float(v.vInt)
      of vkBool: f = (if v.vBool: 1.0 else: 0.0)
      of vkEnum: f = float(v.vEnumType.enumOrdinal(v.vEnumOrd))
      of vkStr:
        try: f = parseFloat(v.vStr.strip())
        except ValueError: rfail("Cannot parse " & name & " from '" & v.vStr & "'", line, "ValueError")
      else: discard
      if name == "float32": f = float(float32(f))      # round to single precision; the value stays a vkFloat
      return (true, Val(kind: vkFloat, vFloat: f))
    of "int", "parseInt":
      let v = av(0)
      case v.kind
      of vkInt: return (true, v)
""")

# =====================================================================================================================
# 16_runner_docs.nim: type names, builtin names, BuiltinDocs rows
# =====================================================================================================================
p.edit("src/16_runner_docs.nim", "NashBuiltinTypes: the sized numeric types",
r"""    "int", "float", "bool", "string", "void", "seq", "Table",
""",
r"""    "int", "float", "bool", "string", "void", "seq", "Table",
    "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint", "float32", "float64",
""")

p.edit("src/16_runner_docs.nim", "NashBuiltinFuncs: the conversion builtins",
r"""    "len", "ord", "chr", "int", "parseInt", "float", "parseFloat", "bool", "parseBool",
""",
r"""    "len", "ord", "chr", "int", "parseInt", "float", "parseFloat", "bool", "parseBool",
    "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint", "float32", "float64",
""")

_INT_SIG = "x: int | float | bool | enum | string"
_ROWS = [
    ("byte", "byte(%s): byte" % _INT_SIG, "Convert to byte (the same type as uint8, 0..255): integers wrap around, floats are truncated, strings are parsed and range-checked."),
    ("uint8", "uint8(%s): uint8" % _INT_SIG, "Convert to uint8 (= byte, 0..255): integers wrap around, floats are truncated, strings are parsed and range-checked. `0xFF'u8` is `uint8(0xFF)`."),
    ("int8", "int8(%s): int8" % _INT_SIG, "Convert to int8 (-128..127): integers wrap around (two's complement), floats are truncated, strings are parsed and range-checked."),
    ("int16", "int16(%s): int16" % _INT_SIG, "Convert to int16 (-32768..32767): integers wrap around, floats are truncated, strings are parsed and range-checked."),
    ("uint16", "uint16(%s): uint16" % _INT_SIG, "Convert to uint16 (0..65535): integers wrap around, floats are truncated, strings are parsed and range-checked."),
    ("int32", "int32(%s): int32" % _INT_SIG, "Convert to int32: integers wrap around (two's complement), floats are truncated, strings are parsed and range-checked."),
    ("uint32", "uint32(%s): uint32" % _INT_SIG, "Convert to uint32 (0..4294967295): integers wrap around, floats are truncated, strings are parsed and range-checked."),
    ("int64", "int64(%s): int" % _INT_SIG, "Convert to int64, which is the same type as int (64-bit): floats are truncated, strings are parsed."),
    ("uint64", "uint64(%s): uint64" % _INT_SIG, "Convert to uint64: the 64-bit pattern is kept (the value is stored in a signed 64-bit slot, so `<` and `div` treat values above 2^63-1 as negative)."),
    ("uint", "uint(%s): uint64" % _INT_SIG, "Convert to uint, which is the same type as uint64 (see uint64)."),
    ("float32", "float32(x: int | float | bool | enum | string): float32", "Convert to float32: the value is rounded to single precision (it is stored and printed as a 64-bit float)."),
    ("float64", "float64(x: int | float | bool | enum | string): float", "Convert to float64, which is the same type as float."),
]
_rows_text = "".join('  BuiltinDoc(name: "%s", sig: "%s", category: "Conversion", desc: "%s"),\n' % r for r in _ROWS)

p.edit("src/16_runner_docs.nim", "BuiltinDocs rows for the sized conversions (after `float`)",
r"""  BuiltinDoc(name: "float", sig: "float(x: int | float | string): float", category: "Conversion", desc: "Convert to float (strings are parsed)."),
""",
r"""  BuiltinDoc(name: "float", sig: "float(x: int | float | string): float", category: "Conversion", desc: "Convert to float (strings are parsed)."),
""" + _rows_text)


# =====================================================================================================================
# tests n400-n405 (expected output computed by hand; the maintainer runs them)
# =====================================================================================================================
def test(name, src, expected=None):
    p.new_file("tests/new/%s.nash" % name, "test " + name, src)
    if expected is not None:
        p.new_file("tests/new/%s.expected" % name, "expected " + name, expected)

test("n400_byte_basics", """# byte / uint8 basics: declarations, literals, same type, seq[byte]
var b: byte = 255
echo "b=" & $b
let c: uint8 = 0xFF
echo b == c
var xs: seq[byte] = @[1, 2, 255]
echo xs.len
echo "last=" & $(xs[2])
var s = 0
for x in xs:
  s += int(x)
echo "sum=" & $s
""", """b=255
true
3
last=255
sum=258
""")

test("n401_sized_arithmetic", """# sized arithmetic wraps around; explicit conversions mask to the width
var b: byte = 250
b += 10
echo "b=" & $b
var c: byte = 3
c = c - 5
echo "c=" & $c
let d = byte(200) + byte(100)
echo "d=" & $d
var i8: int8 = 127
i8 = i8 + 1
echo "i8=" & $i8
let m = byte(0xF0) and 0x3C
echo "m=" & $m
let n = not byte(0x0F)
echo "n=" & $n
let sh = byte(1) shl 7
echo "sh=" & $sh
let sh2 = byte(0x81) shl 1
echo "sh2=" & $sh2
echo int(byte(300))
echo int(int8(200))
echo int(uint16(70000))
echo int(int32(4294967295))
echo int(uint32(-1))
let f: float32 = 16777216.0
echo f + 1.0 == f
echo float32(16777217) == f
var g: float32 = 0.5
g *= 3
echo "g=" & $g
""", """b=4
c=254
d=44
i8=-128
m=48
n=240
sh=128
sh2=2
44
-56
4464
-1
4294967295
true
true
g=1.5
""")

test("n402_hex_escapes", """# \\xHH escapes in double-quoted, single-quoted and interpolated strings
let s = "\\x41\\x42\\x43"
echo s
echo s.len
let t = "\\x48i"
echo t
echo 'a\\x62c'
echo ord("\\x7f")
echo &"{1 + 1}\\x21"
let z = "a\\x00b"
echo z.len
""", """ABC
3
Hi
abc
127
2!
3
""")

test("n402b_hex_escape_error", """# expect-error: hex digits
echo "\\xZ1"
""")

test("n403_literal_suffixes", """# Nim numeric literal suffixes, with and without the apostrophe
let a = 0xFF'u8
echo "a=" & $a
let b = 0xFFu8
echo "b=" & $b
let c = 100'i32
echo "c=" & $c
let d = -5'i8
echo "d=" & $d
let f = 1.5'f32
echo "f=" & $f
let g = 3'f64
echo g == 3.0
let h = 0b1010'u16
echo "h=" & $h
let u = 4294967295'u32
echo "u=" & $u
let e = 10u8
echo "e=" & $e
""", """a=255
b=255
c=100
d=-5
f=1.5
true
h=10
u=4294967295
e=10
""")

test("n404_sized_overloads", """# overloading on sized types, literal arguments, defaults and object fields
proc describe(x: int): string = "int"
proc describe(x: byte): string = "byte"
proc describe(x: int16): string = "int16"
proc describe(x: float32): string = "float32"
proc describe(x: float): string = "float"

echo describe(5)
echo describe(byte(5))
echo describe(5'u8)
echo describe(int16(5))
echo describe(1.5'f32)
echo describe(1.5)

proc twice(x: byte): byte = x * 2
echo twice(100)
echo twice(200)

proc plus(a: int8 = 1, b: int8 = 2): int8 = a + b
echo plus()
echo plus(100, 100)

type Pixel = object
  r: byte
  g: byte
var p = Pixel(r: 255, g: 16)
echo int(p.r) + int(p.g)
""", """int
byte
byte
int16
float32
float
200
144
3
-56
271
""")

test("n405_byte_literal_range", """# expect-error: out of range for byte
var b: byte = 300
echo b
""")

test("n405b_mixed_int_types", """# expect-error: got (byte, int)
var b: byte = 5
var i = 3
echo b + i
""")

test("n405c_int_to_byte", """# expect-error: declared as byte, got int
var i = 7
var b: byte = i
echo b
""")

# =====================================================================================================================
# ARCHITECTURE.md (R8): revision line, history, section 14.9 board, 15, 17, 21.6
# =====================================================================================================================
p.edit("ARCHITECTURE.md", "revision number", "**Revision 87** (2026-12-08).", "**Revision 88** (2026-12-08).")

p.edit("ARCHITECTURE.md", "history entry rev 88",
"""buffered `FileStream` I/O (14.9, 15, 17, 21); no source change.
""",
"""buffered `FileStream` I/O (14.9, 15, 17, 21); no source change.
rev 88 = binary round 1 `bin-1-types-literals`: `NType.intBits` / `isUnsigned`, the types `byte`/`uint8`/`int8`/`int16`/`uint16`/`int32`/`uint32`/`uint64`/`uint`/`float32` (`int64` = `int`, `float64` = `float`), `sameType` compares the sub-kind (04, 08), `\\xHH` string escapes and the literal suffixes `'u8` .. `'f64` (the lexer emits `<type> ( <number> )`, 06), the conversion builtins `byte(x)` .. `float64(x)` (09, 13, 16), int/float literal coercion to a sized type (`litToSized`, 10, 11), arithmetic on sized types wraps around (`wrapSized`, 10), tests n400-n405c (not yet run by the maintainer: expected 308 + 9 = 317 tests; `check_sync.py`: 249 + 12 = 261 builtins typed, 255 + 12 = 267 documented rows, 48 lexer words).
""")

p.edit("ARCHITECTURE.md", "work board row (14.9)",
"| planned (4 rounds, section 21) |",
"| round 1 `bin-1-types-literals` delivered (rev 88, not yet run); rounds 2-4 planned (section 21) |")

p.edit("ARCHITECTURE.md", "section 15: sized integers are no longer 'not implemented'",
"generic procs nested in procs, sized integers (`uint8`, `int32`…), user `++`/`--`,",
"generic procs nested in procs, user `++`/`--`,")

p.edit("ARCHITECTURE.md", "section 15: looseness of the sized types",
"""Known looseness (accepted for now; revisit when convenient):

""",
"""Known looseness (accepted for now; revisit when convenient):

* Sized numeric types (section 21, rev 88): arithmetic WRAPS around (`byte(200) + byte(100)` is 44, Nim's `-d:danger` behaviour; there is no overflow error) and costs one extra builtin call per operation, so use them for data layout, not for hot loops; `uint64` lives in a signed 64-bit slot, so `<`, `div`, `mod` and `shr` treat values above 2^63-1 as negative and an int literal above `high(int)` is a lexer error; `shr` on a signed sized type shifts the sign-extended value; a suffixed literal is a conversion, so `300'u8` wraps to 44 instead of being a compile error (an explicit `byte(300)` wraps as designed); `float32` values are rounded to single precision but stored and printed as 64-bit floats (`0.1'f32` prints `0.10000000149011612`); sized values never convert implicitly except literals (no `byte` -> `int` widening: write `int(b)`); builtins that take an `int` or an element (`add`, `chr`, indexing with a `byte`, ...) do not coerce literals or sized values yet (`xs.add(1'u8)`, not `xs.add(1)`); `\\x` was a plain `x` before rev 88 and `\\x` without two hex digits is now a LexerError.
""")

p.edit("ARCHITECTURE.md", "decision log (17): round 1 decisions",
"""| (plan, section 21) `byte`/`uint8` and sized numerics""",
"""| (rev 88, section 21) Arithmetic and unary `-` / `not` on a sized type compute with the ordinary fast op and the node is wrapped in a call of the conversion builtin (`byte(a + b)`, `wrapSized` in 10); compound assignment on a sized variable is rewritten to `a = a op b`; mixing two different int types, or float32 with float, is a TypeError; an int/float literal converts to the type of its operand / target (`litToSized`, range-checked), also for a seq literal and for a literal argument of the chosen overload (matching uses the pure `litFitsDeep`) | wrap-around with zero VM change (R9, `14` untouched); the literal rules are the ones Nim has and keep `describe(5)` choosing the `int` overload; the explicit-conversion rule avoids silent widening bugs |
| (rev 88, section 21) A literal suffix is lexed into `<type> ( <number> )` (like `f"x"`), the six `ekCall` builtins `byte` .. `float64` do the masking at run time | no new token / AST kind (R9); the cost is that an out-of-range suffixed literal wraps instead of being a compile error |
| (plan, section 21) `byte`/`uint8` and sized numerics""")

p.edit("ARCHITECTURE.md", "21.6 status board: round 1",
"| 1 | `bin-1-types-literals` | planned | n400–n405 | Send: `04, 06, 08, 09, 10, 11, 13, 16, ARCHITECTURE.md, interfaces.txt, tools.txt` |",
"| 1 | `bin-1-types-literals` | delivered (rev 88, base `cae66d0`), not yet run by the maintainer | n400, n401, n402, n402b, n403, n404, n405, n405b, n405c | Send: `04, 06, 08, 09, 10, 11, 13, 16, ARCHITECTURE.md, interfaces.txt, tools.txt`. Notes for round 2: the helpers `wrapToBits` (13), `litToSized` / `litFitsDeep` / `wrapSized` (10) and `isSizedInt` / `isSizedNum` (04) exist; `toBytes` / `pack*` should return `seq[byte]` (type `byte`); `unpack*` take `seq[byte]` or `string`; `add`, `chr`, `toHex` do not coerce literals yet (see section 15) |")

p.run()
