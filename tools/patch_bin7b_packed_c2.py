#!/usr/bin/env python3
"""
21.8 round C2 `bin-7b-packed-bytes`: packed storage for `seq[byte]` (SeqRef.packed + SeqRef.buf).
Run from the repository root:  python3 tools/patch_bin7b_packed.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

# base: branch dev-byte_uint8, pack hash 988d8f5 with C1 (`bin-7a-seq-accessors`) applied
p = Patch("bin-7b-packed-bytes",
          title="packed seq[byte] storage (21.8 round C2); records the green run of C1",
          requires=["bin-7a-seq-accessors"])

F04 = "src/04_types_ast.nim"
F05 = "src/05_values_json.nim"
F13 = "src/13_vm_builtins.nim"
F14 = "src/14_vm_eval.nim"
F15 = "src/15_vm_exec.nim"
DOC = "ARCHITECTURE.md"

# ---- 04 ----
p.edit(F04, "SeqRef: packed mode",
"""    data: seq[Val]    # INVARIANT: read and written only by the accessors of 05 (`sq*`, `newSeqVal`; 21.8, round C1)
    shared: bool
""",
"""    data: seq[Val]    # INVARIANT: read and written only by the accessors of 05 (`sq*`, `newSeqVal`; 21.8, round C1)
    shared: bool
    packed: bool      # 21.8 round C2: a `seq[byte]` in packed mode keeps its elements in `buf` (one byte each); `data` is then empty
    buf: string
""")

# ---- 05: accessor block ----
p.edit(F05, "accessor block: normal and packed mode",
"""# CONTRACT(05->13,14,15,17): `SeqRef.data` is touched only here and in `sqSliceVal` / `sqConcatVal` below; round C2 puts the packed byte mode
# behind these names. The templates expand to the plain field access, so C1 changes neither behaviour nor speed.
template sqLen(s: SeqRef): int = s.data.len
template sqGet(s: SeqRef, i: int): Val = s.data[i]
template sqSet(s: SeqRef, i: int, x: Val) = s.data[i] = x
template sqAdd(s: SeqRef, x: Val) = s.data.add(x)
template sqAddAll(s: SeqRef, xs: seq[Val]) = s.data.add(xs)
template sqPop(s: SeqRef): Val = s.data.pop()
template sqDelete(s: SeqRef, i: int) = s.data.delete(i)
template sqInsert(s: SeqRef, x: Val, i: int) = s.data.insert(x, i)
template sqHas(s: SeqRef, x: Val): bool = x in s.data
template sqSame(a, b: SeqRef): bool = a.data == b.data
# The whole storage as a seq[Val], for operations that need one (sort, reversed, zip, ...): in C2 a packed seq is converted in place first.
# Loops, printing, JSON and byte windows use `sqItems` / `sqGet` / `sqBytes` instead, which stay on the buffer.
template sqElems(s: SeqRef): seq[Val] = s.data
template sqAssign(s: SeqRef, xs: seq[Val]) = s.data = xs

iterator sqItems(s: SeqRef): lent Val =
  for x in s.data: yield x

func newSeqVal(xs: sink seq[Val]): Val {.inline.} = Val(kind: vkSeq, vSeq: SeqRef(data: xs))

# `n` elements from `offset` of a byte seq as a string; the caller checks the bounds.
proc sqBytes(s: SeqRef, offset, n: int): string =
  result = newString(n)
  for i in 0 ..< n: result[i] = char(s.data[offset + i].vInt and 0xFF)
""",
"""# CONTRACT(05->13,14,15,17): `SeqRef.data` / `.buf` / `.packed` are touched only in this section and in the slice / concat helpers and
# `cloneDeep` below. A SeqRef is either NORMAL (`data`) or PACKED (`packed`, elements in `buf`, `data` empty; only a `seq[byte]`).
# Packing is an optimisation, never a type (D8): every accessor takes both modes; a write that does not fit a byte unpacks in place.
# The element comparisons below ignore `Val.vUns`, like `==` (D2).
func sqFitsByte(x: Val): bool {.inline.} =
  x.kind == vkInt and not x.vUns and x.vInt >= 0 and x.vInt <= 255

func sqLen(s: SeqRef): int {.inline.} =
  if s.packed: s.buf.len else: s.data.len

# A template, so that reading a normal seq does not copy the element. Its arguments must be free of side effects.
template sqGet(s: SeqRef, i: int): Val =
  (if s.packed: Val(kind: vkInt, vInt: ord(s.buf[i])) else: s.data[i])

