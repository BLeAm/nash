# Nash — Architecture

**Revision 227** (2026-12-25). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.

> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
> (Gemini or others only if the maintainer brings them back).
> Work happens in **chat conversations**: the assistants cannot run code, see the repository, or run git;
> the maintainer applies changes, builds, tests and merges. **Read `docs/COLLABORATION.md` (sections 0 and 14) before proposing code.**
> Keep the documents up to date (rule R8).

## Document map

Until rev 116 this was one 373 KB file. It is now split by purpose. **Section numbers did not change**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up here.

| Section | Title | File |
|---|---|---|
| 0 | Rules for AI assistants (read first) | `docs/COLLABORATION.md` |
| 1 | What Nash is | `ARCHITECTURE.md` |
| 2 | Repository layout | `ARCHITECTURE.md` |
| 3 | Compilation model | `ARCHITECTURE.md` |
| 4 | Pipeline | `ARCHITECTURE.md` |
| 5 | Core data structures (04, 05) | `ARCHITECTURE.md` |
| 6 | Static semantics (08–11) | `ARCHITECTURE.md` |
| 7 | Runtime (12–15) | `ARCHITECTURE.md` |
| 8 | Feature notes | `docs/FEATURE_NOTES.md` |
| 9 | Builtins and docs | `ARCHITECTURE.md` |
| 10 | Invariants and gotchas (do not "fix" these) | `ARCHITECTURE.md` |
| 11 | Recipes | `ARCHITECTURE.md` |
| 12 | Testing | `docs/TESTING.md` |
| 13 | REPL side | `ARCHITECTURE.md` |
| 14 | Collaboration protocol | `docs/COLLABORATION.md` |
| 15 | Known limitations / roadmap | `docs/LIMITATIONS.md` |
| 16 | Glossary of key identifiers | `ARCHITECTURE.md` |
| 17 | Decision log (append-only; newest last) | `docs/DECISIONS.md` |
| 18 | HTML parser + jQuery-like queries (`HtmlNode`) — roadmap and status | `docs/roadmaps/18-html.md` |
| 19 | Nim-grade module, import, export & namespace system — roadmap and status | `docs/roadmaps/19-modules.md` |
| 20 | Native standard-library modules (`import times`, `json`, `html`) — roadmap and status | `docs/roadmaps/20-native-stdlib.md` |
| 21 | `byte`/`uint8`, Sized Numerics, Binary Packing & `FileStream` I/O — roadmap and status | `docs/roadmaps/21-binary.md` |
| 22 | Unnamed `break` leaves loops only, and `when isMainModule:` — roadmap and status | `docs/roadmaps/22-break-when.md` |
| 23 | Native `math`, `random`, `stats` modules, float formatting, packed `seq[float]` — roadmap and status | `docs/roadmaps/23-math-random-stats.md` |
| 24 | Performance tune: range boundaries, O(1) `in` range, VM hot-path guards, measured dispatch work — roadmap and status | `docs/roadmaps/24-perf-tune.md` |
| 25 | Nim-style templates: `template`, `{.inject.}` / `{.gensym.}` / `{.dirty.}`, pragma syntax, block arguments — roadmap and status | `docs/roadmaps/25-templates.md` |
| 26 | Cheap string reads (performance) — roadmap and status (closed) | `docs/roadmaps/26-perf-string-read.md` |
| 27 | VM speed and memory (`perf-vm`) — roadmap and status | `docs/roadmaps/27-perf-vm.md` |
| 28 | Built-in language server (`nash --lsp`), editor clients, formatter — roadmap and status | `docs/roadmaps/28-lsp.md` |
| 14.9 (work board table) | moved out of section 14 | `docs/STATUS.md` |
| — | Last verified state, completed features | `docs/STATUS.md` |
| — | Revision history (rev 1 …) | `docs/HISTORY.md` |

**What to give a chat session:** always `ARCHITECTURE.md` + `docs/COLLABORATION.md` (+ `interfaces.txt`, `tools.txt`); for a round of a feature roadmap add its file under `docs/roadmaps/`; add `docs/TESTING.md` for test work, `docs/LIMITATIONS.md` / `docs/DECISIONS.md` only when the task needs them. `docs/HISTORY.md` and `docs/STATUS.md` are the maintainer's bookkeeping and are rarely needed.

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
src/02_regex_engine.nim       # PCRE-flavoured regex engine (AST -> flat bytecode VM + pre-filters)
src/03_process_handles.nim    # background processes / pipes           (not reviewed in detail)
src/03b_html_dom.nim          # HtmlNode DOM + lenient HTML parser + serialiser (pure Nim, section 18)
src/03c_css_select.nim        # CSS selector compiler + matcher for HtmlNode (pure Nim, section 18)
src/03d_glob.nim              # glob engine of walkFiles / globMatch / globFilter: brace expansion, extglob, ** (pure Nim, section 9)
src/03e_binary.nim            # hex, Base64, byte order, endian pack / unpack, FileStream handle table (pure Nim, section 21)
src/03f_math.nim              # integer math: floored / Euclidean division, gcd, lcm, isqrt, clamp (pure Nim, section 23)
src/03g_random.nim            # xoshiro256** / SplitMix64 behind module `random` (pure Nim, process-global state, section 23)
src/04_types_ast.nim          # NType, TypeNode, Expr, Stmt, Val        — the shared vocabulary
src/04b_times.nim             # native date/time: types, calendar algorithms, builtin runtime (DateTime, Duration, ...)
src/05_values_json.nim        # value helpers, valToStr, cloning, JSON
src/05b_stats.nim             # numeric loops over seq[int] / seq[float] (module `stats`, section 23)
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
src/24b_lsp_rpc.nim           # language server: JSON-RPC, lifecycle     (roadmap 28)
src/24c_lsp_analysis.nim      # language server: check a document, positions
src/24d_lsp_features.nim      # language server: navigation, completion, signature help
src/24e_format.nim            # formatter: nash --fmt, --fmt-check, LSP (included before 24b)
src/25_cli_main.nim           # command line entry point
interfaces.txt                # proc signatures of every file (regenerate after API changes)
tests/baseline/               # regression snapshots (.golden, recorded from the pre-change binary)
tests/new/                    # feature tests (.expected or `# expect-error:` header)
run_tests.py                  # test runner
tools/patch_engine.py         # shared patch engine (all patch scripts use it)
tools/patch_template.py       # template for a patch script
tools/pack.py                 # packs source files into one pasteable file (with commit hash header)
tools/check_sync.py           # checks lexer keywords vs nashKeywordList, builtins vs BuiltinDocs, duplicate labels
ARCHITECTURE.md               # this file: how Nash is built, plus the document map (sections 1-7, 9-11, 13, 16)
docs/COLLABORATION.md         # rules for assistants (0) and the chat protocol (14)
docs/FEATURE_NOTES.md         # section 8
docs/TESTING.md               # section 12: runner, test index
docs/LIMITATIONS.md           # section 15
docs/DECISIONS.md             # section 17: decision log (append-only)
docs/STATUS.md                # last verified state, completed features, work board
docs/HISTORY.md               # revision history
docs/roadmaps/NN-*.md         # sections 18-25: one file per feature roadmap, with its status board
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
  `tnObject`, `tnEnum`). `tnTuple` is written `tuple[a: int, b: string]`, `tuple[string, int]` or without the keyword `(string, int)` /
  `(a: int, b: string)`; unnamed fields have the name "" and `(T)` is just `T` (`parseTupleFieldList`, 07).
