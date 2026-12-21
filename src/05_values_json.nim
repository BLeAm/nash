# ==============================================================================
# 3. Value Operations, Equality, Hashing & JSON Serialization
# ==============================================================================
func hash(v: Val): Hash

# CONTRACT(05->13): Val.vEnumOrd is the member INDEX; the Nim-visible ordinal (`ord`, `int`, JSON integers) is
# enumOrdinal(type, index), which differs from the index only for enums declared with explicit values.
func enumOrdinal(t: NType, idx: int): int =
  if t.enumValues.len == 0: idx else: t.enumValues[idx]

func enumIndexOfOrdinal(t: NType, o: int): int =
  if t.enumValues.len == 0:
    (if o >= 0 and o < t.enumMembers.len: o else: -1)
  else:
    t.enumValues.find(o)

# ---- seq storage accessors (21.8, rounds C1 and C2) ----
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

# Appends to the string element `i` in place; the caller checks the bounds. A string element means the seq is unpacked.
proc sqStrAdd(s: SeqRef, i: int, piece: string) =
  sqUnpack(s)
  s.data[i].vStr.add(piece)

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

# `-d:nashSizeofVal` prints the element cost of an unpacked seq at start-up (21.8, finding 12).
when defined(nashSizeofVal): echo "sizeof(Val) = ", sizeof(Val), " bytes"

func `==`(a, b: Val): bool =
  if a.kind != b.kind: return false
  case a.kind
  of vkVoid: true
  of vkInt: a.vInt == b.vInt
  of vkFloat: a.vFloat == b.vFloat
  of vkBool: a.vBool == b.vBool
  of vkStr: a.vStr == b.vStr
  of vkEnum: a.vEnumOrd == b.vEnumOrd and a.vEnumType.enumName == b.vEnumType.enumName
  of vkSeq:
    if a.vSeq.shared or b.vSeq.shared: return a.vSeq == b.vSeq
    sqSame(a.vSeq, b.vSeq)
  of vkTuple:
    if a.vTup.shared or b.vTup.shared: return a.vTup == b.vTup
    if a.vTup.fields.len != b.vTup.fields.len: return false
    for i in 0 ..< a.vTup.fields.len:
      if a.vTup.fields[i].val != b.vTup.fields[i].val: return false
    true
  of vkTable:
    if a.vTab.shared or b.vTab.shared: return a.vTab == b.vTab
    if a.vTab.data.len != b.vTab.data.len: return false
    for k, v in a.vTab.data:
      if k notin b.vTab.data or b.vTab.data[k] != v: return false
    true
  of vkObject:
    if a.vObj.shared or a.vObj.typ.isRef or b.vObj.shared or b.vObj.typ.isRef: return a.vObj == b.vObj
    if a.vObj.typ.objName != b.vObj.typ.objName: return false
    for k, v in a.vObj.fields.rawPairs:
      let j = b.vObj.fields.findRaw(k)
      if j < 0 or b.vObj.fields.rawVal(j) != v: return false
    true
  of vkJson: a.vJson == b.vJson
  of vkProc: system.`==`(cast[pointer](a.vProc), cast[pointer](b.vProc))
  of vkRegex: system.`==`(cast[pointer](a.vRegex), cast[pointer](b.vRegex))
  of vkProcess: system.`==`(cast[pointer](a.vHandle), cast[pointer](b.vHandle))
  of vkHtml: system.`==`(cast[pointer](a.vHtml), cast[pointer](b.vHtml))

func hash(v: Val): Hash =
  case v.kind
  of vkInt: hash(v.vInt)
  of vkFloat: hash(v.vFloat)
  of vkBool: hash(v.vBool)
  of vkStr: hash(v.vStr)
  of vkEnum: hash(v.vEnumType.enumName) !& hash(v.vEnumOrd)
  of vkTuple:
    var th: Hash = 0
    for f in v.vTup.fields: th = th !& hash(f.val)
    !$th
  else: Hash(0)

# CONTRACT(05->13): the default order of `sort` / `sorted`. 09 (`sortableType`) admits exactly the element types this proc orders:
# int, float, string (byte order, like Nim's cmp), bool (false < true), enum (member index = declaration order) and tuples of those
# (field by field). Any other kind is never reached; it compares equal.
proc cmpVals(a, b: Val): int =
  if a.kind != b.kind: return cmp(ord(a.kind), ord(b.kind))
  case a.kind
  of vkInt:
    if a.vUns or b.vUns: result = cmp(cast[uint64](a.vInt), cast[uint64](b.vInt))     # uint64 (rev 96); an unflagged non-negative slot compares the same
    else: result = cmp(a.vInt, b.vInt)
  of vkFloat: result = cmp(a.vFloat, b.vFloat)
  of vkStr: result = cmp(a.vStr, b.vStr)
  of vkBool: result = cmp(ord(a.vBool), ord(b.vBool))
  of vkEnum: result = cmp(a.vEnumOrd, b.vEnumOrd)
  of vkTuple:
    let n = min(a.vTup.fields.len, b.vTup.fields.len)
    for i in 0 ..< n:
      let c = cmpVals(a.vTup.fields[i].val, b.vTup.fields[i].val)
      if c != 0: return c
    result = cmp(a.vTup.fields.len, b.vTup.fields.len)
  else: result = 0

proc isStaticFieldActive(objType: NType, activeTag: string, f: ObjectFieldDef): bool =
  if f.discField.len == 0: return true
  if f.isElse:
    for other in objType.objFields:
      if other.discField.len > 0 and not other.isElse and activeTag in other.discTags:
        return false
    return true
  activeTag in f.discTags

proc discTagOf(v: Val): string =
  case v.kind
  of vkEnum: v.vEnumType.enumMembers[v.vEnumOrd]
  of vkInt: $v.vInt
  of vkBool: $v.vBool
  else: ""

