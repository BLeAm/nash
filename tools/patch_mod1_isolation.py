#!/usr/bin/env python3
"""
mod-1-isolation — Modules round 1 (ARCHITECTURE.md section 19): per-module isolation & lookup funnel.

  * ModuleInfo / ImportBinding (08); TypeScope.homeModule links a module's top-level scope to its ModuleInfo.
  * skImport (11) type-checks every imported file inside its own ModuleInfo scope (not tc.globalScope),
    then registers it in the importer's activeImports / moduleAliases.
  * lookupSym (08) and collectProcCandidates (10): local scope chain first, then the direct imports.
  * TcSnapshot (21) mirrors the new TypeChecker fields; runScript/checkScript (16) register the main module.
  * Tests n270-n271; ARCHITECTURE.md rev 47 (history, 14.9, 19.6).

Run from the repository root:
    python3 tools/patch_mod1_isolation.py --dry-run
    python3 tools/patch_mod1_isolation.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-1-isolation",
          title="modules round 1: per-module isolation (ModuleInfo) + lookup funnel through activeImports",
          requires=["docs-modules-plan"])

# base commit seen by the author: d6bb966 (branch dev-import_namespace)

# ---------------------------------------------------------------------------------------------
# 08_typechecker_core.nim — types
# ---------------------------------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "ModuleInfo / ImportBinding types + TypeScope.homeModule",
"""  TypeScope = ref object
    syms: Table[string, SymInfo]
""",
"""  # NOTE(design): one ModuleInfo per compiled file (section 19.2). No new TypeKind/ValKind (R9): module
  # symbols keep their flat global slots in vm.globals; ModuleInfo only controls compile-time visibility.
  ModuleInfo = ref object
    absPath: string                      # "" for the REPL / an unnamed main script
    shortName: string                    # splitFile(absPath).name
    scope: TypeScope                     # the module's top level (== tc.globalScope while it is checked)
    exports: TypeScope                   # filled by mod-4-export-star (nil until then)
    types: Table[string, NType]          # mod-3; until then types stay in tc.types
    genericTypes: Table[string, Stmt]    # mod-3; until then tc.genericTypes
    genericProcs: Table[string, seq[Stmt]]   # mod-3; until then tc.genericProcs
    convs: seq[tuple[name: string, info: SymInfo]]   # mod-3; until then tc.convs
    hasStarExports: bool                 # mod-4
    activeImports: seq[ImportBinding]    # modules imported BY this module (direct only, in import order)
    moduleAliases: Table[string, seq[ModuleInfo]]   # alias/shortName -> modules (used from mod-2)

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
""")

p.edit("src/08_typechecker_core.nim", "TypeChecker: modules + curModule",
"""    loadedModules: Table[string, bool]
    loadingStack: seq[string]
""",
"""    loadedModules: Table[string, bool]
    loadingStack: seq[string]
    modules: Table[string, ModuleInfo]   # every compiled module by absPath (19.2)
    curModule: ModuleInfo                # INVARIANT: never nil; curModule.scope == globalScope
""")

# ---------------------------------------------------------------------------------------------
# 08 — lookup funnel
# ---------------------------------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "lookupSym: local scope chain first, then the direct imports",
"""proc lookupSym(s: TypeScope, name: string): (bool, SymInfo) =
  var cur = s
  while not cur.isNil:
    if name in cur.syms: return (true, cur.syms[name])
    cur = cur.parent
  (false, SymInfo())
""",
"""# CONTRACT(mod-5): the import filters live here so later rounds do not touch the lookup funnel again.
proc importAllows(b: ImportBinding, name: string): bool =
  if b.isNilImport: return false
  if b.allowed.len > 0 and name notin b.allowed: return false
  name notin b.excluded

# INVARIANT: lookup funnel (19.2) — the local scope chain first, then the DIRECT imports of the module that owns
# the chain's root scope (not transitive). Until mod-6 a later import wins over an earlier one (old behaviour).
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
      let ms = imps[i].modInfo.scope
      if name in ms.syms and imps[i].importAllows(name): return (true, ms.syms[name])
  (false, SymInfo())
""")

# ---------------------------------------------------------------------------------------------
# 08 — ModuleInfo helpers + main module in newTypeChecker
# ---------------------------------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "ModuleInfo helpers",
"""proc newTypeChecker(baseDir = getCurrentDir()): TypeChecker =
  let g = newScope()
""",
"""# A fresh module context. Without `scope` a new top-level scope is made and seeded with the built-in
# date/time enum constants (same as newTypeChecker's global scope).
proc newModuleInfo(absPath: string, scope: TypeScope = nil): ModuleInfo =
  let sc = if scope.isNil: newScope() else: scope
  result = ModuleInfo(absPath: absPath,
                      shortName: (if absPath.len > 0: splitFile(absPath).name else: ""),
                      scope: sc)
  sc.homeModule = result
  if scope.isNil:
    for tt in [tMonth, tWeekDay]:
      for idx, mem in tt.enumMembers:
        sc.syms[mem] = SymInfo(typ: tt, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)

