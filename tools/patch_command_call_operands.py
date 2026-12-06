#!/usr/bin/env python3
r"""
Patch `claude-command-call-operands` (ARCHITECTURE.md rev 72 -> rev 73).

1. Lexer (06): a name DIRECTLY followed by a quote is Nim's generalized raw string call: `mirror"test"` == `mirror(r"test")`.
2. Parser (07): a command call is also accepted
   * as the right operand of a binary operator  (`if 2 == plusOne 1:`, `echo 1 + plusOne 1`),
   * after a prefix operator                    (`if not w.endsWith "x":`),
   * as the iterable of a `for` header          (`for m in mirror "ab":`).
   In operand position the first argument may not start with `[` (so `5 + xs [1]` still indexes).
3. Manual (22), ARCHITECTURE.md and tests n354-n355.

Run from the repository root:  python3 tools/patch_command_call_operands.py --dry-run
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-command-call-operands",
          title="raw-string call f\"x\", command call as an operand and in a for header",
          requires=[])

# base commit seen by the author: e217db9 (branch bugfixCommandCall, tree dirty)

# ---------------------------------------------------------------- 06 lexer
p.edit("src/06_lexer.nim", "generalized raw string call: name\"text\" == name(r\"text\")",
r"""        of "true", "false": tokBool
        else: tokIdent
      result.add(Token(kind: k, lexeme: word, line: line))
""",
r"""        of "true", "false": tokBool
        else: tokIdent
      if k == tokIdent and i < src.len and src[i] in {'"', '\''}:
        # NOTE(design): Nim's generalized raw string literal: `f"text"` is `f(r"text")` (no escapes, a doubled quote is one quote).
        # The `(` has no whitespace before it (spBefore stays false), so the result is an ordinary call, never a command call.
        let ln = line
        let rawArg = readRawStr(src, i, ln, file, src[i])
        result.add(Token(kind: tokIdent, lexeme: word, line: ln))
        result.add(Token(kind: tokLParen, lexeme: "(", line: ln))
        result.add(Token(kind: tokStr, lexeme: rawArg, line: ln))
        result.add(Token(kind: tokRParen, lexeme: ")", line: ln))
        continue
      result.add(Token(kind: k, lexeme: word, line: line))
""")

# ---------------------------------------------------------------- 07 parser
p.edit("src/07_parser.nim", "forward declarations used by parseExpr / parseUnary",
r"""proc parseExprOrCommand(p: var Parser): Expr

