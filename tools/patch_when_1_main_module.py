#!/usr/bin/env python3
"""
when-1-main-module  (section 22, round 2).

The special form `when isMainModule:`: its body runs only in the program the user started (script, -e, stdin, -i,
REPL line, :load) and is dropped (parsed, not checked, not run) in an imported module; `include` follows the includer.

Run from the repository root:
    python3 tools/patch_when_1_main_module.py --dry-run
    python3 tools/patch_when_1_main_module.py

base: 9c80e06 with the round 1 patch (`break-1-loop-only`, rev 114) already in the tree (its skBreak text was seen in 11).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("when-1-main-module",
          title="`when isMainModule:` as a special form (section 22, round 2)",
          requires=[])

# ----------------------------------------------------------------------------------------------------------------
# 04: the one new Stmt flag (D1)
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/04_types_ast.nim", "Stmt.whenMain flag",
"""    isValue: bool        # tail expression whose value feeds a block expression (if/case/try)
    case kind: StmtKind
""",
"""    isValue: bool        # tail expression whose value feeds a block expression (if/case/try)
    whenMain: bool       # CONTRACT(07->11): an skGroup made from `when isMainModule:`; 11 empties it unless tc.curModule.isMain (22, D8)
    case kind: StmtKind
""")

# ----------------------------------------------------------------------------------------------------------------
# 07: recognise the exact token sequence at the start of a statement (D6, D9)
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/07_parser.nim", "parseStmt: `when isMainModule:` special form",
"""proc parseStmt(p: var Parser): Stmt =
  while p.match(tokNewline): discard
  let ln = p.cur.line
  case p.cur.kind
  of tokBangOut:
""",
"""proc parseStmt(p: var Parser): Stmt =
  while p.match(tokNewline): discard
  let ln = p.cur.line
  # RULE(section 22, D6 / D9): `when isMainModule:` is the ONLY use of `when`, recognised by its exact token sequence at the start
  # of a statement; any other statement that starts with the identifier `when` (`var when = 1`, `when = 2`) is parsed as before.
  # The body is a plain skGroup (no new scope) flagged for 11, which empties it in a module that is not the main program.
  if p.cur.kind == tokIdent and p.cur.lexeme == "when" and p.peek(1).kind == tokIdent and
     p.peek(1).lexeme == "isMainModule" and p.peek(2).kind == tokColon:
    discard p.advance(); discard p.advance(); discard p.advance()
    return Stmt(line: ln, kind: skGroup, grpStmts: p.parseBlock(), whenMain: true)
  case p.cur.kind
  of tokBangOut:
""")

# ----------------------------------------------------------------------------------------------------------------
# 08: "main" is a property of the root module (D14); no TypeChecker field, so TcSnapshot (21) is unchanged
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "ModuleInfo.isMain field",
"""    nativeName: string                   # section 20: canonical native module name ("times", "json", "html")
""",
"""    nativeName: string                   # section 20: canonical native module name ("times", "json", "html")
    isMain: bool                         # section 22: true only for the root module made by newTypeChecker (the program that was started); an imported module is never main
""")

p.edit("src/08_typechecker_core.nim", "newTypeChecker marks the root module as main",
"""  result.curModule = newModuleInfo("", g)   # g is seeded with the date/time enum constants below
""",
"""  result.curModule = newModuleInfo("", g)   # g is seeded with the date/time enum constants below
  result.curModule.isMain = true   # CONTRACT(08->11): script, -e, stdin, -i, REPL, :load and :reset all run the main program in this module (22, D7 / D14)
""")

# ----------------------------------------------------------------------------------------------------------------
# 11: keep the group in the main module, empty it everywhere else (D8); the `*` pre-scan skips it (D16)
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/11_typechecker_stmt.nim", "moduleHasStarExports skips a when isMainModule body",
"""    of skGroup:
      if moduleHasStarExports(st.grpStmts): return true
""",
"""    of skGroup:
      # CONTRACT(11): only imported modules are scanned, where a `when isMainModule:` body is dropped (22, D16)
      if not st.whenMain and moduleHasStarExports(st.grpStmts): return true
""")

p.edit("src/11_typechecker_stmt.nim", "includedHasStarExports skips a when isMainModule body",
"""    of skGroup:
      if tc.includedHasStarExports(st.grpStmts, seen): return true
