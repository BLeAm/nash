#!/usr/bin/env python3
"""
Round 9 of the module system (ARCHITECTURE.md, section 19): REPL integration.

  * `alias.<Tab>` completes the exported names of an imported module; `import` / `include` / `from` / `export`
    complete module files and directories; module aliases and imported names join the identifier completion (19)
  * module aliases are highlighted (17); `from` / `include` / `export` and the new commands join the word lists (16)
  * `?alias` and `?alias.member` inspect a module and its members, `:modules` lists the loaded modules,
    `:complete <line>` prints the completions of a line (21, 24)
  * `TcSnapshot` also restores `curModule.reexports`; a failed `:load` rolls the checker back; `:reset`
    registers the main module when `newTypeChecker` did not (21, 24)
  * REPL transcript tests n298-n299 (tests/repl/) and their runner tools/run_repl_tests.py (new)

Run from the repository root:  python3 tools/patch_mod-9-repl.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-9-repl",
          title="REPL integration of the module system (completion, ?mod, :modules, rollback)",
          requires=[])

# base commit seen by the author: d47e179 (branch dev-import_namespace)

# ----------------------------------------------------------------------------------------------------------------
# 16_runner_docs.nim : REPL word lists
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/16_runner_docs.nim", "module keywords join NashKeywords (highlight + completion)",
r"""    "and", "or", "not", "div", "mod", "fromJson"
  ]
""",
r"""    "and", "or", "not", "div", "mod", "fromJson", "from", "include", "export"
  ]
""")

p.edit("src/16_runner_docs.nim", "colon commands :modules and :complete",
r"""    ":edit", ":clear", ":cls", ":pwd", ":cd", ":ls", ":reset", ":ast"
  ]
""",
r"""    ":edit", ":clear", ":cls", ":pwd", ":cd", ":ls", ":reset", ":ast",
    ":modules", ":complete"
  ]
""")

p.edit("src/16_runner_docs.nim", "magic commands %modules and %complete",
r"""    "%pwd", "%cd", "%ls", "%reset", "%ast"
  ]
""",
r"""    "%pwd", "%cd", "%ls", "%reset", "%ast",
    "%modules", "%complete"
  ]
""")

# ----------------------------------------------------------------------------------------------------------------
# 17_repl_highlight.nim : module aliases
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/17_repl_highlight.nim", "highlight module aliases of the current module",
r"""      elif word in NashBuiltinTypes or (not tc.isNil and word in tc.types):
""",
r"""      elif not tc.isNil and not tc.curModule.isNil and word in tc.curModule.moduleAliases:
        result.add(CUnder & CCyan & word & CReset)
      elif word in NashBuiltinTypes or (not tc.isNil and word in tc.types):
""")

# ----------------------------------------------------------------------------------------------------------------
# 19_completion.nim
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/19_completion.nim", "helpers: moduleMemberNames, completeModuleName",
r"""proc getCompletions(line: string, cursor: int, tc: TypeChecker): tuple[replaceStart: int, matches: seq[string]] =
""",
r"""# ---- module completion ----
# NOTE(design): the names a module offers after `alias.` (completion, `?alias`, `:modules`). Compiler-made `_for_tN` names and the
# built-in Month/WeekDay constants that every module scope is seeded with are hidden.
proc addMemberName(res: var seq[string], name: string) =
  if name.len > 0 and not name.startsWith("_for_t") and name notin res: res.add(name)

# CONTRACT(19->21): `?alias` and `:modules` (21) count and group the same tables: exportScope(m), m.types, m.genericTypes, m.genericProcs.
proc moduleMemberNames(mods: seq[ModuleInfo]): seq[string] =
  for m in mods:
    if m.isNil: continue
    let ex = exportScope(m)
    if not ex.isNil:
      for name, info in ex.syms:
        if info.isEnumConst and $info.typ in ["Month", "WeekDay"]: continue
        addMemberName(result, name)
      for name, _ in ex.overloads: addMemberName(result, name)
    for name, _ in m.types: addMemberName(result, name)
    for name, _ in m.genericTypes: addMemberName(result, name)
    for name, _ in m.genericProcs: addMemberName(result, name)
  result.sort()

