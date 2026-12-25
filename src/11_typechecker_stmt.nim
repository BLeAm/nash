# Every expression goes through here; outside the language server it only forwards to checkExprRaw (10).
proc checkExpr(tc: TypeChecker, e: Expr): NType =
  if semIndex.isNil or e.isNil or e.lowered: return tc.checkExprRaw(e)
  let pre = semEnter(tc, e)
  let lambda = e.kind == ekLambda
  if lambda: semIndex.owners.add(SemOwner(span: e.span, params: e.lamParams))
  semIndex.sites.add(SemSite(name: pre.name, span: pre.span))
  let depth = semIndex.sites.len
  var used = false
  try:
    result = tc.checkExprRaw(e)
  finally:
    used = semIndex.sites[depth - 1].used
    semIndex.sites.setLen(depth - 1)
    if lambda: discard semIndex.owners.pop()
  semLeave(tc, pre, used, result)

proc checkBlockScoped(tc: TypeChecker, stmts: seq[Stmt]) =
  let saved = tc.scope
  tc.scope = newScope(saved)
  for st in stmts: tc.checkStmt(st)
  tc.scope = saved

# Binds module `m` for one ImportItem; every name of `from M import a, b` must be exported by M.
proc bindImportItem(tc: TypeChecker, m: ModuleInfo, item: ImportItem, line: int) =
  if item.kind == 2:
    let es = m.exportScope()
    for name in item.names:
      let owner = nativeModuleOf(name)
      let inNative = owner.len > 0 and forwardsNative(m, owner, name)
      if not inNative and name notin es.syms and name notin es.overloads and name notin m.types and
          name notin m.genericTypes and name notin m.genericProcs and name notin m.templates:
        cfail("ImportError", "Module '" & m.shortName & "' has no exported symbol '" & name & "'", line, tc.curFile)
  tc.addImportBinding(m, item)

# Files that `raw` can name inside `dir` (an empty `dir` means `raw` is already a full path): `raw.nash`, `raw.nsh`,
# then the package form `raw/<last component>.nash|.nsh` when `raw` is a directory. A name with an explicit extension is one file.
proc importCandidatesIn(dir, raw: string): seq[string] =
  let stem = if dir.len == 0: raw else: dir / raw
  if raw.endsWith(".nash") or raw.endsWith(".nsh"): return @[stem]
  result = @[stem & ".nash", stem & ".nsh"]
  let last = extractFilename(raw)
  if last.len > 0 and dirExists(stem):
    result.add(stem / (last & ".nash"))
    result.add(stem / (last & ".nsh"))

proc addSearchDir(dirs: var seq[string], d: string) =
  if d.len == 0: return
  let n = normalizedPath(absolutePath(d))
  if n notin dirs: dirs.add(n)

# NOTE(design): search order of 19.4 for a plain name (`foo`, `lib/foo`): the importing file's directory (the working
# directory when there is no current file, as in the REPL), its `lib/`, the working directory, the `NASH_PATH` entries, then
# `std/` and `lib/` next to the nash binary. A directory is searched once even if two steps name it.
proc importSearchDirs(tc: TypeChecker): seq[string] =
  let base = if tc.dirStack.len > 0: tc.dirStack[^1] else: getCurrentDir()
  addSearchDir(result, base)
  addSearchDir(result, base / "lib")
  addSearchDir(result, getCurrentDir())
  for d in getEnv("NASH_PATH").split(PathSep):
    addSearchDir(result, d)
  for sub in ["std", "lib"]:
    let d = getAppDir() / sub
    if dirExists(d): addSearchDir(result, d)

# The file a path really names (symbolic links followed); the path itself when that cannot be determined.
proc realFileOf(path: string): string =
  try: normalizedPath(expandFilename(path))
  except OSError: path

# INVARIANT: one file has one module path. A file reached again through another (symbolic link) path gets the path it
# was first loaded by, so tc.modules / loadedModules / loadingStack stay keyed by plain paths.
proc knownPath(tc: TypeChecker, path: string): string =
  let real = realFileOf(path)
  for k in tc.loadingStack:
    if realFileOf(k) == real: return k
  for k in tc.loadedModules.keys:
    if realFileOf(k) == real: return k
  path

# Roadmap 28 (L2): the language server puts its open documents here (24b), so that an import of a file with
# unsaved changes is checked as the editor shows it. Empty outside the server. Keys are normalised absolute paths.
var sourceOverlay: Table[string, string]
var sourceReads: seq[string]      # files read for imports since the server last cleared it

proc readSource(path: string): string =
  if path notin sourceReads: sourceReads.add(path)
  if path in sourceOverlay: sourceOverlay[path] else: readFile(path)

# CONTRACT(11->importers): `import`, `include`, `export` and the `*` pre-scan all resolve through here. The result is
# normalised (no `..`, no `./`) because the absolute path is the key of tc.modules / tc.loadedModules / tc.loadingStack.
# `./x` and `../x` are looked up only relative to the importing file; an absolute path is used as is.
proc resolveImportPath(tc: TypeChecker, raw: string, line: int): string =
  let isAbs = isAbsolute(raw)
  let isRel = raw.startsWith("./") or raw.startsWith("../")
  var dirs: seq[string]
  if isAbs: dirs = @[""]
  elif isRel: addSearchDir(dirs, if tc.dirStack.len > 0: tc.dirStack[^1] else: getCurrentDir())
  else: dirs = tc.importSearchDirs()
  for d in dirs:
    for c in importCandidatesIn(d, raw):
      if fileExists(c): return tc.knownPath(normalizedPath(absolutePath(c)))
  var msg = "Module not found: '" & raw & "' (searched: " & (if isAbs: "absolute path" else: dirs.join(", "))
  if not isAbs and not isRel and getEnv("NASH_PATH").len == 0: msg.add("; NASH_PATH is not set")
  msg.add(")")
  cfail("ImportError", msg, line, tc.curFile)

# Checks one `except` branch; returns the (isGlobal, slot) of its variable.
# Legacy `except e:` (no type) keeps `e` as the message string; `except T as e:` binds a `ref T`.
proc checkExcBranch(tc: TypeChecker, types: var seq[string], varName: string,
                    body: seq[Stmt], line: int): (bool, int) =
  var vt = tc.types["Exception"]
  # INVARIANT: the VM matches exceptions by plain type name, so `mod.Err` must not survive checking
  for i in 0 ..< types.len:
    let dot = types[i].find('.')
    if dot < 0: continue
    let qt = tc.resolveQualifiedType(types[i][0 ..< dot], types[i][dot + 1 .. ^1], @[], line)
    if not isExcType(qt):
      cfail("TypeError", "'" & types[i] & "' is not an exception type", line, tc.curFile)
    types[i] = qt.objName
  for tn in types:
    if tn notin tc.types or not isExcType(tc.types[tn]):
      cfail("TypeError", "'" & tn & "' is not an exception type", line, tc.curFile)
  if types.len == 1: vt = tc.types[types[0]]
  elif types.len == 0: vt = tStr
  let saved = tc.scope
  tc.scope = newScope(saved)
  var isG = false
  var sl = 0
  if varName.len > 0:
    let (g, s2) = tc.allocVarSlot(varName, vt, false)
    isG = g
    sl = s2
  for st in body: tc.checkStmt(st)
  tc.scope = saved
  (isG, sl)

# `pairs(x)` / `enumerate(x)` / `zip(a, b)` (builtin): `for a, b in ...` unpacks each yielded tuple.
proc isIterBuiltinCall(tc: TypeChecker, e: Expr): bool =
  if e.kind != ekCall: return false
  var nm = ""
  if e.callTarget.kind == ekIdent: nm = e.callTarget.identName
  elif e.callTarget.kind == ekDot: nm = e.callTarget.dotField
  nm in ["pairs", "enumerate", "zip"] and not tc.scope.lookupSym(nm)[0]

# `mitems(xs)` / `mpairs(xs)` / `mvalues(xs)` / `xs.mitems` / `xs.mitems()`  ->  (iterator name, container expression);
# ("", nil) for anything else. The caller still has to check that no user proc of that name exists.
proc mutIterParts(e: Expr): (string, Expr) =
  const mutNames = ["mitems", "mpairs", "mvalues"]
  if e.kind == ekCall and e.callNamed.len == 0:
    if e.callTarget.kind == ekIdent and e.callTarget.identName in mutNames and e.callArgs.len == 1:
      return (e.callTarget.identName, e.callArgs[0])
    if e.callTarget.kind == ekDot and e.callTarget.dotField in mutNames and e.callArgs.len == 0:
      return (e.callTarget.dotField, e.callTarget.dotTarget)
  elif e.kind == ekDot and e.dotField in mutNames:
    return (e.dotField, e.dotTarget)
  ("", nil)

