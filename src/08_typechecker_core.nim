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
    isExported: bool
    ownerFile: string

  # NOTE(design): one ModuleInfo per compiled file (section 19.2). No new TypeKind/ValKind (R9): module
  # symbols keep their flat global slots in vm.globals; ModuleInfo only controls compile-time visibility.
  ModuleInfo = ref object
    absPath: string                      # "" for the REPL / an unnamed main script
    shortName: string                    # splitFile(absPath).name
    scope: TypeScope                     # the module's top level (== tc.globalScope while it is checked)
    exports: TypeScope                   # filled by mod-4-export-star (nil until then)
    types: Table[string, NType]          # exported types declared by this module (for `mod.T`); tc.types stays global
    genericTypes: Table[string, Stmt]    # exported generic types; tc.genericTypes stays global
    genericProcs: Table[string, seq[Stmt]]   # exported generic procs
    ownTemplates: Table[string, seq[Stmt]]   # section 25, T5: every template declared in this module (also `include`d)
    templates: Table[string, seq[Stmt]]      # section 25, T5: exported templates of this module (plus re-exports)
    mixinFrom: ModuleInfo                # non-nil only while a generic of this module is instantiated for another
    convs: seq[tuple[name: string, info: SymInfo]]   # mod-3; until then tc.convs
    hasStarExports: bool                 # mod-4
    ownTypeNames: Table[string, bool]    # mod-6: every type (also generic / private) declared at this module's top level
    activeImports: seq[ImportBinding]    # modules imported BY this module (direct only, in import order)
    moduleAliases: Table[string, seq[ModuleInfo]]   # alias/shortName -> modules (used from mod-2)
    reexports: seq[ReExport]             # mod-7: `export M [except ...]` statements of this module
    isNative: bool                       # section 20: true for built-in stdlib modules (times, json, html)
    nativeName: string                   # section 20: canonical native module name ("times", "json", "html")
    isMain: bool                         # section 22: true only for the root module made by newTypeChecker (the program that was started); an imported module is never main

  # mod-7: one `export M [except a, b]`; buildModuleExports (11) merges M's exports into the exports of the exporter.
  ReExport = object
    modInfo: ModuleInfo
    excluded: seq[string]

  ImportBinding = object
    modInfo: ModuleInfo
    alias: string
    isFrom: bool                         # mod-5: `from M import ...`
    allowed: seq[string]                 # mod-5: `from M import a, b`
    excluded: seq[string]                # mod-5: `import M except a, b`
    isNilImport: bool                    # mod-5: `from M import nil`

  TypeScope = ref object
    homeModule: ModuleInfo   # INVARIANT: set only on a module's top-level scope (root of every scope chain); nil elsewhere
    syms: Table[string, SymInfo]
    overloads: Table[string, seq[SymInfo]]   # every proc of that name declared in THIS scope
    parent: TypeScope

  # Semantic index of the language server (roadmap 28, L3).
  SemDecl = object
    file: string
    span: Span                 # the declared name
    name, kind: string
    typ: NType
    note: string               # doc string of a proc, header of a template

  SemRef = object
    file: string
    span: Span
    key, name: string          # key: the identity of the symbol (see semKey)
    typ: NType
    isWrite: bool
    inProc: string             # key of the enclosing named proc ("" at top level)

  SemOwner = object            # the statement or lambda whose declarations are being made
    span, nameSpan: Span
    params: seq[ParamDecl]
    prefix: string             # "except" for the variable of a `try`

  SemSite = object             # a name as written, for bindIdent on a node without a span
    name: string
    span: Span
    used: bool

  SemIndex = ref object
    file, incFile: string      # the document; the file being `include`d
    decls: Table[string, SemDecl]
    refs: seq[SemRef]          # of the document and every file checked with it
    lines: Table[string, seq[string]]
    links: seq[tuple[span: Span, path: string]]
    symbols: JsonNode          # the outline
    owners: seq[SemOwner]
    sites: seq[SemSite]
    procStack: seq[string]
    writeDepth: int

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
    templates: Table[string, seq[Stmt]]      # `template f(...)` declarations by name (section 25, D6 / D8); global like genericProcs; T2a keeps one per name
    tmplDepth: int                           # section 25, D11: template expansions in progress (transient, 0 between statements: NOT in TcSnapshot)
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
    modules: Table[string, ModuleInfo]   # every compiled module by absPath (19.2)
    curModule: ModuleInfo                # INVARIANT: never nil; curModule.scope == globalScope

