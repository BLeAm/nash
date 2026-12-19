#!/usr/bin/env python3
"""
Deduplicate and clean up ARCHITECTURE.md and docs/*.md (rev 156).
Run from the repository root:
    python3 tools/patch_docs_dedup_architecture.py --dry-run
    python3 tools/patch_docs_dedup_architecture.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-dedup-architecture",
          title="remove duplicate sections 0, 8, 15 from ARCHITECTURE.md, fix Document map, and sync STATUS/LIMITATIONS/HISTORY",
          requires=[])

# base commit seen by the author: f0176d3 (branch dev-template, rev 155)

p.edit('ARCHITECTURE.md', 'bump revision to 156',
"""# Nash — Architecture

**Revision 155** (2026-12-20). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.
""",
"""# Nash — Architecture

**Revision 156** (2026-12-20). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.
""")

p.edit('ARCHITECTURE.md', 'fix section 0 row in Document map',
"""| Section | Title | File |
|---|---|---|
| 0 | Rules for AI assistants (read first) | | 1 | What Nash is | `ARCHITECTURE.md` |
""",
"""| Section | Title | File |
|---|---|---|
| 0 | Rules for AI assistants (read first) | `docs/COLLABORATION.md` |
| 1 | What Nash is | `ARCHITECTURE.md` |
""")

p.edit('ARCHITECTURE.md', 'add section 14 row to Document map',
"""| 12 | Testing | `docs/TESTING.md` |
| 13 | REPL side | `ARCHITECTURE.md` |
| 15 | Known limitations / roadmap | `docs/LIMITATIONS.md` |
""",
"""| 12 | Testing | `docs/TESTING.md` |
| 13 | REPL side | `ARCHITECTURE.md` |
| 14 | Collaboration protocol | `docs/COLLABORATION.md` |
| 15 | Known limitations / roadmap | `docs/LIMITATIONS.md` |
""")

p.edit('ARCHITECTURE.md', 'update docs/roadmaps/NN-*.md range in section 2',
"""docs/roadmaps/NN-*.md         # sections 18-22: one file per feature roadmap, with its status board
""",
"""docs/roadmaps/NN-*.md         # sections 18-25: one file per feature roadmap, with its status board
""")

p.edit('ARCHITECTURE.md', 'remove stale duplicate section 8 (authoritative version is in docs/FEATURE_NOTES.md)',
"""A user proc named `mitems`/`mpairs`/`mvalues` takes precedence. Outside a `for` the names are a TypeError (09).

## 8. Feature notes

* **Lexer tricks (06):** `iterator`, `func`, `converter` are lexed as `tokProc`; `yield` as `tokReturn`; the
  parser tells them apart by `lexeme`. `xor shl shr ashr` are `tokOp` words. Backticks make identifiers
  (`` `+` ``, `` `[]=` ``). Operator characters are lexed as maximal runs only when the run is a *custom*
  operator (`isCustomOpRun`); `*-`, `=-`, `==&`, `=@`, `=$` keep the old splitting so `a*-1`, `x=-1`,
  `x=@[..]` and `y=$"cmd"` still work. `!cmd` at statement level is a shell escape. `'...'` is a string like `"..."` (same escapes, `readEscapedStr(.., q)`), also `&'..'`, `r'..'`,
  `re'..'`; there is no char type, so `'a'` is the string "a" and `'''` is no longer a char literal. `$'..'` is NOT a shell string. A name DIRECTLY followed by a quote (no whitespace) is Nim's generalized raw string call (rev 73): `f"x"` / `f'x'` is lexed as the tokens `f ( "x" )` with the argument read by `readRawStr` (no escapes, a doubled quote is one quote), like `re"..."`; `f\"\"\"x\"\"\"` is a triple-quoted raw string (rev 75, `readGenRawStr`, 06: a newline right after the opening quotes is dropped, the last three quotes of a run close it, so `f\"\"\""x\"\"\""` holds `"x"`); a plain `r\"\"\"...\"\"\"` is NOT changed (still `readRawStr`); the highlighter (17) treats the whole `name"..."` as one token; `f "x"` (with a space) stays a command call with an ordinary string. `;` outside brackets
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
""",
"""A user proc named `mitems`/`mpairs`/`mvalues` takes precedence. Outside a `for` the names are a TypeError (09).

---

