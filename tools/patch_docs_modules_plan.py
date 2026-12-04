#!/usr/bin/env python3
"""
Docs-only patch: add Section 19 (Nim-grade Import, Export & Module Namespaces roadmap,
architecture design, invariants, 10-round patch plan, and status board) to ARCHITECTURE.md,
and update the revision history and work board (14.9).

Run from the repository root:
    python3 tools/patch_docs_modules_plan.py --dry-run
    python3 tools/patch_docs_modules_plan.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-modules-plan",
          title="docs only: roadmap and 10-round plan for Nim-grade module/import/namespace system (section 19)",
          requires=[])

# base commit seen by the author: 06e8716

p.edit("ARCHITECTURE.md", "bump revision to 46 and add history entry",
"""**Revision 45** (2026-12-02). History: rev 1 = architecture + first collaboration rules;""",
"""**Revision 46** (2026-12-02). History: rev 1 = architecture + first collaboration rules;""")

p.edit("ARCHITECTURE.md", "append rev 46 to revision history",
"""rev 45 = REPL line & block editors track physical wrapped rows across soft-wrapped input lines (with VT100 delayed-wrap resolution) and clip ghost hints to the remaining columns of the current row (18, 20, 23; section 13); (187 tests passed - green;in sync: 45 lexer words, 242 builtins typed, 248)
> Audience: the human maintainer and AI chat assistants working on Nash:""",
"""rev 45 = REPL line & block editors track physical wrapped rows across soft-wrapped input lines (with VT100 delayed-wrap resolution) and clip ghost hints to the remaining columns of the current row (18, 20, 23; section 13); (187 tests passed - green;in sync: 45 lexer words, 242 builtins typed, 248);
rev 46 = docs only: roadmap and 10-round patch plan for the Nim-grade module / import / namespace / export system (14.9, 15, 19); no source change.
> Audience: the human maintainer and AI chat assistants working on Nash:""")

p.edit("ARCHITECTURE.md", "add modules workstream to 14.9 work board",
"""| HTML parser, `HtmlNode`, CSS selectors (patches `html-1-dom` … `html-5-polish`, plan in section 18) | Claude | master | 04, 05, 08, 09, 13, 16, 17, 19 (+ new 03b, 03c) | rounds 1-4 done (rev 38, 177 tests green), round 5 planned (status: 18.6) |
### 14.10 Switching sessions, and occasional parallel work""",
"""| HTML parser, `HtmlNode`, CSS selectors (patches `html-1-dom` … `html-5-polish`, plan in section 18) | Claude | master | 04, 05, 08, 09, 13, 16, 17, 19 (+ new 03b, 03c) | done (rev 40, 184 tests green, status: 18.6) |
| Nim-grade modules, `import`/`from`/`include`/`export` & namespaces (patches `mod-1-isolation` … `mod-10-polish`, plan in section 19) | Claude / Gemini | master | 04, 06, 07, 08, 10, 11, 14, 15, 16, 17, 19, 21, 22, 24 | planned: 10 rounds (status: 19.6) |
### 14.10 Switching sessions, and occasional parallel work""")

p.edit("ARCHITECTURE.md", "point section 15 roadmap to section 19",
"""Planned order (language side): import/namespaces (named arguments for procs and builtins, and
`set[T]`/`HashSet[T]`, are done). REPL side: fix `TcSnapshot`, keyword lists, Tab menu
(the `:full_help` manual is done: keep it in sync, section 13).""",
"""Planned order (language side): Nim-grade import/namespaces (10-round plan and architecture in section 19; named arguments for procs and builtins, and
`set[T]`/`HashSet[T]`, are done). REPL side: fix `TcSnapshot`, keyword lists, Tab menu
(the `:full_help` manual is done: keep it in sync, section 13).""")

