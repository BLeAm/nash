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
    moduleAliases: tc.curModule.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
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

proc inspectSymbol(tc: TypeChecker, vm: VM, rawTarget: string) =
  let name = rawTarget.strip()
  if name.len == 0:
    printReplHelp()
    return

  var foundAny = false

  for doc in BuiltinDocs:
    if doc.name == name:
      foundAny = true
      echo CBold & CCyan & "Built-in:" & CReset & "   " & CBold & CYellow & doc.name & CReset &
           "  " & CDim & "[" & doc.category & "]" & CReset
      echo CBold & CCyan & "Signature:" & CReset & "  " & highlightNashLine(doc.sig, tc)
      echo CBold & CCyan & "Docstring:" & CReset & "  " & doc.desc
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

  if name in tc.globalScope.syms:
    foundAny = true
    let info = tc.globalScope.syms[name]
    if info.isEnumConst:
      echo CBold & CCyan & "Enum Value:" & CReset & " " & CMagenta & name & CReset &
           " (ord = " & $info.slot & ", type = " & $info.typ & ")"
    elif info.typ.kind == tkProc:
      echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & name & CReset
      echo CBold & CCyan & "Signature:" & CReset & "  " & $info.typ
    else:
      let vStr = if info.slot < vm.globals.len: valToColorStr(vm.globals[info.slot], true) else: "<uninit>"
      echo CBold & CCyan & "Variable:" & CReset & "   " &
           (if info.mutable: "var " else: "let ") & CBold & name & CReset
      echo CBold & CCyan & "Type:" & CReset & "       " & CCyan & $info.typ & CReset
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
    if info.isEnumConst: continue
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

