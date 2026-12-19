#!/usr/bin/env python3
"""
Follow-up of round T5 (tmpl-5-decl-modules), patch tmpl-5b-probe-fix-tests:
  - FIX: the two speculative probes of T5 (`callWinsAsProc`, `matchTemplateCand`, 10) cut `tc.pendingInst` back after probing. A generic
    proc instance made during a probe is already declared (global slot, `procInst`), so dropping its statement from `pendingInst` left a
    declared but never defined proc: the real call finds the instance (an existing instance wins in `userProcAccepts`) and does not queue
    it again, so the program failed at run time. The probes now leave `pendingInst` alone (as `checkTemplateArg`, T2b, always did).
  - TESTS for the parts of T5 that had no test: generic proc + template of one name (n591b), a generic call as the argument of an
    overloaded template (n590e), defaults and numeric scoring in overloads (n590c), no matching overload (n590d), UFCS overloads (n590f),
    `import M except` (n592d, n592e), `from M import nil` (n592f, n592g), `include` in the main script (n593c), a template of one module
    that declares an exported proc in another module (n588c, n588d), a module with an explicit `*` plus a template-made `*` (n588e, n588f).
Expected: run_tests.py 522 + 14 = 536 passed.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch(
    "tmpl-5b-probe-fix-tests",
    title="T5 follow-up: keep generic instances queued by template probes, and tests for the untested parts of T5",
    requires=[],
)

# ---------------------------------------------------------------------------
# 1. src/10_typechecker_expr.nim: the probes must not drop pending generic instances
# ---------------------------------------------------------------------------
p.edit("src/10_typechecker_expr.nim", "matchTemplateCand: do not cut pendingInst back (declaration)",
"""      let snap = tc.snapshotChecker()
      let prevPend = tc.pendingInst.len
      try:
        let ax = parseExprTokens(got[i], tc.curFile, ln)""",
"""      let snap = tc.snapshotChecker()
      # INVARIANT: a generic instance made while probing is already declared; its statement must stay in `pendingInst`
      try:
        let ax = parseExprTokens(got[i], tc.curFile, ln)""")

p.edit("src/10_typechecker_expr.nim", "matchTemplateCand: do not cut pendingInst back (finally)",
"""      finally:
        tc.pendingInst.setLen(prevPend)
        tc.restoreChecker(snap)
  (true, score)""",
"""      finally:
        tc.restoreChecker(snap)
  (true, score)""")

p.edit("src/10_typechecker_expr.nim", "callWinsAsProc: do not cut pendingInst back (declaration)",
"""  let savedExplArgs = tc.explicitTypeArgs
  let prevPend = tc.pendingInst.len
  let savedLastInfo = lastCandInfo""",
"""  let savedExplArgs = tc.explicitTypeArgs
  let savedLastInfo = lastCandInfo""")

p.edit("src/10_typechecker_expr.nim", "callWinsAsProc: do not cut pendingInst back (finally)",
"""    lastCandArgs = savedLastArgs
    tc.pendingInst.setLen(prevPend)
    tc.explicitName = savedExpl""",
"""    lastCandArgs = savedLastArgs
    tc.explicitName = savedExpl""")

# ---------------------------------------------------------------------------
# 2. Tests
# ---------------------------------------------------------------------------

# n591b: a generic proc and a template share a name. Fails at run time without the fix above.
p.new_file("tests/new/n591b_tmpl_proc_generic.nash", "generic proc and template of one name",
"""proc same[T](x: T): T = x
template same(x: string, n: int): string = x & $n

echo same(4)
echo same(true)
echo same("a", 2)
""")
p.new_file("tests/new/n591b_tmpl_proc_generic.expected", "expected output for n591b",
"""4
true
a2
""")

# n590e: the argument of an overloaded template is a generic call (the overload probe checks it). Fails without the fix above.
p.new_file("tests/new/n590e_tmpl_overload_generic_arg.nash", "generic call as the argument of an overloaded template",
"""proc ident[T](x: T): T = x
template show(x: int): string = "int:" & $x
template show(x: string): string = "str:" & x

echo show(ident(21)), " ", show(ident("ab"))
""")
p.new_file("tests/new/n590e_tmpl_overload_generic_arg.expected", "expected output for n590e",
"""int:21 str:ab
""")

# n590c: a default parameter costs one point; an exact type beats a converted one
p.new_file("tests/new/n590c_tmpl_overload_defaults.nash", "overload scoring with defaults and numeric types",
"""template greet(name: string, punct: string = "!"): string = name & punct
template greet(name: string, n: int): string = name & $n
template area(x: float): string = "float"
template area(x: int): string = "int"

