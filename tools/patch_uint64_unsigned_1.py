#!/usr/bin/env python3
"""
Patch `uint64-unsigned` (rev 96): uint64 values above 2^63-1 behave as unsigned.

Base: branch dev-byte_uint8, commit ef865ea (the pack header the maintainer sent).
Run from the repository root:
    python3 tools/patch_uint64_unsigned.py --dry-run
    python3 tools/patch_uint64_unsigned.py

What it does (no new enum member, R9):
  * 04  `Val` (vkInt branch) gets the flag `vUns`, set only by uint64 results.
  * 05  `valToStr`, `writeValJson`, `cmpVals` (sort) read a flagged slot as unsigned; new `intValToFloat`.
  * 06  `18446744073709551615'u64` (decimal, above high(int)) is accepted; above 2^64-1 is a LexerError.
  * 10  `< <= > >=` on uint64 -> signed compare of `x xor low(int)` (existing fast ops);
        `div` / `mod` / `/` on uint64 -> internal builtins u64div / u64mod / u64float.
  * 17  the REPL colour printer reads the flag too.
  * 13  runtime of those builtins; `uint64(x)` / `uint(x)` set the flag, parse strings with parseBiggestUInt and
        convert floats above high(int); `int(x)` clears the flag; `float(x)` / `float32(x)` / `float64(x)` read it.
  * ARCHITECTURE.md rev 96, section 15, decision log.
  * tests n421, n421b, n421c.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("uint64-unsigned",
          title="uint64 above 2^63-1: unsigned compare, div, mod, '/', printing, sort, float conversion, u64 literals",
          requires=[])

# ---------------------------------------------------------------- 04: the flag
p.edit("src/04_types_ast.nim", "Val: a flag on the vkInt branch (uint64 results)",
r'''    of vkInt: vInt: int
    of vkFloat: vFloat: float
''',
r'''    of vkInt:
      vInt: int
      vUns: bool      # section 21: true only for a uint64 result (conversion, u64div / u64mod); readers treat a negative slot as unsigned
    of vkFloat: vFloat: float
''')

p.edit("src/04_types_ast.nim", "comment of the sized types mentions the flag",
r'''at run time they are plain vkInt / vkFloat values;''',
r'''at run time they are plain vkInt / vkFloat values (a uint64 result also sets `Val.vUns`, rev 96);''')

# ---------------------------------------------------------------- 05: readers of the flag
p.edit("src/05_values_json.nim", "cmpVals: unsigned order when a uint64 flag is set",
r'''  of vkInt: result = cmp(a.vInt, b.vInt)
''',
r'''  of vkInt:
    if a.vUns or b.vUns: result = cmp(cast[uint64](a.vInt), cast[uint64](b.vInt))     # uint64 (rev 96); an unflagged non-negative slot compares the same
    else: result = cmp(a.vInt, b.vInt)
''')

p.edit("src/05_values_json.nim", "valToStr: print a flagged negative slot as unsigned; intValToFloat",
r'''proc valToStr(v: Val, quoteStrings = false): string =
  case v.kind
  of vkVoid: "nil"
  of vkInt: $v.vInt
''',
r'''# A vkInt as a float; a uint64 value above 2^63-1 (flag vUns, negative slot) converts as unsigned (rev 96).
proc intValToFloat(v: Val): float =
  if v.vUns and v.vInt < 0: float(cast[uint64](v.vInt)) else: float(v.vInt)

proc valToStr(v: Val, quoteStrings = false): string =
  case v.kind
  of vkVoid: "nil"
  of vkInt: (if v.vUns and v.vInt < 0: $cast[uint64](v.vInt) else: $v.vInt)
''')

p.edit("src/05_values_json.nim", "writeValJson: a flagged negative slot is written as unsigned",
r'''  of vkVoid: buf.add("null")
  of vkInt: buf.addInt(BiggestInt(v.vInt))
''',
r'''  of vkVoid: buf.add("null")
  of vkInt:
    if v.vUns and v.vInt < 0: buf.add($cast[uint64](v.vInt))
    else: buf.addInt(BiggestInt(v.vInt))
''')

# ---------------------------------------------------------------- 06: decimal 'u64 literal above high(int)
p.edit("src/06_lexer.nim", "decimal literal with the 'u64 suffix above high(int)",
r'''        i += decSufLen
        result.add(Token(kind: tokIdent, lexeme: decSufName, line: line))
        result.add(Token(kind: tokLParen, lexeme: "(", line: line))
        result.add(Token(kind: (if isFloat: tokFloat else: tokInt), lexeme: numStr, line: line))
''',
r'''        i += decSufLen
        # `18446744073709551615'u64`: above high(int) the token carries the two's complement bit pattern (a negative number), the same
        # as a hex literal such as 0xFFFFFFFFFFFFFFFF'u64; above 2^64-1 it is a LexerError (rev 96).
        var litLex = numStr
        if not isFloat and decSufName == "uint64" and numStr.len >= 19:
          try:
            let bigU = parseBiggestUInt(numStr)
            if bigU > uint64(high(int)): litLex = $cast[int](bigU)
          except ValueError:
            cfail("LexerError", "Integer literal '" & numStr & "' is out of range for uint64", line, file)
        result.add(Token(kind: tokIdent, lexeme: decSufName, line: line))
        result.add(Token(kind: tokLParen, lexeme: "(", line: line))
        result.add(Token(kind: (if isFloat: tokFloat else: tokInt), lexeme: litLex, line: line))
''')

# ---------------------------------------------------------------- 10: compare, div, mod, '/' on uint64
p.edit("src/10_typechecker_expr.nim", "helpers: isU64, flipSignBit, u64ToFloatNode",
r'''# index into tc.convs of a converter `actual -> expected`, or -1
''',
r'''# NOTE(design) (rev 96): uint64 lives in a signed 64-bit slot. The operations whose result depends on the sign (`<` `<=` `>` `>=`, `div`,
# `mod`, `/`) are rewritten here, with existing fast ops or the internal builtins u64div / u64mod / u64float (13; like timeAdd they are not
# typed in 09, so they have no BuiltinDocs row), so the VM and the enums stay untouched (R9). `+ - * and or xor shl shr` and `==` / `!=`
# give the right bit pattern in the signed slot and need nothing.
proc isU64(t: NType): bool = not t.isNil and t.kind == tkInt and t.isUnsigned and t.intBits >= 64

# `x xor low(int)`: flipping the sign bit turns the unsigned order of two uint64 into the signed order of their slots
proc flipSignBit(x: Expr): Expr =
  Expr(line: x.line, kind: ekBinary, binOp: "xor", fastOp: fboXorInt, binLeft: x,
       binRight: Expr(line: x.line, kind: ekInt, intVal: low(int), typ: tInt), typ: tInt)

# the uint64 expression `x` as a float (unsigned value)
proc u64ToFloatNode(x: Expr): Expr =
  Expr(line: x.line, kind: ekCall, callTarget: Expr(line: x.line, kind: ekIdent, identName: "u64float"), callArgs: @[x], typ: tFloat)

# index into tc.convs of a converter `actual -> expected`, or -1
''')

p.edit("src/10_typechecker_expr.nim", "uint64 div / mod become u64div / u64mod",
r'''      let isF = lt.kind == tkFloat
      case e.binOp
      of "+": e.fastOp = (if isF: fboAddFloat else: fboAddInt)
''',
r'''      if isU64(lt) and e.binOp in ["div", "mod"]:
        # unsigned division: the signed fast ops would read a value above 2^63-1 as negative
        e[] = Expr(line: e.line, kind: ekCall,
                   callTarget: Expr(line: e.line, kind: ekIdent, identName: (if e.binOp == "div": "u64div" else: "u64mod")),
                   callArgs: @[e.binLeft, e.binRight], typ: lt)[]
        return e.typ
      let isF = lt.kind == tkFloat
      case e.binOp
      of "+": e.fastOp = (if isF: fboAddFloat else: fboAddInt)
''')

p.edit("src/10_typechecker_expr.nim", "uint64 ordering: signed compare of the sign-flipped slots",
r'''    if isSizedInt(lt) and rt.kind == tkInt and e.binOp in ["shl", "shr", "ashr"]:
      e.fastOp = (if e.binOp == "shl": fboShlInt elif e.binOp == "shr": fboShrInt else: fboAshrInt)
      e.typ = tInt
      wrapSized(e, lt)
      return e.typ
''',
r'''    if isSizedInt(lt) and rt.kind == tkInt and e.binOp in ["shl", "shr", "ashr"]:
      e.fastOp = (if e.binOp == "shl": fboShlInt elif e.binOp == "shr": fboShrInt else: fboAshrInt)
      e.typ = tInt
      wrapSized(e, lt)
      return e.typ
    if isU64(lt) and sameType(lt, rt) and e.binOp in ["<", "<=", ">", ">="]:
      # a < b  ==  (a xor low(int)) < (b xor low(int)) on the signed slots; the existing fast compare does the rest
      e.binLeft = flipSignBit(e.binLeft)
      e.binRight = flipSignBit(e.binRight)
      e.fastOp = case e.binOp
        of "<": fboLtInt
        of "<=": fboLeInt
        of ">": fboGtInt
        else: fboGeInt
      e.typ = tBool
      return e.typ
''')

p.edit("src/10_typechecker_expr.nim", "uint64 '/' converts its operands as unsigned",
r'''      elif lt.kind in {tkInt, tkFloat} and rt.kind in {tkInt, tkFloat}:
        e.fastOp = fboDivFloat; e.typ = tFloat
''',
r'''      elif lt.kind in {tkInt, tkFloat} and rt.kind in {tkInt, tkFloat}:
        if isU64(lt): e.binLeft = u64ToFloatNode(e.binLeft)
        if isU64(rt): e.binRight = u64ToFloatNode(e.binRight)
        e.fastOp = fboDivFloat; e.typ = tFloat
''')

# ---------------------------------------------------------------- 13: runtime
p.edit("src/13_vm_builtins.nim", "uint64(x) / uint(x): flag, big floats, unsigned string parse",
r'''      let v = av(0)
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
''',
r'''      let v = av(0)
      let toU64 = name == "uint64" or name == "uint"
      var n = 0
      case v.kind
      of vkInt: n = v.vInt
      of vkFloat:
        if toU64 and v.vFloat >= 9223372036854775808.0:
          # above high(int) the unsigned value is kept as its two's complement bit pattern (rev 96)
          if v.vFloat >= 18446744073709551616.0: rfail("float " & $v.vFloat & " is out of range for " & name, line, "RangeDefect")
          n = cast[int](uint64(v.vFloat))
        else: n = int(v.vFloat)
      of vkBool: n = ord(v.vBool)
      of vkEnum: n = v.vEnumType.enumOrdinal(v.vEnumOrd)
      of vkStr:
        try:
          if toU64: n = cast[int](parseBiggestUInt(v.vStr.strip()))
          else: n = parseInt(v.vStr.strip())
        except ValueError: rfail("Cannot parse " & name & " from '" & v.vStr & "'", line, "ValueError")
      else: discard
''')

p.edit("src/13_vm_builtins.nim", "the conversion result carries the uint64 flag",
r'''      return (true, Val(kind: vkInt, vInt: wrapToBits(n, bits, uns)))
''',
r'''      return (true, Val(kind: vkInt, vInt: wrapToBits(n, bits, uns), vUns: toU64))
''')

p.edit("src/13_vm_builtins.nim", "internal builtins u64div / u64mod / u64float",
r'''    of "float32", "float64":
      let v = av(0)
      var f = 0.0
''',
r'''    # ---- uint64 (rev 96): internal builtins; the checker (10) rewrites `a div b`, `a mod b` and `a / b` on uint64 to these, so they are not typed in 09 ----
    of "u64div", "u64mod":
      let ul = cast[uint64](av(0).vInt)
      let ur = cast[uint64](av(1).vInt)
      if ur == 0'u64: rfail((if name == "u64div": "Integer division by zero" else: "Modulo by zero"), line, "DivByZeroDefect")
      let uq = (if name == "u64div": ul div ur else: ul mod ur)
      return (true, Val(kind: vkInt, vInt: cast[int](uq), vUns: true))
    of "u64float":
      return (true, Val(kind: vkFloat, vFloat: float(cast[uint64](av(0).vInt))))
    of "float32", "float64":
      let v = av(0)
      var f = 0.0
''')

p.edit("src/13_vm_builtins.nim", "float32 / float64 of a uint64 value",
r'''      of vkFloat: f = v.vFloat
      of vkInt: f = float(v.vInt)
''',
r'''      of vkFloat: f = v.vFloat
      of vkInt: f = intValToFloat(v)
''')

p.edit("src/13_vm_builtins.nim", "int(x) clears the uint64 flag",
r'''    of "int", "parseInt":
      let v = av(0)
      case v.kind
      of vkInt: return (true, v)
''',
r'''    of "int", "parseInt":
      let v = av(0)
      case v.kind
      of vkInt: return (true, Val(kind: vkInt, vInt: v.vInt))      # a new Val: the result is a plain int, not a uint64 (rev 96)
''')

p.edit("src/13_vm_builtins.nim", "float(x) of a uint64 value",
r'''    of "float", "parseFloat":
      let v = av(0)
      case v.kind
      of vkFloat: return (true, v)
      of vkInt: return (true, Val(kind: vkFloat, vFloat: float(v.vInt)))
''',
r'''    of "float", "parseFloat":
      let v = av(0)
      case v.kind
      of vkFloat: return (true, v)
      of vkInt: return (true, Val(kind: vkFloat, vFloat: intValToFloat(v)))
''')

# ---------------------------------------------------------------- 17: the REPL colour printer
p.edit("src/17_repl_highlight.nim", "valToColorStr: a flagged negative slot is shown as unsigned",
r'''  of vkInt: CYellow & $v.vInt & CReset
''',
r'''  of vkInt: CYellow & (if v.vUns and v.vInt < 0: $cast[uint64](v.vInt) else: $v.vInt) & CReset
''')

# ---------------------------------------------------------------- docs
p.edit("ARCHITECTURE.md", "revision history: rev 96",
r'''and that it differs from Nim's default overflow check. No source change.
> Audience:''',
r'''and that it differs from Nim's default overflow check. No source change.
rev 96 = `uint64-unsigned`: a uint64 above 2^63-1 behaves as unsigned (04, 05, 06, 10, 13; 15, 17): `Val.vUns` (a flag in the `vkInt` branch, set only by uint64 results) is read by `valToStr` / `writeValJson` / `cmpVals` / `float(x)`; `< <= > >=` on uint64 are rewritten in 10 to a signed compare of `x xor low(int)`; `div` / `mod` / `/` to the internal builtins `u64div` / `u64mod` / `u64float` (13); `uint64(x)` parses strings with `parseBiggestUInt`, converts floats above `high(int)` and sets the flag, `int(x)` clears it; the decimal literal `18446744073709551615'u64` is accepted (above 2^64-1 is a LexerError); tests n421, n421b, n421c (not yet run by the maintainer: expected 336 + 3 = 339 tests; `check_sync.py` unchanged because the internal builtins are not typed in 09).
> Audience:''')

p.edit("ARCHITECTURE.md", "section 15: the uint64 limitation text",
r'''`uint64` lives in a signed 64-bit slot, so `<`, `div`, `mod` and `shr` treat values above 2^63-1 as negative and an int literal above `high(int)` is a lexer error;''',
r'''`uint64` lives in a signed 64-bit slot and its results carry the flag `Val.vUns` (rev 96), so `<` `<=` `>` `>=`, `div`, `mod`, `/`, `$` / `echo` (also inside a seq, tuple or object), `float(x)`, `sort` and JSON output read a value above 2^63-1 as unsigned (`shr` was always a logical shift); a value that lost the flag (a slot rebuilt by another builtin from `vInt`, or changed in place from an unflagged zero) shows as a signed number again, and `int(x)` of a value above 2^63-1 gives the negative bit pattern; an unsuffixed int literal above `high(int)` is still an error, while `18446744073709551615'u64` and `0xFFFFFFFFFFFFFFFF'u64` are accepted (a decimal literal above 2^64-1 is a LexerError);''')

p.edit("ARCHITECTURE.md", "decision log: how uint64 is made unsigned",
r'''| Known difference from Nim (default overflow checks); revisit only as its own project, not inside the binary work |
''',
r'''| Known difference from Nim (default overflow checks); revisit only as its own project, not inside the binary work |
| (rev 96, section 21) A uint64 result carries the flag `Val.vUns` (a bool in the `vkInt` branch, no new `ValKind`, R9); only the uint64 conversion and `u64div` / `u64mod` set it, and `valToStr`, `writeValJson`, `cmpVals` (so `sort`) and `float` / `float32` / `float64` read a flagged negative slot as unsigned; `int(x)` returns a new unflagged `Val`. `<` `<=` `>` `>=` on uint64 are rewritten in 10 to a signed compare of `x xor low(int)` (existing fast ops); `div` / `mod` / `/` to the internal builtins `u64div` / `u64mod` / `u64float`, which are not typed in 09 (like `timeAdd`), so they need no `BuiltinDocs` row | `Val` has no type at run time, so printing a `seq[uint64]`, a tuple or an object field cannot be fixed by the checker alone, and `echo` / `$` / interpolation all end in `valToStr`; the flag sits next to `vInt` in a branch that is not the largest one (`vkEnum` / `vkStr` are 16 bytes), so `Val` should not grow (check `sizeof(Val)`); the compare and division rewrites need no VM change and cost nothing for `int` | A value that loses the flag (another builtin that rebuilds an int from `vInt`, an in-place change of an unflagged zero) prints as signed again, as before this rev; `float32` printing (`0.1'f32` shows 64-bit digits) could use the same mechanism |
''')

p.new_file("tests/new/n421_uint64_unsigned.nash", "uint64 above 2^63-1 is unsigned",
r'''# uint64 lives in a signed 64-bit slot; ordering, div, mod, `/`, printing, sorting and conversions read it as unsigned
let big = 0xFFFFFFFFFFFFFFFF'u64
let half = 0x8000000000000000'u64
let dec = 18446744073709551615'u64
echo big
echo half
echo dec == big
echo @[big, half]
echo big > half
echo half < big
echo big >= big
echo half <= 5'u64
echo big div 10'u64
echo big mod 10'u64
echo half div 3'u64
echo half mod 3'u64
echo big - 1'u64
echo big + 1'u64
echo half * 2'u64
echo big shr 60
echo half shr 63
echo big / 2'u64 > 9000000000000000000.0
echo float(half) == 9223372036854775808.0
echo int(big)
echo uint64(-1)
echo uint64("18446744073709551615")
echo uint64(10000000000000000000.0)
echo 9223372036854775808'u64
var acc = 0'u64
acc -= 1
echo acc
var xs = @[big, 5'u64, half, 0'u64]
xs.sort()
for x in xs: echo x
''')

p.new_file("tests/new/n421_uint64_unsigned.expected", "expected output of n421 (hand computed)",
'''18446744073709551615
9223372036854775808
true
@[18446744073709551615, 9223372036854775808]
true
true
true
false
1844674407370955161
5
3074457345618258602
2
18446744073709551614
0
0
15
1
true
true
-1
18446744073709551615
18446744073709551615
10000000000000000000
9223372036854775808
18446744073709551615
0
5
9223372036854775808
18446744073709551615
''')

p.new_file("tests/new/n421b_uint64_div_zero.nash", "uint64 division by zero is a runtime error",
r'''# expect-error: Integer division by zero
let big = 0xFFFFFFFFFFFFFFFF'u64
var z = 0'u64
echo big div z
''')

p.new_file("tests/new/n421c_uint64_literal_range.nash", "a decimal u64 literal above 2^64-1 is a LexerError",
r'''# expect-error: out of range for uint64
echo 18446744073709551616'u64
''')

p.run()
