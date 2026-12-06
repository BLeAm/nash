#!/usr/bin/env python3
"""
Tests for patch_parser_fixes.py and patch_parser_fixes2.py (n344 .. n350). Creates files under tests/new/ only.
Run from the repository root:  python3 tools/patch_parser_tests.py --dry-run   then without the flag.
If n349 fails only because the message has another shape than "line 4", change its first line to the text
run_tests.py prints for it.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-parser-tests",
          title="tests n344-n350: inline if/elif, unnamed tuple types, line in {expr}, string insert",
          requires=[])

p.new_file('tests/new/n344_inline_if_elif.nash', 'test n344_inline_if_elif.nash',
r"""# inline if expression: elif chains, a command call as condition, `elif` / `else:` on the next lines;
# `if` / `elif` statements take a command call as condition too
let word = "mod"
let a = if word == "test": "T" elif word == "mod": "M" else: "other"
echo a
var s = if word.endsWith '.py': word else: word & '.py'
echo s
let n = 5
let kind = if n < 0: "neg" elif n == 0: "zero" elif n < 10: "small" else: "big"
echo kind
let m = if word == "x": 1
elif word == "mod": 2
else: 3
echo m
let p = if word.startsWith "m": "yes" else: "no"
echo p
if word.endsWith "x":
  echo "no"
elif word.endsWith "od":
  echo "stmt elif ok"
""")

p.new_file('tests/new/n344_inline_if_elif.expected', 'test n344_inline_if_elif.expected',
r"""M
mod.py
small
2
yes
stmt elif ok
""")

p.new_file('tests/new/n344b_inline_if_indented.nash', 'test n344b_inline_if_indented.nash',
r"""# inline if expression continued on indented lines
let n = 7
let size = if n < 5: "small"
           elif n < 10: "medium"
           else: "large"
echo size
let after = 1
echo after
""")

p.new_file('tests/new/n344b_inline_if_indented.expected', 'test n344b_inline_if_indented.expected',
r"""medium
1
""")

p.new_file('tests/new/n345_tuple_type_unnamed.nash', 'test n345_tuple_type_unnamed.nash',
r"""# unnamed tuple types: (string, int), tuple[string, int] and (int), which is just int
var a: (string, int)
a = ("x", 1)
let (s, n) = a
echo s & ":" & $n
var b: tuple[string, int] = ("q", 2)
let (s2, n2) = b
echo s2 & ":" & $n2
var d: (int) = 5
echo d + 1
""")

p.new_file('tests/new/n345_tuple_type_unnamed.expected', 'test n345_tuple_type_unnamed.expected',
r"""x:1
q:2
6
""")

p.new_file('tests/new/n346_tuple_type_proc_seq.nash', 'test n346_tuple_type_proc_seq.nash',
r"""# unnamed tuple types in a parameter, a result and a seq
proc swap(p: (string, int)): (int, string) =
  let (x, y) = p
  return (y, x)
let r = swap(("k", 7))
let (n, s) = r
echo $n & s
var items: seq[(string, int)]
items.add(("a", 1))
items.add(("b", 2))
var total = 0
for it in items:
  let (k, v) = it
  total += v
  echo k
echo total
""")

p.new_file('tests/new/n346_tuple_type_proc_seq.expected', 'test n346_tuple_type_proc_seq.expected',
r"""7k
a
b
3
""")

p.new_file('tests/new/n347_tuple_type_named_paren.nash', 'test n347_tuple_type_named_paren.nash',
r"""# named fields in the `(..)` form of a tuple type, also `x, y: int` for several fields
var c: (name: string, age: int) = (name: "bo", age: 3)
echo c.name & " " & $c.age
var e: (x, y: int) = (x: 1, y: 2)
echo e.x + e.y
""")

p.new_file('tests/new/n347_tuple_type_named_paren.expected', 'test n347_tuple_type_named_paren.expected',
r"""bo 3
3
""")

p.new_file('tests/new/n348_err_empty_tuple_type.nash', 'test n348_err_empty_tuple_type.nash',
r"""# expect-error: Expected a type
var z: ()
""")

p.new_file('tests/new/n349_err_interp_line.nash', 'test n349_err_interp_line.nash',
r"""# expect-error: line 4
var n = 0
echo "start"
echo &"result {1/n}"
""")

p.new_file('tests/new/n350_string_insert.nash', 'test n350_string_insert.nash',
r"""# insert works on a string variable
var s = "world"
s.insert("hello ", 0)
echo s
s.insert("!", s.len)
echo s
s.insert("XY", 5)
echo s
""")

p.new_file('tests/new/n350_string_insert.expected', 'test n350_string_insert.expected',
r"""hello world
hello world!
helloXY world!
""")

p.run()
