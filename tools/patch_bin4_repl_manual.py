#!/usr/bin/env python3
"""
bin-4-repl-manual (section 21, round 4): REPL completion, highlighter, `:types` and the :full_help manual for the
binary / sized-number / FileStream work, check_sync check 8, tests n418-n420, ARCHITECTURE.md (rev 93).

Run from the repository root:
    python3 tools/patch_bin4_repl_manual.py --dry-run
    python3 tools/patch_bin4_repl_manual.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-4-repl-manual",
          title="REPL completion / highlighter / :types / manual for byte, sized numbers, binary helpers and FileStream",
          requires=[])

# base commit seen by the author: ef865ea (branch dev-byte_uint8)

# ---------------------------------------------------------------- 19_completion.nim
p.edit("src/19_completion.nim", "binary / FileStream method lists + string and seq[byte] receivers",
r"""proc methodsForType(t: NType): seq[string] =
  if t.isNil: return @[]
  case t.kind
  of tkStr: result = @StrMethods
  of tkSeq:
    result = @SeqMethods
""",
r"""# Binary helpers (03e, section 21). The 16 unpack* read from a string or a seq[byte]; the others are offered after one of the two.
# NOTE(design): extraMethodsForType skips string receivers (it would flood `s.<Tab>`), so the string names are listed here.
const
  BinUnpackMethods = ["unpackU16LE", "unpackU16BE", "unpackI16LE", "unpackI16BE", "unpackU32LE", "unpackU32BE",
                      "unpackI32LE", "unpackI32BE", "unpackU64LE", "unpackU64BE", "unpackI64LE", "unpackI64BE",
                      "unpackF32LE", "unpackF32BE", "unpackF64LE", "unpackF64BE"]
  BinStrMethods = ["toBytes", "toHex", "fromHex", "base64Encode", "base64Decode", "base64DecodeStr"]
  BinSeqMethods = ["fromBytes", "toHex", "base64Encode"]
  # CONTRACT(19->16): every BuiltinDocs row whose first parameter is a FileStream is listed here (tools/check_sync.py, check 8).
  FileStreamMethods = ["close", "flush", "atEnd", "getPosition", "setPosition", "seek", "streamSize",
                       "readStreamBytes", "readStreamStr", "readStreamLine", "readStreamAllBytes",
                       "writeStreamBytes", "writeStreamStr"]

# `byte` = `uint8`: an unsigned integer type of 8 bits (04, NType.intBits / isUnsigned).
proc isByteType(t: NType): bool =
  not t.isNil and t.kind == tkInt and t.isUnsigned and t.intBits == 8

proc methodsForType(t: NType): seq[string] =
  if t.isNil: return @[]
  case t.kind
  of tkStr:
    result = @StrMethods
    for m in BinStrMethods: result.add(m)
    for m in BinUnpackMethods: result.add(m)
  of tkSeq:
    result = @SeqMethods
    if isByteType(t.seqElem):
      for m in BinSeqMethods: result.add(m)
      for m in BinUnpackMethods: result.add(m)
""")

p.edit("src/19_completion.nim", "FileStream methods after a FileStream receiver",
r"""  of tkObject:
    for f in t.objFields: result.add(f.name)
""",
r"""  of tkObject:
    for f in t.objFields: result.add(f.name)
    if isFileStreamType(t):
      for m in FileStreamMethods: result.add(m)
""")

# ---------------------------------------------------------------- 17_repl_highlight.nim
p.edit("src/17_repl_highlight.nim", "helper: length of a numeric literal suffix",
r"""proc highlightNashLine(line: string, tc: TypeChecker = nil): string =
""",
r"""# CONTRACT(06->17): the literal suffixes of the lexer (`'u8`, `u16`, `'f32` ...). Returns the length of the suffix that starts at `i`
# (an optional `'` and a type suffix that ends the word), 0 when there is none.
proc hlNumSuffixLen(line: string, i: int): int =
  var j = i
  if j < line.len and line[j] == '\'': inc j
  if j >= line.len or line[j] notin {'i', 'u', 'f'}: return 0
  for sfx in ["i8", "i16", "i32", "i64", "u8", "u16", "u32", "u64", "f32", "f64"]:
    if line.continuesWith(sfx, j):
      let e = j + sfx.len
      if e >= line.len or line[e] notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}: return e - i
  0

