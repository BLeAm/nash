#!/usr/bin/env python3
"""
Round C2 of section 21.8: `bin-7b-packed-bytes` (packed `seq[byte]`, D8).
Run from the repository root:  python3 tools/patch_bin7b_packed_bytes.py --dry-run   then without the flag.
Base: commit 988d8f5 (branch dev-byte_uint8) + `bin-6c-recheck-lowered` + `bin-7a-seq-accessors` (C1, rev 103, confirmed green: 362 passed).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-7b-packed-bytes",
          title="packed seq[byte] storage (21.8 round C2): SeqRef packed mode, producers, accessors as procs, sqEach, tests n441-n444, docs rev 104",
          requires=["bin-7a-seq-accessors"])

p.edit('src/04_types_ast.nim', 'SeqRef gets the packed mode fields',
r'''  SeqRef = ref object
    data: seq[Val]    # INVARIANT: read and written only by the accessors of 05 (`sq*`, `newSeqVal`; 21.8, round C1)
    shared: bool
''',
r'''  SeqRef = ref object
    data: seq[Val]    # unpacked mode. INVARIANT: `data`, `buf` and `isPacked` are read and written only by the accessors of 05 (`sq*`, `newSeqVal`, `newBytesVal`; 21.8, rounds C1 / C2)
    buf: string       # packed mode (`isPacked`): the elements of a `seq[byte]`, one char each; `data` is then empty (21.8, D8 invariants I1-I2)
    isPacked: bool
    shared: bool
''')

p.edit('src/05_values_json.nim', 'accessor block: packed mode behind the sq* names',
r'''# ---- seq storage accessors (21.8, round C1) ----
# CONTRACT(05->13,14,15,17): `SeqRef.data` is touched only here and in `sqSliceVal` / `sqConcatVal` below; round C2 puts the packed byte mode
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
''',
r'''# ---- seq storage accessors (21.8, rounds C1 and C2) ----
# CONTRACT(05->13,14,15,17): `SeqRef.data`, `SeqRef.buf` and `SeqRef.isPacked` are touched only in this block and in `sqSliceVal` / `sqConcatNew`
# below. A SeqRef is in one of two modes (D8): unpacked (`data` holds the elements) or packed (`isPacked`: the elements are the bytes of `buf`,
# each 0..255, and `data` is empty). The mode is an optimisation only: every accessor accepts both, and a packed seq that is given a value that
# is not a byte is converted to the unpacked mode in place (`sqUnpack`), never stored wrongly. Only producers that know the static type
# `seq[byte]` create packed values (`newBytesVal`).
func `==`(a, b: Val): bool

func byteVal(c: char): Val {.inline.} = Val(kind: vkInt, vInt: ord(c))
func isByteInt(x: Val): bool {.inline.} = x.kind == vkInt and x.vInt >= 0 and x.vInt <= 255

# `seq[byte]` (the only packed element type). `byte` is `uint8`: `tkInt`, 8 bits, unsigned.
func isBytesSeqType(t: NType): bool =
  not t.isNil and t.kind == tkSeq and not t.seqElem.isNil and t.seqElem.kind == tkInt and t.seqElem.isUnsigned and t.seqElem.intBits == 8

func newSeqVal(xs: sink seq[Val]): Val {.inline.} = Val(kind: vkSeq, vSeq: SeqRef(data: xs))
# A packed `seq[byte]` value that owns the bytes of `s` (a single allocation; the producers of D8 / I4 call this).
func newBytesVal(s: sink string): Val {.inline.} = Val(kind: vkSeq, vSeq: SeqRef(isPacked: true, buf: s))
func sqIsPacked(s: SeqRef): bool {.inline.} = s.isPacked

proc sqLen(s: SeqRef): int {.inline.} = (if s.isPacked: s.buf.len else: s.data.len)

proc sqGet(s: SeqRef, i: int): Val {.inline.} =
  if s.isPacked: byteVal(s.buf[i]) else: s.data[i]

# packed -> unpacked, in place (a SeqRef is a shared reference, so every holder sees the same mode).
proc sqUnpack(s: SeqRef) =
  if not s.isPacked: return
  var xs = newSeq[Val](s.buf.len)
  for i in 0 ..< xs.len: xs[i] = byteVal(s.buf[i])
  s.data = xs
  s.buf = ""
  s.isPacked = false

# True when every element is an integer 0..255, i.e. the values can live in a packed buffer.
proc sqPackable(xs: openArray[Val]): bool =
  for x in xs:
    if not isByteInt(x): return false
  true

# A packed `seq[byte]` value from elements that are all bytes (`sqPackable` is true).
proc newBytesFromVals(xs: openArray[Val]): Val =
  var b = newString(xs.len)
  for i in 0 ..< xs.len: b[i] = char(xs[i].vInt)
  newBytesVal(b)

proc sqSet(s: SeqRef, i: int, x: Val) =
  if s.isPacked:
    if isByteInt(x):
      s.buf[i] = char(x.vInt)
      return
    sqUnpack(s)
  s.data[i] = x

proc sqAdd(s: SeqRef, x: Val) =
  if s.isPacked:
    if isByteInt(x):
      s.buf.add(char(x.vInt))
      return
    sqUnpack(s)
  s.data.add(x)

proc sqPop(s: SeqRef): Val =
  if s.isPacked:
    result = byteVal(s.buf[s.buf.len - 1])
    s.buf.setLen(s.buf.len - 1)
  else:
    result = s.data.pop()

proc sqDelete(s: SeqRef, i: int) =
  if s.isPacked:
    let n = s.buf.len
    if n - i - 1 > 0: moveMem(addr s.buf[i], addr s.buf[i + 1], n - i - 1)
    s.buf.setLen(n - 1)
  else:
    s.data.delete(i)

proc sqInsert(s: SeqRef, x: Val, i: int) =
  if s.isPacked:
    if isByteInt(x):
      let n = s.buf.len
      s.buf.setLen(n + 1)
      if n - i > 0: moveMem(addr s.buf[i + 1], addr s.buf[i], n - i)
      s.buf[i] = char(x.vInt)
      return
    sqUnpack(s)
  s.data.insert(x, i)

proc sqHas(s: SeqRef, x: Val): bool =
  if s.isPacked: isByteInt(x) and s.buf.find(char(x.vInt)) >= 0
  else: x in s.data

# Element-wise equality; either side may be packed.
proc sqSame(a, b: SeqRef): bool =
  if a.isPacked and b.isPacked: return a.buf == b.buf
  if not a.isPacked and not b.isPacked: return a.data == b.data
  let p = (if a.isPacked: a else: b)          # the packed side
  let u = (if a.isPacked: b else: a)          # the unpacked side
  if p.buf.len != u.data.len: return false
  for i in 0 ..< p.buf.len:
    if not (u.data[i].kind == vkInt and u.data[i].vInt == ord(p.buf[i])): return false
  true

# `s.add(o)` for two seqs of one type (also `xs.add(xs)`): the elements of `o` are copied first, so a self-append never reads what it appends to.
proc sqAppend(s, o: SeqRef) =
  if s.isPacked:
    if o.isPacked:
      if s == o:
        let n = s.buf.len
        s.buf.setLen(2 * n)
        for i in 0 ..< n: s.buf[n + i] = s.buf[i]
      else:
        s.buf.add(o.buf)
      return
    if sqPackable(o.data):
      for x in o.data: s.buf.add(char(x.vInt))
      return
    sqUnpack(s)
  if o.isPacked:
    for c in o.buf: s.data.add(byteVal(c))        # `o` is not `s`: `s` is unpacked here
  elif s == o:
    let extra = o.data[0 ..< o.data.len]          # a copy: `add` must not read the storage it grows
    s.data.add(extra)
  else:
    s.data.add(o.data)

# A fresh `seq[Val]` with the elements of `s` (a copy in both modes). Read-only users that need a seq use this: it never changes the mode.
proc sqCopyElems(s: SeqRef): seq[Val] =
  if s.isPacked:
    result = newSeq[Val](s.buf.len)
    for i in 0 ..< result.len: result[i] = byteVal(s.buf[i])
  else:
    result = s.data

# The elements of `s` as a seq[Val] WITHOUT a copy. A packed seq is converted in place first (D8, I5: the fallback), so only use this where the
# seq cannot be a `seq[byte]` (seq[string] arguments) or where the conversion is acceptable; prefer `sqCopyElems` / `sqEach` / `sqGet`.
proc sqElems(s: SeqRef): lent seq[Val] {.inline.} =
  if s.isPacked: sqUnpack(s)
  result = s.data

# Replaces all elements (sort in place): a packed seq stays packed when the new elements are bytes.
proc sqAssign(s: SeqRef, xs: seq[Val]) =
  if s.isPacked:
    if sqPackable(xs):
      var b = newString(xs.len)
      for i in 0 ..< xs.len: b[i] = char(xs[i].vInt)
      s.buf = b
      return
    s.isPacked = false
    s.buf = ""
  s.data = xs

# `for x in <seq>` without a copy of the storage: `x` is the element (unpacked: a borrowed element; packed: a fresh int Val per byte).
# NOTE(design): a template with two loops, not an iterator, because an iterator yielding `lent Val` cannot yield the temporary Val of a packed
# byte, and one yielding `Val` copies every string element of an unpacked seq (about 10 times slower). The body is expanded twice.
template sqEach(s: SeqRef, x: untyped, body: untyped) =
  let sr = s
  if sr.isPacked:
    for c in sr.buf:
      let x = byteVal(c)
      body
  else:
    for x in sr.data:
      body

# `n` elements from `offset` of a byte seq as a string; the caller checks the bounds.
proc sqBytes(s: SeqRef, offset, n: int): string =
  if s.isPacked:
    if offset == 0 and n == s.buf.len: return s.buf
    result = newString(n)
    if n > 0: copyMem(addr result[0], addr s.buf[offset], n)
  else:
    result = newString(n)
    for i in 0 ..< n: result[i] = char(s.data[offset + i].vInt and 0xFF)
''')

p.edit('src/05_values_json.nim', 'defaultVal: seq[byte] starts packed',
r'''  of tkSeq: newSeqVal(@[])
''',
r'''  of tkSeq: (if isBytesSeqType(t): newBytesVal("") else: newSeqVal(@[]))
''')

p.edit('src/05_values_json.nim', 'elemsOf: a copy, the mode is not changed',
r'''    result = sqElems(v.vSeq)

proc newSetVal''',
r'''    result = sqCopyElems(v.vSeq)

proc newSetVal''')

p.edit('src/05_values_json.nim', 'cloneDeep keeps a packed seq packed',
r'''  of vkSeq:
    var d = newSeqOfCap[Val](sqLen(v.vSeq))
    for x in sqItems(v.vSeq): d.add(cloneValueSemantics(x))
    newSeqVal(d)
''',
r'''  of vkSeq:
    if sqIsPacked(v.vSeq): return newBytesVal(sqBytes(v.vSeq, 0, sqLen(v.vSeq)))
    var d = newSeqOfCap[Val](sqLen(v.vSeq))
    sqEach(v.vSeq, x): d.add(cloneValueSemantics(x))
    newSeqVal(d)
''')

p.edit('src/05_values_json.nim', 'slice / concat know the packed mode',
r'''# Slice and concatenation of seq values: new storage, nested containers cloned (value semantics).
proc sqSliceVal(s: SeqRef, lo, hi: int): Val = newSeqVal(cloneElems(s.data[lo .. hi]))
proc sqConcatVal(a, b: SeqRef): Val = newSeqVal(cloneElems(a.data & b.data))
''',
r'''# Slice and concatenation of seq values: new storage, nested containers cloned (value semantics). A packed seq stays packed.
proc sqSliceVal(s: SeqRef, lo, hi: int): Val =
  if s.isPacked: newBytesVal(s.buf[lo .. hi])
  else: newSeqVal(cloneElems(s.data[lo .. hi]))

# `clone`: nested containers are cloned (`&`, `concat`); without it the elements are shared (`&=`, unchanged since before C2). The result is packed
# when both sides are, or when one side is and every element of the result is a byte.
proc sqConcatNew(a, b: SeqRef, clone: bool): Val =
  if a.isPacked and b.isPacked: return newBytesVal(a.buf & b.buf)
  var xs: seq[Val]
  if not a.isPacked and not b.isPacked: xs = a.data & b.data
  else: xs = sqCopyElems(a) & sqCopyElems(b)
  if clone: xs = cloneElems(xs)
  if (a.isPacked or b.isPacked) and sqPackable(xs): return newBytesFromVals(xs)
  newSeqVal(xs)

proc sqConcatVal(a, b: SeqRef): Val = sqConcatNew(a, b, true)
proc sqConcatRaw(a, b: SeqRef): Val = sqConcatNew(a, b, false)
''')

p.edit('src/05_values_json.nim', 'sqItems -> sqEach: for x in sqItems(v.vSeq): parts.add(valToStr(x, tr',
r'''    for x in sqItems(v.vSeq): parts.add(valToStr(x, true))''',
r'''    sqEach(v.vSeq, x): parts.add(valToStr(x, true))''')

p.edit('src/05_values_json.nim', 'sqItems -> sqEach: for item in sqItems(v.vSeq): result.add(valToJsonN',
r'''    for item in sqItems(v.vSeq): result.add(valToJsonNode(item))''',
r'''    sqEach(v.vSeq, item): result.add(valToJsonNode(item))''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(v.vSeq):',
r'''    for x in sqItems(v.vSeq):''',
r'''    sqEach(v.vSeq, x):''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(av(0).vSeq): argv.add(x.vStr)',
r'''        for x in sqItems(av(0).vSeq): argv.add(x.vStr)''',
r'''        sqEach(av(0).vSeq, x): argv.add(x.vStr)''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(av(1).vSeq): valueOpts.add(x.vStr',
r'''        for x in sqItems(av(1).vSeq): valueOpts.add(x.vStr)''',
r'''        sqEach(av(1).vSeq, x): valueOpts.add(x.vStr)''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(av(1).vSeq): pargs.add(x.vStr)',
r'''        for x in sqItems(av(1).vSeq): pargs.add(x.vStr)''',
r'''        sqEach(av(1).vSeq, x): pargs.add(x.vStr)''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(ws.vSeq):',
r'''        for x in sqItems(ws.vSeq):''',
r'''        sqEach(ws.vSeq, x):''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(a.vSeq):',
r'''      var i = 0
      for x in sqItems(a.vSeq):''',
r'''      var i = 0
      sqEach(a.vSeq, x):''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(a.vSeq):',
r'''      var c = 0
      for x in sqItems(a.vSeq):''',
r'''      var c = 0
      sqEach(a.vSeq, x):''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(msrc.vSeq): res.add(vm.callProcVa',
r'''      for x in sqItems(msrc.vSeq): res.add(vm.callProcVals(fn, @[x]))''',
r'''      sqEach(msrc.vSeq, x): res.add(vm.callProcVals(fn, @[x]))''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(fsrc.vSeq):',
r'''      for x in sqItems(fsrc.vSeq):''',
r'''      sqEach(fsrc.vSeq, x):''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(av(0).vSeq): setTab[cloneValueSem',
r'''      for x in sqItems(av(0).vSeq): setTab[cloneValueSemantics(x)] = Val(kind: vkBool, vBool: true)''',
r'''      sqEach(av(0).vSeq, x): setTab[cloneValueSemantics(x)] = Val(kind: vkBool, vBool: true)''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(t.vSeq):',
r'''        var i = 0
        for ch in t.vStr:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: i)), ("", Val(kind: vkStr, vStr: $ch))])))
          inc i
      else:
        var i = 0
        for x in sqItems(t.vSeq):''',
r'''        var i = 0
        for ch in t.vStr:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: i)), ("", Val(kind: vkStr, vStr: $ch))])))
          inc i
      else:
        var i = 0
        sqEach(t.vSeq, x):''')

p.edit('src/13_vm_builtins.nim', 'sqItems -> sqEach: for x in sqItems(t.vSeq):',
r'''        var i = start
        for ch in t.vStr:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: i)), ("", Val(kind: vkStr, vStr: $ch))])))
          inc i
      else:
        var i = 0
        for x in sqItems(t.vSeq):''',
r'''        var i = start
        for ch in t.vStr:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: i)), ("", Val(kind: vkStr, vStr: $ch))])))
          inc i
      else:
        var i = 0
        sqEach(t.vSeq, x):''')

p.edit('src/17_repl_highlight.nim', 'sqItems -> sqEach: for it in sqItems(v.vSeq):',
r'''    for it in sqItems(v.vSeq):''',
r'''    sqEach(v.vSeq, it):''')

p.edit('src/13_vm_builtins.nim', 'bytesToVal is a single assignment',
r'''# A string as a `seq[byte]` value: one vkInt 0..255 per byte.
proc bytesToVal(s: string): Val =
  var items = newSeqOfCap[Val](s.len)
  for c in s: items.add(Val(kind: vkInt, vInt: ord(c)))
  newSeqVal(items)
''',
r'''# A string as a `seq[byte]` value: a packed seq (one byte per element, 21.8 round C2).
proc bytesToVal(s: string): Val = newBytesVal(s)
''')

p.edit('src/13_vm_builtins.nim', 'add(seq, seq) appends through sqAppend',
r'''        let extra = sqElems(item.vSeq)      # a copy: `xs.add(xs)` must not read what it is appending to
        sqAddAll(s.vSeq, extra)
''',
r'''        sqAppend(s.vSeq, item.vSeq)         # copies first when both are the same seq: `xs.add(xs)`
''')

p.edit('src/13_vm_builtins.nim', 'deduplicate does not change the mode',
r'''cloneElems(sqElems(av(0).vSeq).deduplicate())''',
r'''cloneElems(sqCopyElems(av(0).vSeq).deduplicate())''')

p.edit('src/13_vm_builtins.nim', 'reversed does not change the mode',
r'''      var cp = sqElems(rvSrc.vSeq)
''',
r'''      var cp = sqCopyElems(rvSrc.vSeq)
''')

p.edit('src/13_vm_builtins.nim', 'zip does not change the mode',
r'''      let a = sqElems(av(0).vSeq); let b = sqElems(av(1).vSeq)
''',
r'''      let a = sqCopyElems(av(0).vSeq); let b = sqCopyElems(av(1).vSeq)
''')

p.edit('src/14_vm_eval.nim', 'a seq literal of type seq[byte] is packed',
r'''    for it in e.seqItems: xs.add(cloneFor(it, vm.evalExpr(fp, curClosure, it)))
    newSeqVal(xs)
''',
r'''    for it in e.seqItems: xs.add(cloneFor(it, vm.evalExpr(fp, curClosure, it)))
    if isBytesSeqType(e.typ) and sqPackable(xs): newBytesFromVals(xs)
    else: newSeqVal(xs)
''')

p.edit('src/15_vm_exec.nim', '&= on seqs through sqConcatRaw',
r'''    else: newSeqVal(sqElems(cur.vSeq) & sqElems(rhs.vSeq))
''',
r'''    else: sqConcatRaw(cur.vSeq, rhs.vSeq)
''')

p.edit("ARCHITECTURE.md", 'revision number',
r'''**Revision 103** (2026-12-10).''',
r'''**Revision 104** (2026-12-11).''')

p.edit("ARCHITECTURE.md", 'history entry rev 104',
r'''memory baseline in 21.8.5; test n440.
''',
r'''memory baseline in 21.8.5; test n440.
rev 104 = `bin-7b-packed-bytes` (21.8 round C2, NOT yet run by the maintainer): rev 103 (C1) confirmed green by the maintainer (362 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); `SeqRef` gets a packed mode (`isPacked`, `buf: string`; D8, invariants I1-I5): `seq[byte]` values made by `bytesToVal` (so `toBytes`, `readBytes`, `readStreamBytes`, `readStreamAllBytes`, `fromHex`, `base64Decode`, `pack*`), by `defaultVal` and by a `seq[byte]` literal keep one byte per element; every other producer (`map`, `filter`, typed JSON, ...) still builds an ordinary seq and is only slower, never different; the `sq*` accessors of C1 are procs now (not templates), `sqItems` is replaced by the template `sqEach`, new `sqCopyElems`, `sqAppend`, `sqUnpack`, `sqPackable`, `sqIsPacked`, `newBytesVal`, `newBytesFromVals`, `isBytesSeqType`, `sqConcatRaw` (05); `valToBytes` copies the buffer; tests n441-n444 (expected 366 = 362 + 4); the memory result is measured by the maintainer (`mem_after.txt`, 21.8.5).
''')

p.edit("ARCHITECTURE.md", 'Last verified state',
r'''Last verified state (rev 102, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 361 passed,''',
r'''Last verified state (rev 103, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 362 passed,''')

p.edit("ARCHITECTURE.md", 'section 5 SeqRef sentence',
r'''The elements of a `SeqRef` are reached only through the accessors of 05 (`sqLen`, `sqGet`, `sqSet`, `sqItems`, `sqElems`, ...); build a seq value with
  `newSeqVal(items)`, never with `SeqRef(data: ...)` (section 10, item 17).''',
r'''The elements of a `SeqRef` are reached only through the accessors of 05 (`sqLen`, `sqGet`, `sqSet`, `sqEach`, `sqCopyElems`, ...); build a seq value with
  `newSeqVal(items)` (or `newBytesVal(s)` for a `seq[byte]`), never with `SeqRef(data: ...)` (section 10, item 17). A `seq[byte]` may be PACKED (`isPacked`: the bytes
  live in `SeqRef.buf`, `data` is empty); it is a representation, not a type (21.8, D8).''')

p.edit("ARCHITECTURE.md", 'section 10 item 17',
r'''17. `SeqRef.data` is touched only by the accessor blocks of 05 (21.8, round C1). New runtime code that reads `.data` of a seq directly would read nothing
   from a packed `seq[byte]` once round C2 exists. Use `sqItems` / `sqGet` / `sqBytes` for loops and windows, `sqElems` only where a `seq[Val]` is needed.''',
r'''17. `SeqRef.data`, `.buf` and `.isPacked` are touched only by the accessor blocks of 05 (21.8, rounds C1 and C2). New runtime code that reads `.data` of a seq directly
   reads nothing from a packed `seq[byte]`. Use `sqEach` (loops), `sqGet` / `sqLen`, `sqBytes` (windows) and `sqCopyElems` (a fresh `seq[Val]`); `sqElems` (no copy) converts a
   packed seq to the ordinary mode in place, so use it only where the seq cannot be a `seq[byte]` (a `seq[string]` argument). A new producer that knows the static type
   `seq[byte]` may call `newBytesVal`; one that does not simply builds an ordinary seq (correct, only slower, I3). Every element written into a packed seq is checked to be
   0..255 (`sqSet`, `sqAdd`, `sqInsert`, `sqAppend`); anything else converts the seq to the ordinary mode.''')

p.edit("ARCHITECTURE.md", 'test index n441-n444',
r'''* n440 (21.8 round C1, rev 103):''',
r'''* n441-n444 (21.8 round C2, rev 104; expected output written by hand, nothing could be run): n441 a packed (`toBytes`) and an unpacked (`filter`) `seq[byte]` with the same data: `==`, index, slice, `&`, `contains`, `find`, `count`, `add`, `for`, `echo`, a `seq[byte]` literal; n442 100000 bytes built with `add`, written and read back with `writeBytes` / `readBytes` (`n442.tmp`, removed), changed in place, slice of the tail; n443 `sort`, `reversed`, `mitems`, `add(seq, seq)` on a packed seq; n444 a `seq[byte]` from `map` / `filter` compared with, concatenated to and copied like a packed one.
* n440 (21.8 round C1, rev 103):''')

p.edit("ARCHITECTURE.md", 'work board 14.9',
r'''A done (rev 98, confirmed green); B done (rev 100, confirmed green); C1 delivered (rev 103), C2 open; state per round: 21.8.7 |''',
r'''A done (rev 98, confirmed green); B done (rev 100, confirmed green); C1 done (rev 103, confirmed green); C2 delivered (rev 104), NOT yet run; state per round: 21.8.7 |''')

p.edit("ARCHITECTURE.md", 'known limitations bullet',
r'''a `seq[byte]` costs one 16-24 byte `Val` per byte (use the chunked `FileStream` for big files);''',
r'''a `seq[byte]` made by `toBytes` / `readBytes` / `readStreamBytes` / `readStreamAllBytes` / `fromHex` / `base64Decode` / `pack*`, a `seq[byte]` literal or a `var x: seq[byte]` is packed since rev 104 (one byte per element); one made by another path (`map`, `filter`, `sorted`, `reversed`, `deduplicate`, `zip`, typed JSON, a slice of a non-packed seq) is an ordinary seq of about 24 bytes per element, which is correct and only larger (use the chunked `FileStream` for very big files);''')

p.edit("ARCHITECTURE.md", 'decision log rows',
r'''| (rev 98, section 21.8) Typed JSON: an integer outside the range of its target type''',
r'''| (rev 104, section 21.8) `sqItems` (an iterator) is replaced by the template `sqEach(seq, x): body` | an iterator that yields `lent Val` cannot yield the temporary `Val` of a packed byte (compile error: the local escapes its frame); one that yields `Val` copies every string element of an unpacked seq (measured on Nim 2.4.3: 0.26 s against 0.027 s for 20 passes over 1000000 strings) | The body is expanded twice (once per mode), so keep bodies short; `break`, `continue` and `return` work as in a `for` |
| (rev 104, section 21.8) Read-only builtins that need a `seq[Val]` (`elemsOf`, `reversed`, `zip`, `deduplicate`) call `sqCopyElems`, which never changes the mode; only `sqElems` converts a packed seq in place (D8 I5 fallback) and it is used only for `seq[string]` arguments | `foldl`, `any`, `all`, `sort` of a 10 MB buffer would otherwise turn it into 240 MB for good; `sort` writes back with `sqAssign`, which packs again when every value is a byte | `sqCopyElems` of a packed seq still allocates the expanded `seq[Val]` for the duration of the call |
| (rev 98, section 21.8) Typed JSON: an integer outside the range of its target type''')

p.edit("ARCHITECTURE.md", 'section 21.2 item 6 (insert)',
r'''
### 21.3 Complete API Summary by Round''',
r'''
6. **Packed `seq[byte]` (21.8 round C2, rev 104):** a `SeqRef` is in one of two modes: ordinary (`data: seq[Val]`) or packed (`isPacked`, the elements are the chars of `buf`, `data` is empty). The mode is a representation, not a type: `Val`, `ValKind` and the checker do not know it, every reader accepts both modes, and a packed seq that is given a value that is not 0..255 is converted to the ordinary mode in place (`sqUnpack`). Packed values are created only by code that knows the static type `seq[byte]` (`newBytesVal` from `bytesToVal`, `defaultVal`, the `ekSeqLit` branch of `evalExpr`, and `sqSliceVal` / `sqConcatNew` / `cloneDeep` / `sqAssign` which keep a packed source packed). `Val ==` compares a packed seq with an ordinary one element by element.

### 21.3 Complete API Summary by Round''')

p.edit("ARCHITECTURE.md", 'finding 12 status',
r'''NOT measured: C1 prints `sizeof(Val)` first | VERIFIED by reading, size not measured | C |''',
r'''NOT measured: C1 prints `sizeof(Val)` first | VERIFIED by reading, size not measured; fixed by C2 for the producers of I4 (rev 104, memory to be measured) | C |''')

p.edit("ARCHITECTURE.md", 'C2 as delivered block',
r'''* `bytesToVal` (13) is still the one-`Val`-per-byte producer.
''',
r'''* `bytesToVal` (13) is still the one-`Val`-per-byte producer.

**C2 as delivered (rev 104).** The accessor block of 05 now holds procs (not templates): `sqLen`, `sqGet`, `sqSet`, `sqAdd`, `sqPop`, `sqDelete`, `sqInsert`, `sqHas`, `sqSame`, `sqAppend` (replaces `sqAddAll`), `sqCopyElems`, `sqElems` (returns `lent seq[Val]`, converts a packed seq in place), `sqAssign`, `sqBytes`, `sqUnpack`, `sqPackable`, `sqIsPacked`; the template `sqEach` (replaces the iterator `sqItems`); `newSeqVal`, `newBytesVal`, `newBytesFromVals`, `byteVal`, `isByteInt`, `isBytesSeqType`; a forward declaration of `==` on `Val` (the seq procs compare `seq[Val]`). After `cloneElems`: `sqSliceVal`, `sqConcatNew` (`clone` true for `sqConcatVal`, false for `sqConcatRaw`, which keeps the old `&=` behaviour of sharing nested elements). `SeqRef` (04) gets `buf: string` and `isPacked: bool` (D1: fields only; about 24 bytes more per `SeqRef`, which matters only for programs with millions of tiny seqs). Producers that make a packed seq: `bytesToVal` (13: `toBytes`, `readBytes`, `readStreamBytes`, `readStreamAllBytes`, `fromHex`, `base64Decode`, `pack*`), `defaultVal` for `seq[byte]` (05), `ekSeqLit` with `isBytesSeqType(e.typ)` and byte elements (14). Operations that keep the mode: index read and write, `add`, `insert`, `pop`, `delete`, `add(seq, seq)`, `&`, `&=`, slice, `cloneDeep` / value copies, `sort` (through `sqAssign`), `in`, `==`, `for`, printing, JSON output, `valToBytes` / `binWindow` (a buffer copy). Everything else (`map`, `filter`, `sorted`, `reversed`, `deduplicate`, `zip`, typed JSON, `..` ranges) builds an ordinary seq (I3).
* **What was verified (without the whole code base).** The real text of the accessor block and of `sqSliceVal` / `sqConcatNew` was compiled on Nim 2.4.3 in a harness with stub `Val` / `SeqRef` / `NType` types and run against a `seq[int]` model: 3000 random sequences, 75000 operations (add / insert / delete / pop / set with bytes and non-bytes, `in`, append of packed / ordinary / the seq itself, slice, `&` in every mode combination, sort through `sqCopyElems` + `sqAssign`, `sqElems`, mixed equality, `sqBytes` windows, `sqEach`), in debug, in `-d:danger` and under AddressSanitizer: no difference. The edits to 13, 14, 15 and 17 and the four tests were NOT compiled or run: nothing of 04 / 05 / 13 / 14 / 15 / 17 was built together.
* **Memory measurement (maintainer).** Repeat the baseline command of C1 on the new build and save it as `mem_after.txt`; the expected maximum RSS is about 10 MB for the data plus the interpreter baseline plus one transient copy while the file is read (`readFile`-style string, then `newBytesVal` moves it).
* **Not done in C2 (left for the maintainer's decision).** The manual (22) was not sent: if it says that a `seq[byte]` costs 24 bytes per element, change it as in the known-limitations bullet (15); `interfaces.txt` needs regeneration (the C1 templates became procs, new procs were added).
''')

p.edit("ARCHITECTURE.md", 'status board C1 and C2',
r'''| C1 | `bin-7a-seq-accessors` | delivered (rev 103, base `988d8f5` + `bin-6c-recheck-lowered`), NOT yet run | n440 | 21.8.5 (notes and baseline); rev 102 confirmed green first: 361 passed, 0 failed, 0 skipped |
| C2 | `bin-7b-packed-bytes` | open (after C1) | n441 … n444 reserved | 21.8.5; invariants I1-I5 (D8) |''',
r'''| C1 | `bin-7a-seq-accessors` | done (rev 103, base `988d8f5` + `bin-6c-recheck-lowered`), confirmed green: 362 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows | n440 | 21.8.5 (notes and baseline) |
| C2 | `bin-7b-packed-bytes` | delivered (rev 104, base `988d8f5` + C1), NOT yet run (expected 366 passed) | n441, n442, n443, n444 | 21.8.5 ("C2 as delivered"); invariants I1-I5 (D8); memory result pending (`mem_after.txt`) |''')

p.new_file("tests/new/n441_packed_equiv.expected", "21.8 C2 test",
r'''true
5
5
66
66
@[66, 67, 68]
@[66, 67, 68]
@[65, 66, 67, 68, 69, 65, 66, 67, 68, 69]
true
true
true
false
3
1
true
405
405
@[65, 66, 67, 68, 69, 70]
@[65, 66, 67, 68, 69, 70]
true
@[1, 2, 3, 255]
''')

p.new_file("tests/new/n441_packed_equiv.nash", "21.8 C2 test",
r'''# n441: a packed seq[byte] (toBytes) and an unpacked one (filter) behave the same
var p: seq[byte] = toBytes("ABCDE")
var u: seq[byte] = p.filter((x) => true)
echo p == u
echo p.len
echo u.len
echo p[1]
echo u[1]
echo p[1..3]
echo u[1..3]
echo p & u
echo (p & u) == (u & p)
echo p.contains(67)
echo u.contains(67)
echo p.contains(200)
echo p.find(68)
echo u.count(66)
p.add(70)
u.add(70)
echo p == u
var sp = 0
for b in p:
  sp += int(b)
echo sp
var su = 0
for b in u:
  su += int(b)
echo su
echo p
echo u
var lit: seq[byte] = @[1, 2, 3]
echo lit == toBytes("\x01\x02\x03")
lit.add(255)
echo lit
''')

p.new_file("tests/new/n442_packed_file.expected", "21.8 C2 test",
r'''100000
true
12730492
7
233
false
@[150, 151, 152, 153, 154, 155, 156, 157, 158, 159]
''')

p.new_file("tests/new/n442_packed_file.nash", "21.8 C2 test",
r'''# n442: 100000 bytes built with add, written, read back with readBytes and changed in place
var src: seq[byte] = @[]
for i in 0 ..< 100000:
  src.add(byte(i mod 256))
writeBytes("n442.tmp", src)
var b = readBytes("n442.tmp")
removeFile("n442.tmp")
echo b.len
echo b == src
var k = 0
while k < b.len:
  b[k] = 7
  k += 1000
var total = 0
for x in b:
  total += int(x)
echo total
echo b[1000]
echo b[1001]
echo b == src
let tail = b[99990..99999]
echo tail
''')

p.new_file("tests/new/n443_packed_fallback.expected", "21.8 C2 test",
r'''@[97, 98, 99, 100]
@[100, 99, 98, 97]
@[97, 98, 99, 100]
@[98, 99, 100, 101]
bcde
6
bcdeef
''')

p.new_file("tests/new/n443_packed_fallback.nash", "21.8 C2 test",
r'''# n443: operations that read a packed seq as a seq of values (sort, reversed, mitems)
var s: seq[byte] = toBytes("dcba")
s.sort()
echo s
echo s.reversed()
echo s
for x in mitems(s):
  x = x + 1
echo s
echo fromBytes(s)
s.add(toBytes("ef"))
echo s.len
echo fromBytes(s)
''')

p.new_file("tests/new/n444_generic_path.expected", "21.8 C2 test",
r'''@[121, 122, 123]
@[121, 122]
yz{
true
@[121, 122, 123, 120, 121, 122]
@[121, 122, 123, 65]
@[121, 122, 123]
yz{A
''')

p.new_file("tests/new/n444_generic_path.nash", "21.8 C2 test",
r'''# n444: a seq[byte] made by map / filter (not packed) behaves like a packed one
let p: seq[byte] = toBytes("xyz")
let m: seq[byte] = p.map((x) => x + 1)
let f: seq[byte] = p.filter((x) => x > 120)
echo m
echo f
echo fromBytes(m)
echo m == toBytes("yz{")
echo m & p
var w: seq[byte] = m
w.add(65)
echo w
echo m
echo fromBytes(w)
''')

p.run()
