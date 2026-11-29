#!/usr/bin/env python3
"""
Statement-list expressions:  var a = (var b = 1; var c = 2; b + c)   and the same over several lines.
Nim: the parentheses open NO scope, so `b` and `c` stay visible after the declaration of `a`.
Run from the repository root:  python3 tools/patch_paren_block.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-paren-block",
          title="statement-list expressions ( stmt; stmt; value ) without a scope",
          requires=[])

# base commit seen by the author: not given (the pack header was missing); sources = ARCHITECTURE.md rev 25 + code.txt of the maintainer

# ---------------------------------------------------------------- 04: AST flag (no new enum member, R9)
p.edit("src/04_types_ast.nim", "ekBlock: flag for a statement-list expression",
r"""    of ekBlock:
      blkLabel: string
      blkBody: seq[Stmt]
""",
r"""    of ekBlock:
      blkLabel: string
      blkBody: seq[Stmt]
      blkNoScope: bool          # `( stmts; value )`: declares into the enclosing scope (Nim), checked only once
""")

# ---------------------------------------------------------------- 06: lexer
p.edit("src/06_lexer.nim", "soft line-break tokens + resolveParenBlocks pass, bracket-kind stack",
r"""proc tokenize(src: string, file = ""): seq[Token] =
  var
    i = 0
    line = 1
    indentStack = @[0]
    parenDepth = 0
    atLineStart = true
""",
r"""# ---- statement-list parentheses: `( stmt; stmt; value )` and the same over several lines ----
# NOTE(design): line breaks inside brackets are normally dropped. Inside a `(` tokenize emits them as "soft" tokNewline tokens (lexeme
# "s<column of the next line>", or "s;" for an explicit ';'). resolveParenBlocks keeps them, turned into real tokNewline / tokIndent /
# tokDedent, only in a `(` that holds statements and deletes them everywhere else, so every other bracket sees the token stream it always had.
# CONTRACT(06->07): a `(` that holds statements gets the lexeme "(;" (parsePrimary builds a block expression that opens no scope).
type
  ParenFrame = object
    stmtList: bool      # this bracket is a `(` that holds statements
    base: int           # column of its statements; -1 until the first line break inside it
    inds: seq[int]      # columns of the open indented blocks, inds[0] = base

const
  softContinue = {tokOp, tokAssign, tokArrow, tokColon, tokComma, tokDot, tokRParen, tokRBracket, tokRBrace,
                  tokAnd, tokOr, tokIn, tokNotin, tokDiv, tokMod, tokOf, tokElse, tokElif, tokExcept, tokFinally, tokEof}
  softStmtWords = {tokVar, tokLet, tokConst, tokDiscard, tokEcho, tokWhile, tokFor, tokReturn, tokBreak, tokContinue,
                   tokRaise, tokDefer, tokImport, tokType}
  softExprEnds = {tokInt, tokFloat, tokBool, tokStr, tokFmtStr, tokShellCode, tokShellOut, tokShellBoth, tokBangOut,
                  tokBangBoth, tokIdent, tokNil, tokRParen, tokRBracket, tokRBrace, tokBreak, tokContinue}

proc isSoftNl(t: Token): bool = t.kind == tokNewline and t.lexeme.len > 0

# Indentation column of the first line at or after src[start] that is neither blank nor a comment.
proc nextLineIndent(src: string, start: int): int =
  var j = start
  while j < src.len:
    var col = 0
    while j < src.len and src[j] == ' ':
      inc col
      inc j
    if j >= src.len: return 0
    if src[j] in {'\n', '\r', '#'}:
      while j < src.len and src[j] != '\n': inc j
      if j < src.len: inc j
      continue
    return col
  0