""",
"""    of skGroup:
      if not st.whenMain and tc.includedHasStarExports(st.grpStmts, seen): return true
""")

p.edit("src/11_typechecker_stmt.nim", "checkStmtInner: drop a when isMainModule body outside the main module",
"""  ensureExcTypes(tc)
  case s.kind
  of skGroup:
    for sub in s.grpStmts: tc.checkStmt(sub)
""",
"""  ensureExcTypes(tc)
  case s.kind
  of skGroup:
    if s.whenMain and not tc.curModule.isMain:
      # CONTRACT(07->11): the body of `when isMainModule:` is parsed but neither checked nor run in a module that is not the
      # main program (22, D8); the statement stays as an empty group. `include` keeps tc.curModule, so it follows the includer.
      s.grpStmts = @[]
    else:
      for sub in s.grpStmts: tc.checkStmt(sub)
""")

# ----------------------------------------------------------------------------------------------------------------
# 22: the manual (lines <= 78 columns, check_sync check 6)
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/22_pager_manual.nim", "manual section 9: Main program",
"""                 own import, or imports a module that does `export html`.
  REPL           alias.<Tab>, import <Tab>, ?alias, ?alias.name, :modules
""",
"""                 own import, or imports a module that does `export html`.
  Main program   `when isMainModule:` is the one use of `when` (a special
                 form: no other condition, no else, not a value). Its body
                 runs only in the program you started: the script, `-e`
                 code, stdin, every REPL line and what `:load` runs. In an
                 imported module it is parsed but not checked and not run;
                 an `include`d file follows the file that includes it. The
                 body opens no scope: its names stay visible after it.
  REPL           alias.<Tab>, import <Tab>, ?alias, ?alias.name, :modules
""")

p.edit("src/22_pager_manual.nim", "manual section 13: when limits",
"""  module that fails at RUN time stays loaded (importing it again is a no-op).
""",
"""  module that fails at RUN time stays loaded (importing it again is a no-op).
  `when` exists only as `when isMainModule:`. `isMainModule` is not a value
  (`if isMainModule:` is an error), there is no elif or else, and a `defer:`
  inside the body ends with the body.
""")

# ----------------------------------------------------------------------------------------------------------------
# tests (hand-computed expected output; nothing could be run)
# ----------------------------------------------------------------------------------------------------------------
p.new_file("tests/new/n460_when_main_runs.nash", "run as main: the body runs and its declarations stay visible",
"""# when isMainModule runs in the program that was started; its declarations stay visible after it
when isMainModule:
  echo "main body"
  var fromBody = 40
  proc addTwo(x: int): int = x + 2

echo fromBody + 2
echo addTwo(fromBody)
when isMainModule: echo "one line form"
""")
p.new_file("tests/new/n460_when_main_runs.expected", "expected output of n460",
"""main body
42
42
one line form
""")

p.new_file("tests/new/lib/m461_lib.nash", "helper of n461: an imported module with the form",
"""echo "lib top level"
when isMainModule:
  echo "lib main body (must not run)"
proc libName(): string = "m461"
""")
p.new_file("tests/new/n461_when_import_skips.nash", "an imported module's body does not run",
"""# the body of `when isMainModule:` in an imported module does not run; the importer's own body does
import m461_lib
echo "importer: " & libName()
when isMainModule:
  echo "importer main body"
""")
p.new_file("tests/new/n461_when_import_skips.expected", "expected output of n461",
"""lib top level
importer: m461
importer main body
""")

p.new_file("tests/new/lib/m461b_lib.nash", "helper of n461b: bodies with errors in a non-main module",
"""# the bodies below are parsed but never checked here (22, D8)
when isMainModule:
  var bad: int = "not an int"
  echo undefinedName
proc libTwo(): int =
  when isMainModule:
    echo unknownInProc
  2
""")
p.new_file("tests/new/n461b_when_import_unchecked.nash", "a type error in a non-main body does not break the import",
"""# a type error and unknown names inside the body of an imported module are never reported
import m461b_lib
echo libTwo()
""")
p.new_file("tests/new/n461b_when_import_unchecked.expected", "expected output of n461b",
"""2
""")

p.new_file("tests/new/lib/m462_inc.nash", "helper of n462 / n462b: a file that is included",
"""echo "inc top"
when isMainModule:
  echo "inc main body"
  var incVar = 5
