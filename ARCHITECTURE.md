# Nash — Architecture & Collaboration Guide

**Revision 3** (2026-11-26). History: rev 1 = architecture + first collaboration rules; rev 2 = chat-based workflow, tools/, comment conventions; rev 3 = exported keyword/builtin lists, `tools/check_sync.py`, fresh-chat rule, work board. If you were given an older revision, ask the maintainer for the latest.

> Audience: the human maintainer and AI chat assistants (Claude, Gemini) working on Nash.
> Work happens in **chat conversations**: the assistants cannot run code, see the repository, or run git;
> the maintainer applies changes, builds, tests and merges. Read sections 0 and 14 before proposing code.
> Keep this file up to date (rule R8).

Last verified state: all 42 tests in `tests/` pass (`python3 run_tests.py --nash <binary>`).
Language features completed so far: bitwise operators, hex/bin/oct literals, `case`/`if`/`try` as values
and implicit proc results, exceptions with a type hierarchy, iterators/`yield`, full `for`, proc overloading,
`func`, `converter`, operator overloading and custom operators, user-defined generics.

---

## 0. Rules for AI assistants (read first)

**R1. Tests are the contract — and only the maintainer can run them.** Never claim that tests pass
unless the maintainer pasted the result. Deliver the change together with its tests and the pre-flight checklist
(14.6). The pasted output of `python3 run_tests.py --nash <binary>` is the only source of truth. Never edit
`.golden` / `.expected` files to make a failing test pass unless the *intended behaviour* changed and the
maintainer approved it.

**R2. Add a test for every change.** New behaviour → a `tests/new/nXX_*.nash` file with a hand-computed
`.expected` file (or a `# expect-error: <text>` header for compile/runtime errors). Bug fix → a test that
fails before and passes after.

**R3. Stay in your task's area (soft boundary).** Each assistant has a *primary area* (14.2), but may edit any
file when the task needs it. Cross-area edits must be minimal, tagged with a comment (14.7), and listed in the
hand-off note. Files marked as *hotspots* in 14.2 must not be edited by two in-flight tasks at once.

**R4. No drive-by refactors.** Do not rename, reorder, reformat, or "clean up" code you were not asked to
change. Several designs here look odd on purpose (section 10). If something looks wrong, report it instead of
rewriting it.

**R5. Never remove a feature or change documented behaviour silently.** If a change alters existing
behaviour, list it explicitly under "Behaviour changes" in your hand-off note.

**R6. Deliver changes as patch scripts.** Use `tools/patch_engine.py` (template: `tools/patch_template.py`):
small anchor-based edits that apply all-or-nothing, with `--dry-run` and `--revert`. Do not send line-number
based diffs from chat (they drift). For a brand-new file, use `new_file(...)` or send the whole file.

**R7. Do not invent APIs.** All procs/fields mentioned here exist; if you need information that is not in
this file, ask the maintainer to paste the relevant source file instead of guessing.

**R8. Keep docs in sync.** If you change an invariant, a cross-file contract, or add a keyword/AST field that
other code depends on, update the relevant section of this file in the same change.

**R9. Compile-risk awareness.** The code base is one compilation unit built from `include`d files (section 3).
Nim `case` statements without `else` over enums fail to compile when you add an enum member. Prefer a new
flag/field over a new enum member (section 10).

**R10. State your base.** Every task starts from a snapshot of the sources; the maintainer tells you its git
short hash (the first line of a `tools/pack.py` file shows it). Mention it in your hand-off. If the sources you
see contradict this document or your earlier work, stop and ask — do not patch against guesses.

**R11. Use the comment conventions** of 14.7 when you leave information for the other assistant or for a future
reader; do not leave chatty or stale comments.

---

## 1. What Nash is

Nash is a scripting interpreter whose language is meant to be **as close to Nim as possible**, written in Nim.
It has:

* a script runner (`nash file.nash`, `nash -e 'echo 1'`, `--check`),
* an IPython-style interactive REPL (history, syntax highlighting, completion, multi-line blocks, `:help`),
* static type checking with inference, then a tree-walking VM over the annotated AST,
* shell integration (`$"cmd"`, `$$"cmd"`, `!cmd`), regex, processes, JSON, file/OS helpers.

Design goals: Nim-compatible syntax and semantics where possible; faster than NimScript/Python for typical
scripts; **value semantics** for seq/Table/tuple/object (copy on assignment) with an opt-in way to get
reference semantics (`ref object`, `newRef`); no feature removed when fixing bugs.

Build (Nim 2):

```
nim c -d:release -o:<writable output path> nash.nim
```

---

## 2. Repository layout

