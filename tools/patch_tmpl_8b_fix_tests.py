#!/usr/bin/env python3
"""
Follow-up test-only fix `tmpl-8b-fix-tests` for Round T8 (`tmpl-8-fmt-hygiene`):
  1. n611: `join` requires `seq[string]`, so stringify the mapped int `k => $(k + base)`.
  2. n617: trailing `:` block arguments are statement-position only (`summarize("ints", ...):`, not `let s1 = summarize(...):`).
  3. n619: use `echo badge(...)` in the REPL transcript (a bare statement-position template call expands to `skGroup`, which the REPL does not auto-echo).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-8b-fix-tests",
          title="Fix test syntax in n611, n617 and REPL test n619",
          requires=["tmpl-8-fmt-hygiene"])

p.edit("tests/new/n611_tmpl_fmt_hygiene.nash", "stringify mapped ints before join()",
r"""template fmtInnerDecl(xs: seq[int]): string =
  let base = 10
  fmt"mapped={xs.map(k => k + base).join(\"-\")}, blk={(let z = base + 5; z)}"
""",
r"""template fmtInnerDecl(xs: seq[int]): string =
  let base = 10
  fmt"mapped={xs.map(k => $(k + base)).join(\"-\")}, blk={(let z = base + 5; z)}"
""")

p.edit("tests/new/n617_tmpl_fmt_two_expansions.nash", "call trailing-block generic template at statement level",
r"""template summarize[T](name: string, xs: seq[T], body: untyped): string =
  let n = xs.len
  body
  fmt"{name}<{n}>"

let acc = 0
let n = 77
var log: seq[string] = @[]
let s1 = summarize("ints", @[10, 20, 30]):
  log.add(pairStr(1, 2) & " " & pairStr(3, 4))
echo s1""",
r"""template summarize[T](name: string, xs: seq[T], body: untyped) =
  let n = xs.len
  body
  echo fmt"{name}<{n}>"

let acc = 0
let n = 77
var log: seq[string] = @[]
summarize("ints", @[10, 20, 30]):
  log.add(pairStr(1, 2) & " " & pairStr(3, 4))""")

p.edit("tests/repl/n619_tmpl_fmt_repl.repl", "use echo badge(...) in REPL transcript",
r"""badge(1.25 + 0.25)
tag
:whos
template badBlk(body: untyped): string = fmt"{body}"
badBlk: echo 1
badge(2.0)""",
r"""echo badge(1.25 + 0.25)
tag
:whos
template badBlk(body: untyped): string = fmt"{body}"
badBlk: echo 1
echo badge(2.0)""")

p.run()
