#!/usr/bin/env python3
"""
tmpl-2b-expand: roadmap 25, round T2b - template expansion (call sites, argument tokens, substitution, re-parse, check).
Base: dev-template, f0176d3 + T1 + T2a (+ docs-tmpl-2a-green, rev 142). Run from the repository root:

    python3 tools/patch_tmpl_2b_expand.py --dry-run
    python3 tools/patch_tmpl_2b_expand.py
    python3 tools/gen_template_bench.py          # writes tests/bench/template_calls.nash and template_calls_hand.nash

Files: 04 (Expr.callArg), 07 (callArg, parseExprTokens, parseStmtsTokens), 08 (TypeChecker.tmplDepth), 10 (the expansion), tests n564-n573,
tools/gen_template_bench.py, docs (rev 143). Expected after the build: 491 tests passed (481 + 10), check_sync unchanged.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-2b-expand",
          title="templates: expansion at the call site (T2b)",
          requires=["docs-tmpl-2a-green"])

# base commit seen by the author: f0176d3 + T1 + T2a
p.edit('src/04_types_ast.nim', 'Expr.callArg',
r"""      callLo: int
      callHi: int
    of ekShell:
""",
r"""      callLo: int
      callHi: int
      # CONTRACT(07->10): section 25, T2b. The first token of the ARGUMENTS inside that span: the token after `(` of a paren call
      # (the token before it is `(`), the first argument token of a command call (the token before it is the callee name).
      callArg: int
    of ekShell:
""")
p.edit('src/07_parser.nim', 'paren call: callArg (1/2)',
r"""      let cln = p.advance().line
      var args: seq[Expr]
      var named: seq[tuple[name: string, val: Expr]]
      if not p.match(tokRParen):
""",
r"""      let cln = p.advance().line
      let argLo = p.pos                  # first token after `(` (callArg)
      var args: seq[Expr]
      var named: seq[tuple[name: string, val: Expr]]
      if not p.match(tokRParen):
""")
p.edit('src/07_parser.nim', 'paren call: callArg (2/2)',
r"""      result = Expr(line: cln, kind: ekCall, callTarget: result, callArgs: args, callNamed: named,
                    callSrc: p.srcId, callLo: primStart, callHi: p.pos)
""",
r"""      result = Expr(line: cln, kind: ekCall, callTarget: result, callArgs: args, callNamed: named,
                    callSrc: p.srcId, callLo: primStart, callHi: p.pos, callArg: argLo)
""")
p.edit('src/07_parser.nim', 'command call: callArg (1/2)',
r"""proc parseCommandArgs(p: var Parser, target: Expr, ln: int, lo: int): Expr =      # `lo`: the first token of the whole call
  var args: seq[Expr]
""",
r"""proc parseCommandArgs(p: var Parser, target: Expr, ln: int, lo: int): Expr =      # `lo`: the first token of the whole call
  let argLo = p.pos                    # the first argument token (callArg)
  var args: seq[Expr]
""")
p.edit('src/07_parser.nim', 'command call: callArg (2/2)',
r"""  result = Expr(line: ln, kind: ekCall, callTarget: target, callArgs: args, callNamed: named,
                callSrc: p.srcId, callLo: lo, callHi: p.pos)
""",
r"""  result = Expr(line: ln, kind: ekCall, callTarget: target, callArgs: args, callNamed: named,
                callSrc: p.srcId, callLo: lo, callHi: p.pos, callArg: argLo)
""")
p.edit('src/07_parser.nim', 'parseExprTokens / parseStmtsTokens',
r"""  srcTokens[p.srcId] = move(p.toks)
  result = applyDefers(result)
""",
r"""  srcTokens[p.srcId] = move(p.toks)
  result = applyDefers(result)