# Registers `m` as a direct import of the module being checked (idempotent; diamond imports share one ModuleInfo).
proc addImportBinding(tc: TypeChecker, m: ModuleInfo) =
  if tc.curModule.isNil or m == tc.curModule: return
  for b in tc.curModule.activeImports:
    if b.modInfo == m: return
  tc.curModule.activeImports.add(ImportBinding(modInfo: m, alias: m.shortName))
  tc.curModule.moduleAliases.mgetOrPut(m.shortName, @[]).add(m)

# Names the main script's module (runner, 16).
proc registerMainModule(tc: TypeChecker, absPath: string) =
  if absPath.len == 0 or tc.curModule.isNil: return
  tc.curModule.absPath = absPath
  tc.curModule.shortName = splitFile(absPath).name
  tc.modules[absPath] = tc.curModule

proc newTypeChecker(baseDir = getCurrentDir()): TypeChecker =
  let g = newScope()
""")

p.edit("src/08_typechecker_core.nim", "newTypeChecker: main ModuleInfo owns the global scope",
"""    loadedModules: initTable[string, bool](),
    genericTypes: initTable[string, Stmt](),
    genericProcs: initTable[string, seq[Stmt]]()
  )
""",
"""    loadedModules: initTable[string, bool](),
    genericTypes: initTable[string, Stmt](),
    genericProcs: initTable[string, seq[Stmt]]()
  )
  result.curModule = newModuleInfo("", g)   # g is seeded with the date/time enum constants below
""")

# ---------------------------------------------------------------------------------------------
# 10_typechecker_expr.nim — collectProcCandidates
# ---------------------------------------------------------------------------------------------
p.edit("src/10_typechecker_expr.nim", "collectProcCandidates: remember the root scope",
"""proc collectProcCandidates(tc: TypeChecker, name: string): seq[SymInfo] =
  var cur = tc.scope
  while not cur.isNil:
""",
"""proc collectProcCandidates(tc: TypeChecker, name: string): seq[SymInfo] =
  var cur = tc.scope
  var root: TypeScope = nil
  while not cur.isNil:
""")

p.edit("src/10_typechecker_expr.nim", "collectProcCandidates: merge procs of the direct imports after the local chain",
"""      if not dup: result.add(c)
    cur = cur.parent
""",
"""      if not dup: result.add(c)
    root = cur
    cur = cur.parent
  # INVARIANT: lookup funnel (19.2) — imported procs come after every local one; a local proc with the same
  # signature shadows the imported one (sigKey de-duplication). Imported non-procs never hide procs.
  if root.isNil or root.homeModule.isNil: return
  let imps = root.homeModule.activeImports
  for i in countdown(imps.high, 0):
    if not imps[i].importAllows(name): continue
    let ms = imps[i].modInfo.scope
    var here: seq[SymInfo]
    if name in ms.overloads: here = ms.overloads[name]
    elif name in ms.syms: here = @[ms.syms[name]]
    for c in here:
      if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst: continue
      var dup = false
      for o in result:
        if sigKey(o.typ) == sigKey(c.typ): dup = true
      if not dup: result.add(c)
""")

# ---------------------------------------------------------------------------------------------
# 11_typechecker_stmt.nim — skImport isolation
# ---------------------------------------------------------------------------------------------
p.edit("src/11_typechecker_stmt.nim", "skImport: check every module in its own ModuleInfo scope",
"""      if absPath in tc.loadedModules: continue
      tc.loadedModules[absPath] = true
      tc.loadingStack.add(absPath)
      tc.dirStack.add(parentDir(absPath))
      let savedFile = tc.curFile
      tc.curFile = absPath
      let subStmts = parseProgram(readFile(absPath), absPath)
      for st in subStmts: tc.checkStmt(st)
      s.impCompiled.add((absPath, subStmts))
      tc.curFile = savedFile
      discard tc.dirStack.pop()
      discard tc.loadingStack.pop()
