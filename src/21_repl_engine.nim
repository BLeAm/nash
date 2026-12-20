# ==============================================================================
# 8f. REPL Snapshot, Introspection, Timing & IPython Evaluation Engine
# ==============================================================================
type
  TcSnapshot = object
    scope: TypeScope
    blockDepth: int
    blockLabels: seq[string]
    exprBlockStack: seq[tuple[loopBase: int, labelBase: int]]
    fnStack: seq[tuple[procId: int, usesUp: bool]]
    globalSyms: Table[string, SymInfo]
    globalOverloads: Table[string, seq[SymInfo]] # CONTRACT(TcSnapshot->TypeScope): must mirror TypeScope's overloads table
    types: Table[string, NType]
    nextGlobalSlot: int
    nextProcId: int
    curProcId: int
    curLocalCount: int
    loopDepth: int
    curRet: NType
    curIsIter: bool # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    curIsFunc: bool # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    genericTypes: Table[string, Stmt] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    genericProcs: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    templates: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    pendingInst: seq[Stmt] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    stmtDepth: int # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    explicitName: string # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    explicitTypeArgs: seq[NType] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    convs: seq[tuple[name: string, info: SymInfo]] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    iterCallOk: bool # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    iterCallSeen: bool # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    curFile: string
    dirStack: seq[string]
    loadedModules: Table[string, bool]
    loadingStack: seq[string]
    globalScope: TypeScope # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    modules: Table[string, ModuleInfo] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    curModule: ModuleInfo # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    activeImports: seq[ImportBinding] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq
    moduleAliases: Table[string, seq[ModuleInfo]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curReexports: seq[ReExport] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq
    curHasStarExports: bool # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's strict-export flag
    curModTypes: Table[string, NType] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curOwnTypeNames: Table[string, bool] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curModGenTypes: Table[string, Stmt] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curModGenProcs: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curOwnTemplates: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curModTemplates: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table

proc snapshot(tc: TypeChecker): TcSnapshot =
  TcSnapshot(
    scope: tc.scope,
    globalSyms: tc.globalScope.syms,
    types: tc.types,
    nextGlobalSlot: tc.nextGlobalSlot,
    nextProcId: tc.nextProcId,
    curProcId: tc.curProcId,
    curLocalCount: tc.curLocalCount,
    loopDepth: tc.loopDepth,
    blockDepth: tc.blockDepth,
    blockLabels: tc.blockLabels,
    exprBlockStack: tc.exprBlockStack,
    fnStack: tc.fnStack,
    globalOverloads: tc.globalScope.overloads, # CONTRACT(TcSnapshot->TypeScope): copy globalScope's mutable table
    curRet: tc.curRet,
    curIsIter: tc.curIsIter, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curIsFunc: tc.curIsFunc, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    genericTypes: tc.genericTypes, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    genericProcs: tc.genericProcs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    templates: tc.templates, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    pendingInst: tc.pendingInst, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    stmtDepth: tc.stmtDepth, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    explicitName: tc.explicitName, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    explicitTypeArgs: tc.explicitTypeArgs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    convs: tc.convs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    iterCallOk: tc.iterCallOk, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    iterCallSeen: tc.iterCallSeen, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curFile: tc.curFile,
    dirStack: tc.dirStack,
    loadedModules: tc.loadedModules,
    loadingStack: tc.loadingStack,
    globalScope: tc.globalScope, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    modules: tc.modules, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curModule: tc.curModule, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    activeImports: tc.curModule.activeImports, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
    moduleAliases: tc.curModule.moduleAliases, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curReexports: tc.curModule.reexports, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
    curHasStarExports: tc.curModule.hasStarExports, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's strict-export flag
    curModTypes: tc.curModule.types, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curOwnTypeNames: tc.curModule.ownTypeNames, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curModGenTypes: tc.curModule.genericTypes, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curModGenProcs: tc.curModule.genericProcs, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curOwnTemplates: tc.curModule.ownTemplates, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curModTemplates: tc.curModule.templates # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
  )

proc restore(tc: TypeChecker, s: TcSnapshot) =
  tc.scope = s.scope
  # INVARIANT: globalScope / curModule are restored BEFORE globalScope's tables below
  tc.globalScope = s.globalScope # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.modules = s.modules # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.curModule = s.curModule # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  if not tc.curModule.isNil:
    tc.curModule.activeImports = s.activeImports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable seq
    tc.curModule.moduleAliases = s.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.reexports = s.curReexports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable seq
    tc.curModule.hasStarExports = s.curHasStarExports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's strict-export flag
    tc.curModule.types = s.curModTypes # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.ownTypeNames = s.curOwnTypeNames # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.genericTypes = s.curModGenTypes # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.genericProcs = s.curModGenProcs # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.ownTemplates = s.curOwnTemplates # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.templates = s.curModTemplates # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
  tc.globalScope.syms = s.globalSyms
  tc.types = s.types
  tc.nextGlobalSlot = s.nextGlobalSlot
  tc.nextProcId = s.nextProcId
  tc.curProcId = s.curProcId
  tc.curLocalCount = s.curLocalCount
  tc.loopDepth = s.loopDepth
  tc.blockDepth = s.blockDepth
  tc.blockLabels = s.blockLabels
  tc.exprBlockStack = s.exprBlockStack
  tc.fnStack = s.fnStack
  tc.globalScope.overloads = s.globalOverloads # CONTRACT(TcSnapshot->TypeScope): restore globalScope's mutable table
  tc.curRet = s.curRet
  tc.curIsIter = s.curIsIter # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.curIsFunc = s.curIsFunc # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.genericTypes = s.genericTypes # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.genericProcs = s.genericProcs # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.templates = s.templates # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.pendingInst = s.pendingInst # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.stmtDepth = s.stmtDepth # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.explicitName = s.explicitName # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.explicitTypeArgs = s.explicitTypeArgs # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.convs = s.convs # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.iterCallOk = s.iterCallOk # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.iterCallSeen = s.iterCallSeen # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.curFile = s.curFile
  tc.dirStack = s.dirStack
  tc.loadedModules = s.loadedModules
  tc.loadingStack = s.loadingStack

proc setReplVar(tc: TypeChecker, vm: VM, name: string, typ: NType, rawVal: Val) =
  let val = cloneValueSemantics(rawVal)
  if name in tc.globalScope.syms and not tc.globalScope.syms[name].isEnumConst:
    let slot = tc.globalScope.syms[name].slot
    tc.globalScope.syms[name] = SymInfo(typ: typ, mutable: true, isGlobal: true, slot: slot, ownerProcId: 0)
    vm.syncWithTypeChecker(tc)
    vm.setSlot(true, slot, 0, val)
  else:
    let (_, slot) = tc.allocVarSlot(name, typ, true)
    vm.syncWithTypeChecker(tc)
    vm.setSlot(true, slot, 0, val)

proc scanOpen(buf: string): (int, bool) =
  var i = 0
  var depth = 0
  var inTriple = false
  var inStr = false
  var strQuote = '"'
  while i < buf.len:
    let c = buf[i]
    if inTriple:
      if buf.continuesWith("\"\"\"", i):
        inTriple = false
        i += 3
        continue
    elif inStr:
      if c == '\\':
        i += 2
        continue
      if c == strQuote or c == '\n': inStr = false
    else:
      case c
      of '"':
        if buf.continuesWith("\"\"\"", i):
          inTriple = true
          i += 3
          continue
        inStr = true
        strQuote = '"'
      of '\'':
        inStr = true
        strQuote = '\''
      of '#':
        while i < buf.len and buf[i] != '\n': inc i
        continue
      of '(', '[', '{': inc depth
      of ')', ']', '}': dec depth
      else: discard
    inc i
  (depth, inTriple)

proc stripComment(line: string): string =
  var inStr = false
  var quote = '"'
  var i = 0
  while i < line.len:
    let c = line[i]
    if inStr:
      if c == '\\': i += 2; continue
      if c == quote: inStr = false
    else:
      if c == '"' or c == '\'':
        inStr = true
        quote = c
      elif c == '#': return line[0 ..< i].strip()
    inc i
  line.strip()

proc opensBlock(code: string): bool =
  if code.len == 0: return false
  if code.endsWith(":") or code in ["var", "let", "const", "type"]: return true
  if code.endsWith("=") and not (code.endsWith("==") or code.endsWith("<=") or
                                 code.endsWith(">=") or code.endsWith("!=")):
    return true
  if code == "case" or code.startsWith("case "): return true
  if code.endsWith(" object") or code.endsWith(" enum") or code.endsWith("= tuple"): return true
  false

proc leadingIndentCount(line: string): int =
  while result < line.len and line[result] == ' ':
    inc result

proc printReplHelp() =
  echo CBold & CCyan & "Nash " & NashVersion & " Interactive Console (IPython-style REPL)" & CReset
  echo ""
  echo CBold & CYellow & "Keyboard Shortcuts:" & CReset
  echo "  " & CGreen & "Up / Down" & CReset & "        Prefix-filtered command history navigation"
  echo "  " & CGreen & "Left / Right" & CReset & "     Move cursor (Right at end accepts ghost suggestion)"
  echo "  " & CGreen & "Ctrl+Left/Right" & CReset & "  Jump by word (also Alt+B / Alt+F)"
  echo "  " & CGreen & "Tab / Shift+Tab" & CReset & "  Context-aware autocomplete & interactive cycling menu"
  echo "  " & CGreen & "Ctrl+R" & CReset & "           Reverse incremental history search"
  echo "  " & CGreen & "Ctrl+A / Ctrl+E" & CReset & "  Jump to start / end of line (Home / End)"
  echo "  " & CGreen & "Ctrl+W / Ctrl+K" & CReset & "  Delete word backward / kill to end of line"
  echo "  " & CGreen & "Ctrl+U / Ctrl+Y" & CReset & "  Kill to start of line / yank killed text"
  echo "  " & CGreen & "Ctrl+L" & CReset & "           Clear terminal screen"
  echo "  " & CGreen & "Ctrl+C / Ctrl+D" & CReset & "  Cancel current input / Exit REPL"
  echo ""
  echo CBold & CYellow & "IPython Features & Magic Commands (use ':' or '%'):" & CReset
  echo "  " & CMagenta & "obj?  or  ?obj" & CReset & "   Inspect variable, proc signature, type, or built-in docstring"
  echo "  " & CMagenta & "!shell_cmd" & CReset & "       Execute system shell command directly (e.g. " & CGreen & "!git status" & CReset & ")"
  echo "  " & CMagenta & "_, __, ___, _N" & CReset & "   Access last, 2nd-last, 3rd-last, or Out[N] evaluation result"
  echo "  " & CMagenta & ":whos  / %whos" & CReset & "   Display formatted table of all variables, types, and values"
  echo "  " & CMagenta & ":procs / %procs" & CReset & "  List all user-defined procedures and signatures"
  echo "  " & CMagenta & ":types / %types" & CReset & "  List all user-defined types (enums, objects, aliases)"
  echo "  " & CMagenta & ":modules / %modules" & CReset & "  List loaded modules, their aliases and export counts"
  echo "  " & CMagenta & "?mod  /  ?mod.sym" & CReset & "   Inspect an imported module (file, exports) or one of its members"
  echo "  " & CMagenta & ":complete <line>" & CReset & "   Print the Tab completions of a line (quote it to keep trailing spaces)"
  echo "  " & CMagenta & ":type <expr>" & CReset & "     Show the static type of an expression without running it"
  echo "  " & CMagenta & ":time <stmt>" & CReset & "     Measure execution time of a statement or expression"
  echo "  " & CMagenta & ":timeit <expr>" & CReset & "   Benchmark an expression with automatic loop scaling"
  echo "  " & CMagenta & ":hist [n]" & CReset & "        Show recent command history"
  echo "  " & CMagenta & ":save <file>" & CReset & "     Save session input history to a .nash script"
  echo "  " & CMagenta & ":load <file>" & CReset & "     Execute a .nash script inside the current REPL session"
  echo "  " & CMagenta & ":edit [file]" & CReset & "     Open $EDITOR to write multi-line code and run on save"
  echo "  " & CMagenta & ":cd / :pwd / :ls" & CReset & " Navigate and inspect the working directory"
  echo "  " & CMagenta & ":reset" & CReset & "           Reset all variables, types, and state"
  echo "  " & CMagenta & ":q / :quit" & CReset & "       Exit the REPL"

proc isPlainIdent(s: string): bool =
  if s.len == 0 or s[0] in {'0'..'9'}: return false
  for c in s:
    if c notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}: return false
  true

