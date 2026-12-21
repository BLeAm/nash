#!/usr/bin/env python3
"""add(var string, string): appends to a string variable, field or element (Nim's add). Tests n700-n702."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-add", title="add(var string, string) (roadmap 26, before S2)", requires=["str-1-fix"])

# base: perf-string-read, 2d013cb + str-1-measure + str-1-fix

p.edit("src/09_typechecker_builtins.nim", "type add on a string",
'''    if t0.kind == tkJson and sameType(t1, tJson): return (true, tVoid)
    if t0.kind == tkTable and t0.tabIsSet and sameType(t0.tabKey, t1):''',
'''    if t0.kind == tkJson and sameType(t1, tJson): return (true, tVoid)
    if t0.kind == tkStr:
      # CONTRACT(09->13): 13 recognises the string form by `args[0].typ.kind == tkStr`.
      if not sameType(t1, tStr):
        cfail("TypeError", "'add' expects (string, string), got (" & $t0 & ", " & $t1 & ")", line, tc.curFile)
      if not tc.isMutableLVal(args[0]):
        cfail("TypeError", "Cannot call 'add' on immutable string; declare with 'var'", line, tc.curFile)
      return (true, tVoid)
    if t0.kind == tkTable and t0.tabIsSet and sameType(t0.tabKey, t1):''')

p.edit("src/13_vm_builtins.nim", "run add on a string through +=",
'''    of "add":
      let s = av(0); let item = cloneFor(args[1], av(1))''',
'''    of "add":
      if not args[0].typ.isNil and args[0].typ.kind == tkStr:
        # INVARIANT: do not evaluate args[0] here: `av(0)` would copy the whole string on every append.
        vm.assignLVal(fp, curClosure, args[0], "+=", av(1), line)
        return (true, Val(kind: vkVoid))
      let s = av(0); let item = cloneFor(args[1], av(1))''')

p.edit("src/16_runner_docs.nim", "document the string form",
       'sig: "add(s: var seq[T], item: T | seq[T])"', 'sig: "add(s: var seq[T] | var string, item: T | seq[T] | string)"')
p.edit("src/16_runner_docs.nim", "describe the string form",
       "an int literal converts to a sized element type (`xs.add(1)` for a seq[byte]).",
       "an int literal converts to a sized element type (`xs.add(1)` for a seq[byte]). On a `var` string it appends the text (`s.add(\\\"ab\\\")`).")


def new(name, text):
    p.new_file("tests/new/" + name, "test " + name, text)


new("n700_str_add.nash", '''type
  Doc = object
    text: string
var a = "abc"
var b = a
b.add("d")
echo a
echo b
let c = a
a.add("x")
echo c
echo a
var s = "ab"
s.add(s)
echo s
proc bang(x: var string) =
  x.add("!")
var g = "go"
bang(g)
echo g
proc local() =
  var t = "hi"
  bang(t)
  echo t
local()
var d = Doc(text: "abc")
var e = d
e.text.add("d")
echo d.text
echo e.text
var xs = @["abc", "k"]
var y = xs[0]
xs[0].add("q")
echo y
echo xs[0]
proc live() =
  var v = "a"
  let f = proc(): string = v
  v.add("b")
  echo f()
proc make(): proc(): string =
  var v = "a"
  let f = proc(): string = v
  v.add("b")
  return f
live()
let h = make()
echo h()
var q = "old"
proc change(): string =
  q = "new"
  return "+"
q.add(change())
echo q
var w = "ab"
var i = 0
while i < w.len and w.len < 8:
  w.add($w[i])
  i += 1
echo w
echo i
''')
new("n700_str_add.expected", "abc\nabcd\nabc\nabcx\nabab\ngo!\nhi!\nabc\nabcd\nabc\nabcq\nab\na\nnew+\nabababab\n6\n")
new("n701_str_add_let.nash", '''# expect-error: Cannot call 'add' on immutable string
let s = "a"
s.add("b")
''')
new("n702_str_add_int.nash", '''# expect-error: 'add' expects (string, string)
var s = "a"
s.add(1)
''')

p.edit("tools/bench_kit/cases/str_append.nash", "bench in-place append again", "s = s & p", "s.add(p)")
p.edit("tools/bench_kit/bench.py", "str_append back in the default run",
       '"str_field", "str_elem", "str_find"]', '"str_field", "str_elem", "str_find", "str_append"]')

p.edit("docs/roadmaps/26-perf-string-read.md", "status",
       "| S1 | delivered, not run | n670-n679 | findings in 26.3; Nash has no `add(string, string)`, so `str_append` is out of the default run until it exists |",
       "| S1 | green (611 tests) | n670-n679 | findings in 26.3 |\\n| add | delivered, not run | n700-n702 | `add(var string, string)`; check that `str_append` scales x2 |")
idx = "* n670-n679 (roadmap 26 S1; expected output written by hand, not yet run):"
p.edit("docs/TESTING.md", "test index", idx,
       "* n700-n702 (`str-add`; expected output written by hand, not yet run): `add` on string variables, `var` parameters, fields, elements, captured variables, self-append; errors for `let` and a non-string item.\\n" + idx)
p.edit("ARCHITECTURE.md", "revision", "**Revision 175** (2026-12-21).", "**Revision 176** (2026-12-21).")
last = "rewritten with `&`. No change in `src/`."
p.edit("docs/HISTORY.md", "history", last,
       last + "\\n* **Rev 176**, `str-add` (NOT yet run by the maintainer): `add(var string, string)` (09 types it, 13 runs it as `+=`, 16 documents it); tests n700-n702.")

p.run()
