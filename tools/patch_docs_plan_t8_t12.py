#!/usr/bin/env python3
"""
Docs only: puts the plan for the rounds after T7 into roadmap 25 (rev 155). Run from the repository root:
    python3 tools/patch_docs_plan_t8_t12.py --dry-run     then without the flag.

Rounds planned: T8 `tmpl-8-fmt-hygiene`, T9 `tmpl-9-constraint`, T10 `tmpl-10-varargs`, T11 `tmpl-11-do-block`, T12 `tmpl-12-typedesc` (a candidate).
Nothing here is code. The sizes are an estimate from the docs, NOT from the sources of 06 / 10 / 11 (the author has not read them).
Apply `docs-t7-confirm` first (this patch bumps revision 154 to 155 and adds its history entry after the one of rev 154).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-plan-t8-t12",
          title="docs: roadmap 25, plan of rounds T8..T12 (fmt hygiene, constraint, varargs, do:, typedesc), rev 155",
          requires=["tmpl-7-generic", "docs-t7-confirm"])

# ----------------------------------------------------------------------------------------------------------------------
# revision + history
# ----------------------------------------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "docs: revision 155",
'''**Revision 154** (2026-12-20). The history''',
'''**Revision 155** (2026-12-20). The history''')

p.edit("docs/HISTORY.md", "docs: history entry rev 155",
'''the message is no longer anywhere in `src`). No code change was needed.''',
'''the message is no longer anywhere in `src`). No code change was needed.
* **Rev 155** (2026-12-20), `docs-plan-t8-t12` (docs only): roadmap 25 gets the plan of the rounds after T7: T8 `tmpl-8-fmt-hygiene` (names in `fmt"..."` / `&"..."`), T9 `tmpl-9-constraint` (`[T: SomeInteger]`), T10 `tmpl-10-varargs` (`varargs[untyped]`), T11 `tmpl-11-do-block` (`do:`), T12 `tmpl-12-typedesc` (a candidate, decide first); new findings F15-F19 (UNVERIFIED), proposed decisions D15-D18, test ranges n610-n659, rows in 25.4, 25.6, 25.7, the prompt for a fresh chat in 25.8, the plan note in 25.9. Macros stay a non-goal. No code change.''')

# ----------------------------------------------------------------------------------------------------------------------
# 25.4: planned rows in the not-supported row
# ----------------------------------------------------------------------------------------------------------------------
p.edit("docs/roadmaps/25-templates.md", "docs 25.4: planned rounds in the not-supported row",
'''| `bind`, `mixin`, `varargs[untyped]`, `typedesc`, template operators, `when` in a body, `static`, macros, `quote do:` | NOT supported: a clear error | — |''',
'''| `bind`, `mixin`, `varargs[untyped]`, `typedesc`, template operators, `when` in a body, `static`, macros, `quote do:` | NOT supported: a clear error. Planned (25.5): `varargs[untyped]` in T10, `typedesc` in T12 (a candidate). Macros, `quote do:`, `bind`, `mixin`, template operators, `when` and `static` in a body have no round | — |''')

# ----------------------------------------------------------------------------------------------------------------------
# 25.5: the rounds
# ----------------------------------------------------------------------------------------------------------------------
p.edit("docs/roadmaps/25-templates.md", "docs 25.5: rounds T8..T12",
'''* **After every green run:**''',
'''* **T8 — `tmpl-8-fmt-hygiene` (medium; the risk is in the tests).** F15, F16, D15. Closes the known false hit (4) of 25.9 T3 (a local that the body declares and mentions only inside `fmt"{x}"` / `&"..{x}.."` becomes `Undeclared identifier` after the rename) and the limit of T2b note (4) (a parameter is not replaced inside a `fmt"..."` string). Scope by default: (a) RENAME the hygienic names inside the interpolations of `fmt"..."` and `&"..."` of a body with the same position rule as for other tokens; (b) REPLACE a parameter inside an interpolation only if the interpolation tokens are reachable (F15); if not, keep today's rule and make it a clear error instead of a silent miss. `{.inject.}` / `{.dirty.}` and the escapes `{{` `}}` and a format spec (`{x:>5}`) must not change. Carry-over of T7 (25.9 T7 note 6): test an EXPORTED generic template (`template f*[T]`) through a helper module under `tests/new/lib/`. Tests `n610`-`n619`: n610 the exported generic template, a renamed local read in `fmt`, the same in `&`, `{.inject.}` untouched, a parameter inside `fmt` (or the error of (b)), `{{` `}}`, a format spec, a nested call inside the braces, two expansions in one scope, a REPL transcript. Measure: `tools/gen_template_hygiene_bench.py` before and after (D12).\n  * **Files:** the current `10` (`sed -n` around `renameTemplateBody`, `scanTemplateDecls`, `templateRenames`, `hygienicTemplateBody`, `substituteTemplateBody`; `grep -n \"renameTemplateBody\\|scanTemplateDecls\\|templateRenames\\|hygienicTemplateBody\\|substituteTemplateBody\" src/10_typechecker_expr.nim` plus 60 lines around each hit), `06` (`grep -n \"tokFmtStr\" src/*.nim`: where the lexer makes the token and what its lexeme holds), `07` (the place that parses the interpolation, and how `srcTokens` registers its token stream, 25.9 plan note 1), the T7 hand-off. About 80 KB.\n* **T9 — `tmpl-9-constraint` (small to medium).** F17, D16. `template f[T: SomeInteger](x: T)` and `[T: A | B]`: the parser already reads the constraints (`gCons`, 07) and T7 throws them away with a ParseError; they become a rule. Store them in a NEW field of 04 (`procTmplConstraints: seq[seq[string]]`, NOT `procGenericConstraints`, for the reason of D14); check them in `tmplInferGenerics` (10) after the types are inferred or given, with the SAME predicate that a generic proc uses (F17: find it in `inferGenericCall` / `instantiateGenericProc`); a violation is a TypeError that names the type and the constraint; the overload scoring treats a violated constraint as \"does not match\" so another overload can win. 21 prints `[T: A | B]`. BEHAVIOUR CHANGE (R5): the T7 error `cannot have a constraint` disappears; `n606` changes from that error test to the error of a violated constraint, and `LIMITATIONS`, the manual (22) and 25.4 lose the sentence \"no constraint\". Tests `n620`-`n629`: one constraint, an alternative `A | B`, a violated constraint (error), an overload where the constraint decides, a constraint with an explicit `f[int](x)`, an unknown constraint name (error), a REPL `?f` line, and the rewritten n606.\n  * **Files:** the current `04` (fields of `Stmt`), `07` (the header of `template`), `10` (the T7 block, `inferGenericCall`, `instantiateGenericProc`, whatever checks `procGenericConstraints`: `grep -n \"procGenericConstraints\\|satisfiesConstraint\\|checkConstraint\" src/*.nim`), `21` (`templateSigStr`), `22`, the T8 hand-off. About 70 KB.\n* **T10 — `tmpl-10-varargs` (medium).** F18, D17. `template f(sep: string, args: varargs[untyped])`: the parameter takes ALL remaining non-block arguments, in order, as one token list with the commas kept, and is pasted as that list wherever its name occurs in the body (`echo args`, `[args]`, `g(sep, args)`). It must be the last ordinary parameter (a block parameter may follow). Zero arguments paste nothing (document that `g(args)` becomes `g()`). Only `varargs[untyped]` (not `varargs[int]`, which stays \"not supported yet\" with a clear message) unless D17 is decided otherwise. `splitTemplateArgs` AND the mapper that T7 added (`tmplMapArgs`) both map arguments to parameters: BOTH must learn the variadic parameter (F18), and `matchTemplateCand` must score it (a variadic candidate scores less than an equal fixed one, like a generic). 21 prints `varargs[untyped]` as written. Tests `n630`-`n639`: forward to `echo`, a body that wraps the list in `[...]`, zero arguments, one argument, a named argument followed by the list, a variadic template plus a trailing block, overload (fixed beats variadic), the error for `varargs[int]`, the error for a variadic that is not last, a REPL transcript.\n  * **Files:** the current `10` (`splitTemplateArgs`, `tmplMapArgs`, `matchTemplateCand`, `substituteTemplateBody`, `tmplSigKey`), `07` (the parameter parser: how `varargs[...]` is read: `grep -n \"varargs\" src/07_parser.nim src/10_typechecker_expr.nim`), `21`, `22`, the T9 hand-off. About 70 KB.\n* **T11 — `tmpl-11-do-block` (medium to large; hotspot 07).** F19, D18. Decide the scope at the start (open question Q8). Default: the form `f(x) do:` followed by an indented block, taken as the LAST argument exactly like the existing `f x:` block of T4 (the same parameter rule: `untyped`, `pos` or `np - 1`). NOT in the default: `do (a, b): body` with parameters (a lambda-like binding, no meaning for a substituting template), a block in an expression position (`let x = f:`), several blocks in one call. If `do` becomes a keyword, `NashKeywords` (16), the lexer word list (06), `tools/check_sync.py` and the highlighter (17) must know it; BEHAVIOUR CHANGE (R5): `do` as an identifier becomes an error, so run the scan of T2a (`tools/scan_template_names.py` style: grep `\\bdo\\b` in `tests/` and docs) first. Tests `n640`-`n649`: `f(x) do:` with a statement body, `f x do:` (command call), a block plus ordinary arguments, `do:` on a non-template callee (ParseError like T4), `do:` with a one-line body, a nested `do:`, `do` used as an identifier (error), a REPL transcript (a block in the piped REPL is a known gap of `run_repl_tests.py`, 25.9 T6 note 3).\n  * **Files:** the current `07` (the statement `else:` branch of T4, `parseBlock`, `parseExprOrCommand`), `06` (`do` today: `grep -n \"\\\"do\\\"\" src/*.nim`), `10` (`templateBlockTokens`, `tmplMapArgs`), `16` (`NashKeywords`), `17`, `tools/check_sync.py`, the T10 hand-off. About 90 KB.\n* **T12 — `tmpl-12-typedesc` (a CANDIDATE: decide before opening the round; it may be dropped).** F16b. `template mk(T: typedesc, name: untyped)` called as `mk(int, a)`. After T7 the cheap design is the generic one: the argument of a `typedesc` parameter is resolved as a TYPE expression (`typeArgsFromExpr`, as `f[int](x)` does) and bound to the parameter name with `bindTypeParams` for the whole expansion, so `T` works in the body, in the other parameter types and in the result type; no new notion of \"a type as a value\" is needed. Open until F16b is verified: whether Nash has any type-as-value use (`sizeof(T)`, `default(T)`, `T(x)`) that the body would also need; if it has not, the round is small, and if it needs a new value kind in the checker it is NOT worth it (drop it and say so in LIMITATIONS). Tests `n650`-`n659` are written after the decision.\n  * **Files:** the current `10` (the T7 block, `typeArgsFromExpr`, `bindTypeParams`), `11` (`grep -n \"typedesc\" src/*.nim`), `22`, the T11 hand-off. About 60 KB.\n* **Order and rules for T8-T12:** one round per chat, never two open at once (T8-T10 all edit 10 and 21, T9 and T11 edit 07 and 04, 14.8). T8 first (it removes the limit that users meet most often), then T9 (small, and it removes the one error T7 added on purpose), T10, T11, T12. Each round: verify its UNVERIFIED findings in the sources before coding (25.8 item 2), measure with the benches of D12, and end with a docs-only confirmation patch. Before T8, record the numbers of `tests/bench/parse_calls.nash`, `tools/gen_template_bench.py` and `tools/gen_template_hygiene_bench.py` in 25.9 as the baseline: T9-T12 add work at every call site. Macros, `quote do:`, `bind`, `mixin`, template operators, `when` and `static` in a body have NO round (25.1: Nash has no compile-time VM); they would need their own decision first.\n* **After every green run:**''')

# ----------------------------------------------------------------------------------------------------------------------
# 25.6, 25.7, 25.8, 25.9
# ----------------------------------------------------------------------------------------------------------------------
p.edit("docs/roadmaps/25-templates.md", "docs 25.6: rows T8..T12",
'''| docs confirm | tiny | after each green run | yes |''',
'''| T7 | medium | generic templates: inference, binding, `f[int](x)` | yes (done) |
| T8 | medium | renaming inside `fmt` / `&` strings; test-heavy | one session; the risk is in the tests (and in how the lexer keeps the interpolation) |
| T9 | small to medium | constraints on generic templates | yes |
| T10 | medium | `varargs[untyped]` in two mappers and the scoring | yes |
| T11 | medium to large | `do:` (parser hotspot, maybe a new keyword) | one session; scope decided first (Q8) |
| T12 | unknown | `typedesc` (a candidate) | decide first; small if it reuses `bindTypeParams` |
| docs confirm | tiny | after each green run | yes |''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.7: planned rows T8..T12",
'''docs; hand-off: 25.9 |

### 25.8 How to continue in a fresh chat (hand-off)''',
'''docs; hand-off: 25.9 |
| T8 | `tmpl-8-fmt-hygiene` | planned (rev 155); nothing written | n610-n619 reserved | 10, 06 / 07 (read), docs; 25.5 |
| T9 | `tmpl-9-constraint` | planned (rev 155) | n620-n629 reserved | 04, 07, 10, 21, 22, docs; changes n606; 25.5 |
| T10 | `tmpl-10-varargs` | planned (rev 155) | n630-n639 reserved | 10, 21, 22, docs; 25.5 |
| T11 | `tmpl-11-do-block` | planned (rev 155); scope decided first (Q8) | n640-n649 reserved | 06, 07, 10, 16, 17, `check_sync`, docs; 25.5 |
| T12 | `tmpl-12-typedesc` | candidate (rev 155); decide before opening | n650-n659 reserved | 10, 11, 22, docs; 25.5 |

### 25.8 How to continue in a fresh chat (hand-off)''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.8: prompts for T7..T12",
'''likewise `T2a`, `T2b`, `T3`, `T4`, `T5`, `T6`)''',
'''likewise `T2a`, `T2b`, `T3`, `T4`, `T5`, `T6`, `T7`; for the planned rounds: *"ทำ Round T8 (`tmpl-8-fmt-hygiene`) ของ Section 25 ใน ARCHITECTURE.md ตามแผนใน 25.5 และ hand-off ของ T7 ใน 25.9"*, likewise `T9` (`tmpl-9-constraint`), `T10` (`tmpl-10-varargs`), `T11` (`tmpl-11-do-block`), `T12` (`tmpl-12-typedesc`; only after the decision of 25.5))''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.9: plan note T8..T12",
'''### 25.9 Notes for the next sessions (rounds fill this in)
''',
'''### 25.9 Notes for the next sessions (rounds fill this in)

* **Plan of T8-T12 (rev 155).** Written from the docs and from the sources of 07 and 21 only; 06, 10 and 11 were NOT read for this plan, so every finding below is UNVERIFIED and the round that needs it checks it first (25.8 item 2). **F15** (T8): how the lexer keeps the interpolation of `fmt\"...\"` / `&\"...\"`: as raw text inside one `tokFmtStr` lexeme, or as a separate token stream with its own `srcTokens` id (the plan note 1 of rev 138 says the latter is possible); the whole T8 design depends on it. **F16** (T8): whether the rename of 10 can be applied to the text of an interpolation without breaking `{{`, `}}` and a format spec. **F16b** (T12): whether Nash has a type-as-value use at all (`sizeof(T)`, `default(T)`, `T(x)`). **F17** (T9): the predicate that checks a constraint for a generic proc, and whether it can be called with a type that was bound by `bindTypeParams`. **F18** (T10): `tmplMapArgs` (T7) copies the argument mapping of `matchTemplateCand`; `splitTemplateArgs` (T2b) has its own; both must change together. **F19** (T11): whether `do` is already a lexer word or an identifier anywhere in `tests/` and docs. Proposed decisions (rules once their round starts): **D15** rename inside `fmt` / `&` interpolations, with the parameter replacement only if F15 allows it, else a clear error; **D16** constraints in their own field `procTmplConstraints`, checked with the predicate of generic procs; **D17** `varargs[untyped]` only, one list with the commas kept, last ordinary parameter; **D18** `do:` is the `f x:` block with another spelling (last argument, statement level), no parameters. Open question **Q8** (answer before T11): `do:` as the default above, or also `do (a, b):` and a block in an expression position?
''')

p.run()