proc defaultVal(t: NType): Val =
  if t.isNil: return Val(kind: vkVoid)
  if t.isRef: return Val(kind: vkVoid)
  case t.kind
  of tkAny, tkVoid, tkNil: Val(kind: vkVoid)
  of tkInt: Val(kind: vkInt, vInt: 0, vUns: t.isUnsigned and t.intBits >= 64)
  of tkFloat: Val(kind: vkFloat, vFloat: 0.0)
  of tkBool: Val(kind: vkBool, vBool: false)
  of tkStr: Val(kind: vkStr, vStr: "")
  of tkJson: Val(kind: vkJson, vJson: newJNull())
  of tkEnum: Val(kind: vkEnum, vEnumOrd: 0, vEnumType: t)
  of tkSeq: (if isBytesSeqType(t): newBytesVal("") else: newSeqVal(@[]))
  of tkTable: Val(kind: vkTable, vTab: TabRef(data: initOrderedTable[Val, Val](), isSet: t.tabIsSet))
  of tkTuple:
    var fs: seq[tuple[name: string, val: Val]]
    for f in t.tupFields: fs.add((f.name, defaultVal(f.typ)))
    Val(kind: vkTuple, vTup: TupRef(fields: fs))
  of tkObject:
    var tab = initFieldMap(t.objFields.len)
    var activeTag = ""
    if t.discName.len > 0:
      let dv = defaultVal(t.discType)
      tab[t.discName] = dv
      activeTag = discTagOf(dv)
    for f in t.objFields:
      if f.name == t.discName: continue
      if isStaticFieldActive(t, activeTag, f):
        tab[f.name] = defaultVal(f.typ)
    Val(kind: vkObject, vObj: ObjRef(typ: t, fields: tab))
  of tkProc: Val(kind: vkVoid)
  of tkRegex: Val(kind: vkRegex, vRegex: rxGet("", ""))
  of tkProcess: Val(kind: vkProcess, vHandle: nil)
  of tkHtml: Val(kind: vkVoid)

# The elements of a seq or a set as a seq (always a fresh seq for a set; callers must not mutate it).
proc elemsOf(v: Val): seq[Val] =
  if v.kind == vkTable:
    for k in v.vTab.data.keys: result.add(k)
  else:
    result = sqCopyElems(v.vSeq)

proc newSetVal(data: OrderedTable[Val, Val]): Val =
  Val(kind: vkTable, vTab: TabRef(data: data, isSet: true))

proc refType(t: NType): NType =
  if t.isNil or t.isRef: return t
  result = NType()
  result[] = t[]
  result.isRef = true

proc unrefType(t: NType): NType =
  if t.isNil or not t.isRef: return t
  result = NType()
  result[] = t[]
  result.isRef = false

proc isShared(v: Val): bool =
  case v.kind
  of vkSeq: v.vSeq.shared
  of vkTable: v.vTab.shared
  of vkTuple: v.vTup.shared
  of vkObject: v.vObj.shared or v.vObj.typ.isRef
  else: false

proc cloneValueSemantics(v: Val): Val

# Always copies the top-level container (used by deref); nested values follow their own semantics.
proc cloneDeep(v: Val): Val =
  case v.kind
  of vkSeq:
    if sqIsPacked(v.vSeq): return newBytesVal(sqBytes(v.vSeq, 0, sqLen(v.vSeq)))
    var d = newSeqOfCap[Val](sqLen(v.vSeq))
    sqEach(v.vSeq, x): d.add(cloneValueSemantics(x))
    newSeqVal(d)
  of vkTable:
    var t = initOrderedTable[Val, Val]()
    for k, x in v.vTab.data: t[k] = cloneValueSemantics(x)
    Val(kind: vkTable, vTab: TabRef(data: t, isSet: v.vTab.isSet))
  of vkTuple:
    var fs = newSeqOfCap[tuple[name: string, val: Val]](v.vTup.fields.len)
    for f in v.vTup.fields: fs.add((f.name, cloneValueSemantics(f.val)))
    Val(kind: vkTuple, vTup: TupRef(fields: fs))
  of vkObject:
    var tab = initFieldMap(v.vObj.fields.len)
    for k, val in v.vObj.fields.rawPairs: tab.rawAdd(k, cloneValueSemantics(val))
    let nt = (if v.vObj.typ.isRef: unrefType(v.vObj.typ) else: v.vObj.typ)
    Val(kind: vkObject, vObj: ObjRef(typ: nt, fields: tab))
  else:
    v

# Nim value semantics: seq / Table / tuple / object are copied, `ref` instances are shared.
proc cloneValueSemantics(v: Val): Val =
  if v.kind in {vkSeq, vkTable, vkTuple, vkObject} and not isShared(v):
    return cloneDeep(v)
  v

proc cloneElems(xs: seq[Val]): seq[Val] =
  if xs.len == 0 or xs[0].kind notin {vkSeq, vkTable, vkTuple, vkObject}: return xs
  result = newSeqOfCap[Val](xs.len)
  for x in xs: result.add(cloneValueSemantics(x))

# Slice and concatenation of seq values: new storage, nested containers cloned (value semantics). A packed seq stays packed.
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

# Expressions that can hand out an alias of storage that lives elsewhere.
proc exprMayAlias(e: Expr): bool =
  e.kind in {ekIdent, ekIndex, ekDot, ekSlice, ekIfExpr, ekBlock}

proc cloneFor(e: Expr, v: Val): Val {.inline.} =
  if v.kind in {vkSeq, vkTable, vkTuple, vkObject} and exprMayAlias(e): cloneValueSemantics(v) else: v

proc sameInstance(a, b: Val): bool =
  if a.kind != b.kind: return false
  case a.kind
  of vkSeq: a.vSeq == b.vSeq
  of vkTable: a.vTab == b.vTab
  of vkTuple: a.vTup == b.vTup
  of vkObject: a.vObj == b.vObj
  else: false

# A vkInt as a float; a uint64 value above 2^63-1 (flag vUns, negative slot) converts as unsigned (rev 96).
proc intValToFloat(v: Val): float =
  if v.vUns and v.vInt < 0: float(cast[uint64](v.vInt)) else: float(v.vInt)