```
nash.nim                      # only `include`s the files below, in order
src/01_diagnostics.nim        # NashCompileError / NashRuntimeError, cfail / rfail
src/02_regex_engine.nim       # PCRE-flavoured regex engine            (not reviewed in detail)
src/03_process_handles.nim    # background processes / pipes           (not reviewed in detail)
src/04_types_ast.nim          # NType, TypeNode, Expr, Stmt, Val        — the shared vocabulary
src/05_values_json.nim        # value helpers, valToStr, cloning, JSON
src/06_lexer.nim              # tokenizer
src/07_parser.nim             # parser (tokens -> AST)
src/08_typechecker_core.nim   # TypeChecker object, scopes, resolveType, sameType
src/09_typechecker_builtins.nim  # type signatures of builtin functions (checkBuiltinCall)
src/10_typechecker_expr.nim   # checkExpr + call/overload/generic/converter machinery
src/11_typechecker_stmt.nim   # checkStmt (statements, proc/type declarations)
src/12_vm_core.nim            # VM object, frames, callProc, exceptions-as-values
src/13_vm_builtins.nim        # evalBuiltin: runtime of builtin functions
src/14_vm_eval.nim            # evalExpr
src/15_vm_exec.nim            # execStmt, iterators (runIterator), try/except
src/16_runner_docs.nim        # runInto / runScript / checkScript, reportError, BuiltinDocs table
src/17_repl_highlight.nim     # syntax highlighting + value colouring   (REPL)
src/18_terminal_raw.nim       # raw terminal + key events               (REPL)
src/19_completion.nim         # Tab completion                          (REPL)
src/20_line_editor.nim        # line editor, history, ghost text, menu  (REPL)
src/21_repl_engine.nim        # REPL evaluation, TcSnapshot/rollback    (REPL)
src/22_pager_manual.nim       # pager and :full_help manual             (REPL)
src/23_block_editor.nim       # multi-line block editor                 (REPL)
src/24_repl_loop.nim          # main REPL loop                          (REPL)
src/25_cli_main.nim           # command line entry point
interfaces.txt                # proc signatures of every file (regenerate after API changes)
tests/baseline/               # regression snapshots (.golden, recorded from the pre-change binary)
tests/new/                    # feature tests (.expected or `# expect-error:` header)
run_tests.py                  # test runner
tools/patch_engine.py         # shared patch engine (all patch scripts use it)
tools/patch_template.py       # template for a patch script
tools/pack.py                 # packs source files into one pasteable file (with commit hash header)
tools/check_sync.py           # checks lexer keywords vs nashKeywordList, builtins vs BuiltinDocs, duplicate labels
ARCHITECTURE.md               # this file
```

---

## 3. Compilation model

`nash.nim` textually `include`s `src/01 … 25` in numeric order. Consequences:

* Everything lives in **one namespace**; there is no `import` between the parts. A proc must be defined
  before use or **forward-declared**. Existing forward declarations: `resolveType`, `instantiateGenericType`
  (in 08), `checkExpr`/`checkStmt` (08), `evalExpr`/`execStmt` (12).
* File order is a dependency order. Typechecker files (08–11) come before the VM (12–15), so VM code can call
  typechecker helpers but not the reverse.
* Adding a proc that an earlier file needs means moving it earlier or adding a forward declaration.

---

## 4. Pipeline

```
source text
  └─ tokenize()            06  → seq[Token]            (kind, lexeme, line)
  └─ parseProgram()        07  → seq[Stmt]             (syntax only)
  └─ tc.checkStmt(st)      08–11  annotates the AST IN PLACE: types, resolved slots, fast operators,
                                  call targets, rewritten nodes (UFCS, operators, converters, tail returns)
  └─ vm.syncWithTypeChecker(tc)   12   copies type tables into the VM
  └─ vm.execTop(stmts)     16/15  executes the annotated AST
