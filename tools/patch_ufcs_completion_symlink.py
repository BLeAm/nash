from patch_engine import Patch

p = Patch("ufcs-completion-follow-symlink",
          title="REPL dot-completion shows UFCS builtins (times + shared utils); "
                "getScriptPath/getScrLibPath/getNashBinPath get followSymlink: bool = true",
          requires=[])

# ---------------------------------------------------------------------------------------------------------------
# 1) Completion: builtins callable as x.f() via UFCS
# ---------------------------------------------------------------------------------------------------------------

p.edit("src/19_completion.nim", "add extraMethodsForType / addExtraMethods after nativeNameShown",
r"""proc nativeNameShown(tc: TypeChecker, name: string): bool =
  if tc.isNil or tc.curModule.isNil: return true
  let owner = nativeTypeOwner(name)
  if owner.len > 0: return nativeOwnerVisible(tc, owner, name)
  nativeVisible(tc, name)
""",
r"""proc nativeNameShown(tc: TypeChecker, name: string): bool =
  if tc.isNil or tc.curModule.isNil: return true
  let owner = nativeTypeOwner(name)
  if owner.len > 0: return nativeOwnerVisible(tc, owner, name)
  nativeVisible(tc, name)

# Receiver kinds skipped by extraMethodsForType: plain types already have curated lists in methodsForType, and every
# builtin taking a string/int first (readFile, getEnv, fromUnix, isLeapYear, ...) would only flood `s.<Tab>`.
const extraMethodsSkipKinds = {tkAny, tkInt, tkFloat, tkBool, tkStr, tkVoid, tkNil, tkProc}

proc docFirstParamTypes(sig: string): seq[string] =
  ## Type(s) of the first parameter in a BuiltinDocs sig text.
  ## "format(dt: DateTime, pattern: string): string" -> @["DateTime"]
  ## "f(n: HtmlNode | seq[HtmlNode])"                  -> @["HtmlNode", "seq[HtmlNode]"]
  ## "now(): DateTime"                                 -> @[]
  let lp = sig.find('(')
  if lp < 0: return
  var i = lp + 1
  var depth = 0
  var seg = ""
  while i < sig.len:
    let c = sig[i]
    if c in {'[', '('}: inc depth
    elif c in {']', ')'}:
      if depth == 0: break
      dec depth
    elif c == ',' and depth == 0: break
    seg.add c
    inc i
  let colon = seg.find(':')
  if colon < 0: return
  var ty = seg[colon + 1 .. ^1]
  let eq = ty.find('=')
  if eq >= 0: ty = ty[0 ..< eq]
  ty = ty.strip
  if ty.startsWith("var "): ty = ty[4 .. ^1].strip
  for part in ty.split('|'):
    let pt = part.strip
    if pt.len > 0: result.add pt

proc tmRecvFits(code: string, t: NType): bool =
  if tmTypeFits(code, t): return true
  let want = tmCodeType(code)
  want.kind == t.kind and $want == $t

proc extraMethodsForType(tc: TypeChecker, t: NType): seq[string] =
  ## Builtins callable as `x.f(...)` (UFCS) whose first parameter accepts t:
  ##  A) native times procs, typed exactly via tmSigOf (04b)
  ##  B) any other builtin whose BuiltinDocs sig (16) names t's type as its first parameter
  if t.isNil or t.kind in extraMethodsSkipKinds: return
  for name in NativeTimesBuiltins:
    let sig = tmSigOf(name)
    if sig.params.len == 0: continue                  # now, utc, epochTime, ...: no receiver
    if not tmRecvFits(sig.params[0], t): continue
    if not nativeNameShown(tc, name): continue        # times not imported -> hidden like the names themselves
    if name notin result: result.add(name)
  let tn = $t
  if tn.len == 0 or tn == "?": return
  for d in BuiltinDocs:
    if d.name.len == 0 or d.name[0] notin {'a'..'z', 'A'..'Z', '_'}: continue   # operators: $, ==, [] ...
    if d.name in result: continue
    if tn notin docFirstParamTypes(d.sig): continue
    if not nativeNameShown(tc, d.name): continue
    result.add(d.name)

proc addExtraMethods(tc: TypeChecker, t: NType, candidates: var seq[string]) =
  for m in extraMethodsForType(tc, t):
    if m notin candidates: candidates.add(m)
""")

