#!/usr/bin/env python3
"""
Round 9 of the module system (ARCHITECTURE.md section 19): `mod-9-repl` - REPL integration.

  * `alias.<Tab>` offers the exported symbols, procs and types of an imported module (19)
  * `import <Tab>` / `include <Tab>` / `from <Tab>` complete module files and directories along `importSearchDirs` (19)
  * `?alias` shows the module file and its exports, `?alias.sym` inspects one export (21)
  * `:modules` / `%modules` list the imported modules, their aliases and the loaded files (16, 21, 24)
  * `from` / `include` / `export` / `as` are highlighted, module aliases are coloured in `alias.sym` (16, 17)
  * `TcSnapshot` also copies `ModuleInfo.reexports`; `:reset` registers the main module again (21, 24)
  * tests n298-n299 (+ helper modules in tests/new/lib/) and the documentation (section 13, 14.9, 19.5, 19.6)

base commit seen by the author: d47e179 (branch dev-import_namespace)

Run from the repository root:  python3 tools/patch_mod-9-repl.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-9-repl",
          title="REPL integration of the module system: completion, ?mod, :modules, TcSnapshot",
          requires=[])

# ======================================================================
# src/16_runner_docs.nim : keyword list of the highlighter / completion, REPL command lists
# ======================================================================
p.edit("src/16_runner_docs.nim", "highlight / complete the module statements `from`, `include`, `export`",
r"""    "and", "or", "not", "div", "mod", "fromJson"
  ]
""",
r"""    "and", "or", "not", "div", "mod", "fromJson",
    "from", "include", "export"
  ]
""")

p.edit("src/16_runner_docs.nim", "`:modules` in the colon command list",
r""":edit", ":clear", ":cls", ":pwd", ":cd", ":ls", ":reset", ":ast"
  ]
""",
r""":edit", ":clear", ":cls", ":pwd", ":cd", ":ls", ":reset", ":ast", ":modules"
  ]
""")

p.edit("src/16_runner_docs.nim", "`%modules` in the magic command list",
r""""%pwd", "%cd", "%ls", "%reset", "%ast"
  ]
""",
r""""%pwd", "%cd", "%ls", "%reset", "%ast", "%modules"
  ]
""")

# ======================================================================
# src/17_repl_highlight.nim : `as` inside import statements, module aliases before a dot
# ======================================================================
p.edit("src/17_repl_highlight.nim", "importLike flag for the contextual keyword `as`",
r"""  var i = 0
  while i < line.len:
    let c = line[i]
    if c == '#':
      result.add(CFgGray & CItalic & line[i .. ^1] & CReset)
""",
r"""  # `as` is a keyword only inside import-like statements (it is not in NashKeywords)
  let importLike = trimmed.startsWith("import ") or trimmed.startsWith("from ") or
                   trimmed.startsWith("include ") or trimmed.startsWith("export ")
  var i = 0
  while i < line.len:
    let c = line[i]
    if c == '#':
      result.add(CFgGray & CItalic & line[i .. ^1] & CReset)
""")

p.edit("src/17_repl_highlight.nim", "colour `as` and module aliases (`alias.sym`)",
r"""      if word in NashKeywords:
        result.add(CBold & CBlue & word & CReset)
      elif word in ["true", "false", "result"]:
""",
r"""      if word in NashKeywords or (importLike and word == "as"):
        result.add(CBold & CBlue & word & CReset)
      elif not tc.isNil and not tc.curModule.isNil and i < line.len and line[i] == '.' and
           tc.curModule.moduleAliases.hasKey(word):
        result.add(CBold & CCyan & word & CReset)
      elif word in ["true", "false", "result"]:
""")

# ======================================================================
# src/19_completion.nim : module export lists, `alias.<Tab>`, `import <Tab>`
# ======================================================================
p.edit("src/19_completion.nim", "module completion helpers (before the `!cmd` section)",
r"""# ---- `!cmd` / `!?cmd` completion ----
""",
r"""# ---- module completion (`alias.<Tab>`, `import <Tab>`) ----
# CONTRACT(08,11->19,21): the export lists below read `exportScope(m)` and `ModuleInfo.types` / `genericTypes` /
# `genericProcs` (08); `importSearchDirs` (11) gives the directories that `import <Tab>` searches.
proc isPlainIdent(s: string): bool =
  if s.len == 0 or s[0] in {'0'..'9'}: return false
  for c in s:
    if c notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}: return false
  true