# Module names for `import <prefix>`: .nash / .nsh files without the extension, directories with a trailing `/`.
# The directories are the ones resolveImportPath (11) searches (`./x`, `../x` only the importing file's directory).
proc completeModuleName(prefix: string, tc: TypeChecker): seq[string] =
  var dirPart = ""
  var base = prefix
  let slash = prefix.rfind('/')
  if slash >= 0:
    dirPart = prefix[0 .. slash]
    base = prefix[slash + 1 .. ^1]
  var roots: seq[string]
  if prefix.isAbsolute:
    roots.add("")
  elif tc.isNil:
    roots.add(getCurrentDir())
  elif prefix.startsWith("./") or prefix.startsWith("../"):
    roots.add(if tc.dirStack.len == 0: getCurrentDir() else: tc.dirStack[^1])
  else:
    roots = importSearchDirs(tc)
  for root in roots:
    let searchDir = if dirPart.len == 0: root elif root.len == 0: dirPart else: root / dirPart
    let sd = if searchDir.len == 0: "." else: searchDir
    if not dirExists(sd): continue
    try:
      for kind, path in walkDir(sd):
        let name = extractFilename(path)
        if name.startsWith(".") and not base.startsWith("."): continue
        if kind in {pcDir, pcLinkToDir}:
          if name.startsWith(base):
            let cand = dirPart & name & "/"
            if cand notin result: result.add(cand)
        else:
          let (_, stem, ext) = splitFile(name)
          if ext in [".nash", ".nsh"] and stem.startsWith(base):
            let cand = dirPart & stem
            if cand notin result: result.add(cand)
    except OSError:
      discard
  result.sort()

proc getCompletions(line: string, cursor: int, tc: TypeChecker): tuple[replaceStart: int, matches: seq[string]] =
""")

p.edit("src/19_completion.nim", "module names after import / include / from / export",
r"""  # 2. File path completion after :load, %load, :cd, %cd, :edit, %edit, :ls, %ls, or inside string literal
""",
r"""  # 1b. Module names after `import` / `include` / `from` / `export` (only the module position: not after `as`, `except`, `import`)
  for kw in ["import ", "include ", "from ", "export "]:
    if trimmedHead.startsWith(kw):
      let rest = trimmedHead[kw.len .. ^1]
      let segTrim = rest[rest.rfind(',') + 1 .. ^1].strip(leading = true, trailing = false)
      if ' ' notin segTrim and not segTrim.startsWith("\""):
        return (cursor - segTrim.len, completeModuleName(segTrim, tc))
      break

  # 2. File path completion after :load, %load, :cd, %cd, :edit, %edit, :ls, %ls, or inside string literal
""")

p.edit("src/19_completion.nim", "alias.<Tab> offers the exports of the module",
r"""      var candidates: seq[string]
      if recvName in tc.types and tc.types[recvName].kind == tkEnum:
""",
r"""      var candidates: seq[string]
      let aliasMods = tc.lookupModuleAlias(recvName)
      if aliasMods.len > 0:
        candidates = moduleMemberNames(aliasMods)
      elif recvName in tc.types and tc.types[recvName].kind == tkEnum:
""")

p.edit("src/19_completion.nim", "identifier pool: module aliases and imported names",
r"""    for name, _ in tc.types: pool.add(name)
""",
r"""    for name, _ in tc.types: pool.add(name)
    if not tc.curModule.isNil:
      for alias, _ in tc.curModule.moduleAliases: pool.add(alias)
      for b in tc.curModule.activeImports:
        if b.isNilImport or b.modInfo.isNil: continue
        for name in moduleMemberNames(@[b.modInfo]):
          if importAllows(b, name): pool.add(name)
""")

# ----------------------------------------------------------------------------------------------------------------
# 21_repl_engine.nim
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/21_repl_engine.nim", "TcSnapshot field curReexports",
r"""    moduleAliases: Table[string, seq[ModuleInfo]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
""",
r"""    moduleAliases: Table[string, seq[ModuleInfo]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curReexports: seq[ReExport] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq
""")

p.edit("src/21_repl_engine.nim", "snapshot() captures curModule.reexports",
r"""    moduleAliases: tc.curModule.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
  )
""",
r"""    moduleAliases: tc.curModule.moduleAliases, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curReexports: tc.curModule.reexports # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
  )