* `Expr` (kind `ek*`) and `Stmt` (kind `sk*`) are `ref object` variants. The typechecker writes results into
  them (`typ`, `vaKind/vaSlot/vaOwnerProc`, `fastOp`, `callUser`, `forSlots`, …).
* `Val` (kind `vk*`): ints/floats/strings/bools plus ref wrappers (`SeqRef`, `TabRef`, `TupRef`, `ObjRef`, …).
  The elements of a `SeqRef` are reached only through the accessors of 05 (`sqLen`, `sqGet`, `sqSet`, `sqEach`, `sqCopyElems`, ...); build a seq value with
  `newSeqVal(items)` (or `newBytesVal(s)` for a `seq[byte]`), never with `SeqRef(data: ...)` (section 10, item 17). A `seq[byte]` may be PACKED (`isPacked`: the bytes
  live in `SeqRef.buf`, `data` is empty); it is a representation, not a type (21.8, D8).
  **Value semantics** are implemented by cloning on assignment/argument passing (`cloneValueSemantics`,
  `cloneFor(expr, val)` in 05/14); reference semantics only through `ref object`/`newRef`.
* Object fields (`ObjRef.fields`) are a `FieldMap` (04): an insertion-ordered list of (name, value) entries with the table-like API
  the code already used (`[]`, `[]=`, `hasKey`, `in`, `del`, `getOrDefault`, `pairs`, `len`) and a linear lookup. It replaced an
  `OrderedTable`, which cost kilobytes per instance. Order = declaration order; case objects add/delete entries when the
  discriminant changes. Create one with `initFieldMap(capacity)`, never with `initOrderedTable`. Entry keys are interned (`internField`, 04): one shared,
  never-freed copy per distinct field name, so an entry holds a pointer instead of its own string; the API still takes/yields `string`,
  `rawPairs`/`findRaw` work on the interned pointers (equality, clone). Every key must come from `internField` (`[]=` does it).
  `borrowField` (13) reads and assigns `obj.field` / `xs[i].field` in place; its contract is the string borrow's (INVARIANT 1-3).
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
| type-name conversion `F(x)` / `T(x)` (D20) | callee rewritten to the builtin conversion name (`int`, `float`, `bool`, sized numbers) when the type name is not an object or symbol |
| template call `t(a)`, `t a`, `x.t(a)`, `t a:` / `t a do:` + block (section 25) | replaced by its expansion: the tokens of the body with the call-site tokens pasted in are re-parsed; an `ekBlock{blkNoScope}` in an expression, an `skGroup` at statement level (`expandTemplate`, `tryExpandTemplateStmt`, 10); the VM never sees a template |

The in-place technique is `e[] = other[]` (whole-object assignment on a `ref` variant). When the new node must
contain the old one, copy it first (`let orig = Expr(); orig[] = e[]`) — otherwise you create a cycle.
Because candidates are tried speculatively (`userProcAccepts`), **argument expressions may be checked several
times**: `checkExpr` must stay idempotent, and rewrites must only happen after a candidate has been *chosen*.

### 6.3 Calls: one funnel

All user-proc calls go through `userProcAccepts(name, args, line[, named])` (10):

1. `collectProcCandidates(name)` — every proc of that name visible in the scope chain
   (`scope.overloads`) plus the procs of the direct imports that pass the import filters (`exportScope`, `importAllows`). A LOCAL proc hides an imported
   one with the same signature; imported procs are de-duplicated by global slot (the same declaration reached twice), not by signature key, so two modules
   exporting one signature tie in `overloadScore` and give `ambiguous call` (19.6, Round 6 notes).
2. generic templates of that name (`tc.genericProcs`) → `inferGenericCall` (type inference + signature).
3. each candidate is tried with `checkProcCallSig` (arity, defaults, argument types, converters); for a call with
   named arguments the arguments are first arranged into that candidate's parameter order (`arrangeNamedArgs`).