# Does the `(` at token index `i` (closed at `m`) hold statements? Yes when it starts with a statement keyword, or when a ';' or a line
# break between the end of one expression and the start of the next stands at its top level (nested brackets are skipped).
proc parenHoldsStmts(toks: seq[Token], closeOf: seq[int], i, m: int): bool =
  var f = i + 1
  while f < m and isSoftNl(toks[f]): inc f
  if f >= m: return false
  if toks[f].kind in softStmtWords: return true
  var k = f
  while k < m:
    let tk = toks[k].kind
    if tk in {tokLParen, tokLBracket, tokLBrace}:
      if closeOf[k] <= k: return false
      k = closeOf[k]
    elif isSoftNl(toks[k]):
      if toks[k].lexeme == "s;": return true
      var a = k - 1
      while a > f and isSoftNl(toks[a]): dec a
      var b = k + 1
      while b < m and isSoftNl(toks[b]): inc b
      if toks[a].kind in softExprEnds and toks[b].kind notin softContinue: return true
    inc k
  false

proc resolveParenBlocks(toks: var seq[Token]) =
  var anySoft = false
  for i in 0 ..< toks.len:
    if isSoftNl(toks[i]):
      anySoft = true
      break
  if not anySoft: return

  var closeOf = newSeq[int](toks.len)
  var openStack: seq[int]
  for i in 0 ..< toks.len:
    closeOf[i] = -1
    case toks[i].kind
    of tokLParen, tokLBracket, tokLBrace: openStack.add(i)
    of tokRParen, tokRBracket, tokRBrace:
      if openStack.len > 0: closeOf[openStack.pop()] = i
    else: discard
  var holds = newSeq[bool](toks.len)
  for i in 0 ..< toks.len:
    if toks[i].kind == tokLParen and closeOf[i] > i:
      holds[i] = parenHoldsStmts(toks, closeOf, i, closeOf[i])

  var outp = newSeqOfCap[Token](toks.len)
  var frames: seq[ParenFrame]
  for idx in 0 ..< toks.len:
    let tk = toks[idx].kind
    let ln = toks[idx].line
    if isSoftNl(toks[idx]):
      if frames.len == 0 or not frames[^1].stmtList: continue      # not a statement list: dropped, as before
      var nx = idx + 1
      while nx < toks.len and isSoftNl(toks[nx]): inc nx
      let nextKind = if nx < toks.len: toks[nx].kind else: tokEof
      let atOpen = outp[^1].kind == tokLParen
      if toks[idx].lexeme == "s;":
        if not atOpen and outp[^1].kind notin {tokNewline, tokIndent}:
          outp.add(Token(kind: tokNewline, line: ln))
        continue
      let col = parseInt(toks[idx].lexeme[1 .. ^1])
      if frames[^1].base < 0:
        frames[^1].base = col
        frames[^1].inds = @[col]
      if nextKind == tokRParen or atOpen: continue                  # the closing ')' flushes pending dedents
      let top = frames[^1].inds[^1]
      if col > top:
        if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln))
        outp.add(Token(kind: tokIndent, line: ln))
        frames[^1].inds.add(col)
      elif col < top and frames[^1].inds.len > 1:
        if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln))
        while frames[^1].inds.len > 1 and col < frames[^1].inds[^1]:
          discard frames[^1].inds.pop()
          outp.add(Token(kind: tokDedent, line: ln))
      elif outp[^1].kind notin {tokNewline, tokIndent}:
        outp.add(Token(kind: tokNewline, line: ln))
      continue
    case tk
    of tokLParen, tokLBracket, tokLBrace:
      let isList = tk == tokLParen and holds[idx]
      frames.add(ParenFrame(stmtList: isList, base: -1))
      if isList:
        var opener = toks[idx]
        opener.lexeme = "(;"
        outp.add(opener)
      else:
        outp.add(toks[idx])
    of tokRParen, tokRBracket, tokRBrace:
      if frames.len > 0:
        let fr = frames.pop()
        if fr.stmtList and fr.inds.len > 1:
          if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln))
          for _ in 1 ..< fr.inds.len: outp.add(Token(kind: tokDedent, line: ln))
      outp.add(toks[idx])
    else:
      outp.add(toks[idx])
  toks = outp

proc tokenize(src: string, file = ""): seq[Token] =
  var
    i = 0
    line = 1
    indentStack = @[0]
    parenDepth = 0
    parenKinds: seq[char]     # innermost bracket kind: '(' '[' '{'
    atLineStart = true
