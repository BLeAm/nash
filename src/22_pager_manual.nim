# ==============================================================================
# 8f. Interactive Pager & Comprehensive Full Manual (:full_help)
# ==============================================================================
proc displayWithPager(title, content: string) =
  if not stdout.isatty():
    echo content
    return

  let (termCols, termRows) = terminalSize()
  let pageSize = max(5, termRows - 2)
  let rawLines = content.splitLines()
  var top = 0

  enableRawMode()
  defer: disableRawMode()

  while true:
    stdout.write("\x1b[2J\x1b[H")
    let bot = min(top + pageSize, rawLines.len)
    for r in top ..< bot:
      stdout.write(rawLines[r] & "\r\n")

    let pct = int((float(bot) / float(max(1, rawLines.len))) * 100.0)
    let footer = CBold & CBgGray & CWhite & " [" & title & " | Lines " & $(top + 1) & "-" & $bot &
                 " of " & $rawLines.len & " (" & $pct & "%) | Up/Down/j/k, Space/b, q to exit] " & CReset
    stdout.write(footer)
    stdout.flushFile()

    let ev = readKeyEvent()
    case ev.kind
    of kkChar:
      if ev.text == "q" or ev.text == "Q": break
      elif ev.text == "j": top = min(max(0, rawLines.len - pageSize), top + 1)
      elif ev.text == "k": top = max(0, top - 1)
      elif ev.text == " ": top = min(max(0, rawLines.len - pageSize), top + pageSize)
      elif ev.text == "b": top = max(0, top - pageSize)
      elif ev.text == "g": top = 0
      elif ev.text == "G": top = max(0, rawLines.len - pageSize)
    of kkDown, kkEnter:
      top = min(max(0, rawLines.len - pageSize), top + 1)
    of kkUp:
      top = max(0, top - 1)
    of kkPageDown:
      top = min(max(0, rawLines.len - pageSize), top + pageSize)
    of kkPageUp:
      top = max(0, top - pageSize)
    of kkHome:
      top = 0
    of kkEnd:
      top = max(0, rawLines.len - pageSize)
    of kkEsc, kkCtrlC, kkCtrlD, kkEof:
      break
    else:
      discard

  stdout.write("\x1b[2J\x1b[H")
  stdout.flushFile()