""")
p.new_file("tests/new/n462_when_include_main.nash", "include from the main program: the body runs",
"""# an included file belongs to the module that includes it: main here, so its body runs
include m462_inc
echo incVar
""")
p.new_file("tests/new/n462_when_include_main.expected", "expected output of n462",
"""inc top
inc main body
5
""")

p.new_file("tests/new/lib/m462b_outer.nash", "helper of n462b: an imported module that includes the file",
"""include m462_inc
proc outerVal(): int = 9
""")
p.new_file("tests/new/n462b_when_include_import.nash", "include from an imported module: the body is dropped",
"""# the included file follows its includer, which is an imported module here: no body
import m462b_outer
echo outerVal()
""")
p.new_file("tests/new/n462b_when_include_import.expected", "expected output of n462b",
"""inc top
9
""")

p.new_file("tests/new/n463_when_positions.nash", "the form in a proc body, a block and an if branch",
"""# any statement position; the body opens no scope
proc work(n: int): int =
  var r = n
  when isMainModule:
    echo "in proc"
    r = r * 10
  return r

echo work(4)
block:
  when isMainModule:
    echo "in block"
    var inBlock = 3
  echo inBlock + 1
if true:
  when isMainModule: echo "in if"
""")
p.new_file("tests/new/n463_when_positions.expected", "expected output of n463",
"""in proc
40
in block
4
in if
""")

p.new_file("tests/new/lib/m464_lib.nash", "helper of n464: a syntax error inside the body",
"""when isMainModule:
  if true
    echo 1
""")
p.new_file("tests/new/n464_when_import_syntax_error.nash", "a syntax error in a non-main body is still reported",
"""# expect-error: Expected ':' after 'if' condition
import m464_lib
echo "not reached"
""")

p.new_file("tests/new/n465_when_still_identifier.nash", "`when` stays an ordinary identifier",
"""# only the exact sequence `when isMainModule:` is special; `when` is still usable as a name
var when = 1
echo when
when = 2
echo when
var isMainModule = 5
echo isMainModule
""")
p.new_file("tests/new/n465_when_still_identifier.expected", "expected output of n465",
"""1
2
5
""")

p.new_file("tests/repl/lib/m470_lib.nash", "helper of n470: an imported module with the form",
"""echo "m470_lib top"
when isMainModule:
  echo "m470_lib body (must not run)"
""")
p.new_file("tests/repl/lib/m470_load.nash", "helper of n470: a file run by :load",
"""when isMainModule:
  echo "load main"
  var loadedOk = 1
""")
p.new_file("tests/repl/n470_when_main_repl.repl", "REPL transcript: the form at the prompt, after import and in :load",
"""when isMainModule: echo "repl main"
when isMainModule: var fromWhen = 41
echo fromWhen + 1
import m470_lib
echo "after import"
:load lib/m470_load.nash
echo loadedOk
""")
p.new_file("tests/repl/n470_when_main_repl.expected", "expected output of n470",
"""repl main
42
m470_lib top
after import
load main
1
NOT: m470_lib body
""")

# ----------------------------------------------------------------------------------------------------------------
# ARCHITECTURE.md (R8)
# ----------------------------------------------------------------------------------------------------------------
A = "ARCHITECTURE.md"

p.edit(A, "revision line",
"""**Revision 114** (2026-12-12). History: rev 1 =""",
"""**Revision 115** (2026-12-12). History: rev 1 =""")

p.edit(A, "history: rev 115",
"""tests n450-n457b (13 tests: expected 368 + 13 = 381 passed).
> Audience:""",
"""tests n450-n457b (13 tests: expected 368 + 13 = 381 passed).
rev 115 = `when-1-main-module` (section 22 round 2, NOT yet run by the maintainer; the pack was base `9c80e06` with round 1 (rev 114) applied, round 1 itself is not confirmed green yet): the special form `when isMainModule:` (the exact tokens `when` `isMainModule` `:` at the start of a statement; any other use of `when` is unchanged): the parser (07) builds an `skGroup` flagged `Stmt.whenMain` (04), `checkStmtInner` (11) empties it unless `tc.curModule.isMain` (new `ModuleInfo.isMain` flag, 08, set by `newTypeChecker` on the root module that every start mode uses, so 16 / 21 / 24 / 25 and `TcSnapshot` are unchanged), the `*` pre-scan of an imported module skips the body (11), the VM is unchanged; manual sections 9 and 13 (22); sections 6.5, 8, 12, 14.9, 15, 17, 22 describe it; tests n460-n465 (8 tests incl. n461b, n462b: expected 381 + 8 = 389 passed) and the REPL transcript n470 (not counted by `run_tests.py`).
> Audience:""")

p.edit(A, "6.5: when isMainModule",
"""  and `tc.loadingStack`. Symbolic links are followed (19.4).
""",
"""  and `tc.loadingStack`. Symbolic links are followed (19.4).
* `when isMainModule:` (section 22) is parsed as an `skGroup` flagged `Stmt.whenMain`; `checkStmtInner` (11) empties it in every module whose `ModuleInfo.isMain` is false
  (only the root module made by `newTypeChecker` is main), so an imported module never checks or runs the body, and `include` follows the includer (it keeps `tc.curModule`).
