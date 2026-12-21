#!/usr/bin/env python3
"""
Section 25 follow-up (rev 170), base: dev-template 3078a5d
  1. `for x {.inject.} in ...` (also inside tuple patterns) is accepted and keeps the name.
  2. A trailing `:` / `do:` block is accepted as the value after `=`, `return`, `yield`, `discard`.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-13-for-inject-value-block",
          title="pragma on `for` variables; trailing block in value position")

PARSER = "src/07_parser.nim"

p.edit(PARSER, "helpers: attachTrailingBlock / parseValue",
"""proc parseSingleVar(p: var Parser, isLet: bool): Stmt =
""",
"""# Section 25, T4 / T11 (+ rev 170): a trailing `:` / `do:` + block after a call or a bare / dotted name. `lo` is the first token
# of `lhs`. Returns `lhs` unchanged when no block follows.
proc attachTrailingBlock(p: var Parser, lhs: Expr, lo: int): Expr =
  result = lhs
  let isDoBlock = p.cur.kind == tokIdent and p.cur.lexeme == "do" and p.peek().kind == tokColon
  if not isDoBlock and p.cur.kind != tokColon: return
  if lhs.kind notin {ekCall, ekIdent, ekDot}:
    if isDoBlock:
      cfail("ParseError", "'do:' must follow a call on the same line (`f(x) do:` or `f x do:`)", lhs.line, p.file)
    return
  if lhs.kind in {ekIdent, ekDot}:
    let endHead = p.pos
    result = Expr(line: lhs.line, kind: ekCall, callTarget: lhs, callSrc: p.srcId,
                  callLo: lo, callHi: endHead, callArg: endHead)
  if isDoBlock: discard p.advance()  # 'do'
  discard p.advance()              # ':'
  let blkLo = p.pos
  discard p.parseBlock()           # validates syntax and advances past the closing DEDENT (or the single statement's newline)
  result.callBlkLo = blkLo
  result.callBlkHi = p.pos

# The value after `=`, `return`, `yield` or `discard`: an expression or command call, optionally with a trailing block (as in Nim).
# NOT used for `if` / `while` / `for` headers, where the `:` belongs to the statement.
proc parseValue(p: var Parser): Expr =
  let lo = p.pos
  let e = p.parseExprOrCommand()
  result = p.attachTrailingBlock(e, lo)

proc parseSingleVar(p: var Parser, isLet: bool): Stmt =
""")

p.edit(PARSER, "tuple unpacking value",
"""    discard p.expect(tokAssign, "Expected '=' after tuple unpacking")
    let init = p.parseExprOrCommand()
""",
"""    discard p.expect(tokAssign, "Expected '=' after tuple unpacking")
    let init = p.parseValue()
""")

p.edit(PARSER, "var / let / const value",
"""    if p.match(tokAssign): init = p.parseExprOrCommand()
""",
"""    if p.match(tokAssign): init = p.parseValue()
""")

p.edit(PARSER, "pragma after a loop variable",
"""    return p.expect(tokIdent, "Expected loop variable").lexeme
""",
"""    let name = p.expect(tokIdent, "Expected loop variable").lexeme
    discard p.parsePragmaList()      # `for it {.inject.} in xs`: read by the template hygiene scan (10) from the tokens
    return name
""")

p.edit(PARSER, "return / yield value",
"""      e = p.parseExprOrCommand()
    elif isYield:
""",
"""      e = p.parseValue()
    elif isYield:
""")

p.edit(PARSER, "discard value",
"""      discardArg = p.parseExprOrCommand()
""",
"""      discardArg = p.parseValue()
""")

p.edit(PARSER, "assignment value",
"""      let rhs = p.parseExprOrCommand()
""",
"""      let rhs = p.parseValue()
""")

# statement level: same behaviour as before, now through the shared helper
p.edit(PARSER, "statement-level trailing block uses the helper",
       r'''    # Section 25, T4 (F9): a trailing `:` + block after a call (`foo x:`, `foo(x):`, `r.foo(x):`, `r.foo x:`) or a bare / dotted name
    # (`foo:`, `r.foo:`) at statement level. Because imports are checked after parsing (F12), the parser records the block span on `ekCall`
    # and the checker (10) rejects a non-template callee with `'...' is not a template and cannot take a ':' block`.
    # Section 25, T11 (D18): `f(x) do:`, `f x do:`, `r.f do:` and `f do:` are the same block as `f(x):` / `f x:` with another spelling
    # (the span `callBlkLo ..< callBlkHi` starts after the `:`, the `do` token is not part of the call or of the block). No parameters,
    # statement level only, one block per call.
    let isDoBlock = p.cur.kind == tokIdent and p.cur.lexeme == "do" and p.peek().kind == tokColon
    if isDoBlock and lhs.kind notin {ekCall, ekIdent, ekDot}:
      cfail("ParseError", "'do:' must follow a call on the same line (`f(x) do:` or `f x do:`)", ln, p.file)
    if (p.cur.kind == tokColon or isDoBlock) and lhs.kind in {ekCall, ekIdent, ekDot}:
      if lhs.kind in {ekIdent, ekDot}:
        let endHead = p.pos
        lhs = Expr(line: ln, kind: ekCall, callTarget: lhs, callSrc: p.srcId,
                   callLo: stmtLo, callHi: endHead, callArg: endHead)
      if isDoBlock: discard p.advance()  # 'do'
      discard p.advance()              # ':'
      let blkLo = p.pos
      discard p.parseBlock()           # validates syntax and advances past the closing DEDENT (or the single statement's newline)
      lhs.callBlkLo = blkLo
      lhs.callBlkHi = p.pos
      return Stmt(line: ln, kind: skExpr, exprStmt: lhs)
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skExpr, exprStmt: lhs)

''',
"""    # Section 25, T4 (F9) / T11 (D18): `foo x:`, `foo(x):`, `r.foo:`, `f(x) do:` ... Because imports are checked after parsing (F12),
    # the parser records the block span on `ekCall` and the checker (10) rejects a non-template callee.
    lhs = p.attachTrailingBlock(lhs, stmtLo)
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skExpr, exprStmt: lhs)

