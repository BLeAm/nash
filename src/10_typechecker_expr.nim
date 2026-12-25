proc staticLiteralTag(tc: TypeChecker, e: Expr): (bool, string) =
  case e.kind
  of ekIdent:
    let (ok, info) = tc.scope.lookupSym(e.identName)
    if ok and info.typ.kind == tkEnum and e.identName in info.typ.enumMembers:
      return (true, e.identName)
  of ekDot:
    if e.dotTarget.kind == ekIdent and e.dotTarget.identName in tc.types:
      let et = tc.types[e.dotTarget.identName]
      if et.kind == tkEnum and e.dotField in et.enumMembers:
        return (true, e.dotField)
    if e.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.identName)
      if mods.len > 0:
        let (ok, info) = tc.lookupQualifiedSym(mods, e.dotField)
        if ok and info.typ.kind == tkEnum and e.dotField in info.typ.enumMembers:
          return (true, e.dotField)
    if e.dotTarget.kind == ekDot and e.dotTarget.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.dotTarget.identName)
      if mods.len > 0:
        let (okT, et) = lookupModuleType(mods, e.dotTarget.dotField)
        if okT and et.kind == tkEnum and e.dotField in et.enumMembers:
          return (true, e.dotField)
  of ekInt: return (true, $e.intVal)
  of ekBool: return (true, $e.boolVal)
  else: discard
  (false, "")

# ---- overloading, converters, func purity ----
var lastCandInfo: SymInfo        # the overload chosen by the last successful userProcAccepts
var lastCandArgs: seq[Expr]      # CONTRACT(userProcAccepts->callers): the arguments of that overload in parameter order

const impureBuiltins = ["readLine", "readKey", "readPassword", "sh", "shOut", "shExec", "sleep",
  "readFile", "writeFile", "appendFile", "readLines", "writeLines", "copyFile", "moveFile",
  "removeFile", "createDir", "removeDir", "fileExists", "dirExists", "listFiles", "listDir",
  "walkFiles", "getEnv", "putEnv", "getCurrentDir", "setCurrentDir", "args", "quit", "findExe",
  "fileSize", "fileMtime", "walkDirRec", "parseArgs", "startProcess", "startShell", "running",
  "wait", "exitCode", "pid", "readStdout", "readStderr", "readStdoutAll", "readStderrAll",
  "writeStdin", "closeStdin", "kill", "terminate", "close", "loadHtml",
  "readBytes", "writeBytes", "appendBytes", "openStream", "flush", "atEnd", "getPosition", "setPosition", "seek",
  "streamSize", "readStreamBytes", "readStreamStr", "readStreamLine", "readStreamAllBytes", "writeStreamBytes", "writeStreamStr",
  "randomize", "rand", "sample", "shuffle"]

proc checkFuncBuiltin(tc: TypeChecker, name: string, line: int) =
  if tc.curIsFunc and name in impureBuiltins:
    cfail("TypeError", "a 'func' cannot call '" & name & "' (side effect)", line, tc.curFile)

proc sigKey(t: NType): string =
  result = ""
  for p in t.procParams:
    result.add((if p.isVar: "var " else: "") & $p.typ & ";")

# Every proc called `name` visible from the current scope (inner scopes first).
proc addProcsFrom(res: var seq[SymInfo], s: TypeScope, name: string) =
  var here: seq[SymInfo]
  if name in s.overloads: here = s.overloads[name]
  elif name in s.syms: here = @[s.syms[name]]
  for c in here:
    if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst: continue
    var dup = false
    for o in res:
      if sigKey(o.typ) == sigKey(c.typ): dup = true
    if not dup: res.add(c)

proc collectProcCandidates(tc: TypeChecker, name: string): seq[SymInfo] =
  var cur = tc.scope
  var root: TypeScope = nil
  while not cur.isNil:
    var here: seq[SymInfo]
    if name in cur.overloads: here = cur.overloads[name]
    elif name in cur.syms: here = @[cur.syms[name]]
    for c in here:
      if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst:
        if here.len == 1: return result        # a non-proc symbol of that name hides outer procs
        continue
      var dup = false
      for o in result:
        if sigKey(o.typ) == sigKey(c.typ): dup = true
      if not dup: result.add(c)
    root = cur
    cur = cur.parent
  # INVARIANT: lookup funnel (19.2) — imported procs come after every local one; a local proc with the same
  # signature shadows the imported one (sigKey de-duplication). Imported non-procs never hide procs.
  if root.isNil or root.homeModule.isNil: return
  # NOTE(design): an imported proc is dropped only when it is the same declaration (global slot) or when a LOCAL proc
  # has its signature; equal signatures from two modules both stay and tie in overloadScore ("ambiguous call").
  let nLocal = result.len
  let imps = root.homeModule.activeImports
  for i in countdown(imps.high, 0):
    if not imps[i].importAllows(name): continue
    let ms = imps[i].modInfo.exportScope()
    var here: seq[SymInfo]
    if name in ms.overloads: here = ms.overloads[name]
    elif name in ms.syms: here = @[ms.syms[name]]
    for c in here:
      if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst: continue
      var dup = false
      for oi, o in result:
        if o.isGlobal and c.isGlobal and o.slot == c.slot: dup = true
        elif oi < nLocal and sigKey(o.typ) == sigKey(c.typ): dup = true
      if not dup: result.add(c)
  # NOTE(design): like Nim's open symbols, a generic body may call procs/operators of the module that
  # instantiates it (variables and constants of that module stay invisible).
  var src = root.homeModule.mixinFrom
  var seen = @[root.homeModule]
  while not src.isNil and src notin seen:
    result.addProcsFrom(src.scope, name)
    for i in countdown(src.activeImports.high, 0):
      if src.activeImports[i].importAllows(name):
        result.addProcsFrom(src.activeImports[i].modInfo.exportScope(), name)
    seen.add(src)
    src = src.mixinFrom

# Higher = better match: exact parameter types beat `any`/nil, unused default parameters cost a point.
proc overloadScore(fnT: NType, args: seq[Expr]): int =
  for i in 0 ..< args.len:
    let pt = fnT.procParams[i].typ
    let at = args[i].typ
    if at.isNil: continue
    if pt.kind == tkAny or at.kind == tkAny or at.kind == tkNil: result += 1
    elif sameType(pt, at): result += 3
  result -= (fnT.procParams.len - args.len)

# Declares a proc symbol. A second proc of the same name in the same scope becomes an overload;
# the same signature replaces the earlier definition (REPL redefinition).
proc declareProcSym(tc: TypeChecker, name: string, fnT: NType): (bool, int) =
  var existing: seq[SymInfo]
  if name in tc.scope.overloads:
    existing = tc.scope.overloads[name]
  elif name in tc.scope.syms:
    let old = tc.scope.syms[name]
    if not old.typ.isNil and old.typ.kind == tkProc and not old.isEnumConst: existing = @[old]
  let res = tc.allocVarSlot(name, fnT, false)
  if existing.len > 0:
    let newInfo = tc.scope.syms[name]
    let key = sigKey(fnT)
    var list: seq[SymInfo]
    var replaced = false
    for old in existing:
      if sigKey(old.typ) == key:
        list.add(newInfo)
        replaced = true
      else:
        list.add(old)
    if not replaced: list.add(newInfo)
    tc.scope.overloads[name] = list
  res

# ---- sized numeric types (section 21): literal coercion and wrap-around ----
# NOTE(design): like intLitToFloat, an int LITERAL (`5`, `-5`, `0xFF`) converts where a sized integer is expected (`var b: byte = 255`,
# `b + 1`, `b == 0xFF`, `f(255)`), and an int or float literal where a float32 is expected; a non-literal never converts (`int(b)`, `byte(i)`
# are explicit). An int literal outside the range of the type is a TypeError. `litFitsDeep` is pure (used while an overload is chosen, rule 4
# of section 10); `litToSized` rewrites the literal in place and is called only after the choice.
proc intLitValue(e: Expr): (bool, int) =
  if e.kind == ekInt: return (true, e.intVal)
  if e.kind == ekUnary and e.unOp == "-" and e.unExpr.kind == ekInt: return (true, -e.unExpr.intVal)
  (false, 0)

proc sizedIntRange(t: NType): (int, int) =
  if t.intBits >= 64:
    # uint64: an int literal reaches high(int) only; the value lives in an int slot
    if t.isUnsigned: return (0, high(int))
    return (low(int), high(int))
  if t.isUnsigned: return (0, (1 shl t.intBits) - 1)
  (-(1 shl (t.intBits - 1)), (1 shl (t.intBits - 1)) - 1)

proc floatLitShape(e: Expr): bool =
  e.kind in {ekInt, ekFloat} or (e.kind == ekUnary and e.unOp == "-" and e.unExpr.kind in {ekInt, ekFloat})

proc litFitsDeep(e: Expr, t: NType): bool =
  if e.isNil or t.isNil: return false
  if isSizedInt(t):
    let (ok, v) = intLitValue(e)
    if not ok: return false
    let (lo, hi) = sizedIntRange(t)
    return v >= lo and v <= hi
  if isSizedFloat(t): return floatLitShape(e)
  if t.kind == tkSeq and e.kind == ekSeqLit:
    for it in e.seqItems:
      if not litFitsDeep(it, t.seqElem): return false
    return true
  false

# the literal `x` (int or float) becomes a float32 literal
proc f32Lit(x: Expr, t: NType) =
  let fv = (if x.kind == ekInt: float(x.intVal) else: x.floatVal)
  let fl = Expr(line: x.line, kind: ekFloat, floatVal: float(float32(fv)), typ: t)
  x[] = fl[]

# Rewrites literal `e` (in place) to the sized type `t`; false when `e` is not such a literal. A seq literal converts item by item.
proc litToSized(tc: TypeChecker, e: Expr, t: NType): bool =
  if e.isNil or t.isNil: return false
  if isSizedInt(t):
    let (ok, v) = intLitValue(e)
    if not ok: return false
    let (lo, hi) = sizedIntRange(t)
    if v < lo or v > hi:
      cfail("TypeError", "integer literal " & $v & " is out of range for " & $t & " (" & $lo & ".." & $hi & ")", e.line, tc.curFile)
    e.typ = t
    if e.kind == ekUnary: e.unExpr.typ = t
    return true
  if isSizedFloat(t):
    if not floatLitShape(e): return false
    if e.kind == ekUnary:
      f32Lit(e.unExpr, t)
      e.typ = t
    else:
      f32Lit(e, t)
    return true
  if t.kind == tkSeq and e.kind == ekSeqLit:
    if not litFitsDeep(e, t): return false
    for it in e.seqItems: discard tc.litToSized(it, t.seqElem)
    e.typ = t
    return true
  false

# NOTE(design) (21.8 round B): arithmetic on a sized type is computed on the 64-bit slot and the result is wrapped back into the type, like
# Nim's `-d:danger` build. The node stays ekUnary / ekBinary, typed `t`; `wrapBits` / `wrapUns` tell the VM (`evalWrapped`, 14) how to
# wrap. checkExpr clears `wrapBits` before it checks such a node again.
proc wrapSized(e: Expr, t: NType) =
  e.typ = t
  if t.kind == tkFloat:
    e.wrapBits = -32'i8
    e.wrapUns = false
  else:
    e.wrapBits = int8(t.intBits)
    e.wrapUns = t.isUnsigned

# NOTE(design) (rev 96): uint64 lives in a signed 64-bit slot. The operations whose result depends on the sign (`<` `<=` `>` `>=`, `div`,
# `mod`, `/`) are rewritten here, with existing fast ops or the internal builtins u64div / u64mod / u64float (13; like timeAdd they are not
# typed in 09, so they have no BuiltinDocs row), so the VM and the enums stay untouched (R9). `+ - * and or xor shl shr` and `==` / `!=`
# give the right bit pattern in the signed slot and need nothing.
proc isU64(t: NType): bool = not t.isNil and t.kind == tkInt and t.isUnsigned and t.intBits >= 64

# `x xor low(int)`: flipping the sign bit turns the unsigned order of two uint64 into the signed order of their slots
proc flipSignBit(x: Expr): Expr =
  Expr(line: x.line, kind: ekBinary, binOp: "xor", fastOp: fboXorInt, binLeft: x,
       binRight: Expr(line: x.line, kind: ekInt, intVal: low(int), typ: tInt), typ: tInt)

# the uint64 expression `x` as a float (unsigned value)
proc u64ToFloatNode(x: Expr): Expr =
  Expr(line: x.line, kind: ekCall, callTarget: Expr(line: x.line, kind: ekIdent, identName: "u64float"), callArgs: @[x], typ: tFloat)

# index into tc.convs of a converter `actual -> expected`, or -1
proc findConverter(tc: TypeChecker, actual, expected: NType): int =
  if actual.isNil or expected.isNil or tc.convs.len == 0: return -1
  for i in 0 ..< tc.convs.len:
    let ft = tc.convs[i].info.typ
    if ft.procParams.len == 1 and sameType(ft.procParams[0].typ, actual) and
       sameType(ft.procRet, expected) and not sameType(actual, expected):
      return i
  -1

proc checkProcCallSig(tc: TypeChecker, fnT: NType, args: seq[Expr], line: int, label: string) =
  var minArgs = 0
  for p in fnT.procParams:
    if not p.hasDefault: inc minArgs
  if args.len < minArgs or args.len > fnT.procParams.len:
    cfail("TypeError", label & " expects " & $minArgs &
          (if minArgs != fnT.procParams.len: ".." & $fnT.procParams.len else: "") &
          " arg(s), got " & $args.len, line, tc.curFile)
  for i, a in args:
    hintLambda(a, fnT.procParams[i].typ)
    let at = tc.checkExpr(a)
    if not sameType(fnT.procParams[i].typ, at) and
       (fnT.procParams[i].isVar or (tc.findConverter(at, fnT.procParams[i].typ) < 0 and
                                    not litFitsDeep(a, fnT.procParams[i].typ))):
      cfail("TypeError", "Argument " & $(i+1) & " of " & label & " expects " &
            $fnT.procParams[i].typ & ", got " & $at, line, tc.curFile)
    if fnT.procParams[i].isVar and not tc.isMutableLVal(a):
      cfail("TypeError", "Argument " & $(i+1) & " of " & label &
            " is 'var' parameter and requires a mutable variable", line, tc.curFile)

# Named arguments: puts `args` (positional) and `named` into parameter order for the callee `params`.
# A skipped parameter is filled with its default expression. Raises a TypeError when a name is unknown, given
# twice, or a skipped parameter has no default. Pure: it does not touch the AST nodes it was given.
proc arrangeNamedArgs(tc: TypeChecker, params: seq[ProcParamType], args: seq[Expr],
                      named: seq[tuple[name: string, val: Expr]], line: int, label: string): seq[Expr] =
  if args.len > params.len:
    cfail("TypeError", label & " expects at most " & $params.len & " arg(s), got " & $args.len,
          line, tc.curFile)
  var slots = newSeq[Expr](params.len)
  for i in 0 ..< args.len: slots[i] = args[i]
  var hi = args.len - 1
  for na in named:
    var idx = -1
    for i in 0 ..< params.len:
      if params[i].name == na.name:
        idx = i
        break
    if idx < 0:
      cfail("TypeError", label & " has no parameter named '" & na.name & "'", line, tc.curFile)
    if not slots[idx].isNil:
      cfail("TypeError", "Parameter '" & na.name & "' of " & label & " is given more than once",
            line, tc.curFile)
    slots[idx] = na.val
    if idx > hi: hi = idx
  for i in 0 .. hi:
    if slots[i].isNil:
      if not params[i].hasDefault or params[i].defaultExpr.isNil:
        cfail("TypeError", "Missing argument '" & params[i].name & "' in call of " & label,
              line, tc.curFile)
      slots[i] = params[i].defaultExpr
  result = slots[0 .. hi]

# ---- named arguments for builtins ----
# Parameter names and defaults are read from the `sig` text of the builtin's BuiltinDocs row.
type
  BuiltinParamInfo = object
    name: string
    hasDefault: bool
    defaultText: string        # source text of the default value; "" when the parameter has none

# Directory of absFile with symlinks resolved (the file and every parent directory). Falls back to the path as
# given when it cannot be resolved (missing file, permissions). Used by 10 (getScrLibPath) and 25 (getScriptPath).
# Note: on Windows expandFilename does not resolve symlinks/junctions, so both variants usually agree there.
proc realDirOf(absFile: string): string =
  try: parentDir(expandFilename(absFile))
  except OSError: parentDir(normalizedPath(absFile))

# CONTRACT(10->16): defined in 16 (BuiltinDocs lives there); forward-declared because 16 comes after 10.
proc nashBuiltinParamInfo(name: string): seq[BuiltinParamInfo]

# Builtins with special typing (no positional parameter list to arrange into) or that are not plain calls.
const builtinNoNamed = ["newException", "getCurrentException", "getCurrentExceptionMsg", "fromJson",
                        "initHashSet", "initOrderedSet", "mitems", "mpairs", "mvalues"]

proc builtinAcceptsNamed(name: string): bool =
  name notin builtinNoNamed and nashBuiltinParamInfo(name).len > 0

# Arranges `args` + `named` into the positional order of builtin `name`. Skipped parameters in the middle get their
# default (parsed from the sig text). With soft = true a failure returns @[] instead of raising (a user proc of the
# same name exists, so its own error message stays the better one). A success is never empty (a named argument exists).
proc arrangeBuiltinNamed(tc: TypeChecker, name: string, args: seq[Expr],
                         named: seq[tuple[name: string, val: Expr]], line: int, soft: bool): seq[Expr] =
  var ps: seq[ProcParamType]
  for pi in nashBuiltinParamInfo(name):
    var d: Expr = nil
    if pi.hasDefault and pi.defaultText.len > 0:
      var dp = Parser(toks: tokenize(pi.defaultText, ""), pos: 0, file: "")
      d = dp.parseExpr()
    ps.add(ProcParamType(name: pi.name, hasDefault: pi.hasDefault, defaultExpr: d))
  try:
    result = tc.arrangeNamedArgs(ps, args, named, line, "'" & name & "'")
  except NashCompileError:
    if not soft: raise
    result = @[]

# Like Nim's overload resolution: a user proc whose signature accepts the call wins over a
# builtin of the same name; otherwise the builtin (if any) is used.
# ---- generics (monomorphization) ----
type
  GenCand = object                 # one applicable generic proc template with its inferred type arguments
    tmpl: Stmt
    names: seq[string]
    types: seq[NType]
    fnT: NType

type
  CheckerSnapshot = object
    scope: TypeScope
    curProcId, curLocalCount, loopDepth, blockDepth: int
    curRet: NType
    curIsIter, curIsFunc, iterCallOk, iterCallSeen: bool
    blockLabels: seq[string]
    exprBlockStack: seq[tuple[loopBase: int, labelBase: int]]
    fnStack: seq[tuple[procId: int, usesUp: bool]]

proc snapshotChecker(tc: TypeChecker): CheckerSnapshot =
  CheckerSnapshot(scope: tc.scope, curProcId: tc.curProcId, curLocalCount: tc.curLocalCount,
                  loopDepth: tc.loopDepth, blockDepth: tc.blockDepth, curRet: tc.curRet,
                  curIsIter: tc.curIsIter, curIsFunc: tc.curIsFunc, iterCallOk: tc.iterCallOk,
                  iterCallSeen: tc.iterCallSeen, blockLabels: tc.blockLabels,
                  exprBlockStack: tc.exprBlockStack, fnStack: tc.fnStack)

proc enterGlobalContext(tc: TypeChecker) =
  tc.scope = tc.globalScope
  tc.curProcId = 0
  tc.curLocalCount = 0
  tc.curRet = nil
  tc.curIsIter = false
  tc.curIsFunc = false
  tc.iterCallOk = false
  tc.iterCallSeen = false
  tc.loopDepth = 0
  tc.blockDepth = 0
  tc.blockLabels = @[]
  tc.exprBlockStack = @[]
  tc.fnStack = @[]

proc restoreChecker(tc: TypeChecker, s: CheckerSnapshot) =
  tc.scope = s.scope
  tc.curProcId = s.curProcId
  tc.curLocalCount = s.curLocalCount
  tc.loopDepth = s.loopDepth
  tc.blockDepth = s.blockDepth
  tc.curRet = s.curRet
  tc.curIsIter = s.curIsIter
  tc.curIsFunc = s.curIsFunc
  tc.iterCallOk = s.iterCallOk
  tc.iterCallSeen = s.iterCallSeen
  tc.blockLabels = s.blockLabels
  tc.exprBlockStack = s.exprBlockStack
  tc.fnStack = s.fnStack

# Binds type parameter names to concrete types (as ordinary type names); returns the shadowed entries.
proc bindTypeParams(tc: TypeChecker, names: seq[string], types: seq[NType]): seq[NType] =
  for i in 0 ..< names.len:
    result.add(tc.types.getOrDefault(names[i]))
    tc.types[names[i]] = types[i]

proc unbindTypeParams(tc: TypeChecker, names: seq[string], saved: seq[NType]) =
  for i in 0 ..< names.len:
    if saved[i].isNil: tc.types.del(names[i])
    else: tc.types[names[i]] = saved[i]

type
  HomeContext = object
    switched: bool
    home, module, mixinFrom: ModuleInfo
    globalScope: TypeScope
    file: string

# INVARIANT: every enterHome has a matching leaveHome (use `finally`); tc.scope is restored by the caller.
proc enterHome(tc: TypeChecker, home: ModuleInfo): HomeContext =
  if home.isNil or home == tc.curModule: return
  result = HomeContext(switched: true, home: home, module: tc.curModule, mixinFrom: home.mixinFrom,
                       globalScope: tc.globalScope, file: tc.curFile)
  home.mixinFrom = tc.curModule
  tc.curModule = home
  tc.globalScope = home.scope
  tc.curFile = home.absPath

proc leaveHome(tc: TypeChecker, c: HomeContext) =
  if not c.switched: return
  c.home.mixinFrom = c.mixinFrom
  tc.curModule = c.module
  tc.globalScope = c.globalScope
  tc.curFile = c.file

# The module that declared a generic template; nil for an unnamed main script / the REPL.
proc homeOfGenericType(tc: TypeChecker, name: string, tmpl: Stmt): ModuleInfo =
  for m in tc.modules.values:
    if m.genericTypes.getOrDefault(name) == tmpl: return m
  nil

proc homeOfGenericProc(tc: TypeChecker, tmpl: Stmt): ModuleInfo =
  for m in tc.modules.values:
    for t in m.genericProcs.getOrDefault(tmpl.procName):
      if t == tmpl: return m
  nil

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int, tmpl: Stmt = nil): NType =
  var tmpl = tmpl
  if tmpl.isNil:
    if name notin tc.genericTypes:
      cfail("TypeError", "'" & name & "' is not a generic type", line, tc.curFile)
    tmpl = tc.genericTypes[name]
  if args.len != tmpl.tdGenericParams.len:
    cfail("TypeError", "Generic type '" & name & "' expects " & $tmpl.tdGenericParams.len &
          " type argument(s), got " & $args.len, line, tc.curFile)
  var mangled = name & "["
  for i in 0 ..< args.len:
    if i > 0: mangled.add(", ")
    mangled.add($args[i])
  mangled.add("]")
  if mangled in tc.types: return tc.types[mangled]
  let inst = Stmt()
  inst[] = tmpl[]
  inst.tdName = mangled
  inst.tdGenericParams = @[]
  let snap = tc.snapshotChecker()
  let ctx = tc.enterHome(tc.homeOfGenericType(name, tmpl))
  tc.enterGlobalContext()
  let saved = tc.bindTypeParams(tmpl.tdGenericParams, args)
  try:
    tc.checkStmt(inst)
  finally:
    tc.unbindTypeParams(tmpl.tdGenericParams, saved)
    tc.restoreChecker(snap)
    tc.leaveHome(ctx)
  let t = tc.types[mangled]
  if t.kind == tkObject:
    t.objGenName = name
    t.objGenArgs = args
  t

