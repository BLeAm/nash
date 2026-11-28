#!/usr/bin/env python3
"""
Patch: `/` accepts any mix of int and float; `insert` also works on a string variable.
Requires claude-literal-cmdcall-insert. Run from the repository root: --dry-run first.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-float-div-string-insert",
          title="'/' accepts int/float mixes; insert on strings",
          requires=["claude-literal-cmdcall-insert"])

# base: master with claude-literal-cmdcall-insert applied (115 tests green)

# ---- 1. `/` with any int/float mix (the VM's fboDivFloat already converts int operands) ----
p.edit("src/10_typechecker_expr.nim", "'/': any mix of int and float gives float",
"""      elif lt.kind in {tkInt, tkFloat} and sameType(lt, rt):
        e.fastOp = fboDivFloat; e.typ = tFloat
""",
"""      elif lt.kind in {tkInt, tkFloat} and rt.kind in {tkInt, tkFloat}:
        e.fastOp = fboDivFloat; e.typ = tFloat
""")

p.edit("src/10_typechecker_expr.nim", "'/' error message without the literal hint",
"""matching numbers, got (" & $lt & ", " & $rt &
              "); only an int literal converts to float", e.line, tc.curFile)""",
"""matching numbers, got (" & $lt & ", " & $rt & ")", e.line, tc.curFile)""")

# n146 tested `f / n`; it now tests `f + n`, which still needs matching types
p.edit("tests/new/n146_float_int_var_error.nash", "n146 now checks '+' with a float and an int variable",
"""# expect-error: only an int literal converts to float
var n = 3
var f = 1.5
echo f / n
""",
"""# expect-error: '+' requires matching int or float
var n = 3
var f = 1.5
echo f + n
""")

p.new_file("tests/new/n151_div_mixed.nash", "/ accepts int and float variables",
"""var n = 4
var f = 10.0
echo f / n
echo n / f
echo n / 8
echo f / 4
""")
p.new_file("tests/new/n151_div_mixed.expected", "expected output of n151",
"""2.5
0.4
0.5
2.5
""")

# ---- 2. insert on a string variable ----
p.edit("src/09_typechecker_builtins.nim", "insert typing: string accepted",
"""    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'insert' on immutable seq; declare with 'var'", line, tc.curFile)
    if t0.kind != tkSeq or not sameType(t0.seqElem, t1):
      cfail("TypeError", "'insert' expects (seq[T], T[, int]), got (" & $t0 & ", " & $t1 & ")", line, tc.curFile)
""",
"""    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'insert' on immutable " & (if t0.kind == tkStr: "string" else: "seq") &
            "; declare with 'var'", line, tc.curFile)
    let insertOnStr = t0.kind == tkStr and sameType(t1, tStr)
    if not insertOnStr and (t0.kind != tkSeq or not sameType(t0.seqElem, t1)):
      cfail("TypeError", "'insert' expects (seq[T], T[, int]) or (string, string[, int]), got (" & $t0 & ", " & $t1 & ")",
            line, tc.curFile)
""")

p.edit("src/13_vm_builtins.nim", "insert runtime: strings are written back into the variable",
"""      let idx = if args.len > 2: av(2).vInt else: 0
      if idx < 0 or idx > s.vSeq.data.len: rfail("'insert' index out of bounds", line, "IndexDefect")
""",
"""      let idx = if args.len > 2: av(2).vInt else: 0
      if s.kind == vkStr:
        # a string is a value: build the new text and store it back into the variable
        if idx < 0 or idx > s.vStr.len: rfail("'insert' index out of bounds", line, "IndexDefect")
        vm.assignLVal(fp, curClosure, args[0], "=",
                      Val(kind: vkStr, vStr: s.vStr[0 ..< idx] & item.vStr & s.vStr[idx .. ^1]), line)
        return (true, Val(kind: vkVoid))
      if idx < 0 or idx > s.vSeq.data.len: rfail("'insert' index out of bounds", line, "IndexDefect")
""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs: insert description mentions strings",
"""desc: "Insert `item` before index `i` (default 0; `i == len(s)` appends; raises IndexDefect when out of range)."),""",
"""desc: "Insert `item` before index `i` of a mutable seq (or of a string variable, with a string `item`); default 0, `i == len(s)` appends, IndexDefect when out of range."),""")

p.new_file("tests/new/n152_insert_string.nash", "insert on a string variable",
"""var s = "held"
s.insert("llo wor", 2)
echo s
s.insert(">")
echo s
insert(s, "!", s.len)
echo s
s.insert(item = "[", i = 1)
echo s
try:
  s.insert("x", 99)
except IndexDefect:
  echo "out of range"
""")
p.new_file("tests/new/n152_insert_string.expected", "expected output of n152",
"""hello world
>hello world
>hello world!
>[hello world!
out of range
""")

# ---- 3. manual and docs ----
p.edit("src/22_pager_manual.nim", "manual: '/' mixes",
"""  is expected: 100 / 2 / 2, x * 2, 3 < 3.5, t += 1.
""",
"""  is expected: 100 / 2 / 2, x * 2, 3 < 3.5, t += 1. `/` also accepts
  any mix of int and float variables (the result is a float).
""")
p.edit("src/22_pager_manual.nim", "manual: string insert",
"""  startsWith endsWith find contains count repeat toLower toUpper ...
""",
"""  startsWith endsWith find contains count repeat toLower toUpper insert ...
""")

p.edit("ARCHITECTURE.md", "revision number", "**Revision 24** (2026-11-29).", "**Revision 25** (2026-11-29).")
p.edit("ARCHITECTURE.md", "revision history",
"`insert` for seq (11), tests n145-n150.",
"`insert` for seq (11), tests n145-n150;\nrev 25 = `/` accepts any int/float mix (8), `insert` on a string variable (6.3, 13), tests n151-n152 (n146 now checks `+`).")
p.edit("ARCHITECTURE.md", "section 8: '/' mixes",
"A non-literal int never converts (`f / n` stays a TypeError whose\n  message names both types). `/` on two ints is float division, as before.",
"A non-literal int never converts for the other operators (`f + n` is a TypeError). `/` is the exception: any mix of int and float is accepted\n  and gives a float (`fboDivFloat` converts int operands at run time); two ints give float division, as before.")
p.edit("ARCHITECTURE.md", "section 12: test index",
"n148–n150 `insert` (n149–n150 are error tests).",
"n148–n150 `insert` (n149–n150 are error tests), n151 `/` with int/float variables, n152 `insert` on a string (written back with `assignLVal`, 13).")

p.run()