""",
"""      if absPath in tc.modules:              # already compiled (diamond / repeated import): bind only
        tc.addImportBinding(tc.modules[absPath])
        continue
      if absPath in tc.loadedModules: continue
      tc.loadedModules[absPath] = true
      tc.loadingStack.add(absPath)
      tc.dirStack.add(parentDir(absPath))
      # INVARIANT: an imported file is checked in its own top-level scope (19.2); it sees only its own
      # declarations, the builtins and its own imports — never the importer's symbols.
      let m = newModuleInfo(absPath)
      tc.modules[absPath] = m
      let savedFile = tc.curFile
      let savedModule = tc.curModule
      let savedGlobal = tc.globalScope
      let savedScope = tc.scope
      tc.curFile = absPath
      tc.curModule = m
      tc.globalScope = m.scope
      tc.scope = m.scope
      try:
        let subStmts = parseProgram(readFile(absPath), absPath)
        for st in subStmts: tc.checkStmt(st)
        s.impCompiled.add((absPath, subStmts))
      finally:
        tc.scope = savedScope
        tc.globalScope = savedGlobal
        tc.curModule = savedModule
        tc.curFile = savedFile
      discard tc.dirStack.pop()
      discard tc.loadingStack.pop()
      tc.addImportBinding(m)
""")

# ---------------------------------------------------------------------------------------------
# 16_runner_docs.nim — name the main module
# ---------------------------------------------------------------------------------------------
p.edit("src/16_runner_docs.nim", "runScript: register the main module",
"""proc runScript(src, path: string, scriptArgs: seq[string]): int =
  let absPath = if path.len > 0: absolutePath(path) else: ""
  let baseDir = if absPath.len > 0: parentDir(absPath) else: getCurrentDir()
  let tc = newTypeChecker(baseDir)
  if absPath.len > 0:
    tc.loadedModules[absPath] = true
    tc.loadingStack.add(absPath)
""",
"""proc runScript(src, path: string, scriptArgs: seq[string]): int =
  let absPath = if path.len > 0: absolutePath(path) else: ""
  let baseDir = if absPath.len > 0: parentDir(absPath) else: getCurrentDir()
  let tc = newTypeChecker(baseDir)
  if absPath.len > 0:
    tc.loadedModules[absPath] = true
    tc.loadingStack.add(absPath)
  tc.registerMainModule(absPath)
""")

p.edit("src/16_runner_docs.nim", "checkScript: register the main module",
"""proc checkScript(src, path: string): int =
  let absPath = if path.len > 0: absolutePath(path) else: ""
  let baseDir = if absPath.len > 0: parentDir(absPath) else: getCurrentDir()
  let tc = newTypeChecker(baseDir)
  if absPath.len > 0:
    tc.loadedModules[absPath] = true
    tc.loadingStack.add(absPath)
""",
"""proc checkScript(src, path: string): int =
  let absPath = if path.len > 0: absolutePath(path) else: ""
  let baseDir = if absPath.len > 0: parentDir(absPath) else: getCurrentDir()
  let tc = newTypeChecker(baseDir)
  if absPath.len > 0:
    tc.loadedModules[absPath] = true
    tc.loadingStack.add(absPath)
  tc.registerMainModule(absPath)
""")

# ---------------------------------------------------------------------------------------------
# 21_repl_engine.nim — TcSnapshot mirrors the new state
# ---------------------------------------------------------------------------------------------
p.edit("src/21_repl_engine.nim", "TcSnapshot: new fields",
"""    loadedModules: Table[string, bool]
    loadingStack: seq[string]
""",
"""    loadedModules: Table[string, bool]
    loadingStack: seq[string]
    globalScope: TypeScope # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    modules: Table[string, ModuleInfo] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    curModule: ModuleInfo # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    activeImports: seq[ImportBinding] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq
    moduleAliases: Table[string, seq[ModuleInfo]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
""")

p.edit("src/21_repl_engine.nim", "snapshot: capture module state",
"""    loadedModules: tc.loadedModules,
    loadingStack: tc.loadingStack
  )
""",
"""    loadedModules: tc.loadedModules,
    loadingStack: tc.loadingStack,
    globalScope: tc.globalScope, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    modules: tc.modules, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curModule: tc.curModule, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    activeImports: tc.curModule.activeImports, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
    moduleAliases: tc.curModule.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
  )
""")

p.edit("src/21_repl_engine.nim", "restore: module state first (globalScope before its tables)",
"""proc restore(tc: TypeChecker, s: TcSnapshot) =
  tc.scope = s.scope
  tc.globalScope.syms = s.globalSyms
""",
"""proc restore(tc: TypeChecker, s: TcSnapshot) =
  tc.scope = s.scope
  # INVARIANT: globalScope / curModule are restored BEFORE globalScope's tables below
  tc.globalScope = s.globalScope # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.modules = s.modules # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.curModule = s.curModule # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  if not tc.curModule.isNil:
    tc.curModule.activeImports = s.activeImports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable seq
    tc.curModule.moduleAliases = s.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
  tc.globalScope.syms = s.globalSyms
""")

# ---------------------------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------------------------
p.new_file("tests/new/lib/n270_mod.nash", "helper for n270: refers to a name only the importer declares",
"""# helper for n270 (never run directly): `secret` exists only in the importer
proc leaked(): int =
  return secret