proc newScope(parent: TypeScope = nil): TypeScope =
  TypeScope(syms: initTable[string, SymInfo](), overloads: initTable[string, seq[SymInfo]](), parent: parent)

# The enum of `formatFloat`. INVARIANT: same member order as Nim's strutils.FloatFormatMode (13 converts by ordinal).
let tFloatFormatMode = NType(kind: tkEnum, enumName: "FloatFormatMode",
                             enumMembers: @["ffDefault", "ffDecimal", "ffScientific"])

# A fresh module context. Without `scope` a new top-level scope is made and seeded with the built-in
# date/time enum constants (same as newTypeChecker's global scope).
proc newModuleInfo(absPath: string, scope: TypeScope = nil): ModuleInfo =
  let sc = if scope.isNil: newScope() else: scope
  result = ModuleInfo(absPath: absPath,
                      shortName: (if absPath.len > 0: splitFile(absPath).name else: ""),
                      scope: sc,
                      genericProcs: initTable[string, seq[Stmt]](),
                      ownTemplates: initTable[string, seq[Stmt]](),
                      templates: initTable[string, seq[Stmt]]())
  sc.homeModule = result
  if scope.isNil:
    for tt in [tMonth, tWeekDay, tFloatFormatMode]:
      for idx, mem in tt.enumMembers:
        sc.syms[mem] = SymInfo(typ: tt, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)

# Unions the unqualified visibility of a repeated import of one module into its existing binding (Nim semantics).
proc mergeImportFilter(b: var ImportBinding, nb: ImportBinding) =
  if nb.isNilImport: return
  if b.isNilImport:
    b.isNilImport = false
    b.isFrom = nb.isFrom
    b.allowed = nb.allowed
    b.excluded = nb.excluded
    return
  let oldSel = b.allowed.len > 0
  let newSel = nb.allowed.len > 0
  if oldSel and newSel:
    for n in nb.allowed:
      if n notin b.allowed: b.allowed.add(n)
  elif oldSel:
    var ex: seq[string]
    for n in nb.excluded:
      if n notin b.allowed: ex.add(n)
    b.allowed = @[]
    b.excluded = ex
    b.isFrom = false
  elif newSel:
    var ex: seq[string]
    for n in b.excluded:
      if n notin nb.allowed: ex.add(n)
    b.excluded = ex
  else:
    var ex: seq[string]
    for n in b.excluded:
      if n in nb.excluded: ex.add(n)
    b.excluded = ex

# Registers `m` as a direct import of the module being checked (one binding per module; diamond imports share one ModuleInfo).
# NOTE(design): `import M as A` registers only `A` for qualified access (Nim); filters come from the ImportItem kind (19.3).
proc addImportBinding(tc: TypeChecker, m: ModuleInfo, item = ImportItem()) =
  if tc.curModule.isNil or m == tc.curModule: return
  let alias = if item.alias.len > 0: item.alias else: m.shortName
  var nb = ImportBinding(modInfo: m, alias: alias)
  case item.kind
  of 1:
    nb.excluded = item.names
  of 2:
    nb.isFrom = true
    nb.allowed = item.names
  of 3:
    nb.isFrom = true
    nb.isNilImport = true
  else:
    discard
  if m notin tc.curModule.moduleAliases.getOrDefault(alias):
    tc.curModule.moduleAliases.mgetOrPut(alias, @[]).add(m)
  for i in 0 ..< tc.curModule.activeImports.len:
    if tc.curModule.activeImports[i].modInfo == m:
      mergeImportFilter(tc.curModule.activeImports[i], nb)
      return
  tc.curModule.activeImports.add(nb)

# Names the main script's module (runner, 16).
proc registerMainModule(tc: TypeChecker, absPath: string) =
  if absPath.len == 0 or tc.curModule.isNil: return
  tc.curModule.absPath = absPath
  tc.curModule.shortName = splitFile(absPath).name
  tc.modules[absPath] = tc.curModule

# The builtin `FileStream` (section 21, round 3; R9: a tkObject, no new TypeKind / ValKind). `id` names the open file in the 03e
# handle table; `path` / `mode` are informational and `closed` is set by `close`. Shared by the checker (09) and the VM (13).
let tFileStream = NType(kind: tkObject, objName: "FileStream", isRef: true,
                        objFields: @[ObjectFieldDef(name: "id", typ: tInt), ObjectFieldDef(name: "path", typ: tStr),
                                     ObjectFieldDef(name: "mode", typ: tStr), ObjectFieldDef(name: "closed", typ: tBool)])

