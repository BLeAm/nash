#!/usr/bin/env python3
"""
Command-call syntax:   greet "world"     show addTwo(1, 2)     xs.add 5     add xs, 6     let n = addTwo 3, 4
                       say "x", level = 2     return twice twice(x)     discard twice 4     if c: say "inline"

`foo a, b` is parsed as `foo(a, b)` (a dotted name may be the callee: `xs.add 5`). It is recognised at the start of a statement and
as the right-hand side of `=`, `var`/`let`, `return`/`yield` and `discard`, never inside a larger expression (as in Nim).

The lexer records whether whitespace precedes a token (Token.spBefore). A command call needs: dotted name, WHITESPACE, then a token
on the same line that can only start an argument: identifier, int/float/string/bool/nil literal, `not`, `@`, `[`, `{`, `$x`, or a
shell literal. NOT command-call starts (unchanged behaviour): `foo (x)` is already an ordinary call, and `foo -x` / `foo +x` stay
binary operators - write `foo(-x)`.

Files: 06 (Token.spBefore), 07 (parser), ARCHITECTURE.md, interfaces.txt, tests n120-n124.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-command-call",
          title="command-call syntax: foo a, b",
          requires=["claude-untyped-lambda", "claude-mitems"])

# base commit seen by the author: ARCHITECTURE.md revision 13 (patches claude-untyped-lambda and claude-mitems applied)

# ---------------------------------------------------------------- 06: lexer
p.edit("src/06_lexer.nim", "Token.spBefore",
r"""  Token = object
    kind: TokKind
    lexeme: string
    line: int
""",
r"""  Token = object
    kind: TokKind
    lexeme: string
    line: int
    spBefore: bool    # whitespace (or a line break) directly before the token; used by command-call syntax (07)
""")

p.edit("src/06_lexer.nim", "tokenize: remember whether whitespace precedes each token",
r"""    parenDepth = 0
    atLineStart = true

  while i < src.len:
    if atLineStart and parenDepth == 0:
""",
r"""    parenDepth = 0
    atLineStart = true
    spMark = 0          # tokens before this index already carry their spBefore flag
    spCur = false       # whitespace before the character the current iteration starts at

  while i < src.len:
    # NOTE(design): an iteration may add several tokens or none; the flag goes to the first token the previous
    # iteration produced (every `continue` of the loop body ends up here as well).
    if result.len > spMark:
      result[spMark].spBefore = spCur
      spMark = result.len
    spCur = i > 0 and src[i - 1] in {' ', '\t', '\n', '\r'}
    if atLineStart and parenDepth == 0:
""")

p.edit("src/06_lexer.nim", "tokenize: flag of the last tokens",
r"""  if result.len > 0 and result[^1].kind != tokNewline:
    result.add(Token(kind: tokNewline, line: line))
  while indentStack.len > 1:
""",
r"""  if result.len > spMark:
    result[spMark].spBefore = spCur
  if result.len > 0 and result[^1].kind != tokNewline:
    result.add(Token(kind: tokNewline, line: line))
  while indentStack.len > 1:
""")

# ---------------------------------------------------------------- 07: parser
p.edit("src/07_parser.nim", "command-call helpers (after parseExpr)",
r"""# `defer: X` followed by statements S  ==>  `try: S finally: X`  (runs X when the block is left)
""",
r"""# ---- command-call syntax:  `foo a, b`  ==  `foo(a, b)` ----
# Recognised at the start of a statement and as the right-hand side of `=` / var / let / return / yield / discard, never inside a
# larger expression. Rule: a dotted name, WHITESPACE, then a token of the same line that can only start an argument.
# `foo (x)` is an ordinary call already; `foo -x` / `foo +x` stay binary operators (write `foo(-x)`).
# CONTRACT(06->07): relies on Token.spBefore, set by tokenize.
proc isCommandCallStart(p: Parser): bool =
  if p.cur.kind != tokIdent: return false
  var j = p.pos + 1
  while j + 1 < p.toks.len and p.toks[j].kind == tokDot and p.toks[j + 1].kind == tokIdent:
    j += 2
  if j >= p.toks.len: return false
  let t = p.toks[j]
  if not t.spBefore or t.line != p.cur.line: return false
  case t.kind
  of tokInt, tokFloat, tokStr, tokFmtStr, tokBool, tokNil, tokIdent, tokShellCode, tokShellOut, tokShellBoth,
     tokNot, tokAt, tokLBracket, tokLBrace, tokDollar:
    result = true
  else:
    result = false