# hidden loop variables (`_for_tN`) and instantiated generics (`Box[int]`) are not user-facing names
proc isHiddenExportName(n: string): bool =
  n.len == 0 or n.startsWith("_for_t") or '[' in n

# values, procs and enum constants exported by `m`
proc moduleSymNames(m: ModuleInfo): seq[string] =
  if m.isNil: return @[]
  let es = exportScope(m)
  if es.isNil: return @[]
  for n, info in es.syms:
    if isHiddenExportName(n): continue
    if info.isEnumConst and $info.typ in ["Month", "WeekDay"]: continue   # built-in constants seeded into every module
    if n notin result: result.add(n)
  for n, _ in es.overloads:
    if not isHiddenExportName(n) and n notin result: result.add(n)
  result.sort()

proc moduleTypeNames(m: ModuleInfo): seq[string] =
  if m.isNil: return @[]
  for n, _ in m.types:
    if not isHiddenExportName(n) and n notin NashBuiltinTypes: result.add(n)
  result.sort()

proc moduleGenericTypeNames(m: ModuleInfo): seq[string] =
  if m.isNil: return @[]
  for n, _ in m.genericTypes:
    if not isHiddenExportName(n): result.add(n)
  result.sort()

proc moduleGenericProcNames(m: ModuleInfo): seq[string] =
  if m.isNil: return @[]
  for n, _ in m.genericProcs:
    if not isHiddenExportName(n): result.add(n)
  result.sort()

# everything `alias.<name>` can name: symbols, procs, types, generic types and generic procs
proc moduleExportNames(m: ModuleInfo): seq[string] =
  for n in moduleSymNames(m): result.add(n)
  for n in moduleTypeNames(m):
    if n notin result: result.add(n)
  for n in moduleGenericTypeNames(m):
    if n notin result: result.add(n)
  for n in moduleGenericProcNames(m):
    if n notin result: result.add(n)
  result.sort()

# The module path being typed after `import` / `include` / `from` (`body` = the line without leading blanks,
# `offset` = its index in the whole line). start < 0: the cursor is not at a module path
# (after `as`, `except`, `from M import`, or in another statement).
proc importPathContext(body: string, offset: int): tuple[start: int, prefix: string] =
  var kwLen = 0
  for kw in ["import ", "include ", "from "]:
    if body.startsWith(kw):
      kwLen = kw.len
      break
  if kwLen == 0: return (-1, "")
  var itemStart = kwLen
  let comma = body.rfind(',')
  if comma >= kwLen: itemStart = comma + 1
  while itemStart < body.len and body[itemStart] == ' ': inc itemStart
  var item = body[itemStart .. ^1]
  if item.len > 0 and item[0] == '"':
    item = item[1 .. ^1]
    inc itemStart
  if ' ' in item or '"' in item: return (-1, "")
  (offset + itemStart, item)

# Module names that `import <prefix>` can resolve: `.nash` / `.nsh` files (without extension), directories (with a
# trailing `/`) and package directories (`pkg/pkg.nash` -> `pkg`), in every directory of `importSearchDirs` (11).
proc completeModuleNames(tc: TypeChecker, prefix: string): seq[string] =
  var dirPart = ""
  var basePrefix = prefix
  let slash = prefix.rfind('/')
  if slash >= 0:
    dirPart = prefix[0 .. slash]
    basePrefix = prefix[slash + 1 .. ^1]
  var dirs: seq[string]
  if dirPart.startsWith("/"):
    dirs.add(dirPart)
  else:
    var roots: seq[string]
    try:
      roots = importSearchDirs(tc)
    except CatchableError:
      roots = @[getCurrentDir()]
    for r in roots:
      dirs.add(if dirPart.len == 0: r else: r / dirPart)
  for d in dirs:
    if not dirExists(d): continue
    try:
      for kind, path in walkDir(d):
        let name = extractFilename(path)
        if name.startsWith(".") and not basePrefix.startsWith("."): continue
        if kind in {pcDir, pcLinkToDir}:
          if not name.startsWith(basePrefix): continue
          let asDir = dirPart & name & "/"
          if asDir notin result: result.add(asDir)
          if fileExists(path / (name & ".nash")) or fileExists(path / (name & ".nsh")):
            let asPkg = dirPart & name
            if asPkg notin result: result.add(asPkg)
        else:
          var stem = ""
          if name.endsWith(".nash"): stem = name[0 ..< name.len - 5]
          elif name.endsWith(".nsh"): stem = name[0 ..< name.len - 4]
          if stem.len > 0 and stem.startsWith(basePrefix):
            let asFile = dirPart & stem
            if asFile notin result: result.add(asFile)
    except OSError:
      discard
  result.sort()