proc typeKindTag(t: NType): string =
  if t.isNil: return ""
  case t.kind
  of tkEnum: " (enum)"
  of tkObject: " (object)"
  else: ""

proc printMemberLine(label: string, items: seq[string]) =
  if items.len == 0: return
  var xs = items
  xs.sort()
  echo "  " & CCyan & alignLeft(label, 14) & CReset & xs.join(", ")

# The aliases under which the current module sees `m` (qualified access), sorted.
proc moduleAliasNames(tc: TypeChecker, m: ModuleInfo): seq[string] =
  if tc.curModule.isNil: return @[]
  for alias, mods in tc.curModule.moduleAliases:
    for x in mods:
      if x == m and alias notin result: result.add(alias)
  result.sort()

# Import filters of the current module for `m`, e.g. "from: a, b", "qualified only", "except: x".
proc moduleBindingNotes(tc: TypeChecker, m: ModuleInfo): string =
  var notes: seq[string]
  if m.isNative: notes.add("native")
  if not tc.curModule.isNil:
    for b in tc.curModule.activeImports:
      if b.modInfo != m: continue
      if b.isNilImport: notes.add("qualified only")
      elif b.allowed.len > 0: notes.add("from: " & b.allowed.join(", "))
      elif b.excluded.len > 0: notes.add("except: " & b.excluded.join(", "))
  if m.hasStarExports: notes.add("strict (*)")
  if m.reexports.len > 0: notes.add("re-exports " & $m.reexports.len)
  notes.join("; ")

