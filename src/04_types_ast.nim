# ==============================================================================
# 2. Unified Type System, AST, Fast-Ops & Unboxed Register Value
# ==============================================================================
type
  TypeKind = enum
    tkAny, tkVoid, tkInt, tkFloat, tkBool, tkStr,
    tkSeq, tkTable, tkTuple, tkEnum, tkObject, tkJson, tkProc, tkRegex, tkProcess, tkNil, tkHtml

  VarAccessKind = enum
    vaUnresolved, vaGlobal, vaLocal, vaOuterLocal, vaEnumConst

  FastBinOp = enum
    fboGeneric,
    fboAddInt, fboSubInt, fboMulInt, fboDivInt, fboModInt,
    fboAddFloat, fboSubFloat, fboMulFloat, fboDivFloat,
    fboEqInt, fboNeInt, fboLtInt, fboLeInt, fboGtInt, fboGeInt,
    fboLtFloat, fboLeFloat, fboGtFloat, fboGeFloat,
    fboConcatStr, fboConcatSeq, fboJoinPath, fboAnd, fboOr,
    fboAndInt, fboOrInt, fboXorInt, fboXorBool, fboShlInt, fboShrInt, fboAshrInt, fboOf

  ObjectFieldDef = object
    name: string
    typ: NType
    discField: string
    discTags: seq[string]
    isElse: bool
    isPrivate: bool
    ownerFile: string

  ProcParamType = object
    name: string
    typ: NType
    isVar: bool
    hasDefault: bool
    defaultExpr: Expr

  NType = ref object
    isRef: bool
    case kind: TypeKind
    of tkAny, tkVoid, tkInt, tkFloat, tkBool, tkStr, tkJson, tkRegex, tkProcess, tkNil, tkHtml:
      discard
    of tkSeq:
      seqElem: NType
    of tkTable:
      tabKey: NType
      tabVal: NType
      tabIsSet: bool              # HashSet[T] / set[T]: tabKey is the element type, tabVal is tBool (unused)
    of tkTuple:
      tupFields: seq[tuple[name: string, typ: NType]]
    of tkEnum:
      enumName: string
      enumMembers: seq[string]
      enumValues: seq[int]        # explicit ordinals (`a = 3`); empty = the ordinal of a member is its index
    of tkObject:
      objName: string
      discName: string
      discType: NType
      objFields: seq[ObjectFieldDef]
      objParent: NType            # `object of Parent` (nil = no parent)
      objGenName: string          # generic type this object was instantiated from ("Box" for Box[int])
      objGenArgs: seq[NType]
    of tkProc:
      procParams: seq[ProcParamType]
      procRet: NType
      procIsIter: bool
      procIsPure: bool

  TypeNodeKind = enum
    tnNamed, tnSeq, tnTable, tnTuple, tnEnum, tnObject, tnProc

  ObjBranchSyntax = object
    tags: seq[string]
    isElse: bool
    fields: seq[tuple[name: string, typ: TypeNode]]
    fieldsExported: seq[bool]

  TypeNode = ref object
    line: int
    isRef: bool
    case kind: TypeNodeKind
    of tnNamed:
      tnModule: string            # `mod.Name` / `mod.Box[T]`; "" when unqualified
      tnName: string
      tnArgs: seq[TypeNode]       # Box[int, string]
    of tnSeq:
      tnSeqElem: TypeNode
    of tnTable:
      tnTabKey: TypeNode
      tnTabVal: TypeNode
    of tnTuple:
      tnTupFields: seq[tuple[name: string, typ: TypeNode]]
    of tnEnum:
      tnEnumMembers: seq[string]
      tnEnumValues: seq[int]      # one per member when any member has `= <int>`, else empty
    of tnObject:
      tnCommonFields: seq[tuple[name: string, typ: TypeNode]]
      tnCommonExported: seq[bool]
      tnDiscName: string
      tnDiscType: TypeNode
      tnBranches: seq[ObjBranchSyntax]
      tnParent: string
    of tnProc:
      tnProcParams: seq[tuple[isVar: bool, typ: TypeNode]]
      tnProcRet: TypeNode

  ParamDecl = object
    name: string
    typ: TypeNode
    isVar: bool
    defaultExpr: Expr

  ShellMode = enum
    smExitCode, smOutput, smBoth

  ExprKind = enum
    ekInt, ekFloat, ekBool, ekStr, ekIdent,
    ekUnary, ekBinary, ekIfExpr, ekSeqLit, ekTableLit, ekTupleLit,
    ekIndex, ekSlice, ekDot, ekCall, ekShell, ekLambda, ekFromJson, ekBlock, ekNil

  Expr = ref object
    line: int
    typ: NType
    case kind: ExprKind
    of ekInt:
      intVal: int
    of ekFloat:
      floatVal: float
    of ekBool:
      boolVal: bool
    of ekStr:
      strVal: string
    of ekIdent:
      identName: string
      vaKind: VarAccessKind
      vaSlot: int
      vaOwnerProc: int
      vaEnumType: NType
    of ekUnary:
      unOp: string
      unExpr: Expr
    of ekBinary:
      binOp: string
      fastOp: FastBinOp
      binLeft: Expr
      binRight: Expr
    of ekIfExpr:
      ifeCond: Expr
      ifeThen: Expr
      ifeElse: Expr
    of ekSeqLit:
      seqItems: seq[Expr]
    of ekTableLit:
      tabPairs: seq[tuple[k: Expr, v: Expr]]
    of ekTupleLit:
      tupItems: seq[tuple[name: string, val: Expr]]
    of ekIndex:
      idxTarget: Expr
      idxExpr: Expr
      idxFromBack: bool
    of ekSlice:
      slTarget: Expr
      slStart: Expr
      slStartBack: bool
      slEnd: Expr
      slEndBack: bool
      slExcl: bool
    of ekDot:
      dotTarget: Expr
      dotField: string
    of ekCall:
      callTarget: Expr
      callArgs: seq[Expr]
      callNamed: seq[tuple[name: string, val: Expr]]
      callUser: bool
      callUfcsArgs: seq[Expr]     # runtime cache of @[receiver] & callArgs for `x.f(...)` (filled by the VM on first run)
      callStd: bool               # section 20: rewritten from a qualified native call (`html.f(x)`, `times.now`); a re-check skips the import gate
    of ekShell:
      shMode: ShellMode
      shParts: seq[Expr]
    of ekLambda:
      lamProcId: int
      lamLocalCount: int
      lamResultSlot: int
      lamInferRet: bool
      lamParams: seq[ParamDecl]     # ParamDecl.typ is nil for an untyped parameter (arrow lambdas only)
      lamHint: seq[NType]           # types for the untyped parameters, set by hintLambda before the lambda is checked
      lamUsesUp: bool
      lamRet: TypeNode
      lamBody: seq[Stmt]
    of ekFromJson:
      fjExpr: Expr
      fjTypeNode: TypeNode
      fjTargetType: NType
      fjStd: bool                 # section 20: written as `json.fromJson(s, T)`; skips the import gate
    of ekBlock:
      blkLabel: string
      blkBody: seq[Stmt]
      blkNoScope: bool          # `( stmts; value )`: declares into the enclosing scope (Nim), checked only once
    of ekNil:
      discard

  # One `except` branch. Branch 0 of a `try` lives in Stmt.excTypes/excVar/excSlot/excIsGlobal/exceptBody,
  # branches 1.. live in Stmt.excMore.
  ExcBranch = object
    types: seq[string]     # empty = bare `except:` / legacy `except e:`
    varName: string
    slot: int
    isGlobal: bool
    body: seq[Stmt]

  CasePattern = object
    isRange: bool
    val: Expr
    hiVal: Expr

  # CONTRACT(07->11): one entry per path of an import-family statement (19.3); kind 0 import, 1 import-except,
  # 2 from-import names, 3 from-import nil, 4 include, 5 export (4/5 reserved for mod-7).
  ImportItem = object
    path: string                         # raw path as written (`lib/math` or a string literal)
    alias: string                        # `as alias`, "" when absent
    kind: int
    names: seq[string]                   # the `except` list (1, 5) or the imported names (2)

  StmtKind = enum
    skVar, skTypeDecl, skAssign, skExpr, skEcho,
    skIf, skWhile, skFor, skCase, skProc,
    skTry, skRaise, skImport,
    skReturn, skBreak, skContinue, skDiscard, skGroup, skBlock, skDefer

  Stmt = ref object
    line: int
    isValue: bool        # tail expression whose value feeds a block expression (if/case/try)
    case kind: StmtKind
    of skVar:
      varIsLet: bool
      varNames: seq[string]
      varExported: seq[bool]
      varIsGlobal: seq[bool]
      varSlots: seq[int]
      varType: TypeNode
      varResolvedType: NType
      varInit: Expr
    of skTypeDecl:
      tdName: string
      tdExported: bool
      tdBody: TypeNode
      tdGenericParams: seq[string]
    of skAssign:
      asgnTarget: Expr
      asgnOp: string
      asgnVal: Expr
    of skExpr:
      exprStmt: Expr
    of skEcho:
      echoArgs: seq[Expr]
    of skIf:
      ifBranches: seq[tuple[cond: Expr, body: seq[Stmt]]]
      ifElse: seq[Stmt]
    of skWhile:
      whileCond: Expr
      whileBody: seq[Stmt]
    of skFor:
      forVars: seq[string]
      forSlots: seq[int]
      forIsGlobal: bool
      forIsRange: bool
      forRangeIncl: bool
      forIter: Expr
      forBody: seq[Stmt]
      forIsIter: bool       # iterating a user-defined inline iterator
      forCount: int         # 1 = countup(...), 2 = countdown(...): allocation-free counting loop
      forUnpack: bool       # items are tuples unpacked into the loop variables (pairs/enumerate/zip)
      forMut: int           # 0 = normal, 1 = mitems, 2 = mpairs, 3 = mvalues: the LAST loop variable is written back (execMutFor)
    of skCase:
      caseExpr: Expr
      caseBranches: seq[tuple[pats: seq[CasePattern], body: seq[Stmt]]]
      caseElse: seq[Stmt]
    of skProc:
      procName: string
      procExported: bool
      procId: int
      procSlot: int
      procIsGlobal: bool
      procLocalCount: int
      procResultSlot: int
      procParams: seq[ParamDecl]
      procRet: TypeNode
      procResolvedType: NType
      procUsesUp: bool
      procBody: seq[Stmt]
      procIsIter: bool
      procIsFunc: bool
      procIsConv: bool
      procGenericNames: seq[string]
      procGenericConstraints: seq[seq[string]]
      procGenericId: int          # index into the parser's table of generic declaration tokens
    of skTry:
      tryBody: seq[Stmt]
      excVar: string
      excSlot: int
      excIsGlobal: bool
      hasExcept: bool
      exceptBody: seq[Stmt]
      finallyBody: seq[Stmt]
      excTypes: seq[string]
      excMore: seq[ExcBranch]
    of skRaise:
      raiseExpr: Expr
    of skImport:
      impRawPaths: seq[string]
      impItems: seq[ImportItem]          # mod-5; impItems[i] describes impRawPaths[i]
      impCompiled: seq[tuple[path: string, stmts: seq[Stmt]]]
    of skReturn:
      retExpr: Expr
      retIsYield: bool      # `yield expr` (inside an iterator)
    of skBreak:
      breakLabel: string
    of skContinue:
      discard
    of skDiscard:
      discardExpr: Expr     # `discard expr`: evaluated for its effects, the value is dropped; nil for a bare `discard`
    of skBlock:
      blockLabel: string
      blockBody: seq[Stmt]
    of skDefer:
      deferBody: seq[Stmt]
    of skGroup:
      grpStmts: seq[Stmt]

  # Unboxed stack/register value representation
  ValKind = enum
    vkVoid, vkInt, vkFloat, vkBool, vkEnum,
    vkStr, vkSeq, vkTable, vkTuple, vkObject, vkJson, vkProc, vkRegex, vkProcess, vkHtml

  SeqRef = ref object
    data: seq[Val]
    shared: bool

  TabRef = ref object
    data: OrderedTable[Val, Val]
    shared: bool
    isSet: bool                   # a set: the keys are the elements, every value is `true`

  TupRef = ref object
    fields: seq[tuple[name: string, val: Val]]
    shared: bool

  # NOTE(design): object fields are a small insertion-ordered list (FieldMap), not a hash table: an OrderedTable
  # costs kilobytes per instance, objects have few fields, and the order is the declaration order.
  FieldEntry = object
    key: cstring     # interned (see internField): one shared, never-freed copy per distinct field name
    val: Val

  FieldMap = object
    items: seq[FieldEntry]

  ObjRef = ref object
    typ: NType
    fields: FieldMap
    shared: bool

  ProcRef = ref object
    procId: int
    localCount: int
    resultSlot: int
    params: seq[ProcParamType]
    retType: NType
    body: seq[Stmt]
    savedFrames: Table[int, seq[Val]]

  Val = object
    case kind: ValKind
    of vkVoid: discard
    of vkInt: vInt: int
    of vkFloat: vFloat: float
    of vkBool: vBool: bool
    of vkEnum:
      vEnumOrd: int
      vEnumType: NType
    of vkStr: vStr: string
    of vkSeq: vSeq: SeqRef
    of vkTable: vTab: TabRef
    of vkTuple: vTup: TupRef
    of vkObject: vObj: ObjRef
    of vkJson: vJson: JsonNode
    of vkProc: vProc: ProcRef
    of vkRegex: vRegex: RegexObj
    of vkProcess: vHandle: ProcHandle
    of vkHtml: vHtml: HtmlNode

