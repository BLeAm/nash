#!/usr/bin/env python3
"""
Nash patch: Unicode runes (std/unicode) - Thai/any UTF-8 text can be processed one code point at a time.
Run from the repository root:  python3 tools/patch_claude_unicode_runes.py --dry-run   then without the flag.

Design: Nash has no char type (maintainer decision), so a `Rune` is a STRING THAT HOLDS EXACTLY ONE CODE POINT
(`Rune` is a type alias of `string`; no new TypeKind / ValKind, R9). `toRunes` / `runes` return a seq of them,
so `for r in s.runes`, `seq[Rune]`, `find`, `==`, `&`, `echo`, `join` all work with no further changes.
len / indexing / slicing of a string stay BYTE based, exactly like Nim.

New builtins: toRunes runes runeLen runeAt runeAtPos runeSubStr Rune(code) isAlpha isUpper isLower isTitle
isWhiteSpace isCombining validateUtf8. `reversed` also takes a string (rune aware).
Behaviour changes (R5): toUpper/toLower are now Unicode aware (they were ASCII only; toUpperAscii/toLowerAscii
unchanged); ord("x") of a NON-ASCII first character returns its code point (it returned the first byte).

# base: ARCHITECTURE.md revision 26 (sources as sent in code.txt on 2026-11-30)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-unicode-runes",
          title="Rune support: toRunes/runes/runeAt..., Unicode toUpper/toLower/reversed/ord, type Rune",
          requires=[])

# ---------------------------------------------------------------- nash.nim: qualified import (no name clashes)
p.edit("nash.nim", "import std/unicode qualified (unicode.xxx), like std/posix",
r"""from std/posix import nil
""",
r"""from std/posix import nil
from std/unicode import nil
""")

# ---------------------------------------------------------------- 08: the type name `Rune` (alias of string)
p.edit("src/08_typechecker_core.nim", "type name Rune = string (no new type kind)",
r"""  result.types["Process"] = tProcess
""",
r"""  result.types["Process"] = tProcess
  result.types["Rune"] = tStr         # a Rune is a string holding exactly one code point (no char type in Nash)
""")

# ---------------------------------------------------------------- 06: exported type names
p.edit("src/06_lexer.nim", "nashTypeNames: Rune",
r"""    "HashSet", "OrderedSet", "set"]
""",
r"""    "HashSet", "OrderedSet", "set", "Rune"]
""")

# ---------------------------------------------------------------- 09: typing rules
p.edit("src/09_typechecker_builtins.nim", "typing of the unicode builtins (after chr)",
r"""  of "chr":
    reqCount(1, 1)
    if not sameType(argT(0), tInt): cfail("TypeError", "'chr' requires int", line, tc.curFile)
    return (true, tStr)
""",
r"""  of "chr":
    reqCount(1, 1)
    if not sameType(argT(0), tInt): cfail("TypeError", "'chr' requires int", line, tc.curFile)
    return (true, tStr)
  # unicode (std/unicode): a Rune is a string that holds exactly one code point
  of "toRunes", "runes":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tStr))
  of "runeLen", "validateUtf8":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, tInt)
  of "runeAt", "runeAtPos":
    reqCount(2, 2)
    if not sameType(argT(0), tStr) or not sameType(argT(1), tInt):
      cfail("TypeError", "'" & name & "' requires (string, int)", line, tc.curFile)
    return (true, tStr)
  of "runeSubStr":
    reqCount(2, 3)
    if not sameType(argT(0), tStr) or not sameType(argT(1), tInt) or (args.len == 3 and not sameType(argT(2), tInt)):
      cfail("TypeError", "'runeSubStr' requires (string, int, int)", line, tc.curFile)
    return (true, tStr)
  of "Rune":
    reqCount(1, 1)
    if not sameType(argT(0), tInt): cfail("TypeError", "'Rune' requires int (a code point)", line, tc.curFile)
    return (true, tStr)
  of "isAlpha", "isUpper", "isLower", "isTitle", "isWhiteSpace", "isCombining":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires a Rune or string", line, tc.curFile)
    return (true, tBool)