```

`runInto(tc, vm, src, path)` (16) = parse, check **all** statements, sync, execute. Imports re-enter this
pipeline for the module file. The REPL (21) checks and executes one input at a time and uses `TcSnapshot`
(`snapshot`/`restore`) to roll back the type checker when a line fails.

Errors: compile-time `cfail(kind, msg, line, file)` raises `NashCompileError`; runtime
`rfail(msg, line = 0, exc = "")` raises `NashRuntimeError` (carries `excType`, `bareMsg`). Both are
`CatchableError`s; `reportError` (16) prints them.

---

## 5. Core data structures (04, 05)

* `NType` (variant on `kind: tkInt, tkFloat, tkStr, tkBool, tkSeq, tkTable, tkTuple, tkObject, tkEnum, tkProc,
  tkJson, tkAny, tkNil, tkVoid …`). Objects are **nominal** (`sameType` compares `objName` and `isRef`);
  `tkAny` matches everything. `tkObject` has `objFields`, `objParent` (inheritance), `objGenName/objGenArgs`
  (generic instantiation). `tkProc` has `procParams`, `procRet`, `procIsIter`, `procIsPure` (func).
* `TypeNode`: type syntax (`tnNamed` incl. generic args `tnArgs`, `tnSeq`, `tnTable`, `tnTuple`, `tnProc`,
  `tnObject`, `tnEnum`).
* `Expr` (kind `ek*`) and `Stmt` (kind `sk*`) are `ref object` variants. The typechecker writes results into
  them (`typ`, `vaKind/vaSlot/vaOwnerProc`, `fastOp`, `callUser`, `forSlots`, …).
* `Val` (kind `vk*`): ints/floats/strings/bools plus ref wrappers (`SeqRef`, `TabRef`, `TupRef`, `ObjRef`, …).
  **Value semantics** are implemented by cloning on assignment/argument passing (`cloneValueSemantics`,
  `cloneFor(expr, val)` in 05/14); reference semantics only through `ref object`/`newRef`.
* `Token` (06): `kind`, `lexeme`, `line`. `Parser` (07): `toks`, `pos`, `prevLine`, `file`; helpers `cur`,
  `advance`, `match`, `expect`, `peek`.

---

## 6. Static semantics (08–11)

### 6.1 Scopes, symbols, slots

* `TypeScope { syms, overloads, parent }`. `SymInfo { typ, slot, isGlobal, ownerProcId, mutable, isEnumConst }`.
* `tc.allocVarSlot(name, typ, mutable)` allocates a **global** slot at top level or a **local** slot inside a
  proc and registers the symbol in the current scope.
* Identifier resolution is done once, by `tc.bindIdent(expr, info)` (10): it sets `vaKind`
  (`vaLocal | vaOuterLocal | vaGlobal | vaEnumConst`), `vaSlot`, `vaOwnerProc`, and marks enclosing procs as
  capturing closures (`fnStack[..].usesUp`). The VM never looks names up.
* Procs are **values** stored in slots; executing an `skProc` statement creates a `ProcRef` and stores it
  (`procRegistry[name]` is a legacy fallback for UFCS lookup by name).

### 6.2 In-place AST rewriting (important)

Many features are implemented by **rewriting the node being checked** so the VM needs no special support:

| Feature | Rewrite |
|---|---|
| UFCS `x.f(a)` (user proc) | becomes `f(x, a)` bound to the chosen overload |
| user operator `a + b`, unary, `a[i]`, `$x` | becomes a call node of the proc named `+`, `[]`, `$` … |
| `a != b`, `a > b`, `x in s` | derived from user `==`, `<`, `contains` |
| `a[i] = v`, `a op= b` on user types | statement becomes a call of `[]=` / `op=`, or `a = a op b` |
| converter | argument/initialiser wrapped in a call of the converter (`wrapConversion`) |
| `if/case/try` at the end of a proc | leaf expressions become `return` statements (`convertTailValue`) |
| `for (a, b) in xs` | parser adds hidden `let (a, b) = _for_tN` at the top of the body |
| generic instantiation | statement wrapped in `skGroup [instances…, original]` |

The in-place technique is `e[] = other[]` (whole-object assignment on a `ref` variant). When the new node must
contain the old one, copy it first (`let orig = Expr(); orig[] = e[]`) — otherwise you create a cycle.
Because candidates are tried speculatively (`userProcAccepts`), **argument expressions may be checked several
times**: `checkExpr` must stay idempotent, and rewrites must only happen after a candidate has been *chosen*.

### 6.3 Calls: one funnel

All user-proc calls go through `userProcAccepts(name, args, line)` (10):

1. `collectProcCandidates(name)` — every proc of that name visible in the scope chain
   (`scope.overloads`, de-duplicated by signature key).
2. generic templates of that name (`tc.genericProcs`) → `inferGenericCall` (type inference + signature).
3. each candidate is tried with `checkProcCallSig` (arity, defaults, argument types, converters).
4. best match by `overloadScore` (exact > `any`/nil, fewer defaults used; generic loses ties); a tie is an error.
5. purity (`func`) and iterator-only-in-`for` checks; then `lastCandInfo` holds the chosen `SymInfo`.

Callers then call `bindIdent(callee, lastCandInfo)`. Builtins are tried **after** user procs
(`checkBuiltinCall` in 09), so user procs shadow builtins of the same name when types fit.

### 6.4 Declarations

`skProc` check (11): resolves parameter types, builds `fnT`, registers via `declareProcSym` (new overload, or
replaces an identical signature — REPL redefinition), then checks the body with `curRet`, `curIsIter`,
`curIsFunc` set. Generic procs (`procGenericNames`) are only stored as templates. `skTypeDecl` handles enum /
object (with `object of Parent`, inherited fields flattened) / aliases; generic types are stored as templates.

---

## 7. Runtime (12–15)

* `VM`: register file `vm.regs` with frame base `fp` and stack pointer `vm.sp`; `vm.frames`
  (`ActiveFrame`, used for closure capture); `vm.types`; `vm.excStack`; `vm.yieldStack`; `vm.lastTail`.
* `callProc` (12) evaluates arguments in the caller frame, allocates the callee frame at `vm.sp`, binds
  parameters, runs the body, writes back `var` parameters.
* `evalExpr` (14) switches on `Expr.kind`; binary operators use precomputed `FastBinOp` (`fbo*`) chosen by the
  typechecker, falling back to string dispatch (`fboGeneric`).
* `execStmt` (15) returns an `ExecSig` (`sigNone | sigBreak | sigContinue | sigReturn`, with `label`, value).
  Loops, blocks, `try` propagate non-`sigNone` signals.
* Builtins: typed in 09 (`checkBuiltinCall`), executed in 13 (`evalBuiltin`, a big `case name`).

### 7.1 Exceptions

Nash exceptions are `Val` objects whose type derives from `Exception` (types registered lazily by
`ensureExcTypes`, called at the top of `checkStmt`). A raised exception travels as the Nim exception
`NashThrown{val}`. `rfail` errors carry an `excType` name (`DivByZeroDefect`, `IndexDefect`, `KeyError`,
`ValueError`, `IOError`, …). `excToVal` converts any caught Nim exception to a Nash exception object;
`excMatches` walks `objParent` links; `runExceptBody` binds the variable and keeps `vm.excStack` (for bare
`raise` and `getCurrentException*`). Legacy forms are preserved: `raise "msg"` raises `CatchableError`, and
`except e:` (lowercase, no type) binds `e` as the message **string**.

### 7.2 Iterators (inline, Nim-style)

`iterator f(...)` is a proc with `procIsIter`; `yield v` is an `skReturn` with `retIsYield`.
`for x in f(args)` calls `runIterator`: the iterator body runs in its own frame and each `yield` runs the loop
body **in the caller's frame** through `vm.yieldStack` (`YieldCtx`). `break/return/labelled break` in the loop
body are stored in `YieldCtx.outSig` and unwind the iterator body (so `finally` blocks run). While the loop body
runs, the iterator's own context is popped, so a `yield` inside it belongs to the enclosing iterator.

---

## 8. Feature notes

* **Lexer tricks (06):** `iterator`, `func`, `converter` are lexed as `tokProc`; `yield` as `tokReturn`; the
  parser tells them apart by `lexeme`. `xor shl shr ashr` are `tokOp` words. Backticks make identifiers
  (`` `+` ``, `` `[]=` ``). Operator characters are lexed as maximal runs only when the run is a *custom*
  operator (`isCustomOpRun`); `*-`, `=-`, `==&`, `=@`, `=$` keep the old splitting so `a*-1`, `x=-1`,
  `x=@[..]` and `y=$"cmd"` still work. `!cmd` at statement level is a shell escape.
* **Operator precedence (07):** `customOpPrec` decides by first character: `$ ^`=8, `* / %`=7, `+ - ~ |`=6,
  `&`=5, `= < >`=3, `@ ?`=1; operators ending in `=` are assignment-like (1). Nash's own levels: `or xor`=1,
  `and`=2, comparison/`in`/`of`=3, `..`=4, `&`=5, `+ -`=6, `* / div mod shl shr ashr`=7.
* **Integers:** only 64-bit `int`; `shl`/`shr` logical, `ashr` arithmetic, counts ≥ 64 saturate.
* **`case`/`if` as values:** `ekBlock` wraps a statement; flagged tail expressions set `vm.lastTail`;
  non-enum `case` used as a value must have `else`.
* **func:** `curIsFunc` + checks in `bindIdent` (no mutable globals/captures), `checkFuncBuiltin`
  (`impureBuiltins` list), calls only to funcs, no `echo`/shell.
* **Generics (monomorphization):** templates in `tc.genericTypes` / `tc.genericProcs`. Instantiating binds the
  parameter names as ordinary type names inside `tc.types` (`bindTypeParams`) and type-checks a **fresh copy**
  of the declaration: types by copying the `Stmt` with a mangled name (`Box[int]`), procs by re-parsing the
  saved token slice (`genericSources`, `reparseGeneric`). Instances are checked in the global context
  (`enterGlobalContext`), declared as normal global procs, queued in `tc.pendingInst`, and the outermost
  `checkStmt` wraps the current top-level statement in an `skGroup` that defines them first.
  Type arguments are inferred by `unifyTypeNode`; explicit ones via `f[int](x)` / `Box[int](...)`.
* **Named arguments:** currently only for object construction (`Point(x: 1)`).

---

## 9. Builtins and docs

A builtin lives in three places: type rule in **09** (`checkBuiltinCall`: `reqCount`, `argT`), runtime in **13**
(`evalBuiltin`: `of "name":`), and a row in **`BuiltinDocs`** (16; its size is inferred, so adding a row needs no
count). Every builtin typed in 09 must have a row — `python3 tools/check_sync.py` verifies this and reports
duplicate `case` labels (a compile error) by name.

**Exported lists for the REPL (single source of truth, do not hard-code copies):** `nashKeywords()`,
`nashWordOperators()`, `nashContextualWords()`, `nashTypeNames()` (06) and `nashBuiltinNames()`,
`nashBuiltinParams(name)` (16; parameter names parsed from the `sig` text). When you add a keyword to the
`case word` of `tokenize`, add it to `nashKeywordList` in the same change (check_sync enforces it).
Shell forms: `$"cmd"` = `sh` (exit code), `$$"cmd"` = `shOut` (stdout), `$$?"cmd"` = `shExec`
(tuple `(output, code)`). `$(expr)` is Nim's string conversion, **not** a shell call.

---

## 10. Invariants and gotchas (do not "fix" these)

1. Adding a member to `TypeKind`, `ExprKind`, `StmtKind`, `FastBinOp`, `TokKind` can break exhaustive `case`
   statements elsewhere. The code base deliberately uses flags (`retIsYield`, `procIsIter`, `tnArgs`, …).
2. `iterator`/`func`/`converter`/`yield` reuse `tokProc`/`tokReturn` on purpose (adding token kinds touches the
   highlighter and completion).
3. `userProcAccepts` is the single choke point for user-proc resolution; do not resolve procs by name elsewhere.
4. Rewrites of nodes must happen after a candidate is chosen, never inside a speculative `checkProcCallSig`.
5. `checkStmt` is a wrapper around `checkStmtInner`; the wrapper flushes `pendingInst`. Call `checkStmt`, not
   `checkStmtInner`.
6. Legacy behaviours kept for compatibility: `except e:` binds a string; `raise "msg"`; for-loops over a Table
   with one variable yield keys; `+=` etc. only builtin for int/float/string/seq/JSON unless a user type is involved.
7. Builtin case labels, `BuiltinDocs` rows and `nashKeywordList` must stay consistent (`tools/check_sync.py`, section 9).
8. Instances of generic procs are defined as global procs with the **same name** as the template; overload
   resolution relies on `sigKey` to avoid duplicates.
9. Loop-destructuring creates hidden variables named `_for_tN`; instantiated generic types appear in
   `tc.types` as `Name[args]`; exception types (`Exception`, `ValueError`, …) are registered in `tc.types`
   on the first `checkStmt`. Tools that list symbols/types (completion, `:whos`, `:types`) should hide or
   present these deliberately.
10. A converter is registered in tc.convs only after its own body has been checked; otherwise coerceTo can wrap the body into a call of the converter itself (infinite recursion at run time).
---

## 11. Recipes

**Add a builtin function:** (1) typing branch in 09 (`of "name":`), (2) runtime branch in 13, (3) row in
`BuiltinDocs` (16, the `sig` text must start with `name(` and list the parameter names), (4) a test in
`tests/new`, (5) run `python3 tools/check_sync.py`, (6) update `interfaces.txt` if a proc was added.

**Add syntax:** lexer token or contextual `lexeme` check (06) → parser (07) → AST field (04) → typechecker
(10/11) → VM (14/15) → highlighter/completion keyword lists (17/19) → tests → this document.
Prefer lowering to existing nodes during type checking.

**Add a runtime error type:** pass the type name as the third argument of `rfail`
(`rfail("msg", line, "KeyError")`); the name must exist in `builtinExcDefs` (10).

**Add a compile error:** `cfail("TypeError", msg, line, tc.curFile)`; add an `# expect-error:` test whose
text appears in the message.

---

## 12. Testing

```
python3 run_tests.py --nash <binary>            # all tests
python3 run_tests.py --nash <binary> new        # only paths containing "new"
python3 run_tests.py --nash <binary> --record   # (re)create .golden snapshots — ask before using
```

* `tests/baseline/*.nash` + `.golden`: snapshots of pre-existing behaviour.
* `tests/new/*.nash` + `.expected` (stdout, exit 0) or first line `# expect-error: <substring>`.
* Index: n01–n06 bitwise/case-expr, n10–n16 exceptions/inheritance, n20–n25 for/iterators, n30–n36
  overloading/func/converter, n40–n43 operators, n50–n54 generics.
* The runner executes each script with its directory as cwd; helper modules go in `lib/` (never run directly).

---

## 13. REPL side

Files 17–25 were written independently of the language features added later and have **not** been
reviewed in detail by the language-side maintainer. Contracts between the REPL and the core:

* Core calls the REPL depends on: `tokenize`, `TypeChecker`, `VM`, `tc.checkStmt`, `vm.syncWithTypeChecker`,
  `vm.execTop`/`execStmt`, `valToStr`, `reportError`, `BuiltinDocs`, `highlightNashLine(line, tc)`,
  `getCompletions(line, cursor, tc)`.
* **`TcSnapshot` (21) copies a fixed list of `TypeChecker` fields.** Fields added since it was written are NOT
  yet covered: `curIsIter`, `curIsFunc`, `iterCallOk`, `iterCallSeen`, `convs`, `genericTypes`,
  `genericProcs`, `pendingInst`, `stmtDepth`, `explicitName`, `explicitTypeArgs`, and the per-scope
  `overloads` table. **Known bug to fix first:** after an error inside a `func`/iterator body, `curIsFunc` /
  `curIsIter` can stay set, making later lines fail with misleading errors. Rule: whenever `TypeChecker`,
  `TypeScope` or `VM` gets a field, extend `TcSnapshot`/`snapshot`/`restore` in the same change.
  **Recommended design** so this never drifts again: make the snapshot a whole-object copy
  (`let saved = tc[]` … `tc[] = saved`; tables, seqs and scalar fields are copied by value, refs are shared)
  and additionally copy the two tables of the global `TypeScope` (`syms`, `overloads`), because scopes are
  `ref` objects that are mutated in place. Same idea for the VM fields the REPL needs to roll back.
* Keyword/builtin lists: 17 and 19 still keep their own copies. Replace them with the exported lists
  (`nashKeywords()`, `nashWordOperators()`, `nashContextualWords()`, `nashTypeNames()`, `nashBuiltinNames()`,
  `nashBuiltinParams(name)` — section 9). The old copies lack: `iterator`, `yield`, `func`, `converter`,
  `xor`, `shl`, `shr`, `ashr`, the `of` operator, custom operators and backtick names.
* Completion for exception/generic types should skip hidden names (`_for_tN`) and probably mangled
  instances (`Box[int]`).
* Wishlist for this side: Tab shows the candidate list (IPython-like; the earlier attempt pushed the prompt
  onto a new line — redraw after printing the menu and account for terminal width/rows), `!` completion
  from bash (`bash -c 'compgen -c -- <prefix>'`, `compgen -f` for paths), and a complete `:full_help` manual.

---

## 14. Collaboration protocol (chat-based: Claude ↔ Gemini ↔ maintainer)

### 14.1 Working model

* Each assistant works in its own chat (Gemini possibly inside a project/notebook with fixed sources).
  **Assistants never see each other's chats**; this document, the code, and the hand-off notes are the only
  shared memory.
* **One task = one fresh chat is the recommended pattern.** A new chat that is given this document, a
  `tools/pack.py` file and a task brief must be able to do the task without any earlier conversation. (Verified
  in practice: a fresh Gemini chat completed the `TcSnapshot` fix and the Tab-completion menu from the code and
  revision 1 of this document alone.) If a task cannot be done that way, the document is missing something —
  fix the document.
* The maintainer is the integrator: applies patches, builds, runs tests, resolves conflicts, merges, tags.
* Git branches: **`master`** receives Claude's work and everything that has been merged; **`dev-Gemini`**
  receives Gemini's work. (Optionally Claude's patches can also go to a short-lived `dev-Claude` branch that is
  merged when green — only `master` must always be green.)