let
  tAny   = NType(kind: tkAny)
  tVoid  = NType(kind: tkVoid)
  tInt   = NType(kind: tkInt)
  tFloat = NType(kind: tkFloat)
  tBool  = NType(kind: tkBool)
  tStr   = NType(kind: tkStr)
  tJson  = NType(kind: tkJson)
  tRegex = NType(kind: tkRegex)
  tProcess = NType(kind: tkProcess)
  tHtml = NType(kind: tkHtml, isRef: true)   # a reference: `n == nil`, `isNil(n)` work; nil is Val(vkVoid)
  tNil = NType(kind: tkNil)

# ---- FieldMap: insertion-ordered (name -> Val) list with the table-like API the code base uses ----
var fieldNameTab = initTable[string, cstring]()

# INVARIANT: every FieldEntry.key comes from internField, so equal names have equal pointers.
proc internField(key: string): cstring =
  {.cast(gcsafe).}:
    result = fieldNameTab.getOrDefault(key, nil)
    if result.isNil:
      let buf = alloc0(key.len + 1)
      if key.len > 0: copyMem(buf, unsafeAddr key[0], key.len)
      result = cast[cstring](buf)
      fieldNameTab[key] = result

proc keyEq(c: cstring, s: string): bool {.inline.} =
  if s.len == 0: return c[0] == '\0'
  equalMem(cast[pointer](c), unsafeAddr s[0], s.len) and c[s.len] == '\0'