# CONTRACT(07->10): section 25, T2b (template expansion, 10). Both procs parse a token list that the checker built (the argument of a
# template call, or the body of a template with the arguments pasted in). The tokens become a stream of `srcTokens` of their own, so
# a call inside keeps a valid span and a nested template call can be expanded. Every error points at `line`, the line of the call.
proc parseExprTokens(toks: seq[Token], file: string, line: int): Expr =
  var ts = toks
  ts.add(Token(kind: tokEof, line: line))
  var p = Parser(toks: ts, pos: 0, file: file, srcId: reserveSrc())
  result = p.parseExpr()
  let stray = p.cur.kind != tokEof
  let strayLex = p.cur.lexeme
  srcTokens[p.srcId] = move(p.toks)
  if stray: cfail("ParseError", "Unexpected token '" & strayLex & "' in a template argument", line, file)

proc parseStmtsTokens(toks: seq[Token], file: string, line: int): seq[Stmt] =
  var ts = toks
  ts.add(Token(kind: tokEof, line: line))
  var p = Parser(toks: ts, pos: 0, file: file, srcId: reserveSrc())
  while p.cur.kind != tokEof:
    if p.match(tokNewline): continue
    result.add(p.parseStmt())
  srcTokens[p.srcId] = move(p.toks)
  result = applyDefers(result)
""")
p.edit('src/08_typechecker_core.nim', 'TypeChecker.tmplDepth',
r"""    templates: Table[string, seq[Stmt]]      # `template f(...)` declarations by name (section 25, D6 / D8); global like genericProcs; T2a keeps one per name
""",
r"""    templates: Table[string, seq[Stmt]]      # `template f(...)` declarations by name (section 25, D6 / D8); global like genericProcs; T2a keeps one per name
    tmplDepth: int                           # section 25, D11: template expansions in progress (transient, 0 between statements: NOT in TcSnapshot)
""")
p.edit('src/10_typechecker_expr.nim', 'expansion block before checkExpr',
r"""proc checkExpr(tc: TypeChecker, e: Expr): NType =
  if e.lowered: return e.typ
  case e.kind
""",
r"""# ==============================================================================
# Section 25, round T2b: template expansion (D2-D7, D11). A template is source, not code: a call of one is replaced IN PLACE by its
# expansion = the tokens of the template body with the tokens of the arguments pasted in (D3, D5), parsed again (07) and checked like
# hand-written code. The VM never sees a template. No hygiene yet (T3): the names a body declares leak into the caller's scope.
# ==============================================================================
type
  TmplArg = object
    name: string            # "" = positional
    toks: seq[Token]

const MaxTemplateDepth = 100

# A copy of `t` that carries `line` (D11: every token of an expansion has the line of the CALL, so every error points there).
proc retoken(t: Token, line: int): Token =
  when t is ref:
    result = Token()
    result[] = t[]
  else:
    result = t
  result.line = line

# The name of a template parameter's type when it is a plain name (`untyped`, `typed`, `int`, ...); "" for a composite type.
proc tmplTypeName(p: ParamDecl): string =
  if p.typ.isNil: result = "untyped"
  elif p.typ.kind == tnNamed: result = p.typ.tnName
  else: result = ""

proc tmplSigStr(tc: TypeChecker, t: Stmt): string =
  var parts: seq[string]
  for p in t.procParams:
    var tn = tmplTypeName(p)
    if tn.len == 0: tn = $tc.resolveType(p.typ)
    var s = p.name & ": " & tn
    if p.defaultSrc.len > 0: s &= " = " & p.defaultSrc
    parts.add(s)
  result = t.procName & "(" & parts.join(", ") & ")"

# The tokens `srcTokens[stream][lo ..< hi]` (a small copy: the stream itself is never copied).
proc srcSlice(stream, lo, hi: int): seq[Token] =
  result = newSeqOfCap[Token](hi - lo)
  for i in lo ..< hi: result.add(srcTokens[stream][i])

