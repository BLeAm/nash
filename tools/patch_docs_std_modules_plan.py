#!/usr/bin/env python3
"""
Docs-only patch: roadmap and 5-round patch plan for native standard-library modules
(`import times`, `import json`, `import html`, `import re`), new section 20 of ARCHITECTURE.md.

No source change, no build needed. Run from the repository root:
    python3 tools/patch_docs_std_modules_plan.py --dry-run
    python3 tools/patch_docs_std_modules_plan.py

Edits ARCHITECTURE.md only: revision line + history (rev 58), 14.9 work board row, 15 planned order,
17 decision log (3 rows), new section 20.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-std-modules-plan",
          title="ARCHITECTURE.md rev 58: roadmap + 5-round plan for native std modules (section 20)",
          requires=[])

# base: ARCHITECTURE.md rev 57 (sources of branch dev-import_namespace, hash f95b58f)

DOC = "ARCHITECTURE.md"

# ---------------------------------------------------------------- revision line + history
p.edit(DOC, "revision number",
       "**Revision 57** (2026-12-04). History:",
       "**Revision 58** (2026-12-04). History:")

p.edit(DOC, "history entry rev 58",
       "(not yet run by the maintainer: expected 231 tests = 228 + 3 new; `check_sync.py` output unchanged: 48 lexer words, 242 builtins typed, 248 documented rows).\n> Audience:",
       "(not yet run by the maintainer: expected 231 tests = 228 + 3 new; `check_sync.py` output unchanged: 48 lexer words, 242 builtins typed, 248 documented rows).\n"
       "rev 58 = docs only: roadmap and 5-round patch plan for native standard-library modules (`import times` / `json` / `html` / `re`: builtins become visible only after an import, qualified `html.parseHtml(..)` and unqualified `parseHtml(..)` both work); no source change (14.9, 15, 17, 20).\n"
       "> Audience:")

# ---------------------------------------------------------------- 14.9 work board
p.edit(DOC, "work board row",
       "in progress: round 9/10 delivered (rev 55; status: 19.6) |\n",
       "in progress: round 9/10 delivered (rev 55; status: 19.6) |\n"
       "| Native standard-library modules: `import times/json/html/re`, gated builtins, qualified calls (patches `std-1-registry-import` … `std-5-migrate-flip`, plan in section 20) | Claude | master (after the module branch is merged) | 04, 08, 08b (new), 09, 10, 11, 21, 25 (+ 17, 19, 22, 24 in round 4) | planned (rev 58): not started; open decisions A-F in 20.3 need the maintainer's answer before round 1 |\n")

# ---------------------------------------------------------------- 15 planned order
p.edit(DOC, "planned order sentence",
       "Planned order (language side): the Nim-grade import/namespace system is done (10 rounds, section 19;",
       "Planned order (language side): next is the native standard-library modules project (`import times/json/html/re`, 5 rounds, section 20; planned, not started); the Nim-grade import/namespace system is done (10 rounds, section 19;")

# ---------------------------------------------------------------- 17 decision log
p.edit(DOC, "decision log rows",
       "had already been broken once |\n\n---\n\n## 18. HTML parser",
       "had already been broken once |\n"
       "| (plan, section 20) A native standard-library module is a `ModuleInfo` with a flag and a name list, no file and no scope entries; `import html` binds it through the normal `ImportBinding` filters, `html.f(x)` is rewritten to the plain builtin call, the VM never sees it | reuses the finished module machinery (`as`, `except`, `from ... import`); zero run-time cost; R9 (no new enum member) |\n"
       "| (plan, section 20) Which builtins belong to which module is ONE table in a new file `src/08b_std_modules.nim`, checked against the `category` of `BuiltinDocs` by `tools/check_sync.py` | `BuiltinDocs` (16) comes after the type checker in the include order, so the checker cannot read it; a checked table cannot drift, like the keyword lists |\n"
       "| (plan, section 20) Visibility is switched by a compatibility flag first (`strictStd`, default OFF = everything visible as today), the default flips only in the last round after the tests were migrated | R5: no silent change of documented behaviour; every round stays green without touching the existing tests |\n"
       "\n---\n\n## 18. HTML parser")

# ---------------------------------------------------------------- section 20 (appended at the end of the file)
SECTION_20 = r"""
---

## 20. Native standard-library modules (`import times`, `json`, `html`, `re`) — roadmap and status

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
| 5 | `std-5-migrate-flip` | planned | n338–n339 | needs the maintainer's approval of the behaviour change (R5) |

### 20.7 How to continue in a fresh chat (AI Hand-off Protocol)

When starting a fresh chat for Round `N`:
1. **Maintainer gives the AI:** `ARCHITECTURE.md`, `interfaces.txt`, `tools/patch_engine.py`, `tools/patch_template.py`, `tools/check_sync.py` and the exact files listed for Round `N` in 20.4 (packed with `tools/pack.py` or uploaded), plus the answers to the open decisions of 20.3,
   with the prompt: *"ทำ Round N (`std-N-...`) ของ Section 20 ใน ARCHITECTURE.md"*.
2. **The AI must:** read sections 0, 10, 14, 19 and 20 first; verify the base hash and that every file of the round is present (a missing file: stop and ask, R7 / R10); implement ONLY round `N` (R4) and obey R9 (no new `TypeKind` / `ValKind` / `ExprKind` / `StmtKind` / `TokKind` member);
   run the pre-flight checklist of 14.6 (quote the definitions it relies on, definition order with the new `08b` file, `TcSnapshot` for every new `TypeChecker` field).
3. **Deliver** one self-contained patch `tools/patch_std<N>_<topic>.py` with the code edits, the new tests (+ helper modules) via `p.new_file(...)` and the edit of `ARCHITECTURE.md` (revision line, history, 20.6, notes for round `N+1`), and end with the HAND-OFF NOTE (14.5):
   files changed, tests added, expected counts (`run_tests.py` total, `check_sync.py` output), `interfaces.txt` reminder, and what round `N+1` needs.
"""

p.edit(DOC, "append section 20 at the end of the file",
       "and what Round `N+1` needs next.\n",
       "and what Round `N+1` needs next.\n" + SECTION_20)

p.run()