# ---- `!cmd` / `!?cmd` completion ----
""")

p.edit("src/19_completion.nim", "module paths after import / include / from",
r"""  # Inside quotes -> file path completion if it looks like a path
""",
r"""  # 2b. Module paths after `import` / `include` / `from`; `import <Tab>` lists every module of the search path
  if not tc.isNil:
    let imp = importPathContext(trimmedHead, leadLen)
    if imp.start >= 0:
      return (imp.start, completeModuleNames(tc, imp.prefix))

  # Inside quotes -> file path completion if it looks like a path
""")

p.edit("src/19_completion.nim", "`alias.<Tab>` offers the exports of an imported module",
r"""      var candidates: seq[string]
      if recvName in tc.types and tc.types[recvName].kind == tkEnum:
""",
r"""      var candidates: seq[string]
      var aliasMods: seq[ModuleInfo]
      if not tc.curModule.isNil and isPlainIdent(recvName):
        aliasMods = tc.lookupModuleAlias(recvName)
      if aliasMods.len > 0:
        # a module alias (not shadowed by a local variable): its exported names
        for m in aliasMods:
          for n in moduleExportNames(m):
            if n notin candidates: candidates.add(n)
      elif recvName in tc.types and tc.types[recvName].kind == tkEnum:
""")

# ======================================================================
# src/21_repl_engine.nim : TcSnapshot.reexports, help text, ?mod / ?mod.sym, :modules
# ======================================================================
p.edit("src/21_repl_engine.nim", "TcSnapshot field for ModuleInfo.reexports",
r"""    moduleAliases: Table[string, seq[ModuleInfo]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table

proc snapshot(tc: TypeChecker): TcSnapshot =
""",
r"""    moduleAliases: Table[string, seq[ModuleInfo]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    reexports: seq[ReExport] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq (an `export` that fails later)

proc snapshot(tc: TypeChecker): TcSnapshot =
""")

p.edit("src/21_repl_engine.nim", "snapshot() copies curModule.reexports",
r"""    moduleAliases: tc.curModule.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
  )
""",
r"""    moduleAliases: tc.curModule.moduleAliases, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    reexports: (if tc.curModule.isNil: @[] else: tc.curModule.reexports) # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
  )
""")

p.edit("src/21_repl_engine.nim", "restore() puts curModule.reexports back",
r"""    tc.curModule.moduleAliases = s.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
""",
r"""    tc.curModule.moduleAliases = s.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.reexports = s.reexports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable seq
""")

p.edit("src/21_repl_engine.nim", "help text: :modules and ?mod",
r"""  echo "  " & CMagenta & ":types / %types" & CReset & "  List all user-defined types (enums, objects, aliases)"
""",
r"""  echo "  " & CMagenta & ":types / %types" & CReset & "  List all user-defined types (enums, objects, aliases)"
  echo "  " & CMagenta & ":modules / %modules" & CReset & "  List imported modules, their aliases and the loaded files"
  echo "  " & CMagenta & "?mod  /  ?mod.sym" & CReset & "   Inspect an imported module or one of its exported names"
""")

p.edit("src/21_repl_engine.nim", "module introspection helpers (before inspectSymbol)",
r"""proc inspectSymbol(tc: TypeChecker, vm: VM, rawTarget: string) =
""",
r"""# ---- module introspection (`?mod`, `?mod.sym`, `:modules`) ----
# NOTE(design): these read the compile-time module tables (08) only; nothing is loaded or executed.
proc printModuleTypeBlock(label: string, t: NType) =
  echo CBold & CCyan & "Type:" & CReset & "       " & CBold & CCyan & label & CReset
  case t.kind
  of tkEnum:
    echo CBold & CCyan & "Kind:" & CReset & "       enum"
    echo CBold & CCyan & "Members:" & CReset & "    " & t.enumMembers.join(", ")
  of tkObject:
    echo CBold & CCyan & "Kind:" & CReset & "       object"
    echo CBold & CCyan & "Fields:" & CReset
    for fd in t.objFields:
      if fd.isPrivate: continue          # a private field cannot be used from the REPL
      echo "  " & CCyan & fd.name & CReset & ": " & $fd.typ
  else:
    echo CBold & CCyan & "Definition:" & CReset & " " & $t