""")

p.edit("src/09_typechecker_builtins.nim", "reversed also accepts a string",
r"""    let t0 = argT(0)
    if t0.kind != tkSeq: cfail("TypeError", "'" & name & "' requires seq[T]", line, tc.curFile)
    return (true, t0)
  of "concat":
""",
r"""    let t0 = argT(0)
    if name == "reversed" and sameType(t0, tStr): return (true, tStr)     # rune-aware string reversal
    if t0.kind != tkSeq: cfail("TypeError", "'" & name & "' requires seq[T]", line, tc.curFile)
    return (true, t0)
  of "concat":
""")

# ---------------------------------------------------------------- 13: helpers + runtime
p.edit("src/13_vm_builtins.nim", "unicode helper procs (before evalBuiltin)",
r"""proc evalBuiltin(vm: VM, fp: int, curClosure: ProcRef, name: string, args: seq[Expr], line: int): (bool, Val) =
""",
r"""# ---- unicode helpers (std/unicode is imported qualified: `from std/unicode import nil`) ----
# A Nash `Rune` is a string that holds exactly ONE code point (there is no char type).
proc runesAsVals(s: string): seq[Val] =
  for r in unicode.runes(s):
    result.add(Val(kind: vkStr, vStr: unicode.toUTF8(r)))

# True when `s` is not empty and every code point satisfies the predicate called `predName`.
proc uniAll(predName, s: string): bool =
  if s.len == 0: return false
  for r in unicode.runes(s):
    let ok = case predName
      of "isAlpha": unicode.isAlpha(r)
      of "isUpper": unicode.isUpper(r)
      of "isLower": unicode.isLower(r)
      of "isTitle": unicode.isTitle(r)
      of "isWhiteSpace": unicode.isWhiteSpace(r)
      else: unicode.isCombining(r)
    if not ok: return false
  true

# Unicode aware upper/lower case; a pure ASCII string takes the fast path.
proc uniCase(s: string, upper: bool): string =
  var ascii = true
  for c in s:
    if ord(c) >= 128:
      ascii = false
      break
  if ascii:
    return (if upper: s.toUpperAscii() else: s.toLowerAscii())
  for r in unicode.runes(s):
    result.add(unicode.toUTF8(if upper: unicode.toUpper(r) else: unicode.toLower(r)))

proc evalBuiltin(vm: VM, fp: int, curClosure: ProcRef, name: string, args: seq[Expr], line: int): (bool, Val) =
""")

p.edit("src/13_vm_builtins.nim", "toUpper/toLower are Unicode aware, the *Ascii forms stay ASCII",
r"""    of "toLower", "toLowerAscii": return (true, Val(kind: vkStr, vStr: av(0).vStr.toLowerAscii()))
    of "toUpper", "toUpperAscii": return (true, Val(kind: vkStr, vStr: av(0).vStr.toUpperAscii()))
""",
r"""    of "toLowerAscii": return (true, Val(kind: vkStr, vStr: av(0).vStr.toLowerAscii()))
    of "toUpperAscii": return (true, Val(kind: vkStr, vStr: av(0).vStr.toUpperAscii()))
    of "toLower": return (true, Val(kind: vkStr, vStr: uniCase(av(0).vStr, false)))
    of "toUpper": return (true, Val(kind: vkStr, vStr: uniCase(av(0).vStr, true)))
""")

p.edit("src/13_vm_builtins.nim", "ord of a non-ASCII first character = its code point",
r"""          if v.vStr.len == 0: rfail("'ord' called on empty string", line, "ValueError")
          ord(v.vStr[0])
""",
r"""          if v.vStr.len == 0: rfail("'ord' called on empty string", line, "ValueError")
          if ord(v.vStr[0]) >= 0x80: int(unicode.runeAt(v.vStr, 0))     # a Rune: its code point
          else: ord(v.vStr[0])
""")

p.edit("src/13_vm_builtins.nim", "runtime of the unicode builtins (before chr)",
r"""    of "chr":
      let code = av(0).vInt