* The two assistants work on **different topics at the same time**; a topic is chosen to touch as few shared
  files as possible (14.8).

### 14.2 Areas (soft) and hotspots

| Area | Files | Primary | Rule for the other assistant |
|---|---|---|---|
| Language core | 01, 04–16 | Claude | may edit when needed: minimal, tagged, in the hand-off note |
| Interactive shell | 17–24 | Gemini | same |
| Libraries / CLI | 02, 03, 25 | whoever the maintainer assigns | — |
| Tests | `tests/`, `run_tests.py` | anyone | every change adds/updates tests |
| Docs | `ARCHITECTURE.md` | anyone | rule R8 |

**Hotspots** (changes ripple everywhere — at most one in-flight task may touch each, tracked in 14.9):
`04_types_ast.nim` (Expr/Stmt/NType/Val definitions), the `TypeChecker`/`TypeScope` definitions (08), the `VM`
definition (12), `BuiltinDocs` and `runInto` (16), `TcSnapshot` (21), the keyword/operator tables of the lexer/
parser (06/07) and of the highlighter/completion (17/19), `interfaces.txt`, this file.

### 14.3 Branch and merge procedure (maintainer)

1. **Sync before a Gemini task:** `git checkout dev-Gemini && git merge master`; build; run all tests (must be
   green). Doing this for *every* task keeps conflicts small — never let `dev-Gemini` drift for long.