proc highlightNashLine(line: string, tc: TypeChecker = nil): string =
""")

p.edit("src/17_repl_highlight.nim", "hex / bin / oct literals and suffixes are one number token",
r"""    if c in {'0'..'9'}:
      let start = i
      while i < line.len and line[i] in {'0'..'9', '_', '.'}:
        if line[i] == '.' and i + 1 < line.len and line[i+1] == '.': break
        inc i
      result.add(CYellow & line[start ..< i] & CReset)
      continue
""",
r"""    if c in {'0'..'9'}:
      let start = i
      if c == '0' and i + 2 < line.len and line[i+1] in {'x', 'X', 'b', 'B', 'o', 'O'} and
         line[i+2] in {'0'..'9', 'a'..'f', 'A'..'F', '_'}:
        i += 2
        while i < line.len and line[i] in {'0'..'9', 'a'..'f', 'A'..'F', '_'}: inc i
      else:
        while i < line.len and line[i] in {'0'..'9', '_', '.'}:
          if line[i] == '.' and i + 1 < line.len and line[i+1] == '.': break
          inc i
      i += hlNumSuffixLen(line, i)
      result.add(CYellow & line[start ..< i] & CReset)
      continue
""")

# ---------------------------------------------------------------- 24_repl_loop.nim
p.edit("src/24_repl_loop.nim", ":types hides the built-in sized types and FileStream",
r"""          if name notin ["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "HtmlNode", "Rune", "DateTime", "Duration",
                         "TimeInterval", "Timezone", "Month", "WeekDay"]:
""",
r"""          if name notin ["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "HtmlNode", "Rune", "DateTime", "Duration",
                         "TimeInterval", "Timezone", "Month", "WeekDay", "FileStream",
                         "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint", "float32", "float64"]:
""")

# ---------------------------------------------------------------- 22_pager_manual.nim (ManualSource)
p.edit("src/22_pager_manual.nim", "manual 1: the integer type is no longer only int",
r"""newRef(x) give reference semantics; the only integer type is 64-bit int.""",
r"""newRef(x) give reference semantics; int is 64-bit (sized types: 4).""")

p.edit("src/22_pager_manual.nim", "manual 3: sized and hex-escape literals",
r"""# float
true  false   nil""",
r"""# float
0xFF'u8   42'i32   1.5'f32   7u16             # sized literals (section 4)
"\x89PNG\r\n"                                 # \xHH: one byte in a string
true  false   nil""")

p.edit("src/22_pager_manual.nim", "manual 3: \\xHH escape",
r"""  String escapes: \n \r \t \e \\ \" \'. A raw string r"..." keeps
""",
r"""  String escapes: \n \r \t \e \\ \" \' and \xHH (one byte, two hex digits:
  "\x00\xFF" is two bytes). A raw string r"..." keeps
""")

p.edit("src/22_pager_manual.nim", "manual 4: sized numbers",
r"""  Value semantics: `var b = a` copies a seq/Table/tuple/object. For sharing
""",
r"""  Sized numbers: byte (= uint8), int8 int16 int32 uint16 uint32 uint64
  (uint = uint64) and float32; int64 is int, float64 is float. An int
  literal fits where a sized type is expected (var b: byte = 255) and out
  of range is a compile error; 0xFF'u8, 7'i16 and 1.5'f32 are typed
  literals. byte(x), int16(x) ... convert and wrap around (byte(300) is
  44), and so do + - * and or xor not shl on a sized type. Two different
  sized types, or int and byte, never mix: write int(b). seq[byte] is the
  type of binary data (see 7).
  Value semantics: `var b = a` copies a seq/Table/tuple/object. For sharing