# NOTE(design): compared by name, not by ref identity, so a copied NType (snapshot, alias) still matches.
proc isFileStreamType(t: NType): bool =
  not t.isNil and t.kind == tkObject and t.isRef and t.objName == "FileStream"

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
    genericProcs: initTable[string, seq[Stmt]](),
    templates: initTable[string, seq[Stmt]]()
  )
  result.curModule = newModuleInfo("", g)   # g is seeded with the date/time enum constants below
  result.curModule.isMain = true   # CONTRACT(08->11): script, -e, stdin, -i, REPL, :load and :reset all run the main program in this module (22, D7 / D14)
  result.types["int"] = tInt
  result.types["float"] = tFloat
  result.types["bool"] = tBool
  result.types["string"] = tStr
  result.types["void"] = tVoid
  result.types["JsonNode"] = tJson
  result.types["Regex"] = tRegex
  result.types["Process"] = tProcess
  result.types["HtmlNode"] = tHtml
  result.types["FileStream"] = tFileStream
  # Sized numeric types (section 21): `byte` = `uint8`, `int64` = `int`, `float64` = `float`, `uint` = `uint64`
  result.types["byte"] = tUInt8
  result.types["uint8"] = tUInt8
  result.types["int8"] = tInt8
  result.types["int16"] = tInt16
  result.types["uint16"] = tUInt16
  result.types["int32"] = tInt32
  result.types["uint32"] = tUInt32
  result.types["int64"] = tInt
  result.types["uint64"] = tUInt64
  result.types["uint"] = tUInt64
  result.types["float32"] = tFloat32
  result.types["float64"] = tFloat
  # NOTE(design): the date/time types are registered here, but their names need `import times` (section 20; the gate is
  # requireNativeType / checkNativeConst in 08b); see 04b_times.nim
  for tt in [tDateTime, tDuration, tTimeInterval, tTimezone, tMonth, tWeekDay]:
    result.types[(if tt.kind == tkEnum: tt.enumName else: tt.objName)] = tt
  result.types["FloatFormatMode"] = tFloatFormatMode
  for tt in [tMonth, tWeekDay, tFloatFormatMode]:
    for idx, m in tt.enumMembers:
      g.syms[m] = SymInfo(typ: tt, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)
  result.types["Rune"] = tStr         # a Rune is a string holding exactly one code point (no char type in Nash)

# Declared here because allocVarSlot reports to the index; the rest of the index follows lookupModuleAlias.
proc semNoteVar(tc: TypeChecker, name: string, typ: NType, mutable: bool)

proc allocVarSlot(tc: TypeChecker, name: string, typ: NType, mutable: bool): (bool, int) =
  defer: semNoteVar(tc, name, typ, mutable)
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

# CONTRACT(mod-5): the import filters live here so later rounds do not touch the lookup funnel again.
proc importAllows(b: ImportBinding, name: string): bool =
  if b.isNilImport: return false
  if b.allowed.len > 0 and name notin b.allowed: return false
  name notin b.excluded

# CONTRACT(mod-2->mod-4): exported scope of module `m` (`m.exports` once mod-4 fills it, `m.scope` until then).
proc exportScope(m: ModuleInfo): TypeScope {.inline.} =
  if not m.exports.isNil: m.exports else: m.scope

# True if `name` is bound in the local scope chain of `s` (without searching imported modules).
proc isLocalSym(s: TypeScope, name: string): bool =
  var cur = s
  while not cur.isNil:
    if name in cur.syms: return true
    cur = cur.parent
  false

# Returns the modules bound to `alias` in the current module when `alias` is not shadowed by a local symbol.
proc lookupModuleAlias(tc: TypeChecker, alias: string): seq[ModuleInfo] =
  if tc.curModule.isNil or alias notin tc.curModule.moduleAliases: return @[]
  if tc.scope.isLocalSym(alias): return @[]
  tc.curModule.moduleAliases[alias]

# Looks up symbol `name` inside the modules bound to `alias` (later import under the same alias wins).
proc lookupQualifiedSym(tc: TypeChecker, mods: seq[ModuleInfo], name: string): (bool, SymInfo) =
  for i in countdown(mods.high, 0):
    let es = mods[i].exportScope()
    if name in es.syms: return (true, es.syms[name])
  (false, SymInfo())

