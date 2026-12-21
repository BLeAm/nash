#!/usr/bin/env python3
"""
Docs confirmation patch (`docs-t12bc-confirm`, rev 169): records `tmpl-12b-type-conv` (D20: a type name — alias, generic parameter,
typedesc — is called like its builtin conversion for int, float, bool and the sized numbers), `tmpl-12c-fix-generic-explicit` (explicit
`f[T](...)` generic proc instantiation skips non-generic / prior-instance overloads and caches instances in `tmpl.procInst` by full
signature + type arguments, fixing `n661`), and the green test run:
  * `run_tests.py`: 597 passed, 0 failed, 0 skipped (592 + n660, n661, n661b, n662, n663)
  * `tools/check_sync.py`: in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`)
  * `tools/run_repl_tests.py`: 34 REPL tests, 0 failed (32 + n659b, n664)

base: branch `dev-template` (`8bf1b1c` + patches through `tmpl-12c-fix-generic-explicit`, docs at rev 168).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-t12bc-confirm",
          title="docs confirmation of tmpl-12b-type-conv (D20) and tmpl-12c-fix-generic-explicit (rev 169)",
          requires=["tmpl-12c-fix-generic-explicit"])

p.edit("ARCHITECTURE.md", "bump Revision 168 -> 169 and note genericInstKey / explicit f[T](x) rule",
"""# Nash — Architecture

**Revision 168** (2026-12-21). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.
""",
"""# Nash — Architecture

**Revision 169** (2026-12-21). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.
""")

p.edit("ARCHITECTURE.md", "section 6.2 & 10.8: note type-alias conversion rewrite (D20) and genericInstKey caching",
"""| generic instantiation | statement wrapped in `skGroup [instances…, original]` |
""",
"""| generic instantiation | statement wrapped in `skGroup [instances…, original]` |
| type-name conversion `F(x)` / `T(x)` (D20) | callee rewritten to the builtin conversion name (`int`, `float`, `bool`, sized numbers) when the type name is not an object or symbol |
""")

p.edit("ARCHITECTURE.md", "section 10 item 8: note explicit f[T](x) and genericInstKey",
"""8. Instances of generic procs are defined as global procs with the **same name** as the template; overload
   resolution relies on `sigKey` to avoid duplicates.
""",
"""8. Instances of generic procs are defined as global procs with the **same name** as the template; implicit overload
   resolution relies on `sigKey` to avoid duplicates, while explicit `f[T](x)` skips non-generic / prior-instance
   candidates and `instantiateGenericProc` caches instances in `tmpl.procInst` by `genericInstKey` (parameter `sigKey` + return type + type arguments).
