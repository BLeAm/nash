import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-7b-packed-bytes",
          title="21.8 round C2: packed seq[byte] storage behind the SeqRef accessors (D8, I1-I5)",
          requires=["bin-7a-seq-accessors"])

# base: rev 103 = post-C1 files sent by the maintainer (C1 confirmed green: 362 passed, 0 failed, 0 skipped)

# ---------------------------------------------------------------- 04: the packed fields
p.edit("src/04_types_ast.nim", "SeqRef: packed mode fields (D8 / I1)",
"""  SeqRef = ref object
""",
"""  SeqRef = ref object
    packed: bool      # 21.8 round C2 (D8): true = the elements are the bytes of `buf` (each reads as vkInt 0..255) and `data` is empty (I1)
    buf: string       # packed storage; read and written only by the accessors of 05
""")

# ---------------------------------------------------------------- 05: accessors
p.edit("src/05_values_json.nim", "accessor contract comment",
"""The templates expand to the plain field access, so C1 changes neither behaviour nor speed.""",
"""Round C2: every accessor accepts both modes (packed = `buf`, normal = `data`), see D8 / I1-I5.""")

p.edit("src/05_values_json.nim", "helpers + sqUnpack + sqLen",
"""template sqLen(s: SeqRef): int = s.data.len
""",
"""# Packed mode (21.8 round C2, D8): a byte element is Val(kind: vkInt, vInt: 0..255, vUns: false) (I2).
func sqIsByte(x: Val): bool {.inline.} = x.kind == vkInt and not x.vUns and x.vInt >= 0 and x.vInt <= 255
func sqByteVal(c: char): Val {.inline.} = Val(kind: vkInt, vInt: ord(c))
func sqAllBytes(xs: openArray[Val]): bool =
  for x in xs:
    if not sqIsByte(x): return false
  true
func sqIsPacked(s: SeqRef): bool {.inline.} = s.packed

# Packed -> normal mode, in place (the fallback of I5); a no-op for a normal seq.
proc sqUnpack(s: SeqRef) =
  if not s.packed: return
  var d = newSeqOfCap[Val](s.buf.len)
  for c in s.buf: d.add(sqByteVal(c))
  s.data = move d
  s.buf = ""
  s.packed = false

func sqLen(s: SeqRef): int {.inline.} = (if s.packed: s.buf.len else: s.data.len)
""")

p.edit("src/05_values_json.nim", "sqGet both modes",
"""template sqGet(s: SeqRef, i: int): Val = s.data[i]
""",
"""func sqGet(s: SeqRef, i: int): Val {.inline.} = (if s.packed: sqByteVal(s.buf[i]) else: s.data[i])
""")

p.edit("src/05_values_json.nim", "sqSet both modes",
"""template sqSet(s: SeqRef, i: int, x: Val) = s.data[i] = x
""",
"""proc sqSet(s: SeqRef, i: int, x: sink Val) =
  if s.packed:
    if sqIsByte(x):
      s.buf[i] = char(x.vInt)
      return
    sqUnpack(s)
  s.data[i] = x
""")

p.edit("src/05_values_json.nim", "sqAdd both modes",
"""template sqAdd(s: SeqRef, x: Val) = s.data.add(x)
""",
"""proc sqAdd(s: SeqRef, x: sink Val) =
  if s.packed:
    if sqIsByte(x):
      s.buf.add(char(x.vInt))
      return
    sqUnpack(s)
  s.data.add(x)
""")

p.edit("src/05_values_json.nim", "sqAddAll both modes",
"""template sqAddAll(s: SeqRef, xs: seq[Val]) = s.data.add(xs)
""",
"""proc sqAddAll(s: SeqRef, xs: seq[Val]) =
  if s.packed:
    if sqAllBytes(xs):
      for x in xs: s.buf.add(char(x.vInt))
      return
    sqUnpack(s)
  s.data.add(xs)
""")

p.edit("src/05_values_json.nim", "sqPop both modes",
"""template sqPop(s: SeqRef): Val = s.data.pop()
""",
"""proc sqPop(s: SeqRef): Val =
  if s.packed:
    result = sqByteVal(s.buf[^1])
    s.buf.setLen(s.buf.len - 1)
  else:
    result = s.data.pop()
""")