4. best match by `overloadScore` (exact > `any`/nil, fewer defaults used; generic loses ties); a tie is an error.
5. purity (`func`) and iterator-only-in-`for` checks; then `lastCandInfo` holds the chosen `SymInfo` and `lastCandArgs` its arguments in parameter order.

Callers then call `bindIdent(callee, lastCandInfo)` (a call with named arguments first takes
`e.callArgs = lastCandArgs` and clears `e.callNamed`). Builtins are tried **after** user procs
(`checkBuiltinCall` in 09), so user procs shadow builtins of the same name when types fit. A call with named arguments that no user
proc accepts is arranged for the builtin (`arrangeBuiltinNamed`, 10; names/defaults from `nashBuiltinParamInfo`, 16) before `checkBuiltinCall` runs.

### 6.4 Declarations

`skProc` check (11): resolves parameter types, builds `fnT`, registers via `declareProcSym` (new overload, or
replaces an identical signature — REPL redefinition), then checks the body with `curRet`, `curIsIter`,
`curIsFunc` set. Generic procs (`procGenericNames`) are only stored as templates. The value of the body must
fit the declared return type: an implicit last expression (or the value leaves of a trailing complete `if` /
exhaustive `case` / `try`, see `tailMismatch` in 10) of any other non-void type is a `TypeError`
("Return type mismatch"); a void last expression is allowed when `result` was assigned earlier. A value in a trailing
`if` / `case` / `try` that cannot be returned (a missing `else`, a branch without a value) is also a `TypeError`
(`checkTailNotDropped`, 10), for procs and lambdas; a trailing `quit` counts as leaving. A converter is
added to `tc.convs` only after its body has been checked (section 10, item 10). `skTypeDecl` handles enum /
object (with `object of Parent`, inherited fields flattened) / aliases; generic types are stored as templates.
Enum members may carry explicit integer values (`tnCat = 3`; later members continue from the previous value, values
must ascend, checked in the parser): `TypeNode.tnEnumValues` -> `NType.enumValues` (empty = ordinal is the index).
`var` / `let` / `const` may declare several names at once (`var a, b: int = 0`, `let x, y = f()`): the parser (07) turns
that into one single-name `skVar` per name (a `skGroup` when there are several), re-parsing the type and the value for
every name, so each name has its own AST and the value is evaluated once per name (as in Nim). `skVar` with
`varNames.len > 1` therefore still means only tuple unpacking `var (a, b) = t`.
`Val.vEnumOrd` always stays the member *index*; only `ord`, `int` and JSON integers use `enumOrdinal` / `enumIndexOfOrdinal` (05).

### 6.5 Modules (summary; design and per-round notes are in section 19)

* Every imported file is checked in its own `ModuleInfo` (08) with its own top-level `TypeScope`. Globals and procs still take their slots from the one
  `tc.nextGlobalSlot`, so the VM has no notion of a module (R9: no `tkModule` / `vkModule`).
* Unqualified lookup (`lookupSym`, `collectProcCandidates`): the local scope chain first, then the DIRECT imports of the module (`activeImports`, filtered through
  `exportScope` / `importAllows`, so `*` visibility, `except`, `from ... import` and `import nil` apply). A local name hides an imported one. A value or type name
  that two imports provide is a TypeError (`checkAmbiguousSym` / `checkAmbiguousType`); procs of one name merge into one overload set.
* Qualified use (`m.x`, `m.x = v`, `m.f(a)`, `m.f[T](a)`, `m.T`, `m.Obj(...)`, `m.Enum.member`) is resolved by the checker and rewritten in place (6.2) to a bound
  `ekIdent` / `ekCall`; qualified type names are rewritten to plain names. A local variable named like a module hides the module name (`lookupModuleAlias`).
* `include` checks the file's statements in the CURRENT scope and module; `export M` records a `ReExport` that `buildModuleExports` merges into `exports`.
  `resolveImportPath` (11, 19.4) is the only place that turns a module name into a file; its normalised path is the key of `tc.modules`, `tc.loadedModules`
  and `tc.loadingStack`. Symbolic links are followed (19.4).
* `when isMainModule:` (section 22) is parsed as an `skGroup` flagged `Stmt.whenMain`; `checkStmtInner` (11) empties it in every module whose `ModuleInfo.isMain` is false
  (only the root module made by `newTypeChecker` is main), so an imported module never checks or runs the body, and `include` follows the includer (it keeps `tc.curModule`).
* Still global (known gap, 15): `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`. A new per-module field of `TypeChecker` / `TypeScope` must be
  mirrored in `TcSnapshot` (21, section 13).

---

## 7. Runtime (12–15)

* `VM`: register file `vm.regs` with frame base `fp` and stack pointer `vm.sp`; `vm.frames`
  (`ActiveFrame`, used for closure capture); `vm.types`; `vm.excStack`; `vm.yieldStack`; `vm.lastTail`.
* `callProc` (12) reserves the callee frame at `vm.sp` first, then evaluates each argument in the caller
  frame straight into it (a nested call inside an argument builds its frame above the reserved one, so no temporary argument list is
  needed), runs the body, writes back `var` parameters. Before building a frame it calls
  `checkStackDepth` (12): Nash recursion uses the native Nim stack, so once the measured stack use exceeds
  `maxNativeStackBytes` (6 MB, assuming an 8 MB main-thread stack) it raises the catchable runtime error
  `ResourceExhaustedError` ("recursion too deep") instead of crashing with SIGSEGV.
