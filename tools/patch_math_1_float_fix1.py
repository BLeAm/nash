#!/usr/bin/env python3
"""
math-1-float-fix1: n481 used the literal `1e-12`, but the Nash lexer has no exponent float literals (`1e-12` lexes as `1`
followed by the identifier `e`). Tests only; plus the notes of section 23 (assumption 5 of rev 119 was wrong).
Run from the repository root:  python3 tools/patch_math_1_float_fix1.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("math-1-float-fix1", title="n481: no exponent float literals", requires=["math-1-float"])

p.edit("tests/new/n481_math_exact.nash", "decimal tolerance instead of 1e-12",
'echo abs(cbrt(27.0) - 3.0) < 1e-12\n',
'echo abs(cbrt(27.0) - 3.0) < 0.000000000001\n')

p.edit("tests/new/n481_math_exact.nash", "decimal tolerance instead of 1e-12",
'echo abs(log10(1000.0) - 3.0) < 1e-12\n',
'echo abs(log10(1000.0) - 3.0) < 0.000000000001\n')

p.edit("tests/new/n481_math_exact.nash", "decimal tolerance instead of 1e-12",
'echo abs(log(8.0, 2.0) - 3.0) < 1e-12\n',
'echo abs(log(8.0, 2.0) - 3.0) < 0.000000000001\n')

p.edit("tests/new/n481_math_exact.nash", "decimal tolerance instead of 1e-12",
'echo abs(degToRad(180.0) - PI) < 1e-12\n',
'echo abs(degToRad(180.0) - PI) < 0.000000000001\n')

p.edit("tests/new/n481_math_exact.nash", "decimal tolerance instead of 1e-12",
'echo abs(radToDeg(PI) - 180.0) < 1e-12\n',
'echo abs(radToDeg(PI) - 180.0) < 0.000000000001\n')

p.edit("tests/new/n481_math_exact.nash", "decimal tolerance instead of 1e-12",
'echo abs(sin(PI / 6.0) - 0.5) < 1e-12\n',
'echo abs(sin(PI / 6.0) - 0.5) < 0.000000000001\n')

p.edit("tests/new/n481_math_exact.nash", "decimal tolerance instead of 1e-12",
'echo abs(arcsin(1.0) - PI / 2.0) < 1e-12\n',
'echo abs(arcsin(1.0) - PI / 2.0) < 0.000000000001\n')

p.edit("tests/new/n481_math_exact.nash", "decimal tolerance instead of 1e-12",
'echo abs(tanh(0.0)) < 1e-12 and abs(sinh(0.0)) < 1e-12 and abs(cosh(0.0) - 1.0) < 1e-12\n',
'echo abs(tanh(0.0)) < 0.000000000001 and abs(sinh(0.0)) < 0.000000000001 and abs(cosh(0.0) - 1.0) < 0.000000000001\n')

p.edit("tests/new/n481_math_exact.nash", "decimal tolerance instead of 1e-12",
'echo abs(arctan(1.0) * 4.0 - PI) < 1e-12\n',
'echo abs(arctan(1.0) * 4.0 - PI) < 0.000000000001\n')

p.edit("tests/new/n481_math_exact.nash", "decimal tolerance instead of 1e-12",
'echo abs(arccos(1.0)) < 1e-12 and abs(arcsinh(0.0)) < 1e-12 and abs(arctanh(0.0)) < 1e-12 and abs(arccosh(1.0)) < 1e-12\n',
'echo abs(arccos(1.0)) < 0.000000000001 and abs(arcsinh(0.0)) < 0.000000000001 and abs(arctanh(0.0)) < 0.000000000001 and abs(arccosh(1.0)) < 0.000000000001\n')

R23 = "docs/roadmaps/23-math-random-stats.md"
p.edit(R23, "D13: tolerance literal",
       "(`abs(sin(PI / 6) - 0.5) < 1e-12`)",
       "(`abs(sin(PI / 6) - 0.5) < 0.000000000001`: Nash has no exponent float literals, `1e-12` lexes as `1` and the identifier `e`)")
p.edit(R23, "R1: tolerance literal",
       "compares with `abs(x - v) < 1e-15`",
       "compares with `abs(x - v) < 0.000000000000001` (no `1e-15` literal, see D13)")
p.edit(R23, "notes 23.9: assumption 5 checked",
       "(5) `1e-12` is a valid float literal;",
       "(5) `1e-12` is a valid float literal (WRONG, found by the first run: exponent float literals do not exist in the lexer, tests use decimals; a lexer feature is not part of this plan);")

p.run()
