#!/usr/bin/env python3
"""Roadmap 26, round S1: string bench cases, semantics guard tests n670-n679, findings. No change in src/."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-1-measure", title="string read benchmarks, guard tests, findings (roadmap 26 S1)", requires=[])

# base commit seen by the author: 2d013cb

# ---- bench cases (valid Nash, NimScript and Python) ----
BUILD = '''  var parts: seq[string] = @[]
  for i in 0 ..< n:
    parts.add("ab")
'''
PYBUILD = '''    parts = []
    for i in range(n):
        parts.append("ab")
'''


def case(name, nash_body, py_body, nash_top="", py_top=""):
    nash = ("const N = 30000\n" + nash_top + "proc run(n: int): int =\n" + BUILD + nash_body + "echo run(N)\n")
    py = ("N = 30000\n" + py_top + "def run(n):\n" + PYBUILD + py_body + "print(run(N))\n")
    p.new_file("tools/bench_kit/cases/%s.nash" % name, "bench " + name, nash)
    p.new_file("tools/bench_kit/cases/%s.py" % name, "bench " + name, py)


case("str_index",
'''  let s = parts.join("")
  var hits = 0
  for i in 0 ..< s.len:
    if $s[i] == "a":
      hits += 1
  return hits
''',
'''    s = "".join(parts)
    hits = 0
    for i in range(len(s)):
        if s[i] == "a":
            hits += 1
    return hits
''')

case("str_slice",
'''  let s = parts.join("")
  var hits = 0
  for i in 0 ..< s.len - 1:
    if s[i ..< i + 2] == "ab":
      hits += 1
  return hits
''',
'''    s = "".join(parts)
    hits = 0
    for i in range(len(s) - 1):
        if s[i:i + 2] == "ab":
            hits += 1
    return hits
''')

case("str_while_len",
'''  let s = parts.join("")
  var i = 0
  while i < s.len:
    i += 1
  return i
''',
'''    s = "".join(parts)
    i = 0
    while i < len(s):
        i += 1
    return i
''')

case("str_for",
'''  let s = parts.join("")
  var hits = 0
  for c in s:
    if $c == "a":
      hits += 1
  return hits
''',
'''    s = "".join(parts)
    hits = 0
    for c in s:
        if c == "a":
            hits += 1
    return hits
''')

case("str_param",
'''  let s = parts.join("")
  var hits = 0
  for i in 0 ..< s.len:
    if at(s, i) == "a":
      hits += 1
  return hits
''',
'''    s = "".join(parts)
    hits = 0
    for i in range(len(s)):
        if at(s, i) == "a":
            hits += 1
    return hits
''',
nash_top='proc at(s: string, i: int): string =\n  return $s[i]\n',
py_top='def at(s, i):\n    return s[i]\n')

case("str_field",
'''  let d = Doc(text: parts.join(""))
  var hits = 0
  for i in 0 ..< d.text.len:
    if $d.text[i] == "a":
      hits += 1
  return hits
''',
'''    d = Doc(text="".join(parts))
    hits = 0
    for i in range(len(d.text)):
        if d.text[i] == "a":
            hits += 1
    return hits
''',
nash_top='type\n  Doc = object\n    text: string\n',
py_top='class Doc:\n    def __init__(self, text):\n        self.text = text\n')

case("str_elem",
'''  let lines = @[parts.join("")]
  var hits = 0
  for i in 0 ..< lines[0].len:
    if $lines[0][i] == "a":
      hits += 1
  return hits
''',
'''    lines = ["".join(parts)]
    hits = 0
    for i in range(len(lines[0])):
        if lines[0][i] == "a":
            hits += 1
    return hits
''')

# find() succeeds at position 0, so any growth comes from passing the string, not from searching it
case("str_find",
'''  let s = parts.join("")
  var hits = 0
  for i in 0 ..< s.len:
    if s.find("ab") == 0:
      hits += 1
  return hits
''',
'''    s = "".join(parts)
    hits = 0
    for i in range(len(s)):
        if s.find("ab") == 0:
            hits += 1
    return hits
''')

case("str_append",
'''  var s = ""
  for p in parts:
    s.add(p)
  return s.len
''',
'''    s = ""
    for p in parts:
        s += p
    return len(s)
''')

p.edit("tools/bench_kit/bench.py", "string cases in the default run",
'''         "string_read", "text_words", "objects"]''',
'''         "string_read", "text_words", "objects",
         "str_index", "str_slice", "str_while_len", "str_for", "str_param",
         "str_field", "str_elem", "str_find", "str_append"]''')


# ---- semantics guard tests (behaviour of the build BEFORE any change in src/) ----
def test(name, code, expected):
    p.new_file("tests/new/%s.nash" % name, "guard " + name, code)
    p.new_file("tests/new/%s.expected" % name, "guard " + name, expected)


test("n670_str_copy", '''var a = "abc"
var b = a
b.add("d")
echo a
echo b
let c = a
a.add("x")
echo c
echo a
proc local() =
  var s = "in"
  var t = s
  s.add("!")
  echo s
  echo t
local()
''', "abc\nabcd\nabc\nabcx\nin!\nin\n")

test("n671_str_param", '''proc bang(x: var string) =
  x.add("!")
proc asked(x: string): string =
  var y = x
  y.add("?")
  return y
var g = "go"
bang(g)
echo g
echo asked(g)
echo g
proc local() =
  var s = "hi"
  bang(s)
  echo s
  echo asked(s)
  echo s
local()
''', "go!\ngo!?\ngo!\nhi!\nhi!?\nhi!\n")

# A returned closure sees the snapshot taken when it was created (12: captureActiveFrames), not the later value.
test("n672_str_closure", '''proc live() =
  var s = "a"
  let f = proc(): string = s
  s.add("b")
  echo f()
proc make(): proc(): string =
  var s = "a"
  let f = proc(): string = s
  s.add("b")
  return f
live()
let h = make()
echo h()
var gs = "one"
let gf = proc(): string = gs
gs = "two"
echo gf()
''', "ab\na\ntwo\n")

test("n673_str_grow_in_loop", '''var s = "ab"
var i = 0
while i < s.len and s.len < 8:
  s.add(s[i])
  i += 1
echo s
echo i
''', "abababab\n6\n")

# s is read BEFORE the index / bounds run, so a callee that assigns s does not affect this read
test("n674_str_index_side_effect", '''var s = "abc"
proc f(): int =
  s = "xyz"
  return 1
echo s[f()]
echo s
s = "abc"
echo s[f() .. 2]
s = "abc"
echo s[0 .. f()]
echo s
''', "b\nxyz\nbc\nab\nxyz\n")

test("n675_str_return", '''var g = "abc"
proc make(): string =
  var t = "abc"
  return t
proc get(): string =
  return g
var a = make()
a.add("d")
echo make()
echo a
var b = get()
b.add("z")
echo g
echo b
''', "abc\nabcd\nabc\nabcz\n")

test("n676_str_field_copy", '''type
  Doc = object
    text: string
var d = Doc(text: "abc")
var e = d
e.text = e.text & "d"
echo d.text
echo e.text
var t = d.text
t.add("!")
echo d.text
echo t
''', "abc\nabcd\nabc\nabc!\n")

test("n677_str_elem_copy", '''var xs = @["abc", "k"]
var y = xs[0]
y.add("d")
echo xs[0]
echo y
var ys = xs
ys[0] = "z"
echo xs[0]
xs[0] = "q"
echo y
echo ys[0]
''', "abc\nabcd\nabc\nabcd\nz\n")

test("n678_str_operand_order", '''var s = "old"
proc f(): string =
  s = "new"
  return "+"
proc g(): string =
  s = "new"
  return "new"
echo s & f()
echo s
s = "old"
echo s == g()
s = "old"
echo f() & s
''', "old+\nnew\nfalse\n+new\n")

test("n679_str_read_basics", '''let s = "hello"
echo s[0]
echo s[^1]
echo s[1 .. 3]
echo s[1 ..< 3]
echo s[^3 .. ^1]
echo s[3 .. 1].len
echo s.len
echo len(s)
echo s.find("l")
''', "h\no\nell\nel\nllo\n0\n5\n5\n2\n")

# ---- docs ----
RM = "docs/roadmaps/26-perf-string-read.md"
p.edit(RM, "F1", "DOC (found by reading code, never profiled) |",
       "CONFIRMED by reading 14 (S1); not profiled. `evalExpr` returns `Val` by value |")
p.edit(RM, "F2", "N reads x 2N bytes | UNVERIFIED |",
       "N reads x 2N bytes | CONFIRMED (14 `ekIndex` / `ekSlice`: `let t = vm.evalExpr(...)`) |")
p.edit(RM, "F3", "`while i < s.len` pays it on every turn | UNVERIFIED |",
       "`while i < s.len` pays it on every turn | CONFIRMED for `s.len` (14 `ekDot`); builtins UNVERIFIED (13 not sent) |")
p.edit(RM, "F4", "(`seq_pass` looks normal) | UNVERIFIED (small sample) |",
       "(`seq_pass` looks normal) | CONFIRMED (`SeqRef` is a ref); reading a string ELEMENT still copies that string |")
p.edit(RM, "F5", "`lines[k][i]` may copy too | UNVERIFIED |",
       "`lines[k][i]` may copy too | CONFIRMED for parameters (12 `callProc`), returned locals, field and element (14); `for` UNVERIFIED (15 not sent). `cloneFor` does not clone strings: the copies are Nim value copies |")
p.edit(RM, "S1 findings", "S1 confirms or corrects each row before any design is coded.\n",
'''S1 confirms or corrects each row before any design is coded.

Findings of S1 that constrain the design:

* Today the target is copied BEFORE the index / bounds run (n674). Borrowing after evaluating them would change the result of
  `s[f()]`. So borrow only when every other operand cannot run user code (literal, variable, built-in int arithmetic);
  otherwise fall back to `evalExpr`. This narrows invariant 1 of 26.4.
* Option A does not remove the copy made when a string is passed to a proc (it is stored in the callee's register slot).
  `str_param` is therefore expected to stay quadratic after S2 / S3; decide then about option B (Q2).
* A `var` string parameter is always written back (`sameInstance` is false for strings): extra copies, same result.
* S2 paths: `ekIndex`, `ekSlice`, `ekDot` `len` of a `vaLocal` / `vaGlobal` string (14). S3: field / element operands,
  builtins (13), `for` (15). S2 also needs `15_vm_exec.nim` to close F5.
''')
p.edit(RM, "status board", "| S1 | open | n670-n679 | |",
       "| S1 | delivered, not run | n670-n679 | findings in 26.3; `for` and builtins still to verify |")
p.edit("docs/TESTING.md", "test index", "* n665-n668 (section 25 follow-up, rev 170):",
'''* n670-n679 (roadmap 26 S1; expected output written by hand, not yet run): string value semantics that must hold before and after the borrow work: copies, parameters, closures, growth in a loop, `s[f()]`, returns, fields, elements, operand order, read basics.
* n665-n668 (section 25 follow-up, rev 170):''')
p.edit("ARCHITECTURE.md", "revision", "**Revision 173** (2026-12-21).", "**Revision 174** (2026-12-21).")
last = "* **Rev 173**, `docs-str-plan` (docs only): roadmap 26 `perf-string-read`, after the benchmark showed quadratic string reads."
p.edit("docs/HISTORY.md", "history", last, last + "\n* **Rev 174**, `str-1-measure` (roadmap 26 S1; base `2d013cb`; NOT yet run by the maintainer): string bench cases, guard tests n670-n679, findings F1-F5. No change in `src/`.")

p.run()