# Packed -> normal, in place (the SeqRef is shared by everyone who sees this seq, so all of them keep seeing one value).
proc sqUnpack(s: SeqRef) =
  if s.packed:
    var d = newSeqOfCap[Val](s.buf.len)
    for c in s.buf: d.add(Val(kind: vkInt, vInt: ord(c)))
    s.data = d
    s.buf = ""
    s.packed = false

proc sqSet(s: SeqRef, i: int, x: sink Val) =
  if s.packed:
    if sqFitsByte(x):
      s.buf[i] = char(x.vInt)
      return
    sqUnpack(s)
  s.data[i] = x

proc sqAdd(s: SeqRef, x: sink Val) =
  if s.packed:
    if sqFitsByte(x):
      s.buf.add(char(x.vInt))
      return
    sqUnpack(s)
  s.data.add(x)

# `d.add(src)`; `src` may be `d` itself.
proc sqAppend(d, src: SeqRef) =
  if d.packed and src.packed:
    let m = d.buf.len
    let n = src.buf.len                # read before setLen
    if n > 0:
      d.buf.setLen(m + n)
      copyMem(addr d.buf[m], unsafeAddr src.buf[0], n)
  elif d.packed or src.packed:
    let n = sqLen(src)
    for i in 0 ..< n: sqAdd(d, sqGet(src, i))
  else:
    let extra = src.data               # a copy
    d.data.add(extra)

proc sqPop(s: SeqRef): Val =
  if s.packed:
    let last = s.buf.len - 1
    result = Val(kind: vkInt, vInt: ord(s.buf[last]))
    s.buf.setLen(last)
  else:
    result = s.data.pop()

proc sqDelete(s: SeqRef, i: int) =
  if s.packed:
    for j in i ..< s.buf.len - 1: s.buf[j] = s.buf[j + 1]
    s.buf.setLen(s.buf.len - 1)
  else:
    s.data.delete(i)

proc sqInsert(s: SeqRef, x: sink Val, i: int) =
  if s.packed:
    if sqFitsByte(x):
      let c = char(x.vInt)
      s.buf.setLen(s.buf.len + 1)
      for j in countdown(s.buf.len - 1, i + 1): s.buf[j] = s.buf[j - 1]
      s.buf[i] = c
      return
    sqUnpack(s)
  s.data.insert(x, i)

func sqHasByte(s: SeqRef, x: Val): bool =
  x.kind == vkInt and x.vInt >= 0 and x.vInt <= 255 and char(x.vInt) in s.buf

func sqSameBytes(a, b: SeqRef): bool =
  if a.packed and b.packed: return a.buf == b.buf
  let p = (if a.packed: a else: b)
  let o = (if a.packed: b else: a)
  if p.buf.len != o.data.len: return false
  for i in 0 ..< o.data.len:
    if o.data[i].kind != vkInt or o.data[i].vInt != ord(p.buf[i]): return false
  true

# Templates: `==` of Val is declared below and is resolved where these expand.
template sqHas(s: SeqRef, x: Val): bool =
  (if s.packed: sqHasByte(s, x) else: x in s.data)
template sqSame(a, b: SeqRef): bool =
  (if a.packed or b.packed: sqSameBytes(a, b) else: a.data == b.data)

# The whole storage as a seq[Val], for the rare operations that need one (zip, deduplicate, join of strings, ...): a packed seq is
# unpacked in place first. Loops, printing, JSON and byte windows use `sqItems` / `sqGet` / `sqBytes`, which stay on the buffer.
proc sqElems(s: SeqRef): var seq[Val] =
  sqUnpack(s)
  result = s.data

# Replace all elements (`sort`): a packed seq stays packed.
proc sqAssign(s: SeqRef, xs: seq[Val]) =
  if s.packed:
    var b = newString(xs.len)
    var fits = true
    for i in 0 ..< xs.len:
      if not sqFitsByte(xs[i]):
        fits = false
        break
      b[i] = char(xs[i].vInt)
    if fits:
      s.buf = b
      return
    s.packed = false
    s.buf = ""
  s.data = xs