""")

p.edit(A, "8: feature note",
"""In a block expression only `break <own name>` works and yields the type's default value (n457b).
""",
"""In a block expression only `break <own name>` works and yields the type's default value (n457b).
* **`when isMainModule:` (rev 115, section 22 round 2).** The statement that starts with the tokens `when` `isMainModule` `:` (a block, or one statement after the colon, in any statement position: top level, a block, a proc body, an `if` branch) runs its body only in the program that was started: a script file, `-e` / `-c` code, stdin, `-i script`, every REPL line and the file that `:load` runs (they all use the root module of the checker). In an imported module the body is parsed (a syntax error is still an error) but not checked and not run, so it may use names that only the main program has; an `include`d file belongs to the module that includes it. The body opens no scope: its declarations stay visible after it. `when` is not a keyword (`var when = 1` still works), there is no `elif` / `else`, `isMainModule` is not a value, and a `defer:` inside the body ends with the body (`parseBlock` applies `defer` per block). Tests n460-n465, n470.
""")

p.edit(A, "12: test index n460-n470",
"""n457b `break b` in a block expression yields 0, no break yields 7.
""",
"""n457b `break b` in a block expression yields 0, no break yields 7.
* n460-n470 (section 22 round 2, rev 115; expected output written by hand, nothing could be run): n460 run as main (the body runs, a var and a proc declared in it are visible after it, the one-line form); n461 + `lib/m461_lib.nash` an imported module's body does not run, the importer's does; n461b + `lib/m461b_lib.nash` a type error and unknown names in the bodies (top level and in a proc) of an imported module are never reported; n462 + `lib/m462_inc.nash` `include` from the main program runs the body; n462b + `lib/m462b_outer.nash` the same file included by an imported module does not; n463 the form in a proc body, a block (no scope: `var inBlock` is visible after it) and an `if` branch; n464 (error) + `lib/m464_lib.nash` a syntax error inside the body of an imported module is still reported (`Expected ':' after 'if' condition`); n465 `var when = 1` / `when = 2` still work; n470 (REPL transcript in `tests/repl/`, helpers `lib/m470_lib.nash`, `lib/m470_load.nash`; one-line forms only) the form at the prompt, an imported module's body skipped, `:load` runs the body.
""")

p.edit(A, "14.9: work board row",
"""R2: 04 (hotspot: one `Stmt` flag), 07, 08, 11, 16, 21, 24, 25, 22 manual | plan delivered (rev 113); R1 `break-1-loop-only` delivered (rev 114, not yet run); R2 open, starts after R1 is confirmed green (both edit 11); state per round: 22.7 |""",
"""R2: 04 (hotspot: one `Stmt` flag), 07, 08 (`ModuleInfo.isMain`), 11, 22 manual (16, 21, 24, 25 unchanged: every start mode goes through `newTypeChecker`) | plan delivered (rev 113); R1 `break-1-loop-only` delivered (rev 114, not yet run); R2 `when-1-main-module` delivered (rev 115, not yet run; built on top of R1); state per round: 22.7 |""")

p.edit(A, "15: limits of when",
"""in the REPL `from M import <Tab>` does not complete names.

Known performance costs""",
"""in the REPL `from M import <Tab>` does not complete names.
* `when` exists only as `when isMainModule:` (section 22): no other condition, no `elif` / `else`, `isMainModule` is not a value, the REPL highlighter and completion do not know it (D10); a `defer:` in its body ends with the body; the body of a generic proc is kept or dropped by the module that defines the generic (`HomeContext`, 10; not tested).