""")

p.edit("src/22_pager_manual.nim", "manual 7: binary data and FileStream",
r"""## 8. ERRORS AND EXCEPTIONS
""",
r"""### Binary data (byte, seq[byte])
```
let magic = "\x89PNG\r\n"                 # \xHH: a byte in a string
var buf: seq[byte] = magic.toBytes()      # string -> seq[byte]
echo fromBytes(buf) == magic              # true
var pkt: seq[byte] = @[]
pkt.add(packU16BE(0x1234))                # 12 34
pkt.add(packI32LE(-42))                   # d6 ff ff ff
echo toHex(pkt)                           # 1234d6ffffff
echo unpackU16BE(pkt, 0)                  # 4660
echo unpackI32LE(pkt, 2)                  # -42
echo base64Encode("hi")                   # aGk=
echo fromBytes(fromHex("48 69"))          # Hi
```
  A string may hold any bytes: toBytes(s) gives a seq[byte], fromBytes(bs)
  the string back. pack<T><E>(v) writes a number as a seq[byte]: T is U16
  I16 U32 I32 U64 I64 F32 F64, E is LE or BE (little / big endian):
  packU16BE(0x1234) is @[0x12, 0x34]. unpack<T><E>(buf, offset = 0) reads
  one back from a seq[byte] or a string and gives an int (float for F32
  and F64); a U64 above 2^63-1 comes back negative. pack raises
  RangeDefect for a value that does not fit (it never truncates), unpack
  raises IndexDefect past the end. toHex(x) (lower case; also toHex(n, len)
  for an int) and fromHex(s); base64Encode(x), base64Decode(s) (a seq[byte])
  and base64DecodeStr(s) (a string): bad input is a ValueError. bitnot
  bswap16 bswap32 bswap64 rotl32 rotr32 work on ints. xs.add(ys) appends
  all of ys when ys is a seq of the same type.

### Files as bytes and FileStream
```
writeBytes("a.bin", @[1, 2, 3])           # a whole file from a seq[byte]
appendBytes("a.bin", packU16LE(7))        # 01 02 03 07 00
let all = readBytes("a.bin")              # seq[byte]
let part = readBytes("a.bin", 1, 2)       # offset 1, count 2: 02 03
var s = openStream("a.bin", "r+")         # random access
defer: close(s)
echo streamSize(s), " ", getPosition(s)   # 5 0
setPosition(s, 3)                         # also seek(s, 3)
echo unpackU16LE(readStreamBytes(s, 2))   # 7
echo atEnd(s)                             # true
```
  readBytes(path, offset = 0, count = -1), writeBytes(path, data) and
  appendBytes(path, data) work on whole files or a slice (a seq[byte]).
  openStream(path, mode = "rb") opens a FileStream; modes r/rb, w/wb, a/ab,
  r+/rb+ (the file must exist) and w+/wb+; a bad mode is a ValueError, a
  file that cannot be opened an IOError. Reading: readStreamBytes(s, n),
  readStreamStr(s, n) (fewer near the end, none at the end, no error),
  readStreamLine(s) (IOError at the end), readStreamAllBytes(s), atEnd(s).
  Writing: writeStreamBytes(s, data), writeStreamStr(s, text), flush(s).
  Position: getPosition(s), setPosition(s, pos) (also seek; a negative pos
  is an IndexDefect), streamSize(s). close(s) closes it (twice is fine; the
  field s.closed tells); using a closed stream is an IOError. A stream
  that is never closed keeps its file open: use `defer: close(s)`.

## 8. ERRORS AND EXCEPTIONS
""")

p.edit("src/22_pager_manual.nim", "manual 13: the sized-integer limit was stale",
r"""  No closure iterators, no sized integers (uint8, int32...), no generic type
  aliases, no upcasting of ref
  objects, no `$("cmd")` shell call (use sh("cmd") or $"cmd").
""",
r"""  No closure iterators, no generic type aliases, no upcasting of ref
  objects, no `$("cmd")` shell call (use sh("cmd") or $"cmd").
  Sized numbers: byte and the other sized types wrap around on overflow
  (there is no overflow error), cost one extra call per operation and
  never convert implicitly except literals (write int(b)). uint64 lives in
  a signed 64-bit slot, so < div mod shr treat values above 2^63-1 as
  negative; a literal above high(int) is an error. float32 is rounded to
  single precision but stored and printed as a 64-bit float. 300'u8 wraps
  to 44 (byte(300) too). A seq[byte] costs one value per byte: read big
  files in chunks with a FileStream. A FileStream that is never closed
  keeps its file open (use `defer: close(s)`); there is no finalizer.
""")

# ---------------------------------------------------------------- tools/check_sync.py
p.edit("tools/check_sync.py", "check 8 in the docstring",
r"""Exit code 0 = everything in sync.
""",
r"""  8. FileStream wiring: every BuiltinDocs row whose first parameter is a FileStream is in FileStreamMethods (src/19), and
                        FileStreamMethods lists only documented builtins
Exit code 0 = everything in sync.
""")

p.edit("tools/check_sync.py", "check 8",
r"""    if problems:
        print("OUT OF SYNC:")