# ---- generic procs: definition-time check of names (rev: generic-decl-check) ----
# RULE(generic declaration check): the body of a generic proc is only type-checked when the proc is instantiated (10), so a plain
# mistake such as an undeclared variable used to surface at the first call (or never). `checkGenericBodyNames` walks the body when
# the proc is DECLARED and reports `Undeclared identifier` for an identifier used as a value, like an ordinary proc does.
# It is deliberately conservative (no false positives are acceptable, type errors stay with the instantiation):
#   * only identifiers in value position are looked at: callees (`f(x)`, `f[int](x)`), the target of `x.f` and the target of `x[i]`
#     when it is not a known value (a type application such as `Box[int]`) are skipped; shell parts and `case` patterns are skipped;
#   * a name is known when it is a local of the walk (parameter, `result`, the proc itself, `var`/`let`, loop variable, lambda
#     parameter, `except` variable, nested proc), a type parameter, or anything the checker itself would resolve at this point
#     (`lookupSym`, a type, a generic type / proc, a module alias);
#   * a statement the walk cannot model (`type`, `import` / `include` / `from`, a nested generic proc) stops it silently.
type
  GenWalk = object
    scopes: seq[seq[string]]
    gnames: seq[string]
    stop: bool
    found: bool
    badName: string
    badLine: int

proc gwDeclare(w: var GenWalk, name: string) =
  if w.scopes.len == 0: w.scopes.add(newSeq[string]())
  w.scopes[^1].add(name)

proc gwKnownValue(tc: TypeChecker, w: GenWalk, name: string): bool =
  for sc in w.scopes:
    if name in sc: return true
  if name in w.gnames: return true
  tc.scope.lookupSym(name)[0]

proc gwKnown(tc: TypeChecker, w: GenWalk, name: string): bool =
  if tc.gwKnownValue(w, name): return true
  if name in tc.types or name in tc.genericTypes or name in tc.genericProcs or tc.visibleTemplates(name).len > 0: return true
  tc.lookupModuleAlias(name).len > 0

proc gwExpr(tc: TypeChecker, w: var GenWalk, e: Expr)
proc gwStmt(tc: TypeChecker, w: var GenWalk, s: Stmt)

proc gwStmts(tc: TypeChecker, w: var GenWalk, stmts: seq[Stmt]) =
  for st in stmts:
    if w.stop: return
    tc.gwStmt(w, st)

proc gwScoped(tc: TypeChecker, w: var GenWalk, stmts: seq[Stmt]) =
  w.scopes.add(newSeq[string]())
  tc.gwStmts(w, stmts)
  discard w.scopes.pop()

proc gwExpr(tc: TypeChecker, w: var GenWalk, e: Expr) =
  if e.isNil or w.stop: return
  case e.kind
  of ekInt, ekFloat, ekBool, ekStr, ekNil, ekShell: discard
  of ekIdent:
    if not tc.gwKnown(w, e.identName):
      w.stop = true
      w.found = true
      w.badName = e.identName
      w.badLine = e.line
  of ekUnary: tc.gwExpr(w, e.unExpr)
  of ekBinary:
    tc.gwExpr(w, e.binLeft)
    if e.binOp != "of": tc.gwExpr(w, e.binRight)     # `x of T`: the right side is a type
  of ekIfExpr:
    tc.gwExpr(w, e.ifeCond)
    tc.gwExpr(w, e.ifeThen)
    tc.gwExpr(w, e.ifeElse)
  of ekSeqLit:
    for it in e.seqItems: tc.gwExpr(w, it)
  of ekTableLit:
    for kv in e.tabPairs:
      tc.gwExpr(w, kv.k)
      tc.gwExpr(w, kv.v)
  of ekTupleLit:
    for f in e.tupItems: tc.gwExpr(w, f.val)
  of ekIndex:
    if e.idxTarget.kind == ekIdent:
      # `xs[i]` with a known value: check the index; anything else (`Box[int]`, `seq[T]`) is a type application
      if tc.gwKnownValue(w, e.idxTarget.identName): tc.gwExpr(w, e.idxExpr)
    else:
      tc.gwExpr(w, e.idxTarget)
      tc.gwExpr(w, e.idxExpr)
  of ekSlice:
    tc.gwExpr(w, e.slTarget)
    tc.gwExpr(w, e.slStart)
    tc.gwExpr(w, e.slEnd)
  of ekDot:
    # `m.f`, `Color.red`, `x.field`: a bare identifier may be a module alias or a type, so only a compound target is walked
    if e.dotTarget.kind != ekIdent: tc.gwExpr(w, e.dotTarget)
  of ekCall:
    if e.callTarget.kind notin {ekIdent, ekIndex}: tc.gwExpr(w, e.callTarget)
    for a in e.callArgs: tc.gwExpr(w, a)
    for n in e.callNamed: tc.gwExpr(w, n.val)
  of ekLambda:
    w.scopes.add(newSeq[string]())
    for p in e.lamParams: w.gwDeclare(p.name)
    w.gwDeclare("result")
    tc.gwStmts(w, e.lamBody)
    discard w.scopes.pop()
  of ekFromJson: tc.gwExpr(w, e.fjExpr)
  of ekBlock:
    if e.blkNoScope: tc.gwStmts(w, e.blkBody) else: tc.gwScoped(w, e.blkBody)

proc gwStmt(tc: TypeChecker, w: var GenWalk, s: Stmt) =
  if s.isNil or w.stop: return
  case s.kind
  of skVar:
    tc.gwExpr(w, s.varInit)
    for n in s.varNames: w.gwDeclare(n)
  of skAssign:
    tc.gwExpr(w, s.asgnTarget)
    tc.gwExpr(w, s.asgnVal)
  of skExpr: tc.gwExpr(w, s.exprStmt)
  of skEcho:
    for a in s.echoArgs: tc.gwExpr(w, a)
  of skIf:
    for br in s.ifBranches:
      tc.gwExpr(w, br.cond)
      tc.gwScoped(w, br.body)
    tc.gwScoped(w, s.ifElse)
  of skWhile:
    tc.gwExpr(w, s.whileCond)
    tc.gwScoped(w, s.whileBody)
  of skFor:
    tc.gwExpr(w, s.forIter)
    w.scopes.add(newSeq[string]())
    for v in s.forVars: w.gwDeclare(v)
    tc.gwStmts(w, s.forBody)
    discard w.scopes.pop()
  of skCase:
    tc.gwExpr(w, s.caseExpr)
    for br in s.caseBranches: tc.gwScoped(w, br.body)    # the patterns (enum members, ranges) are not looked at
    tc.gwScoped(w, s.caseElse)
  of skProc:
    if s.procGenericNames.len > 0 or s.procIsTemplate:
      w.stop = true
      return
    w.gwDeclare(s.procName)
    w.scopes.add(newSeq[string]())
    for p in s.procParams: w.gwDeclare(p.name)
    w.gwDeclare("result")
    tc.gwStmts(w, s.procBody)
    discard w.scopes.pop()
  of skTry:
    tc.gwScoped(w, s.tryBody)
    w.scopes.add(newSeq[string]())
    if s.excVar.len > 0: w.gwDeclare(s.excVar)
    tc.gwStmts(w, s.exceptBody)
    discard w.scopes.pop()
    for br in s.excMore:
      w.scopes.add(newSeq[string]())
      if br.varName.len > 0: w.gwDeclare(br.varName)
      tc.gwStmts(w, br.body)
      discard w.scopes.pop()
    tc.gwScoped(w, s.finallyBody)
  of skRaise: tc.gwExpr(w, s.raiseExpr)
  of skReturn: tc.gwExpr(w, s.retExpr)
  of skDiscard: tc.gwExpr(w, s.discardExpr)
  of skBreak, skContinue: discard
  of skGroup: tc.gwStmts(w, s.grpStmts)                  # declares into the enclosing scope (`var a, b = 0`)
  of skBlock: tc.gwScoped(w, s.blockBody)
  of skDefer: tc.gwScoped(w, s.deferBody)
  of skTypeDecl, skImport: w.stop = true                 # declares names the walk does not model

proc checkGenericBodyNames(tc: TypeChecker, s: Stmt) =
  var w = GenWalk(gnames: s.procGenericNames)
  w.scopes.add(newSeq[string]())
  w.gwDeclare(s.procName)
  for p in s.procParams: w.gwDeclare(p.name)
  w.gwDeclare("result")
  tc.gwStmts(w, s.procBody)
  if w.found:
    cfail("TypeError", "Undeclared identifier '" & w.badName & "'" & tc.nativeHint(w.badName), w.badLine, tc.curFile)