# Unifies a parameter type (syntax) with an argument type, filling in the type parameters.
proc unifyTypeNode(tc: TypeChecker, tn: TypeNode, t: NType, gnames: seq[string],
                   binds: var Table[string, NType]): bool =
  if tn.isNil or t.isNil: return true
  case tn.kind
  of tnNamed:
    if tn.tnArgs.len == 0:
      if tn.tnModule.len == 0 and tn.tnName in gnames:
        if tn.tnName in binds: return sameType(binds[tn.tnName], t)
        binds[tn.tnName] = t
      return true
    if tn.tnName in ["HashSet", "OrderedSet", "set"] and tn.tnArgs.len == 1 and tn.tnName notin tc.genericTypes:
      if t.kind != tkTable or not t.tabIsSet: return false
      return tc.unifyTypeNode(tn.tnArgs[0], t.tabKey, gnames, binds)
    if t.kind != tkObject or t.objGenName != tn.tnName or t.objGenArgs.len != tn.tnArgs.len: return false
    for i in 0 ..< tn.tnArgs.len:
      if not tc.unifyTypeNode(tn.tnArgs[i], t.objGenArgs[i], gnames, binds): return false
    return true
  of tnSeq:
    if t.kind != tkSeq: return false
    return tc.unifyTypeNode(tn.tnSeqElem, t.seqElem, gnames, binds)
  of tnTable:
    if t.kind != tkTable: return false
    return tc.unifyTypeNode(tn.tnTabKey, t.tabKey, gnames, binds) and
           tc.unifyTypeNode(tn.tnTabVal, t.tabVal, gnames, binds)
  of tnTuple:
    if t.kind != tkTuple or t.tupFields.len != tn.tnTupFields.len: return false
    for i in 0 ..< tn.tnTupFields.len:
      if not tc.unifyTypeNode(tn.tnTupFields[i].typ, t.tupFields[i].typ, gnames, binds): return false
    return true
  of tnProc:
    if t.kind != tkProc or t.procParams.len != tn.tnProcParams.len: return false
    for i in 0 ..< tn.tnProcParams.len:
      if not tc.unifyTypeNode(tn.tnProcParams[i].typ, t.procParams[i].typ, gnames, binds): return false
    return tc.unifyTypeNode(tn.tnProcRet, t.procRet, gnames, binds)
  else:
    return true

proc satisfiesConstraint(tc: TypeChecker, cons: seq[string], t: NType): bool =
  for c in cons:
    if c == "SomeInteger":
      if t.kind == tkInt: return true
    elif c == "SomeFloat":
      if t.kind == tkFloat: return true
    elif c == "SomeNumber":
      if t.kind in {tkInt, tkFloat}: return true
    elif c == "Ordinal":
      if t.kind in {tkInt, tkEnum, tkBool}: return true
    elif c in tc.types and sameType(tc.types[c], t):
      return true
  false

# Can the generic proc `tmpl` be called with `args`? Infers the type arguments and builds the signature.
proc inferGenericCall(tc: TypeChecker, tmpl: Stmt, args: seq[Expr], line: int, gc: var GenCand): bool =
  let names = tmpl.procGenericNames
  var binds = initTable[string, NType]()
  if tc.explicitName == tmpl.procName:
    if tc.explicitTypeArgs.len != names.len: return false
    for i in 0 ..< names.len: binds[names[i]] = tc.explicitTypeArgs[i]
  if args.len > tmpl.procParams.len: return false
  var lamArgs: seq[int]          # untyped lambdas wait until the other arguments have bound their type parameters
  for i in 0 ..< args.len:
    if args[i].isUntypedLambda():
      lamArgs.add(i)
      continue
    var at: NType = nil
    try:
      at = tc.checkExpr(args[i])
    except NashCompileError:
      return false
    if at.isNil or at.kind == tkNil: continue
    if not tc.unifyTypeNode(tmpl.procParams[i].typ, at, names, binds): return false
  for li in lamArgs:
    # proc(a: T): R  with T already bound: resolve the parameter types, check the lambda, unify its type to bind R
    let ptn = tmpl.procParams[li].typ
    if ptn.isNil or ptn.kind != tnProc or ptn.tnProcParams.len != args[li].lamParams.len: return false
    var bnames: seq[string]
    var btypes: seq[NType]
    for n in names:
      if n in binds:
        bnames.add(n)
        btypes.add(binds[n])
    var lamTypes: seq[NType]
    let savedB = tc.bindTypeParams(bnames, btypes)
    let lamCtx = tc.enterHome(tc.homeOfGenericProc(tmpl))
    try:
      for pp in ptn.tnProcParams: lamTypes.add(tc.resolveType(pp.typ))
    except NashCompileError:
      return false
    finally:
      tc.leaveHome(lamCtx)
      tc.unbindTypeParams(bnames, savedB)
    hintLambdaTypes(args[li], lamTypes)
    var lamT: NType = nil
    try:
      lamT = tc.checkExpr(args[li])
    except NashCompileError:
      return false
    if not tc.unifyTypeNode(ptn, lamT, names, binds): return false
  var types: seq[NType]
  for n in names:
    if n notin binds: return false
    types.add(binds[n])
  for i in 0 ..< names.len:
    if i < tmpl.procGenericConstraints.len and tmpl.procGenericConstraints[i].len > 0:
      if not tc.satisfiesConstraint(tmpl.procGenericConstraints[i], types[i]): return false
  var fnT: NType = nil
  let saved = tc.bindTypeParams(names, types)
  let sigCtx = tc.enterHome(tc.homeOfGenericProc(tmpl))
  try:
    var pTypes: seq[ProcParamType]
    for p in tmpl.procParams:
      pTypes.add(ProcParamType(name: p.name, typ: tc.resolveType(p.typ), isVar: p.isVar,
                               hasDefault: not p.defaultExpr.isNil, defaultExpr: p.defaultExpr))
    fnT = NType(kind: tkProc, procParams: pTypes, procRet: tc.resolveType(tmpl.procRet),
                procIsIter: tmpl.procIsIter, procIsPure: tmpl.procIsFunc)
  except NashCompileError:
    return false
  finally:
    tc.leaveHome(sigCtx)
    tc.unbindTypeParams(names, saved)
  try:
    tc.checkProcCallSig(fnT, args, line, "'" & tmpl.procName & "'")
  except NashCompileError:
    return false
  gc = GenCand(tmpl: tmpl, names: names, types: types, fnT: fnT)
  true

# Type-checks a fresh copy of the generic proc with the type parameters bound; the copy is defined
# (as a normal global proc) right before the statement that needed it.
proc genericInstKey(gc: GenCand): string =
  result = sigKey(gc.fnT) & "->" & $gc.fnT.procRet
  for t in gc.types: result.add("|" & $t)

proc instantiateGenericProc(tc: TypeChecker, gc: GenCand, line: int): SymInfo =
  let instKey = genericInstKey(gc)
  for inst in gc.tmpl.procInst:
    if inst.key == instKey:
      return SymInfo(typ: gc.fnT, mutable: false, isGlobal: true, slot: inst.slot)
  let snap = tc.snapshotChecker()
  let ctx = tc.enterHome(tc.homeOfGenericProc(gc.tmpl))
  var fresh: Stmt
  var info: SymInfo
  try:
    fresh = reparseGeneric(gc.tmpl.procGenericId, tc.curFile)
    fresh.procGenericNames = @[]
    fresh.procGenericConstraints = @[]
    tc.enterGlobalContext()
    let saved = tc.bindTypeParams(gc.names, gc.types)
    let savedSem = semIndex
    semIndex = nil
    try:
      tc.checkStmt(fresh)
    finally:
      semIndex = savedSem
      tc.unbindTypeParams(gc.names, saved)
      tc.restoreChecker(snap)
    info = tc.globalScope.syms[fresh.procName]
    gc.tmpl.procInst.add((slot: info.slot, key: instKey))
  finally:
    tc.leaveHome(ctx)
  tc.pendingInst.add(fresh)
  info

# Every exported proc called `name` in `mods` (used by qualified calls `mod.f(...)`).
proc collectModuleProcCandidates(mods: seq[ModuleInfo], name: string): seq[SymInfo] =
  for i in countdown(mods.high, 0):
    let es = mods[i].exportScope()
    var here: seq[SymInfo]
    if name in es.overloads: here = es.overloads[name]
    elif name in es.syms: here = @[es.syms[name]]
    for c in here:
      if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst: continue
      var dup = false
      for o in result:
        if o.isGlobal and c.isGlobal and o.slot == c.slot: dup = true
      if not dup: result.add(c)

# Generic proc templates called `name` declared in `mods`.
proc collectModuleGenericProcs(mods: seq[ModuleInfo], name: string): seq[Stmt] =
  for i in countdown(mods.high, 0):
    if name in mods[i].genericProcs:
      for tmpl in mods[i].genericProcs[name]:
        result.add(tmpl)

proc userProcAccepts(tc: TypeChecker, name: string, args: seq[Expr], line: int,
                     named: seq[tuple[name: string, val: Expr]] = @[],
                     mods: seq[ModuleInfo] = @[]): (bool, NType) =
  let isExplicit = tc.explicitName == name
  let cands = if isExplicit: newSeq[SymInfo]()
              elif mods.len > 0: collectModuleProcCandidates(mods, name)
              else: tc.collectProcCandidates(name)
  let tmpls = if mods.len > 0: collectModuleGenericProcs(mods, name) else: tc.genericProcs.getOrDefault(name)
  if cands.len == 0 and tmpls.len == 0:
    if isExplicit:
      tc.explicitName = ""
      tc.explicitTypeArgs = @[]
    return (false, nil)
  var accepted: seq[SymInfo]
  var acceptedGen: seq[GenCand]
  var acceptedArgs: seq[seq[Expr]]      # parallel to `accepted`: the arguments in that candidate's parameter order
  let savedSem = semIndex
  if cands.len + tmpls.len > 1: semIndex = nil
  try:
    for c in cands:
      try:
        var cargs = args
        if named.len > 0: cargs = tc.arrangeNamedArgs(c.typ.procParams, args, named, line, "'" & name & "'")
        tc.checkProcCallSig(c.typ, cargs, line, "'" & name & "'")
        accepted.add(c)
        acceptedGen.add(GenCand())
        acceptedArgs.add(cargs)
      except NashCompileError:
        discard
    for tmpl in tmpls:
      var gc: GenCand
      var gargs = args
      var arranged = true
      if named.len > 0:
        var gparams: seq[ProcParamType]
        for gp in tmpl.procParams:
          gparams.add(ProcParamType(name: gp.name, hasDefault: not gp.defaultExpr.isNil, defaultExpr: gp.defaultExpr))
        try:
          gargs = tc.arrangeNamedArgs(gparams, args, named, line, "'" & name & "'")
        except NashCompileError:
          arranged = false
      if arranged and tc.inferGenericCall(tmpl, gargs, line, gc):
        var dupe = false
        for c in accepted:
          if sigKey(c.typ) == sigKey(gc.fnT): dupe = true     # an existing overload / instance wins
        if not dupe:
          accepted.add(SymInfo(typ: gc.fnT))
          acceptedGen.add(gc)
          acceptedArgs.add(gargs)
  finally:
    semIndex = savedSem
  if tc.explicitName == name:
    tc.explicitName = ""
    tc.explicitTypeArgs = @[]
  if accepted.len == 0: return (false, nil)
  var bestIdx = 0
  if accepted.len > 1:
    var bestScore = low(int)
    var tie = false
    for i in 0 ..< accepted.len:
      var sc = overloadScore(accepted[i].typ, acceptedArgs[i])
      if not acceptedGen[i].tmpl.isNil: dec sc          # a non-generic overload wins a tie
      if sc > bestScore:
        bestScore = sc
        bestIdx = i
        tie = false
      elif sc == bestScore:
        tie = true
    if tie:
      cfail("TypeError", "ambiguous call to '" & name & "': several overloads match equally well", line, tc.curFile)
  var best = accepted[bestIdx]
  if not acceptedGen[bestIdx].tmpl.isNil:
    best = tc.instantiateGenericProc(acceptedGen[bestIdx], line)
  if tc.curIsFunc and not best.typ.procIsPure:
    cfail("TypeError", "a 'func' can only call other funcs: '" & name &
          "' is not a func (it may have side effects)", line, tc.curFile)
  if best.typ.procIsIter:
    if not tc.iterCallOk:
      cfail("TypeError", "iterator '" & name & "' can only be used in a 'for' loop", line, tc.curFile)
    tc.iterCallOk = false
    tc.iterCallSeen = true
  lastCandInfo = best
  lastCandArgs = acceptedArgs[bestIdx]
  if not semIndex.isNil:
    for i, a in lastCandArgs:
      let isVar = i < best.typ.procParams.len and best.typ.procParams[i].isVar
      if cands.len + tmpls.len > 1 or isVar:
        if isVar: inc semIndex.writeDepth
        try: discard tc.checkExpr(a)
        finally:
          if isVar: dec semIndex.writeDepth
  return (true, best.typ.procRet)

# ---- value-producing tail statements (`if` / `case` / `try`) of a block expression ----
# These run AFTER the statement was type-checked: they read the types the checker
# stored on the tail expressions and flag those expressions (Stmt.isValue) so that
# the VM keeps their value.  Returns (type, alwaysLeaves).
proc joinTailTypes(tc: TypeChecker, parts: seq[(NType, bool)], what: string,
                   line: int): (NType, bool) =
  var res: NType = nil
  for p in parts:
    if p[1]: continue                      # this branch always leaves (raise/return/...)
    if res.isNil: res = p[0]
    elif not sameType(res, p[0]):
      cfail("TypeError", "'" & what & "' expression branches have mismatched types: " &
            $res & " vs " & $p[0], line, tc.curFile)
  if res.isNil: return (tVoid, true)
  (res, false)

proc stmtsTailType(tc: TypeChecker, stmts: seq[Stmt]): (NType, bool) =
  if stmts.len == 0: return (tVoid, false)
  let st = stmts[^1]
  case st.kind
  of skGroup:
    return tc.stmtsTailType(st.grpStmts)
  of skExpr:
    st.isValue = true
    if st.exprStmt.typ.isNil: return (tVoid, false)
    return (st.exprStmt.typ, false)
  of skRaise, skReturn, skBreak, skContinue:
    return (tVoid, true)
  of skIf:
    if st.ifElse.len == 0: return (tVoid, false)     # `if` without `else` has no value
    var parts: seq[(NType, bool)]
    for br in st.ifBranches: parts.add(tc.stmtsTailType(br.body))
    parts.add(tc.stmtsTailType(st.ifElse))
    return tc.joinTailTypes(parts, "if", st.line)
  of skCase:
    var parts: seq[(NType, bool)]
    for br in st.caseBranches: parts.add(tc.stmtsTailType(br.body))
    if st.caseElse.len > 0: parts.add(tc.stmtsTailType(st.caseElse))
    let caseRes = tc.joinTailTypes(parts, "case", st.line)
    if caseRes[0].kind != tkVoid and st.caseElse.len == 0 and
       not (not st.caseExpr.typ.isNil and st.caseExpr.typ.kind == tkEnum):
      cfail("TypeError", "'case' expression must have an 'else' branch (not all cases are covered)",
            st.line, tc.curFile)
    return caseRes
  of skTry:
    var parts: seq[(NType, bool)]
    parts.add(tc.stmtsTailType(st.tryBody))
    if st.hasExcept: parts.add(tc.stmtsTailType(st.exceptBody))
    for br in st.excMore: parts.add(tc.stmtsTailType(br.body))
    return tc.joinTailTypes(parts, "try", st.line)
  else:
    return (tVoid, false)

# ---- implicit result: `if` / `case` / `try` as the LAST statement of a proc body ----
# Runs AFTER the statement was type-checked (it only reads types stored on the exprs).
# 0 = not a value tail, 1 = yields a value of `retT`, 2 = always leaves (raise / return)
proc tailValueKind(st: Stmt, retT: NType): int

proc tailValueKindSeq(stmts: seq[Stmt], retT: NType): int =
  if stmts.len == 0: return 0
  tailValueKind(stmts[^1], retT)

proc tailValueKind(st: Stmt, retT: NType): int =
  case st.kind
  of skGroup:
    return tailValueKindSeq(st.grpStmts, retT)
  of skExpr:
    let x = st.exprStmt
    if x.kind == ekCall and not x.callUser and x.callTarget.kind == ekIdent and x.callTarget.identName == "quit":
      return 2                             # never comes back, like `raise`
    let t = x.typ
    if t.isNil or t.kind == tkVoid: return 0
    if sameType(retT, t): return 1
    return 0
  of skRaise, skReturn:
    return 2
  of skIf:
    if st.ifElse.len == 0: return 0
    var anyValue = false
    for br in st.ifBranches:
      let k = tailValueKindSeq(br.body, retT)
      if k == 0: return 0
      if k == 1: anyValue = true
    let ke = tailValueKindSeq(st.ifElse, retT)
    if ke == 0: return 0
    if ke == 1: anyValue = true
    return (if anyValue: 1 else: 2)
  of skCase:
    let ct = st.caseExpr.typ
    let exhaustive = st.caseElse.len > 0 or (not ct.isNil and ct.kind == tkEnum)
    if not exhaustive: return 0
    var anyValue = false
    for br in st.caseBranches:
      let k = tailValueKindSeq(br.body, retT)
      if k == 0: return 0
      if k == 1: anyValue = true
    if st.caseElse.len > 0:
      let ke = tailValueKindSeq(st.caseElse, retT)
      if ke == 0: return 0
      if ke == 1: anyValue = true
    return (if anyValue: 1 else: 2)
  of skTry:
    var anyValue = false
    let kb = tailValueKindSeq(st.tryBody, retT)
    if kb == 0: return 0
    if kb == 1: anyValue = true
    if st.hasExcept:
      let ke = tailValueKindSeq(st.exceptBody, retT)
      if ke == 0: return 0
      if ke == 1: anyValue = true
    for br in st.excMore:
      let km = tailValueKindSeq(br.body, retT)
      if km == 0: return 0
      if km == 1: anyValue = true
    return (if anyValue: 1 else: 2)
  else:
    return 0

proc applyTailReturn(stmts: var seq[Stmt]) =
  if stmts.len == 0: return
  let st = stmts[^1]
  case st.kind
  of skGroup:
    applyTailReturn(st.grpStmts)
  of skExpr:
    stmts[^1] = Stmt(line: st.line, kind: skReturn, retExpr: st.exprStmt)
  of skIf:
    for bi in 0 ..< st.ifBranches.len: applyTailReturn(st.ifBranches[bi].body)
    applyTailReturn(st.ifElse)
  of skCase:
    for bi in 0 ..< st.caseBranches.len: applyTailReturn(st.caseBranches[bi].body)
    applyTailReturn(st.caseElse)
  of skTry:
    applyTailReturn(st.tryBody)
    if st.hasExcept: applyTailReturn(st.exceptBody)
    for bi in 0 ..< st.excMore.len: applyTailReturn(st.excMore[bi].body)
  else: discard

# Rewrites the value-producing leaves of the tail statement into `return <expr>`.
proc convertTailValue(stmts: var seq[Stmt], retT: NType) =
  if stmts.len > 0 and tailValueKind(stmts[^1], retT) == 1:
    applyTailReturn(stmts)

# Read-only. The type of the first value-producing tail leaf (inside a complete if / exhaustive case / try)
# that does not match `retT`, or nil. Mirrors the shape rules of tailValueKind; void/nil leaves are ignored.
proc tailMismatch(st: Stmt, retT: NType): NType
proc tailMismatchSeq(stmts: seq[Stmt], retT: NType): NType =
  if stmts.len == 0: return nil
  tailMismatch(stmts[^1], retT)

proc tailMismatch(st: Stmt, retT: NType): NType =
  case st.kind
  of skGroup:
    return tailMismatchSeq(st.grpStmts, retT)
  of skExpr:
    let t = st.exprStmt.typ
    if t.isNil or t.kind in {tkVoid, tkNil} or sameType(retT, t): return nil
    return t
  of skIf:
    if st.ifElse.len == 0: return nil
    for br in st.ifBranches:
      let r = tailMismatchSeq(br.body, retT)
      if not r.isNil: return r
    return tailMismatchSeq(st.ifElse, retT)
  of skCase:
    let ct = st.caseExpr.typ
    if not (st.caseElse.len > 0 or (not ct.isNil and ct.kind == tkEnum)): return nil
    for br in st.caseBranches:
      let r = tailMismatchSeq(br.body, retT)
      if not r.isNil: return r
    return tailMismatchSeq(st.caseElse, retT)
  of skTry:
    var r = tailMismatchSeq(st.tryBody, retT)
    if not r.isNil: return r
    if st.hasExcept:
      r = tailMismatchSeq(st.exceptBody, retT)
      if not r.isNil: return r
    for br in st.excMore:
      r = tailMismatchSeq(br.body, retT)
      if not r.isNil: return r
    return nil
  else:
    return nil

# ---- a tail value that would be dropped ----
# The first value leaf of a tail statement, or nil. Only meaningful when tailValueKind is 0: convertTailValue then
# rewrites nothing, so every such value would be lost. A shell statement that gives an exit code is not counted.
proc droppedTailValue(st: Stmt): Expr
proc droppedTailValueSeq(stmts: seq[Stmt]): Expr =
  if stmts.len == 0: return nil
  droppedTailValue(stmts[^1])

proc droppedTailValue(st: Stmt): Expr =
  case st.kind
  of skGroup:
    return droppedTailValueSeq(st.grpStmts)
  of skExpr:
    let x = st.exprStmt
    if x.typ.isNil or x.typ.kind in {tkVoid, tkNil}: return nil
    if x.kind == ekShell and x.shMode == smExitCode: return nil
    return x
  of skIf:
    for br in st.ifBranches:
      let r = droppedTailValueSeq(br.body)
      if not r.isNil: return r
    return droppedTailValueSeq(st.ifElse)
  of skCase:
    for br in st.caseBranches:
      let r = droppedTailValueSeq(br.body)
      if not r.isNil: return r
    return droppedTailValueSeq(st.caseElse)
  of skTry:
    var r = droppedTailValueSeq(st.tryBody)
    if not r.isNil: return r
    if st.hasExcept:
      r = droppedTailValueSeq(st.exceptBody)
      if not r.isNil: return r
    for br in st.excMore:
      r = droppedTailValueSeq(br.body)
      if not r.isNil: return r
    return nil
  else:
    return nil