""",
r"""    # ---- unicode (std/unicode): a Rune is a string that holds exactly one code point ----
    of "toRunes", "runes":
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: runesAsVals(av(0).vStr))))
    of "runeLen":
      return (true, Val(kind: vkInt, vInt: unicode.runeLen(av(0).vStr)))
    of "runeAt":
      let ras = av(0).vStr
      let rai = av(1).vInt
      if rai < 0 or rai >= ras.len:
        rfail("'runeAt' index " & $rai & " is out of bounds for a string of " & $ras.len & " byte(s)", line, "IndexDefect")
      return (true, Val(kind: vkStr, vStr: unicode.toUTF8(unicode.runeAt(ras, rai))))
    of "runeAtPos":
      let rps = av(0).vStr
      let rpi = av(1).vInt
      let rpn = unicode.runeLen(rps)
      if rpi < 0 or rpi >= rpn:
        rfail("'runeAtPos' position " & $rpi & " is out of bounds for a string of " & $rpn & " rune(s)", line, "IndexDefect")
      return (true, Val(kind: vkStr, vStr: unicode.toUTF8(unicode.runeAtPos(rps, rpi))))
    of "runeSubStr":
      let rss = av(0).vStr
      let rsp = av(1).vInt
      let rsl = if args.len == 3: av(2).vInt else: high(int)
      return (true, Val(kind: vkStr, vStr: unicode.runeSubStr(rss, rsp, rsl)))
    of "Rune":
      let rcode = av(0).vInt
      if rcode < 0 or rcode > 0x10FFFF:
        rfail("'Rune' code point " & $rcode & " is out of range 0..0x10FFFF", line, "RangeDefect")
      return (true, Val(kind: vkStr, vStr: unicode.toUTF8(unicode.Rune(int32(rcode)))))
    of "isAlpha", "isUpper", "isLower", "isTitle", "isWhiteSpace", "isCombining":
      return (true, Val(kind: vkBool, vBool: uniAll(name, av(0).vStr)))
    of "validateUtf8":
      return (true, Val(kind: vkInt, vInt: unicode.validateUtf8(av(0).vStr)))
    of "chr":
      let code = av(0).vInt
""")

p.edit("src/13_vm_builtins.nim", "reversed of a string (rune aware)",
r"""    of "reversed":
      var cp = av(0).vSeq.data
""",
r"""    of "reversed":
      let rvSrc = av(0)
      if rvSrc.kind == vkStr: return (true, Val(kind: vkStr, vStr: unicode.reversed(rvSrc.vStr)))
      var cp = rvSrc.vSeq.data
""")

# ---------------------------------------------------------------- 16: lists + BuiltinDocs
p.edit("src/16_runner_docs.nim", "NashBuiltinTypes: Rune",
r"""    "JsonNode", "Regex", "Process", "HashSet", "OrderedSet", "set"
  ]
""",
r"""    "JsonNode", "Regex", "Process", "HashSet", "OrderedSet", "set", "Rune"
  ]
""")

p.edit("src/16_runner_docs.nim", "NashBuiltinFuncs: unicode names",
r"""    "isSubset", "isStrictSubset", "mitems", "mpairs", "mvalues"
  ]
""",
r"""    "isSubset", "isStrictSubset", "mitems", "mpairs", "mvalues",
    "toRunes", "runes", "runeLen", "runeAt", "runeAtPos", "runeSubStr", "Rune", "isAlpha", "isUpper", "isLower",
    "isTitle", "isWhiteSpace", "isCombining", "validateUtf8"
  ]
