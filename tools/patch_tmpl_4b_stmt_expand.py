#!/usr/bin/env python3
"""
tmpl-4b-stmt-expand: follow-up fix for round T4 (n583: `'return' cannot leave a block expression`).
Base: dev-template with `tmpl-4-block-args` applied. Run from the repository root:

    python3 tools/patch_tmpl_4b_stmt_expand.py --dry-run
    python3 tools/patch_tmpl_4b_stmt_expand.py

Why n583 failed: T2b expanded every template call through `checkExpr` into `ekBlock{blkNoScope: true}`, which pushes `exprBlockStack`
(10) and rejects non-`sigNone` signals in `evalExpr` (14). A template call in STATEMENT position (`of skExpr:` in `checkStmtInner`, 11,
and the last-statement loops of `skProc` in 11 and `ekLambda` in 10) must instead expand directly into an `skGroup` (`tryExpandTemplateStmt`,
10), so `execStmt` (15) runs its statements and propagates `return`, `break` and `continue` to the enclosing proc / loop (and
`stmtsTailType` / `tailValueKind` / `applyTailReturn` / `tailMismatch` + `coerceTailGroup` see through `skGroup` when a template is the
tail of a proc or block). Also adds n583b (template with trailing block as the tail of a non-void proc, plus `continue`/`break` of an
outer loop from inside a trailing block). Expected after the build: run_tests.py 509 passed (508 + 1: n583b).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-4b-stmt-expand",
          title="templates: expand statement-position template calls to skGroup (fixes n583)",
          requires=["tmpl-4-block-args"])

# ---------------------------------------------------------------------------------------------------------------- 10: tail helpers see skGroup
p.edit("src/10_typechecker_expr.nim", "stmtsTailType handles skGroup",
r"""proc stmtsTailType(tc: TypeChecker, stmts: seq[Stmt]): (NType, bool) =
  if stmts.len == 0: return (tVoid, false)
  let st = stmts[^1]
  case st.kind
  of skExpr:""",
r"""proc stmtsTailType(tc: TypeChecker, stmts: seq[Stmt]): (NType, bool) =
  if stmts.len == 0: return (tVoid, false)
  let st = stmts[^1]
  case st.kind
  of skGroup:
    return tc.stmtsTailType(st.grpStmts)
  of skExpr:""")

p.edit("src/10_typechecker_expr.nim", "tailValueKind handles skGroup",
r"""proc tailValueKind(st: Stmt, retT: NType): int =
  case st.kind
  of skExpr:""",
r"""proc tailValueKind(st: Stmt, retT: NType): int =
  case st.kind
  of skGroup:
    return tailValueKindSeq(st.grpStmts, retT)
  of skExpr:""")

p.edit("src/10_typechecker_expr.nim", "applyTailReturn handles skGroup",
r"""proc applyTailReturn(stmts: var seq[Stmt]) =
  if stmts.len == 0: return
  let st = stmts[^1]
  case st.kind
  of skExpr:""",
r"""proc applyTailReturn(stmts: var seq[Stmt]) =
  if stmts.len == 0: return
  let st = stmts[^1]
  case st.kind
  of skGroup:
    applyTailReturn(st.grpStmts)
  of skExpr:""")

p.edit("src/10_typechecker_expr.nim", "tailMismatch handles skGroup",
r"""proc tailMismatch(st: Stmt, retT: NType): NType =
  case st.kind
  of skExpr:""",
r"""proc tailMismatch(st: Stmt, retT: NType): NType =
  case st.kind
  of skGroup:
    return tailMismatchSeq(st.grpStmts, retT)
  of skExpr:""")

# ---------------------------------------------------------------------------------------------------------------- 10: statement-level template expansion
p.edit("src/10_typechecker_expr.nim", "split expandTemplateStmts + expandTemplate",
r"""# Expands the call (or bare identifier) `e` of template `name` in place, then checks the result (D2, D4-D7, D11).
proc expandTemplate(tc: TypeChecker, e: Expr, name: string, args: seq[TmplArg]) =
  let t = tc.templates[name][0]
  let ln = e.line
  let np = t.procParams.len
  var got = newSeq[seq[Token]](np)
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
    let stmts = parseStmtsTokens(substituteTemplateBody(hygienicTemplateBody(t), pasted, blkParams, name, tc.curFile, ln), tc.curFile, ln)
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
    dec tc.tmplDepth""",
r"""# Builds the expanded `seq[Stmt]` of calling template `t` (`name`) with `args` at `ln` (checks arity, defaults, non-`untyped` args,
# hygiene and substitution). Caller increments `tc.tmplDepth` around the check so recursive templates stop at `MaxTemplateDepth`.
proc expandTemplateStmts(tc: TypeChecker, t: Stmt, name: string, args: seq[TmplArg], ln: int): seq[Stmt] =
  let np = t.procParams.len
  var got = newSeq[seq[Token]](np)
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
  result = parseStmtsTokens(substituteTemplateBody(hygienicTemplateBody(t), pasted, blkParams, name, tc.curFile, ln), tc.curFile, ln)

