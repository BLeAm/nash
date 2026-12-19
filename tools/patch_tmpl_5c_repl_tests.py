#!/usr/bin/env python3
"""
Follow-up of round T5, patch tmpl-5c-repl-tests: REPL transcript tests (tests/repl/, run by tools/run_repl_tests.py, not counted by
run_tests.py) for the REPL side of T5:
  n594c  redefinition of a template in the REPL (same signature replaces, another signature adds an overload)
  n594d  a failed line rolls back a template declared on that line (TcSnapshot mirrors curModule.ownTemplates / templates)
  n594e  a template that makes the first `*` declaration of the REPL module (promoteStarExports) leaves the session working
Tests only. Expected: tools/run_repl_tests.py reports 3 more tests, 0 failed.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch(
    "tmpl-5c-repl-tests",
    title="T5 follow-up: REPL transcript tests for template redefinition, rollback and `*` promotion",
    requires=[],
)

# n594c: same signature replaces, a new signature is an overload
p.new_file("tests/repl/n594c_tmpl_repl_redefine.repl", "REPL: redefine and overload a template",
"""echo "== first"
template tag(x: string): string = "[" & x & "]"
echo tag("a")
echo "== redefine"
template tag(x: string): string = "<" & x & ">"
echo tag("a")
echo "== overload"
template tag(k: string, x: string): string = k & ":" & x
echo tag("a"), " ", tag("k", "b")
echo "== end"
""")
p.new_file("tests/repl/n594c_tmpl_repl_redefine.expected", "expected output for n594c",
"""~== first
~[a]
~== redefine
~<a>
~== overload
~<a> k:b
~== end
""")

# n594d: the template of a failed line is gone again (without the TcSnapshot mirror of ownTemplates, `t1(1)` would still expand)
p.new_file("tests/repl/n594d_tmpl_repl_rollback.repl", "REPL: a failed line rolls back its template",
"""echo "== rollback"
template t1(x: int): int = x; echo nope
echo t1(1)
template t2(x: int): int = x + 1
echo "t2=", t2(1)
echo "== end"
""")
p.new_file("tests/repl/n594d_tmpl_repl_rollback.expected", "expected output for n594d",
"""~== rollback
~t2=2
~== end
""")
p.new_file("tests/repl/n594d_tmpl_repl_rollback.stderr", "expected stderr for n594d",
"""Undeclared identifier 'nope'
Undeclared identifier 't1'
""")

# n594e: the first `*` of the REPL module comes from a template expansion; later declarations still work
p.new_file("tests/repl/n594e_tmpl_repl_star.repl", "REPL: a template-made `*` declaration",
"""echo "== star"
template mk(n: untyped) = proc n*(): int = 5
mk(five)
echo "five=", five()
proc plain(): int = 6
echo "plain=", plain()
echo "== end"
""")
p.new_file("tests/repl/n594e_tmpl_repl_star.expected", "expected output for n594e",
"""~== star
~five=5
~plain=6
~== end
""")

p.run()