""")

p.new_file("tests/new/n270_module_isolation.nash", "a module's top level cannot see the importer's symbols",
"""# expect-error: Undeclared identifier 'secret'
# mod-1-isolation: an imported module is checked in its own scope, not in the importer's global scope
let secret = 42
import lib/n270_mod
echo leaked()
""")

p.new_file("tests/new/lib/n271_mod.nash", "helper for n271: module with its own global and procs",
"""# helper for n271 (never run directly)
var counter = 1

proc describe(): string =
  return "mod"

proc report(): string =
  return describe()

proc getCounter(): int =
  return counter

proc bump() =
  counter = counter + 1
""")

p.new_file("tests/new/n271_module_shadowing.nash", "local declarations shadow imports without clobbering the module",
"""# mod-1-isolation: the importer's `counter` / `describe` and the module's ones are distinct symbols
var counter = 100
proc describe(): string =
  return "main"
import lib/n271_mod
# 100: the module's `var counter` no longer rebinds the importer's global
echo counter
# 1: the module's proc reads the module's own global
echo getCounter()
# main: the local scope chain wins over imports (same signature)
echo describe()
# mod: the module's proc keeps its own binding
echo report()
bump()
echo getCounter()
echo counter
""")

p.new_file("tests/new/n271_module_shadowing.expected", "expected output of n271",
"""100
1
main
mod
2
100
""")

# ---------------------------------------------------------------------------------------------
# ARCHITECTURE.md — rev 47, history, 14.9, 19.6
# ---------------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "revision line",
"""**Revision 46** (2026-12-02). History:""",
"""**Revision 47** (2026-12-03). History:""")

p.edit("ARCHITECTURE.md", "history entry rev 47",
"""rev 46 = docs only: roadmap and 10-round patch plan for the Nim-grade module / import / namespace / export system (14.9, 15, 19); no source change.""",
"""rev 46 = docs only: roadmap and 10-round patch plan for the Nim-grade module / import / namespace / export system (14.9, 15, 19); no source change;
rev 47 = modules round 1 `mod-1-isolation`: every imported file is type-checked in its own `ModuleInfo` scope; `lookupSym` / `collectProcCandidates` search the local scope chain first, then the direct `activeImports`; `TcSnapshot` mirrors `globalScope`, `modules`, `curModule` and the main module's imports (08, 10, 11, 16, 21; 19.6); tests n270–n271 (not yet run by the maintainer).""")

p.edit("ARCHITECTURE.md", "14.9 work board: modules progress",
"""| planned: 10 rounds (status: 19.6) |""",
"""| in progress: round 1/10 delivered (rev 47; status: 19.6) |""")

p.edit("ARCHITECTURE.md", "19.6 status: round 1 delivered",
"""| 1 | `mod-1-isolation` | planned | n270–n271 | Files: `08, 10, 11, 16, 21, ARCHITECTURE.md` |""",
"""| 1 | `mod-1-isolation` | delivered (rev 47, base `d6bb966`) — tests not yet run by the maintainer | n270–n271 | Files: `08, 10, 11, 16, 21, ARCHITECTURE.md`; `ModuleInfo`/`ImportBinding`, `TypeScope.homeModule`, `tc.modules`/`tc.curModule`; lookup = local chain → direct imports (see notes below) |""")

p.edit("ARCHITECTURE.md", "19.6: round 1 notes after the status table",
"""| 10 | `mod-10-polish` | planned | n300–n302 | Files: `22, tools/check_sync.py, ARCHITECTURE.md` |
""",
"""| 10 | `mod-10-polish` | planned | n300–n302 | Files: `22, tools/check_sync.py, ARCHITECTURE.md` |

**Round 1 notes (rev 47).**
* The root scope of every scope chain carries `homeModule: ModuleInfo`; `lookupSym(s, name)` keeps its signature, walks the chain and then the root module's `activeImports` — no call site changed.
* Imports are **direct only** (not transitive); re-export comes with `mod-7`. Until `mod-6` a later import wins over an earlier one (no ambiguity error yet).
* All top-level symbols of a module are visible to its importers until `mod-4` (`*` export). `importAllows` already honours `allowed` / `excluded` / `isNilImport` (filled by `mod-5`).
* Still global until `mod-3`: `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`. A generic proc is instantiated in the *calling* module's global context (`enterGlobalContext`), so its body sees the caller's imports, not necessarily its home module's private helpers — to be fixed with `ModuleInfo.genericProcs` in `mod-3`.
* REPL: `whos` lists only the REPL module's own globals (imported symbols are no longer copied into it); full REPL handling is `mod-9`.
""")

p.run()