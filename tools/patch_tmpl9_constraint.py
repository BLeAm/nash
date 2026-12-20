#!/usr/bin/env python3
"""
Round T9 of ARCHITECTURE.md section 25: `tmpl-9-constraint` (D16, finding F17).

  template twice[T: SomeInteger](x: T): T = x + x
  template dbl[T: SomeInteger | SomeFloat](x: T): T = x + x

Run from the repository root (see tools/patch_engine.py):
    git rm -q tests/new/n606_tmpl_generic_constraint.nash    # rewritten by this patch (it tested the old ParseError)
    python3 tools/patch_tmpl9_constraint.py --dry-run
    python3 tools/patch_tmpl9_constraint.py

Base: dev-template, commit 8bf1b1c (Rev 158). Code: 04, 07, 10, 21, 22.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-9-constraint",
          title="constraints on generic templates: [T: SomeInteger], [T: A | B] (roadmap 25, round T9, D16)",
          requires=[])

# ---------------------------------------------------------------- 04: the new field
p.edit("src/04_types_ast.nim", "Stmt.procTmplConstraints",
'''      procTmplGenerics: seq[string]   # `template f[T, U](...)` (07, T7): the type parameter names; NOT `procGenericNames` (that one means "generic proc, not code")
''',
'''      procTmplGenerics: seq[string]   # `template f[T, U](...)` (07, T7): the type parameter names; NOT `procGenericNames` (that one means "generic proc, not code")
      procTmplConstraints: seq[seq[string]]   # `template f[T: A | B](...)` (07, T9): one list per name of `procTmplGenerics`, empty when no name has a constraint; NOT `procGenericConstraints`
''')

# ---------------------------------------------------------------- 07: keep the constraints instead of an error
p.edit("src/07_parser.nim", "comment: a constraint is now kept",
'''    # proc, not code") and no `genericSources` entry is made. A constraint (`[T: SomeInteger]`) is not supported.
    var tmplGen: seq[string]
    if isTmplDecl and gNames.len > 0:
      for i in 0 ..< gNames.len:
        if i < gCons.len and gCons[i].len > 0:
          cfail("ParseError", "generic template parameter '" & gNames[i] & "' cannot have a constraint (not supported yet)", ln, p.file)
        for j in 0 ..< i:
''',
'''    # proc, not code") and no `genericSources` entry is made. T9 (D16): a constraint (`[T: SomeInteger]`, `[T: A | B]`) goes to
    # `procTmplConstraints` (checked by 10 once T is known); it is stored only when at least one name has one.
    var tmplGen: seq[string]
    var tmplCons: seq[seq[string]]
    if isTmplDecl and gNames.len > 0:
      var anyCons = false
      for i in 0 ..< gNames.len:
        if i < gCons.len and gCons[i].len > 0: anyCons = true
        for j in 0 ..< i:
''')
p.edit("src/07_parser.nim", "move the constraints of a template",
'''      tmplGen = gNames
      gNames = @[]
''',
'''      tmplGen = gNames
      if anyCons: tmplCons = gCons
      gNames = @[]
      gCons = @[]
''')
p.edit("src/07_parser.nim", "pass procTmplConstraints to the Stmt",
'''procTemplateId: tmplId, procTmplGenerics: tmplGen)''',
'''procTemplateId: tmplId, procTmplGenerics: tmplGen, procTmplConstraints: tmplCons)''')

# ---------------------------------------------------------------- 10: display text, signature key, the check
p.edit("src/10_typechecker_expr.nim", "tmplGenericsText + constraints in the signature key",
'''proc tmplSigKey(tc: TypeChecker, s: Stmt): string =
  for p in s.procParams:
    let tn = tmplTypeName(p)''',
'''# `[T, U: A | B]` text of the type parameters of a generic template (`?name`, error messages) (T9).
proc tmplGenericsText(names: seq[string], cons: seq[seq[string]]): string =
  var parts: seq[string]
  for i in 0 ..< names.len:
    parts.add(names[i] & (if i < cons.len and cons[i].len > 0: ": " & cons[i].join(" | ") else: ""))
  "[" & parts.join(", ") & "]"

proc tmplSigKey(tc: TypeChecker, s: Stmt): string =
  for p in s.procParams:
    let tn = tmplTypeName(p)''')
p.edit("src/10_typechecker_expr.nim", "constraints are part of the signature key",
'''      except NashCompileError: result.add(tn & ";")

proc tmplSigStr(tc: TypeChecker, t: Stmt): string =''',
'''      except NashCompileError: result.add(tn & ";")
  # T9: `[T: SomeInteger]` and `[T: SomeFloat]` are two overloads, not one signature that the second replaces
  for cs in s.procTmplConstraints:
    result.add("[" & cs.join("|") & "]")

proc tmplSigStr(tc: TypeChecker, t: Stmt): string =''')
p.edit("src/10_typechecker_expr.nim", "tmplSigStr prints the constraints",
'''  result = t.procName & (if t.procTmplGenerics.len > 0: "[" & t.procTmplGenerics.join(", ") & "]" else: "") &''',
'''  result = t.procName & (if t.procTmplGenerics.len > 0: tmplGenericsText(t.procTmplGenerics, t.procTmplConstraints) else: "") &''')
p.edit("src/10_typechecker_expr.nim", "tmplCheckConstraint (same predicate as generic procs)",
'''# Maps the call `args` onto the parameters of `t` the way `matchTemplateCand` does: (fits, token lists, given, block).''',
'''# T9 (D16, F17): does type `ty` satisfy the constraint of type parameter `name`? The predicate is `satisfiesConstraint`, the one of
# generic procs (it reads only the NType, so the names need not be bound yet). A violation is a TypeError that names the type and the
# constraint; in `matchTemplateCand` it is caught, so the overload does not match and another one can win. An unknown name is an error.
proc tmplCheckConstraint(tc: TypeChecker, t: Stmt, name: string, cons: seq[string], ty: NType, ln: int) =
  for c in cons:
    if c notin ["SomeInteger", "SomeFloat", "SomeNumber", "Ordinal"] and c notin tc.types:
      cfail("TypeError", "template '" & t.procName & "': unknown constraint '" & c & "' for type parameter '" & name & "'",
            ln, tc.curFile)
  if not tc.satisfiesConstraint(cons, ty):
    cfail("TypeError", "template '" & t.procName & "': type parameter '" & name & "' is " & $ty &
          ", which does not satisfy " & cons.join(" | "), ln, tc.curFile)

# Maps the call `args` onto the parameters of `t` the way `matchTemplateCand` does: (fits, token lists, given, block).''')
p.edit("src/10_typechecker_expr.nim", "check the constraints after the types are known",
'''            "' from the arguments (a typed argument fixes it; or write " & t.procName & "[...](...))", ln, tc.curFile)
    result.add(binds[n])
''',
'''            "' from the arguments (a typed argument fixes it; or write " & t.procName & "[...](...))", ln, tc.curFile)
    result.add(binds[n])
  for i in 0 ..< names.len:          # T9 (D16): inferred and explicit types alike
    if i < t.procTmplConstraints.len and t.procTmplConstraints[i].len > 0:
      tc.tmplCheckConstraint(t, names[i], t.procTmplConstraints[i], result[i], ln)
''')

# ---------------------------------------------------------------- 21: ?name / :procs
p.edit("src/21_repl_engine.nim", "templateSigStr prints [T: A | B]",
'''(if s.procTmplGenerics.len > 0: "[" & s.procTmplGenerics.join(", ") & "]" else: "")''',
'''(if s.procTmplGenerics.len > 0: tmplGenericsText(s.procTmplGenerics, s.procTmplConstraints) else: "")''')

# ---------------------------------------------------------------- 22: manual
p.edit("src/22_pager_manual.nim", "manual: generic templates take a constraint",
'''  result type and in the body. No constraint ([T: SomeInteger]).
''',
'''  result type and in the body. A constraint limits T: [T: SomeInteger] or
  [T: SomeInteger | SomeFloat] (SomeInteger, SomeFloat, SomeNumber,
  Ordinal, or the name of a type). A type that does not satisfy it is a
  TypeError; among several overloads it only makes that one not match.
''')
p.edit("src/22_pager_manual.nim", "manual: limits",
'''  template operator: each is an error. A generic template takes no
  constraint, and T is fixed by a typed argument or f[int](x) only (not by
''',
'''  template operator: each is an error. An unknown constraint name is an
  error. T is fixed by a typed argument or f[int](x) only (not by
''')

# ---------------------------------------------------------------- docs (Rev 159)
p.edit("ARCHITECTURE.md", "revision 159",
'''**Revision 158** (2026-12-20).''', '''**Revision 159** (2026-12-21).''')
p.edit("docs/HISTORY.md", "Rev 159 entry",
'''n619 (`echo badge(...)` in REPL); no engine change was needed.
''',
'''n619 (`echo badge(...)` in REPL); no engine change was needed.
* **Rev 159** (2026-12-21), `tmpl-9-constraint` (roadmap 25, round T9; base `8bf1b1c` + T8; NOT yet run by the maintainer): constraints on generic templates, `template f[T: SomeInteger](x: T)` and `[T: A | B]`. 04: new field `Stmt.procTmplConstraints` (NOT `procGenericConstraints`, D14). 07: the T7 ParseError `cannot have a constraint` is gone; the constraints `gCons` go to the new field (only when a name has one). 10: `tmplCheckConstraint` runs at the end of `tmplInferGenerics` for inferred and explicit (`f[int](x)`) types with `satisfiesConstraint`, the predicate of generic procs (F17); a violation is a TypeError (`type parameter 'T' is string, which does not satisfy SomeInteger`), an unknown name is a TypeError, and in `matchTemplateCand` the error means "does not match", so another overload can win; the signature key includes the constraints (`[T: SomeInteger]` and `[T: SomeFloat]` are two overloads); `tmplGenericsText` prints `[T: A | B]`. 21: `?name` / `:procs` print the constraints. Manual (22) sections 6 and 13. Tests: n606 rewritten (violated constraint, was the ParseError test), n620-n626 (n624b, n625, n626 error tests), REPL transcript n627. No VM change.
''')
p.edit("docs/STATUS.md", "T9 verified-state line",
'''T8 `tmpl-8-fmt-hygiene` + `tmpl-8b-fix-tests` (rev 157, confirmed rev 158), latest verified state:''',
'''T9 `tmpl-9-constraint` (rev 159, NOT yet run by the maintainer), expected: `run_tests.py` 563 passed, 0 failed, 0 skipped (555 + n620-n626 and n624b; n606 is rewritten); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 31 tests, 0 failed (30 + n627).

T8 `tmpl-8-fmt-hygiene` + `tmpl-8b-fix-tests` (rev 157, confirmed rev 158), earlier verified state:''')
p.edit("docs/STATUS.md", "templates row",
'''next: T9–T12; state per round: 25.7 |''',
'''T9 `tmpl-9-constraint` written (rev 159, NOT yet run by the maintainer); next: T10–T12; state per round: 25.7 |''')
p.edit("docs/LIMITATIONS.md", "constraint limit",
'''take no constraint (`[T: SomeInteger]` is a ParseError); `T` is fixed''',
'''may have a constraint (`[T: SomeInteger]`, `[T: A | B]`, rev 159: `SomeInteger`, `SomeFloat`, `SomeNumber`, `Ordinal` or a type name; a violated one is a TypeError, an unknown name too; among overloads a violated one does not match); `T` is fixed''')
p.edit("docs/LIMITATIONS.md", "planned order",
'''templates T1–T7 (section 25) are done; next are the optional template follow-up rounds T8–T12''',
'''templates T1–T9 (section 25; T9 not yet run by the maintainer) are done; next are the optional template follow-up rounds T10–T12''')
p.edit("docs/FEATURE_NOTES.md", "generic templates: constraints",
'''(the body is not substituted), no constraints.''',
'''(the body is not substituted); a constraint (`[T: SomeInteger]`, `[T: A | B]`, rev 159, round T9) is checked after `T` is known, a violation is a TypeError and, with overloads, "does not match".''')
p.edit("docs/DECISIONS.md", "D16 row",
'''| (rev 153, section 25 round T7, D14)''',
'''| (rev 159, section 25 round T9, D16) A constraint of a generic template (`[T: SomeInteger]`, `[T: A | B]`) is kept in the NEW field `Stmt.procTmplConstraints` (04), parsed by the existing `gCons` code (07), and checked in `tmplInferGenerics` (10) once the types are inferred or given, with `satisfiesConstraint`, the predicate of generic procs; the constraints are part of `tmplSigKey` | a separate field keeps `procGenericConstraints` out of 11, 15 and 21 (the reason of D14); `satisfiesConstraint` reads only the NType, so it runs before `bindTypeParams`, and the same code path serves `f[int](x)`; `matchTemplateCand` already turns any error of the bind into "does not match", so a violated constraint lets another overload win | the names are `SomeInteger`, `SomeFloat`, `SomeNumber`, `Ordinal` or a type of the checker (the list of generic procs); another name is a TypeError at the call, not at the declaration; no constraint on a type with arguments (`seq[int]`) |
| (rev 153, section 25 round T7, D14)''')
p.edit("docs/TESTING.md", "n620-n627",
'''n618b error test (block argument used inside `fmt"{body}"`), n619 REPL transcript.''',
'''n618b error test (block argument used inside `fmt"{body}"`), n619 REPL transcript. n606 and n620-n627 (round T9, constraints on generic templates; expected output written by hand, NOT yet run): n606 a float for `[T: SomeInteger]` (error test, rewritten: it tested the T7 ParseError), n620 one constraint (`SomeInteger`, `SomeFloat`, `SomeNumber`, `Ordinal`), n621 an alternative `SomeInteger | SomeFloat`, n622 type names `Cat | Dog`, n623 two overloads of one name that differ only in the constraint, n624 explicit `f[int](x)`, n624b explicit `f[string]("a")` (error test), n625 unknown constraint name (error test), n626 no overload satisfies the constraint (error test), n627 REPL transcript (`?name` shows `[T: SomeInteger]`).''')
# roadmap 25
p.edit("docs/roadmaps/25-templates.md", "D14 text: constraint now exists",
'''No constraint (`[T: SomeInteger]` is a ParseError);''',
'''No constraint in T7 (`[T: SomeInteger]` was a ParseError; T9 added it, D16);''')
p.edit("docs/roadmaps/25-templates.md", "25.4 row",
'''| yes: `T` from a typed argument or given; no constraint | T7 |''',
'''| yes: `T` from a typed argument or given; optional constraint `[T: SomeInteger]`, `[T: A | B]` (T9) | T7, T9 |''')
p.edit("docs/roadmaps/25-templates.md", "25.7 row T9",
'''| T9 | `tmpl-9-constraint` | planned (rev 155) | n620-n629 reserved | 04, 07, 10, 21, 22, docs; changes n606; 25.5 |''',
'''| T9 | `tmpl-9-constraint` | written (rev 159; base `8bf1b1c` + T8), NOT yet run by the maintainer: expected `run_tests.py` 563 passed, 0 failed, 0 skipped; 31 REPL tests, 0 failed; check_sync in sync (49 / 384 / 390) | n606 (rewritten), n620-n626, n624b (tests/new), n627 (REPL transcript) | 04 (`procTmplConstraints`), 07, 10 (`tmplCheckConstraint`, `tmplGenericsText`), 21, 22, docs; hand-off: 25.9 |''')
p.edit("docs/roadmaps/25-templates.md", "25.9 T9 hand-off",
'''* **T8 (rev 157, `tmpl-8-fmt-hygiene` + `tmpl-8b-fix-tests`''',
'''* **T9 (rev 159, `tmpl-9-constraint`, written, NOT yet run by the maintainer: expect 563 passed / 31 REPL tests / check_sync 49 / 384 / 390).** (1) F17 verified in `10_typechecker_expr.nim`: `satisfiesConstraint(tc, cons, t)` takes only the constraint names and an NType (`SomeInteger`, `SomeFloat`, `SomeNumber`, `Ordinal`, or a name in `tc.types` with `sameType`); it needs no bound names, so it runs on the inferred types before `bindTypeParams`. The parser already read `[T: A | B]` into `gCons` (07). (2) Where: 04 (`procTmplConstraints`), 07 (the header of `template`: the ParseError is gone, `gCons` is stored when a name has one), 10 (`tmplGenericsText`, `tmplSigKey` / `tmplSigStr`, `tmplCheckConstraint`, the end of `tmplInferGenerics`), 21 (`templateSigStr`), 22. (3) How: `tmplCheckConstraint` raises a TypeError for a violation and for an unknown name; `matchTemplateCand` already wraps `bindTemplateGenerics` in a try, so a violation means "does not match" and a call that no overload satisfies ends with `no overload of template ... accepts these arguments` (n626); a single candidate shows the constraint message (n606). The signature key includes the constraints so two overloads that differ only there both stay (n623). (4) Assumptions NOT verified in the sources: whether `tc.types` holds the builtin names `int` / `string`, so `[T: int | string]` is NOT tested (n622 uses user types); the REPL transcript n627 assumes `?name` prints `Signature:  template twice[T: SomeInteger](x: T): T` (the line of 21 around `colorSig(tc, templateSigStr(name, s))`) and that `echo` output is a plain line. The test `n606` is REPLACED: run `git rm -q tests/new/n606_tmpl_generic_constraint.nash` before the patch. (5) Not done: a constraint on a type with arguments, a constraint named by a type parameter of the template, and the check at the declaration (an unknown name shows at the first call). (6) Next round (`T10`, `tmpl-10-varargs`): send `10_typechecker_expr.nim` (`splitTemplateArgs`, `tmplMapArgs`, `matchTemplateCand`, `substituteTemplateBody`, `tmplSigKey`), `07_parser.nim` (how `varargs[...]` is read), `21_repl_engine.nim`, `22_pager_manual.nim` and the hand-off of T9.
* **T8 (rev 157, `tmpl-8-fmt-hygiene` + `tmpl-8b-fix-tests`''')

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n606_tmpl_generic_constraint.nash", "n606 (rewritten): a float does not satisfy SomeInteger",
'''# expect-error: does not satisfy SomeInteger
# T9: the constraint is checked once T is known (it was a ParseError in T7)
template twice[T: SomeInteger](x: T): T = x + x
echo twice(1.5)
''')
p.new_file("tests/new/n620_tmpl_constraint_one.nash", "n620 one constraint per template",
'''# T9: one constraint on the type parameter
template twice[T: SomeInteger](x: T): T = x + x
template half[T: SomeFloat](x: T): T = x / 2.0
template keep[T: SomeNumber](x: T): T = x
template same[T: Ordinal](x: T): T = x
let a = 21
echo twice(a)
echo twice(a + 1)
echo half(5.0)
echo keep(3)
echo keep(2.5)
echo same(7)
echo same(true)
''')
p.new_file("tests/new/n620_tmpl_constraint_one.expected", "n620 expected",
'''42
44
2.5
3
2.5
7
true
''')
p.new_file("tests/new/n621_tmpl_constraint_alt.nash", "n621 alternative A | B",
'''# T9: an alternative `A | B`
template dbl[T: SomeInteger | SomeFloat](x: T): T = x + x
echo dbl(4)
echo dbl(1.25)
''')
p.new_file("tests/new/n621_tmpl_constraint_alt.expected", "n621 expected",
'''8
2.5
''')
p.new_file("tests/new/n622_tmpl_constraint_types.nash", "n622 constraint with type names",
'''# T9: the names of types
type Cat = object
  name: string
type Dog = object
  name: string
template nameOf[T: Cat | Dog](x: T): string = x.name
echo nameOf(Cat(name: "tom"))
echo nameOf(Dog(name: "rex"))
''')
p.new_file("tests/new/n622_tmpl_constraint_types.expected", "n622 expected",
'''tom
rex
''')
p.new_file("tests/new/n623_tmpl_constraint_overload.nash", "n623 the constraint decides the overload",
'''# T9: two overloads that differ only in the constraint
template kind[T: SomeInteger](x: T): string = "int"
template kind[T: SomeFloat](x: T): string = "float"
echo kind(1)
echo kind(2.5)
echo kind(-3)
''')
p.new_file("tests/new/n623_tmpl_constraint_overload.expected", "n623 expected",
'''int
float
int
''')
p.new_file("tests/new/n624_tmpl_constraint_explicit.nash", "n624 explicit type argument",
'''# T9: f[int](x) is checked like an inferred type
template inc2[T: SomeInteger](x: T): T = x + 2
echo inc2[int](5)
echo inc2(6)
''')
p.new_file("tests/new/n624_tmpl_constraint_explicit.expected", "n624 expected",
'''7
8
''')
p.new_file("tests/new/n624b_tmpl_constraint_explicit_err.nash", "n624b explicit type violates the constraint",
'''# expect-error: does not satisfy SomeInteger
template inc2[T: SomeInteger](x: T): T = x + 2
echo inc2[string]("a")
''')
p.new_file("tests/new/n625_tmpl_constraint_unknown_err.nash", "n625 unknown constraint name",
'''# expect-error: unknown constraint 'Nope'
template f[T: Nope](x: T): T = x
echo f(1)
''')
p.new_file("tests/new/n626_tmpl_constraint_none_err.nash", "n626 no overload satisfies the constraint",
'''# expect-error: no overload of template 'kind' accepts these arguments
template kind[T: SomeInteger](x: T): string = "int"
template kind[T: SomeFloat](x: T): string = "float"
echo kind("a")
''')
p.new_file("tests/repl/n627_tmpl_constraint_repl.repl", "n627 REPL transcript",
'''template twice[T: SomeInteger](x: T): T = x + x
?twice
echo twice(4)
''')
p.new_file("tests/repl/n627_tmpl_constraint_repl.expected", "n627 expected",
'''~Signature: && template twice[T: SomeInteger](x: T): T
8
''')

p.run()
