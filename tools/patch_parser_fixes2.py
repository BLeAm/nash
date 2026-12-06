#!/usr/bin/env python3
"""
Follow-up of patch_parser_fixes.py:
  * inline `if` expression over several lines: `elif` / `else:` on the next line, at the same indentation as the
    `if` (REPL block input) or indented
  * `insert` documented for strings as well (signature and category in BuiltinDocs)
Run from the repository root:  python3 tools/patch_parser_fixes2.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-parser-fixes2",
          title="multi-line inline if expression, insert docs for strings",
          requires=[])

p.edit('src/07_parser.nim', 'helper: elif / else: on the next line of an inline if expression',
r"""proc parsePrimary(p: var Parser): Expr =
""",
r"""# A multi-line inline `if` expression: `elif` / `else:` may start the next line, at the same indentation as the `if`
# (`var s = if a: 1` NEWLINE `elif b: 2` NEWLINE `else: 3`) or indented (the lexer then emits an INDENT, and a DEDENT after the
# last branch). Moves to that `elif` / `else` and returns the number of INDENT tokens it passed; otherwise it changes nothing.
# NOTE(design): an inline `if` without `else:` is an error anyway, so looking for the next line can't take a token of an
# enclosing statement.
proc skipToElifElse(p: var Parser): int =
  var j = p.pos
  var ind = 0
  while j < p.toks.len and p.toks[j].kind in {tokNewline, tokIndent}:
    if p.toks[j].kind == tokIndent: inc ind
    inc j
  if j > p.pos and j < p.toks.len and p.toks[j].kind in {tokElif, tokElse}:
    p.pos = j
    return ind
  0

proc parsePrimary(p: var Parser): Expr =
""")

p.edit('src/07_parser.nim', 'inline if: elif / else on the following lines',
r"""    let tExpr = p.parseExpr()
    result = Expr(line: ln, kind: ekIfExpr, ifeCond: cond, ifeThen: tExpr)
    var tail = result
    while p.cur.kind == tokElif:
      # `if a: x elif b: y else: z` is nested ekIfExpr nodes: the `elif` is the `else` of the one before
      let eln = p.advance().line
      let c2 = p.parseExprOrCommand()
      discard p.expect(tokColon, "Expected ':' after 'elif' condition")
      let t2 = p.parseExpr()
      let node = Expr(line: eln, kind: ekIfExpr, ifeCond: c2, ifeThen: t2)
      tail.ifeElse = node
      tail = node
    discard p.expect(tokElse, "Inline 'if' expression requires 'else:'")
    discard p.expect(tokColon, "Expected ':' after 'else'")
    tail.ifeElse = p.parseExpr()
""",
r"""    let tExpr = p.parseExpr()
    result = Expr(line: ln, kind: ekIfExpr, ifeCond: cond, ifeThen: tExpr)
    var tail = result
    var openIndents = p.skipToElifElse()
    while p.cur.kind == tokElif:
      # `if a: x elif b: y else: z` is nested ekIfExpr nodes: the `elif` is the `else` of the one before
      let eln = p.advance().line
      let c2 = p.parseExprOrCommand()
      discard p.expect(tokColon, "Expected ':' after 'elif' condition")
      let t2 = p.parseExpr()
      let node = Expr(line: eln, kind: ekIfExpr, ifeCond: c2, ifeThen: t2)
      tail.ifeElse = node
      tail = node
      openIndents += p.skipToElifElse()
    discard p.expect(tokElse, "Inline 'if' expression requires 'else:'")
    discard p.expect(tokColon, "Expected ':' after 'else'")
    tail.ifeElse = p.parseExpr()
    while openIndents > 0:
      # the DEDENT that closes an indented `elif` / `else:` continuation
      var j = p.pos
      while j < p.toks.len and p.toks[j].kind == tokNewline: inc j
      if j < p.toks.len and p.toks[j].kind == tokDedent:
        p.pos = j + 1
        dec openIndents
      else: break
""")

p.edit('src/16_runner_docs.nim', 'BuiltinDocs: insert works on strings too',
r"""  BuiltinDoc(name: "insert", sig: "insert(s: var seq[T], item: T, i: int = 0)", category: "Seq", desc: "Insert `item` before index `i` of a mutable seq (or of a string variable, with a string `item`); default 0, `i == len(s)` appends, IndexDefect when out of range."),
""",
r"""  BuiltinDoc(name: "insert", sig: "insert(s: var seq[T] | var string, item: T | string, i: int = 0)", category: "String/Seq", desc: "Insert `item` before index `i` of a mutable seq, or of a string variable (then `item` is a string); default 0, `i == len(s)` appends, IndexDefect when out of range."),
""")

p.run()
