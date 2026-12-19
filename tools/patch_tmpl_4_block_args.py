#!/usr/bin/env python3
"""
tmpl-4-block-args: roadmap 25, round T4 - trailing block arguments for templates (`foo x:` / `foo(x):` / `foo:` + body; F9, D5).
Also records the green T3 run (rev 145: 500 passed, 0 failed, 0 skipped; check_sync 49 / 384 / 390).
Base: dev-template, f0176d3 + T1 + T2a + T2b + T3 (rev 145). Run from the repository root:

    python3 tools/patch_tmpl_4_block_args.py --dry-run
    python3 tools/patch_tmpl_4_block_args.py

Files: 04 (`Expr.callBlkLo`, `Expr.callBlkHi`), 07 (`else:` of `parseStmt` parses a trailing `:` + `parseBlock` on a statement-level call /
identifier / dotted name), 10 (`TmplArg.isBlock`, `templateBlockTokens`, `tmplIndentBefore`, `tmplAtStmtStart`, block splicing in
`substituteTemplateBody`, `expandTemplate`, `expandTemplateCall`, `checkExpr`), tests n582-n587, n586b, n587b, docs (rev 146).
Expected after the build: run_tests.py 508 passed (500 + 8: n582 n583 n584 n585 n586 n586b n587 n587b), check_sync unchanged
(49 lexer words, 384 builtins typed, 390 documented rows).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-4-block-args",
          title="templates: trailing block arguments + confirm T3 green (T4)",
          requires=["tmpl-3-hygiene"])

# base commit seen by the author: f0176d3 + T1 + T2a + T2b + T3

# ---------------------------------------------------------------------------------------------------------------- 04: block span on ekCall
p.edit("src/04_types_ast.nim", "Expr.callBlkLo / callBlkHi on ekCall",
r"""      # CONTRACT(07->10): section 25, T2b. The first token of the ARGUMENTS inside that span: the token after `(` of a paren call
      # (the token before it is `(`), the first argument token of a command call (the token before it is the callee name).
      callArg: int
    of ekShell:""",
r"""      # CONTRACT(07->10): section 25, T2b. The first token of the ARGUMENTS inside that span: the token after `(` of a paren call
      # (the token before it is `(`), the first argument token of a command call (the token before it is the callee name);
      # `callArg == callHi` when a colon-only call `f:` / `r.f:` had no header arguments.
      callArg: int
      # CONTRACT(07->10): section 25, T4. Trailing block argument (`foo x:` / `foo(x):` / `foo:` + block): `srcTokens[callSrc][callBlkLo ..< callBlkHi]`
      # (starts after `:`; indented or one-line form). `callBlkHi == 0` when the call has no trailing block.
      callBlkLo: int
      callBlkHi: int
    of ekShell:""")

# ---------------------------------------------------------------------------------------------------------------- 07: trailing block in parseStmt
p.edit("src/07_parser.nim", "parseStmt trailing block on statement-level call",
r"""  else:
    let lhs = p.parseExprOrCommand()
    if p.cur.kind == tokAssign:
      let op = p.advance().lexeme
      let rhs = p.parseExprOrCommand()
      discard p.match(tokNewline)
      return Stmt(line: ln, kind: skAssign, asgnTarget: lhs, asgnOp: op, asgnVal: rhs)
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skExpr, exprStmt: lhs)""",
r"""  else:
    let stmtLo = p.pos
    var lhs = p.parseExprOrCommand()
    if p.cur.kind == tokAssign:
      let op = p.advance().lexeme
      let rhs = p.parseExprOrCommand()
      discard p.match(tokNewline)
      return Stmt(line: ln, kind: skAssign, asgnTarget: lhs, asgnOp: op, asgnVal: rhs)
    # Section 25, T4 (F9): a trailing `:` + block after a call (`foo x:`, `foo(x):`, `r.foo(x):`, `r.foo x:`) or a bare / dotted name
    # (`foo:`, `r.foo:`) at statement level. Because imports are checked after parsing (F12), the parser records the block span on `ekCall`
    # and the checker (10) rejects a non-template callee with `'...' is not a template and cannot take a ':' block`.
    if p.cur.kind == tokColon and lhs.kind in {ekCall, ekIdent, ekDot}:
      if lhs.kind in {ekIdent, ekDot}:
        let endHead = p.pos
        lhs = Expr(line: ln, kind: ekCall, callTarget: lhs, callSrc: p.srcId,
                   callLo: stmtLo, callHi: endHead, callArg: endHead)
      discard p.advance()              # ':'
      let blkLo = p.pos
      discard p.parseBlock()           # validates syntax and advances past the closing DEDENT (or the single statement's newline)
      lhs.callBlkLo = blkLo
      lhs.callBlkHi = p.pos
      return Stmt(line: ln, kind: skExpr, exprStmt: lhs)
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skExpr, exprStmt: lhs)""")

# ---------------------------------------------------------------------------------------------------------------- 10: block argument expansion
p.edit("src/10_typechecker_expr.nim", "TmplArg.isBlock field",
r"""type
  TmplArg = object
    name: string            # "" = positional
    toks: seq[Token]""",
r"""type
  TmplArg = object
    name: string            # "" = positional
    toks: seq[Token]
    isBlock: bool           # T4: trailing `:` block argument (statements; valid only for an `untyped` parameter at statement start)""")