# INVARIANT: lookup funnel (19.2) — the local scope chain first, then the DIRECT imports of the module that owns
# the chain's root scope (not transitive). When several imports provide the name the LAST import is returned;
# unqualified uses report that conflict first (checkAmbiguousSym / checkAmbiguousType, mod-6).
proc lookupSym(s: TypeScope, name: string): (bool, SymInfo) =
  var cur = s
  var root: TypeScope = nil
  while not cur.isNil:
    if name in cur.syms: return (true, cur.syms[name])
    root = cur
    cur = cur.parent
  if not root.isNil and not root.homeModule.isNil:
    let imps = root.homeModule.activeImports
    for i in countdown(imps.high, 0):
      let ms = imps[i].modInfo.exportScope()
      if name in ms.syms and imps[i].importAllows(name): return (true, ms.syms[name])
  (false, SymInfo())

# CONTRACT(mod-6): identity of an imported symbol. Global slots are unique in the whole compilation, so one
# declaration reached through two modules (diamond import, later re-export) is ONE symbol, never an ambiguity.
proc sameSymbolIdentity(a, b: SymInfo): bool =
  if a.isEnumConst or b.isEnumConst:
    return a.isEnumConst and b.isEnumConst and a.slot == b.slot and a.typ == b.typ
  a.isGlobal and b.isGlobal and a.slot == b.slot

proc symIsProc(i: SymInfo): bool =
  not i.typ.isNil and i.typ.kind == tkProc and not i.isEnumConst

# The distinct symbols called `name` that the direct imports of the module owning scope `s` provide (import filters
# applied, local declarations not considered), in import order, each with the alias to qualify it by.
proc importedSymMatches(s: TypeScope, name: string): seq[tuple[alias: string, info: SymInfo]] =
  var root = s
  while not root.isNil and not root.parent.isNil: root = root.parent
  if root.isNil or root.homeModule.isNil: return
  for b in root.homeModule.activeImports:
    if not b.importAllows(name): continue
    let ms = b.modInfo.exportScope()
    if name notin ms.syms: continue
    let info = ms.syms[name]
    var dup = false
    for o in result:
      if sameSymbolIdentity(o.info, info): dup = true
    if not dup: result.add((alias: b.alias, info: info))

proc ambiguityMsg(what, name, aliasA, aliasB: string): string =
  "Ambiguous " & what & " '" & name & "' (imported from both '" & aliasA & "' and '" & aliasB &
    "'); qualify it as '" & aliasA & "." & name & "' or '" & aliasB & "." & name & "'"

# Unqualified use of a value `name`: an error when it is not declared locally and two direct imports provide different
# non-proc symbols of that name (procs merge into one overload set instead, see collectProcCandidates in 10).
proc checkAmbiguousSym(tc: TypeChecker, name: string, line: int) =
  if tc.scope.isLocalSym(name): return
  let ms = importedSymMatches(tc.scope, name)
  if ms.len < 2: return
  for x in ms:
    if x.info.symIsProc: return
  cfail("TypeError", ambiguityMsg("identifier", name, ms[0].alias, ms[1].alias), line, tc.curFile)

# Unqualified use of a type `name` (also a generic type): an error when the current module does not declare it itself
# and two direct imports export different types of that name. NOTE(design): tc.types stays ONE global registry, so
# this only detects the clash (19.6, round 6 notes).
proc checkAmbiguousType(tc: TypeChecker, name: string, line: int) =
  if tc.curModule.isNil or name in tc.curModule.ownTypeNames: return
  var seenT: seq[NType]
  var seenG: seq[Stmt]
  var aliases: seq[string]
  for b in tc.curModule.activeImports:
    if not b.importAllows(name): continue
    if name in b.modInfo.types:
      let t = b.modInfo.types[name]
      if t notin seenT:
        seenT.add(t)
        aliases.add(b.alias)
    elif name in b.modInfo.genericTypes:
      let g = b.modInfo.genericTypes[name]
      if g notin seenG:
        seenG.add(g)
        aliases.add(b.alias)
  if aliases.len >= 2:
    cfail("TypeError", ambiguityMsg("type", name, aliases[0], aliases[1]), line, tc.curFile)