# RULE(dropped tail value): in a proc / lambda with a result type, a value in tail position is either returned or an
# error (as in Nim). Call it before convertTailValue.
proc checkTailNotDropped(tc: TypeChecker, stmts: seq[Stmt], retT: NType) =
  if stmts.len == 0 or tailValueKind(stmts[^1], retT) != 0: return
  let x = droppedTailValue(stmts[^1])
  if x.isNil: return
  if not sameType(retT, x.typ):
    cfail("TypeError", "Return type mismatch: expected " & $retT & ", got " & $x.typ, x.line, tc.curFile)
  cfail("TypeError", "Value of type " & $x.typ & " is not used: the trailing 'if' / 'case' / 'try' does not give a value " &
        "on every path (add 'else', or use 'return', 'result =' or 'discard')", x.line, tc.curFile)

# ---- exceptions: built-in hierarchy (child, parent); parents are listed before children ----
const builtinExcDefs = [
  ("CatchableError", "Exception"), ("Defect", "Exception"),
  ("IOError", "CatchableError"), ("EOFError", "IOError"),
  ("OSError", "CatchableError"), ("LibraryError", "OSError"),
  ("ValueError", "CatchableError"), ("JsonParsingError", "ValueError"),
  ("KeyError", "CatchableError"), ("ResourceExhaustedError", "CatchableError"),
  ("ArithmeticDefect", "Defect"), ("DivByZeroDefect", "ArithmeticDefect"),
  ("OverflowDefect", "ArithmeticDefect"), ("IndexDefect", "Defect"),
  ("FieldDefect", "Defect"), ("RangeDefect", "Defect"), ("AssertionDefect", "Defect"),
  ("NilAccessDefect", "Defect"), ("ReraiseDefect", "Defect")
]

# true when `t` is `name` or inherits from it (walks `object of Parent` links)
proc excParentChainHas(t: NType, name: string): bool =
  var cur = t
  while not cur.isNil and cur.kind == tkObject:
    if cur.objName == name: return true
    cur = cur.objParent
  false

proc isExcType(t: NType): bool =
  not t.isNil and t.kind == tkObject and excParentChainHas(t, "Exception")

proc ensureExcTypes(tc: TypeChecker) =
  if "Exception" in tc.types: return
  tc.types["Exception"] = NType(kind: tkObject, objName: "Exception", isRef: true,
                                objFields: @[ObjectFieldDef(name: "msg", typ: tStr)])
  for (n, parent) in builtinExcDefs:
    let pt = tc.types[parent]
    tc.types[n] = NType(kind: tkObject, objName: n, isRef: true, objParent: pt, objFields: pt.objFields)
  tc.types["IndexError"] = tc.types["IndexDefect"]

# Resolves an identifier node to a specific symbol (also used to pick one overload).
proc bindIdent(tc: TypeChecker, e: Expr, info: SymInfo) =
  if info.isEnumConst:
    e.vaKind = vaEnumConst
    e.vaSlot = info.slot
    e.vaEnumType = info.typ
  elif info.isGlobal:
    e.vaKind = vaGlobal
    e.vaSlot = info.slot
  elif info.ownerProcId == tc.curProcId:
    e.vaKind = vaLocal
    e.vaSlot = info.slot
  else:
    e.vaKind = vaOuterLocal
    e.vaSlot = info.slot
    e.vaOwnerProc = info.ownerProcId
    var fi = tc.fnStack.len - 1
    while fi >= 0 and tc.fnStack[fi].procId != info.ownerProcId:
      tc.fnStack[fi].usesUp = true
      dec fi
  if tc.curIsFunc and not info.isEnumConst and not info.typ.isNil and info.typ.kind != tkProc and
     info.mutable and (info.isGlobal or info.ownerProcId != tc.curProcId):
    cfail("TypeError", "a 'func' cannot use the mutable variable '" & e.identName &
          "' from outside (side effect)", e.line, tc.curFile)
  e.typ = info.typ
  if not semIndex.isNil: semBind(tc, e, info)

# Wraps expression `e` (in place) into a call of converter number `ci`.
proc wrapConversion(tc: TypeChecker, e: Expr, ci: int, expected: NType) =
  let orig = Expr()
  orig[] = e[]
  let callee = Expr(line: e.line, kind: ekIdent, identName: tc.convs[ci].name)
  tc.bindIdent(callee, tc.convs[ci].info)
  let node = Expr(line: e.line, kind: ekCall, callTarget: callee, callArgs: @[orig],
                  callUser: true, typ: expected)
  e[] = node[]

# true when `e` (of type `actual`) can be used where `expected` is required; applies a converter if needed
proc coerceTo(tc: TypeChecker, e: Expr, actual, expected: NType): bool =
  if sameType(expected, actual): return true
  if tc.litToSized(e, expected): return true         # section 21: `var b: byte = 255`, `var xs: seq[byte] = @[1, 2]`
  let ci = tc.findConverter(actual, expected)
  if ci < 0: return false
  tc.wrapConversion(e, ci, expected)
  true

# After an overload was chosen: wrap the arguments that need a converter.
proc applyArgConversions(tc: TypeChecker, fnT: NType, args: seq[Expr]) =
  for i in 0 ..< min(args.len, fnT.procParams.len):
    let pt = fnT.procParams[i]
    if pt.isVar: continue
    let at = args[i].typ
    if not at.isNil and not sameType(pt.typ, at):
      let ci = tc.findConverter(at, pt.typ)
      if ci >= 0: tc.wrapConversion(args[i], ci, pt.typ)
      else: discard tc.litToSized(args[i], pt.typ)       # section 21: `f(255)` for `f(b: byte)`

# ---- explicit type arguments:  Box[int](...)   identity[int](4)   Pair[int, string](...) ----
proc typeArgsFromExpr(tc: TypeChecker, e: Expr): seq[NType]

proc exprToType(tc: TypeChecker, e: Expr): NType =
  if e.kind == ekDot and e.dotTarget.kind == ekIdent:
    return tc.resolveQualifiedType(e.dotTarget.identName, e.dotField, @[], e.line)
  if e.kind == ekIndex and e.idxTarget.kind == ekDot and e.idxTarget.dotTarget.kind == ekIdent:
    return tc.resolveQualifiedType(e.idxTarget.dotTarget.identName, e.idxTarget.dotField,
                                   tc.typeArgsFromExpr(e.idxExpr), e.line)
  case e.kind
  of ekIdent:
    if e.identName in tc.genericTypes and e.identName notin tc.types:
      cfail("TypeError", "Generic type '" & e.identName & "' needs type arguments", e.line, tc.curFile)
    if e.identName notin tc.types:
      cfail("TypeError", "Unknown type '" & e.identName & "'", e.line, tc.curFile)
    tc.requireNativeType(e.identName, e.line)
    return tc.types[e.identName]
  of ekIndex:
    if e.idxTarget.kind == ekIdent:
      let gname = e.idxTarget.identName
      let targs = tc.typeArgsFromExpr(e.idxExpr)
      if gname == "seq" and targs.len == 1: return NType(kind: tkSeq, seqElem: targs[0])
      if gname == "Table" and targs.len == 2: return NType(kind: tkTable, tabKey: targs[0], tabVal: targs[1])
      if gname in tc.genericTypes: return tc.instantiateGenericType(gname, targs, e.line)
    cfail("TypeError", "Invalid type argument", e.line, tc.curFile)
  else:
    cfail("TypeError", "Invalid type argument", e.line, tc.curFile)

proc typeArgsFromExpr(tc: TypeChecker, e: Expr): seq[NType] =
  if e.kind == ekTupleLit:
    for it in e.tupItems: result.add(tc.exprToType(it.val))
  else:
    result.add(tc.exprToType(e))

# ---- operator overloading: operators are procs named after the operator ----
# Rewrites node `e` (in place) into the call `name(args)` bound to the overload chosen by userProcAccepts.
proc rewriteToUserCall(tc: TypeChecker, e: Expr, name: string, args: seq[Expr], retT: NType) =
  let callee = Expr(line: e.line, kind: ekIdent, identName: name)
  tc.bindIdent(callee, lastCandInfo)
  tc.applyArgConversions(lastCandInfo.typ, args)
  let node = Expr(line: e.line, kind: ekCall, callTarget: callee, callArgs: args, callUser: true, typ: retT)
  e[] = node[]

proc tryUserBinary(tc: TypeChecker, e: Expr): bool =
  let op = e.binOp
  if op in ["..", "..<", "of"]: return false
  let args = @[e.binLeft, e.binRight]
  let (ok, rt) = tc.userProcAccepts(op, args, e.line)
  if ok:
    tc.rewriteToUserCall(e, op, args, rt)
    return true
  case op
  of ">", ">=":
    let base = if op == ">": "<" else: "<="
    let swapped = @[e.binRight, e.binLeft]
    let (ok2, rt2) = tc.userProcAccepts(base, swapped, e.line)
    if ok2:
      tc.rewriteToUserCall(e, base, swapped, rt2)
      return true
  of "!=":
    let (ok2, rt2) = tc.userProcAccepts("==", args, e.line)
    if ok2:
      let inner = Expr(line: e.line, kind: ekBinary, binOp: "==", binLeft: e.binLeft, binRight: e.binRight)
      tc.rewriteToUserCall(inner, "==", args, rt2)
      e[] = Expr(line: e.line, kind: ekUnary, unOp: "not", unExpr: inner, typ: tBool)[]
      return true
  of "in", "notin":
    let cargs = @[e.binRight, e.binLeft]
    let (ok2, rt2) = tc.userProcAccepts("contains", cargs, e.line)
    if ok2:
      if op == "in":
        tc.rewriteToUserCall(e, "contains", cargs, rt2)
      else:
        let inner = Expr(line: e.line, kind: ekBinary, binOp: "in", binLeft: e.binLeft, binRight: e.binRight)
        tc.rewriteToUserCall(inner, "contains", cargs, rt2)
        e[] = Expr(line: e.line, kind: ekUnary, unOp: "not", unExpr: inner, typ: tBool)[]
      return true
  else: discard
  false

proc tryUserUnary(tc: TypeChecker, e: Expr): bool =
  let args = @[e.unExpr]
  let (ok, rt) = tc.userProcAccepts(e.unOp, args, e.line)
  if ok:
    tc.rewriteToUserCall(e, e.unOp, args, rt)
    return true
  false

proc tryUserIndex(tc: TypeChecker, e: Expr): bool =
  let args = @[e.idxTarget, e.idxExpr]
  let (ok, rt) = tc.userProcAccepts("[]", args, e.line)
  if ok:
    tc.rewriteToUserCall(e, "[]", args, rt)
    return true
  false

# `echo x` / `&"{x}"`: use a user-defined `$` for the value if there is one
proc tryUserStringify(tc: TypeChecker, a: Expr) =
  let orig = Expr()
  orig[] = a[]
  let (ok, rt) = tc.userProcAccepts("$", @[orig], a.line)
  if ok: tc.rewriteToUserCall(a, "$", @[orig], rt)

# NOTE(design): Nim converts an int LITERAL where a float is expected (`x * 2`, `100 / 2 / 2`, `t += 1`); a non-literal int never does.
# Rewrites the literal (also `-3`) into a float literal in place; returns false when `e` is not an int literal.
proc intLitToFloat(e: Expr): bool =
  if e.kind == ekInt:
    let fl = Expr(line: e.line, kind: ekFloat, floatVal: float(e.intVal), typ: tFloat)
    e[] = fl[]
    return true
  if e.kind == ekUnary and e.unOp == "-" and e.unExpr.kind == ekInt:
    discard intLitToFloat(e.unExpr)
    e.typ = tFloat
    return true
  false

# ==============================================================================
# Section 25, round T2b: template expansion (D2-D7, D11). A template is source, not code: a call of one is replaced IN PLACE by its
# expansion = the tokens of the template body with the tokens of the arguments pasted in (D3, D5), parsed again (07) and checked like
# hand-written code. The VM never sees a template. No hygiene yet (T3): the names a body declares leak into the caller's scope.
# ==============================================================================
type
  TmplArg = object
    name: string            # "" = positional
    toks: seq[Token]
    isBlock: bool           # T4: trailing `:` block argument (statements; valid only for an `untyped` parameter at statement start)

const MaxTemplateDepth = 100

# A copy of `t` that carries `line` (D11: every token of an expansion has the line of the CALL, so every error points there).
proc retoken(t: Token, line: int): Token =
  when t is ref:
    result = Token()
    result[] = t[]
  else:
    result = t
  result.line = line

# T10 (D17): is `p` the `varargs[untyped]` parameter of a template? (07 accepts no other `varargs`.)
proc tmplIsVariadic(p: ParamDecl): bool =
  not p.typ.isNil and p.typ.kind == tnNamed and p.typ.tnModule.len == 0 and p.typ.tnName == "varargs"

# The name of a template parameter's type when it is a plain name (`untyped`, `typed`, `int`, ...); "" for a composite type.
proc tmplTypeName(p: ParamDecl): string =
  if p.typ.isNil: result = "untyped"
  elif tmplIsVariadic(p): result = "untyped"      # T10: a variadic parameter counts as `untyped` everywhere
  elif p.typ.kind == tnNamed: result = p.typ.tnName
  else: result = ""

# T12 (D19): is `p` a `typedesc` parameter of a template? The argument is a type (`mk(int, a)`); see `tmplTypedescType`.
proc tmplIsTypedesc(p: ParamDecl): bool =
  not p.typ.isNil and p.typ.kind == tnNamed and p.typ.tnModule.len == 0 and p.typ.tnArgs.len == 0 and p.typ.tnName == "typedesc"

proc tmplHasTypedesc(t: Stmt): bool =
  for p in t.procParams:
    if tmplIsTypedesc(p): return true

# T7: the text of a parameter type that needs no type resolution (the type of a generic template mentions `T`, which means nothing
# outside a call). The names in `gnames` are written as `$0`, `$1`, ... so that `[T](x: seq[T])` and `[U](x: seq[U])` have one key.
proc tmplTypeNodeText(tn: TypeNode, gnames: seq[string]): string =
  if tn.isNil: return "untyped"
  case tn.kind
  of tnNamed:
    var gi = -1
    if tn.tnModule.len == 0 and tn.tnArgs.len == 0:
      for k in 0 ..< gnames.len:
        if gnames[k] == tn.tnName: gi = k
    if gi >= 0:
      result = "$" & $gi
    else:
      result = (if tn.tnModule.len > 0: tn.tnModule & "." else: "") & tn.tnName
      if tn.tnArgs.len > 0:
        var a: seq[string]
        for x in tn.tnArgs: a.add(tmplTypeNodeText(x, gnames))
        result.add("[" & a.join(", ") & "]")
  of tnSeq:
    result = "seq[" & tmplTypeNodeText(tn.tnSeqElem, gnames) & "]"
  of tnTable:
    result = "Table[" & tmplTypeNodeText(tn.tnTabKey, gnames) & ", " & tmplTypeNodeText(tn.tnTabVal, gnames) & "]"
  of tnTuple:
    var a: seq[string]
    for f in tn.tnTupFields: a.add((if f.name.len > 0: f.name & ": " else: "") & tmplTypeNodeText(f.typ, gnames))
    result = "tuple[" & a.join(", ") & "]"
  of tnProc:
    var a: seq[string]
    for f in tn.tnProcParams: a.add((if f.isVar: "var " else: "") & tmplTypeNodeText(f.typ, gnames))
    result = "proc(" & a.join(", ") & ")"
    if not tn.tnProcRet.isNil and not (tn.tnProcRet.kind == tnNamed and tn.tnProcRet.tnName == "void"):
      result.add(": " & tmplTypeNodeText(tn.tnProcRet, gnames))
  of tnEnum: result = "enum"
  of tnObject: result = "object"
  if tn.isRef: result = "ref " & result

# `[T, U: A | B]` text of the type parameters of a generic template (`?name`, error messages) (T9).
proc tmplGenericsText(names: seq[string], cons: seq[seq[string]]): string =
  var parts: seq[string]
  for i in 0 ..< names.len:
    parts.add(names[i] & (if i < cons.len and cons[i].len > 0: ": " & cons[i].join(" | ") else: ""))
  "[" & parts.join(", ") & "]"

proc tmplSigKey(tc: TypeChecker, s: Stmt): string =
  for p in s.procParams:
    let tn = tmplTypeName(p)
    if tmplIsVariadic(p):
      result.add("*...;")
    elif tmplIsTypedesc(p):
      result.add("typedesc;")
    elif tn in ["untyped", "typed"]:
      result.add("*;")
    elif s.procTmplGenerics.len > 0:
      result.add(tmplTypeNodeText(p.typ, s.procTmplGenerics) & ";")
    else:
      try: result.add($tc.resolveType(p.typ) & ";")
      except NashCompileError: result.add(tn & ";")
  # T9: `[T: SomeInteger]` and `[T: SomeFloat]` are two overloads, not one signature that the second replaces
  for cs in s.procTmplConstraints:
    result.add("[" & cs.join("|") & "]")

proc tmplSigStr(tc: TypeChecker, t: Stmt): string =
  var parts: seq[string]
  for p in t.procParams:
    var tn = tmplTypeName(p)
    if tmplIsVariadic(p): tn = "varargs[untyped]"
    elif tn.len == 0:
      if t.procTmplGenerics.len > 0:
        tn = tmplTypeNodeText(p.typ, @[])
      else:
        try: tn = $tc.resolveType(p.typ)
        except NashCompileError: tn = "?"
    var s = p.name & ": " & tn
    if p.defaultSrc.len > 0: s &= " = " & p.defaultSrc
    parts.add(s)
  result = t.procName & (if t.procTmplGenerics.len > 0: tmplGenericsText(t.procTmplGenerics, t.procTmplConstraints) else: "") &
           "(" & parts.join(", ") & ")"

# The tokens `srcTokens[stream][lo ..< hi]` (a small copy: the stream itself is never copied).
proc srcSlice(stream, lo, hi: int): seq[Token] =
  result = newSeqOfCap[Token](hi - lo)
  for i in lo ..< hi: result.add(srcTokens[stream][i])

# The arguments in `toks[lo ..< hi]`, cut at the top-level commas (D3). `name = value` is a named argument, and so is `name: value`
# in a parenthesised call. A trailing comma leaves no empty argument.
proc splitTemplateArgs(toks: seq[Token], lo, hi: int, colonNamed: bool, line: int, file: string): seq[TmplArg] =
  var depth = 0
  var start = lo
  var segs: seq[(int, int)]
  for i in lo ..< hi:
    case toks[i].kind
    of tokLParen, tokLBracket, tokLBrace: inc depth
    of tokRParen, tokRBracket, tokRBrace: dec depth
    of tokComma:
      if depth == 0:
        segs.add((start, i))
        start = i + 1
    else: discard
  if start < hi: segs.add((start, hi))
  for sg in segs:
    let (a, b) = sg
    if b <= a: cfail("ParseError", "empty argument in a template call", line, file)
    var arg = TmplArg(toks: toks[a ..< b])
    if b - a >= 3 and toks[a].kind == tokIdent and
       ((colonNamed and toks[a + 1].kind == tokColon) or (toks[a + 1].kind == tokAssign and toks[a + 1].lexeme == "=")):
      arg = TmplArg(name: toks[a].lexeme, toks: toks[a + 2 ..< b])
    result.add(arg)

# D5: an argument of more than one token is wrapped in `( ... )` when it is pasted, unless it is a plain postfix chain (names, literals,
# dots, calls, indexing) that cannot change the meaning of the body around it; a lambda is never wrapped.
proc tmplNeedsParens(toks: seq[Token]): bool =
  if toks.len <= 1: return false
  var depth = 0
  for t in toks:
    case t.kind
    of tokLParen, tokLBracket, tokLBrace: inc depth
    of tokRParen, tokRBracket, tokRBrace: dec depth
    of tokArrow:
      if depth == 0: return false
    of tokIdent, tokDot, tokInt, tokFloat, tokStr, tokBool, tokNil, tokFmtStr: discard
    else:
      if depth == 0: result = true

# Section 25, round T10 (D17): the index of the `varargs[untyped]` parameter of `t`, or -1.
proc tmplVariadicIdx(t: Stmt): int =
  for i in 0 ..< t.procParams.len:
    if tmplIsVariadic(t.procParams[i]): return i
  -1

# CONTRACT(T10): every place that maps call arguments onto the parameters of a template (`expandTemplateStmts`, `tmplMapArgs`,
# `matchTemplateCand`) first calls this. The positional arguments from the variadic parameter on become ONE positional argument whose
# tokens are the arguments with the commas kept (an argument of several tokens is put in ( ) on its own), so the mappers below see an
# ordinary call. No surplus argument leaves the variadic parameter unfilled: the mappers read that as "empty". `why` is set (and the
# input returned) when the call cannot work: a `:` block for a template whose LAST parameter is the variadic one.
proc tmplFoldVarargs(t: Stmt, args: seq[TmplArg], why: var string): seq[TmplArg] =
  let v = tmplVariadicIdx(t)
  if v < 0: return args
  let np = t.procParams.len
  var nPos = 0
  var mergedAt = -1
  var merged: seq[Token]
  for a in args:
    if a.isBlock:
      if v == np - 1:
        why = "a ':' block cannot be given: the last parameter '" & t.procParams[v].name & "' is varargs"
        return args
      result.add(a)
    elif a.name.len > 0:
      result.add(a)
    elif nPos < v:
      result.add(a)
      inc nPos
    else:
      inc nPos
      let ln = a.toks[0].line
      if mergedAt < 0:
        mergedAt = result.len
        result.add(TmplArg())
      else:
        merged.add(Token(kind: tokComma, lexeme: ",", line: ln))
      if tmplNeedsParens(a.toks):
        merged.add(Token(kind: tokLParen, lexeme: "(", line: ln))
        for x in a.toks: merged.add(x)
        merged.add(Token(kind: tokRParen, lexeme: ")", line: ln))
      else:
        for x in a.toks: merged.add(x)
  if mergedAt >= 0: result[mergedAt].toks = merged

# The tokens of the body of template `t` (25.9, T2a note 1): a block body loses its leading NEWLINE INDENT and its closing DEDENT.
proc templateBodyTokens(t: Stmt): seq[Token] =
  let src = templateSources[t.procTemplateId]
  var lo = 0
  var hi = src.len
  if hi >= 2 and src[0].kind == tokNewline and src[1].kind == tokIndent:
    lo = 2
    while hi > lo and src[hi - 1].kind == tokNewline: dec hi
    if hi > lo and src[hi - 1].kind == tokDedent: dec hi
  for i in lo ..< hi: result.add(src[i])

# ==============================================================================
# Section 25, round T3: hygiene (D9). The names a template body DECLARES (var / let / const, `for` variables, `except e`, local proc
# names, lambda parameters) get a fresh name `_tm<N>_<name>` per expansion, so they can neither capture nor hide a name of the caller.
# The renaming is done on the tokens of the BODY before the arguments are pasted: an identifier of an argument is never touched.
# NOTE(design): the declared names come from a scan of the body TOKENS, not from the AST of the declaration-time parse: a token scan
# also sees the declarations inside expressions (lambda parameters, statement-list expressions, `try` / `case` / `if` used as values).
# ==============================================================================
type
  TmplDecls = object
    names: seq[string]       # every name the body declares (parameters included; `templateRenames` removes them)
    declAt: seq[int]         # the token indexes where a name is declared: renamed whatever the position rule says
    inject: seq[string]      # names with `{.inject.}` on a declaration
    gensym: seq[string]      # names with `{.gensym.}` on a declaration
    protect: seq[string]     # parameter names of local named procs: a call may name them, so they are never renamed