""")

p.edit("src/21_repl_engine.nim", "restore() restores curModule.reexports",
r"""    tc.curModule.moduleAliases = s.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
""",
r"""    tc.curModule.moduleAliases = s.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.reexports = s.curReexports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable seq
""")

p.edit("src/21_repl_engine.nim", "help line for :modules / ?mod / :complete",
r"""  echo "  " & CMagenta & ":types / %types" & CReset & "  List all user-defined types (enums, objects, aliases)"
""",
r"""  echo "  " & CMagenta & ":types / %types" & CReset & "  List all user-defined types (enums, objects, aliases)"
  echo "  " & CMagenta & ":modules / %modules" & CReset & "  List loaded modules, their aliases and export counts"
  echo "  " & CMagenta & "?mod  /  ?mod.sym" & CReset & "   Inspect an imported module (file, exports) or one of its members"
  echo "  " & CMagenta & ":complete <line>" & CReset & "   Print the Tab completions of a line (quote it to keep trailing spaces)"
""")

p.edit("src/21_repl_engine.nim", "module introspection helpers (before inspectSymbol)",
r"""proc inspectSymbol(tc: TypeChecker, vm: VM, rawTarget: string) =
""",
r"""proc isPlainIdent(s: string): bool =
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
  for key, m in tc.modules:
    if m.isNil or m == tc.curModule: continue
    if not tc.curModule.isNil and m.absPath == tc.curModule.absPath: continue
    let aliases = moduleAliasNames(tc, m)
    let notes = moduleBindingNotes(tc, m)
    let shown = if aliases.len > 0: aliases.join(", ") else: "-"
    let noteText = if aliases.len > 0: notes
                   elif notes.len > 0: "indirect; " & notes
                   else: "indirect"
    rows.add((m.shortName, shown, $moduleMemberNames(@[m]).len, noteText, (if m.absPath.len > 0: m.absPath else: key)))
  if rows.len == 0:
    echo CDim & "No modules loaded in this session." & CReset
  else:
    rows.sort(proc(a, b: ModRow): int = cmp(a.path, b.path))
    echo CBold & alignLeft("Module", 14) & alignLeft("Imported as", 16) & alignLeft("Exports", 9) &
         alignLeft("Notes", 24) & "Path" & CReset
    echo CDim & "-".repeat(76) & CReset
    for r in rows:
      echo CBold & alignLeft(r.name, 14) & CReset & CMagenta & alignLeft(r.alias, 16) & CReset &
           alignLeft(r.count, 9) & CDim & alignLeft(r.notes, 24) & CReset & r.path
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

# `?alias`: file, import filters and the exported names of a module, grouped.
proc inspectModule(tc: TypeChecker, alias: string, mods: seq[ModuleInfo]) =
  for m in mods:
    if m.isNil: continue
    echo CBold & CCyan & "Module:" & CReset & "     " & CUnder & CBold & CCyan & alias & CReset &
         (if m.shortName != alias: CDim & "  (" & m.shortName & ")" & CReset else: "")
    echo CBold & CCyan & "File:" & CReset & "       " & m.absPath
    let notes = moduleBindingNotes(tc, m)
    if notes.len > 0:
      echo CBold & CCyan & "Import:" & CReset & "     " & notes
    echo CBold & CCyan & "Exports:" & CReset & "    " & $moduleMemberNames(@[m]).len & " name(s)"
    var procs, vars, enumVals, types, genTypes, genProcs, reex: seq[string]
    let ex = exportScope(m)
    if not ex.isNil:
      for name, info in ex.syms:
        if name.startsWith("_for_t") or (info.isEnumConst and $info.typ in ["Month", "WeekDay"]): continue
        if info.isEnumConst: enumVals.add(name)
        elif info.typ.kind == tkProc: procs.add(name)
        else: vars.add(name & (if info.mutable: " (var)" else: " (let)"))
      for name, _ in ex.overloads:
        if name notin procs and not name.startsWith("_for_t"): procs.add(name)
    for name, t in m.types: types.add(name & typeKindTag(t))
    for name, _ in m.genericTypes: genTypes.add(name)
    for name, _ in m.genericProcs: genProcs.add(name)
    for rx in m.reexports:
      if not rx.modInfo.isNil: reex.add(rx.modInfo.shortName)
    printMemberLine("procs", procs)
    printMemberLine("variables", vars)
    printMemberLine("enum values", enumVals)
    printMemberLine("types", types)
    printMemberLine("generic types", genTypes)
    printMemberLine("generic procs", genProcs)
    printMemberLine("re-exports", reex)

