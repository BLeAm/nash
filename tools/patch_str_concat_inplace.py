#!/usr/bin/env python3
"""`&=` on a string appends in place (same path as add). Test n704."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-concat-inplace", title="in-place string &=", requires=["str-add-inplace"])

p.edit("src/15_vm_exec.nim", "route string &= to the in-place append",
'''proc assignLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, op: string, rhs: Val, line: int) =
  case target.kind''',
'''proc assignLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, op: string, rhs: Val, line: int) =
  if op == "&=" and rhs.kind == vkStr:      # in place; `applyAssignOp` would build a new string
    vm.appendStrLVal(fp, curClosure, target, rhs.vStr, line)
    return
  case target.kind''')

p.edit("src/15_vm_exec.nim", "contract comment", "# CONTRACT(13->15): the storage cases", "# CONTRACT(13,15->15): the storage cases")

p.new_file("tests/new/n704_str_concat_inplace.nash", "test n704", '''var s = "ab"
var c = s
s &= s
echo s
echo c
var xs = @["a"]
var ys = xs
var calls = 0
proc pick(): int =
  calls += 1
  return 0
xs[pick()] &= "1"
echo xs[0]
echo ys[0]
echo calls
var t = {"k": "v"}
t["k"] &= "w"
echo t["k"]
var pr = (name: "n", id: 1)
var q = pr
pr.name &= "m"
echo pr.name
echo q.name
proc bang(x: var string) =
  x &= "!"
var g = "go"
bang(g)
echo g
proc outer() =
  var v = "o"
  proc inner() =
    v &= "i"
  inner()
  echo v
outer()
var w = "old"
proc change(): string =
  w = "new"
  return "+"
w &= change()
echo w
''')
p.new_file("tests/new/n704_str_concat_inplace.expected", "expected n704",
           "abab\nab\na1\na\n1\nvw\nnm\nn\ngo!\noi\nnew+\n")

p.edit("docs/TESTING.md", "test index", "\n* n703 (`str-add-inplace`;",
       "\n* n704 (`str-concat-inplace`; expected output written by hand, not yet run): in-place `&=` on strings: self-append, copies, elements, table values, fields, `var` parameters, captured variables, operand order.\n* n703 (`str-add-inplace`;")
p.edit("ARCHITECTURE.md", "revision", "**Revision 178** (2026-12-21).", "**Revision 179** (2026-12-21).")
last = "Fixes literal `\\\\n` in HISTORY, TESTING and roadmap 26."
p.edit("docs/HISTORY.md", "history", last,
       last + "\n* **Rev 179**, `str-concat-inplace` (NOT yet run by the maintainer): `&=` on a string appends in place through `appendStrLVal`; test n704.")

p.run()