p.edit("src/10_typechecker_expr.nim", "substituteTemplateBody + block helpers",
r"""# The body with every parameter replaced by its argument tokens (D5, D9 position rule): a name is NOT replaced after a `.` (a field or
# method) or when a `:` / `=` follows it directly inside `(` (a named argument or an object-construction field).
proc substituteTemplateBody(body: seq[Token], pasted: Table[string, seq[Token]], line: int): seq[Token] =
  var brk: seq[char]
  for i in 0 ..< body.len:
    let t = body[i]
    case t.kind
    of tokLParen: brk.add('(')
    of tokLBracket: brk.add('[')
    of tokLBrace: brk.add('{')
    of tokRParen, tokRBracket, tokRBrace:
      if brk.len > 0: brk.setLen(brk.len - 1)
    else: discard
    if t.kind == tokIdent and t.lexeme in pasted:
      let afterDot = i > 0 and body[i - 1].kind == tokDot
      let named = brk.len > 0 and brk[^1] == '(' and i + 1 < body.len and
                  (body[i + 1].kind == tokColon or (body[i + 1].kind == tokAssign and body[i + 1].lexeme == "="))
      if not afterDot and not named:
        let rep = pasted[t.lexeme]
        for k in 0 ..< rep.len:
          var r = retoken(rep[k], line)
          if k == 0: r.spBefore = t.spBefore       # `echo x` stays a command call, `f (x)` stays a call, as written by hand
          result.add(r)
        continue
    result.add(retoken(t, line))""",
r"""# Section 25, T4: the inner statement tokens of a trailing block `srcTokens[stream][lo ..< hi]` (strips the outer NEWLINE + INDENT and
# the matching DEDENT of an indented block, just like `templateBodyTokens`, and drops trailing newlines so the template body's own
# newline / dedent closes the last pasted statement cleanly).
proc templateBlockTokens(stream, lo, hi: int): seq[Token] =
  let src = srcTokens[stream]
  var a = lo
  var b = hi
  if b - a >= 2 and src[a].kind == tokNewline and src[a + 1].kind == tokIndent:
    a += 2
    while b > a and src[b - 1].kind == tokNewline: dec b
    if b > a and src[b - 1].kind == tokDedent: dec b
  while b > a and src[b - 1].kind == tokNewline: dec b
  result = newSeqOfCap[Token](max(0, b - a))
  for i in a ..< b: result.add(src[i])

# Number of open INDENTs minus DEDENTs in `body[0 ..< idx]`.
proc tmplIndentBefore(body: seq[Token], idx: int): int =
  for i in 0 ..< idx:
    if body[i].kind == tokIndent: inc result
    elif body[i].kind == tokDedent and result > 0: dec result

# True when `body[i]` stands as a whole statement of its own (after start / newline / indent / dedent or inline `:`, outside brackets,
# and followed by end / newline / dedent). Any other place (`let x = body`, `echo body`, `f(body)`, `body + 1`) is an expression position.
proc tmplAtStmtStart(body: seq[Token], i: int, inBrk: bool): bool =
  if inBrk: return false
  let okBefore = i == 0 or body[i - 1].kind in {tokNewline, tokIndent, tokDedent, tokColon}
  let okAfter = i + 1 >= body.len or body[i + 1].kind in {tokNewline, tokDedent}
  okBefore and okAfter

# The body with every parameter replaced by its argument tokens (D5, D9 position rule): a name is NOT replaced after a `.` (a field or
# method) or when a `:` / `=` follows it directly inside `(` (a named argument or an object-construction field). A block argument (T4)
# must appear as a standalone statement; in an inline slot (`if c: body`) it is wrapped in NEWLINE INDENT ... DEDENT when multi-statement.
proc substituteTemplateBody(body: seq[Token], pasted: Table[string, seq[Token]],
                            blkParams: seq[string], tmplName, file: string, line: int): seq[Token] =
  var brk: seq[char]
  for i in 0 ..< body.len:
    let t = body[i]
    case t.kind
    of tokLParen: brk.add('(')
    of tokLBracket: brk.add('[')
    of tokLBrace: brk.add('{')
    of tokRParen, tokRBracket, tokRBrace:
      if brk.len > 0: brk.setLen(brk.len - 1)
    else: discard
    if t.kind == tokIdent and t.lexeme in pasted:
      let afterDot = i > 0 and body[i - 1].kind == tokDot
      let named = brk.len > 0 and brk[^1] == '(' and i + 1 < body.len and
                  (body[i + 1].kind == tokColon or (body[i + 1].kind == tokAssign and body[i + 1].lexeme == "="))
      if not afterDot and not named:
        let rep = pasted[t.lexeme]
        if t.lexeme in blkParams:
          if not tmplAtStmtStart(body, i, brk.len > 0):
            cfail("TypeError", "template '" & tmplName & "': block argument for '" & t.lexeme &
                  "' cannot be used as an expression", line, file)
          if rep.len == 0:
            result.add(Token(kind: tokDiscard, lexeme: "discard", line: line, spBefore: t.spBefore))
            continue
          let afterColon = i > 0 and body[i - 1].kind == tokColon
          var multi = false
          for rt in rep:
            if rt.kind in {tokNewline, tokIndent, tokDedent}: multi = true; break
          if afterColon and multi:
            result.add(Token(kind: tokNewline, line: line))
            result.add(Token(kind: tokIndent, line: line))
            for k in 0 ..< rep.len: result.add(retoken(rep[k], line))
            result.add(Token(kind: tokNewline, line: line))
            result.add(Token(kind: tokDedent, line: line))
          else:
            let needSep = tmplIndentBefore(body, i) == 0 and i + 1 < body.len
            for k in 0 ..< rep.len:
              var r = retoken(rep[k], line)
              if k == 0: r.spBefore = t.spBefore
              result.add(r)
              # If the block ends with a DEDENT at the template's outermost level, ensure a newline follows before the next body token.
              if needSep and k == rep.len - 1 and r.kind == tokDedent:
                result.add(Token(kind: tokNewline, line: line))
          continue
        for k in 0 ..< rep.len:
          var r = retoken(rep[k], line)
          if k == 0: r.spBefore = t.spBefore       # `echo x` stays a command call, `f (x)` stays a call, as written by hand
          result.add(r)
        continue
    result.add(retoken(t, line))""")

