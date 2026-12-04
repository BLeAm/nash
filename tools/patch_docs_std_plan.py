#!/usr/bin/env python3
"""
Docs patch: update Section 19.6 status board, record maintainer answers A-E in Section 20.3,
and explicitly list the exact files the maintainer needs to send for each round of Section 20.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-std-decisions",
          title="Update 19.6 table, record 20.3 answers A-E, and list required files per round in Section 20",
          requires=[])

# base commit seen by the author: f95b58f (ARCHITECTURE.md rev 58)

p.edit("ARCHITECTURE.md", "bump revision to 59",
"""**Revision 58** (2026-12-04). History: rev 1 = architecture + first collaboration rules; rev 2 = chat-based workflow, tools/, comment conventions; rev 3 = exported keyword/builtin lists, `tools/check_sync.py`, fresh-chat rule, work board;""",
"""**Revision 59** (2026-12-04). History: rev 1 = architecture + first collaboration rules; rev 2 = chat-based workflow, tools/, comment conventions; rev 3 = exported keyword/builtin lists, `tools/check_sync.py`, fresh-chat rule, work board;""")

p.edit("ARCHITECTURE.md", "add rev 59 history entry",
"""rev 58 = docs only: roadmap and 5-round patch plan for native standard-library modules (`import times` / `json` / `html` / `re`: builtins become visible only after an import, qualified `html.parseHtml(..)` and unqualified `parseHtml(..)` both work); no source change (14.9, 15, 17, 20).""",
"""rev 58 = docs only: roadmap and 5-round patch plan for native standard-library modules (`import times` / `json` / `html` / `re`: builtins become visible only after an import, qualified `html.parseHtml(..)` and unqualified `parseHtml(..)` both work); no source change (14.9, 15, 17, 20).
rev 59 = docs only: section 19.6 round 10 marked done (231 tests green); maintainer decisions A-E recorded in section 20 (`times`, `json`, `html` require import; `re`, `unicode`, `os`, `osproc`, `sets` remain always-available core; no permanent CLI flag; native wins over local file unless `./name`; `times.now` zero-arg dot call supported); explicit per-round file lists added to 20.4 and 20.6.""")

p.edit("ARCHITECTURE.md", "update work board for section 19 and 20",
"""| Nim-grade modules, `import`/`from`/`include`/`export` & namespaces (patches `mod-1-isolation` … `mod-10-polish`, plan in section 19) | Claude / Gemini | master | 04, 06, 07, 08, 10, 11, 14, 15, 16, 17, 19, 21, 22, 24 | in progress: round 9/10 delivered (rev 55; status: 19.6) |
| Native standard-library modules: `import times/json/html/re`, gated builtins, qualified calls (patches `std-1-registry-import` … `std-5-migrate-flip`, plan in section 20) | Claude | master (after the module branch is merged) | 04, 08, 08b (new), 09, 10, 11, 21, 25 (+ 17, 19, 22, 24 in round 4) | planned (rev 58): not started; open decisions A-F in 20.3 need the maintainer's answer before round 1 |""",
"""| Nim-grade modules, `import`/`from`/`include`/`export` & namespaces (patches `mod-1-isolation` … `mod-10-polish`, plan in section 19) | Claude / Gemini | master | 04, 06, 07, 08, 10, 11, 14, 15, 16, 17, 19, 21, 22, 24 | done (rev 57/59, 231 tests green; status: 19.6) |
| Native standard-library modules: `import times/json/html`, gated builtins, qualified calls & zero-arg `times.now` (patches `mod-import1` … `mod-import5`, plan in section 20) | Claude / Gemini | dev-import_namespace | 04, 07, 08, 08b (new), 09, 10, 11, 15, 16, 21 (+ 17, 19, 22, 24 in round 4) | in progress (rev 59): decisions A-E answered in 20.3; ready for round 1 |""")