proc parseInterpolatedParts(""",
r"""proc parseExprOrCommand(p: var Parser): Expr
proc isCommandCallStart(p: Parser, inOperand = false): bool
proc parseCommandCall(p: var Parser): Expr

proc parseInterpolatedParts(""")

p.edit("src/07_parser.nim", "prefix operator: a command call is an operand",
r"""    return Expr(line: ln, kind: ekUnary, unOp: op, unExpr: p.parseUnary())""",
r"""    # NOTE(design): Nim accepts a command call as the operand of a prefix operator (`not w.endsWith "x"`).
    if p.isCommandCallStart(inOperand = true):
      return Expr(line: ln, kind: ekUnary, unOp: op, unExpr: p.parseCommandCall())
    return Expr(line: ln, kind: ekUnary, unOp: op, unExpr: p.parseUnary())""")

p.edit("src/07_parser.nim", "binary operator: a command call is the right operand",
r"""    let rhs = p.parseExpr(prec + 1)""",
r"""    # NOTE(design): as in Nim, a command call may be the right operand (`2 == plusOne 1`, `1 + foo a`); its arguments run to the
    # end of the expression, so `1 + foo 2 + 3` is `1 + foo(2 + 3)`.
    let rhs = if p.isCommandCallStart(inOperand = true): p.parseCommandCall() else: p.parseExpr(prec + 1)""")

p.edit("src/07_parser.nim", "comment of the command-call section",
r"""# Recognised at the start of a statement and as the right-hand side of `=` / var / let / return / yield / discard, never inside a
# larger expression. Rule: a dotted name, WHITESPACE, then a token of the same line that can only start an argument.""",
r"""# Recognised at the start of a statement, as the right-hand side of `=` / var / let / return / yield / discard, as the condition of
# `if` / `elif` / `while`, as the iterable of `for`, and (rev 73) as the right operand of a binary operator or the operand of a prefix
# operator (`inOperand`). Rule: a dotted name, WHITESPACE, then a token of the same line that can only start an argument.""")

p.edit("src/07_parser.nim", "startsCommandArg: inOperand parameter",
r"""proc startsCommandArg(p: Parser, j: int, line: int): bool =
  if j >= p.toks.len: return false
  let t = p.toks[j]
  if not t.spBefore or t.line != line: return false""",
r"""proc startsCommandArg(p: Parser, j: int, line: int, inOperand = false): bool =
  if j >= p.toks.len: return false
  let t = p.toks[j]
  if not t.spBefore or t.line != line: return false
  # INVARIANT: in operand position `xs [1]` stays an index (`5 + xs [1]`), as before rev 73.
  if inOperand and t.kind == tokLBracket: return false""")

p.edit("src/07_parser.nim", "isCommandCallStart: inOperand parameter",
r"""proc isCommandCallStart(p: Parser): bool =""",
r"""proc isCommandCallStart(p: Parser, inOperand = false): bool =""")

p.edit("src/07_parser.nim", "isCommandCallStart: pass inOperand on",
r"""  result = p.startsCommandArg(j, p.cur.line)""",
r"""  result = p.startsCommandArg(j, p.cur.line, inOperand)""")

p.edit("src/07_parser.nim", "for header: the iterable may be a command call",
r"""    let iter = p.parseExpr()""",
r"""    let iter = p.parseExprOrCommand()""")

# ---------------------------------------------------------------- 22 manual
p.edit("src/22_pager_manual.nim", "manual: command call contexts and f\"x\"",
r"""  Calls: f(a, b)   x.f(a) (UFCS)   foo a, b (command call at the start of
  a statement or after = var let return discard). The callee may be any
""",
r"""  Calls: f(a, b)   x.f(a) (UFCS)   foo a, b (command call at the start of
  a statement, after = var let return discard, as an if/elif/while
  condition, after `in` of a for loop and as the right operand of an
  operator: `if 2 == plusOne 1:`, `echo 1 + plusOne 1`). A name directly
  followed by a quote is a call with a raw string: f"text" is f(r"text").
  The callee may be any
""")

# ---------------------------------------------------------------- ARCHITECTURE.md
p.edit("ARCHITECTURE.md", "revision line",
r"""**Revision 72** (2026-12-06).""",
r"""**Revision 73** (2026-12-07).""")

p.edit("ARCHITECTURE.md", "history entry rev 73",
r"""n353 (REPL transcript, helper `tests/repl/lib/m353_imp.nash`;276 passed, 0 failed, 0 skipped;13 REPL test(s), 0 failed ).
""",
r"""n353 (REPL transcript, helper `tests/repl/lib/m353_imp.nash`;276 passed, 0 failed, 0 skipped;13 REPL test(s), 0 failed ).
rev 73 = `command-call-operands`: Nim's generalized raw string call `mirror"test"` == `mirror(r"test")` (lexer, 06); a command call as the right operand of a binary operator, after a prefix operator and as the iterable of `for` (`if 2 == plusOne 1:`, `echo 1 + plusOne 1`, `if not w.endsWith "x":`, `for m in mirror "ab":`; `isCommandCallStart(inOperand)`, 07); manual (22); n354-n355 (not yet run).
""")

p.edit("ARCHITECTURE.md", "section 8: command call contexts",
r"""never
  inside a larger expression (`1 + foo a` is an error, as in Nim) and there is no trailing-block form (`foo x:`).""",
r"""(4) (rev 73, as in Nim)
  as the RIGHT operand of a binary operator or the operand of a prefix operator (`2 == plusOne 1`, `echo 1 + plusOne 1`, `not w.endsWith "x"`) and as the
  iterable of `for` (`for m in mirror "ab":`); there the first argument may not start with `[` (so `5 + xs [1]` still indexes) and the arguments run to the
  end of the expression (`1 + foo 2 + 3` is `1 + foo(2 + 3)`); the left operand never becomes a command call (`foo a == b` is `foo(a == b)`); there is no trailing-block form (`foo x:`).""")

p.edit("ARCHITECTURE.md", "section 8: generalized raw string call",
r"""`$'..'` is NOT a shell string.""",
r"""`$'..'` is NOT a shell string. A name DIRECTLY followed by a quote (no whitespace) is Nim's generalized raw string call (rev 73): `f"x"` / `f'x'` is lexed as the tokens `f ( "x" )` with the argument read by `readRawStr` (no escapes, a doubled quote is one quote), like `re"..."`; `f "x"` (with a space) stays a command call with an ordinary string.""")

p.edit("ARCHITECTURE.md", "decision log: command calls",
r"""| Command calls are parsed only at statement level, as the right-hand side of `=`/var/let/return/discard and as the condition of `if`/`elif`/`while` (rev 70), and need whitespace + an unambiguous argument start (`Token.spBefore`); `foo -x` stays binary | matches Nim where it matters, cannot change the meaning of any existing expression (`a -1`, `a - 1`, `a[i]`, `f (x)`) |""",
r"""| Command calls are parsed at statement level, as the right-hand side of `=`/var/let/return/discard, as the condition of `if`/`elif`/`while` (rev 70), and (rev 73) as the right operand of a binary operator, after a prefix operator and as the iterable of `for`; they need whitespace + an unambiguous argument start (`Token.spBefore`); `foo -x` stays binary, and in operand position `[` does not start an argument | the maintainer checked with Nim 2.4.3 that `1 + foo a`, `b == foo a`, `if 2 == plusOne 1:` and `echo 1 + plusOne 1` are valid (this replaces the earlier decision that a command call never appears inside a larger expression); the extra positions were parse errors before, and the `[` rule keeps `5 + xs [1]` an index |
| `name"text"` / `name'text'` with no whitespace is a call `name(r"text")`, made by the lexer (rev 73) | Nim's generalized raw string literal; the token stream is the same as for `re"..."`, so the parser, checker and VM need no change |""")

p.edit("ARCHITECTURE.md", "test index",
r"""n120–n125 command-call syntax""",
r"""n120–n125 command-call syntax (n354 raw-string call `f"x"`, n355 command call as an operand and in `for`)""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n354_raw_string_call.nash", "generalized raw string call",
r"""# name"text" is name(r"text"): raw string, no escapes
proc mirror(s: string): string = s
proc shout(s: string): string = s & "!"
echo mirror"test"
echo shout"hi there"
echo mirror"a\nb"
echo "test" == mirror"test"
let t = mirror'x y'
echo t
echo shout"x".len
if "test" == mirror"test":
  echo "yes1"
for m in mirror"ab":
  echo m
""")
p.new_file("tests/new/n354_raw_string_call.expected", "expected output of n354",
r"""test
hi there!
a\nb
true
x y
2
yes1
a
b
""")

p.new_file("tests/new/n355_command_call_operand.nash", "command call as an operand and in for",
r"""# a command call as the right operand of an operator, after a prefix operator and in a for header
proc plusOne(i: int): int = i + 1
proc mirror(s: string): string = s
proc add3(a: int, b: int, c: int): int = a + b + c
echo 1 + plusOne 1
if 2 == plusOne 1:
  echo "yes"
if 2 == plusOne 1: echo "inline"
var a = 1
var b = 2
echo b == plusOne a
let r = 10 + add3 1, 2, 3
echo r
let w = "abc"
if not w.startsWith "x":
  echo "no x"
for m in mirror "ab":
  echo m
let k = 7
if k == 0:
  echo "zero"
elif k == plusOne 6:
  echo "seven"
let xs = @[10, 20, 30]
echo 5 + xs [1]
""")
p.new_file("tests/new/n355_command_call_operand.expected", "expected output of n355",
r"""3
yes
inline
true
16
no x
a
b
seven
25
""")

p.run()