proc sameType(a, b: NType): bool =
  if a.isNil or b.isNil: return a.isNil and b.isNil
  if a.kind == tkAny or b.kind == tkAny: return true
  if a.kind == tkNil: return b.isRef or b.kind == tkNil
  if b.kind == tkNil: return a.isRef
  if a.kind != b.kind: return false
  if a.isRef != b.isRef: return false
  case a.kind
  of tkAny, tkVoid, tkBool, tkStr, tkJson, tkRegex, tkProcess, tkNil, tkHtml: true
  of tkInt, tkFloat: a.intBits == b.intBits and a.isUnsigned == b.isUnsigned      # section 21: byte, int16 ... float32 are distinct types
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

# ---- semantic index for the language server (roadmap 28, L3) ----
# NOTE(design): a global like `sourceOverlay` (11), not a TypeChecker field: it is nil outside the language server, so
# TcSnapshot has nothing to mirror. Every span is compared with the source text before it is stored, so a node without
# a real position (template expansion, a synthesized callee) records nothing instead of a wrong place.
var semIndex: SemIndex

proc readSource(path: string): string   # 11

# The file whose text the spans of the current statement refer to.
proc semFile(tc: TypeChecker): string =
  if semIndex.incFile.len > 0: semIndex.incFile else: tc.curFile

proc semInDoc(tc: TypeChecker): bool = semFile(tc) == semIndex.file

proc semLoad(file: string) =
  if file in semIndex.lines: return
  var ls: seq[string]
  if file.len > 0:
    try: ls = readSource(file).split('\n')
    except CatchableError: discard
    for l in ls.mitems: l.removeSuffix('\r')
  semIndex.lines[file] = ls

proc semSpan(line, col0, len: int): Span =
  Span(sLine: int32(line), sCol: int32(col0 + 1), eLine: int32(line), eCol: int32(col0 + 1 + len))

proc semTextAt(file: string, sp: Span, name: string): bool =
  if sp.sLine <= 0 or name.len == 0: return false
  semLoad(file)
  let l = sp.sLine.int - 1
  let c = sp.sCol.int - 1
  if l >= semIndex.lines[file].len or c < 0 or c + name.len > semIndex.lines[file][l].len: return false
  semIndex.lines[file][l][c ..< c + name.len] == name

# The first whole word `name` from line / column of `within` to its last line, outside comments and string literals.
# `prefix`: only lines that start with it (after blanks). Unknown span when there is none.
proc semFind(file: string, within: Span, name: string, prefix = ""): Span =
  if within.sLine <= 0 or name.len == 0: return
  semLoad(file)
  const word = {'a'..'z', 'A'..'Z', '0'..'9', '_', '\128'..'\255'}
  for l in within.sLine.int - 1 ..< min(within.eLine.int, semIndex.lines[file].len):
    let text = semIndex.lines[file][l]
    if prefix.len > 0 and not text.strip().startsWith(prefix): continue
    var i = if l == within.sLine.int - 1: within.sCol.int - 1 else: 0
    var quoted = false
    while i < text.len:
      if quoted:
        if text[i] == '\\': inc i
        elif text[i] == '"': quoted = false
      elif text[i] == '"': quoted = true
      elif text[i] == '#': break
      elif text[i] in word:
        var j = i
        while j < text.len and text[j] in word: inc j
        if j - i == name.len and text[i ..< j] == name: return semSpan(l + 1, i, name.len)
        i = j
        continue
      inc i

# The span of `name` when it is the last token of `sp` (the field of `x.name`).
proc semTail(sp: Span, name: string): Span =
  if sp.sLine <= 0: return
  semSpan(sp.eLine.int, sp.eCol.int - 1 - name.len, name.len)

proc semAddRef(tc: TypeChecker, sp: Span, key, name: string, typ: NType, isWrite = false) =
  let file = semFile(tc)
  if file.len == 0 and semIndex.file.len > 0: return
  if not semTextAt(file, sp, name): return
  for i in 0 ..< semIndex.refs.len:
    if semIndex.refs[i].file == file and semIndex.refs[i].span == sp and semIndex.refs[i].key == key:
      if isWrite or semIndex.writeDepth > 0: semIndex.refs[i].isWrite = true
      return
  let inp = if semIndex.procStack.len > 0: semIndex.procStack[^1] else: ""
  semIndex.refs.add(SemRef(file: file, span: sp, key: key, name: name, typ: typ,
                           isWrite: isWrite or semIndex.writeDepth > 0, inProc: inp))