* `evalExpr` (14) switches on `Expr.kind`; binary operators use precomputed `FastBinOp` (`fbo*`) chosen by the
  typechecker, falling back to string dispatch (`fboGeneric`). A method-style call `x.f(a)` that stays an `ekDot` call (builtins) keeps its
  receiver-first argument list in `Expr.callUfcsArgs`, built on first execution (the AST is immutable after checking).
* `execStmt` (15) returns an `ExecSig` (`sigNone | sigBreak | sigContinue | sigReturn`, with `label`, value).
  Loops, blocks, `try` propagate non-`sigNone` signals. `for x in <seq>` walks the live seq by index with the length
  fixed at loop start (no copy; items appended by the body are not visited); tables are still iterated over a snapshot of their entries.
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

### 7.3 Mutable iteration (`mitems` / `mpairs` / `mvalues`)

There are no `var` references, so mutable iteration is a copy-back loop: the checker (11) lowers `for x in mitems(xs)` (also
`xs.mitems`, `xs.mitems()`) to `Stmt.forMut` (1 `mitems`, 2 `mpairs`, 3 `mvalues`) + the plain container expression and allocates the
LAST loop variable as mutable. `execMutFor` (15) stores it into the container after every iteration, in a `finally`, so a `break`,
`return`, `continue` or an exception keeps the changes made so far. The container must satisfy `isMutableLVal` (a `var`, a `var`
parameter, a field or element of one). A seq is walked live (length fixed at loop start), a Table over a snapshot of its keys.
A user proc named `mitems`/`mpairs`/`mvalues` takes precedence. Outside a `for` the names are a TypeError (09).

---

## 9. Builtins and docs

A builtin lives in three places: type rule in **09** (`checkBuiltinCall`: `reqCount`, `argT`), runtime in **13**
(`evalBuiltin`: `of "name":`), and a row in **`BuiltinDocs`** (16; its size is inferred, so adding a row needs no
count). Every builtin typed in 09 must have a row — `python3 tools/check_sync.py` verifies this and reports
duplicate `case` labels (a compile error) by name.
The `sig` text is also parsed for named arguments (`nashBuiltinParamInfo`, 16): list parameters as `name: type` or `name: type = default`
with a default that parses as a Nash expression, and keep the order the builtin's typing rule in 09 expects.

**Exported lists for the REPL (single source of truth, do not hard-code copies):** `nashKeywords()`,
`nashWordOperators()`, `nashContextualWords()`, `nashTypeNames()` (06) and `nashBuiltinNames()`,
`nashBuiltinParams(name)` (16; parameter names parsed from the `sig` text). When you add a keyword to the
`case word` of `tokenize`, add it to `nashKeywordList` in the same change (check_sync enforces it).
Shell forms: `$"cmd"` = `sh` (exit code), `$$"cmd"` = `shOut` (stdout), `$$?"cmd"` = `shExec`
(tuple `(output, code)`). `$(expr)` is Nim's string conversion, **not** a shell call.

**walkFiles patterns (03d, 13):** `walkFiles(pattern)` runs `globFiles` (03d), a pure-Nim engine that needs no Nash types (like 03b/03c), instead of Nim's `walkFiles` (OS `glob()`). Steps: `braceExpand` (Bash order; a `{` that is not a valid brace expression is an ordinary character; more than `GlobMaxBrace` = 10000 patterns raises `GlobError`, which 13 turns into `ValueError`) → each expanded pattern is split at `/` into `GlobSeg`s (a literal, `**`, or a compiled `seq[GlobNode]`) → `globWalk` (a literal segment is tested with `fileExists` / `dirExists` without listing a directory; `**` enters real, non-hidden directories only, never a symlinked one) → the files of one pattern are sorted, patterns are concatenated in brace order, duplicates are dropped. A segment is matched with position sets (`globStep` / `globMatchEnds`: a node maps a start position to the set of end positions), which covers `?(..) *(..) +(..) @(..) !(..)` without continuation backtracking; `!(..)` yields every end position that is not a whole match of one alternative. A name that starts with `.` needs a literal `.` as the first node of the segment (`*`, `?`, `[..]`, `**` skip hidden names). Only files and links to files are returned; a pattern that ends with `/` returns nothing; on Windows `\` is turned into `/` (no escape character there; not tested by the maintainer). The signature is unchanged, so 09 and the `BuiltinDocs` sig did not change. `***` (a whole path part, rev 80) is `**` with `GlobSeg.deep` set: `globStarOk(sg, name)` lets it take hidden names, so `./tests/***` lists every file below `./tests` and `globMatchWord` agrees (`.` and `..` are never taken, symlinked directories are still not entered; the part after `***` keeps the leading-dot rule, so `./tests/***/*.gcda` skips a file named `.x.gcda`, `./tests/***/.*` lists the hidden names). A directory that cannot be listed (permission denied, or removed while the walk runs) is skipped without an error: `globList` (rev 82) lists every directory once, catches `OSError` and returns an empty or partial listing, and `globWalk` loops over it with `for (kind, name) in entries` (a plain `for kind, name in aSeq` is `pairs`: index and tuple). Nim's `walkDir` already does not raise with its default `checkDir = false` (checked by hand at rev 81), so the `try` is a safety net. The user-facing guide is in `ManualSource` section 10 (22).

