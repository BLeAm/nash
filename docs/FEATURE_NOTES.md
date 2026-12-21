# Nash — Feature notes (8)

> Part of the Nash documentation set; the section map is in [../ARCHITECTURE.md](../ARCHITECTURE.md). Until rev 116 everything was one file, and the **section numbers are the original ones**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up in that map.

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
* **Templates (rev 138-150, section 25).** `template name[*](params)[: result] [{.pragmas.}] = body` is source text with parameters; a call (`t(a)`, `t a, b`, `x.t(a)`, `t a:` + block) is replaced by its expansion inside the type checker (10): the body tokens, hygiene applied, with the call-site argument tokens pasted in, are re-parsed (an `ekBlock{blkNoScope}` in an expression, an `skGroup` at statement level), so the VM never sees a template. Parameters: `untyped`, `typed`, an ordinary type (checked after the paste), defaults, named arguments; every use of a parameter pastes the argument again (a side effect repeats, as in Nim). Hygiene by renaming (`_tm<N>_x`): names a body declares are private to the expansion (including inside `fmt"..."` / `&"..."` / shell `{...}` interpolations, where parameters are substituted too; rev 157, round T8) unless `{.inject.}`, `{.dirty.}` or a `*` marker; `{.gensym.}` forces the rename; free names resolve at the CALL site. A trailing block goes to the last `untyped` parameter (statement level, or the value after `=` / `return` / `yield` / `discard`); `f(x):` and `f(x) do:` (`f x do:`, `r.f do:`, `f do:`; rev 162, round T11) are the same block, `do` is a contextual word and no parameters follow it. A template may declare procs / vars / types at the top level. Overloading by arity and types, a matching proc wins over a template (no block), the same signature replaces; visibility follows `*`, `import`, `from`, `except`, `import nil`, `export`, `include`, `m.t(a)` (`ModuleInfo.ownTemplates` / `templates`). Not supported (an error): macros, `quote do`, `bind`, `mixin`, `static`, `when` in a body, a typed `varargs[T]`, template operators. Variadic templates (rev 161, round T10): `template log(args: varargs[untyped])` takes every remaining argument as one comma list that is pasted at each use of `args` (nothing when there is none); it must be the last parameter, only an `untyped` block parameter may follow. Generic templates (rev 153, round T7): `template forEach[T](list: seq[T], body: untyped)`; `T` is inferred from the typed arguments or given as `forEach[int](xs): ...`, bound as a type name for the expansion (the body is not substituted); a constraint (`[T: SomeInteger]`, `[T: A | B]`, rev 159, round T9) is checked after `T` is known, a violation is a TypeError and, with overloads, "does not match". `typedesc` parameters (rev 167, round T12): `template mk(T: typedesc, name: untyped, v: T)` is called with a TYPE (`mk(int, a, 5)`, `mk(seq[string], xs, ...)`); `T` is bound as a type name for the call (so it works in the other parameter types, in the result type and in the body) and the tokens are also pasted where `T` is written, so `T(x)` converts `x` for `int`, `float`, `bool` and the sized numbers — including through a type alias (`type F = float; F(3)`) or a generic parameter (`proc conv[T](x: int): T = T(x)`, rev 169, D20); a default is allowed, a value is a TypeError, a type beats `untyped` in an overload; there is no `default(T)` / `sizeof(T)` in Nash. REPL: highlight, Tab (`template <Tab>`, `{.<Tab>`, `alias.<Tab>`), `?name`, `?alias`, `?alias.name`, `:procs`, rollback of a failed input; the manual has a Templates part in section 6. Tests n550-n599 (REPL transcripts n594c-n594e, n595-n599).

---