# The arguments in `toks[lo ..< hi]`, cut at the top-level commas (D3). `name = value` is a named argument, and so is `name: value`
# in a parenthesised call. A trailing comma leaves no empty argument.
proc splitTemplateArgs(toks: seq[Token], lo, hi: int, colonNamed: bool, line: int, file: string): seq[TmplArg] =
  var depth = 0
  var start = lo
  var segs: seq[(int, int)]
  for i in lo ..< hi:
    case toks[i].kind
    of tokLParen, tokLBracket, tokLBrace: inc depth
    of tokRParen, tokRBracket, tokRBrace: dec depth
    of tokComma:
      if depth == 0:
        segs.add((start, i))
        start = i + 1
    else: discard
  if start < hi: segs.add((start, hi))
  for sg in segs:
    let (a, b) = sg
    if b <= a: cfail("ParseError", "empty argument in a template call", line, file)
    var arg = TmplArg(toks: toks[a ..< b])
    if b - a >= 3 and toks[a].kind == tokIdent and
       ((colonNamed and toks[a + 1].kind == tokColon) or (toks[a + 1].kind == tokAssign and toks[a + 1].lexeme == "=")):
      arg = TmplArg(name: toks[a].lexeme, toks: toks[a + 2 ..< b])
    result.add(arg)

# D5: an argument of more than one token is wrapped in `( ... )` when it is pasted, unless it is a plain postfix chain (names, literals,
# dots, calls, indexing) that cannot change the meaning of the body around it; a lambda is never wrapped.
proc tmplNeedsParens(toks: seq[Token]): bool =
  if toks.len <= 1: return false
  var depth = 0
  for t in toks:
    case t.kind
    of tokLParen, tokLBracket, tokLBrace: inc depth
    of tokRParen, tokRBracket, tokRBrace: dec depth
    of tokArrow:
      if depth == 0: return false
    of tokIdent, tokDot, tokInt, tokFloat, tokStr, tokBool, tokNil, tokFmtStr: discard
    else:
      if depth == 0: result = true

# The tokens of the body of template `t` (25.9, T2a note 1): a block body loses its leading NEWLINE INDENT and its closing DEDENT.
proc templateBodyTokens(t: Stmt): seq[Token] =
  let src = templateSources[t.procTemplateId]
  var lo = 0
  var hi = src.len
  if hi >= 2 and src[0].kind == tokNewline and src[1].kind == tokIndent:
    lo = 2
    while hi > lo and src[hi - 1].kind == tokNewline: dec hi
    if hi > lo and src[hi - 1].kind == tokDedent: dec hi
  for i in lo ..< hi: result.add(src[i])

# The body with every parameter replaced by its argument tokens (D5, D9 position rule): a name is NOT replaced after a `.` (a field or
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
    result.add(retoken(t, line))

# The tokens of the default value of parameter `p` (`defaultSrc` is the text the parser took with `exprToSrc`).
proc tmplDefaultTokens(tc: TypeChecker, p: ParamDecl, line: int): seq[Token] =
  var dt = tokenize(p.defaultSrc, tc.curFile, line)
  while dt.len > 0 and dt[^1].kind in {tokEof, tokNewline}: dt.setLen(dt.len - 1)
  result = dt

# D5: an argument for a `typed` or ordinary-type parameter is checked on its own (a copy of its tokens, parsed and checked in the
# caller's scope) against the type; an error names the parameter. The pasted copy is checked again as part of the expansion.
proc checkTemplateArg(tc: TypeChecker, t: Stmt, p: ParamDecl, toks: seq[Token], line: int) =
  let ax = parseExprTokens(toks, tc.curFile, line)
  let at = tc.checkExpr(ax)
  if tmplTypeName(p) != "typed":
    let want = tc.resolveType(p.typ)
    if not tc.coerceTo(ax, at, want):
      cfail("TypeError", "template '" & t.procName & "': argument '" & p.name & "' expects " & $want & ", got " & $at,
            line, tc.curFile)