p.edit("src/05_values_json.nim", "sqDelete both modes",
"""template sqDelete(s: SeqRef, i: int) = s.data.delete(i)
""",
"""proc sqDelete(s: SeqRef, i: int) =
  if s.packed:
    if i < 0 or i >= s.buf.len: raise newException(IndexDefect, "index " & $i & " not in 0 .. " & $(s.buf.len - 1))
    for k in i ..< s.buf.len - 1: s.buf[k] = s.buf[k + 1]
    s.buf.setLen(s.buf.len - 1)
  else:
    s.data.delete(i)
""")

p.edit("src/05_values_json.nim", "sqInsert both modes",
"""template sqInsert(s: SeqRef, x: Val, i: int) = s.data.insert(x, i)
""",
"""proc sqInsert(s: SeqRef, x: sink Val, i: int) =
  if s.packed:
    if sqIsByte(x):
      s.buf.insert($char(x.vInt), i)
      return
    sqUnpack(s)
  s.data.insert(x, i)
""")

p.edit("src/05_values_json.nim", "sqHas both modes (template: `==` on Val is declared later)",
"""template sqHas(s: SeqRef, x: Val): bool = x in s.data
""",
"""# `==` on vkInt compares vInt only, so the byte search ignores vUns as well.
func sqBufHas(s: SeqRef, x: Val): bool =
  if x.kind != vkInt or x.vInt < 0 or x.vInt > 255: return false
  let c = char(x.vInt)
  for b in s.buf:
    if b == c: return true
  false
template sqHas(s: SeqRef, x: Val): bool =
  let sqh = s
  if sqh.packed: sqBufHas(sqh, x) else: x in sqh.data
""")

p.edit("src/05_values_json.nim", "sqSame both modes",
"""template sqSame(a, b: SeqRef): bool = a.data == b.data
""",
"""# One side packed, the other normal: equal when every element of the normal side is the vkInt of the same byte.
func sqMixedSame(a, b: SeqRef): bool =
  let pk = (if a.packed: a else: b)
  let un = (if a.packed: b else: a)
  if pk.buf.len != un.data.len: return false
  for i in 0 ..< pk.buf.len:
    if un.data[i].kind != vkInt or un.data[i].vInt != ord(pk.buf[i]): return false
  true
template sqSame(a, b: SeqRef): bool =
  let sqa = a
  let sqb = b
  if sqa.packed and sqb.packed: sqa.buf == sqb.buf
  elif not sqa.packed and not sqb.packed: sqa.data == sqb.data
  else: sqMixedSame(sqa, sqb)
""")

p.edit("src/05_values_json.nim", "sqElems converts in place (I5); sqAssign leaves packed mode",
"""template sqElems(s: SeqRef): seq[Val] = s.data
template sqAssign(s: SeqRef, xs: seq[Val]) = s.data = xs
""",
"""template sqElems(s: SeqRef): seq[Val] =
  let sqe = s
  sqUnpack(sqe)
  sqe.data
proc sqAssign(s: SeqRef, xs: sink seq[Val]) =
  s.packed = false
  s.buf = ""
  s.data = xs
""")

p.edit("src/05_values_json.nim", "sqItems both modes (by index, length fixed at start)",
"""iterator sqItems(s: SeqRef): lent Val =
  for x in s.data: yield x
""",
"""# By value (a packed element is not stored as a Val); walks by index so an in-place conversion during the loop is harmless.
iterator sqItems(s: SeqRef): Val =
  let sqi = s
  let n = sqLen(sqi)
  var i = 0
  while i < n and i < sqLen(sqi):
    yield sqGet(sqi, i)
    inc i
""")

