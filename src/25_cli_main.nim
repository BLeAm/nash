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
  echo "  nash --lsp                 language server over stdio (for editors)"
  echo "  nash --fmt files...        format files in place ('-': stdin to stdout)"
  echo "  nash --fmt-check files...  list the files --fmt would change (exit 1)"
  echo "  echo 'echo 1' | nash       piped input is run as a script"
  echo "  nash -h | --help           show this help"
  echo "  nash -v | --version        show the version"

# Start directory as the user sees it: a shell keeps the logical cwd (symlinks not resolved) in $PWD, while
# getCurrentDir() always returns the physical path. $PWD is trusted only if it still names the same directory.
proc logicalCwd(): string =
  let phys = getCurrentDir()
  let pwd = getEnv("PWD")
  if pwd.len > 0 and pwd.isAbsolute:
    try:
      if sameFile(pwd, phys): return normalizedPath(pwd)
    except OSError: discard
  phys

# Directory of the nash binary as invoked (symlinks not resolved): argv[0] when it holds a path, else the first match
# in $PATH. Falls back to getAppDir() (resolved) when neither works.
proc invokedBinDir(): string =
  let a0 = paramStr(0)
  if a0.len == 0: return getAppDir()
  if DirSep in a0 or AltSep in a0:
    let ap = absolutePath(a0)
    if fileExists(ap): return parentDir(normalizedPath(ap))
    return getAppDir()
  let found = findExe(a0, followSymlinks = false)
  if found.len > 0: parentDir(normalizedPath(absolutePath(found))) else: getAppDir()

proc main() =
  let argv = commandLineParams()
  nashScriptDir = logicalCwd(); nashScriptDirReal = getCurrentDir(); nashBinDirRaw = invokedBinDir()      # replaced below when a script file is run
  if argv.len == 0:
    if stdin.isatty():
      let tc = newTypeChecker()
      replLoop(tc, newVM(tc))
    else:
      quit(runScript(stdin.readAll(), "", @[]))
    return
  case argv[0]
  of "--lsp":
    quit(lspMain())     # further arguments such as --stdio are ignored
  of "--fmt", "--fmt-check":
    quit(nfmMain(argv[1 .. ^1], argv[0] == "--fmt-check"))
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
    nashScriptDir = parentDir(normalizedPath(absPath)); nashScriptDirReal = realDirOf(absPath)
    let tc = newTypeChecker(parentDir(realFileOf(absPath)))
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
    nashScriptDir = parentDir(normalizedPath(absolutePath(path))); nashScriptDirReal = realDirOf(absolutePath(path))
    quit(runScript(readFile(path), path, argv[1 .. ^1]))

when isMainModule:
  main()