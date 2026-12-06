#!/usr/bin/env python3
"""
proc-docstring-repl-test (rev 71, follow-up): REPL transcript test n352 for `?proc` / `:procs` with names, defaults and doc strings.
Run from the repository root:  python3 tools/patch_proc_docstring_repl_test.py --dry-run   then without the flag.
Check with:  python3 tools/run_repl_tests.py --nash <binary> --only n352
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-proc-docstring-repl-test",
          title="REPL transcript test n352: ?proc shows parameter names, defaults and doc strings",
          requires=["claude-proc-docstring"])

# base: rev 71 (claude-proc-docstring applied, 276 tests green)

p.new_file("tests/repl/lib/m352_docs.nash", "procs with and without doc strings, loaded by n352 with :load",
r'''proc greet(name: string, times: int = 1, loud: bool = false): string =
  """
  Builds a greeting.
  times is how often it is repeated.
  """
  result = name

proc area(w: float, h: float): float =
  "Area of a rectangle."
  w * h

proc bump(x: var int) =
  "Adds one to x."
  x += 1

proc plain(a: int): int = a

proc over(a: int): int =
  "int version"
  a

proc over(a: string): string =
  "string version"
  a

proc first[T](xs: seq[T]): T =
  "First element."
  xs[0]
''')

p.new_file("tests/repl/n352_inspect_proc_doc.repl", "REPL transcript n352",
r'''
:load lib/m352_docs.nash
?greet
?area
?bump
?plain
?over
?first
:procs
''')

p.new_file("tests/repl/n352_inspect_proc_doc.expected", "expected output of n352 (checked in order)",
r'''# ?greet: names, defaults, multi-line doc (continuation line indented under the first)
~Procedure: && greet
~Signature: && proc greet(name: string, times: int = 1, loud: bool = false): string
~Docstring: && Builds a greeting.
~times is how often it is repeated.
# ?area
~Signature: && proc area(w: float, h: float): float
~Docstring: && Area of a rectangle.
# ?bump: var parameter, no `: void`
~Signature: && proc bump(x: var int)
~Docstring: && Adds one to x.
# ?plain: no doc string
~Signature: && proc plain(a: int): int
# ?over: both overloads (the order is the order of the checker's candidates)
~Procedure: && over
~Signature: && proc over(a: string): string
~Docstring: && string version
~Signature: && proc over(a: int): int
~Docstring: && int version
# ?first: generic template
~Generic proc: && first
~Signature: && proc first[T](xs: seq[T]): T
~Docstring: && First element.
# :procs: same signature + first doc line (hash order, so one row)
~proc area(w: float, h: float): float && # Area of a rectangle.
NOT: proc(float, float)
''')

# ARCHITECTURE.md: the rev 71 notes no longer say "not yet run" / "by hand"
p.edit("ARCHITECTURE.md", "rev 71 line: tests",
r"""test n351 (not yet run by the maintainer: expected 276 tests = 275 + 1; REPL transcript tests still to add).""",
r"""tests n351 (confirmed green: 276 passed, 0 failed, 0 skipped) and n352 (REPL transcript `tests/repl/n352_inspect_proc_doc.repl`, helper `tests/repl/lib/m352_docs.nash`; not yet run).""")

p.edit("ARCHITECTURE.md", "section 13: test note",
r"""Checked by hand until a REPL transcript test exists: `proc f(a: int, b = ...)` shapes, an overload pair, a multi-line triple-quoted doc (continuation lines are indented under the first), a proc without doc (no `Docstring:` line).""",
r"""Test: n352 (`tools/run_repl_tests.py --only n352`): defaults, `var` parameter, multi-line doc (continuation lines are indented under the first), no doc, overloads, generic template, `:procs`.""")

p.run()