# Expands the call (or bare identifier) `e` of template `name` in EXPRESSION position, then checks the result (D2, D4-D7, D11).
proc expandTemplate(tc: TypeChecker, e: Expr, name: string, args: seq[TmplArg]) =
  let t = tc.templates[name][0]
  let ln = e.line
  inc tc.tmplDepth
  try:
    let stmts = tc.expandTemplateStmts(t, name, args, ln)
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
    dec tc.tmplDepth""")

p.edit("src/10_typechecker_expr.nim", "extract callTemplateArgs + isTemplateExpr + tryExpandTemplateStmt + coerceTailGroup",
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
  tc.expandTemplate(e, name, args)""",
r"""# Extracts the `TmplArg` list of a call node from its recorded tokens (D3): paren call `f(a, b)` / `r.f(a)`, command call `f a, b`, or
# colon-only `f:` / `r.f:` (`callArg == callHi`), plus an optional trailing block `callBlkLo ..< callBlkHi` (T4).
proc callTemplateArgs(tc: TypeChecker, e: Expr, name: string, ufcs: bool): seq[TmplArg] =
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
  result = (if colonOnly: newSeq[TmplArg]() else: splitTemplateArgs(sl, argLo, argHi, isParen, e.line, tc.curFile))
  if ufcs:
    if nameIdx < 2 or sl[nameIdx - 1].kind != tokDot:
      cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
    result.insert(TmplArg(toks: sl[0 ..< nameIdx - 1]), 0)
  if e.callBlkHi > 0:
    result.add(TmplArg(toks: templateBlockTokens(e.callSrc, e.callBlkLo, e.callBlkHi), isBlock: true))

proc expandTemplateCall(tc: TypeChecker, e: Expr, name: string, ufcs: bool) =
  tc.expandTemplate(e, name, tc.callTemplateArgs(e, name, ufcs))

# True when `e` is a call or bare identifier that resolves to a template (so a proc / lambda tail skips `checkExpr` and lets `checkStmt`
# expand `skExpr` into `skGroup` without `exprBlockStack`).
proc isTemplateExpr(tc: TypeChecker, e: Expr): bool =
  if tc.templates.len == 0 or e.lowered: return false
  if e.kind == ekCall: return tc.templateCallee(e)[0].len > 0
  if e.kind == ekIdent: return e.identName in tc.templates and not tc.scope.lookupSym(e.identName)[0]
  false

# Coerces the trailing `skExpr` leaf inside an `skGroup` (from a template expanded as the last statement of a proc) to `retT` when
# needed (converter / sized literal), before `tailMismatch` and `convertTailValue` inspect it.
proc coerceTailGroup(tc: TypeChecker, st: Stmt, retT: NType) =
  if st.kind == skGroup and st.grpStmts.len > 0:
    tc.coerceTailGroup(st.grpStmts[^1], retT)
  elif st.kind == skExpr and not st.exprStmt.typ.isNil and st.exprStmt.typ.kind notin {tkVoid, tkNil}:
    discard tc.coerceTo(st.exprStmt, st.exprStmt.typ, retT)

# CONTRACT(10->11): section 25, T4. When `s` is an `skExpr` whose expression is a template call (or bare template identifier), expands
# `s` IN PLACE to an `skGroup` and checks its statements directly — without `ekBlock` / `exprBlockStack` — so `return`, `break` and
# `continue` inside the template or its trailing `:` block propagate through `execStmt` (15) to the enclosing proc or loop.
proc tryExpandTemplateStmt(tc: TypeChecker, s: Stmt): bool =
  if not tc.isTemplateExpr(s.exprStmt): return false
  let e = s.exprStmt
  var name = ""
  var args: seq[TmplArg]
  if e.kind == ekCall:
    let (tn, ufcs) = tc.templateCallee(e)
    name = tn
    args = tc.callTemplateArgs(e, name, ufcs)
  else:
    name = e.identName
  let t = tc.templates[name][0]
  let ln = e.line
  if tc.tmplDepth >= MaxTemplateDepth:
    cfail("TypeError", "template expansion too deep (recursive template '" & name & "'?)", ln, tc.curFile)
  inc tc.tmplDepth
  try:
    let stmts = tc.expandTemplateStmts(t, name, args, ln)
    s[] = Stmt(line: ln, kind: skGroup, grpStmts: stmts)[]
    for sub in s.grpStmts: tc.checkStmt(sub)
    var retName = "void"
    if not t.procRet.isNil:
      retName = (if t.procRet.kind == tnNamed: t.procRet.tnName else: "")
    if retName notin ["void", "untyped", "typed"]:
      let want = tc.resolveType(t.procRet)
      if s.grpStmts.len > 0 and s.grpStmts[^1].kind == skExpr:
        let tailE = s.grpStmts[^1].exprStmt
        let gt = tailE.typ
        if gt.isNil or not (sameType(gt, want) or tc.coerceTo(tailE, gt, want)):
          cfail("TypeError", "template '" & name & "' must give " & $want & ", but its expansion has type " & $gt, ln, tc.curFile)
      else:
        let gt = tc.stmtsTailType(s.grpStmts)[0]
        if gt.isNil or not sameType(gt, want):
          cfail("TypeError", "template '" & name & "' must give " & $want & ", but its expansion has type " & $gt, ln, tc.curFile)
  except NashCompileError as err:
    if "(in template '" notin err.msg: err.msg &= " (in template '" & name & "')"
    raise
  finally:
    dec tc.tmplDepth
  true""")