p.edit("ARCHITECTURE.md", "update decision log in section 17",
"""| (plan, section 20) Visibility is switched by a compatibility flag first (`strictStd`, default OFF = everything visible as today), the default flips only in the last round after the tests were migrated | R5: no silent change of documented behaviour; every round stays green without touching the existing tests |""",
"""| (plan, section 20) Visibility is switched by a transition flag during rounds 1-4 (`strictStd`, default OFF so the 231 existing tests stay green until migrated), and requiring `import` for `times`, `json`, `html` becomes the single permanent default in round 5 with no CLI flags; `re`, `unicode`, `os`, `osproc`, `sets` stay always-available core; qualified zero-arg `times.now` works without `()` | matches maintainer decisions A-E in 20.3 |""")

p.edit("ARCHITECTURE.md", "update 19.6 round 10 status to done",
"""| 10 | `mod-10-polish` | delivered (rev 57; base = the sources after the green rev 56 run, the short hash was not given to the author) — NOT RUN YET (expected: 231 tests = 228 + 3 new; `tools/run_repl_tests.py`: n298, n299 ok as before; `check_sync.py` output unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n300–n302 | Files: `22, tools/check_sync.py, ARCHITECTURE.md` (+ helper modules `tests/new/lib/m300_*`, `m301_*`, `m302_*`); `ManualSource` (22): manual section 9 MODULES rewritten, section 12 gets `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules`, `:complete`, section 13 gets the module limits; `manual_problems` (check 6 of `check_sync.py`: 78 columns, numbered headings, one `@@KEYWORDS@@` and one `@@BUILTINS@@`, closed fences); no compiler source change and no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps of the whole workstream: Round 10 notes below |""",
"""| 10 | `mod-10-polish` | done (rev 57, base `f95b58f`) — (231 tests passed, `tools/run_repl_tests.py`: n298, n299 ok; in sync: 48 lexer words, 242 builtins typed, 248 documented rows; green) | n300–n302 | Files: `22, tools/check_sync.py, ARCHITECTURE.md` (+ helper modules `tests/new/lib/m300_*`, `m301_*`, `m302_*`); `ManualSource` (22): manual section 9 MODULES rewritten, section 12 gets `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules`, `:complete`, section 13 gets the module limits; `manual_problems` (check 6 of `check_sync.py`: 78 columns, numbered headings, one `@@KEYWORDS@@` and one `@@BUILTINS@@`, closed fences); no compiler source change and no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps of the whole workstream: Round 10 notes below |""")