**globMatch / globFilter (03d, 09, 13, 16, 19):** `globMatch(word: string, pattern: string | seq[string]): bool` and `globFilter(words: seq[string], pattern: string | seq[string]): seq[string]` are two builtins (not one overloaded name: the result type would depend on the argument type, and an `if` on a seq should be a plain TypeError). The subject comes first, like `startsWith` / `contains`, so UFCS reads `path.globMatch("**/*.nim")` and `names.globFilter("*.nash")`. Same pipeline as `walkFiles` without the disk: `globCompilePattern` (brace expansion + `globSegs` per alternative; a `seq` pattern = any of its patterns, an empty seq matches nothing) → `globMatchWord` (the word is cut at `/`, `globMatchSegs` matches the segments with `**` = zero or more non-hidden directories, as the last segment at least one non-hidden component). For a word that does not end in `/`, `globMatchWord(p, w)` is true exactly when `walkFiles(p)` lists `w` (checked against the engine on a fixture tree: 5365 pairs, no mismatch). The comparison is textual (`./a.nim` is not `a.nim`), an empty word never matches, a pattern that ends with `/` matches only a word that ends with `/`, `//` collapses, on Windows `\` counts as `/`. `globFilter` keeps the input order and duplicates. `globMatch` with a string pattern goes through `globCompileCached` (a Table of at most 256 compiled patterns, cleared when full) so a loop does not expand and compile the same pattern again; a `seq` pattern is compiled per call, and `globFilter` compiles once per call. Brace expansion above 10000 patterns raises `GlobError`, which 13 turns into `ValueError` ("globMatch: ..." / "globFilter: ..."). 19: `globMatch` is offered after a string, `globFilter` after a `seq[string]`.

**sort / sorted (05, 09, 13, 16, 19):** `sort(s, cmp)` sorts a `var seq[T]` or `var HashSet[T]` in place (a void builtin, receiver must satisfy `isMutableLVal` like `add`), `sorted(xs, cmp)` returns a NEW `seq[T]` (also from a set; `xs` is never changed), UFCS and `xs.sorted` without parentheses work as for every builtin. `cmp` is optional. Without it `sortableType` (09) accepts only int, float, string, bool, enum and tuples whose fields are all sortable, and `cmpVals` (05) orders them (strings by bytes like Nim's `cmp`, enums by member index = declaration order, tuples field by field); any other element type (objects, seqs, tables, JSON) is a TypeError `needs a compare proc` (a `Rune` is a string, so it sorts). With `cmp` the lambda gets its parameter types from `hintLambdaTypes(args[1], @[T, T])`, so `xs.sort((a, b) => b - a)` works; the proc must return `int` (negative, 0, positive). The sort is Nim's stable merge sort (`algorithm.sort`). INVARIANT (13): the container is only written AFTER the sort finished (the copy is sorted, then stored), so a compare proc that raises leaves it unchanged. A set is sorted by clearing it and re-inserting the sorted elements: its insertion order (the only order a Nash set has) becomes the sorted order, later `incl` calls append. NOT done on purpose: Nim's `order = Descending` / `SortOrder` (a new enum would be registered in `newTypeChecker`, 08; use `sorted(xs).reversed` or a compare lambda) and a `cmp` builtin; a user-defined `<` on an object is NOT used by the default order (pass a compare proc). The names are core (not in the 08b registry).

**Unicode (13, `from std/unicode import nil` in `nash.nim`, always called as `unicode.xxx` to avoid clashes with Nash's own names):** strings are
UTF-8 bytes; `len`, indexing, slicing and `find` on a string count BYTES like Nim. There is no char type, so a `Rune` is a **string that holds exactly
one code point**: `Rune` is just another name of `tStr` (`tc.types["Rune"]`, set in 08; no new `TypeKind`/`ValKind`, R9), and `seq[Rune]` is `seq[string]`.
`toRunes(s)` and `runes(s)` (an ordinary eager seq, not an iterator) split a string, so `for r in s.runes`, `xs.find(r)`, `==`, `&`, `join`, `echo` work
unchanged. `runeAt` takes a BYTE index, `runeAtPos` a code point position (`runeSubStr` follows Nim, a negative `pos` counts from the end);
`Rune(code)` builds one; `ord(r)` decodes the code point when the first byte is >= 0x80 (ASCII still gives the byte); `len(r)` is the byte size (Nim's `r.size`).
`isAlpha`/`isUpper`/`isLower`/`isTitle`/`isWhiteSpace`/`isCombining` accept a Rune or a string (all code points must match; an empty string gives false).
`toUpper`/`toLower` are Unicode aware (ASCII-only strings take a fast path), `toUpperAscii`/`toLowerAscii` are not; `reversed` also reverses a string by code points.

**Binary helpers (03e, 09, 13, 16; section 21):** `03e_binary.nim` works on Nim strings used as byte buffers and knows no Nash type (`binToHex`, `binIntToHex`, `binFromHex`, `binBase64Encode/Decode`, `binBswap16/32/64`, `binRotl32/Rotr32`, `binPackInt`, `binUnpackInt`, `binPackFloat`, `binUnpackFloat`); an error is a `BinError` whose `excName` (`ValueError`, `RangeDefect`, `IndexDefect`) 13 turns into the Nash exception (last `except` of `evalBuiltin`). A `seq[byte]` is an ordinary `vkSeq` of `vkInt` 0..255; `bytesToVal` / `valToBytes` / `binWindow` (13) convert, and `unpack*` copies only the window it reads. Arguments of type `seq[byte]` also accept a literal seq of ints (`fromBytes(@[72, 105])`, via `isBytesArg` -> `litToSized`, 09 / 10; `litToSized` is forward-declared in 09). `pack*` raises `RangeDefect` for a value outside the field (8-byte fields take any int as a bit pattern), never truncates silently; `unpack*` returns `int` (`float` for F32 / F64) and an `unpackU64*` value above 2^63-1 is negative. `toHex` is lower case; for an int and `len = 0` it gives the shortest even number of digits of the 64-bit pattern (Nim's `toHex(x)` is full width and upper case). `add(xs, ys)` with `ys: seq[T]` appends the items (Nim's `add(seq, openArray)`), `rows.add(ys)` on a `seq[seq[T]]` still pushes one element: 13 tells them apart with `args[i].typ` (`addAppends`).

**FileStream and whole-file bytes (03e, 08, 09, 10, 13, 16; section 21 round 3):** `FileStream` is a builtin ref object type (`tFileStream`, a `tkObject` with `isRef = true`, no new `TypeKind` / `ValKind`, R9) with the fields `id`, `path`, `mode`, `closed`; `isFileStreamType` (08) compares by name (`objName == "FileStream"`), so a copied `NType` still matches. The value carries only the `id`; the open `File` lives in the handle table of `03e` (`var binStreams`, element type `BinStream`: the Nim name is not `FileStream` because `nash.nim` imports `std/streams`, which exports that name). Ids are never reused (slot 0 is never valid, a closed slot becomes `nil`), so a stale or forged id fails with an IOError instead of reaching another file; the object is shared, so every alias sees `closed`. `fileStreamToVal` / `isFileStreamVal` (13) build and recognise the value. Modes: `r`/`rb`, `w`/`wb`, `a`/`ab`, `r+`/`rb+` (file must exist), `w+`/`wb+`; an unknown mode is a ValueError raised before the file is opened, a failed open is an IOError. A read/write stream (`r+`, `w+`) switches direction with a `setFilePos` (`binStreamSwitch`), as C stdio requires. `readStreamBytes` / `readStreamStr` return up to `count` bytes (fewer near the end, empty at the end, no error); `readStreamLine` returns a line without its line ending and raises IOError at the end of the file; `setPosition` / `seek` accept a position past the end and raise IndexDefect for a negative one; `readBytes(path, offset = 0, count = -1)` raises IndexDefect for an offset past the end and returns what is there for a count past the end. The stream builtins (`flush`, `atEnd`, `seek`, ...) are claimed only when the first argument is a `FileStream` (09 and 13 return "not a builtin" otherwise, like the `Process` branch), so user procs with those names keep working; `close` is the same `of "close"` branch as for `Process`. `writeBytes` / `appendBytes` use Nim's `writeFile` / `open(fmAppend)` (IOError on failure). All 16 builtins are impure (`impureBuiltins`, 10): calling one in a `func` is an error.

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
8. Instances of generic procs are defined as global procs with the **same name** as the template; implicit overload
   resolution relies on `sigKey` to avoid duplicates, while explicit `f[T](x)` skips non-generic / prior-instance
   candidates and `instantiateGenericProc` caches instances in `tmpl.procInst` by `genericInstKey` (parameter `sigKey` + return type + type arguments).
9. Loop-destructuring creates hidden variables named `_for_tN`; instantiated generic types appear in
   `tc.types` as `Name[args]`; exception types (`Exception`, `ValueError`, …) are registered in `tc.types`
   on the first `checkStmt`. Tools that list symbols/types (completion, `:whos`, `:types`) should hide or
   present these deliberately.
10. A converter must be registered in `tc.convs` only AFTER its own body was checked. Registering it earlier lets
   `coerceTo` wrap the body into a call of the converter itself (infinite recursion at run time).
11. A set literal is an `ekTableLit` whose `tabPairs[i].v` is nil: code that walks `tabPairs` must handle nil values.
   `initHashSet[T]()` keeps its `ekIndex` callee so that a re-check still sees the type argument; the VM (14)
   recognises it by shape. Do not normalise it into a plain identifier call.
12. A call with named arguments is rewritten only after a candidate was chosen (the arranged list is built per
   candidate and published in `lastCandArgs`). After type checking `callNamed` is empty for proc calls; the
   VM never sees named arguments except for object construction.
13. A finished call releases its register frame (`releaseFrame`, 12): `callProc`, `callProcVals` and `runIterator` clear the
   managed slots of their frame when they end (also on exceptions). Any new way to run a body in a fresh frame must do the same,
   otherwise the values of the finished call stay reachable from `vm.regs` and the memory is never freed.
14. An untyped lambda can only be checked after `hintLambda` gave it its parameter types. A new place that checks an expression against
   a known proc type (a new kind of call, an initialiser, a field) must call `hintLambda(e, expectedType)` before `checkExpr(e)`.
15. `Token.spBefore` is filled in by the loop head of `tokenize` (06) for the first token of the previous iteration; a token
   built by hand (e.g. `Token(kind: tokEof, ...)`) simply has it false. Do not use it for anything but command-call detection.
16. A statement-list expression (`ekBlock` with `blkNoScope`) declares into the enclosing scope and is checked once (`checkExpr` returns the stored
   type on a second visit); keep both when touching the `ekBlock` branch of `checkExpr` (10). `resolveParenBlocks` (06) must leave the tokens of
   every `(` that does not hold statements exactly as they were.
17. `SeqRef.data`, `.buf` and `.isPacked` are touched only by the accessor blocks of 05 (21.8, rounds C1 and C2). New runtime code that reads `.data` of a seq directly
   reads nothing from a packed `seq[byte]`. Use `sqEach` (loops), `sqGet` / `sqLen`, `sqBytes` (windows) and `sqCopyElems` (a fresh `seq[Val]`); `sqElems` (no copy) converts a
   packed seq to the ordinary mode in place, so use it only where the seq cannot be a `seq[byte]` (a `seq[string]` argument). A new producer that knows the static type
   `seq[byte]` may call `newBytesVal`; one that does not simply builds an ordinary seq (correct, only slower, I3). Every element written into a packed seq is checked to be
   0..255 (`sqSet`, `sqAdd`, `sqInsert`, `sqAppend`); anything else converts the seq to the ordinary mode.
---

## 11. Recipes

**Add a builtin function:** (1) typing branch in 09 (`of "name":`), (2) runtime branch in 13, (3) row in
`BuiltinDocs` (16, the `sig` text must start with `name(` and list the parameter names), (3b) add the name to `NashBuiltinFuncs` (and a new type name to
`NashBuiltinTypes`) in 16 — the highlighter and the completion (17/19) still use those hand-written lists
until the open task 'use the exported lists' is done; a builtin missing there works but is not highlighted or
completed in the REPL, (4) a test in
`tests/new`, (5) run `python3 tools/check_sync.py`, (6) update `interfaces.txt` if a proc was added.

**Add syntax:** lexer token or contextual `lexeme` check (06) → parser (07) → AST field (04) → typechecker
(10/11) → VM (14/15) → highlighter/completion keyword lists (17/19) → tests → this document.
Prefer lowering to existing nodes during type checking.

**Add a runtime error type:** pass the type name as the third argument of `rfail`
(`rfail("msg", line, "KeyError")`); the name must exist in `builtinExcDefs` (10).

**Add a compile error:** `cfail("TypeError", msg, line, tc.curFile)`; add an `# expect-error:` test whose
text appears in the message.

**Keep the language server in step (new syntax or builtin):** (1) index hooks (`semIndex`, 08 / 10 / 11) so that a new
name is found, (2) `python3 tools/gen_editor_keywords.py` for a new keyword, (3) the formatter (24e) and a pair in
`tests/fmt/`, (4) a scenario in `tests/lsp/`, (5) manual section 14 if users see a difference.

---

## 13. REPL side

Files 17–25 were written independently of the language features added later and have been reviewed
less than the core (they are maintained like the rest of the code, R3). Contracts between the REPL and the core:

* Core calls the REPL depends on: `tokenize`, `TypeChecker`, `VM`, `tc.checkStmt`, `vm.syncWithTypeChecker`,
  `vm.execTop`/`execStmt`, `valToStr`, `reportError`, `BuiltinDocs`, `highlightNashLine(line, tc)`,
  `getCompletions(line, cursor, tc)`.
* **`TcSnapshot` (21) copies an explicit list of `TypeChecker` fields** (`snapshot` / `restore`), including
  `curIsIter`, `curIsFunc`, `iterCallOk`, `iterCallSeen`, `convs`, `genericTypes`, `genericProcs`, `pendingInst`,
  `stmtDepth`, `explicitName`, `explicitTypeArgs`, and the `syms` / `overloads` tables of the global
  `TypeScope` (copied separately because scopes are `ref` objects mutated in place). Each line carries a
  `CONTRACT(TcSnapshot->TypeChecker)` or `CONTRACT(TcSnapshot->TypeScope)` comment (grep for it). The old bug
  (`curIsFunc` / `curIsIter` staying set after an error in a `func`/iterator body) is fixed, and a failed
  declaration rolls back its overload (checked in the REPL with `proc f(x: string): string = 5`). Rule: whenever
  `TypeChecker` or `TypeScope` gets a field, extend `TcSnapshot`/`snapshot`/`restore` in the same change. The
  list is still explicit, so this is where drift can recur; a whole-object copy (`let saved = tc[]` …
  `tc[] = saved`) plus copying the global scope's two tables was considered but not adopted.
* Keyword/builtin lists: 17 and 19 still keep their own copies. Replace them with the exported lists
  (`nashKeywords()`, `nashWordOperators()`, `nashContextualWords()`, `nashTypeNames()`, `nashBuiltinNames()`,
  `nashBuiltinParams(name)` — section 9). The old copies lack: `iterator`, `yield`, `func`, `converter`,
  `xor`, `shl`, `shr`, `ashr`, the `of` operator, custom operators and backtick names.
* Completion for exception/generic types should skip hidden names (`_for_tN`) and probably mangled
  instances (`Box[int]`).
* Done: Tab shows the candidate list (menu rows are fitted to the terminal width/height, see the NOTE in 20).
* Done: Long input lines and ghost hints in `renderEditorLine` (20) and `redrawBlockEditor` (23): ghost hints are clipped to the remaining columns on the cursor's current physical row (`clipToDisplayCols`, 18) so a ghost hint never triggers a terminal soft-wrap; typed text that exceeds `terminalSize()` soft-wraps naturally and both editors track physical wrapped rows and `(row, col)` cursor coordinates (`wrappedCursorPos`, 18, including VT100 `xenl` right-margin wrap resolution).
* Done: `!cmd` / `!?cmd` completion at the start of a line (`completeShellEscape`, 19): command names (first word, after `| ; & (` and after
  `sudo`/`env`/`xargs`/...) from `bash -c 'compgen -c -- <prefix>'`, `$VAR` from `compgen -v`, file names natively (`completeFilePath`, escaped
  for the shell). The ghost hint never starts bash (`shellCompletionAllowed`, 19/20). Not done: per-command programmable completion
  (git subcommands, `--options`), and `!` inside an expression (`var x = !ls<Tab>`). It cannot be covered by `run_tests.py`; check by hand:
  `!gi<Tab>`, `!ls ~/<Tab>`, `!echo $HO<Tab>`, `!ls | gre<Tab>`, `!cat my\ f<Tab>`.
* Done (mod-9): module support in the REPL. `alias.<Tab>` offers `moduleMemberNames` (19: exports, types, generic types and procs, without `_for_tN` and the built-in Month/WeekDay constants); a local variable of the same name wins (`lookupModuleAlias`). `import` / `include` / `from` / `export <Tab>` call `completeModuleName` (19), which lists `.nash` / `.nsh` files (no extension) and directories (`/`) of the `importSearchDirs` (11) directories; it only applies to the module position of the line (not after `as`, `except`, `import`). The identifier completion also offers the aliases and the unqualified names the current module imports (`importAllows`), the highlighter underlines aliases. `?alias` prints file, import filters and the grouped exports, `?alias.member` the member (procedure signatures, variable value from `vm.globals`, type, generic type/proc). `:modules` lists `tc.modules` except the REPL's own module (aliases, export count, notes `strict (*)`, `qualified only`, `from:`, `except:`, `re-exports`, `indirect` = loaded by another module only). `:complete <line>` prints `getCompletions` for a line (cursor at the end; wrap the line in double quotes to keep trailing spaces). `TcSnapshot` restores `curModule.reexports`; `:load` restores the snapshot after a `NashCompileError` (the checker is ahead of the VM when parsing/checking fails half-way). `ManualSource` (22) was brought up to date in mod-10: manual section 9 describes the module system, section 12 `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules` and `:complete`, section 13 the module limits.
* Done (bin-4): REPL and manual for the binary work. `FileStreamMethods` (19) are offered after a `FileStream` receiver (together with its four fields); a `string` offers `BinStrMethods` (`toBytes toHex fromHex base64Encode base64Decode base64DecodeStr`) and the 16 `unpack*` (`BinUnpackMethods`), a `seq[byte]` (`isByteType`: `intBits == 8 and isUnsigned`) offers `BinSeqMethods` (`fromBytes toHex base64Encode`) and the 16 `unpack*`; `extraMethodsForType` already finds most of them for a `seq[byte]` through `BuiltinDocs`, but skips strings, so the lists make the string case work. The highlighter (17) colours `0xFF'u8` / `0b1010u16` / `1.5'f32` as one number (`hlNumSuffixLen`, no automatic test: check by hand that `0xFF'u8` is one yellow token and that `x = 'a'` still colours the string); `:types` (24) hides the built-in sized types and `FileStream`; `ManualSource` (22) sections 1, 3, 4, 7, 13; `tools/check_sync.py` check 8 keeps `FileStreamMethods` in step with the `FileStream` rows of `BuiltinDocs`. n420 (REPL transcript) checks the completion through `:complete`.
* Done (mod-import4): native stdlib modules in the REPL: `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name` and `:modules` treat `times` / `json` / `html` like a file module (names from the 08b registry, `:modules` note `native`, path `(built in)`); under `--strict-std` the identifier completion offers a native name only when its module is imported; `ManualSource` sections 9, 12 and 13 describe it. Details and the by-hand check of the strict completion: 20.2 item 11.
* Done: the `:full_help` manual (22) is the markup text `ManualSource` rendered by `renderManual`; the builtin reference and the reserved
  words are generated from `BuiltinDocs` / `nashKeywords()`. RULE: a change that adds or alters syntax, a REPL command or a key binding
  updates `ManualSource` in the same patch. Keep its lines within 78 columns (the pager counts lines, not wrapped rows). `python3 tools/check_sync.py` enforces
  this since mod-10 (check 6): lines <= 78 columns (TRIPLEQ expanded), headings `## N. TITLE` numbered 1..N, one `@@KEYWORDS@@` and one `@@BUILTINS@@` line, closed code fences.
  Pager search (rev 70, `displayWithPager`, 22): `/text` Enter searches forward, `?text` backward, `n` / `N` repeat in the same / the opposite
  direction (wraps around), Esc clears the highlight (a second Esc leaves), smartcase. The search runs on the ANSI-stripped text (`pgStripAnsi`),
  the hits are mapped back onto the coloured line (`pgHighlight`); search units are lines. A new key binding goes into `ManualSource` (sections 1, 12).
* Done (rev 71): `?name` / `?alias.name` of a user proc print `proc name(a: int, b: string = "x"): int` (parameter names, `var`, defaults as written, no `: void`) for every overload (`printUserProcOverloads`, `sigKey` removes duplicates) followed by `Docstring:` (21); `?genericName` lists the templates (`genericProcSigStr`); `:procs` uses the same signature and the first doc line (24). Test: n352 (`tools/run_repl_tests.py --only n352`): defaults, `var` parameter, multi-line doc (continuation lines are indented under the first), no doc, overloads, generic template, `:procs`.
* Done (rev 150, section 25 round T6): templates in the REPL. The highlighter (17) colours a visible template name like a proc (`isTemplateName`, `visibleTemplates` of 10), `untyped` / `typed` like types, and `{. ... .}` as one pragma token (the lexer rule of 06). Tab (19): `visibleTemplateNames` (the registry, `curModule.ownTemplates` and `.templates`, kept when `visibleTemplates` agrees) joins the identifier pool, `template <Tab>` offers the same names, `{.<Tab>` offers `NashPragmaNames`, and `moduleMemberNames` includes `ModuleInfo.templates` (so `alias.<Tab>`, `from M import <Tab>`, the export count of `?alias` and `:modules` count them). `?name` prints `Template:` + one `Signature:` per overload (`templateSigStr`: parameters, defaults, result type, pragmas; `printTemplates`) + `Docstring:`; `?alias` has a `templates` line; `?alias.name` a `Template:` block from `m.templates`; `:procs` (24) lists the templates after the procs. A template is registered in `TcSnapshot` tables, so a failed input rolls it back (n599). The body is never printed. Tests n595-n599 in `tests/repl/` (`tools/run_repl_tests.py`). Not covered: UFCS completion of a template after a receiver (`x.<Tab>`), `?` of a template found only through `x.name`.
* Done (rev 153, section 25 round T7): generic templates in the REPL. `?name` and `:procs` print `template f[T](xs: seq[T], ...)` (`templateSigStr`, 21: the names are `Stmt.procTmplGenerics`). Nothing else in the REPL changed: Tab, the highlighter and `?alias` work on names.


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