p.edit("src/10_typechecker_expr.nim", "expandTemplate handles isBlock arguments",
r"""  var got = newSeq[seq[Token]](np)
  var has = newSeq[bool](np)
  var pos = 0
  for a in args:
    var idx = -1
    if a.name.len == 0:
      if pos >= np:
        cfail("TypeError", "template " & tc.tmplSigStr(t) & " takes " & $np & " argument(s), the call has more", ln, tc.curFile)
      idx = pos
      inc pos
    else:
      for i in 0 ..< np:
        if t.procParams[i].name == a.name: idx = i
      if idx < 0:
        cfail("TypeError", "template " & tc.tmplSigStr(t) & " has no parameter named '" & a.name & "'", ln, tc.curFile)
    if has[idx]:
      cfail("TypeError", "template '" & name & "': argument '" & t.procParams[idx].name & "' is given twice", ln, tc.curFile)
    got[idx] = a.toks
    has[idx] = true
  for i in 0 ..< np:
    if not has[i]:
      let p = t.procParams[i]
      if p.defaultSrc.len > 0: got[i] = tc.tmplDefaultTokens(p, ln)
      else: cfail("TypeError", "template " & tc.tmplSigStr(t) & ": missing argument '" & p.name & "'", ln, tc.curFile)
  var pasted = initTable[string, seq[Token]]()
  for i in 0 ..< np:
    let p = t.procParams[i]
    if tmplTypeName(p) != "untyped": tc.checkTemplateArg(t, p, got[i], ln)
    var tk = got[i]
    if tmplNeedsParens(tk):
      var w: seq[Token]
      w.add(Token(kind: tokLParen, lexeme: "(", line: ln))
      for x in tk: w.add(x)
      w.add(Token(kind: tokRParen, lexeme: ")", line: ln))
      tk = w
    pasted[p.name] = tk
  if tc.tmplDepth >= MaxTemplateDepth:
    cfail("TypeError", "template expansion too deep (recursive template '" & name & "'?)", ln, tc.curFile)
  inc tc.tmplDepth
  try:
    let stmts = parseStmtsTokens(substituteTemplateBody(hygienicTemplateBody(t), pasted, ln), tc.curFile, ln)""",
r"""  var got = newSeq[seq[Token]](np)
  var gotBlk = newSeq[bool](np)
  var has = newSeq[bool](np)
  var pos = 0
  for a in args:
    var idx = -1
    if a.isBlock:
      # T4: as in Nim, a trailing `:` block binds to the LAST parameter when earlier ones have defaults (`timed("x"): ...` or `timed: ...`),
      # unless every parameter before `np - 1` is already filled, in which case `pos` is `np - 1` anyway.
      if np == 0 or has[np - 1]:
        cfail("TypeError", "template " & tc.tmplSigStr(t) & " takes " & $np & " argument(s), the call has more", ln, tc.curFile)
      idx = (if pos < np - 1: np - 1 else: pos)
      pos = idx + 1
    elif a.name.len == 0:
      if pos >= np:
        cfail("TypeError", "template " & tc.tmplSigStr(t) & " takes " & $np & " argument(s), the call has more", ln, tc.curFile)
      idx = pos
      inc pos
    else:
      for i in 0 ..< np:
        if t.procParams[i].name == a.name: idx = i
      if idx < 0:
        cfail("TypeError", "template " & tc.tmplSigStr(t) & " has no parameter named '" & a.name & "'", ln, tc.curFile)
    if has[idx]:
      cfail("TypeError", "template '" & name & "': argument '" & t.procParams[idx].name & "' is given twice", ln, tc.curFile)
    got[idx] = a.toks
    gotBlk[idx] = a.isBlock
    has[idx] = true
  for i in 0 ..< np:
    if not has[i]:
      let p = t.procParams[i]
      if p.defaultSrc.len > 0: got[i] = tc.tmplDefaultTokens(p, ln)
      else: cfail("TypeError", "template " & tc.tmplSigStr(t) & ": missing argument '" & p.name & "'", ln, tc.curFile)
  var pasted = initTable[string, seq[Token]]()
  var blkParams: seq[string]
  for i in 0 ..< np:
    let p = t.procParams[i]
    if gotBlk[i]:
      if tmplTypeName(p) != "untyped":
        cfail("TypeError", "template '" & name & "': parameter '" & p.name & "' has type '" & tmplTypeName(p) &
              "' and cannot receive a ':' block (use 'untyped')", ln, tc.curFile)
      blkParams.add(p.name)
      pasted[p.name] = got[i]
      continue
    if tmplTypeName(p) != "untyped": tc.checkTemplateArg(t, p, got[i], ln)
    var tk = got[i]
    if tmplNeedsParens(tk):
      var w: seq[Token]
      w.add(Token(kind: tokLParen, lexeme: "(", line: ln))
      for x in tk: w.add(x)
      w.add(Token(kind: tokRParen, lexeme: ")", line: ln))
      tk = w
    pasted[p.name] = tk
  if tc.tmplDepth >= MaxTemplateDepth:
    cfail("TypeError", "template expansion too deep (recursive template '" & name & "'?)", ln, tc.curFile)
  inc tc.tmplDepth
  try:
    let stmts = parseStmtsTokens(substituteTemplateBody(hygienicTemplateBody(t), pasted, blkParams, name, tc.curFile, ln), tc.curFile, ln)""")

