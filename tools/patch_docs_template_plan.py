#!/usr/bin/env python3
"""
docs-template-plan (docs only, rev 138): roadmap section 25, Nim-style templates.

Creates docs/roadmaps/25-templates.md and records it in the section map of ARCHITECTURE.md, the revision line,
docs/HISTORY.md and the work board of docs/STATUS.md. No source file is changed, no build is needed.

Run from the repository root:
    python3 tools/patch_docs_template_plan.py --dry-run
    python3 tools/patch_docs_template_plan.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-template-plan",
          title="roadmap section 25: Nim-style templates (plan only, nothing compiled or run)",
          requires=[])

# base commit seen by the author: 4370b4a (pack header of arch.txt / tools.txt), docs at rev 137.

p.edit("ARCHITECTURE.md", "revision line",
"**Revision 137** (2026-12-18)",
"**Revision 138** (2026-12-19)")

p.edit("ARCHITECTURE.md", "section map: row for section 25",
"""`docs/roadmaps/24-perf-tune.md` |
| 14.9 (work board table)""",
"""`docs/roadmaps/24-perf-tune.md` |
| 25 | Nim-style templates: `template`, `{.inject.}` / `{.gensym.}` / `{.dirty.}`, pragma syntax, block arguments — roadmap and status | `docs/roadmaps/25-templates.md` |
| 14.9 (work board table)""")

p.edit("docs/HISTORY.md", "entry for rev 138",
"`math_loop` 0.522 s -> 0.471 s.",
"""`math_loop` 0.522 s -> 0.471 s.
* **Rev 138** (2026-12-19), `docs-template-plan`: docs only. New roadmap section 25 (`docs/roadmaps/25-templates.md`): Nim-style `template` with `untyped` / `typed` / ordinary parameters, hygiene (`{.inject.}`, `{.gensym.}`, `{.dirty.}`), pragma syntax `{. .}`, block arguments, declaration templates and module use; expansion in the type checker by token substitution and re-parse of the call site (the VM does not change except one guard); rounds T1, T2a, T2b, T3, T4, T5, T6; tests n550-n599 reserved. Written from the grep output of the maintainer and the docs at `4370b4a`; the sources of 06, 07, 10 and 11 were NOT read. Nothing compiled or run.""")

p.edit("docs/STATUS.md", "work board: templates row",
"section finished; state per round: 24.7 |",
"""section finished; state per round: 24.7 |
| Nim-style templates: pragma syntax, `template` declaration and expansion, hygiene (`{.inject.}` `{.gensym.}` `{.dirty.}`), block arguments, declaration templates, REPL (patches `tmpl-1-pragma-syntax` ... `tmpl-6-repl-manual`; plan in section 25) | Claude (planned; any assistant) | chosen by the maintainer at T1 | T1: 04 (hotspot), 06, 07; T2a: 04, 07, 08 (`TypeChecker`), 11, 15, 16, 21 (`TcSnapshot`); T2b: 10, 11; T3: 10, 11; T4: 07, 10; T5: 08, 10, 11, 21; T6: 16, 17, 19, 21, 22, tools | plan delivered (rev 138); no round started; state per round: 25.7 |""")

p.new_file("docs/roadmaps/25-templates.md", "the roadmap",
r"""# Nash — Roadmap 25: Nim-style templates (`template`, `{.inject.}`, `{.gensym.}`, `{.dirty.}`, block arguments)

> Part of the Nash documentation set; the section map is in [../../ARCHITECTURE.md](../../ARCHITECTURE.md). Section numbers are the original ones (`14.4`, `section 10`, `25.7` are found by looking the number up in that map).
> Session pack for a round of this roadmap: `ARCHITECTURE.md` + `docs/COLLABORATION.md` + this file (+ `tools/patch_engine.py`, `tools/patch_template.py` or `tools.txt`, and ONLY the sources the round lists in 25.5). "section N of ARCHITECTURE.md" means this file when N is 25.

## 25. Nim-style templates — roadmap and status

