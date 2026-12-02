# ==============================================================================
# 6. Static Type Checker + Compile-Time Register Slot & Fast-Op Optimizer
# ==============================================================================
type
  SymInfo = object
    typ: NType
    mutable: bool
    isGlobal: bool
    isEnumConst: bool
    slot: int
    ownerProcId: int

  TypeScope = ref object
    syms: Table[string, SymInfo]
    overloads: Table[string, seq[SymInfo]]   # every proc of that name declared in THIS scope
    parent: TypeScope

  TypeChecker = ref object
    types: Table[string, NType]
    scope: TypeScope
    globalScope: TypeScope
    nextGlobalSlot: int
    nextProcId: int
    curProcId: int
    curLocalCount: int
    curRet: NType
    curIsIter: bool          # inside an `iterator` body (where `yield` is allowed)
    curIsFunc: bool          # inside a `func` body (no side effects allowed)
    genericTypes: Table[string, Stmt]        # `type Box[T] = ...` templates
    genericProcs: Table[string, seq[Stmt]]   # `proc f[T](...)` templates by name
    pendingInst: seq[Stmt]   # instantiated generic procs that must be defined before the current statement runs
    stmtDepth: int
    explicitName: string     # generic proc named in an explicit instantiation  f[int](x)
    explicitTypeArgs: seq[NType]
    convs: seq[tuple[name: string, info: SymInfo]]   # declared converters
    iterCallOk: bool         # the `for` header is being checked: one iterator call is allowed
    iterCallSeen: bool       # an iterator call was accepted while checking the `for` header
    loopDepth: int
    blockDepth: int
    blockLabels: seq[string]
    exprBlockStack: seq[tuple[loopBase: int, labelBase: int]]
    fnStack: seq[tuple[procId: int, usesUp: bool]]
    curFile: string
    dirStack: seq[string]
    loadedModules: Table[string, bool]
    loadingStack: seq[string]

proc newScope(parent: TypeScope = nil): TypeScope =
  TypeScope(syms: initTable[string, SymInfo](), overloads: initTable[string, seq[SymInfo]](), parent: parent)

proc newTypeChecker(baseDir = getCurrentDir()): TypeChecker =
  let g = newScope()
  result = TypeChecker(
    types: initTable[string, NType](),
    scope: g,
    globalScope: g,
    nextGlobalSlot: 0,
    nextProcId: 1,
    curProcId: 0,
    dirStack: @[baseDir],
    loadedModules: initTable[string, bool](),
    genericTypes: initTable[string, Stmt](),
    genericProcs: initTable[string, seq[Stmt]]()
  )
  result.types["int"] = tInt
  result.types["float"] = tFloat
  result.types["bool"] = tBool
  result.types["string"] = tStr
  result.types["void"] = tVoid
  result.types["JsonNode"] = tJson
  result.types["Regex"] = tRegex
  result.types["Process"] = tProcess
  result.types["HtmlNode"] = tHtml
  # NOTE(design): the date/time types are always visible (no import); see 04b_times.nim
  for tt in [tDateTime, tDuration, tTimeInterval, tTimezone, tMonth, tWeekDay]:
    result.types[(if tt.kind == tkEnum: tt.enumName else: tt.objName)] = tt
  for tt in [tMonth, tWeekDay]:
    for idx, m in tt.enumMembers:
      g.syms[m] = SymInfo(typ: tt, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)
  result.types["Rune"] = tStr         # a Rune is a string holding exactly one code point (no char type in Nash)

