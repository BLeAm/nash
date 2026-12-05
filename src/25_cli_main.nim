proc printUsage() =
  echo "Nash " & NashVersion & " - Nim-style scripting language, IPython-style interactive shell.  " & hostInfo & " - " & ccInfo
  echo ""
  echo "Usage:"
  echo "  nash                       start the interactive IPython-style REPL"
  echo "  nash script.nash [args]    run a script (args available through args())"
  echo "  nash --check script.nash   type-check a script and its imports without running it"
  echo "  nash -e 'code' [args]      run code given on the command line"
  echo "  nash -i script.nash        run a script, then stay in the REPL"
  echo "  nash -                     read a script from stdin"
  echo "  echo 'echo 1' | nash       piped input is run as a script"
  echo "  nash -h | --help           show this help"
  echo "  nash -v | --version        show the version"

proc main() =
  let argv = commandLineParams()
  nashScriptDir = getCurrentDir()      # replaced below when a script file is run
  if argv.len == 0:
    if stdin.isatty():
      let tc = newTypeChecker()
      replLoop(tc, newVM(tc))
    else:
      quit(runScript(stdin.readAll(), "", @[]))
    return
  case argv[0]
  of "-h", "--help":
    printUsage()
  of "-v", "--version":
    echo "Nash " & NashVersion & "   " & hostInfo & "  " & ccInfo
    echo "" 
    echo compiledAt
    echo "Copyright (c) 2026 By BLeAmz"
  of "--check":
    if argv.len < 2:
      stderr.writeLine("nash: option --check requires a script path")
      quit(2)
    let path = argv[1]
    if not fileExists(path):
      stderr.writeLine("nash: cannot open '" & path & "'")
      quit(2)
    quit(checkScript(readFile(path), path))
  of "-e", "-c":
    if argv.len < 2:
      stderr.writeLine("nash: option " & argv[0] & " requires an argument")
      quit(2)
    quit(runScript(argv[1], "", argv[2 .. ^1]))
  of "-":
    quit(runScript(stdin.readAll(), "", argv[1 .. ^1]))
  of "-i":
    if argv.len < 2:
      stderr.writeLine("nash: option -i requires a script path")
      quit(2)
    let path = argv[1]
    if not fileExists(path):
      stderr.writeLine("nash: cannot open '" & path & "'")
      quit(2)
    let absPath = absolutePath(path)
    nashScriptDir = parentDir(normalizedPath(absPath))
    let tc = newTypeChecker(parentDir(absPath))
    tc.loadedModules[absPath] = true
    let vm = newVM(tc, argv[2 .. ^1])
    try:
      runInto(tc, vm, readFile(path), absPath)
    except CatchableError as ex:
      reportError(ex)
    replLoop(tc, vm)
  else:
    let path = argv[0]
    if not fileExists(path):
      stderr.writeLine("nash: cannot open '" & path & "'")
      quit(2)
    nashScriptDir = parentDir(normalizedPath(absolutePath(path)))
    quit(runScript(readFile(path), path, argv[1 .. ^1]))

when isMainModule:
  main()