proc printModulesTable(tc: TypeChecker) =
  type ModRow = tuple[name, alias, count, notes, path: string]
  var rows: seq[ModRow]
  var seenNative: seq[string]
  proc rowOf(m: ModuleInfo, key: string): ModRow =
    let aliases = moduleAliasNames(tc, m)
    let notes = moduleBindingNotes(tc, m)
    let shown = if aliases.len > 0: aliases.join(", ") else: "-"
    let noteText = if aliases.len > 0: notes
                   elif notes.len > 0: "indirect; " & notes
                   else: "indirect"
    let modName = if m.isNative: m.nativeName else: m.shortName
    let modPath = if m.isNative: "(built in)" elif m.absPath.len > 0: m.absPath else: key
    (modName, shown, $moduleMemberNames(@[m]).len, noteText, modPath)
  for key, m in tc.modules:
    if m.isNil or m == tc.curModule: continue
    if not m.isNative and not tc.curModule.isNil and m.absPath == tc.curModule.absPath: continue
    if m.isNative: seenNative.add(m.nativeName)
    rows.add(rowOf(m, key))
  # a native module that the current module binds is listed even when it is not a key of tc.modules
  if not tc.curModule.isNil:
    for _, mods in tc.curModule.moduleAliases:
      for m in mods:
        if m.isNil or not m.isNative or m.nativeName in seenNative: continue
        seenNative.add(m.nativeName)
        rows.add(rowOf(m, "native:" & m.nativeName))
  if rows.len == 0:
    echo CDim & "No modules loaded in this session." & CReset
  else:
    proc cmpRows(a, b: ModRow): int =
      result = cmp(a.path, b.path)
      if result == 0: result = cmp(a.name, b.name)
    rows.sort(cmpRows)
    var wName = 14
    var wAlias = 16
    var wNotes = 24
    for r in rows:
      wName = max(wName, r.name.len + 2)
      wAlias = max(wAlias, r.alias.len + 2)
      wNotes = max(wNotes, r.notes.len + 2)
    echo CBold & alignLeft("Module", wName) & alignLeft("Imported as", wAlias) & alignLeft("Exports", 9) &
         alignLeft("Notes", wNotes) & "Path" & CReset
    echo CDim & "-".repeat(wName + wAlias + 9 + wNotes + 4) & CReset
    for r in rows:
      echo CBold & alignLeft(r.name, wName) & CReset & CMagenta & alignLeft(r.alias, wAlias) & CReset &
           alignLeft(r.count, 9) & CDim & alignLeft(r.notes, wNotes) & CReset & r.path
  if not tc.curModule.isNil and tc.curModule.reexports.len > 0:
    var names: seq[string]
    for rx in tc.curModule.reexports:
      if not rx.modInfo.isNil: names.add(rx.modInfo.shortName)
    echo CDim & "This session re-exports: " & names.join(", ") & CReset