""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs: ord text + rows for the unicode builtins",
r"""  BuiltinDoc(name: "ord", sig: "ord(x: enum | int | bool | string): int", category: "Conversion", desc: "Ordinal value of an enum, bool, int, or the first byte of a non-empty string."),
""",
r"""  BuiltinDoc(name: "ord", sig: "ord(x: enum | int | bool | string): int", category: "Conversion", desc: "Ordinal value of an enum, bool or int; of a non-empty string the first byte (ASCII) or, for a non-ASCII first character, its Unicode code point."),
  BuiltinDoc(name: "toRunes", sig: "toRunes(s: string): seq[Rune]", category: "Unicode", desc: "Split `s` into its code points. A Rune is a string that holds exactly one code point (Nash has no char type)."),
  BuiltinDoc(name: "runes", sig: "runes(s: string): seq[Rune]", category: "Unicode", desc: "Same as toRunes; written `for r in s.runes:` (Nim's iterator, here an ordinary seq)."),
  BuiltinDoc(name: "runeLen", sig: "runeLen(s: string): int", category: "Unicode", desc: "Number of code points in `s` (len(s) is the number of bytes)."),
  BuiltinDoc(name: "runeAt", sig: "runeAt(s: string, i: int): Rune", category: "Unicode", desc: "The Rune that starts at BYTE index `i` of `s` (IndexDefect when `i` is out of range)."),
  BuiltinDoc(name: "runeAtPos", sig: "runeAtPos(s: string, pos: int): Rune", category: "Unicode", desc: "The Rune at code point position `pos` (IndexDefect when out of range)."),
  BuiltinDoc(name: "runeSubStr", sig: "runeSubStr(s: string, pos: int, len: int = 9223372036854775807): string", category: "Unicode", desc: "`len` code points of `s` starting at code point position `pos` (default: up to the end; a negative `pos` counts from the end)."),
  BuiltinDoc(name: "Rune", sig: "Rune(code: int): Rune", category: "Unicode", desc: "The Rune (a one-code-point string) for a Unicode code point 0..0x10FFFF; ord(r) gives the code point back."),
  BuiltinDoc(name: "isAlpha", sig: "isAlpha(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is a letter (false for an empty string)."),
  BuiltinDoc(name: "isUpper", sig: "isUpper(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is an upper-case letter (false for an empty string)."),
  BuiltinDoc(name: "isLower", sig: "isLower(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is a lower-case letter (false for an empty string)."),
  BuiltinDoc(name: "isTitle", sig: "isTitle(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is a title-case letter (false for an empty string)."),
  BuiltinDoc(name: "isWhiteSpace", sig: "isWhiteSpace(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is Unicode white space (false for an empty string)."),
  BuiltinDoc(name: "isCombining", sig: "isCombining(r: Rune | string): bool", category: "Unicode", desc: "True when every code point of `r` is a combining mark, e.g. a Thai vowel or tone mark (false for an empty string)."),
  BuiltinDoc(name: "validateUtf8", sig: "validateUtf8(s: string): int", category: "Unicode", desc: "-1 when `s` is valid UTF-8, otherwise the byte position of the first invalid byte."),
""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs: toLower/toUpper are Unicode aware",
r"""category: "String", desc: "Lower-case copy of `s`."),
""",
r"""category: "String", desc: "Lower-case copy of `s` (Unicode aware; see toLowerAscii)."),
""")
p.edit("src/16_runner_docs.nim", "BuiltinDocs: toUpper is Unicode aware",
r"""category: "String", desc: "Upper-case copy of `s`."),
""",
r"""category: "String", desc: "Upper-case copy of `s` (Unicode aware; see toUpperAscii)."),
""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs: reversed accepts a string",
r"""  BuiltinDoc(name: "reversed", sig: "reversed(xs: seq[T]): seq[T]", category: "Seq", desc: "A reversed copy of `xs`."),
""",
r"""  BuiltinDoc(name: "reversed", sig: "reversed(xs: seq[T] | string): seq[T] | string", category: "Seq", desc: "A reversed copy of `xs`; a string is reversed by code points (not bytes)."),
""")

# ---------------------------------------------------------------- 24: :types hides the builtin alias; 19: completion
p.edit("src/24_repl_loop.nim", ":types does not list the builtin alias Rune",
r"""          if name notin ["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process"]:
""",
r"""          if name notin ["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "Rune"]:
""")

p.edit("src/19_completion.nim", "string method completion: unicode names",
r"""                "parseBool", "parseJson", "fromJson"]
""",
r"""                "parseBool", "parseJson", "fromJson", "reversed", "toRunes", "runes", "runeLen", "runeAt",
                "runeAtPos", "runeSubStr", "isAlpha", "isUpper", "isLower", "isTitle", "isWhiteSpace",
                "isCombining", "validateUtf8"]
""")

