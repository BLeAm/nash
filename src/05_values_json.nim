# ==============================================================================
# 3. Value Operations, Equality, Hashing & JSON Serialization
# ==============================================================================
func hash(v: Val): Hash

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
    a.vSeq.data == b.vSeq.data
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
  of tkInt: Val(kind: vkInt, vInt: 0)
  of tkFloat: Val(kind: vkFloat, vFloat: 0.0)
  of tkBool: Val(kind: vkBool, vBool: false)
  of tkStr: Val(kind: vkStr, vStr: "")
  of tkJson: Val(kind: vkJson, vJson: newJNull())
  of tkEnum: Val(kind: vkEnum, vEnumOrd: 0, vEnumType: t)
  of tkSeq: Val(kind: vkSeq, vSeq: SeqRef(data: @[]))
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

# The elements of a seq or a set as a seq (always a fresh seq for a set; callers must not mutate it).
proc elemsOf(v: Val): seq[Val] =
  if v.kind == vkTable:
    for k in v.vTab.data.keys: result.add(k)
  else:
    result = v.vSeq.data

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
    var d = newSeqOfCap[Val](v.vSeq.data.len)
    for x in v.vSeq.data: d.add(cloneValueSemantics(x))
    Val(kind: vkSeq, vSeq: SeqRef(data: d))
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

proc valToStr(v: Val, quoteStrings = false): string =
  case v.kind
  of vkVoid: "nil"
  of vkInt: $v.vInt
  of vkFloat: $v.vFloat
  of vkBool: $v.vBool
  of vkStr: (if quoteStrings: "\"" & v.vStr & "\"" else: v.vStr)
  of vkEnum: v.vEnumType.enumMembers[v.vEnumOrd]
  of vkSeq:
    "@[" & v.vSeq.data.mapIt(valToStr(it, true)).join(", ") & "]"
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
    for item in v.vSeq.data: result.add(valToJsonNode(item))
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

proc jsonNodeToTypedVal(jn: JsonNode, t: NType, line: int): Val =
  case t.kind
  of tkJson: return Val(kind: vkJson, vJson: jn)
  of tkInt:
    if jn.kind != JInt: rfail("JSON expected int, got " & $jn.kind, line)
    return Val(kind: vkInt, vInt: int(jn.getBiggestInt()))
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
      let idx = int(jn.getBiggestInt())
      if idx < 0 or idx >= t.enumMembers.len: rfail("Enum ordinal out of range for " & t.enumName, line)
      return Val(kind: vkEnum, vEnumOrd: idx, vEnumType: t)
    rfail("JSON expected string or int for enum " & t.enumName, line)
  of tkSeq:
    if jn.kind != JArray: rfail("JSON expected array for " & $t, line)
    var xs = newSeqOfCap[Val](jn.len)
    for elem in jn.items: xs.add(jsonNodeToTypedVal(elem, t.seqElem, line))
    return Val(kind: vkSeq, vSeq: SeqRef(data: xs))
  of tkTable:
    if jn.kind != JObject: rfail("JSON expected object for " & $t, line)
    var tab = initOrderedTable[Val, Val]()
    for k, v in jn.pairs:
      let kv = case t.tabKey.kind
        of tkStr: Val(kind: vkStr, vStr: k)
        of tkInt:
          try: Val(kind: vkInt, vInt: parseInt(k))
          except ValueError: rfail("Cannot parse JSON key '" & k & "' as int", line)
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