# ---- generic procs: redefinition (rev: generic-decl-check) ----
# RULE(generic redefinition): like an ordinary proc (`declareProcSym`), a generic proc whose signature equals that of a template
# already stored REPLACES it, and the instances made from the replaced template are removed from the scope (they would win the
# overload tie against the new template and keep running the old body). The signature is compared with the type parameters
# renamed by position, the return type is not part of it. An instance is remembered as (global slot, sigKey) in `procInst` of its
# template; the key guards against a slot that is reused after a REPL rollback.
proc tnKey(tn: TypeNode, gnames: seq[string]): string =
  if tn.isNil: return "_"
  result = (if tn.isRef: "ref " else: "")
  case tn.kind
  of tnNamed:
    let gi = gnames.find(tn.tnName)
    result.add(tn.tnModule & "." & (if tn.tnModule.len == 0 and gi >= 0: "#" & $gi else: tn.tnName))
    if tn.tnArgs.len > 0:
      result.add("[")
      for a in tn.tnArgs: result.add(tnKey(a, gnames) & ",")
      result.add("]")
  of tnSeq: result.add("seq[" & tnKey(tn.tnSeqElem, gnames) & "]")
  of tnTable: result.add("table[" & tnKey(tn.tnTabKey, gnames) & "," & tnKey(tn.tnTabVal, gnames) & "]")
  of tnTuple:
    result.add("(")
    for f in tn.tnTupFields: result.add(f.name & ":" & tnKey(f.typ, gnames) & ";")
    result.add(")")
  of tnProc:
    result.add("proc(")
    for p in tn.tnProcParams: result.add((if p.isVar: "var " else: "") & tnKey(p.typ, gnames) & ";")
    result.add("):" & tnKey(tn.tnProcRet, gnames))
  of tnEnum, tnObject: result.add("<decl>")

proc genericSigKey(s: Stmt): string =
  result = $s.procGenericNames.len & "|"
  for p in s.procParams:
    result.add((if p.isVar: "var " else: "") & tnKey(p.typ, s.procGenericNames) & ";")

# Removes from `list` the templates with the signature of `s` and returns them. A template of another module is never replaced
# (`tc.genericProcs` is still global, see 6 / known gap 15); one without a recorded home (not exported) belongs to the current module.
proc takeSameSigTemplates(tc: TypeChecker, list: var seq[Stmt], s: Stmt): seq[Stmt] =
  let key = genericSigKey(s)
  var keep: seq[Stmt]
  for old in list:
    if genericSigKey(old) == key:
      let home = tc.homeOfGenericProc(old)
      if home.isNil or home == tc.curModule:
        result.add(old)
        continue
    keep.add(old)
  list = keep

# Removes the instances of the template `old` from the current global scope.
proc dropGenericInstances(tc: TypeChecker, old: Stmt) =
  if old.procInst.len == 0: return
  let name = old.procName
  let gs = tc.globalScope
  proc isInst(c: SymInfo): bool =
    if not c.isGlobal or c.typ.isNil or c.typ.kind != tkProc: return false
    for it in old.procInst:
      if it.slot == c.slot and it.key == sigKey(c.typ): return true
    false
  var keep: seq[SymInfo]
  if name in gs.overloads:
    for c in gs.overloads[name]:
      if not isInst(c): keep.add(c)
    if keep.len > 0: gs.overloads[name] = keep
    else: gs.overloads.del(name)
  if name in gs.syms and isInst(gs.syms[name]):
    if keep.len > 0: gs.syms[name] = keep[^1]
    else: gs.syms.del(name)

proc checkStmtInner(tc: TypeChecker, s: Stmt)

proc moduleHasStarExports(stmts: seq[Stmt]): bool =
  for st in stmts:
    case st.kind
    of skGroup:
      # CONTRACT(11): only imported modules are scanned, where a `when isMainModule:` body is dropped (22, D16)
      if not st.whenMain and moduleHasStarExports(st.grpStmts): return true
    of skVar:
      for flag in st.varExported:
        if flag: return true
    of skProc:
      if st.procExported: return true
    of skTypeDecl:
      if st.tdExported: return true
      if st.tdBody.kind == tnObject:
        for flag in st.tdBody.tnCommonExported:
          if flag: return true
        for branch in st.tdBody.tnBranches:
          for flag in branch.fieldsExported:
            if flag: return true
    else:
      discard
  false

# Section 25, T5: when a top-level template expansion introduces the FIRST `*` declaration of a module whose AST pre-scan saw no `*`,
# switch the module to strict `*` mode and clear the tentative exports recorded for earlier unmarked declarations of this module.
proc promoteStarExports(tc: TypeChecker, marked: bool) =
  if not marked or tc.curModule.isNil or tc.curModule.hasStarExports: return
  if tc.curProcId != 0 or tc.scope != tc.globalScope: return
  let m = tc.curModule
  m.hasStarExports = true
  for k in toSeq(m.scope.syms.keys):
    var info = m.scope.syms[k]
    info.isExported = false
    m.scope.syms[k] = info
  for k in toSeq(m.scope.overloads.keys):
    var ovs = m.scope.overloads[k]
    for i in 0 ..< ovs.len: ovs[i].isExported = false
    m.scope.overloads[k] = ovs
  for k in toSeq(m.types.keys):
    let t = m.types[k]
    if not t.isNil and t.kind == tkObject:
      for i in 0 ..< t.objFields.len:
        if t.objFields[i].ownerFile == tc.curFile:
          t.objFields[i].isPrivate = true
  m.types.clear()
  m.genericTypes.clear()
  m.genericProcs.clear()
  m.templates.clear()

proc shouldExport(tc: TypeChecker, marked: bool): bool {.inline.} =
  not tc.curModule.hasStarExports or marked

proc markSymbolExported(tc: TypeChecker, name: string, exported: bool) =
  if tc.curProcId != 0 or tc.scope != tc.globalScope: return
  if name in tc.scope.syms:
    var info = tc.scope.syms[name]
    info.isExported = exported
    info.ownerFile = tc.curFile
    tc.scope.syms[name] = info
    if name in tc.scope.overloads:
      var overloads = tc.scope.overloads[name]
      for i in 0 ..< overloads.len:
        if overloads[i].slot == info.slot:
          overloads[i].isExported = exported
          overloads[i].ownerFile = tc.curFile
      tc.scope.overloads[name] = overloads

proc buildModuleExports(m: ModuleInfo) =
  let ex = newScope()
  for name, info in m.scope.syms:
    if not m.hasStarExports or info.isExported:
      ex.syms[name] = info
  for name, items in m.scope.overloads:
    var visible: seq[SymInfo]
    for info in items:
      if not m.hasStarExports or info.isExported:
        visible.add(info)
    if visible.len > 0:
      ex.overloads[name] = visible
      ex.syms[name] = visible[^1]
  # CONTRACT(mod-7): `export M` forwards M's export scope and its qualified type tables; a symbol of the exporter
  # itself wins over a forwarded value of the same name, procs of one name merge (identity = global slot).
  for rx in m.reexports:
    let src = rx.modInfo
    let se = src.exportScope()
    for name, items in se.overloads:
      if name in rx.excluded: continue
      var merged = ex.overloads.getOrDefault(name)
      for info in items:
        var dup = false
        for o in merged:
          if o.isGlobal == info.isGlobal and o.slot == info.slot: dup = true
        if not dup: merged.add(info)
      if merged.len > 0:
        ex.overloads[name] = merged
        if name notin ex.syms: ex.syms[name] = merged[^1]
    for name, info in se.syms:
      if name in rx.excluded or name in ex.syms: continue
      ex.syms[name] = info
    for name, t in src.types:
      if name notin rx.excluded and name notin m.types: m.types[name] = t
    for name, g in src.genericTypes:
      if name notin rx.excluded and name notin m.genericTypes: m.genericTypes[name] = g
    for name, gp in src.genericProcs:
      if name notin rx.excluded and name notin m.genericProcs: m.genericProcs[name] = gp
    for name, tm in src.templates:
      if name in rx.excluded: continue
      var mergedT = m.templates.getOrDefault(name)
      for t in tm:
        if t notin mergedT: mergedT.add(t)
      if mergedT.len > 0: m.templates[name] = mergedT
  m.exports = ex

proc checkStmt(tc: TypeChecker, s: Stmt) =
  inc tc.stmtDepth
  var owned = false
  if not semIndex.isNil:
    var o = SemOwner(span: s.span, nameSpan: s.nameSpan)
    if s.kind == skProc: o.params = s.procParams
    if s.kind == skTry: o.prefix = "except"
    owned = s.kind in {skVar, skFor, skTry, skProc}
    if owned: semIndex.owners.add(o)
  let kind = s.kind
  try:
    tc.checkStmtInner(s)
    if not semIndex.isNil:
      if kind == skTypeDecl: semTypeDecl(tc, s)
      elif kind == skImport: semImport(tc, s)
  finally:
    dec tc.stmtDepth
    if owned: discard semIndex.owners.pop()
  if tc.stmtDepth == 0 and tc.pendingInst.len > 0:
    # generic procs instantiated while checking this top-level statement are defined right before it
    let orig = Stmt()
    orig[] = s[]
    var grp = tc.pendingInst
    tc.pendingInst = @[]
    grp.add(orig)
    s[] = Stmt(line: s.line, kind: skGroup, grpStmts: grp)[]

