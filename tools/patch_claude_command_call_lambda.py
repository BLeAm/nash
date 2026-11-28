#!/usr/bin/env python3
"""
Follow-up of claude-command-call:  `alist.filter (x) => x > 4`  /  `apply @[1, 2], (x) => x * x` style with a parenthesised
lambda as FIRST argument. `name (params) => body` (whitespace before the paren, `=>` after the matching paren) can only be a
command call: today it is a parse error, so no existing code changes meaning. `foo (x)` without `=>` stays an ordinary call.
Files: 07 (isCommandCallStart), ARCHITECTURE.md, tests n125.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-command-call-lambda",
          title="command call whose first argument is a parenthesised arrow lambda",
          requires=["claude-command-call"])

p.edit("src/07_parser.nim", "isCommandCallStart: `foo (x) => ...`",
r"""  let t = p.toks[j]
  if not t.spBefore or t.line != p.cur.line: return false
  case t.kind
""",
r"""  let t = p.toks[j]
  if not t.spBefore or t.line != p.cur.line: return false
  if t.kind == tokLParen:
    # `foo (x) => x + 1`: only when the matching ')' is followed by '=>' (otherwise `foo (x)` is an ordinary call)
    var depth = 1
    var k = j + 1
    while k < p.toks.len and depth > 0:
      if p.toks[k].kind == tokLParen: inc depth
      elif p.toks[k].kind == tokRParen: dec depth
      inc k
    return k < p.toks.len and p.toks[k].kind == tokArrow
  case t.kind
""")

p.edit("ARCHITECTURE.md", "section 8: command call + lambda",
r"""or a shell literal. Unchanged on purpose: `foo (x)` is an ordinary call already,""",
r"""or a shell literal, or `(` when the matching `)` is followed by `=>` (`xs.filter (x) => x > 4`). Unchanged on purpose: `foo (x)` is an ordinary call already,""")
p.edit("ARCHITECTURE.md", "section 12: test index",
r"""n120–n124 command-call syntax.""",
r"""n120–n125 command-call syntax.""")

p.new_file("tests/new/n125_command_call_paren_lambda.nash", "command call with a parenthesised lambda as first argument",
r"""let xs = @[1, 2, 3, 4, 5, 6]
let big = xs.filter (x) => x > 4
echo big
let ys = xs.map (x) => x * 2
echo ys
echo xs.filter(x => x > 5)
proc id(x: int): int =
  x
echo id (7)
""")
p.new_file("tests/new/n125_command_call_paren_lambda.expected", "expected output",
r"""@[5, 6]
@[2, 4, 6, 8, 10, 12]
@[6]
7
""")
p.run()