""")

p.edit("src/10_typechecker_expr.nim", "hygiene scan: pragmas of `for` variables",
"""      while j < n and body[j].kind != tokIn and body[j].kind != tokNewline and body[j].kind != tokColon:
        if body[j].kind == tokIdent: result.tmplAddDecl(body[j].lexeme, j, @[])
        inc j
""",
"""      while j < n and body[j].kind != tokIn and body[j].kind != tokNewline and body[j].kind != tokColon:
        if body[j].kind == tokIdent:
          var prag: seq[string]
          let after = tmplPragmaAt(body, j + 1, prag)    # the pragma names are not loop variables
          result.tmplAddDecl(body[j].lexeme, j, prag)
          j = after
        else:
          inc j
""")

# ---- manual (line texts from the maintainer's grep) ----
p.edit("src/22_pager_manual.nim", "manual: block parameter",
"""  parameter receives (statement position only). `do:` is the same block
""",
"""  parameter receives (statement, or after `=`). `do:` is the same block
""")

p.edit("src/22_pager_manual.nim", "manual: limits",
"""  parsed in statement position only (not in `let x = t:` or `let x = t do:`),
""",
"""  parsed at statement level and after `=`, `return`, `yield`, `discard`,
""")

# ---- tests ----
def test(name, src_text, expected=None):
    p.new_file("tests/new/%s.nash" % name, "test", src_text)
    if expected is not None:
        p.new_file("tests/new/%s.expected" % name, "expected", expected)

test("n665_tmpl_for_inject", '''template forEach[T](list: seq[T], body: untyped) =
  for it {.inject.} in list:
    body

forEach(@[1, 2, 3]):
  echo it

template eachPair(list: untyped, body: untyped) =
  for i {.inject.}, x {.inject.} in list:
    body

eachPair(@["a", "b"]):
  echo i, " ", x

template eachFirst(list: untyped, body: untyped) =
  for (a {.inject.}, b) in list:
    body

let b = "caller"
eachFirst(@[(7, 8)]):
  echo a, " ", b
''', "1\n2\n3\n0 a\n1 b\n7 caller\n")

test("n666_tmpl_for_hygienic", '''# expect-error: Undeclared identifier
template forEach(list: untyped, body: untyped) =
  for it in list:
    body

forEach(@[1]):
  echo it
''')

test("n667_tmpl_value_block", '''template g(body: untyped): int =
  var result {.inject.} = 0
  body
  result

var r = g:
  result = 1 + 2
echo r

template val(body: untyped): int =
  body

let a = val:
  10
echo a

var b = 0
b = val do:
  a + 1
echo b

let c = val: 7
echo c

template startAt(n: int, body: untyped): int =
  var acc {.inject.} = n
  body
  acc

let s = startAt 10:
  acc += 5
echo s

proc f(): int =
  return val:
    let y = 20
    y + 1

echo f()
''', "3\n10\n11\n7\n15\n21\n")

test("n668_value_block_not_template", '''# expect-error: is not a template
proc one(): int = 1

let x = one:
  echo 1
''')

# ---- docs ----
p.edit("ARCHITECTURE.md", "revision", "**Revision 169**", "**Revision 170**")

p.edit("docs/HISTORY.md", "history entry",
"(32 + n659b, n664); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`).",
"(32 + n659b, n664); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`).\n"
"* **Rev 170**, `tmpl-13-for-inject-value-block` (07, 10, 22; base `3078a5d`; NOT yet run by the maintainer): a pragma list is accepted "
"after a `for` variable and `{.inject.}` keeps that name; a trailing `:` / `do:` block is accepted after `=`, `return`, `yield` and "
"`discard`. Tests n665-n668.")

p.edit("docs/LIMITATIONS.md", "block position (do:)", "at statement level, the LAST argument", "at statement level or as a value, the LAST argument")
p.edit("docs/LIMITATIONS.md", "block position", "is parsed in statement position only.",
       "is parsed at statement level and after `=`, `return`, `yield`, `discard` (not in other expression positions).")
p.edit("docs/FEATURE_NOTES.md", "block position", "(statement position only); `f(x):`",
       "(statement level, or the value after `=` / `return` / `yield` / `discard`); `f(x):`")

p.edit("docs/roadmaps/25-templates.md", "25.9 note",
"* **T12 follow-up (`tmpl-12b-type-conv`",
"* **Rev 170 (`tmpl-13-for-inject-value-block`, not yet run).** Two gaps with Nim found in real use: `for it {.inject.} in xs` "
"(07 `parseForTarget`; 10 `scanTemplateDecls` also took the pragma name for a loop variable) and `var r = g:` + block "
"(07 `attachTrailingBlock` / `parseValue`, replaces the statement-level-only rule of T4 note (1) and T11). Injected names still "
"reach the caller's scope, as in Nim (`var result {.inject.}` expanded twice in one scope is a redefinition in Nim 2.4.3).\n"
"* **T12 follow-up (`tmpl-12b-type-conv`")

p.run()