# `?alias.member`: true when something was printed.
proc inspectModuleMember(tc: TypeChecker, vm: VM, alias, member: string, mods: seq[ModuleInfo]): bool =
  let qn = alias & "." & member
  let cands = collectModuleProcCandidates(mods, member)
  if cands.len > 0:
    result = true
    echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & qn & CReset
    for c in cands:
      echo CBold & CCyan & "Signature:" & CReset & "  " & $c.typ
  else:
    let (ok, info) = tc.lookupQualifiedSym(mods, member)
    if ok:
      result = true
      if info.isEnumConst:
        echo CBold & CCyan & "Enum Value:" & CReset & " " & CMagenta & qn & CReset &
             " (ord = " & $info.slot & ", type = " & $info.typ & ")"
      elif info.typ.kind == tkProc:
        echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & qn & CReset
        echo CBold & CCyan & "Signature:" & CReset & "  " & $info.typ
      else:
        let vStr = if info.slot < vm.globals.len: valToColorStr(vm.globals[info.slot], true) else: "<uninit>"
        echo CBold & CCyan & "Variable:" & CReset & "   " &
             (if info.mutable: "var " else: "let ") & CBold & qn & CReset
        echo CBold & CCyan & "Type:" & CReset & "       " & CCyan & $info.typ & CReset
        echo CBold & CCyan & "Value:" & CReset & "      " & vStr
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

proc inspectSymbol(tc: TypeChecker, vm: VM, rawTarget: string) =
""")

p.edit("src/21_repl_engine.nim", "inspectSymbol: ?alias and ?alias.member",
r"""  var foundAny = false

  for doc in BuiltinDocs:
""",
r"""  var foundAny = false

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
""")

# ----------------------------------------------------------------------------------------------------------------
# 24_repl_loop.nim
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/24_repl_loop.nim", ":reset registers the main module when newTypeChecker did not",
r"""        tc = newTypeChecker()
        vm = newVM(tc, vm.scriptArgs)
""",
r"""        tc = newTypeChecker()
        if tc.curModule.isNil: tc.registerMainModule("")   # snapshot() (21) needs a current module
        vm = newVM(tc, vm.scriptArgs)
""")

p.edit("src/24_repl_loop.nim", ":load rolls the checker back after a compile error",
r"""          try:
            runInto(tc, vm, readFile(restArg), absolutePath(restArg))
          except CatchableError as ex: reportError(ex)
""",
r"""          let loadSnap = tc.snapshot()
          try:
            runInto(tc, vm, readFile(restArg), absolutePath(restArg))
          except NashCompileError as ex:
            tc.restore(loadSnap)   # the checker is ahead of the VM after a failed parse/check
            reportError(ex)
          except CatchableError as ex: reportError(ex)
""")

p.edit("src/24_repl_loop.nim", "commands :modules and :complete",
r"""      of ":whos":
        printWhosTable(tc, vm)
""",
r"""      of ":modules":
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
""")

# ----------------------------------------------------------------------------------------------------------------
# Tests: REPL transcripts (tests/repl) + runner
# ----------------------------------------------------------------------------------------------------------------
p.new_file("tools/run_repl_tests.py", "runner for the REPL transcript tests in tests/repl", r'''#!/usr/bin/env python3
"""
Runs the REPL transcript tests in tests/repl (they cannot go through run_tests.py: the REPL reads its input from stdin).

    python3 tools/run_repl_tests.py --nash <binary> [--only n298] [--arg=-i]