var tmplHygieneSeq = 0       # the N of `_tm<N>_x`: counts the expansions that renamed something; never reset (a REPL rollback keeps it)

# `body[i]` is `{.`: the pragma names up to the closing `.}` are added to `names`; returns the index after `.}`. When there is no
# pragma list at `i`, nothing is added and `i` itself is returned.
proc tmplPragmaAt(body: seq[Token], i: int, names: var seq[string]): int =
  if i >= body.len or not (body[i].kind == tokLBrace and body[i].lexeme == "{."): return i
  var j = i + 1
  while j < body.len and not (body[j].kind == tokRBrace and body[j].lexeme == ".}"):
    if body[j].kind == tokIdent: names.add(body[j].lexeme)
    inc j
  result = min(j + 1, body.len)

proc tmplAddDecl(d: var TmplDecls, name: string, at: int, prag: seq[string]) =
  d.declAt.add(at)
  if name notin d.names: d.names.add(name)
  if "inject" in prag and name notin d.inject: d.inject.add(name)
  if "gensym" in prag and name notin d.gensym: d.gensym.add(name)

# The positions of the parameter names of the bracketed list that opens at `body[openIdx]`: the identifier right after the opening
# bracket and after every comma of the outermost level (`(a, b: int, c: seq[int] = f(1, 2))` gives a, b, c). `closeIdx` receives the
# index of the matching closing bracket (`body.len` when there is none).
proc tmplParamPositions(body: seq[Token], openIdx: int, closeIdx: var int): seq[int] =
  var depth = 0
  var expectName = false
  var j = openIdx
  closeIdx = body.len
  while j < body.len:
    let k = body[j].kind
    if k == tokLParen or k == tokLBracket or k == tokLBrace:
      inc depth
      if depth == 1: expectName = true
    elif k == tokRParen or k == tokRBracket or k == tokRBrace:
      dec depth
      if depth <= 0:
        closeIdx = j
        break
    elif depth == 1:
      if k == tokIdent and expectName:
        result.add(j)
        expectName = false
      elif k == tokComma: expectName = true
      else: expectName = false
    inc j

# The index of the opening bracket that matches the closing bracket at `body[closeIdx]` (-1 when there is none).
proc tmplOpenBefore(body: seq[Token], closeIdx: int): int =
  var depth = 0
  var j = closeIdx
  while j >= 0:
    let k = body[j].kind
    if k == tokRParen or k == tokRBracket or k == tokRBrace: inc depth
    elif k == tokLParen or k == tokLBracket or k == tokLBrace:
      dec depth
      if depth == 0: return j
    dec j
  result = -1

# Where a name list starts after the `var` / `let` / `const` at `body[kw]`: the next token, or, in the indented block form, the first
# token of every line of the block (`var` NEWLINE INDENT `a = 1` NEWLINE `b = 2` DEDENT).
proc tmplDeclStarts(body: seq[Token], kw: int): seq[int] =
  let n = body.len
  if kw + 2 < n and body[kw + 1].kind == tokNewline and body[kw + 2].kind == tokIndent:
    var ind = 0
    var br = 0
    var lineStart = false
    var j = kw + 1
    while j < n:
      let kj = body[j].kind
      if kj == tokIndent:
        inc ind
        if ind == 1: lineStart = true
      elif kj == tokDedent:
        dec ind
        if ind <= 0: break
        if ind == 1: lineStart = true
      elif kj == tokNewline:
        if ind == 1 and br == 0: lineStart = true
      else:
        if lineStart and ind == 1 and br == 0: result.add(j)
        lineStart = false
        if kj == tokLParen or kj == tokLBracket or kj == tokLBrace: inc br
        elif kj == tokRParen or kj == tokRBracket or kj == tokRBrace: dec br
      inc j
  elif kw + 1 < n:
    result.add(kw + 1)

# The names of one declaration list that starts at `body[s]`: `a`, `a*`, `a {.inject.}`, `a, b`, or the tuple pattern `(a, b)`.
proc tmplScanVarNames(body: seq[Token], s: int, d: var TmplDecls) =
  let n = body.len
  var j = s
  if j >= n: return
  if body[j].kind == tokLParen:
    var m = j + 1
    while m < n and body[m].kind != tokRParen and body[m].kind != tokNewline:
      if body[m].kind == tokIdent: d.tmplAddDecl(body[m].lexeme, m, @[])
      inc m
    return
  while j < n and body[j].kind == tokIdent:
    let nameAt = j
    inc j
    var prag: seq[string]
    if j < n and body[j].kind == tokOp and body[j].lexeme == "*":
      prag.add("inject")
      inc j
    j = tmplPragmaAt(body, j, prag)
    d.tmplAddDecl(body[nameAt].lexeme, nameAt, prag)
    if j < n and body[j].kind == tokComma: inc j
    else: break

const tmplInterpKinds = {tokFmtStr, tokShellCode, tokShellOut, tokShellBoth, tokBangOut, tokBangBoth}

proc scanTemplateDecls(body: seq[Token]): TmplDecls

# Collects declarations inside `{expr}` parts of an interpolated string / shell token (`fmt"{xs.map(k => k + 1)}"`, `fmt"{(let z = 1; z)}"`).
# Index offsets in `declAt` stay scoped to that sub-stream; `scanTemplateDecls` only merges `names`, `inject`, `gensym` and `protect`.
proc tmplMergeInterpDecls(raw: string, keepBashDollar: bool, d: var TmplDecls) =
  if '{' notin raw: return
  var i = 0
  while i < raw.len:
    if raw[i] == '{':
      if i + 1 < raw.len and raw[i + 1] == '{':
        i += 2; continue
      if keepBashDollar and i > 0 and raw[i - 1] == '$':
        while i < raw.len and raw[i] != '}': inc i
        if i < raw.len: inc i
        continue
      inc i
      let start = i
      var depth = 1
      while i < raw.len and depth > 0:
        if raw[i] == '{': inc depth
        elif raw[i] == '}': dec depth
        if depth > 0: inc i
      if depth == 0:
        let innerCode = raw[start ..< i].strip()
        inc i
        var exprSrc = innerCode
        if not keepBashDollar:
          try: exprSrc = splitFormatSpec(innerCode, 1, "")[0]
          except NashCompileError: discard
        if exprSrc.len > 0:
          try:
            let sub = scanTemplateDecls(tokenize(exprSrc, "", 1))
            for nm in sub.names:
              if nm notin d.names: d.names.add(nm)
            for nm in sub.inject:
              if nm notin d.inject: d.inject.add(nm)
            for nm in sub.gensym:
              if nm notin d.gensym: d.gensym.add(nm)
            for nm in sub.protect:
              if nm notin d.protect: d.protect.add(nm)
          except NashCompileError:
            discard
      continue
    elif raw[i] == '}' and i + 1 < raw.len and raw[i + 1] == '}':
      i += 2
    else:
      inc i

# Every declaration in the body tokens. Forms: var / let / const (one name, a list, a tuple pattern, the block form), `for a, b in`,
# `except e:` and `except T as e:`, `proc name(...)` (the NAME is declared, its parameters are only `protect`ed), an anonymous `proc (a)`
# and the lambda parameters of `x => ...` and `(a, b) => ...`. Type declarations are not scanned: they keep their names (25.9).
proc scanTemplateDecls(body: seq[Token]): TmplDecls =
  let n = body.len
  var i = 0
  while i < n:
    case body[i].kind
    of tokVar, tokLet, tokConst:
      if not (i > 0 and body[i - 1].kind == tokColon):       # `x: var int` is a type, not a declaration
        for s in tmplDeclStarts(body, i): tmplScanVarNames(body, s, result)
    of tokFor:
      var j = i + 1
      while j < n and body[j].kind != tokIn and body[j].kind != tokNewline and body[j].kind != tokColon:
        if body[j].kind == tokIdent:
          var prag: seq[string]
          let after = tmplPragmaAt(body, j + 1, prag)    # the pragma names are not loop variables
          result.tmplAddDecl(body[j].lexeme, j, prag)
          j = after
        else:
          inc j
    of tokExcept:
      if i + 2 < n and body[i + 1].kind == tokIdent and body[i + 2].kind == tokColon and
         body[i + 1].lexeme.len > 0 and not body[i + 1].lexeme[0].isUpperAscii():
        result.tmplAddDecl(body[i + 1].lexeme, i + 1, @[])   # the legacy form `except e:` (e is the message string)
      else:
        var j = i + 1
        while j + 1 < n and body[j].kind != tokColon and body[j].kind != tokNewline:
          if body[j].kind == tokIdent and body[j].lexeme == "as" and body[j + 1].kind == tokIdent:
            result.tmplAddDecl(body[j + 1].lexeme, j + 1, @[])
          inc j
    of tokProc:
      if body[i].lexeme != "template" and i + 1 < n and not (i > 0 and body[i - 1].kind == tokColon):   # after `:` it is a proc TYPE
        if body[i + 1].kind == tokIdent:
          let nameAt = i + 1
          var j = nameAt + 1
          var prag: seq[string]
          if j < n and body[j].kind == tokOp and body[j].lexeme == "*":
            prag.add("inject")
            inc j
          if j < n and body[j].kind == tokLParen:
            var closeIdx = n
            let poss = tmplParamPositions(body, j, closeIdx)
            for pos in poss:
              if body[pos].lexeme notin result.protect: result.protect.add(body[pos].lexeme)
            j = closeIdx + 1
          while j < n and body[j].kind != tokNewline and not (body[j].kind == tokAssign and body[j].lexeme == "="):
            if body[j].kind == tokLBrace and body[j].lexeme == "{.": j = tmplPragmaAt(body, j, prag)
            else: inc j
          result.tmplAddDecl(body[nameAt].lexeme, nameAt, prag)
        elif body[i + 1].kind == tokLParen:
          var closeIdx = n
          let poss = tmplParamPositions(body, i + 1, closeIdx)
          for pos in poss: result.tmplAddDecl(body[pos].lexeme, pos, @[])
    of tokArrow:
      if body[i].lexeme == "=>" and i > 0:
        if body[i - 1].kind == tokIdent:
          result.tmplAddDecl(body[i - 1].lexeme, i - 1, @[])
        elif body[i - 1].kind == tokRParen:
          let o = tmplOpenBefore(body, i - 1)
          if o >= 0:
            var closeIdx = n
            let poss = tmplParamPositions(body, o, closeIdx)
            for pos in poss: result.tmplAddDecl(body[pos].lexeme, pos, @[])
    of tokFmtStr:
      tmplMergeInterpDecls(body[i].lexeme, false, result)
    of tokShellCode, tokShellOut, tokShellBoth, tokBangOut, tokBangBoth:
      tmplMergeInterpDecls(body[i].lexeme, true, result)
    else: discard
    inc i

# D9: the names to rename. A parameter is replaced by its argument, never renamed; the parameter of a local proc is never renamed.
# A name is renamed when it has `{.gensym.}` on a declaration, or when it has no `{.inject.}` and the template is not `{.dirty.}`.
proc templateRenames(d: TmplDecls, params: seq[string], dirty: bool): seq[string] =
  for nm in d.names:
    if nm in params or nm in d.protect: continue
    var ren = not dirty
    if nm in d.inject: ren = false
    if nm in d.gensym: ren = true
    if ren: result.add(nm)

# Section 25, round T8 (D15): renders a slice of tokens back to Nash source so `renameTemplateBody` and `substituteTemplateBody` can
# rewrite `{expr}` inside `tokFmtStr` and shell tokens (`parseInterpolatedParts` in 07 re-tokenizes the updated `Token.lexeme`).
proc tmplEscStrLit(s: string): string =
  result = newStringOfCap(s.len + 2)
  result.add('"')
  for c in s:
    case c
    of '\\': result.add("\\\\")
    of '"': result.add("\\\"")
    of '\n': result.add("\\n")
    of '\r': result.add("\\r")
    of '\t': result.add("\\t")
    of '\x1b': result.add("\\e")
    else:
      if ord(c) < 32: result.add("\\x" & toHex(ord(c), 2).toLowerAscii())
      else: result.add(c)
  result.add('"')

proc tmplNeedsBackticks(lex: string): bool =
  if lex.len == 0: return false
  if lex[0] notin {'a'..'z', 'A'..'Z', '_'}: return true
  for c in lex:
    if c notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}: return true
  lex in nashKeywordList

proc tmplIsWordChars(s: string): bool =
  s.len > 0 and s[0] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}

proc tmplIsOpChars(s: string): bool =
  s.len > 0 and s[0] in {'+', '-', '*', '/', '=', '<', '>', '%', '|', '~', '?', '&', '^', '@', '$', '!', '.'}

proc tmplTokText(t: Token): string =
  case t.kind
  of tokStr: tmplEscStrLit(t.lexeme)
  of tokFmtStr: "fmt" & tmplEscStrLit(t.lexeme)
  of tokShellCode: "$" & tmplEscStrLit(t.lexeme)
  of tokShellOut: "$$" & tmplEscStrLit(t.lexeme)
  of tokShellBoth: "$$?" & tmplEscStrLit(t.lexeme)
  of tokBangOut: "!" & t.lexeme
  of tokBangBoth: "!?" & t.lexeme
  of tokLParen: "("
  of tokIdent: (if tmplNeedsBackticks(t.lexeme): "`" & t.lexeme & "`" else: t.lexeme)
  else: t.lexeme

proc tmplTokensToSrc(toks: seq[Token]): string =
  var ind = 0
  var prevKind = tokEof
  var prevTxt = ""
  var atNl = false
  for i in 0 ..< toks.len:
    let t = toks[i]
    case t.kind
    of tokEof: continue
    of tokIndent:
      inc ind
      continue
    of tokDedent:
      if ind > 0: dec ind
      atNl = true
      continue
    of tokNewline:
      if i + 1 < toks.len and toks[i + 1].kind != tokEof:
        atNl = true
      continue
    else: discard
    let txt = tmplTokText(t)
    if result.len > 0:
      if atNl:
        if ind > 0:
          result.add('\n')
          for _ in 0 ..< ind * 2: result.add(' ')
        else:
          result.add("; ")
        atNl = false
      elif t.spBefore:
        result.add(' ')
      elif prevKind == tokStr or (tmplIsWordChars(prevTxt) and tmplIsWordChars(txt)) or
           (tmplIsWordChars(prevTxt) and txt.len > 0 and txt[0] in {'"', '\''}) or
           (tmplIsOpChars(prevTxt) and tmplIsOpChars(txt)) or
           (prevTxt == "{" and txt.startsWith(".")) or
           (prevTxt.endsWith(".") and txt == "}"):
        result.add(' ')
    result.add(txt)
    prevKind = t.kind
    prevTxt = txt

proc renameTemplateBody(body: seq[Token], d: TmplDecls, ren: seq[string], prefix: string): seq[Token]

proc tmplFormatSuffix(mode, prec: int): string =
  if mode < 0: return ""
  let ch = (if mode == 0: 'g' elif mode == 1: 'f' else: 'e')
  ":." & $prec & ch

# Rewrites every `{expr}` inside an interpolated string `raw` by tokenizing `expr`, renaming `ren` with `renameTemplateBody`, and
# rendering back to source while preserving `{{`, `}}`, `${bash}` (when `keepBashDollar`) and `:spec` (`.Nf` / `.Ne` / `.Ng`).
proc tmplRenameInterpStr(raw: string, keepBashDollar: bool, ren: seq[string], prefix: string, line: int): string =
  var i = 0
  while i < raw.len:
    if raw[i] == '{':
      if i + 1 < raw.len and raw[i + 1] == '{':
        result.add("{{"); i += 2; continue
      if keepBashDollar and i > 0 and raw[i - 1] == '$':
        while i < raw.len and raw[i] != '}':
          result.add(raw[i]); inc i
        if i < raw.len: result.add('}'); inc i
        continue
      inc i
      let start = i
      var depth = 1
      while i < raw.len and depth > 0:
        if raw[i] == '{': inc depth
        elif raw[i] == '}': dec depth
        if depth > 0: inc i
      if depth != 0:
        result.add('{')
        result.add(raw[start ..< i])
        break
      let innerCode = raw[start ..< i].strip()
      inc i
      var exprSrc = innerCode
      var fmtMode = -1
      var fmtPrec = 0
      if not keepBashDollar:
        try: (exprSrc, fmtMode, fmtPrec) = splitFormatSpec(innerCode, line, "")
        except NashCompileError: exprSrc = innerCode
      var newInner = innerCode
      if exprSrc.len > 0:
        try:
          var subToks = tokenize(exprSrc, "", line)
          while subToks.len > 0 and subToks[^1].kind in {tokEof, tokNewline}:
            subToks.setLen(subToks.len - 1)
          let subD = scanTemplateDecls(subToks)
          let renToks = renameTemplateBody(subToks, subD, ren, prefix)
          newInner = tmplTokensToSrc(renToks) & tmplFormatSuffix(fmtMode, fmtPrec)
        except NashCompileError:
          discard
      result.add('{')
      result.add(newInner)
      result.add('}')
    elif raw[i] == '}' and i + 1 < raw.len and raw[i + 1] == '}':
      result.add("}}"); i += 2
    else:
      result.add(raw[i]); inc i

# The body with the names of `ren` renamed to `prefix & name`. A declaration position is always renamed. Any other occurrence follows
# the position rule of D9 (the same one `substituteTemplateBody` uses): not after a `.` (a field or method), not when a `:` or `=`
# follows it directly inside `(` (a named argument or an object-construction field, `Point(x: x)` renames only the second `x`).
proc renameTemplateBody(body: seq[Token], d: TmplDecls, ren: seq[string], prefix: string): seq[Token] =
  var isDecl = newSeq[bool](body.len)
  for at in d.declAt: isDecl[at] = true
  var brk: seq[char]
  result = newSeqOfCap[Token](body.len)
  for i in 0 ..< body.len:
    let t = body[i]
    case t.kind
    of tokLParen: brk.add('(')
    of tokLBracket: brk.add('[')
    of tokLBrace: brk.add('{')
    of tokRParen, tokRBracket, tokRBrace:
      if brk.len > 0: brk.setLen(brk.len - 1)
    else: discard
    if t.kind == tokIdent and t.lexeme in ren:
      var doIt = isDecl[i]
      if not doIt:
        let afterDot = i > 0 and body[i - 1].kind == tokDot
        let named = brk.len > 0 and brk[^1] == '(' and i + 1 < body.len and
                    (body[i + 1].kind == tokColon or (body[i + 1].kind == tokAssign and body[i + 1].lexeme == "="))
        doIt = not afterDot and not named
      if doIt:
        var r = retoken(t, t.line)
        r.lexeme = prefix & t.lexeme
        result.add(r)
        continue
    elif t.kind in tmplInterpKinds and '{' in t.lexeme:
      var r = retoken(t, t.line)
      r.lexeme = tmplRenameInterpStr(t.lexeme, t.kind != tokFmtStr, ren, prefix, t.line)
      result.add(r)
      continue
    result.add(t)

# The tokens of the body of template `t` with hygiene applied (the input of `substituteTemplateBody`). Costs one scan of the body.
proc hygienicTemplateBody(t: Stmt): seq[Token] =
  result = templateBodyTokens(t)
  if result.len == 0: return
  var params: seq[string]
  for pd in t.procParams: params.add(pd.name)
  let d = scanTemplateDecls(result)
  let ren = templateRenames(d, params, t.procTemplateDirty)
  if ren.len == 0: return
  inc tmplHygieneSeq
  result = renameTemplateBody(result, d, ren, "_tm" & $tmplHygieneSeq & "_")

# Section 25, T4: the inner statement tokens of a trailing block `srcTokens[stream][lo ..< hi]` (strips the outer NEWLINE + INDENT and
# the matching DEDENT of an indented block, just like `templateBodyTokens`, and drops trailing newlines so the template body's own
# newline / dedent closes the last pasted statement cleanly).
proc templateBlockTokens(stream, lo, hi: int): seq[Token] =
  let src = srcTokens[stream]
  var a = lo
  var b = hi
  if b - a >= 2 and src[a].kind == tokNewline and src[a + 1].kind == tokIndent:
    a += 2
    while b > a and src[b - 1].kind == tokNewline: dec b
    if b > a and src[b - 1].kind == tokDedent: dec b
  while b > a and src[b - 1].kind == tokNewline: dec b
  result = newSeqOfCap[Token](max(0, b - a))
  for i in a ..< b: result.add(src[i])

# Number of open INDENTs minus DEDENTs in `body[0 ..< idx]`.
proc tmplIndentBefore(body: seq[Token], idx: int): int =
  for i in 0 ..< idx:
    if body[i].kind == tokIndent: inc result
    elif body[i].kind == tokDedent and result > 0: dec result

# True when `body[i]` stands as a whole statement of its own (after start / newline / indent / dedent or inline `:`, outside brackets,
# and followed by end / newline / dedent). Any other place (`let x = body`, `echo body`, `f(body)`, `body + 1`) is an expression position.
proc tmplAtStmtStart(body: seq[Token], i: int, inBrk: bool): bool =
  if inBrk: return false
  let okBefore = i == 0 or body[i - 1].kind in {tokNewline, tokIndent, tokDedent, tokColon}
  let okAfter = i + 1 >= body.len or body[i + 1].kind in {tokNewline, tokDedent}
  okBefore and okAfter

proc substituteTemplateBody(body: seq[Token], pasted: Table[string, seq[Token]],
                            blkParams: seq[string], tmplName, file: string, line: int): seq[Token]

# Section 25, round T8 (D15): substitutes `pasted` parameters inside `{expr}` parts of an interpolated string / shell token. A block
# parameter inside `{...}` raises the same TypeError as any other expression position (`cannot be used as an expression`).
proc tmplSubstInterpStr(raw: string, keepBashDollar: bool, pasted: Table[string, seq[Token]],
                        blkParams: seq[string], tmplName, file: string, line: int): string =
  var i = 0
  while i < raw.len:
    if raw[i] == '{':
      if i + 1 < raw.len and raw[i + 1] == '{':
        result.add("{{"); i += 2; continue
      if keepBashDollar and i > 0 and raw[i - 1] == '$':
        while i < raw.len and raw[i] != '}':
          result.add(raw[i]); inc i
        if i < raw.len: result.add('}'); inc i
        continue
      inc i
      let start = i
      var depth = 1
      while i < raw.len and depth > 0:
        if raw[i] == '{': inc depth
        elif raw[i] == '}': dec depth
        if depth > 0: inc i
      if depth != 0:
        cfail("ParseError", "Unclosed '{' in string interpolation", line, file)
      let innerCode = raw[start ..< i].strip()
      inc i
      let innerLine = line + raw[0 ..< start].count('\n')
      let (exprSrc, fmtMode, fmtPrec) = if keepBashDollar: (innerCode, -1, 0)
                                        else: splitFormatSpec(innerCode, innerLine, file)
      var subToks = tokenize(exprSrc, file, line)
      while subToks.len > 0 and subToks[^1].kind in {tokEof, tokNewline}:
        subToks.setLen(subToks.len - 1)
      for st in subToks:
        if st.kind == tokIdent and st.lexeme in blkParams:
          cfail("TypeError", "template '" & tmplName & "': block argument for '" & st.lexeme &
                "' cannot be used as an expression", line, file)
      let substToks = substituteTemplateBody(subToks, pasted, blkParams, tmplName, file, line)
      result.add('{')
      result.add(tmplTokensToSrc(substToks))
      result.add(tmplFormatSuffix(fmtMode, fmtPrec))
      result.add('}')
    elif raw[i] == '}' and i + 1 < raw.len and raw[i + 1] == '}':
      result.add("}}"); i += 2
    else:
      result.add(raw[i]); inc i