# Expands the call (or bare identifier) `e` of template `name` in place, then checks the result (D2, D4-D7, D11).
proc expandTemplate(tc: TypeChecker, e: Expr, name: string, args: seq[TmplArg]) =
  let t = tc.templates[name][0]
  let ln = e.line
  let np = t.procParams.len
  var got = newSeq[seq[Token]](np)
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
    let stmts = parseStmtsTokens(substituteTemplateBody(templateBodyTokens(t), pasted, ln), tc.curFile, ln)
    if stmts.len == 1 and stmts[0].kind == skExpr:
      e[] = stmts[0].exprStmt[]
    else:
      e[] = Expr(line: ln, kind: ekBlock, blkLabel: "", blkBody: stmts, blkNoScope: true)[]
    discard tc.checkExpr(e)
    # D4: a result type other than `untyped` / `typed` / void (or omitted) is checked against the expansion
    var retName = "void"
    if not t.procRet.isNil:
      retName = (if t.procRet.kind == tnNamed: t.procRet.tnName else: "")
    if retName notin ["void", "untyped", "typed"]:
      let want = tc.resolveType(t.procRet)
      let gt = e.typ
      if gt.isNil or not (sameType(gt, want) or tc.coerceTo(e, gt, want)):
        cfail("TypeError", "template '" & name & "' must give " & $want & ", but its expansion has type " & $gt, ln, tc.curFile)
    e.lowered = true
  except NashCompileError as err:
    if "(in template '" notin err.msg: err.msg &= " (in template '" & name & "')"
    raise
  finally:
    dec tc.tmplDepth

# D6: is the callee of the call `e` a template? Returns (template name, has a receiver). A local variable or parameter of that name wins
# (as for modules); otherwise a template hides a proc of the same name. `m.f(...)` with `m` a module alias is a qualified call (no
# receiver); any other `x.f(...)` is a UFCS call whose receiver is the first argument.
proc templateCallee(tc: TypeChecker, e: Expr): (string, bool) =
  let ct = e.callTarget
  if ct.kind == ekIdent:
    if ct.identName in tc.templates:
      let (ok, info) = tc.scope.lookupSym(ct.identName)
      if not (ok and not info.isGlobal): return (ct.identName, false)
  elif ct.kind == ekDot and ct.dotField in tc.templates:
    if ct.dotTarget.kind == ekIdent and tc.lookupModuleAlias(ct.dotTarget.identName).len > 0:
      return (ct.dotField, false)
    return (ct.dotField, true)
  result = ("", false)

# The arguments of a call node come from its recorded tokens (D3): paren call `f(a, b)` / `r.f(a)`, or command call `f a, b`.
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
  tc.expandTemplate(e, name, args)

proc checkExpr(tc: TypeChecker, e: Expr): NType =
  if e.lowered: return e.typ
  case e.kind
""")
p.edit('src/10_typechecker_expr.nim', 'ekIdent hook',
r"""    let (ok, info) = tc.scope.lookupSym(e.identName)
    if not ok:
      # NOTE(design): the constants of `math` (PI E TAU Inf NegInf NaN) are not symbols: behind the import gate the node becomes
""",
r"""    let (ok, info) = tc.scope.lookupSym(e.identName)
    if not ok:
      if tc.templates.len > 0 and e.identName in tc.templates:
        # section 25, D4: `f` (no parentheses) calls a template that has no required parameter
        let tmplName = e.identName & ""
        tc.expandTemplate(e, tmplName, @[])
        return e.typ
      # NOTE(design): the constants of `math` (PI E TAU Inf NegInf NaN) are not symbols: behind the import gate the node becomes
""")
p.edit('src/10_typechecker_expr.nim', 'ekCall hook',
r"""  of ekCall:
    # explicit instantiation on a qualified callee:  mod.Box[int](...)   mod.first[int](xs)
""",
r"""  of ekCall:
    if tc.templates.len > 0:
      # section 25, D6: a template is decided at the head, before any argument is touched (an `untyped` argument may name something
      # that does not exist yet); the call node becomes its expansion
      let (tmplName, tmplUfcs) = tc.templateCallee(e)
      if tmplName.len > 0:
        tc.expandTemplateCall(e, tmplName, tmplUfcs)
        return e.typ
    # explicit instantiation on a qualified callee:  mod.Box[int](...)   mod.first[int](xs)