# mod-7: like moduleHasStarExports, but also looks into the files the statements `include` (textual inclusion: a `*`
# marker there makes the including module strict as well). Needs tc.dirStack to be the including module's directory.
proc includedHasStarExports(tc: TypeChecker, stmts: seq[Stmt], seen: var seq[string]): bool =
  for st in stmts:
    case st.kind
    of skGroup:
      if not st.whenMain and tc.includedHasStarExports(st.grpStmts, seen): return true
    of skImport:
      for imp in st.impItems:
        if imp.kind != 4: continue
        let absPath = tc.resolveImportPath(imp.path, st.line)
        if absPath in seen: continue      # a cycle is reported by includeFile when the statement is checked
        seen.add(absPath)
        let sub = parseProgram(readSource(absPath), absPath)
        tc.dirStack.add(parentDir(realFileOf(absPath)))
        try:
          if moduleHasStarExports(sub) or tc.includedHasStarExports(sub, seen): return true
        finally:
          discard tc.dirStack.pop()
    else:
      discard
  false

# CONTRACT(mod-7): `include` is textual. The file is checked in the CURRENT scope and module (so it shares private
# symbols) and its statements are stored in `s.impCompiled`; the VM (15) runs them in place at every execution.
# NOTE(design): tc.curFile stays the including module's file: ownerFile of private object fields is compared with it
# (19.2 item 3), so the included declarations belong to the including module.
proc includeFile(tc: TypeChecker, s: Stmt, raw: string, line: int) =
  let absPath = tc.resolveImportPath(raw, line)
  if absPath in tc.loadingStack:
    cfail("ImportError", "Circular include detected: " & absPath, line, tc.curFile)
  let subStmts = parseProgram(readSource(absPath), absPath)
  tc.loadingStack.add(absPath)
  tc.dirStack.add(parentDir(realFileOf(absPath)))
  let savedInc = if semIndex.isNil: "" else: semIndex.incFile
  if not semIndex.isNil: semIndex.incFile = absPath
  try:
    for st in subStmts: tc.checkStmt(st)
  finally:
    discard tc.dirStack.pop()
    discard tc.loadingStack.pop()
    if not semIndex.isNil: semIndex.incFile = savedInc
  s.impCompiled.add((absPath, subStmts))

# `export M [except a, b]`: M must already be imported by the current module (as an alias, a short name or a path).
# Nothing runs at execution time: the module's statements were executed by its `import`.
proc exportModule(tc: TypeChecker, item: ImportItem, line: int) =
  let key = item.path
  var targets: seq[ModuleInfo]
  let plain = '/' notin key and not key.endsWith(".nash") and not key.endsWith(".nsh")
  let natName = resolveNativeModuleName(key)
  if plain and key in tc.curModule.moduleAliases:
    targets = tc.curModule.moduleAliases[key]
  elif natName.len > 0:
    let natKey = "native:" & natName
    for b in tc.curModule.activeImports:
      if b.modInfo.absPath == natKey: targets.add(b.modInfo)
  else:
    let absPath = tc.resolveImportPath(key, line)
    for b in tc.curModule.activeImports:
      if b.modInfo.absPath == absPath: targets.add(b.modInfo)
  if targets.len == 0:
    cfail("ImportError", "Cannot export '" & key & "': the module is not imported here", line, tc.curFile)
  for t in targets:
    var found = false
    for i in 0 ..< tc.curModule.reexports.len:
      if tc.curModule.reexports[i].modInfo == t:
        found = true
        # a repeated export of one module unions its visibility: keep only the names excluded by both
        var ex: seq[string]
        for n in tc.curModule.reexports[i].excluded:
          if n in item.names: ex.add(n)
        tc.curModule.reexports[i].excluded = ex
    if not found:
      tc.curModule.reexports.add(ReExport(modInfo: t, excluded: item.names))

