#!/usr/bin/env python3
"""
Round A `bin-5-hardening` of ARCHITECTURE.md section 21.8 (correctness hardening of the sized-integer / JSON / uint64 work).
Run from the repository root:  python3 tools/patch_bin5_hardening.py --dry-run   then without the flag.

base commit seen by the author: 95df045 (branch dev-byte_uint8); nothing was compiled or run.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-5-hardening",
          title="range-checked typed JSON ints, uint64 JSON / default / unpackU64, signed shr, suffixed literal range, "
                "float->int conversions, toHex width from the static type (section 21.8 round A)",
          requires=[])

# ======================================================================================================================
# 05_values_json.nim
# ======================================================================================================================
p.edit("src/05_values_json.nim", "defaultVal: a uint64 starts with the unsigned flag (finding 3)",
r"""  of tkInt: Val(kind: vkInt, vInt: 0)
  of tkFloat: Val(kind: vkFloat, vFloat: 0.0)
""",
r"""  of tkInt: Val(kind: vkInt, vInt: 0, vUns: t.isUnsigned and t.intBits >= 64)
  of tkFloat: Val(kind: vkFloat, vFloat: 0.0)
""")

p.edit("src/05_values_json.nim", "typed JSON: range-checked sized integers (helpers + jsonNodeToTypedVal tkInt, findings 1, 2)",
r"""proc jsonNodeToTypedVal(jn: JsonNode, t: NType, line: int): Val =
  case t.kind
  of tkJson: return Val(kind: vkJson, vJson: jn)
  of tkInt:
    if jn.kind != JInt: rfail("JSON expected int, got " & $jn.kind, line)
    return Val(kind: vkInt, vInt: int(jn.getBiggestInt()))