# The length is fixed at loop start (like `items` of a seq); the mode is read at every step, because a callback may unpack `s`.
iterator sqItems(s: SeqRef): lent Val =
  let n = sqLen(s)
  var cell: ref Val = nil       # holds the element built from a packed byte
  var i = 0
  while i < n and i < sqLen(s):
    if s.packed:
      if cell.isNil: new(cell)
      cell[] = Val(kind: vkInt, vInt: ord(s.buf[i]))
      yield cell[]
    else:
      yield s.data[i]
    inc i

func newSeqVal(xs: sink seq[Val]): Val {.inline.} = Val(kind: vkSeq, vSeq: SeqRef(data: xs))

# A packed `seq[byte]` with the bytes of `b`. Only code that knows the static type `seq[byte]` calls this (D8, I4).
func newPackedVal(b: sink string): Val {.inline.} = Val(kind: vkSeq, vSeq: SeqRef(packed: true, buf: b))

func isByteSeqType(t: NType): bool =
  not t.isNil and t.kind == tkSeq and not t.isRef and not t.seqElem.isNil and t.seqElem.kind == tkInt and
    t.seqElem.isUnsigned and t.seqElem.intBits == 8

# The value of a `seq[byte]` literal: packed when every element is a byte.
proc newByteSeqVal(xs: seq[Val]): Val =
  var b = newString(xs.len)
  for i in 0 ..< xs.len:
    if not sqFitsByte(xs[i]): return newSeqVal(xs)
    b[i] = char(xs[i].vInt)
  newPackedVal(b)

# `n` elements from `offset` of a byte seq as a string; the caller checks the bounds.
proc sqBytes(s: SeqRef, offset, n: int): string =
  if s.packed:
    if offset == 0 and n == s.buf.len: return s.buf
    result = newString(n)
    if n > 0: copyMem(addr result[0], unsafeAddr s.buf[offset], n)
  else:
    result = newString(n)
    for i in 0 ..< n: result[i] = char(s.data[offset + i].vInt and 0xFF)
""")

p.edit(F05, "defaultVal: an empty seq[byte] is packed",
"""  of tkSeq: newSeqVal(@[])
""",
"""  of tkSeq: (if isByteSeqType(t): newPackedVal("") else: newSeqVal(@[]))
""")

p.edit(F05, "elemsOf: do not unpack the source",
"""    for k in v.vTab.data.keys: result.add(k)
  else:
    result = sqElems(v.vSeq)
""",
"""    for k in v.vTab.data.keys: result.add(k)
  elif v.vSeq.packed:
    result = newSeqOfCap[Val](sqLen(v.vSeq))
    for x in sqItems(v.vSeq): result.add(x)
  else:
    result = sqElems(v.vSeq)
""")

p.edit(F05, "cloneDeep keeps a packed seq packed",
"""  of vkSeq:
    var d = newSeqOfCap[Val](sqLen(v.vSeq))
    for x in sqItems(v.vSeq): d.add(cloneValueSemantics(x))
    newSeqVal(d)
""",
"""  of vkSeq:
    if v.vSeq.packed:
      newPackedVal(v.vSeq.buf)
    else:
      var d = newSeqOfCap[Val](sqLen(v.vSeq))
      for x in sqItems(v.vSeq): d.add(cloneValueSemantics(x))
      newSeqVal(d)
""")

p.edit(F05, "slice / concat / join for both modes",
"""proc sqSliceVal(s: SeqRef, lo, hi: int): Val = newSeqVal(cloneElems(s.data[lo .. hi]))
proc sqConcatVal(a, b: SeqRef): Val = newSeqVal(cloneElems(a.data & b.data))
""",
"""proc sqSliceVal(s: SeqRef, lo, hi: int): Val =
  if s.packed: newPackedVal(s.buf[lo .. hi])
  else: newSeqVal(cloneElems(s.data[lo .. hi]))

# `a & b` without cloning the elements (`&=`); packed when either side is packed and everything fits.
proc sqJoinVal(a, b: SeqRef): Val =
  if a.packed or b.packed:
    result = newPackedVal("")
    sqAppend(result.vSeq, a)
    sqAppend(result.vSeq, b)
  else:
    result = newSeqVal(a.data & b.data)

proc sqConcatVal(a, b: SeqRef): Val =
  if a.packed or b.packed: sqJoinVal(a, b)
  else: newSeqVal(cloneElems(a.data & b.data))
""")

# ---- 13 ----
p.edit(F13, "bytesToVal: one assignment",
"""# A string as a `seq[byte]` value: one vkInt 0..255 per byte.
proc bytesToVal(s: string): Val =
  var items = newSeqOfCap[Val](s.len)
  for c in s: items.add(Val(kind: vkInt, vInt: ord(c)))
  newSeqVal(items)