proc moduleVarValue(vm: VM, info: SymInfo): string =
  if info.isGlobal and info.slot < vm.globals.len: valToColorStr(vm.globals[info.slot], true)
  else: "<uninit>"

# `?alias`: the file and everything the module exports
proc printModuleInfo(vm: VM, alias: string, mods: seq[ModuleInfo]) =
  for m in mods:
    let es = exportScope(m)
    echo CBold & CCyan & "Module:" & CReset & "     " & CBold & CYellow & alias & CReset &
         (if m.shortName != alias: CDim & "  (" & m.shortName & ")" & CReset else: "")
    echo CBold & CCyan & "File:" & CReset & "       " & m.absPath
    var procs, vars, consts: seq[string]
    if not es.isNil:
      for n in moduleSymNames(m):
        if n in es.overloads or (n in es.syms and symIsProc(es.syms[n])): procs.add(n)
        elif n in es.syms and es.syms[n].isEnumConst: consts.add(n)
        elif n in es.syms: vars.add(n)
    let tnames = moduleTypeNames(m)
    let gtypes = moduleGenericTypeNames(m)
    let gprocs = moduleGenericProcNames(m)
    if procs.len > 0:
      echo CBold & CCyan & "Procs:" & CReset
      for n in procs:
        var sigs: seq[string]
        for c in collectModuleProcCandidates(@[m], n): sigs.add($c.typ)
        if sigs.len == 0 and n in es.syms: sigs.add($es.syms[n].typ)
        for sg in sigs: echo "  " & CYellow & n & CReset & ": " & sg
    if vars.len > 0:
      echo CBold & CCyan & "Variables:" & CReset
      for n in vars:
        let info = es.syms[n]
        echo "  " & (if info.mutable: "var " else: "let ") & CBold & n & CReset & ": " & CCyan & $info.typ & CReset &
             " = " & moduleVarValue(vm, info)
    if consts.len > 0:
      echo CBold & CCyan & "Enum values:" & CReset & "  " & consts.join(", ")
    if tnames.len > 0:
      echo CBold & CCyan & "Types:" & CReset
      for n in tnames:
        let t = m.types[n]
        let kindStr = if t.kind == tkEnum: "enum" elif t.kind == tkObject: "object" else: $t
        echo "  " & CCyan & n & CReset & ": " & kindStr
    if gtypes.len > 0:
      echo CBold & CCyan & "Generic types:" & CReset & " " & gtypes.join(", ")
    if gprocs.len > 0:
      echo CBold & CCyan & "Generic procs:" & CReset & " " & gprocs.join(", ")
    for r in m.reexports:
      if r.modInfo.isNil: continue
      echo CBold & CCyan & "Re-exports:" & CReset & "   " & r.modInfo.shortName &
           (if r.excluded.len > 0: " except " & r.excluded.join(", ") else: "")
    if procs.len + vars.len + consts.len + tnames.len + gtypes.len + gprocs.len == 0:
      echo CDim & "(no exported names)" & CReset
    else:
      echo CDim & "Use ?" & alias & ".<name> for details." & CReset