proc valToStr(v: Val, quoteStrings = false): string =
  case v.kind
  of vkVoid: "nil"
  of vkInt: (if v.vUns and v.vInt < 0: $cast[uint64](v.vInt) else: $v.vInt)
  of vkFloat: $v.vFloat
  of vkBool: $v.vBool
  of vkStr: (if quoteStrings: "\"" & v.vStr & "\"" else: v.vStr)
  of vkEnum:
    let ts = timeEnumToStr(v)
    if ts.len > 0: ts else: v.vEnumType.enumMembers[v.vEnumOrd]
  of vkSeq:
    var parts = newSeqOfCap[string](sqLen(v.vSeq))
    sqEach(v.vSeq, x): parts.add(valToStr(x, true))
    "@[" & parts.join(", ") & "]"
  of vkTable:
    if v.vTab.isSet:
      var elems: seq[string]
      for k in v.vTab.data.keys: elems.add(valToStr(k, true))
      return "{" & elems.join(", ") & "}"
    if v.vTab.data.len == 0: return "{:}"
    var parts: seq[string]
    for k, val in v.vTab.data:
      parts.add(valToStr(k, true) & ": " & valToStr(val, true))
    "{" & parts.join(", ") & "}"
  of vkTuple:
    var parts: seq[string]
    for f in v.vTup.fields:
      parts.add((if f.name.len > 0: f.name & ": " else: "") & valToStr(f.val, true))
    "(" & parts.join(", ") & ")"
  of vkObject:
    let ts = timeObjToStr(v)
    if ts.len > 0: return ts
    var parts: seq[string]
    for k, val in v.vObj.fields:
      parts.add(k & ": " & valToStr(val, true))
    v.vObj.typ.objName & "(" & parts.join(", ") & ")"
  of vkJson:
    if v.vJson.isNil: "null"
    elif v.vJson.kind == JString and not quoteStrings: v.vJson.getStr()
    else: $v.vJson
  of vkProc: "<proc>"
  of vkRegex: "re\"" & v.vRegex.pattern & "\"" & (if v.vRegex.flags.len > 0: " (" & v.vRegex.flags & ")" else: "")
  of vkProcess: (if v.vHandle.isNil: "<process>" else: "<process " & v.vHandle.cmd & ">")
  of vkHtml: htmlOuter(v.vHtml)

# ---- high-performance direct JSON encoder (single buffer, slice-copy escaping, zero intermediate JsonNode) ----
const jsonHexChars = "0123456789abcdef"

proc writeEscapedJsonStr(buf: var string, s: string) {.inline.} =
  buf.add('"')
  var start = 0
  let n = s.len
  var i = 0
  while i < n:
    let c = s[i]
    if ord(c) < 0x20 or c == '"' or c == '\\':
      if i > start: buf.add(s[start ..< i])
      case c
      of '"': buf.add("\\\"")
      of '\\': buf.add("\\\\")
      of '\b': buf.add("\\b")
      of '\f': buf.add("\\f")
      of '\n': buf.add("\\n")
      of '\r': buf.add("\\r")
      of '\t': buf.add("\\t")
      else:
        let b = ord(c)
        buf.add("\\u00")
        buf.add(jsonHexChars[(b shr 4) and 0xF])
        buf.add(jsonHexChars[b and 0xF])
      start = i + 1
    inc i
  if start == 0:
    buf.add(s)
  elif start < n:
    buf.add(s[start ..< n])
  buf.add('"')

proc writeJsonIndent(buf: var string, depth: int) {.inline.} =
  for _ in 0 ..< depth: buf.add("  ")

proc writeJsonNodeFast(buf: var string, jn: JsonNode, pretty: bool, depth: int) =
  if jn.isNil:
    buf.add("null")
    return
  case jn.kind
  of JNull: buf.add("null")
  of JBool: buf.add(if jn.bval: "true" else: "false")
  of JInt: buf.addInt(jn.num)
  of JFloat: buf.addFloat(jn.fnum)
  of JString: writeEscapedJsonStr(buf, jn.str)
  of JArray:
    let n = jn.elems.len
    if n == 0:
      buf.add("[]")
    elif not pretty:
      buf.add('[')
      for i in 0 ..< n:
        if i > 0: buf.add(',')
        writeJsonNodeFast(buf, jn.elems[i], false, 0)
      buf.add(']')
    else:
      buf.add("[\n")
      for i in 0 ..< n:
        if i > 0: buf.add(",\n")
        writeJsonIndent(buf, depth + 1)
        writeJsonNodeFast(buf, jn.elems[i], true, depth + 1)
      buf.add('\n')
      writeJsonIndent(buf, depth)
      buf.add(']')
  of JObject:
    let n = jn.fields.len
    if n == 0:
      buf.add("{}")
    elif not pretty:
      buf.add('{')
      var first = true
      for k, val in jn.fields.pairs:
        if not first: buf.add(',')
        first = false
        writeEscapedJsonStr(buf, k)
        buf.add(':')
        writeJsonNodeFast(buf, val, false, 0)
      buf.add('}')
    else:
      buf.add("{\n")
      var first = true
      for k, val in jn.fields.pairs:
        if not first: buf.add(",\n")
        first = false
        writeJsonIndent(buf, depth + 1)
        writeEscapedJsonStr(buf, k)
        buf.add(": ")
        writeJsonNodeFast(buf, val, true, depth + 1)
      buf.add('\n')
      writeJsonIndent(buf, depth)
      buf.add('}')