""")

p.edit("src/06_lexer.nim", "soft line break inside '('",
r"""        atLineStart = true
      inc line; inc i
    of '(': inc parenDepth; result.add(Token(kind: tokLParen, lexeme: "(", line: line)); inc i
    of ')': dec parenDepth; result.add(Token(kind: tokRParen, lexeme: ")", line: line)); inc i
    of '[': inc parenDepth; result.add(Token(kind: tokLBracket, lexeme: "[", line: line)); inc i
    of ']': dec parenDepth; result.add(Token(kind: tokRBracket, lexeme: "]", line: line)); inc i
    of '{': inc parenDepth; result.add(Token(kind: tokLBrace, lexeme: "{", line: line)); inc i
    of '}': dec parenDepth; result.add(Token(kind: tokRBrace, lexeme: "}", line: line)); inc i
""",
r"""        atLineStart = true
      elif parenKinds.len > 0 and parenKinds[^1] == '(' and not (result.len > 0 and isSoftNl(result[^1])):
        result.add(Token(kind: tokNewline, lexeme: "s" & $nextLineIndent(src, i + 1), line: line))
      inc line; inc i
    of '(':
      inc parenDepth
      parenKinds.add('(')
      result.add(Token(kind: tokLParen, lexeme: "(", line: line)); inc i
    of ')':
      dec parenDepth
      if parenKinds.len > 0: discard parenKinds.pop()
      result.add(Token(kind: tokRParen, lexeme: ")", line: line)); inc i
    of '[':
      inc parenDepth
      parenKinds.add('[')
      result.add(Token(kind: tokLBracket, lexeme: "[", line: line)); inc i
    of ']':
      dec parenDepth
      if parenKinds.len > 0: discard parenKinds.pop()
      result.add(Token(kind: tokRBracket, lexeme: "]", line: line)); inc i
    of '{':
      inc parenDepth
      parenKinds.add('{')
      result.add(Token(kind: tokLBrace, lexeme: "{", line: line)); inc i
    of '}':
      dec parenDepth
      if parenKinds.len > 0: discard parenKinds.pop()
      result.add(Token(kind: tokRBrace, lexeme: "}", line: line)); inc i
""")

p.edit("src/06_lexer.nim", "';' inside '(' separates statements; still an error in [] and {}",
r"""      if parenDepth > 0:
        cfail("LexerError", "Unexpected character ';'", line, file)
      if result.len > 0 and result[^1].kind notin {tokNewline, tokIndent}:
        result.add(Token(kind: tokNewline, line: line))
      inc i
""",
r"""      if parenDepth > 0:
        if parenKinds.len == 0 or parenKinds[^1] != '(':
          cfail("LexerError", "Unexpected character ';'", line, file)
        result.add(Token(kind: tokNewline, lexeme: "s;", line: line))      # soft: see resolveParenBlocks
      elif result.len > 0 and result[^1].kind notin {tokNewline, tokIndent}:
        result.add(Token(kind: tokNewline, line: line))
      inc i
""")

p.edit("src/06_lexer.nim", "run resolveParenBlocks after the last token",
r"""  if result.len > spMark:
    result[spMark].spBefore = spCur
  if result.len > 0 and result[^1].kind != tokNewline:
""",
r"""  if result.len > spMark:
    result[spMark].spBefore = spCur
  resolveParenBlocks(result)
  if result.len > 0 and result[^1].kind != tokNewline:
""")

# ---------------------------------------------------------------- 07: parser
p.edit("src/07_parser.nim", "parsePrimary: '(;' = statement-list expression",
r"""  of tokLParen:
    if p.isArrowAfterParen():
""",
r"""  of tokLParen:
    if p.cur.lexeme == "(;":
      # `( stmt; stmt; value )`: the lexer marks a '(' that holds statements with the lexeme "(;". A block expression that
      # opens no scope (blkNoScope), so the names it declares stay visible after it, as in Nim.
      discard p.advance()
      var body: seq[Stmt]
      while p.cur.kind notin {tokRParen, tokEof}:
        if p.match(tokNewline): continue
        let st = p.parseStmt()
        if st.kind == skDefer:
          cfail("ParseError", "'defer' is not allowed inside a statement-list expression", st.line, p.file)
        body.add(st)
      discard p.expect(tokRParen, "Expected ')' to close the statement list")
      result = Expr(line: ln, kind: ekBlock, blkLabel: "", blkNoScope: true, blkBody: body)
    elif p.isArrowAfterParen():