# `?alias.member` / `?alias.Enum.member`; returns false when the module exports no such name
proc inspectModuleMember(tc: TypeChecker, vm: VM, alias: string, mods: seq[ModuleInfo], member: string): bool =
  let dot = member.find('.')
  let first = if dot >= 0: member[0 ..< dot] else: member
  let rest = if dot >= 0: member[dot + 1 .. ^1] else: ""
  let qual = alias & "." & member
  if rest.len > 0:
    let (okEnum, et) = lookupModuleType(mods, first)
    if okEnum and et.kind == tkEnum and rest in et.enumMembers:
      echo CBold & CCyan & "Enum Value:" & CReset & " " & CMagenta & qual & CReset & " (type = " & $et & ")"
      return true
    return false
  var found = false
  for c in collectModuleProcCandidates(mods, first):
    if not found:
      echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & qual & CReset
    found = true
    echo CBold & CCyan & "Signature:" & CReset & "  " & $c.typ
  let (okSym, info) = lookupQualifiedSym(tc, mods, first)
  if okSym and not symIsProc(info):
    found = true
    if info.isEnumConst:
      echo CBold & CCyan & "Enum Value:" & CReset & " " & CMagenta & qual & CReset &
           " (ord = " & $info.slot & ", type = " & $info.typ & ")"
    else:
      echo CBold & CCyan & "Variable:" & CReset & "   " & (if info.mutable: "var " else: "let ") & CBold & qual & CReset
      echo CBold & CCyan & "Type:" & CReset & "       " & CCyan & $info.typ & CReset
      echo CBold & CCyan & "Value:" & CReset & "      " & moduleVarValue(vm, info)
  let (okType, t) = lookupModuleType(mods, first)
  if okType:
    found = true
    printModuleTypeBlock(qual, t)
  if not lookupModuleGenericType(mods, first).isNil:
    found = true
    echo CBold & CCyan & "Generic type:" & CReset & " " & CCyan & qual & CReset
  let gps = collectModuleGenericProcs(mods, first)
  if gps.len > 0:
    found = true
    echo CBold & CCyan & "Generic proc:" & CReset & "  " & CBold & CYellow & qual & CReset &
         CDim & "  (" & $gps.len & " template(s))" & CReset
  found

# `:modules`: what this session imported (the REPL module's bindings) and every file loaded so far
proc printModulesTable(tc: TypeChecker) =
  if tc.curModule.isNil:
    echo CDim & "No modules loaded." & CReset
    return
  let cm = tc.curModule
  if cm.activeImports.len == 0:
    echo CDim & "No modules imported in this session." & CReset
  else:
    echo CBold & alignLeft("Alias", 16) & alignLeft("Module", 16) & alignLeft("Unqualified names", 30) & "File" & CReset
    echo CDim & "-".repeat(76) & CReset
    for b in cm.activeImports:
      let m = b.modInfo
      if m.isNil: continue
      let shownAlias = if b.alias.len > 0: b.alias else: m.shortName
      var vis = "all"
      if b.isNilImport: vis = "none (qualified only)"
      elif b.isFrom: vis = "only " & b.allowed.join(", ")
      elif b.excluded.len > 0: vis = "all except " & b.excluded.join(", ")
      if vis.len > 28: vis = vis[0 ..< 25] & "..."
      echo CBold & alignLeft(shownAlias, 16) & CReset & CCyan & alignLeft(m.shortName, 16) & CReset &
           alignLeft(vis, 30) & m.absPath
  var paths: seq[string]
  for path, m in tc.modules:
    if m != cm and path.len > 0: paths.add(path)
  paths.sort()
  if paths.len > 0:
    echo ""
    echo CBold & CCyan & "Loaded modules (" & $paths.len & "):" & CReset
    for path in paths: echo "  " & path

proc inspectSymbol(tc: TypeChecker, vm: VM, rawTarget: string) =
""")

p.edit("src/21_repl_engine.nim", "?mod and ?mod.sym before the other lookups",
r"""  var foundAny = false

  for doc in BuiltinDocs:
""",
r"""  # An imported module: `?m` lists its exports, `?m.sym` inspects one of them. A local variable named like the
  # module shadows it (lookupModuleAlias checks that), then the normal lookups below apply.
  if not tc.curModule.isNil:
    let dot = name.find('.')
    let head = if dot > 0: name[0 ..< dot] else: name
    if isPlainIdent(head):
      let mods = tc.lookupModuleAlias(head)
      if mods.len > 0:
        if dot < 0:
          printModuleInfo(vm, head, mods)
        else:
          let member = name[dot + 1 .. ^1].strip()
          if not inspectModuleMember(tc, vm, head, mods, member):
            stderr.writeLine(CRed & "Module '" & head & "' has no exported symbol, proc or type '" & member & "'." & CReset)
        return

  var foundAny = false

  for doc in BuiltinDocs:
""")

# ======================================================================
# src/24_repl_loop.nim : `:modules`, `:reset` keeps a main module
# ======================================================================
p.edit("src/24_repl_loop.nim", ":modules / %modules command",
r"""      of ":pwd":
        echo getCurrentDir()