## 9. Builtins and docs
""")

p.edit('ARCHITECTURE.md', 'remove duplicate item 10 in section 10',
"""10. A converter must be registered in `tc.convs` only AFTER its own body was checked. Registering it earlier lets
   `coerceTo` wrap the body into a call of the converter itself (infinite recursion at run time).
10. A converter is registered in tc.convs only after its own body has been checked; otherwise coerceTo can wrap the body into a call of the converter itself (infinite recursion at run time).
""",
"""10. A converter must be registered in `tc.convs` only AFTER its own body was checked. Registering it earlier lets
   `coerceTo` wrap the body into a call of the converter itself (infinite recursion at run time).
""")

p.edit('ARCHITECTURE.md', 'remove duplicate sections 0 and 15 (authoritative versions are in docs/COLLABORATION.md and docs/LIMITATIONS.md)',
"""* Done (rev 153, section 25 round T7): generic templates in the REPL. `?name` and `:procs` print `template f[T](xs: seq[T], ...)` (`templateSigStr`, 21: the names are `Stmt.procTmplGenerics`). Nothing else in the REPL changed: Tab, the highlighter and `?alias` work on names.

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

## 15. Known limitations / roadmap

Not implemented: closure iterators (`.next`), generic type aliases and default type
arguments, generic procs nested in procs, user `++`/`--`, upcasting of
`ref` objects (a `ref ValueError` where `ref Exception` is expected), per-module
type and converter registries (modules have namespaces since section 19, but types, generic types and converters are still global; see the module list below), `$("cmd")` as a shell call (intentionally not supported — it is string conversion).

Known looseness (accepted for now; revisit when convenient):