proc semAddDecl(tc: TypeChecker, sp: Span, key, name, kind: string, typ: NType, note = "") =
  let file = semFile(tc)
  if not semTextAt(file, sp, name): return
  semIndex.decls[key] = SemDecl(file: file, span: sp, name: name, kind: kind, typ: typ, note: note)
  semAddRef(tc, sp, key, name, typ, isWrite = kind in ["var", "let", "param"])

proc semKey(info: SymInfo, name: string): string =
  if info.isEnumConst: "e:" & info.typ.enumName & "." & name
  elif info.isGlobal: "g:" & $info.slot
  else: "l:" & $info.ownerProcId & ":" & $info.slot

# Called by allocVarSlot: the declaration is found in the statement (or lambda) that is being checked.
proc semDeclVar(tc: TypeChecker, name: string, typ: NType, mutable: bool) =
  if semIndex.owners.len == 0 or name notin tc.scope.syms: return
  let o = semIndex.owners[^1]
  let file = semFile(tc)
  var sp: Span
  var kind = if mutable: "var" else: "let"
  for p in o.params:
    if p.name == name:
      sp = p.span
      kind = "param"
  if sp.sLine == 0:
    if name == "result": return
    if o.nameSpan.sLine > 0 and semTextAt(file, o.nameSpan, name): sp = o.nameSpan
    else: sp = semFind(file, o.span, name, o.prefix)
  semAddDecl(tc, sp, semKey(tc.scope.syms[name], name), name, kind, typ)

proc semNoteVar(tc: TypeChecker, name: string, typ: NType, mutable: bool) =
  if not semIndex.isNil: semDeclVar(tc, name, typ, mutable)

# Called by bindIdent, so only for the CHOSEN symbol. A rewritten or synthesized node has no span of its own: the
# position then comes from the innermost expression under check that wrote this name.
proc semBind(tc: TypeChecker, e: Expr, info: SymInfo) =
  var sp = e.span
  for i in countdown(semIndex.sites.high, 0):
    if semIndex.sites[i].name == e.identName:
      semIndex.sites[i].used = true
      if sp.sLine == 0: sp = semIndex.sites[i].span
      break
  semAddRef(tc, sp, semKey(info, e.identName), e.identName, info.typ)

proc semTypeRef(tc: TypeChecker, tn: TypeNode) =
  let file = semFile(tc)
  let sp = semFind(file, tn.span, tn.tnName)
  semAddRef(tc, sp, "t:" & tn.tnName, tn.tnName, tc.types.getOrDefault(tn.tnName))

proc semTmplKey(t: Stmt): string =
  "tm:" & t.procName & ":" & $t.nameSpan.sLine & ":" & $t.nameSpan.sCol

# A call `e` of template `t`, before the node is replaced by the expansion.
proc semUseTemplate(tc: TypeChecker, e: Expr, t: Stmt) =
  let target = if e.kind == ekCall: e.callTarget else: e
  var sp: Span
  if target.kind == ekIdent: sp = target.span
  elif target.kind == ekDot: sp = semTail(target.span, t.procName)
  if sp.sLine == 0: sp = semFind(semFile(tc), e.span, t.procName)
  semAddRef(tc, sp, semTmplKey(t), t.procName, nil)

proc semProcDecl(tc: TypeChecker, s: Stmt, key: string) =
  semAddDecl(tc, s.nameSpan, key, s.procName, "proc", s.procResolvedType, s.procDoc)

# A module name written before a dot: `helper.f`.
proc semModuleAlias(tc: TypeChecker, e: Expr) =
  if e.kind != ekIdent: return
  let mods = tc.lookupModuleAlias(e.identName)
  if mods.len > 0:
    semAddRef(tc, e.span, "m:" & mods[^1].absPath, e.identName, nil)
  elif e.identName in tc.types and not tc.scope.lookupSym(e.identName)[0]:
    semAddRef(tc, e.span, "t:" & e.identName, e.identName, tc.types[e.identName])

type
  SemPre = object
    name: string
    span: Span
    target: Expr                                  # `target.name`
    named: seq[tuple[name: string, val: Span]]    # `T(name: val)`

# What the node looked like as written: the checker rewrites it in place.
proc semEnter(tc: TypeChecker, e: Expr): SemPre =
  case e.kind
  of ekIdent:
    result.name = e.identName
    result.span = e.span
  of ekDot:
    result.name = e.dotField
    result.span = semTail(e.span, e.dotField)
    result.target = e.dotTarget
  of ekCall:
    var f = e.callTarget
    if f.kind == ekIndex: f = f.idxTarget      # `first[int](xs)`, `Box[int](...)`
    if f.kind == ekIdent:
      result.name = f.identName
      result.span = f.span
    elif f.kind == ekDot:
      result.name = f.dotField
      result.span = semTail(f.span, f.dotField)
      result.target = f.dotTarget
    for na in e.callNamed: result.named.add((na.name, na.val.span))
  else: discard
  if not result.target.isNil: semModuleAlias(tc, result.target)

