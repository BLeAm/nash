#!/usr/bin/env python3
"""
Round 7 of the module system (ARCHITECTURE.md section 19): `include` and `export`.

    include "lib/part.nash", other        # textual inclusion: checked and run in the CURRENT scope and module
    export M                              # re-export every exported symbol of the imported module M
    export M except a, b                  # ... without a and b
    export M, N                           # several modules

Both reuse `skImport` + `ImportItem.kind` 4 (include) / 5 (export): no new StmtKind / ExprKind / TokKind (R9)
and no change of 04. Run from the repository root:

    python3 tools/patch_mod-7-include-export.py --dry-run
    python3 tools/patch_mod-7-include-export.py

Files touched: src/07_parser.nim, src/08_typechecker_core.nim, src/11_typechecker_stmt.nim, src/15_vm_exec.nim,
ARCHITECTURE.md, tests/new/n291* .. n294b* (+ helper modules in tests/new/lib/).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-7-include-export",
          title="include (textual inclusion) and export (re-exporting imported modules)",
          requires=[])   # needs the mod-6 sources (rev 52); anchors fail otherwise. Not listed: the marker file is per working tree

# base commit seen by the author: 70b442f (branch dev-import_namespace)

# ---------------------------------------------------------------------------------------------------------------
# 07 parser: `include` / `export` statements (were a ParseError since mod-5)
# ---------------------------------------------------------------------------------------------------------------
p.edit("src/07_parser.nim", "parse include / export into ImportItem kind 4 / 5",
"""    let kw = p.advance().lexeme
    if kw == "include" or kw == "export":
      cfail("ParseError", "'" & kw & "' statements are not supported yet", ln, p.file)
    var items: seq[ImportItem]
    if kw == "from":
""",
"""    let kw = p.advance().lexeme
    var items: seq[ImportItem]
    if kw == "include":
      # `include a, "b/c"`: textual inclusion, one item (kind 4) per file; no alias
      items.add(ImportItem(path: p.parseImportItem(), kind: 4))
      while p.match(tokComma):
        items.add(ImportItem(path: p.parseImportItem(), kind: 4))
      if p.cur.kind == tokIdent and p.cur.lexeme == "as":
        cfail("ParseError", "'include' does not accept 'as'", p.cur.line, p.file)
    elif kw == "export":
      # `export M [except a, b]` or `export M, N`: re-export of imported modules (kind 5); no alias
      items.add(ImportItem(path: p.parseImportItem(), kind: 5))
      if p.match(tokExcept):
        items[0].names = p.parseImportNames("except")
      else:
        while p.match(tokComma):
          items.add(ImportItem(path: p.parseImportItem(), kind: 5))
        if p.cur.kind == tokExcept:
          cfail("ParseError", "'except' after 'export' needs a single module", p.cur.line, p.file)
      if p.cur.kind == tokIdent and p.cur.lexeme == "as":
        cfail("ParseError", "'export' does not accept 'as'", p.cur.line, p.file)
    elif kw == "from":
""")

# ---------------------------------------------------------------------------------------------------------------
# 08 core: ModuleInfo.reexports
# ---------------------------------------------------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "ModuleInfo.reexports field",
"""    moduleAliases: Table[string, seq[ModuleInfo]]   # alias/shortName -> modules (used from mod-2)
""",
"""    moduleAliases: Table[string, seq[ModuleInfo]]   # alias/shortName -> modules (used from mod-2)
    reexports: seq[ReExport]             # mod-7: `export M [except ...]` statements of this module
""")

p.edit("src/08_typechecker_core.nim", "ReExport type",
"""  ImportBinding = object
""",
"""  # mod-7: one `export M [except a, b]`; buildModuleExports (11) merges M's exports into the exports of the exporter.
  ReExport = object
    modInfo: ModuleInfo
    excluded: seq[string]

  ImportBinding = object
""")

# ---------------------------------------------------------------------------------------------------------------
# 11 stmt: re-exports in buildModuleExports, include / export helpers, skImport branch
# ---------------------------------------------------------------------------------------------------------------
p.edit("src/11_typechecker_stmt.nim", "buildModuleExports merges the re-exported modules",
"""      ex.syms[name] = visible[^1]
  m.exports = ex