""",
"""# A string as a `seq[byte]` value (packed, 21.8 round C2).
proc bytesToVal(s: sink string): Val =
  newPackedVal(s)
""")

p.edit(F13, "add(seq, seq) through sqAppend",
"""        let extra = sqElems(item.vSeq)      # a copy: `xs.add(xs)` must not read what it is appending to
        sqAddAll(s.vSeq, extra)
""",
"""        sqAppend(s.vSeq, item.vSeq)         # safe for `xs.add(xs)`
""")

p.edit(F13, "reversed leaves a packed source packed",
"""      var cp = sqElems(rvSrc.vSeq)
""",
"""      var cp = elemsOf(rvSrc)
""")

# ---- 14 ----
p.edit(F14, "seq[byte] literals are packed",
"""    for it in e.seqItems: xs.add(cloneFor(it, vm.evalExpr(fp, curClosure, it)))
    newSeqVal(xs)
""",
"""    for it in e.seqItems: xs.add(cloneFor(it, vm.evalExpr(fp, curClosure, it)))
    if isByteSeqType(e.typ): newByteSeqVal(xs) else: newSeqVal(xs)
""")

# ---- 15 ----
p.edit(F15, "&= keeps the packed mode",
"""    else: newSeqVal(sqElems(cur.vSeq) & sqElems(rhs.vSeq))
""",
"""    else: sqJoinVal(cur.vSeq, rhs.vSeq)
""")

# ---- tests ----
p.new_file("tests/new/n441_packed_equivalence.nash", "packed vs unpacked seq[byte]",
r'''# 21.8 round C2: a packed seq[byte] and an unpacked one (built by `map`) behave the same
let p = fromHex("0102ff00")
let u = p.map((x) => x)
echo p
echo u
echo p == u
echo u == p
echo p.len
echo p[2]
echo p[^1]
echo p[1 .. 2]
echo p[2 .. 10]
echo p[3 .. 1]
echo p & u
echo u & p
var c = p
c[0] = 200
c[1] += 100
c[2] += 1
echo c
echo p
c.add(7)
c.insert(9, 1)
echo c
echo c.pop()
c.delete(0)
echo c
c.add(c)
echo c
c &= u
echo c.len
echo c.contains(255)
echo c.find(255)
echo c.count(0)
echo p[0] in u
var total = 0
for x in p:
  total += int(x)
echo total
for i, x in p:
  if x == 255:
    echo i
echo toJson(p)
echo fromJson(toJson(p), seq[byte]) == p
echo toHex(p)
echo base64Encode(p)
echo unpackU16BE(p, 0)
var e: seq[byte]
echo e
echo e.len
e.add(65)
e.add(66)
echo fromBytes(e)
echo e == toBytes("AB")
var rows: seq[seq[byte]] = @[]
rows.add(p[0 .. 1])
rows.add(u[2 .. 3])
echo rows
''')
p.new_file("tests/new/n441_packed_equivalence.expected", "expected output",
"""@[1, 2, 255, 0]
@[1, 2, 255, 0]
true
true
4
255
0
@[2, 255]
@[255, 0]
@[]
@[1, 2, 255, 0, 1, 2, 255, 0]
@[1, 2, 255, 0, 1, 2, 255, 0]
@[200, 102, 0, 0]
@[1, 2, 255, 0]
@[200, 9, 102, 0, 0, 7]
7
@[9, 102, 0, 0]
@[9, 102, 0, 0, 9, 102, 0, 0]
12
true
10
5
true
258
2
[1,2,255,0]
true
0102ff00
AQL/AA==
258
@[]
0
AB
true
@[@[1, 2], @[255, 0]]
""")

p.new_file("tests/new/n442_packed_large.nash", "100000 bytes through a file",
r'''# 21.8 round C2: a large packed seq[byte] from `readBytes`, modified in place
var src: seq[byte] = @[]
for i in 0 ..< 100000:
  src.add(byte(i))
writeBytes("n442.bin", src)
var b = readBytes("n442.bin")
echo b.len
echo b == src
var total = 0
for x in b:
  total += int(x)
echo total
echo b[0]
echo b[255]
echo b[99999]
for i in 0 ..< b.len:
  b[i] = b[i] + 1
echo b[0]
echo b[255]
echo b[99999]
var total2 = 0
for x in b:
  total2 += int(x)
echo total2
echo b == src
echo src[255]
writeBytes("n442.bin", b)
echo readBytes("n442.bin") == b
removeFile("n442.bin")
''')
p.new_file("tests/new/n442_packed_large.expected", "expected output",
"""100000
true
12742320
0
255
159
1
0
160
12742480
false
255
true
""")

p.new_file("tests/new/n443_packed_rare_ops.nash", "sort / reversed / mitems on a packed seq",
r'''# 21.8 round C2: the rare operations on a packed seq[byte]
proc desc(a: byte, b: byte): int =
  int(b) - int(a)

let p = fromHex("0501ff0301")
var s = p
s.sort()
echo s
echo p
echo p.sorted()
s.sort(desc)
echo s
echo p.reversed()
echo p
var m = p
for x in mitems(m):
  x += 1
echo m
for i, x in mpairs(m):
  x = byte(i) + x
echo m
echo p.deduplicate()
var t = p
t.sort()
t.add(0)
echo toHex(t)
echo p.map((x) => int(x) * 2)
echo p.any((x) => x == 255)
echo p
''')
p.new_file("tests/new/n443_packed_rare_ops.expected", "expected output",
"""@[1, 1, 3, 5, 255]
@[5, 1, 255, 3, 1]
@[1, 1, 3, 5, 255]
@[255, 5, 3, 1, 1]
@[1, 3, 255, 1, 5]
@[5, 1, 255, 3, 1]
@[6, 2, 0, 4, 2]
@[6, 3, 2, 7, 6]
@[5, 1, 255, 3]
01010305ff00
@[10, 2, 510, 6, 2]
true
@[5, 1, 255, 3, 1]
""")

p.new_file("tests/new/n444_packed_generic_path.nash", "seq[byte] values from map / filter",
r'''# 21.8 round C2: a seq[byte] made by a generic path (map, filter: not packed) mixes with packed ones
let p = toBytes("hello")
let m = p.map((x) => x)
let f = p.filter((x) => x != 108)
echo m
echo f
echo m == p
echo fromBytes(m)
echo toHex(f)
writeBytes("n444.bin", f)
echo readBytes("n444.bin") == f
appendBytes("n444.bin", p[2 .. 3])
echo fromBytes(readBytes("n444.bin"))
removeFile("n444.bin")
var g = f
g.add(p[0 .. 1])
echo fromBytes(g)
g &= m
echo fromBytes(g)
var h = p
h &= f
echo fromBytes(h)
echo fromBytes(m & f)
echo unpackU16LE(m, 0)
echo base64Encode(f)
echo toJson(f)
''')
p.new_file("tests/new/n444_packed_generic_path.expected", "expected output",
"""@[104, 101, 108, 108, 111]
@[104, 101, 111]
true
hello
68656f
true
heoll
heohe
heohehello
helloheo
helloheo
25960
aGVv
[104,101,111]
""")

# ---- ARCHITECTURE.md ----
p.edit(DOC, "revision number", "**Revision 103** (2026-12-10).", "**Revision 104** (2026-12-11).")
p.edit(DOC, "history: rev 104", "memory baseline in 21.8.5; test n440.\n",
"memory baseline in 21.8.5; test n440.\n"
"rev 104 = `bin-7b-packed-bytes` (21.8 round C2, NOT yet run by the maintainer): rev 103 confirmed green by the maintainer (362 passed, "
"0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); `seq[byte]` has a packed mode "
"(`SeqRef.packed` / `buf`, 04; accessors in 05; producers in 05, 13, 14; `&=` in 15); no change of script behaviour intended; tests n441-n444.\n")
p.edit(DOC, "last verified state",
"Last verified state (rev 102, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 361 passed",
"Last verified state (rev 103, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 362 passed")
p.edit(DOC, "invariant 17",
"""17. `SeqRef.data` is touched only by the accessor blocks of 05 (21.8, round C1). New runtime code that reads `.data` of a seq directly would read nothing
   from a packed `seq[byte]` once round C2 exists. Use `sqItems` / `sqGet` / `sqBytes` for loops and windows, `sqElems` only where a `seq[Val]` is needed.
