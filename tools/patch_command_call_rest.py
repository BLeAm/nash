#!/usr/bin/env python3
r"""
Patch `claude-command-call-rest` (ARCHITECTURE.md rev 74 -> rev 75), follow-up of `claude-command-call-operands`.

1. Parser (07): a command call as an argument of `echo` (`echo plusOne 1`, `echo w.startsWith "a"`); `parseEchoArg`.
   `[` never starts such an argument, so `echo xs [1] + 1` still indexes (n124).
2. Lexer (06): triple-quoted generalized raw string `name'''text'''` (`readGenRawStr`).
3. Highlighter (17): `name"text"` / `name'text'` / `name'''text'''` are coloured as one raw-string token.
4. Manual (22), ARCHITECTURE.md, tests n356-n357.

Run from the repository root:  python3 tools/patch_command_call_rest.py --dry-run
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-command-call-rest",
          title="echo command call, triple-quoted generalized raw string, highlighter",
          requires=["claude-command-call-operands"])

# base: ARCHITECTURE.md rev 74 (patches claude-command-call-operands and docs-rev74-command-call-confirmed applied)

# ---------------------------------------------------------------- 07 parser: echo arguments
p.edit("src/07_parser.nim", "parseEchoArg after parseExprOrCommand",
r'''    result = p.parseCommandArgs(result, result.line)

# `defer: X` followed by statements S''',
r'''    result = p.parseCommandArgs(result, result.line)

# An argument of `echo`: a command call is allowed (`echo plusOne 1`, `echo w.startsWith "a"`), but `[` never starts its first
# argument, so `echo xs [1] + 1` is still an index. The arguments of a command call run to the end of the line, as in Nim
# (`echo add3 1, 2, 3` passes all three numbers to add3).
proc parseEchoArg(p: var Parser): Expr =
  if p.isCommandCallStart(inOperand = true): return p.parseCommandCall()
  result = p.parseExpr()
  if result.kind == ekDot and p.startsCommandArg(p.pos, p.prevLine, inOperand = true):
    result = p.parseCommandArgs(result, result.line)

# `defer: X` followed by statements S''')

p.edit("src/07_parser.nim", "echo statement uses parseEchoArg",
r'''      args.add(p.parseExpr())
      while p.match(tokComma): args.add(p.parseExpr())
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skEcho, echoArgs: args)''',
r'''      args.add(p.parseEchoArg())
      while p.match(tokComma): args.add(p.parseEchoArg())
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skEcho, echoArgs: args)''')

# ---------------------------------------------------------------- 06 lexer: triple-quoted generalized raw string
p.edit("src/06_lexer.nim", "readGenRawStr",
r'''# ---- statement-list parentheses: `( stmt; stmt; value )` and the same over several lines ----''',
r'''# The raw string after a name: `f"x"`, `f'x'` and Nim's triple-quoted `f"""x"""` (a newline right after the opening quotes is dropped,
# the LAST three quotes of a run close the string, so `f""""x""""` holds `"x"`). `i` is at the opening quote; `line` advances over the
# newlines of a triple-quoted string. A plain `r"""..."""` still goes through readRawStr (unchanged).
proc readGenRawStr(src: string, i: var int, line: var int, file = ""): string =
  if src[i] == '"' and i + 2 < src.len and src[i+1] == '"' and src[i+2] == '"':
    i += 3
    if i < src.len and src[i] == '\r': inc i
    if i < src.len and src[i] == '\n':
      inc i
      inc line
    while i < src.len:
      if i + 2 < src.len and src[i] == '"' and src[i+1] == '"' and src[i+2] == '"':
        while i + 3 < src.len and src[i+3] == '"':
          result.add('"')
          inc i
        i += 3
        return
      if src[i] == '\n': inc line
      if src[i] != '\r': result.add(src[i])
      inc i
    cfail("LexerError", "Unterminated triple-quoted raw string literal", line, file)
  result = readRawStr(src, i, line, file, src[i])

# ---- statement-list parentheses: `( stmt; stmt; value )` and the same over several lines ----''')

p.edit("src/06_lexer.nim", "generalized raw string call uses readGenRawStr",
r'''        let ln = line
        let rawArg = readRawStr(src, i, ln, file, src[i])''',
r'''        let ln = line
        let rawArg = readGenRawStr(src, i, line, file)''')

# ---------------------------------------------------------------- 17 highlighter
p.edit("src/17_repl_highlight.nim", "highlight name\"text\" as one raw-string token",
r'''      if word in NashKeywords:
        result.add(CBold & CBlue & word & CReset)''',
r'''      if word notin NashKeywords and word notin ["true", "false"] and i < line.len and line[i] in {'"', '\''}:
        # CONTRACT(06->17): `name"text"`, `name'text'` and `name"""text"""` (Nim's generalized raw string call) are one token for the lexer.
        let pq = line[i]
        if pq == '"' and line.continuesWith("\"\"\"", i):
          i += 3
          while i < line.len and not line.continuesWith("\"\"\"", i): inc i
          if i < line.len:
            i += 3
            while i < line.len and line[i] == '"': inc i
        else:
          inc i
          while i < line.len:
            if line[i] == pq:
              if i + 1 < line.len and line[i+1] == pq:
                i += 2
                continue
              break
            inc i
          if i < line.len: inc i
        result.add(CFgOrange & line[start ..< i] & CReset)
        continue
      if word in NashKeywords:
        result.add(CBold & CBlue & word & CReset)''')

# ---------------------------------------------------------------- 22 manual
p.edit("src/22_pager_manual.nim", "manual: echo and triple-quoted raw string",
r'''  condition, after `in` of a for loop and as the right operand of an
  operator: `if 2 == plusOne 1:`, `echo 1 + plusOne 1`). A name directly
  followed by a quote is a call with a raw string: f"text" is f(r"text").
''',
r'''  condition, after `in` of a for loop, as an argument of echo and as the
  right operand of an operator: `if 2 == plusOne 1:`, `echo plusOne 1`).
  A name directly followed by a quote is a call with a raw string:
  f"text" is f(r"text"), fTRIPLEQtextTRIPLEQ is a triple-quoted one.
''')

# ---------------------------------------------------------------- ARCHITECTURE.md
p.edit("ARCHITECTURE.md", "revision line",
r'''**Revision 74** (2026-12-07).''',
r'''**Revision 75** (2026-12-07).''')

p.edit("ARCHITECTURE.md", "history entry rev 75",
r'''`if 2 == plusOne 1: ...`); no source change.
''',
r'''`if 2 == plusOne 1: ...`); no source change.
rev 75 = `command-call-rest`: a command call as an argument of `echo` (`echo plusOne 1`; `parseEchoArg`, 07); triple-quoted generalized raw string `f"""text"""` (`readGenRawStr`, 06); the REPL highlighter (17) colours `name"text"` / `name'text'` / `name"""text"""` as one raw-string token; manual (22); n356-n357 (not yet run; the highlighter has no automatic test: check by hand that `mirror"test"` is one orange token).
''')

p.edit("ARCHITECTURE.md", "section 8: echo",
r'''iterable of `for` (`for m in mirror "ab":`); there the first argument may not start with `[`''',
r'''iterable of `for` (`for m in mirror "ab":`) and as an argument of `echo` (rev 75: `echo plusOne 1`, `echo w.startsWith "a"`; `parseEchoArg`, 07); there the first argument may not start with `[`''')

p.edit("ARCHITECTURE.md", "section 8: triple-quoted raw call",
r'''`f "x"` (with a space) stays''',
r'''`f"""x"""` is a triple-quoted raw string (rev 75, `readGenRawStr`, 06: a newline right after the opening quotes is dropped, the last three quotes of a run close it, so `f""""x""""` holds `"x"`); a plain `r"""..."""` is NOT changed (still `readRawStr`); the highlighter (17) treats the whole `name"..."` as one token; `f "x"` (with a space) stays''')

p.edit("ARCHITECTURE.md", "decision log: echo",
r'''after a prefix operator and as the iterable of `for`; they need''',
r'''after a prefix operator and as the iterable of `for`, and (rev 75) as an argument of `echo`; they need''')

p.edit("ARCHITECTURE.md", "test index",
r'''n355 command call as an operand and in `for`)''',
r'''n355 command call as an operand and in `for`, n356 `echo` with a command call, n357 triple-quoted raw call)''')

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n356_echo_command_call.nash", "command call as an echo argument",
r'''# a command call as an argument of echo; `[` does not start one (echo xs [1] + 1 is an index)
proc plusOne(i: int): int = i + 1
proc add3(a: int, b: int, c: int): int = a + b + c
let w = "abc"
echo plusOne 1
echo "x", plusOne 2
echo add3 1, 2, 3
echo w.startsWith "a"
echo "a.bak".endsWith ".bak"
let xs = @[10, 20, 30]
echo xs [1] + 1
echo plusOne 1 + 1
''')
p.new_file("tests/new/n356_echo_command_call.expected", "expected output of n356",
r'''2
x3
6
true
true
21
3
''')

p.new_file("tests/new/n357_raw_call_triple.nash", "triple-quoted generalized raw string call",
r'''# name"""text""": triple-quoted raw string passed to the proc
proc mirror(s: string): string = s
proc size(s: string): int = s.len
echo mirror"""a "quoted" word"""
echo size"""abc"""
echo size"""
ab\ncd"""
echo mirror"after"
echo size""""x""""
''')
p.new_file("tests/new/n357_raw_call_triple.expected", "expected output of n357",
r'''a "quoted" word
3
6
after
3
''')

p.run()