p.edit("src/05_values_json.nim", "newBytesVal, sqPackedClone, sqToVals, sqAppend, isByteSeqType",
"""func newSeqVal(xs: sink seq[Val]): Val {.inline.} = Val(kind: vkSeq, vSeq: SeqRef(data: xs))
""",
"""func newSeqVal(xs: sink seq[Val]): Val {.inline.} = Val(kind: vkSeq, vSeq: SeqRef(data: xs))

# A packed `seq[byte]` value (21.8 round C2, D8 / I4): the string IS the storage.
func newBytesVal(bytes: sink string): Val {.inline.} = Val(kind: vkSeq, vSeq: SeqRef(packed: true, buf: bytes))
# Copy of a packed seq (clone / value semantics): one string copy.
func sqPackedClone(s: SeqRef): Val {.inline.} = newBytesVal(s.buf)
# The elements as a fresh seq[Val], without changing the mode of `s`.
func sqToVals(s: SeqRef): seq[Val] =
  if not s.packed: return s.data
  result = newSeqOfCap[Val](s.buf.len)
  for c in s.buf: result.add(sqByteVal(c))
# `dst.add(src)` for two seqs; `src` may be `dst` itself (the source is copied first).
proc sqAppend(dst, src: SeqRef) =
  if src.packed:
    if dst.packed:
      var extra = src.buf
      dst.buf.add(extra)
    else:
      dst.data.add(sqToVals(src))
  else:
    var extra = src.data
    sqAddAll(dst, extra)
# `seq[byte]` (= seq[uint8]): the static type whose fresh values are created packed (I4).
func isByteSeqType(t: NType): bool =
  t != nil and t.kind == tkSeq and t.seqElem != nil and t.seqElem.kind == tkInt and t.seqElem.intBits == 8 and t.seqElem.isUnsigned
""")

p.edit("src/05_values_json.nim", "sqBytes: packed = one substring copy",
"""proc sqBytes(s: SeqRef, offset, n: int): string =
  result = newString(n)
""",
"""proc sqBytes(s: SeqRef, offset, n: int): string =
  if s.packed: return s.buf.substr(offset, offset + n - 1)
  result = newString(n)
""")

p.edit("src/05_values_json.nim", "cloneDeep: packed fast path",
"""  of vkSeq:
    var d = newSeqOfCap[Val](sqLen(v.vSeq))
""",
"""  of vkSeq:
    if sqIsPacked(v.vSeq): return sqPackedClone(v.vSeq)
    var d = newSeqOfCap[Val](sqLen(v.vSeq))
""")

p.edit("src/05_values_json.nim", "slice and concatenation keep packed mode",
"""proc sqSliceVal(s: SeqRef, lo, hi: int): Val = newSeqVal(cloneElems(s.data[lo .. hi]))
proc sqConcatVal(a, b: SeqRef): Val = newSeqVal(cloneElems(a.data & b.data))
""",
"""proc sqSliceVal(s: SeqRef, lo, hi: int): Val =
  if s.packed: return newBytesVal(s.buf[lo .. hi])
  newSeqVal(cloneElems(s.data[lo .. hi]))
proc sqConcatVal(a, b: SeqRef): Val =
  if a.packed and b.packed: return newBytesVal(a.buf & b.buf)
  if (a.packed and sqAllBytes(b.data)) or (b.packed and sqAllBytes(a.data)):
    var bytes = newStringOfCap(sqLen(a) + sqLen(b))
    for x in sqItems(a): bytes.add(char(x.vInt))
    for x in sqItems(b): bytes.add(char(x.vInt))
    return newBytesVal(bytes)
  newSeqVal(cloneElems(sqToVals(a) & sqToVals(b)))
""")

# ---------------------------------------------------------------- 13: producers (I4) and `add`
p.edit("src/13_vm_builtins.nim", "bytesToVal comment",
"""# A string as a `seq[byte]` value: one vkInt 0..255 per byte.""",
"""# A string as a packed `seq[byte]` value (21.8 round C2, D8 / I4): the string becomes the storage, no loop.""")

p.edit("src/13_vm_builtins.nim", "bytesToVal is a single assignment",
"""proc bytesToVal(s: string): Val =
  var items = newSeqOfCap[Val](s.len)
  for c in s: items.add(Val(kind: vkInt, vInt: ord(c)))
  newSeqVal(items)
""",
"""proc bytesToVal(s: sink string): Val = newBytesVal(s)
""")

p.edit("src/13_vm_builtins.nim", "add(seq, seq): no in-place unpack of the source",
"""let extra = sqElems(item.vSeq)""",
"""let extra = item.vSeq""")

p.edit("src/13_vm_builtins.nim", "add(seq, seq) through sqAppend",
"""sqAddAll(s.vSeq, extra)""",
"""sqAppend(s.vSeq, extra)""")