proc printTypeInfo(name: string, t: NType) =
  echo CBold & CCyan & "Type:" & CReset & "       " & CBold & CCyan & name & CReset
  case t.kind
  of tkEnum:
    echo CBold & CCyan & "Kind:" & CReset & "       enum"
    echo CBold & CCyan & "Members:" & CReset & "    " & t.enumMembers.join(", ")
  of tkObject:
    echo CBold & CCyan & "Kind:" & CReset & "       object"
    echo CBold & CCyan & "Fields:" & CReset
    for fd in t.objFields:
      if fd.isPrivate: continue
      echo "  " & CCyan & fd.name & CReset & ": " & $fd.typ
  else:
    echo CBold & CCyan & "Definition:" & CReset & " " & $t

# ---- user procs in `?name`, `?alias.name` and `:procs` (rev 71): parameter names, `var`, defaults and the doc string ----
# NOTE(design): `$` of a proc type (04) stays `proc(string, int): string` (error messages, sigKey); only these helpers print names.
proc typeNodeSrc(tn: TypeNode): string =
  if tn.isNil: return "?"
  case tn.kind
  of tnNamed:
    result = (if tn.tnModule.len > 0: tn.tnModule & "." else: "") & tn.tnName
    if tn.tnArgs.len > 0:
      var a: seq[string]
      for x in tn.tnArgs: a.add(typeNodeSrc(x))
      result.add("[" & a.join(", ") & "]")
  of tnSeq:
    result = "seq[" & typeNodeSrc(tn.tnSeqElem) & "]"
  of tnTable:
    result = "Table[" & typeNodeSrc(tn.tnTabKey) & ", " & typeNodeSrc(tn.tnTabVal) & "]"
  of tnTuple:
    var a: seq[string]
    for f in tn.tnTupFields: a.add((if f.name.len > 0: f.name & ": " else: "") & typeNodeSrc(f.typ))
    result = "tuple[" & a.join(", ") & "]"
  of tnProc:
    var a: seq[string]
    for f in tn.tnProcParams: a.add((if f.isVar: "var " else: "") & typeNodeSrc(f.typ))
    result = "proc(" & a.join(", ") & ")"
    if not tn.tnProcRet.isNil and not (tn.tnProcRet.kind == tnNamed and tn.tnProcRet.tnName == "void"):
      result.add(": " & typeNodeSrc(tn.tnProcRet))
  of tnEnum: result = "enum"
  of tnObject: result = "object"
  if tn.isRef: result = "ref " & result

proc procDeclName(name: string): string =
  if isPlainIdent(name): name else: "`" & name & "`"

# `proc add2(a: int, b: int = 1): int` (iterator / func likewise); a void result is not printed.
proc procSigStr(name: string, t: NType): string =
  let kw = if t.procIsIter: "iterator" elif t.procIsPure: "func" else: "proc"
  var ps: seq[string]
  for p in t.procParams:
    var s = (if p.name.len > 0: p.name & ": " else: "") & (if p.isVar: "var " else: "") & $p.typ
    if p.hasDefault:
      var ds = p.defaultSrc
      if ds.len == 0 and not p.defaultExpr.isNil: ds = exprToSrc(p.defaultExpr)
      if ds.len == 0: ds = "..."
      s.add(" = " & ds)
    ps.add(s)
  result = kw & " " & procDeclName(name) & "(" & ps.join(", ") & ")"
  if not t.procRet.isNil and t.procRet.kind != tkVoid: result.add(": " & $t.procRet)

# `proc name[T: A | B](x: T, n: int = 0): T` of a generic template (still the parsed declaration).
proc genericProcSigStr(name: string, s: Stmt): string =
  let kw = if s.procIsIter: "iterator" elif s.procIsFunc: "func" elif s.procIsConv: "converter" else: "proc"
  var gs: seq[string]
  for i, g in s.procGenericNames:
    var c = g
    if i < s.procGenericConstraints.len and s.procGenericConstraints[i].len > 0:
      c.add(": " & s.procGenericConstraints[i].join(" | "))
    gs.add(c)
  var ps: seq[string]
  for p in s.procParams:
    var x = p.name & ": " & (if p.isVar: "var " else: "") & typeNodeSrc(p.typ)
    if not p.defaultExpr.isNil:
      var ds = p.defaultSrc
      if ds.len == 0: ds = exprToSrc(p.defaultExpr)
      if ds.len == 0: ds = "..."
      x.add(" = " & ds)
    ps.add(x)
  result = kw & " " & procDeclName(name) & "[" & gs.join(", ") & "](" & ps.join(", ") & ")"
  if not s.procRet.isNil and not (s.procRet.kind == tnNamed and s.procRet.tnName == "void"):
    result.add(": " & typeNodeSrc(s.procRet))