# The body with every parameter replaced by its argument tokens (D5, D9 position rule): a name is NOT replaced after a `.` (a field or
# method) or when a `:` / `=` follows it directly inside `(` (a named argument or an object-construction field). A block argument (T4)
# must appear as a standalone statement; in an inline slot (`if c: body`) it is wrapped in NEWLINE INDENT ... DEDENT when multi-statement.
proc substituteTemplateBody(body: seq[Token], pasted: Table[string, seq[Token]],
                            blkParams: seq[string], tmplName, file: string, line: int): seq[Token] =
  var brk: seq[char]
  for i in 0 ..< body.len:
    let t = body[i]
    case t.kind
    of tokLParen: brk.add('(')
    of tokLBracket: brk.add('[')
    of tokLBrace: brk.add('{')
    of tokRParen, tokRBracket, tokRBrace:
      if brk.len > 0: brk.setLen(brk.len - 1)
    else: discard
    if t.kind == tokIdent and t.lexeme in pasted:
      let afterDot = i > 0 and body[i - 1].kind == tokDot
      let named = brk.len > 0 and brk[^1] == '(' and i + 1 < body.len and
                  (body[i + 1].kind == tokColon or (body[i + 1].kind == tokAssign and body[i + 1].lexeme == "="))
      if not afterDot and not named:
        let rep = pasted[t.lexeme]
        if t.lexeme in blkParams:
          if not tmplAtStmtStart(body, i, brk.len > 0):
            cfail("TypeError", "template '" & tmplName & "': block argument for '" & t.lexeme &
                  "' cannot be used as an expression", line, file)
          if rep.len == 0:
            result.add(Token(kind: tokDiscard, lexeme: "discard", line: line, spBefore: t.spBefore))
            continue
          let afterColon = i > 0 and body[i - 1].kind == tokColon
          var multi = false
          for rt in rep:
            if rt.kind in {tokNewline, tokIndent, tokDedent}: multi = true; break
          if afterColon and multi:
            result.add(Token(kind: tokNewline, line: line))
            result.add(Token(kind: tokIndent, line: line))
            for k in 0 ..< rep.len: result.add(retoken(rep[k], line))
            result.add(Token(kind: tokNewline, line: line))
            result.add(Token(kind: tokDedent, line: line))
          else:
            let needSep = tmplIndentBefore(body, i) == 0 and i + 1 < body.len
            for k in 0 ..< rep.len:
              var r = retoken(rep[k], line)
              if k == 0: r.spBefore = t.spBefore
              result.add(r)
              # If the block ends with a DEDENT at the template's outermost level, ensure a newline follows before the next body token.
              if needSep and k == rep.len - 1 and r.kind == tokDedent:
                result.add(Token(kind: tokNewline, line: line))
          continue
        for k in 0 ..< rep.len:
          var r = retoken(rep[k], line)
          if k == 0: r.spBefore = t.spBefore       # `echo x` stays a command call, `f (x)` stays a call, as written by hand
          result.add(r)
        continue
    if t.kind in tmplInterpKinds and pasted.len > 0 and '{' in t.lexeme:
      var r = retoken(t, line)
      r.lexeme = tmplSubstInterpStr(t.lexeme, t.kind != tokFmtStr, pasted, blkParams, tmplName, file, line)
      result.add(r)
      continue
    result.add(retoken(t, line))

# The tokens of the default value of parameter `p` (`defaultSrc` is the text the parser took with `exprToSrc`).
proc tmplDefaultTokens(tc: TypeChecker, p: ParamDecl, line: int): seq[Token] =
  var dt = tokenize(p.defaultSrc, tc.curFile, line)
  while dt.len > 0 and dt[^1].kind in {tokEof, tokNewline}: dt.setLen(dt.len - 1)
  result = dt

# D5: an argument for a `typed` or ordinary-type parameter is checked on its own (a copy of its tokens, parsed and checked in the
# caller's scope) against the type; an error names the parameter. The pasted copy is checked again as part of the expansion.
proc checkTemplateArg(tc: TypeChecker, t: Stmt, p: ParamDecl, toks: seq[Token], line: int) =
  let ax = parseExprTokens(toks, tc.curFile, line)
  let at = tc.checkExpr(ax)
  if tmplTypeName(p) != "typed":
    let want = tc.resolveType(p.typ)
    if not tc.coerceTo(ax, at, want):
      cfail("TypeError", "template '" & t.procName & "': argument '" & p.name & "' expects " & $want & ", got " & $at,
            line, tc.curFile)

# T12 (D19): the type that the argument tokens `toks` of `typedesc` parameter `p` name. The argument is read as a TYPE expression, the
# way the `[int]` of `f[int](x)` is (`exprToType`: a type name, `seq[T]`, `Table[K, V]`, a generic type with arguments, `m.Type`); a
# value is an error that names the parameter. No scope is touched, so there is nothing to snapshot.
proc tmplTypedescType(tc: TypeChecker, t: Stmt, p: ParamDecl, toks: seq[Token], ln: int): NType =
  try:
    let ax = parseExprTokens(toks, tc.curFile, ln)
    result = tc.exprToType(ax)
  except NashCompileError as err:
    err.msg &= " (argument '" & p.name & "' of template '" & t.procName & "' must be a type)"
    raise

# Builds the expanded `seq[Stmt]` of calling template `t` (`name`) with `args` at `ln` (checks arity, defaults, non-`untyped` args,
# hygiene and substitution). Caller increments `tc.tmplDepth` around the check so recursive templates stop at `MaxTemplateDepth`.
proc expandTemplateStmts(tc: TypeChecker, t: Stmt, name: string, args: seq[TmplArg], ln: int): seq[Stmt] =
  let np = t.procParams.len
  var got = newSeq[seq[Token]](np)
  var gotBlk = newSeq[bool](np)
  var has = newSeq[bool](np)
  var fwhy = ""
  let fargs = tmplFoldVarargs(t, args, fwhy)       # T10 (D17)
  if fwhy.len > 0: cfail("TypeError", "template '" & name & "': " & fwhy, ln, tc.curFile)
  var pos = 0
  for a in fargs:
    var idx = -1
    if a.isBlock:
      # T4: as in Nim, a trailing `:` block binds to the LAST parameter when earlier ones have defaults (`timed("x"): ...` or `timed: ...`),
      # unless every parameter before `np - 1` is already filled, in which case `pos` is `np - 1` anyway.
      if np == 0 or has[np - 1]:
        cfail("TypeError", "template " & tc.tmplSigStr(t) & " takes " & $np & " argument(s), the call has more", ln, tc.curFile)
      idx = (if pos < np - 1: np - 1 else: pos)
      pos = idx + 1
    elif a.name.len == 0:
      if pos >= np:
        cfail("TypeError", "template " & tc.tmplSigStr(t) & " takes " & $np & " argument(s), the call has more", ln, tc.curFile)
      idx = pos
      inc pos
    else:
      for i in 0 ..< np:
        if t.procParams[i].name == a.name: idx = i
      if idx < 0:
        cfail("TypeError", "template " & tc.tmplSigStr(t) & " has no parameter named '" & a.name & "'", ln, tc.curFile)
    if has[idx]:
      cfail("TypeError", "template '" & name & "': argument '" & t.procParams[idx].name & "' is given twice", ln, tc.curFile)
    got[idx] = a.toks
    gotBlk[idx] = a.isBlock
    has[idx] = true
  for i in 0 ..< np:
    if not has[i]:
      let p = t.procParams[i]
      if p.defaultSrc.len > 0: got[i] = tc.tmplDefaultTokens(p, ln)
      elif tmplIsVariadic(p): got[i] = @[]       # T10: no argument for varargs pastes nothing
      else: cfail("TypeError", "template " & tc.tmplSigStr(t) & ": missing argument '" & p.name & "'", ln, tc.curFile)
  var pasted = initTable[string, seq[Token]]()
  var blkParams: seq[string]
  for i in 0 ..< np:
    let p = t.procParams[i]
    if gotBlk[i]:
      if tmplTypeName(p) != "untyped":
        cfail("TypeError", "template '" & name & "': parameter '" & p.name & "' has type '" & tmplTypeName(p) &
              "' and cannot receive a ':' block (use 'untyped')", ln, tc.curFile)
      blkParams.add(p.name)
      pasted[p.name] = got[i]
      continue
    if tmplIsTypedesc(p): discard tc.tmplTypedescType(t, p, got[i], ln)      # T12 (D19): must name a type; pasted like `untyped`
    elif tmplTypeName(p) != "untyped": tc.checkTemplateArg(t, p, got[i], ln)
    var tk = got[i]
    if not tmplIsVariadic(p) and tmplNeedsParens(tk):
      var w: seq[Token]
      w.add(Token(kind: tokLParen, lexeme: "(", line: ln))
      for x in tk: w.add(x)
      w.add(Token(kind: tokRParen, lexeme: ")", line: ln))
      tk = w
    pasted[p.name] = tk
  if tc.tmplDepth >= MaxTemplateDepth:
    cfail("TypeError", "template expansion too deep (recursive template '" & name & "'?)", ln, tc.curFile)
  result = parseStmtsTokens(substituteTemplateBody(hygienicTemplateBody(t), pasted, blkParams, name, tc.curFile, ln), tc.curFile, ln)

# Section 25, T5: exported templates called `name` in `mods` (used by qualified calls `mod.f(...)` / `mod.f:` / `mod.f`).
proc collectModuleTemplates(mods: seq[ModuleInfo], name: string): seq[Stmt] =
  for i in countdown(mods.high, 0):
    if name in mods[i].templates:
      for t in mods[i].templates[name]:
        if t notin result: result.add(t)

# Section 25, T5: templates called `name` visible unqualified from the current module (`ownTemplates` first, then direct `activeImports`
# filtered by `importAllows`, plus `mixinFrom` while a generic body is instantiated). A local template shadows an imported one with the
# same `tmplSigKey`; distinct templates with equal signatures from two imported modules both stay and tie in `pickTemplate`.
proc visibleTemplates(tc: TypeChecker, name: string): seq[Stmt] =
  var root = tc.scope
  while not root.isNil and not root.parent.isNil: root = root.parent
  let home = (if not root.isNil and not root.homeModule.isNil: root.homeModule else: tc.curModule)
  if home.isNil: return tc.templates.getOrDefault(name)
  if name in home.ownTemplates:
    for t in home.ownTemplates[name]: result.add(t)
  let nLocal = result.len
  for i in countdown(home.activeImports.high, 0):
    let b = home.activeImports[i]
    if not b.importAllows(name): continue
    if name in b.modInfo.templates:
      for t in b.modInfo.templates[name]:
        if t in result: continue
        var shadowed = false
        let tk = tc.tmplSigKey(t)
        for li in 0 ..< nLocal:
          if tc.tmplSigKey(result[li]) == tk: shadowed = true; break
        if not shadowed: result.add(t)
  var src = home.mixinFrom
  var seen = @[home]
  while not src.isNil and src notin seen:
    if name in src.ownTemplates:
      for t in src.ownTemplates[name]:
        if t notin result: result.add(t)
    for i in countdown(src.activeImports.high, 0):
      let b = src.activeImports[i]
      if b.importAllows(name) and name in b.modInfo.templates:
        for t in b.modInfo.templates[name]:
          if t notin result: result.add(t)
    seen.add(src)
    src = src.mixinFrom

# ==============================================================================
# Section 25, round T7 (D14): generic templates `template f[T](xs: seq[T], body: untyped)`.
# The type parameters are NOT substituted into the body: while a call is picked, its arguments checked and its expansion checked, the
# names are bound as ordinary type names (`bindTypeParams`, as the instantiation of a generic proc does), so `T` in a parameter type,
# in the result type and in the body is the real type. Each name is inferred from the non-`untyped` arguments whose declared type
# mentions it (`unifyTypeNode`, the unifier of generic procs) or given as `f[int](x)`.
# ==============================================================================
type
  TmplGen = object
    names: seq[string]
    saved: seq[NType]

# Does the type node mention one of the generic parameter `names`?
proc tmplMentions(tn: TypeNode, names: seq[string]): bool =
  if tn.isNil: return false
  case tn.kind
  of tnNamed:
    if tn.tnModule.len == 0 and tn.tnArgs.len == 0:
      for n in names:
        if n == tn.tnName: return true
    for a in tn.tnArgs:
      if tmplMentions(a, names): return true
  of tnSeq:
    return tmplMentions(tn.tnSeqElem, names)
  of tnTable:
    return tmplMentions(tn.tnTabKey, names) or tmplMentions(tn.tnTabVal, names)
  of tnTuple:
    for f in tn.tnTupFields:
      if tmplMentions(f.typ, names): return true
  of tnProc:
    for f in tn.tnProcParams:
      if tmplMentions(f.typ, names): return true
    return tmplMentions(tn.tnProcRet, names)
  else: discard
  false

# T9 (D16, F17): does type `ty` satisfy the constraint of type parameter `name`? The predicate is `satisfiesConstraint`, the one of
# generic procs (it reads only the NType, so the names need not be bound yet). A violation is a TypeError that names the type and the
# constraint; in `matchTemplateCand` it is caught, so the overload does not match and another one can win. An unknown name is an error.
proc tmplCheckConstraint(tc: TypeChecker, t: Stmt, name: string, cons: seq[string], ty: NType, ln: int) =
  for c in cons:
    if c notin ["SomeInteger", "SomeFloat", "SomeNumber", "Ordinal"] and c notin tc.types:
      cfail("TypeError", "template '" & t.procName & "': unknown constraint '" & c & "' for type parameter '" & name & "'",
            ln, tc.curFile)
  if not tc.satisfiesConstraint(cons, ty):
    cfail("TypeError", "template '" & t.procName & "': type parameter '" & name & "' is " & $ty &
          ", which does not satisfy " & cons.join(" | "), ln, tc.curFile)

# Maps the call `args` onto the parameters of `t` the way `matchTemplateCand` does: (fits, token lists, given, block).
proc tmplMapArgs(t: Stmt, args: seq[TmplArg]): (bool, seq[seq[Token]], seq[bool], seq[bool]) =
  let np = t.procParams.len
  var got = newSeq[seq[Token]](np)
  var has = newSeq[bool](np)
  var blk = newSeq[bool](np)
  var fwhy = ""
  let fargs = tmplFoldVarargs(t, args, fwhy)       # T10 (D17)
  if fwhy.len > 0: return (false, got, has, blk)
  var pos = 0
  for a in fargs:
    var idx = -1
    if a.isBlock:
      if np == 0 or has[np - 1]: return (false, got, has, blk)
      idx = (if pos < np - 1: np - 1 else: pos)
      pos = idx + 1
    elif a.name.len == 0:
      if pos >= np: return (false, got, has, blk)
      idx = pos
      inc pos
    else:
      for i in 0 ..< np:
        if t.procParams[i].name == a.name: idx = i
      if idx < 0: return (false, got, has, blk)
    if has[idx]: return (false, got, has, blk)
    got[idx] = a.toks
    blk[idx] = a.isBlock
    has[idx] = true
  (true, got, has, blk)

# The types of the type parameters of generic template `t` for a call. `explicit` are the `[int]` of `f[int](x)`. Raises a TypeError when a
# name cannot be inferred or an argument does not fit; returns @[] for a non-generic template and for a call whose arguments do not
# map onto the parameters (the arity error is reported by `expandTemplateStmts`).
proc tmplInferGenerics(tc: TypeChecker, t: Stmt, args: seq[TmplArg], explicit: seq[NType], ln: int): seq[NType] =
  let names = t.procTmplGenerics
  if names.len == 0: return
  if explicit.len > names.len:
    cfail("TypeError", "template '" & t.procName & "' takes " & $names.len & " type argument(s), the call gives " & $explicit.len,
          ln, tc.curFile)
  var binds = initTable[string, NType]()
  for i in 0 ..< explicit.len: binds[names[i]] = explicit[i]
  let (fits, got, has, blk) = tmplMapArgs(t, args)
  if not fits: return
  for i in 0 ..< t.procParams.len:
    if not has[i] or blk[i]: continue
    let p = t.procParams[i]
    if not tmplMentions(p.typ, names): continue
    var at: NType = nil
    let snap = tc.snapshotChecker()
    try:
      let ax = parseExprTokens(got[i], tc.curFile, ln)
      at = tc.checkExpr(ax)
    finally:
      tc.restoreChecker(snap)
    if at.isNil or at.kind in {tkNil, tkVoid}: continue
    if not tc.unifyTypeNode(p.typ, at, names, binds):
      cfail("TypeError", "template '" & t.procName & "': argument '" & p.name & "' has type " & $at &
            ", which does not fit " & tmplTypeNodeText(p.typ, @[]), ln, tc.curFile)
  for n in names:
    if n notin binds:
      cfail("TypeError", "template '" & t.procName & "': cannot infer type parameter '" & n &
            "' from the arguments (a typed argument fixes it; or write " & t.procName & "[...](...))", ln, tc.curFile)
    result.add(binds[n])
  for i in 0 ..< names.len:          # T9 (D16): inferred and explicit types alike
    if i < t.procTmplConstraints.len and t.procTmplConstraints[i].len > 0:
      tc.tmplCheckConstraint(t, names[i], t.procTmplConstraints[i], result[i], ln)

# Binds the type parameters of `t` for this call (nothing for a non-generic template). Every bind needs a matching
# `unbindTemplateGenerics` in a `finally`.
proc bindTemplateGenerics(tc: TypeChecker, t: Stmt, args: seq[TmplArg], explicit: seq[NType], ln: int): TmplGen =
  var names: seq[string]
  var types: seq[NType]
  if t.procTmplGenerics.len > 0:
    let gtypes = tc.tmplInferGenerics(t, args, explicit, ln)
    if gtypes.len == t.procTmplGenerics.len:
      names = t.procTmplGenerics
      types = gtypes
  # T12 (D19): the name of a `typedesc` parameter is bound to the type its argument (or its default) names, so it is a type name in
  # the other parameter types, in the result type and in the body. A call that does not map onto the parameters, a `:` block for it
  # and a missing argument are reported by `expandTemplateStmts`; a value is an error here (no match among overloads).
  if tmplHasTypedesc(t):
    let (fits, got, has, blk) = tmplMapArgs(t, args)
    if fits:
      for i in 0 ..< t.procParams.len:
        let pd = t.procParams[i]
        if not tmplIsTypedesc(pd): continue
        var toks: seq[Token]
        if has[i]:
          if blk[i]: continue
          toks = got[i]
        elif pd.defaultSrc.len > 0:
          toks = tc.tmplDefaultTokens(pd, ln)
        else:
          continue
        names.add(pd.name)
        types.add(tc.tmplTypedescType(t, pd, toks, ln))
  if names.len == 0: return
  result.names = names
  result.saved = tc.bindTypeParams(names, types)

proc unbindTemplateGenerics(tc: TypeChecker, g: TmplGen) =
  if g.names.len > 0: tc.unbindTypeParams(g.names, g.saved)

# The `[int, string]` of a call written `f[int, string](x)` (the callee is an index expression); @[] for every other call.
proc tmplExplicitTypes(tc: TypeChecker, e: Expr): seq[NType] =
  if e.kind == ekCall and not e.callTarget.isNil and e.callTarget.kind == ekIndex:
    result = tc.typeArgsFromExpr(e.callTarget.idxExpr)

# Scores template candidate `t` against `args` without side effects on the call node: returns (matches, score).
# Exact ordinary type = +3, coerced ordinary type or `typed` = +2, `untyped` = +1, unused default parameter = -1.
proc matchTemplateCand(tc: TypeChecker, t: Stmt, args: seq[TmplArg], ln: int, explicit: seq[NType] = @[]): (bool, int) =
  var gen: TmplGen
  if t.procTmplGenerics.len > 0 or tmplHasTypedesc(t):
    try: gen = tc.bindTemplateGenerics(t, args, explicit, ln)
    except NashCompileError: return (false, 0)
  defer: tc.unbindTemplateGenerics(gen)
  let np = t.procParams.len
  var got = newSeq[seq[Token]](np)
  var gotBlk = newSeq[bool](np)
  var has = newSeq[bool](np)
  var fwhy = ""
  let fargs = tmplFoldVarargs(t, args, fwhy)       # T10 (D17)
  if fwhy.len > 0: return (false, 0)
  var pos = 0
  for a in fargs:
    var idx = -1
    if a.isBlock:
      if np == 0 or has[np - 1]: return (false, 0)
      idx = (if pos < np - 1: np - 1 else: pos)
      pos = idx + 1
    elif a.name.len == 0:
      if pos >= np: return (false, 0)
      idx = pos
      inc pos
    else:
      for i in 0 ..< np:
        if t.procParams[i].name == a.name: idx = i
      if idx < 0: return (false, 0)
    if has[idx]: return (false, 0)
    got[idx] = a.toks
    gotBlk[idx] = a.isBlock
    has[idx] = true
  var score = 0
  for i in 0 ..< np:
    let p = t.procParams[i]
    if not has[i]:
      if tmplIsVariadic(p):
        got[i] = @[]
        continue
      if p.defaultSrc.len == 0: return (false, 0)
      got[i] = tc.tmplDefaultTokens(p, ln)
      dec score
      continue
    let ptn = tmplTypeName(p)
    if gotBlk[i]:
      if ptn != "untyped": return (false, 0)
      score += 1
    elif ptn == "untyped":
      score += 1
    elif tmplIsTypedesc(p):
      score += 2        # T12: a type argument beats `untyped`; a value never got here (the bind above failed: no match)
    else:
      let snap = tc.snapshotChecker()
      # INVARIANT: a generic instance made while probing is already declared; its statement must stay in `pendingInst`
      try:
        let ax = parseExprTokens(got[i], tc.curFile, ln)
        let at = tc.checkExpr(ax)
        if ptn == "typed":
          if at.isNil or at.kind == tkVoid: return (false, 0)
          score += 2
        else:
          let want = tc.resolveType(p.typ)
          if sameType(want, at): score += 3
          elif tc.coerceTo(ax, at, want): score += 2
          else: return (false, 0)
      except NashCompileError:
        return (false, 0)
      finally:
        tc.restoreChecker(snap)
  if tmplVariadicIdx(t) >= 0: dec score       # T10: a fixed overload beats a variadic one
  if t.procTmplGenerics.len > 0: dec score       # T7: the plain template wins a tie, as in Nim
  (true, score)