""",
"""      ex.syms[name] = visible[^1]
  # CONTRACT(mod-7): `export M` forwards M's export scope and its qualified type tables; a symbol of the exporter
  # itself wins over a forwarded value of the same name, procs of one name merge (identity = global slot).
  for rx in m.reexports:
    let src = rx.modInfo
    let se = src.exportScope()
    for name, items in se.overloads:
      if name in rx.excluded: continue
      var merged = ex.overloads.getOrDefault(name)
      for info in items:
        var dup = false
        for o in merged:
          if o.isGlobal == info.isGlobal and o.slot == info.slot: dup = true
        if not dup: merged.add(info)
      if merged.len > 0:
        ex.overloads[name] = merged
        if name notin ex.syms: ex.syms[name] = merged[^1]
    for name, info in se.syms:
      if name in rx.excluded or name in ex.syms: continue
      ex.syms[name] = info
    for name, t in src.types:
      if name notin rx.excluded and name notin m.types: m.types[name] = t
    for name, g in src.genericTypes:
      if name notin rx.excluded and name notin m.genericTypes: m.genericTypes[name] = g
    for name, gp in src.genericProcs:
      if name notin rx.excluded and name notin m.genericProcs: m.genericProcs[name] = gp
  m.exports = ex
""")

p.edit("src/11_typechecker_stmt.nim", "helpers: includedHasStarExports, includeFile, exportModule",
"""proc checkStmtInner(tc: TypeChecker, s: Stmt) =
  ensureExcTypes(tc)
  case s.kind
  of skGroup:
""",
"""# mod-7: like moduleHasStarExports, but also looks into the files the statements `include` (textual inclusion: a `*`
# marker there makes the including module strict as well). Needs tc.dirStack to be the including module's directory.
proc includedHasStarExports(tc: TypeChecker, stmts: seq[Stmt], seen: var seq[string]): bool =
  for st in stmts:
    case st.kind
    of skGroup:
      if tc.includedHasStarExports(st.grpStmts, seen): return true
    of skImport:
      for imp in st.impItems:
        if imp.kind != 4: continue
        let absPath = tc.resolveImportPath(imp.path, st.line)
        if absPath in seen: continue      # a cycle is reported by includeFile when the statement is checked
        seen.add(absPath)
        let sub = parseProgram(readFile(absPath), absPath)
        tc.dirStack.add(parentDir(absPath))
        try:
          if moduleHasStarExports(sub) or tc.includedHasStarExports(sub, seen): return true
        finally:
          discard tc.dirStack.pop()
    else:
      discard
  false

# CONTRACT(mod-7): `include` is textual. The file is checked in the CURRENT scope and module (so it shares private
# symbols) and its statements are stored in `s.impCompiled`; the VM (15) runs them in place at every execution.
# NOTE(design): tc.curFile stays the including module's file: ownerFile of private object fields is compared with it
# (19.2 item 3), so the included declarations belong to the including module.
proc includeFile(tc: TypeChecker, s: Stmt, raw: string, line: int) =
  let absPath = tc.resolveImportPath(raw, line)
  if absPath in tc.loadingStack:
    cfail("ImportError", "Circular include detected: " & absPath, line, tc.curFile)
  let subStmts = parseProgram(readFile(absPath), absPath)
  tc.loadingStack.add(absPath)
  tc.dirStack.add(parentDir(absPath))
  try:
    for st in subStmts: tc.checkStmt(st)
  finally:
    discard tc.dirStack.pop()
    discard tc.loadingStack.pop()
  s.impCompiled.add((absPath, subStmts))

# `export M [except a, b]`: M must already be imported by the current module (as an alias, a short name or a path).
# Nothing runs at execution time: the module's statements were executed by its `import`.
proc exportModule(tc: TypeChecker, item: ImportItem, line: int) =
  let key = item.path
  var targets: seq[ModuleInfo]
  let plain = '/' notin key and not key.endsWith(".nash") and not key.endsWith(".nsh")
  if plain and key in tc.curModule.moduleAliases:
    targets = tc.curModule.moduleAliases[key]
  else:
    let absPath = tc.resolveImportPath(key, line)
    for b in tc.curModule.activeImports:
      if b.modInfo.absPath == absPath: targets.add(b.modInfo)
  if targets.len == 0:
    cfail("ImportError", "Cannot export '" & key & "': the module is not imported here", line, tc.curFile)
  for t in targets:
    var found = false
    for i in 0 ..< tc.curModule.reexports.len:
      if tc.curModule.reexports[i].modInfo == t:
        found = true
        # a repeated export of one module unions its visibility: keep only the names excluded by both
        var ex: seq[string]
        for n in tc.curModule.reexports[i].excluded:
          if n in item.names: ex.add(n)
        tc.curModule.reexports[i].excluded = ex
    if not found:
      tc.curModule.reexports.add(ReExport(modInfo: t, excluded: item.names))