p.edit("src/10_typechecker_expr.nim", "ekLambda tail skips checkExpr on template call so checkStmt expands to skGroup",
r"""      for i in 0 ..< e.lamBody.len:
        if i == e.lamBody.len - 1 and retT.kind != tkVoid and e.lamBody[i].kind == skExpr:
          let exprT = tc.checkExpr(e.lamBody[i].exprStmt)""",
r"""      for i in 0 ..< e.lamBody.len:
        if i == e.lamBody.len - 1 and retT.kind != tkVoid and e.lamBody[i].kind == skExpr and
           not tc.isTemplateExpr(e.lamBody[i].exprStmt):
          let exprT = tc.checkExpr(e.lamBody[i].exprStmt)""")

# ---------------------------------------------------------------------------------------------------------------- 11: skExpr + skProc tail
p.edit("src/11_typechecker_stmt.nim", "of skExpr expands statement-level template calls to skGroup",
r"""  of skExpr:
    discard tc.checkExpr(s.exprStmt)

  of skIf:""",
r"""  of skExpr:
    if not tc.tryExpandTemplateStmt(s):
      discard tc.checkExpr(s.exprStmt)

  of skIf:""")

p.edit("src/11_typechecker_stmt.nim", "skProc tail skips pre-check on template call and coerces expanded skGroup tail",
r"""        let exprT = tc.checkExpr(s.procBody[i].exprStmt)
        if tc.coerceTo(s.procBody[i].exprStmt, exprT, retT):
          s.procBody[i] = Stmt(line: s.procBody[i].line, kind: skReturn, retExpr: s.procBody[i].exprStmt)
          continue
        # NOTE(design): a void last expression is fine (`result` was assigned earlier); any other type must fit.
        if not exprT.isNil and exprT.kind notin {tkVoid, tkNil}:
          cfail("TypeError", "Return type mismatch: expected " & $retT & ", got " & $exprT,
                s.procBody[i].line, tc.curFile)
      tc.checkStmt(s.procBody[i])
      if i == s.procBody.len - 1 and retT.kind != tkVoid and not s.procIsIter:
        let badTail = tailMismatch(s.procBody[i], retT)""",
r"""        if not tc.isTemplateExpr(s.procBody[i].exprStmt):
          let exprT = tc.checkExpr(s.procBody[i].exprStmt)
          if tc.coerceTo(s.procBody[i].exprStmt, exprT, retT):
            s.procBody[i] = Stmt(line: s.procBody[i].line, kind: skReturn, retExpr: s.procBody[i].exprStmt)
            continue
          # NOTE(design): a void last expression is fine (`result` was assigned earlier); any other type must fit.
          if not exprT.isNil and exprT.kind notin {tkVoid, tkNil}:
            cfail("TypeError", "Return type mismatch: expected " & $retT & ", got " & $exprT,
                  s.procBody[i].line, tc.curFile)
          continue
      tc.checkStmt(s.procBody[i])
      if i == s.procBody.len - 1 and retT.kind != tkVoid and not s.procIsIter:
        if s.procBody[i].kind == skGroup: tc.coerceTailGroup(s.procBody[i], retT)
        let badTail = tailMismatch(s.procBody[i], retT)""")