p.edit("src/19_completion.nim", "dot completion: merge UFCS builtins into candidates",
"candidates = methodsForType(info.typ)",
"candidates = methodsForType(info.typ); addExtraMethods(tc, info.typ, candidates)")

# ---------------------------------------------------------------------------------------------------------------
# 2) followSymlink for getScriptPath / getScrLibPath / getNashBinPath
# ---------------------------------------------------------------------------------------------------------------

p.edit("src/10_typechecker_expr.nim", "add realDirOf helper (10 is the first file that needs it)",
r"""# CONTRACT(10->16): defined in 16 (BuiltinDocs lives there); forward-declared because 16 comes after 10.
proc nashBuiltinParamInfo(name: string): seq[BuiltinParamInfo]
""",
r"""# Directory of absFile with symlinks resolved (the file and every parent directory). Falls back to the path as
# given when it cannot be resolved (missing file, permissions). Used by 10 (getScrLibPath) and 25 (getScriptPath).
# Note: on Windows expandFilename does not resolve symlinks/junctions, so both variants usually agree there.
proc realDirOf(absFile: string): string =
  try: parentDir(expandFilename(absFile))
  except OSError: parentDir(normalizedPath(absFile))

# CONTRACT(10->16): defined in 16 (BuiltinDocs lives there); forward-declared because 16 comes after 10.
proc nashBuiltinParamInfo(name: string): seq[BuiltinParamInfo]
""")

p.edit("src/10_typechecker_expr.nim", "getScrLibPath rewrite: support followSymlink",
r"""# getScrLibPath(): only the checker knows which file a call is written in, so it becomes a string literal here. With no
      # file (REPL, -e, stdin) it stays a builtin call and the VM (13) answers with nash's start directory.
      if fnName == "getScrLibPath" and e.callArgs.len == 0 and tc.curFile.len > 0:
        e[] = Expr(line: e.line, kind: ekStr, strVal: parentDir(normalizedPath(tc.curFile)), typ: tStr)[]
        return e.typ
""",
r"""# getScrLibPath([followSymlink]): only the checker knows which file a call is written in.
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
""")

p.edit("src/09_typechecker_builtins.nim", "path builtins: optional followSymlink: bool",
r"""  of "getScriptPath", "getNashBinPath", "getScrLibPath":
    reqCount(0, 0); return (true, tStr)
""",
r"""  of "getScriptPath", "getNashBinPath", "getScrLibPath":
    # optional followSymlink: bool (default true). getScrLibPath arrives with 3 args after the rewrite in 10:
    # (followSymlink, realDir, rawDir), the two dirs being string literals made by the checker.
    let slRewritten = name == "getScrLibPath" and args.len == 3 and
                      args[1].kind == ekStr and args[2].kind == ekStr
    if not slRewritten: reqCount(0, 1)
    if args.len >= 1:
      let ft = argT(0)
      if ft.kind != tkBool:
        cfail("TypeError", "'" & name & "' argument 1 (followSymlink) must be bool, got " & $ft, line, tc.curFile)
    return (true, tStr)
""")

p.edit("src/12_vm_core.nim", "globals for resolved / as-invoked paths",
r"""# Set once by main() (25); a global because `:reset` (24) builds a new VM.
var nashScriptDir = ""
""",
r"""# Set once by main() (25); a global because `:reset` (24) builds a new VM.
# nashScriptDir: as invoked (symlinks NOT resolved) -> getScriptPath(false)
# nashScriptDirReal: symlinks resolved              -> getScriptPath() / getScriptPath(true)
var nashScriptDir = ""
var nashScriptDirReal = ""
# Directory of the nash binary as invoked (argv[0] / $PATH entry, symlinks NOT resolved) -> getNashBinPath(false).
# The resolved one is getAppDir().
var nashBinDirRaw = ""
""")