# ---------------------------------------------------------------- 22: :full_help manual
p.edit("src/22_pager_manual.nim", ":full_help: Unicode paragraph",
r"""  Integers: `div`/`mod` are integer
""",
r"""  Unicode: strings are UTF-8 bytes; len, indexing and slices count bytes. A
  Rune is a string that holds ONE code point (type Rune = string). Use
  toRunes / runes (for r in s.runes), runeLen, runeAt, runeAtPos, runeSubStr,
  Rune(0x0E01), ord(r) (the code point), isAlpha isUpper isLower isTitle
  isWhiteSpace isCombining, reversed(s), validateUtf8. toUpper / toLower are
  Unicode aware; toUpperAscii / toLowerAscii change ASCII letters only.
  Integers: `div`/`mod` are integer
""")

# ---------------------------------------------------------------- docs (R8)
p.edit("ARCHITECTURE.md", "revision line",
r"""**Revision 26** (2026-11-29).""",
r"""**Revision 27** (2026-11-30).""")

p.edit("ARCHITECTURE.md", "history entry rev 27",
r"""tests n153-n158. If you were given an older revision, ask the maintainer for the latest.""",
r"""tests n153-n158;
rev 27 = Unicode runes: `Rune` (= string of one code point), `toRunes`/`runes`/`runeLen`/`runeAt`/`runeAtPos`/`runeSubStr`/`Rune(c)`/`isAlpha`…/`validateUtf8`, Unicode `toUpper`/`toLower`/`reversed`, `ord` of a non-ASCII character (9, 17), tests n160-n165. If you were given an older revision, ask the maintainer for the latest.""")

p.edit("ARCHITECTURE.md", "section 9: unicode paragraph",
r"""(tuple `(output, code)`). `$(expr)` is Nim's string conversion, **not** a shell call.
""",
r"""(tuple `(output, code)`). `$(expr)` is Nim's string conversion, **not** a shell call.

**Unicode (13, `from std/unicode import nil` in `nash.nim`, always called as `unicode.xxx` to avoid clashes with Nash's own names):** strings are
UTF-8 bytes; `len`, indexing, slicing and `find` on a string count BYTES like Nim. There is no char type, so a `Rune` is a **string that holds exactly
one code point**: `Rune` is just another name of `tStr` (`tc.types["Rune"]`, set in 08; no new `TypeKind`/`ValKind`, R9), and `seq[Rune]` is `seq[string]`.
`toRunes(s)` and `runes(s)` (an ordinary eager seq, not an iterator) split a string, so `for r in s.runes`, `xs.find(r)`, `==`, `&`, `join`, `echo` work
unchanged. `runeAt` takes a BYTE index, `runeAtPos` a code point position (`runeSubStr` follows Nim, a negative `pos` counts from the end);
`Rune(code)` builds one; `ord(r)` decodes the code point when the first byte is >= 0x80 (ASCII still gives the byte); `len(r)` is the byte size (Nim's `r.size`).
`isAlpha`/`isUpper`/`isLower`/`isTitle`/`isWhiteSpace`/`isCombining` accept a Rune or a string (all code points must match; an empty string gives false).
`toUpper`/`toLower` are Unicode aware (ASCII-only strings take a fast path), `toUpperAscii`/`toLowerAscii` are not; `reversed` also reverses a string by code points.
""")

p.edit("ARCHITECTURE.md", "section 12: test index",
r"""n153–n158 statement-list expressions (n156 is an error test).""",
r"""n153–n158 statement-list expressions (n156 is an error test), n160–n165 Unicode runes (n164–n165 are error tests).""")

p.edit("ARCHITECTURE.md", "section 15: known looseness (Rune)",
r"""Known looseness (accepted for now; revisit when convenient):

""",
r"""Known looseness (accepted for now; revisit when convenient):

* Unicode: `Rune` is an alias of `string`, so any string is accepted where a `Rune` is expected (no check that it holds one code point), `runes` builds
  the whole seq at once, and there are no grapheme-cluster functions, `unicode.split`/`strip`/`align` variants or `lastRune`; `chr` still only covers 0..255 (use `Rune(code)`).

""")

