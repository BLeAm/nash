const hostInfo = block:
  "[" & hostOS & ":" & hostCPU & "]"
const ccInfo = block:
  when defined(gcc):
    # -dumpfullversion จะได้เลขเต็มเช่น "13.3.0" (ถ้าใช้ -dumpversion ในบาง distro จะได้แค่เลขหน้าเช่น "13")
    let ver = staticExec("gcc -dumpfullversion").strip()
    "GCC " & ver
  elif defined(clang):
    # ดึงบรรทัดแรกแล้วตัดเอาเฉพาะส่วนเวอร์ชัน หรือใช้ -dumpversion
    let ver = staticExec("clang -dumpversion").strip()
    "Clang " & ver
  elif defined(vcc):
    # cl.exe จะพิมพ์เวอร์ชันออกทาง stderr เสมอ (2>&1)
    let raw = staticExec("cl 2>&1").splitLines()[0].strip()
    raw
  elif defined(tcc):
    staticExec("tcc -v").strip()
  else:
    "unknown-cc"
const compiledAt  = block:
  var
      cDate = staticExec("date +%d-%b-%Y").strip
      cTime = staticExec("date +%H:%M:%S~").strip
      res = "(Compiled at: " & cDate & " " & cTime & ")"
  res
proc replLoop(tcIn: TypeChecker, vmIn: VM) =
  var tc = tcIn
  var vm = vmIn
  let tty = stdin.isatty()
  let ed = LineEditor(
    history: @[],
    historyFile: (try: getHomeDir() / ".nash_history" except CatchableError: "")
  )
  var sessionInputs: seq[string] = @[]
  var cellNum = 1

  if tty:
    ed.loadHistory()
    echo CBold & CYellow & "Nash " & NashVersion & CReset &
         " -- A scripting interpreter that shamelessly tries to mimic Nim for the language and IPython for the REPL/interactive-shell. " & compiledAt & " " & hostInfo & " " & ccInfo
    echo CDim & "Type " & CReset & CMagenta & ":full_help" & CReset & CDim & " for interactive manual, " &
         CReset & CMagenta & "obj?" & CReset & CDim & " for introspection, " &
         CReset & CFgOrange & "!cmd {var}" & CReset & CDim & " for shell, " &
         CReset & CGreen & "Tab" & CReset & CDim & " for completion." & CReset
    echo ""

  var eof = false
  while not eof:
    let inPrefixVis = "In [" & $cellNum & "]: "
    let inPrefixStyled = CBold & CGreen & "In [" & CYellow & $cellNum & CGreen & "]: " & CReset
    let contPad = max(0, inPrefixVis.len - 5)
    let contPrefixVis = " ".repeat(contPad) & "...: "
    let contPrefixStyled = CDim & CGreen & contPrefixVis & CReset

    var codeBlock = ""
    let outcome = readInteractiveBlock(ed, inPrefixVis, inPrefixStyled, contPrefixVis, contPrefixStyled, tc, codeBlock)
    if outcome == roEof:
      break
    if outcome == roInterrupt or codeBlock.strip().len == 0:
      continue

    let trimmed = codeBlock.strip()

    if trimmed in [":full_help", "%full_help"]:
      ed.addHistory(codeBlock)
      displayWithPager("Nash Full User Manual", getFullHelpManual())
      continue

    if (trimmed.startsWith("?") and trimmed.len > 1 and '\n' notin trimmed) or
       (trimmed.endsWith("?") and not trimmed.endsWith("\"?") and not trimmed.startsWith(":") and '\n' notin trimmed):
      ed.addHistory(codeBlock)
      let target = if trimmed.startsWith("?"): trimmed[1 .. ^1] else: trimmed[0 ..< trimmed.len - 1]
      inspectSymbol(tc, vm, target)
      continue

    if (trimmed.startsWith(":") or trimmed.startsWith("%")) and '\n' notin trimmed:
      ed.addHistory(codeBlock)
      let parts = trimmed.splitWhitespace()
      let rawCmd = parts[0]
      let normCmd = ":" & rawCmd[1 .. ^1]
      let restArg = trimmed[rawCmd.len .. ^1].strip()

      case normCmd
      of ":q", ":quit", ":exit":
        return
      of ":full_help":
        displayWithPager("Nash Full User Manual", getFullHelpManual())
      of ":help", ":h", ":?":
        if restArg.len > 0: inspectSymbol(tc, vm, restArg)
        else: printReplHelp()
      of ":clear", ":cls":
        stdout.write("\x1b[2J\x1b[H")
        stdout.flushFile()
      of ":reset":
        tc = newTypeChecker()
        vm = newVM(tc, vm.scriptArgs)
        procRegistry.clear()
        echo "State cleared."
      of ":vars":
        for name, info in tc.globalScope.syms:
          if info.isEnumConst: continue
          let vStr = if info.slot < vm.globals.len:
                       (if tty: valToColorStr(vm.globals[info.slot], true) else: valToStr(vm.globals[info.slot], true))
                     else: "<uninit>"
          echo "  ", (if info.mutable: "var " else: "let "), name, ": ", $info.typ, " = ", vStr
      of ":modules":
        printModulesTable(tc)
      of ":complete":
        if restArg.len == 0: stderr.writeLine("usage: :complete <line>   (quote the line to keep trailing spaces)")
        else:
          var cline = restArg
          if cline.len >= 2 and cline[0] == '"' and cline[^1] == '"': cline = cline[1 ..< cline.len - 1]
          let (rs, ms) = getCompletions(cline, cline.len, tc)
          echo "completions (replace from col " & $rs & "):"
          if ms.len == 0: echo "  (none)"
          for cm in ms: echo "  " & cm
      of ":whos":
        printWhosTable(tc, vm)
      of ":types":
        for name, t in tc.types:
          if name notin ["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "HtmlNode", "Rune", "DateTime", "Duration",
                         "TimeInterval", "Timezone", "Month", "WeekDay", "FileStream",
                         "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint", "float32", "float64"]:
            echo "  type ", CCyan & name & CReset, " = ", $t
      of ":procs":
        for name, info in tc.globalScope.syms:
          if info.typ.kind == tkProc:
            let pdoc = docFirstLine(info.typ.procDoc)
            echo "  ", procSigColored(tc, name, info.typ), (if pdoc.len > 0: CDim & "   # " & pdoc & CReset else: "")
        for tn in visibleTemplateNames(tc):
          for ts in visibleTemplates(tc, tn):
            if ts.isNil or ts.kind != skProc: continue
            let tdoc = docFirstLine(ts.procDoc)
            echo "  ", colorSig(tc, templateSigStr(tn, ts)), (if tdoc.len > 0: CDim & "   # " & tdoc & CReset else: "")
      of ":pwd":
        echo getCurrentDir()
      of ":cd":
        let targetDir = if restArg.len == 0: getHomeDir() else: expandTilde(restArg)
        try:
          setCurrentDir(targetDir)
          echo getCurrentDir()
        except OSError as ex:
          reportError(ex)
      of ":ls":
        let targetDir = if restArg.len == 0: "." else: expandTilde(restArg)
        try:
          for kind, path in walkDir(targetDir):
            let name = extractFilename(path)
            if kind in {pcDir, pcLinkToDir}:
              echo CBold & CBlue & name & "/" & CReset
            else:
              echo name
        except OSError as ex:
          reportError(ex)
      of ":history", ":hist":
        var limit = 25
        if restArg.len > 0:
          try: limit = parseInt(restArg) except ValueError: discard
        let startIdx = max(0, ed.history.len - limit)
        for idx in startIdx ..< ed.history.len:
          echo "  " & CDim & align($(idx + 1), 4) & ": " & CReset & highlightNashLine(ed.history[idx], tc)
      of ":save":
        if restArg.len == 0:
          stderr.writeLine("usage: :save <filename.nash>")
        else:
          try:
            writeFile(restArg, sessionInputs.join("\n") & "\n")
            echo CGreen & "Saved " & $sessionInputs.len & " input cell(s) to " & restArg & CReset
          except IOError as ex:
            reportError(ex)
      of ":load":
        if restArg.len == 0:
          stderr.writeLine("usage: :load <file>")
        elif not fileExists(restArg):
          stderr.writeLine("File not found: " & restArg)
        else:
          let loadSnap = tc.snapshot()
          try:
            runInto(tc, vm, readFile(restArg), absolutePath(restArg))
          except NashCompileError as ex:
            tc.restore(loadSnap)   # the checker is ahead of the VM after a failed parse/check
            reportError(ex)
          except CatchableError as ex: reportError(ex)
      of ":edit":
        let tmpPath = if restArg.len > 0: restArg else: getTempDir() / "nash_repl_edit.nash"
        let editor = getEnv("EDITOR", if findExe("nano").len > 0: "nano" else: "vi")
        discard runShellExitCode(editor & " " & quoteShell(tmpPath))
        if fileExists(tmpPath):
          let code = readFile(tmpPath)
          if code.strip().len > 0:
            echo CDim & "--- Executing " & tmpPath & " ---" & CReset
            discard evalReplInput(tc, vm, code, cellNum, tty)
            inc cellNum
      of ":type":
        if restArg.len == 0: stderr.writeLine("usage: :type <expr>")
        else: replTypeOf(tc, restArg)
      of ":time":
        if restArg.len == 0: stderr.writeLine("usage: :time <stmt_or_expr>")
        else:
          runTimeCommand(tc, vm, restArg, cellNum, tty)
          inc cellNum
      of ":timeit":
        if restArg.len == 0: stderr.writeLine("usage: :timeit <expr>")
        else: runTimeitCommand(tc, vm, restArg)
      of ":ast":
        if restArg.len == 0: stderr.writeLine("usage: :ast <code_or_expr>")
        else:
          try:
            let stmts = parseProgram(restArg, "<ast>")
            for st in stmts:
              echo "  Stmt[line " & $st.line & "]: " & $st.kind
          except CatchableError as ex:
            reportError(ex)
      else:
        stderr.writeLine("Unknown command '" & rawCmd & "' (try :help or :full_help)")
      continue

    ed.addHistory(codeBlock)
    sessionInputs.add(codeBlock)
    let ok = evalReplInput(tc, vm, codeBlock, cellNum, tty)
    inc cellNum
    if tty: echo ""