# `template name(a: untyped, n: int = 0): untyped {.dirty.}` of a template declaration (the parsed header; the body is not shown).
proc templateSigStr(name: string, s: Stmt): string =
  var ps: seq[string]
  for p in s.procParams:
    var x = p.name & ": " & (if p.isVar: "var " else: "") & typeNodeSrc(p.typ)
    if not p.defaultExpr.isNil:
      var ds = p.defaultSrc
      if ds.len == 0: ds = exprToSrc(p.defaultExpr)
      if ds.len == 0: ds = "..."
      x.add(" = " & ds)
    ps.add(x)
  result = "template " & procDeclName(name) & (if s.procTmplGenerics.len > 0: tmplGenericsText(s.procTmplGenerics, s.procTmplConstraints) else: "") &
           "(" & ps.join(", ") & ")"
  if not s.procRet.isNil and not (s.procRet.kind == tnNamed and s.procRet.tnName == "void"):
    result.add(": " & typeNodeSrc(s.procRet))
  if s.procPragmas.len > 0:
    result.add(" {." & s.procPragmas.join(", ") & ".}")

proc colorSig(tc: TypeChecker, sig: string): string =
  result = sig
  try: result = highlightNashLine(sig, tc)
  except CatchableError: discard

proc procSigColored(tc: TypeChecker, name: string, t: NType): string =
  colorSig(tc, procSigStr(name, t))

proc docFirstLine(doc: string): string =
  let nl = doc.find('\n')
  if nl < 0: doc else: doc[0 ..< nl]

proc printDocstring(doc: string) =
  if doc.len == 0: return
  let lines = doc.split('\n')
  echo CBold & CCyan & "Docstring:" & CReset & "  " & lines[0]
  for i in 1 ..< lines.len: echo " ".repeat(12) & lines[i]

proc printProcSigDoc(tc: TypeChecker, name: string, t: NType) =
  echo CBold & CCyan & "Signature:" & CReset & "  " & procSigColored(tc, name, t)
  printDocstring(t.procDoc)

# Every overload of `name` that the checker offers (`info` first), one `Signature:` (+ `Docstring:`) block each.
proc printUserProcOverloads(tc: TypeChecker, name: string, info: SymInfo) =
  var cands = @[info]
  cands.add(tc.collectProcCandidates(name))
  var seen: seq[string]
  for c in cands:
    if c.typ.isNil or c.typ.kind != tkProc: continue
    let k = sigKey(c.typ)
    if k in seen: continue
    seen.add(k)
    printProcSigDoc(tc, name, c.typ)

proc printGenericTemplates(tc: TypeChecker, name: string, tmpls: seq[Stmt]) =
  for s in tmpls:
    if s.isNil or s.kind != skProc: continue
    echo CBold & CCyan & "Signature:" & CReset & "  " & colorSig(tc, genericProcSigStr(name, s))
    printDocstring(s.procDoc)

# One `Signature:` (+ `Docstring:`) block per template of the overload set.
proc printTemplates(tc: TypeChecker, name: string, tmpls: seq[Stmt]) =
  for s in tmpls:
    if s.isNil or s.kind != skProc: continue
    echo CBold & CCyan & "Signature:" & CReset & "  " & colorSig(tc, templateSigStr(name, s))
    printDocstring(s.procDoc)

# `?alias`: file, import filters and the exported names of a module, grouped.
proc inspectModule(tc: TypeChecker, alias: string, mods: seq[ModuleInfo]) =
  for m in mods:
    if m.isNil: continue
    let dispName = if m.isNative: m.nativeName else: m.shortName
    echo CBold & CCyan & "Module:" & CReset & "     " & CUnder & CBold & CCyan & alias & CReset &
         (if dispName != alias: CDim & "  (" & dispName & ")" & CReset else: "")
    echo CBold & CCyan & "File:" & CReset & "       " & (if m.isNative: "(built in, native module)" else: m.absPath)
    let notes = moduleBindingNotes(tc, m)
    if notes.len > 0:
      echo CBold & CCyan & "Import:" & CReset & "     " & notes
    echo CBold & CCyan & "Exports:" & CReset & "    " & $moduleMemberNames(@[m]).len & " name(s)"
    var procs, vars, enumVals, types, genTypes, genProcs, tmpls, reex: seq[string]
    let ex = exportScope(m)
    if not ex.isNil:
      for name, info in ex.syms:
        if isCompilerGenName(name) or (info.isEnumConst and $info.typ in ["Month", "WeekDay"]): continue
        if info.isEnumConst: enumVals.add(name)
        elif info.typ.kind == tkProc: procs.add(name)
        else: vars.add(name & (if info.mutable: " (var)" else: " (let)"))
      for name, _ in ex.overloads:
        if name notin procs and not isCompilerGenName(name): procs.add(name)
    for name, t in m.types: types.add(name & typeKindTag(t))
    for name, _ in m.genericTypes: genTypes.add(name)
    for name, _ in m.genericProcs: genProcs.add(name)
    tmpls = moduleTemplateNames(m)
    for rx in m.reexports:
      if not rx.modInfo.isNil: reex.add(rx.modInfo.shortName)
    if m.isNative:
      for n in nativeMembers(m.nativeName):
        if n notin procs: procs.add(n)
      for tn in nativeTypeNames(m.nativeName):
        let nt = nativeTypeValue(tn)
        if not nt.isNil and nt.kind == tkEnum:
          for c in nt.enumMembers:
            if c notin enumVals: enumVals.add(c)
    printMemberLine("procs", procs)
    printMemberLine("variables", vars)
    printMemberLine("enum values", enumVals)
    printMemberLine("types", types)
    printMemberLine("generic types", genTypes)
    printMemberLine("generic procs", genProcs)
    printMemberLine("templates", tmpls)
    printMemberLine("re-exports", reex)