# Chooses the best template overload from `cands` for `args` (returns `cands[0]` when there is only one so `expandTemplateStmts`
# produces the exact single-candidate error message).
proc pickTemplate(tc: TypeChecker, cands: seq[Stmt], name: string, args: seq[TmplArg], ln: int, explicit: seq[NType] = @[]): Stmt =
  if cands.len == 1: return cands[0]
  var best: Stmt = nil
  var bestScore = low(int)
  var tie = false
  for c in cands:
    let (ok, sc) = tc.matchTemplateCand(c, args, ln, explicit)
    if not ok: continue
    if best.isNil or sc > bestScore:
      best = c
      bestScore = sc
      tie = false
    elif sc == bestScore and c != best:
      tie = true
  if best.isNil:
    var sigs: seq[string]
    for c in cands: sigs.add(tc.tmplSigStr(c))
    cfail("TypeError", "no overload of template '" & name & "' accepts these arguments; candidates: " & sigs.join(", "),
          ln, tc.curFile)
  if tie:
    cfail("TypeError", "ambiguous call to template '" & name & "': several overloads match equally well", ln, tc.curFile)
  best

# Shallow-parses the call arguments from tokens so `callWinsAsProc` can probe `userProcAccepts` without mutating `e.callArgs`!
proc reparsedCallArgs(tc: TypeChecker, e: Expr, ufcs: bool): (bool, seq[Expr], seq[tuple[name: string, val: Expr]]) =
  if e.callHi <= 0 or e.callSrc <= 0 or e.callSrc >= srcTokens.len or e.callArg <= e.callLo or e.callArg > e.callHi:
    return (false, @[], @[])
  let sl = srcSlice(e.callSrc, e.callLo, e.callHi)
  let argLo = e.callArg - e.callLo
  let emptyArgs = e.callArg == e.callHi
  let isParen = not emptyArgs and sl[argLo - 1].kind == tokLParen
  var argHi = sl.len
  if isParen:
    if sl[sl.len - 1].kind != tokRParen: return (false, @[], @[])
    argHi = sl.len - 1
  let nameIdx = (if isParen: argLo - 2 else: argLo - 1)
  if nameIdx < 0 or sl[nameIdx].kind != tokIdent: return (false, @[], @[])
  var posArgs: seq[Expr]
  var namedArgs: seq[tuple[name: string, val: Expr]]
  try:
    if ufcs:
      if nameIdx < 2 or sl[nameIdx - 1].kind != tokDot: return (false, @[], @[])
      posArgs.add(parseExprTokens(sl[0 ..< nameIdx - 1], tc.curFile, e.line))
    if not emptyArgs and argLo < argHi:
      for ta in splitTemplateArgs(sl, argLo, argHi, isParen, e.line, tc.curFile):
        let ex = parseExprTokens(ta.toks, tc.curFile, e.line)
        if ta.name.len > 0: namedArgs.add((ta.name, ex))
        else: posArgs.add(ex)
    return (true, posArgs, namedArgs)
  except NashCompileError:
    return (false, @[], @[])

# Section 25, D6 (T5): when a user proc (or generic proc) and a template share `name`, a proc whose signature accepts the call wins
# (a call with a trailing `:` block can never match a proc). Pure probe: `tc` state and `e` are untouched when no proc matches.
proc callWinsAsProc(tc: TypeChecker, e: Expr, name: string, ufcs: bool, mods: seq[ModuleInfo]): bool =
  if e.callBlkHi > 0: return false
  let hasProc =
    if mods.len > 0: collectModuleProcCandidates(mods, name).len > 0 or collectModuleGenericProcs(mods, name).len > 0
    else: tc.collectProcCandidates(name).len > 0 or name in tc.genericProcs
  if not hasProc: return false
  let (parsedOk, posArgs, namedArgs) = tc.reparsedCallArgs(e, ufcs)
  if not parsedOk: return false
  let snap = tc.snapshotChecker()
  let savedExpl = tc.explicitName
  let savedExplArgs = tc.explicitTypeArgs
  let savedLastInfo = lastCandInfo
  let savedLastArgs = lastCandArgs
  let savedSem = semIndex
  semIndex = nil
  try:
    let (ok, _) = tc.userProcAccepts(name, posArgs, e.line, namedArgs, mods)
    result = ok
  except NashCompileError:
    result = false
  finally:
    semIndex = savedSem
    lastCandInfo = savedLastInfo
    lastCandArgs = savedLastArgs
    tc.explicitName = savedExpl
    tc.explicitTypeArgs = savedExplArgs
    tc.restoreChecker(snap)

# Expands the call (or bare identifier) `e` of template `name` in EXPRESSION position, then checks the result (D2, D4-D7, D11).
proc expandTemplate(tc: TypeChecker, e: Expr, cands: seq[Stmt], name: string, args: seq[TmplArg]) =
  let ln = e.line
  let explicit = tc.tmplExplicitTypes(e)
  let t = tc.pickTemplate(cands, name, args, ln, explicit)
  if not semIndex.isNil: semUseTemplate(tc, e, t)
  inc tc.tmplDepth
  var gen: TmplGen
  try:
    gen = tc.bindTemplateGenerics(t, args, explicit, ln)
    let stmts = tc.expandTemplateStmts(t, name, args, ln)
    if stmts.len == 1 and stmts[0].kind == skExpr:
      e[] = stmts[0].exprStmt[]
    else:
      e[] = Expr(line: ln, kind: ekBlock, blkLabel: "", blkBody: stmts, blkNoScope: true)[]
    discard tc.checkExpr(e)
    # D4: a result type other than `untyped` / `typed` / void (or omitted) is checked against the expansion
    var retName = "void"
    if not t.procRet.isNil:
      retName = (if t.procRet.kind == tnNamed: t.procRet.tnName else: "")
    if retName notin ["void", "untyped", "typed"]:
      let want = tc.resolveType(t.procRet)
      let gt = e.typ
      if gt.isNil or not (sameType(gt, want) or tc.coerceTo(e, gt, want)):
        cfail("TypeError", "template '" & name & "' must give " & $want & ", but its expansion has type " & $gt, ln, tc.curFile)
    e.lowered = true
  except NashCompileError as err:
    if "(in template '" notin err.msg: err.msg &= " (in template '" & name & "')"
    raise
  finally:
    tc.unbindTemplateGenerics(gen)
    dec tc.tmplDepth

# D6 + T5: resolves the callee of call `e` to visible template candidates. Returns (template name, has UFCS receiver, candidates).
# A local variable or parameter of that name wins; when a proc of the same name also exists and accepts the arguments, the proc wins!
proc templateCallee(tc: TypeChecker, e: Expr): (string, bool, seq[Stmt]) =
  let ct = e.callTarget
  if ct.kind == ekIdent:
    let (ok, info) = tc.scope.lookupSym(ct.identName)
    if ok and not info.isGlobal: return ("", false, @[])
    let cands = tc.visibleTemplates(ct.identName)
    if cands.len > 0 and not tc.callWinsAsProc(e, ct.identName, false, @[]):
      return (ct.identName, false, cands)
  elif ct.kind == ekDot:
    if ct.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(ct.dotTarget.identName)
      if mods.len > 0:
        let cands = collectModuleTemplates(mods, ct.dotField)
        if cands.len > 0 and not tc.callWinsAsProc(e, ct.dotField, false, mods):
          return (ct.dotField, false, cands)
        return ("", false, @[])
    let cands = tc.visibleTemplates(ct.dotField)
    if cands.len > 0 and not tc.callWinsAsProc(e, ct.dotField, true, @[]):
      return (ct.dotField, true, cands)
  elif ct.kind == ekIndex and ct.idxTarget.kind == ekIdent:
    # T7: `f[int](x)` gives the type arguments of a generic template (an unqualified name only)
    let gn = ct.idxTarget.identName
    let (gok, ginfo) = tc.scope.lookupSym(gn)
    if not (gok and not ginfo.isGlobal):
      var gcs: seq[Stmt]
      for c in tc.visibleTemplates(gn):
        if c.procTmplGenerics.len > 0: gcs.add(c)
      if gcs.len > 0: return (gn, false, gcs)
  result = ("", false, @[])

# Extracts the `TmplArg` list of a call node from its recorded tokens (D3): paren call `f(a, b)` / `r.f(a)`, command call `f a, b`, or
# colon-only `f:` / `r.f:` (`callArg == callHi`), plus an optional trailing block `callBlkLo ..< callBlkHi` (T4).
proc callTemplateArgs(tc: TypeChecker, e: Expr, name: string, ufcs: bool): seq[TmplArg] =
  let colonOnly = e.callBlkHi > 0 and e.callArg == e.callHi
  if e.callHi <= 0 or e.callSrc <= 0 or e.callSrc >= srcTokens.len or e.callArg <= e.callLo or
     (not colonOnly and e.callArg >= e.callHi):
    cfail("TypeError", "cannot expand template '" & name & "' here: the tokens of this call were not recorded", e.line, tc.curFile)
  let sl = srcSlice(e.callSrc, e.callLo, e.callHi)
  let argLo = e.callArg - e.callLo
  let isParen = not colonOnly and sl[argLo - 1].kind == tokLParen   # the first argument token follows `(`; a command call follows the name
  var argHi = sl.len
  if isParen:
    if sl[sl.len - 1].kind != tokRParen:
      cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
    argHi = sl.len - 1
  var nameIdx = (if isParen: argLo - 2 else: argLo - 1)
  if nameIdx > 0 and sl[nameIdx].kind == tokRBracket:
    # T7: `f[int](x)`: step back over the explicit type arguments to the template name
    var depth = 0
    var k = nameIdx
    while k >= 0:
      if sl[k].kind == tokRBracket: inc depth
      elif sl[k].kind == tokLBracket:
        dec depth
        if depth == 0: break
      dec k
    nameIdx = k - 1
  if nameIdx < 0 or sl[nameIdx].kind != tokIdent:
    cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
  result = (if colonOnly: newSeq[TmplArg]() else: splitTemplateArgs(sl, argLo, argHi, isParen, e.line, tc.curFile))
  if ufcs:
    if nameIdx < 2 or sl[nameIdx - 1].kind != tokDot:
      cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
    result.insert(TmplArg(toks: sl[0 ..< nameIdx - 1]), 0)
  if e.callBlkHi > 0:
    result.add(TmplArg(toks: templateBlockTokens(e.callSrc, e.callBlkLo, e.callBlkHi), isBlock: true))

proc expandTemplateCall(tc: TypeChecker, e: Expr, cands: seq[Stmt], name: string, ufcs: bool) =
  tc.expandTemplate(e, cands, name, tc.callTemplateArgs(e, name, ufcs))

# True when `e` is a call or bare / module-qualified identifier that resolves to a template (so a proc / lambda tail skips `checkExpr`
# and lets `checkStmt` expand `skExpr` into `skGroup` without `exprBlockStack`).
proc isTemplateExpr(tc: TypeChecker, e: Expr): bool =
  if tc.templates.len == 0 or e.lowered: return false
  if e.kind == ekCall: return tc.templateCallee(e)[0].len > 0
  if e.kind == ekIdent:
    return not tc.scope.lookupSym(e.identName)[0] and tc.visibleTemplates(e.identName).len > 0
  if e.kind == ekDot and e.dotTarget.kind == ekIdent:
    let mods = tc.lookupModuleAlias(e.dotTarget.identName)
    if mods.len > 0 and not tc.lookupQualifiedSym(mods, e.dotField)[0] and
       not tc.userProcAccepts(e.dotField, @[], e.line, @[], mods)[0]:
      return collectModuleTemplates(mods, e.dotField).len > 0
  false

# Coerces the trailing `skExpr` leaf inside an `skGroup` (from a template expanded as the last statement of a proc) to `retT` when
# needed (converter / sized literal), before `tailMismatch` and `convertTailValue` inspect it.
proc coerceTailGroup(tc: TypeChecker, st: Stmt, retT: NType) =
  if st.kind == skGroup and st.grpStmts.len > 0:
    tc.coerceTailGroup(st.grpStmts[^1], retT)
  elif st.kind == skExpr and not st.exprStmt.typ.isNil and st.exprStmt.typ.kind notin {tkVoid, tkNil}:
    discard tc.coerceTo(st.exprStmt, st.exprStmt.typ, retT)

# CONTRACT(10->11): section 25, T4/T5. When `s` is an `skExpr` whose expression is a template call (or bare / qualified template name),
# expands `s` IN PLACE to an `skGroup` and checks its statements directly — without `ekBlock` / `exprBlockStack` — so `return`, `break`,
# `continue` and top-level declarations propagate naturally.
proc tryExpandTemplateStmt(tc: TypeChecker, s: Stmt): bool =
  if not tc.isTemplateExpr(s.exprStmt): return false
  let e = s.exprStmt
  var name = ""
  var args: seq[TmplArg]
  var cands: seq[Stmt]
  if e.kind == ekCall:
    let (tn, ufcs, cs) = tc.templateCallee(e)
    name = tn
    cands = cs
    args = tc.callTemplateArgs(e, name, ufcs)
  elif e.kind == ekDot:
    name = e.dotField
    cands = collectModuleTemplates(tc.lookupModuleAlias(e.dotTarget.identName), name)
  else:
    name = e.identName
    cands = tc.visibleTemplates(name)
  let ln = e.line
  let explicit = tc.tmplExplicitTypes(e)
  let t = tc.pickTemplate(cands, name, args, ln, explicit)
  if tc.tmplDepth >= MaxTemplateDepth:
    cfail("TypeError", "template expansion too deep (recursive template '" & name & "'?)", ln, tc.curFile)
  if not semIndex.isNil: semUseTemplate(tc, e, t)
  inc tc.tmplDepth
  var gen: TmplGen
  try:
    gen = tc.bindTemplateGenerics(t, args, explicit, ln)
    let stmts = tc.expandTemplateStmts(t, name, args, ln)
    s[] = Stmt(line: ln, kind: skGroup, grpStmts: stmts)[]
    for sub in s.grpStmts: tc.checkStmt(sub)
    var retName = "void"
    if not t.procRet.isNil:
      retName = (if t.procRet.kind == tnNamed: t.procRet.tnName else: "")
    if retName notin ["void", "untyped", "typed"]:
      let want = tc.resolveType(t.procRet)
      if s.grpStmts.len > 0 and s.grpStmts[^1].kind == skExpr:
        let tailE = s.grpStmts[^1].exprStmt
        let gt = tailE.typ
        if gt.isNil or not (sameType(gt, want) or tc.coerceTo(tailE, gt, want)):
          cfail("TypeError", "template '" & name & "' must give " & $want & ", but its expansion has type " & $gt, ln, tc.curFile)
      else:
        let gt = tc.stmtsTailType(s.grpStmts)[0]
        if gt.isNil or not sameType(gt, want):
          cfail("TypeError", "template '" & name & "' must give " & $want & ", but its expansion has type " & $gt, ln, tc.curFile)
  except NashCompileError as err:
    if "(in template '" notin err.msg: err.msg &= " (in template '" & name & "')"
    raise
  finally:
    tc.unbindTemplateGenerics(gen)
    dec tc.tmplDepth
  true

