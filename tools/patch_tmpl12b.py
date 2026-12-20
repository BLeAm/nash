#!/usr/bin/env python3
"""
Section 25 follow-up of round T12 (`tmpl-12b-type-conv`, decision D20): a type name is called like its builtin conversion.

    type F = float
    echo F(3)                          # 3.0   (was: Undeclared identifier 'F')
    proc conv[T](x: int): T = T(x)
    echo conv[float](3)                # 3.0   (was: Undeclared identifier 'T')

In the `ekCall` path of 10, a callee that is a type name (in `tc.types`, not a symbol, not an object, not already a conversion name) whose
type is the type of `int`, `float`, `bool` or a sized number (the conversions of `checkBuiltinCall`, 09) is rewritten to that builtin
name; everything after it is the existing code. A type without a conversion builtin (string, seq, enum, ...) is NOT touched: it takes
the path it took before. 10 and 22 (the limits note) only; 09 is unchanged.

base: the pack of rev 166 + patch `tmpl-12-typedesc` (rev 167). NOT compiled, NOT run: the expected outputs are computed by hand.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-12b-type-conv",
          title="a type name (alias, generic parameter) is called like its builtin conversion (D20)",
          requires=["tmpl-12-typedesc"])

F10 = "src/10_typechecker_expr.nim"
F22 = "src/22_pager_manual.nim"

p.edit(F10, "D20: F(x) / T(x) for an alias or a bound type name is the conversion with the builtin name",
'''    let hasNamed = e.callNamed.len > 0     # proc call with named arguments: lowered to a positional call below
''',
'''    # D20 (section 25, follow-up of T12): a type name that is not an object is called like the conversion of its builtin type: `F(3)` after
    # `type F = float`, `T(x)` for a name that `bindTypeParams` bound (generic proc, template). A name that is also a symbol (a variable, a
    # proc) keeps its meaning, a name that already is a conversion (`float`, `byte`) is not touched, and a type with no conversion builtin
    # (string, seq, enum, ...) takes the path it took before.
    if e.callTarget.kind == ekIdent and e.callTarget.identName in tc.types and not tc.scope.lookupSym(e.callTarget.identName)[0]:
      const convNames = ["int", "float", "bool", "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64",
                         "uint", "float32", "float64"]
      if e.callTarget.identName notin convNames:
        let convT = tc.types[e.callTarget.identName]
        for cn in convNames:
          if cn in tc.types and sameType(tc.types[cn], convT):
            e.callTarget = Expr(line: e.callTarget.line, kind: ekIdent, identName: cn)
            break

    let hasNamed = e.callNamed.len > 0     # proc call with named arguments: lowered to a positional call below
''')

p.edit(F22, "D20: manual, limits: a type name converts like its builtin",
'''  error. A typedesc parameter is a type name and a pasted copy: T(x)
  works only where float(x) would (a builtin type name; F(x) for a type
  alias fails outside templates too). T is fixed by a typed argument or
''',
'''  error. A typedesc parameter is a type name and a pasted copy. A type
  name is called like its builtin conversion: T(x) and F(x) work for int,
  float, bool and the sized numbers, also for an alias (type F = float)
  and a generic parameter; no other type is callable like that (an
  object takes named fields). T is fixed by a typed argument or
''')

p.new_file("tests/new/n660_type_alias_conv.nash", "D20: conversion through a type alias",
'''type F = float
type Id = int

let x = 2
echo F(3)
echo Id(7)
echo F(x) / 4.0
''')
p.new_file("tests/new/n660_type_alias_conv.expected", "D20: expected output of n660",
'''3.0
7
0.5
''')

p.new_file("tests/new/n661_generic_proc_conv.nash", "D20: T(x) in a generic proc, T only in the result type",
'''proc conv[T](x: int): T = T(x)

echo conv[float](3)
echo conv[int](4)
''')
p.new_file("tests/new/n661_generic_proc_conv.expected", "D20: expected output of n661",
'''3.0
4
''')

p.new_file("tests/new/n662_sized_alias_conv.nash", "D20: an alias of a sized number",
'''type Small = int8

echo Small(5)
''')
p.new_file("tests/new/n662_sized_alias_conv.expected", "D20: expected output of n662",
'''5
''')

p.new_file("tests/new/n663_typedesc_alias_conv.nash", "D20: a typedesc template called with an alias",
'''type F = float

template conv(T: typedesc, x: untyped): T = T(x)

echo conv(F, 3)
''')
p.new_file("tests/new/n663_typedesc_alias_conv.expected", "D20: expected output of n663",
'''3.0
''')

# REPL transcripts (tests/repl, run by tools/run_repl_tests.py): the signature of a typedesc template, and the alias conversion
p.new_file("tests/repl/n659b_tmpl_typedesc_repl.repl", "T12: REPL transcript, ?name of a typedesc template",
'''template mk(T: typedesc, name: untyped) = var name: T
?mk
mk(int, a)
a = 3
echo a
''')
p.new_file("tests/repl/n659b_tmpl_typedesc_repl.expected", "T12: expected output of n659b",
'''~Signature: && template mk(T: typedesc, name: untyped)
3
''')
p.new_file("tests/repl/n664_type_conv_repl.repl", "D20: REPL transcript, the alias conversion that failed in the REPL",
'''type F = float
echo F(3)
''')
p.new_file("tests/repl/n664_type_conv_repl.expected", "D20: expected output of n664",
'''3.0
''')

p.run()