proc checkStmtInner(tc: TypeChecker, s: Stmt) =
  ensureExcTypes(tc)
  case s.kind
  of skGroup:
""")

p.edit("src/11_typechecker_stmt.nim", "skImport: dispatch include (4) and export (5) items",
"""      let item = if idx < s.impItems.len: s.impItems[idx] else: ImportItem(path: raw)
      let absPath = tc.resolveImportPath(raw, s.line)
""",
"""      let item = if idx < s.impItems.len: s.impItems[idx] else: ImportItem(path: raw)
      if item.kind == 4:
        tc.includeFile(s, raw, s.line)
        continue
      if item.kind == 5:
        tc.exportModule(item, s.line)
        continue
      let absPath = tc.resolveImportPath(raw, s.line)
""")

p.edit("src/11_typechecker_stmt.nim", "a `*` marker in an included file makes the module strict",
"""        m.hasStarExports = moduleHasStarExports(subStmts)
        for st in subStmts: tc.checkStmt(st)
""",
"""        m.hasStarExports = moduleHasStarExports(subStmts)
        if not m.hasStarExports:
          var seenIncludes: seq[string]
          m.hasStarExports = tc.includedHasStarExports(subStmts, seenIncludes)
        for st in subStmts: tc.checkStmt(st)
""")

# ---------------------------------------------------------------------------------------------------------------
# 15 VM: include runs in place every time; imports run once per file
# ---------------------------------------------------------------------------------------------------------------
p.edit("src/15_vm_exec.nim", "skImport: no once-per-file filter for include",
"""  of skImport:
    for item in s.impCompiled:
      if item.path in vm.executedModules: continue
      vm.executedModules[item.path] = true
      for st in item.stmts:
""",
"""  of skImport:
    # CONTRACT(11->15): an `include` statement (impItems kind 4) runs its statements in place each time it is
    # executed; imported modules run once per file.
    let isInclude = s.impItems.len > 0 and s.impItems[0].kind == 4
    for item in s.impCompiled:
      if not isInclude:
        if item.path in vm.executedModules: continue
        vm.executedModules[item.path] = true
      for st in item.stmts:
""")

# ---------------------------------------------------------------------------------------------------------------
# tests n291 - n294b (helper modules live in tests/new/lib/)
# ---------------------------------------------------------------------------------------------------------------
p.new_file("tests/new/lib/n291_part.nash", "n291 helper: included file (no `*`, shares the including scope)",
"""var counter = 10
proc bump(): int =
  counter += 1
  counter