proc getFullHelpManual(): string =
  result = CBold & CCyan & "==============================================================================\n" &
           "              NASH SCRIPTING LANGUAGE & INTERACTIVE SHELL MANUAL              \n" &
           "==============================================================================" & CReset & "\n\n" &
           CBold & CYellow & "1. OVERVIEW & PHILOSOPHY" & CReset & "\n" &
           "  Nash is a statically-typed, indentation-based scripting language inspired by\n" &
           "  Nim and modern interactive environments like IPython. It combines shell\n" &
           "  scripting ergonomics with compiled static type safety and high performance.\n\n" &
           CBold & CYellow & "2. SHELL EXECUTION SYNTAX" & CReset & "\n" &
           "  Nash supports first-class shell command integration with variable interpolation:\n\n" &
           "  " & CBold & "!cmd [args]" & CReset & "        Run command, stream output to terminal, return exit code.\n" &
           "                     Example: " & CGreen & "var code = !ls -la {dirName}" & CReset & "\n\n" &
           "  " & CBold & "var x = !cmd" & CReset & "      In expression context, captures stdout as string.\n" &
           "                     Example: " & CGreen & "var files = !find . -name \"*.nim\"" & CReset & "\n\n" &
           "  " & CBold & "var x = !?cmd" & CReset & "     Captures merged output (stdout+stderr) and exit code.\n" &
           "                     Returns: " & CCyan & "tuple[output: string, code: int]" & CReset & "\n\n" &
           "  " & CBold & "String Quotes:" & CReset & "     $\"cmd\" (exit code), $$\"cmd\" (stdout), $$?\"cmd\" (output+code).\n\n" &
           CBold & CYellow & "3. VARIABLE INTERPOLATION IN SHELL COMMANDS" & CReset & "\n" &
           "  Any expression inside {expr} is evaluated and substituted into the command:\n" &
           "    " & CGreen & "let filename = \"test.txt\"" & CReset & "\n" &
           "    " & CGreen & "!cat {filename} | wc -l" & CReset & "\n" &
           "    " & CGreen & "let files = !ls -l {getCurrentDir() / \"src\"}" & CReset & "\n\n" &
           CBold & CYellow & "4. INTERACTIVE REPL KEYBINDINGS & 2D MULTI-LINE EDITING" & CReset & "\n" &
           "  Nash features a full 2D cursor-addressable multi-line block editor:\n\n" &
           "  " & CBold & "Arrow Up/Down:" & CReset & "      Navigate between lines within a multi-line block.\n" &
           "                     At line 0 (top), Up searches command history.\n" &
           "                     At bottom line, Down moves forward in history.\n" &
           "  " & CBold & "Arrow Left/Right:" & CReset & "  Move cursor horizontally (wraps around lines).\n" &
           "                     Right at end of line accepts ghost suggestion.\n" &
           "  " & CBold & "Ctrl+Left/Right:" & CReset & "   Jump by words (also Alt+B / Alt+F).\n" &
           "  " & CBold & "Home / End:" & CReset & "        Jump to line start (Ctrl+A) or line end (Ctrl+E).\n" &
           "  " & CBold & "Enter:" & CReset & "             Submits single-line commands immediately.\n" &
           "                     In multi-line blocks, creates a new indented line.\n" &
           "                     An empty line at the end submits the entire block.\n" &
           "  " & CBold & "Alt+Enter:" & CReset & "         Force-submits the block from anywhere inside it.\n" &
           "  " & CBold & "Backspace:" & CReset & "         Deletes character; at col 0 merges with line above;\n" &
           "                     smart-dedents indentation levels and removes paired brackets.\n" &
           "  " & CBold & "Ctrl+R:" & CReset & "            Reverse incremental history search.\n" &
           "  " & CBold & "Ctrl+L:" & CReset & "            Clear terminal screen.\n" &
           "  " & CBold & "Ctrl+C / Ctrl+D:" & CReset & "   Cancel current block / Exit interpreter.\n\n" &
           CBold & CYellow & "5. TAB AUTOCOMPLETION & SUGGESTIONS" & CReset & "\n" &
           "  " & CBold & "Tab / Shift+Tab:" & CReset & "   Inline cycling completion without line breaks.\n" &
           "  " & CBold & "Dot Completion:" & CReset & "    obj.<Tab> introspects fields, enum tags & methods.\n" &
           "  " & CBold & "File Paths:" & CReset & "        Path completion inside quotes or after :cd, :load, :ls.\n" &
           "  " & CBold & "Ghost Hints:" & CReset & "       Inline gray ghost suggestion from history.\n\n" &
           CBold & CYellow & "6. IPYTHON FEATURES & HISTORY VARIABLES" & CReset & "\n" &
           "  " & CBold & "In [N] / Out [N]:" & CReset & "  Numbered prompt cells with formatted output and types.\n" &
           "  " & CBold & "_, __, ___:" & CReset & "        Last 3 expression values (statically typed in session).\n" &
           "  " & CBold & "_N:" & CReset & "                Result of Out[N] (e.g. `_1 + 10`).\n" &
           "  " & CBold & "_exit_code:" & CReset & "        Exit status code of the last shell command.\n" &
           "  " & CBold & "obj? or ?obj:" & CReset & "      Inspect symbol, type, signature, and documentation.\n\n" &
           CBold & CYellow & "7. REPL COLON & MAGIC COMMANDS" & CReset & "\n" &
           "  " & CMagenta & ":full_help / %full_help" & CReset & "  Open this interactive full documentation manual.\n" &
           "  " & CMagenta & ":help / %help [topic]" & CReset & "    Show quick help or inspect a specific topic.\n" &
           "  " & CMagenta & ":whos / %whos" & CReset & "            Display table of all session variables, kinds & values.\n" &
           "  " & CMagenta & ":procs / %procs" & CReset & "          List all user-defined procedures and signatures.\n" &
           "  " & CMagenta & ":types / %types" & CReset & "          List all user-defined types (enums, objects).\n" &
           "  " & CMagenta & ":type <expr>" & CReset & "             Check the static type of an expression without running.\n" &
           "  " & CMagenta & ":time <stmt>" & CReset & "             Measure wall-clock execution time.\n" &
           "  " & CMagenta & ":timeit <expr>" & CReset & "           Benchmark an expression with multi-round loop scaling.\n" &
           "  " & CMagenta & ":history [n]" & CReset & "             Display command history.\n" &
           "  " & CMagenta & ":save <file.nash>" & CReset & "        Export input cells from current session to a file.\n" &
           "  " & CMagenta & ":load <file.nash>" & CReset & "        Execute script file inside the current session.\n" &
           "  " & CMagenta & ":edit [file]" & CReset & "             Open external editor ($EDITOR) and run on save.\n" &
           "  " & CMagenta & ":pwd / :cd / :ls" & CReset & "         Working directory navigation.\n" &
           "  " & CMagenta & ":clear / :cls" & CReset & "            Clear terminal screen.\n" &
           "  " & CMagenta & ":reset" & CReset & "                   Reset all state, types, and variables.\n" &
           "  " & CMagenta & ":q / :quit / :exit" & CReset & "       Exit the REPL.\n\n" &
           CBold & CYellow & "8. LANGUAGE SYNTAX & BUILT-IN LIBRARIES" & CReset & "\n" &
           "  " & CBold & "Types:" & CReset & "        int, float, bool, string, seq[T], Table[K, V], tuple, object, enum, ref T\n" &
           "  " & CBold & "Semantics:" & CReset & "    seq/Table/tuple/object copy on assignment (like Nim); `ref` types share.\n" &
           "                     type Node = ref object / newRef(x) / nil / isNil(r) / deref(r)\n" &
           "  " & CBold & "Control:" & CReset & "      if/elif/else, while, for x in xs, case/of/else, try/except/finally,\n" &
           "                     block [label]: (also as expression), break [label], defer:\n" &
           "  " & CBold & "Strings:" & CReset & "      &\"interpolated {var}\", r\"raw\", \"\"\"multi-line\"\"\"\n" &
           "  " & CBold & "Regex:" & CReset & "        re\"pattern\" (flags: i, m, s, x), match, search, findAll, replace\n" &
           "  " & CBold & "JSON:" & CReset & "         toJson, toJsonPretty, parseJson, fromJson(str, Type)\n" &
           "  " & CBold & "Process:" & CReset & "      startProcess, running, wait, readStdout, writeStdin, kill\n" &
           "  " & CBold & "Filesystem:" & CReset & "   readFile, writeFile, appendFile, readLines, listFiles, walkFiles, walkDirRec,\n" &
           "                     fileSize, fileMtime, findExe, sleep, parseArgs\n" &
           "  " & CBold & "Functional:" & CReset & "   map, filter, any, all, foldl, zip, reversed, deduplicate\n"