* Sized numeric types (section 21, rev 88): arithmetic WRAPS around (`byte(200) + byte(100)` is 44, Nim's `-d:danger` behaviour; there is no overflow error; plain 64-bit `int` wraps the same way, `9223372036854775807 + 1` is `-9223372036854775808`, which differs from Nim's default where it raises `OverflowDefect`) and is a little slower than `int` arithmetic (the wrap is done in the VM node, rev 100); `uint64` lives in a signed 64-bit slot and its results carry the flag `Val.vUns` (rev 96), so `<` `<=` `>` `>=`, `div`, `mod`, `/`, `$` / `echo` (also inside a seq, tuple or object), `float(x)`, `sort` and JSON output read a value above 2^63-1 as unsigned (`shr` was always a logical shift); a value that lost the flag (a slot rebuilt by another builtin from `vInt`, or changed in place from an unflagged zero) shows as a signed number again, and `int(x)` of a value above 2^63-1 gives the negative bit pattern; an unsuffixed int literal above `high(int)` is still an error, while `18446744073709551615'u64` and `0xFFFFFFFFFFFFFFFF'u64` are accepted (a decimal literal above 2^64-1 is a LexerError); `shr` on a signed sized type is a logical shift of the type's own width (`int8(-1) shr 1` is 127, rev 98); a suffixed literal that does not fit its type is a LexerError (`300'u8`, `0x1FF'u8`, `128'i8`; `-128'i8` and `0xFF'i8`, the bit pattern -1 as in Nim, are accepted; `-9223372036854775808'i64` is not; an explicit `byte(300)` still wraps as designed); a float converted to an integer type is cut toward zero first, and NaN, an infinity or a value outside the 64-bit range is a RangeDefect (rev 98); `float32` values are rounded to single precision but stored and printed as 64-bit floats (`0.1'f32` prints `0.10000000149011612`); sized values never convert implicitly except literals (no `byte` -> `int` widening: write `int(b)`); since rev 90 `add` / `insert` / `contains` / `find` / `count` convert an int literal for a seq of a sized type and `chr` takes any integer type, but other builtins that take an `int` (indexing with a `byte`, `repeat`, ...) still do not accept sized values (write `int(b)`); `\\x` was a plain `x` before rev 88 and `\\x` without two hex digits is now a LexerError.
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
""",
"""* Done (rev 153, section 25 round T7): generic templates in the REPL. `?name` and `:procs` print `template f[T](xs: seq[T], ...)` (`templateSigStr`, 21: the names are `Stmt.procTmplGenerics`). Nothing else in the REPL changed: Tab, the highlighter and `?alias` work on names.


---

## 16. Glossary of key identifiers
""")

p.edit('docs/STATUS.md', 'add T6 and T7 verified state entries to STATUS.md',
"""T5 `tmpl-5-decl-modules` (rev 148, with `tmpl-5b-probe-fix-tests` and `tmpl-5c-repl-tests`, confirmed rev 149), latest verified state: `run_tests.py` 536 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 20 tests, 0 failed.
""",
"""T7 `tmpl-7-generic` (rev 153, confirmed rev 154), latest verified state: `run_tests.py` 545 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 29 tests, 0 failed.

T6 `tmpl-6-repl-manual` (rev 150, with `tmpl-6b-fix-n596-manual` and `tmpl-6c-keywords-confirm`, confirmed rev 152), earlier verified state: `run_tests.py` 536 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 28 tests, 0 failed.

T5 `tmpl-5-decl-modules` (rev 148, with `tmpl-5b-probe-fix-tests` and `tmpl-5c-repl-tests`, confirmed rev 149), earlier verified state: `run_tests.py` 536 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 20 tests, 0 failed.
""")

p.edit('docs/STATUS.md', 'add Nim-style templates to completed language features in STATUS.md',
"""untyped lambdas, `mitems`/`mpairs`/`mvalues`, command-call syntax (`foo a, b`), multi-name declarations (`var a, b: int`), unnamed `break` that leaves loops only, `when isMainModule:`.
""",
"""untyped lambdas, `mitems`/`mpairs`/`mvalues`, command-call syntax (`foo a, b`), multi-name declarations (`var a, b: int`), unnamed `break` that leaves loops only, `when isMainModule:`, Nim-style templates (`template`, `{.inject.}` / `{.gensym.}` / `{.dirty.}`, block arguments, generic templates `[T]`).
""")

p.edit('docs/STATUS.md', 'add section 23 row and update section 25 row in Work board of STATUS.md',
"""| Nim-style templates: pragma syntax, `template` declaration and expansion, hygiene (`{.inject.}` `{.gensym.}` `{.dirty.}`), block arguments, declaration templates, REPL (patches `tmpl-1-pragma-syntax` ... `tmpl-6-repl-manual`; plan in section 25) | Claude (planned; any assistant) | dev-template (base `f0176d3`) | T1: 04 (hotspot), 06, 07; T2a: 04, 07, 08 (`TypeChecker`), 11, 15, 16, 21 (`TcSnapshot`); T2b: 10, 11; T3: 10, 19, 21; T4: 04, 07, 10, 11; T5: 08, 10, 11, 21; T6: 16, 17, 19, 21, 22, tools | plan delivered (rev 138); T1 `tmpl-1-pragma-syntax` done (rev 139, confirmed green at rev 140); T2a `tmpl-2a-declare-capture` done (rev 141, confirmed green at rev 142); T2b `tmpl-2b-expand` done (rev 143, confirmed green at rev 144); T3 `tmpl-3-hygiene` done (rev 145, confirmed green at rev 146: 500 tests); T4 `tmpl-4-block-args` done (rev 146, confirmed green at rev 147: 509 tests); T5 `tmpl-5-decl-modules` done (rev 148, with follow-ups `tmpl-5b-probe-fix-tests` and `tmpl-5c-repl-tests`, confirmed green at rev 152: 536 tests, 28 REPL tests; check_sync in sync: 49 lexer words, 384 builtins typed, 390 documented rows); T6 `tmpl-6-repl-manual` done (rev 150, fixed at rev 151, REPL / manual / check_sync / docs, tests n595-n599 in `tests/repl/`); rev 152 `tmpl-6c-keywords-confirm` (NashKeywords gap, n596c) done; state per round: 25.7 |
""",
"""| Native `math`, `random`, `stats` modules & float formatting (patches `math-1-float` … `rand-2-gauss`; plan in section 23) | Claude | math_random_stat | 03f, 03g, 05b (new), 05, 06, 07, 08, 08b, 09, 10, 13, 16, 19, 21, 22 | done: M1, M2, F1a, F1b, R1, S1, R2 confirmed green (rev 127/132, 452 tests); gate G dropped P1/P2; state per round: 23.7 |
| Nim-style templates: pragma syntax, `template` declaration and expansion, hygiene (`{.inject.}` `{.gensym.}` `{.dirty.}`), block arguments, declaration templates, REPL, generic templates (patches `tmpl-1-pragma-syntax` ... `tmpl-7-generic`; plan in section 25) | Claude (planned; any assistant) | dev-template (base `f0176d3`) | T1: 04 (hotspot), 06, 07; T2a: 04, 07, 08 (`TypeChecker`), 11, 15, 16, 21 (`TcSnapshot`); T2b: 10, 11; T3: 10, 19, 21; T4: 04, 07, 10, 11; T5: 08, 10, 11, 21; T6: 16, 17, 19, 21, 22, tools; T7: 04, 07, 10, 21, 22 | plan delivered (rev 138); T1–T6 done (rev 139–152, 536 tests, 28 REPL tests); T7 `tmpl-7-generic` done (rev 153, confirmed green at rev 154: 545 tests, 29 REPL tests; check_sync in sync: 49 lexer words, 384 builtins typed, 390 documented rows); follow-up plan T8–T12 added (rev 155); state per round: 25.7 |
""")

p.edit('docs/LIMITATIONS.md', 'update stale Planned order paragraph in LIMITATIONS.md',
"""Planned order (language side): next is the native standard-library modules project (`import times/json/html/re`, 5 rounds, section 20; planned, not started); the Nim-grade import/namespace system is done (10 rounds, section 19; its open gaps are listed above and in the Round 10 notes);
named arguments for procs and builtins, and `set[T]`/`HashSet[T]`, are done too. REPL side: fix `TcSnapshot`, keyword lists, Tab menu
(the `:full_help` manual is done: keep it in sync, section 13).
""",
"""Planned order (language side): sections 18–24 and templates T1–T7 (section 25) are done; next are the optional template follow-up rounds T8–T12 (`docs/roadmaps/25-templates.md`). REPL side: `TcSnapshot`, Tab candidate menu, `:full_help` manual and `check_sync` check 9 for `NashKeywords` are done; replacing the hand-written `NashBuiltinFuncs` / `NashBuiltinTypes` copies in 17/19 with the exported lists is still open (work board in `docs/STATUS.md`).
""")

p.edit('docs/HISTORY.md', 'append rev 156 entry to HISTORY.md',
"""* **Rev 155** (2026-12-20), `docs-plan-t8-t12` (docs only): roadmap 25 gets the plan of the rounds after T7: T8 `tmpl-8-fmt-hygiene` (names in `fmt"..."` / `&"..."`), T9 `tmpl-9-constraint` (`[T: SomeInteger]`), T10 `tmpl-10-varargs` (`varargs[untyped]`), T11 `tmpl-11-do-block` (`do:`), T12 `tmpl-12-typedesc` (a candidate, decide first); new findings F15-F19 (UNVERIFIED), proposed decisions D15-D18, test ranges n610-n659, rows in 25.4, 25.6, 25.7, the prompt for a fresh chat in 25.8, the plan note in 25.9. Macros stay a non-goal. No code change.
""",
"""* **Rev 155** (2026-12-20), `docs-plan-t8-t12` (docs only): roadmap 25 gets the plan of the rounds after T7: T8 `tmpl-8-fmt-hygiene` (names in `fmt"..."` / `&"..."`), T9 `tmpl-9-constraint` (`[T: SomeInteger]`), T10 `tmpl-10-varargs` (`varargs[untyped]`), T11 `tmpl-11-do-block` (`do:`), T12 `tmpl-12-typedesc` (a candidate, decide first); new findings F15-F19 (UNVERIFIED), proposed decisions D15-D18, test ranges n610-n659, rows in 25.4, 25.6, 25.7, the prompt for a fresh chat in 25.8, the plan note in 25.9. Macros stay a non-goal. No code change.
* **Rev 156** (2026-12-20), `docs-dedup-architecture` (docs only): removed the stale duplicate copies of sections 0, 8 and 15 that had been pasted back into `ARCHITECTURE.md` (the authoritative, up-to-date versions with the section 25 template notes live in `docs/COLLABORATION.md`, `docs/FEATURE_NOTES.md` and `docs/LIMITATIONS.md`); fixed the broken section 0 row and added section 14 in the Document map of `ARCHITECTURE.md`; removed duplicate item 10 in section 10; refreshed `docs/STATUS.md` (T6/T7 verified state, section 23 row) and the stale "Planned order" paragraph at the end of `docs/LIMITATIONS.md`. No code change.
""")

p.run()