let greeting = "hi"
""")
p.new_file("tests/new/n291_include_scope.nash", "n291: include shares the current scope (globals, procs, lets)",
"""var base = 5
include "lib/n291_part.nash"
echo greeting
echo bump()
echo bump()
echo counter + base
proc useBoth(): int = bump() + base
echo useBoth()
""")
p.new_file("tests/new/n291_include_scope.expected", "n291 expected output",
"""hi
11
12
17
18
""")

p.new_file("tests/new/lib/n291b_inc.nash", "n291b helper: included by a module, one private and one marked proc",
"""proc secret(x: int): int = x * 2
proc shown*(x: int): int = secret(x) + 1
""")
p.new_file("tests/new/lib/n291b_mod.nash", "n291b helper: strict module that includes a sibling file (dirStack)",
"""include "n291b_inc.nash"
proc viaMod*(x: int): int = shown(x) + secret(x)
""")
p.new_file("tests/new/n291b_include_nested.nash", "n291b: nested relative include inside a strict module",
"""import lib/n291b_mod
echo viaMod(3)
echo shown(3)
""")
p.new_file("tests/new/n291b_include_nested.expected", "n291b expected output",
"""13
7
""")

p.new_file("tests/new/lib/n292_core.nash", "n292 helper: the module that gets re-exported",
"""proc coreAdd*(a, b: int): int = a + b
""")
p.new_file("tests/new/lib/n292_api.nash", "n292 helper: imports and re-exports n292_core",
"""import n292_core
export n292_core
proc apiTwice*(x: int): int = coreAdd(x, x)
""")
p.new_file("tests/new/n292_export_forward.nash", "n292: export forwards a submodule's API (unqualified and qualified)",
"""import lib/n292_api
echo apiTwice(4)
echo coreAdd(2, 3)
echo n292_api.coreAdd(10, 1)
""")
p.new_file("tests/new/n292_export_forward.expected", "n292 expected output",
"""8
5
11
""")

p.new_file("tests/new/lib/n293_util.nash", "n293 helper: two exported procs",
"""proc up*(s: string): string = s.toUpper()
proc low*(s: string): string = s.toLower()
""")
p.new_file("tests/new/lib/n293_wrap.nash", "n293 helper: re-exports n293_util except low",
"""import n293_util
export n293_util except low
proc shout*(s: string): string = up(s) & "!"
""")
p.new_file("tests/new/n293_export_except.nash", "n293: export except forwards only the other names",
"""import lib/n293_wrap
echo up("abc")
echo shout("hey")
""")
p.new_file("tests/new/n293_export_except.expected", "n293 expected output",
"""ABC
HEY!
""")
p.new_file("tests/new/n293b_export_except_error.nash", "n293b: an excluded name is not visible to the importer",
"""# expect-error: low
import lib/n293_wrap
echo low("ABC")
""")

p.new_file("tests/new/lib/n294_a.nash", "n294 helper: includes n294_b",
"""let fromA = 1
include "n294_b.nash"
""")
p.new_file("tests/new/lib/n294_b.nash", "n294 helper: includes n294_a again (cycle)",
"""let fromB = 2
include "n294_a.nash"
""")
p.new_file("tests/new/n294_circular_include.nash", "n294: circular include is an error",
"""# expect-error: Circular include detected
include "lib/n294_a.nash"
echo fromA
""")
p.new_file("tests/new/n294b_export_not_imported.nash", "n294b: export of a module that is not imported is an error",
"""# expect-error: is not imported here
export lib/n292_core
""")

# ---------------------------------------------------------------------------------------------------------------
# ARCHITECTURE.md (R8): revision line, history, work board, 19.2, 19.5, 19.6 status board and notes
# ---------------------------------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "revision number",
"""**Revision 52** (2026-12-04). History:""",
"""**Revision 53** (2026-12-04). History:""")

p.edit("ARCHITECTURE.md", "history entry rev 53",
"""tests n287–n290b added (215 tests passed, in sync: 48 lexer words, 242 builtins typed, 248 documented rows).
""",
"""tests n287–n290b added (215 tests passed, in sync: 48 lexer words, 242 builtins typed, 248 documented rows).
rev 53 = modules round 7 `mod-7-include-export`: `include a, "b/c"` (textual inclusion in the current scope and module, cycle check via `loadingStack`) and `export M [except a, b]` / `export M, N` (re-export of imported modules: `ModuleInfo.reexports` merged into `exports` and the qualified type tables by `buildModuleExports`); both reuse `skImport` + `ImportItem.kind` 4 / 5 (no AST change, `include`/`export` are no longer a ParseError); the VM runs `include` statements in place every time (07, 08, 11, 15; 19.6); tests n291–n294b added (not yet run by the maintainer: expected 222 tests, in sync: 48 lexer words, 242 builtins typed, 248 documented rows).
""")

p.edit("ARCHITECTURE.md", "work board row",
"""in progress: round 6/10 delivered (rev 52; status: 19.6)""",
"""in progress: round 7/10 delivered (rev 53; status: 19.6)""")

p.edit("ARCHITECTURE.md", "19.2: ModuleInfo.reexports",
"""  * `hasStarExports: bool` (true if ANY declaration in the module file was marked with `*`).
""",
"""  * `hasStarExports: bool` (true if ANY declaration in the module file was marked with `*`).
  * `reexports: seq[ReExport]` (mod-7: one `ReExport(modInfo, excluded)` per `export M [except ...]`; `buildModuleExports` merges them into `exports`, `types`, `genericTypes`, `genericProcs`).