2. **Work:** apply the assistant's patch (`python3 tools/patch_<name>.py --dry-run`, then for real), build, run
   tests and `python3 tools/check_sync.py`, fix, commit. Commit to `master`/`dev-*` only when the test run is green (use a scratch branch or
   `git restore .` to discard a bad attempt).
3. **Merge back:** after 1–2 finished topics: `git checkout master && git merge --no-ff dev-Gemini`; build;
   run all tests. If red: fix on `master`, or undo with `git reset --hard ORIG_HEAD` (before pushing).
4. **Tag every green merge:** `git tag green-YYYYMMDD-N`. A tag is a known-good point to fall back to.
5. **Sync again:** `git checkout dev-Gemini && git merge master`, so the next Gemini task starts from the merged state.
6. **Conflicts:** the maintainer resolves textual conflicts; for semantic ones, give the conflicted region and
   both versions to the assistant that wrote the *newer* change and re-run all tests afterwards.

### 14.4 Patch format and failure handling

* Every change is delivered as `tools/patch_<topic>.py` built on `tools/patch_engine.py`: anchors that must occur
  exactly once, all-or-nothing, `--dry-run`, `--revert`, patch ids and `requires`.
* **An anchor mismatch is a signal, not an error to work around:** the file differs from what the author saw
  (stale snapshot or a merge from the other branch). The maintainer sends the author the **current** file;
  the author issues a corrected patch.