""")

# ---------------------------------------------------------------- 10: type checker
p.edit("src/10_typechecker_expr.nim", "ekBlock: no scope for a statement list, checked once",
r"""  of ekBlock:
    inc tc.blockDepth
    tc.exprBlockStack.add((tc.loopDepth, tc.blockLabels.len))
    if e.blkLabel.len > 0: tc.blockLabels.add(e.blkLabel)
    let blkSaved = tc.scope
    tc.scope = newScope(blkSaved)
""",
r"""  of ekBlock:
    # INVARIANT: a statement list `( stmts; value )` declares into the enclosing scope, so it is checked ONCE: argument expressions
    # can be visited several times (6.2) and a second visit would declare its names again.
    if e.blkNoScope and e.typ != nil: return e.typ
    inc tc.blockDepth
    tc.exprBlockStack.add((tc.loopDepth, tc.blockLabels.len))
    if e.blkLabel.len > 0: tc.blockLabels.add(e.blkLabel)
    let blkSaved = tc.scope
    if not e.blkNoScope: tc.scope = newScope(blkSaved)
""")

# ---------------------------------------------------------------- 22: manual (rule of section 13)
p.edit("src/22_pager_manual.nim", "manual 3: ';' inside ()",
r"""                 line break (`echo 1; echo 2`). Lines continue freely inside
                 (), [] and {}; ';' is an error there.
""",
r"""                 line break (`echo 1; echo 2`). Lines continue freely inside
                 (), [] and {}; ';' is an error in [] and {}. A () that
                 holds statements is a statement-list expression (5).
""")

p.edit("src/22_pager_manual.nim", "manual 5: statement-list expressions",
r"""  and only as the iterator of `for`.

## 6. PROCEDURES
""",
r"""  and only as the iterator of `for`.
  A () that holds statements (a var/let/echo/... line, ';' or several
  lines) is an expression whose value is its last expression. Unlike a
  `block` it opens no scope: the names it declares stay visible after it.
```
var a = (
  var b = 1
  var c = 2
  b + c
)
echo a, " ", b, " ", c                        # 3 1 2
var d = (var e = 5; e * 2)                    # one line: d is 10, e is 5
```

## 6. PROCEDURES
""")

# ---------------------------------------------------------------- ARCHITECTURE.md (R8)
p.edit("ARCHITECTURE.md", "revision line", "**Revision 25** (2026-11-29).", "**Revision 26** (2026-11-29).")
p.edit("ARCHITECTURE.md", "history entry",
"tests n151-n152 (n146 now checks `+`). If you were given an older revision",
"tests n151-n152 (n146 now checks `+`);\nrev 26 = statement-list expressions `( stmt; stmt; value )` (6.2, 8, 10, 17), tests n153-n158. If you were given an older revision")
p.edit("ARCHITECTURE.md", "section 8 lexer note", "`;` inside `()`/`[]`/`{}` is still a lexer error.",
"`;` inside `[]`/`{}` is still a lexer error (inside `()` it separates the statements of a statement-list expression, below).")
p.edit("ARCHITECTURE.md", "section 8 feature note",
"lambdas nested as the body of another lambda.\n",
"""lambdas nested as the body of another lambda.
* **Statement-list expressions:** `( stmt; stmt; value )` and the same over several lines (`var a = (` / `var b = 1` / `b + 2` / `)`). The value is the
  last expression and, as in Nim, the parentheses open NO scope: `b` stays visible after the declaration of `a`. Line breaks inside `(` are
  normally dropped, so `tokenize` emits them there as "soft" `tokNewline` tokens (lexeme `s<column of the next line>`, or `s;` for a `;`) and
  `resolveParenBlocks` (06) keeps them, turned into real `tokNewline`/`tokIndent`/`tokDedent` from the columns (an `if` with an indented body
  works inside), only in a `(` that holds statements, and deletes them everywhere else. A `(` holds statements when its first token is one of
  `var let const discard echo while for return break continue raise defer import type`, or when a `;` or a line break between the end of one
  expression and the start of the next stands at its top level; every other `(` (calls, tuples, parameter lists, lambdas) keeps the old token
  stream. The `(` of a statement list gets the lexeme `(;`; `parsePrimary` (07) builds an `ekBlock` with `blkNoScope = true` from `parseStmt`
  calls (`defer` is rejected). The checker (10) skips the scope push and checks it only once; the VM (14) runs it like any block expression.
  Not supported: `;` between parameters (`proc f(a: int; b: int)`), a statement list as the argument list of a call, a tab-indented one
  (columns count spaces), typing a multi-line one in the REPL (21/23 were not checked).