proc checkExprRaw(tc: TypeChecker, e: Expr): NType =
  if e.lowered: return e.typ
  case e.kind
  of ekInt: e.typ = tInt
  of ekFloat: e.typ = tFloat
  of ekBool: e.typ = tBool
  of ekStr: e.typ = tStr
  of ekIdent:
    let (ok, info) = tc.scope.lookupSym(e.identName)
    if not ok:
      if tc.templates.len > 0:
        let tcands = tc.visibleTemplates(e.identName)
        if tcands.len > 0:
          # section 25, D4: `f` (no parentheses) calls a template that has no required parameter
          let tmplName = e.identName & ""
          tc.expandTemplate(e, tcands, tmplName, @[])
          return e.typ
      # NOTE(design): the constants of `math` (PI E TAU Inf NegInf NaN) are not symbols: behind the import gate the node becomes
      # a float literal. A declaration of the same name was found by lookupSym above and wins (finding 4).
      let (isMc, mcv) = mathConstVal(e.identName)
      if isMc and tc.nativeVisible(e.identName):
        let fl = Expr(line: e.line, kind: ekFloat, floatVal: mcv, typ: tFloat)
        e[] = fl[]
        return tFloat
      cfail("TypeError", "Undeclared identifier '" & e.identName & "'" & tc.nativeHint(e.identName), e.line, tc.curFile)
    # mod-6: only the first visit reports a conflict between imports; a node rewritten from `m.x` is already bound
    # (typ set) and a re-check must not raise for it.
    if e.typ.isNil:
      tc.checkAmbiguousSym(e.identName, e.line)
      tc.checkNativeConst(e.identName, info, e.line)     # INVARIANT(20.2 item 6): mJan..dSun need `import times`
    tc.bindIdent(e, info)
  of ekShell:
    if tc.curIsFunc:
      cfail("TypeError", "a 'func' cannot run shell commands (side effect)", e.line, tc.curFile)
    for p in e.shParts: discard tc.checkExpr(p)
    e.typ = case e.shMode
      of smExitCode: tInt
      of smOutput: tStr
      of smBoth: NType(kind: tkTuple, tupFields: @[("output", tStr), ("code", tInt)])
  of ekFromJson:
    # INVARIANT(20.2 item 4): `fromJson` is a builtin of module json; the qualified form `json.fromJson(s, T)` sets fjStd
    if not e.fjStd and not tc.nativeVisible("fromJson"):
      cfail("TypeError", "Unknown proc 'fromJson'" & tc.nativeHint("fromJson"), e.line, tc.curFile)
    if not sameType(tc.checkExpr(e.fjExpr), tStr):
      cfail("TypeError", "'fromJson' source must be string", e.line, tc.curFile)
    e.fjTargetType = tc.resolveType(e.fjTypeNode)
    e.typ = e.fjTargetType
  of ekIfExpr:
    if not sameType(tc.checkExpr(e.ifeCond), tBool):
      cfail("TypeError", "Inline 'if' condition must be bool", e.line, tc.curFile)
    let tt = tc.checkExpr(e.ifeThen)
    let et = tc.checkExpr(e.ifeElse)
    if not sameType(tt, et):
      cfail("TypeError", "Inline 'if' branches have mismatched types: " & $tt & " vs " & $et, e.line, tc.curFile)
    e.typ = tt
  of ekUnary:
    e.wrapBits = 0
    let sub = tc.checkExpr(e.unExpr)
    if tc.tryUserUnary(e): return e.typ
    case e.unOp
    of "+":
      if sub.kind notin {tkInt, tkFloat}: cfail("TypeError", "Unary '+' requires int or float", e.line, tc.curFile)
      e[] = e.unExpr[]
    of "not":
      if isSizedInt(sub):
        e.typ = tInt
        wrapSized(e, sub)
        return e.typ
      elif sub.kind == tkInt: e.typ = tInt
      elif sameType(sub, tBool): e.typ = tBool
      else: cfail("TypeError", "'not' requires bool or int, got " & $sub, e.line, tc.curFile)
    of "-":
      let timeNegT = tmOpResult("timeNeg", sub, nil)
      if not timeNegT.isNil:
        e[] = Expr(line: e.line, kind: ekCall, callTarget: Expr(line: e.line, kind: ekIdent, identName: "timeNeg"),
                   callArgs: @[e.unExpr], typ: timeNegT)[]
        e.lowered = true
        return e.typ
      if sub.kind notin {tkInt, tkFloat}: cfail("TypeError", "Unary '-' requires int or float", e.line, tc.curFile)
      if isSizedInt(sub):
        if sub.isUnsigned: cfail("TypeError", "Unary '-' is not defined for " & $sub & " (use a signed type)", e.line, tc.curFile)
        e.typ = tInt
        wrapSized(e, sub)
        return e.typ
      e.typ = sub
    of "$":
      if sub.kind == tkVoid: cfail("TypeError", "Cannot stringify void expression", e.line, tc.curFile)
      e.typ = tStr
    else:
      cfail("TypeError", "Unknown unary operator '" & e.unOp & "'", e.line, tc.curFile)
  of ekBinary:
    e.wrapBits = 0
    if e.binOp == "of":
      let lt0 = tc.checkExpr(e.binLeft)
      if e.binRight.kind == ekDot and e.binRight.dotTarget.kind == ekIdent:
        let qt = tc.resolveQualifiedType(e.binRight.dotTarget.identName, e.binRight.dotField, @[], e.line)
        if qt.kind == tkObject:
          e.binRight = Expr(line: e.line, kind: ekIdent, identName: qt.objName)
      if e.binRight.kind != ekIdent or e.binRight.identName notin tc.types:
        cfail("TypeError", "the right side of 'of' must be an object type name", e.line, tc.curFile)
      let tt0 = tc.types[e.binRight.identName]
      if lt0.kind != tkObject or tt0.kind != tkObject:
        cfail("TypeError", "'of' requires object types, got " & $lt0 & " of " & $tt0, e.line, tc.curFile)
      e.fastOp = fboOf
      e.typ = tBool
      return e.typ
    var lt = tc.checkExpr(e.binLeft)
    var rt = tc.checkExpr(e.binRight)
    e.fastOp = fboGeneric
    if tc.tryUserBinary(e): return e.typ
    # Sized numeric types (section 21): a literal takes the type of the other operand, same-typed operands compute on the 64-bit slot and the
    # result is wrapped back into the type (wrapSized); two different int types (or float32 and float) never mix silently.
    if (isSizedNum(lt) or isSizedNum(rt)) and
       e.binOp in ["+", "-", "*", "/", "div", "mod", "and", "or", "xor", "<", "<=", ">", ">=", "==", "!="]:
      if isSizedNum(lt) and not sameType(lt, rt) and tc.litToSized(e.binRight, lt): rt = lt
      elif isSizedNum(rt) and not sameType(lt, rt) and tc.litToSized(e.binLeft, rt): lt = rt
    if isSizedNum(lt) and sameType(lt, rt) and not (e.binOp == "/" and lt.kind == tkInt) and
       e.binOp in ["+", "-", "*", "/", "div", "mod", "and", "or", "xor"]:
      if isU64(lt) and e.binOp in ["div", "mod"]:
        # unsigned division: the signed fast ops would read a value above 2^63-1 as negative
        e[] = Expr(line: e.line, kind: ekCall,
                   callTarget: Expr(line: e.line, kind: ekIdent, identName: (if e.binOp == "div": "u64div" else: "u64mod")),
                   callArgs: @[e.binLeft, e.binRight], typ: lt)[]
        e.lowered = true
        return e.typ
      let isF = lt.kind == tkFloat
      case e.binOp
      of "+": e.fastOp = (if isF: fboAddFloat else: fboAddInt)
      of "-": e.fastOp = (if isF: fboSubFloat else: fboSubInt)
      of "*": e.fastOp = (if isF: fboMulFloat else: fboMulInt)
      of "/": e.fastOp = fboDivFloat
      else:
        if isF: cfail("TypeError", "'" & e.binOp & "' requires integers, got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
        e.fastOp = case e.binOp
          of "div": fboDivInt
          of "mod": fboModInt
          of "and": fboAndInt
          of "or": fboOrInt
          else: fboXorInt
      e.typ = (if isF: tFloat else: tInt)
      wrapSized(e, lt)
      return e.typ
    if isSizedInt(lt) and rt.kind == tkInt and e.binOp in ["shl", "shr", "ashr"]:
      if e.binOp == "shr" and not lt.isUnsigned and lt.intBits in [8, 16, 32]:
        # D5 (21.8 round A): the slot holds the sign-extended value, so mask it to the type's width before the logical shift
        # (`int8(-1) shr 1` is 127 as in Nim); the wrap below cuts the result to the width again
        e.binLeft = Expr(line: e.line, kind: ekBinary, binOp: "and", fastOp: fboAndInt, binLeft: e.binLeft,
                         binRight: Expr(line: e.line, kind: ekInt, intVal: (1 shl lt.intBits) - 1, typ: tInt), typ: tInt)
      e.fastOp = (if e.binOp == "shl": fboShlInt elif e.binOp == "shr": fboShrInt else: fboAshrInt)
      e.typ = tInt
      wrapSized(e, lt)
      e.lowered = true          # the mask literal of a signed `shr` would be out of range on a second check
      return e.typ
    if isU64(lt) and sameType(lt, rt) and e.binOp in ["<", "<=", ">", ">="]:
      # a < b  ==  (a xor low(int)) < (b xor low(int)) on the signed slots; the existing fast compare does the rest
      e.binLeft = flipSignBit(e.binLeft)
      e.binRight = flipSignBit(e.binRight)
      e.fastOp = case e.binOp
        of "<": fboLtInt
        of "<=": fboLeInt
        of ">": fboGtInt
        else: fboGeInt
      e.typ = tBool
      e.lowered = true
      return e.typ
    if lt.kind == rt.kind and lt.kind in {tkInt, tkFloat} and not sameType(lt, rt) and
       (e.binOp in ["+", "-", "*", "div", "mod", "and", "or", "xor", "<", "<=", ">", ">=", "==", "!="] or
        (e.binOp == "/" and lt.kind == tkFloat)):
      cfail("TypeError", "'" & e.binOp & "' needs operands of the same type, got (" & $lt & ", " & $rt &
            "); convert explicitly, e.g. int(x) or byte(x)", e.line, tc.curFile)
    if e.binOp in ["+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!="]:
      if lt.kind == tkFloat and rt.kind == tkInt and intLitToFloat(e.binRight): rt = tFloat
      elif lt.kind == tkInt and rt.kind == tkFloat and intLitToFloat(e.binLeft): lt = tFloat
    if lt.kind == tkTable and lt.tabIsSet and rt.kind == tkTable and rt.tabIsSet and
       e.binOp in ["+", "-", "*", "<", "<=", ">", ">="]:
      # NOTE(design): set operators become calls of the set builtins (union, difference, ...); the VM has no set operator code
      if not sameType(lt, rt):
        cfail("TypeError", "'" & e.binOp & "' needs two sets of the same type, got (" & $lt & ", " & $rt & ")",
              e.line, tc.curFile)
      var fname = ""
      var swapArgs = false
      var resT: NType = tBool
      case e.binOp
      of "+": fname = "union"; resT = lt
      of "-": fname = "difference"; resT = lt
      of "*": fname = "intersection"; resT = lt
      of "<": fname = "isStrictSubset"
      of "<=": fname = "isSubset"
      of ">": fname = "isStrictSubset"; swapArgs = true
      else: fname = "isSubset"; swapArgs = true
      let lArg = e.binLeft
      let rArg = e.binRight
      let setCall = Expr(line: e.line, kind: ekCall,
                         callTarget: Expr(line: e.line, kind: ekIdent, identName: fname),
                         callArgs: (if swapArgs: @[rArg, lArg] else: @[lArg, rArg]), typ: resT)
      e[] = setCall[]
      return e.typ
    let (tfn, tswap, tneg, tres) = timeOpPlan(e.binOp, lt, rt)
    if tfn.len > 0:
      # NOTE(design): like the set operators, + - * < <= == > >= != on DateTime/Duration/TimeInterval become calls of
      # the internal builtins timeAdd.. (04b); `!=` is `not timeEq`, `>`/`>=` swap the operands
      let timeCall = Expr(line: e.line, kind: ekCall,
                          callTarget: Expr(line: e.line, kind: ekIdent, identName: tfn),
                          callArgs: (if tswap: @[e.binRight, e.binLeft] else: @[e.binLeft, e.binRight]), typ: tres)
      if tneg: e[] = Expr(line: e.line, kind: ekUnary, unOp: "not", unExpr: timeCall, typ: tBool)[]
      else: e[] = timeCall[]
      e.lowered = true
      return e.typ
    case e.binOp
    of "+":
      if lt.kind == tkInt and rt.kind == tkInt: e.fastOp = fboAddInt; e.typ = tInt
      elif lt.kind == tkFloat and rt.kind == tkFloat: e.fastOp = fboAddFloat; e.typ = tFloat
      elif lt.kind in {tkInt, tkFloat} and sameType(lt, rt): e.typ = lt
      else: cfail("TypeError", "'+' requires matching int or float, got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    of "-":
      if lt.kind == tkInt and rt.kind == tkInt: e.fastOp = fboSubInt; e.typ = tInt
      elif lt.kind == tkFloat and rt.kind == tkFloat: e.fastOp = fboSubFloat; e.typ = tFloat
      elif lt.kind in {tkInt, tkFloat} and sameType(lt, rt): e.typ = lt
      else: cfail("TypeError", "'-' requires matching int or float", e.line, tc.curFile)
    of "*":
      if lt.kind == tkInt and rt.kind == tkInt: e.fastOp = fboMulInt; e.typ = tInt
      elif lt.kind == tkFloat and rt.kind == tkFloat: e.fastOp = fboMulFloat; e.typ = tFloat
      elif lt.kind in {tkInt, tkFloat} and sameType(lt, rt): e.typ = lt
      else: cfail("TypeError", "'*' requires matching int or float", e.line, tc.curFile)
    of "/":
      if sameType(lt, tStr) and sameType(rt, tStr):
        e.fastOp = fboJoinPath; e.typ = tStr
      elif lt.kind in {tkInt, tkFloat} and rt.kind in {tkInt, tkFloat}:
        if isU64(lt): e.binLeft = u64ToFloatNode(e.binLeft)
        if isU64(rt): e.binRight = u64ToFloatNode(e.binRight)
        e.fastOp = fboDivFloat; e.typ = tFloat
        if isU64(lt) or isU64(rt): e.lowered = true
      else:
        cfail("TypeError", "'/' requires (string, string) for path join or matching numbers, got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    of "div":
      if sameType(lt, tInt) and sameType(rt, tInt): e.fastOp = fboDivInt; e.typ = tInt
      else: cfail("TypeError", "'div' requires (int, int)", e.line, tc.curFile)
    of "mod":
      if sameType(lt, tInt) and sameType(rt, tInt): e.fastOp = fboModInt; e.typ = tInt
      else: cfail("TypeError", "'mod' requires (int, int)", e.line, tc.curFile)
    of "..", "..<":
      if sameType(lt, tInt) and sameType(rt, tInt): e.typ = NType(kind: tkSeq, seqElem: tInt)
      else: cfail("TypeError", "Range '" & e.binOp & "' requires (int, int)", e.line, tc.curFile)
    of "&":
      if sameType(lt, tStr) and sameType(rt, tStr): e.fastOp = fboConcatStr; e.typ = tStr
      elif lt.kind == tkSeq and sameType(lt, rt): e.fastOp = fboConcatSeq; e.typ = lt
      else: cfail("TypeError", "'&' requires (string, string) or (seq[T], seq[T])", e.line, tc.curFile)
    of "==", "!=":
      if not sameType(lt, rt):
        cfail("TypeError", "Cannot compare '" & $lt & "' and '" & $rt & "'", e.line, tc.curFile)
      if lt.kind == tkInt and rt.kind == tkInt:
        e.fastOp = if e.binOp == "==": fboEqInt else: fboNeInt
      e.typ = tBool
    of "<", "<=", ">", ">=":
      if lt.kind in {tkInt, tkFloat, tkStr, tkEnum} and sameType(lt, rt):
        if lt.kind == tkInt and rt.kind == tkInt:
          e.fastOp = case e.binOp
            of "<": fboLtInt
            of "<=": fboLeInt
            of ">": fboGtInt
            else: fboGeInt
        elif lt.kind == tkFloat and rt.kind == tkFloat:
          e.fastOp = case e.binOp
            of "<": fboLtFloat
            of "<=": fboLeFloat
            of ">": fboGtFloat
            else: fboGeFloat
        e.typ = tBool
      else:
        cfail("TypeError", "Comparison '" & e.binOp & "' not valid for (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    of "and":
      if sameType(lt, tBool) and sameType(rt, tBool): e.fastOp = fboAnd; e.typ = tBool
      elif lt.kind == tkInt and rt.kind == tkInt: e.fastOp = fboAndInt; e.typ = tInt
      else: cfail("TypeError", "'and' requires (bool, bool) or (int, int), got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    of "or":
      if sameType(lt, tBool) and sameType(rt, tBool): e.fastOp = fboOr; e.typ = tBool
      elif lt.kind == tkInt and rt.kind == tkInt: e.fastOp = fboOrInt; e.typ = tInt
      else: cfail("TypeError", "'or' requires (bool, bool) or (int, int), got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    of "xor":
      if sameType(lt, tBool) and sameType(rt, tBool): e.fastOp = fboXorBool; e.typ = tBool
      elif lt.kind == tkInt and rt.kind == tkInt: e.fastOp = fboXorInt; e.typ = tInt
      else: cfail("TypeError", "'xor' requires (bool, bool) or (int, int), got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    of "shl", "shr", "ashr":
      if lt.kind == tkInt and rt.kind == tkInt:
        if e.binOp == "shl": e.fastOp = fboShlInt
        elif e.binOp == "shr": e.fastOp = fboShrInt
        else: e.fastOp = fboAshrInt
        e.typ = tInt
      else: cfail("TypeError", "'" & e.binOp & "' requires (int, int), got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    of "in", "notin":
      if rt.kind == tkSeq and sameType(lt, rt.seqElem): e.typ = tBool
      elif rt.kind == tkTable and sameType(lt, rt.tabKey): e.typ = tBool
      elif rt.kind == tkJson and sameType(lt, tStr): e.typ = tBool
      elif sameType(lt, tStr) and sameType(rt, tStr): e.typ = tBool
      else: cfail("TypeError", "'" & e.binOp & "' invalid for (" & $lt & ", " & $rt & ")", e.line, tc.curFile)
    else:
      cfail("TypeError", "Unknown operator '" & e.binOp & "'", e.line, tc.curFile)
  of ekSeqLit:
    if e.seqItems.len == 0:
      e.typ = NType(kind: tkSeq, seqElem: tAny)
    else:
      let first = tc.checkExpr(e.seqItems[0])
      for i in 1 ..< e.seqItems.len:
        var it = tc.checkExpr(e.seqItems[i])
        if isSizedNum(first) and not sameType(first, it) and tc.litToSized(e.seqItems[i], first): it = first
        if not sameType(first, it):
          cfail("TypeError", "Seq elements must match: expected " & $first & ", got " & $it, e.line, tc.curFile)
      e.typ = NType(kind: tkSeq, seqElem: first)
  of ekTableLit:
    if e.tabPairs.len > 0 and e.tabPairs[0].v.isNil:
      # set literal {a, b, c} (the parser leaves the values nil)
      let s0 = tc.checkExpr(e.tabPairs[0].k)
      if not setElemOk(s0):
        cfail("TypeError", "Set element must be int, string, bool, enum, float or tuple, got '" & $s0 & "'",
              e.line, tc.curFile)
      for i in 1 ..< e.tabPairs.len:
        let si = tc.checkExpr(e.tabPairs[i].k)
        if not sameType(s0, si):
          cfail("TypeError", "Set elements must all have the same type: expected " & $s0 & ", got " & $si,
                e.line, tc.curFile)
      e.typ = newSetType(s0)
    elif e.tabPairs.len == 0:
      e.typ = NType(kind: tkTable, tabKey: tAny, tabVal: tAny)
    else:
      let k0 = tc.checkExpr(e.tabPairs[0].k)
      let v0 = tc.checkExpr(e.tabPairs[0].v)
      if k0.kind notin {tkStr, tkInt, tkBool, tkEnum}:
        cfail("TypeError", "Table key must be string, int, bool, or enum", e.line, tc.curFile)
      for i in 1 ..< e.tabPairs.len:
        let ki = tc.checkExpr(e.tabPairs[i].k)
        let vi = tc.checkExpr(e.tabPairs[i].v)
        if not sameType(k0, ki) or not sameType(v0, vi):
          cfail("TypeError", "Inconsistent key/value types in Table literal", e.line, tc.curFile)
      e.typ = NType(kind: tkTable, tabKey: k0, tabVal: v0)
  of ekTupleLit:
    var fs: seq[tuple[name: string, typ: NType]]
    for it in e.tupItems: fs.add((it.name, tc.checkExpr(it.val)))
    e.typ = NType(kind: tkTuple, tupFields: fs)
  of ekIndex:
    let tt = tc.checkExpr(e.idxTarget)
    let it = tc.checkExpr(e.idxExpr)
    case tt.kind
    of tkSeq:
      if not sameType(it, tInt): cfail("TypeError", "Seq index must be int", e.line, tc.curFile)
      e.typ = tt.seqElem
    of tkStr:
      if not sameType(it, tInt): cfail("TypeError", "String index must be int", e.line, tc.curFile)
      e.typ = tStr
    of tkTable:
      if tt.tabIsSet: cfail("TypeError", "A set cannot be indexed; use 'x in s' or contains(s, x)", e.line, tc.curFile)
      if e.idxFromBack: cfail("TypeError", "'^' index is not valid on Table", e.line, tc.curFile)
      if not sameType(it, tt.tabKey):
        cfail("TypeError", "Table key mismatch: expected " & $tt.tabKey & ", got " & $it, e.line, tc.curFile)
      e.typ = tt.tabVal
    of tkJson:
      if e.idxFromBack: cfail("TypeError", "'^' index is not valid on JsonNode", e.line, tc.curFile)
      if it.kind notin {tkStr, tkInt}:
        cfail("TypeError", "JsonNode index must be string or int", e.line, tc.curFile)
      e.typ = tJson
    of tkTuple:
      if e.idxExpr.kind != ekInt or e.idxFromBack:
        cfail("TypeError", "Tuple index must be a constant non-negative int literal", e.line, tc.curFile)
      let idx = e.idxExpr.intVal
      if idx < 0 or idx >= tt.tupFields.len:
        cfail("TypeError", "Tuple index " & $idx & " out of bounds", e.line, tc.curFile)
      e.typ = tt.tupFields[idx].typ
    else:
      if not e.idxFromBack and tc.tryUserIndex(e): return e.typ
      cfail("TypeError", "Cannot index value of type '" & $tt & "'", e.line, tc.curFile)
  of ekSlice:
    let tt = tc.checkExpr(e.slTarget)
    if tt.kind notin {tkStr, tkSeq}:
      cfail("TypeError", "Slicing is only supported on string and seq[T], got " & $tt, e.line, tc.curFile)
    if not sameType(tc.checkExpr(e.slStart), tInt) or not sameType(tc.checkExpr(e.slEnd), tInt):
      cfail("TypeError", "Slice bounds must be int", e.line, tc.curFile)
    e.typ = tt
  of ekDot:
    if e.dotTarget.kind == ekDot and e.dotTarget.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.dotTarget.identName)
      let (okT, et) = lookupModuleType(mods, e.dotTarget.dotField)
      if okT:
        if et.kind == tkEnum:
          let idx = et.enumMembers.find(e.dotField)
          if idx < 0:
            cfail("TypeError", "'" & e.dotField & "' is not a member of enum '" & et.enumName & "'", e.line, tc.curFile)
          let idNode = Expr(line: e.line, kind: ekIdent, identName: e.dotField)
          tc.bindIdent(idNode, SymInfo(typ: et, mutable: false, isGlobal: true, isEnumConst: true, slot: idx))
          e[] = idNode[]
          return e.typ
    if e.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.identName)
      if mods.len > 0:
        let mname = e.dotTarget.identName
        let fname = e.dotField
        let (ok, info) = tc.lookupQualifiedSym(mods, fname)
        if ok:
          let cands = collectModuleProcCandidates(mods, fname)
          if cands.len <= 1 and (info.typ.isNil or info.typ.kind != tkProc or info.isEnumConst):
            let idNode = Expr(line: e.line, kind: ekIdent, identName: fname)
            tc.bindIdent(idNode, info)
            e[] = idNode[]
            return e.typ
          # Zero-arg parenthesis-less call `mod.procName` or first-class proc value `let fn = mod.procName`
          let (uOk, _) = tc.userProcAccepts(fname, @[], e.line, @[], mods)
          if uOk:
            let dotCopy = Expr(line: e.line, kind: ekDot, dotTarget: e.dotTarget, dotField: fname)
            let callNode = Expr(line: e.line, kind: ekCall, callTarget: dotCopy, callArgs: @[], callNamed: @[])
            e[] = callNode[]
            return tc.checkExpr(e)
          let idNode = Expr(line: e.line, kind: ekIdent, identName: fname)
          tc.bindIdent(idNode, info)
          e[] = idNode[]
          return e.typ
        let (uOk, _) = tc.userProcAccepts(fname, @[], e.line, @[], mods)
        if uOk:
          let dotCopy = Expr(line: e.line, kind: ekDot, dotTarget: e.dotTarget, dotField: fname)
          let callNode = Expr(line: e.line, kind: ekCall, callTarget: dotCopy, callArgs: @[], callNamed: @[])
          e[] = callNode[]
          return tc.checkExpr(e)
        let modTmpls = collectModuleTemplates(mods, fname)
        if modTmpls.len > 0:
          tc.expandTemplate(e, modTmpls, fname, @[])
          return e.typ
        if nativeModuleOwns(mods, fname):
          let (isMc, mcv) = mathConstVal(fname)      # `math.PI`: the same literal as the unqualified constant
          if isMc:
            let fl = Expr(line: e.line, kind: ekFloat, floatVal: mcv, typ: tFloat)
            e[] = fl[]
            return tFloat
          let (bOk, bt) = tc.checkBuiltinCall(fname, @[], e.line, true)
          if bOk:
            tc.checkFuncBuiltin(fname, e.line)
            let callNode = Expr(line: e.line, kind: ekCall,
                                callTarget: Expr(line: e.line, kind: ekIdent, identName: fname),
                                callArgs: @[], callNamed: @[], callStd: true, typ: bt)
            e[] = callNode[]
            return e.typ
        cfail("TypeError", "Undeclared identifier '" & fname & "' in module '" & mname & "'", e.line, tc.curFile)
    if e.dotTarget.kind == ekIdent and e.dotTarget.identName in tc.types:
      let et = tc.types[e.dotTarget.identName]
      if et.kind == tkEnum:
        tc.requireNativeType(e.dotTarget.identName, e.line)
        if e.dotField notin et.enumMembers:
          cfail("TypeError", "'" & e.dotField & "' is not a member of enum '" & et.enumName & "'", e.line, tc.curFile)
        e.typ = et; return e.typ
    let tt = tc.checkExpr(e.dotTarget)
    if e.dotField == "len" and tt.kind in {tkSeq, tkStr, tkTable, tkTuple, tkJson}:
      e.typ = tInt; return e.typ
    if e.dotField == "name" and isExcType(tt):
      var userName = false
      for f in tt.objFields:
        if f.name == "name": userName = true
      if not userName:
        e.typ = tStr; return e.typ
    var hasField = false
    if tt.kind == tkTuple:
      for f in tt.tupFields:
        if f.name == e.dotField: hasField = true
    elif tt.kind == tkObject:
      for f in tt.objFields:
        if f.name == e.dotField:
          if f.isPrivate and tc.curFile != f.ownerFile:
            cfail("TypeError", "Field '" & e.dotField & "' is private", e.line, tc.curFile)
          hasField = true
    if not hasField:
      # Nim lets you drop the parentheses: `x.name` means `name(x)`
      let (userProc, _) = tc.userProcAccepts(e.dotField, @[e.dotTarget], e.line)
      var isBuiltin = false
      if not userProc:
        let (okSym, symInfo) = tc.scope.lookupSym(e.dotField)
        let userDeclared = okSym and symInfo.typ.kind == tkProc
        if not userDeclared:
          let (bOk, _) = tc.checkBuiltinCall(e.dotField, @[e.dotTarget], e.line)
          isBuiltin = bOk
      if isBuiltin or userProc:
        let dotCopy = Expr(line: e.line, kind: ekDot, dotTarget: e.dotTarget, dotField: e.dotField)
        let callNode = Expr(line: e.line, kind: ekCall, callTarget: dotCopy, callArgs: @[], callNamed: @[])
        e[] = callNode[]
        return tc.checkExpr(e)
    case tt.kind
    of tkTuple:
      for f in tt.tupFields:
        if f.name == e.dotField: e.typ = f.typ; return e.typ
      cfail("TypeError", "Tuple has no field '" & e.dotField & "'", e.line, tc.curFile)
    of tkObject:
      for f in tt.objFields:
        if f.name == e.dotField: e.typ = f.typ; return e.typ
      cfail("TypeError", "Object '" & tt.objName & "' has no field '" & e.dotField & "'", e.line, tc.curFile)
    else:
      cfail("TypeError", "Cannot access field '" & e.dotField & "' on type '" & $tt & "'" & tc.nativeHint(e.dotField), e.line, tc.curFile)
  of ekNil:
    e.typ = tNil
  of ekBlock:
    # INVARIANT: a statement list `( stmts; value )` declares into the enclosing scope, so it is checked ONCE: argument expressions
    # can be visited several times (6.2) and a second visit would declare its names again.
    if e.blkNoScope and e.typ != nil: return e.typ
    inc tc.blockDepth
    tc.exprBlockStack.add((tc.loopDepth, tc.blockLabels.len))
    if e.blkLabel.len > 0: tc.blockLabels.add(e.blkLabel)
    let blkSaved = tc.scope
    if not e.blkNoScope: tc.scope = newScope(blkSaved)
    var blkType = tVoid
    for idx in 0 ..< e.blkBody.len:
      let st = e.blkBody[idx]
      if idx == e.blkBody.len - 1 and st.kind == skExpr:
        blkType = tc.checkExpr(st.exprStmt)
      elif idx == e.blkBody.len - 1 and st.kind in {skIf, skCase, skTry}:
        tc.checkStmt(st)
        blkType = tc.stmtsTailType(@[st])[0]    # value of the branch that ran
      else:
        tc.checkStmt(st)
    tc.scope = blkSaved
    if e.blkLabel.len > 0: tc.blockLabels.setLen(tc.blockLabels.len - 1)
    discard tc.exprBlockStack.pop()
    dec tc.blockDepth
    e.typ = blkType
  of ekLambda:
    var pTypes: seq[ProcParamType]
    for pi in 0 ..< e.lamParams.len:
      let p = e.lamParams[pi]
      var pt: NType
      if p.typ.isNil:
        # untyped parameter: the type comes from the context (hintLambda in 08)
        if pi < e.lamHint.len and not e.lamHint[pi].isNil:
          pt = e.lamHint[pi]
        else:
          cfail("TypeError", "Cannot infer the type of lambda parameter '" & p.name & "': write it as (" & p.name &
                ": T) => ..., or use the lambda where its proc type is known (an argument of map/filter/any/all/foldl " &
                "or of a proc with a proc-typed parameter, a variable or return value with a declared proc type)",
                e.line, tc.curFile)
      else:
        pt = tc.resolveType(p.typ)
      if not p.defaultExpr.isNil and not sameType(pt, tc.checkExpr(p.defaultExpr)):
        cfail("TypeError", "Default value mismatch for parameter '" & p.name & "'", e.line, tc.curFile)
      pTypes.add(ProcParamType(name: p.name, typ: pt, isVar: p.isVar,
                               hasDefault: not p.defaultExpr.isNil, defaultExpr: p.defaultExpr))
    let savedScope = tc.scope
    let savedRet = tc.curRet
    let savedIterL = tc.curIsIter
    tc.curIsIter = false
    let savedProcId = tc.curProcId
    let savedLocalCount = tc.curLocalCount
    let newPid = tc.nextProcId; inc tc.nextProcId
    tc.curProcId = newPid
    tc.curLocalCount = 0
    tc.scope = newScope(savedScope)
    let savedExprBlocks = tc.exprBlockStack
    tc.exprBlockStack = @[]
    # NOTE(design): a body is a fresh `break` / `continue` context (see skProc in 11, section 22, D11)
    let savedLoopDepth = tc.loopDepth
    let savedBlockDepth = tc.blockDepth
    let savedBlockLabels = tc.blockLabels
    tc.loopDepth = 0
    tc.blockDepth = 0
    tc.blockLabels = @[]
    tc.fnStack.add((newPid, false))
    e.lamProcId = newPid
    e.lamResultSlot = -1
    var retT: NType
    if e.lamInferRet:
      for p in pTypes: discard tc.allocVarSlot(p.name, p.typ, p.isVar)
      let lamExpr = (if e.lamBody[0].kind == skReturn: e.lamBody[0].retExpr
                     else: e.lamBody[0].exprStmt)
      retT = tc.checkExpr(lamExpr)
      if retT.kind != tkVoid:
        e.lamBody[0] = Stmt(line: e.line, kind: skReturn, retExpr: lamExpr)
    else:
      retT = tc.resolveType(e.lamRet)
      if retT.kind != tkVoid:
        let (_, rSlot) = tc.allocVarSlot("result", retT, true)
        e.lamResultSlot = rSlot
      for p in pTypes: discard tc.allocVarSlot(p.name, p.typ, p.isVar)
      tc.curRet = retT
      for i in 0 ..< e.lamBody.len:
        if i == e.lamBody.len - 1 and retT.kind != tkVoid and e.lamBody[i].kind == skExpr and
           not tc.isTemplateExpr(e.lamBody[i].exprStmt):
          let exprT = tc.checkExpr(e.lamBody[i].exprStmt)
          if sameType(retT, exprT):
            e.lamBody[i] = Stmt(line: e.lamBody[i].line, kind: skReturn, retExpr: e.lamBody[i].exprStmt)
            continue
        tc.checkStmt(e.lamBody[i])
        if i == e.lamBody.len - 1 and retT.kind != tkVoid:
          tc.checkTailNotDropped(e.lamBody, retT)
          convertTailValue(e.lamBody, retT)
    e.lamLocalCount = tc.curLocalCount
    e.lamUsesUp = tc.fnStack[^1].usesUp
    discard tc.fnStack.pop()
    tc.exprBlockStack = savedExprBlocks
    tc.loopDepth = savedLoopDepth
    tc.blockDepth = savedBlockDepth
    tc.blockLabels = savedBlockLabels
    tc.scope = savedScope
    tc.curRet = savedRet
    tc.curIsIter = savedIterL
    tc.curProcId = savedProcId
    tc.curLocalCount = savedLocalCount
    e.typ = NType(kind: tkProc, procParams: pTypes, procRet: retT)
  of ekCall:
    if tc.templates.len > 0:
      # section 25, D6: a template is decided at the head, before any argument is touched (an `untyped` argument may name something
      # that does not exist yet); the call node becomes its expansion
      let (tmplName, tmplUfcs, tmplCands) = tc.templateCallee(e)
      if tmplName.len > 0:
        tc.expandTemplateCall(e, tmplCands, tmplName, tmplUfcs)
        return e.typ
    if e.callBlkHi > 0:
      cfail("ParseError", "'" & exprToSrc(e.callTarget) & "' is not a template and cannot take a ':' block", e.line, tc.curFile)
    # explicit instantiation on a qualified callee:  mod.Box[int](...)   mod.first[int](xs)
    if e.callTarget.kind == ekIndex and e.callTarget.idxTarget.kind == ekDot and
       e.callTarget.idxTarget.dotTarget.kind == ekIdent:
      let qmods = tc.lookupModuleAlias(e.callTarget.idxTarget.dotTarget.identName)
      if qmods.len > 0:
        let gname = e.callTarget.idxTarget.dotField
        let gtmpl = lookupModuleGenericType(qmods, gname)
        if not gtmpl.isNil:
          let gtargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
          let gt = tc.instantiateGenericType(gname, gtargs, e.line, gtmpl)
          e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gt.objName)
        elif collectModuleGenericProcs(qmods, gname).len > 0:
          tc.explicitName = gname
          tc.explicitTypeArgs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
          e.callTarget = Expr(line: e.line, kind: ekDot,
                              dotTarget: e.callTarget.idxTarget.dotTarget, dotField: gname)
    # explicit instantiation:  Box[int](...)   newBox[int](x)   Pair[int, string](...)
    if e.callTarget.kind == ekIndex and e.callTarget.idxTarget.kind == ekIdent:
      let gname = e.callTarget.idxTarget.identName
      if gname in tc.genericTypes:
        let gtargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        let gt = tc.instantiateGenericType(gname, gtargs, e.line)
        e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gt.objName)
      elif gname in tc.genericProcs:
        tc.explicitName = gname
        tc.explicitTypeArgs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gname)
      elif gname in ["initHashSet", "initOrderedSet"]:
        # the node keeps its `initHashSet[T]` callee (idempotent re-checks); the VM recognises it by shape
        let sargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        if sargs.len != 1 or not setElemOk(sargs[0]):
          cfail("TypeError", "'" & gname & "[T]()' needs one element type: int, string, bool, enum, float or tuple",
                e.line, tc.curFile)
        if e.callArgs.len > 1 or e.callNamed.len > 0:
          cfail("TypeError", "'" & gname & "' takes at most the optional initialSize: int", e.line, tc.curFile)
        for ia in e.callArgs:
          if not sameType(tc.checkExpr(ia), tInt):
            cfail("TypeError", "'" & gname & "' initialSize must be int", e.line, tc.curFile)
        e.typ = newSetType(sargs[0])
        return e.typ
    # `mod.Obj(f: v)` becomes the plain constructor, so the VM sees the usual shape
    if e.callTarget.kind == ekDot and e.callTarget.dotTarget.kind == ekIdent:
      let cmods = tc.lookupModuleAlias(e.callTarget.dotTarget.identName)
      if cmods.len > 0:
        let (okT, qt) = lookupModuleType(cmods, e.callTarget.dotField)
        if okT and qt.kind == tkObject:
          e.callTarget = Expr(line: e.line, kind: ekIdent, identName: qt.objName)
          e.callStd = true      # INVARIANT(20.2 item 6): the rewritten node must not ask the native type gate when re-checked (6.2)
    if e.callTarget.kind == ekIdent and e.callTarget.identName in tc.types:
      let ot = tc.types[e.callTarget.identName]
      if ot.kind == tkObject:
        if not e.callStd: tc.requireNativeType(e.callTarget.identName, e.line)
        if e.callArgs.len > 0:
          cfail("TypeError", "Object '" & ot.objName & "' construction requires named fields (field: val)", e.line, tc.curFile)
        var hasStaticDisc = false
        var staticTag = ""
        for na in e.callNamed:
          if na.name == ot.discName:
            let (ok, tg) = tc.staticLiteralTag(na.val)
            if ok: hasStaticDisc = true; staticTag = tg
        for na in e.callNamed:
          var found = false
          for fd in ot.objFields:
            if fd.name == na.name:
              found = true
              if fd.isPrivate and tc.curFile != fd.ownerFile:
                cfail("TypeError", "Field '" & na.name & "' is private", e.line, tc.curFile)
              let vt = tc.checkExpr(na.val)
              if not tc.coerceTo(na.val, vt, fd.typ):
                cfail("TypeError", "Field '" & na.name & "' expects " & $fd.typ & ", got " & $vt, e.line, tc.curFile)
              if hasStaticDisc and not isStaticFieldActive(ot, staticTag, fd):
                cfail("TypeError", "Field '" & na.name & "' is not active when '" &
                      ot.discName & "' is '" & staticTag & "'", e.line, tc.curFile)
              break
          if not found:
            cfail("TypeError", "Object '" & ot.objName & "' has no field '" & na.name & "'", e.line, tc.curFile)
        e.typ = ot; return e.typ

    # D20 (section 25, follow-up of T12): a type name that is not an object is called like the conversion of its builtin type: `F(3)` after
    # `type F = float`, `T(x)` for a name that `bindTypeParams` bound (generic proc, template). A name that is also a symbol (a variable, a
    # proc) keeps its meaning, a name that already is a conversion (`float`, `byte`) is not touched, and a type with no conversion builtin
    # (string, seq, enum, ...) takes the path it took before.
    if e.callTarget.kind == ekIdent and e.callTarget.identName in tc.types and not tc.scope.lookupSym(e.callTarget.identName)[0]:
      const convNames = ["int", "float", "bool", "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64",
                         "uint", "float32", "float64"]
      if e.callTarget.identName notin convNames:
        let convT = tc.types[e.callTarget.identName]
        for cn in convNames:
          if cn in tc.types and sameType(tc.types[cn], convT):
            e.callTarget = Expr(line: e.callTarget.line, kind: ekIdent, identName: cn)
            break

    let hasNamed = e.callNamed.len > 0     # proc call with named arguments: lowered to a positional call below

    if e.callTarget.kind == ekDot:
      let recv = e.callTarget.dotTarget
      let mname = e.callTarget.dotField
      if recv.kind == ekIdent:
        let mods = tc.lookupModuleAlias(recv.identName)
        if mods.len > 0:
          let modAlias = recv.identName
          if mname == "fromJson" and e.callArgs.len == 1 and e.callArgs[0].kind == ekFromJson and nativeModuleOwns(mods, mname):
            e.callArgs[0].fjStd = true     # INVARIANT: the qualified form never asks the import gate, re-checks included
          let (userOk, userT) = tc.userProcAccepts(mname, e.callArgs, e.line, e.callNamed, mods)
          if userOk:
            if hasNamed:
              e.callArgs = lastCandArgs
              e.callNamed = @[]
            let uIdent = Expr(line: e.line, kind: ekIdent, identName: mname)
            tc.bindIdent(uIdent, lastCandInfo)
            tc.applyArgConversions(lastCandInfo.typ, e.callArgs)
            e.callTarget = uIdent
            e.callUser = true
            e.typ = userT
            return e.typ
          let overloadSet = collectModuleProcCandidates(mods, mname)
          let modGens = collectModuleGenericProcs(mods, mname)
          if hasNamed and overloadSet.len == 1 and modGens.len == 0:
            let oargs = tc.arrangeNamedArgs(overloadSet[0].typ.procParams, e.callArgs, e.callNamed, e.line,
                                            "'" & modAlias & "." & mname & "'")
            tc.checkProcCallSig(overloadSet[0].typ, oargs, e.line, "'" & modAlias & "." & mname & "'")
          if overloadSet.len > 1:
            var sigs: seq[string]
            for c in overloadSet: sigs.add($c.typ)
            cfail("TypeError", "No overload of '" & modAlias & "." & mname &
                  "' accepts these arguments; candidates: " & sigs.join(", "), e.line, tc.curFile)
          if overloadSet.len == 1:
            tc.checkProcCallSig(overloadSet[0].typ, e.callArgs, e.line, "'" & modAlias & "." & mname & "'")
          let (okSym, symInfo) = tc.lookupQualifiedSym(mods, mname)
          if okSym and not symInfo.typ.isNil and symInfo.typ.kind == tkProc and not symInfo.isEnumConst:
            let uIdent = Expr(line: e.line, kind: ekIdent, identName: mname)
            tc.bindIdent(uIdent, symInfo)
            e.callTarget = uIdent
            if hasNamed:
              e.callArgs = tc.arrangeNamedArgs(symInfo.typ.procParams, e.callArgs, e.callNamed, e.line, "proc")
              e.callNamed = @[]
            tc.checkProcCallSig(symInfo.typ, e.callArgs, e.line, "proc")
            if tc.curIsFunc and not symInfo.typ.procIsPure:
              cfail("TypeError", "a 'func' can only call other funcs (this call may have side effects)",
                    e.line, tc.curFile)
            tc.applyArgConversions(symInfo.typ, e.callArgs)
            e.typ = symInfo.typ.procRet
            return e.typ
          if modGens.len > 0:
            cfail("TypeError", "No instantiation of generic proc '" & modAlias & "." & mname &
                  "' accepts these arguments", e.line, tc.curFile)
          if okSym:
            cfail("TypeError", "Cannot call non-proc value '" & modAlias & "." & mname & "' of type '" &
                  $symInfo.typ & "'", e.line, tc.curFile)
          if nativeModuleOwns(mods, mname):
            if mname == "fromJson" and e.callArgs.len == 1 and e.callArgs[0].kind == ekFromJson:
              let fj = e.callArgs[0]
              e[] = fj[]
              return tc.checkExpr(e)
            var bArgs = e.callArgs
            if hasNamed:
              if not builtinAcceptsNamed(mname):
                cfail("TypeError", "'" & mname & "' does not accept named arguments", e.line, tc.curFile)
              bArgs = tc.arrangeBuiltinNamed(mname, e.callArgs, e.callNamed, e.line, false)
            let (isB, bt) = tc.checkBuiltinCall(mname, bArgs, e.line, true)
            if isB:
              tc.checkFuncBuiltin(mname, e.line)
              e.callTarget = Expr(line: e.line, kind: ekIdent, identName: mname)
              e.callArgs = bArgs
              e.callNamed = @[]
              e.callStd = true      # INVARIANT: a re-check of this plain call (6.2) must pass the gate too
              e.typ = bt
              return e.typ
          cfail("TypeError", "Undeclared proc '" & mname & "' in module '" & modAlias & "'", e.line, tc.curFile)
      let recvT = tc.checkExpr(recv)
      var isFieldProc = false
      if recvT.kind == tkObject:
        for fd in recvT.objFields:
          if fd.name == mname and fd.typ.kind == tkProc: isFieldProc = true
      elif recvT.kind == tkTuple:
        for fd in recvT.tupFields:
          if fd.name == mname and fd.typ.kind == tkProc: isFieldProc = true
      if not isFieldProc:
        var ufcsArgs = @[recv] & e.callArgs
        let (userOk, userT) = tc.userProcAccepts(mname, ufcsArgs, e.line, e.callNamed)
        if userOk:
          if hasNamed:
            ufcsArgs = lastCandArgs      # receiver first, then the named arguments in parameter order
            e.callNamed = @[]
          # rewrite `x.f(a)` into the plain call `f(x, a)` bound to the chosen overload
          let uIdent = Expr(line: e.line, kind: ekIdent, identName: mname)
          tc.bindIdent(uIdent, lastCandInfo)
          tc.applyArgConversions(lastCandInfo.typ, ufcsArgs)
          e.callTarget = uIdent
          e.callArgs = ufcsArgs
          e.callUser = true
          e.typ = userT
          return e.typ
        if hasNamed and builtinAcceptsNamed(mname) and tc.nativeVisible(mname):
          let barr = tc.arrangeBuiltinNamed(mname, ufcsArgs, e.callNamed, e.line,
                                            tc.collectProcCandidates(mname).len > 0)
          if barr.len > 0:
            ufcsArgs = barr                 # receiver first, then the arguments in parameter order
            e.callArgs = barr[1 .. ^1]      # the ekDot call keeps its form; the VM builds callUfcsArgs from this
            e.callNamed = @[]
        if e.callNamed.len > 0:
          cfail("TypeError", "No proc '" & mname & "' accepts these arguments (named arguments are only " &
                "supported for user-defined procs; check the parameter names and types)" & tc.nativeHint(mname), e.line, tc.curFile)
        let (isB, bt) = tc.checkBuiltinCall(mname, ufcsArgs, e.line)
        if isB:
          tc.checkFuncBuiltin(mname, e.line)
          if mname == "toHex" and e.callArgs.len == 0 and isSizedInt(recvT):
            # D7 (21.8 round A): `x.toHex()` of a sized int gets its width (bits / 4 digits) from the static type; the VM stays type-erased
            e.callArgs.add(Expr(line: e.line, kind: ekInt, intVal: recvT.intBits div 4, typ: tInt))
          e.typ = bt; return e.typ
        let (ok, sinfo) = tc.scope.lookupSym(mname)
        if ok and sinfo.typ.kind == tkProc:
          tc.checkProcCallSig(sinfo.typ, ufcsArgs, e.line, "'" & mname & "'")
          e.typ = sinfo.typ.procRet; return e.typ
        cfail("TypeError", "Unknown method or proc '" & mname & "' for type '" & $recvT & "'" & tc.nativeHint(mname), e.line, tc.curFile)

    if e.callTarget.kind == ekIdent:
      let fnName = e.callTarget.identName
      let stdOk = e.callStd or tc.nativeVisible(fnName)    # INVARIANT(20.2 item 3): callStd = rewritten qualified call
      let (userOk, userT) = tc.userProcAccepts(fnName, e.callArgs, e.line, e.callNamed)
      if userOk:
        if hasNamed:
          e.callArgs = lastCandArgs     # named arguments, put into parameter order
          e.callNamed = @[]
        tc.bindIdent(e.callTarget, lastCandInfo)   # binds the chosen overload's slot for the runtime call
        tc.applyArgConversions(lastCandInfo.typ, e.callArgs)
        e.callUser = true
        e.typ = userT
        return e.typ
      if hasNamed and stdOk and builtinAcceptsNamed(fnName):
        let barr = tc.arrangeBuiltinNamed(fnName, e.callArgs, e.callNamed, e.line,
                                          tc.collectProcCandidates(fnName).len > 0 or fnName in tc.genericProcs)
        if barr.len > 0:
          e.callArgs = barr
          e.callNamed = @[]                 # INVARIANT: after checking, callNamed of a proc/builtin call is empty
      if e.callNamed.len > 0:
        let only = tc.collectProcCandidates(fnName)
        if only.len == 1 and fnName notin tc.genericProcs:
          # a single candidate: report the precise reason (unknown / duplicate / missing argument, type mismatch)
          let oargs = tc.arrangeNamedArgs(only[0].typ.procParams, e.callArgs, e.callNamed, e.line, "'" & fnName & "'")
          tc.checkProcCallSig(only[0].typ, oargs, e.line, "'" & fnName & "'")
        cfail("TypeError", "No proc '" & fnName & "' accepts these arguments (named arguments are only " &
              "supported for user-defined procs; check the parameter names and types)" & tc.nativeHint(fnName), e.line, tc.curFile)
      if fnName == "newException":
        ensureExcTypes(tc)
        if e.callArgs.len == 2 and e.callArgs[0].kind == ekDot and e.callArgs[0].dotTarget.kind == ekIdent:
          let a0 = e.callArgs[0]
          let qt = tc.resolveQualifiedType(a0.dotTarget.identName, a0.dotField, @[], e.line)
          if qt.kind == tkObject:
            e.callArgs[0] = Expr(line: e.line, kind: ekIdent, identName: qt.objName)
        if e.callArgs.len != 2 or e.callArgs[0].kind != ekIdent or
           e.callArgs[0].identName notin tc.types or not isExcType(tc.types[e.callArgs[0].identName]):
          cfail("TypeError", "newException(ExceptionType, message: string) expects an exception type and a string", e.line, tc.curFile)
        if not sameType(tc.checkExpr(e.callArgs[1]), tStr):
          cfail("TypeError", "newException message must be a string", e.line, tc.curFile)
        e.typ = tc.types[e.callArgs[0].identName]; return e.typ
      if fnName == "getCurrentExceptionMsg" and e.callArgs.len == 0:
        e.typ = tStr; return e.typ
      if fnName == "getCurrentException" and e.callArgs.len == 0:
        ensureExcTypes(tc)
        e.typ = tc.types["Exception"]; return e.typ
      # getScrLibPath([followSymlink]): only the checker knows which file a call is written in.
      #   0 args -> becomes a string literal here (symlinks resolved, the default).
      #   1 arg  -> rewritten to getScrLibPath(followSymlink, realDir, rawDir); 09 accepts that form and the VM (13)
      #             picks one at run time, since followSymlink may be a runtime value.
      # Named arguments were already put into positional order above. With no file (REPL, -e, stdin) it stays a
      # plain builtin call and the VM answers with nash's start directory.
      if fnName == "getScrLibPath" and e.callArgs.len <= 1 and tc.curFile.len > 0:
        let slAbs = absolutePath(tc.curFile)
        let slReal = realDirOf(slAbs)
        if e.callArgs.len == 0:
          e[] = Expr(line: e.line, kind: ekStr, strVal: slReal, typ: tStr)[]
          return e.typ
        e.callArgs.add(Expr(line: e.line, kind: ekStr, strVal: slReal, typ: tStr))
        e.callArgs.add(Expr(line: e.line, kind: ekStr, strVal: parentDir(normalizedPath(slAbs)), typ: tStr))
      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line, e.callStd)
      if isB:
        tc.checkFuncBuiltin(fnName, e.line)
        if fnName == "toHex" and e.callArgs.len == 1 and isSizedInt(e.callArgs[0].typ):
          # D7 (21.8 round A): the width (bits / 4 digits) of a sized int comes from the static type; a plain `int` keeps the shortest even form
          e.callArgs.add(Expr(line: e.line, kind: ekInt, intVal: e.callArgs[0].typ.intBits div 4, typ: tInt))
        e.typ = bt; return e.typ
      if fnName in tc.genericProcs:
        cfail("TypeError", "No instantiation of generic proc '" & fnName & "' accepts these arguments " &
              "(the type parameters cannot be inferred, or a constraint is not satisfied)", e.line, tc.curFile)
      let overloadSet = tc.collectProcCandidates(fnName)
      if overloadSet.len > 1:
        var sigs: seq[string]
        for c in overloadSet: sigs.add($c.typ)
        cfail("TypeError", "No overload of '" & fnName & "' accepts these arguments; candidates: " &
              sigs.join(", "), e.line, tc.curFile)
      # a native builtin that is hidden (no import) and no user symbol of that name: say which import is missing
      if not stdOk and overloadSet.len == 0 and not tc.scope.lookupSym(fnName)[0]:
        cfail("TypeError", "Unknown proc '" & fnName & "'" & tc.nativeHint(fnName), e.line, tc.curFile)

    let fnT = tc.checkExpr(e.callTarget)
    if fnT.kind != tkProc:
      cfail("TypeError", "Cannot call non-proc value of type '" & $fnT & "'", e.line, tc.curFile)
    if hasNamed:
      e.callArgs = tc.arrangeNamedArgs(fnT.procParams, e.callArgs, e.callNamed, e.line, "proc")
      e.callNamed = @[]
    tc.checkProcCallSig(fnT, e.callArgs, e.line, "proc")
    if tc.curIsFunc and not fnT.procIsPure:
      cfail("TypeError", "a 'func' can only call other funcs (this call may have side effects)", e.line, tc.curFile)
    tc.applyArgConversions(fnT, e.callArgs)
    e.typ = fnT.procRet
  e.typ

