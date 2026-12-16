# Nash — Architecture

**Revision 120** (2026-12-16). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.

> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
> (Gemini or others only if the maintainer brings them back).
> Work happens in **chat conversations**: the assistants cannot run code, see the repository, or run git;
> the maintainer applies changes, builds, tests and merges. **Read `docs/COLLABORATION.md` (sections 0 and 14) before proposing code.**
> Keep the documents up to date (rule R8).

## Document map

Until rev 116 this was one 373 KB file. It is now split by purpose. **Section numbers did not change**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up here.

| Section | Title | File |
|---|---|---|
| 0 | Rules for AI assistants (read first) | | 1 | What Nash is | `ARCHITECTURE.md` |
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
| 15 | Known limitations / roadmap | `docs/LIMITATIONS.md` |
| 16 | Glossary of key identifiers | `ARCHITECTURE.md` |
| 17 | Decision log (append-only; newest last) | `docs/DECISIONS.md` |
| 18 | HTML parser + jQuery-like queries (`HtmlNode`) — roadmap and status | `docs/roadmaps/18-html.md` |
| 19 | Nim-grade module, import, export & namespace system — roadmap and status | `docs/roadmaps/19-modules.md` |
| 20 | Native standard-library modules (`import times`, `json`, `html`) — roadmap and status | `docs/roadmaps/20-native-stdlib.md` |
| 21 | `byte`/`uint8`, Sized Numerics, Binary Packing & `FileStream` I/O — roadmap and status | `docs/roadmaps/21-binary.md` |
| 22 | Unnamed `break` leaves loops only, and `when isMainModule:` — roadmap and status | `docs/roadmaps/22-break-when.md` |
| 23 | Native `math`, `random`, `stats` modules, float formatting, packed `seq[float]` — roadmap and status | `docs/roadmaps/23-math-random-stats.md` |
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
src/04_types_ast.nim          # NType, TypeNode, Expr, Stmt, Val        — the shared vocabulary
src/04b_times.nim             # native date/time: types, calendar algorithms, builtin runtime (DateTime, Duration, ...)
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
ARCHITECTURE.md               # this file: how Nash is built, plus the document map (sections 1-7, 9-11, 13, 16)
docs/COLLABORATION.md         # rules for assistants (0) and the chat protocol (14)
docs/FEATURE_NOTES.md         # section 8
docs/TESTING.md               # section 12: runner, test index
docs/LIMITATIONS.md           # section 15
docs/DECISIONS.md             # section 17: decision log (append-only)
docs/STATUS.md                # last verified state, completed features, work board
docs/HISTORY.md               # revision history
docs/roadmaps/NN-*.md         # sections 18-22: one file per feature roadmap, with its status board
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
("Return type mismatch"); a void last expression is allowed when `result` was assigned earlier. A converter is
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

## 8. Feature notes

* **Lexer tricks (06):** `iterator`, `func`, `converter` are lexed as `tokProc`; `yield` as `tokReturn`; the
  parser tells them apart by `lexeme`. `xor shl shr ashr` are `tokOp` words. Backticks make identifiers
  (`` `+` ``, `` `[]=` ``). Operator characters are lexed as maximal runs only when the run is a *custom*
  operator (`isCustomOpRun`); `*-`, `=-`, `==&`, `=@`, `=$` keep the old splitting so `a*-1`, `x=-1`,
  `x=@[..]` and `y=$"cmd"` still work. `!cmd` at statement level is a shell escape. `'...'` is a string like `"..."` (same escapes, `readEscapedStr(.., q)`), also `&'..'`, `r'..'`,
  `re'..'`; there is no char type, so `'a'` is the string "a" and `'''` is no longer a char literal. `$'..'` is NOT a shell string. A name DIRECTLY followed by a quote (no whitespace) is Nim's generalized raw string call (rev 73): `f"x"` / `f'x'` is lexed as the tokens `f ( "x" )` with the argument read by `readRawStr` (no escapes, a doubled quote is one quote), like `re"..."`; `f"""x"""` is a triple-quoted raw string (rev 75, `readGenRawStr`, 06: a newline right after the opening quotes is dropped, the last three quotes of a run close it, so `f""""x""""` holds `"x"`); a plain `r"""..."""` is NOT changed (still `readRawStr`); the highlighter (17) treats the whole `name"..."` as one token; `f "x"` (with a space) stays a command call with an ordinary string. `;` outside brackets
  is lexed exactly like a line break (`echo 1; echo 2`), so after an inline body (`if c: a; b`) `b` belongs
  to the enclosing block, unlike Nim; `;` inside `[]`/`{}` is still a lexer error (inside `()` it separates the statements of a statement-list expression, below). A one-line proc body
  (`proc f() = echo 1`) is parsed with `parseStmt`, so it may be any single statement.
* **Operator precedence (07):** `customOpPrec` decides by first character: `$ ^`=8, `* / %`=7, `+ - ~ |`=6,
  `&`=5, `= < >`=3, `@ ?`=1; operators ending in `=` are assignment-like (1). Nash's own levels: `or xor`=1,
  `and`=2, comparison/`in`/`of`=3, `..`=4, `&`=5, `+ -`=6, `* / div mod shl shr ashr`=7.