p.edit("ARCHITECTURE.md", "add Section 19 (Module, Import, Export & Namespace system roadmap)",
"""### 18.7 How to continue in a fresh chat

Give the new chat: this file, the files the round touches (`tools/pack.py` output or the listed `src/*.nim`), `interfaces.txt`, `tools/patch_engine.py`,
`tools/patch_template.py`, and the one-line task "continue the HTML work: do round N of section 18". The chat must (1) read sections 0, 14 and 18, (2) ask for any file it
needs that is missing (R7/R10), (3) deliver the round's patch (+ the update of 18.6 inside the same patch), (4) end with a hand-off note whose "Next session" line names round N+1.
If the status board says a round is `delivered` but the maintainer has not reported a green run, ask for the test output before starting the next one.
""",
"""### 18.7 How to continue in a fresh chat

Give the new chat: this file, the files the round touches (`tools/pack.py` output or the listed `src/*.nim`), `interfaces.txt`, `tools/patch_engine.py`,
`tools/patch_template.py`, and the one-line task "continue the HTML work: do round N of section 18". The chat must (1) read sections 0, 14 and 18, (2) ask for any file it
needs that is missing (R7/R10), (3) deliver the round's patch (+ the update of 18.6 inside the same patch), (4) end with a hand-off note whose "Next session" line names round N+1.
If the status board says a round is `delivered` but the maintainer has not reported a green run, ask for the test output before starting the next one.

---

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
   When checking a module `M`, the TypeChecker swaps `tc.globalScope`, `tc.scope`, `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`, and `tc.curFile` to `M`'s tables (with built-in types pre-populated), and restores the importer's tables in a `finally` block. `tc.nextGlobalSlot` and `tc.nextProcId` remain global across the whole compilation.
3. **Backward-compatible `*` visibility rule ("Opt-in Strict Visibility"):**
   Existing 187 tests have helper modules in `tests/*/lib/*.nash` that do not write `*` on their declarations. To avoid breaking any existing test while supporting Nim's `*` export rule:
   * If a module has **at least one** `*` export marker (`M.hasStarExports == true`), **strict Nim visibility** applies: ONLY declarations marked with `*` (and enum members of an exported `enum*`) are placed into `M.exports`. Unmarked declarations stay private to `M.scope`.
   * If a module has **zero** `*` markers (`M.hasStarExports == false`, legacy/script module), **all** top-level declarations in `M` are exported into `M.exports` automatically.
   * For object fields: if an object declaration in a module with `hasStarExports == true` marks at least one field with `*` (or the module has `hasStarExports`), unmarked fields get `ObjectFieldDef.isPrivate = true` and `ownerFile = tc.curFile`; accessing or constructing a private field when `tc.curFile != fd.ownerFile` is a `TypeError`.
4. **How `ImportBinding` and unqualified lookup work (ambiguity vs overload merging):**
   Each module/REPL context keeps `activeImports: seq[ImportBinding]` (and `moduleAliases: Table[string, seq[ModuleInfo]]` for `alias.sym` lookup; multiple modules can share an alias as in Nim):
   * `ImportBinding`: `modInfo: ModuleInfo`, `alias: string`, `isFrom: bool`, `allowed: seq[string]` (for `from M import a, b`), `excluded: seq[string]` (for `import M except a, b`), `isNilImport: bool` (for `from M import nil`).
   * **Local shadowing:** A symbol declared in the current file's own `scope` chain ALWAYS shadows imported symbols of the same name without error (just like Nim).
   * **Unqualified imported lookup (variables / constants / types):** If a name is not found in the local `scope` chain, the checker scans `activeImports` (where the symbol passes `isNilImport`/`allowed`/`excluded` filters). If found in **1** module, it returns that `SymInfo`/`NType`. If found in **2 or more** distinct modules (same symbol identity `ownerFile + slot` de-duplicated for diamond imports), it raises `TypeError`: `"Ambiguous identifier 'x' (imported from both 'a' and 'b'); qualify it as 'a.x' or 'b.x'"`.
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

Module lookup order for `import foo/bar` (when not an explicit relative `./` or `../` or absolute path):
1. Directory of the current file (`tc.dirStack[^1]`, if any)
2. Current working directory (`getCurrentDir()`)
3. `lib/` subdirectory next to the current file (`tc.dirStack[^1] / "lib"`)
4. Colon-separated directories in environment variable `NASH_PATH` (if set)
5. Standard library directory next to the `nash` binary (`getAppDir() / "std"` and `getAppDir() / "lib"`, if they exist)
Extensions tried in each directory: `.nash`, `.nsh` (unless already ending in `.nash`/`.nsh`).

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
  * **Tests:** `n287`–`n290` (cross-module proc overload merging, cross-module UFCS, ambiguity error on conflicting vars/types, ambiguity error on identical proc signatures, diamond import deduplication).

* **Round 7 — `mod-7-include-export`: `include` statement & `export` (re-exporting modules/symbols).**
  * **What it does:** Implement `include path` and `export mod` (and `export mod except a, b`) in `07_parser.nim` (using `tokImport` lexeme `"include"` / `"export"`, already added in Round 5) and `11_typechecker_stmt.nim`.
    * `include`: parses the target file and type-checks/executes its statements **directly in the current module's scope** (sharing private symbols, with `dirStack` and `curFile` updated, and circular `include` detection via `loadingStack`).
    * `export`: forwards another module's `exports` (or specific exported symbols) into the current module's `exports` table so importers of the current module receive them automatically (Nim's `export` semantics).
  * **Files needed:** `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/11_typechecker_stmt.nim`, `src/15_vm_exec.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n291`–`n294` (`include` sharing local/private scope, `export` forwarding a submodule's API, `export except`, circular include error).

* **Round 8 — `mod-8-search-paths`: Search paths (`NASH_PATH`, `lib/`, app `std/`) & relative imports.**
  * **What it does:** Upgrade `resolveImportPath` in `11_typechecker_stmt.nim` to support:
    1. Explicit relative paths (`./foo`, `../bar`) resolved strictly against `tc.dirStack[^1]`.
    2. Standard search order: current file's dir -> `tc.dirStack[^1] / "lib"` -> cwd -> `NASH_PATH` entries -> `getAppDir() / "std"` & `getAppDir() / "lib"`.
    3. Directory package shorthand: `import pkg` resolves `pkg/pkg.nash` if `pkg` is a directory.
    4. Clear error messages listing the searched locations when a module is not found.
  * **Files needed:** `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n295`–`n297` (`lib/` lookup, directory package `pkg/pkg.nash`, relative `../` import, `NASH_PATH` via `putEnv` or test layout).

* **Round 9 — `mod-9-repl`: REPL integration (`mod.<Tab>`, `?mod`, `?mod.sym`, `:modules`, `TcSnapshot`).**
  * **What it does:** Update REPL completion (`19_completion.nim`), highlighting (`17_repl_highlight.nim`), and introspection (`21_repl_engine.nim`, `24_repl_loop.nim`):
    * Typing `modAlias.<Tab>` offers all exported symbols, procs, and types of `modAlias`.
    * Typing `import <Tab>` or `include <Tab>` completes `.nash` files/directories.
    * `?modAlias` shows the module's file path and exported symbols; `?modAlias.sym` inspects the specific symbol/proc/type in that module.
    * `:modules` (or `%modules`) lists loaded modules and their aliases.
    * Verify `TcSnapshot` rollback when an `import` in the REPL fails partway through.
  * **Files needed:** `src/16_runner_docs.nim`, `src/17_repl_highlight.nim`, `src/19_completion.nim`, `src/21_repl_engine.nim`, `src/24_repl_loop.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n298`–`n299` (scripted tests or `--check` verification; REPL rollback & inspection).

* **Round 10 — `mod-10-polish`: `:full_help` manual, `check_sync.py`, `interfaces.txt` & final polish.**
  * **What it does:** Update `ManualSource` in `src/22_pager_manual.nim` (Section 9 "MODULES" and Section 13 "KNOWN LIMITS", keeping lines <= 78 cols per Section 13 rule). Update Section 6, Section 8, Section 15, and Section 17 (Decision Log) of `ARCHITECTURE.md` to reflect the completed module system. Add edge-case tests (generics + closures + converters across 3-level module chains).
  * **Files needed:** `src/22_pager_manual.nim`, `tools/check_sync.py`, `ARCHITECTURE.md`.
  * **Tests:** `n300`–`n302` (end-to-end multi-module stress test: converters, generic procs, closures, iterators, and exceptions across modules).

### 19.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-modules-plan` | delivered (rev 46) | — | this section (architecture + 10-round plan) |
| 1 | `mod-1-isolation` | planned | n270–n271 | Files: `08, 10, 11, 16, 21, ARCHITECTURE.md` |
| 2 | `mod-2-qualified-expr` | planned | n272–n274 | Files: `08, 10, 11, ARCHITECTURE.md` |
| 3 | `mod-3-qualified-types` | planned | n275–n277 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md` |
| 4 | `mod-4-export-star` | planned | n278–n281 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md` |
| 5 | `mod-5-import-syntax` | planned | n282–n286 | Files: `04, 06, 07, 08, 10, 11, ARCHITECTURE.md` (run `check_sync.py`) |
| 6 | `mod-6-ambiguity-overloads` | planned | n287–n290 | Files: `08, 10, 11, ARCHITECTURE.md` |
| 7 | `mod-7-include-export` | planned | n291–n294 | Files: `07, 08, 11, 15, ARCHITECTURE.md` |
| 8 | `mod-8-search-paths` | planned | n295–n297 | Files: `11, ARCHITECTURE.md` |
| 9 | `mod-9-repl` | planned | n298–n299 | Files: `16, 17, 19, 21, 24, ARCHITECTURE.md` |
| 10 | `mod-10-polish` | planned | n300–n302 | Files: `22, tools/check_sync.py, ARCHITECTURE.md` |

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
""")

p.run()