proc parseCommandCall(p: var Parser): Expr =
  let ln = p.cur.line
  var target = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  while p.cur.kind == tokDot:
    discard p.advance()
    let f = p.expect(tokIdent, "Expected a method name after '.'")
    target = Expr(line: f.line, kind: ekDot, dotTarget: target, dotField: f.lexeme)
  var args: seq[Expr]
  var named: seq[tuple[name: string, val: Expr]]
  while true:
    if p.cur.kind == tokIdent and p.peek().kind == tokAssign and p.peek().lexeme == "=":
      # `say "x", level = 2`: a named argument
      let n = p.advance().lexeme
      discard p.advance()
      named.add((n, p.parseExpr()))
    else:
      args.add(p.parseExpr())
    if not p.match(tokComma): break
  result = Expr(line: ln, kind: ekCall, callTarget: target, callArgs: args, callNamed: named)

proc parseExprOrCommand(p: var Parser): Expr =
  if p.isCommandCallStart(): result = p.parseCommandCall()
  else: result = p.parseExpr()

# `defer: X` followed by statements S  ==>  `try: S finally: X`  (runs X when the block is left)
""")

p.edit("src/07_parser.nim", "let (a, b) = foo x",
r"""    discard p.expect(tokAssign, "Expected '=' after tuple unpacking")
    let init = p.parseExpr()
""",
r"""    discard p.expect(tokAssign, "Expected '=' after tuple unpacking")
    let init = p.parseExprOrCommand()
""")
p.edit("src/07_parser.nim", "var/let x = foo a",
r"""  if p.match(tokAssign): init = p.parseExpr()
  if tn.isNil and init.isNil:
""",
r"""  if p.match(tokAssign): init = p.parseExprOrCommand()
  if tn.isNil and init.isNil:
""")
p.edit("src/07_parser.nim", "return / yield foo a",
r"""    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      e = p.parseExpr()
""",
r"""    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      e = p.parseExprOrCommand()
""")
p.edit("src/07_parser.nim", "discard foo a",
r"""    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      discard p.parseExpr()
""",
r"""    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      discard p.parseExprOrCommand()
""")
p.edit("src/07_parser.nim", "expression statement / assignment: command call",
r"""  else:
    let lhs = p.parseExpr()
    if p.cur.kind == tokAssign:
      let op = p.advance().lexeme
      let rhs = p.parseExpr()
""",
r"""  else:
    let lhs = p.parseExprOrCommand()
    if p.cur.kind == tokAssign:
      let op = p.advance().lexeme
      let rhs = p.parseExprOrCommand()
""")

# ---------------------------------------------------------------- interfaces.txt
p.edit("interfaces.txt", "07: command-call helpers",
r"""proc binPrec(t: Token): int =
proc parseExpr(p: var Parser, minPrec = 0): Expr =
""",
r"""proc binPrec(t: Token): int =
proc parseExpr(p: var Parser, minPrec = 0): Expr =
proc isCommandCallStart(p: Parser): bool =
proc parseCommandCall(p: var Parser): Expr =
proc parseExprOrCommand(p: var Parser): Expr =
""")

# ---------------------------------------------------------------- ARCHITECTURE.md
p.edit("ARCHITECTURE.md", "revision line",
r"""**Revision 13** (2026-11-28).""",
r"""**Revision 14** (2026-11-28).""")
p.edit("ARCHITECTURE.md", "history entry",
r"""rev 13 = `mitems`/`mpairs`/`mvalues` (7.3, 8, 15, 17). If you were given an older revision""",
r"""rev 13 = `mitems`/`mpairs`/`mvalues` (7.3, 8, 15, 17);
rev 14 = command-call syntax (8, 10, 15, 17). If you were given an older revision""")
p.edit("ARCHITECTURE.md", "section 8: command-call syntax",
r"""* **Untyped lambdas:**""",
r"""* **Command-call syntax:** `foo a, b` is parsed as `foo(a, b)`; the callee may be a dotted name (`xs.add 5`) and `name = value`
  arguments are accepted (`say "x", level = 2`). It is recognised only (1) at the start of a statement (also an inline body such as
  `if c: foo a`) and (2) as the right-hand side of `=`, `var`/`let`, `return`/`yield` and `discard` (`parseExprOrCommand`, 07); never
  inside a larger expression (`1 + foo a` is an error, as in Nim) and there is no trailing-block form (`foo x:`). `isCommandCallStart`
  needs a dotted name, WHITESPACE (`Token.spBefore`, set by the lexer: whitespace or a line break directly before the token), then a
  token of the same line that can only start an argument: identifier, int/float/string/bool/nil literal, `not`, `@`, `[`, `{`, `$x`
  or a shell literal. Unchanged on purpose: `foo (x)` is an ordinary call already, and `foo -x` / `foo +x` stay binary operators
  (write `foo(-x)`; `add xs, -1` is fine, only the FIRST argument is affected). The argument list ends at the end of the line (no
  continuation after a trailing comma). The node is the same `ekCall` as `foo(a, b)`, so nothing after the parser knows the difference.