* **Integers:** only 64-bit `int`; `shl`/`shr` logical, `ashr` arithmetic, counts ≥ 64 saturate.
* **Int literal → float:** as in Nim, an int LITERAL converts where a float is expected (`100 / 2 / 2`, `x * 2`, `3 < 3.5`, `t += 1`, also `-3`).
  `intLitToFloat` (10) rewrites the literal node into a float literal in place; `checkExpr` does it for `+ - * / < <= > >= == !=` AFTER `tryUserBinary`
  (user operators still see the written types) and `checkStmt` (11) for `+= -= *=`. A non-literal int never converts for the other operators (`f + n` is a TypeError). `/` is the exception: any mix of int and float is accepted
  and gives a float (`fboDivFloat` converts int operands at run time); two ints give float division, as before.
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
* **Sets:** `HashSet[T]`, `OrderedSet[T]` and `set[T]` are ONE type: a `tkTable` with `NType.tabIsSet` (the value
  type is `tBool`, unused) at run time a `TabRef` with `isSet`. Elements are the table keys, so everything that
  works on tables (`len`, `in`, `for x in s`, `clear`, `del`, copy on assignment) works on sets; `s[k]` and
  `for k, v in s` are rejected. Element types: int, string, bool, enum, float, tuple (`hash(Val)` covers tuples).
  A set literal is an `ekTableLit` whose `tabPairs[i].v` is nil (`{1, 2}`; `{}` is still an empty Table);
  `initHashSet[T]()` keeps its `ekIndex` callee and is recognised by shape in 10 and 14. The operators
  `+ - * < <= > >=` on two sets are lowered by the type checker to calls of `union`, `difference`,
  `intersection`, `isStrictSubset`, `isSubset` (swapped for `>`/`>=`); `==`, `in` need no change. Builtins live in 09/13
  (`incl excl containsOrIncl missingOrExcl card toHashSet toOrderedSet union intersection difference
  symmetricDifference disjoint isSubset isStrictSubset`); `symmetricDifference` has no operator (`-+-` is not lexed
  as one token). `toSeq(s)` (and `items(s)`) return a COPY as a seq: a snapshot, not a view; sets are changed only through
  `incl`/`excl`/`add`/`del`/`pop`/`clear`. `add` = `incl`, `pop` removes the newest element, `map`/`filter`
  return a NEW set, `any`/`all`/`foldl` work on sets (helpers `isSeqLike`/`elemOf` in 08, `elemsOf` in 05).
  Known looseness of sets: see 15.
* **Named arguments:** object construction (`Point(x: 1)`) and proc calls (`f(a, key = value)`, also `x.f(key = v)`, generic procs,
  lambdas with named parameters). The parser puts `name = value` (and `name: value`) into `Expr.callNamed`; the type
  checker (10, `arrangeNamedArgs` + `userProcAccepts`) arranges the arguments per overload candidate into parameter
  order (skipped parameters get the callee's default expression), publishes them in `lastCandArgs` and clears
  `callNamed`, so the VM only ever sees positional calls (it still reads `callNamed` for object construction).
  Builtins: `split(s, sep = ",")`, `xs.add(item = 3)`, `for i in countup(1, 9, step = 2)`. The parameter names and the default texts are
  read from the `sig` text of the builtin's `BuiltinDocs` row (`nashBuiltinParamInfo`, 16; the default text is parsed as a Nash
  expression); `arrangeBuiltinNamed` (10) arranges them like `arrangeNamedArgs`, so 09/13 still see positional calls. Excluded:
  `newException`, `getCurrentException*`, `fromJson`, `initHashSet`/`initOrderedSet`, `mitems`/`mpairs`/`mvalues` (`builtinNoNamed`, 10).
  The parser accepts both `name = value` and `name: value` in every call.
* **Command-call syntax:** `foo a, b` is parsed as `foo(a, b)`; the callee may be a dotted name (`xs.add 5`) and `name = value`
  arguments are accepted (`say "x", level = 2`). It is recognised only (1) at the start of a statement (also an inline body such as
  `if c: foo a`), (2) as the right-hand side of `=`, `var`/`let`, `return`/`yield` and `discard` and (3) as the condition of `if` / `elif` /
  `while` and of the inline `if` expression (`if word.endsWith ".py": a else: b`; `parseExprOrCommand`, 07); (4) (rev 73, as in Nim)
  as the RIGHT operand of a binary operator or the operand of a prefix operator (`2 == plusOne 1`, `echo 1 + plusOne 1`, `not w.endsWith "x"`) and as the
  iterable of `for` (`for m in mirror "ab":`) and as an argument of `echo` (rev 75: `echo plusOne 1`, `echo w.startsWith "a"`; `parseEchoArg`, 07); there the first argument may not start with `[` (so `5 + xs [1]` still indexes) and the arguments run to the
  end of the expression (`1 + foo 2 + 3` is `1 + foo(2 + 3)`); the left operand never becomes a command call (`foo a == b` is `foo(a == b)`); there is no trailing-block form (`foo x:`). `isCommandCallStart`
  needs a dotted name, WHITESPACE (`Token.spBefore`, set by the lexer: whitespace or a line break directly before the token), then a
  token of the same line that can only start an argument: identifier, int/float/string/bool/nil literal, `not`, `@`, `[`, `{`, `$x`
  or a shell literal, or `(` when the matching `)` is followed by `=>` (`xs.filter (x) => x > 4`). Unchanged on purpose: `foo (x)` is an ordinary call already, and `foo -x` / `foo +x` stay binary operators
  (write `foo(-x)`; `add xs, -1` is fine, only the FIRST argument is affected). The argument list ends at the end of the line (no
  continuation after a trailing comma). The node is the same `ekCall` as `foo(a, b)`, so nothing after the parser knows the difference.
  A callee that is not a plain dotted name (`"a.bak".endsWith ".bak"`, `walkDirRec(d).filter (e) => ...`, `xs[0].add 5`) is recognised after the fact:
  `parseExprOrCommand` parses an ordinary expression and, when the result is an `ekDot` and the next token passes `startsCommandArg`, turns it into the
  call (`parseCommandArgs`). For that, the postfix loop of `parsePrimary` does not take a `(` as call arguments when whitespace precedes it and its
  matching `)` is followed by `=>` (`parenIsLambdaHead`).