proc initFieldMap(cap: int = 0): FieldMap =
  result.items = newSeqOfCap[FieldEntry](cap)

proc findField(m: FieldMap, key: string): int {.inline.} =
  for i in 0 ..< m.items.len:
    if keyEq(m.items[i].key, key): return i
  -1

# raw access on interned keys (no string creation): used by clone and equality
proc findRaw(m: FieldMap, key: cstring): int {.inline.} =
  for i in 0 ..< m.items.len:
    if cast[pointer](m.items[i].key) == cast[pointer](key): return i
  -1

proc rawVal(m: FieldMap, i: int): Val {.inline.} = m.items[i].val

proc rawAdd(m: var FieldMap, key: cstring, v: Val) {.inline.} =
  m.items.add(FieldEntry(key: key, val: v))

iterator rawPairs(m: FieldMap): (cstring, Val) =
  for e in m.items: yield (e.key, e.val)

proc len(m: FieldMap): int {.inline.} = m.items.len

proc hasKey(m: FieldMap, key: string): bool {.inline.} = m.findField(key) >= 0

proc contains(m: FieldMap, key: string): bool {.inline.} = m.findField(key) >= 0

proc `[]`(m: FieldMap, key: string): Val =
  let i = m.findField(key)
  if i < 0: raise newException(KeyError, "key not found: " & key)
  m.items[i].val