For each tests/repl/<name>.repl the binary is started with the file as stdin and tests/repl as working directory.
Output handling: ANSI colours are removed, prompts (`In [1]: `, `...: `) are removed, the absolute test directory is
replaced by <DIR>, blank lines are dropped.
<name>.expected  (stdout; blank lines and lines starting with # are ignored), checked IN ORDER:
    plain line       must equal an output line
    ~a && b          an output line that contains every part
    NOT: text        `text` must not occur anywhere in stdout
<name>.stderr    (optional) every non-empty line must occur in stderr
A Nim crash trace in stderr fails the test.
"""
import argparse
import glob
import os
import re
import subprocess
import sys

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
PROMPT = re.compile(r"In \[\d+\]: |\s*\.\.\.: ")
CRASH = ("Traceback (most recent call last)", "SIGSEGV", "SIGABRT")


def clean(text, test_dir):
    text = ANSI.sub("", text)
    for d in {os.path.abspath(test_dir), os.path.realpath(test_dir)}:
        text = text.replace(d, "<DIR>")
    out = []
    for ln in text.splitlines():
        ln = PROMPT.sub("", ln).rstrip()
        if ln:
            out.append(ln)
    return out


def read_spec(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [ln.rstrip("\n") for ln in f if ln.strip() and not ln.startswith("#")]


def line_matches(want, line):
    if want.startswith("~"):
        return all(part in line for part in want[1:].split(" && "))
    return line == want


def run_one(nash, extra, repl_file, timeout):
    test_dir = os.path.dirname(repl_file)
    base = os.path.splitext(repl_file)[0]
    with open(repl_file, encoding="utf-8") as f:
        src = f.read()
    env = dict(os.environ)
    env.pop("NASH_PATH", None)
    proc = subprocess.run([nash] + extra, input=src, cwd=test_dir, capture_output=True, text=True,
                          timeout=timeout, env=env, errors="replace")
    out = clean(proc.stdout, test_dir)
    err = "\n".join(clean(proc.stderr, test_dir))
    out_text = "\n".join(out)
    problems = []
    pos = 0
    for want in read_spec(base + ".expected"):
        if want.startswith("NOT: "):
            if want[5:] in out_text:
                problems.append("unexpected in stdout: %r" % want[5:])
            continue
        for i in range(pos, len(out)):
            if line_matches(want, out[i]):
                pos = i + 1
                break
        else:
            problems.append("missing (in order): %r" % want)
    for want in read_spec(base + ".stderr"):
        if want.strip() not in err:
            problems.append("missing in stderr: %r" % want.strip())
    for c in CRASH:
        if c in err:
            problems.append("crash marker in stderr: %r" % c)
    return problems, out_text, err


def main():
    ap = argparse.ArgumentParser(description="REPL transcript tests")
    ap.add_argument("--nash", required=True, help="path of the nash binary")
    ap.add_argument("--only", default="", help="run only tests whose file name contains this text")
    ap.add_argument("--arg", action="append", default=[], help="extra command-line argument for the binary (repeatable)")
    ap.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    nash = os.path.abspath(args.nash)
    files = sorted(glob.glob(os.path.join(root, "tests", "repl", "*.repl")))
    files = [f for f in files if args.only in os.path.basename(f)]
    failed = 0
    for f in files:
        name = os.path.basename(f)
        try:
            problems, out_text, err = run_one(nash, args.arg, f, args.timeout)
        except subprocess.TimeoutExpired:
            problems, out_text, err = ["timeout"], "", ""
        if problems:
            failed += 1
            print("FAIL %s" % name)
            for pr in problems:
                print("   - " + pr)
            print("   --- stdout (cleaned) ---")
            print("\n".join("   | " + ln for ln in out_text.splitlines()))
            print("   --- stderr (cleaned) ---")
            print("\n".join("   | " + ln for ln in err.splitlines()))
        else:
            print("ok   %s" % name)
    print("\n%d REPL test(s), %d failed" % (len(files), failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
''')

p.new_file("tests/repl/lib/m298.nash", "n298 helper: a strict module (uses *)",
"""# helper of tests/repl/n298 (never run directly): strict module, `hidden` is not exported
type Color* = enum red, green
var counter* = 3
proc add*(a: int, b: int): int = a + b
proc hidden(x: int): int = x
""")

p.new_file("tests/repl/lib/m299ok.nash", "n299 helper: a legacy module (no *)",
"""# helper of tests/repl/n299 (never run directly)
var answer = 41
""")

p.new_file("tests/repl/lib/m299dep.nash", "n299 helper: dependency of the chain module",
"""# helper of tests/repl/n299 (never run directly)
var num* = 7
""")

p.new_file("tests/repl/lib/m299chain.nash", "n299 helper: imports a sibling, then a missing module",
"""# helper of tests/repl/n299 (never run directly): the second import fails after the first one succeeded
import m299dep
import m299missing
""")

p.new_file("tests/repl/lib/m299load.nash", "n299 helper: file for :load, fails after an import and an export",
"""# helper of tests/repl/n299 (never run directly), used with `:load`
import m299ok
export ok
import m299missing2
""")

p.new_file("tests/repl/n298_repl_modules.repl", "n298 transcript: inspection, :complete, :modules",
"""import lib/m298 as mm
mm.add(2, 3)
mm.counter
?mm
?mm.add
?mm.counter
?mm.Color
?mm.nothing
:complete mm.
:complete mm.co
:complete "import l"
:complete "import lib/m2"
:complete "from lib/m2"
:modules
""")

p.new_file("tests/repl/n298_repl_modules.expected", "n298 expected output (checked in order, see tools/run_repl_tests.py)",
"""# mm.add(2, 3) and mm.counter
5
3
# ?mm
~Module: && mm && (m298)
~File: && <DIR>/lib/m298.nash
~Exports:
~procs && add
~variables && counter (var)
~enum values && green, red
~types && Color (enum)
# ?mm.add
~Procedure: && mm.add
~Signature: && int
# ?mm.counter
~Variable: && var mm.counter
Value:      3
# ?mm.Color
Type:       mm.Color
Kind:       enum
Members:    red, green
# :complete mm.
completions (replace from col 3):
  Color
  add
  counter
  green
  red
# :complete mm.co
completions (replace from col 3):
  counter
# :complete "import l"
completions (replace from col 7):
  lib/
# :complete "import lib/m2"
completions (replace from col 7):
  lib/m298
  lib/m299chain
  lib/m299dep
  lib/m299load
  lib/m299ok
# :complete "from lib/m2"
completions (replace from col 5):
  lib/m298
# :modules
~Module && Imported as && Exports && Path
~m298 && mm && strict (*) && <DIR>/lib/m298.nash
NOT: indirect
""")

p.new_file("tests/repl/n298_repl_modules.stderr", "n298 expected stderr",
"""Module 'mm' does not export 'nothing'
""")

p.new_file("tests/repl/n299_repl_rollback.repl", "n299 transcript: failed imports roll the REPL state back",
"""import lib/m299ok as ok
ok.answer
import lib/m299chain as ch
:modules
:complete ch.
:complete m299dep.
import lib/m299dep as d2
d2.num
:load lib/m299load.nash
:complete m299ok.
ok.answer
:modules
:reset
:modules
1 + 1
""")

p.new_file("tests/repl/n299_repl_rollback.expected", "n299 expected output (checked in order, see tools/run_repl_tests.py)",
"""# ok.answer
41
# :modules after the failed import of the chain module: only m299ok
~Module && Imported as && Exports && Path
~m299ok && ok && <DIR>/lib/m299ok.nash
# :complete ch.   (alias must not exist)
completions (replace from col 3):
  (none)
# :complete m299dep.   (the sibling loaded by the failed chain must not be an alias)
completions (replace from col 8):
  (none)
# d2.num after a clean re-import of the sibling
7
# :complete m299ok.   (the alias of the failed :load must be gone)
completions (replace from col 7):
  (none)
41
# :modules: m299ok and m299dep, nothing else
~Module && Imported as && Exports && Path
~m299ok && ok
~m299dep && d2 && <DIR>/lib/m299dep.nash
# :reset, then the checker still works
State cleared.
No modules loaded in this session.
2
NOT: indirect
NOT: m299chain
NOT: m299load
NOT: m299ok, ok
NOT: This session re-exports
""")

p.new_file("tests/repl/n299_repl_rollback.stderr", "n299 expected stderr",
"""Module not found: 'm299missing'
Module not found: 'm299missing2'
""")

# ----------------------------------------------------------------------------------------------------------------
# ARCHITECTURE.md
# ----------------------------------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "revision number", """**Revision 54** (2026-12-04). History:""", """**Revision 55** (2026-12-04). History:""")

p.edit("ARCHITECTURE.md", "history entry rev 55",
"""> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
""",
"""rev 55 = modules round 9 `mod-9-repl`: REPL integration of the module system: `alias.<Tab>` completes the exported names of an imported module, `import` / `include` / `from` / `export` complete module files and directories (`completeModuleName`, 19), module aliases and imported names join the identifier completion (19), module aliases are highlighted (17), `?alias` / `?alias.member` inspect a module and its members, `:modules` lists the loaded modules, new `:complete <line>` prints the completions of a line (21, 24), `TcSnapshot` also restores `curModule.reexports`, a failed `:load` rolls the checker back, `:reset` registers the main module when `newTypeChecker` did not (21, 24), `from` / `include` / `export` and the two commands join the REPL word lists (16); new runner `tools/run_repl_tests.py` and REPL transcript tests n298-n299 in `tests/repl/` (12, 13, 19.6) (not yet run by the maintainer: the `run_tests.py` count stays 227, the REPL runner has 2 tests; `check_sync.py` expected unchanged: 48 lexer words, 242 builtins typed, 248 documented rows).
> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
""")

p.edit("ARCHITECTURE.md", "section 12: REPL transcript tests",
"""* The runner executes each script with its directory as cwd; helper modules go in `lib/` (never run directly).
""",
"""* The runner executes each script with its directory as cwd; helper modules go in `lib/` (never run directly).
* REPL tests: `python3 tools/run_repl_tests.py --nash <binary>` feeds each `tests/repl/<name>.repl` to the REPL on stdin (cwd = `tests/repl`, helper modules in `tests/repl/lib/`) and checks the cleaned stdout against `<name>.expected` (lines IN ORDER: exact, `~a && b` substring parts, `NOT: text`) and optionally `<name>.stderr` (substrings). `run_tests.py` does not run them. n298 (`?mod`, `?mod.sym`, `:complete`, `:modules`), n299 (a failed import in the REPL and a failed `:load` leave no module, alias or re-export behind; `:reset`). Tab itself needs a terminal, so completion is tested through `:complete <line>`.
""")

p.edit("ARCHITECTURE.md", "section 13: REPL module support",
"""* Done: the `:full_help` manual (22) is the markup text""",
"""* Done (mod-9): module support in the REPL. `alias.<Tab>` offers `moduleMemberNames` (19: exports, types, generic types and procs, without `_for_tN` and the built-in Month/WeekDay constants); a local variable of the same name wins (`lookupModuleAlias`). `import` / `include` / `from` / `export <Tab>` call `completeModuleName` (19), which lists `.nash` / `.nsh` files (no extension) and directories (`/`) of the `importSearchDirs` (11) directories; it only applies to the module position of the line (not after `as`, `except`, `import`). The identifier completion also offers the aliases and the unqualified names the current module imports (`importAllows`), the highlighter underlines aliases. `?alias` prints file, import filters and the grouped exports, `?alias.member` the member (procedure signatures, variable value from `vm.globals`, type, generic type/proc). `:modules` lists `tc.modules` except the REPL's own module (aliases, export count, notes `strict (*)`, `qualified only`, `from:`, `except:`, `re-exports`, `indirect` = loaded by another module only). `:complete <line>` prints `getCompletions` for a line (cursor at the end; wrap the line in double quotes to keep trailing spaces). `TcSnapshot` restores `curModule.reexports`; `:load` restores the snapshot after a `NashCompileError` (the checker is ahead of the VM when parsing/checking fails half-way); `:reset` registers the main module if `newTypeChecker` left `curModule` nil. NOT updated yet: `ManualSource` (22) does not mention `:modules`, `?mod`, `:complete` (planned for mod-10, rule of this section).
* Done: the `:full_help` manual (22) is the markup text""")

p.edit("ARCHITECTURE.md", "work board row (14.9)",
"""in progress: round 8/10 delivered (rev 54; status: 19.6) |""",
"""in progress: round 9/10 delivered (rev 55; status: 19.6) |""")

p.edit("ARCHITECTURE.md", "19.5 Round 9 delivered text",
"""  * **Tests:** `n298`–`n299` (scripted tests or `--check` verification; REPL rollback & inspection).
""",
"""  * **Tests:** `n298`–`n299` (scripted tests or `--check` verification; REPL rollback & inspection). Delivered as REPL transcripts in `tests/repl/` run by `tools/run_repl_tests.py` (see section 12): n298 (`?mm`, `?mm.sym`, `:complete`, `:modules`), n299 (failed import chain and failed `:load` roll back; `:reset`). Also delivered, beyond the plan text: the `:complete <line>` command (needed to test Tab completion without a terminal), the `:load` rollback, the `:reset` main-module guard.
""")

p.edit("ARCHITECTURE.md", "19.6 status board row 9",
"""| 9 | `mod-9-repl` | planned | n298–n299 | Files: `16, 17, 19, 21, 24, ARCHITECTURE.md` |""",
"""| 9 | `mod-9-repl` | delivered (rev 55, base `d47e179`) — not yet run by the maintainer (expected: `run_tests.py` still 227 tests; `python3 tools/run_repl_tests.py --nash <binary>`: 2 tests; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n298–n299 (`tests/repl/`) | Files: `16, 17, 19, 21, 24, ARCHITECTURE.md` (+ new `tools/run_repl_tests.py`, `tests/repl/`); `moduleMemberNames` / `completeModuleName` (19), `inspectModule` / `inspectModuleMember` / `printModulesTable` / `moduleAliasNames` / `moduleBindingNotes` / `printTypeInfo` (21), commands `:modules` and `:complete` (24); `TcSnapshot.curReexports` (21, mirrors `ModuleInfo.reexports`); `:load` rollback and `:reset` guard (24); `from` / `include` / `export` in `NashKeywords` (16); no new `TypeChecker` / `TypeScope` field; known gaps: see the Round 9 notes below |""")

p.edit("ARCHITECTURE.md", "19.6 Round 9 notes",
"""### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)
""",
"""**Round 9 notes (rev 55).**
* Completion (19): `alias.<Tab>` uses `lookupModuleAlias` first (a local variable of that name shadows the alias), then enum types, then the receiver's methods, as before. `moduleMemberNames(mods)` is the single list of exported names (`exportScope(m)` syms and overloads, `m.types`, `m.genericTypes`, `m.genericProcs`); `?alias` and `:modules` (21) use the same tables. `completeModuleName` follows `resolveImportPath`: `./x` / `../x` only the importing file's directory (the working directory in the REPL), an absolute prefix is listed as typed, anything else searches every `importSearchDirs(tc)` directory. Quoted paths (`import "lib/x`) still use the file completion of strings.
* The ghost hint (20) calls `getCompletions` on every key press, so `import ` + nothing typed offers the first module of the search path as a hint; `completeModuleName` only reads directories (no process).
* Introspection (21): `?alias.member` looks at proc candidates first (`collectModuleProcCandidates`), then `lookupQualifiedSym`, then module types, generic types and generic procs; private object fields (`ObjectFieldDef.isPrivate`) are hidden. A name that is not exported prints `Module 'm' does not export 'x'.` on stderr and does not fall through to the expression check.
* Rollback: `TcSnapshot` now copies `curModule.reexports` (the known gap of the Round 7 notes). The other `ModuleInfo` tables of the REPL's own module (`types`, `genericTypes`, `genericProcs`, `exports`, `ownTypeNames`) are NOT rolled back: nobody imports the REPL module, so they are only visible through `?` of itself. A module created by a failed import lives only in the copy of `tc.modules` that the snapshot holds, so it disappears with the restore; `tc.loadedModules` / `loadingStack` are restored as before. `:load` now restores after a `NashCompileError` (parse, type check, import errors); a runtime error of the loaded file does not roll back (the VM state is consistent with the checker then).
* `:reset` calls `registerMainModule("")` when `newTypeChecker()` returns a checker without `curModule` (`snapshot()` dereferences it). If `newTypeChecker` already registers one, nothing changes.
* Tests: n298 / n299 run through `tools/run_repl_tests.py` because they need stdin; they assume the REPL also works with a piped stdin (non-tty branch of `evalReplInput`) and that `nash` without arguments starts it (otherwise pass the needed flag with `--arg`). Their expected files list lines in order (exact, `~` substring, `NOT:`) so unrelated output does not break them.
* Known gaps: `from M import <Tab>` / `import M except <Tab>` do not complete the names of `M`; `export <Tab>` completes files, not the imported aliases; `ManualSource` (22) is not updated yet (mod-10); a module whose body fails at RUN time stays registered in `tc.loadedModules` (the VM already ran part of it), so a second `import` of it in the REPL is a no-op; `:modules` does not show which names an `except` / `from` filter hides, only the filter text.
* Next is Round 10 (`mod-10-polish`): regenerate `interfaces.txt` (new procs in `19` and `21`), then provide `22, tools/check_sync.py, ARCHITECTURE.md`; the manual must also describe `:modules`, `?mod`, `?mod.sym` and `:complete`.

### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)
""")

p.run()