""",
r"""      of ":modules", ":mods":
        printModulesTable(tc)
      of ":pwd":
        echo getCurrentDir()
""")

p.edit("src/24_repl_loop.nim", ":reset registers the main module like runScript does",
r"""      of ":reset":
        tc = newTypeChecker()
        vm = newVM(tc, vm.scriptArgs)
""",
r"""      of ":reset":
        tc = newTypeChecker()
        tc.registerMainModule("")   # same sequence as runScript (16): a TypeChecker needs a current module
        vm = newVM(tc, vm.scriptArgs)
""")

# ======================================================================
# tests: n298 (exports of a strict module), n299 (re-exported names) + helper modules
# ======================================================================
p.new_file("tests/new/lib/m298_geo.nash", "helper for n298: a strict module (one `*` => only starred names are exported)",
r"""# helper for n298 (never run directly)
type
  Pt* = object
    x*: int
    y*: int
  Color* = enum
    cRed, cGreen

var origin* = 10

proc add298*(a, b: int): int = a + b
proc dbl298*(a: int): int = a * 2
proc hidden298(a: int): int = a + 1000
""")

p.new_file("tests/new/n298_module_exports.nash", "n298: the export table that `?m` and `m.<Tab>` list",
r"""# n298: exported procs, variables, object types and enums of a strict module, used through an alias
import lib/m298_geo as g
echo g.add298(2, 3)
echo g.origin
g.origin = 15
echo g.dbl298(g.origin)
let p = g.Pt(x: 1, y: 2)
echo p.x + p.y
echo g.Color.cGreen
""")

p.new_file("tests/new/n298_module_exports.expected", "expected output of n298",
r"""5
10
30
3
cGreen
""")

p.new_file("tests/new/lib/m299_base.nash", "helper for n299: the module that is re-exported",
r"""# helper for n299 (never run directly)
proc base299*(n: int): int = n + 1
proc secret299(n: int): int = n
""")

p.new_file("tests/new/lib/m299_top.nash", "helper for n299: a strict module that re-exports m299_base",
r"""# helper for n299 (never run directly)
import m299_base
export m299_base

proc top299*(n: int): int = base299(n) * 10
""")

p.new_file("tests/new/n299_module_reexport.nash", "n299: names forwarded by `export` are visible through the importer's alias",
r"""# n299: `?t` / `t.<Tab>` list the forwarded names of m299_base too; here they are called through the alias
import lib/m299_top as t
echo t.top299(4)
echo t.base299(4)
""")

p.new_file("tests/new/n299_module_reexport.expected", "expected output of n299",
r"""50
5
""")

# ======================================================================
# ARCHITECTURE.md
# ======================================================================
p.edit("ARCHITECTURE.md", "revision number",
r"""**Revision 54** (2026-12-04). History:""",
r"""**Revision 55** (2026-12-04). History:""")

p.edit("ARCHITECTURE.md", "history entry rev 55",
r"""242 builtins typed, 248 documented rows).
> Audience:""",
r"""242 builtins typed, 248 documented rows).
rev 55 = modules round 9 `mod-9-repl`: REPL integration: `alias.<Tab>` completes the exported names of an imported module, `import` / `include` / `from <Tab>` complete module files and directories along `importSearchDirs`, `?alias` / `?alias.sym` inspect a module or one of its exports, `:modules` / `%modules` list the imported modules and the loaded files, `from` / `include` / `export` / `as` are highlighted and a module alias before a dot is coloured, `TcSnapshot` also copies `ModuleInfo.reexports`, `:reset` registers the main module again (13, 16, 17, 19, 21, 24; 19.6); tests n298–n299 added (expected: 229 tests = 227 + 2 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows; the REPL commands themselves are checked by hand, see section 13).
> Audience:""")

p.edit("ARCHITECTURE.md", "section 13: how to check the module REPL features by hand",
r"""RULE: a change that adds or alters syntax, a REPL command or a key binding
  updates `ManualSource` in the same patch. Keep its lines within 78 columns (the pager counts lines, not wrapped rows).
""",
r"""RULE: a change that adds or alters syntax, a REPL command or a key binding
  updates `ManualSource` in the same patch. Keep its lines within 78 columns (the pager counts lines, not wrapped rows).