""")

p.edit("ARCHITECTURE.md", "19.5 round 7: curFile stays the module's file",
"""(sharing private symbols, with `dirStack` and `curFile` updated, and circular `include` detection via `loadingStack`)""",
"""(sharing private symbols; `dirStack` is pushed so nested relative includes/imports resolve against the included file, `curFile` deliberately stays the including module's file because private-field ownership is compared with it; circular `include` detection via `loadingStack`)""")

p.edit("ARCHITECTURE.md", "19.5 round 7: actual tests",
"""circular include error).""",
"""circular include error). Delivered as n291 (include shares globals/procs/lets), n291b (nested relative include inside a strict module), n292 (export forwarding, unqualified and qualified), n293 / n293b (`export except`, excluded name is an error), n294 (circular include), n294b (export of a module that is not imported).""")

p.edit("ARCHITECTURE.md", "19.6 status board row 7",
"""| 7 | `mod-7-include-export` | planned | n291–n294 | Files: `07, 08, 11, 15, ARCHITECTURE.md` |""",
"""| 7 | `mod-7-include-export` | delivered (rev 53, base `70b442f`) — not yet built or run by the maintainer (expected: 222 tests = 215 + 7 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n291–n294, n291b, n293b, n294b | Files: `07, 08, 11, 15, ARCHITECTURE.md`; `ImportItem.kind` 4 = `include`, 5 = `export` (parsed in 07, no AST change), `ReExport` + `ModuleInfo.reexports` (08), `includeFile` / `exportModule` / `includedHasStarExports` and the re-export merge in `buildModuleExports` (11), `skImport` runs an include in place (15); no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps: see the Round 7 notes below |""")

p.edit("ARCHITECTURE.md", "19.6 Round 7 notes",
"""
### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)
""",
"""
**Round 7 notes (rev 53).**
* Syntax (07): `include a, "b/c"` (one `ImportItem` of kind 4 per file, no `as`), `export M`, `export M, N`, `export M except a, b` (kind 5; `except` needs a single module, no `as`). Both statements are top-level only (the `'import' is only allowed at top level` check of `skImport` covers them) and reuse `skImport`, so `impRawPaths` / `impItems` stay parallel and the VM dispatches on `impItems[0].kind`.
* `include` (11, `includeFile`): the file is resolved with `resolveImportPath` (mod-8 will change the search order for include as well), parsed and checked with `tc.checkStmt` directly in the CURRENT scope and `curModule`: it shares private symbols, may declare globals/procs/types and sees the includer's earlier declarations. `loadingStack` holds every module being imported and every file being included, so a cycle (`a` includes `b` includes `a`, a module including itself, an included file importing its includer) is `ImportError: Circular include detected: <path>` (or the existing `Circular import detected` when an import closes the cycle). The statements are stored in `s.impCompiled`; the VM (15) executes them in place at every execution of the statement (no once-per-file filter, unlike imports).
* `tc.curFile` is NOT switched to the included file (this replaces the earlier plan text): `ownerFile` of private object fields and `SymInfo.ownerFile` are compared with `curFile`, and an included declaration belongs to the including module. Consequence: a TypeError raised inside an included file names the including module's file with the line of the included file.
* Strictness: `includedHasStarExports` (11) pre-scans the `include`d files (recursively, one extra parse per file) so that a `*` marker inside an included file makes the including IMPORTED module strict from its first declaration (mod-4 decides privacy of fields while declaring). The main script has no strict mode, as before.
* `export M` (11, `exportModule`): `M` must already be imported by the current module, named by its alias, short name or a path (alias first when the name has no `/` or extension); otherwise `ImportError: Cannot export 'M': the module is not imported here`. It records `ReExport(modInfo, excluded)` in `curModule.reexports`; `buildModuleExports` merges, after the module's own symbols: the forwarded `exports.syms` / `exports.overloads` (the exporter's own symbol wins over a forwarded value, procs of one name merge de-duplicated by `(isGlobal, slot)`) and `types` / `genericTypes` / `genericProcs` (so `importer.T` works for a forwarded type). Chains work (`export` of a module that itself re-exports). Re-exports do not make a module strict and are not filtered by `*`. A repeated `export` of one module keeps only the names excluded by both statements. Nothing runs at execution time for an export: the module's statements ran with its `import`.
* Known gaps: `export` of single symbols (`export math.sin`) and of types by name is not supported (modules only); `from M import a` followed by `export M` forwards ALL of M's exports, not only `a`; an `export` in the main script / REPL is accepted and has no effect (nobody imports it); `export M except nope` does not check that `nope` exists; a failed REPL import does not roll back `ModuleInfo.reexports` (a field of a `ref` object that `TcSnapshot` copies by reference) — mod-9 verifies the rollback; `include` inside a top-level block (`if` ...) is accepted and checked in that block's scope.
* Next is Round 8 (`mod-8-search-paths`): regenerate `interfaces.txt` (new `ReExport` type in `08`, `includedHasStarExports` / `includeFile` / `exportModule` in `11`), then provide `11, ARCHITECTURE.md`. `resolveImportPath` is now also used by `include` and `export` (and by the star pre-scan), so its new search order and error text apply to all three.

### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)
""")

p.run()