# `?alias.member`: true when something was printed.
proc inspectModuleMember(tc: TypeChecker, vm: VM, alias, member: string, mods: seq[ModuleInfo]): bool =
  let qn = alias & "." & member
  let cands = collectModuleProcCandidates(mods, member)
  if cands.len > 0:
    result = true
    echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & qn & CReset
    for c in cands:
      printProcSigDoc(tc, member, c.typ)
  else:
    let (ok, info) = tc.lookupQualifiedSym(mods, member)
    if ok:
      result = true
      if info.isEnumConst:
        echo CBold & CCyan & "Enum Value:" & CReset & " " & CMagenta & qn & CReset &
             " (ord = " & $info.slot & ", type = " & $info.typ & ")"
      elif info.typ.kind == tkProc:
        echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & qn & CReset
        printProcSigDoc(tc, member, info.typ)
      else:
        let vStr = if info.slot < vm.globals.len: valToColorStr(vm.globals[info.slot], true) else: "<uninit>"
        echo CBold & CCyan & "Variable:" & CReset & "   " &
             (if info.mutable: "var " else: "let ") & CBold & qn & CReset
        echo CBold & CCyan & "Type:" & CReset & "       " & CCyan & $info.typ & CReset
        echo CBold & CCyan & "Value:" & CReset & "      " & vStr
  if nativeModuleOwns(mods, member):
    for doc in BuiltinDocs:
      if doc.name == member:
        result = true
        echo CBold & CCyan & "Built-in:" & CReset & "   " & CBold & CYellow & qn & CReset &
             "  " & CDim & "[" & doc.category & "]" & CReset
        echo CBold & CCyan & "Signature:" & CReset & "  " & highlightNashLine(doc.sig, tc)
        echo CBold & CCyan & "Docstring:" & CReset & "  " & doc.desc
        break
  let (tok, t) = lookupModuleType(mods, member)
  if tok and not t.isNil:
    result = true
    printTypeInfo(qn, t)
  if not lookupModuleGenericType(mods, member).isNil:
    result = true
    echo CBold & CCyan & "Generic type:" & CReset & " " & qn
  let gps = collectModuleGenericProcs(mods, member)
  if gps.len > 0:
    result = true
    echo CBold & CCyan & "Generic proc:" & CReset & " " & qn & CDim & "  (" & $gps.len & " template(s))" & CReset
    printGenericTemplates(tc, member, gps)
  var tms: seq[Stmt]
  for m in mods:
    if not m.isNil and not m.isNative and member in m.templates: tms.add(m.templates[member])
  if tms.len > 0:
    result = true
    echo CBold & CCyan & "Template:" & CReset & "   " & CBold & CYellow & qn & CReset
    printTemplates(tc, member, tms)

# Section 20: `?` still describes a native name that is not imported, and says which import makes it usable.
proc printNeedsImport(owner: string) =
  echo CBold & CCyan & "Module:" & CReset & "     " & owner & CDim & " (not imported: add 'import " & owner & "')" & CReset