* Done (mod-9): module support in the REPL (details: 19.6, Round 9 notes): `alias.<Tab>` (exports of an imported module, `moduleExportNames`, 19),
  `import <Tab>` / `include <Tab>` / `from <Tab>` (`completeModuleNames`, 19), `?alias` / `?alias.sym` (`printModuleInfo`, `inspectModuleMember`, 21),
  `:modules` / `%modules` (`printModulesTable`, 21), highlighting of `from` / `include` / `export` / `as` and of module aliases (16, 17).
  Like `!cmd` completion they cannot be covered by `run_tests.py` (it only runs scripts); n298–n299 test the export tables they read. Check by
  hand in a directory that has `lib/m.nash` with a few `*` exports: `import lib/m as m` then `m.<Tab>`, `?m`, `?m.<name>`, `:modules`, `%modules`;
  `import <Tab>`, `import lib/<Tab>`, `from lib/<Tab>`; `import nosuch` (error) then `:modules` (unchanged); `import m2, nosuch` where `m2` is a
  valid module (error, then `:modules` must not list `m2` and `m2.x` must be unknown); `:reset` then `:modules` ("No modules imported").
""")

p.edit("ARCHITECTURE.md", "work board: round 9 delivered",
r"""in progress: round 8/10 delivered (rev 54; status: 19.6) |""",
r"""in progress: round 9/10 delivered (rev 55; status: 19.6) |""")

p.edit("ARCHITECTURE.md", "19.5 Round 9: what was delivered",
r"""  * **Tests:** `n298`–`n299` (scripted tests or `--check` verification; REPL rollback & inspection).
""",
r"""  * **Tests:** `n298`–`n299` (scripted tests or `--check` verification; REPL rollback & inspection). Delivered as n298 (exports of a strict module through an alias: proc, variable read/write, object type, enum) and n299 (names forwarded by `export` are visible through the importer's alias); the REPL commands cannot be driven by `run_tests.py`, so the rollback and the inspection are checked by hand (checklist in section 13).
""")

p.edit("ARCHITECTURE.md", "19.6 status board row 9",
r"""| 9 | `mod-9-repl` | planned | n298–n299 | Files: `16, 17, 19, 21, 24, ARCHITECTURE.md` |""",
r"""| 9 | `mod-9-repl` | delivered (rev 55, base `d47e179`) — (expected: 229 tests = 227 + 2 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows; not yet run by the maintainer) | n298–n299 | Files: `16, 17, 19, 21, 24, ARCHITECTURE.md` (+ helper modules in `tests/new/lib/`); `alias.<Tab>` / `import <Tab>` (`moduleExportNames`, `importPathContext`, `completeModuleNames`, 19), `?alias` / `?alias.sym` / `:modules` (`printModuleInfo`, `inspectModuleMember`, `printModulesTable`, 21, 24), `from` / `include` / `export` in `NashKeywords` and the `:modules` / `%modules` entries (16), `as` and alias colouring (17); `TcSnapshot.reexports` (21); `:reset` calls `registerMainModule("")` (24); no new `TypeChecker` / `TypeScope` field; known gaps: see the Round 9 notes below |""")

p.edit("ARCHITECTURE.md", "Round 9 notes (before 19.7)",
r"""### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)
""",
r"""**Round 9 notes (rev 55).**
* Completion (19). `alias.<Tab>`: when the word before the dot is a module alias (`lookupModuleAlias`, so a local variable of that name shadows it) the candidates are `moduleExportNames(m)` of every module bound to the alias: exported values, procs, enum constants, types, generic types and generic procs (`exportScope(m)`, `ModuleInfo.types` / `genericTypes` / `genericProcs`, so `*` visibility and re-exports apply). Hidden: `_for_tN`, instantiated generics (`Box[int]`), the built-in `Month` / `WeekDay` constants and the built-in type names. `m.Color.<Tab>` still goes through the old enum branch (enum types live in the global `tc.types`).
* `import <Tab>`, `include <Tab>`, `from <Tab>` (`importPathContext`, `completeModuleNames`): after the statement word (and after each `,`, inside optional quotes) every directory of `importSearchDirs(tc)` is listed: `.nash` / `.nsh` files without extension, directories with a trailing `/`, and a directory `pkg/` that holds `pkg/pkg.nash` also as `pkg`. A typed `dir/` prefix descends into `dir` of every search directory; an absolute prefix is listed as is. No completion after `as`, `except`, or in `from M import <names>`. An empty prefix lists all modules (so the ghost hint may show the first one).
* Introspection (21). `?alias` prints the file and the exports grouped as procs (one line per overload), variables (with the current value), enum values, types, generic types/procs and re-exports; `?alias.name` shows the procedure overloads, the variable or enum value, the type (private object fields are not shown) or the generic type/proc; `?alias.Enum.member` shows an enum member. Both use only compile-time tables (`collectModuleProcCandidates`, `lookupQualifiedSym`, `lookupModuleType`, `lookupModuleGenericType`, `collectModuleGenericProcs`); a name the module does not export is an error line on stderr.
* `:modules` / `%modules` (alias `:mods`): the REPL module's `activeImports` as a table (alias, module, which names are visible unqualified: all / only a, b / all except a, b / none, file) and the other files in `tc.modules`. It lists what the session has bound, not a global registry; the main module itself is not listed.
* `TcSnapshot` (21). Checked by reading `evalReplInput` / `snapshot` / `restore`: a failing `import a, b` (a loads, b is missing or fails to type-check) restores `tc.modules`, `loadedModules`, `loadingStack`, `dirStack`, `curFile`, the scope fields and the REPL module's `activeImports` / `moduleAliases`, so a retry loads `a` again and `a` is not bound. The one gap Round 7 recorded is fixed: `ModuleInfo.reexports` of the REPL module (a `ref` object that the snapshot copies by reference) is now copied and restored (`TcSnapshot.reexports`). Not copied (not verified, no known failure): the other mutable fields of the REPL module's `ModuleInfo` (`types`, `genericTypes`, `genericProcs`, `ownTypeNames`, `convs`), which a failed `type` / generic declaration in the REPL may leave behind; if that shows up, mirror them the same way (CONTRACT comment, `snapshot`, `restore`). Statements of an imported module run only after the whole check succeeded, so a failed check leaves nothing in the VM.
* `:reset` (24) now calls `tc.registerMainModule("")` after `newTypeChecker()` (the sequence of `runScript`, 16): `snapshot` dereferences `tc.curModule`, which would be nil in a checker without a main module. The maintainer should confirm that the REPL start-up in `nash.nim` does the same.
* Highlighting (16, 17): `from`, `include`, `export` are in `NashKeywords` (so they are also offered by the general completion); `as` is coloured as a keyword only on a line that starts with `import` / `from` / `include` / `export`; a word that is a key of `curModule.moduleAliases` and is followed by `.` is coloured like a type name. `:modules` / `%modules` are in the command lists (Tab completion).
* Tests: `run_tests.py` only runs scripts, so the REPL commands have no automatic test (like `!cmd` completion); n298 / n299 check the export tables that completion and `?alias` read (strict module through an alias, enum and object type, forwarded names). Manual checklist: section 13. n298 / n299 need the helper modules `tests/new/lib/m298_geo.nash`, `m299_base.nash`, `m299_top.nash`.
* Known gaps: `from M import <Tab>` does not complete the names of `M`; `export <Tab>` and `import a as <Tab>` offer nothing; `?m` of an alias bound to two modules prints both; names of types come from `ModuleInfo.types`, so a type that only exists in the global registry (`tc.types`) is not listed; the `:full_help` manual (22) does not mention `:modules`, `?m`, `m.<Tab>` or `import <Tab>` yet.
* Next is Round 10 (`mod-10-polish`): regenerate `interfaces.txt` (new helpers in `19`: `isPlainIdent`, `isHiddenExportName`, `moduleSymNames`, `moduleTypeNames`, `moduleGenericTypeNames`, `moduleGenericProcNames`, `moduleExportNames`, `importPathContext`, `completeModuleNames`; in `21`: `printModuleTypeBlock`, `moduleVarValue`, `printModuleInfo`, `inspectModuleMember`, `printModulesTable`), then provide `22, tools/check_sync.py, ARCHITECTURE.md`. The manual text for the module system must also cover the REPL side of this round (`:modules`, `?m`, `?m.sym`, `m.<Tab>`, `import <Tab>`; rule of section 13).

### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)
""")

p.run()
