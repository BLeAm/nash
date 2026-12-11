# Nash — Roadmap 20: native standard-library modules

> Part of the Nash documentation set; the section map is in [../../ARCHITECTURE.md](../../ARCHITECTURE.md). Until rev 116 everything was one file, and the **section numbers are the original ones**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up in that map.
> Session pack for a round of this roadmap: `ARCHITECTURE.md` + `docs/COLLABORATION.md` + this file (+ `interfaces.txt`, `tools.txt` and the sources the round lists). The hand-off lists below that say `ARCHITECTURE.md` mean this pack, and "section N of ARCHITECTURE.md" means this file.

## 20. Native standard-library modules (`import times`, `json`, `html`) — roadmap and status

**Read this section first when you start or continue this workstream in a fresh chat.** It is the shared memory and contract of the whole
workstream (rule R8: every round's patch MUST update the status board in 20.6 and any design detail in 20.2-20.5 that changed in that round).
Section 19 (the module system) must be read first: this project reuses its machinery and does not change it.

### 20.1 Goal

Today every builtin function and builtin type is visible everywhere (section 9; the date/time types are "always visible", `NOTE(design)` in `newTypeChecker`, 08). The maintainer wants the
Nim way: a script says which library it uses, and a library of the language itself is a module like any other.

```nim
import times, json, html            # native modules: no file is looked up
var res = html.parseHtml(src)        # qualified use
var res2 = parseHtml(src)            # unqualified use (the module is imported)
var t = times.now                    # qualified zero-arg call without () works too!
import html as h                     # h.parseHtml(src); parseHtml alone is then an error
from json import toJson              # only toJson unqualified, json.xxx always works
import json except toJsonPretty
from times import nil                # qualified only
```

Without the import a builtin of such a module is an error (20.2 item 4): `Unknown proc 'parseHtml' (builtin of module 'html': add 'import html')`.
Only **`times`**, **`json`**, and **`html`** require an explicit `import`; **`re`**, **`unicode`**, **`os`**, **`osproc`**, and **`sets`** remain always-available core builtins without importing.

### 20.2 Design and invariants (do not violate these, section 10 style)

1. **A native module is a `ModuleInfo`, not a file.** New fields on `ModuleInfo` (08, a ref object, NOT a `TypeChecker` field): `isNative: bool`, `nativeName: string`. It has no `scope` entries, no slots, no
   statements (`impCompiled` stays empty for it). `import html` calls the same `addImportBinding` / `bindImportItem` as a file import, so `as`, `except`, `from M import a, b`, `from M import nil`,
   `include`-free repeated imports (`mergeImportFilter`) and `export html` (a native module may be re-exported like any other) need no new code. R9: no `tkModule` / `vkModule`, no new enum member.
2. **The registry is ONE table**, in a new file `src/08b_std_modules.nim` (included after 08, before 09): module name (`"times"`, `"json"`, `"html"`) -> builtin names, and later (round 3) type names and enum constants. Helpers:
   `nativeModuleOf(name: string): string` (owner of a builtin name, `""` = core), `nativeModuleNames()`, `nativeMembers(module)`. It cannot read `BuiltinDocs` (16 comes after 08-11), so
   `tools/check_sync.py` gets a check 7: every `BuiltinDocs` row whose category is mapped (`HTML` -> `html`, `Date/Time` -> `times`, `JSON` -> `json`) is in the table
   and the table names only documented builtins. Categories that mix modules and core (`Table/JSON`, 6 rows) are classified name by name in the table, with a comment per name.
   `Regex`, `Unicode`, `OS`, `Process`, and `Set` stay in core (`""`). A name belongs to a native module only when NO core builtin shares it: the author greps the `of "name":` labels of 09 and 13 for every name he moves; a shared name stays core.
3. **Qualified calls (`html.parseHtml(x)`) AND zero-arg dot calls (`times.now`) reuse the module branches of `checkExpr` (10).**
   * In the `ekCall` branch where `lookupModuleAlias` returns modules: when one of them is native and owns `mname`, the call is rewritten in place to the plain `ekIdent` call `mname(args)` and checked by `checkBuiltinCall` (09), so named arguments, UFCS-style argument order and the VM are unchanged.
   * In the `ekDot` branch where `lookupModuleAlias` returns modules (per Decision E): when one of them is native and owns `e.dotField`, rewrite `e` in place into a 0-arg `ekCall` (`mname()`) and check it via `checkBuiltinCall(tc, mname, @[], e.line)` so `times.now`, `times.utc`, `times.local`, `times.getTime`, `times.epochTime` work without parentheses!
   * A qualified call always works whatever `from M import` / `except` filters say (as for file modules, 19.1). An unknown name gives `Undeclared proc 'x' in module 'html'` (or `'Undeclared identifier'`).
   * INVARIANT (6.2: argument expressions may be checked several times): from round 2 on, the rewritten `ekCall` carries `Expr.callStd: bool` (set by the rewrite, read by the gate) so re-checking an argument passes the gate even under `import html as h` or `from html import nil`.
4. **Visibility = one gate, in front of the builtin typing.** `nativeVisible(tc, name)` (08b): true when `name` is core, or when the current module (`tc.curModule.activeImports`)
   has a binding of the owning native module that passes `importAllows(binding, name)`. It is called at the top of `checkBuiltinCall` (09), which returns `(false, nil)` when the name is not visible, so
   the three call sites in 10 (receiver without parentheses `n.text`, method style `x.f(a)`, plain `f(a)`) need no change and user procs of the same name keep working (user procs are tried first, 6.3).
   `builtinAcceptsNamed` / `arrangeBuiltinNamed` (10) are name based and run BEFORE `checkBuiltinCall`: they must test `nativeVisible` too. The final "Unknown method or proc" / "Undeclared" errors add
   the hint `(builtin of module 'html': add 'import html')` through `nativeHint(name)` (08b). The internal builtins the operators are lowered to (`tmOpNames`: `timeAdd` ...) are NOT in the registry and
   stay ungated: an operator on a `DateTime` works wherever a `DateTime` value exists.
5. **No permanent CLI flags — requiring `import times, json, html` becomes the standard default behaviour (Decision B).**
   Rev 67 removed the transition field `TypeChecker.strictStd`; the gate has no switch.
6. **Types and enum constants (round 3, implemented in rev 62):** `HtmlNode` (html), `JsonNode` (json), `DateTime`, `Duration`, `TimeInterval`, `Timezone`, `Month`, `WeekDay` (times) and the enum constants `mJan..mDec`, `dMon..dSun` (times; read from `tMonth` / `tWeekDay`, never listed twice) are gated; `Regex`, `Rune`, `Process`, `HashSet` stay core.
   * Registry (08b): `NativeHtmlTypes` / `NativeJsonTypes` / `NativeTimesTypes`, `nativeTypeNames(module)`, `nativeTypeOwner(name)`, `nativeTypeValue(name)` (the canonical `NType`, never `tc.types[name]`, which a user type of the same name may have replaced).
   * `getOrCreateNativeModule` (08b) fills `ModuleInfo.types` and, for `times`, the enum constants into the native scope, so `html.HtmlNode`, `times.Month`, `times.mJan` and `times.Month.mJan` use the ordinary qualified lookup of section 19 (`lookupModuleType`, `lookupQualifiedSym`; no new code in 10). `from times import Month, mJan` passes `bindImportItem` (11) for the same reason.
   * Gate for a type NAME: `requireNativeType` (08b, forward-declared in 08) is called for an UNQUALIFIED name in `resolveTypeBase` (08), `exprToType` (10), `Month.mJan` (10) and an object constructor `DateTime(...)` (10). It passes when `strictStd` is off, when the current module declares a type of that name (`ownTypeNames`), or when `nativeOwnerVisible` finds a binding by the rule of `nativeVisible` (a `from` binding or the module bound under its own name, and `importAllows(binding, TYPE name)`): `from times import now` does NOT offer `DateTime`, and `import times as t` offers only `t.DateTime`.
   * Gate for a constant: `checkNativeConst` (08b) runs on the FIRST visit of an `ekIdent` (10, `e.typ.isNil`, like `checkAmbiguousSym`) and tests the identity of the enum type (`tMonth` / `tWeekDay`), so a user enum with a member `mJan` is untouched; a node rewritten from `times.mJan` is already bound and never asks again. A qualified constructor `times.DateTime(...)` is rewritten to the plain constructor and marked `callStd` (the field is reused) so that a re-check (6.2) passes.
   * Errors: `Unknown type 'DateTime' (type of module 'times': add 'import times')`, `Undeclared identifier 'mJan' (constant of module 'times': add 'import times')`.
   * Only type NAMES are gated, not values: a `Month` returned by a module that imported `times` is usable by a script that never writes the name. A generic of module M is checked in the context of M (`enterHome`, 08), so `Month` inside it needs M's import, not the instantiating script's (n335).
   * NOT gated, on purpose: `x of T` (native types have no inheritance and the rewritten node cannot be told apart on a re-check), `tc.types` lookups by internal code, generic parameter names.
   * Confirmed green by the maintainer (rev 62: 262 passed, 0 failed, 0 skipped).
   * Confirmed by the maintainer (rev 64): (1) the import filters apply to type names, so `from times import now` hides `DateTime`; (2) `x of DateTime` is not checked for the import; (3) a value of a native type that comes through a lib is usable without the import as long as its type name is not written; (4) names forwarded by `export` pass the gate.
7. **The VM changes at most in one place.** A native import has nothing to execute; the `skImport` executor (15) skips an item without compiled statements.
8. **Search order of `import name` (Decision C):** a bare name (`import json`) or `std/name` (`import std/json`) that is in the registry ALWAYS resolves to the native module, even when a file `json.nash` exists in a search directory; `import "./json"`, `import "../json"` or a name with an extension (`json.nash`) forces the file. `resolveImportPath` (11) stays the only file resolver; the native lookup runs before it, in the `skImport` branch.
9. **Not gated, on purpose (Decisions A & D):** syntax-level forms (`$"cmd"`, `$$"cmd"`, `re"..."` / `r"..."` literals, `!cmd`), `re`, `unicode`, `os`, `osproc`, `sets`, and all other core builtins.
10. **What the gate looks at (`nativeOwnerVisible`, 08b):** only the bindings of `tc.curModule` (each file has its own imports). A native binding counts when `importAllows` passes AND it is a `from` binding or the module is bound under its own name; so `import html as h` offers `h.x` but not `x` (Nim). A file module counts when `importAllows` passes and it re-exports the native module, also through a chain, without excluding the name (`forwardsNative`). A hidden name is "not a builtin" in `checkBuiltinCall(..., viaModule = false)`; qualified calls pass `viaModule = true`, and the rewritten nodes carry `Expr.callStd` (ekCall) / `Expr.fjStd` (ekFromJson). Errors carry the suffix of `nativeHint`. Tests: n338, n338b, n339.
11. **REPL and manual (round 4, implemented in rev 63).** A native module is shown by the REPL through the tables a file module uses (`moduleAliases`, `activeImports`, `ModuleInfo.types`); the names that have no scope entry are read from the registry of 08b, so completion, inspection and the checker cannot drift.
    * `moduleMemberNames` (19): for `m.isNative` the names are `nativeMembers(m.nativeName)`, `nativeTypeNames` and the members of the enum types (`mJan..dSun`; the file-module code hides them because every scope is seeded with them). `alias.<Tab>`, the count of `?alias` and of `:modules` all use it.
    * `completeModuleName` (19) takes `withNative` (false after `include`): bare `ti` -> `times`, `std/js` -> `std/json`; a file module of the same name is not listed twice.
    * Identifier completion (19): the pools of builtin types, builtin functions, `tc.globalScope.syms` (the seeded constants) and `tc.types` pass `nativeNameShown` / `nativeConstShown` / `nativeTypeShown`, which call the gate predicates of 08b (`nativeVisible`, `nativeOwnerVisible`); a user type or enum that replaced a native name is recognised by reference identity and stays visible. A native binding is skipped in the loop over `activeImports` because those pools already cover it.
    * `:modules` (21): native rows (`ModuleInfo.nativeName`, note `native`, path `(built in)`), also found through `curModule.moduleAliases` when the module is not a key of `tc.modules`; rows are ordered by path, then by name (the native rows share one path). `?alias` prints `(built in, native module)`; `?alias.name` of a builtin prints its `BuiltinDocs` row (`nativeModuleOwns`).
    * `?name` (21, rev 66): a builtin, type or `times` constant that is not visible is still described, followed by `Module: <m> (not imported: add 'import <m>')` (`printNeedsImport`).
    * `from M import <Tab>` (19, rev 67, `fromImportNames`): names of a native module, or of a file module already in `tc.modules` (including names it forwards from a native module). Tab never loads a module.
    * Not changed: 16, 17 (a native alias is a key of `curModule.moduleAliases`, which the highlighter reads: check by hand that `times` is underlined after `import times`), 24, `TcSnapshot`.
    * REPL tests: n336–n337 run without `--strict-std`; n337b (`# nash-flags: --strict-std`) covers the gate of the identifier completion: hidden before the import, `DateTime` / `mJan` after `import times`, nothing unqualified after `import html as h` (only `h.parseHtml`), `from json import toJson` offers `toJson` and not `toJsonPretty`. Still by hand: the highlighter (`times` underlined after `import times`).

### 20.3 Maintainer decisions (answered before Round 1)

| # | Question | Maintainer's Decision |
|---|---|---|
| A | Which modules require `import`? | **Only `times`, `json`, `html` require `import`.** `re`, `unicode`, `os`, `osproc`, `sets` do NOT require `import` and remain immediately usable as before. |
| B | Strict mode & flags? | **Requiring `import` for `times`, `json`, `html` is the final default behaviour everywhere (scripts & REPL), with NO CLI flags.** (Any transition switch in rounds 2-4 is purely temporary so existing tests stay green until migrated in round 5.) |
| C | Local `json.nash` vs `import json`? | **Native wins** for `import json` / `import std/json`. Writing `import "./json"` forces the local file. |
| D | Does `re"..."` need `import re`? | **No** — since `re` remains ungated (Decision A), all regex literals, types, and functions work without import. |
| E | `times.now` without parentheses `()`? | **Yes — supported right from Round 1!** Qualified access to a 0-arg native builtin (`times.now`, `times.utc`, `times.local`, etc.) via `ekDot` rewrites in place to a 0-arg call. |
| F | `import times, json` on one line? | Supported (`impItems` is already a list). |

### 20.4 Work plan & exact files to send per round

Every round: patch `tools/patch_mod-import<N>.py` (R6) + tests in the reserved range `n310`-`n339` (R2; helper files in `tests/new/lib/` named `m3NN_*.nash`) + the update of 20.6 inside the same patch + hand-off note (14.5).

* **Round 1 — `mod-import1` (`std-1-registry-import`): registry (`times`, `json`, `html`), native `ModuleInfo`, `import`, qualified calls `m.fn(...)` & zero-arg `times.now`. Purely additive.**
  * **What it does:** Create `src/08b_std_modules.nim` with `html`, `times`, `json` and their builtin names; `ModuleInfo.isNative` / `nativeName` (08); native branch in `skImport` (11): bare name or `std/name` in the registry -> native `ModuleInfo` created once under `"native:" & name`, bound through `bindImportItem`; unknown names in `from html import x` raise `ImportError`; qualified call rewrite in `10_typechecker_expr.nim` for both `ekCall` (`html.parseHtml(x)`) and zero-arg `ekDot` (`times.now`); `check_sync.py` check 7.
  * **Files maintainer MUST send for Round 1:**
    1. `nash.nim`
    2. `src/07_parser.nim`
    3. `src/08_typechecker_core.nim`
    4. `src/09_typechecker_builtins.nim`
    5. `src/10_typechecker_expr.nim`
    6. `src/11_typechecker_stmt.nim`
    7. `src/15_vm_exec.nim`
    8. `src/16_runner_docs.nim`
    *(plus `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`)*
  * **Tests:** `n310`-`n315` (import + qualified call of `times`, `json`, `html`, zero-arg `times.now`, `as`, `except`, `from import`, `from import nil` + qualified call, unknown name in `from html import nope` error, `import std/json`, local `json.nash` overridden by native `import json` while `import "./json"` loads the file, user proc shadowing).

* **Round 2 — `mod-import2` (`std-2-gate-strict`): the visibility gate for functions (`times`, `json`, `html`).**
  * **What it does:** Add `nativeVisible` / `nativeHint` (08b); gate at the top of `checkBuiltinCall` (09) and in `builtinAcceptsNamed` / `arrangeBuiltinNamed` (10); `Expr.callStd` (04) set by qualified `ekCall`/`ekDot` rewrite so re-checking an argument passes the gate; helpful error hint `(builtin of module 'html': add 'import html')` (10). To keep the 231 existing tests green before Round 5 migration, enable the gate via a temporary `# nash-flags: --strict-std` test header in `run_tests.py` (or temporary flag in `25_cli_main.nim` removed in Round 5).
  * **Files maintainer MUST send for Round 2:**
    1. `src/04_types_ast.nim`
    2. `src/08_typechecker_core.nim`
    3. `src/08b_std_modules.nim`
    4. `src/09_typechecker_builtins.nim`
    5. `src/10_typechecker_expr.nim`
    6. `src/21_repl_engine.nim`
    7. `src/25_cli_main.nim`
    8. `run_tests.py`
    9. `ARCHITECTURE.md`
  * **Tests:** `n316`-`n325` (error without import incl. hint, works after `import`, `import html as h` makes only `h.parseHtml` valid, `from json import toJson` hides `fromJson`, `times.now` works with `from times import nil`, UFCS `n.text` gated, named arguments gated, `callStd` survives second check, operators on `DateTime` work, `re`/`unicode`/`os`/`sets` still work without import).

* **Round 3 — `mod-import3` (`std-3-types`): types and enum constants (`HtmlNode`, `JsonNode`, `DateTime`, `Month`, etc.).**
  * **What it does:** Register native types (`HtmlNode`, `JsonNode`, `DateTime`, `Duration`, `TimeInterval`, `Timezone`, `Month`, `WeekDay`) and enum constants (`mJan..dSun`) in `08b_std_modules.nim`; gate unqualified type names and `mJan..dSun` on `nativeVisible`; support qualified types `html.HtmlNode`, `times.DateTime`, `times.Month.mJan` and `times.mJan`. (`Regex`, `Rune`, `Process`, `HashSet` remain ungated core types.)
  * **Files maintainer MUST send for Round 3:**
    1. `src/08_typechecker_core.nim`
    2. `src/08b_std_modules.nim`
    3. `src/10_typechecker_expr.nim`
    4. `src/11_typechecker_stmt.nim`
    5. `ARCHITECTURE.md`
  * **Tests:** `n326`-`n335` (type in `var`, proc signature, field without import is an error with hint; with import ok; qualified type `html.HtmlNode` and enum member `times.mJan` / `times.Month.mJan`; value returned by a user module is usable without import in the main script when the type name is not written).

* **Round 4 — `mod-import4` (`std-4-repl-docs`): REPL completion/inspection, `:full_help` manual & `check_sync.py`.**
  * **What it does:** `alias.<Tab>` and `?alias` / `?alias.name` for a native module (`19_completion.nim`, `21_repl_engine.nim`), `:modules` lists imported native modules with note `native`, `import <Tab>` offers `times`, `json`, `html`, highlighter underlines native aliases (`17_repl_highlight.nim`), unqualified completion respects whether `times`/`json`/`html` are imported, update `ManualSource` (`22_pager_manual.nim`) sections 9, 12, 13.
  * **Files maintainer MUST send for Round 4:**
    1. `src/16_runner_docs.nim`
    2. `src/17_repl_highlight.nim`
    3. `src/19_completion.nim`
    4. `src/21_repl_engine.nim`
    5. `src/22_pager_manual.nim`
    6. `src/24_repl_loop.nim`
    7. `tools/check_sync.py`
    8. `ARCHITECTURE.md`
  * **Tests:** `n336`-`n337` as REPL transcripts in `tests/repl/` (`tools/run_repl_tests.py`).
  * **Delivered in rev 63:** changes in 19, 21, 22 only (details: 20.2 item 11); 16, 17, 24 and `tools/check_sync.py` were sent and needed no edit.

* **Round 5 — `mod-import5` (`std-5-migrate-flip`): migrate existing tests and make gated `times`/`json`/`html` the permanent default (no CLI flags).**
  * **What it does:** Add `import times`, `import json`, `import html` to the existing test files in `tests/baseline/*.nash` and `tests/new/*.nash` that call those builtins; make gated visibility the permanent default in `08_typechecker_core.nim` and remove any temporary transition flag from `25_cli_main.nim` / `run_tests.py`.
  * **Files maintainer MUST send for Round 5:**
    1. `src/08_typechecker_core.nim`
    2. `src/08b_std_modules.nim`
    3. `src/25_cli_main.nim`
    4. `run_tests.py`
    5. The list/pack of existing `.nash` test files that fail when the gate is turned on by default (can be found by flipping `strictStd = true` locally and running `run_tests.py`).
    6. `ARCHITECTURE.md`
  * **Tests:** `n338`-`n339` (verifying permanent default behaviour without any flags) + all existing tests passing.

### 20.5 Effort and risk (an estimate from reading the code, not from compiling it)

| Round | New / changed files | Hotspots | Size | Main risk |
|---|---|---|---|---|
| 1 | 1 new + 6 changed (+ 2 to verify) | 08 (`ModuleInfo`) | small-medium | the mixed `Table/JSON` rows and shared builtin names; zero-arg `ekDot` rewrite (`times.now`) |
| 2 | 8-9 changed | 04, 08, 21 | medium | re-checking a rewritten qualified call (`callStd`); name-based paths before `checkBuiltinCall` |
| 3 | 4-5 changed | 08 | medium | `tc.types` / enum seeding (`mJan..dSun`); gate must not break `JsonNode` literals, `%` or `DateTime` operators |
| 4 | 6-7 changed | 17, 19, 21, 22, 24 | small-medium | REPL word lists vs imported native modules; 78-column rule of the manual |
| 5 | test scripts + 3 source files | none | small in code, medium in test migration | adding `import times/json/html` to existing test scripts cleanly |

### 20.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-std-modules-plan` | done (rev 58/59) | — | decisions A-E recorded in 20.3; per-round file lists added to 20.4 |
| 1 | `mod-import1` | delivered (rev 60, base `20cfcd6`) — (expected: 239 tests = 232 + 7 new; `check_sync.py` in sync: 48 lexer words, 242 builtins typed, 248 documented rows) | n310–n315, n313b | Files: `nash.nim, 07, 08, 08b (new), 10, 11, tools/check_sync.py, ARCHITECTURE.md` (+ helper `tests/new/lib/json.nash`); `NativeHtmlBuiltins` / `NativeTimesBuiltins` / `NativeJsonBuiltins`, `resolveNativeModuleName`, `getOrCreateNativeModule`, `nativeModuleOwns` (08b); qualified `m.fn(...)`, `m.fromJson(s, T)`, and zero-arg `times.now` (07, 10); no new `TypeChecker` field (`TcSnapshot` unchanged) |
| 2 | `mod-import2` | delivered (rev 61, base `8821afc`) — expected: the green total of round 1 + 10 new tests (`check_sync.py` unchanged) | n316–n325 | Files: `04 (callStd, fjStd), 08 (strictStd, gStrictStd), 08b (nativeVisible, nativeHint), 09 (viaModule gate), 10, 21 (TcSnapshot), 25 (--strict-std), run_tests.py (# nash-flags:), ARCHITECTURE.md` (+ helper `tests/new/lib/m322_makenode.nash`); the gate is OFF unless `--strict-std` / `# nash-flags: --strict-std`; details in 20.2 items 5 and 10 |
| 3 | `mod-import3` | confirmed green (rev 62, base `cb2cb38`; reported at rev 63: 262 passed, 0 failed, 0 skipped) | n326–n335, n326b, n326c, n328b | Files: `08 (forward declaration, gate in resolveTypeBase), 08b (type registry, native types and constants in getOrCreateNativeModule, requireNativeType, checkNativeConst), 10 (ekIdent, exprToType, Month.mJan, constructor), ARCHITECTURE.md` (+ helpers `tests/new/lib/m333_mk.nash`, `m334_noimport.nash`, `m335_generic.nash`); `11` needed no edit; details in 20.2 item 6; all but n328b run with `# nash-flags: --strict-std` |
| 4 | `mod-import4` | delivered (rev 63, base `b3902fa`) — expected: `run_tests.py` unchanged (262), `tools/run_repl_tests.py`: n298, n299, n336, n337, n337b ok, `check_sync.py` unchanged (manual lines <= 78 columns, check 6) | n336–n337, n337b (`tests/repl/`) | Files: `19 (moduleMemberNames, completeModuleName, nativeNameShown / nativeTypeShown / nativeConstShown, identifier pool), 21 (moduleBindingNotes, printModulesTable, inspectModule, inspectModuleMember), 22 (ManualSource sections 9, 12, 13), tools/run_repl_tests.py (header `# nash-flags:`), ARCHITECTURE.md`; 16, 17, 24 and `tools/check_sync.py` need no edit; no new `TypeChecker` field; details in 20.2 item 11. n337b runs with the header `# nash-flags: --strict-std`; `tools/run_repl_tests.py` also changed (header support) |
| 5 | `mod-import5` | confirmed green (rev 64, base `d0e0c64`: 265 passed, 5 REPL tests ok, `check_sync.py` in sync) | n338, n338b, n339 | docs follow-up: `mod-import5-docs` (rev 65) |

### 20.7 How to continue in a fresh chat (AI Hand-off Protocol)

When starting a fresh chat for Round `N`:
1. **Maintainer gives the AI:** `ARCHITECTURE.md`, `interfaces.txt`, `tools/patch_engine.py`, `tools/patch_template.py`, `tools/check_sync.py` and the exact files listed for Round `N` in 20.4 (packed with `tools/pack.py` or uploaded), plus the answers to the open decisions of 20.3,
   with the prompt: *"ทำ Round N (`std-N-...`) ของ Section 20 ใน ARCHITECTURE.md"*.
2. **The AI must:** read sections 0, 10, 14, 19 and 20 first; verify the base hash and that every file of the round is present (a missing file: stop and ask, R7 / R10); implement ONLY round `N` (R4) and obey R9 (no new `TypeKind` / `ValKind` / `ExprKind` / `StmtKind` / `TokKind` member);
   run the pre-flight checklist of 14.6 (quote the definitions it relies on, definition order with the new `08b` file, `TcSnapshot` for every new `TypeChecker` field).
3. **Deliver** one self-contained patch `tools/patch_std<N>_<topic>.py` with the code edits, the new tests (+ helper modules) via `p.new_file(...)` and the edit of `ARCHITECTURE.md` (revision line, history, 20.6, notes for round `N+1`), and end with the HAND-OFF NOTE (14.5):
   files changed, tests added, expected counts (`run_tests.py` total, `check_sync.py` output), `interfaces.txt` reminder, and what round `N+1` needs.

---