**Read this section first when you start or continue a round below in a fresh chat.** It is the shared memory of this work (rule R8: every round's patch MUST update 25.7 and any finding or decision here that changed).

### 25.1 Goal and non-goals

Goal: let a script write the templates that Nim programmers write, with Nim's meaning where Nash can give it:

    template twice(body: untyped) =
      body
      body

    template timed(name: string, body: untyped): untyped =
      let t0 = now()                  # hygienic: invisible to the caller, cannot clash with a caller's t0
      body
      echo name, " took ", now() - t0

    template declareCounter(n: untyped) {.dirty.} =
      var n = 0                       # {.dirty.}: n is the caller's name, declared in the caller's scope

    template makeVar(n: untyped, v: int): untyped =
      var n {.inject.} = v            # {.inject.} on one name; the rest of the body stays hygienic

    twice: echo "hi"                  # block argument (round T4)
    timed "loop":
      for i in 1 .. 3: discard i

What a template is, in Nash: a named piece of source with parameters, expanded INSIDE THE TYPE CHECKER at each call site (a token substitution followed by a re-parse, the way generic procs are re-parsed per instantiation), so the VM never sees a template (D2). Everything after the checker (VM, REPL values, `:whos`) works on the expanded code.

Non-goals (decided, do not reopen without a real need):

1. `macro`, `quote do:`, `getAst`, `newTree` and any other compile-time AST API (Nash has no compile-time VM). A template is substitution only.
2. A real `typed` argument (an already type-checked AST handed to the template). `typed` is accepted and checked, but works by substitution like every parameter (D5).
3. `bind` / `mixin` statements, `static`, `when` inside a template body (only `when isMainModule:` exists, section 22), `varargs[untyped]`, `typedesc` parameters, generic templates (`template f[T](...)`), template operators (`template `+`(a, b)`). They are an error with a clear message ("not supported yet"), not a silent difference. Some can be added later as their own round.
4. Per-module template registries: like generics, templates stay in one global registry (D8, section 15).

### 25.2 Origin, trust level and findings

Written from: the docs at rev 137 (hash `4370b4a`), the `interfaces.txt` of that hash, and three `grep` outputs pasted by the maintainer (below). **No source file of 04, 06, 07, 10, 11 was read by the author**; every statement about code that is not in a grep line or in the docs is UNVERIFIED and the round that depends on it must verify it first (R7, R10). Status words: REPORTED = shown by the maintainer's grep; DOC = stated by ARCHITECTURE / section docs; UNVERIFIED = a fact the author of the round must check in the file.

| # | Finding | Status | Round |
|---|---|---|---|
| F1 | There is no pragma syntax: `grep -n "pragma\|{\." src/06_lexer.nim src/07_parser.nim` printed nothing | REPORTED | T1 |
| F2 | `{` is lexed as `tokLBrace` (06 line 433) and parsed as a set / table literal in `parsePrimary` (07 line 441). `{.` is not a valid start of a literal in Nim; whether Nash accepts a float like `.5` or `1.` right before `}` or after `{` is UNVERIFIED (it decides how `{.` and `.}` can be told apart from a literal) | REPORTED + UNVERIFIED | T1 |
| F3 | Generic procs are re-parsed per instance: `genericSources: seq[seq[Token]]` (07 line 931), filled in the `tokProc` branch of `parseStmt` (07 lines 1223-1224, `genId`, `procGenericId`), `reparseGeneric(id, file)` (07 line 1280), called from `instantiateGenericProc` (10 line 623). A template stores its token slice the same way | REPORTED | T2a |
| F4 | A call is already a parsed `Expr` (`ekCall`) when the checker sees it; the checker has no tokens of the arguments. `exprToSrc` (04) turns an `Expr` back into text but is a display helper (default values, signatures) and may not cover lambdas, blocks, statement-list expressions. So the substitution technique is THE open design question (D3) | DOC (6.2, 6.3, interfaces) + UNVERIFIED (coverage of `exprToSrc`) | T2a |
| F5 | The checker may check an argument several times (6.2, invariant 4) and `checkExpr` must stay idempotent. A template argument must NOT be checked before the expansion (`untyped` arguments may name undeclared identifiers, e.g. `declareCounter(total)`), so the template decision happens at the head of the `ekCall` branch, before the arguments are touched (D6) | DOC | T2b |
| F6 | `skProc` with `procGenericNames.len > 0` is "a template, not code" in four places: 11 line 266, 11 line 1034, 15 line 532 (`return ExecSig(kind: sigNone)`, the VM), 21 line 397 (printing). A template declaration needs the same treatment: the VM changes by ONE guard (15) | REPORTED | T2a |
| F7 | `GenWalk` / `gwStmt` / `gwExpr` (11, lines near 297) already walk a generic proc body to find declared and free names (`checkGenericBodyNames`). It is the model (maybe the code) for finding the names a template body declares | REPORTED (names) + UNVERIFIED (reuse) | T3 |
| F8 | Statement-list expressions exist: `ekBlock` with `blkNoScope = true` declares into the enclosing scope and is checked once (8, invariant 16). A template expansion with several statements can be an `ekBlock{blkNoScope}`: that is exactly the scope behaviour of `{.dirty.}` and of the leaking names of `{.inject.}` | DOC | T2b |
| F9 | Nash has no trailing-block call form (`foo x:` + indented body): section 8 says so ("there is no trailing-block form"). T4 adds it in the parser | DOC | T4 |
| F10 | `tc.genericProcs`, `tc.genericTypes`, `tc.convs`, `tc.types` are global (15, 19.2). A new registry field of `TypeChecker` must be mirrored in `TcSnapshot` (21, 13, 14.6 item 7) | DOC | T2a |
| F11 | `Expr.lowered` (rev 102) stops `checkExpr` from checking a rewritten node twice; the in-place technique `e[] = other[]` (6.2) is how a call becomes its expansion | DOC | T2b |
| F12 | Imports are processed at CHECK time, after the whole importing file was parsed (`runInto`: parse, check all, sync, execute). So the parser cannot know which names are templates of an imported module: argument spans must be recorded for every call (D3) | DOC | T2a |
| F13 | `template` is not a keyword today, so `var template = 1` or a proc named `template` works. Making it a keyword (06 `case word` + `nashKeywordList` + `NashKeywords` in 16) breaks such scripts (R5: list it under "Behaviour changes"; a scan tool like `tools/scan_break_in_block.py` is written in T2a) | UNVERIFIED (nobody grepped the tests) | T2a |
| F14 | Hand-written REPL lists (`NashKeywords`, highlighter 17, completion 19) still exist (section 13): a new keyword goes into them in the same patch as the lexer, or in T6 at the latest | DOC | T2a, T6 |

### 25.3 Design decisions (D1-D12 are rules once the maintainer has answered Q1-Q7 or accepted the defaults)

* **D1 — R9 holds.** No new member of `TypeKind`, `ExprKind`, `StmtKind`, `TokKind`, `ValKind`, `FastBinOp`. `template` is lexed as `tokProc` with the lexeme `template` (like `iterator`, `func`, `converter`), a declaration is an `skProc` with flags (`procIsTemplate`, `procTemplateDirty`, `procTemplateId`; names to be confirmed against 04). `{.` and `.}` are `tokLBrace` / `tokRBrace` with the lexemes `{.` and `.}` (T1 verifies F2 and chooses the lexer rule; `.}` is recognised only while a `{.` is open, so a table literal is never affected).
* **D2 — Expansion is a checker feature; the VM does not know templates.** The only VM change is the guard of F6 (a template declaration runs nothing). Expansion produces ordinary AST that the rest of the checker checks like hand-written code.
* **D3 — Substitution works on TOKENS of the call site, which the parser records.** (Option A, an AST clone of the template body with the argument `Expr` nodes spliced in, was rejected: Nash has no generic `Expr` / `Stmt` deep clone, writing one touches every field of 04 and R4 says generics re-parse for that reason. Option C, `exprToSrc` of each argument, is not complete enough (F4).) Option B: every `ekCall` (and every call built from `x.f(a)` / `f a, b`) gets `Expr.callSrc: int` (the id of the token stream, see below) and `callLo, callHi: int` (the first and one-past-last token of the WHOLE call). At expansion time `splitCallArgs` cuts that token range at the top-level commas (tracking `( [ {` depth), recognises `name = value` / `name: value`, and for a dotted call `r.f(a)` takes `r` as the first argument. Token streams are kept alive in a global `srcTokens: seq[seq[Token]]` registered by the parser (like `genericSources`); a stream is the final token list after `resolveParenBlocks`. Cost: three ints per call node and the token lists of the program stay in memory. **T2a measures both** (a bench with a script of 20000 calls, `tests/bench/`, parse time and max RSS before / after, D9) and, if the cost is more than a few percent, T2a falls back to recording the span only for calls whose callee is a plain or dotted identifier (still all, because of F12). The T2a session may replace B by another technique only with the maintainer's agreement and an update of this decision.
* **D4 — Parameter kinds.** `untyped`, `typed`, an ordinary type (`int`, `string`, `seq[int]`, a user type), a default value (`x: int = 0`, filled like `arrangeNamedArgs` does for procs), named arguments at the call. Result type: `untyped` / `void` / omitted = no check of the result type; any other type = the expanded expression is checked against it with `coerceTo`. A template with no parameter list (`template f = ...`, `template f: untyped = ...`) is allowed and called as `f` or `f()`.
* **D5 — Every parameter is substituted, none is evaluated once.** As in Nim, an argument expression is pasted at EVERY use of the parameter in the body, so a side effect is repeated. `untyped` pastes without a check before the paste; `typed` and an ordinary type paste the same tokens and the argument is checked against the type AFTER the paste (an error names the parameter). An argument that is more than one token is wrapped in `( ... )` when pasted into an expression position (`sq(1 + 2)` with `x * x` is `(1 + 2) * (1 + 2)`); a single token is pasted bare. An argument that is a statement block (T4) is pasted as statements. (This replaces the earlier suggestion in the chat that `typed` should evaluate once: Nim does not, and the goal is Nim's behaviour.)
* **D6 — A name registered as a template is a template at every call site, decided before the arguments are checked.** `tc.templates: Table[string, seq[Stmt]]` is looked up at the head of the `ekCall` branch of `checkExpr` (and for the statement forms `foo a, b`, `x.foo(a)`), AFTER `lookupSym` found no local variable or parameter of that name (a local wins, as it does for modules). In T2-T4 a template hides a proc of the same name (no overload mix); T5 merges them (a proc is tried first when all arguments check, else the template). Rewriting happens after the choice (invariant 4): the call node becomes its expansion with `e[] = expanded[]` and `Expr.lowered` is set (F11).
* **D7 — The expansion is parsed as a statement list and becomes an `ekBlock` with `blkNoScope = true`; a body that is one expression becomes that expression.** The names left visible after the expansion are exactly those the rules of hygiene (D9) leave unrenamed. The block yields its last expression as its value, so `template sq(x: untyped): untyped = x * x` works inside a larger expression. A call in statement position whose body has several statements works the same way (an `skExpr` holding the block). A template that expands to declarations at the top level (T5) is checked for that case separately.
* **D8 — One global registry, like generics.** `tc.templates` is global, filled when the `skProc` is checked, mirrored in `TcSnapshot` (`CONTRACT(TcSnapshot->TypeChecker)`). A template is visible from the point of its declaration to the end of the program regardless of imports, which is the known looseness of generics (15). T5 decides whether `*` / `import` / `export` / `from M import` filters apply to template names (the visibility gate would be `ModuleInfo`-based like `exportScope`); until then, two modules must not declare templates of the same name and a template of a module that was loaded is callable everywhere.
* **D9 — Hygiene is the default and is made by renaming (round T3).** The names a template BODY declares (`var` / `let` / `const`, `for` variables, `except e`, local `proc` / `func` / `iterator` / lambda parameters, tuple-unpacking names, and, as in Nim, local types) get a fresh internal name per expansion (`_tm<N>_<name>`, hidden like `_for_tN`, invariant 9). Parameters are never renamed (they are replaced). `{.inject.}` on a declared name (`let x {.inject.} = 1`) keeps that name; `{.gensym.}` on a name forces a rename (also in a `{.dirty.}` template); `{.dirty.}` on the template turns the renaming off for every name in it. Free identifiers (names the body only uses) are NOT bound at the template's definition site: they resolve at the call site, like `mixin` in Nim. That differs from Nim's default (definition-site binding) and is the main documented deviation: a template from module M that calls a private helper of M fails in a module that cannot see the helper (use `{.dirty.}`-free exported helpers, or T5 `HomeContext`-style resolution if a real script needs it).
  * Renaming is done on the TOKENS OF THE TEMPLATE BODY before the arguments are pasted (so a caller's identifier in an argument can never be captured). The set of declared names comes from the one-time parse of the body at declaration time (F7). A body token is renamed when its lexeme is in that set, EXCEPT when it follows a `.` (a field or method name), or when it is directly followed by `:` or `=` while the innermost open bracket is `(` (a named argument or an object-construction field: `Point(x: x)` renames only the second `x`). The same position rule applies to substituting parameters. Known false hits and the escape (`{.inject.}`) are listed in 25.9 by the round that finds them. If this heuristic proves too fragile, the fall-back is to rename on the AST after the re-parse with the argument tokens marked (a flag on `Token`), which is bigger; T3 decides with test evidence.
* **D10 — Pragma syntax (T1) is general, its meaning is small.** A pragma list `{. name, name .}` is accepted after a proc / template header (before `=`), after the name of a `var` / `let` / `const`, and after a type name. T1 accepts the names `inject`, `gensym`, `dirty`, `inline`, `noinline`, `noSideEffect` (the last three are parsed and ignored); any other name is `ParseError: unsupported pragma 'x'`. `name: value` pragmas (`{.raises: [].}`, `{.importc: "x".}`) are not parsed. The parsed names are stored on the `Stmt` (T1 chooses the field shape, one `seq[string]` per declaration and one per declared variable name) and read by T3.
* **D11 — Errors.** The tokens of an expansion carry the line of the CALL, so every error points at the call site; the message of a failure inside an expansion ends with `(in template 'name')`. Expansion depth is limited (default 100 nested expansions): `TypeError: template expansion too deep (recursive template 'name'?)`. A call with the wrong number of arguments, an unknown named argument or a missing argument without default is a TypeError naming the template and its signature.
* **D12 — Every round measures what it risks.** T2a measures the parser cost of D3; T2b / T3 add a script with a template used 10000 times and compare check time before / after against the same code written by hand (expansion cost is a compile-time cost per call site, never a run-time cost; the VM runs the expanded code).
* **D13 — Tests.** Numbers `n550`-`n599` are reserved (`n544`-`n549` were reserved by section 24 and stay unused; `n900`+ are special). T1 `n550`-`n559`, T2a `n560`-`n563`, T2b `n564`-`n573`, T3 `n574`-`n581`, T4 `n582`-`n587`, T5 `n588`-`n594`, T6 `n595`-`n599` (REPL transcripts live in `tests/repl/` and use the same numbering). Hand-computed `.expected` files (R2).

**Questions for the maintainer** (answer in the task brief of a round; an unanswered question takes the default):

| Q | Question | Default |
|---|---|---|
| Q1 | Substitution technique: token spans recorded by the parser (D3, option B)? | yes; T2a may fall back only with your agreement |
| Q2 | `typed` / ordinary-typed parameters are substituted like `untyped` and checked after the paste (D5), not evaluated once? | yes (Nim's behaviour) |
| Q3 | Hygiene is the default, `{.dirty.}` turns it off (D9)? | yes |
| Q4 | Free identifiers of a template body resolve at the call site (no definition-site binding, no `bind`)? | yes (D9) |
| Q5 | A template hides a proc of the same name until T5 (D6)? | yes |
| Q6 | `template` becomes a keyword and breaks scripts that use it as an identifier (F13)? | yes, listed under "Behaviour changes" |
| Q7 | Stop after T3 (a useful, hygienic expression / statement template) and look at real use before T4-T6? | no stop planned; but T3 is the first point where the feature is usable, so you may pause there |

### 25.4 What is supported when everything is done (the target, one row per Nim feature)

| Nim feature | Nash target | Round |
|---|---|---|
| `template f(a, b: untyped): untyped = body`, one expression body | yes | T2b |
| multi-statement body, no params (`template f = ...`) | yes (`ekBlock`, D7) | T2b |
| `typed` and ordinary parameters, default values, named arguments | yes, substitution (D4, D5) | T2b |
| result type check (`: int`) | yes | T2b |
| UFCS call `x.f(a)` (receiver = first parameter) | yes | T2b |
| command call `f a, b` | yes (same call node) | T2b |
| `{.inject.}`, `{.gensym.}`, `{.dirty.}` | yes (D9) | T1 syntax, T3 meaning |
| hygiene by default | yes, by renaming (D9) | T3 |
| template calling a template, recursion limit | yes, depth 100 | T2b |
| trailing block `f x:` + indented body, `body: untyped` receiving statements | yes, `:` form only (no `do:`) | T4 |
| template expanding to `proc` / `type` / `var` / `let` / `const` at top level, with `*` | yes | T5 |
| overloading a template with procs / other templates by argument count and type | partly (arity and ordinary types; `untyped` matches anything) | T5 |
| template of an imported module | yes (global registry, D8); import / export filters decided in T5 | T5 |
| `?name`, `:procs`, Tab completion, highlighting, manual | yes | T6 |
| `bind`, `mixin`, `varargs[untyped]`, `typedesc`, generic templates, template operators, `when` in a body, `static`, macros, `quote do:` | NOT supported: a clear error | — |

### 25.5 Work plan: rounds (one patch and one fresh chat per round; hotspots 04, 07, 08, 21 make two rounds open at once unsafe, 14.8)

Common to every round: send `ARCHITECTURE.md`, `docs/COLLABORATION.md`, this file, `tools/patch_engine.py` and `tools/patch_template.py` (or `tools.txt`), the pack header (branch and hash, R10), the output of `ls tests/new | tail -n 12`, and, from the second round on, the hand-off note of the previous round. `interfaces.txt` is optional and large: send it only when the round says so. Line numbers below are from the grep of hash `4370b4a` and drift: re-grep. If a round's patch does not fit one answer, split it and update 25.7 first (14.5).

**Before T1 (maintainer, no patch):** create the branch from `master` (14.3) and note `nim --version`. Run the two greps that settle F2 and F13 and paste the output into the task brief of T1 and T2a:

    grep -rn "tokDot" src/06_lexer.nim | head -20
    grep -rln "\btemplate\b" tests/ src/ docs/ | head -20

* **T1 — `tmpl-1-pragma-syntax` (small to medium).** F1, F2, D10. Lexer: `{.` and `.}` (rule that never changes a table literal; settle F2 first). Parser: a pragma list after a proc header (before `=`), after the name of a `var` / `let` / `const`, after a type name; validate names; store them on the `Stmt` (04, hotspot: the fields only). No semantics yet; the stored names are used by T3. Tests `n550`-`n559`: `proc f() {.inline.} = ...`, `let x {.inject.} = 1`, `type T {.inject.} = object`, several names `{.inject, gensym.}`, unknown pragma error, `{.` inside a string and a comment (unchanged), table and set literals with a float or a leading dot next to the braces (unchanged), a pragma inside a generic proc header (re-parse of `genericSources` must still work), `{.` right after a line break.
  * **Files the maintainer sends:** `src/06_lexer.nim` (whole), `src/07_parser.nim` (whole; if it is too big for the chat: `parseStmt`, `parseSingleVar`, `parseSingleTypeDecl`, `parseSingleTypeDeclBody`, `parseObjFieldList`, `parsePrimary` around the `tokLBrace` branch (line about 441), `parseParamList`, the `tokProc` branch about lines 1170-1300, `parseBlock`), `src/04_types_ast.nim` (whole, 22 KB), and the greps of "Before T1". About 100 KB.
* **T2a — `tmpl-2a-declare-capture` (medium; may be merged with T2b if one session has room).** F3, F4, F6, F10, F12, F13, D1, D3, D8. The `template` keyword (lexed as `tokProc`; `case word` + `nashKeywordList` in 06, `NashKeywords` in 16); parse a declaration `template name[*](params)[: ret] [{.pragmas.}] = body` into an `skProc` with the template flags and the token slice of the body (`templateSources`, like `genericSources`); parse the body once at declaration time to validate its syntax; `Expr.callSrc` / `callLo` / `callHi` recorded for every call and `srcTokens` registered by the parser (D3); `tc.templates` + `TcSnapshot` (21); the declaration is registered by `checkStmtInner` (11) and runs nothing (the guard in 15, F6; 21 line 397 printing); a call of a template reports `template expansion is not implemented yet` (the expansion is T2b). A scan tool `tools/scan_template_names.py` that lists every use of the identifier `template` in `tests/` and docs. Tests `n560`-`n563`: declaration forms (params, no params, result type, `*`), a redefinition in the REPL snapshot sense, error cases (a non-`untyped` result of a body with statements is fine; a duplicate parameter name; `template` as a variable name now an error), and a bench `tests/bench/parse_calls.nash` (20000 calls) with the before / after numbers (D3, D12).
  * **Files:** the files of T1 as changed by T1 (the maintainer sends the CURRENT ones: `04`, `06`, `07`), `src/08_typechecker_core.nim` (`TypeChecker` object, `newTypeChecker`; whole file), `src/11_typechecker_stmt.nim` (`skProc` branch: `sed -n '255,330p'` and `sed -n '1020,1060p'`, plus `grep -n "genericProcs" src/11_typechecker_stmt.nim`), `src/15_vm_exec.nim` (`sed -n '515,550p'`), `src/16_runner_docs.nim` (`grep -n "NashKeywords" src/16_runner_docs.nim` and the 30 lines around it), `src/21_repl_engine.nim` (`TcSnapshot`, `snapshot`, `restore`, and `sed -n '385,410p'`), `tools/check_sync.py`, `tools/run_bench.py`, `tests/bench/math_loop.nash` (style of a bench). About 90 KB.
* **T2b — `tmpl-2b-expand` (large; the core).** F5, F8, F11, D2, D4-D7, D11. `splitCallArgs`; the head-of-`ekCall` decision (D6) for the paren form, the command-call form and `x.f(a)`; parameter matching (count, named arguments, defaults, the `untyped` / `typed` / ordinary-type rule of D5); substitution with the position rule of D9; parse of the result as a statement list or an expression; `ekBlock{blkNoScope}` (D7); `Expr.lowered`; depth limit; error messages (D11); the type check of the result against the declared type. No hygiene yet: names a body declares leak (a documented, temporary state: the manual and 25.9 say so, T3 changes it). Tests `n564`-`n573`: expression template, statement template, `sq(1 + 2)`, a side effect repeated (a proc that echoes), a named argument, a default, a typed argument mismatch error, an ordinary-type result check, UFCS, command call, a template calling another, the recursion error, wrong arity error, an `untyped` argument naming an undeclared identifier that the body declares (`declareCounter(total)`), a template used inside a proc and inside a lambda and a `func` (a template body that calls `echo` in a `func` is an error as written by hand), and the 10000-calls bench of D12.
  * **Files:** the current `07` (the call-parsing parts: `parsePrimary` postfix loop, `parseCommandArgs`, `parseCommandCall`, the plain call), `src/04_types_ast.nim`, `src/10_typechecker_expr.nim` (whole if it fits; else `userProcAccepts` and the part of `checkExpr` that starts the `ekCall` branch: `grep -n "of ekCall\|of ekBlock\|of ekDot" src/10_typechecker_expr.nim` and 400 lines from each; `arrangeNamedArgs`; `rewriteToUserCall`; `instantiateGenericProc` about lines 530-700), `src/11_typechecker_stmt.nim` (`skExpr` and `skProc`), `src/08_typechecker_core.nim`, the T2a hand-off. About 120 KB; the author may ask for more (R7).
* **T3 — `tmpl-3-hygiene` (medium to large; the riskiest round).** F7, D9. Collect the names a body declares from the AST of the one-time parse (the `GenWalk` of 11 is the model); rename body tokens per expansion (`_tm<N>_<name>`) with the position rule; `{.inject.}`, `{.gensym.}`, `{.dirty.}` read from T1's stored pragmas; hide the generated names from completion, `:whos`, `?` (invariant 9). Tests `n574`-`n581`: a template that declares `t0` used by a caller that also has `t0` (no clash), `{.inject.}` on one name visible after the call, `{.dirty.}` template, `{.gensym.}` in a dirty template, an argument that mentions a body-local name (not captured), `for` / `except e` / lambda-parameter / local-proc names in a body, the field and named-argument position rule (`p.x`, `Point(x: x)`, `f(x = x)`), two expansions in one scope (distinct names), a template inside a generic proc.
  * **Files:** the current `10`, `11` (`GenWalk`, `gwStmt`, `gwExpr`, `checkGenericBodyNames`: `sed -n '255,420p'`), `07` (the declaration part), `19_completion.nim` and `21_repl_engine.nim` only for the hiding of generated names (`grep -n "_for_t" src/*.nim` shows the places that already hide `_for_tN`), the T2b hand-off. About 100 KB.
* **T4 — `tmpl-4-block-args` (medium).** F9. Parser: a trailing block after a call (`foo x:` / `foo(x):` / `foo:` + an indented body; no `do:`) for template calls only, recorded as the LAST argument (a token range with its indent / dedent tokens); a parameter `body: untyped` receives statements; substitution of a block into a statement position (the inner tokens, re-indented) and an error when it lands in an expression position. A non-template callee with a trailing block stays a ParseError. Tests `n582`-`n587`: `twice:`, a block argument with a `for` and a `return` inside a proc, nested blocks, block plus ordinary arguments, `withLock`-style resource template with `try` / `finally` in the body, the error for a non-template callee, the interaction with a command call on the line before.
  * **Files:** the current `07` (whole or the statement and call parsing parts, `parseBlock`, `isCommandCallStart`, `parseExprOrCommand`), `06` (`resolveParenBlocks` and the indent handling, because the block carries indent tokens), `10` (the expansion code of T2b), `04`, the T3 hand-off. About 100 KB.
* **T5 — `tmpl-5-decl-modules` (large).** D6 (overload), D8. A template that expands to `proc` / `type` / `var` / `let` / `const` at the top level (the expansion is checked in the global context: `skGroup`, `pendingInst` and the `*` export marker must work: `template defProp*(n: untyped) {.dirty.} = proc n*(): int = 1`); overload by arity and ordinary types between templates and with procs (D6); `import` / `export` / `from M import` / `*` filters for template names (decide: `ModuleInfo.templates` + `exportScope`, or stay global and document); a template defined in a module and used in the main script (the tokens of the call and the body belong to different files: `Token.line` and `curFile` in errors); `include`; REPL redefinition; `TcSnapshot` completeness. Tests `n588`-`n594` including helper modules under `tests/new/lib/` (`m588_*`).
  * **Files:** the current `08`, `10`, `11` (whole files if they fit; the module parts: `bindImportItem`, `buildModuleExports`, `exportModule`, `includeFile`), `21` (`TcSnapshot`), `docs/roadmaps/19-modules.md` (the whole file), `docs/LIMITATIONS.md`, the T4 hand-off. About 130 KB.
* **T6 — `tmpl-6-repl-manual` (medium).** F14. Highlighter (17: `template`, `{.` `.}`), completion (19: after `template`, the template names, `alias.<Tab>` for a module's templates), `?name` / `?alias.name` and `:procs` for a template (signature, pragmas, doc string; 21), `ManualSource` (22: a new part in the proc / generics section and the limits of 25.4; 78 columns, check 6), `tools/check_sync.py` (a check that every keyword the lexer knows is in the REPL lists, if cheap), docs 15 (limits), 17 (decisions D1-D13 as rows), 8 (feature notes: a Templates entry), 6.2 (the template row of the rewrite table), 12 (test index). Tests `n595`-`n599` (REPL transcripts: `?tmpl`, `:complete`, `:procs`, a redefinition, a failed expansion rolls back).
  * **Files:** `16` (`NashKeywords`, `BuiltinDocs` surroundings), `17`, `19`, `21`, `22` (`ManualSource` sections 6, 12, 13), `docs/FEATURE_NOTES.md`, `docs/DECISIONS.md`, `docs/LIMITATIONS.md`, `docs/TESTING.md`, `tools/check_sync.py`, `tools/run_repl_tests.py`, the T5 hand-off. The REPL files are large: send them as excerpts chosen by `grep -n "template\|NashKeywords\|NashContextualWords" src/17_repl_highlight.nim src/19_completion.nim src/21_repl_engine.nim` plus 40 lines of context around each hit.
* **After every green run:** a tiny docs-only patch `tools/patch_docs_<topic>.py` records the result (test count in "Last verified state" of `docs/STATUS.md`, state in 25.7, notes in 25.9). The docs updates that belong to a round (R8) are in the round's own patch.

### 25.6 Effort and fit for one free-tier chat (an estimate from reading the docs, NOT from the code)

| Round | Size | Estimate | One session? |
|---|---|---|---|
| plan | tiny | this document | done |
| T1 | small to medium | lexer + parser + 04 fields, 10 tests | yes |
| T2a | medium | keyword, declaration, registry, spans, snapshot, bench | yes; with T2b only if the quota allows |
| T2b | large | the expansion engine; the heart of the project | probably one full session; if not: T2b-1 (arguments, substitution, expression templates) / T2b-2 (statement templates, defaults, named, UFCS, depth) |
| T3 | medium to large | renaming and the position rule; test-heavy | one session; the risk is in the tests, not in the amount of code |
| T4 | medium | parser plus a substitution case | yes |
| T5 | large | declarations at the top level, overloads, modules, snapshot | likely two sessions (T5a declarations and overloads, T5b modules and visibility) |
| T6 | medium | REPL lists and docs | yes |
| docs confirm | tiny | after each green run | yes |

Honest summary: T1 to T3 are the project; they give a hygienic expression and statement template with `inject` / `dirty`. T4 is what makes templates pleasant (`withLock x:`), T5 is where the module and overload questions are, T6 is polish. Do not open two rounds at once (hotspots: 04 in T1 / T2a, 07 in T1 / T2a / T4, 08 and 21 in T2a / T5, the shared status files in every round).

### 25.7 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-template-plan` | delivered (rev 138, docs `4370b4a`); nothing compiled or run; sources of 06 / 07 / 10 / 11 not read | n550-n599 reserved | this section |
| T1 | `tmpl-1-pragma-syntax` | not started | n550-n559 | |
| T2a | `tmpl-2a-declare-capture` | not started | n560-n563 | bench `parse_calls` |
| T2b | `tmpl-2b-expand` | not started | n564-n573 | |
| T3 | `tmpl-3-hygiene` | not started | n574-n581 | |
| T4 | `tmpl-4-block-args` | not started | n582-n587 | |
| T5 | `tmpl-5-decl-modules` | not started | n588-n594 | |
| T6 | `tmpl-6-repl-manual` | not started | n595-n599 | |

### 25.8 How to continue in a fresh chat (hand-off)

1. **Maintainer gives the AI:** the common files and the round files of 25.5, the branch and the commit hash of the pack (R10), the answers to Q1-Q7 if they differ from the defaults, the hand-off note of the previous round, and the prompt: *"ทำ Round T1 (`tmpl-1-pragma-syntax`) ของ Section 25 ใน ARCHITECTURE.md"* (likewise `T2a`, `T2b`, `T3`, `T4`, `T5`, `T6`).
2. **The AI must:** read sections 0, 6.2, 6.3, 10, 14 and 25 first; check the base hash and that every listed file or excerpt is present (if one is missing: stop and ask, R7 / R10); VERIFY the UNVERIFIED findings of its round in the files before coding and write the outcome into 25.9; implement ONLY that round (R4) and obey R9 and D1-D13; run the pre-flight checklist of 14.6; keep the patch within what one answer can hold; list "Behaviour changes" (R5), especially the `template` keyword (T2a).
3. **Deliver** `tools/patch_<id>.py` with the code edits, the tests via `p.new_file(...)` (`tests/new/n5XX_*.nash` + `.expected`), the docs update (revision line, history entry, 25.7, 25.9, every finding or decision that changed), then the standard HAND-OFF NOTE (14.5) with the next round's file list updated for the code as it now is.
4. **After the maintainer's green run** a docs-only patch records the result (test count in "Last verified state" of `docs/STATUS.md`, state in 25.7).

### 25.9 Notes for the next sessions (rounds fill this in)

* **Plan (rev 138).** Nothing was compiled or run. The author did not read 04, 06, 07, 10, 11; the line numbers in 25.2 come from the maintainer's grep at `4370b4a`. The order of the open design questions, from the most to the least dangerous: (1) D3, whether recording call spans is cheap enough and enough for every call form (paren call, command call, `x.f(a)`, a call inside an interpolated string `"{tmpl(x)}"` whose tokens come from a separate `tokenize(src, file, firstLine)` call, so the span registry must also register those streams); (2) D9, the token-level rename with the position rule; (3) T5, templates that declare things at the top level, because a `proc` inside an `ekBlock` may be a LOCAL proc for the checker (section 15: generic procs nested in procs are not implemented) and the top-level case may need a statement-level expansion (`skGroup`) instead of an `ekBlock`; (4) D8, visibility across modules.
* **Why not an AST clone** (D3): see the decision text. If a later round needs `Expr` cloning for another reason, revisit.
* **Why free identifiers bind at the call site** (D9, Q4): Nash's generic proc instantiation already needs `enterHome` (10) to reach the home module's private names; reusing it for templates would put the ARGUMENT tokens in the wrong module context. A template body that must use a private helper of its module should call an exported one. Revisit in T5 only if a real script needs it.
* **Known false hits of the renaming rule** (filled by T3): none yet.
""")

p.run()