""",
r"""    fs_methods = name_list(comp, r"\bFileStreamMethods = \[(.*?)\]")
    if fs_methods is None:
        problems.append("FileStreamMethods not found in src/19_completion.nim")
    else:
        for n, sig, cat in re.findall(r'BuiltinDoc\(name: "([^"]+)", sig: "((?:[^"\\]|\\.)*)", category: "([^"]*)"', docs):
            fm = re.match(r"^[^(]+\(\w+: (?:var )?([^,)]+)", sig)
            first = fm.group(1).strip() if fm else ""
            if "FileStream" in first and n not in fs_methods:
                problems.append("'%s' takes a FileStream but is missing from FileStreamMethods (19)" % n)
        for n in sorted(fs_methods - doc_names):
            problems.append("FileStreamMethods (19) lists '%s' which has no row in BuiltinDocs" % n)

    if problems:
        print("OUT OF SYNC:")
""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n418_binary_e2e.nash", "binary container built, written, parsed and patched through a FileStream",
r"""# End to end: build a binary container with pack*, write it, parse it back with a FileStream, patch it in place.
const Path = "g418.bin"

proc buildHeader(version: int, n: int, scale: float, name: string): seq[byte] =
  var h: seq[byte] = @[]
  h.add(toBytes("NSH1"))
  h.add(packU16BE(version))
  h.add(packU32LE(n))
  h.add(packF64LE(scale))
  h.add(byte(len(name)))
  h.add(toBytes(name))
  result = h

let hdr = buildHeader(3, 1000, 2.5, "demo")
writeBytes(Path, hdr)
echo "size: ", fileSize(Path)
echo toHex(hdr[0..<6])
echo toHex(hdr[6..<10])
echo toHex(hdr[10..<18])

var s = openStream(Path, "rb")
let magic = readStreamStr(s, 4)
let version = unpackU16BE(readStreamBytes(s, 2))
let cnt = unpackU32LE(readStreamBytes(s, 4))
let scale = unpackF64LE(readStreamBytes(s, 8))
let lenBytes = readStreamBytes(s, 1)
let nameLen = int(lenBytes[0])
let name = readStreamStr(s, nameLen)
echo magic, " v", version, " count=", cnt, " scale=", scale, " name=", name
echo "pos: ", getPosition(s), " atEnd: ", atEnd(s)
close(s)

var q = openStream(Path, "r+")
setPosition(q, 6)
writeStreamBytes(q, packU32LE(1500))
setPosition(q, 19)
writeStreamStr(q, "D")
flush(q)
close(q)

let after = readBytes(Path)
echo unpackU32LE(after, 6), " ", fromBytes(after[19..<23])
echo fileSize(Path)
removeFile(Path)
echo fileExists(Path)
""")

p.new_file("tests/new/n418_binary_e2e.expected", "expected output of n418",
"""size: 23
4e5348310003
e8030000
0000000000000440
NSH1 v3 count=1000 scale=2.5 name=demo
pos: 23 atEnd: true
1500 Demo
23
false
""")

p.new_file("tests/new/n419_stream_leftovers.nash", "FileStream cases that round 3 left out",
r"""# defer: close(s) in a proc, a nil FileStream, the closed field, Process.close next to FileStream.close, missing files.
const Path = "g419.bin"

proc firstByte(path: string): int =
  var s = openStream(path)
  defer: close(s)
  let b = readStreamBytes(s, 1)
  result = int(b[0])

writeBytes(Path, @[7, 8, 9])
echo firstByte(Path)

var nothing: FileStream = nil
echo nothing == nil
echo isNil(nothing)

var s = openStream(Path)
echo isNil(s)
echo s.closed
close(s)
echo s.closed
close(s)
echo s.closed

let pr = startShell("exit 3")
echo wait(pr)
close(pr)
echo "process closed"

try:
  var m = openStream("g419_missing.bin")
  echo "opened?"
  close(m)
except IOError:
  echo "IOError: open"

try:
  let data = readBytes("g419_missing.bin")
  echo data.len
except IOError:
  echo "IOError: readBytes"

removeFile(Path)
""")

p.new_file("tests/new/n419_stream_leftovers.expected", "expected output of n419",
"""7
true
true
false
false
true
true
3
process closed
IOError: open
IOError: readBytes
""")