proc writeValJson(buf: var string, v: Val, pretty: bool, depth: int) =
  case v.kind
  of vkVoid: buf.add("null")
  of vkInt:
    if v.vUns and v.vInt < 0: buf.add($cast[uint64](v.vInt))
    else: buf.addInt(BiggestInt(v.vInt))
  of vkFloat: buf.addFloat(v.vFloat)
  of vkBool: buf.add(if v.vBool: "true" else: "false")
  of vkStr: writeEscapedJsonStr(buf, v.vStr)
  of vkEnum: writeEscapedJsonStr(buf, v.vEnumType.enumMembers[v.vEnumOrd])
  of vkJson: writeJsonNodeFast(buf, v.vJson, pretty, depth)
  of vkSeq:
    let n = sqLen(v.vSeq)
    if n == 0:
      buf.add("[]")
    elif not pretty:
      buf.add('[')
      for i in 0 ..< n:
        if i > 0: buf.add(',')
        writeValJson(buf, sqGet(v.vSeq, i), false, 0)
      buf.add(']')
    else:
      buf.add("[\n")
      for i in 0 ..< n:
        if i > 0: buf.add(",\n")
        writeJsonIndent(buf, depth + 1)
        writeValJson(buf, sqGet(v.vSeq, i), true, depth + 1)
      buf.add('\n')
      writeJsonIndent(buf, depth)
      buf.add(']')
  of vkTable:
    if v.vTab.isSet:
      let n = v.vTab.data.len
      if n == 0:
        buf.add("[]")
      elif not pretty:
        buf.add('[')
        var first = true
        for k in v.vTab.data.keys:
          if not first: buf.add(',')
          first = false
          writeValJson(buf, k, false, 0)
        buf.add(']')
      else:
        buf.add("[\n")
        var first = true
        for k in v.vTab.data.keys:
          if not first: buf.add(",\n")
          first = false
          writeJsonIndent(buf, depth + 1)
          writeValJson(buf, k, true, depth + 1)
        buf.add('\n')
        writeJsonIndent(buf, depth)
        buf.add(']')
    else:
      let n = v.vTab.data.len
      if n == 0:
        buf.add("{}")
      elif not pretty:
        buf.add('{')
        var first = true
        for k, val in v.vTab.data.pairs:
          if not first: buf.add(',')
          first = false
          case k.kind
          of vkStr: writeEscapedJsonStr(buf, k.vStr)
          of vkInt:
            buf.add('"')
            buf.addInt(BiggestInt(k.vInt))
            buf.add('"')
          of vkBool:
            buf.add(if k.vBool: "\"true\"" else: "\"false\"")
          of vkEnum: writeEscapedJsonStr(buf, k.vEnumType.enumMembers[k.vEnumOrd])
          else: writeEscapedJsonStr(buf, valToStr(k))
          buf.add(':')
          writeValJson(buf, val, false, 0)
        buf.add('}')
      else:
        buf.add("{\n")
        var first = true
        for k, val in v.vTab.data.pairs:
          if not first: buf.add(",\n")
          first = false
          writeJsonIndent(buf, depth + 1)
          case k.kind
          of vkStr: writeEscapedJsonStr(buf, k.vStr)
          of vkInt:
            buf.add('"')
            buf.addInt(BiggestInt(k.vInt))
            buf.add('"')
          of vkBool:
            buf.add(if k.vBool: "\"true\"" else: "\"false\"")
          of vkEnum: writeEscapedJsonStr(buf, k.vEnumType.enumMembers[k.vEnumOrd])
          else: writeEscapedJsonStr(buf, valToStr(k))
          buf.add(": ")
          writeValJson(buf, val, true, depth + 1)
        buf.add('\n')
        writeJsonIndent(buf, depth)
        buf.add('}')
  of vkTuple:
    let n = v.vTup.fields.len
    let hasNames = n > 0 and v.vTup.fields[0].name.len > 0
    if hasNames:
      if not pretty:
        buf.add('{')
        for i in 0 ..< n:
          if i > 0: buf.add(',')
          writeEscapedJsonStr(buf, v.vTup.fields[i].name)
          buf.add(':')
          writeValJson(buf, v.vTup.fields[i].val, false, 0)
        buf.add('}')
      else:
        buf.add("{\n")
        for i in 0 ..< n:
          if i > 0: buf.add(",\n")
          writeJsonIndent(buf, depth + 1)
          writeEscapedJsonStr(buf, v.vTup.fields[i].name)
          buf.add(": ")
          writeValJson(buf, v.vTup.fields[i].val, true, depth + 1)
        buf.add('\n')
        writeJsonIndent(buf, depth)
        buf.add('}')
    else:
      if n == 0:
        buf.add("[]")
      elif not pretty:
        buf.add('[')
        for i in 0 ..< n:
          if i > 0: buf.add(',')
          writeValJson(buf, v.vTup.fields[i].val, false, 0)
        buf.add(']')
      else:
        buf.add("[\n")
        for i in 0 ..< n:
          if i > 0: buf.add(",\n")
          writeJsonIndent(buf, depth + 1)
          writeValJson(buf, v.vTup.fields[i].val, true, depth + 1)
        buf.add('\n')
        writeJsonIndent(buf, depth)
        buf.add(']')
  of vkObject:
    let n = v.vObj.fields.items.len
    if n == 0:
      buf.add("{}")
    elif not pretty:
      buf.add('{')
      for i in 0 ..< n:
        if i > 0: buf.add(',')
        buf.add('"')
        buf.add($v.vObj.fields.items[i].key)
        buf.add("\":")
        writeValJson(buf, v.vObj.fields.items[i].val, false, 0)
      buf.add('}')
    else:
      buf.add("{\n")
      for i in 0 ..< n:
        if i > 0: buf.add(",\n")
        writeJsonIndent(buf, depth + 1)
        buf.add('"')
        buf.add($v.vObj.fields.items[i].key)
        buf.add("\": ")
        writeValJson(buf, v.vObj.fields.items[i].val, true, depth + 1)
      buf.add('\n')
      writeJsonIndent(buf, depth)
      buf.add('}')
  of vkProc: buf.add("\"<proc>\"")
  of vkRegex: writeEscapedJsonStr(buf, v.vRegex.pattern)
  of vkProcess: buf.add("\"<process>\"")
  of vkHtml: writeEscapedJsonStr(buf, htmlOuter(v.vHtml))

proc valToJsonStr(v: Val, pretty = false): string =
  result = newStringOfCap(128)
  writeValJson(result, v, pretty, 0)

proc jsonNodeToStr(jn: JsonNode, pretty = false): string =
  result = newStringOfCap(128)
  writeJsonNodeFast(result, jn, pretty, 0)

proc valToJsonNode(v: Val): JsonNode =
  case v.kind
  of vkVoid:
    result = newJNull()
  of vkInt:
    result = newJInt(BiggestInt(v.vInt))
  of vkFloat:
    result = newJFloat(v.vFloat)
  of vkBool:
    result = newJBool(v.vBool)
  of vkStr:
    result = newJString(v.vStr)
  of vkEnum:
    result = newJString(v.vEnumType.enumMembers[v.vEnumOrd])
  of vkJson:
    result = (if v.vJson.isNil: newJNull() else: v.vJson)
  of vkSeq:
    result = newJArray()
    sqEach(v.vSeq, item): result.add(valToJsonNode(item))
  of vkTable:
    if v.vTab.isSet:
      result = newJArray()
      for k in v.vTab.data.keys: result.add(valToJsonNode(k))
    else:
      result = newJObject()
      for k, val in v.vTab.data:
        result[valToStr(k)] = valToJsonNode(val)
  of vkTuple:
    let hasNames = v.vTup.fields.len > 0 and v.vTup.fields[0].name.len > 0
    if hasNames:
      result = newJObject()
      for f in v.vTup.fields: result[f.name] = valToJsonNode(f.val)
    else:
      result = newJArray()
      for f in v.vTup.fields: result.add(valToJsonNode(f.val))
  of vkObject:
    result = newJObject()
    for k, val in v.vObj.fields: result[k] = valToJsonNode(val)
  of vkProc:
    result = newJString("<proc>")
  of vkRegex:
    result = newJString(v.vRegex.pattern)
  of vkProcess:
    result = newJString("<process>")
  of vkHtml:
    result = newJString(htmlOuter(v.vHtml))