* The author of a patch owns follow-up fixes for compile errors or test failures it causes: the maintainer
  pastes the exact error text back to that same assistant.

### 14.5 Task brief (maintainer → assistant) and hand-off (assistant → maintainer)

```
TASK BRIEF
Goal:            <one sentence>
Branch / base:   <branch>, commit <short hash>   (from the pack header)
Primary files:   <list>        Read-only context: <list>
Behaviour:       <syntax/semantics with examples>
Constraints:     rules R1–R11 of ARCHITECTURE.md; no refactors outside the task
Deliver:         tools/patch_<topic>.py + tests (tests/new/nXX_*.nash with .expected) + hand-off note
```

```
HAND-OFF NOTE
Summary:            what was done and why
Base commit:        <short hash you worked from>
Files changed:      list (mark any outside your primary area)
Behaviour changes:  anything that differs from before (or "none")
Tests:              files added/changed (you cannot run them — say what you expect to see)
New/changed APIs:   signatures, new TypeChecker/VM fields (⇒ TcSnapshot!), keywords, AST fields
Doc updates:        sections of ARCHITECTURE.md that must change (or the edited text)
Risks / not done:   known gaps, assumptions, things the maintainer should verify
```

### 14.6 Pre-flight checklist (because you cannot compile)

Before handing over, verify by reading the provided sources, and say so in the note:

1. Every proc, field, enum member and type you use appears in the sources you were given (quote the file).
2. Definition order: file order in 3 / forward declarations; no use-before-define.
3. No new `case` on an enum without an `else` unless every member is handled; no new enum members (R9).
4. No duplicate `of "name":` labels (grep the whole file); a new builtin has its `BuiltinDocs` row and the
   maintainer is asked to run `python3 tools/check_sync.py`.
5. Indentation of Nim code in the patch matches the surrounding code; string anchors are copied verbatim.
6. Each new behaviour has a test with a **hand-computed** expected output; error tests quote text that
   appears in the message you wrote.
7. Cross-file contracts (section 13, hotspots) were checked: callers of changed signatures, `TcSnapshot`,
   keyword lists.

### 14.7 Comment conventions (to communicate across assistants and over time)

Comments are written in English, one or two lines, explain **why / constraint / contract**, not what the code
does, and carry no names, dates or conversation history. Allowed tags (grep-friendly):

| Tag | Meaning | Lifetime |
|---|---|---|
| `# INVARIANT: …` | must not be broken; see ARCHITECTURE section if long | permanent |
| `# CONTRACT(a→b): …` | dependency between files/areas (e.g. "TcSnapshot must mirror TypeChecker fields") | permanent, update when the contract changes |
| `# NOTE(design): …` | non-obvious design decision | permanent |
| `# HACK: …` / `# WORKAROUND: …` | deliberate ugliness and why | until removed |
| `# TODO(claude\|gemini\|maint): …` | a request to a specific party | **delete when done** |
| `# QUESTION(claude→gemini): …` | transient question (answer it in the hand-off) | **delete after answering** |
| `# TOUCHED-OUTSIDE-AREA: …` | cross-area edit: what and why | delete after the maintainer reviewed the merge |

Rules: never delete or weaken another assistant's `INVARIANT`/`CONTRACT` comment without the maintainer's
approval; long explanations belong in this document or the decision log (section 17), not in comments; keep
comments short because every pasted source costs tokens; a comment that inside a region touched by two
patches changes anchors — keep tags on their own lines.

### 14.8 Choosing tasks that can run in parallel

Good pairs (disjoint files): language feature in 07/09/10/13/14 ↔ REPL work in 17–24; documentation ↔ anything.
Bad pairs: two tasks that both add a builtin (both touch `BuiltinDocs`, 09, 13); a language change that adds
`TypeChecker`/`VM` fields ↔ any task editing `TcSnapshot`; a task that adds syntax ↔ a task editing highlighter/
completion keyword lists (sequence them: language first, then update the REPL lists).
Rule of thumb: if two tasks share a hotspot file, run them one after the other.

### 14.9 Context packs, notebook sources and the work board

* Build the packs with `tools/pack.py` and give each assistant only what the task needs: this document + the
  affected files (+ `interfaces.txt`). The first line of every pack carries the commit hash (R10).