""")
p.new_file("tests/new/n564_template_expr.nash", "test", r"""# Section 25, T2b: expression templates. Every parameter is replaced by the tokens of its argument (D5);
# an argument of more than one token that is not a plain postfix chain is wrapped in parentheses.
template sq(x: untyped): untyped = x * x
template inc2(x: untyped): untyped = x + 2
echo sq(3)
echo sq(1 + 2)
echo sq(2) + sq(3)
echo inc2(sq(2))
echo sq(-3)
""")
p.new_file("tests/new/n564_template_expr.expected", "expected output", r"""9
9
13
6
9
""")
p.new_file("tests/new/n565_template_stmt.nash", "test", r"""# Section 25, T2b: statement templates (a body of one or several statements), no parameters (`bump`, `bump()`),
# a command call (`report "b", 7`). The expansion is a statement list in the caller's scope.
var counter = 0
template bump = counter = counter + 1
bump
bump()
bump
echo counter
template report(label: string, v: int) =
  echo label
  echo v * 2
report("a", 5)
report "b", 7
""")
p.new_file("tests/new/n565_template_stmt.expected", "expected output", r"""3
a
10
b
14
""")
p.new_file("tests/new/n566_template_named_default.nash", "test", r"""# Section 25, T2b: default values and named arguments (D4)
template scale(x: untyped, factor: int = 10): untyped = x * factor
echo scale(4)
echo scale(4, 3)
echo scale(4, factor = 5)
echo scale(factor = 2, x = 7)
""")
p.new_file("tests/new/n566_template_named_default.expected", "expected output", r"""40
12
20
14
""")
p.new_file("tests/new/n567_err_template_typed_mismatch.nash", "test", r"""# expect-error: expects int
# An argument of an ordinary parameter type is checked against it (D5); the error names the parameter.
template twice(n: int): untyped = n + n
echo twice("a")
""")
p.new_file("tests/new/n568_err_template_result_type.nash", "test", r"""# expect-error: must give int
# A result type other than untyped / typed / void is checked against the expansion (D4).
template answer(): int = "abc"
echo answer()
""")
p.new_file("tests/new/n569_template_ufcs.nash", "test", r"""# Section 25, T2b: `x.f(a)` is a call of template f with the receiver as the first argument (D4, D6)
template double(x: untyped): untyped = x * 2
template addTo(x: untyped, y: untyped): untyped = x + y
var n = 21
echo n.double()
let m = (n + 1).double()
echo m
echo n.addTo(5)
""")
p.new_file("tests/new/n569_template_ufcs.expected", "expected output", r"""42
44
26
""")
p.new_file("tests/new/n570_template_nested_uses.nash", "test", r"""# Section 25, T2b: a template calling a template, an argument with a side effect is repeated at every use (D5, as in Nim),
# and templates used inside a proc, a lambda and a func.
template sq(x: untyped): untyped = x * x
template quad(x: untyped): untyped = sq(sq(x))
echo quad(2)
var calls = 0
proc tick(): int =
  calls = calls + 1
  return calls
template useTwice(x: untyped): untyped = x + x
echo useTwice(tick())
echo calls
proc area(w: int, h: int): int =
  return sq(w) + h
echo area(3, 4)
let f = (x: int) => sq(x) + 1
echo f(4)
func cube(x: int): int =
  return sq(x) * x
echo cube(3)
""")
p.new_file("tests/new/n570_template_nested_uses.expected", "expected output", r"""16
3
2
13
17
27
""")
p.new_file("tests/new/n571_err_template_recursion.nash", "test", r"""# expect-error: too deep
# A recursive template stops at the expansion depth limit (D11).
template spin(x: untyped): untyped = spin(x)
echo spin(1)
""")
p.new_file("tests/new/n572_err_template_missing_arg.nash", "test", r"""# expect-error: missing argument
# A call with a missing argument names the template and its signature (D11).
template pair(a: untyped, b: untyped): untyped = a + b
echo pair(1)
""")
p.new_file("tests/new/n573_template_declares_name.nash", "test", r"""# Section 25, T2b: an `untyped` argument may name something that does not exist yet; the body declares it. There is no hygiene
# yet (T3): the declared name is visible after the call, as with `{.inject.}` in Nim.
template declareCounter(n: untyped) =
  var n = 0