# Typed JSON integers (section 21.8, round A): a number outside the range of its type is a RangeDefect, worded like the string conversions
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
  of tkFloat:
    if jn.kind == JFloat: return Val(kind: vkFloat, vFloat: jn.getFloat())
    if jn.kind == JInt: return Val(kind: vkFloat, vFloat: float(jn.getBiggestInt()))
    rfail("JSON expected float, got " & $jn.kind, line)
  of tkBool:
    if jn.kind != JBool: rfail("JSON expected bool, got " & $jn.kind, line)
    return Val(kind: vkBool, vBool: jn.getBool())
  of tkStr:
    if jn.kind != JString: rfail("JSON expected string, got " & $jn.kind, line)
    return Val(kind: vkStr, vStr: jn.getStr())
  of tkEnum:
    if jn.kind == JString:
      let idx = t.enumMembers.find(jn.getStr())
      if idx < 0: rfail("Invalid enum value '" & jn.getStr() & "' for " & t.enumName, line)
      return Val(kind: vkEnum, vEnumOrd: idx, vEnumType: t)
    elif jn.kind == JInt:
      let idx = t.enumIndexOfOrdinal(int(jn.getBiggestInt()))
      if idx < 0: rfail("Enum ordinal out of range for " & t.enumName, line)
      return Val(kind: vkEnum, vEnumOrd: idx, vEnumType: t)
    rfail("JSON expected string or int for enum " & t.enumName, line)
  of tkSeq:
    if jn.kind != JArray: rfail("JSON expected array for " & $t, line)
    var xs = newSeqOfCap[Val](jn.len)
    for elem in jn.items: xs.add(jsonNodeToTypedVal(elem, t.seqElem, line))
    return newSeqVal(xs)
  of tkTable:
    if jn.kind != JObject: rfail("JSON expected object for " & $t, line)
    var tab = initOrderedTable[Val, Val]()
    for k, v in jn.pairs:
      let kv = case t.tabKey.kind
        of tkStr: Val(kind: vkStr, vStr: k)
        of tkInt: jsonIntKey(k, t.tabKey, line)
        of tkBool:
          try: Val(kind: vkBool, vBool: parseBool(k))
          except ValueError: rfail("Cannot parse JSON key '" & k & "' as bool", line)
        of tkEnum:
          let idx = t.tabKey.enumMembers.find(k)
          if idx < 0: rfail("Invalid enum key '" & k & "'", line)
          Val(kind: vkEnum, vEnumOrd: idx, vEnumType: t.tabKey)
        else: Val(kind: vkStr, vStr: k)
      tab[kv] = jsonNodeToTypedVal(v, t.tabVal, line)
    return Val(kind: vkTable, vTab: TabRef(data: tab))
  of tkTuple:
    var fs: seq[tuple[name: string, val: Val]]
    if jn.kind == JArray:
      if jn.len != t.tupFields.len:
        rfail("JSON array length " & $jn.len & " does not match " & $t, line)
      for i, f in t.tupFields:
        fs.add((f.name, jsonNodeToTypedVal(jn[i], f.typ, line)))
    elif jn.kind == JObject:
      for f in t.tupFields:
        if f.name.len == 0 or not jn.hasKey(f.name):
          rfail("JSON missing tuple field '" & f.name & "'", line)
        fs.add((f.name, jsonNodeToTypedVal(jn[f.name], f.typ, line)))
    else:
      rfail("JSON expected object or array for " & $t, line)
    return Val(kind: vkTuple, vTup: TupRef(fields: fs))
  of tkObject:
    if jn.kind != JObject: rfail("JSON expected object for " & t.objName, line)
    var objTab = initFieldMap(t.objFields.len)
    var activeTag = ""
    if t.discName.len > 0:
      let dv = if jn.hasKey(t.discName): jsonNodeToTypedVal(jn[t.discName], t.discType, line)
               else: defaultVal(t.discType)
      objTab[t.discName] = dv
      activeTag = discTagOf(dv)
    for fd in t.objFields:
      if fd.name == t.discName: continue
      if isStaticFieldActive(t, activeTag, fd):
        if jn.hasKey(fd.name) and jn[fd.name].kind != JNull:
          objTab[fd.name] = jsonNodeToTypedVal(jn[fd.name], fd.typ, line)
        else:
          objTab[fd.name] = defaultVal(fd.typ)
    return Val(kind: vkObject, vObj: ObjRef(typ: t, fields: objTab))
  else:
    return Val(kind: vkVoid)

# ---- high-performance single-pass JSON cursor parser & direct typed decoder ----
type
  FastJsonParser = object
    s: string
    pos: int
    line: int

proc fjpSyntaxFail(p: FastJsonParser, msg: string) {.noreturn.} =
  rfail("Invalid JSON: " & msg & " at byte " & $p.pos, p.line, "JsonParsingError")

proc fjpSkipWs(p: var FastJsonParser) {.inline.} =
  let n = p.s.len
  var i = p.pos
  while i < n:
    let c = p.s[i]
    if c == ' ' or c == '\n' or c == '\r' or c == '\t':
      inc i
    else:
      break
  p.pos = i

proc fjpHexVal(c: char): int {.inline.} =
  case c
  of '0'..'9': ord(c) - ord('0')
  of 'a'..'f': ord(c) - ord('a') + 10
  of 'A'..'F': ord(c) - ord('A') + 10
  else: -1

proc fjpParseHex4(p: var FastJsonParser): int {.inline.} =
  if p.pos + 4 > p.s.len: p.fjpSyntaxFail("incomplete \\uXXXX escape")
  var v = 0
  for k in 0 ..< 4:
    let d = fjpHexVal(p.s[p.pos + k])
    if d < 0: p.fjpSyntaxFail("invalid hex digit in \\uXXXX escape")
    v = (v shl 4) or d
  p.pos += 4
  v

proc fjpAppendUtf8(buf: var string, cp: int) {.inline.} =
  if cp < 0x80:
    buf.add(char(cp))
  elif cp < 0x800:
    buf.add(char(0xC0 or (cp shr 6)))
    buf.add(char(0x80 or (cp and 0x3F)))
  elif cp < 0x10000:
    buf.add(char(0xE0 or (cp shr 12)))
    buf.add(char(0x80 or ((cp shr 6) and 0x3F)))
    buf.add(char(0x80 or (cp and 0x3F)))
  else:
    buf.add(char(0xF0 or (cp shr 18)))
    buf.add(char(0x80 or ((cp shr 12) and 0x3F)))
    buf.add(char(0x80 or ((cp shr 6) and 0x3F)))
    buf.add(char(0x80 or (cp and 0x3F)))