# ---------------------------------------------------------------- 14: default value of seq[byte] (I4)
p.edit("src/14_vm_eval.nim", "defaultVal: seq[byte] starts packed",
"""of tkSeq: newSeqVal(@[])""",
"""of tkSeq: (if isByteSeqType(t): newBytesVal("") else: newSeqVal(@[]))""")

# ---------------------------------------------------------------- tests n441-n444
p.new_file("tests/new/n441_packed_equivalence.nash", "packed / unpacked equivalence", """# 21.8 round C2: a packed seq[byte] (toBytes) and a normal one (map) with the same data behave the same.
let p = toBytes("abc")
let u = p.map((x) => x)
echo p == u
echo u == p
echo p
echo u
echo p[1]
echo u[1]
echo p[^1]
echo p[0 .. 1]
echo u[0 .. 1]
echo p & u
echo u & p
echo p.len
echo toJson(p)
echo toJson(u)
echo $p == $u
var a = p
var b = u
a.add(byte(100))
b.add(byte(100))
echo a == b
echo a
var s = 0
for x in a: s += int(x)
echo s
echo fromBytes(a)
echo p
echo byte(98) in p
""")
p.new_file("tests/new/n441_packed_equivalence.expected", "expected", """true
true
@[97, 98, 99]
@[97, 98, 99]
98
98
99
@[97, 98]
@[97, 98]
@[97, 98, 99, 97, 98, 99]
@[97, 98, 99, 97, 98, 99]
3
[97,98,99]
[97,98,99]
true
true
@[97, 98, 99, 100]
394
abcd
@[97, 98, 99]
true
""")

p.new_file("tests/new/n442_packed_big.nash", "100000-byte seq from readBytes, modified in place", """# 21.8 round C2: a big seq[byte] from readBytes, changed in place, stays correct.
var txt = ""
for i in 0 ..< 10000: txt.add("abcdefghij")
writeBytes("/tmp/nash_n442.bin", toBytes(txt))
var b = readBytes("/tmp/nash_n442.bin")
echo b.len
for i in 0 ..< b.len:
  if i mod 1000 == 0: b[i] = byte(0)
b[99999] = byte(255)
b.add(byte(7))
var total = 0
for x in b: total += int(x)
echo b.len
echo total
echo b[0]
echo b[1]
echo b[999]
echo b[1000]
echo b[99999]
echo b[100000]
echo fromBytes(b[1 .. 3])
""")
p.new_file("tests/new/n442_packed_big.expected", "expected", """100000
100001
10140456
0
98
106
0
255
7
bcd
""")

p.new_file("tests/new/n443_packed_fallback.nash", "fallback operations on a packed seq", """# 21.8 round C2: sort, reversed and mitems convert a packed seq in place (I5) and give the same results.
var p = toBytes("dcab")
echo reversed(p)
echo p
p.sort()
echo p
for x in mitems(p): x = byte(int(x) + 1)
echo p
echo fromBytes(p)
echo p == toBytes("bcde")
p.add(byte(1))
echo p.len
echo sorted(toBytes("cab"))
""")
p.new_file("tests/new/n443_packed_fallback.expected", "expected", """@[98, 97, 99, 100]
@[100, 99, 97, 98]
@[97, 98, 99, 100]
@[98, 99, 100, 101]
bcde
true
5
@[97, 98, 99]
""")

p.new_file("tests/new/n444_generic_unflagged.nash", "seq[byte] from generic paths (not packed)", """# 21.8 round C2: map / filter build a normal seq[byte] (no flag, I3); it behaves the same as a packed one.
let p = toBytes("hello")
let m = p.map((x) => x)
let f = p.filter((x) => x != byte(108))
echo m == p
echo f
echo fromBytes(f)
echo f & p
var g = f
g[0] = byte(72)
echo fromBytes(g)
echo fromBytes(f)
echo toJson(f)
echo f.len
""")
p.new_file("tests/new/n444_generic_unflagged.expected", "expected", """true
@[104, 101, 111]
heo
@[104, 101, 111, 104, 101, 108, 108, 111]
Heo
heo
[104,101,111]
3
""")

p.run()