proc `[]=`(m: var FieldMap, key: string, v: Val) =
  let i = m.findField(key)
  if i >= 0: m.items[i].val = v
  else: m.items.add(FieldEntry(key: internField(key), val: v))

proc del(m: var FieldMap, key: string) =
  let i = m.findField(key)
  if i >= 0: m.items.delete(i)

proc getOrDefault(m: FieldMap, key: string, def: Val): Val =
  let i = m.findField(key)
  if i >= 0: m.items[i].val else: def

iterator pairs(m: FieldMap): (string, Val) =
  for e in m.items: yield ($e.key, e.val)

proc `$`(t: NType): string =
  if t.isNil: return "void"
  case t.kind
  of tkAny: result = "any"
  of tkVoid: result = "void"
  of tkInt: result = "int"
  of tkFloat: result = "float"
  of tkBool: result = "bool"
  of tkStr: result = "string"
  of tkJson: result = "JsonNode"
  of tkRegex: result = "Regex"
  of tkProcess: result = "Process"
  of tkHtml: result = "HtmlNode"
  of tkNil: result = "nil"
  of tkSeq: result = "seq[" & $t.seqElem & "]"
  of tkTable:
    if t.tabIsSet: result = "HashSet[" & $t.tabKey & "]"
    else: result = "Table[" & $t.tabKey & ", " & $t.tabVal & "]"
  of tkTuple:
    var parts: seq[string]
    for f in t.tupFields:
      parts.add((if f.name.len > 0: f.name & ": " else: "") & $f.typ)
    result = "tuple[" & parts.join(", ") & "]"
  of tkEnum: result = t.enumName
  of tkObject: result = t.objName
  of tkProc:
    var ps: seq[string]
    for p in t.procParams:
      ps.add((if p.isVar: "var " else: "") & $p.typ)
    result = "proc(" & ps.join(", ") & "): " & $t.procRet
  if t.isRef and t.kind != tkHtml: result = "ref " & result