proc fjpParseStr(p: var FastJsonParser): string =
  let n = p.s.len
  if p.pos >= n or p.s[p.pos] != '"':
    p.fjpSyntaxFail("expected '\"'")
  inc p.pos
  var i = p.pos
  var start = i
  var hasEsc = false
  while i < n:
    let c = p.s[i]
    if c == '"':
      if not hasEsc:
        result = p.s[start ..< i]
        p.pos = i + 1
        return
      else:
        if i > start: result.add(p.s[start ..< i])
        p.pos = i + 1
        return
    elif c == '\\':
      if not hasEsc:
        hasEsc = true
        result = newStringOfCap(max(16, (i - start) + 16))
      if i > start:
        result.add(p.s[start ..< i])
      inc i
      if i >= n:
        p.pos = i
        p.fjpSyntaxFail("unterminated escape sequence in string")
      let esc = p.s[i]
      inc i
      case esc
      of '"': result.add('"')
      of '\\': result.add('\\')
      of '/': result.add('/')
      of 'b': result.add('\b')
      of 'f': result.add('\f')
      of 'n': result.add('\n')
      of 'r': result.add('\r')
      of 't': result.add('\t')
      of 'u':
        p.pos = i
        var cp = p.fjpParseHex4()
        if cp >= 0xD800 and cp <= 0xDBFF:
          if p.pos + 2 <= n and p.s[p.pos] == '\\' and p.s[p.pos + 1] == 'u':
            p.pos += 2
            let lo = p.fjpParseHex4()
            if lo >= 0xDC00 and lo <= 0xDFFF:
              cp = 0x10000 + ((cp - 0xD800) shl 10) + (lo - 0xDC00)
        fjpAppendUtf8(result, cp)
        i = p.pos
      else:
        p.pos = i - 1
        p.fjpSyntaxFail("invalid escape character '\\" & $esc & "'")
      start = i
    elif ord(c) < 0x20:
      p.pos = i
      p.fjpSyntaxFail("unescaped control character in string")
    else:
      inc i
  p.pos = i
  p.fjpSyntaxFail("unterminated string literal")

proc fjpMatchLit(p: var FastJsonParser, lit: string): bool {.inline.} =
  let n = lit.len
  if p.pos + n > p.s.len: return false
  for k in 0 ..< n:
    if p.s[p.pos + k] != lit[k]: return false
  if p.pos + n < p.s.len and p.s[p.pos + n] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}:
    return false
  p.pos += n
  true