""",
"""17. `SeqRef.data` / `buf` / `packed` are touched only by the accessors and clone / slice helpers of 05 (21.8). Runtime code that reads `.data` of a seq
   directly reads nothing from a packed `seq[byte]`. Use `sqItems` / `sqGet` / `sqBytes` for loops and windows, `sqElems` (unpacks in place) only where
   a `seq[Val]` is needed. `sqGet` is a template that names its arguments more than once: pass plain variables, never `av(i)` or `evalExpr(...)`.
""")
p.edit(DOC, "test list: n441-n444",
"""  delete, `mitems`, sort / map / filter / concat, self-append, JSON, a `seq[byte]`).
""",
"""  delete, `mitems`, sort / map / filter / concat, self-append, JSON, a `seq[byte]`).
* n441-n444 (21.8 round C2, rev 104): n441 a packed and an unpacked `seq[byte]` give the same results; n442 100000 bytes written, read and
  changed in place; n443 sort / sorted / reversed / mitems / mpairs / deduplicate on a packed seq; n444 values from `map` / `filter` mixed with packed ones.
""")
p.edit(DOC, "known limitations: seq[byte] cost",
"a `seq[byte]` costs one 16-24 byte `Val` per byte (use the chunked `FileStream` for big files);",
"a `seq[byte]` is packed (1 byte per element, rev 104) when it comes from a `seq[byte]` producer (`toBytes`, `readBytes`, stream reads, "
"`fromHex`, `base64Decode`, `pack*`, a declaration without value, a literal typed `seq[byte]`) or from a slice / `&` of a packed one; "
"results of `map`, `filter`, `reversed`, typed JSON decoding and other generic paths still cost one `Val` per element, as does "
"a packed seq after `zip` / `deduplicate` (unpacked in place);")
p.edit(DOC, "21.2: representation",
"### 21.3 Complete API Summary by Round",
"""6. **Packed `seq[byte]` (21.8, rev 104):** a representation of `SeqRef`, not a type. `packed = true`: the elements are the chars of `buf`
   and `data` is empty; otherwise `data`. Every accessor of 05 takes both modes. `sqSet` / `sqAdd` / `sqInsert` / `sqAssign` unpack in place
   when a value does not fit a byte, so a wrong producer costs memory, not correctness.