p.edit("src/10_typechecker_expr.nim", "expandTemplateCall + checkExpr handle callBlkHi",
r"""# The arguments of a call node come from its recorded tokens (D3): paren call `f(a, b)` / `r.f(a)`, or command call `f a, b`.
proc expandTemplateCall(tc: TypeChecker, e: Expr, name: string, ufcs: bool) =
  if e.callHi <= 0 or e.callSrc <= 0 or e.callSrc >= srcTokens.len or e.callArg <= e.callLo or e.callArg >= e.callHi:
    cfail("TypeError", "cannot expand template '" & name & "' here: the tokens of this call were not recorded", e.line, tc.curFile)
  let sl = srcSlice(e.callSrc, e.callLo, e.callHi)
  let argLo = e.callArg - e.callLo
  let isParen = sl[argLo - 1].kind == tokLParen          # the first argument token follows `(`; a command call follows the name
  var argHi = sl.len
  if isParen:
    if sl[sl.len - 1].kind != tokRParen:
      cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
    argHi = sl.len - 1
  let nameIdx = (if isParen: argLo - 2 else: argLo - 1)
  if nameIdx < 0 or sl[nameIdx].kind != tokIdent:
    cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
  var args = splitTemplateArgs(sl, argLo, argHi, isParen, e.line, tc.curFile)
  if ufcs:
    if nameIdx < 2 or sl[nameIdx - 1].kind != tokDot:
      cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
    args.insert(TmplArg(toks: sl[0 ..< nameIdx - 1]), 0)
  tc.expandTemplate(e, name, args)""",
r"""# The arguments of a call node come from its recorded tokens (D3): paren call `f(a, b)` / `r.f(a)`, command call `f a, b`, or colon-only
# `f:` / `r.f:` (`callArg == callHi`), plus an optional trailing block `callBlkLo ..< callBlkHi` (T4).
proc expandTemplateCall(tc: TypeChecker, e: Expr, name: string, ufcs: bool) =
  let colonOnly = e.callBlkHi > 0 and e.callArg == e.callHi
  if e.callHi <= 0 or e.callSrc <= 0 or e.callSrc >= srcTokens.len or e.callArg <= e.callLo or
     (not colonOnly and e.callArg >= e.callHi):
    cfail("TypeError", "cannot expand template '" & name & "' here: the tokens of this call were not recorded", e.line, tc.curFile)
  let sl = srcSlice(e.callSrc, e.callLo, e.callHi)
  let argLo = e.callArg - e.callLo
  let isParen = not colonOnly and sl[argLo - 1].kind == tokLParen   # the first argument token follows `(`; a command call follows the name
  var argHi = sl.len
  if isParen:
    if sl[sl.len - 1].kind != tokRParen:
      cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
    argHi = sl.len - 1
  let nameIdx = (if isParen: argLo - 2 else: argLo - 1)
  if nameIdx < 0 or sl[nameIdx].kind != tokIdent:
    cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
  var args = (if colonOnly: newSeq[TmplArg]() else: splitTemplateArgs(sl, argLo, argHi, isParen, e.line, tc.curFile))
  if ufcs:
    if nameIdx < 2 or sl[nameIdx - 1].kind != tokDot:
      cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
    args.insert(TmplArg(toks: sl[0 ..< nameIdx - 1]), 0)
  if e.callBlkHi > 0:
    args.add(TmplArg(toks: templateBlockTokens(e.callSrc, e.callBlkLo, e.callBlkHi), isBlock: true))
  tc.expandTemplate(e, name, args)""")