# Scans a JSON number token; returns (isFloat, intVal, floatVal).
proc fjpParseNumberToken(p: var FastJsonParser): (bool, BiggestInt, float) =
  let n = p.s.len
  let start = p.pos
  var i = start
  var neg = false
  if i < n and p.s[i] == '-':
    neg = true
    inc i
  if i >= n or p.s[i] notin {'0'..'9'}:
    p.fjpSyntaxFail("invalid number")
  let digitStart = i
  var uval: uint64 = 0
  var overflow = false
  if p.s[i] == '0':
    inc i
    if i < n and p.s[i] in {'0'..'9'}:
      p.pos = i
      p.fjpSyntaxFail("leading zero in number")
  else:
    while i < n and p.s[i] in {'0'..'9'}:
      let d = uint64(ord(p.s[i]) - ord('0'))
      if i - digitStart < 19:
        uval = uval * 10'u64 + d
      else:
        if uval > (high(uint64) - d) div 10'u64:
          overflow = true
        else:
          uval = uval * 10'u64 + d
      inc i
  var isFlt = false
  if i < n and p.s[i] == '.':
    isFlt = true
    inc i
    if i >= n or p.s[i] notin {'0'..'9'}:
      p.pos = i
      p.fjpSyntaxFail("expected digit after decimal point")
    while i < n and p.s[i] in {'0'..'9'}: inc i
  if i < n and p.s[i] in {'e', 'E'}:
    isFlt = true
    inc i
    if i < n and p.s[i] in {'+', '-'}: inc i
    if i >= n or p.s[i] notin {'0'..'9'}:
      p.pos = i
      p.fjpSyntaxFail("expected digit in exponent")
    while i < n and p.s[i] in {'0'..'9'}: inc i
  p.pos = i
  if not isFlt:
    if not neg:
      if not overflow and uval <= uint64(high(BiggestInt)):
        return (false, BiggestInt(uval), 0.0)
    else:
      if not overflow and uval <= uint64(high(BiggestInt)) + 1'u64:
        if uval == uint64(high(BiggestInt)) + 1'u64:
          return (false, low(BiggestInt), 0.0)
        return (false, -BiggestInt(uval), 0.0)
  try:
    let fv = parseFloat(p.s[start ..< i])
    return (true, 0'i64, fv)
  except ValueError:
    p.fjpSyntaxFail("invalid float literal")

proc fjpParseJsonNode(p: var FastJsonParser, depth = 0): JsonNode =
  if depth > 512: p.fjpSyntaxFail("JSON nesting too deep")
  p.fjpSkipWs()
  if p.pos >= p.s.len: p.fjpSyntaxFail("unexpected end of input")
  let c = p.s[p.pos]
  case c
  of 'n':
    if not p.fjpMatchLit("null"): p.fjpSyntaxFail("expected 'null'")
    return newJNull()
  of 't':
    if not p.fjpMatchLit("true"): p.fjpSyntaxFail("expected 'true'")
    return newJBool(true)
  of 'f':
    if not p.fjpMatchLit("false"): p.fjpSyntaxFail("expected 'false'")
    return newJBool(false)
  of '"':
    return newJString(p.fjpParseStr())
  of '-', '0'..'9':
    let (isFlt, iv, fv) = p.fjpParseNumberToken()
    if isFlt: return newJFloat(fv)
    else: return newJInt(iv)
  of '[':
    inc p.pos
    result = newJArray()
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == ']':
      inc p.pos
      return
    while true:
      result.elems.add(p.fjpParseJsonNode(depth + 1))
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == ']':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or ']' in array")
  of '{':
    inc p.pos
    result = newJObject()
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == '}':
      inc p.pos
      return
    while true:
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != '"':
        p.fjpSyntaxFail("expected string key in object")
      let k = p.fjpParseStr()
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != ':':
        p.fjpSyntaxFail("expected ':' after object key")
      inc p.pos
      result.fields[k] = p.fjpParseJsonNode(depth + 1)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == '}':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or '}' in object")
  else:
    p.fjpSyntaxFail("unexpected character '" & $c & "'")

# Validates and skips an unknown JSON value in O(N) with zero heap allocations.
proc fjpSkipVal(p: var FastJsonParser, depth = 0) =
  if depth > 512: p.fjpSyntaxFail("JSON nesting too deep")
  p.fjpSkipWs()
  if p.pos >= p.s.len: p.fjpSyntaxFail("unexpected end of input")
  let c = p.s[p.pos]
  case c
  of 'n':
    if not p.fjpMatchLit("null"): p.fjpSyntaxFail("expected 'null'")
  of 't':
    if not p.fjpMatchLit("true"): p.fjpSyntaxFail("expected 'true'")
  of 'f':
    if not p.fjpMatchLit("false"): p.fjpSyntaxFail("expected 'false'")
  of '"':
    let n = p.s.len
    inc p.pos
    var i = p.pos
    while i < n:
      let ch = p.s[i]
      if ch == '"':
        p.pos = i + 1
        return
      elif ch == '\\':
        inc i
        if i >= n:
          p.pos = i
          p.fjpSyntaxFail("unterminated escape sequence in string")
        let esc = p.s[i]
        inc i
        if esc == 'u':
          p.pos = i
          discard p.fjpParseHex4()
          i = p.pos
        elif esc notin {'"', '\\', '/', 'b', 'f', 'n', 'r', 't'}:
          p.pos = i - 1
          p.fjpSyntaxFail("invalid escape character")
      elif ord(ch) < 0x20:
        p.pos = i
        p.fjpSyntaxFail("unescaped control character in string")
      else:
        inc i
    p.pos = i
    p.fjpSyntaxFail("unterminated string literal")
  of '-', '0'..'9':
    discard p.fjpParseNumberToken()
  of '[':
    inc p.pos
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == ']':
      inc p.pos
      return
    while true:
      p.fjpSkipVal(depth + 1)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == ']':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or ']' in array")
  of '{':
    inc p.pos
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == '}':
      inc p.pos
      return
    while true:
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != '"':
        p.fjpSyntaxFail("expected string key in object")
      p.fjpSkipVal(depth + 1)
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != ':':
        p.fjpSyntaxFail("expected ':' after object key")
      inc p.pos
      p.fjpSkipVal(depth + 1)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == '}':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or '}' in object")
  else:
    p.fjpSyntaxFail("unexpected character '" & $c & "'")

proc fjpPeekKindName(p: var FastJsonParser): string =
  let saved = p.pos
  let jn = p.fjpParseJsonNode()
  p.pos = saved
  $jn.kind

proc fjpParseTypedVal(p: var FastJsonParser, t: NType, depth = 0): Val =
  if depth > 512: p.fjpSyntaxFail("JSON nesting too deep")
  p.fjpSkipWs()
  if p.pos >= p.s.len: p.fjpSyntaxFail("unexpected end of input")
  case t.kind
  of tkJson:
    return Val(kind: vkJson, vJson: p.fjpParseJsonNode(depth))
  of tkInt:
    if p.s[p.pos] in {'-', '0'..'9'}:
      let saved = p.pos
      let (isFlt, iv, _) = p.fjpParseNumberToken()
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
    let kn = p.fjpPeekKindName()
    rfail("JSON expected int, got " & kn, p.line)
  of tkFloat:
    if p.s[p.pos] in {'-', '0'..'9'}:
      let (isFlt, iv, fv) = p.fjpParseNumberToken()
      if isFlt: return Val(kind: vkFloat, vFloat: fv)
      else: return Val(kind: vkFloat, vFloat: float(iv))
    let kn = p.fjpPeekKindName()
    rfail("JSON expected float, got " & kn, p.line)
  of tkBool:
    if p.s[p.pos] == 't' and p.fjpMatchLit("true"):
      return Val(kind: vkBool, vBool: true)
    if p.s[p.pos] == 'f' and p.fjpMatchLit("false"):
      return Val(kind: vkBool, vBool: false)
    let kn = p.fjpPeekKindName()
    rfail("JSON expected bool, got " & kn, p.line)
  of tkStr:
    if p.s[p.pos] == '"':
      return Val(kind: vkStr, vStr: p.fjpParseStr())
    let kn = p.fjpPeekKindName()
    rfail("JSON expected string, got " & kn, p.line)
  of tkEnum:
    if p.s[p.pos] == '"':
      let sv = p.fjpParseStr()
      let idx = t.enumMembers.find(sv)
      if idx < 0: rfail("Invalid enum value '" & sv & "' for " & t.enumName, p.line)
      return Val(kind: vkEnum, vEnumOrd: idx, vEnumType: t)
    elif p.s[p.pos] in {'-', '0'..'9'}:
      let saved = p.pos
      let (isFlt, iv, _) = p.fjpParseNumberToken()
      if not isFlt:
        let idx = t.enumIndexOfOrdinal(int(iv))
        if idx < 0:
          rfail("Enum ordinal out of range for " & t.enumName, p.line)
        return Val(kind: vkEnum, vEnumOrd: idx, vEnumType: t)
      p.pos = saved
    discard p.fjpParseJsonNode(depth)
    rfail("JSON expected string or int for enum " & t.enumName, p.line)
  of tkSeq:
    if p.s[p.pos] != '[':
      discard p.fjpParseJsonNode(depth)
      rfail("JSON expected array for " & $t, p.line)
    inc p.pos
    var xs: seq[Val]
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == ']':
      inc p.pos
      return newSeqVal(xs)
    xs = newSeqOfCap[Val](8)
    while true:
      xs.add(p.fjpParseTypedVal(t.seqElem, depth + 1))
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == ']':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or ']' in array")
    return newSeqVal(xs)
  of tkTable:
    if p.s[p.pos] != '{':
      discard p.fjpParseJsonNode(depth)
      rfail("JSON expected object for " & $t, p.line)
    inc p.pos
    var tab = initOrderedTable[Val, Val]()
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == '}':
      inc p.pos
      return Val(kind: vkTable, vTab: TabRef(data: tab))
    while true:
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != '"':
        p.fjpSyntaxFail("expected string key in object")
      let k = p.fjpParseStr()
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != ':':
        p.fjpSyntaxFail("expected ':' after object key")
      inc p.pos
      let kv = case t.tabKey.kind
        of tkStr: Val(kind: vkStr, vStr: k)
        of tkInt: jsonIntKey(k, t.tabKey, p.line)
        of tkBool:
          try: Val(kind: vkBool, vBool: parseBool(k))
          except ValueError: rfail("Cannot parse JSON key '" & k & "' as bool", p.line)
        of tkEnum:
          let idx = t.tabKey.enumMembers.find(k)
          if idx < 0: rfail("Invalid enum key '" & k & "'", p.line)
          Val(kind: vkEnum, vEnumOrd: idx, vEnumType: t.tabKey)
        else: Val(kind: vkStr, vStr: k)
      tab[kv] = p.fjpParseTypedVal(t.tabVal, depth + 1)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == '}':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or '}' in object")
    return Val(kind: vkTable, vTab: TabRef(data: tab))
  of tkTuple:
    let nf = t.tupFields.len
    if p.s[p.pos] == '[':
      inc p.pos
      var fs = newSeqOfCap[tuple[name: string, val: Val]](nf)
      p.fjpSkipWs()
      var count = 0
      if p.pos < p.s.len and p.s[p.pos] == ']':
        inc p.pos
      else:
        while true:
          if count < nf:
            fs.add((t.tupFields[count].name, p.fjpParseTypedVal(t.tupFields[count].typ, depth + 1)))
          else:
            p.fjpSkipVal(depth + 1)
          inc count
          p.fjpSkipWs()
          if p.pos < p.s.len and p.s[p.pos] == ',':
            inc p.pos
          elif p.pos < p.s.len and p.s[p.pos] == ']':
            inc p.pos
            break
          else:
            p.fjpSyntaxFail("expected ',' or ']' in array")
      if count != nf:
        rfail("JSON array length " & $count & " does not match " & $t, p.line)
      return Val(kind: vkTuple, vTup: TupRef(fields: fs))
    elif p.s[p.pos] == '{':
      inc p.pos
      var vals = newSeq[Val](nf)
      var seen = newSeq[bool](nf)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == '}':
        inc p.pos
      else:
        while true:
          p.fjpSkipWs()
          if p.pos >= p.s.len or p.s[p.pos] != '"':
            p.fjpSyntaxFail("expected string key in object")
          let k = p.fjpParseStr()
          p.fjpSkipWs()
          if p.pos >= p.s.len or p.s[p.pos] != ':':
            p.fjpSyntaxFail("expected ':' after object key")
          inc p.pos
          var fIdx = -1
          for i in 0 ..< nf:
            if t.tupFields[i].name.len > 0 and t.tupFields[i].name == k:
              fIdx = i
              break
          if fIdx >= 0:
            vals[fIdx] = p.fjpParseTypedVal(t.tupFields[fIdx].typ, depth + 1)
            seen[fIdx] = true
          else:
            p.fjpSkipVal(depth + 1)
          p.fjpSkipWs()
          if p.pos < p.s.len and p.s[p.pos] == ',':
            inc p.pos
          elif p.pos < p.s.len and p.s[p.pos] == '}':
            inc p.pos
            break
          else:
            p.fjpSyntaxFail("expected ',' or '}' in object")
      var fs = newSeqOfCap[tuple[name: string, val: Val]](nf)
      for i in 0 ..< nf:
        if t.tupFields[i].name.len == 0 or not seen[i]:
          rfail("JSON missing tuple field '" & t.tupFields[i].name & "'", p.line)
        fs.add((t.tupFields[i].name, vals[i]))
      return Val(kind: vkTuple, vTup: TupRef(fields: fs))
    else:
      discard p.fjpParseJsonNode(depth)
      rfail("JSON expected object or array for " & $t, p.line)
  of tkObject:
    if p.s[p.pos] != '{':
      discard p.fjpParseJsonNode(depth)
      rfail("JSON expected object for " & t.objName, p.line)
    if t.discName.len > 0:
      let jn = p.fjpParseJsonNode(depth)
      return jsonNodeToTypedVal(jn, t, p.line)
    inc p.pos
    let nf = t.objFields.len
    var objTab = initFieldMap(nf)
    for i in 0 ..< nf:
      objTab.rawAdd(internField(t.objFields[i].name), defaultVal(t.objFields[i].typ))
    p.fjpSkipWs()
    if p.pos < p.s.len and p.s[p.pos] == '}':
      inc p.pos
      return Val(kind: vkObject, vObj: ObjRef(typ: t, fields: objTab))
    while true:
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != '"':
        p.fjpSyntaxFail("expected string key in object")
      let k = p.fjpParseStr()
      p.fjpSkipWs()
      if p.pos >= p.s.len or p.s[p.pos] != ':':
        p.fjpSyntaxFail("expected ':' after object key")
      inc p.pos
      var fIdx = -1
      for i in 0 ..< nf:
        if t.objFields[i].name == k:
          fIdx = i
          break
      if fIdx >= 0:
        p.fjpSkipWs()
        if p.pos < p.s.len and p.s[p.pos] == 'n' and p.fjpMatchLit("null"):
          objTab.items[fIdx].val = defaultVal(t.objFields[fIdx].typ)
        else:
          objTab.items[fIdx].val = p.fjpParseTypedVal(t.objFields[fIdx].typ, depth + 1)
      else:
        p.fjpSkipVal(depth + 1)
      p.fjpSkipWs()
      if p.pos < p.s.len and p.s[p.pos] == ',':
        inc p.pos
      elif p.pos < p.s.len and p.s[p.pos] == '}':
        inc p.pos
        break
      else:
        p.fjpSyntaxFail("expected ',' or '}' in object")
    return Val(kind: vkObject, vObj: ObjRef(typ: t, fields: objTab))
  else:
    p.fjpSkipVal(depth)
    return Val(kind: vkVoid)

proc parseJsonFast(s: string, line: int): JsonNode =
  var p = FastJsonParser(s: s, pos: 0, line: line)
  result = p.fjpParseJsonNode(0)
  p.fjpSkipWs()
  if p.pos < p.s.len:
    p.fjpSyntaxFail("unexpected trailing content")

proc fromJsonFast(s: string, t: NType, line: int): Val =
  var p = FastJsonParser(s: s, pos: 0, line: line)
  result = p.fjpParseTypedVal(t, 0)
  p.fjpSkipWs()
  if p.pos < p.s.len:
    p.fjpSyntaxFail("unexpected trailing content")