""")

p.edit("docs/DECISIONS.md", "append D20 and explicit generic proc instantiation rows (rev 169)",
"""| (rev 167, section 25 round T12, D19) A `typedesc` parameter of a template takes a TYPE expression (`mk(int, a)`, `mk(seq[string], xs, ...)`, `m.Type`): `tmplTypedescType` reads the argument with `exprToType` (the resolver of `f[int](x)`), the parameter name is bound as a type name with `bindTypeParams` (the T7 mechanism, in `bindTemplateGenerics`) while the call is picked, its arguments checked and its expansion checked, and the argument tokens are ALSO pasted at each use of the parameter, like an `untyped` one; a default (`T: typedesc = float`) is allowed | F16b (verified with the REPL of the maintainer at rev 166): Nash has no `default(T)` or `sizeof(T)` and its only type-as-value use is a conversion by a literal builtin name, so the binding needs no new value kind (the rule of 25.5 would have dropped the round); the binding gives `T` in the other parameter types and in the result type, the paste makes `T(x)` the call `float(x)`; 07 and 11 need no change (`typedesc` is an ordinary type name there) | `T(x)` works only where `float(x)` would, that is for a builtin type name: not for a type alias and not for a type bound by `bindTypeParams` outside a template (`F(3)` after `type F = float` and `T(x)` in a generic proc fail with `Undeclared identifier`: the `tc.types` branch of the `ekCall` path in 10 builds objects only; no round); no `default(T)` / `sizeof(T)`; a value is a TypeError, among overloads it does not match; a type scores +2 against `untyped` +1; a `:` block cannot go to a typedesc parameter; a caller's type with the name of the parameter is shadowed during the expansion (as in T7) |
""",
"""| (rev 167, section 25 round T12, D19) A `typedesc` parameter of a template takes a TYPE expression (`mk(int, a)`, `mk(seq[string], xs, ...)`, `m.Type`): `tmplTypedescType` reads the argument with `exprToType` (the resolver of `f[int](x)`), the parameter name is bound as a type name with `bindTypeParams` (the T7 mechanism, in `bindTemplateGenerics`) while the call is picked, its arguments checked and its expansion checked, and the argument tokens are ALSO pasted at each use of the parameter, like an `untyped` one; a default (`T: typedesc = float`) is allowed | F16b (verified with the REPL of the maintainer at rev 166): Nash has no `default(T)` or `sizeof(T)` and its only type-as-value use is a conversion by a literal builtin name, so the binding needs no new value kind (the rule of 25.5 would have dropped the round); the binding gives `T` in the other parameter types and in the result type, the paste makes `T(x)` the call `float(x)`; 07 and 11 need no change (`typedesc` is an ordinary type name there) | superseded on `T(x)` / `F(x)` by D20 (rev 169); no `default(T)` / `sizeof(T)`; a value is a TypeError, among overloads it does not match; a type scores +2 against `untyped` +1; a `:` block cannot go to a typedesc parameter; a caller's type with the name of the parameter is shadowed during the expansion (as in T7) |
| (rev 169, section 25 follow-up T12b, D20) In the `ekCall` path of 10, a plain identifier callee in `tc.types` that is not a symbol in scope and not already a conversion name, whose resolved type matches `int`, `float`, `bool` or one of the sized numeric types, is rewritten in place to that builtin conversion identifier (`F(3)` -> `float(3)`, `T(x)` -> `int(x)`) | closes the D19 gap so `type F = float; F(3)`, `proc conv[T](x: int): T = T(x)` and `conv(F, 3)` on a `typedesc` template work like Nim without touching `09` or the VM (R9) | types without a conversion builtin (`string`, `seq`, `enum`, ...) are untouched; a variable or proc of the same name shadows the type conversion |
| (rev 169, `tmpl-12c-fix-generic-explicit`) An explicit generic proc call `f[T](x)` (`tc.explicitName == name`) skips non-generic / prior-instance candidates in `userProcAccepts`, requires `explicitTypeArgs.len == names.len` in `inferGenericCall`, and `instantiateGenericProc` caches and reuses slots in `tmpl.procInst` by `genericInstKey` (`sigKey` + return type + type arguments) | `sigKey` keys only parameter types, so `conv[float](3)` registered `conv(int): float` with `sigKey` `"int;"`, which hijacked `conv[int](4)` in `userProcAccepts` (`dupe = true`) and returned `4.0`; caching by full generic key also avoids re-instantiating repeated `conv[float](...)` calls | an explicit `f[T1, T2](...)` with the wrong type-argument count fails cleanly instead of slicing extra type arguments |
""")

p.edit("docs/FEATURE_NOTES.md", "update Templates typedesc note for D20 type-alias / bound-type conversions",
"""and the tokens are also pasted where `T` is written, so `T(x)` is `float(x)` for `float`; a default is allowed, a value is a TypeError, a type beats `untyped` in an overload; there is no `default(T)` / `sizeof(T)` in Nash and `T(x)` works only for a builtin type name. REPL: highlight,""",
"""and the tokens are also pasted where `T` is written, so `T(x)` converts `x` for `int`, `float`, `bool` and the sized numbers — including through a type alias (`type F = float; F(3)`) or a generic parameter (`proc conv[T](x: int): T = T(x)`, rev 169, D20); a default is allowed, a value is a TypeError, a type beats `untyped` in an overload; there is no `default(T)` / `sizeof(T)` in Nash. REPL: highlight,""")

p.edit("docs/LIMITATIONS.md", "update typedesc conversion note and planned order after D20 (rev 169)",
"""A `typedesc` parameter (rev 167, round T12) takes a type (`mk(int, a)`) and is bound as a type name AND pasted: `T(x)` works only where `float(x)` would (a builtin type name, not a type alias; `default(T)` and `sizeof(T)` do not exist in Nash), a value for it is a TypeError and a `:` block cannot go to it.""",
"""A `typedesc` parameter (rev 167, round T12; follow-up D20, rev 169) takes a type (`mk(int, a)`) and is bound as a type name AND pasted: `T(x)` and `F(x)` convert like their builtin for `int`, `float`, `bool` and the sized numbers (including type aliases and generic parameters; no other type is callable like that, and `default(T)` / `sizeof(T)` do not exist in Nash), a value for it is a TypeError and a `:` block cannot go to it.""")

p.edit("docs/LIMITATIONS.md", "remove completed optional F(x)/T(x) item from Planned order",
"""Planned order (language side): sections 18–24 and templates T1–T9 (section 25) are done (T10 included); T11 (`do:`, rev 162, confirmed green at rev 163) and T12 (`typedesc`, rev 167, confirmed green at rev 168) are done; no further round of section 25 is planned (optional, its own decision: make `F(x)` for a type alias and `T(x)` for a bound type name a conversion, in the `ekCall` path of 10 and `checkBuiltinCall` of 09; `docs/roadmaps/25-templates.md`).""",
"""Planned order (language side): sections 18–24 and templates T1–T12 including follow-up T12b/T12c (`F(x)` / `T(x)` conversions, D20, rev 169) are done; section 25 is complete.""")

p.edit("docs/STATUS.md", "add latest verified state for T12 / T12b / T12c (rev 169) and update work board",
"""T9 `tmpl-9-constraint` (rev 159, confirmed rev 160), latest verified state: `run_tests.py` 563 passed, 0 failed, 0 skipped (555 + n620-n626 and n624b; n606 is rewritten); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 31 tests, 0 failed (30 + n627); the note of `check_sync.py` lists only `false`, `true`.""",
"""T12 + T12b + T12c (`tmpl-12-typedesc`, `tmpl-12b-type-conv`, `tmpl-12c-fix-generic-explicit`, confirmed rev 169), latest verified state: `run_tests.py` 597 passed, 0 failed, 0 skipped (592 + n660, n661, n661b, n662, n663); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`); `run_repl_tests.py` 34 tests, 0 failed (32 + n659b, n664).

T12 `tmpl-12-typedesc` (rev 167, confirmed rev 168), earlier verified state: `run_tests.py` 592 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 32 tests, 0 failed.

T11 `tmpl-11-do-block` + follow-ups (`tmpl-11b-do-highlight`, `tmpl-11c-do-tab-manual`, confirmed rev 163/166), earlier verified state: `run_tests.py` 582 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 32 tests, 0 failed.

T10 `tmpl-10-varargs` (rev 161), earlier verified state: `run_tests.py` 572 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 32 tests, 0 failed.

T9 `tmpl-9-constraint` (rev 159, confirmed rev 160), earlier verified state: `run_tests.py` 563 passed, 0 failed, 0 skipped (555 + n620-n626 and n624b; n606 is rewritten); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 31 tests, 0 failed (30 + n627); the note of `check_sync.py` lists only `false`, `true`.""")

p.edit("docs/STATUS.md", "update completed language features and section 25 work board row",
"""untyped lambdas, `mitems`/`mpairs`/`mvalues`, command-call syntax (`foo a, b`), multi-name declarations (`var a, b: int`), unnamed `break` that leaves loops only, `when isMainModule:`, Nim-style templates (`template`, `{.inject.}` / `{.gensym.}` / `{.dirty.}`, block arguments, generic templates `[T]`).""",
"""untyped lambdas, `mitems`/`mpairs`/`mvalues`, command-call syntax (`foo a, b`), multi-name declarations (`var a, b: int`), unnamed `break` that leaves loops only, `when isMainModule:`, Nim-style templates (`template`, `{.inject.}` / `{.gensym.}` / `{.dirty.}`, `:` and `do:` block arguments, generic templates `[T]` with constraints, `varargs[untyped]`, `typedesc` parameters, `F(x)` / `T(x)` type-name conversions).""")

p.edit("docs/STATUS.md", "mark T12b / T12c done on the work board",
"""T12 `tmpl-12-typedesc` done (rev 167, confirmed green at rev 168: 592 tests, 32 REPL tests, check_sync 49/384/390; 10 and 22); no further round of section 25 is planned (optional: `F(x)` / `T(x)` as a conversion); state per round: 25.7 |""",
"""T12 `tmpl-12-typedesc` done (rev 167, confirmed green at rev 168: 592 tests, 32 REPL tests); T12b `tmpl-12b-type-conv` (D20: `F(x)` / `T(x)` conversions) + T12c `tmpl-12c-fix-generic-explicit` done and confirmed green at rev 169 (597 tests, 34 REPL tests, check_sync 49/384/390; 10 and 22); section 25 finished; state per round: 25.7 |""")

p.edit("docs/TESTING.md", "index tests n659b, n660-n664 and n661b",
"""n658 (error) an unknown type name, n659 (error) a `:` block for a typedesc parameter.

---""",
"""n658 (error) an unknown type name, n659 (error) a `:` block for a typedesc parameter, n659b REPL transcript (`?mk` signature of a `typedesc` template). n660-n664 + n661b (follow-up T12b `tmpl-12b-type-conv` + fix T12c `tmpl-12c-fix-generic-explicit`, D20; 597 tests and 34 REPL tests green at rev 169): n660 conversion through type aliases (`type F = float; type Id = int`), n661 `T(x)` in a generic proc where `T` appears only in the return type (`conv[float](3)`, `conv[int](4)`), n661b repeated and distinct explicit generic proc instantiations (`conv[float]`, `conv[int]`, `conv[float]` reusing its slot, `conv[bool]`), n662 conversion through an alias of a sized integer (`type Small = int8`), n663 a `typedesc` template called with a type alias (`conv(F, 3)`), n664 REPL transcript (`type F = float; echo F(3)`).

---""")

p.edit("docs/roadmaps/25-templates.md", "update 25.4 typedesc row for D20",
"""| `typedesc` parameter `template mk(T: typedesc, name: untyped)`, `mk(int, a)` | yes: the argument is a type, bound as a type name and pasted; a default is allowed; no `default(T)` / `sizeof(T)`; `T(x)` only for a builtin type name (D19) | T12 |""",
"""| `typedesc` parameter `template mk(T: typedesc, name: untyped)`, `mk(int, a)` | yes: the argument is a type, bound as a type name and pasted; a default is allowed; `T(x)` and `F(x)` convert for `int`, `float`, `bool` and sized numbers, incl. aliases and generic params (D19, D20); no `default(T)` / `sizeof(T)` | T12, T12b/c |""")

p.edit("docs/roadmaps/25-templates.md", "add T12b + T12c row to 25.7 status board",
"""| T12 | `tmpl-12-typedesc` | done, green (rev 167, confirmed rev 168; base: the pack of rev 166): 592 passed, 0 failed, 0 skipped; 32 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`); expected output written by hand; D19 | n650-n659 (tests/new; n657-n659 are error tests) | 10, 22 (07 and 11 unchanged); 25.5 |""",
"""| T12 | `tmpl-12-typedesc` | done, green (rev 167, confirmed rev 168; base: the pack of rev 166): 592 passed, 0 failed, 0 skipped; 32 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`); expected output written by hand; D19 | n650-n659 (tests/new; n657-n659 are error tests) | 10, 22 (07 and 11 unchanged); 25.5 |
| T12b + T12c | `tmpl-12b-type-conv` + `tmpl-12c-fix-generic-explicit` | done, green (confirmed rev 169): 597 passed, 0 failed, 0 skipped; 34 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`); D20 | n660-n663, n661b (tests/new), n659b, n664 (REPL transcripts) | 10 (`ekCall` alias/bound-type conversion rewrite + explicit `f[T](x)` candidate filter & `genericInstKey` cache), 22; 25.9 |""")

p.edit("docs/roadmaps/25-templates.md", "add T12b + T12c note at top of 25.9",
"""### 25.9 Notes for the next sessions (rounds fill this in)