p.edit("src/10_typechecker_expr.nim", "reject trailing block on non-template callee",
r"""  of ekCall:
    if tc.templates.len > 0:
      # section 25, D6: a template is decided at the head, before any argument is touched (an `untyped` argument may name something
      # that does not exist yet); the call node becomes its expansion
      let (tmplName, tmplUfcs) = tc.templateCallee(e)
      if tmplName.len > 0:
        tc.expandTemplateCall(e, tmplName, tmplUfcs)
        return e.typ""",
r"""  of ekCall:
    if tc.templates.len > 0:
      # section 25, D6: a template is decided at the head, before any argument is touched (an `untyped` argument may name something
      # that does not exist yet); the call node becomes its expansion
      let (tmplName, tmplUfcs) = tc.templateCallee(e)
      if tmplName.len > 0:
        tc.expandTemplateCall(e, tmplName, tmplUfcs)
        return e.typ
    if e.callBlkHi > 0:
      cfail("ParseError", "'" & exprToSrc(e.callTarget) & "' is not a template and cannot take a ':' block", e.line, tc.curFile)""")

# ---------------------------------------------------------------------------------------------------------------- tests (n582 - n587b)
p.new_file("tests/new/n582_template_block_twice.nash", "T4: simple trailing block (indented and inline)", r"""# Section 25, T4: `twice:` with an indented body and a single-line body (`twice: echo ...`), plus paren `twice():`.
template twice(body: untyped) =
  body
  body

var log: seq[string] = @[]
twice:
  log.add("a")
  log.add("b")
twice: log.add("c")
twice():
  log.add("d")
echo log.join(",")
""")
p.new_file("tests/new/n582_template_block_twice.expected", "expected output", r"""a,b,a,b,c,c,d,d
""")

