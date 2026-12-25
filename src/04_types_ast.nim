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
    defaultSrc: string          # the default value as written (display only: `?name`, `:procs`; empty = not recorded)

  NType = ref object
    isRef: bool
    intBits: int                  # tkInt / tkFloat only (section 21): 0 = the default 64-bit `int` / `float`; 8, 16, 32, 64 = a sized type
    isUnsigned: bool              # tkInt only: byte (= uint8), uint16, uint32, uint64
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
      procDoc: string             # doc string of a user proc (07 extracts it, 11 copies it); display only, not part of the type identity

  TypeNodeKind = enum
    tnNamed, tnSeq, tnTable, tnTuple, tnEnum, tnObject, tnProc

  ObjBranchSyntax = object
    tags: seq[string]
    isElse: bool
    fields: seq[tuple[name: string, typ: TypeNode]]
    fieldsExported: seq[bool]

  TypeNode = ref object
    line: int
    span: Span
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
    span: Span                  # the parameter name
    typ: TypeNode
    isVar: bool
    defaultExpr: Expr
    defaultSrc: string          # exprToSrc(defaultExpr), taken by the parser before the checker can rewrite the expression

  ShellMode = enum
    smExitCode, smOutput, smBoth

  ExprKind = enum
    ekInt, ekFloat, ekBool, ekStr, ekIdent,
    ekUnary, ekBinary, ekIfExpr, ekSeqLit, ekTableLit, ekTupleLit,
    ekIndex, ekSlice, ekDot, ekCall, ekShell, ekLambda, ekFromJson, ekBlock, ekNil

  Expr = ref object
    line: int                   # the line error messages use (for some nodes the line of the operator or bracket)
    span: Span                  # the whole expression as written, without surrounding parentheses
    typ: NType
    # 21.8 round B: set by `wrapSized` (10) on an ekUnary / ekBinary node of a sized type, applied by the VM (14).
    wrapBits: int8              # 0 = no wrap; 8, 16, 32 = integer width; 64 = uint64 (flag only); -32 = float32
    wrapUns: bool               # integer wraps only: the type is unsigned
    # INVARIANT: set by the checker (10) on a node it rewrote into a form that must not be checked again (a synthesized literal or a call
    # of an internal builtin); `typ` is final. A compound assignment checks its target more than once.
    lowered: bool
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
      # CONTRACT(07->10): section 25, D3. The WHOLE call as tokens: `srcTokens[callSrc][callLo ..< callHi]` (07). Recorded only when
      # callHi > 0 and callSrc > 0; a call built by the parser itself (`fmt:float`, `fromJson`) and any node made by the checker has none.
      callSrc: int
      callLo: int
      callHi: int
      # CONTRACT(07->10): section 25, T2b. The first token of the ARGUMENTS inside that span: the token after `(` of a paren call
      # (the token before it is `(`), the first argument token of a command call (the token before it is the callee name);
      # `callArg == callHi` when a colon-only call `f:` / `r.f:` had no header arguments.
      callArg: int
      # CONTRACT(07->10): section 25, T4. Trailing block argument (`foo x:` / `foo(x):` / `foo:` + block): `srcTokens[callSrc][callBlkLo ..< callBlkHi]`
      # (starts after `:`; indented or one-line form). `callBlkHi == 0` when the call has no trailing block.
      callBlkLo: int
      callBlkHi: int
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
    span: Span           # first to last token of the statement, its blocks included
    nameSpan: Span       # the declared name of an skProc, skTypeDecl or single-name skVar; unknown otherwise
    isValue: bool        # tail expression whose value feeds a block expression (if/case/try)
    whenMain: bool       # CONTRACT(07->11): an skGroup made from `when isMainModule:`; 11 empties it unless tc.curModule.isMain (22, D8)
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
      varPragmas: seq[string]     # pragma names of the (single) declared name, `let x {.inject.} = 1`; empty when none; tuple unpacking has none (07, 25)
    of skTypeDecl:
      tdName: string
      tdExported: bool
      tdBody: TypeNode
      tdGenericParams: seq[string]
      tdPragmas: seq[string]      # pragma names after the type name, `type T {.inject.} = object`; empty when none (07, 25)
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
      procDoc: string             # doc string (cleaned), empty when the proc has none; see the rule at the `tokProc` branch of parseStmt (07)
      procPragmas: seq[string]    # pragma names after the header, `proc f() {.inline.} =`; empty when none (07, 25)
      procIsTemplate: bool        # `template` declaration (07, section 25): source for the checker, never code (VM guard in 15)
      procTemplateDirty: bool     # `{.dirty.}` was given (read by T3)
      procTemplateId: int         # index into the parser's `templateSources`: the tokens of the body (after the `=`)
      procTmplGenerics: seq[string]   # `template f[T, U](...)` (07, T7): the type parameter names; NOT `procGenericNames` (that one means "generic proc, not code")
      procTmplConstraints: seq[seq[string]]   # `template f[T: A | B](...)` (07, T9): one list per name of `procTmplGenerics`, empty when no name has a constraint; NOT `procGenericConstraints`
      procInst: seq[tuple[slot: int, key: string]]   # generic template: its instances (global slot, sigKey); see dropGenericInstances (11)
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
    data: seq[Val]    # unpacked mode. INVARIANT: `data`, `buf` and `isPacked` are read and written only by the accessors of 05 (`sq*`, `newSeqVal`, `newBytesVal`; 21.8, rounds C1 / C2)
    buf: string       # packed mode (`isPacked`): the elements of a `seq[byte]`, one char each; `data` is then empty (21.8, D8 invariants I1-I2)
    isPacked: bool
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
    of vkInt:
      vInt: int
      vUns: bool      # section 21: true only for a uint64 result (conversion, u64div / u64mod); readers treat a negative slot as unsigned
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
  # Sized numeric types (section 21). INVARIANT: no new TypeKind / ValKind (R9): at run time they are plain vkInt / vkFloat values (a uint64 result also sets `Val.vUns`, rev 96);
  # only the checker tells them apart (`sameType` compares intBits / isUnsigned). `byte` is the same type as `uint8`, `int64` is `int`,
  # `float64` is `float`, `uint` is `uint64` (registered in newTypeChecker, 08).
  tInt8    = NType(kind: tkInt, intBits: 8)
  tUInt8   = NType(kind: tkInt, intBits: 8, isUnsigned: true)
  tInt16   = NType(kind: tkInt, intBits: 16)
  tUInt16  = NType(kind: tkInt, intBits: 16, isUnsigned: true)
  tInt32   = NType(kind: tkInt, intBits: 32)
  tUInt32  = NType(kind: tkInt, intBits: 32, isUnsigned: true)
  tUInt64  = NType(kind: tkInt, intBits: 64, isUnsigned: true)
  tFloat32 = NType(kind: tkFloat, intBits: 32)