# Names that bindIdent never saw: fields, enum members, type names, builtins.
proc semLeave(tc: TypeChecker, pre: SemPre, used: bool, typ: NType) =
  if pre.name.len == 0: return
  if not used:
    let tgt = if pre.target.isNil: NType(nil) else: pre.target.typ
    var done = false
    if not tgt.isNil and tgt.kind == tkObject:
      for fd in tgt.objFields:
        if fd.name == pre.name:
          semAddRef(tc, pre.span, "f:" & tgt.objName.split('[')[0] & "." & pre.name, pre.name, fd.typ)
          done = true
          break
    elif not tgt.isNil and tgt.kind == tkTuple:
      for fd in tgt.tupFields:
        if fd.name == pre.name:
          semAddRef(tc, pre.span, "tf:" & pre.name, pre.name, fd.typ)
          done = true
    if not done and not typ.isNil and typ.kind == tkEnum and pre.name in typ.enumMembers:
      semAddRef(tc, pre.span, "e:" & typ.enumName & "." & pre.name, pre.name, typ)
      done = true
    if not done:
      let (ok, info) = tc.scope.lookupSym(pre.name)
      if ok:
        semAddRef(tc, pre.span, semKey(info, pre.name), pre.name, info.typ)
      elif pre.name in tc.types and tc.types[pre.name].kind in {tkObject, tkEnum}:
        semAddRef(tc, pre.span, "t:" & pre.name, pre.name, tc.types[pre.name])
      else:
        semAddRef(tc, pre.span, "b:" & pre.name, pre.name, typ)
  if pre.named.len > 0 and not typ.isNil and typ.kind == tkObject:
    for na in pre.named:
      for fd in typ.objFields:
        if fd.name != na.name or na.val.sLine <= 0: continue
        semLoad(semFile(tc))
        let l = na.val.sLine.int - 1
        if l >= semIndex.lines[semFile(tc)].len: continue
        let text = semIndex.lines[semFile(tc)][l]
        let at = text.rfind(na.name, last = min(text.high, na.val.sCol.int - 2))
        if at >= 0:
          semAddRef(tc, semSpan(l + 1, at, na.name.len),
                    "f:" & typ.objName.split('[')[0] & "." & na.name, na.name, fd.typ)

# A `type` statement after it was checked: the type, its fields and its enum members.
proc semTypeDecl(tc: TypeChecker, s: Stmt) =
  let name = s.tdName.split('[')[0]
  let t = tc.types.getOrDefault(s.tdName)
  semAddDecl(tc, s.nameSpan, "t:" & name, name, "type", t)
  let file = semFile(tc)
  var rest = s.span
  if s.nameSpan.sLine > 0:
    rest.sLine = s.nameSpan.eLine
    rest.sCol = s.nameSpan.eCol
  # members are declared in source order, so each search starts after the previous name
  proc nextAt(n: string): Span =
    result = semFind(file, rest, n)
    if result.sLine > 0:
      rest.sLine = result.eLine
      rest.sCol = result.eCol
  if s.tdBody.kind == tnEnum:
    for m in s.tdBody.tnEnumMembers:
      semAddDecl(tc, nextAt(m), "e:" & name & "." & m, m, "member", t)
  elif s.tdBody.kind == tnObject:
    var names: seq[string]
    for f in s.tdBody.tnCommonFields: names.add(f.name)
    if s.tdBody.tnDiscName.len > 0: names.add(s.tdBody.tnDiscName)
    for br in s.tdBody.tnBranches:
      for f in br.fields: names.add(f.name)
    for n in names:
      var ft: NType = nil
      if not t.isNil and t.kind == tkObject:
        for fd in t.objFields:
          if fd.name == n: ft = fd.typ
      semAddDecl(tc, nextAt(n), "f:" & name & "." & n, n, "field", ft)