echo greet("a"), " ", greet("b", "?"), " ", greet("c", 3)
echo area(3), " ", area(3.5)
""")
p.new_file("tests/new/n590c_tmpl_overload_defaults.expected", "expected output for n590c",
"""a! b? c3
int float
""")

# n590d: no overload accepts the arguments
p.new_file("tests/new/n590d_tmpl_overload_nomatch_err.nash", "no overload of a template accepts the arguments",
"""# expect-error: no overload of template 'one' accepts these arguments
template one(x: int): int = x
template one(x: string): string = x
echo one(true)
""")

# n590f: UFCS call of an overloaded template (the receiver is the first argument)
p.new_file("tests/new/n590f_tmpl_ufcs_overload.nash", "UFCS call of overloaded templates",
"""template shout(s: string): string = s & "!"
template shout(n: int): string = $n & "!!"

let word = "hey"
let num = 5
echo word.shout(), " ", num.shout()
""")
p.new_file("tests/new/n590f_tmpl_ufcs_overload.expected", "expected output for n590f",
"""hey! 5!!
""")

# n592d / n592e: `import M except names` for templates
p.new_file("tests/new/n592d_tmpl_import_except.nash", "import M except: the other templates stay visible",
"""import lib/m592_extra except skipped
echo onlyHere("ok")
""")
p.new_file("tests/new/n592d_tmpl_import_except.expected", "expected output for n592d",
"""{ok}
""")
p.new_file("tests/new/n592e_tmpl_import_except_err.nash", "import M except: an excluded template is invisible",
"""# expect-error: Undeclared identifier 'skipped'
import lib/m592_extra except skipped
echo skipped("no")
""")

# n592f / n592g: `from M import nil` = qualified use only
p.new_file("tests/new/n592f_tmpl_import_nil.nash", "from M import nil: templates by qualified name",
"""from lib/m592_extra as me import nil
echo me.onlyHere("q"), " ", me.skipped("r")
""")
p.new_file("tests/new/n592f_tmpl_import_nil.expected", "expected output for n592f",
"""{q} SKIP:r
""")
p.new_file("tests/new/n592g_tmpl_import_nil_err.nash", "from M import nil: no unqualified template",
"""# expect-error: Undeclared identifier 'onlyHere'
from lib/m592_extra as me import nil
echo onlyHere("q")
""")

# n593c: `include` in the main script: private and exported templates of the included file are both visible there
p.new_file("tests/new/n593c_tmpl_include_main.nash", "include in the main script sees private templates",
"""include "lib/m593_inc"
echo incPriv(1), " ", incPub(1), " ", incCheck(4)
""")
p.new_file("tests/new/n593c_tmpl_include_main.expected", "expected output for n593c",
"""2 20 5
""")

# n588c / n588d: a template of module A declares an exported proc in module B (B has no `*` of its own)
p.new_file("tests/new/lib/m588c_prov.nash", "helper module: a declaration template",
"""template makeGetter*(n: untyped, v: int) =
  proc n*(): int = v
""")
p.new_file("tests/new/lib/m588c_user.nash", "helper module: uses an imported declaration template, has no `*` of its own",
"""import m588c_prov

proc secret(): int = 7

makeGetter(answer, 42)
""")
p.new_file("tests/new/n588c_tmpl_decl_from_import.nash", "exported proc made by an imported template",
"""import lib/m588c_user as u
echo u.answer()
""")
p.new_file("tests/new/n588c_tmpl_decl_from_import.expected", "expected output for n588c",
"""42
""")
p.new_file("tests/new/n588d_tmpl_decl_from_import_priv_err.nash", "a proc declared before the template-made `*` is private",
"""# expect-error: Undeclared proc 'secret' in module 'u'
import lib/m588c_user as u
echo u.secret()
""")

# n588e / n588f: a module with an explicit `*` AND a `*` made by a template
p.new_file("tests/new/lib/m588e_mix.nash", "helper module: explicit `*` plus a template-made `*`",
"""proc early*(): int = 1
proc hidden(): int = 99

template makeLate(n: untyped) =
  proc n*(): int = 2

makeLate(late)
""")
p.new_file("tests/new/n588e_tmpl_mixed_star.nash", "explicit and template-made exports in one module",
"""import lib/m588e_mix as mx
echo mx.early(), " ", mx.late()
""")
p.new_file("tests/new/n588e_tmpl_mixed_star.expected", "expected output for n588e",
"""1 2
""")
p.new_file("tests/new/n588f_tmpl_mixed_star_priv_err.nash", "the unmarked proc of a mixed module stays private",
"""# expect-error: Undeclared proc 'hidden' in module 'mx'
import lib/m588e_mix as mx
echo mx.hidden()
""")

p.run()