* **T12 (rev 167, `tmpl-12-typedesc`;""",
"""### 25.9 Notes for the next sessions (rounds fill this in)

* **T12 follow-up (`tmpl-12b-type-conv` + `tmpl-12c-fix-generic-explicit`, confirmed green at rev 169: 597 passed, 0 failed, 0 skipped; 34 REPL tests, 0 failed; check_sync 49 / 384 / 390).** (1) D20 (`tmpl-12b-type-conv`): in `of ekCall:` (10), an `ekIdent` callee in `tc.types` that is not a symbol in scope and not already in `convNames`, whose `NType` satisfies `sameType` with `int`, `float`, `bool` or one of the sized numeric types (`byte` .. `float64`), is rewritten to that builtin identifier before `checkBuiltinCall` runs; manual (22) limits updated; tests n660-n663 and REPL transcripts n659b (`?mk` of a `typedesc` template, closing T12 note 6) and n664 (`type F = float; echo F(3)`). (2) Bug found by n661 and fixed (`tmpl-12c-fix-generic-explicit`, 10): `proc conv[T](x: int): T = T(x)` called as `conv[float](3)` then `conv[int](4)` printed `4.0` because `conv[float]` registered as a global overload with `sigKey` = `"int;"` (parameter types only), and on `conv[int](4)` `userProcAccepts` collected non-generic `cands` first, accepted `conv(int): float` and dropped the `conv[int]` generic candidate via `dupe = true` (`sigKey` match). Now when `tc.explicitName == name`, `userProcAccepts` skips non-generic / prior-instance `cands`, `inferGenericCall` requires `explicitTypeArgs.len == names.len`, and `instantiateGenericProc` keys `tmpl.procInst` by `genericInstKey` (`sigKey` + return type + type arguments) to reuse existing slots without duplicate definitions (tested by n661b). Section 25 is complete.
* **T12 (rev 167, `tmpl-12-typedesc`;""")

p.edit("docs/HISTORY.md", "append Rev 169 entry",
"""* **Rev 168** (2026-12-21), `docs-t12-confirm` (docs only): round T12 confirmed green by the maintainer: `run_tests.py` 592 passed, 0 failed, 0 skipped (582 + n650-n659); `run_repl_tests.py` 32 REPL tests, 0 failed; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`). Every hand-computed expected output held on the first run, including the risks named in the hand-off (`int(0)`, `which(5)` not matching the typedesc overload, the default value, an object type). Docs: the Revision line of `ARCHITECTURE.md` (it said 161 while the history had reached 166; it is 168 now), this entry and rev 167, D19 (DECISIONS), the lists of what is not supported (FEATURE_NOTES, LIMITATIONS, roadmap 25.1 and 25.6), roadmap 25.5, 25.7 and 25.9, STATUS, TESTING. No code change.""",
"""* **Rev 168** (2026-12-21), `docs-t12-confirm` (docs only): round T12 confirmed green by the maintainer: `run_tests.py` 592 passed, 0 failed, 0 skipped (582 + n650-n659); `run_repl_tests.py` 32 REPL tests, 0 failed; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`). Every hand-computed expected output held on the first run, including the risks named in the hand-off (`int(0)`, `which(5)` not matching the typedesc overload, the default value, an object type). Docs: the Revision line of `ARCHITECTURE.md` (it said 161 while the history had reached 166; it is 168 now), this entry and rev 167, D19 (DECISIONS), the lists of what is not supported (FEATURE_NOTES, LIMITATIONS, roadmap 25.1 and 25.6), roadmap 25.5, 25.7 and 25.9, STATUS, TESTING. No code change.
* **Rev 169** (2026-12-21), `tmpl-12b-type-conv` + `tmpl-12c-fix-generic-explicit` + `docs-t12bc-confirm`: section 25 follow-up D20 (`tmpl-12b-type-conv`, 10 and 22): a type name in `tc.types` (type alias, generic parameter, `typedesc`) that is not a symbol in scope and whose type is `int`, `float`, `bool` or a sized numeric type is rewritten in `ekCall` to that builtin conversion name (`F(3)` -> `float(3)`, `T(x)` -> `int(x)`). The first run failed on n661 (`conv[int](4)` printed `4.0`): `conv[float](3)` had registered a global overload with `sigKey` `"int;"`, which hijacked `conv[int](4)` in `userProcAccepts`. Fixed by `tmpl-12c-fix-generic-explicit` (10): an explicit generic call (`tc.explicitName == name`) skips non-generic / prior-instance candidates in `userProcAccepts`, requires exact `explicitTypeArgs.len` in `inferGenericCall`, and caches/reuses instances in `tmpl.procInst` by `genericInstKey` (`sigKey` + return type + type arguments). Confirmed green by the maintainer: `run_tests.py` 597 passed, 0 failed, 0 skipped (592 + n660, n661, n661b, n662, n663); `run_repl_tests.py` 34 REPL tests, 0 failed (32 + n659b, n664); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`).""")

p.run()
