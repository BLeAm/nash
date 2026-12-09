#!/usr/bin/env python3
"""
Patch `uint64-unsigned` (rev 96, version 2): uint64 values above 2^63-1 behave as unsigned.

Base: branch dev-byte_uint8, commit ef865ea.
Run from the repository root:
    python3 tools/patch_uint64_unsigned.py --dry-run
    python3 tools/patch_uint64_unsigned.py

Design (no new enum member, R9; NO checker rewrite, NO new builtin):
  * 04  `Val` (vkInt branch) gets the flag `vUns`, set only by uint64 results (conversion builtins).
  * 05  `valToStr`, `writeValJson`, `cmpVals` (sort) read a flagged negative slot as unsigned; new `intValToFloat`.
  * 06  `18446744073709551615'u64` (decimal, above high(int)) is accepted; above 2^64-1 is a LexerError.
  * 13  `uint64(x)` / `uint(x)` set the flag, parse strings with parseBiggestUInt and convert floats above high(int);
        `int(x)` clears the flag; `float(x)` / `float32(x)` / `float64(x)` read it.
  * 14  the int ops `< <= > >=`, `div`, `mod` and `/` test the flag at run time and compare / divide as unsigned.
  * 17  `valToColorStr` (the REPL's coloured output) reads the flag too.
  * 16  BuiltinDocs text of uint64; ARCHITECTURE.md rev 96, section 15, decision log, test index.
  * tests n421, n421b, n421c, n421d.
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
      vUns: bool      # true only for a uint64 result (conversion builtins); readers treat a negative slot as unsigned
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

# ---------------------------------------------------------------- 13: conversions set / clear / read the flag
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

# ---------------------------------------------------------------- 14: int ops read the flag at run time
# NOTE(design): int-typed values never carry the flag (int(x) / int64(x) clear it), so for plain int the test is always false.
p.edit("src/14_vm_eval.nim", "div / mod: unsigned when an operand carries the uint64 flag",
r'''    of fboDivInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      if r == 0: rfail("Integer division by zero", e.line, "DivByZeroDefect")
      return Val(kind: vkInt, vInt: l div r)
    of fboModInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      if r == 0: rfail("Modulo by zero", e.line, "DivByZeroDefect")
      return Val(kind: vkInt, vInt: l mod r)
''',
r'''    of fboDivInt:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      let rv = vm.evalExpr(fp, curClosure, e.binRight)
      if rv.vInt == 0: rfail("Integer division by zero", e.line, "DivByZeroDefect")
      if lv.vUns or rv.vUns:      # uint64 (rev 96)
        return Val(kind: vkInt, vInt: cast[int](cast[uint64](lv.vInt) div cast[uint64](rv.vInt)), vUns: true)
      return Val(kind: vkInt, vInt: lv.vInt div rv.vInt)
    of fboModInt:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      let rv = vm.evalExpr(fp, curClosure, e.binRight)
      if rv.vInt == 0: rfail("Modulo by zero", e.line, "DivByZeroDefect")
      if lv.vUns or rv.vUns:      # uint64 (rev 96)
        return Val(kind: vkInt, vInt: cast[int](cast[uint64](lv.vInt) mod cast[uint64](rv.vInt)), vUns: true)
      return Val(kind: vkInt, vInt: lv.vInt mod rv.vInt)
''')

p.edit("src/14_vm_eval.nim", "fboLtInt: unsigned compare for uint64",
r'''    of fboLtInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt < vm.evalExpr(fp, curClosure, e.binRight).vInt)
''',
r'''    of fboLtInt:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      let rv = vm.evalExpr(fp, curClosure, e.binRight)
      if lv.vUns or rv.vUns: return Val(kind: vkBool, vBool: cast[uint64](lv.vInt) < cast[uint64](rv.vInt))
      return Val(kind: vkBool, vBool: lv.vInt < rv.vInt)
''')

p.edit("src/14_vm_eval.nim", "fboLeInt: unsigned compare for uint64",
r'''    of fboLeInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt <= vm.evalExpr(fp, curClosure, e.binRight).vInt)
''',
r'''    of fboLeInt:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      let rv = vm.evalExpr(fp, curClosure, e.binRight)
      if lv.vUns or rv.vUns: return Val(kind: vkBool, vBool: cast[uint64](lv.vInt) <= cast[uint64](rv.vInt))
      return Val(kind: vkBool, vBool: lv.vInt <= rv.vInt)
''')

p.edit("src/14_vm_eval.nim", "fboGtInt: unsigned compare for uint64",
r'''    of fboGtInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt > vm.evalExpr(fp, curClosure, e.binRight).vInt)
''',
r'''    of fboGtInt:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      let rv = vm.evalExpr(fp, curClosure, e.binRight)
      if lv.vUns or rv.vUns: return Val(kind: vkBool, vBool: cast[uint64](lv.vInt) > cast[uint64](rv.vInt))
      return Val(kind: vkBool, vBool: lv.vInt > rv.vInt)
''')

p.edit("src/14_vm_eval.nim", "fboGeInt: unsigned compare for uint64",
r'''    of fboGeInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt >= vm.evalExpr(fp, curClosure, e.binRight).vInt)
''',
r'''    of fboGeInt:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      let rv = vm.evalExpr(fp, curClosure, e.binRight)
      if lv.vUns or rv.vUns: return Val(kind: vkBool, vBool: cast[uint64](lv.vInt) >= cast[uint64](rv.vInt))
      return Val(kind: vkBool, vBool: lv.vInt >= rv.vInt)
''')

p.edit("src/14_vm_eval.nim", "'/' converts an int operand as unsigned when it carries the flag",
r'''      let lf = if lv.kind == vkInt: float(lv.vInt) else: lv.vFloat
      let rf = if rv.kind == vkInt: float(rv.vInt) else: rv.vFloat
''',
r'''      let lf = if lv.kind == vkInt: intValToFloat(lv) else: lv.vFloat
      let rf = if rv.kind == vkInt: intValToFloat(rv) else: rv.vFloat
''')

# ---------------------------------------------------------------- 17: the REPL's coloured output
p.edit("src/17_repl_highlight.nim", "valToColorStr: a flagged negative slot is shown as unsigned",
r'''  of vkInt: CYellow & $v.vInt & CReset
''',
r'''  of vkInt: CYellow & (if v.vUns and v.vInt < 0: $cast[uint64](v.vInt) else: $v.vInt) & CReset
''')

# ---------------------------------------------------------------- 16: docs of the conversion
p.edit("src/16_runner_docs.nim", "BuiltinDocs: uint64 no longer reads as negative",
r'''the 64-bit pattern is kept (the value is stored in a signed 64-bit slot, so `<` and `div` treat values above 2^63-1 as negative).''',
r'''the value is kept in a signed 64-bit slot with an unsigned flag, so `<` `<=` `>` `>=`, `div`, `mod`, `/`, echo, sort and JSON output read values above 2^63-1 as unsigned; int(x) of such a value is the negative bit pattern.''')

# ---------------------------------------------------------------- docs
p.edit("ARCHITECTURE.md", "revision line: rev 96",
r'''**Revision 95** (2026-12-09). History:''',
r'''**Revision 96** (2026-12-09). History:''')

p.edit("ARCHITECTURE.md", "revision history: rev 96",
r'''and that it differs from Nim's default overflow check. No source change.
> Audience:''',
r'''and that it differs from Nim's default overflow check. No source change.
rev 96 = `uint64-unsigned`: a uint64 above 2^63-1 behaves as unsigned (04, 05, 06, 13, 14, 16, 17; 15, 17): `Val.vUns` (a flag in the `vkInt` branch, set only by the uint64 conversion) is read by `valToStr` / `valToColorStr` / `writeValJson` / `cmpVals` / `float(x)`, and by the int ops `< <= > >=`, `div`, `mod`, `/` in 14, which compute as unsigned when an operand is flagged; `uint64(x)` parses strings with `parseBiggestUInt`, converts floats above `high(int)` and sets the flag, `int(x)` clears it; the decimal literal `18446744073709551615'u64` is accepted (above 2^64-1 is a LexerError); no checker change, no new builtin; tests n421, n421b, n421c, n421d (not yet run by the maintainer: expected 336 + 4 = 340 tests; `check_sync.py` unchanged).
> Audience:''')

p.edit("ARCHITECTURE.md", "section 15: the uint64 limitation text",
r'''`uint64` lives in a signed 64-bit slot, so `<`, `div`, `mod` and `shr` treat values above 2^63-1 as negative and an int literal above `high(int)` is a lexer error;''',
r'''`uint64` lives in a signed 64-bit slot and its conversion results carry the flag `Val.vUns` (rev 96), so `<` `<=` `>` `>=`, `div`, `mod`, `/`, `$` / `echo` (also inside a seq, tuple or object), `float(x)`, `sort` and JSON output read a value above 2^63-1 as unsigned (`shr` was always a logical shift); a value that lost the flag (a slot rebuilt by another builtin from `vInt`, a JSON number above 2^63-1, `case` ranges and `for a .. b` over such values) is read as signed again, and `int(x)` of a value above 2^63-1 gives the negative bit pattern; an unsuffixed int literal above `high(int)` is still an error, while `18446744073709551615'u64` and `0xFFFFFFFFFFFFFFFF'u64` are accepted (a decimal literal above 2^64-1 is a LexerError);''')

p.edit("ARCHITECTURE.md", "decision log: how uint64 is made unsigned",
r'''| Known difference from Nim (default overflow checks); revisit only as its own project, not inside the binary work |
''',
r'''| Known difference from Nim (default overflow checks); revisit only as its own project, not inside the binary work |
| (rev 96, section 21) A uint64 conversion result carries the flag `Val.vUns` (a bool in the `vkInt` branch, no new `ValKind`, R9); `valToStr`, `valToColorStr`, `writeValJson`, `cmpVals` (so `sort`) and `float` / `float32` / `float64` read a flagged negative slot as unsigned, and the int ops `< <= > >=`, `div`, `mod`, `/` in 14 do the same when an operand is flagged; `int(x)` returns a new unflagged `Val` | `Val` has no type at run time, so printing a `seq[uint64]`, a tuple or an object field cannot be fixed by the checker alone; the flag sits in the padding of a branch that is not the largest (`vkEnum` / `vkStr` are 16 bytes), so `Val` should not grow (check `sizeof(Val)`); testing the flag at run time needs no checker rewrite (a rewritten node must survive the repeated checks of 6.2) and no internal builtin; cost: one byte test in the int compare, `div`, `mod` and `/` of the VM (always false for plain int); a value that loses the flag is read as signed again |
''')

p.edit("ARCHITECTURE.md", "test index: n421",
r'''* n418-n420 (section 21 round 4):''',
r'''* n421-n421d (uint64 above 2^63-1, rev 96): n421 literals (hex and decimal), printing, `@[..]`, `< <= > >=`, `div`, `mod`, `/`, wrap-around, shifts, conversions (`int`, `float`, `uint64` of a negative int, a string and a float), `sort`; n421b division by zero; n421c a decimal literal above 2^64-1 (error); n421d uint64 through user procs and overloads, an object field, `int(big) < 0`.
* n418-n420 (section 21 round 4):''')

# ---------------------------------------------------------------- tests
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

p.new_file("tests/new/n421d_uint64_procs.nash", "uint64 through user procs, overloads and an object field",
r'''# the flag must survive argument passing, overload resolution and fields; plain int stays signed
proc f(x: uint64): uint64 = x div 2'u64
proc g(a, b: uint64): bool = a > b
proc g(a, b: int): bool = a > b
type Holder = object
  v: uint64
let big = 0xFFFFFFFFFFFFFFFF'u64
echo f(big)
echo g(big, 1'u64)
echo g(-1, 1)
echo f(big) + 1'u64
echo (big div 2'u64) < big
let h = Holder(v: big)
echo h.v
echo int(big) < 0
''')

p.new_file("tests/new/n421d_uint64_procs.expected", "expected output of n421d (hand computed)",
'''9223372036854775807
true
false
9223372036854775808
true
18446744073709551615
true
''')

p.run()