p.new_file("tests/new/n583_template_block_for_return.nash", "T4: block argument with for, break, and early return inside a proc", r"""# Section 25, T4: a block argument sits directly in the enclosing proc (`blkNoScope`), so `return` returns from the proc and `break`
# inside a `for` of the block leaves that `for`. Hygiene keeps the template's own `steps` invisible to the block.
template runChecked(limit: int, body: untyped) =
  var steps = 0
  while steps < 2:
    steps += 1
    body
    if steps >= limit:
      break

proc findFirstOver(xs: seq[int], thresh: int): int =
  var steps = 999
  runChecked 2:
    for x in xs:
      if x == -1:
        break
      if x > thresh:
        return x + steps
  return -1 + steps

echo findFirstOver(@[1, 2, 10, 3], 5)
echo findFirstOver(@[1, -1, 10], 5)
""")
p.new_file("tests/new/n583_template_block_for_return.expected", "expected output", r"""1009
998
""")

p.new_file("tests/new/n584_template_block_nested.nash", "T4: nested trailing-block template calls and UFCS block call", r"""# Section 25, T4: a trailing-block template call nested inside another trailing-block template call (each has its own hygiene local
# `tag` without clashing), plus UFCS `r.withTag:` and `r.withTag("k"):`.
template withTag(name: string, body: untyped) =
  let tag = name
  echo "<" & tag & ">"
  body
  echo "</" & tag & ">"

let tag = "root"
withTag "outer":
  withTag("inner"):
    echo "in:" & tag
  "ufcs".withTag:
    echo "u"
echo tag
""")
p.new_file("tests/new/n584_template_block_nested.expected", "expected output", r"""<outer>
<inner>
in:root
</inner>
<ufcs>
u
</ufcs>
</outer>
root
""")

p.new_file("tests/new/n585_template_block_withlock.nash", "T4: resource / try-finally template + default arg before block", r"""# Section 25, T4: `withRes` wraps `body` in `try` / `finally` so cleanup runs on normal exit and when an exception is raised.
# Also checks a default parameter before the trailing block (`logged:` uses the default `prefix = "run"`).
var events: seq[string] = @[]

template withRes(label: string, body: untyped) =
  let r = label
  events.add("open:" & r)
  try:
    body
  finally:
    events.add("close:" & r)

template logged(prefix: string = "run", body: untyped) =
  events.add("begin:" & prefix)
  body
  events.add("end:" & prefix)

withRes "db":
  logged:
    events.add("work1")

try:
  withRes("net"):
    events.add("work2")
    raise newException(ValueError, "boom")
except ValueError as e:
  events.add("caught:" & e.msg)

echo events.join(" ")
""")
p.new_file("tests/new/n585_template_block_withlock.expected", "expected output", r"""open:db begin:run work1 end:run close:db open:net work2 close:net caught:boom
""")

p.new_file("tests/new/n586_err_block_non_template.nash", "T4: trailing block on a non-template proc is a ParseError", r"""# expect-error: 'plainProc' is not a template and cannot take a ':' block
proc plainProc(x: int) =
  echo x

plainProc 1:
  echo 2
""")

p.new_file("tests/new/n586b_err_block_in_expr.nash", "T4: block argument used in expression position of template body", r"""# expect-error: block argument for 'body' cannot be used as an expression
template badWrap(body: untyped): int =
  1 + body

badWrap:
  echo "hi"
""")

p.new_file("tests/new/n587_template_block_after_cmdcall.nash", "T4: interaction with command calls before, inside, and after", r"""# Section 25, T4: command calls right before a block call, inside the block, and right after the dedent stay separate statements;
# also checks `if cond: body` (inline colon in template body receiving a multi-line block).
var outp: seq[string] = @[]

proc push(s: string) =
  outp.add(s)

template whenTrue(flag: bool, body: untyped) =
  if flag: body

push "before"
whenTrue true:
  push "in1"
  push "in2"
push "middle"
whenTrue false:
  push "never"
push "after"
echo outp.join("|")
""")
p.new_file("tests/new/n587_template_block_after_cmdcall.expected", "expected output", r"""before|in1|in2|middle|after
""")

p.new_file("tests/new/n587b_err_block_typed_param.nash", "T4: trailing block passed to a non-untyped parameter", r"""# expect-error: parameter 'body' has type 'int' and cannot receive a ':' block (use 'untyped')
template wrongParam(body: int) =
  echo body

wrongParam:
  echo 1
""")

