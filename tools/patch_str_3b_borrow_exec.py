#!/usr/bin/env python3
"""Roadmap 26 S3b: one string copy less per by-value argument, guard tests n688-n689, docs."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-3b-borrow-exec", title="26 S3b: move the argument into the callee slot; guard tests")

# base commit seen by the author: 8a89be9 (branch perf-string-read)

p.edit("src/12_vm_core.nim", "callProc: move the argument into the register slot",
"""      vm.regs[newFp + paramOffset + i] = argVal
      if fn.params[i].isVar and i < argExprs.len:
        writeBacks.add((paramOffset + i, argExprs[i], argVal))
""",
"""      if fn.params[i].isVar and i < argExprs.len:
        writeBacks.add((paramOffset + i, argExprs[i], argVal))
      # NOTE(design): `move` avoids a second copy of a string argument. The slot still owns its own copy, because the
      # body may change the caller's variable. `argVal` must not be read after this line.
      vm.regs[newFp + paramOffset + i] = move(argVal)
""")

p.new_file("tests/new/n688_str_for_guard.nash", "for over a string walks the value it started with",
"""var g = "ab"
g.add("c")
var seen = ""
for c in g:
  g.add($c)
  seen.add($c)
echo seen
echo g

var r = "xy"
r.add("z")
var seen2 = ""
for c in r:
  r = "q"
  seen2.add($c)
echo seen2
echo r

proc walk(t: var string): string =
  var acc = ""
  for c in t:
    t.add("!")
    acc.add($c)
  return acc
var w = "hi"
echo walk(w)
echo w

proc countUntil(t: string, mark: string): int =
  var n = 0
  for c in t:
    if $c == mark:
      break
    if $c == "-":
      continue
    n += 1
  return n
echo countUntil("a-b-c.d", ".")
""")

p.new_file("tests/new/n688_str_for_guard.expected", "expected output",
"""abc
abcabc
xyz
q
hi
hi!!
3
""")

p.new_file("tests/new/n689_str_param_copy.nash", "a string argument stays independent of the caller's variable",
"""var g = "ab"
g.add("c")
proc readAfterChange(s: string): string =
  g = "zzz"
  return s
echo readAfterChange(g)
echo g

proc both(a: var string, b: string) =
  a.add("X")
  echo a
  echo b
var s = "12"
s.add("3")
both(s, s)
echo s

proc twice(a: string, b: string): string =
  return a & b
echo twice(s, s)
echo s

proc keep(a: var string) =
  echo a.len
keep(s)
echo s

proc shout(a: string, tail: string = "!"): string =
  return a & tail
for i in 0 ..< 2:
  echo shout(s)
echo s
""")

p.new_file("tests/new/n689_str_param_copy.expected", "expected output",
"""abc
zzz
123X
123
123X
123X123X
123X
4
123X
123X!
123X!
123X
""")

DOC = "docs/roadmaps/26-perf-string-read.md"
p.edit(DOC, "status board",
"| S3b | open | n688-n689 | 26.6.2 |\n",
"| S3b | delivered, not run | n688-n689 | 12: `move` into the slot. `str_param` stays quadratic (Q2); gate 3 open |\n")

p.edit(DOC, "notes",
"to see if loop_math is from S2.\n",
"""to see if loop_math is from S2.
* (S3b) Parameters: `callProc` copied a by-value string twice (variable -> `argVal` -> slot). The second copy is now a
  `move`. The first one stays: the body can change the source variable (global, captured), so the slot needs its own
  value. Copy count checked with a small Nim 2.2.6 model (orc and refc: 2 -> 1), not on Nash itself.
  `str_param` therefore stays quadratic: Q2 decides (default no -> write it in section 15 and close 26).
* (S3b) `for` over a string: unchanged, guard test n688.
* (S3b) `assignLVal`: not changed. `xs[i] = v` does copy the old element (`sqGet` in the argument of `applyAssignOp`), but
  each stored string is overwritten at most once, so this costs at most as much as writing it did (no growth in order).
""")

p.edit("ARCHITECTURE.md", "revision", "**Revision 182** (2026-12-22)", "**Revision 183** (2026-12-22)")

p.edit("docs/HISTORY.md", "history entry",
"str_find x2.0. Baseline comparisons use the Zig / musl build; loop_math +13% is open.\n",
"""str_find x2.0. Baseline comparisons use the Zig / musl build; loop_math +13% is open.
- **Rev 183** (2026-12-22) `str-3b-borrow-exec` (roadmap 26 S3b; base `8a89be9`; NOT yet run by the maintainer): a call
  moves the argument into the callee slot (one string copy less); tests n688-n689.
""")

p.run()