* **Untyped lambdas:**""")
p.edit("ARCHITECTURE.md", "section 15: no longer missing",
r"""`ref` objects (a `ref ValueError` where `ref Exception` is expected), command-call syntax (`foo a, b`),""",
r"""`ref` objects (a `ref ValueError` where `ref Exception` is expected),""")
p.edit("ARCHITECTURE.md", "section 15: planned order",
r"""Planned order (language side): command-call syntax,""",
r"""Planned order (language side):""")
p.edit("ARCHITECTURE.md", "section 12: test index",
r"""n110–n117 mitems/mpairs/mvalues (n115–n117 are error tests).""",
r"""n110–n117 mitems/mpairs/mvalues (n115–n117 are error tests), n120–n124 command-call syntax.""")
p.edit("ARCHITECTURE.md", "section 10: gotcha 15",
r"""a known proc type (a new kind of call, an initialiser, a field) must call `hintLambda(e, expectedType)` before `checkExpr(e)`.
""",
r"""a known proc type (a new kind of call, an initialiser, a field) must call `hintLambda(e, expectedType)` before `checkExpr(e)`.
15. `Token.spBefore` is filled in by the loop head of `tokenize` (06) for the first token of the previous iteration; a token
   built by hand (e.g. `Token(kind: tokEof, ...)`) simply has it false. Do not use it for anything but command-call detection.
""")
p.edit("ARCHITECTURE.md", "work board: command call",
r"""| `mitems`/`mpairs`/`mvalues` (patch `claude-mitems`, requires the row above) | Claude | master | 04, 09, 11, 15, 16 | delivered (rev 13), waiting for the maintainer's build and test run |""",
r"""| `mitems`/`mpairs`/`mvalues` (patch `claude-mitems`, requires the row above) | Claude | master | 04, 09, 11, 15, 16 | delivered (rev 13), waiting for the maintainer's build and test run |
| Command-call syntax (patch `claude-command-call`, requires both rows above) | Claude | master | 06, 07 | delivered (rev 14), waiting for the maintainer's build and test run |""")
p.edit("ARCHITECTURE.md", "decision log",
r"""like Nim's aliasing would |""",
r"""like Nim's aliasing would |
| Command calls are parsed only at statement level and as the right-hand side of `=`/var/let/return/discard, and need whitespace + an unambiguous argument start (`Token.spBefore`); `foo -x` stays binary | matches Nim where it matters, cannot change the meaning of any existing expression (`a -1`, `a - 1`, `a[i]`, `f (x)`) |""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n120_command_call_basic.nash", "command calls: procs, builtins, method form, let",
r"""proc greet(name: string) =
  echo "hello " & name

proc addTwo(a: int, b: int): int =
  a + b

proc show(x: int) =
  echo x

greet "world"
show addTwo(1, 2)
var xs: seq[int]
xs.add 5
add xs, 6
echo xs
let n = addTwo 3, 4
echo n
""")
p.new_file("tests/new/n120_command_call_basic.expected", "expected output",
r"""hello world
3
@[5, 6]
7
""")
p.new_file("tests/new/n121_command_call_args.nash", "command calls: default and named arguments, inline body, inside a proc",
r"""proc say(msg: string, level: int = 1) =
  echo "[" & $level & "] " & msg

say "start"
say "warn", 2
say "named", level = 3
if true: say "inline"

proc run(): int =
  say "in proc"
  return 7

echo run()
""")
p.new_file("tests/new/n121_command_call_args.expected", "expected output",
r"""[1] start
[2] warn
[3] named
[1] inline
[1] in proc
7
""")
p.new_file("tests/new/n122_command_call_contexts.nash", "command calls after =, return, discard",
r"""proc twice(x: int): int =
  x * 2

proc quad(x: int): int =
  return twice twice(x)

proc noop(x: int) = discard

discard twice 4
var r = 0
r = twice 21
echo r
echo quad(3)
noop 1
""")
p.new_file("tests/new/n122_command_call_contexts.expected", "expected output",
r"""42
12
""")
p.new_file("tests/new/n123_command_call_lambda.nash", "command call with a seq literal and an untyped lambda argument",
r"""proc apply(xs: seq[int], f: proc(x: int): int): seq[int] =
  var res: seq[int]
  for x in xs:
    res.add(f(x))
  return res

let ys = apply @[1, 2, 3], (x) => x * x
echo ys
""")
p.new_file("tests/new/n123_command_call_lambda.expected", "expected output",
r"""@[1, 4, 9]
""")
p.new_file("tests/new/n124_command_call_no_regression.nash", "binary operators next to a name keep their meaning",
r"""let a = 5
let b = a -1
let c = a - 1
let d = a-1
echo b
echo c
echo d
let xs = @[10, 20, 30]
echo xs [1] + 1
proc id(x: int): int =
  x
echo id (7)
""")
p.new_file("tests/new/n124_command_call_no_regression.expected", "expected output",
r"""4
4
4
21
7
""")

p.run()