# ---------------------------------------------------------------------------------------------------------------- docs (rev 146)
p.edit("ARCHITECTURE.md", "revision number 145 -> 146",
r"""**Revision 145** (2026-12-19).""",
r"""**Revision 146** (2026-12-19).""")

p.edit("docs/STATUS.md", "latest verified state: T3 green at 500 passed",
r"""T2b `tmpl-2b-expand` (rev 143, confirmed rev 144), latest verified state: `run_tests.py` 491 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).""",
r"""T3 `tmpl-3-hygiene` (rev 145, confirmed rev 146), latest verified state: `run_tests.py` 500 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).

T2b `tmpl-2b-expand` (rev 143, confirmed rev 144), earlier verified state: `run_tests.py` 491 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).""")

p.edit("docs/STATUS.md", "work board: T3 confirmed green + T4 delivered",
r"""T4: 07, 10;""",
r"""T4: 04, 07, 10;""")

p.edit("docs/STATUS.md", "work board state column: T3 green + T4 delivered",
r"""T3 `tmpl-3-hygiene` delivered (rev 145, not yet run); state per round: 25.7""",
r"""T3 `tmpl-3-hygiene` done (rev 145, confirmed green at rev 146: 500 tests); T4 `tmpl-4-block-args` delivered (rev 146, not yet run); state per round: 25.7""")

p.edit("docs/HISTORY.md", "rev 146 entry",
r"""Tests n574-n581, n579b and the REPL transcript n581b (expected: 491 + 9 = 500 passed in `run_tests.py`; one more REPL test); bench `tools/gen_template_hygiene_bench.py`.""",
r"""Tests n574-n581, n579b and the REPL transcript n581b (expected: 491 + 9 = 500 passed in `run_tests.py`; one more REPL test); bench `tools/gen_template_hygiene_bench.py`.
* **Rev 146** (2026-12-19), `tmpl-4-block-args` (roadmap 25, round T4; base `f0176d3` + T1..T3; NOT yet run by the maintainer) + confirmation of T3 (`tmpl-3-hygiene`, rev 145: 500 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 49 lexer words, 384 builtins typed, 390 documented rows): trailing `:` block arguments for templates (F9, D5). At statement level (`else:` of `parseStmt`, 07), a call or bare / dotted name (`foo x:`, `foo(x):`, `foo:`, `r.foo:`, `r.foo(x):`, `r.foo x:`; no `do:`) followed by `:` parses the block via `parseBlock()` (both indented and one-line forms) and stores its token span `callBlkLo ..< callBlkHi` on `Expr` (`ekCall`, 04). Because imports are resolved at check time (F12), the parser records the span for any callee and `checkExpr` (10) raises `ParseError: '...' is not a template and cannot take a ':' block` when the callee is not a template. In `expandTemplate` (10), the trailing block (`TmplArg.isBlock`, inner tokens extracted by `templateBlockTokens`) binds to the next parameter or, when earlier parameters have defaults, to the last parameter (`timed:` with `prefix = "run"`), and requires `untyped`. `substituteTemplateBody` splices a block parameter only where it stands as a whole statement (`tmplAtStmtStart`; expression position is a TypeError `block argument for '...' cannot be used as an expression`), wrapping multi-statement blocks in `tokNewline` + `tokIndent` .. `tokDedent` when the template wrote `if c: body` on one line, and turning an empty block into `discard`. Hygiene (T3) runs on the template body before substitution, so body locals and block statements cannot capture each other. Tests n582-n587, n586b, n587b (expected: 500 + 8 = 508 passed).""")

p.edit("docs/roadmaps/25-templates.md", "F9 status updated",
r"""| F9 | Nash has no trailing-block call form (`foo x:` + indented body): section 8 says so ("there is no trailing-block form"). T4 adds it in the parser | DOC | T4 |""",
r"""| F9 | Nash has no trailing-block call form (`foo x:` + indented body): section 8 says so ("there is no trailing-block form"). T4 adds it in the parser | DOC; done in T4 (rev 146): statement-level `:` + `parseBlock()` recorded in `callBlkLo`/`callBlkHi` | T4 |""")