proc inspectSymbol(tc: TypeChecker, vm: VM, rawTarget: string) =
  let name = rawTarget.strip()
  if name.len == 0:
    printReplHelp()
    return

  var foundAny = false

  # `?alias` / `?alias.member` of an imported module
  if isPlainIdent(name):
    let mods = tc.lookupModuleAlias(name)
    if mods.len > 0:
      inspectModule(tc, name, mods)
      foundAny = true
  else:
    let dot = name.find('.')
    if dot > 0 and isPlainIdent(name[0 ..< dot]) and isPlainIdent(name[dot + 1 .. ^1]):
      let mods = tc.lookupModuleAlias(name[0 ..< dot])
      if mods.len > 0:
        if not inspectModuleMember(tc, vm, name[0 ..< dot], name[dot + 1 .. ^1], mods):
          stderr.writeLine(CRed & "Module '" & name[0 ..< dot] & "' does not export '" & name[dot + 1 .. ^1] & "'." & CReset)
        return

  for doc in BuiltinDocs:
    if doc.name == name:
      foundAny = true
      echo CBold & CCyan & "Built-in:" & CReset & "   " & CBold & CYellow & doc.name & CReset &
           "  " & CDim & "[" & doc.category & "]" & CReset
      echo CBold & CCyan & "Signature:" & CReset & "  " & highlightNashLine(doc.sig, tc)
      echo CBold & CCyan & "Docstring:" & CReset & "  " & doc.desc
      if not nativeNameShown(tc, name): printNeedsImport(nativeModuleOf(name))
      break

  if name in tc.types:
    foundAny = true
    let t = tc.types[name]
    echo CBold & CCyan & "Type:" & CReset & "       " & CBold & CCyan & name & CReset
    case t.kind
    of tkEnum:
      echo CBold & CCyan & "Kind:" & CReset & "       enum"
      echo CBold & CCyan & "Members:" & CReset & "    " & t.enumMembers.join(", ")
    of tkObject:
      echo CBold & CCyan & "Kind:" & CReset & "       object" &
           (if t.discName.len > 0: " (variant on '" & t.discName & ": " & $t.discType & "')" else: "")
      echo CBold & CCyan & "Fields:" & CReset
      for fd in t.objFields:
        let cond = if fd.discField.len > 0:
                     (if fd.isElse: " [when else]" else: " [when " & fd.discTags.join("|") & "]")
                   else: ""
        echo "  " & CCyan & fd.name & CReset & ": " & $fd.typ & CDim & cond & CReset
    else:
      echo CBold & CCyan & "Definition:" & CReset & " " & $t
    if not nativeTypeShown(tc, name, t): printNeedsImport(nativeTypeOwner(name))

  if name in tc.genericProcs:
    foundAny = true
    echo CBold & CCyan & "Generic proc:" & CReset & " " & CBold & CYellow & name & CReset &
         CDim & "  (" & $tc.genericProcs[name].len & " template(s))" & CReset
    printGenericTemplates(tc, name, tc.genericProcs[name])

  if not tc.curModule.isNil:
    let tmplsHere = visibleTemplates(tc, name)
    if tmplsHere.len > 0:
      foundAny = true
      echo CBold & CCyan & "Template:" & CReset & "   " & CBold & CYellow & name & CReset
      printTemplates(tc, name, tmplsHere)

  if name in tc.globalScope.syms:
    foundAny = true
    let info = tc.globalScope.syms[name]
    if info.isEnumConst:
      echo CBold & CCyan & "Enum Value:" & CReset & " " & CMagenta & name & CReset &
           " (ord = " & $info.slot & ", type = " & $info.typ & ")"
      if not nativeConstShown(tc, name, info): printNeedsImport("times")
    elif info.typ.kind == tkProc:
      echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & name & CReset
      printUserProcOverloads(tc, name, info)
    else:
      let vStr = if info.slot < vm.globals.len: valToColorStr(vm.globals[info.slot], true) else: "<uninit>"
      echo CBold & CCyan & "Variable:" & CReset & "   " &
           (if info.mutable: "var " else: "let ") & CBold & name & CReset
      echo CBold & CCyan & "Type:" & CReset & "       " & CCyan & $info.typ & CReset
      echo CBold & CCyan & "Value:" & CReset & "      " & vStr

  # A proc, generic proc or variable that this module sees only through an import (`import m`,
  # `from m import x`) is not in globalScope.syms; describe it like a local one.
  if name notin tc.globalScope.syms and not tc.curModule.isNil:
    var impMods: seq[ModuleInfo]
    for b in tc.curModule.activeImports:
      if b.modInfo.isNil or b.modInfo.isNative or b.isNilImport: continue
      if importAllows(b, name) and b.modInfo notin impMods: impMods.add(b.modInfo)
    let impProcs = tc.collectProcCandidates(name)
    if impProcs.len > 0:
      foundAny = true
      echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & name & CReset
      printUserProcOverloads(tc, name, impProcs[0])
    let impGen = collectModuleGenericProcs(impMods, name)
    if impGen.len > 0:
      foundAny = true
      echo CBold & CCyan & "Generic proc:" & CReset & " " & CBold & CYellow & name & CReset &
           CDim & "  (" & $impGen.len & " template(s))" & CReset
      printGenericTemplates(tc, name, impGen)
    if impProcs.len == 0 and impGen.len == 0:
      let (okSym, sinfo) = lookupSym(tc.scope, name)
      if okSym and not sinfo.typ.isNil and not sinfo.isEnumConst and sinfo.typ.kind != tkProc:
        foundAny = true
        let vStr = if sinfo.slot < vm.globals.len: valToColorStr(vm.globals[sinfo.slot], true) else: "<uninit>"
        echo CBold & CCyan & "Variable:" & CReset & "   " &
             (if sinfo.mutable: "var " else: "let ") & CBold & name & CReset
        echo CBold & CCyan & "Type:" & CReset & "       " & CCyan & $sinfo.typ & CReset
        echo CBold & CCyan & "Value:" & CReset & "      " & vStr

  if not foundAny:
    let snap = tc.snapshot()
    try:
      let stmts = parseProgram(name, "<repl>")
      if stmts.len == 1 and stmts[0].kind == skExpr:
        let t = tc.checkExpr(stmts[0].exprStmt)
        echo CBold & CCyan & "Expression:" & CReset & " " & highlightNashLine(name, tc)
        echo CBold & CCyan & "Type:" & CReset & "       " & CCyan & $t & CReset
        let methods = methodsForType(t)
        if methods.len > 0:
          echo CBold & CCyan & "Methods:" & CReset & "    " & methods.join(", ")
        foundAny = true
    except CatchableError:
      discard
    tc.restore(snap)

  if not foundAny:
    stderr.writeLine(CRed & "No symbol, type, or built-in found matching '" & name & "'." & CReset)

proc printWhosTable(tc: TypeChecker, vm: VM) =
  var rows: seq[tuple[name, kind, typ, val: string]]
  for name, info in tc.globalScope.syms:
    if info.isEnumConst or isCompilerGenName(name): continue
    if name in ["_", "__", "___"] or (name.len >= 2 and name[0] == '_' and name[1] in {'0'..'9'}):
      continue
    let kStr = if info.typ.kind == tkProc: "proc" elif info.mutable: "var" else: "let"
    let tStr = $info.typ
    var vStr = if info.slot < vm.globals.len: valToStr(vm.globals[info.slot], true) else: "<uninit>"
    if vStr.len > 48: vStr = vStr[0 ..< 45] & "..."
    rows.add((name, kStr, tStr, vStr))
  if rows.len == 0:
    echo CDim & "No user variables defined in session." & CReset
    return
  rows.sort(proc(a, b: tuple[name, kind, typ, val: string]): int = cmp(a.name, b.name))
  echo CBold & alignLeft("Variable", 18) & alignLeft("Kind", 7) & alignLeft("Type", 24) & "Value" & CReset
  echo CDim & "-".repeat(76) & CReset
  for r in rows:
    echo CBold & alignLeft(r.name, 18) & CReset &
         CMagenta & alignLeft(r.kind, 7) & CReset &
         CCyan & alignLeft(r.typ, 24) & CReset &
         r.val