# An import statement after it was checked: the module paths, and the names of `from M import a, b`.
proc semImport(tc: TypeChecker, s: Stmt) =
  let file = semFile(tc)
  let inDoc = semInDoc(tc)
  for idx, raw in s.impRawPaths:
    let item = if idx < s.impItems.len: s.impItems[idx] else: ImportItem(path: raw)
    var stem = raw.split('/')[^1]
    stem.removeSuffix(".nash")
    stem.removeSuffix(".nsh")
    let sp = semFind(file, s.span, stem)
    var m: ModuleInfo = nil
    if item.kind == 4:
      for done in s.impCompiled:
        if splitFile(done.path).name == stem:
          semIndex.decls["m:" & done.path] = SemDecl(file: done.path, span: semSpan(1, 0, 0), name: stem, kind: "module")
          semAddRef(tc, sp, "m:" & done.path, stem, nil)
          if inDoc and sp.sLine > 0: semIndex.links.add((sp, done.path))
      continue
    for b in tc.curModule.activeImports:
      if b.modInfo.shortName == stem or (item.alias.len > 0 and b.alias == item.alias): m = b.modInfo
    if m.isNil or m.isNative: continue
    semIndex.decls["m:" & m.absPath] = SemDecl(file: m.absPath, span: semSpan(1, 0, 0), name: stem, kind: "module")
    semAddRef(tc, sp, "m:" & m.absPath, stem, nil)
    if inDoc and sp.sLine > 0: semIndex.links.add((sp, m.absPath))
    if item.kind == 2:
      let es = m.exportScope()
      for n in item.names:
        let nsp = semFind(file, s.span, n)
        if n in es.syms:
          semAddRef(tc, nsp, semKey(es.syms[n], n), n, es.syms[n].typ)
        elif n in m.types:
          semAddRef(tc, nsp, "t:" & n, n, m.types[n])
        elif n in m.templates and m.templates[n].len > 0:
          semAddRef(tc, nsp, semTmplKey(m.templates[n][^1]), n, nil)

# Defined in 08b (section 20): an error for a native stdlib type used without its import.
proc requireNativeType(tc: TypeChecker, name: string, line: int)

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int, tmpl: Stmt = nil): NType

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

# CONTRACT(mod-3->mod-4): qualified type lookup reads module tables populated with exported declarations only.
proc lookupModuleType(mods: seq[ModuleInfo], name: string): (bool, NType) =
  for i in countdown(mods.high, 0):
    if name in mods[i].types: return (true, mods[i].types[name])
  (false, NType(nil))

proc lookupModuleGenericType(mods: seq[ModuleInfo], name: string): Stmt =
  for i in countdown(mods.high, 0):
    if name in mods[i].genericTypes: return mods[i].genericTypes[name]
  nil

# NOTE(design): in a type position a value symbol cannot be meant, so a local named like the module does not shadow it.
proc resolveQualifiedType(tc: TypeChecker, modName, name: string, targs: seq[NType], line: int): NType =
  let mods = tc.curModule.moduleAliases.getOrDefault(modName)
  if mods.len == 0:
    cfail("TypeError", "Unknown module '" & modName & "' in type '" & modName & "." & name & "'", line, tc.curFile)
  let tmpl = lookupModuleGenericType(mods, name)
  if targs.len > 0:
    if tmpl.isNil:
      cfail("TypeError", "Module '" & modName & "' has no generic type '" & name & "'", line, tc.curFile)
    return tc.instantiateGenericType(name, targs, line, tmpl)
  let (ok, t) = lookupModuleType(mods, name)
  if ok: return t
  if not tmpl.isNil:
    cfail("TypeError", "Generic type '" & modName & "." & name & "' needs type arguments", line, tc.curFile)
  cfail("TypeError", "Unknown type '" & name & "' in module '" & modName & "'", line, tc.curFile)

proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
  case tn.kind
  of tnNamed:
    if not semIndex.isNil: semTypeRef(tc, tn)
    if tn.tnModule.len > 0:
      var qargs: seq[NType]
      for a in tn.tnArgs: qargs.add(tc.resolveType(a))
      return tc.resolveQualifiedType(tn.tnModule, tn.tnName, qargs, tn.line)
    tc.requireNativeType(tn.tnName, tn.line)      # INVARIANT(20.2 item 6): a qualified type (above) never asks this gate
    tc.checkAmbiguousType(tn.tnName, tn.line)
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
    if e.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.identName)
      if mods.len > 0:
        let (ok, info) = tc.lookupQualifiedSym(mods, e.dotField)
        return ok and info.mutable and not info.isEnumConst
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