p.edit("ARCHITECTURE.md", "section 17: decision log (Rune)",
r"""and a flag avoids new enum members (R9) |""",
r"""and a flag avoids new enum members (R9) |
| `Rune` is an alias of `string` (a string of exactly one code point) and the `std/unicode` calls are qualified (`from std/unicode import nil`) | the maintainer will not add a char type; an alias needs no new `TypeKind`/`ValKind` (R9) and makes `seq[Rune]`, `find`, `==`, `&`, `join`, `echo` work with no other change; qualified calls cannot clash with Nash's own identifiers |""")

# ---------------------------------------------------------------- tests (expected output computed by hand)
p.new_file("tests/new/n160_runes_basic.nash", "Rune basics: byte length vs rune length, runeAt/runeAtPos/runeSubStr, Rune(), ord",
"""# Rune = a string that holds exactly one code point (std/unicode); len/indexing stay byte based
let th = "ไทย"
echo th.len
echo th.runeLen
echo th.toRunes().join("|")
echo th.runeAt(3)
echo th.runeAtPos(2)
echo th.runeSubStr(1, 2)
echo th.runeSubStr(1)
echo ord("ท")
echo Rune(0x0E17)
echo ord(Rune(3607)) == 3607
echo "é".len
echo ord("é")
echo ord("A")
""")
p.new_file("tests/new/n160_runes_basic.expected", "expected output of n160",
"""9
3
ไ|ท|ย
ท
ย
ทย
ทย
3607
ท
true
2
233
65
""")

p.new_file("tests/new/n161_runes_unicode_case.nash", "Unicode toUpper/toLower/reversed and the is* predicates",
"""echo toUpper("éa")
echo toLower("ÀB")
echo toUpper("привет")
echo toUpperAscii("éa")
echo reversed("ไทย")
echo reversed("éa")
echo isAlpha("é")
echo isAlpha("я1")
echo isUpper("É")
echo isLower("É")
echo isWhiteSpace(" ")
echo isAlpha("")
echo reversed(@["a", "b", "c"]).join(",")
""")
p.new_file("tests/new/n161_runes_unicode_case.expected", "expected output of n161",
"""ÉA
àb
ПРИВЕТ
éA
ยทไ
aé
true
false
true
false
true
false
c,b,a
""")

p.new_file("tests/new/n162_runes_keymap.nash", "the use case: Thai keyboard layout -> QWERTY, one Rune at a time",
"""# Thai keyboard (Kedmanee) -> QWERTY: look every typed Rune up in a table of Runes
let thlist = "ๆไำพะั".toRunes()
let enlist = "qwerty"
let typed = "ๆ ะไ"
var res = ""
for r in typed.runes:
  let i = thlist.find(r)
  if i < 0:
    res = res & r
  else:
    res = res & enlist[i]
echo res
""")
p.new_file("tests/new/n162_runes_keymap.expected", "expected output of n162",
"""q tw
""")

p.new_file("tests/new/n163_runes_misc.nash", "type Rune / seq[Rune], named argument of a builtin, validateUtf8, runes without parentheses",
"""proc firstRune(s: string): Rune =
  s.runeAtPos(0)

let rs: seq[Rune] = "ไทย".toRunes()
echo rs.len
echo firstRune("ไทย")
echo rs[2]
echo runeSubStr("ไทย", pos = 1)
echo validateUtf8("ไทย")
echo validateUtf8("a" & chr(255))
echo "ไทย".runes.len
""")
p.new_file("tests/new/n163_runes_misc.expected", "expected output of n163",
"""3
ไ
ย
ทย
-1
1
3
""")

p.new_file("tests/new/n164_runes_err_pos.nash", "error test: runeAtPos out of range",
"""# expect-error: 'runeAtPos' position 5 is out of bounds
let s = "ไทย"
echo s.runeAtPos(5)
""")

p.new_file("tests/new/n165_runes_err_type.nash", "error test: Rune() needs an int",
"""# expect-error: 'Rune' requires int
echo Rune("a")
""")

p.run()