proc formatDurationNs(ns: int64): string =
  if ns < 1_000:
    return $ns & " ns"
  elif ns < 1_000_000:
    return formatFloat(float(ns) / 1_000.0, ffDecimal, 2) & " us"
  elif ns < 1_000_000_000:
    return formatFloat(float(ns) / 1_000_000.0, ffDecimal, 2) & " ms"
  else:
    return formatFloat(float(ns) / 1_000_000_000.0, ffDecimal, 3) & " s"

proc evalReplInput(tc: TypeChecker, vm: VM, src: string, cellNum: int, isTty: bool): bool =
  let snap = tc.snapshot()
  var stmts: seq[Stmt]
  try:
    stmts = parseProgram(src, "<repl>")
    for st in stmts:
      tc.checkStmt(st)
  except CatchableError as ex:
    tc.restore(snap)
    reportError(ex)
    return false

  vm.syncWithTypeChecker(tc)
  try:
    for st in stmts:
      if st.kind == skExpr:
        let v = vm.callUfcsOrExpr(0, nil, st.exprStmt)
        let silentShell = st.exprStmt.kind == ekShell and st.exprStmt.shMode == smExitCode
        let nilOfRef = v.kind == vkVoid and not st.exprStmt.typ.isNil and
                       (st.exprStmt.typ.isRef or st.exprStmt.typ.kind == tkNil)
        if (v.kind != vkVoid or nilOfRef) and not silentShell:
          let exprType = st.exprStmt.typ
          if not exprType.isNil and exprType.kind != tkVoid:
            if "__" in tc.globalScope.syms:
              let s2 = tc.globalScope.syms["__"]
              if s2.slot < vm.globals.len:
                setReplVar(tc, vm, "___", s2.typ, vm.globals[s2.slot])
            if "_" in tc.globalScope.syms:
              let s1 = tc.globalScope.syms["_"]
              if s1.slot < vm.globals.len:
                setReplVar(tc, vm, "__", s1.typ, vm.globals[s1.slot])
            setReplVar(tc, vm, "_", exprType, v)
            setReplVar(tc, vm, "_" & $cellNum, exprType, v)

          if isTty:
            let outTag = CBold & CRed & "Out[" & $cellNum & "]: " & CReset
            let valFormatted = valToColorStr(v, true)
            let typeBadge = CDim & "  # : " & $exprType & CReset
            if '\n' in valFormatted:
              echo outTag & typeBadge & "\n" & valFormatted
            else:
              echo outTag & valFormatted & typeBadge
          else:
            echo valToStr(v, true)
      else:
        let sig = vm.execStmt(0, nil, st)
        if sig.kind != sigNone: break
    return true
  except CatchableError as ex:
    vm.frames.setLen(0)
    vm.sp = 0
    reportError(ex)
    return false

proc runTimeCommand(tc: TypeChecker, vm: VM, code: string, cellNum: int, isTty: bool) =
  let t0 = getMonoTime()
  let ok = evalReplInput(tc, vm, code, cellNum, isTty)
  let elapsedNs = inNanoseconds(getMonoTime() - t0)
  if ok:
    echo CDim & "Wall time: " & CBold & CGreen & formatDurationNs(elapsedNs) & CReset

proc runTimeitCommand(tc: TypeChecker, vm: VM, code: string) =
  let snap = tc.snapshot()
  var stmts: seq[Stmt]
  try:
    stmts = parseProgram(code, "<timeit>")
    for st in stmts: tc.checkStmt(st)
  except CatchableError as ex:
    tc.restore(snap)
    reportError(ex)
    return
  vm.syncWithTypeChecker(tc)
  try:
    let c0 = getMonoTime()
    vm.execTop(stmts)
    let firstNs = max(1'i64, inNanoseconds(getMonoTime() - c0))
    let targetNs = 200_000_000'i64
    let loops = clamp(int(targetNs div firstNs), 1, 1_000_000)
    let rounds = 5
    var bestNs = high(int64)
    var totalNs = 0'i64
    for r in 1 .. rounds:
      let r0 = getMonoTime()
      for i in 1 .. loops:
        vm.execTop(stmts)
      let dt = inNanoseconds(getMonoTime() - r0)
      let perLoop = dt div loops
      if perLoop < bestNs: bestNs = perLoop
      totalNs += perLoop
    let avgNs = totalNs div rounds
    echo CBold & CGreen & formatDurationNs(bestNs) & CReset & " best (" &
         formatDurationNs(avgNs) & " mean) per loop (" & $rounds & " rounds, " & $loops & " loops each)"
  except CatchableError as ex:
    vm.frames.setLen(0)
    vm.sp = 0
    reportError(ex)

proc replTypeOf(tc: TypeChecker, exprSrc: string) =
  let snap = tc.snapshot()
  try:
    let stmts = parseProgram(exprSrc, "<repl>")
    if stmts.len == 1 and stmts[0].kind == skExpr:
      let t = tc.checkExpr(stmts[0].exprStmt)
      if stdout.isatty():
        echo CBold & CCyan & $t & CReset
      else:
        echo $t
    else:
      stderr.writeLine(":type expects a single expression")
  except CatchableError as ex:
    reportError(ex)
  finally:
    tc.restore(snap)