# true for byte / int8 .. uint64 (not for the plain 64-bit `int`)
proc isSizedInt(t: NType): bool = not t.isNil and t.kind == tkInt and (t.intBits != 0 or t.isUnsigned)
# true for float32 (not for the plain `float`)
proc isSizedFloat(t: NType): bool = not t.isNil and t.kind == tkFloat and t.intBits != 0
proc isSizedNum(t: NType): bool = isSizedInt(t) or isSizedFloat(t)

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

proc strAdd(m: var FieldMap, key: string, piece: string) =
  let i = m.findField(key)
  if i < 0: raise newException(KeyError, "key not found: " & key)
  m.items[i].val.vStr.add(piece)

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
  of tkInt:
    if t.intBits == 0: result = "int"
    elif t.isUnsigned and t.intBits == 8: result = "byte"
    elif t.isUnsigned: result = "uint" & $t.intBits
    else: result = "int" & $t.intBits
  of tkFloat: result = (if t.intBits == 32: "float32" else: "float")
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

# ---- display helpers: a default value as source text, and a doc string without its source indentation (rev 71) ----
# `exprToSrc` is called by the parser (07) right after it parsed a default value, i.e. BEFORE the checker rewrites the expression
# in place (6.2), and by `?name` / `:procs` (21) as a fallback. It is display only: a form it does not know prints as `...`.
proc exprToSrc(e: Expr): string

proc srcOperand(x: Expr): string =
  if not x.isNil and x.kind in {ekBinary, ekIfExpr}: "(" & exprToSrc(x) & ")"
  else: exprToSrc(x)

proc exprToSrc(e: Expr): string =
  if e.isNil: return ""
  case e.kind
  of ekInt: result = $e.intVal
  of ekFloat: result = $e.floatVal
  of ekBool: result = $e.boolVal
  of ekNil: result = "nil"
  of ekStr:
    result = "\"" & e.strVal.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n") & "\""
  of ekIdent: result = e.identName
  of ekUnary:
    let sp = if e.unOp.len > 0 and e.unOp[^1] in {'a'..'z', 'A'..'Z'}: " " else: ""
    result = e.unOp & sp & srcOperand(e.unExpr)
  of ekBinary:
    result = srcOperand(e.binLeft) & " " & e.binOp & " " & srcOperand(e.binRight)
  of ekIfExpr:
    result = "if " & exprToSrc(e.ifeCond) & ": " & exprToSrc(e.ifeThen) & " else: " & exprToSrc(e.ifeElse)
  of ekSeqLit:
    var items: seq[string]
    for x in e.seqItems: items.add(exprToSrc(x))
    result = "@[" & items.join(", ") & "]"
  of ekTupleLit:
    var items: seq[string]
    for ti in e.tupItems: items.add((if ti.name.len > 0: ti.name & ": " else: "") & exprToSrc(ti.val))
    result = "(" & items.join(", ") & ")"
  of ekDot:
    result = srcOperand(e.dotTarget) & "." & e.dotField
  of ekCall:
    var args: seq[string]
    for a in e.callArgs: args.add(exprToSrc(a))
    for na in e.callNamed: args.add(na.name & " = " & exprToSrc(na.val))
    result = exprToSrc(e.callTarget) & "(" & args.join(", ") & ")"
  else:
    result = "..."

# Python's `inspect.cleandoc`: the first line is stripped, the common indentation of the other lines is removed, blank lines at
# the start and at the end are dropped. A one-line doc string stays as it is (trimmed).
proc cleanDocString(s: string): string =
  let lines = s.replace("\r", "").split('\n')
  var minInd = high(int)
  for i in 1 ..< lines.len:
    let st = lines[i].strip(trailing = false)
    if st.len > 0: minInd = min(minInd, lines[i].len - st.len)
  if minInd == high(int): minInd = 0
  var cleaned: seq[string]
  for i, l in lines:
    if i == 0: cleaned.add(l.strip())
    else: cleaned.add((if l.len > minInd: l.substr(minInd) else: "").strip(leading = false))
  while cleaned.len > 0 and cleaned[0].len == 0: cleaned.delete(0)
  while cleaned.len > 0 and cleaned[^1].len == 0: cleaned.setLen(cleaned.len - 1)
  result = cleaned.join("\n")