p.new_file("tests/new/n419b_stream_in_func.nash", "error: a func may not open a stream",
"""# expect-error: openStream
func peek(path: string): int =
  var s = openStream(path)
  result = 1

echo peek("x")
""")

p.new_file("tests/repl/n420_complete_binary.repl", "REPL transcript: completion after FileStream, seq[byte], string, seq[int]; :types",
"""var s: FileStream = nil
:complete "s.f"
var bs: seq[byte] = @[1, 2]
:complete "bs.un"
:complete "bs.toH"
var st = "abc"
:complete "st.base"
:complete "st.unpackU16"
var xs = @[1, 2]
:complete "xs.unp"
:types
""")

p.new_file("tests/repl/n420_complete_binary.expected", "expected lines of n420",
"""~completions
~flush
~completions
~unpackF64BE
~unpackU16LE
~completions
~toHex
~completions
~base64Encode
~base64DecodeStr
~completions
~unpackU16BE
~completions
~(none)
NOT: type FileStream
NOT: type byte
NOT: type uint8
NOT: type float32
""")

# ---------------------------------------------------------------- ARCHITECTURE.md
A = "ARCHITECTURE.md"

p.edit(A, "revision line", r"""**Revision 92** (2026-12-09).""", r"""**Revision 93** (2026-12-09).""")

p.edit(A, "history entry rev 93",
r"""and the status board (21.6) updated.
> Audience:""",
r"""and the status board (21.6) updated.
rev 93 = binary round 4 `bin-4-repl-manual`: REPL completion, highlighter, `:types` and the `:full_help` manual for the binary work: `FileStreamMethods`, `BinStrMethods`, `BinSeqMethods`, `BinUnpackMethods` and `isByteType` (19), `hlNumSuffixLen` (17: `0xFF'u8` / `1.5'f32` are one number token), `:types` hides the built-in sized types and `FileStream` (24), `ManualSource` sections 1, 3, 4, 7 (new parts `Binary data` and `Files as bytes and FileStream`) and 13 (the stale no-sized-integers limit replaced) (22), `tools/check_sync.py` check 8 (`FileStreamMethods` vs the `FileStream` rows of `BuiltinDocs`), tests n418 (a binary container built, parsed and patched through a `FileStream`), n419 (the cases round 3 left out: `defer: close(s)`, `var s: FileStream = nil`, `Process.close`, missing files), n419b (error: `openStream` in a `func`) and n420 (REPL transcript: `:complete` after a `FileStream`, a `seq[byte]`, a `string`, a `seq[int]`, and `:types`) (not yet run by the maintainer: expected `run_tests.py` 333 + 3 = 336 passed; `tools/run_repl_tests.py` one more test (n420); `check_sync.py` unchanged: 48 lexer words, 322 builtins typed, 328 documented rows).
> Audience:""")

p.edit(A, "section 13: bin-4 bullet",
r"""* Done (mod-import4): native stdlib modules in the REPL:""",
r"""* Done (bin-4): REPL and manual for the binary work. `FileStreamMethods` (19) are offered after a `FileStream` receiver (together with its four fields); a `string` offers `BinStrMethods` (`toBytes toHex fromHex base64Encode base64Decode base64DecodeStr`) and the 16 `unpack*` (`BinUnpackMethods`), a `seq[byte]` (`isByteType`: `intBits == 8 and isUnsigned`) offers `BinSeqMethods` (`fromBytes toHex base64Encode`) and the 16 `unpack*`; `extraMethodsForType` already finds most of them for a `seq[byte]` through `BuiltinDocs`, but skips strings, so the lists make the string case work. The highlighter (17) colours `0xFF'u8` / `0b1010u16` / `1.5'f32` as one number (`hlNumSuffixLen`, no automatic test: check by hand that `0xFF'u8` is one yellow token and that `x = 'a'` still colours the string); `:types` (24) hides the built-in sized types and `FileStream`; `ManualSource` (22) sections 1, 3, 4, 7, 13; `tools/check_sync.py` check 8 keeps `FileStreamMethods` in step with the `FileStream` rows of `BuiltinDocs`. n420 (REPL transcript) checks the completion through `:complete`.
* Done (mod-import4): native stdlib modules in the REPL:""")