Known performance costs""")

p.edit(A, "17: decision log row rev 115",
"""D11 / D12 are small fixes found while reading the checker |
""",
"""D11 / D12 are small fixes found while reading the checker |
| (rev 115, section 22) `when isMainModule:` is recognised by `parseStmt` (07) as an `skGroup` flagged `Stmt.whenMain`; the checker (11) empties the body unless `tc.curModule.isMain`, a flag on the root `ModuleInfo` set once in `newTypeChecker` (08); the VM is unchanged | every start mode (script, `-e`, stdin, `-i`, REPL, `:load`, `:reset`) already builds its checker with `newTypeChecker` and runs the main program in the root module, so no start mode needed work; deciding in the checker (not the parser) needs no parse parameter at the call sites and works in any statement position; a flag on the shared `ModuleInfo` object needs no `TcSnapshot` field | a new field on `Stmt` (04) and on `ModuleInfo` (08), both hotspots; a `defer:` in the body ends with the body; no highlighting or completion for `when` |
""")

# ---- section 22 ------------------------------------------------------------------------------------------------
p.edit(A, "22.2: finding 5",
"""REPORTED (\"Nash has no `when`\") + SEEN (no `tokWhen` in `interfaces.txt`) | 2 |""",
"""REPORTED (\"Nash has no `when`\") + SEEN (no `tokWhen` in `interfaces.txt`); rev 115: `parseStmt` (07) has no `when` branch, but the lexer (06) was not sent, so that `when` is lexed as `tokIdent` is still an assumption that n465 pins | 2 |""")

p.edit(A, "22.2: finding 6",
"""who calls the former (25? 16? the REPL?) and what it records is not known | SEEN (names), behaviour UNVERIFIED | 2 |""",
"""who calls the former (25? 16? the REPL?) and what it records is not known | VERIFIED in rev 115: only `runScript` and `checkScript` (16) call it, with the script's absolute path; it only names the root module (`absPath`, `shortName`, `tc.modules[absPath]`) and returns early for an empty path (`-e`, stdin); it marks nothing as main | 2 |""")

p.edit(A, "22.2: finding 7",
"""`include` (`includeFile`, 11), `import` (`skImport`, 11) | UNVERIFIED | 2 |""",
"""`include` (`includeFile`, 11), `import` (`skImport`, 11) | VERIFIED in rev 115: every mode builds its checker with `newTypeChecker` (`runScript` and `checkScript` in 16; `-i`, no argument and `:reset` in 25 / 24; `-e`, `-c`, `-` and stdin call `runScript` with an empty path) and runs the program in the root module `tc.curModule` made there; `:load` is `runInto` on the REPL's own checker (root module again); `skImport` makes a new `ModuleInfo` and switches `tc.curModule` for the file, `includeFile` keeps it | 2 |""")

p.edit(A, "22.2: finding 8",
"""reads the file text, so a `var x*` written inside a `when isMainModule:` body is seen even when the body is dropped | UNVERIFIED, expected to be harmless | 2 |""",
"""reads the file text, so a `var x*` written inside a `when isMainModule:` body is seen even when the body is dropped | VERIFIED in rev 115, and NOT harmless: `moduleHasStarExports` / `includedHasStarExports` (11) walk the parsed statements (not the text), run for imported modules only, and recursed into `skGroup`, so a `*` inside the body would have made the module strict; both skip `whenMain` groups now (D16) | 2 |""")