""")
p.edit("ARCHITECTURE.md", "section 10 invariant",
"Do not use it for anything but command-call detection.\n",
"""Do not use it for anything but command-call detection.
16. A statement-list expression (`ekBlock` with `blkNoScope`) declares into the enclosing scope and is checked once (`checkExpr` returns the stored
   type on a second visit); keep both when touching the `ekBlock` branch of `checkExpr` (10). `resolveParenBlocks` (06) must leave the tokens of
   every `(` that does not hold statements exactly as they were.
""")
p.edit("ARCHITECTURE.md", "test index", "n152 `insert` on a string (written back with `assignLVal`, 13).",
"n152 `insert` on a string (written back with `assignLVal`, 13), n153–n158 statement-list expressions (n156 is an error test).")
p.edit("ARCHITECTURE.md", "decision log row",
"while keeping the parser and external regex API unchanged |",
"while keeping the parser and external regex API unchanged |\n"
"| A `(` that holds statements is lexed with soft line-break tokens that a post-pass keeps only for that paren (marker lexeme `(;`, flag `ekBlock.blkNoScope`); no new token or expression kind | Nim's `(var b = 1; b)` shares the enclosing scope; the post-pass leaves every other bracket's token stream unchanged, and a flag avoids new enum members (R9) |")

# ---------------------------------------------------------------- tests (hand-computed)
p.new_file("tests/new/n153_paren_block.nash", "Nim's example: names declared in the parentheses stay visible",
"""var a = (
  var b = 1
  var c = 2
  b + c
)
echo a
echo b
echo c
""")
p.new_file("tests/new/n153_paren_block.expected", "expected output", "3\n1\n2\n")

p.new_file("tests/new/n154_paren_block_semicolon.nash", "one-line form with ';', echo inside, as an operand",
"""var a = (var x = 10; var y = 5; x * y)
echo a
echo x + y
let s = (echo "side"; "done")
echo s
echo (var q = 4; q) + 1
echo q
""")
p.new_file("tests/new/n154_paren_block_semicolon.expected", "expected output", "50\n15\nside\ndone\n5\n4\n")

p.new_file("tests/new/n155_paren_block_proc.nash", "inside a proc, with an indented if statement",
"""proc f(n: int): int =
  let r = (
    var t = n * 2
    if t > 10:
      t = t - 4
    t * 2
  )
  r + t
echo f(3)
echo f(8)
""")
p.new_file("tests/new/n155_paren_block_proc.expected", "expected output", "18\n36\n")

p.new_file("tests/new/n156_semicolon_in_brackets.nash", "';' stays an error inside [] and {}",
"""# expect-error: Unexpected character ';'
let xs = [1; 2]
echo xs
""")

p.new_file("tests/new/n157_parens_unchanged.nash", "multi-line calls, tuples and operators in () are not statement lists",
"""proc add3(a: int,
          b: int,
          c: int): int = a + b + c
let t = (
  1,
  2
)
echo add3(
  1,
  2,
  3
)
echo t[0] + t[1]
let v = (1 +
  2)
echo v
let w = (if v > 2: "big" else: "small")
echo w
""")
p.new_file("tests/new/n157_parens_unchanged.expected", "expected output", "6\n3\n3\nbig\n")

p.new_file("tests/new/n158_paren_block_lines.nash", "statements on several lines in one value, nested use",
"""var total = (
  var acc = 0
  for i in 1..4:
    acc += i
  acc
)
echo total
let k = ((var m = 2; m * 3) + (var n = 4; n))
echo k, " ", m, " ", n
""")
p.new_file("tests/new/n158_paren_block_lines.expected", "expected output", "10\n10 2 4\n")

p.run()