p.edit("ARCHITECTURE.md", "update Section 20 with maintainer decisions A-E and explicit file lists per round",
"""## 20. Native standard-library modules (`import times`, `json`, `html`, `re`) — roadmap and status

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
import html as h                     # h.parseHtml(src); parseHtml alone is then an error
from json import toJson              # only toJson unqualified, json.xxx always works
import json except toJsonPretty
from re import nil                   # qualified only
```

Without the import a builtin of such a module is an error in strict mode (20.2 item 5): `Unknown proc 'parseHtml' (builtin of module 'html': add 'import html')`.
Size estimate (made by reading the sources, nothing was compiled): the HARD part of a module system (scope isolation, qualified rewriting, overload merging, ambiguity,
`as` / `except` / `from`) exists since section 19, so this is much smaller than the 10 rounds of section 19: 5 rounds, the first one purely additive.

### 20.2 Design and invariants (do not violate these, section 10 style)

1. **A native module is a `ModuleInfo`, not a file.** New fields on `ModuleInfo` (08, a ref object, NOT a `TypeChecker` field): `isNative: bool`, `nativeName: string`. It has no `scope` entries, no slots, no
   statements (`impCompiled` stays empty for it). `import html` calls the same `addImportBinding` / `bindImportItem` as a file import, so `as`, `except`, `from M import a, b`, `from M import nil`,
   `include`-free repeated imports (`mergeImportFilter`) and `export html` (a native module may be re-exported like any other) need no new code. R9: no `tkModule` / `vkModule`, no new enum member.
2. **The registry is ONE table**, in a new file `src/08b_std_modules.nim` (included after 08, before 09): module name -> builtin names, and later (round 3) type names and enum constants. Helpers:
   `nativeModuleOf(name: string): string` (owner of a builtin name, "" = core), `nativeModuleNames()`, `nativeMembers(module)`. It cannot read `BuiltinDocs` (16 comes after 08-11), so
   `tools/check_sync.py` gets a check 7: every `BuiltinDocs` row whose category is mapped (HTML -> html, Date/Time -> times, JSON -> json, Regex -> re; unicode is open decision A) is in the table
   and the table names only documented builtins. Categories that mix modules and core (`Table/JSON`, 6 rows) are classified name by name in the table, with a comment per name.
   A name belongs to a native module only when NO core builtin shares it: the author greps the `of "name":` labels of 09 and 13 for every name he moves (names such as `format`, `parse`, `remove`, `find`
   may be shared); a shared name stays core.
3. **Qualified calls reuse the module branch of `checkExpr` (10).** In the `ekCall` branch where `lookupModuleAlias` returns modules: when one of them is native and owns `mname`, the call is
   rewritten in place to the plain `ekIdent` call `mname(args)` and checked by `checkBuiltinCall` (09), so named arguments, UFCS-style argument order and the VM are unchanged. A qualified
   call always works whatever `from M import` / `except` filters say (as for file modules, 19.1). An unknown name gives `Undeclared proc 'x' in module 'html'`, the existing text.
   INVARIANT (6.2: argument expressions may be checked several times): the rewritten node must pass the gate of item 4 when it is checked again, also for `import html as h` or `from html import nil`
   where the unqualified name is NOT visible. From round 2 on the node carries `Expr.callStd: bool` (set by the rewrite, read by the gate). Round 1 has no gate, so it does not need the flag.
4. **Visibility = one gate, in front of the builtin typing.** `nativeVisible(tc, name)` (08b): true when `tc.strictStd` is false, when `name` is core, or when the current module (`tc.curModule.activeImports`)
   has a binding of the owning native module that passes `importAllows(binding, name)`. It is called at the top of `checkBuiltinCall` (09), which returns `(false, nil)` when the name is not visible, so
   the three call sites in 10 (receiver without parentheses `n.text`, method style `x.f(a)`, plain `f(a)`) need no change and user procs of the same name keep working (user procs are tried first, 6.3).
   `builtinAcceptsNamed` / `arrangeBuiltinNamed` (10) are name based and run BEFORE `checkBuiltinCall`: they must test `nativeVisible` too. The final "Unknown method or proc" / "Undeclared" errors add
   the hint `(builtin of module 'html': add 'import html')` through `nativeHint(name)` (08b). The internal builtins the operators are lowered to (`tmOpNames`: `timeAdd` ...) are NOT in the registry and
   stay ungated: an operator on a `DateTime` works wherever a `DateTime` value exists.
5. **Compatibility flag first.** `TypeChecker.strictStd: bool` (new field => `TcSnapshot` (21) must mirror it, section 13) is false by default, so every existing script and test behaves as before.
   It is switched on by the command line option `--strict-std` (25) and, in tests, by a first-line header `# nash-flags: --strict-std` that `run_tests.py` passes to the binary (that file is not in the usual
   packs: the round-2 author must ask the maintainer for it, R7). Round 5 flips the default (`--implicit-std` restores the old behaviour for old scripts). The REPL stays in compatibility mode until round 4 decides (open decision B).
6. **Types and enum constants are a later round** (round 3): `HtmlNode`, `JsonNode`, `Regex`, `DateTime`, `Duration`, `TimeInterval`, `Timezone`, `Month`, `WeekDay` are registered in the global `tc.types` by `newTypeChecker` (08) and the
   enum constants `mJan..dSun` are seeded into every module scope by `newModuleInfo` (19.2 item 2). Gating them touches `resolveTypeBase` (08) and the seeding; until then a type name is visible without import even in
   strict mode (known gap, 20.6). `html.HtmlNode` (qualified type) resolves through the native module's type list (round 3).
7. **The VM changes at most in one place.** A native import has nothing to execute; the `skImport` executor (15) must skip an item without compiled statements (verify in round 1, it may already). No `Val` / `Stmt` change except `Expr.callStd` (04, round 2).
8. **Search order of `import name`** (open decision C, proposed): a bare name or `std/name` that is in the registry is the native module, even when a file of that name exists in a search directory; `import "./json"`,
   `import "../json"` or a name with an extension (`json.nash`) always means the file. `resolveImportPath` (11) stays the only file resolver; the native lookup runs before it, in the `skImport` branch.
9. **Not gated, on purpose:** syntax-level forms (`$"cmd"`, `$$"cmd"`, `re"..."` / `r"..."` literals, `!cmd`) and the core builtins (strings, seq, Table, set, I/O, shell, exceptions, `echo`, ...). Open decision D asks whether the regex literal should need `import re`.

### 20.3 Open decisions (the maintainer answers BEFORE round 1; the author records the answers here and in the decision log, section 17)

| # | Question | Proposed default |
|---|---|---|
| A | Which modules in the first release? | `times`, `json`, `html`, `re` (the four named by the maintainer). `unicode` (14 rows), `os`/`osproc`, `sets` and the like only after the pattern is proven (optional round 6: one registry entry + tests each) |
| B | How is strict mode switched on, and what does the REPL do? | `--strict-std` flag, tests via the `# nash-flags:` header; REPL in compatibility mode until round 4; then maybe `:strict on` / `:strict off` |
| C | A file `json.nash` next to the script and `import json` | native wins; `import "./json"` forces the file (20.2 item 8) |
| D | Does `re"..."` need `import re`? | no (syntax-level, 20.2 item 9); the type name `Regex` and the functions do, from round 3 / round 2 |
| E | `times.now` without parentheses (Nim allows it for a call without arguments) | not supported in round 1: a qualified call needs `()`; revisit only on request |
| F | `import times, json` on one line | check `parseImportItem` (07) in round 1; `impRawPaths` is already a list, so it is probably accepted |

### 20.4 Work plan: 5 rounds (one patch + one fresh chat each; an optional round 6 adds modules)

Every round: patch `tools/patch_std<N>_<topic>.py` (R6) + tests in the reserved range `n310`-`n339` (R2; helper files in `tests/new/lib/` named `m3NN_*.nash`) + the update of 20.6 inside the same patch + hand-off note (14.5).
Hotspots (14.2) touched: `04` (round 2), the `TypeChecker` / `ModuleInfo` definitions in 08 (rounds 1, 2), `TcSnapshot` (21, round 2), `BuiltinDocs` is read only: at most one unmerged branch may touch each.

* **Round 1 — `std-1-registry-import`: registry, native `ModuleInfo`, `import` and qualified calls. Purely additive: nothing is gated, so every existing test must stay green unchanged.**
  * What it does: create `src/08b_std_modules.nib`-style registry (`src/08b_std_modules.nim`) with `html`, `times`, `json`, `re` and their builtin names (classify the mixed `Table/JSON` rows by hand, 20.2 item 2); `ModuleInfo.isNative` / `nativeName` (08);
    the native branch in the `skImport` check (11): bare name or `std/name` in the registry -> a native `ModuleInfo` is created once, registered in `tc.modules` under a key such as `native:html` (never a file path), bound through `bindImportItem`
    with the usual filters; unknown names inside `from html import x` are an `ImportError` (the existing `bindImportItem` rule, fed from `nativeMembers`); the qualified call rewrite (20.2 item 3) in 10;
    `check_sync.py` check 7. `import html` then works and `html.parseHtml(x)` works, while `parseHtml(x)` still works without import (compatibility).
  * Files to change / create: `nash.nim` (one `include` line), `src/08b_std_modules.nim` (NEW), `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `tools/check_sync.py`, `ARCHITECTURE.md` (section 2 gets the new file; 20.6; 6.5 one sentence).
    Only to verify, change if needed: `src/15_vm_exec.nim` (`skImport` with no compiled statements), `src/07_parser.nim` (`import a, b`, `import std/times`).
  * Read-only context: `src/09_typechecker_builtins.nim` (the `of "name":` labels, for the shared-name check), `src/16_runner_docs.nim` (`BuiltinDocs` categories), `interfaces.txt`.
  * Tests: `n310`-`n315` (import + qualified call of each of the four modules, `as`, `except`, `from import`, `from import nil` + qualified call, unknown name in `from html import nope` error, `import std/json`, a user proc named like a builtin still wins).

* **Round 2 — `std-2-gate-strict`: the visibility gate and strict mode for functions.**
  * What it does: `TypeChecker.strictStd` (08) mirrored in `TcSnapshot` (21); `nativeVisible` / `nativeHint` (08b); the gate at the top of `checkBuiltinCall` (09); `builtinAcceptsNamed` / `arrangeBuiltinNamed` honour it (10);
    `Expr.callStd` (04) set by the qualified rewrite and read by the gate (20.2 item 3); the hint in the final errors (10); `--strict-std` in `25_cli_main.nim`; the `# nash-flags:` header in `run_tests.py`.
  * Files to change: `src/04_types_ast.nim`, `src/08_typechecker_core.nim`, `src/08b_std_modules.nim`, `src/09_typechecker_builtins.nim`, `src/10_typechecker_expr.nim`, `src/21_repl_engine.nim`, `src/25_cli_main.nim`, `run_tests.py`, `ARCHITECTURE.md`.
  * Read-only context: `src/11_typechecker_stmt.nim`, `src/16_runner_docs.nim`.
  * Tests: `n316`-`n325`, all with `# nash-flags: --strict-std` (error without import incl. the hint, works after `import`, `import html as h` makes only `h.parseHtml` valid, `from json import toJson` hides `fromJson`, a local proc of the same name,
    UFCS / property style `n.text` gated, named arguments of a builtin gated, `callStd` survives a second check of an argument, operators on `DateTime` still work, the same script without the flag still works).

* **Round 3 — `std-3-types`: types and enum constants.**
  * What it does: the registry lists the types (`HtmlNode`, `JsonNode`, `Regex`, `DateTime`, `Duration`, `TimeInterval`, `Timezone`, `Month`, `WeekDay`, and the members `mJan..dSun`); in strict mode an unqualified type name or enum constant needs the import
    (`resolveTypeBase`, the seeding in `newModuleInfo`, the identifier lookup of enum constants); `html.HtmlNode` / `times.DateTime` / `times.Month.mJan` resolve through the native module (the machinery of rounds 2-3 of section 19: `tnModule`, `resolveQualifiedType`).
    Decide here how `Rune` (alias of `string`) and `Process` are treated (probably core).
  * Files to change: `src/08_typechecker_core.nim`, `src/08b_std_modules.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`; maybe `src/04b_times.nim` (comment only) and `src/07_parser.nim` (only if a qualified type form is missing).
  * Read-only context: `src/04_types_ast.nim`, `src/04b_times.nim`, `src/05_values_json.nim`.
  * Tests: `n326`-`n335` (strict mode: type in a `var`, a proc signature and a field without import is an error with the hint; with import ok; qualified type and enum member; a value of a native type returned by a user module is usable without import in the main script when the type is never named).

* **Round 4 — `std-4-repl-docs`: REPL, manual, checks.**
  * What it does: `alias.<Tab>` and `?alias` / `?alias.name` for a native module (members and the `BuiltinDocs` row of a builtin: signature and description), `:modules` lists native modules with the note `native`, `import <Tab>` offers the registry names,
    the highlighter underlines native aliases, the keyword/builtin completion respects strict mode, `:full_help` section 9 (MODULES) and sections 12-13 describe native modules and `--strict-std`, `check_sync.py` check 7 also covers the manual; decide open decision B for the REPL.
  * Files to change: `src/17_repl_highlight.nim`, `src/19_completion.nim`, `src/21_repl_engine.nim`, `src/22_pager_manual.nim`, `src/24_repl_loop.nim`, `tools/check_sync.py`, `ARCHITECTURE.md` (+ `src/16_runner_docs.nim` only if a REPL word list needs the registry; `interfaces.txt` is regenerated by the maintainer afterwards).
  * Tests: `n336`-`n337` as REPL transcripts in `tests/repl/` (`tools/run_repl_tests.py`).

* **Round 5 — `std-5-migrate-flip`: migrate the existing tests and flip the default.**
  * What it does: add the needed `import` lines to the existing scripts that use gated builtins (`tests/baseline/*.nash`, `tests/new/n1*.nash`, ... — only `import` lines, no `.golden` / `.expected` change: an import prints nothing), run the whole suite with `--strict-std` until it is green,
    then make strict mode the default and add `--implicit-std` (the old behaviour) in `25_cli_main.nim`; docs (sections 1, 8, 9, 15, manual) describe the new default. This is a documented BEHAVIOUR CHANGE (R5): it needs the maintainer's explicit approval before the patch is written.
  * Files to change: `tests/**` (scripts only), `run_tests.py` (default flag), `src/25_cli_main.nim`, `src/08_typechecker_core.nim` (default value), `src/22_pager_manual.nim`, `ARCHITECTURE.md`.
  * Tests: no new range; the existing suite plus `n338`-`n339` (default is strict; `--implicit-std` restores the old behaviour).

* **Optional round 6 — `std-6-more-modules`:** `unicode`, `os`/`osproc`, `sets`, ... once the maintainer decides (open decision A). Each module is a registry entry, a category check and tests; no design change.

### 20.5 Effort and risk (an estimate from reading the code, not from compiling it)

| Round | New / changed files | Hotspots | Size | Main risk |
|---|---|---|---|---|
| 1 | 1 new + 6 changed (+ 2 to verify) | 08 (`ModuleInfo`) | small-medium | the mixed `Table/JSON` rows and shared builtin names (wrong owner = a core builtin disappears in round 2); `skImport` executor with an empty item |
| 2 | 9 changed | 04, 08, 21 | medium | re-checking a rewritten qualified call (`callStd`); name-based paths before `checkBuiltinCall` that forget the gate; `run_tests.py` is not in the usual pack |
| 3 | 4-5 changed | 08 | medium | `tc.types` / the enum seeding are global (known gap of 19.6, a). The gate must not break `Rune`, `JsonNode` literals, `%` or the date/time operators |
| 4 | 5-6 changed | 17, 19, 21, 22, 24 | small-medium | REPL word lists vs strict mode; the 78-column rule of the manual |
| 5 | many scripts, 3-4 source files | none | small in code, large in test churn | behaviour change for every user script; migrate by script, keep `--implicit-std` |

### 20.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-std-modules-plan` | delivered (rev 58) | — | this section; open decisions A-F (20.3) are not answered yet |
| 1 | `std-1-registry-import` | planned | n310–n315 | additive; nothing gated |
| 2 | `std-2-gate-strict` | planned | n316–n325 | `--strict-std`; functions only |
| 3 | `std-3-types` | planned | n326–n335 | types and enum constants; known gap until then: type names are visible without import even in strict mode |
| 4 | `std-4-repl-docs` | planned | n336–n337 (`tests/repl/`) | REPL, manual, check_sync |
| 5 | `std-5-migrate-flip` | planned | n338–n339 | needs the maintainer's approval of the behaviour change (R5) |""",
"""## 20. Native standard-library modules (`import times`, `json`, `html`) — roadmap and status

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
4. **Visibility = one gate, in front of the builtin typing.** `nativeVisible(tc, name)` (08b): true when `tc.strictStd` is false (during the transition rounds 1-4), when `name` is core, or when the current module (`tc.curModule.activeImports`)
   has a binding of the owning native module that passes `importAllows(binding, name)`. It is called at the top of `checkBuiltinCall` (09), which returns `(false, nil)` when the name is not visible, so
   the three call sites in 10 (receiver without parentheses `n.text`, method style `x.f(a)`, plain `f(a)`) need no change and user procs of the same name keep working (user procs are tried first, 6.3).
   `builtinAcceptsNamed` / `arrangeBuiltinNamed` (10) are name based and run BEFORE `checkBuiltinCall`: they must test `nativeVisible` too. The final "Unknown method or proc" / "Undeclared" errors add
   the hint `(builtin of module 'html': add 'import html')` through `nativeHint(name)` (08b). The internal builtins the operators are lowered to (`tmOpNames`: `timeAdd` ...) are NOT in the registry and
   stay ungated: an operator on a `DateTime` works wherever a `DateTime` value exists.
5. **No permanent CLI flags — requiring `import times, json, html` becomes the standard default behaviour (Decision B).**
   To keep all 231 existing tests passing during intermediate rounds 1-4 before existing test files have `import` lines added, `TypeChecker.strictStd` (mirrored in `TcSnapshot`, 21) starts as `false` in rounds 1-4 (enabled in tests via `# nash-flags:` or internal test hook) and becomes `true` permanently (or the flag is removed completely) in Round 5 once existing tests are migrated. No permanent `--strict-std` or `--implicit-std` CLI flags are needed.
6. **Types and enum constants (round 3):** `HtmlNode`, `JsonNode`, `DateTime`, `Duration`, `TimeInterval`, `Timezone`, `Month`, `WeekDay` and enum constants `mJan..dSun` are gated in Round 3 (`Regex`, `Rune`, `Process`, `HashSet` stay core). `html.HtmlNode` / `times.DateTime` / `times.Month.mJan` resolve through the native module.
7. **The VM changes at most in one place.** A native import has nothing to execute; the `skImport` executor (15) skips an item without compiled statements.
8. **Search order of `import name` (Decision C):** a bare name (`import json`) or `std/name` (`import std/json`) that is in the registry ALWAYS resolves to the native module, even when a file `json.nash` exists in a search directory; `import "./json"`, `import "../json"` or a name with an extension (`json.nash`) forces the file. `resolveImportPath` (11) stays the only file resolver; the native lookup runs before it, in the `skImport` branch.
9. **Not gated, on purpose (Decisions A & D):** syntax-level forms (`$"cmd"`, `$$"cmd"`, `re"..."` / `r"..."` literals, `!cmd`), `re`, `unicode`, `os`, `osproc`, `sets`, and all other core builtins.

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
| 1 | `mod-import1` | next | n310–n315 | send: `nash.nim, 07, 08, 09, 10, 11, 15, 16` |
| 2 | `mod-import2` | planned | n316–n325 | send: `04, 08, 08b, 09, 10, 21, 25, run_tests.py` |
| 3 | `mod-import3` | planned | n326–n335 | send: `08, 08b, 10, 11` |
| 4 | `mod-import4` | planned | n336–n337 (`tests/repl/`) | send: `16, 17, 19, 21, 22, 24, tools/check_sync.py` |
| 5 | `mod-import5` | planned | n338–n339 | send: `08, 08b, 25, run_tests.py` + failing existing test `.nash` files |""")

p.run()