proc checkStmtInner(tc: TypeChecker, s: Stmt) =
  ensureExcTypes(tc)
  case s.kind
  of skGroup:
    if s.whenMain and not tc.curModule.isMain:
      # CONTRACT(07->11): the body of `when isMainModule:` is parsed but neither checked nor run in a module that is not the
      # main program (22, D8); the statement stays as an empty group. `include` keeps tc.curModule, so it follows the includer.
      s.grpStmts = @[]
    else:
      for sub in s.grpStmts: tc.checkStmt(sub)

  of skImport:
    if tc.curProcId != 0:
      cfail("ImportError", "'import' is only allowed at top level", s.line, tc.curFile)
    s.impCompiled = @[]
    for idx, raw in s.impRawPaths:
      # CONTRACT(07->11): statements built outside the parser may omit impItems (plain import then).
      var item = if idx < s.impItems.len: s.impItems[idx] else: ImportItem(path: raw)
      if item.kind == 4:
        tc.includeFile(s, raw, s.line)
        continue
      if item.kind == 5:
        tc.exportModule(item, s.line)
        continue
      let natName = resolveNativeModuleName(raw)
      if natName.len > 0:
        let nm = tc.getOrCreateNativeModule(natName)
        tc.bindImportItem(nm, item, s.line)
        continue
      let absPath = tc.resolveImportPath(raw, s.line)
      # another name of an already loaded file must still bind under the name written here
      if item.alias.len == 0: item.alias = splitFile(raw).name
      if absPath in tc.loadingStack:
        cfail("ImportError", "Circular import detected: " & absPath, s.line, tc.curFile)
      if absPath in tc.modules:              # already compiled (diamond / repeated import): bind only
        tc.bindImportItem(tc.modules[absPath], item, s.line)
        continue
      if absPath in tc.loadedModules: continue
      tc.loadedModules[absPath] = true
      tc.loadingStack.add(absPath)
      tc.dirStack.add(parentDir(realFileOf(absPath)))
      # INVARIANT: an imported file is checked in its own top-level scope (19.2); it sees only its own
      # declarations, the builtins and its own imports — never the importer's symbols.
      let m = newModuleInfo(absPath)
      tc.modules[absPath] = m
      let savedFile = tc.curFile
      let savedModule = tc.curModule
      let savedGlobal = tc.globalScope
      let savedScope = tc.scope
      let savedInc = if semIndex.isNil: "" else: semIndex.incFile
      if not semIndex.isNil: semIndex.incFile = ""
      tc.curFile = absPath
      tc.curModule = m
      tc.globalScope = m.scope
      tc.scope = m.scope
      try:
        let subStmts = parseProgram(readSource(absPath), absPath)
        m.hasStarExports = moduleHasStarExports(subStmts)
        if not m.hasStarExports:
          var seenIncludes: seq[string]
          m.hasStarExports = tc.includedHasStarExports(subStmts, seenIncludes)
        for st in subStmts: tc.checkStmt(st)
        m.buildModuleExports()
        s.impCompiled.add((absPath, subStmts))
      finally:
        tc.scope = savedScope
        tc.globalScope = savedGlobal
        tc.curModule = savedModule
        tc.curFile = savedFile
        if not semIndex.isNil: semIndex.incFile = savedInc
      discard tc.dirStack.pop()
      discard tc.loadingStack.pop()
      tc.bindImportItem(m, item, s.line)

  of skTypeDecl:
    var tdAnyStar = s.tdExported
    if not tdAnyStar and s.tdBody.kind == tnObject:
      for f in s.tdBody.tnCommonExported:
        if f: tdAnyStar = true
      for br in s.tdBody.tnBranches:
        for f in br.fieldsExported:
          if f: tdAnyStar = true
    tc.promoteStarExports(tdAnyStar)
    if tc.curProcId == 0 and tc.scope == tc.globalScope and '[' notin s.tdName:
      tc.curModule.ownTypeNames[s.tdName] = true     # a type of this module shadows imported types of that name
    if s.tdGenericParams.len > 0:
      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
      if tc.shouldExport(s.tdExported):
        tc.curModule.genericTypes[s.tdName] = s
      return
    case s.tdBody.kind
    of tnEnum:
      if s.tdBody.tnEnumMembers.len == 0:
        cfail("TypeError", "Enum '" & s.tdName & "' must have at least one member", s.line, tc.curFile)
      let et = NType(kind: tkEnum, enumName: s.tdName, enumMembers: s.tdBody.tnEnumMembers,
                     enumValues: s.tdBody.tnEnumValues)
      tc.types[s.tdName] = et
      for idx, m in et.enumMembers:
        tc.scope.syms[m] = SymInfo(typ: et, mutable: false, isGlobal: true, isEnumConst: true,
                                   slot: idx, isExported: tc.shouldExport(s.tdExported), ownerFile: tc.curFile)
    of tnObject:
      let objT = NType(kind: tkObject, objName: s.tdName, isRef: s.tdBody.isRef)
      tc.types[s.tdName] = objT       # registered early so `ref object` types can refer to themselves
      var fields: seq[ObjectFieldDef]
      var seen: Table[string, bool]
      let parentName = s.tdBody.tnParent
      if parentName.len > 0 and parentName != "RootObj":
        if parentName notin tc.types or tc.types[parentName].kind != tkObject:
          cfail("TypeError", "Unknown parent type '" & parentName & "' for object '" & s.tdName & "'", s.line, tc.curFile)
        let pt = tc.types[parentName]
        if pt.discName.len > 0:
          cfail("TypeError", "Cannot inherit from case object '" & parentName & "'", s.line, tc.curFile)
        objT.objParent = pt
        if pt.isRef: objT.isRef = true
        for pf in pt.objFields:
          fields.add(pf)
          seen[pf.name] = true
      for i, cf in s.tdBody.tnCommonFields:
        if cf.name in seen: cfail("TypeError", "Duplicate field '" & cf.name & "'", s.line, tc.curFile)
        seen[cf.name] = true
        let marked = i < s.tdBody.tnCommonExported.len and s.tdBody.tnCommonExported[i]
        fields.add(ObjectFieldDef(name: cf.name, typ: tc.resolveType(cf.typ),
                                  isPrivate: tc.curModule.hasStarExports and not marked,
                                  ownerFile: tc.curFile))
      var dType: NType = nil
      let dName = s.tdBody.tnDiscName
      if dName.len > 0:
        if dName in seen: cfail("TypeError", "Duplicate discriminator field '" & dName & "'", s.line, tc.curFile)
        seen[dName] = true
        dType = tc.resolveType(s.tdBody.tnDiscType)
        if dType.kind notin {tkEnum, tkInt, tkBool}:
          cfail("TypeError", "Case object discriminator must be enum, int, or bool", s.line, tc.curFile)
        fields.add(ObjectFieldDef(name: dName, typ: dType,
                                  isPrivate: tc.curModule.hasStarExports, ownerFile: tc.curFile))
        for br in s.tdBody.tnBranches:
          if not br.isElse and dType.kind == tkEnum:
            for tg in br.tags:
              if tg notin dType.enumMembers:
                cfail("TypeError", "'" & tg & "' is not a member of enum '" & dType.enumName & "'", s.line, tc.curFile)
          for bi, bf in br.fields:
            if bf.name in seen:
              cfail("TypeError", "Duplicate field '" & bf.name & "' in object '" & s.tdName & "'", s.line, tc.curFile)
            seen[bf.name] = true
            let marked = bi < br.fieldsExported.len and br.fieldsExported[bi]
            fields.add(ObjectFieldDef(name: bf.name, typ: tc.resolveType(bf.typ),
                                      discField: dName, discTags: br.tags, isElse: br.isElse,
                                      isPrivate: tc.curModule.hasStarExports and not marked,
                                      ownerFile: tc.curFile))
      objT.discName = dName
      objT.discType = dType
      objT.objFields = fields
      if not objT.isRef:
        for f in fields:
          if f.typ.kind == tkObject and f.typ.objName == s.tdName and not f.typ.isRef:
            cfail("TypeError", "Object '" & s.tdName & "' cannot contain itself; declare it as 'ref object'", s.line, tc.curFile)
    else:
      tc.types[s.tdName] = tc.resolveType(s.tdBody)
    # top-level declarations only; generic instances ("Box[int]") are not members of a module
    if tc.curProcId == 0 and tc.scope == tc.globalScope and '[' notin s.tdName and tc.shouldExport(s.tdExported):
      tc.curModule.types[s.tdName] = tc.types[s.tdName]

  of skVar:
    s.varIsGlobal = @[]
    s.varSlots = @[]
    if s.varNames.len > 1:
      let it = tc.checkExpr(s.varInit)
      if it.kind != tkTuple or it.tupFields.len != s.varNames.len:
        cfail("TypeError", "Tuple unpacking expects tuple of " & $s.varNames.len & " elements, got " & $it, s.line, tc.curFile)
      for i, nm in s.varNames:
        let (isG, sl) = tc.allocVarSlot(nm, it.tupFields[i].typ, not s.varIsLet)
        tc.markSymbolExported(nm, false)
        s.varIsGlobal.add(isG)
        s.varSlots.add(sl)
    else:
      let nm = s.varNames[0]
      var declT: NType = nil
      if not s.varType.isNil: declT = tc.resolveType(s.varType)
      if not s.varInit.isNil:
        hintLambda(s.varInit, declT)
        let initT = tc.checkExpr(s.varInit)
        if initT.kind == tkVoid:
          cfail("TypeError", "Cannot initialize '" & nm & "' with void expression", s.line, tc.curFile)
        if declT.isNil:
          if (initT.kind == tkSeq and initT.seqElem.kind == tkAny) or
             (initT.kind == tkTable and initT.tabKey.kind == tkAny):
            cfail("TypeError", "Empty seq/Table requires explicit type annotation on '" & nm & "'", s.line, tc.curFile)
          declT = initT
        else:
          if not tc.coerceTo(s.varInit, initT, declT):
            cfail("TypeError", "Variable '" & nm & "' declared as " & $declT & ", got " & $initT, s.line, tc.curFile)
      s.varResolvedType = declT
      let (isG, sl) = tc.allocVarSlot(nm, declT, not s.varIsLet)
      let marked = s.varExported.len > 0 and s.varExported[0]
      tc.promoteStarExports(marked)
      tc.markSymbolExported(nm, tc.shouldExport(marked))
      s.varIsGlobal.add(isG)
      s.varSlots.add(sl)

  of skAssign:
    # user-defined `[]=`:  x[i] = v
    if s.asgnOp == "=" and s.asgnTarget.kind == ekIndex and not s.asgnTarget.idxFromBack:
      let tt0 = tc.checkExpr(s.asgnTarget.idxTarget)
      if tt0.kind notin {tkSeq, tkStr, tkTable, tkJson, tkTuple}:
        let setArgs = @[s.asgnTarget.idxTarget, s.asgnTarget.idxExpr, s.asgnVal]
        let (okSet, _) = tc.userProcAccepts("[]=", setArgs, s.line)
        if okSet:
          let callSet = Expr(line: s.line, kind: ekCall)
          tc.rewriteToUserCall(callSet, "[]=", setArgs, tVoid)
          s[] = Stmt(line: s.line, kind: skExpr, exprStmt: callSet)[]
          return
    # compound assignment on a user type: a user-defined `+=`, or  a = a + b
    if s.asgnOp in ["+=", "-=", "*=", "&="]:
      var userTarget = false                  # x[i] op= v where x is a user type (uses its [] and []=)
      if s.asgnTarget.kind == ekIndex:
        let ct0 = tc.checkExpr(s.asgnTarget.idxTarget)
        userTarget = ct0.kind notin {tkSeq, tkStr, tkTable, tkJson, tkTuple}
      let readCopy = Expr()
      readCopy[] = s.asgnTarget[]
      let lt0 = tc.checkExpr(readCopy)
      if userTarget or lt0.kind notin {tkInt, tkFloat, tkStr, tkSeq, tkJson} or isSizedNum(lt0):    # sized: `b += 1` is `b = b + 1` (wrapSized, 10)
        let compArgs = @[s.asgnTarget, s.asgnVal]
        let (okC, _) = tc.userProcAccepts(s.asgnOp, compArgs, s.line)
        if okC and s.asgnTarget.kind != ekIndex:
          let callC = Expr(line: s.line, kind: ekCall)
          tc.rewriteToUserCall(callC, s.asgnOp, compArgs, tVoid)
          s[] = Stmt(line: s.line, kind: skExpr, exprStmt: callC)[]
          return
        s.asgnVal = Expr(line: s.line, kind: ekBinary, binOp: s.asgnOp[0 ..< s.asgnOp.len - 1],
                         binLeft: readCopy, binRight: s.asgnVal)
        s.asgnOp = "="
        tc.checkStmt(s)
        return
    if not tc.isMutableLVal(s.asgnTarget):
      cfail("TypeError", "Cannot assign to immutable target (declare with 'var' to allow mutation)", s.line, tc.curFile)
    if not semIndex.isNil: inc semIndex.writeDepth
    var lt: NType
    try: lt = tc.checkExpr(s.asgnTarget)
    finally:
      if not semIndex.isNil: dec semIndex.writeDepth
    hintLambda(s.asgnVal, lt)
    let rt = tc.checkExpr(s.asgnVal)
    case s.asgnOp
    of "=":
      if lt.kind == tkJson and rt.kind in {tkJson, tkStr, tkInt, tkFloat, tkBool}: discard
      elif not tc.coerceTo(s.asgnVal, rt, lt):
        cfail("TypeError", "Cannot assign '" & $rt & "' to '" & $lt & "'", s.line, tc.curFile)
    of "+=", "-=", "*=":
      if lt.kind == tkFloat and rt.kind == tkInt and intLitToFloat(s.asgnVal): discard
      elif lt.kind notin {tkInt, tkFloat} or not sameType(lt, rt):
        cfail("TypeError", "'" & s.asgnOp & "' requires matching int or float", s.line, tc.curFile)
    of "&=":
      if sameType(lt, tStr) and sameType(rt, tStr): discard
      elif lt.kind == tkSeq and sameType(lt, rt): discard
      else: cfail("TypeError", "'&=' requires (string, string) or (seq[T], seq[T])", s.line, tc.curFile)
    else: discard

  of skEcho:
    if tc.curIsFunc:
      cfail("TypeError", "a 'func' cannot use 'echo' (side effect)", s.line, tc.curFile)
    for a in s.echoArgs:
      let echoT = tc.checkExpr(a)
      if echoT.kind == tkVoid:
        cfail("TypeError", "Cannot echo a void expression", s.line, tc.curFile)
      if echoT.kind notin {tkStr, tkInt, tkFloat, tkBool}: tc.tryUserStringify(a)

  of skExpr:
    if not tc.tryExpandTemplateStmt(s):
      discard tc.checkExpr(s.exprStmt)

  of skIf:
    for br in s.ifBranches:
      if not sameType(tc.checkExpr(br.cond), tBool):
        cfail("TypeError", "'if'/'elif' condition must be bool", s.line, tc.curFile)
      tc.checkBlockScoped(br.body)
    if s.ifElse.len > 0: tc.checkBlockScoped(s.ifElse)

  of skWhile:
    if not sameType(tc.checkExpr(s.whileCond), tBool):
      cfail("TypeError", "'while' condition must be bool", s.line, tc.curFile)
    inc tc.loopDepth
    tc.checkBlockScoped(s.whileBody)
    dec tc.loopDepth

  of skFor:
    s.forSlots = @[]
    s.forIsGlobal = (tc.curProcId == 0)
    s.forIsRange = false
    # Mutable iteration. The iterator call is lowered to `forMut` + the plain container expression (so a re-check of
    # this statement sees forMut != 0); the VM writes the last loop variable back after every iteration (execMutFor, 15).
    if s.forMut == 0:
      let (mnm, mcont) = mutIterParts(s.forIter)
      if mnm.len > 0 and not tc.scope.lookupSym(mnm)[0] and mnm notin tc.genericProcs:
        s.forMut = (if mnm == "mitems": 1 elif mnm == "mpairs": 2 else: 3)
        s.forIter = mcont
    if s.forMut != 0:
      let mname = (if s.forMut == 1: "mitems" elif s.forMut == 2: "mpairs" else: "mvalues")
      s.forCount = 0
      s.forIsIter = false
      s.forUnpack = false
      if not semIndex.isNil: inc semIndex.writeDepth
      var mt: NType
      try: mt = tc.checkExpr(s.forIter)
      finally:
        if not semIndex.isNil: dec semIndex.writeDepth
      if not tc.isMutableLVal(s.forIter):
        cfail("TypeError", "'" & mname & "' needs a mutable (var) container: declare it with 'var' " &
              "and pass the variable itself, not a call result", s.line, tc.curFile)
      let wantVars = (if s.forMut == 2: 2 else: 1)
      if s.forVars.len != wantVars:
        cfail("TypeError", "'" & mname & "' needs " & $wantVars & " loop variable(s)" &
              (if s.forMut == 2: " (for i, x in mpairs(xs))" else: ""), s.line, tc.curFile)
      let mIsTab = (mt.kind == tkTable and not mt.tabIsSet)
      if s.forMut == 1 and mt.kind != tkSeq:
        cfail("TypeError", "'mitems' requires a seq[T] (use mvalues or mpairs for a Table), got '" & $mt & "'",
              s.line, tc.curFile)
      if s.forMut == 3 and not mIsTab:
        cfail("TypeError", "'mvalues' requires a Table[K, V], got '" & $mt & "'", s.line, tc.curFile)
      if s.forMut == 2 and mt.kind != tkSeq and not mIsTab:
        cfail("TypeError", "'mpairs' requires a seq[T] or a Table[K, V], got '" & $mt & "'", s.line, tc.curFile)
      let mSaved = tc.scope
      tc.scope = newScope(mSaved)
      if s.forMut == 1:
        let (_, slE) = tc.allocVarSlot(s.forVars[0], mt.seqElem, true)
        s.forSlots = @[slE]
      elif s.forMut == 3:
        let (_, slV) = tc.allocVarSlot(s.forVars[0], mt.tabVal, true)
        s.forSlots = @[slV]
      else:
        let (_, slA) = tc.allocVarSlot(s.forVars[0], (if mIsTab: mt.tabKey else: tInt), false)
        let (_, slB) = tc.allocVarSlot(s.forVars[1], (if mIsTab: mt.tabVal else: mt.seqElem), true)
        s.forSlots = @[slA, slB]
      inc tc.loopDepth
      for st in s.forBody: tc.checkStmt(st)
      dec tc.loopDepth
      tc.scope = mSaved
      return
    if s.forVars.len == 1 and s.forIter.kind == ekBinary and s.forIter.binOp in ["..", "..<"]:
      discard tc.checkExpr(s.forIter)
      s.forIsRange = true
      s.forRangeIncl = (s.forIter.binOp == "..")
      let saved = tc.scope
      tc.scope = newScope(saved)
      let (_, sl) = tc.allocVarSlot(s.forVars[0], tInt, false)
      s.forSlots.add(sl)
      inc tc.loopDepth
      for st in s.forBody: tc.checkStmt(st)
      dec tc.loopDepth
      tc.scope = saved
      return

    s.forUnpack = false
    # countup(1, 9, step = 2): arrange first, otherwise the fast path below would drop the named argument
    if s.forIter.kind == ekCall and s.forIter.callNamed.len > 0 and s.forIter.callTarget.kind == ekIdent and
       s.forIter.callTarget.identName in ["countup", "countdown"] and
       not tc.scope.lookupSym(s.forIter.callTarget.identName)[0]:
      s.forIter.callArgs = tc.arrangeBuiltinNamed(s.forIter.callTarget.identName, s.forIter.callArgs,
                                                  s.forIter.callNamed, s.line, false)
      s.forIter.callNamed = @[]
    # countup / countdown: allocation-free counting loops
    if s.forVars.len == 1 and s.forIter.kind == ekCall and s.forIter.callTarget.kind == ekIdent and
       s.forIter.callTarget.identName in ["countup", "countdown"] and
       s.forIter.callArgs.len in 2 .. 3 and not tc.scope.lookupSym(s.forIter.callTarget.identName)[0]:
      for a in s.forIter.callArgs:
        if not sameType(tc.checkExpr(a), tInt):
          cfail("TypeError", "'" & s.forIter.callTarget.identName & "' arguments must be int", s.line, tc.curFile)
      s.forCount = (if s.forIter.callTarget.identName == "countup": 1 else: 2)
      let savedC = tc.scope
      tc.scope = newScope(savedC)
      let (_, slC) = tc.allocVarSlot(s.forVars[0], tInt, false)
      s.forSlots.add(slC)
      inc tc.loopDepth
      for st in s.forBody: tc.checkStmt(st)
      dec tc.loopDepth
      tc.scope = savedC
      return
    s.forCount = 0
    tc.iterCallOk = (s.forIter.kind == ekCall)
    tc.iterCallSeen = false
    let it = tc.checkExpr(s.forIter)
    tc.iterCallOk = false
    s.forIsIter = tc.iterCallSeen
    tc.iterCallSeen = false
    if not s.forIsIter and it.kind notin {tkSeq, tkStr, tkTable, tkJson}:
      # a user-defined `iterator items(o: T)` / `iterator pairs(o: T)` makes `for x in obj` work
      let aname = (if s.forVars.len == 1: "items" else: "pairs")
      let (okA, ainfo) = tc.scope.lookupSym(aname)
      if okA and not ainfo.typ.isNil and ainfo.typ.kind == tkProc and ainfo.typ.procIsIter:
        s.forIter = Expr(line: s.line, kind: ekCall,
                         callTarget: Expr(line: s.line, kind: ekIdent, identName: aname),
                         callArgs: @[s.forIter])
        tc.checkStmt(s)
        return
    let saved = tc.scope
    tc.scope = newScope(saved)
    if s.forIsIter:
      if s.forVars.len == 1:
        let (_, slI) = tc.allocVarSlot(s.forVars[0], it, false)
        s.forSlots.add(slI)
      else:
        if it.kind != tkTuple or it.tupFields.len != s.forVars.len:
          cfail("TypeError", "the iterator yields " & $it & ", which cannot be unpacked into " &
                $s.forVars.len & " loop variables", s.line, tc.curFile)
        for vi in 0 ..< s.forVars.len:
          let (_, slI) = tc.allocVarSlot(s.forVars[vi], it.tupFields[vi].typ, false)
          s.forSlots.add(slI)
      inc tc.loopDepth
      for st in s.forBody: tc.checkStmt(st)
      dec tc.loopDepth
      tc.scope = saved
      return
    if s.forVars.len == 1:
      let elemT = case it.kind
        of tkSeq: it.seqElem
        of tkStr: tStr
        of tkTable: it.tabKey
        of tkJson: tJson
        else: cfail("TypeError", "Cannot iterate over '" & $it & "'", s.line, tc.curFile)
      let (_, sl) = tc.allocVarSlot(s.forVars[0], elemT, false)
      s.forSlots.add(sl)
    else:
      case it.kind
      of tkTable:
        if it.tabIsSet:
          cfail("TypeError", "A set has no values: iterate it with a single loop variable (for x in s)",
                s.line, tc.curFile)
        let (_, sl0) = tc.allocVarSlot(s.forVars[0], it.tabKey, false)
        let (_, sl1) = tc.allocVarSlot(s.forVars[1], it.tabVal, false)
        s.forSlots = @[sl0, sl1]
      of tkSeq:
        if tc.isIterBuiltinCall(s.forIter) and it.seqElem.kind == tkTuple and
           it.seqElem.tupFields.len == s.forVars.len:
          s.forUnpack = true
          s.forSlots = @[]
          for vi in 0 ..< s.forVars.len:
            let (_, slU) = tc.allocVarSlot(s.forVars[vi], it.seqElem.tupFields[vi].typ, false)
            s.forSlots.add(slU)
        else:
          let (_, sl0) = tc.allocVarSlot(s.forVars[0], tInt, false)
          let (_, sl1) = tc.allocVarSlot(s.forVars[1], it.seqElem, false)
          s.forSlots = @[sl0, sl1]
      of tkJson:
        let (_, sl0) = tc.allocVarSlot(s.forVars[0], tStr, false)
        let (_, sl1) = tc.allocVarSlot(s.forVars[1], tJson, false)
        s.forSlots = @[sl0, sl1]
      else:
        cfail("TypeError", "Two-variable 'for' requires seq[T], Table[K, V], or JsonNode", s.line, tc.curFile)
    inc tc.loopDepth
    for st in s.forBody: tc.checkStmt(st)
    dec tc.loopDepth
    tc.scope = saved

  of skCase:
    let ct = tc.checkExpr(s.caseExpr)
    var coveredEnums: seq[string]
    for br in s.caseBranches:
      for pat in br.pats:
        var vt = tc.checkExpr(pat.val)
        if isSizedNum(ct) and not sameType(ct, vt) and tc.litToSized(pat.val, ct): vt = ct
        if not sameType(ct, vt):
          cfail("TypeError", "'of' branch value " & $vt & " does not match 'case' type " & $ct, s.line, tc.curFile)
        if pat.isRange:
          var ht = tc.checkExpr(pat.hiVal)
          if isSizedNum(ct) and not sameType(ct, ht) and tc.litToSized(pat.hiVal, ct): ht = ct
          if not sameType(ct, ht) or ct.kind notin {tkInt, tkEnum, tkStr}:
            cfail("TypeError", "'of a..b' range requires matching int, enum, or string", s.line, tc.curFile)
          if ct.kind == tkEnum:
            let (ok1, t1) = tc.staticLiteralTag(pat.val)
            let (ok2, t2) = tc.staticLiteralTag(pat.hiVal)
            if ok1 and ok2:
              for idx in ct.enumMembers.find(t1) .. ct.enumMembers.find(t2):
                if ct.enumMembers[idx] notin coveredEnums: coveredEnums.add(ct.enumMembers[idx])
        elif ct.kind == tkEnum:
          let (ok, tg) = tc.staticLiteralTag(pat.val)
          if ok and tg notin coveredEnums: coveredEnums.add(tg)
      tc.checkBlockScoped(br.body)
    if s.caseElse.len > 0:
      tc.checkBlockScoped(s.caseElse)
    elif ct.kind == tkEnum:
      var missing: seq[string]
      for m in ct.enumMembers:
        if m notin coveredEnums: missing.add(m)
      if missing.len > 0:
        cfail("TypeError", "Non-exhaustive 'case' for enum '" & ct.enumName &
              "'; missing: " & missing.join(", "), s.line, tc.curFile)

  of skTry:
    tc.checkBlockScoped(s.tryBody)
    if s.hasExcept:
      let r0 = tc.checkExcBranch(s.excTypes, s.excVar, s.exceptBody, s.line)
      s.excIsGlobal = r0[0]
      s.excSlot = r0[1]
      var prevBare = (s.excTypes.len == 0)
      for bi in 0 ..< s.excMore.len:
        if prevBare:
          cfail("TypeError", "A bare 'except:' must be the last except branch", s.line, tc.curFile)
        let rb = tc.checkExcBranch(s.excMore[bi].types, s.excMore[bi].varName, s.excMore[bi].body, s.line)
        s.excMore[bi].isGlobal = rb[0]
        s.excMore[bi].slot = rb[1]
        prevBare = (s.excMore[bi].types.len == 0)
    if s.finallyBody.len > 0:
      tc.checkBlockScoped(s.finallyBody)

  of skRaise:
    if not s.raiseExpr.isNil:
      let rt = tc.checkExpr(s.raiseExpr)
      if not (sameType(rt, tStr) or isExcType(rt)):
        cfail("TypeError", "'raise' needs an exception object (e.g. newException(ValueError, \"msg\")) or a string, got " & $rt,
              s.line, tc.curFile)

  of skProc:
    tc.promoteStarExports(s.procExported)
    if s.procIsTemplate:
      # NOTE(design): a template is source, not code (section 25, D2 / T5): registered per module (`ownTemplates`, plus `templates` when
      # exported) and in `tc.templates`; same `tmplSigKey` in the same module replaces the earlier definition (REPL redefinition).
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "templates must be declared at the top level", s.line, tc.curFile)
      let tKey = tc.tmplSigKey(s)
      var replacedOld: seq[Stmt]
      if not tc.curModule.isNil:
        var ownList: seq[Stmt]
        for old in tc.curModule.ownTemplates.getOrDefault(s.procName):
          if tc.tmplSigKey(old) == tKey: replacedOld.add(old)
          else: ownList.add(old)
        ownList.add(s)
        tc.curModule.ownTemplates[s.procName] = ownList
        var expList: seq[Stmt]
        for old in tc.curModule.templates.getOrDefault(s.procName):
          if old notin replacedOld: expList.add(old)
        if tc.shouldExport(s.procExported): expList.add(s)
        if expList.len > 0: tc.curModule.templates[s.procName] = expList
        else: tc.curModule.templates.del(s.procName)
      var gList: seq[Stmt]
      for old in tc.templates.getOrDefault(s.procName):
        if old notin replacedOld and not (tc.curModule.isNil and tc.tmplSigKey(old) == tKey):
          gList.add(old)
      gList.add(s)
      tc.templates[s.procName] = gList
      if not semIndex.isNil:
        var ps: seq[string]
        for pd in s.procParams: ps.add(pd.name)
        semAddDecl(tc, s.nameSpan, semTmplKey(s), s.procName, "template", nil,
                   "template " & s.procName & "(" & ps.join(", ") & ")")
      return
    if s.procGenericNames.len > 0:
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "generic procs must be declared at the top level", s.line, tc.curFile)
      tc.checkGenericBodyNames(s)              # undeclared names are reported here; the types are checked when instantiated
      var tmplList = tc.genericProcs.getOrDefault(s.procName)
      for old in tc.takeSameSigTemplates(tmplList, s): tc.dropGenericInstances(old)
      tmplList.add(s)
      tc.genericProcs[s.procName] = tmplList
      if not semIndex.isNil:
        semProcDecl(tc, s, "gp:" & s.procName & ":" & $s.nameSpan.sLine)
      if not tc.curModule.isNil and tc.shouldExport(s.procExported):
        var mList = tc.curModule.genericProcs.getOrDefault(s.procName)
        discard tc.takeSameSigTemplates(mList, s)
        mList.add(s)
        tc.curModule.genericProcs[s.procName] = mList
      return
    var pTypes: seq[ProcParamType]
    var seenDefault = false
    for p in s.procParams:
      let pt = tc.resolveType(p.typ)
      if not p.defaultExpr.isNil:
        seenDefault = true
        if p.isVar: cfail("TypeError", "'var' parameter cannot have a default value", s.line, tc.curFile)
        let defT = tc.checkExpr(p.defaultExpr)
        if not sameType(pt, defT) and not tc.litToSized(p.defaultExpr, pt):
          cfail("TypeError", "Default value type mismatch for '" & p.name & "'", s.line, tc.curFile)
      elif seenDefault:
        cfail("TypeError", "Required parameter '" & p.name & "' cannot follow default parameter", s.line, tc.curFile)
      pTypes.add(ProcParamType(name: p.name, typ: pt, isVar: p.isVar,
                               hasDefault: not p.defaultExpr.isNil, defaultExpr: p.defaultExpr,
                               defaultSrc: p.defaultSrc))
    let retT = tc.resolveType(s.procRet)
    if s.procIsIter:
      if retT.kind == tkVoid:
        cfail("TypeError", "iterator '" & s.procName & "' must declare the type it yields, e.g. iterator " &
              s.procName & "(...): int", s.line, tc.curFile)
      for ipt in pTypes:
        if ipt.isVar:
          cfail("TypeError", "iterator '" & s.procName & "': 'var' parameters are not supported", s.line, tc.curFile)
    if s.procIsConv and (pTypes.len != 1 or pTypes[0].isVar or retT.kind == tkVoid):
      cfail("TypeError", "converter '" & s.procName & "' must take exactly one (non-var) parameter and return a value",
            s.line, tc.curFile)
    let fnT = NType(kind: tkProc, procParams: pTypes, procRet: retT, procIsIter: s.procIsIter,
                    procIsPure: s.procIsFunc, procDoc: s.procDoc)
    s.procResolvedType = fnT
    let (isG, pSlot) = tc.declareProcSym(s.procName, fnT)
    s.procIsGlobal = isG
    s.procSlot = pSlot
    tc.markSymbolExported(s.procName, tc.shouldExport(s.procExported))
    let pSemKey = if semIndex.isNil: "" else: semKey(tc.scope.syms[s.procName], s.procName)
    if not semIndex.isNil: semProcDecl(tc, s, pSemKey)
    # INVARIANT: a converter is added to tc.convs only AFTER its body was checked (see the end of this
    # branch); otherwise coerceTo() could wrap the body into a call of the converter itself.
    let convInfo = (if s.procIsConv: tc.scope.syms[s.procName] else: SymInfo())

    let savedScope = tc.scope
    let savedRet = tc.curRet
    let savedProcId = tc.curProcId
    let savedLocalCount = tc.curLocalCount
    let newPid = tc.nextProcId; inc tc.nextProcId
    s.procId = newPid
    tc.curProcId = newPid
    tc.curLocalCount = 0
    tc.scope = newScope(savedScope)
    let savedExprBlocks = tc.exprBlockStack
    tc.exprBlockStack = @[]
    # NOTE(design): a body is a fresh `break` / `continue` context; loops and blocks around the declaration do not count (section 22, D11)
    let savedLoopDepth = tc.loopDepth
    let savedBlockDepth = tc.blockDepth
    let savedBlockLabels = tc.blockLabels
    tc.loopDepth = 0
    tc.blockDepth = 0
    tc.blockLabels = @[]
    tc.fnStack.add((newPid, false))
    s.procResultSlot = -1
    if retT.kind != tkVoid and not s.procIsIter:
      let (_, rSlot) = tc.allocVarSlot("result", retT, true)
      s.procResultSlot = rSlot
    for p in pTypes:
      discard tc.allocVarSlot(p.name, p.typ, p.isVar)
    tc.curRet = retT
    let savedIter = tc.curIsIter
    tc.curIsIter = s.procIsIter
    let savedFunc = tc.curIsFunc
    tc.curIsFunc = s.procIsFunc
    if not semIndex.isNil: semIndex.procStack.add(pSemKey)
    defer:
      if not semIndex.isNil and semIndex.procStack.len > 0: discard semIndex.procStack.pop()
    for i in 0 ..< s.procBody.len:
      if i == s.procBody.len - 1 and retT.kind != tkVoid and not s.procIsIter and s.procBody[i].kind == skExpr:
        hintLambda(s.procBody[i].exprStmt, retT)
        if not tc.isTemplateExpr(s.procBody[i].exprStmt):
          let exprT = tc.checkExpr(s.procBody[i].exprStmt)
          if tc.coerceTo(s.procBody[i].exprStmt, exprT, retT):
            s.procBody[i] = Stmt(line: s.procBody[i].line, kind: skReturn, retExpr: s.procBody[i].exprStmt)
            continue
          # NOTE(design): a void last expression is fine (`result` was assigned earlier); any other type must fit.
          if not exprT.isNil and exprT.kind notin {tkVoid, tkNil}:
            cfail("TypeError", "Return type mismatch: expected " & $retT & ", got " & $exprT,
                  s.procBody[i].line, tc.curFile)
          continue
      tc.checkStmt(s.procBody[i])
      if i == s.procBody.len - 1 and retT.kind != tkVoid and not s.procIsIter:
        if s.procBody[i].kind == skGroup: tc.coerceTailGroup(s.procBody[i], retT)
        let badTail = tailMismatch(s.procBody[i], retT)
        if not badTail.isNil:
          cfail("TypeError", "Return type mismatch: expected " & $retT & ", got " & $badTail,
                s.procBody[i].line, tc.curFile)
        tc.checkTailNotDropped(s.procBody, retT)
        convertTailValue(s.procBody, retT)
    s.procLocalCount = tc.curLocalCount
    s.procUsesUp = tc.fnStack[^1].usesUp
    discard tc.fnStack.pop()
    tc.exprBlockStack = savedExprBlocks
    tc.loopDepth = savedLoopDepth
    tc.blockDepth = savedBlockDepth
    tc.blockLabels = savedBlockLabels
    tc.scope = savedScope
    tc.curRet = savedRet
    tc.curIsIter = savedIter
    tc.curIsFunc = savedFunc
    tc.curProcId = savedProcId
    tc.curLocalCount = savedLocalCount
    if s.procIsConv:
      var keptConvs: seq[tuple[name: string, info: SymInfo]]
      for cv in tc.convs:
        if not (cv.name == s.procName and sigKey(cv.info.typ) == sigKey(fnT)): keptConvs.add(cv)
      keptConvs.add((s.procName, convInfo))
      tc.convs = keptConvs

  of skReturn:
    if s.retIsYield and not tc.curIsIter:
      cfail("TypeError", "'yield' is only allowed inside an iterator", s.line, tc.curFile)
    if tc.curProcId == 0:
      cfail("TypeError", "'return' is only allowed inside a proc", s.line, tc.curFile)
    if tc.curIsIter and not s.retIsYield and not s.retExpr.isNil:
      cfail("TypeError", "'return' in an iterator cannot carry a value; use 'yield'", s.line, tc.curFile)
    if tc.exprBlockStack.len > 0:
      cfail("TypeError", "'return' cannot leave a block expression", s.line, tc.curFile)
    if s.retExpr.isNil:
      if tc.curRet.kind != tkVoid and false: discard # bare 'return' returns 'result'!
    else:
      hintLambda(s.retExpr, tc.curRet)
      let rt = tc.checkExpr(s.retExpr)
      if not tc.coerceTo(s.retExpr, rt, tc.curRet):
        cfail("TypeError", "Return type mismatch: expected " & $tc.curRet & ", got " & $rt, s.line, tc.curFile)

  of skBreak:
    if s.breakLabel.len > 0:
      if s.breakLabel notin tc.blockLabels:
        cfail("TypeError", "'break " & s.breakLabel & "': no enclosing block with that label", s.line, tc.curFile)
      if tc.exprBlockStack.len > 0:
        var li = tc.blockLabels.len - 1
        while li >= 0 and tc.blockLabels[li] != s.breakLabel: dec li
        if li < tc.exprBlockStack[^1].labelBase:
          cfail("TypeError", "'break " & s.breakLabel & "' cannot leave a block expression", s.line, tc.curFile)
    elif tc.loopDepth == 0:
      # NOTE(design): an unlabelled `break` leaves the innermost LOOP only, never a block (section 22, D2)
      if tc.blockDepth > 0:
        cfail("TypeError", "`break` without a label only leaves a loop; to leave a `block`, name it and use `break <name>`", s.line, tc.curFile)
      cfail("TypeError", "'break' only allowed inside a loop", s.line, tc.curFile)
    elif tc.exprBlockStack.len > 0 and tc.loopDepth <= tc.exprBlockStack[^1].loopBase:
      cfail("TypeError", "'break' without a label cannot leave a block expression; it only leaves a loop (name the block and use `break <name>`)", s.line, tc.curFile)
  of skContinue:
    if tc.loopDepth == 0:
      cfail("TypeError", "'continue' only allowed inside a loop", s.line, tc.curFile)
    if tc.exprBlockStack.len > 0 and tc.loopDepth <= tc.exprBlockStack[^1].loopBase:
      cfail("TypeError", "'continue' cannot leave a block expression", s.line, tc.curFile)
  of skDefer:
    cfail("ParseError", "'defer' must be written inside a statement block", s.line, tc.curFile)
  of skBlock:
    inc tc.blockDepth
    if s.blockLabel.len > 0: tc.blockLabels.add(s.blockLabel)
    tc.checkBlockScoped(s.blockBody)
    if s.blockLabel.len > 0: tc.blockLabels.setLen(tc.blockLabels.len - 1)
    dec tc.blockDepth
  of skDiscard:
    if not s.discardExpr.isNil: discard tc.checkExpr(s.discardExpr)