* For a notebook/project with fixed sources: **re-upload the sources after every merge** and delete the old
  versions — stale sources are the main source of hallucinated APIs. Name uploaded files with the short hash.
* Regenerate `interfaces.txt` after any signature change (maintainer).
* **Work board** (the maintainer edits this table; assistants read it first):

| Task | Assistant | Branch | Hotspots touched | State |
|---|---|---|---|---|
| `claude-export-lists` (nashKeywords/nashBuiltinNames/nashBuiltinParams, 35 missing BuiltinDocs rows, check_sync) | Claude | master | 06, 16 | delivered, **not yet applied** |
| `TcSnapshot` whole-object copy + Tab candidate menu | Gemini (fresh chat) | dev-Gemini | 21, 19, 20 (+?) | done by Gemini, committed, **needs review + merge** |
| Use the exported lists in highlight/completion (replace the copies in 17/19) | Gemini | dev-Gemini | 17, 19 | waits for `claude-export-lists` |
| Untyped lambdas, named arguments | Claude | master | 07, 09, 10, 13 | waits until the above is merged and green |

## 15. Known limitations / roadmap

Not implemented: closure iterators (`.next`), `mitems`/`mpairs`, generic type aliases and default type
arguments, generic procs nested in procs, sized integers (`uint8`, `int32`…), user `++`/`--`, upcasting of
`ref` objects (a `ref ValueError` where `ref Exception` is expected), lambdas without parameter types
(`(x) => x * 2`), `set[T]`, command-call syntax (`foo a, b`), named arguments for procs, module
namespaces (`lib.f()`, `from lib import f`; today `import` merges everything into one scope and a later
definition silently wins), `$("cmd")` as a shell call (intentionally not supported — it is string conversion).

Planned order (language side): untyped lambdas, named arguments, `mitems`/`mpairs`, `set[T]`/`HashSet[T]`,
command-call syntax, import/namespaces. REPL side: fix `TcSnapshot`, keyword lists, Tab menu, `!` completion,
`:full_help` manual (write the manual last, after the language side stabilises).

---

## 16. Glossary of key identifiers

`cfail`, `rfail` (01) · `NType`, `Expr`, `Stmt`, `Val` (04) · `valToStr`, `cloneValueSemantics` (05) ·
`tokenize` (06) · `parseProgram`, `parseStmt`, `parseTypeNode`, `reparseGeneric` (07) · `TypeChecker`,
`resolveType`, `sameType`, `allocVarSlot`, `lookupSym` (08) · `checkBuiltinCall` (09) · `checkExpr`,
`userProcAccepts`, `collectProcCandidates`, `declareProcSym`, `bindIdent`, `coerceTo`, `tryUserBinary`,
`inferGenericCall`, `instantiateGenericProc`, `instantiateGenericType` (10) · `checkStmt`, `checkStmtInner`,
`checkExcBranch` (11) · `VM`, `callProc`, `excToVal`, `excMatches`, `YieldCtx` (12) · `evalBuiltin` (13) ·
`evalExpr` (14) · `execStmt`, `runIterator`, `runExceptBody` (15) · `runInto`, `runScript`, `BuiltinDocs`,
`reportError` (16) · `highlightNashLine` (17) · `getCompletions` (19) · `TcSnapshot`, `evalReplInput` (21) ·
`getFullHelpManual` (22) · `replLoop` (24) · `main` (25).

---

## 17. Decision log (append-only; newest last)

| Decision | Reason |
|---|---|
| Nash targets Nim compatibility; value semantics for seq/Table/tuple/object, references only via `ref object`/`newRef` | match Nim; predictable copies |
| User procs shadow builtins of the same name when types fit | scripts can extend/replace helpers |
| New language features lower to existing AST nodes during type checking (UFCS, operators, converters, generics) | keeps the VM small and fast |
| Flags/fields instead of new enum members; `iterator`/`func`/`converter`/`yield` reuse `tokProc`/`tokReturn` | avoids exhaustive-`case` breakage in files not at hand (highlighter, completion) |
| Legacy `except e:` binds a string; `raise "msg"` stays valid (as `CatchableError`) | do not break existing scripts/tests |
| Iterators are inline (Nim default); closure iterators and `mitems` aliasing deferred | needs coroutines / aliasing; low value for scripts |
| `$"cmd"` runs a command, `$(expr)` is string conversion; `$("cmd")` is **not** a shell call | `$(expr)` is used everywhere; use `sh("cmd")` when parentheses are wanted |
| Custom operators: precedence by first character; `*-`, `=-`, `==&`, `=@`, `=$` keep old lexing | keep `a*-1`, `x=-1`, `x=@[..]`, `y=$"cmd"` working |
| Generics by monomorphization with token re-parse per instance; non-generic overload wins ties | simplest correct design on a tree-walking VM |
| Collaboration: master (Claude) + dev-Gemini, soft areas, patch scripts, tagged green merges | chat-only workflow, parallel topics |