p.edit("src/13_vm_builtins.nim", "VM: honour followSymlink",
r"""of "getScriptPath": return (true, Val(kind: vkStr, vStr: nashScriptDir))
    of "getNashBinPath": return (true, Val(kind: vkStr, vStr: getAppDir()))
    of "getScrLibPath": return (true, Val(kind: vkStr, vStr: nashScriptDir))   # file-less code only (see 10)
""",
r"""of "getScriptPath":
      let follow = args.len == 0 or av(0).vBool
      return (true, Val(kind: vkStr, vStr: (if follow: nashScriptDirReal else: nashScriptDir)))
    of "getNashBinPath":
      let follow = args.len == 0 or av(0).vBool
      return (true, Val(kind: vkStr, vStr: (if follow: getAppDir() else: nashBinDirRaw)))
    of "getScrLibPath":
      let follow = args.len == 0 or av(0).vBool
      if args.len == 3:   # rewritten by the checker (10): (followSymlink, realDir, rawDir)
        return (true, Val(kind: vkStr, vStr: (if follow: av(1).vStr else: av(2).vStr)))
      # file-less code (REPL, -e, stdin): same as getScriptPath
      return (true, Val(kind: vkStr, vStr: (if follow: nashScriptDirReal else: nashScriptDir)))
""")

p.edit("src/16_runner_docs.nim", "docs: getScriptPath",
r"""BuiltinDoc(name: "getScriptPath", sig: "getScriptPath(): string", category: "OS/Env", desc: "Return the absolute directory of the main script (REPL, -e and stdin: the directory nash was started in)."),""",
r"""BuiltinDoc(name: "getScriptPath", sig: "getScriptPath(followSymlink: bool = true): string", category: "OS/Env", desc: "Return the absolute directory of the main script (REPL, -e and stdin: the directory nash was started in). Symlinks are resolved unless followSymlink is false."),""")

p.edit("src/16_runner_docs.nim", "docs: getNashBinPath",
r"""BuiltinDoc(name: "getNashBinPath", sig: "getNashBinPath(): string", category: "OS/Env", desc: "Return the absolute directory that holds the nash binary."),""",
r"""BuiltinDoc(name: "getNashBinPath", sig: "getNashBinPath(followSymlink: bool = true): string", category: "OS/Env", desc: "Return the absolute directory that holds the nash binary. With followSymlink = false, return the directory of the path nash was invoked through (argv[0] or the matching $PATH entry)."),""")

p.edit("src/16_runner_docs.nim", "docs: getScrLibPath",
r"""BuiltinDoc(name: "getScrLibPath", sig: "getScrLibPath(): string", category: "OS/Env", desc: "Return the absolute directory of the file that contains this call, e.g. of an imported library."),""",
r"""BuiltinDoc(name: "getScrLibPath", sig: "getScrLibPath(followSymlink: bool = true): string", category: "OS/Env", desc: "Return the absolute directory of the file that contains this call, e.g. of an imported library. Symlinks are resolved unless followSymlink is false."),""")

p.edit("src/25_cli_main.nim", "helpers: logicalCwd / invokedBinDir",
"proc main() =\n",
r"""# Start directory as the user sees it: a shell keeps the logical cwd (symlinks not resolved) in $PWD, while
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
""")

p.edit("src/25_cli_main.nim", "main: initialise all path globals (REPL / -e / stdin)",
"nashScriptDir = getCurrentDir()",
"nashScriptDir = logicalCwd(); nashScriptDirReal = getCurrentDir(); nashBinDirRaw = invokedBinDir()")

p.edit("src/25_cli_main.nim", "-i <file>: resolved script dir",
"nashScriptDir = parentDir(normalizedPath(absPath))",
"nashScriptDir = parentDir(normalizedPath(absPath)); nashScriptDirReal = realDirOf(absPath)")

p.edit("src/25_cli_main.nim", "run <file>: resolved script dir",
"nashScriptDir = parentDir(normalizedPath(absolutePath(path)))",
"nashScriptDir = parentDir(normalizedPath(absolutePath(path))); nashScriptDirReal = realDirOf(absolutePath(path))")

p.run()