* **Untyped lambdas:** `(x) => x * 2`, `x => x * 2`, `(a, b) => a + b`, mixed `(acc: int, x) => ...`. The parser leaves
  `ParamDecl.typ` nil for an untyped parameter (`parseParamList(allowUntyped = true)`, arrow lambdas only; `proc(x) = ...` still needs
  types). The type checker never infers parameter types from the body: `hintLambda` / `hintLambdaTypes` (08) store the expected
  parameter types in `Expr.lamHint` BEFORE the lambda is checked, and the `ekLambda` branch of `checkExpr` (10) reads them (error
  "Cannot infer the type of lambda parameter" without a hint). Hint sources: `checkProcCallSig` (every user-proc call, overloads and
  named arguments included), `inferGenericCall` (untyped lambdas are checked AFTER the other arguments bound the type parameters;
  the lambda's type then binds the rest, e.g. `R` of `proc(a: T): R`), builtins `map filter any all foldl` (09), a declared `var`/`let`
  type, an assignment target, `return` and the last expression of a proc body (11). Not hinted (annotate the parameters there): seq/table
  literals, object-construction fields, `case`/`if` branches, lambdas nested as the body of another lambda.
* **Statement-list expressions:** `( stmt; stmt; value )` and the same over several lines (`var a = (` / `var b = 1` / `b + 2` / `)`). The value is the
  last expression and, as in Nim, the parentheses open NO scope: `b` stays visible after the declaration of `a`. Line breaks inside `(` are
  normally dropped, so `tokenize` emits them there as "soft" `tokNewline` tokens (lexeme `s<column of the next line>`, or `s;` for a `;`) and
  `resolveParenBlocks` (06) keeps them, turned into real `tokNewline`/`tokIndent`/`tokDedent` from the columns (an `if` with an indented body
  works inside), only in a `(` that holds statements, and deletes them everywhere else. A `(` holds statements when its first token is one of
  `var let const discard echo while for return break continue raise defer import type`, or when a `;` or a line break between the end of one
  expression and the start of the next stands at its top level; every other `(` (calls, tuples, parameter lists, lambdas) keeps the old token
  stream. The `(` of a statement list gets the lexeme `(;`; `parsePrimary` (07) builds an `ekBlock` with `blkNoScope = true` from `parseStmt`
  calls (`defer` is rejected). The checker (10) skips the scope push and checks it only once; the VM (14) runs it like any block expression.
  Not supported: `;` between parameters (`proc f(a: int; b: int)`), a statement list as the argument list of a call, a tab-indented one
  (columns count spaces), typing a multi-line one in the REPL (21/23 were not checked).
* **Date and time (`04b_times.nim`):** no new `TypeKind`/`ValKind` (R9). `DateTime`, `Duration`, `TimeInterval`, `Timezone` are `tkObject` types with a FIXED field
  layout (the code reads fields by index: DateTime = year, month, monthday, hour, minute, second, nanosecond, weekday, yearday, isDst, utcOffset, zone), `Month`/`WeekDay` are `tkEnum`
  types; all are registered in `newTypeChecker` (08), the enum members as global enum constants. The builtins (`now`, `initDateTime`, `format`, `parse`, ...) are typed in 09 from the
  `tmSigOf` table (type codes in 04b) and run in 13 through `evalTimeBuiltin`; types are compared by pointer identity, so a user type named `DateTime` does not confuse them. The
  operators `+ - * < <= == > >= !=` are lowered in 10 to the internal builtins `timeAdd/timeSub/timeMul/timeNeg/timeLt/timeLe/timeEq` (like the set operators; `>`/`>=` swap, `!=` is `not timeEq`;
  user overloads still win). `valToStr` (05) prints them (ISO 8601; Month/WeekDay print their full name) through `timeObjToStr`/`timeEnumToStr`. Calendar math is our own (proleptic
  Gregorian, any int year, Hinnant's algorithm); Nim's `std/times` supplies only the clock and the UTC offset/DST of the machine's local zone at an instant. A DateTime denotes an instant
  and keeps its zone (UTC, local, or a fixed offset); `dt + Duration` is exact time, `dt + TimeInterval` moves the calendar (months clamp, days keep the wall clock). Deviations from Nim:
  `ord(mMar)` is 2 (use `monthNumber`), `fromUnix` returns a DateTime, `Duration`/`TimeInterval` fields are visible, no named zones, assigning a DateTime field does not refresh the derived fields.
  The algorithms were checked against Python's `datetime` (every day of 0001-9999, ISO weeks, zones, month arithmetic, format round trips); the Nim code itself has not been compiled by its author (R1).
* **Modules (04, 06, 07, 08, 10, 11, 15; design and rounds in 19):** `from`, `include` and `export` are lexed as `tokImport` (the lexeme tells them apart, like
  `func`/`iterator` with `tokProc`) and are listed in `nashKeywordList`. All six forms are ONE statement kind, `skImport`: `ImportItem.kind` is 0 `import M`,
  1 `import M except ...`, 2 `from M import a, b`, 3 `from M import nil`, 4 `include`, 5 `export` (`impRawPaths` stays parallel to `impItems`); the VM executes a
  plain import once and an `include` in place at every execution. `*` after a name is parsed into `varExported` / `procExported` / `tdExported` /
  `tnCommonExported` / `fieldsExported`; export is opt-in per module (one `*` makes the whole module strict, a module without `*` exports everything), so the
  helper modules written before `*` existed keep working. Qualified types are `TypeNode.tnModule`. Behaviour changes to remember when you read an old script:
  before mod-1 all imported names were merged into one scope and the later definition silently won; now an unqualified value or type that two imports provide
  is a TypeError (qualify it, or use `except` / `from ... import`), procs of one name merge into one overload set, and the `lib/` directory next to the
  importing file is searched before the working directory.
* **Doc strings of procs (rev 71, 07 `tokProc` branch).** `proc f(x: int): int =` followed on the next lines by a plain string literal (`"..."`, `'...'`, a triple-quoted string, `r"..."`; NOT `fmt"..."` / `&"..."`, which are `tokFmtStr`, so a `{` inside a plain string means nothing) that is the whole first statement of the block body. It is the doc when more statements follow, or when the proc returns void; with more statements it is removed from `procBody` (nothing runs at call time), as the only statement of a void proc it stays as a no-op (an empty body is never produced). It is NOT a doc when it is the only statement of a value-returning proc (`proc f(): string =` + `"hello"`: the result), or when the body is on the `=` line (`proc f() = "x"`). The text goes through `cleanDocString` (04, like Python's `inspect.cleandoc`: the common indentation of lines 2.. is removed, blank edge lines dropped) into `Stmt.procDoc` and, at declaration, `NType.procDoc` (11). Generic procs keep it on the template `Stmt` (printed from `tc.genericProcs`). `procDoc` and `defaultSrc` are display only: `sameType` / `sigKey` / `$` of a proc type do not look at them (error messages keep the form `proc(string, int): string`). Not done: docs of types, fields, modules and local procs (a local proc has a doc but cannot be reached by `?`).
* **`break` and `block` (rev 114, section 22 round 1).** An unlabelled `break` leaves the innermost loop (`while`, `for`, a loop over an inline iterator, a `mitems` loop) and nothing else: it passes through `block`, `if`, `case`, `try`. To leave a block, name it and write `break <name>`; the name may be used from inside loops nested in the block. A `block` without a name only scopes. An unlabelled `break` that has a block but no loop around it is a TypeError (the message says that a `break` without a label only leaves a loop and that a `block` must be named), as in Nimony; Nim 2.4 leaves the block instead. `continue` always targets the innermost loop. A proc, iterator or lambda body does not inherit the loops and blocks around its declaration. In a block expression only `break <own name>` works and yields the type's default value (n457b).
* **`when isMainModule:` (rev 115, section 22 round 2).** The statement that starts with the tokens `when` `isMainModule` `:` (a block, or one statement after the colon, in any statement position: top level, a block, a proc body, an `if` branch) runs its body only in the program that was started: a script file, `-e` / `-c` code, stdin, `-i script`, every REPL line and the file that `:load` runs (they all use the root module of the checker). In an imported module the body is parsed (a syntax error is still an error) but not checked and not run, so it may use names that only the main program has; an `include`d file belongs to the module that includes it. The body opens no scope: its declarations stay visible after it. `when` is not a keyword (`var when = 1` still works), there is no `elif` / `else`, `isMainModule` is not a value, and a `defer:` inside the body ends with the body (`parseBlock` applies `defer` per block). Tests n460-n465, n470.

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
8. Instances of generic procs are defined as global procs with the **same name** as the template; overload
   resolution relies on `sigKey` to avoid duplicates.
9. Loop-destructuring creates hidden variables named `_for_tN`; instantiated generic types appear in
   `tc.types` as `Name[args]`; exception types (`Exception`, `ValueError`, …) are registered in `tc.types`
   on the first `checkStmt`. Tools that list symbols/types (completion, `:whos`, `:types`) should hide or
   present these deliberately.
10. A converter must be registered in `tc.convs` only AFTER its own body was checked. Registering it earlier lets
   `coerceTo` wrap the body into a call of the converter itself (infinite recursion at run time).
10. A converter is registered in tc.convs only after its own body has been checked; otherwise coerceTo can wrap the body into a call of the converter itself (infinite recursion at run time).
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

# Nash — Collaboration guide: rules for assistants (0) and the chat protocol (14)

> Part of the Nash documentation set; the section map is in [../ARCHITECTURE.md](../ARCHITECTURE.md). Until rev 116 everything was one file, and the **section numbers are the original ones**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up in that map.

## 0. Rules for AI assistants (read first)

**R1. Tests are the contract — and only the maintainer can run them.** Never claim that tests pass
unless the maintainer pasted the result. Deliver the change together with its tests and the pre-flight checklist
(14.6). The pasted output of `python3 run_tests.py --nash <binary>` is the only source of truth. Never edit
`.golden` / `.expected` files to make a failing test pass unless the *intended behaviour* changed and the
maintainer approved it.

**R2. Add a test for every change.** New behaviour → a `tests/new/nXX_*.nash` file with a hand-computed
`.expected` file (or a `# expect-error: <text>` header for compile/runtime errors). Bug fix → a test that
fails before and passes after.

**R3. The whole code base is in scope.** Claude reads, fixes and extends any file (language core, REPL, libraries,
CLI, tests, docs) when the task needs it; there is no area boundary. Keep every change focused on the task (R4) and
list the files touched in the hand-off note. Files marked as *hotspots* in 14.2 must not be edited by two
in-flight tasks at once.

**R4. No drive-by refactors.** Do not rename, reorder, reformat, or "clean up" code you were not asked to
change. Several designs here look odd on purpose (section 10). If something looks wrong, report it instead of
rewriting it.

**R5. Never remove a feature or change documented behaviour silently.** If a change alters existing
behaviour, list it explicitly under "Behaviour changes" in your hand-off note.

**R6. Deliver changes as patch scripts.** Use `tools/patch_engine.py` (template: `tools/patch_template.py`):
small anchor-based edits that apply all-or-nothing, with `--dry-run` and `--revert`. Do not send line-number
based diffs from chat (they drift). For a brand-new file, use `new_file(...)` or send the whole file.

**R7. Do not invent APIs.** All procs/fields mentioned here exist; if you need information that is not in
these documents, ask the maintainer to paste the relevant source file instead of guessing.

**R8. Keep docs in sync.** If you change an invariant, a cross-file contract, or add a keyword/AST field that
other code depends on, update the relevant section of the document that holds it (section map in `ARCHITECTURE.md`) in the same change. Do it with a patch (`p.edit("<doc file>", ...)`),
never by sending the whole file (14.4).

**R9. Compile-risk awareness.** The code base is one compilation unit built from `include`d files (section 3).
Nim `case` statements without `else` over enums fail to compile when you add an enum member. Prefer a new
flag/field over a new enum member (section 10).

**R10. State your base.** Every task starts from a snapshot of the sources; the maintainer tells you the
branch and its git short hash (the first line of a `tools/pack.py` file shows the hash). Mention it in your hand-off. If the sources you
see contradict these documents or your earlier work, stop and ask — do not patch against guesses.

**R11. Use the comment conventions** of 14.7 when you leave information for another session or for a future
reader; do not leave chatty or stale comments.

---

## 14. Collaboration protocol (chat-based: Claude sessions ↔ maintainer)

### 14.1 Working model

* **Sessions do not share memory.** Claude is used in many chats, sessions and accounts (another assistant, e.g.
  Gemini, may be brought back later), and none of them sees the others' chats. This document, the code,
  `interfaces.txt`, the hand-off notes and the work board (14.9) are the only shared memory.
* **One task = one fresh chat on one feature branch is the recommended pattern.** A new chat that is given this
  document, a `tools/pack.py` file and a task brief must be able to do the task without any earlier conversation.
  If a task cannot be done that way, the document is missing something — fix the document. (A fresh Gemini chat
  did NOT manage the `TcSnapshot` fix: it kept repeating the same wrong edits, so that fix was done separately.
  When a session loops on the same failure, stop it and start a fresh chat with the exact error text.)
* **Start of a session (assistant):** (1) read sections 0 and 14 (this file), (2) read the work board (14.9, `docs/STATUS.md`) and the task
  brief, (3) confirm the branch and base hash (R10), (4) if the sources contradict these documents, stop and ask.
* The maintainer is the integrator: applies patches, builds, runs tests, resolves conflicts, merges, tags.
* Git: **`master`** is always green; every task has its own branch (14.3).
* Sessions normally run one after another: when a quota or the context runs out, the work continues in another
  account or a fresh chat. Parallel work on several branches is possible but the exception (14.10).

### 14.2 Areas and hotspots

The areas are only a map of the code base, not a boundary (R3): Claude maintains all of them.

| Area | Files | Maintainer | Rule |
|---|---|---|---|
| Language core | 01, 04–16 | Claude | — |
| Interactive shell | 17–24 | Claude | — |
| Libraries / CLI | 02, 03, 25 | Claude | — |
| Tests | `tests/`, `run_tests.py` | Claude | every change adds/updates tests |
| Docs | `ARCHITECTURE.md`, `docs/` | Claude | rule R8 |

**Hotspots** (changes ripple everywhere — at most one unmerged branch may touch each, tracked in 14.9):
`04_types_ast.nim` (Expr/Stmt/NType/Val definitions), the `TypeChecker`/`TypeScope` definitions (08), the `VM`
definition (12), `BuiltinDocs` and `runInto` (16), `TcSnapshot` (21), the keyword/operator tables of the lexer/
parser (06/07) and of the highlighter/completion (17/19), `interfaces.txt`, the shared status files (the revision line of `ARCHITECTURE.md`, `docs/STATUS.md`, `docs/HISTORY.md`).

### 14.3 Branch and merge procedure (maintainer)

`master` is always green. Every task (feature, fix, docs) runs on its own short-lived branch.

1. **Start:** `git checkout master && git checkout -b <type>/<topic>` (e.g. `feat/named-args`, `fix/tail-types`);
   build; run all tests (must be green). Give the session this branch name and the short hash (R10).
2. **Work:** apply the session's patch (`python3 tools/patch_<name>.py --dry-run`, then for real), build, run
   tests and `python3 tools/check_sync.py`, fix, commit on the branch. A red state may only be a WIP commit on the
   branch, never merged (`git restore .` or the patch's `--revert` discards a bad attempt).
3. **Sync before merging:** `git merge master` into the branch, so conflicts show up on the branch and not on
   `master`; rebuild; run all tests and `check_sync.py` again. Do this for every branch that lived while `master`
   moved — the longer a branch drifts, the more later patches will hit anchor mismatches (14.4).
4. **Merge:** `git checkout master && git merge --no-ff <branch>`; build; run all tests. If red: fix on the
   branch and merge again, or undo with `git reset --hard ORIG_HEAD` (before pushing).
5. **Tag every green merge:** `git tag green-YYYYMMDD-N`. A tag is a known-good point to fall back to.
6. **Clean up:** delete the merged branch; update the shared parts of the docs (work board and test count in `docs/STATUS.md`, revision line in
   `ARCHITECTURE.md`, entry in `docs/HISTORY.md`) and regenerate `interfaces.txt` if signatures changed.
7. **Conflicts:** the maintainer resolves textual conflicts; for semantic ones, give the conflicted region and
   both versions to a session that has the newer change in context (or a fresh session given both) and re-run all
   tests afterwards.

### 14.4 Patch format and failure handling

* Every change is delivered as `tools/patch_<topic>.py` built on `tools/patch_engine.py`: anchors that must occur
  exactly once, all-or-nothing, `--dry-run`, `--revert`, patch ids and `requires`.
* **The documents are updated the same way**, with `p.edit("<file>", ...)` on the file that holds the section (section map in
  `ARCHITECTURE.md`), never by sending a file whole. A code
  change that needs a doc change (R8) puts both in ONE patch script; a doc-only change gets its own
  `tools/patch_docs_<topic>.py` (documentation only: no build needed, but `--dry-run` first). Anchors are copied from
  the current file, and a docs patch bumps the `Revision` line (top of `ARCHITECTURE.md`) and appends one history entry at the end of
  `docs/HISTORY.md`. The test count in "Last verified state" (`docs/STATUS.md`) changes only after the maintainer has reported a green run.
* **An anchor mismatch is a signal, not an error to work around:** the file differs from what the author saw
  (stale snapshot, or `master` was merged into the branch after the author's base). The maintainer sends the
  author the **current** file;
  the author issues a corrected patch.
* The author of a patch owns follow-up fixes for compile errors or test failures it causes: the maintainer
  pastes the exact error text back to that same session (or, if it is gone, to a fresh one that is given the
  patch and the error).

### 14.5 Task brief (maintainer → assistant) and hand-off (assistant → maintainer)

```
TASK BRIEF
Goal:            <one sentence>
Branch / base:   <feature branch>, created from master at <short hash>   (from the pack header)
Primary files:   <list>        Read-only context: <list>
Behaviour:       <syntax/semantics with examples>
Constraints:     rules R1–R11 of docs/COLLABORATION.md; no refactors outside the task
Deliver:         tools/patch_<topic>.py + tests (tests/new/nXX_*.nash with .expected) + hand-off note
```

```
HAND-OFF NOTE
Summary:            what was done and why
Branch / base:      <feature branch>, <short hash you worked from>
Files changed:      list
Behaviour changes:  anything that differs from before (or "none")
Tests:              files added/changed (you cannot run them — say what you expect to see)
New/changed APIs:   signatures, new TypeChecker/VM fields (⇒ TcSnapshot!), keywords, AST fields
Doc updates:        sections of the docs that must change (or the edited text)
Risks / not done:   known gaps, assumptions, things the maintainer should verify
Next session:       what a fresh session needs to continue (open questions, planned next steps)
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

### 14.7 Comment conventions (to communicate across sessions and over time)

Comments are written in English, one or two lines, explain **why / constraint / contract**, not what the code
does, and carry no names, dates or conversation history. Allowed tags (grep-friendly):

| Tag | Meaning | Lifetime |
|---|---|---|
| `# INVARIANT: …` | must not be broken; see ARCHITECTURE section if long | permanent |
| `# CONTRACT(a→b): …` | dependency between files/areas (e.g. "TcSnapshot must mirror TypeChecker fields") | permanent, update when the contract changes |
| `# NOTE(design): …` | non-obvious design decision | permanent |
| `# HACK: …` / `# WORKAROUND: …` | deliberate ugliness and why | until removed |
| `# TODO(claude\|gemini\|maint): …` | a request to a specific party | **delete when done** |
| `# QUESTION(from→to): …` | transient question (answer it in the hand-off) | **delete after answering** |

Rules: never delete or weaken an existing `INVARIANT`/`CONTRACT` comment without the maintainer's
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

* Build the packs with `tools/pack.py` and give each assistant only what the task needs: `ARCHITECTURE.md` + this file (+ the roadmap file of a feature round) + the
  affected files (+ `interfaces.txt`). The first line of every pack carries the commit hash (R10).
* For a notebook/project with fixed sources: **re-upload the sources after every merge** and delete the old
  versions — stale sources are the main source of hallucinated APIs. Name uploaded files with the short hash.
* Regenerate `interfaces.txt` after any signature change (maintainer).
* **Work board:** `docs/STATUS.md` (the maintainer edits it; assistants read it first). Until rev 116 the table was here.
### 14.10 Switching sessions, and occasional parallel work

Sessions mostly run one after another. What makes the switch seamless is the hand-off:

* **Ask for a hand-off note before a session ends** (14.5), even in the middle of a task: branch, base hash, which
  patch scripts were delivered and applied, what is committed and what is not, and the next step. The next session
  gets this note, the current files (R10) and the failing output, if there is any.
* **Patch bookkeeping:** `.nash_patches_applied` and `.patch_backup/` describe one working tree and are
  git-ignored. `requires=[...]` is checked against the patches applied in the current working tree only; after a
  branch is merged its patches are part of the sources and are not applied again.
* **If two branches ever do run at the same time** (not the normal case): give each a different range of test
  numbers in its task brief, and do not let both edit the shared status lines (the revision line of `ARCHITECTURE.md`, `docs/STATUS.md`, `docs/HISTORY.md`). Hotspots (14.2) stay at one unmerged branch each.

## 15. Known limitations / roadmap

Not implemented: closure iterators (`.next`), generic type aliases and default type
arguments, generic procs nested in procs, user `++`/`--`, upcasting of
`ref` objects (a `ref ValueError` where `ref Exception` is expected), per-module
type and converter registries (modules have namespaces since section 19, but types, generic types and converters are still global; see the module list below), `$("cmd")` as a shell call (intentionally not supported — it is string conversion).

Known looseness (accepted for now; revisit when convenient):

* Sized numeric types (section 21, rev 88): arithmetic WRAPS around (`byte(200) + byte(100)` is 44, Nim's `-d:danger` behaviour; there is no overflow error; plain 64-bit `int` wraps the same way, `9223372036854775807 + 1` is `-9223372036854775808`, which differs from Nim's default where it raises `OverflowDefect`) and is a little slower than `int` arithmetic (the wrap is done in the VM node, rev 100); `uint64` lives in a signed 64-bit slot and its results carry the flag `Val.vUns` (rev 96), so `<` `<=` `>` `>=`, `div`, `mod`, `/`, `$` / `echo` (also inside a seq, tuple or object), `float(x)`, `sort` and JSON output read a value above 2^63-1 as unsigned (`shr` was always a logical shift); a value that lost the flag (a slot rebuilt by another builtin from `vInt`, or changed in place from an unflagged zero) shows as a signed number again, and `int(x)` of a value above 2^63-1 gives the negative bit pattern; an unsuffixed int literal above `high(int)` is still an error, while `18446744073709551615'u64` and `0xFFFFFFFFFFFFFFFF'u64` are accepted (a decimal literal above 2^64-1 is a LexerError); `shr` on a signed sized type is a logical shift of the type's own width (`int8(-1) shr 1` is 127, rev 98); a suffixed literal that does not fit its type is a LexerError (`300'u8`, `0x1FF'u8`, `128'i8`; `-128'i8` and `0xFF'i8`, the bit pattern -1 as in Nim, are accepted; `-9223372036854775808'i64` is not; an explicit `byte(300)` still wraps as designed); a float converted to an integer type is cut toward zero first, and NaN, an infinity or a value outside the 64-bit range is a RangeDefect (rev 98); `float32` values are rounded to single precision but stored and printed as 64-bit floats (`0.1'f32` prints `0.10000000149011612`); sized values never convert implicitly except literals (no `byte` -> `int` widening: write `int(b)`); since rev 90 `add` / `insert` / `contains` / `find` / `count` convert an int literal for a seq of a sized type and `chr` takes any integer type, but other builtins that take an `int` (indexing with a `byte`, `repeat`, ...) still do not accept sized values (write `int(b)`); `\x` was a plain `x` before rev 88 and `\x` without two hex digits is now a LexerError.
* Binary helpers (section 21, rev 90): a `seq[byte]` made by `toBytes` / `readBytes` / `readStreamBytes` / `readStreamAllBytes` / `fromHex` / `base64Decode` / `pack*`, a `seq[byte]` literal or a `var x: seq[byte]` is packed since rev 104 (one byte per element); one made by another path (`map`, `filter`, `sorted`, `reversed`, `deduplicate`, `zip`, typed JSON, a slice of a non-packed seq) is an ordinary seq of about 24 bytes per element, which is correct and only larger (use the chunked `FileStream` for very big files); `unpackU64*` returns a `uint64` since rev 98 (write `int(...)` for an int); typed JSON integers are range-checked since rev 98 (`fromJson("300", byte)` is a RangeDefect), but a JSON integer above `high(int)` is read as `uint64` only by the typed text path (`fromJson(text, T)`), not from an already parsed `json` value; `pack*` is strict (RangeDefect, no silent truncation) while sized arithmetic wraps; `toHex` of a sized int takes its width from the static type since rev 98 (`toHex(int8(-1))` is `ff`, `toHex(uint64(255))` has 16 digits; a plain `int` keeps the shortest even form; pass `len` for another width); `toHex(x, len)` accepts `len` for ints only; Base64 has no URL-safe alphabet; `add(seq[T], seq[T])` now appends where it used to be a TypeError.
* FileStream (section 21, rev 92): there is no finalizer, a stream that is never closed keeps its file open (use `defer: close(s)`); the handle table only grows (an id is never reused, a closed slot is just `nil`); `closed` is set only by `close` on that object, not by the table; `readBytes` / `readStreamAllBytes` build a `seq[byte]` of the whole range (one `Val` per byte), so read big files in chunks with `readStreamBytes`; since rev 93 n419 / n419b cover `defer: close(s)`, `Process.close` next to `FileStream.close`, `var s: FileStream = nil`, a missing file and a call inside a `func`.
* Unicode: `Rune` is an alias of `string`, so any string is accepted where a `Rune` is expected (no check that it holds one code point), `runes` builds
  the whole seq at once, and there are no grapheme-cluster functions, `unicode.split`/`strip`/`align` variants or `lastRune`; `chr` still only covers 0..255 (use `Rune(code)`).

* HTML (deliberate, section 18.2): entity names without the closing `;` (`&copy`, `&nbsp`) are not decoded (a `&` that is not part of a complete `&name;` or numeric
  entity stays as written); the named table is the HTML 4 set; `:nth-child(an+b of S)` / `:nth-last-child(an+b of S)` (CSS Level 4) are an "unsupported" selector error
  (`:nth-child(an+b)` itself works, and `select("tr.active")[1]` or `:eq(1)` covers the usual need).

* Sets: `keys`, `hasKey`, `values`, `pairs`, `getOrDefault` still typecheck on a set (it is a table underneath);
  `{}` is an empty Table, an empty set needs `initHashSet[T]()`; elements are int, string, bool, enum, float or
  tuple only (no objects/seqs); `fromJson` into a set is not supported; `pop` removes the newest element and
  `filter` returns a set (Nim: arbitrary element / a seq); there is no operator for `symmetricDifference`
  (`-+-` is not lexed as one token); `set[T]`, `OrderedSet[T]` and `HashSet[T]` are the same type and always
  print as `HashSet[T]`; `insert`/`delete` are not provided for sets (`delete` on a seq means an index).
* `sort` / `sorted`: no `order` / `SortOrder` argument and no `cmp` builtin (descending = `sorted(xs).reversed` or a compare lambda; for strings write `(a, b) => (if a < b: 1 elif a > b: -1 else: 0)`); the default order ignores a user-defined `<` (objects need a compare proc); NaN floats compare inconsistently (as with Nim's `cmp`); `sorted` of a set returns a seq, not a set.
* Named arguments: for builtins the names and defaults come from the `sig` text, so a wrong sig breaks the named call of that builtin
  (the positional call still works); `f(x: 1)` and `Point(x = 1)` are accepted although Nim rejects them (tightening needs
  `callNamed` to remember which form was written); a skipped parameter is filled with the callee's own default
  `Expr`, evaluated in the caller's frame, so defaults should be constants or globals (as before).
* The REPL keeps hand-written lists of builtin names (`NashBuiltinFuncs`, `NashBuiltinTypes` in 16): every new
  builtin must be added there too (recipe in 11) until the work-board task for the exported lists is done.
* Modules (section 19; the full list with the rounds that found each gap is in the Round 10 notes of 19.6): `tc.types`, `tc.genericTypes`, `tc.genericProcs` and
  `tc.convs` are global, so two modules must not declare types of the same name (only the clash of two IMPORTED unqualified names is reported), an unqualified
  type ignores `from M import` / `except`, and a converter applies everywhere once its module is loaded; `export` forwards whole modules only; `object of m.Parent`
  is not parsed; `import a as m` + `import b as m` lets the last module win for qualified variables; generic procs of two modules with equal instance signatures
  resolve to the first; `NASH_PATH`, the application's `std/` and absolute paths have no automatic test; in the REPL `from M import <Tab>` does not complete names.
* `when` exists only as `when isMainModule:` (section 22): no other condition, no `elif` / `else`, `isMainModule` is not a value, the REPL highlighter and completion do not know it (D10); a `defer:` in its body ends with the body; the body of a generic proc is kept or dropped by the module that defines the generic (`HomeContext`, 10; not tested).

Known performance costs (found by reading the code, NOT profiled; profile before changing them): every read of a `string` variable
copies the buffer (`Val` holds a Nim `string`, string literals are copied on each evaluation); `return <local>` deep-copies the value
(`cloneFor`); `execStmt` returns an `ExecSig` (about 48 bytes, with a `string` and a `Val`) for every statement; builtins are dispatched
by `case name` at run time; `captureActiveFrames` copies the slots of every active frame when a closure is created; a local declared
inside a block keeps its slot until the proc ends (only the end of a call releases it, section 10 item 13); object fields are found by
NAME (linear `FieldMap` lookup), a typechecker-assigned slot index would remove the lookup but has to cope with case objects,
inheritance and the optional `msg` of exceptions.

`mitems` / `mpairs` / `mvalues` work on a seq or a Table only (not on strings or sets); the iterator-call form is recognised only as the
iterable of a `for` (a user iterator of the same name wins); a closure that captures the mutable loop variable and assigns to it is not
written back.

Planned order (language side): next is the native standard-library modules project (`import times/json/html/re`, 5 rounds, section 20; planned, not started); the Nim-grade import/namespace system is done (10 rounds, section 19; its open gaps are listed above and in the Round 10 notes);
named arguments for procs and builtins, and `set[T]`/`HashSet[T]`, are done too. REPL side: fix `TcSnapshot`, keyword lists, Tab menu
(the `:full_help` manual is done: keep it in sync, section 13).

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
