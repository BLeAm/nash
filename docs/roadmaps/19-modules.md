# Nash — Roadmap 19: modules, import, export and namespaces

> Part of the Nash documentation set; the section map is in [../../ARCHITECTURE.md](../../ARCHITECTURE.md). Until rev 116 everything was one file, and the **section numbers are the original ones**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up in that map.
> Session pack for a round of this roadmap: `ARCHITECTURE.md` + `docs/COLLABORATION.md` + this file (+ `interfaces.txt`, `tools.txt` and the sources the round lists). The hand-off lists below that say `ARCHITECTURE.md` mean this pack, and "section N of ARCHITECTURE.md" means this file.

## 19. Nim-grade module, import, export & namespace system — roadmap and status

**Read this section first when you start or continue the module/namespace work in a fresh chat.** It is the shared memory and contract of the whole workstream
(rule R8: every round's patch MUST update the status board in 19.6 and any design details in 19.2–19.5 that changed in that round).

### 19.1 Goal

Replace the current flat-merging `import` placeholder with a complete, Nim-compatible module and namespace system:

    # 1. Per-module isolated scope + module export tables
    import utils                        # unqualified access + qualified `utils.foo`, `utils.MyType`
    import lib/math as m                # alias: unqualified access + `m.sin(x)`
    import utils except helper, TmpType # import all exported symbols except listed ones
    from lib/math import sin, cos       # selective import: `math.xxx` always works, only `sin`/`cos` unqualified
    from lib/math as m import nil       # qualified-only import: only `m.sin(x)` is allowed

    # 2. Textual inclusion (shares current scope, like C #include / Nim include)
    include "snippets/header.nash"

    # 3. Export marker `*` & re-exporting (`export`)
    proc pubFunc*(x: int): int = x + 1  # exported
    proc privHelper(x: int): int = x    # module-private when the module uses `*`
    type
      Widget* = object                  # exported type
        id*: int                        # exported field (readable/constructible outside)
        secret: string                  # private field (accessible only inside defining module)
    export math                         # re-export another module's symbols (or `export math except ...`)

    # 4. Cross-module overload sets & ambiguity detection
    # If module A and module B both export `var x`, unqualified `x` is an ambiguity error (`A.x` or `B.x` works).
    # If module A and module B both export `proc calc(...)`, their overloads MERGE into one overload set!

### 19.2 Architectural design & invariants (do not violate these, section 10 style)

1. **Zero runtime overhead — compile-time resolution into flat `vm.globals` (R9):**
   There is **NO** `tkModule` in `TypeKind` and **NO** `vkModule` in `ValKind` (R9: no new enum members that break exhaustive `case` statements).
   All module top-level variables and procs continue to allocate slots from the single `tc.nextGlobalSlot` counter and live in `vm.globals` at runtime.
   Every module access (`m.x`, `m.f(a)`, `m.Color.red`) is resolved by the TypeChecker at compile time and **rewritten in place** (6.2) into an `ekIdent` or `ekCall` bound to the target `SymInfo` (`vaGlobal` / `vaEnumConst`). The VM never looks up modules at runtime.
2. **Per-module isolation during compilation (`ModuleInfo`):**
   Currently `skImport` checks a module's AST directly inside `tc.globalScope`. Instead, each compiled file gets its own `ModuleInfo` ref object stored in `tc.modules: Table[string, ModuleInfo]` (keyed by `absPath`):
   * `absPath: string`, `shortName: string` (e.g. `splitFile(absPath).name`)
   * `scope: TypeScope` (the module's own top-level `TypeScope` used as `tc.globalScope` and `tc.scope` while checking that module; its `syms` and `overloads` hold everything declared in that module, seeded with built-in enum constants `mJan..dSun`)
   * `exports: TypeScope` (symbols, overloads, types, generics, converters exported by this module)
   * `types: Table[string, NType]`, `genericTypes: Table[string, Stmt]`, `genericProcs: Table[string, seq[Stmt]]`
   * `convs: seq[tuple[name: string, info: SymInfo]]`
   * `hasStarExports: bool` (true if ANY declaration in the module file was marked with `*`).
  * `reexports: seq[ReExport]` (mod-7: one `ReExport(modInfo, excluded)` per `export M [except ...]`; `buildModuleExports` merges them into `exports`, `types`, `genericTypes`, `genericProcs`).
   When checking a module `M`, the TypeChecker swaps `tc.globalScope`, `tc.scope`, `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`, and `tc.curFile` to `M`'s tables (with built-in types pre-populated), and restores the importer's tables in a `finally` block. `tc.nextGlobalSlot` and `tc.nextProcId` remain global across the whole compilation.
   DEVIATION (final state, see the Round 3 and Round 10 notes): `tc.types`, `tc.genericTypes`, `tc.genericProcs` and `tc.convs` are NOT swapped; they stay global, and the `ModuleInfo.types` / `genericTypes` / `genericProcs` tables are only used for qualified lookup and for the ambiguity check.
3. **Backward-compatible `*` visibility rule ("Opt-in Strict Visibility"):**
   Existing 187 tests have helper modules in `tests/*/lib/*.nash` that do not write `*` on their declarations. To avoid breaking any existing test while supporting Nim's `*` export rule:
   * If a module has **at least one** `*` export marker (`M.hasStarExports == true`), **strict Nim visibility** applies: ONLY declarations marked with `*` (and enum members of an exported `enum*`) are placed into `M.exports`. Unmarked declarations stay private to `M.scope`.
   * If a module has **zero** `*` markers (`M.hasStarExports == false`, legacy/script module), **all** top-level declarations in `M` are exported into `M.exports` automatically.
   * For object fields: if an object declaration in a module with `hasStarExports == true` marks at least one field with `*` (or the module has `hasStarExports`), unmarked fields get `ObjectFieldDef.isPrivate = true` and `ownerFile = tc.curFile`; accessing or constructing a private field when `tc.curFile != fd.ownerFile` is a `TypeError`.
4. **How `ImportBinding` and unqualified lookup work (ambiguity vs overload merging):**
   Each module/REPL context keeps `activeImports: seq[ImportBinding]` (and `moduleAliases: Table[string, seq[ModuleInfo]]` for `alias.sym` lookup; multiple modules can share an alias as in Nim):
   * `ImportBinding`: `modInfo: ModuleInfo`, `alias: string`, `isFrom: bool`, `allowed: seq[string]` (for `from M import a, b`), `excluded: seq[string]` (for `import M except a, b`), `isNilImport: bool` (for `from M import nil`).
   * **Local shadowing:** A symbol declared in the current file's own `scope` chain ALWAYS shadows imported symbols of the same name without error (just like Nim).
   * **Unqualified imported lookup (variables / constants / types):** If a name is not found in the local `scope` chain, the checker scans `activeImports` (where the symbol passes `isNilImport`/`allowed`/`excluded` filters). If found in **1** module, it returns that `SymInfo`/`NType`. If found in **2 or more** distinct modules (same symbol identity de-duplicated for diamond imports: the global slot, for enum constants slot + enum type), it raises `TypeError`: `"Ambiguous identifier 'x' (imported from both 'a' and 'b'); qualify it as 'a.x' or 'b.x'"`.
   * **Unqualified proc & operator overloads (`collectProcCandidates`):** Procs from all active imports (passing filters) are **merged** into the candidate list alongside local procs, de-duplicated by `(isGlobal, slot)`. If two imported modules define procs with the **exact same signature** and neither is shadowed, `overloadScore` ties and already raises `"ambiguous call to 'f'"`!
5. **Qualified access (`modAlias.sym`, `modAlias.Type`, `modAlias.proc(args)`, `x.modAlias.proc`):**
   * In `checkExpr` (`ekDot`): if `e.dotTarget` is an `ekIdent` whose `identName` is in `tc.moduleAliases` (and not shadowed by a local variable):
     * Look up `e.dotField` in the matching `ModuleInfo.exports`.
     * If it is a variable/const/proc/enum-const: rewrite `e` in place (`e[] = ...`) to an `ekIdent` bound via `bindIdent(e, info)`.
     * If `e.dotTarget` is `modAlias.EnumType` and `e.dotField` is an enum member: resolve to `vaEnumConst`.
   * In `checkExpr` (`ekCall` with `e.callTarget.kind == ekDot`): if `e.callTarget.dotTarget` is a module alias `m`, resolve `m.fn(args)` (and generic `m.fn[T](args)`) against `m`'s exported overloads/generics/types (including object construction `m.Point(x: 1)`), rewriting `e.callTarget` to a bound `ekIdent` so the VM executes a normal `callUser` or object constructor!
   * In `resolveTypeBase` (08) and `parseTypeNode` (07): support qualified types `m.MyType` and `m.Box[int]` (`TypeNode.tnModule: string`, empty for unqualified).
6. **Generics across modules:**
   When a generic type or proc declared in module `M` is instantiated from module `N`, `instantiateGenericType` / `instantiateGenericProc` must switch the checker context to `M`'s module scope (so private helpers/types of `M` used by the generic body are visible) while resolving the caller's type arguments beforehand.
7. **`TcSnapshot` (21) contract:**
   Every new field added to `TypeChecker` or `TypeScope` (`modules`, `activeImports`, `moduleAliases`, etc.) MUST be mirrored in `TcSnapshot`, `snapshot()`, and `restore()` in the same patch with a `# CONTRACT(TcSnapshot->TypeChecker)` comment (section 13).

### 19.3 Syntax & AST summary (no new `StmtKind` / `ExprKind` / `TypeKind` — R9)

To obey **R9**, we reuse existing enum kinds and add fields/flags:

* **Keywords (06):**
  * `from`, `include`, `export`, `except` — note: `except` is ALREADY `tokExcept` in `06_lexer.nim`!
  * Lex `from`, `include`, `export` as `tokImport` (just like `iterator`/`func`/`converter` reuse `tokProc`!) and add them to `nashKeywordList` in `06_lexer.nim` so `python3 tools/check_sync.py` passes and NO exhaustive `case` on `TokKind` breaks (`as` is already in `nashContextualWords()`).
* **AST extensions in `04_types_ast.nim`:**
  * `ImportItem = object`:
    * `path: string` (raw path, e.g. `"lib/math"`)
    * `alias: string` (`""` if no `as alias`)
    * `kind: int` (`0` = plain `import M`, `1` = `import M except ...`, `2` = `from M import a, b`, `3` = `from M import nil`, `4` = `include M`, `5` = `export M`)
    * `names: seq[string]` (the `except` list for kind 1/5, or the imported symbol list for kind 2)
  * On `Stmt` (`skImport` branch): add `impItems: seq[ImportItem]` (keeping `impRawPaths` or populating both for backward compatibility until round 2).
  * On `Stmt`:
    * `skVar`: `varExported: seq[bool]` (one bool per name in `varNames`)
    * `skProc`: `procExported: bool`
    * `skTypeDecl`: `tdExported: bool`
  * On `TypeNode`:
    * `tnModule: string` (for `m.TypeName` / `m.Box[T]`)
    * `tnCommonFields`: add parallel `tnCommonExported: seq[bool]` (and in `ObjBranchSyntax`: `fieldsExported: seq[bool]`) so `field*: T` is recorded without breaking existing field tuple unpacking.
  * On `ObjectFieldDef`: `isPrivate: bool`, `ownerFile: string`.
  * On `SymInfo`: `isExported: bool`, `ownerFile: string`.

### 19.4 Search path resolution (`resolveImportPath`, 11)

Module lookup order for `import foo/bar` (when not an explicit relative `./` or `../` or absolute path). `import`, `include`, `export` and the `*` pre-scan all use `resolveImportPath` (11):
1. Directory of the current file (`tc.dirStack[^1]`; the working directory when there is no current file, e.g. in the REPL)
2. `lib/` subdirectory next to the current file (`tc.dirStack[^1] / "lib"`)
3. Current working directory (`getCurrentDir()`)
4. Directories in environment variable `NASH_PATH` (if set; separated by `PathSep`, empty entries skipped)
5. Standard library directories next to the `nash` binary (`getAppDir() / "std"` and `getAppDir() / "lib"`, if they exist)
Extensions tried in each directory: `.nash`, `.nsh` (unless already ending in `.nash`/`.nsh`). If `foo/bar` is a directory, `foo/bar/bar.nash` / `.nsh` is tried after the plain file names of the same directory (package form).
`./x` and `../x` are looked up only in the directory of the current file; an absolute path is used as is. The result is normalised (19.6, Round 8 notes).

**Symbolic links (rev 110).**
* "Directory of the current file" is the directory of the REAL file (`realFileOf`, 11). A script linked into `~/bin` finds the modules next to its target; the directory of the link and its `lib/` are no longer searched (the working directory, `NASH_PATH` and the application directories are unchanged). The same holds for a linked module and for `include`.
* One file is one module. `knownPath` (11) returns the path a file was first loaded by, so a second link to it does not run it again. Each `import` still binds the name written in the statement (`import two` is `two.x`, even if `two.nash` links to an already imported `one.nash`).
* Module paths themselves are not rewritten: error messages and `getScrLibPath(false)` keep the path through which the file was reached. `getScriptPath()` and `getScrLibPath()` resolve links by default as before.
* Tests: `python3 tools/run_symlink_tests.py --nash <binary>` (POSIX; `run_tests.py` does not run it). On Windows `expandFilename` does not follow links (not tested).

### 19.5 Work plan: 10 rounds (one patch + one fresh chat each)

Each round is sized so an AI assistant can read the needed files, write the patch (`tools/patch_mod<N>_<topic>.py`), write 2–4 focused tests (`tests/new/n<range>_*.nash`), and update `19.6` in a single response without hitting output or context limits.

* **Round 1 — `mod-1-isolation`: Per-module `ModuleInfo` isolation & unqualified lookup funnel.**
  * **What it does:** Introduce `ModuleInfo` and `ImportBinding` in `08_typechecker_core.nim`. Change `skImport` in `11_typechecker_stmt.nim` so each imported file is type-checked in its own isolated `ModuleInfo` scope (instead of dumping directly into `tc.globalScope`), then registered in the importer's `activeImports` and `moduleAliases`. Update `lookupSym` (08) and `collectProcCandidates` (10) to search the local scope chain first, then `activeImports`. Mirror new `TypeChecker` fields in `TcSnapshot` (21). All 187 existing tests must continue to pass unchanged.
  * **Files needed:** `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `src/16_runner_docs.nim`, `src/21_repl_engine.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n270`–`n271` (module top-level isolation, local declaration shadowing an imported symbol without clobbering the module's own proc reading its global).

* **Round 2 — `mod-2-qualified-expr`: Qualified module access `mod.sym` & `mod.proc(args)`.**
  * **What it does:** In `10_typechecker_expr.nim`, teach `checkExpr` (`ekDot` and `ekCall` where `callTarget` is `ekDot`) and `11_typechecker_stmt.nim` (`skAssign` to `mod.varName`) to recognize when the left-hand target is a module name in `tc.moduleAliases`. Support reading/writing exported module variables (`utils.counter += 1`), calling module procs (`utils.add(1, 2)`), generic module procs (`utils.first[int](xs)`), and `mod.EnumType.member`. Rewrite resolved nodes in place to bound `ekIdent`/`ekCall` so the VM (14/15) needs zero changes.
  * **Files needed:** `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n272`–`n274` (qualified variable read/write, qualified proc/overload/generic calls, error on unknown symbol in module).

* **Round 3 — `mod-3-qualified-types`: Qualified types `mod.Type`, `mod.Box[T]` & constructors `mod.Obj(f: v)`.**
  * **What it does:** Add `tnModule: string` to `TypeNode` (`04_types_ast.nim`). In `07_parser.nim` (`parseTypeNode`), if an identifier is followed by `.` and another identifier (`m.MyType`, `m.Box[int]`), parse it into `TypeNode(kind: tnNamed, tnModule: m, tnName: name, tnArgs: ...)`. In `08_typechecker_core.nim` (`resolveTypeBase`) and `10_typechecker_expr.nim` (`exprToType`, object construction `m.Point(x: 1)`, and `x of m.MyErr` / `except m.MyErr:`), resolve `tnModule` via `tc.moduleAliases`. Ensure cross-module generic type instantiation (`m.Box[int]`) runs in `m`'s module context.
  * **Files needed:** `src/04_types_ast.nim`, `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n275`–`n277` (qualified types in var/proc signatures, `m.Point(x: 1)` construction, `m.Box[int]` generic type, `except m.CustomError`).

* **Round 4 — `mod-4-export-star`: Export marker `*` & opt-in strict visibility.**
  * **What it does:** Add export flags to `04_types_ast.nim` (`varExported`, `procExported`, `tdExported`, `tnCommonExported`, `fieldsExported`, `ObjectFieldDef.isPrivate`/`ownerFile`, `SymInfo.isExported`/`ownerFile`). In `07_parser.nim`, allow optional `*` (`p.cur.kind == tokOp and p.cur.lexeme == "*"`) after proc/iterator/func/converter names, var/let/const names, type names, and object field names. In `11_typechecker_stmt.nim` and `10_typechecker_expr.nim`, populate `M.hasStarExports` and `M.exports` (if `hasStarExports` is true, only `*` symbols go into `M.exports`; if false, all top-level symbols go into `M.exports`). Enforce private object field checks when `tc.curFile != fd.ownerFile`.
  * **Files needed:** `src/04_types_ast.nim`, `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n278`–`n281` (exported `*` vs private proc/var/type, private object fields rejected outside module, legacy module without `*` still exports everything).

* **Round 5 — `mod-5-import-syntax`: `import M as A`, `import M except a, b`, `from M import a, b`, `from M import nil`.**
  * **What it does:** In `06_lexer.nim`, lex `from`, `include`, `export` as `tokImport` and add them to `nashKeywordList` (passes `check_sync.py`, obeys R9). Extend `parseStmt` (`tokImport` branch in `07_parser.nim`) to parse `import a as b`, `import a except x, y`, `from a [as b] import x, y`, and `from a [as b] import nil` into `Stmt.impItems` (`04_types_ast.nim`). Wire the `ImportBinding` filters (`alias`, `isFrom`, `allowed`, `excluded`, `isNilImport`) in `11_typechecker_stmt.nim` and `08`/`10`.
  * **Files needed:** `src/04_types_ast.nim`, `src/06_lexer.nim`, `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n282`–`n286` (`import as`, `import except`, `from import`, `from import nil`, error when using excluded or un-imported symbol unqualified).

* **Round 6 — `mod-6-ambiguity-overloads`: Cross-module overload merging, ambiguity errors & UFCS.**
  * **What it does:** Refine unqualified symbol/type lookup (`08_typechecker_core.nim`, `10_typechecker_expr.nim`) so that if two imported modules export the same non-proc identifier or type name (with different `(ownerFile, slot)`), referencing it unqualified is a compile-time `TypeError` (`"Ambiguous identifier ..."`), whereas qualifying `a.x` or shadowing with a local `let x = ...` succeeds. Ensure `collectProcCandidates` (10) merges procs of the same name from multiple modules (for regular calls, UFCS `x.f()`, operators `a + b`, and generic procs) and reports ambiguity only when two candidates tie in `overloadScore`.
  * **Files needed:** `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n287`–`n290` (n287 overload merging + UFCS + operators + local shadow, n288 clash resolved by `except` / `from import` / qualification / local declaration, n289 and n289b ambiguity error for a variable and for a type, n290 ambiguity error on identical proc signatures, n290b diamond import).

* **Round 7 — `mod-7-include-export`: `include` statement & `export` (re-exporting modules/symbols).**
  * **What it does:** Implement `include path` and `export mod` (and `export mod except a, b`) in `07_parser.nim` (using `tokImport` lexeme `"include"` / `"export"`, already added in Round 5) and `11_typechecker_stmt.nim`.
    * `include`: parses the target file and type-checks/executes its statements **directly in the current module's scope** (sharing private symbols; `dirStack` is pushed so nested relative includes/imports resolve against the included file, `curFile` deliberately stays the including module's file because private-field ownership is compared with it; circular `include` detection via `loadingStack`).
    * `export`: forwards another module's `exports` (or specific exported symbols) into the current module's `exports` table so importers of the current module receive them automatically (Nim's `export` semantics).
  * **Files needed:** `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/11_typechecker_stmt.nim`, `src/15_vm_exec.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n291`–`n294` (`include` sharing local/private scope, `export` forwarding a submodule's API, `export except`, circular include error). Delivered as n291 (include shares globals/procs/lets), n291b (nested relative include inside a strict module), n292 (export forwarding, unqualified and qualified), n293 / n293b (`export except`, excluded name is an error), n294 (circular include), n294b (export of a module that is not imported).

* **Round 8 — `mod-8-search-paths`: Search paths (`NASH_PATH`, `lib/`, app `std/`) & relative imports.**
  * **What it does:** Upgrade `resolveImportPath` in `11_typechecker_stmt.nim` to support:
    1. Explicit relative paths (`./foo`, `../bar`) resolved strictly against `tc.dirStack[^1]`.
    2. Standard search order: current file's dir -> `tc.dirStack[^1] / "lib"` -> cwd -> `NASH_PATH` entries -> `getAppDir() / "std"` & `getAppDir() / "lib"`.
    3. Directory package shorthand: `import pkg` resolves `pkg/pkg.nash` if `pkg` is a directory.
    4. Clear error messages listing the searched locations when a module is not found.
  * **Files needed:** `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n295`–`n297` (`lib/` lookup, directory package `pkg/pkg.nash`, relative `../` import, `NASH_PATH` via `putEnv` or test layout). Delivered as n295 (`lib/` next to the importing file, own directory before `lib/`), n295b (`include` through `lib/`), n296 (`import pkg` -> `pkg/pkg.nash`, the package imports a sibling), n297 (`"../x"` and `"./x"`), n297b (`Module not found` lists the searched directories); `NASH_PATH` has no automatic test (Nash has no `putEnv`, see the Round 8 notes).

* **Round 9 — `mod-9-repl`: REPL integration (`mod.<Tab>`, `?mod`, `?mod.sym`, `:modules`, `TcSnapshot`).**
  * **What it does:** Update REPL completion (`19_completion.nim`), highlighting (`17_repl_highlight.nim`), and introspection (`21_repl_engine.nim`, `24_repl_loop.nim`):
    * Typing `modAlias.<Tab>` offers all exported symbols, procs, and types of `modAlias`.
    * Typing `import <Tab>` or `include <Tab>` completes `.nash` files/directories.
    * `?modAlias` shows the module's file path and exported symbols; `?modAlias.sym` inspects the specific symbol/proc/type in that module.
    * `:modules` (or `%modules`) lists loaded modules and their aliases.
    * Verify `TcSnapshot` rollback when an `import` in the REPL fails partway through.
  * **Files needed:** `src/16_runner_docs.nim`, `src/17_repl_highlight.nim`, `src/19_completion.nim`, `src/21_repl_engine.nim`, `src/24_repl_loop.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n298`–`n299` (scripted tests or `--check` verification; REPL rollback & inspection). Delivered as REPL transcripts in `tests/repl/` run by `tools/run_repl_tests.py` (see section 12): n298 (`?mm`, `?mm.sym`, `:complete`, `:modules`), n299 (failed import chain and failed `:load` roll back; `:reset` still works). Also delivered, beyond the plan text: the `:complete <line>` command (needed to test Tab completion without a terminal) and the `:load` rollback.

* **Round 10 — `mod-10-polish`: `:full_help` manual, `check_sync.py`, `interfaces.txt` & final polish.**
  * **What it does:** Update `ManualSource` in `src/22_pager_manual.nim` (Section 9 "MODULES" and Section 13 "KNOWN LIMITS", keeping lines <= 78 cols per Section 13 rule). Update Section 6, Section 8, Section 15, and Section 17 (Decision Log) of `ARCHITECTURE.md` to reflect the completed module system. Add edge-case tests (generics + closures + converters across 3-level module chains).
  * **Files needed:** `src/22_pager_manual.nim`, `tools/check_sync.py`, `ARCHITECTURE.md`.
  * **Tests:** `n300`–`n302` (end-to-end multi-module stress test: converters, generic procs, closures, iterators, and exceptions across modules). Delivered as n300 (3-level chain without `*`: a converter, generic procs and an object type forwarded by `export`, a qualified call through the re-export), n301 (strict modules: an iterator over an imported iterator, closure factories and `compose`, a private helper used by an exported proc, a qualified iterator call), n302 (strict modules: exception types with a parent, a diamond import, a qualified `except`, a re-raise as another type, `finally`); helper modules `tests/new/lib/m300_*`, `m301_*`, `m302_*`. Also delivered, beyond the plan text: check 6 of `tools/check_sync.py` (the manual's structure and the 78-column rule); `interfaces.txt` needs no regeneration (no signature changed).

### 19.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-modules-plan` | delivered (rev 46) | — | this section (architecture + 10-round plan) |
| 1 | `mod-1-isolation` | done (rev 47, base `d6bb966`) — (189 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows, green) | n270–n271 | Files: `08, 10, 11, 16, 21, ARCHITECTURE.md`; `ModuleInfo`/`ImportBinding`, `TypeScope.homeModule`, `tc.modules`/`tc.curModule`; lookup = local chain → direct imports (see notes below) |
| 2 | `mod-2-qualified-exp` | done (rev 48, base `d6bb966`) — (192 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows, green) | n272–n274 | Files: `08, 10, 11, ARCHITECTURE.md`; `exportScope`, `isLocalSym`, `lookupModuleAlias`, `lookupQualifiedSym`, `collectModuleProcCandidates`, `collectModuleGenericProcs`; `mod.sym` / `mod.proc(...)` / `mod.fn[T](...)` / `mod.Enum.member` / `mod.var = ...` rewritten in place (see notes below) |
| 3 | `mod-3-qualified-type` | done (by Claude) (rev 49, base `d0c2100`) — (196 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows, green) | n275–n277, n277b | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; `TypeNode.tnModule`, `ModuleInfo.types`/`genericTypes`/`mixinFrom`, `resolveQualifiedType`, `enterHome`/`leaveHome` (see notes below) |
| 4 | `mod-4-export-star` | done (by ChatGPT) (rev 50, base `d0c2100`) — (200 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows, green) | n278–n281 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; opt-in strict exports, filtered module scopes/type tables, private object fields |
| 5 | `mod-5-import-syntax` | done (rev 51, base `06718bb`), (209 tests passed, in sync: 48 lexer words, 242 builtins typed, 248 documented rows) | n282–n286, n282b, n286b–n286d | Files: `04, 06, 07, 08, 11, ARCHITECTURE.md` (10 unchanged: unqualified lookups already go through `importAllows`); `ImportItem` (19.3) + `Stmt.impItems` (parallel to `impRawPaths`), `parseImportPathAlias`/`parseImportNames`, `addImportBinding(tc, m, item = ImportItem())` + `mergeImportFilter` (a repeated import of one module unions its unqualified visibility), `bindImportItem` (unknown name in `from M import` → ImportError); `import M as A` registers only `A` for qualified access; `from`/`include`/`export` are keywords now (`include`/`export` → ParseError until mod-7); known gap: unqualified *types* and generic procs are not filtered yet (`tc.types`/`tc.genericProcs` stay global) |
| 6 | `mod-6-ambiguity-overloads` | done (rev 52, base `06718bb`) — (215 tests passed,in sync: 48 lexer words, 242 builtins typed, 248 documented rows) (expected: 215 tests = 209 + 6 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n287–n290, n289b, n290b | Files: `08, 10, 11, ARCHITECTURE.md`; `sameSymbolIdentity` / `symIsProc` / `importedSymMatches` / `ambiguityMsg` / `checkAmbiguousSym` / `checkAmbiguousType` (08), `ModuleInfo.ownTypeNames` (filled by `skTypeDecl`, 11); `collectProcCandidates` / `collectModuleProcCandidates` de-duplicate imported procs by global slot (not `sigKey`), `ekIdent` calls `checkAmbiguousSym` on its first visit (see notes below); no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps: per-module type registry, generic procs with equal instances, shared alias (see notes below) |
| 7 | `mod-7-include-export` | done (rev 53, base `70b442f`) — (222 tests passed, green)(expected: 222 tests = 215 + 7 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n291–n294, n291b, n293b, n294b | Files: `07, 08, 11, 15, ARCHITECTURE.md`; `ImportItem.kind` 4 = `include`, 5 = `export` (parsed in 07, no AST change), `ReExport` + `ModuleInfo.reexports` (08), `includeFile` / `exportModule` / `includedHasStarExports` and the re-export merge in `buildModuleExports` (11), `skImport` runs an include in place (15); no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps: see the Round 7 notes below |
| 8 | `mod-8-search-paths` | done (rev 54, base `d47e179`) — (227 tests passed, green) (expected: 227 tests = 222 + 5 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n295–n297, n295b, n297b | Files: `11, ARCHITECTURE.md` (+ helper modules in `tests/new/lib/`); `resolveImportPath` rewritten, new helpers `importCandidatesIn` / `addSearchDir` / `importSearchDirs` (11); order: file dir → its `lib/` → cwd → `NASH_PATH` → app `std/`, `lib/`; `./` `../` strict, absolute paths, `pkg/pkg.nash`, normalised result, searched-list error; no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps: see the Round 8 notes below |
| 9 | `mod-9-repl` | done (rev 55, base `d47e179`) — (228 passed, 0 failed, 0 skipped; `tools/run_repl_tests.py`: 2 REPL tests ok; in sync: 48 lexer words, 242 builtins typed, 248 documented rows; green) (`run_tests.py`: 228 = 227 + `tests/repl/_start.nash`, the empty start script of the REPL tests, which `run_tests.py` counts as a test) | n298–n299 (`tests/repl/`) | Files: `16, 17, 19, 21, 24, ARCHITECTURE.md` (+ new `tools/run_repl_tests.py`, `tests/repl/`); `moduleMemberNames` / `completeModuleName` (19), `inspectModule` / `inspectModuleMember` / `printModulesTable` / `moduleAliasNames` / `moduleBindingNotes` / `printTypeInfo` (21), commands `:modules` and `:complete` (24); `TcSnapshot.curReexports` (21, mirrors `ModuleInfo.reexports`); `:load` rollback (24); `from` / `include` / `export` in `NashKeywords` (16); no new `TypeChecker` / `TypeScope` field; known gaps: see the Round 9 notes below |
| 10 | `mod-10-polish` | done (rev 57, base `f95b58f`) — (231 tests passed, `tools/run_repl_tests.py`: n298, n299 ok; in sync: 48 lexer words, 242 builtins typed, 248 documented rows; green) | n300–n302 | Files: `22, tools/check_sync.py, ARCHITECTURE.md` (+ helper modules `tests/new/lib/m300_*`, `m301_*`, `m302_*`); `ManualSource` (22): manual section 9 MODULES rewritten, section 12 gets `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules`, `:complete`, section 13 gets the module limits; `manual_problems` (check 6 of `check_sync.py`: 78 columns, numbered headings, one `@@KEYWORDS@@` and one `@@BUILTINS@@`, closed fences); no compiler source change and no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps of the whole workstream: Round 10 notes below |

**Round 1 notes (rev 47).**
* The root scope of every scope chain carries `homeModule: ModuleInfo`; `lookupSym(s, name)` keeps its signature, walks the chain and then the root module's `activeImports` — no call site changed.
* Imports are **direct only** (not transitive); re-export comes with `mod-7`. Since `mod-6` an unqualified value or type provided by two imports is an error (`lookupSym` itself still returns the last import; the check is `checkAmbiguousSym` / `checkAmbiguousType`).
* All top-level symbols of a module are visible to its importers until `mod-4` (`*` export). `importAllows` already honours `allowed` / `excluded` / `isNilImport` (filled by `mod-5`).
* Still global until `mod-3`: `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`. A generic proc is instantiated in the *calling* module's global context (`enterGlobalContext`), so its body sees the caller's imports, not necessarily its home module's private helpers — to be fixed with `ModuleInfo.genericProcs` in `mod-3`.
* REPL: `whos` lists only the REPL module's own globals (imported symbols are no longer copied into it); full REPL handling is `mod-9`.

**Round 2 notes (rev 48).**
* `exportScope(m)` (08) returns `m.exports` when non-nil and falls back to `m.scope`, so `mod-4` only needs to populate `m.exports` and all qualified lookups automatically respect `*` visibility.
* `lookupModuleAlias(tc, alias)` checks `isLocalSym(tc.scope, alias)` first: a local variable or parameter with the same name as an imported module shadows the module alias inside that scope, whereas another imported symbol of the same name does not.
* `ModuleInfo.genericProcs` is now populated alongside `tc.genericProcs` in `skProc` (11), and `collectModuleGenericProcs(mods, name)` (10) selects generic proc templates belonging to `mods` for `mod.fn(...)` and `mod.fn[T](...)`.
* Qualified variable reads/writes (`mod.x`, `mod.x = v`, `mod.x += 1`, `for x in mod.xs.mitems`), enum members (`mod.member` and `mod.EnumType.member`, including in `case` pattern tags via `staticLiteralTag`), proc/overload/iterator calls (`mod.f(a, k = v)`), and explicit generic calls (`mod.f[T](x)`) are all rewritten in place into bound `ekIdent`/`ekCall` nodes — the VM needed no changes.
* Next is Round 3 (`mod-3-qualified-types`): regenerate `interfaces.txt` first (new helpers in `08` and `10`), then provide `04, 07, 08, 10, 11, ARCHITECTURE.md`.

**Round 3 notes (rev 49).**
* `mod.T` reads `ModuleInfo.types` / `genericTypes`, filled by `skTypeDecl` (11). `mod-4` must apply `*` visibility in `lookupModuleType` / `lookupModuleGenericType` (08), which do not use `exportScope`.
* `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs` are still global: unqualified type names are visible across modules, and two modules must not declare types of the same name (`sameType` compares names; generic instances are cached by `Name[args]`). This deviates from 19.2 item 2; `mod-6` only detects the clash of unqualified type names (see the Round 6 notes), the registry itself is still global.
* A generic type or proc of another module is checked in that module's context (`enterHome` / `leaveHome`, 10). Its body may still call procs and operators of the instantiating module (`ModuleInfo.mixinFrom`, `collectProcCandidates`), but not its variables or constants. Generic proc instances are declared in the home module's scope.
* Qualified forms are rewritten to plain type names (constructor, `of`, `newException`, `except`): the VM is unchanged.
* Not done: `object of mod.Parent` (the parser still expects a plain parent name).
* No new `TypeChecker` / `TypeScope` fields, so `TcSnapshot` (21) is unchanged.
* Round 4 (`mod-4-export-star`) pre-scans a module's top-level AST for any `*` marker before type-checking it; this is necessary because a later marker makes earlier unmarked declarations private too. `ModuleInfo.exports` filters both symbol and overload tables; `ModuleInfo.types`, `genericTypes`, and `genericProcs` hold only exported qualified entries in strict modules. Local module scopes and the checker's global type registry retain private declarations for the defining module's own checks.
* Object-field privacy is recorded on `ObjectFieldDef` with the defining file path. Both field reads and named-field construction reject private fields from another file. Discriminator fields are private in strict modules because the current syntax has no export marker on the discriminator declaration.
* `lookupSym` and `collectProcCandidates` now consult `exportScope()` for unqualified imports; qualified type lookup already uses the module type tables, which Round 4 now filters. The global unqualified type registry remains as noted above; Round 6 reports ambiguous unqualified type names but does not make it per-module.
* Next is Round 5 (`mod-5-import-syntax`): regenerate `interfaces.txt`, then provide `04, 06, 07, 08, 10, 11, ARCHITECTURE.md`.

**Round 6 notes (rev 52).**
* Procs: `collectProcCandidates` and `collectModuleProcCandidates` (10) no longer de-duplicate imported procs by `sigKey`. An imported proc is dropped only when it is the same declaration (same global slot: diamond import, later re-export) or when a LOCAL proc has its signature (local shadows imported). Two modules exporting `f(int)` therefore both stay candidates, tie in `overloadScore` and give `ambiguous call to 'f'` (message unchanged, `userProcAccepts` untouched). Regular calls, UFCS `x.f()`, operators and `x.f` without parentheses all use that funnel, so they merge across modules alike.
* Values: `checkAmbiguousSym` (08) runs on the first visit of an `ekIdent` (10, `e.typ.isNil`). It is silent when the name is bound in the local scope chain, when only one import provides it (import filters `importAllows` applied) or when any provider is a proc; otherwise `TypeError: Ambiguous identifier 'x' (imported from both 'a' and 'b'); qualify it as 'a.x' or 'b.x'` (aliases of the bindings are used). Symbol identity: the global slot; enum constants compare slot and enum type (the built-in `mJan`..`dSun` are one symbol). A proc mixed with a non-proc of the same name is not reported (the old rule, last import, still applies).
* Types: `ModuleInfo.ownTypeNames` (filled by `skTypeDecl`, 11) lists the types a module declares itself; `checkAmbiguousType` (08) is called for every unqualified type name in `resolveTypeBase` and reports `Ambiguous type 'T' ...` when the module does not declare `T` itself and two direct imports export different types or generic types named `T` (`ModuleInfo.types` / `genericTypes`, filters applied; the same `NType` reached twice is one type).
* Still global (not solved by this round): `tc.types`, `tc.genericTypes`, `tc.genericProcs`. Two modules that declare a type of the same name still overwrite one another in `tc.types`, `sameType` compares objects by name, and a qualified constructor `a.T(...)` is rewritten to the plain name `T`; a per-module type registry (e.g. internal unique names) is future work, so the ambiguity error is the only supported way to use such modules together (or import only one of them). Unqualified types are also still visible without regard to `from M import` filters.
* Known gaps: generic procs from two modules whose instances have the same signature still resolve to the first (the `dupe` rule of `userProcAccepts`); `import a as m` + `import b as m` (one alias for two modules) still lets the last module win for qualified VARIABLES (qualified PROCS merge and tie like unqualified ones); a qualified read `m.x` is rewritten to an `ekIdent` named `x`, and when such an argument is checked twice (6.2) it is re-resolved by the unqualified name, which can bind another module's `x` when the name is ambiguous or not imported unqualified (pre-existing, fix = remember the bound symbol on the node); an ambiguity raised while an argument of a user proc call is checked speculatively is swallowed by `userProcAccepts` and shows up as that call's "No overload ... accepts" error.
* Existing helper modules that export the same non-proc name or the same proc signature AND are imported together AND used unqualified now fail with the new errors (before, the later import silently won): qualify, use `except` / `from M import`, or mark exports with `*`.
* Next is Round 7 (`mod-7-include-export`): regenerate `interfaces.txt` (new helpers in `08`), then provide `07, 08, 11, 15, ARCHITECTURE.md`.

**Round 7 notes (rev 53).**
* Syntax (07): `include a, "b/c"` (one `ImportItem` of kind 4 per file, no `as`), `export M`, `export M, N`, `export M except a, b` (kind 5; `except` needs a single module, no `as`). Both statements are top-level only (the `'import' is only allowed at top level` check of `skImport` covers them) and reuse `skImport`, so `impRawPaths` / `impItems` stay parallel and the VM dispatches on `impItems[0].kind`.
* `include` (11, `includeFile`): the file is resolved with `resolveImportPath` (mod-8 will change the search order for include as well), parsed and checked with `tc.checkStmt` directly in the CURRENT scope and `curModule`: it shares private symbols, may declare globals/procs/types and sees the includer's earlier declarations. `loadingStack` holds every module being imported and every file being included, so a cycle (`a` includes `b` includes `a`, a module including itself, an included file importing its includer) is `ImportError: Circular include detected: <path>` (or the existing `Circular import detected` when an import closes the cycle). The statements are stored in `s.impCompiled`; the VM (15) executes them in place at every execution of the statement (no once-per-file filter, unlike imports).
* `tc.curFile` is NOT switched to the included file (this replaces the earlier plan text): `ownerFile` of private object fields and `SymInfo.ownerFile` are compared with `curFile`, and an included declaration belongs to the including module. Consequence: a TypeError raised inside an included file names the including module's file with the line of the included file.
* Strictness: `includedHasStarExports` (11) pre-scans the `include`d files (recursively, one extra parse per file) so that a `*` marker inside an included file makes the including IMPORTED module strict from its first declaration (mod-4 decides privacy of fields while declaring). The main script has no strict mode, as before.
* `export M` (11, `exportModule`): `M` must already be imported by the current module, named by its alias, short name or a path (alias first when the name has no `/` or extension); otherwise `ImportError: Cannot export 'M': the module is not imported here`. It records `ReExport(modInfo, excluded)` in `curModule.reexports`; `buildModuleExports` merges, after the module's own symbols: the forwarded `exports.syms` / `exports.overloads` (the exporter's own symbol wins over a forwarded value, procs of one name merge de-duplicated by `(isGlobal, slot)`) and `types` / `genericTypes` / `genericProcs` (so `importer.T` works for a forwarded type). Chains work (`export` of a module that itself re-exports). Re-exports do not make a module strict and are not filtered by `*`. A repeated `export` of one module keeps only the names excluded by both statements. Nothing runs at execution time for an export: the module's statements ran with its `import`.
* Known gaps: `export` of single symbols (`export math.sin`) and of types by name is not supported (modules only); `from M import a` followed by `export M` forwards ALL of M's exports, not only `a`; an `export` in the main script / REPL is accepted and has no effect (nobody imports it); `export M except nope` does not check that `nope` exists; a failed REPL import does not roll back `ModuleInfo.reexports` (a field of a `ref` object that `TcSnapshot` copies by reference) — mod-9 verifies the rollback; `include` inside a top-level block (`if` ...) is accepted and checked in that block's scope.
* Next is Round 8 (`mod-8-search-paths`): regenerate `interfaces.txt` (new `ReExport` type in `08`, `includedHasStarExports` / `includeFile` / `exportModule` in `11`), then provide `11, ARCHITECTURE.md`. `resolveImportPath` is now also used by `include` and `export` (and by the star pre-scan), so its new search order and error text apply to all three.

**Round 8 notes (rev 54).**
* Order (11, `importSearchDirs`): directory of the importing file (`tc.dirStack[^1]`; the working directory when `dirStack` is empty), its `lib/`, the working directory, the `NASH_PATH` entries (`PathSep`-separated, empty entries skipped, relative entries are relative to the working directory), `getAppDir() / "std"` and `getAppDir() / "lib"` (only when they exist). A directory named twice is searched once. 19.4 used to put the working directory second; it now follows the Round 8 plan above (the project's own `lib/` wins over a stray file in the working directory). Behaviour change: before, the candidates alternated `dir/x.nash`, `cwd/x.nash`, `dir/x.nsh`, `cwd/x.nsh`; now every directory is tried completely (`.nash`, `.nsh`, package form) before the next one.
* Inside one directory (`importCandidatesIn`): `raw.nash`, `raw.nsh`, then, only when `raw` has no `.nash` / `.nsh` extension and `dir/raw` is a directory, `dir/raw/<last component of raw>.nash` / `.nsh` (`import pkg` -> `pkg/pkg.nash`, `import lib/pkg` -> `lib/pkg/pkg.nash`). A plain file wins over a package of the same name in the same directory.
* `./x` and `../x` are searched only in the importing file's directory (working directory without a current file); a path that `isAbsolute` is used as is (nothing is searched). These two forms are what `"../x"` / `"./x"` mean in `import "../x"` / `include "./x"`.
* CONTRACT: the returned path is `normalizedPath(absolutePath(file))`. The path is the key of `tc.modules`, `tc.loadedModules` and `tc.loadingStack`, so `lib/a` imported from two directories (or through `../`) is one module, and the circular-import text shows a clean path.
* Error: `ImportError: Module not found: 'x' (searched: <dir>, <dir>, ...)` lists every searched directory (an absolute path says `absolute path`); for a plain name it ends with `; NASH_PATH is not set` when the variable is empty. The text still starts with the old `Module not found: 'x'`.
* `include`, `export M` (when `M` is a path) and the star pre-scan of `include`d files (`includedHasStarExports`) call the same `resolveImportPath`, so they follow the new order.
* Not tested automatically: `NASH_PATH`, the application's `std/` / `lib/` and absolute paths (Nash has no `putEnv`/`getEnv` builtin and the runner cannot set the environment; absolute paths depend on the machine). Manual check for `NASH_PATH`: put `proc np297(): int = 1` into `/tmp/np/np297.nash`, then run a script with `import np297` and `echo np297()` as `NASH_PATH=/tmp/np <nash> script.nash`.
* Known gaps: only `/` separators are recognised for `./` and `../`; the parser's handling of `./` and `../` paths (07, `parseImportItem`, not changed here) is only exercised with quoted paths (n297); a `:`-separated `NASH_PATH` is split with `PathSep` of the build platform; the REPL has no current file, so it searches the working directory, its `lib/`, `NASH_PATH` and the application directories (completion of module names is Round 9).
* Next is Round 9 (`mod-9-repl`): regenerate `interfaces.txt` (new `importCandidatesIn` / `addSearchDir` / `importSearchDirs` in `11`), then provide `16, 17, 19, 21, 24, ARCHITECTURE.md`. `import <Tab>` completion can reuse `importSearchDirs(tc)` (11 comes before 19 in the include order).

**Round 9 notes (rev 55).**
* Completion (19): `alias.<Tab>` uses `lookupModuleAlias` first (a local variable of that name shadows the alias), then enum types, then the receiver's methods, as before. `moduleMemberNames(mods)` is the single list of exported names (`exportScope(m)` syms and overloads, `m.types`, `m.genericTypes`, `m.genericProcs`); `?alias` and `:modules` (21) use the same tables. `completeModuleName` follows `resolveImportPath`: `./x` / `../x` only the importing file's directory (the working directory in the REPL), an absolute prefix is listed as typed, anything else searches every `importSearchDirs(tc)` directory. Quoted paths (`import "lib/x`) still use the file completion of strings.
* The ghost hint (20) calls `getCompletions` on every key press, so `import ` + nothing typed offers the first module of the search path as a hint; `completeModuleName` only reads directories (no process).
* Introspection (21): `?alias.member` looks at proc candidates first (`collectModuleProcCandidates`), then `lookupQualifiedSym`, then module types, generic types and generic procs; private object fields (`ObjectFieldDef.isPrivate`) are hidden. A name that is not exported prints `Module 'm' does not export 'x'.` on stderr and does not fall through to the expression check.
* Rollback: `TcSnapshot` now copies `curModule.reexports` (the known gap of the Round 7 notes). The other `ModuleInfo` tables of the REPL's own module (`types`, `genericTypes`, `genericProcs`, `exports`, `ownTypeNames`) are NOT rolled back: nobody imports the REPL module, so they are only visible through `?` of itself. A module created by a failed import lives only in the copy of `tc.modules` that the snapshot holds, so it disappears with the restore; `tc.loadedModules` / `loadingStack` are restored as before. `:load` now restores after a `NashCompileError` (parse, type check, import errors); a runtime error of the loaded file does not roll back (the VM state is consistent with the checker then).
* Tests: n298 / n299 run through `tools/run_repl_tests.py` because they need stdin. A plain `nash` with a piped stdin runs stdin as a script (25), so the runner starts `nash -i _start.nash` (an empty script, `tests/repl/_start.nash`); it assumes `replLoop` and the line reader (20, 23) also work without a terminal (non-tty branch of `evalReplInput`). With `-i` the REPL's `dirStack` is the directory of `_start.nash`, i.e. `tests/repl`. Their expected files list lines in order (exact, `~` substring, `NOT:`) so unrelated output does not break them.
* Known gaps: `from M import <Tab>` / `import M except <Tab>` do not complete the names of `M`; `export <Tab>` completes files, not the imported aliases; `ManualSource` (22) was not updated yet (done in mod-10); a module whose body fails at RUN time stays registered in `tc.loadedModules` (the VM already ran part of it), so a second `import` of it in the REPL is a no-op; `:modules` does not show which names an `except` / `from` filter hides, only the filter text.
* Next is Round 10 (`mod-10-polish`): regenerate `interfaces.txt` (new procs in `19` and `21`), then provide `22, tools/check_sync.py, ARCHITECTURE.md`; the manual must also describe `:modules`, `?mod`, `?mod.sym` and `:complete`.

**Round 10 notes (rev 57).**
* Manual (22): `ManualSource` section 9 (MODULES) now covers the five import forms, `include` / `export`, qualified use, `*` visibility, name clashes, the search order and the top-level rules; section 12 lists `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules`, `:complete` and that a failed import / `:load` is rolled back; section 13 lists the module limits. The lines of the manual are checked by check 6 of `tools/check_sync.py` (`manual_problems`).
* Tests: n300 (legacy modules), n301 and n302 (strict modules) are written to work with the GLOBAL type and converter registry: n300 relies on a converter of `m300_base` applying in `main` although `main` only imports `m300_mid`; n302 never reads `e.msg` of a type declared in a strict module (it uses `getCurrentExceptionMsg()`), because an inherited `msg` field of such a type might be flagged private by the Round 4 rule. If one of them fails, first check whether the failure is one of the gaps below before changing the test.
* Final state of the module system (what is true after round 10): per-module scopes with `ModuleInfo` (1); qualified values, procs, generics, enum members and assignment (2); qualified types, constructors, `of`, `except` (3); opt-in strict `*` visibility and private object fields (4); `import as` / `except`, `from import`, `from import nil` (5); overload merging and ambiguity errors (6); `include` and `export` (7); search paths and packages (8); REPL completion, `?alias`, `:modules`, `:complete`, rollback (9); manual and checks (10). The VM changed in one place (`include`).
* Consolidated known gaps (each was found in the round named; none is a regression): (a) types, generic types, generic procs and converters are global (rounds 1, 3, 6): same-named types of two modules overwrite each other in `tc.types`, a qualified constructor is rewritten to the plain name, unqualified types ignore `from M import` / `except`, a converter of a loaded module applies in every module; (b) generic procs of two modules whose instances have one signature resolve to the first, and `import a as m` + `import b as m` lets the last module win for qualified variables (6); (c) a qualified read `m.x` is rewritten to an `ekIdent` named `x`, so a second check of the same argument re-resolves it by the unqualified name; an ambiguity raised while an argument is checked speculatively shows up as that call's "No overload ... accepts" error (6); (d) `object of m.Parent` is not parsed (3); (e) `export` forwards whole modules only, `from M import a` + `export M` forwards all of M, `export` in the main script / REPL has no effect, `export M except nope` does not check `nope`, `include` inside a top-level block is accepted (7); (f) `./` and `../` need `/`, symbolic links are not resolved, `NASH_PATH` / absolute paths / the application's `std/` have no automatic test (8); (g) REPL: `from M import <Tab>` and `export <Tab>` do not complete names, a module that fails at run time stays in `tc.loadedModules`, `:modules` does not list the names a filter hides, the other `ModuleInfo` tables of the REPL's own module are not rolled back (9).
* A per-module type registry (gap a) is the natural next project: give every declared type a unique internal name (module path + name), keep the printed name, and make `resolveTypeBase` / `sameType` / the generic caches use it. It touches 04, 05, 08, 10, 11 and every place that compares `NType.name`; plan it as its own roadmap section, not as a quick fix.
* `interfaces.txt` needs no regeneration for this round (no Nim signature changed). The work board row in 14.9 still says "round 9/10 delivered": the maintainer updates it after the green run (14.3 step 6), together with the "Last verified state" test count.

### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)

When starting a fresh chat for Round `N`:
1. **Maintainer gives the AI:** `ARCHITECTURE.md`, `interfaces.txt`, `tools/patch_engine.py`, `tools/patch_template.py`, and the exact `src/*.nim` files listed for Round `N` in 19.5/19.6 (packed via `tools/pack.py` or uploaded directly), with the prompt: *"ทำ Round N (`mod-N-...`) ของ Section 19 ใน ARCHITECTURE.md"*.
2. **AI must:**
   * Read Sections 0, 10, 14, and 19 of `ARCHITECTURE.md` first.
   * Verify the base commit hash and check that all required files for Round `N` are present (if any file is missing, stop and ask the maintainer — rule R7/R10).
   * Implement ONLY Round `N`'s scope (rule R4). Follow the R9 rule strictly (no new `TypeKind`, `ValKind`, `ExprKind`, `StmtKind`, or `TokKind` enum members).
   * Deliver one self-contained patch script `tools/patch_mod<N>_<topic>.py` that includes:
     1. The code edits in `src/*.nim`
     2. New test files `tests/new/n2XX_*.nash` + `.expected` (and helper modules in `tests/new/lib/`) via `p.new_file(...)`
     3. An edit to `ARCHITECTURE.md` updating the revision line, history, Section 19.6 status board (marking Round `N` as `delivered` and recording any implementation notes for Round `N+1`).
   * Conclude with the standard **HAND-OFF NOTE** (14.5) stating the files changed, tests added, `check_sync.py` / `interfaces.txt` reminders, and what Round `N+1` needs next.

---