p.edit("docs/roadmaps/25-templates.md", "25.7 rows T3 and T4",
r"""| T3 | `tmpl-3-hygiene` | delivered (rev 145, base `f0176d3` + T1 + T2a + T2b), NOT yet run; expected 500 tests | n574-n581, n579b; REPL n581b | 10 (hygiene), 19 + 21 (hidden names); bench `tools/gen_template_hygiene_bench.py`; hand-off: 25.9 |
| T4 | `tmpl-4-block-args` | not started | n582-n587 | |""",
r"""| T3 | `tmpl-3-hygiene` | done, green (rev 145, confirmed rev 146; base `f0176d3` + T1 + T2a + T2b): 500 passed, 0 failed, 0 skipped; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows) | n574-n581, n579b; REPL n581b | 10 (hygiene), 19 + 21 (hidden names); bench `tools/gen_template_hygiene_bench.py`; hand-off: 25.9 |
| T4 | `tmpl-4-block-args` | delivered (rev 146, base `f0176d3` + T1..T3), NOT yet run; expected 508 tests | n582-n587, n586b, n587b | 04 (`callBlkLo`/`callBlkHi`), 07 (`parseStmt` trailing `:`), 10 (block arg expansion); hand-off: 25.9 |""")

p.edit("docs/roadmaps/25-templates.md", "25.9 T3 confirmed + T4 note",
r"""* **T3 (rev 145, NOT yet run).**""",
r"""* **T3 (rev 145, confirmed green at rev 146: 500 passed, 0 failed, 0 skipped; check_sync 49 / 384 / 390).**""")

p.edit("docs/roadmaps/25-templates.md", "25.9 append T4 hand-off note",
r"""(6) For T4 (block arguments): a block argument is pasted as tokens like any argument, after the renaming, so the block cannot capture the body's locals; the scan must keep working on a body whose last parameter is used as a statement (`body` on a line of its own).""",
r"""(6) For T4 (block arguments): a block argument is pasted as tokens like any argument, after the renaming, so the block cannot capture the body's locals; the scan must keep working on a body whose last parameter is used as a statement (`body` on a line of its own).
* **T4 (rev 146, NOT yet run).** (1) Syntax & AST: `else:` of `parseStmt` (07) checks `p.cur.kind == tokColon` after `parseExprOrCommand()` when `lhs` is `ekCall`, `ekIdent` or `ekDot`. A bare `foo:` or `r.foo:` is wrapped into an `ekCall` with `callArg == callHi` (colon-only); then `:` is consumed and `parseBlock()` validates and skips the block (both indented and one-line `twice: echo 1` forms), storing `callBlkLo ..< callBlkHi` on `ekCall` (04: two `int` fields, R9 respected). Statement-level only: trailing blocks inside expressions (`let x = foo:` or `1 + foo:`) are not parsed (no `do:` either, 25.4); use a normal paren argument `(stmt; expr)` for expression templates. (2) Non-template rejection: because imports are checked after parsing (F12), `07` records the span for any callee and `checkExpr` (`of ekCall:`, 10) raises `ParseError: '<callee>' is not a template and cannot take a ':' block` when `callBlkHi > 0` reaches non-template resolution (also when a local variable shadows a template name). (3) Substitution: `templateBlockTokens` strips the outer `tokNewline` + `tokIndent` .. `tokDedent` of the block; `TmplArg.isBlock` binds to `pos` or, if `pos < np - 1`, to `np - 1` so earlier parameters can take their defaults (`logged:` in n585), and requires `untyped`. `substituteTemplateBody` requires `tmplAtStmtStart` (rejects expression positions like `1 + body` or `f(body)` with a TypeError), turns an empty block into `discard`, and wraps multi-statement blocks in `tokNewline` + `tokIndent` .. `tokDedent` when the template wrote an inline colon (`if flag: body`, n587). (4) Risks to check first if a test fails: `defer:` inside a block argument vs statements after `body` in the template; REPL multi-line input for `tmpl:` (`opensBlock` in 21 — check in T6 whether a line ending with `:` already opens the block editor). (5) For T5 (declaration templates, overloads, modules): `checkStmtInner` (11) sees a top-level template call as `skExpr(ekCall)` (now also with `callBlkHi > 0`), which currently expands into `ekBlock{blkNoScope}`; if a template expands to `proc` / `type` / export `*` at the top level, `skExpr` at top level in 11 may need statement-level expansion into `skGroup` before `checkExpr` makes a local proc out of it; and when T5 adds template/proc overloading, remember `e.callBlkHi > 0` when picking candidates (`isBlock` only matches an `untyped` last parameter).""")

p.run()