proc allocVarSlot(tc: TypeChecker, name: string, typ: NType, mutable: bool): (bool, int) =
  if tc.curProcId == 0:
    if name in tc.globalScope.syms and not tc.globalScope.syms[name].isEnumConst:
      # Allow re-binding in REPL / top-level with new type/slot or reuse slot
      let s = tc.nextGlobalSlot
      inc tc.nextGlobalSlot
      tc.scope.syms[name] = SymInfo(typ: typ, mutable: mutable, isGlobal: true, slot: s, ownerProcId: 0)
      return (true, s)
    let s = tc.nextGlobalSlot
    inc tc.nextGlobalSlot
    tc.scope.syms[name] = SymInfo(typ: typ, mutable: mutable, isGlobal: true, slot: s, ownerProcId: 0)
    return (true, s)
  else:
    let s = tc.curLocalCount
    inc tc.curLocalCount
    tc.scope.syms[name] = SymInfo(typ: typ, mutable: mutable, isGlobal: false, slot: s, ownerProcId: tc.curProcId)
    return (false, s)

proc lookupSym(s: TypeScope, name: string): (bool, SymInfo) =
  var cur = s
  while not cur.isNil:
    if name in cur.syms: return (true, cur.syms[name])
    cur = cur.parent
  (false, SymInfo())

proc sameType(a, b: NType): bool =
  if a.isNil or b.isNil: return a.isNil and b.isNil
  if a.kind == tkAny or b.kind == tkAny: return true
  if a.kind == tkNil: return b.isRef or b.kind == tkNil
  if b.kind == tkNil: return a.isRef
  if a.kind != b.kind: return false
  if a.isRef != b.isRef: return false
  case a.kind
  of tkAny, tkVoid, tkInt, tkFloat, tkBool, tkStr, tkJson, tkRegex, tkProcess, tkNil, tkHtml: true
  of tkSeq: sameType(a.seqElem, b.seqElem)
  of tkTable: a.tabIsSet == b.tabIsSet and sameType(a.tabKey, b.tabKey) and sameType(a.tabVal, b.tabVal)
  of tkEnum: a.enumName == b.enumName
  of tkObject: a.objName == b.objName
  of tkTuple:
    if a.tupFields.len != b.tupFields.len: return false
    for i in 0 ..< a.tupFields.len:
      if a.tupFields[i].name.len > 0 and b.tupFields[i].name.len > 0 and
         a.tupFields[i].name != b.tupFields[i].name: return false
      if not sameType(a.tupFields[i].typ, b.tupFields[i].typ): return false
    true
  of tkProc:
    if a.procParams.len != b.procParams.len or not sameType(a.procRet, b.procRet): return false
    for i in 0 ..< a.procParams.len:
      if a.procParams[i].isVar != b.procParams[i].isVar: return false
      if not sameType(a.procParams[i].typ, b.procParams[i].typ): return false
    true

proc resolveType(tc: TypeChecker, tn: TypeNode): NType

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int): NType

proc newSetType(elem: NType): NType =
  NType(kind: tkTable, tabKey: elem, tabVal: tBool, tabIsSet: true)

# Elements need `==` and a hash: scalars, enums and tuples (objects/seqs are not supported).
proc setElemOk(t: NType): bool =
  not t.isNil and not t.isRef and t.kind in {tkInt, tkStr, tkBool, tkEnum, tkFloat, tkTuple}

# seq[T] and HashSet[T] share the read-only builtins (map, filter, any, all, foldl)
proc isSeqLike(t: NType): bool =
  t.kind == tkSeq or (t.kind == tkTable and t.tabIsSet)

proc elemOf(t: NType): NType =
  if t.kind == tkSeq: t.seqElem else: t.tabKey

proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
  case tn.kind
  of tnNamed:
    if tn.tnArgs.len > 0:
      var targs: seq[NType]
      for a in tn.tnArgs: targs.add(tc.resolveType(a))
      if tn.tnName in ["HashSet", "OrderedSet", "set"] and tn.tnName notin tc.genericTypes:
        if targs.len != 1:
          cfail("TypeError", "'" & tn.tnName & "' expects one element type, e.g. " & tn.tnName & "[int]",
                tn.line, tc.curFile)
        if not setElemOk(targs[0]):
          cfail("TypeError", "Set element type must be int, string, bool, enum, float or tuple, got '" &
                $targs[0] & "'", tn.line, tc.curFile)
        return newSetType(targs[0])
      return tc.instantiateGenericType(tn.tnName, targs, tn.line)
    if tn.tnName in tc.genericTypes and tn.tnName notin tc.types:
      cfail("TypeError", "Generic type '" & tn.tnName & "' needs type arguments (e.g. " & tn.tnName & "[int])",
            tn.line, tc.curFile)
    if tn.tnName notin tc.types:
      cfail("TypeError", "Unknown type '" & tn.tnName & "'", tn.line, tc.curFile)
    tc.types[tn.tnName]
  of tnSeq:
    NType(kind: tkSeq, seqElem: tc.resolveType(tn.tnSeqElem))
  of tnTable:
    let kt = tc.resolveType(tn.tnTabKey)
    if kt.kind notin {tkInt, tkStr, tkBool, tkEnum}:
      cfail("TypeError", "Table key type must be string, int, bool, or enum", tn.line, tc.curFile)
    NType(kind: tkTable, tabKey: kt, tabVal: tc.resolveType(tn.tnTabVal))
  of tnTuple:
    var fs: seq[tuple[name: string, typ: NType]]
    for f in tn.tnTupFields: fs.add((f.name, tc.resolveType(f.typ)))
    NType(kind: tkTuple, tupFields: fs)
  of tnProc:
    var ps: seq[ProcParamType]
    for p in tn.tnProcParams:
      ps.add(ProcParamType(typ: tc.resolveType(p.typ), isVar: p.isVar))
    NType(kind: tkProc, procParams: ps, procRet: tc.resolveType(tn.tnProcRet))
  of tnEnum, tnObject:
    cfail("TypeError", "Inline enum/object types must be declared in a 'type' block", tn.line, tc.curFile)

proc resolveType(tc: TypeChecker, tn: TypeNode): NType =
  let base = tc.resolveTypeBase(tn)
  if tn.isNil or not tn.isRef or base.isRef: return base
  if base.kind notin {tkSeq, tkTable, tkTuple, tkObject}:
    cfail("TypeError", "'ref' can only be applied to seq, Table, tuple and object types", tn.line, tc.curFile)
  refType(base)

proc checkExpr(tc: TypeChecker, e: Expr): NType
proc checkStmt(tc: TypeChecker, s: Stmt)

proc isMutableLVal(tc: TypeChecker, e: Expr): bool =
  case e.kind
  of ekIdent:
    let (ok, info) = tc.scope.lookupSym(e.identName)
    ok and info.mutable and not info.isEnumConst
  of ekIndex:
    let tt = tc.checkExpr(e.idxTarget)
    if tt.kind == tkJson or tt.isRef: return true
    tc.isMutableLVal(e.idxTarget)
  of ekDot:
    if tc.checkExpr(e.dotTarget).isRef: return true
    tc.isMutableLVal(e.dotTarget)
  else:
    false

# An arrow lambda with at least one parameter written without a type: `(x) => x * 2`, `x => x * 2`.
proc isUntypedLambda(e: Expr): bool =
  if e.isNil or e.kind != ekLambda: return false
  for lp in e.lamParams:
    if lp.typ.isNil: return true
  false

# CONTRACT(hintLambda->ekLambda): the lambda check (10) takes the types of its untyped parameters from
# Expr.lamHint; call this BEFORE checkExpr of an argument / initialiser / return value that may be an untyped lambda.
# Harmless for every other expression; the hint stays on the node, so re-checking stays idempotent.
proc hintLambdaTypes(e: Expr, ptypes: seq[NType]) =
  if not e.isUntypedLambda() or e.lamParams.len != ptypes.len: return
  e.lamHint = ptypes

proc hintLambda(e: Expr, expected: NType) =
  if expected.isNil or expected.kind != tkProc or not e.isUntypedLambda(): return
  var ptypes: seq[NType]
  for pp in expected.procParams: ptypes.add(pp.typ)
  e.hintLambdaTypes(ptypes)