p.edit(A, "22.3: D14-D16",
"""* **Recommended implementation of round 2 (the author may choose another after reading the sources).**""",
"""* **D14 — "main" is a property of the module (found in round 2, rev 115).** `ModuleInfo.isMain` (08) is set once, in `newTypeChecker`, on the root module; an imported module (`newModuleInfo(absPath)` in `skImport`, 11) and a native module are never main. Every start mode builds its checker with `newTypeChecker` (finding 7), so nothing in 16 / 21 / 24 / 25 changed. The flag lives on the shared `ModuleInfo` object and is never changed afterwards, so `TcSnapshot` (21) needs no field (D1; `:reset` makes a new checker, hence a new main module). `HomeContext` (10) switches `tc.curModule` to the home module while a generic of another module is instantiated, so the body of a generic proc is kept or dropped by the module that DEFINES the generic (not tested).
* **D15 — Representation (recommended implementation A of round 2, done).** `parseStmt` (07) turns `when` `isMainModule` `:` + a block (or one statement) into `Stmt(kind: skGroup, grpStmts: body, whenMain: true)`; `Stmt.whenMain` (04) is the one new field. In `checkStmtInner` (11) a `skGroup` with `whenMain` in a module that is not main gets `grpStmts = @[]` and nothing is checked; otherwise it is an ordinary group. The VM (15) is unchanged: it runs a group, and an empty group does nothing. The decision is taken when the STATEMENT is checked, so the form works in any statement position and `include` follows its includer without extra work (`includeFile` keeps `tc.curModule`). `parseBlock` applies `defer` to the body alone, so a `defer:` in the body ends with the body.
* **D16 — The `*` pre-scan skips the body.** `moduleHasStarExports` and `includedHasStarExports` (11) ignore `whenMain` groups: they only run for imported modules, where the body is dropped, so a `*` marker inside it must not make the module strict.
* **Recommended implementation of round 2 (the author may choose another after reading the sources).**""")

p.edit(A, "22.7: R2 row",
"""| R2 | `when-1-main-module` | open (after R1 is green) | n460-n465, n461b, n470 | 22.5 |""",
"""| R2 | `when-1-main-module` | delivered (rev 115, base `9c80e06` + R1), NOT yet run by the maintainer | n460, n461, n461b, n462, n462b, n463, n464, n465 (+ REPL transcript n470) | 22.5, notes in 22.9; then a docs-only patch records the green run (count in \"Last verified state\") |""")

p.edit(A, "22.9: round 2 notes",
"""* **Round 2** records here how each start mode registers the main module.""",
"""* **Round 2 (rev 115), read in the sources of base `9c80e06` with round 1 applied (nothing compiled).** How each start mode gets its main module: all of them make the checker with `newTypeChecker` (08), whose root `ModuleInfo` (absPath \"\") is `tc.curModule` when the program runs: script file = `runScript` (16: `registerMainModule(absPath)` names the root module and enters it in `tc.modules`); `--check` = `checkScript` (16, the same, so the body is type-checked); `-e` / `-c`, `-` and stdin = `runScript` with an empty path (no name, not in `tc.modules`); `-i script` = `runInto` in 25 (no `registerMainModule`, no name) and then `replLoop`; REPL = `newTypeChecker` in 25, `:reset` = a new one (24); `:load` = `runInto` on the REPL's checker. So the plan's step 4 (16 / 21 / 24 / 25) was not needed: the one flag `ModuleInfo.isMain` is set in `newTypeChecker` (D14). Edits: 04 (`Stmt.whenMain`), 07 (`parseStmt`), 08 (`ModuleInfo.isMain`, `newTypeChecker`), 11 (`checkStmtInner`, the two star pre-scans), 22 (manual 9 and 13), the tests, this file.
* **Round 2 — not verified, for the maintainer.** (a) The files that were not sent may walk `grpStmts` before the checker runs (10, 13, 14, 17): `grep -rn \"grpStmts\" src/` and look for a walker that would reject or mis-handle a body that is dropped later. (b) The lexer (06) must give `tokIdent` for `when` (n465). (c) Expected `run_tests.py`: round 1's 381 + 8 new (n460, n461, n461b, n462, n462b, n463, n464, n465) = 389 passed; `python3 tools/run_repl_tests.py --nash <binary>`: one more test (n470, helpers in `tests/repl/lib/`); `check_sync.py` unchanged (48 lexer words, 322 builtins typed, 328 documented rows), its check 6 covers the new manual lines. (d) n464 expects the existing parse error text `Expected ':' after 'if' condition` (07, the `if` branch of `parseStmt`). (e) n470 uses one-line forms only: the block-continuation rule of `readInteractiveBlock` (not sent) was not seen. (f) Not tested: the form inside a generic proc of an imported module, a `defer:` in the body, `elif` / `else` after the form (the generic parse error of a stray `else`).
* **Next session (after the green run):** a docs-only patch `docs-when-confirm` records the counts in \"Last verified state\", 22.7 and 14.9; section 22 is then finished. A later extension, if wanted: `isMainModule` as a plain bool (Q2) and highlighting / completion of `when` (D10).""")

p.run()