# ---------------------------------------------------------------------------------------------------------------- extra test n583b
p.new_file("tests/new/n583b_template_tail_and_loop_ctl.nash", "T4: template as sole/tail stmt of non-void proc + continue/break outer loop", r"""# Section 25, T4 (`tmpl-4b-stmt-expand`):
# 1) A template call as the LAST statement of a non-void proc: both returning from inside a block and yielding an implicit tail value.
# 2) `continue` and `break` inside a trailing block targeting an OUTER `for` loop around the template call.
template withSetup(v: int, body: untyped) =
  let base = v * 10
  body

proc viaReturn(x: int): int =
  withSetup x:
    if x > 0:
      return x + 100
    return -1

proc viaTail(x: int): int =
  withSetup x:
    var a = x + 1
    a * 2

echo viaReturn(5)
echo viaReturn(0)
echo viaTail(6)

template stepWrap(body: untyped) =
  var tick = 1
  body

var kept: seq[int] = @[]
for n in 1 .. 6:
  stepWrap:
    if n == 2:
      continue
    if n == 5:
      break
    kept.add(n)
echo kept.join(",")
""")
p.new_file("tests/new/n583b_template_tail_and_loop_ctl.expected", "expected output", r"""105
-1
14
1,3,4
""")

# ---------------------------------------------------------------------------------------------------------------- docs update
p.edit("docs/STATUS.md", "T4 hotspots include 11",
r"""T4: 04, 07, 10;""",
r"""T4: 04, 07, 10, 11;""")

p.edit("docs/roadmaps/25-templates.md", "25.7 row T4 includes 11 and n583b",
r"""| T4 | `tmpl-4-block-args` | delivered (rev 146, base `f0176d3` + T1..T3), NOT yet run; expected 508 tests | n582-n587, n586b, n587b | 04 (`callBlkLo`/`callBlkHi`), 07 (`parseStmt` trailing `:`), 10 (block arg expansion); hand-off: 25.9 |""",
r"""| T4 | `tmpl-4-block-args` + `tmpl-4b-stmt-expand` | delivered (rev 146, base `f0176d3` + T1..T3); expected 509 tests | n582-n587, n583b, n586b, n587b | 04 (`callBlkLo`/`callBlkHi`), 07 (`parseStmt` trailing `:`), 10 + 11 (block arg + stmt-level `skGroup` expansion); hand-off: 25.9 |""")

p.edit("docs/roadmaps/25-templates.md", "25.9 T4 note records statement-level skGroup expansion",
r"""(5) For T5 (declaration templates, overloads, modules): `checkStmtInner` (11) sees a top-level template call as `skExpr(ekCall)` (now also with `callBlkHi > 0`), which currently expands into `ekBlock{blkNoScope}`; if a template expands to `proc` / `type` / export `*` at the top level, `skExpr` at top level in 11 may need statement-level expansion into `skGroup` before `checkExpr` makes a local proc out of it; and when T5 adds template/proc overloading, remember `e.callBlkHi > 0` when picking candidates (`isBlock` only matches an `untyped` last parameter).""",
r"""(5) Statement-level expansion (`tmpl-4b-stmt-expand`): `of skExpr:` in `checkStmtInner` (11) calls `tryExpandTemplateStmt` (10), which rewrites a statement-position template call in place into an `skGroup` instead of going through `checkExpr` -> `ekBlock{blkNoScope}` (which blocked `return`/`break`/`continue` via `exprBlockStack` in 10 and `evalExpr` in 14, failing n583); `skProc` (11) and `ekLambda` (10) skip the pre-check `checkExpr` on a trailing template call so it goes through `checkStmt` -> `skGroup`, and `stmtsTailType`, `tailValueKind`, `applyTailReturn`, `tailMismatch` + `coerceTailGroup` (10) step into `skGroup`. Bonus for T5: a top-level template call is ALREADY expanded to `skGroup` at statement level! Check in T5 that `moduleHasStarExports` / `includedHasStarExports` and proc/template overloading (`e.callBlkHi > 0` only matches an `untyped` last parameter) interact cleanly with it.""")

p.run()