""",
r"""# Typed JSON integers (section 21.8, round A): a number outside the range of its type is a RangeDefect, worded like the string conversions
# of 13 ("'300' is out of range for byte"). `neg` / `mag` are the sign and the magnitude of the number; `uint64` reads 0 .. 2^64-1 and sets
# Val.vUns (the flag stays advisory, D2); plain `int` keeps the full int64 range.
proc jsonIntVal(neg: bool, mag: uint64, t: NType, what: string, line: int): Val =
  let bits = (if t.intBits == 0: 64 else: t.intBits)
  var ok = true
  if t.isUnsigned:
    if neg: ok = mag == 0'u64
    elif bits < 64: ok = mag <= (1'u64 shl bits) - 1'u64
  elif neg: ok = mag <= (1'u64 shl (bits - 1))
  else: ok = mag <= (1'u64 shl (bits - 1)) - 1'u64
  if not ok: rfail("'" & what & "' is out of range for " & $t, line, "RangeDefect")
  let slot = (if neg: cast[int](0'u64 - mag) else: cast[int](mag))
  Val(kind: vkInt, vInt: slot, vUns: t.isUnsigned and bits >= 64)

# true when `s` is an optional '-' followed by digits only (an integer token, as opposed to a float token)
proc jsonIsIntToken(s: string): bool =
  var i = 0
  if s.len > 0 and s[0] == '-': i = 1
  if i >= s.len: return false
  while i < s.len:
    if s[i] notin {'0'..'9'}: return false
    inc i
  true

# A Table key of an integer type: `parseInt`, then the same range check; a uint64 key above high(int) is read as unsigned.
proc jsonIntKey(k: string, kt: NType, line: int): Val =
  var n = 0
  var parsed = false
  try:
    n = parseInt(k)
    parsed = true
  except ValueError: discard
  if parsed:
    let un = cast[uint64](n)
    return jsonIntVal(n < 0, (if n < 0: 0'u64 - un else: un), kt, k, line)
  if kt.isUnsigned and kt.intBits >= 64:
    var u = 0'u64
    var uOk = false
    try:
      u = parseBiggestUInt(k.strip())
      uOk = true
    except ValueError: discard
    if uOk: return Val(kind: vkInt, vInt: cast[int](u), vUns: true)
  rfail("Cannot parse JSON key '" & k & "' as int", line)

proc jsonNodeToTypedVal(jn: JsonNode, t: NType, line: int): Val =
  case t.kind
  of tkJson: return Val(kind: vkJson, vJson: jn)
  of tkInt:
    if jn.kind != JInt: rfail("JSON expected int, got " & $jn.kind, line)
    let jb = jn.getBiggestInt()
    let jub = cast[uint64](jb)
    return jsonIntVal(jb < 0, (if jb < 0: 0'u64 - jub else: jub), t, $jb, line)
""")

p.edit("src/05_values_json.nim", "typed JSON (JsonNode path): Table key of an integer type is range-checked",
r"""        of tkInt:
          try: Val(kind: vkInt, vInt: parseInt(k))
          except ValueError: rfail("Cannot parse JSON key '" & k & "' as int", line)
""",
r"""        of tkInt: jsonIntKey(k, t.tabKey, line)
""")

p.edit("src/05_values_json.nim", "typed JSON (fast path): sized int range check, uint64 over 0 .. 2^64-1 (findings 1, 2)",
r"""      let (isFlt, iv, _) = p.fjpParseNumberToken()
      if not isFlt:
        return Val(kind: vkInt, vInt: int(iv))
      p.pos = saved
""",
r"""      let (isFlt, iv, _) = p.fjpParseNumberToken()
      if not isFlt:
        let ivUb = cast[uint64](iv)
        return jsonIntVal(iv < 0, (if iv < 0: 0'u64 - ivUb else: ivUb), t, $iv, p.line)
      # an integer token outside the int64 range (fjpParseNumberToken reports it as a float): only a uint64 holds it, up to 2^64-1
      let intTok = p.s[saved ..< p.pos]
      if jsonIsIntToken(intTok):
        if t.isUnsigned and t.intBits >= 64 and intTok[0] != '-':
          var wideOk = false
          var wideVal = 0'u64
          try:
            wideVal = parseBiggestUInt(intTok)
            wideOk = true
          except ValueError: discard
          if wideOk: return Val(kind: vkInt, vInt: cast[int](wideVal), vUns: true)
        rfail("'" & intTok & "' is out of range for " & $t, p.line, "RangeDefect")
      p.pos = saved
""")

p.edit("src/05_values_json.nim", "typed JSON (fast path): Table key of an integer type is range-checked",
r"""        of tkInt:
          try: Val(kind: vkInt, vInt: parseInt(k))
          except ValueError: rfail("Cannot parse JSON key '" & k & "' as int", p.line)
""",
r"""        of tkInt: jsonIntKey(k, t.tabKey, p.line)
""")

# ======================================================================================================================
# 06_lexer.nim
# ======================================================================================================================
p.edit("src/06_lexer.nim", "helpers: magnitude of an integer literal and the range of a suffixed literal (finding 6, D3)",
r"""proc readRawStr(src: string, i: var int, line: int, file = "", q = '"'): string =
""",
r"""# Section 21.8 (round A, D3): a suffixed integer literal must fit its type (`300'u8` is a LexerError; the explicit `byte(300)` still wraps).
# `litMagnitude` is the value of the digits in `radix` (false when it does not fit 64 bits), `suffixedLitFits` the range test:
# a decimal literal of a signed type may use the positive range (or one more when it follows a unary minus: `-128'i8`; int64 stops at
# high(int)), a hex / binary / octal literal or an unsigned type may use all the bits of the type (a bit pattern: `0xFF'i8` is -1 as in Nim).
proc litMagnitude(digits: string, radix: int): (bool, uint64) =
  var v = 0'u64
  let r = uint64(radix)
  for c in digits:
    var d = 99
    case c
    of '0'..'9': d = ord(c) - ord('0')
    of 'a'..'f': d = ord(c) - ord('a') + 10
    of 'A'..'F': d = ord(c) - ord('A') + 10
    else: discard
    if d >= radix: return (false, 0'u64)
    if v > (high(uint64) - uint64(d)) div r: return (false, 0'u64)
    v = v * r + uint64(d)
  (true, v)

proc suffixedLitFits(mag: uint64, fits64: bool, typeName: string, radix: int, negated: bool): bool =
  if not fits64: return false
  var bits = 64
  case typeName
  of "uint8", "int8": bits = 8
  of "uint16", "int16": bits = 16
  of "uint32", "int32": bits = 32
  else: discard
  if radix != 10 or typeName.startsWith("uint"):
    return bits >= 64 or mag <= (1'u64 shl bits) - 1'u64
  if bits >= 64: return mag <= 9223372036854775807'u64
  if negated: return mag <= (1'u64 shl (bits - 1))
  mag <= (1'u64 shl (bits - 1)) - 1'u64

proc readRawStr(src: string, i: var int, line: int, file = "", q = '"'): string =
""")

p.edit("src/06_lexer.nim", "helper: is the literal being read preceded by a unary minus (D3 signed edge)",
r"""proc isSoftNl(t: Token): bool = t.kind == tokNewline and t.lexeme.len > 0
""",
r"""proc isSoftNl(t: Token): bool = t.kind == tokNewline and t.lexeme.len > 0

# the last token is a unary minus (the one before it does not end an expression): `-128'i8` yes, `x - 128'i8` no (21.8, D3)
proc litNegated(toks: seq[Token]): bool =
  if toks.len == 0 or toks[^1].kind != tokOp or toks[^1].lexeme != "-": return false
  toks.len == 1 or toks[^2].kind notin softExprEnds
""")

p.edit("src/06_lexer.nim", "hex / binary / octal literal with a suffix: range check (D3)",
r"""          if hexSufName.startsWith("float"):
            cfail("LexerError", "a float suffix cannot follow the integer literal '" & src[start ..< i] & "'", line, file)
          i += hexSufLen
""",
r"""          if hexSufName.startsWith("float"):
            cfail("LexerError", "a float suffix cannot follow the integer literal '" & src[start ..< i] & "'", line, file)
          let radixN = (if radix == 'x': 16 elif radix == 'b': 2 else: 8)
          let (fitsH, magH) = litMagnitude(digits, radixN)
          if not suffixedLitFits(magH, fitsH, hexSufName, radixN, false):
            cfail("LexerError", "Integer literal '" & src[start ..< i + hexSufLen] & "' is out of range for " & hexSufName, line, file)
          i += hexSufLen
""")

p.edit("src/06_lexer.nim", "decimal literal with a suffix: range check (D3); uint64 keeps its own check below",
r"""        i += decSufLen
        # `18446744073709551615'u64`: above high(int) the token carries the two's complement bit pattern (a negative number), the same
""",
r"""        i += decSufLen
        if not isFloat and not decSufName.startsWith("float") and decSufName != "uint64":
          let (fitsD, magD) = litMagnitude(numStr, 10)
          if not suffixedLitFits(magD, fitsD, decSufName, 10, litNegated(result)):
            cfail("LexerError", "Integer literal '" & src[start ..< i] & "' is out of range for " & decSufName, line, file)
        # `18446744073709551615'u64`: above high(int) the token carries the two's complement bit pattern (a negative number), the same
""")

# ======================================================================================================================
# 09_typechecker_builtins.nim
# ======================================================================================================================
p.edit("src/09_typechecker_builtins.nim", "unpackU64LE / unpackU64BE are typed uint64 (finding 4, D4)",
r"""    return (true, (if name.startsWith("unpackF"): tFloat else: tInt))
""",
r"""    if name.startsWith("unpackF"): return (true, tFloat)
    if name == "unpackU64LE" or name == "unpackU64BE": return (true, tc.types["uint64"])     # D4 (21.8 round A): unsigned, flagged in 13
    return (true, tInt)
""")

# ======================================================================================================================
# 10_typechecker_expr.nim
# ======================================================================================================================
p.edit("src/10_typechecker_expr.nim", "shr on a signed sized type is a logical shift of its own width (finding 5, D5)",
r"""    if isSizedInt(lt) and rt.kind == tkInt and e.binOp in ["shl", "shr", "ashr"]:
      e.fastOp = (if e.binOp == "shl": fboShlInt elif e.binOp == "shr": fboShrInt else: fboAshrInt)
""",
r"""    if isSizedInt(lt) and rt.kind == tkInt and e.binOp in ["shl", "shr", "ashr"]:
      if e.binOp == "shr" and not lt.isUnsigned and lt.intBits in [8, 16, 32]:
        # D5 (21.8 round A): the slot holds the sign-extended value, so mask it to the type's width before the logical shift
        # (`int8(-1) shr 1` is 127 as in Nim); the wrap below cuts the result to the width again
        e.binLeft = Expr(line: e.line, kind: ekBinary, binOp: "and", fastOp: fboAndInt, binLeft: e.binLeft,
                         binRight: Expr(line: e.line, kind: ekInt, intVal: (1 shl lt.intBits) - 1, typ: tInt), typ: tInt)
      e.fastOp = (if e.binOp == "shl": fboShlInt elif e.binOp == "shr": fboShrInt else: fboAshrInt)
""")

p.edit("src/10_typechecker_expr.nim", "toHex(x) of a sized int without len: the width comes from the static type, method-call form (finding 8, D7)",
r"""        let (isB, bt) = tc.checkBuiltinCall(mname, ufcsArgs, e.line)
        if isB:
          tc.checkFuncBuiltin(mname, e.line)
          e.typ = bt; return e.typ
""",
r"""        let (isB, bt) = tc.checkBuiltinCall(mname, ufcsArgs, e.line)
        if isB:
          tc.checkFuncBuiltin(mname, e.line)
          if mname == "toHex" and e.callArgs.len == 0 and isSizedInt(recvT):
            # D7 (21.8 round A): `x.toHex()` of a sized int gets its width (bits / 4 digits) from the static type; the VM stays type-erased
            e.callArgs.add(Expr(line: e.line, kind: ekInt, intVal: recvT.intBits div 4, typ: tInt))
          e.typ = bt; return e.typ
""")

p.edit("src/10_typechecker_expr.nim", "toHex(x) of a sized int without len: the width comes from the static type, call form (finding 8, D7)",
r"""      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line, e.callStd)
      if isB:
        tc.checkFuncBuiltin(fnName, e.line)
        e.typ = bt; return e.typ
""",
r"""      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line, e.callStd)
      if isB:
        tc.checkFuncBuiltin(fnName, e.line)
        if fnName == "toHex" and e.callArgs.len == 1 and isSizedInt(e.callArgs[0].typ):
          # D7 (21.8 round A): the width (bits / 4 digits) of a sized int comes from the static type; a plain `int` keeps the shortest even form
          e.callArgs.add(Expr(line: e.line, kind: ekInt, intVal: e.callArgs[0].typ.intBits div 4, typ: tInt))
        e.typ = bt; return e.typ
""")

# ======================================================================================================================
# 13_vm_builtins.nim
# ======================================================================================================================
p.edit("src/13_vm_builtins.nim", "helper floatToIntSlot: defined float -> integer conversion (finding 7, D6)",
r"""  if unsigned or m < (1 shl (bits - 1)): result = m
  else: result = m - (1 shl bits)
""",
r"""  if unsigned or m < (1 shl (bits - 1)): result = m
  else: result = m - (1 shl bits)

# Float -> integer slot for the conversion builtins (21.8, D6): truncate toward zero; NaN, an infinity and a value outside the 64-bit range
# are a RangeDefect (`uint64` accepts up to 2^64-1 and keeps the value as its two's complement bit pattern); the caller then wraps to the width.
proc floatToIntSlot(f: float, name: string, toU64: bool, line: int): int =
  if (f - f) != 0.0 or f < -9223372036854775808.0 or f >= 18446744073709551616.0 or (not toU64 and f >= 9223372036854775808.0):
    rfail("float " & $f & " is out of range for " & name, line, "RangeDefect")
  if toU64 and f >= 9223372036854775808.0: return cast[int](uint64(f))
  int(f)
""")

p.edit("src/13_vm_builtins.nim", "unpackU64LE / unpackU64BE results carry the unsigned flag (D4)",
r"""      return (true, Val(kind: vkInt, vInt: binUnpackInt(uchunk, name[9] == 'L', name[6] == 'I')))
""",
r"""      return (true, Val(kind: vkInt, vInt: binUnpackInt(uchunk, name[9] == 'L', name[6] == 'I'), vUns: name[6] == 'U' and name[7] == '6'))
""")

p.edit("src/13_vm_builtins.nim", "conversion builtins: float -> integer is defined for every input (D6)",
r"""      of vkFloat:
        if toU64 and v.vFloat >= 9223372036854775808.0:
          # above high(int) the unsigned value is kept as its two's complement bit pattern (rev 96)
          if v.vFloat >= 18446744073709551616.0: rfail("float " & $v.vFloat & " is out of range for " & name, line, "RangeDefect")
          n = cast[int](uint64(v.vFloat))
        else: n = int(v.vFloat)
""",
r"""      of vkFloat: n = floatToIntSlot(v.vFloat, name, toU64, line)     # above high(int) a uint64 keeps its two's complement bit pattern (rev 96)
""")

p.edit("src/13_vm_builtins.nim", "int(x) of a float: same defined conversion (D6)",
r"""      of vkFloat: return (true, Val(kind: vkInt, vInt: int(v.vFloat)))
      of vkBool: return (true, Val(kind: vkInt, vInt: ord(v.vBool)))
""",
r"""      of vkFloat: return (true, Val(kind: vkInt, vInt: floatToIntSlot(v.vFloat, name, false, line)))
      of vkBool: return (true, Val(kind: vkInt, vInt: ord(v.vBool)))
""")

# ======================================================================================================================
# 16_runner_docs.nim  (BuiltinDocs rows, R8)
# ======================================================================================================================
p.edit("src/16_runner_docs.nim", "BuiltinDocs toHex: a sized int uses the width of its type",
r"""else exactly `len` digits (0..64), cut or zero-padded on the left (`toHex(255, 4)` is `00ff`).""",
r"""else exactly `len` digits (0..64), cut or zero-padded on the left (`toHex(255, 4)` is `00ff`). A sized int (`byte`, `int16`, `uint32`, `uint64`, ...) without `len` uses the width of its type (2, 4, 8 or 16 digits): `toHex(int8(-1))` is `ff`, `toHex(uint16(5))` is `0005`.""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs unpackU64LE returns uint64",
r"""unpackU64LE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a unsigned 64-bit integer (8 bytes, little endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short. The 64-bit pattern is returned as an int, so a value above 2^63-1 is negative.""",
r"""unpackU64LE(buf: seq[byte] | string, offset: int = 0): uint64", category: "Binary", desc: "Read an unsigned 64-bit integer (8 bytes, little endian) at `offset` of a seq[byte] or a string; the result is a uint64 (printed and compared as unsigned above 2^63-1; `int(x)` gives the signed bit pattern). Raises IndexDefect when the buffer is too short.""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs unpackU64BE returns uint64",
r"""unpackU64BE(buf: seq[byte] | string, offset: int = 0): int", category: "Binary", desc: "Read a unsigned 64-bit integer (8 bytes, big endian) at `offset` of a seq[byte] or a string; the result is an int. Raises IndexDefect when the buffer is too short. The 64-bit pattern is returned as an int, so a value above 2^63-1 is negative.""",
r"""unpackU64BE(buf: seq[byte] | string, offset: int = 0): uint64", category: "Binary", desc: "Read an unsigned 64-bit integer (8 bytes, big endian) at `offset` of a seq[byte] or a string; the result is a uint64 (printed and compared as unsigned above 2^63-1; `int(x)` gives the signed bit pattern). Raises IndexDefect when the buffer is too short.""")

# ======================================================================================================================
# 22_pager_manual.nim  (keep every line <= 78 columns)
# ======================================================================================================================
p.edit("src/22_pager_manual.nim", "manual 3: literal range, float conversions, signed shr",
r"""  literals. byte(x), int16(x) ... convert and wrap around (byte(300) is
  44), and so do + - * and or xor not shl on a sized type. Two different
""",
r"""  literals; a suffixed literal that does not fit is an error (300'u8,
  128'i8; -128'i8 is fine). byte(x), int16(x) ... convert and wrap around
  (byte(300) is 44; a float is cut toward zero first, and NaN, inf or a
  value beyond 64 bits is a RangeDefect), and so do + - * and or xor not
  shl on a sized type. shr on a signed sized type shifts the bits of its
  own width (int8(-1) shr 1 is 127). Two different
""")

p.edit("src/22_pager_manual.nim", "manual 7: unpackU64 is a uint64, toHex width of a sized int",
r"""  one back from a seq[byte] or a string and gives an int (float for F32
  and F64); a U64 above 2^63-1 comes back negative. pack raises
  RangeDefect for a value that does not fit (it never truncates), unpack
  raises IndexDefect past the end. toHex(x) (lower case; also toHex(n, len)
  for an int) and fromHex(s); base64Encode(x), base64Decode(s) (a seq[byte])
""",
r"""  one back from a seq[byte] or a string and gives an int (float for F32
  and F64, uint64 for U64). pack raises
  RangeDefect for a value that does not fit (it never truncates), unpack
  raises IndexDefect past the end. toHex(x) (lower case; also toHex(n, len)
  for an int; a sized int has the width of its type: toHex(int8(-1)) is ff)
  and fromHex(s); base64Encode(x), base64Decode(s) (a seq[byte])
""")

p.edit("src/22_pager_manual.nim", "manual 13: known limits of sized numbers",
r"""  never convert implicitly except literals (write int(b)). uint64 lives in
  a signed 64-bit slot, so < div mod shr treat values above 2^63-1 as
  negative; a literal above high(int) is an error. float32 is rounded to
  single precision but stored and printed as a 64-bit float. 300'u8 wraps
  to 44 (byte(300) too). A seq[byte] costs one value per byte: read big
""",
r"""  never convert implicitly except literals (write int(b)). uint64 lives in
  a signed 64-bit slot; its results carry an unsigned flag, so printing and
  comparing read values above 2^63-1 as unsigned (int(x) gives the signed
  bit pattern); an unsuffixed literal above high(int) is an error. float32
  is rounded to single precision but stored and printed as a 64-bit float.
  byte(300) wraps to 44, but the literal 300'u8 is a compile error.
  A seq[byte] costs one value per byte: read big
""")

# ======================================================================================================================
# ARCHITECTURE.md  (R8; revision 97 -> 98)
# ======================================================================================================================
p.edit("ARCHITECTURE.md", "revision number",
r"""**Revision 97** (2026-12-10).""",
r"""**Revision 98** (2026-12-10).""")

p.edit("ARCHITECTURE.md", "history entry rev 98",
r"""The header said revision 95 although rev 96 was already in the history: now 97. No source change.
""",
r"""The header said revision 95 although rev 96 was already in the history: now 97. No source change.
rev 98 = `bin-5-hardening` (21.8 round A, built from `95df045`, NOT yet run by the maintainer): typed JSON integers are range-checked per sized type and `uint64` reads 0 .. 2^64-1 (05: `jsonIntVal`, `jsonIsIntToken`, `jsonIntKey`), `defaultVal` flags a uint64 (05), `unpackU64LE` / `unpackU64BE` return `uint64` (09, 13), `shr` on a signed sized type is a logical shift of its own width (10), a suffixed literal out of range is a LexerError (06: `litMagnitude`, `suffixedLitFits`, `litNegated`), float -> integer conversions are defined for every input (13: `floatToIntSlot`), `toHex(x)` of a sized int takes its width from the static type (10); `BuiltinDocs` (16), manual (22), 15, 17, 21.8 updated; tests n422-n428 (not yet run).
""")

p.edit("ARCHITECTURE.md", "work board 14.9: state of the binary follow-up",
r"""planned (rev 97); state per round: 21.8.7 |""",
r"""A built, not yet run (rev 98); B, C planned; state per round: 21.8.7 |""")

p.edit("ARCHITECTURE.md", "section 15: sized-numeric bullet (shr, suffixed literal, float conversion)",
r"""`shr` on a signed sized type shifts the sign-extended value; a suffixed literal is a conversion, so `300'u8` wraps to 44 instead of being a compile error (an explicit `byte(300)` wraps as designed); """,
r"""`shr` on a signed sized type is a logical shift of the type's own width (`int8(-1) shr 1` is 127, rev 98); a suffixed literal that does not fit its type is a LexerError (`300'u8`, `0x1FF'u8`, `128'i8`; `-128'i8` and `0xFF'i8`, the bit pattern -1 as in Nim, are accepted; `-9223372036854775808'i64` is not; an explicit `byte(300)` still wraps as designed); a float converted to an integer type is cut toward zero first, and NaN, an infinity or a value outside the 64-bit range is a RangeDefect (rev 98); """)

p.edit("ARCHITECTURE.md", "section 15: binary helpers bullet (unpackU64, toHex width)",
r"""`unpackU64*` above 2^63-1 is negative (signed slot); """,
r"""`unpackU64*` returns a `uint64` since rev 98 (write `int(...)` for an int); typed JSON integers are range-checked since rev 98 (`fromJson("300", byte)` is a RangeDefect), but a JSON integer above `high(int)` is read as `uint64` only by the typed text path (`fromJson(text, T)`), not from an already parsed `json` value; """)

p.edit("ARCHITECTURE.md", "section 15: toHex width",
r"""`toHex` of a sized int does not know its width (`toHex(int8(-1))` is 16 digits, pass `len`); """,
r"""`toHex` of a sized int takes its width from the static type since rev 98 (`toHex(int8(-1))` is `ff`, `toHex(uint64(255))` has 16 digits; a plain `int` keeps the shortest even form; pass `len` for another width); """)

p.edit("ARCHITECTURE.md", "section 21.3: API row of unpack",
r"""`(buf: seq[byte] \| string, offset: int = 0): int \| float` — read 2, 4, or 8 bytes at `offset` (raises `IndexDefect` if out of bounds)""",
r"""`(buf: seq[byte] \| string, offset: int = 0): int \| float` (`unpackU64LE` / `unpackU64BE`: `uint64`, rev 98) — read 2, 4, or 8 bytes at `offset` (raises `IndexDefect` if out of bounds)""")

p.edit("ARCHITECTURE.md", "decision log: the round-A rows",
r"""| (rev 97, section 21.8) Planned: a suffixed literal out of range (`300'u8`) is a LexerError""",
r"""| (rev 98, section 21.8) `unpackU64LE` / `unpackU64BE` return `uint64` (flag set); this replaces the `unpack*` returns `int` clause of the rev 90 row for these two builtins only; the other `unpack*` stay `int` / `float` | a value above 2^63-1 printed negative unless the script wrapped it in `uint64(...)`; the type now says what the data is | Scripts that assign the result to an `int` write `int(x)` (a compile-time TypeError otherwise) |
| (rev 98, section 21.8) `toHex(x)` of a sized int takes the width of its static type, a plain `int` keeps the shortest even form (`toHex(255)` is `ff`, `toHex(-1)` has 16 digits) | D7 of 21.8.2 said 16 digits for `int` too, but `toHex(255)` is `ff` in the manual, in `BuiltinDocs` and in n407 (rev 90), and nothing showed that this was meant to change; a sized int has a width worth printing | The width is added by the checker as the `len` argument (a literal), so a call through any path that skips the checker keeps the old form |
| (rev 98, section 21.8) A hex / binary / octal literal with a suffix may use all the bits of its type (`0xFF'i8` is -1), a decimal literal must fit the range (a decimal literal of a signed type may be one larger after a unary minus: `-128'i8`); `int64` decimal literals stop at `high(int)` | D3 asked for a LexerError beyond the range and listed `0x1FF'u8`, `-129'i8`; Nim reads a hex literal with a signed suffix as a bit pattern, and rejecting `0xFF'i8` would break scripts that follow that habit | The unary minus is recognised from the previous token (`litNegated`, 06): `x - 128'i8` is an error, `x = -128'i8` is valid |
| (rev 98, section 21.8) Typed JSON: an integer outside the range of its target type is a RangeDefect (`'300' is out of range for byte`), also for Table keys and for plain `int` beyond the int64 range; `uint64` reads 0 .. 2^64-1 from text | silent wrong values (`fromJson("999999", byte)`) are worse than an error | An integer above `high(int)` inside an already parsed `json` value is a float there, so `uint64` cannot be read exactly from it |
| (rev 97, section 21.8; done in rev 98) A suffixed literal out of range (`300'u8`) is a LexerError""")

p.edit("ARCHITECTURE.md", "21.8.1: re-verification of the findings by the author of round A",
r"""
#### 21.8.2 Design decisions (do not "fix" these, section 10 style)
""",
r"""
**Re-verification by the author of round A (rev 98, base `95df045`, read in the sources, not compiled):** findings 1, 3, 5, 6, 7 and 8 are as described. Finding 2: `fjpParseNumberToken` falls through to `parseFloat` for an integer token above `high(int64)` (it returns `isFlt = true`), so the typed int path reported "JSON expected int"; round A reads such a token from the text. Finding 4 and the D4 consequences: only n410 uses `unpackU64*` among the tests the maintainer grepped. Finding 9: not touched (`parseHexInt` is only used for the literal that follows the suffix check; the range check of the suffix uses its own digit loop `litMagnitude`, so it does not depend on the Nim version); run n421 / n421b and the new n426 on the maintainer's Nim 2.4.

#### 21.8.2 Design decisions (do not "fix" these, section 10 style)
""")

p.edit("ARCHITECTURE.md", "21.8.2 D7 refined",
r"""(2 digits for 8 bits, 4, 8, and 16 for 64 bits / `int`).""",
r"""(2 digits for 8 bits, 4, 8, and 16 for `uint64`; refined in rev 98: a plain `int` keeps the shortest even form, so `toHex(255)` stays `ff`, see the decision log).""")

p.edit("ARCHITECTURE.md", "21.8.3: implementation notes of round A",
r"""* **Risk and mitigation:** D4 and D5 change behaviour that tests may pin""",
r"""* **Implementation notes (rev 98, for the next sessions):** 05 `jsonIntVal(neg, mag, t, what, line)` is the one range check of the typed JSON decoders (`jsonNodeToTypedVal`, `fjpParseTypedVal`, `jsonIntKey` for Table keys); `fjpParseTypedVal` reads a uint64 token above `high(int)` from the text because `fjpParseNumberToken` reports it as a float. 06 `litMagnitude` / `suffixedLitFits` / `litNegated`: the check runs when the suffix is read, before the token is emitted. 10: the signed `shr` rewrite wraps `binLeft` in an `ekBinary` `and` node (mask of the width) before `wrapSized`; the `toHex` width is appended to `e.callArgs` in the plain call path and in the method-call path (`x.toHex()`, also `x.toHex` through the dot rewrite). 13 `floatToIntSlot` is the float -> integer step of `byte`..`uint64`, `int`. Not done on purpose: `Val ==` / `hash` (D2); `parseHexInt` (finding 9) is untouched.
* **Risk and mitigation:** D4 and D5 change behaviour that tests may pin""")

p.edit("ARCHITECTURE.md", "21.8.4: note for round B about the signed shr rewrite",
r"""* **Method:** (1) FIRST add""",
r"""* **Note from round A (rev 98):** the signed `shr` of 10 now builds an `and` node (mask of the width) around `binLeft` before `wrapSized`; when the wrap moves into the node, keep that mask (it is part of the value, not of the wrap), and `toHex` of a sized int gets its width from the checker (`e.callArgs`), so it does not depend on `wrapSized`.
* **Method:** (1) FIRST add""")

p.edit("ARCHITECTURE.md", "21.8.7 status board: round A",
r"""| A | `bin-5-hardening` | open | n422 … n428 reserved | Files and scope: 21.8.3; decisions D2-D7 |""",
r"""| A | `bin-5-hardening` | built (rev 98, base `95df045`), not yet run by the maintainer | n422, n422b-d, n423, n424, n425, n426, n426b-f, n427, n427b-d, n428 | Files and scope: 21.8.3; decisions D2-D7 (D7 refined, see the decision log); the maintainer's green run decides the test count; then a docs-only patch records it |""")

p.edit("ARCHITECTURE.md", "section 12: test index for n422-n428",
r"""* A test that uses `times`, `json` or `html` imports it, as any script does (rev 64 removed the `--strict-std` switch).""",
r"""* n422-n428 (21.8 round A, rev 98, not yet run): n422 typed JSON of sized ints in range (n422b `300` as byte, n422c `-1` in a `seq[uint16]`, n422d a Table key 256 as byte: RangeDefect); n423 uint64 over the whole JSON range (decode and `toJson`); n424 a default `uint64`, `unpackU64LE` / `unpackU64BE` print and compare as unsigned; n425 `shr` on `int8` / `int16` / `int32` (logical shift of the width); n426 suffixed literals at their edges (`-128'i8`, `0xFF'i8`, `255'u8`, the uint64 maximum), n426b-f one error each (`300'u8`, `128'i8`, `-129'i8`, `5'i8 - 128'i8`, `0x1FF'u8`); n427 float -> integer conversions (truncation, `uint64(-1.0)`, the edges of the int range), n427b-d NaN, infinity, `int(1e30)`; n428 `toHex` of sized ints, with and without `len`, and `x.toHex()`.
* A test that uses `times`, `json` or `html` imports it, as any script does (rev 64 removed the `--strict-std` switch).""")

# ======================================================================================================================
# tests (hand-computed expected output)
# ======================================================================================================================
p.new_file("tests/new/n422_fromjson_range.nash", "typed JSON: sized integers inside their range",
r"""# typed JSON decoding of sized integers inside their range (section 21.8, round A)
import json
echo "200".fromJson(byte)
echo "-128".fromJson(int8)
echo "127".fromJson(int8)
echo "65535".fromJson(uint16)
echo "4294967295".fromJson(uint32)
echo "0".fromJson(uint16)
echo "[1,255]".fromJson(seq[byte])
let tb = "{\"7\":1,\"255\":2}".fromJson(Table[byte, int])
echo tb.len
""")
p.new_file("tests/new/n422_fromjson_range.expected", "expected output of n422",
"200\n-128\n127\n65535\n4294967295\n0\n@[1, 255]\n2\n")
p.new_file("tests/new/n422b_fromjson_byte_high.nash", "typed JSON: 300 is out of range for byte",
r"""# expect-error: '300' is out of range for byte
import json
echo "300".fromJson(byte)
""")
p.new_file("tests/new/n422c_fromjson_uint16_negative.nash", "typed JSON: a negative value for an unsigned type",
r"""# expect-error: '-1' is out of range for uint16
import json
echo "[1, -1]".fromJson(seq[uint16])
""")
p.new_file("tests/new/n422d_fromjson_table_key_range.nash", "typed JSON: a Table key out of range",
r"""# expect-error: '256' is out of range for byte
import json
echo "{\"256\":1}".fromJson(Table[byte, int])
""")

p.new_file("tests/new/n423_json_uint64.nash", "uint64 over the whole JSON range",
r"""# uint64 reads and writes the whole range 0 .. 2^64-1 through JSON (section 21.8, round A)
import json
let big = "18446744073709551615".fromJson(uint64)
echo big
echo "9223372036854775808".fromJson(uint64)
echo "0".fromJson(uint64)
let xs = "[1, 18446744073709551615, 9223372036854775808]".fromJson(seq[uint64])
echo xs
echo xs[1] > xs[2]
echo toJson(big)
echo toJson(xs)
""")
p.new_file("tests/new/n423_json_uint64.expected", "expected output of n423",
"18446744073709551615\n9223372036854775808\n0\n@[1, 18446744073709551615, 9223372036854775808]\ntrue\n"
"18446744073709551615\n[1,18446744073709551615,9223372036854775808]\n")

p.new_file("tests/new/n424_uint64_default_unpack.nash", "default uint64 and unpackU64 print as unsigned",
r"""# a default uint64 and the results of unpackU64LE / unpackU64BE are unsigned (section 21.8, round A)
var u: uint64
echo u
u -= 1
echo u
let a = unpackU64LE(fromHex("ffffffffffffffff"))
let b = unpackU64BE(fromHex("8000000000000000"))
echo a
echo b
echo a > b
echo unpackU64LE(packU64LE(0x0102030405060708)) == 0x0102030405060708
echo unpackU64BE(fromHex("00000000000000ff")) + 1
let asInt = int(a)
echo asInt
""")
p.new_file("tests/new/n424_uint64_default_unpack.expected", "expected output of n424",
"0\n18446744073709551615\n18446744073709551615\n9223372036854775808\ntrue\ntrue\n256\n-1\n")

p.new_file("tests/new/n425_signed_shr.nash", "shr on signed sized types is a logical shift of the width",
r"""# shr on a signed sized type is a logical shift of the type's own width, like Nim (section 21.8, round A)
echo int8(-1) shr 1
echo int8(-128) shr 7
echo int8(-1) shr 0
echo int16(-1) shr 1
echo int16(-32768) shr 15
echo int32(-1) shr 1
echo int32(-2) shr 31
echo int8(-1) ashr 1
echo byte(255) shr 1
let s: int8 = -64
echo s shr 2
""")
p.new_file("tests/new/n425_signed_shr.expected", "expected output of n425",
"127\n1\n-1\n32767\n1\n2147483647\n1\n-1\n127\n48\n")

p.new_file("tests/new/n426_suffix_ranges.nash", "suffixed literals at the edges of their range",
r"""# suffixed integer literals that fit are accepted, including the edges (section 21.8, round A)
echo 255'u8
echo 0xFF'u8
let lo8 = -128'i8
echo lo8
echo 127'i8
let lo16 = -32768'i16
echo lo16
echo 32767'i16
echo 65535'u16
echo 4294967295'u32
echo 0b11111111'u8
echo 0o377'u8
echo 0xFF'i8
echo 18446744073709551615'u64
echo 0xFFFFFFFFFFFFFFFF'u64
""")
p.new_file("tests/new/n426_suffix_ranges.expected", "expected output of n426",
"255\n255\n-128\n127\n-32768\n32767\n65535\n4294967295\n255\n255\n-1\n18446744073709551615\n18446744073709551615\n")
p.new_file("tests/new/n426b_suffix_u8_high.nash", "300'u8 is a LexerError",
r"""# expect-error: Integer literal '300'u8' is out of range for uint8
echo 300'u8
""")
p.new_file("tests/new/n426c_suffix_i8_high.nash", "128'i8 is a LexerError",
r"""# expect-error: Integer literal '128'i8' is out of range for int8
let a = 128'i8
echo a
""")
p.new_file("tests/new/n426d_suffix_i8_low.nash", "-129'i8 is a LexerError",
r"""# expect-error: Integer literal '129'i8' is out of range for int8
let a = -129'i8
echo a
""")
p.new_file("tests/new/n426e_suffix_binary_minus.nash", "a binary minus is not a sign: 5'i8 - 128'i8",
r"""# expect-error: Integer literal '128'i8' is out of range for int8
let a = 5'i8 - 128'i8
echo a
""")
p.new_file("tests/new/n426f_suffix_hex_u8_high.nash", "0x1FF'u8 is a LexerError",
r"""# expect-error: Integer literal '0x1FF'u8' is out of range for uint8
echo 0x1FF'u8
""")

p.new_file("tests/new/n427_float_conversions.nash", "float -> integer conversions",
r"""# float -> integer conversions cut toward zero and are defined for every input (section 21.8, round A)
echo byte(300.7)
echo int8(-1.9)
echo int(3.99)
echo int(-3.99)
echo uint64(-1.0)
echo uint64(10000000000000000000.0)
echo int32(2147483648.5)
echo byte(-0.5)
echo int(-9223372036854775808.0)
""")
p.new_file("tests/new/n427_float_conversions.expected", "expected output of n427",
"44\n-1\n3\n-3\n18446744073709551615\n10000000000000000000\n-2147483648\n0\n-9223372036854775808\n")
p.new_file("tests/new/n427b_float_nan.nash", "a NaN cannot become an integer",
r"""# expect-error: is out of range for byte
var huge = 10.0
for i in 0 ..< 400:
  huge = huge * 10.0
echo byte(huge - huge)
""")
p.new_file("tests/new/n427c_float_inf.nash", "an infinity cannot become an integer",
r"""# expect-error: float inf is out of range for byte
var huge = 10.0
for i in 0 ..< 400:
  huge = huge * 10.0
echo byte(huge)
""")
p.new_file("tests/new/n427d_float_beyond_int.nash", "a float beyond the 64-bit range cannot become an int",
r"""# expect-error: is out of range for int
echo int(1000000000000000000000000000000.0)
""")

p.new_file("tests/new/n428_tohex_widths.nash", "toHex of sized ints",
r"""# toHex of a sized int takes its width from the static type; a plain int keeps the shortest even form (section 21.8, round A)
echo toHex(int8(-1))
echo toHex(byte(7))
echo toHex(uint16(5))
echo toHex(int16(-2))
echo toHex(uint32(255))
echo toHex(int32(-1))
echo toHex(uint64(255))
echo toHex(255)
echo toHex(-1)
echo toHex(byte(255), 4)
let b: byte = 171
echo b.toHex()
echo toHex(int8(-1), 8)
""")
p.new_file("tests/new/n428_tohex_widths.expected", "expected output of n428",
"ff\n07\n0005\nfffe\n000000ff\nffffffff\n00000000000000ff\nff\nffffffffffffffff\n00ff\nab\nffffffff\n")
p.run()
