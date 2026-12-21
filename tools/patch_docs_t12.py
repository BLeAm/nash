#!/usr/bin/env python3
"""
Docs-only patch for round T12 (`tmpl-12-typedesc`, D19): records the round (rev 167, `tools/patch_tmpl12.py`) and its confirmation
by the maintainer (rev 168: run_tests.py 592 passed, 0 failed, 0 skipped; 32 REPL tests, 0 failed; check_sync 49 / 384 / 390).
Run from the repository root:  python3 tools/patch_docs_t12.py --dry-run   then without the flag.
No code change. Base: the docs of the pack at rev 166 (arch.txt).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-t12-confirm",
          title="docs: round T12 (typedesc parameters, D19) done and confirmed green (revs 167, 168)",
          requires=[])

ARCH = "ARCHITECTURE.md"
HIST = "docs/HISTORY.md"
DEC = "docs/DECISIONS.md"
FEAT = "docs/FEATURE_NOTES.md"
LIM = "docs/LIMITATIONS.md"
STAT = "docs/STATUS.md"
TEST = "docs/TESTING.md"
RM = "docs/roadmaps/25-templates.md"

# ------------------------------------------------------------------ ARCHITECTURE.md ------------------------------------------------
p.edit(ARCH, "Revision line (it said 161 while the history had reached 166; the last entry is now 168)",
"**Revision 161** (2026-12-21).",
"**Revision 168** (2026-12-21).")

# ------------------------------------------------------------------ HISTORY.md ------------------------------------------------------
p.edit(HIST, "history: revs 167 and 168 at the end",
'''a REPL transcript for the Tab rule (n649b) waits for an example `.repl` file.
''',
'''a REPL transcript for the Tab rule (n649b) waits for an example `.repl` file.
* **Rev 167** (2026-12-21), `tmpl-12-typedesc` (roadmap 25, round T12, D19; patch `tools/patch_tmpl12.py`; base: the pack of rev 166; NOT run by the author, nothing was compiled in the session; decided and built in one chat): `typedesc` parameters of templates, `template mk(T: typedesc, name: untyped, v: T)` called as `mk(int, a, 5)`. 10 and 22 only (07 and 11 unchanged: `typedesc` is an ordinary type name for the parser and `tmplSigKey` registers the template). F16b was closed first, with the REPL of the maintainer: Nash has no `default(T)` or `sizeof(T)`, and its only type-as-value use is a conversion by a literal builtin name, so no new value kind was needed. In 10: `tmplIsTypedesc`, `tmplHasTypedesc`; `tmplTypedescType` (the argument tokens are parsed and read as a type with `exprToType`, the resolver of `f[int](x)`); `bindTemplateGenerics` binds the generic names AND the names of the typedesc parameters (`bindTypeParams`; an argument, or the default value); `matchTemplateCand` binds for such a template (an error there means "does not match") and scores a type argument +2 against `untyped` +1; `expandTemplateStmts` checks the argument as a type and still pastes its tokens at each use of the parameter (so `T(x)` is `float(x)`); `tmplSigKey` has the part `typedesc;`. The manual (22): a paragraph in the Templates part and the limits note. Tests n650-n659 (n657-n659 are error tests). Docs of this round are in rev 168.
* **Rev 168** (2026-12-21), `docs-t12-confirm` (docs only): round T12 confirmed green by the maintainer: `run_tests.py` 592 passed, 0 failed, 0 skipped (582 + n650-n659); `run_repl_tests.py` 32 REPL tests, 0 failed; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`). Every hand-computed expected output held on the first run, including the risks named in the hand-off (`int(0)`, `which(5)` not matching the typedesc overload, the default value, an object type). Docs: the Revision line of `ARCHITECTURE.md` (it said 161 while the history had reached 166; it is 168 now), this entry and rev 167, D19 (DECISIONS), the lists of what is not supported (FEATURE_NOTES, LIMITATIONS, roadmap 25.1 and 25.6), roadmap 25.5, 25.7 and 25.9, STATUS, TESTING. No code change.
''')

# ------------------------------------------------------------------ DECISIONS.md ----------------------------------------------------
p.edit(DEC, "decisions: D19 row after D18",
'''no `do (a, b):`, no block in an expression, one block per call |
''',
'''no `do (a, b):`, no block in an expression, one block per call |
| (rev 167, section 25 round T12, D19) A `typedesc` parameter of a template takes a TYPE expression (`mk(int, a)`, `mk(seq[string], xs, ...)`, `m.Type`): `tmplTypedescType` reads the argument with `exprToType` (the resolver of `f[int](x)`), the parameter name is bound as a type name with `bindTypeParams` (the T7 mechanism, in `bindTemplateGenerics`) while the call is picked, its arguments checked and its expansion checked, and the argument tokens are ALSO pasted at each use of the parameter, like an `untyped` one; a default (`T: typedesc = float`) is allowed | F16b (verified with the REPL of the maintainer at rev 166): Nash has no `default(T)` or `sizeof(T)` and its only type-as-value use is a conversion by a literal builtin name, so the binding needs no new value kind (the rule of 25.5 would have dropped the round); the binding gives `T` in the other parameter types and in the result type, the paste makes `T(x)` the call `float(x)`; 07 and 11 need no change (`typedesc` is an ordinary type name there) | `T(x)` works only where `float(x)` would, that is for a builtin type name: not for a type alias and not for a type bound by `bindTypeParams` outside a template (`F(3)` after `type F = float` and `T(x)` in a generic proc fail with `Undeclared identifier`: the `tc.types` branch of the `ekCall` path in 10 builds objects only; no round); no `default(T)` / `sizeof(T)`; a value is a TypeError, among overloads it does not match; a type scores +2 against `untyped` +1; a `:` block cannot go to a typedesc parameter; a caller's type with the name of the parameter is shadowed during the expansion (as in T7) |
''')

# ------------------------------------------------------------------ FEATURE_NOTES.md ------------------------------------------------
p.edit(FEAT, "feature notes: typedesc is no longer unsupported",
'''a typed `varargs[T]`, `typedesc`, template operators.''',
'''a typed `varargs[T]`, template operators.''')
p.edit(FEAT, "feature notes: typedesc sentence after the generic templates",
'''a violation is a TypeError and, with overloads, "does not match". REPL: highlight''',
'''a violation is a TypeError and, with overloads, "does not match". `typedesc` parameters (rev 167, round T12): `template mk(T: typedesc, name: untyped, v: T)` is called with a TYPE (`mk(int, a, 5)`, `mk(seq[string], xs, ...)`); `T` is bound as a type name for the call (so it works in the other parameter types, in the result type and in the body) and the tokens are also pasted where `T` is written, so `T(x)` is `float(x)` for `float`; a default is allowed, a value is a TypeError, a type beats `untyped` in an overload; there is no `default(T)` / `sizeof(T)` in Nash and `T(x)` works only for a builtin type name. REPL: highlight''')

# ------------------------------------------------------------------ LIMITATIONS.md -------------------------------------------------
p.edit(LIM, "limitations: typedesc moves from the unsupported list to a note",
'''`typedesc` parameters, template operators. A `do:` block''',
'''template operators. A `typedesc` parameter (rev 167, round T12) takes a type (`mk(int, a)`) and is bound as a type name AND pasted: `T(x)` works only where `float(x)` would (a builtin type name, not a type alias; `default(T)` and `sizeof(T)` do not exist in Nash), a value for it is a TypeError and a `:` block cannot go to it. A `do:` block''')
p.edit(LIM, "limitations: planned order after T12",
'''T11 (`do:`, rev 162, confirmed green at rev 163) is done; next is the optional template follow-up round T12 (`docs/roadmaps/25-templates.md`).''',
'''T11 (`do:`, rev 162, confirmed green at rev 163) and T12 (`typedesc`, rev 167, confirmed green at rev 168) are done; no further round of section 25 is planned (optional, its own decision: make `F(x)` for a type alias and `T(x)` for a bound type name a conversion, in the `ekCall` path of 10 and `checkBuiltinCall` of 09; `docs/roadmaps/25-templates.md`).''')

# ------------------------------------------------------------------ STATUS.md -------------------------------------------------------
p.edit(STAT, "status: files of round T12",
'''T7: 04, 07, 10, 21, 22; T8: 10, 22 |''',
'''T7: 04, 07, 10, 21, 22; T8: 10, 22; T12: 10, 22 |''')
p.edit(STAT, "status: T12 done, no next round",
'''07 only); next: T12 (a candidate); state per round: 25.7 |''',
'''07 only); T12 `tmpl-12-typedesc` done (rev 167, confirmed green at rev 168: 592 tests, 32 REPL tests, check_sync 49/384/390; 10 and 22); no further round of section 25 is planned (optional: `F(x)` / `T(x)` as a conversion); state per round: 25.7 |''')

# ------------------------------------------------------------------ TESTING.md ------------------------------------------------------
p.edit(TEST, "testing: n650-n659",
'''n649 (error) `a + 2 do:`.
''',
'''n649 (error) `a + 2 do:`. n650-n659 (round T12, `typedesc` parameters; expected output written by hand; all passed on the first run, 592 tests and 32 REPL tests green at rev 168): n650 a declaration template with `v: T` for int, string, seq[int] and float, n651 `T` as the result type and `T(0)`, n652 a `typedesc` overload beats `untyped` for a type and does not match a value, n653 `T(x)` pasted as `float(x)` / `int(x)`, n654 a default `typedesc = float`, n655 a user object type as the argument (`T(x: 1, y: 2)`), n656 two typedesc parameters and two expansions in one scope, n657 (error) a value for a typedesc parameter, n658 (error) an unknown type name, n659 (error) a `:` block for a typedesc parameter.
''')

# ------------------------------------------------------------------ roadmaps/25-templates.md ----------------------------------------
p.edit(RM, "25.5: T12 is done",
'''* **T12 — `tmpl-12-typedesc` (a CANDIDATE: decide before opening the round; it may be dropped).** F16b.''',
'''* **T12 — `tmpl-12-typedesc` (DONE: decided and built in one session, rev 167, D19; confirmed green at rev 168; see 25.9 for what differs from this plan).** F16b (closed: Nash has no `default(T)` / `sizeof(T)`; the only gap is `T(x)` for a bound name, see D19).''')
p.edit(RM, "25.1 / limits: a feature row for typedesc and the unsupported row",
'''| `bind`, `mixin`, `varargs[untyped]`, `typedesc`, template operators, `when` in a body, `static`, macros, `quote do:` | NOT supported: a clear error. `varargs[untyped]` works since T10 (rev 161); planned (25.5): `typedesc` in T12 (a candidate). Macros, `quote do:`, `bind`, `mixin`, template operators, `when` and `static` in a body have no round | — |''',
'''| `typedesc` parameter `template mk(T: typedesc, name: untyped)`, `mk(int, a)` | yes: the argument is a type, bound as a type name and pasted; a default is allowed; no `default(T)` / `sizeof(T)`; `T(x)` only for a builtin type name (D19) | T12 |
| `bind`, `mixin`, template operators, `when` in a body, `static`, macros, `quote do:` | NOT supported: a clear error. `varargs[untyped]` works since T10 (rev 161) and `typedesc` since T12 (rev 167). Macros, `quote do:`, `bind`, `mixin`, template operators, `when` and `static` in a body have no round | — |''')
p.edit(RM, "25.x: the list of unsupported things (item 3)",
'''`when` inside a template body (only `when isMainModule:` exists, section 22), `varargs[untyped]`, `typedesc` parameters, template operators''',
'''`when` inside a template body (only `when isMainModule:` exists, section 22), template operators''')
p.edit(RM, "25.x: item 3, what was added later",
'''Generic templates were added in round T7 (rev 153, D14).''',
'''Generic templates were added in round T7 (rev 153, D14), `varargs[untyped]` in T10 (rev 161, D17) and `typedesc` parameters in T12 (rev 167, D19).''')
p.edit(RM, "25.6: T12 row of the size table",
'''| T12 | unknown | `typedesc` (a candidate) | decide first; small if it reuses `bindTypeParams` |''',
'''| T12 | small | `typedesc` (done, rev 167) | one session; reused `bindTypeParams`, 10 and 22 only |''')
p.edit(RM, "25.7: T12 row of the state table",
'''| T12 | `tmpl-12-typedesc` | candidate (rev 155); decide before opening | n650-n659 reserved | 10, 11, 22, docs; 25.5 |''',
'''| T12 | `tmpl-12-typedesc` | done, green (rev 167, confirmed rev 168; base: the pack of rev 166): 592 passed, 0 failed, 0 skipped; 32 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`); expected output written by hand; D19 | n650-n659 (tests/new; n657-n659 are error tests) | 10, 22 (07 and 11 unchanged); 25.5 |''')
p.edit(RM, "25.8: the prompt for T12 no longer waits for a decision",
'''`T12` (`tmpl-12-typedesc`; only after the decision of 25.5)''',
'''`T12` (`tmpl-12-typedesc`, done at rev 167)''')
p.edit(RM, "25.9: hand-off note of T12 (newest first)",
'''* **T11 follow-up 2 (rev 165, `tmpl-11c-do-tab-manual`; confirmed green at rev 166:''',
'''* **T12 (rev 167, `tmpl-12-typedesc`; base: the pack of rev 166, 10 and 22 as of T11 follow-up 2; confirmed green by the maintainer at rev 168: 592 passed, 0 failed, 0 skipped (582 + n650-n659), 32 REPL tests, check_sync 49 / 384 / 390; every hand-computed expected output held on the first run).** (1) F16b was closed with the REPL of the maintainer, not with a grep: `default(int)` gives `Undeclared identifier 'default'`; `sizeof` is in `src/` only as a Nim debug line (`when defined(nashSizeofVal)`, 05); `float(x)` works; `F(3)` after `type F = float` and `T(x)` with a name bound by `bindTypeParams` (generic proc) fail with `Undeclared identifier`. So the only type-as-value use is a conversion by a literal builtin name and T12 needed no new value kind: the round was not dropped. (2) DECISION D19, which differs from the wording of 25.5 in one point: the name is bound (`bindTypeParams`) AND the argument tokens are pasted at every use of the parameter, like an `untyped` one. The binding gives `T` in the other parameter types and in the result type, the paste makes `T(x)` the call `float(x)`. 07 reads `typedesc` as an ordinary type name (`tnNamed`) and 11 registers a template through `tmplSigKey`, so neither changed. (3) What changed, all in 10: `tmplIsTypedesc`, `tmplHasTypedesc`; `tmplTypedescType` (parses the argument tokens, `exprToType`, appends `(argument 'T' of template 'mk' must be a type)` to the error); `bindTemplateGenerics` collects the generic names AND the typedesc names (an argument, or the default value through `tmplDefaultTokens`; a `:` block or a missing argument is left to `expandTemplateStmts`); `matchTemplateCand` binds for a template with a typedesc parameter (an error there is "does not match") and scores a type +2; `expandTemplateStmts` checks the argument as a type and pastes it; `tmplSigKey` adds `typedesc;` (a `typedesc` and an `untyped` overload are two signatures). 22: a paragraph in the Templates part and the limits note. (4) Behaviour: a default is allowed; `T(x)` works only where `float(x)` would (a builtin type name; not a type alias, not `seq[int](x)`); no `default(T)` / `sizeof(T)`; a `:` block cannot go to a typedesc parameter (n659); a caller's type with the name of the parameter is shadowed during the expansion, as in T7. (5) Tests n650-n659 (TESTING). The risks named in the hand-off held: `int(0)` / `int(7)`, `which(5)` not matching the typedesc overload (the bind error is caught in `matchTemplateCand`), the default tokens, `Point(x: 1, y: 2)`. (6) Not checked: `?name` and `:procs` should print `T: typedesc` through `tmplSigStr` (read in the source, no REPL transcript was written; 21 unchanged). (7) Next: no further round of section 25 is planned. Optional, its own decision: make `F(x)` (a type alias) and `T(x)` (a name bound by `bindTypeParams`, also in generic procs) a conversion: the `tc.types` branch of the `ekCall` path in 10 builds objects only, and the conversion by name is in `checkBuiltinCall` (09); send `09`, `10` and a REPL transcript of `type F = float` / `F(3)`.
* **T11 follow-up 2 (rev 165, `tmpl-11c-do-tab-manual`; confirmed green at rev 166:''')

p.run()