declareCounter(total)
total = total + 5
echo total
declareCounter(other)
echo other
""")
p.new_file("tests/new/n573_template_declares_name.expected", "expected output", r"""5
0
""")
p.new_file('tools/gen_template_bench.py', 'D12 bench generator', r'''#!/usr/bin/env python3
"""
Writes the two scripts of the D12 bench of roadmap 25 (expansion cost is a CHECK-time cost per call site, never a run-time cost):

    python3 tools/gen_template_bench.py            # writes tests/bench/template_calls.nash and tests/bench/template_calls_hand.nash

template_calls.nash:       10000 call sites of `addOne(1)` (a template).
template_calls_hand.nash:  the same program with the expansion written by hand.
Both print 20000 (hand-computed: 10000 * (1 + 1)). Compare the run times (tools/run_bench.py or `time ./nash <file>`); the difference is
the cost of the expansion (token slice, substitution, re-parse, check) per call site. tests/bench/ is not run by run_tests.py.
"""
import os

N = 10000
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests", "bench")
os.makedirs(root, exist_ok=True)

with open(os.path.join(root, "template_calls.nash"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# D12 bench: %d call sites of a template (expected output: %d)\n" % (N, 2 * N))
    f.write("template addOne(x: untyped): untyped = x + 1\n")
    f.write("var total = 0\n")
    for _ in range(N):
        f.write("total = total + addOne(1)\n")
    f.write("echo total\n")

with open(os.path.join(root, "template_calls_hand.nash"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# D12 bench: the same program with the expansion written by hand (expected output: %d)\n" % (2 * N))
    f.write("var total = 0\n")
    for _ in range(N):
        f.write("total = total + (1 + 1)\n")
    f.write("echo total\n")

print("written: tests/bench/template_calls.nash, tests/bench/template_calls_hand.nash (%d call sites each)" % N)
''')
p.edit('ARCHITECTURE.md', 'revision number 142 -> 143',
r"""**Revision 142** (2026-12-19).""",
r"""**Revision 143** (2026-12-19).""")
p.edit('docs/HISTORY.md', 'rev 143 entry',
r"""T2a is the base of T2b.""",
r"""T2a is the base of T2b.
* **Rev 143** (2026-12-19), `tmpl-2b-expand` (roadmap 25, round T2b; base `f0176d3` + T1 + T2a; NOT yet run by the maintainer): a call of a template is replaced in place by its expansion (10, before `checkExpr`). The decision is taken at the head of the `ekCall` branch, before any argument is checked (D6), for the paren call `f(a, b)`, the command call `f a, b`, the UFCS call `x.f(a)` (the receiver is the first argument; `m.f(a)` with `m` a module alias has none) and, for a template without required parameters, the bare identifier `f` (the `ekIdent` branch). A local variable or parameter of the same name wins; otherwise the template hides a proc (Q5). `splitTemplateArgs` cuts the tokens of the call (`srcTokens[callSrc][callLo ..< callHi]`) at the top-level commas, `name = value` / `name: value` are named arguments, defaults come from `ParamDecl.defaultSrc` (re-tokenized). Every parameter is substituted (D5): the body tokens (`templateSources`) get the argument tokens pasted in, an argument of several tokens that is not a plain postfix chain (and not a lambda) is wrapped in `( )`, a name is not replaced after a `.` or when `:` / `=` follows it inside `(`; `typed` and ordinary-type parameters are also checked on a separate parse of their argument (`expects T, got U`, naming the parameter). The pasted tokens carry the line of the call and are parsed again by two new procs of 07, `parseExprTokens` and `parseStmtsTokens` (each registers its own `srcTokens` stream, so a template call inside an expansion has a valid span). One statement that is an expression becomes that expression, anything else an `ekBlock` with `blkNoScope` (D7); the node is then checked as hand-written code and `Expr.lowered` is set. A result type other than `untyped` / `typed` / `void` is checked with `coerceTo` (`must give T`). Depth limit 100 (`TypeChecker.tmplDepth`, transient, not in `TcSnapshot`): `template expansion too deep`; an error inside an expansion ends with `(in template 'name')`; wrong arity, an unknown named argument, a duplicate argument and a missing argument name the template and its signature. 04: `Expr.callArg` (one more int per call node: the first token of the arguments, set by the paren-call branch of `parsePrimary` and by `parseCommandArgs`), a small amendment of D3: without it a command call whose receiver is an expression could not be told from a paren call that ends with `)`. No hygiene (T3): the names a body declares leak into the caller's scope. Not substituted: parameters inside `fmt"..."` strings (as in Nim, they are inside a literal). Bench: `tools/gen_template_bench.py` writes `tests/bench/template_calls.nash` (10000 call sites) and `template_calls_hand.nash` (the same by hand), both print 20000. Tests n564-n573 (expected: 481 + 10 = 491 passed).""")
p.edit('docs/STATUS.md', 'work board: T2b delivered',
r"""T2a `tmpl-2a-declare-capture` done (rev 141, confirmed green at rev 142); state per round: 25.7""",
r"""T2a `tmpl-2a-declare-capture` done (rev 141, confirmed green at rev 142); T2b `tmpl-2b-expand` delivered (rev 143, not yet run); state per round: 25.7""")
p.edit('docs/roadmaps/25-templates.md', '25.7 row T2b',
r"""| T2b | `tmpl-2b-expand` | not started | n564-n573 | |""",
r"""| T2b | `tmpl-2b-expand` | delivered (rev 143, base `f0176d3` + T1 + T2a), NOT yet run; expected 491 tests | n564-n573 | 04 (`Expr.callArg`), 07 (`parseExprTokens`, `parseStmtsTokens`, `callArg`), 08 (`tmplDepth`), 10 (expansion); bench `tools/gen_template_bench.py`; hand-off: 25.9 |""")
p.edit('docs/roadmaps/25-templates.md', '25.9 T2b note',
r"""a parameter or field named `template` and `x.template` are now errors.""",
r"""a parameter or field named `template` and `x.template` are now errors.
* **T2b (rev 143, NOT yet run).** (1) Where: all the code is in 10, in one block before `checkExpr` (`expandTemplate`, `expandTemplateCall`, `templateCallee`, `splitTemplateArgs`, `substituteTemplateBody`, `tmplNeedsParens`, `templateBodyTokens`), two hooks inside `checkExpr` (the head of `of ekCall:`, and `if not ok:` of `of ekIdent:`) and two procs at the end of 07. (2) D3 amendment: `Expr.callArg` (the first argument token) was added to the span; the span is now `callSrc` / `callLo` / `callHi` / `callArg`. A paren call has `sl[callArg - 1 - callLo]` = `(` and ends with `)`; a command call has the callee name before `callArg`; for `r.f(a)` and `r.f a` the receiver is `callLo ..< (name index - 1)`. (3) The T2a hand-off asks were answered by the maintainer's greps: no pass outside 04 / 06 / 07 / 08 / 11 / 15 / 21 and the two places in 10 (`inferGenericCall` line 542, `instantiateGenericProc` line 624) looks at `procGenericNames`, so no other pass has to skip templates; a `Parser(...)` is also made in 10 (`dp = Parser(toks: tokenize(pi.defaultText, ""), ...)`, the default text of a proc type): its `srcId` is 0, so its spans are ignored by the expansion (nothing to do). (4) Behaviour that differs from Nim and is documented here: free identifiers of a body resolve at the call site (D9); the declared names leak (T3 changes this); a parameter is not replaced inside a `fmt"..."` string; a typed or ordinary-type argument is checked on a separate parse, so an implicit conversion (an int literal for a `float` parameter) is NOT applied to the pasted tokens; a `typed` / ordinary argument that is a lambda is checked twice (one extra lambda proc is allocated); `gwExpr` (the generic-body name check) still walks the arguments of a template call, so `declareCounter(total)` inside a generic proc reports `total` as undeclared. (5) Risks the maintainer should look at first if a test fails: n573 (a `var` declared by an `ekBlock{blkNoScope}` at the top level: slot and `isGlobal` of the declared name), n565 (an `ekBlock` made of statements used as an expression statement at the top level), n570 (a template call inside a lambda body and a `func`). The bench numbers (D12) are to be written here after the run of `tools/gen_template_bench.py`.""")

p.run()