p.edit(A, "test index n418-n420",
r"""* A test that uses `times`, `json` or `html` imports it, as any script does""",
r"""* n418-n420 (section 21 round 4): n418 builds a binary container (magic, u16 BE version, u32 LE count, f64 LE, length-prefixed name) with `pack*`, writes it with `writeBytes`, parses it back through a `FileStream` (`readStreamStr` / `readStreamBytes` / `unpack*`) and patches it in place with an `r+` stream (`setPosition`, `writeStreamBytes`, `writeStreamStr`, `flush`); n419 the cases round 3 left out (`defer: close(s)` in a proc, `var s: FileStream = nil` with `== nil` / `isNil`, the `closed` field after two `close` calls, `Process.close` next to `FileStream.close`, a missing file is an IOError for `openStream` and `readBytes`); n419b (`# expect-error: openStream`: a `func` may not open a stream; the substring is a guess at the impure-builtin message, adjust the test if the real text differs); n420 is a REPL transcript in `tests/repl/` (`tools/run_repl_tests.py`): `:complete` after a `FileStream`, a `seq[byte]`, a `string` and a `seq[int]`, and `:types` does not list the built-in types.
* A test that uses `times`, `json` or `html` imports it, as any script does""")

p.edit(A, "section 15: FileStream tests",
r"""the tests n412-n417 do not yet cover `defer: close(s)`, `Process.close` next to `FileStream.close`, `var s: FileStream = nil`, a missing file and a call inside a `func` (the plan in 21.4 lists them).""",
r"""since rev 93 n419 / n419b cover `defer: close(s)`, `Process.close` next to `FileStream.close`, `var s: FileStream = nil`, a missing file and a call inside a `func`.""")

p.edit(A, "work board 14.9",
r"""round 3 `bin-3-file-streams` done (rev 92, 333 tests green); round 4 next (section 21) |""",
r"""round 3 `bin-3-file-streams` done (rev 92, 333 tests green); round 4 `bin-4-repl-manual` delivered (rev 93, not yet run: expected 336 tests) |""")

p.edit(A, "21.4 round 4 status",
r"""  * **Tests:** `n418`–`n420` (end-to-end binary header builder/parser & stream patching + REPL completion check).""",
r"""  * **Tests:** `n418`–`n420` (end-to-end binary header builder/parser & stream patching + REPL completion check).
  * **Status:** delivered in rev 93 (not yet run by the maintainer). Tests: n418, n419, n419b in `tests/new`, n420 in `tests/repl`. `16` and `17` needed only the highlighter edit (17); `16` was sent and needed no change.""")

p.edit(A, "21.6 status board row 4",
r"""| 4 | `bin-4-repl-manual` | planned | n418–n420 | Send: `16, 17, 19, 22, 24, tools/check_sync.py, ARCHITECTURE.md, interfaces.txt` |""",
r"""| 4 | `bin-4-repl-manual` | delivered (rev 93, base `ef865ea`, branch `dev-byte_uint8`; expected: 336 passed in `run_tests.py`, one more REPL test, `check_sync.py` in sync with 322 typed / 328 rows) | n418, n419, n419b, n420 | Files: `17 (hlNumSuffixLen, hex / suffix numbers), 19 (BinStrMethods, BinSeqMethods, BinUnpackMethods, FileStreamMethods, isByteType), 22 (ManualSource 1, 3, 4, 7, 13), 24 (:types), tools/check_sync.py (check 8), ARCHITECTURE.md`; `16` needed no edit; `interfaces.txt` needs regeneration (new `isByteType` in 19, `hlNumSuffixLen` in 17). Assumptions to verify: n419b's substring `openStream`, and that `readBytes` of a missing file is an IOError. Section 21 is finished after this round |""")

p.edit(A, "decision log rev 93",
r"""so a chunked loop `while not atEnd(s)` needs no error handling |
""",
r"""so a chunked loop `while not atEnd(s)` needs no error handling |
| (rev 93, section 21) The `unpack*`, hex and Base64 names are offered after a `string` and after a `seq[byte]` only, from small constant lists in 19 (`BinStrMethods`, `BinSeqMethods`, `BinUnpackMethods`, `FileStreamMethods`); `check_sync.py` check 8 covers the `FileStream` list | `extraMethodsForType` skips string receivers (it would flood `s.<Tab>`) and a seq[int] must not offer `unpack*`; the byte test is the type (`intBits == 8 and isUnsigned`), not a name; the `FileStream` list is the one that can drift when a stream builtin is added |
""")

p.run()