### 21.3 Complete API Summary by Round""")
p.edit(DOC, "21.8.5: C2 as delivered",
"**Notes for C2.**\n",
"""**C2 as delivered (rev 104).** `SeqRef.packed` / `buf` (04). 05: both modes in every accessor, `newPackedVal`, `isByteSeqType`,
`newByteSeqVal`, `sqAppend` (replaces `sqAddAll`), `sqJoinVal` (`&=`), `defaultVal`, `elemsOf`, `cloneDeep`. 13: `bytesToVal`, `add(seq, seq)`,
`reversed`. 14: literals. 15: `&=`. 17 needed no edit. Typed JSON decoding does not create packed values (not in I4). Not verified:
whether 10 gives an empty literal `@[]` the type `seq[byte]` (if not, `var x: seq[byte] = @[]` is merely unpacked). Memory after C2:
not yet measured (same script and command as the baseline).

**Notes for C2** (written with C1, kept for reference).
""")
p.edit(DOC, "21.8.7: C1 confirmed",
"| C1 | `bin-7a-seq-accessors` | delivered (rev 103, base `988d8f5` + `bin-6c-recheck-lowered`), NOT yet run |",
"| C1 | `bin-7a-seq-accessors` | done (rev 103), confirmed green: 362 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows |")
p.edit(DOC, "21.8.7: C2 delivered",
"| C2 | `bin-7b-packed-bytes` | open (after C1) | n441 \u2026 n444 reserved |",
"| C2 | `bin-7b-packed-bytes` | delivered (rev 104), NOT yet run | n441, n442, n443, n444 |")
p.edit(DOC, "14.9 work board", "C1 delivered (rev 103), C2 open;", "C1 done (rev 103, confirmed green), C2 delivered (rev 104);")
p.edit(DOC, "decision log",
"| C1 is the safety net: if C2 fails, C1 stays and costs nothing |\n",
"| C1 is the safety net: if C2 fails, C1 stays and costs nothing |\n"
"| (rev 104, section 21.8) `sort` keeps a packed seq packed and `reversed` / `elemsOf` copy without unpacking the source; only `zip`, `deduplicate` "
"(through `sqElems`) and a write that does not fit a byte unpack in place | D8 allows unpacking for rare operations, but keeping the source packed cost a few lines | "
"A new rare operation should read through `elemsOf` / `sqItems` unless it must change the storage |\n")

p.run()
