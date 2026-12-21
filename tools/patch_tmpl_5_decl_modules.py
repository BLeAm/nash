#!/usr/bin/env python3
"""
Round T5 (tmpl-5-decl-modules) of Section 25 (Nim-style templates):
  - Top-level declaration templates (`proc`, `type`, `var`/`let`/`const` with `*` export markers,
    automatic `*` injection in hygiene, dynamic `hasStarExports` promotion when a template introduces `*`)
  - Template overloading (by arity and parameter types) + REPL same-signature redefinition
  - Proc + template same-name coexistence (procs tried first when `callBlkHi == 0`)
  - Module visibility for templates (`template f*` vs private `template f`, `import`, `from ... import`,
    `import ... except`, `from ... import nil`, `m.f(...)` / `m.f:` / zero-arg `m.f`, `export`, `include`)
  - `TcSnapshot` mirrors `curModule.ownTemplates`, `curModule.templates`, `curModule.hasStarExports`,
    `curModule.types`, `curModule.ownTypeNames`, `curModule.genericTypes`, `curModule.genericProcs`
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch(
    "tmpl-5-decl-modules",
    title="Section 25 Round T5: declaration templates, overloading, proc coexistence, and module visibility",
    requires=[],
)

# base commit: f0176d3 + T1..T4 (Rev 147)

# ---------------------------------------------------------------------------
# 1. src/08_typechecker_core.nim
# ---------------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "add ownTemplates and templates tables to ModuleInfo",
"""    genericTypes: Table[string, Stmt]    # exported generic types; tc.genericTypes stays global
    genericProcs: Table[string, seq[Stmt]]   # exported generic procs
    mixinFrom: ModuleInfo                # non-nil only while a generic of this module is instantiated for another""",
"""    genericTypes: Table[string, Stmt]    # exported generic types; tc.genericTypes stays global
    genericProcs: Table[string, seq[Stmt]]   # exported generic procs
    ownTemplates: Table[string, seq[Stmt]]   # section 25, T5: every template declared in this module (also `include`d)
    templates: Table[string, seq[Stmt]]      # section 25, T5: exported templates of this module (plus re-exports)
    mixinFrom: ModuleInfo                # non-nil only while a generic of this module is instantiated for another""")

p.edit("src/08_typechecker_core.nim", "initialize ownTemplates and templates in newModuleInfo",
"""  result = ModuleInfo(absPath: absPath,
                      shortName: (if absPath.len > 0: splitFile(absPath).name else: ""),
                      scope: sc,
                      genericProcs: initTable[string, seq[Stmt]]())""",
"""  result = ModuleInfo(absPath: absPath,
                      shortName: (if absPath.len > 0: splitFile(absPath).name else: ""),
                      scope: sc,
                      genericProcs: initTable[string, seq[Stmt]](),
                      ownTemplates: initTable[string, seq[Stmt]](),
                      templates: initTable[string, seq[Stmt]]())""")

# ---------------------------------------------------------------------------
# 2. src/10_typechecker_expr.nim
# ---------------------------------------------------------------------------
p.edit("src/10_typechecker_expr.nim", "update tmplSigStr for composite TypeNodes without requiring resolveType",
"""proc tmplSigStr(tc: TypeChecker, t: Stmt): string =
  var parts: seq[string]
  for p in t.procParams:
    var tn = tmplTypeName(p)
    if tn.len == 0: tn = $tc.resolveType(p.typ)
    var s = p.name & ": " & tn
    if p.defaultSrc.len > 0: s &= " = " & p.defaultSrc
    parts.add(s)
  result = t.procName & "(" & parts.join(", ") & ")\"""",
"""proc tmplSigKey(tc: TypeChecker, s: Stmt): string =
  for p in s.procParams:
    let tn = tmplTypeName(p)
    if tn in ["untyped", "typed"]:
      result.add("*;")
    else:
      try: result.add($tc.resolveType(p.typ) & ";")
      except NashCompileError: result.add(tn & ";")

proc tmplSigStr(tc: TypeChecker, t: Stmt): string =
  var parts: seq[string]
  for p in t.procParams:
    var tn = tmplTypeName(p)
    if tn.len == 0:
      try: tn = $tc.resolveType(p.typ)
      except NashCompileError: tn = "?"
    var s = p.name & ": " & tn
    if p.defaultSrc.len > 0: s &= " = " & p.defaultSrc
    parts.add(s)
  result = t.procName & "(" & parts.join(", ") & ")\"""")

p.edit("src/10_typechecker_expr.nim", "treat `*` exported var/let/const declarations in templates as injected",
"""  while j < n and body[j].kind == tokIdent:
    let nameAt = j
    inc j
    if j < n and body[j].kind == tokOp and body[j].lexeme == "*": inc j
    var prag: seq[string]
    j = tmplPragmaAt(body, j, prag)
    d.tmplAddDecl(body[nameAt].lexeme, nameAt, prag)
    if j < n and body[j].kind == tokComma: inc j
    else: break""",
"""  while j < n and body[j].kind == tokIdent:
    let nameAt = j
    inc j
    var prag: seq[string]
    if j < n and body[j].kind == tokOp and body[j].lexeme == "*":
      prag.add("inject")
      inc j
    j = tmplPragmaAt(body, j, prag)
    d.tmplAddDecl(body[nameAt].lexeme, nameAt, prag)
    if j < n and body[j].kind == tokComma: inc j
    else: break""")

p.edit("src/10_typechecker_expr.nim", "treat `*` exported proc/func/iterator/converter declarations in templates as injected",
"""        if body[i + 1].kind == tokIdent:
          let nameAt = i + 1
          var j = nameAt + 1
          if j < n and body[j].kind == tokOp and body[j].lexeme == "*": inc j
          if j < n and body[j].kind == tokLParen:
            var closeIdx = n
            let poss = tmplParamPositions(body, j, closeIdx)
            for pos in poss:
              if body[pos].lexeme notin result.protect: result.protect.add(body[pos].lexeme)
            j = closeIdx + 1
          var prag: seq[string]""",
"""        if body[i + 1].kind == tokIdent:
          let nameAt = i + 1
          var j = nameAt + 1
          var prag: seq[string]
          if j < n and body[j].kind == tokOp and body[j].lexeme == "*":
            prag.add("inject")
            inc j
          if j < n and body[j].kind == tokLParen:
            var closeIdx = n
            let poss = tmplParamPositions(body, j, closeIdx)
            for pos in poss:
              if body[pos].lexeme notin result.protect: result.protect.add(body[pos].lexeme)
            j = closeIdx + 1""")

p.edit("src/10_typechecker_expr.nim", "add template module lookup, overload resolution, and proc coexistence",
"""# Expands the call (or bare identifier) `e` of template `name` in EXPRESSION position, then checks the result (D2, D4-D7, D11).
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

# Extracts the `TmplArg` list of a call node from its recorded tokens (D3): paren call `f(a, b)` / `r.f(a)`, command call `f a, b`, or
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
  let ln = e.line""",
"""# Section 25, T5: exported templates called `name` in `mods` (used by qualified calls `mod.f(...)` / `mod.f:` / `mod.f`).
proc collectModuleTemplates(mods: seq[ModuleInfo], name: string): seq[Stmt] =
  for i in countdown(mods.high, 0):
    if name in mods[i].templates:
      for t in mods[i].templates[name]:
        if t notin result: result.add(t)

# Section 25, T5: templates called `name` visible unqualified from the current module (`ownTemplates` first, then direct `activeImports`
# filtered by `importAllows`, plus `mixinFrom` while a generic body is instantiated). A local template shadows an imported one with the
# same `tmplSigKey`; distinct templates with equal signatures from two imported modules both stay and tie in `pickTemplate`.
proc visibleTemplates(tc: TypeChecker, name: string): seq[Stmt] =
  var root = tc.scope
  while not root.isNil and not root.parent.isNil: root = root.parent
  let home = (if not root.isNil and not root.homeModule.isNil: root.homeModule else: tc.curModule)
  if home.isNil: return tc.templates.getOrDefault(name)
  if name in home.ownTemplates:
    for t in home.ownTemplates[name]: result.add(t)
  let nLocal = result.len
  for i in countdown(home.activeImports.high, 0):
    let b = home.activeImports[i]
    if not b.importAllows(name): continue
    if name in b.modInfo.templates:
      for t in b.modInfo.templates[name]:
        if t in result: continue
        var shadowed = false
        let tk = tc.tmplSigKey(t)
        for li in 0 ..< nLocal:
          if tc.tmplSigKey(result[li]) == tk: shadowed = true; break
        if not shadowed: result.add(t)
  var src = home.mixinFrom
  var seen = @[home]
  while not src.isNil and src notin seen:
    if name in src.ownTemplates:
      for t in src.ownTemplates[name]:
        if t notin result: result.add(t)
    for i in countdown(src.activeImports.high, 0):
      let b = src.activeImports[i]
      if b.importAllows(name) and name in b.modInfo.templates:
        for t in b.modInfo.templates[name]:
          if t notin result: result.add(t)
    seen.add(src)
    src = src.mixinFrom

# Scores template candidate `t` against `args` without side effects on the call node: returns (matches, score).
# Exact ordinary type = +3, coerced ordinary type or `typed` = +2, `untyped` = +1, unused default parameter = -1.
proc matchTemplateCand(tc: TypeChecker, t: Stmt, args: seq[TmplArg], ln: int): (bool, int) =
  let np = t.procParams.len
  var got = newSeq[seq[Token]](np)
  var gotBlk = newSeq[bool](np)
  var has = newSeq[bool](np)
  var pos = 0
  for a in args:
    var idx = -1
    if a.isBlock:
      if np == 0 or has[np - 1]: return (false, 0)
      idx = (if pos < np - 1: np - 1 else: pos)
      pos = idx + 1
    elif a.name.len == 0:
      if pos >= np: return (false, 0)
      idx = pos
      inc pos
    else:
      for i in 0 ..< np:
        if t.procParams[i].name == a.name: idx = i
      if idx < 0: return (false, 0)
    if has[idx]: return (false, 0)
    got[idx] = a.toks
    gotBlk[idx] = a.isBlock
    has[idx] = true
  var score = 0
  for i in 0 ..< np:
    let p = t.procParams[i]
    if not has[i]:
      if p.defaultSrc.len == 0: return (false, 0)
      got[i] = tc.tmplDefaultTokens(p, ln)
      dec score
      continue
    let ptn = tmplTypeName(p)
    if gotBlk[i]:
      if ptn != "untyped": return (false, 0)
      score += 1
    elif ptn == "untyped":
      score += 1
    else:
      let snap = tc.snapshotChecker()
      let prevPend = tc.pendingInst.len
      try:
        let ax = parseExprTokens(got[i], tc.curFile, ln)
        let at = tc.checkExpr(ax)
        if ptn == "typed":
          if at.isNil or at.kind == tkVoid: return (false, 0)
          score += 2
        else:
          let want = tc.resolveType(p.typ)
          if sameType(want, at): score += 3
          elif tc.coerceTo(ax, at, want): score += 2
          else: return (false, 0)
      except NashCompileError:
        return (false, 0)
      finally:
        tc.pendingInst.setLen(prevPend)
        tc.restoreChecker(snap)
  (true, score)

# Chooses the best template overload from `cands` for `args` (returns `cands[0]` when there is only one so `expandTemplateStmts`
# produces the exact single-candidate error message).
proc pickTemplate(tc: TypeChecker, cands: seq[Stmt], name: string, args: seq[TmplArg], ln: int): Stmt =
  if cands.len == 1: return cands[0]
  var best: Stmt = nil
  var bestScore = low(int)
  var tie = false
  for c in cands:
    let (ok, sc) = tc.matchTemplateCand(c, args, ln)
    if not ok: continue
    if best.isNil or sc > bestScore:
      best = c
      bestScore = sc
      tie = false
    elif sc == bestScore and c != best:
      tie = true
  if best.isNil:
    var sigs: seq[string]
    for c in cands: sigs.add(tc.tmplSigStr(c))
    cfail("TypeError", "no overload of template '" & name & "' accepts these arguments; candidates: " & sigs.join(", "),
          ln, tc.curFile)
  if tie:
    cfail("TypeError", "ambiguous call to template '" & name & "': several overloads match equally well", ln, tc.curFile)
  best

# Shallow-parses the call arguments from tokens so `callWinsAsProc` can probe `userProcAccepts` without mutating `e.callArgs`!
proc reparsedCallArgs(tc: TypeChecker, e: Expr, ufcs: bool): (bool, seq[Expr], seq[tuple[name: string, val: Expr]]) =
  if e.callHi <= 0 or e.callSrc <= 0 or e.callSrc >= srcTokens.len or e.callArg <= e.callLo or e.callArg > e.callHi:
    return (false, @[], @[])
  let sl = srcSlice(e.callSrc, e.callLo, e.callHi)
  let argLo = e.callArg - e.callLo
  let emptyArgs = e.callArg == e.callHi
  let isParen = not emptyArgs and sl[argLo - 1].kind == tokLParen
  var argHi = sl.len
  if isParen:
    if sl[sl.len - 1].kind != tokRParen: return (false, @[], @[])
    argHi = sl.len - 1
  let nameIdx = (if isParen: argLo - 2 else: argLo - 1)
  if nameIdx < 0 or sl[nameIdx].kind != tokIdent: return (false, @[], @[])
  var posArgs: seq[Expr]
  var namedArgs: seq[tuple[name: string, val: Expr]]
  try:
    if ufcs:
      if nameIdx < 2 or sl[nameIdx - 1].kind != tokDot: return (false, @[], @[])
      posArgs.add(parseExprTokens(sl[0 ..< nameIdx - 1], tc.curFile, e.line))
    if not emptyArgs and argLo < argHi:
      for ta in splitTemplateArgs(sl, argLo, argHi, isParen, e.line, tc.curFile):
        let ex = parseExprTokens(ta.toks, tc.curFile, e.line)
        if ta.name.len > 0: namedArgs.add((ta.name, ex))
        else: posArgs.add(ex)
    return (true, posArgs, namedArgs)
  except NashCompileError:
    return (false, @[], @[])

# Section 25, D6 (T5): when a user proc (or generic proc) and a template share `name`, a proc whose signature accepts the call wins
# (a call with a trailing `:` block can never match a proc). Pure probe: `tc` state and `e` are untouched when no proc matches.
proc callWinsAsProc(tc: TypeChecker, e: Expr, name: string, ufcs: bool, mods: seq[ModuleInfo]): bool =
  if e.callBlkHi > 0: return false
  let hasProc =
    if mods.len > 0: collectModuleProcCandidates(mods, name).len > 0 or collectModuleGenericProcs(mods, name).len > 0
    else: tc.collectProcCandidates(name).len > 0 or name in tc.genericProcs
  if not hasProc: return false
  let (parsedOk, posArgs, namedArgs) = tc.reparsedCallArgs(e, ufcs)
  if not parsedOk: return false
  let snap = tc.snapshotChecker()
  let savedExpl = tc.explicitName
  let savedExplArgs = tc.explicitTypeArgs
  let prevPend = tc.pendingInst.len
  let savedLastInfo = lastCandInfo
  let savedLastArgs = lastCandArgs
  try:
    let (ok, _) = tc.userProcAccepts(name, posArgs, e.line, namedArgs, mods)
    result = ok
  except NashCompileError:
    result = false
  finally:
    lastCandInfo = savedLastInfo
    lastCandArgs = savedLastArgs
    tc.pendingInst.setLen(prevPend)
    tc.explicitName = savedExpl
    tc.explicitTypeArgs = savedExplArgs
    tc.restoreChecker(snap)

# Expands the call (or bare identifier) `e` of template `name` in EXPRESSION position, then checks the result (D2, D4-D7, D11).
proc expandTemplate(tc: TypeChecker, e: Expr, cands: seq[Stmt], name: string, args: seq[TmplArg]) =
  let ln = e.line
  let t = tc.pickTemplate(cands, name, args, ln)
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
    dec tc.tmplDepth

# D6 + T5: resolves the callee of call `e` to visible template candidates. Returns (template name, has UFCS receiver, candidates).
# A local variable or parameter of that name wins; when a proc of the same name also exists and accepts the arguments, the proc wins!
proc templateCallee(tc: TypeChecker, e: Expr): (string, bool, seq[Stmt]) =
  let ct = e.callTarget
  if ct.kind == ekIdent:
    let (ok, info) = tc.scope.lookupSym(ct.identName)
    if ok and not info.isGlobal: return ("", false, @[])
    let cands = tc.visibleTemplates(ct.identName)
    if cands.len > 0 and not tc.callWinsAsProc(e, ct.identName, false, @[]):
      return (ct.identName, false, cands)
  elif ct.kind == ekDot:
    if ct.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(ct.dotTarget.identName)
      if mods.len > 0:
        let cands = collectModuleTemplates(mods, ct.dotField)
        if cands.len > 0 and not tc.callWinsAsProc(e, ct.dotField, false, mods):
          return (ct.dotField, false, cands)
        return ("", false, @[])
    let cands = tc.visibleTemplates(ct.dotField)
    if cands.len > 0 and not tc.callWinsAsProc(e, ct.dotField, true, @[]):
      return (ct.dotField, true, cands)
  result = ("", false, @[])

# Extracts the `TmplArg` list of a call node from its recorded tokens (D3): paren call `f(a, b)` / `r.f(a)`, command call `f a, b`, or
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

proc expandTemplateCall(tc: TypeChecker, e: Expr, cands: seq[Stmt], name: string, ufcs: bool) =
  tc.expandTemplate(e, cands, name, tc.callTemplateArgs(e, name, ufcs))

# True when `e` is a call or bare / module-qualified identifier that resolves to a template (so a proc / lambda tail skips `checkExpr`
# and lets `checkStmt` expand `skExpr` into `skGroup` without `exprBlockStack`).
proc isTemplateExpr(tc: TypeChecker, e: Expr): bool =
  if tc.templates.len == 0 or e.lowered: return false
  if e.kind == ekCall: return tc.templateCallee(e)[0].len > 0
  if e.kind == ekIdent:
    return not tc.scope.lookupSym(e.identName)[0] and tc.visibleTemplates(e.identName).len > 0
  if e.kind == ekDot and e.dotTarget.kind == ekIdent:
    let mods = tc.lookupModuleAlias(e.dotTarget.identName)
    if mods.len > 0 and not tc.lookupQualifiedSym(mods, e.dotField)[0] and
       not tc.userProcAccepts(e.dotField, @[], e.line, @[], mods)[0]:
      return collectModuleTemplates(mods, e.dotField).len > 0
  false

# Coerces the trailing `skExpr` leaf inside an `skGroup` (from a template expanded as the last statement of a proc) to `retT` when
# needed (converter / sized literal), before `tailMismatch` and `convertTailValue` inspect it.
proc coerceTailGroup(tc: TypeChecker, st: Stmt, retT: NType) =
  if st.kind == skGroup and st.grpStmts.len > 0:
    tc.coerceTailGroup(st.grpStmts[^1], retT)
  elif st.kind == skExpr and not st.exprStmt.typ.isNil and st.exprStmt.typ.kind notin {tkVoid, tkNil}:
    discard tc.coerceTo(st.exprStmt, st.exprStmt.typ, retT)

# CONTRACT(10->11): section 25, T4/T5. When `s` is an `skExpr` whose expression is a template call (or bare / qualified template name),
# expands `s` IN PLACE to an `skGroup` and checks its statements directly — without `ekBlock` / `exprBlockStack` — so `return`, `break`,
# `continue` and top-level declarations propagate naturally.
proc tryExpandTemplateStmt(tc: TypeChecker, s: Stmt): bool =
  if not tc.isTemplateExpr(s.exprStmt): return false
  let e = s.exprStmt
  var name = ""
  var args: seq[TmplArg]
  var cands: seq[Stmt]
  if e.kind == ekCall:
    let (tn, ufcs, cs) = tc.templateCallee(e)
    name = tn
    cands = cs
    args = tc.callTemplateArgs(e, name, ufcs)
  elif e.kind == ekDot:
    name = e.dotField
    cands = collectModuleTemplates(tc.lookupModuleAlias(e.dotTarget.identName), name)
  else:
    name = e.identName
    cands = tc.visibleTemplates(name)
  let ln = e.line
  let t = tc.pickTemplate(cands, name, args, ln)""")

p.edit("src/10_typechecker_expr.nim", "use visibleTemplates in ekIdent branch of checkExpr",
"""    let (ok, info) = tc.scope.lookupSym(e.identName)
    if not ok:
      if tc.templates.len > 0 and e.identName in tc.templates:
        # section 25, D4: `f` (no parentheses) calls a template that has no required parameter
        let tmplName = e.identName & ""
        tc.expandTemplate(e, tmplName, @[])
        return e.typ""",
"""    let (ok, info) = tc.scope.lookupSym(e.identName)
    if not ok:
      if tc.templates.len > 0:
        let tcands = tc.visibleTemplates(e.identName)
        if tcands.len > 0:
          # section 25, D4: `f` (no parentheses) calls a template that has no required parameter
          let tmplName = e.identName & ""
          tc.expandTemplate(e, tcands, tmplName, @[])
          return e.typ""")

p.edit("src/10_typechecker_expr.nim", "support zero-arg module-qualified template call `mod.tmpl` in ekDot",
"""        let (uOk, _) = tc.userProcAccepts(fname, @[], e.line, @[], mods)
        if uOk:
          let dotCopy = Expr(line: e.line, kind: ekDot, dotTarget: e.dotTarget, dotField: fname)
          let callNode = Expr(line: e.line, kind: ekCall, callTarget: dotCopy, callArgs: @[], callNamed: @[])
          e[] = callNode[]
          return tc.checkExpr(e)
        if nativeModuleOwns(mods, fname):""",
"""        let (uOk, _) = tc.userProcAccepts(fname, @[], e.line, @[], mods)
        if uOk:
          let dotCopy = Expr(line: e.line, kind: ekDot, dotTarget: e.dotTarget, dotField: fname)
          let callNode = Expr(line: e.line, kind: ekCall, callTarget: dotCopy, callArgs: @[], callNamed: @[])
          e[] = callNode[]
          return tc.checkExpr(e)
        let modTmpls = collectModuleTemplates(mods, fname)
        if modTmpls.len > 0:
          tc.expandTemplate(e, modTmpls, fname, @[])
          return e.typ
        if nativeModuleOwns(mods, fname):""")

p.edit("src/10_typechecker_expr.nim", "pass resolved candidates from templateCallee in ekCall branch of checkExpr",
"""  of ekCall:
    if tc.templates.len > 0:
      # section 25, D6: a template is decided at the head, before any argument is touched (an `untyped` argument may name something
      # that does not exist yet); the call node becomes its expansion
      let (tmplName, tmplUfcs) = tc.templateCallee(e)
      if tmplName.len > 0:
        tc.expandTemplateCall(e, tmplName, tmplUfcs)
        return e.typ""",
"""  of ekCall:
    if tc.templates.len > 0:
      # section 25, D6: a template is decided at the head, before any argument is touched (an `untyped` argument may name something
      # that does not exist yet); the call node becomes its expansion
      let (tmplName, tmplUfcs, tmplCands) = tc.templateCallee(e)
      if tmplName.len > 0:
        tc.expandTemplateCall(e, tmplCands, tmplName, tmplUfcs)
        return e.typ""")

# ---------------------------------------------------------------------------
# 3. src/11_typechecker_stmt.nim
# ---------------------------------------------------------------------------
p.edit("src/11_typechecker_stmt.nim", "accept exported templates in `from M import name`",
"""      if not inNative and name notin es.syms and name notin es.overloads and name notin m.types and
          name notin m.genericTypes and name notin m.genericProcs:
        cfail("ImportError", "Module '" & m.shortName & "' has no exported symbol '" & name & "'", line, tc.curFile)""",
"""      if not inNative and name notin es.syms and name notin es.overloads and name notin m.types and
          name notin m.genericTypes and name notin m.genericProcs and name notin m.templates:
        cfail("ImportError", "Module '" & m.shortName & "' has no exported symbol '" & name & "'", line, tc.curFile)""")

p.edit("src/11_typechecker_stmt.nim", "use visibleTemplates in gwKnown",
"""proc gwKnown(tc: TypeChecker, w: GenWalk, name: string): bool =
  if tc.gwKnownValue(w, name): return true
  if name in tc.types or name in tc.genericTypes or name in tc.genericProcs or name in tc.templates: return true
  tc.lookupModuleAlias(name).len > 0""",
"""proc gwKnown(tc: TypeChecker, w: GenWalk, name: string): bool =
  if tc.gwKnownValue(w, name): return true
  if name in tc.types or name in tc.genericTypes or name in tc.genericProcs or tc.visibleTemplates(name).len > 0: return true
  tc.lookupModuleAlias(name).len > 0""")

p.edit("src/11_typechecker_stmt.nim", "add promoteStarExports and forward exported templates in buildModuleExports",
"""proc shouldExport(tc: TypeChecker, marked: bool): bool {.inline.} =
  not tc.curModule.hasStarExports or marked

proc markSymbolExported(tc: TypeChecker, name: string, exported: bool) =""",
"""# Section 25, T5: when a top-level template expansion introduces the FIRST `*` declaration of a module whose AST pre-scan saw no `*`,
# switch the module to strict `*` mode and clear the tentative exports recorded for earlier unmarked declarations of this module.
proc promoteStarExports(tc: TypeChecker, marked: bool) =
  if not marked or tc.curModule.isNil or tc.curModule.hasStarExports: return
  if tc.curProcId != 0 or tc.scope != tc.globalScope: return
  let m = tc.curModule
  m.hasStarExports = true
  for k in toSeq(m.scope.syms.keys):
    var info = m.scope.syms[k]
    info.isExported = false
    m.scope.syms[k] = info
  for k in toSeq(m.scope.overloads.keys):
    var ovs = m.scope.overloads[k]
    for i in 0 ..< ovs.len: ovs[i].isExported = false
    m.scope.overloads[k] = ovs
  for k in toSeq(m.types.keys):
    let t = m.types[k]
    if not t.isNil and t.kind == tkObject:
      for i in 0 ..< t.objFields.len:
        if t.objFields[i].ownerFile == tc.curFile:
          t.objFields[i].isPrivate = true
  m.types.clear()
  m.genericTypes.clear()
  m.genericProcs.clear()
  m.templates.clear()

proc shouldExport(tc: TypeChecker, marked: bool): bool {.inline.} =
  not tc.curModule.hasStarExports or marked

proc markSymbolExported(tc: TypeChecker, name: string, exported: bool) =""")

p.edit("src/11_typechecker_stmt.nim", "re-export templates in buildModuleExports",
"""    for name, gp in src.genericProcs:
      if name notin rx.excluded and name notin m.genericProcs: m.genericProcs[name] = gp
  m.exports = ex""",
"""    for name, gp in src.genericProcs:
      if name notin rx.excluded and name notin m.genericProcs: m.genericProcs[name] = gp
    for name, tm in src.templates:
      if name in rx.excluded: continue
      var mergedT = m.templates.getOrDefault(name)
      for t in tm:
        if t notin mergedT: mergedT.add(t)
      if mergedT.len > 0: m.templates[name] = mergedT
  m.exports = ex""")

p.edit("src/11_typechecker_stmt.nim", "call promoteStarExports in skTypeDecl",
"""  of skTypeDecl:
    if tc.curProcId == 0 and tc.scope == tc.globalScope and '[' notin s.tdName:
      tc.curModule.ownTypeNames[s.tdName] = true     # a type of this module shadows imported types of that name""",
"""  of skTypeDecl:
    var tdAnyStar = s.tdExported
    if not tdAnyStar and s.tdBody.kind == tnObject:
      for f in s.tdBody.tnCommonExported:
        if f: tdAnyStar = true
      for br in s.tdBody.tnBranches:
        for f in br.fieldsExported:
          if f: tdAnyStar = true
    tc.promoteStarExports(tdAnyStar)
    if tc.curProcId == 0 and tc.scope == tc.globalScope and '[' notin s.tdName:
      tc.curModule.ownTypeNames[s.tdName] = true     # a type of this module shadows imported types of that name""")

p.edit("src/11_typechecker_stmt.nim", "call promoteStarExports in skVar",
"""      let (isG, sl) = tc.allocVarSlot(nm, declT, not s.varIsLet)
      let marked = s.varExported.len > 0 and s.varExported[0]
      tc.markSymbolExported(nm, tc.shouldExport(marked))""",
"""      let (isG, sl) = tc.allocVarSlot(nm, declT, not s.varIsLet)
      let marked = s.varExported.len > 0 and s.varExported[0]
      tc.promoteStarExports(marked)
      tc.markSymbolExported(nm, tc.shouldExport(marked))""")

p.edit("src/11_typechecker_stmt.nim", "register template overloads in curModule.ownTemplates, curModule.templates, and tc.templates",
"""  of skProc:
    if s.procIsTemplate:
      # NOTE(design): a template is source, not code (section 25, D2): it is only registered here (nothing is declared in a scope, no slot,
      # no overload) and the VM runs nothing for it (15). A later template of the same name replaces it (REPL redefinition); T5 makes this a list.
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "templates must be declared at the top level", s.line, tc.curFile)
      tc.templates[s.procName] = @[s]
      return
    if s.procGenericNames.len > 0:
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "generic procs must be declared at the top level", s.line, tc.curFile)
      tc.checkGenericBodyNames(s)              # undeclared names are reported here; the types are checked when instantiated
      var tmplList = tc.genericProcs.getOrDefault(s.procName)""",
"""  of skProc:
    tc.promoteStarExports(s.procExported)
    if s.procIsTemplate:
      # NOTE(design): a template is source, not code (section 25, D2 / T5): registered per module (`ownTemplates`, plus `templates` when
      # exported) and in `tc.templates`; same `tmplSigKey` in the same module replaces the earlier definition (REPL redefinition).
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "templates must be declared at the top level", s.line, tc.curFile)
      let tKey = tc.tmplSigKey(s)
      var replacedOld: seq[Stmt]
      if not tc.curModule.isNil:
        var ownList: seq[Stmt]
        for old in tc.curModule.ownTemplates.getOrDefault(s.procName):
          if tc.tmplSigKey(old) == tKey: replacedOld.add(old)
          else: ownList.add(old)
        ownList.add(s)
        tc.curModule.ownTemplates[s.procName] = ownList
        var expList: seq[Stmt]
        for old in tc.curModule.templates.getOrDefault(s.procName):
          if old notin replacedOld: expList.add(old)
        if tc.shouldExport(s.procExported): expList.add(s)
        if expList.len > 0: tc.curModule.templates[s.procName] = expList
        else: tc.curModule.templates.del(s.procName)
      var gList: seq[Stmt]
      for old in tc.templates.getOrDefault(s.procName):
        if old notin replacedOld and not (tc.curModule.isNil and tc.tmplSigKey(old) == tKey):
          gList.add(old)
      gList.add(s)
      tc.templates[s.procName] = gList
      return
    if s.procGenericNames.len > 0:
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "generic procs must be declared at the top level", s.line, tc.curFile)
      tc.checkGenericBodyNames(s)              # undeclared names are reported here; the types are checked when instantiated
      var tmplList = tc.genericProcs.getOrDefault(s.procName)""")

# ---------------------------------------------------------------------------
# 4. src/21_repl_engine.nim
# ---------------------------------------------------------------------------
p.edit("src/21_repl_engine.nim", "mirror curModule's template and declaration tables in TcSnapshot",
"""    activeImports: seq[ImportBinding] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq
    moduleAliases: Table[string, seq[ModuleInfo]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curReexports: seq[ReExport] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq

proc snapshot(tc: TypeChecker): TcSnapshot =
  TcSnapshot(
    scope: tc.scope,
    globalSyms: tc.globalScope.syms,
    types: tc.types,
    nextGlobalSlot: tc.nextGlobalSlot,
    nextProcId: tc.nextProcId,
    curProcId: tc.curProcId,
    curLocalCount: tc.curLocalCount,
    loopDepth: tc.loopDepth,
    blockDepth: tc.blockDepth,
    blockLabels: tc.blockLabels,
    exprBlockStack: tc.exprBlockStack,
    fnStack: tc.fnStack,
    globalOverloads: tc.globalScope.overloads, # CONTRACT(TcSnapshot->TypeScope): copy globalScope's mutable table
    curRet: tc.curRet,
    curIsIter: tc.curIsIter, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curIsFunc: tc.curIsFunc, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    genericTypes: tc.genericTypes, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    genericProcs: tc.genericProcs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    templates: tc.templates, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    pendingInst: tc.pendingInst, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    stmtDepth: tc.stmtDepth, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    explicitName: tc.explicitName, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    explicitTypeArgs: tc.explicitTypeArgs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    convs: tc.convs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    iterCallOk: tc.iterCallOk, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    iterCallSeen: tc.iterCallSeen, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curFile: tc.curFile,
    dirStack: tc.dirStack,
    loadedModules: tc.loadedModules,
    loadingStack: tc.loadingStack,
    globalScope: tc.globalScope, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    modules: tc.modules, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curModule: tc.curModule, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    activeImports: tc.curModule.activeImports, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
    moduleAliases: tc.curModule.moduleAliases, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curReexports: tc.curModule.reexports # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
  )

proc restore(tc: TypeChecker, s: TcSnapshot) =
  tc.scope = s.scope
  # INVARIANT: globalScope / curModule are restored BEFORE globalScope's tables below
  tc.globalScope = s.globalScope # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.modules = s.modules # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.curModule = s.curModule # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  if not tc.curModule.isNil:
    tc.curModule.activeImports = s.activeImports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable seq
    tc.curModule.moduleAliases = s.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.reexports = s.curReexports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable seq""",
"""    activeImports: seq[ImportBinding] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq
    moduleAliases: Table[string, seq[ModuleInfo]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curReexports: seq[ReExport] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq
    curHasStarExports: bool # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's strict-export flag
    curModTypes: Table[string, NType] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curOwnTypeNames: Table[string, bool] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curModGenTypes: Table[string, Stmt] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curModGenProcs: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curOwnTemplates: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table
    curModTemplates: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable table

proc snapshot(tc: TypeChecker): TcSnapshot =
  TcSnapshot(
    scope: tc.scope,
    globalSyms: tc.globalScope.syms,
    types: tc.types,
    nextGlobalSlot: tc.nextGlobalSlot,
    nextProcId: tc.nextProcId,
    curProcId: tc.curProcId,
    curLocalCount: tc.curLocalCount,
    loopDepth: tc.loopDepth,
    blockDepth: tc.blockDepth,
    blockLabels: tc.blockLabels,
    exprBlockStack: tc.exprBlockStack,
    fnStack: tc.fnStack,
    globalOverloads: tc.globalScope.overloads, # CONTRACT(TcSnapshot->TypeScope): copy globalScope's mutable table
    curRet: tc.curRet,
    curIsIter: tc.curIsIter, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curIsFunc: tc.curIsFunc, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    genericTypes: tc.genericTypes, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    genericProcs: tc.genericProcs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    templates: tc.templates, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    pendingInst: tc.pendingInst, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    stmtDepth: tc.stmtDepth, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    explicitName: tc.explicitName, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    explicitTypeArgs: tc.explicitTypeArgs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    convs: tc.convs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    iterCallOk: tc.iterCallOk, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    iterCallSeen: tc.iterCallSeen, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curFile: tc.curFile,
    dirStack: tc.dirStack,
    loadedModules: tc.loadedModules,
    loadingStack: tc.loadingStack,
    globalScope: tc.globalScope, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    modules: tc.modules, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curModule: tc.curModule, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    activeImports: tc.curModule.activeImports, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
    moduleAliases: tc.curModule.moduleAliases, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curReexports: tc.curModule.reexports, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
    curHasStarExports: tc.curModule.hasStarExports, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's strict-export flag
    curModTypes: tc.curModule.types, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curOwnTypeNames: tc.curModule.ownTypeNames, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curModGenTypes: tc.curModule.genericTypes, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curModGenProcs: tc.curModule.genericProcs, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curOwnTemplates: tc.curModule.ownTemplates, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
    curModTemplates: tc.curModule.templates # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable table
  )

proc restore(tc: TypeChecker, s: TcSnapshot) =
  tc.scope = s.scope
  # INVARIANT: globalScope / curModule are restored BEFORE globalScope's tables below
  tc.globalScope = s.globalScope # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.modules = s.modules # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.curModule = s.curModule # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  if not tc.curModule.isNil:
    tc.curModule.activeImports = s.activeImports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable seq
    tc.curModule.moduleAliases = s.moduleAliases # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.reexports = s.curReexports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable seq
    tc.curModule.hasStarExports = s.curHasStarExports # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's strict-export flag
    tc.curModule.types = s.curModTypes # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.ownTypeNames = s.curOwnTypeNames # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.genericTypes = s.curModGenTypes # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.genericProcs = s.curModGenProcs # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.ownTemplates = s.curOwnTemplates # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table
    tc.curModule.templates = s.curModTemplates # CONTRACT(TcSnapshot->ModuleInfo): restore curModule's mutable table""")

# ---------------------------------------------------------------------------
# 5. Tests (n588 .. n594 + helper modules in tests/new/lib/)
# ---------------------------------------------------------------------------

# n588: top-level declaration templates (proc, func, iterator, generic proc, type, var/let/const, hygiene vs inject/dirty/star)
p.new_file("tests/new/n588_tmpl_top_decls.nash", "top-level declaration templates",
"""# Top-level templates expanding to proc, func, iterator, generic proc, type, var, let, const
template defGetter(name: untyped, val: int) {.dirty.} =
  proc name(): int = val

defGetter(alpha, 42)
echo alpha()

# {.inject.} on a proc and var inside an otherwise hygienic template (internal helper stays hygienic)
template defCounter( getterName: untyped, stepVal: int ) =
  var count = 0
  proc bump(): int =
    count += stepVal
    count
  proc getterName(): int {.inject.} =
    bump()

defCounter(nextTen, 10)
defCounter(nextThree, 3)
echo nextTen(), " ", nextTen(), " ", nextThree()

# Type, enum, iterator and generic proc declared via a dirty template
template defBoxAndIter(TName: untyped, itName: untyped) {.dirty.} =
  type TName = object
    a: int
    b: int
  iterator itName(x: TName): int =
    yield x.a
    yield x.b
  proc sumPair[U](p: U, q: U): U = p + q

defBoxAndIter(Pair2, elems)
let p = Pair2(a: 7, b: 8)
var acc = 0
for v in elems(p):
  acc += v
echo acc, " ", sumPair(100, 23)
""")

p.new_file("tests/new/n588_tmpl_top_decls.expected", "expected output for n588",
"""42
10 20 3
15 123
""")

# n589: exported declarations generated by templates inside modules (strict `*` promotion + non-dirty `name*` auto-inject)
p.new_file("tests/new/lib/m589_decl_mod.nash", "helper module: template-generated `*` exports promote module to strict mode",
"""# No explicit `*` outside template expansions! `makePub` introduces `*` at check time,
# which promotes this module to strict `*` export mode and hides `secretHelper`.
proc secretHelper(): int = 999

template makePub(fnName: untyped, v: int) =
  let hiddenStep = 1
  proc fnName*(): int = v + hiddenStep

makePub(pubOne, 10)
makePub(pubTwo, 20)

template makeExportedType(TName: untyped) {.dirty.} =
  type TName* = object
    x*: int
    priv: int
  var sharedCount* = 5

makeExportedType(Widget)
""")

p.new_file("tests/new/n589_tmpl_mod_star_decls.nash", "module with `*` declarations expanded from templates",
"""import lib/m589_decl_mod as dm

echo dm.pubOne(), " ", dm.pubTwo()
let w = dm.Widget(x: 77)
echo w.x, " ", sharedCount
""")

p.new_file("tests/new/n589_tmpl_mod_star_decls.expected", "expected output for n589",
"""11 21
77 5
""")

p.new_file("tests/new/n589b_tmpl_mod_star_priv_err.nash", "unmarked declaration before template `*` expansion becomes private",
"""# expect-error: Undeclared proc 'secretHelper' in module 'dm'
import lib/m589_decl_mod as dm
echo dm.secretHelper()
""")

# n590: template overloading (by arity, ordinary types, `untyped`, trailing `:` block, and same-sig REPL redefinition)
p.new_file("tests/new/n590_tmpl_overload.nash", "template overloading by arity, parameter types, and block args",
"""# Overloading by arity
template tag(x: string): string = "[" & x & "]"
template tag(k: string, x: string): string = "[" & k & ":" & x & "]"

echo tag("hi"), " ", tag("info", "ok")

# Overloading by parameter type (`int` vs `string` vs `untyped` fallback)
template describe(x: int): string = "int:" & $x
template describe(x: string): string = "str:" & x
template describe(x: untyped): string = "other:" & $x

echo describe(7), " ", describe("abc"), " ", describe(true)

# Trailing `:` block selects the `untyped` block overload over a typed 1-arg overload
template runIt(n: int) =
  echo "count=", n

template runIt(body: untyped) =
  echo "begin"
  body
  echo "end"

runIt(5)
runIt:
  echo "inside"

# Same-signature template redefinition replaces the earlier definition while keeping other overloads
template tag(x: string): string = "<" & x & ">"
echo tag("hi"), " ", tag("info", "ok")
""")

p.new_file("tests/new/n590_tmpl_overload.expected", "expected output for n590",
"""[hi] [info:ok]
int:7 str:abc other:true
count=5
begin
inside
end
<hi> [info:ok]
""")

p.new_file("tests/new/n590b_tmpl_overload_ambig_err.nash", "ambiguous template overload error",
"""# expect-error: ambiguous call to template 'pick'
template pick(a: int, b: untyped): int = a
template pick(a: untyped, b: int): int = b
echo pick(1, 2)
""")

# n591: proc + template same-name coexistence (D6: matching proc wins; non-matching args or trailing `:` block use template)
p.new_file("tests/new/n591_tmpl_proc_coexist.nash", "proc and template sharing a name",
"""proc wrap(x: int): string = "proc-int:" & $x
proc wrap(a: int, b: int): string = "proc-2int:" & $(a + b)

template wrap(x: string): string = "tmpl-str:" & x
template wrap(a: untyped, b: untyped, c: untyped): string =
  "tmpl-3:" & $a & "," & $b & "," & $c
template wrap(label: string, body: untyped) =
  echo "blk:" & label
  body

echo wrap(10)
echo wrap(3, 4)
echo wrap("hello")
echo wrap(1, "two", true)
echo 10.wrap()
echo "ufcs".wrap()
wrap "sec":
  echo "body-ran"
""")

p.new_file("tests/new/n591_tmpl_proc_coexist.expected", "expected output for n591",
"""proc-int:10
proc-2int:7
tmpl-str:hello
tmpl-3:1,two,true
proc-int:10
tmpl-str:ufcs
blk:sec
body-ran
""")

# n592: module visibility (`template f*` vs private `template f`, `import`, `from ... import`, `except`, `import nil`, `m.f`, `m.f:`)
p.new_file("tests/new/lib/m592_tmpls.nash", "helper module with exported and private templates",
"""proc helperMul*(a: int, b: int): int = a * b

template privDouble(x: int): int = x * 2

template pubTriple*(x: int): int =
  let tmp = helperMul(x, 3)
  tmp

template pubBanner*: string = "BANNER"

template withTag*(tag: string, body: untyped) =
  echo "<" & tag & ">"
  body
  echo "</" & tag & ">"

proc checkInternal*(): int =
  privDouble(6)
""")

p.new_file("tests/new/lib/m592_extra.nash", "second helper module for selective / except / nil imports",
"""template onlyHere*(s: string): string = "{" & s & "}"
template skipped*(s: string): string = "SKIP:" & s
""")

p.new_file("tests/new/n592_tmpl_modules.nash", "imported templates: unqualified, qualified, zero-arg, block, from/except/nil",
"""import lib/m592_tmpls as mt
from lib/m592_extra as me import onlyHere

echo pubTriple(4), " ", mt.pubTriple(5)
echo pubBanner, " ", mt.pubBanner
echo mt.checkInternal()
echo onlyHere("ok"), " ", me.skipped("qual")

mt.withTag "box":
  echo "in-qual-block"

withTag "plain":
  echo "in-plain-block"
""")

p.new_file("tests/new/n592_tmpl_modules.expected", "expected output for n592",
"""12 15
BANNER BANNER
12
{ok} SKIP:qual
<box>
in-qual-block
</box>
<plain>
in-plain-block
</plain>
""")

p.new_file("tests/new/n592b_tmpl_priv_err.nash", "private template of an imported module is invisible",
"""# expect-error: Undeclared proc 'privDouble' in module 'mt'
import lib/m592_tmpls as mt
echo mt.privDouble(3)
""")

p.new_file("tests/new/n592c_tmpl_from_filter_err.nash", "template excluded by `from M import ...` is invisible unqualified",
"""# expect-error: Unknown proc 'skipped'
from lib/m592_extra import onlyHere
echo skipped("no")
""")

# n593: `export` re-exporting templates (with `except`) + `include` textual inclusion + cross-module error attribution
p.new_file("tests/new/lib/m593_inc.nash", "included file defining a private and an exported template",
"""template incPriv(x: int): int = x + 1
template incPub*(x: int): int = incPriv(x) * 10
""")

p.new_file("tests/new/lib/m593_mid.nash", "facade module that includes m593_inc and re-exports m592_extra except skipped",
"""import m592_extra
export m592_extra except skipped
include m593_inc
""")

p.new_file("tests/new/n593_tmpl_export_include.nash", "re-exported and included templates across module chain",
"""from lib/m593_mid as mid import incPub, onlyHere

echo incPub(4), " ", mid.incPub(2)
echo onlyHere("reex"), " ", mid.onlyHere("q")
""")

p.new_file("tests/new/n593_tmpl_export_include.expected", "expected output for n593",
"""50 30
{reex} {q}
""")

p.new_file("tests/new/n593b_tmpl_cross_mod_err.nash", "type error inside imported template expansion names the template",
"""# expect-error: (in template 'badAdd')
import lib/m594_bad_helper
echo badAdd(1)
""")

p.new_file("tests/new/lib/m594_bad_helper.nash", "helper module with an untyped template that fails on mismatched types",
"""template badAdd*(x: untyped): untyped =
  x + "wrong"
""")

# n594: two modules exporting same-name templates: distinct types resolve cleanly, identical `untyped` signatures report ambiguity
p.new_file("tests/new/lib/m594_a.nash", "module A with typed and untyped templates",
"""template fmtVal*(x: int): string = "A-int:" & $x
template clash*(x: untyped): string = "A:" & $x
""")

p.new_file("tests/new/lib/m594_b.nash", "module B with typed and untyped templates",
"""template fmtVal*(x: string): string = "B-str:" & x
template clash*(x: untyped): string = "B:" & $x
""")

p.new_file("tests/new/n594_tmpl_cross_mod_overload.nash", "overloaded templates merged across two imported modules",
"""import lib/m594_a as ma
import lib/m594_b as mb

echo fmtVal(99), " ", fmtVal("hi")
echo ma.clash(1), " ", mb.clash(1)
""")

p.new_file("tests/new/n594_tmpl_cross_mod_overload.expected", "expected output for n594",
"""A-int:99 B-str:hi
A:1 B:1
""")

p.new_file("tests/new/n594b_tmpl_cross_mod_ambig_err.nash", "equal-signature templates from two modules report ambiguous call",
"""# expect-error: ambiguous call to template 'clash'
import lib/m594_a
import lib/m594_b
echo clash(1)
""")

# ---------------------------------------------------------------------------
# 6. Documentation updates (R8: ARCHITECTURE.md, docs/HISTORY.md, docs/STATUS.md, docs/roadmaps/25-templates.md)
# ---------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "bump revision to 148",
"""**Revision 147** (2026-12-19). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.""",
"""**Revision 148** (2026-12-19). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.""")

p.edit("docs/HISTORY.md", "append Rev 148 history entry for T5",
"""* **Rev 147** (2026-12-19), `docs-tmpl-4-green`: docs only. T4 (`tmpl-4-block-args` + `tmpl-4b-stmt-expand` + test fix `tmpl-4c-fix-n583b`) is green, reported by the maintainer: 509 passed, 0 failed, 0 skipped (500 + 9: n582, n583, n583b, n584, n585, n586, n586b, n587, n587b); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows). `tmpl-4b-stmt-expand` fixed n583 (`'return' cannot leave a block expression`) by expanding statement-position template calls (`of skExpr:` in 11, and trailing template calls of `skProc` / `ekLambda`) directly into `skGroup` (`tryExpandTemplateStmt`, 10) instead of `ekBlock{blkNoScope}`, with `stmtsTailType` / `tailValueKind` / `applyTailReturn` / `tailMismatch` + `coerceTailGroup` stepping into `skGroup`. T4 is the base of T5.""",
"""* **Rev 147** (2026-12-19), `docs-tmpl-4-green`: docs only. T4 (`tmpl-4-block-args` + `tmpl-4b-stmt-expand` + test fix `tmpl-4c-fix-n583b`) is green, reported by the maintainer: 509 passed, 0 failed, 0 skipped (500 + 9: n582, n583, n583b, n584, n585, n586, n586b, n587, n587b); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows). `tmpl-4b-stmt-expand` fixed n583 (`'return' cannot leave a block expression`) by expanding statement-position template calls (`of skExpr:` in 11, and trailing template calls of `skProc` / `ekLambda`) directly into `skGroup` (`tryExpandTemplateStmt`, 10) instead of `ekBlock{blkNoScope}`, with `stmtsTailType` / `tailValueKind` / `applyTailReturn` / `tailMismatch` + `coerceTailGroup` stepping into `skGroup`. T4 is the base of T5.
* **Rev 148** (2026-12-19), `tmpl-5-decl-modules` (roadmap 25, round T5; base `f0176d3` + T1..T4; NOT yet run by the maintainer): top-level declaration templates, overloading, proc+template coexistence and per-module template visibility. Hygiene (`scanTemplateDecls`, 10) treats `*`-exported declarations (`proc f*`, `var x*`) as `{.inject.}` so exported names are not renamed even without `{.dirty.}`; `promoteStarExports` (11) switches `curModule.hasStarExports` on and clears tentative earlier exports when a top-level template expansion introduces the module's first `*` marker. `ModuleInfo` (08) gets `ownTemplates` and `templates`, mirrored on `curModule` in `TcSnapshot` (21) together with `hasStarExports` and `curModule`'s type/generic tables; `visibleTemplates` / `collectModuleTemplates` (10), `bindImportItem` / `buildModuleExports` (11) enforce `*` export, `import`, `from ... import`, `except`, `from ... import nil`, `export`, `include`, and qualified calls (`m.f(...)`, `m.f:`, zero-arg `m.f`). Templates overload by `tmplSigKey` / `matchTemplateCand` / `pickTemplate` (same signature in the same module replaces the old definition; equal scores tie with `ambiguous call to template`), and `callWinsAsProc` lets a matching proc/generic proc win over a same-name template when `callBlkHi == 0` (D6). Tests n588-n594 + error variants n589b, n590b, n592b, n592c, n593b, n594b (13 new tests: expected 509 + 13 = 522 passed).""")

p.edit("docs/STATUS.md", "update work board state for T5",
"""| Nim-style templates: pragma syntax, `template` declaration and expansion, hygiene (`{.inject.}` `{.gensym.}` `{.dirty.}`), block arguments, declaration templates, REPL (patches `tmpl-1-pragma-syntax` ... `tmpl-6-repl-manual`; plan in section 25) | Claude (planned; any assistant) | dev-template (base `f0176d3`) | T1: 04 (hotspot), 06, 07; T2a: 04, 07, 08 (`TypeChecker`), 11, 15, 16, 21 (`TcSnapshot`); T2b: 10, 11; T3: 10, 19, 21; T4: 04, 07, 10, 11; T5: 08, 10, 11, 21; T6: 16, 17, 19, 21, 22, tools | plan delivered (rev 138); T1 `tmpl-1-pragma-syntax` done (rev 139, confirmed green at rev 140); T2a `tmpl-2a-declare-capture` done (rev 141, confirmed green at rev 142); T2b `tmpl-2b-expand` done (rev 143, confirmed green at rev 144); T3 `tmpl-3-hygiene` done (rev 145, confirmed green at rev 146: 500 tests); T4 `tmpl-4-block-args` done (rev 146, confirmed green at rev 147: 509 tests); state per round: 25.7 |""",
"""| Nim-style templates: pragma syntax, `template` declaration and expansion, hygiene (`{.inject.}` `{.gensym.}` `{.dirty.}`), block arguments, declaration templates, REPL (patches `tmpl-1-pragma-syntax` ... `tmpl-6-repl-manual`; plan in section 25) | Claude (planned; any assistant) | dev-template (base `f0176d3`) | T1: 04 (hotspot), 06, 07; T2a: 04, 07, 08 (`TypeChecker`), 11, 15, 16, 21 (`TcSnapshot`); T2b: 10, 11; T3: 10, 19, 21; T4: 04, 07, 10, 11; T5: 08, 10, 11, 21; T6: 16, 17, 19, 21, 22, tools | plan delivered (rev 138); T1 `tmpl-1-pragma-syntax` done (rev 139, confirmed green at rev 140); T2a `tmpl-2a-declare-capture` done (rev 141, confirmed green at rev 142); T2b `tmpl-2b-expand` done (rev 143, confirmed green at rev 144); T3 `tmpl-3-hygiene` done (rev 145, confirmed green at rev 146: 500 tests); T4 `tmpl-4-block-args` done (rev 146, confirmed green at rev 147: 509 tests); T5 `tmpl-5-decl-modules` delivered (rev 148, not yet run); state per round: 25.7 |""")

p.edit("docs/roadmaps/25-templates.md", "update D6, D8, 25.7 and 25.9 for T5",
"""* **D8 — One global registry, like generics.** `tc.templates` is global, filled when the `skProc` is checked, mirrored in `TcSnapshot` (`CONTRACT(TcSnapshot->TypeChecker)`). A template is visible from the point of its declaration to the end of the program regardless of imports, which is the known looseness of generics (15). T5 decides whether `*` / `import` / `export` / `from M import` filters apply to template names (the visibility gate would be `ModuleInfo`-based like `exportScope`); until then, two modules must not declare templates of the same name and a template of a module that was loaded is callable everywhere.""",
"""* **D8 — Per-module template tables (`ModuleInfo.ownTemplates` / `ModuleInfo.templates`, T5) plus `tc.templates`.** T5 decided in favour of full `ModuleInfo` visibility: `ownTemplates` holds every template declared or `include`d in a module, `templates` holds its exported (and `export`-forwarded) templates, and `visibleTemplates` / `collectModuleTemplates` (10) enforce `*` visibility, `import`, `from M import`, `import M except`, `from M import nil` and `m.tmpl` (including zero-arg `m.tmpl`). `tc.templates` stays as a fast non-empty guard and fallback, and `TcSnapshot` (21) mirrors both `tc.templates` and `curModule`'s template / declaration tables.""")

p.edit("docs/roadmaps/25-templates.md", "update 25.7 status board and 25.9 notes for T5",
"""| T5 | `tmpl-5-decl-modules` | not started | n588-n594 | |
| T6 | `tmpl-6-repl-manual` | not started | n595-n599 | |""",
"""| T5 | `tmpl-5-decl-modules` | delivered (rev 148; base `f0176d3` + T1..T4; not yet run) | n588-n594, n589b, n590b, n592b, n592c, n593b, n594b | 08 (`ModuleInfo` tables), 10 (overload + proc coexist + module lookup), 11 (`promoteStarExports` + module export/import), 21 (`TcSnapshot`); hand-off: 25.9 |
| T6 | `tmpl-6-repl-manual` | not started | n595-n599 | |""")

p.edit("docs/roadmaps/25-templates.md", "append T5 hand-off notes to 25.9",
"""Bonus for T5: a top-level template call is ALREADY expanded to `skGroup` at statement level! Check in T5 that `moduleHasStarExports` / `includedHasStarExports` and proc/template overloading (`e.callBlkHi > 0` only matches an `untyped` last parameter) interact cleanly with it.""",
"""Bonus for T5: a top-level template call is ALREADY expanded to `skGroup` at statement level! Check in T5 that `moduleHasStarExports` / `includedHasStarExports` and proc/template overloading (`e.callBlkHi > 0` only matches an `untyped` last parameter) interact cleanly with it.
* **T5 (rev 148, not yet run; expected 509 + 13 = 522 passed).** (1) Top-level declarations & `*`: statement-level expansion into `skGroup` (`tryExpandTemplateStmt`, 10) already checks declarations in the global context; `scanTemplateDecls` (10) now adds `"inject"` automatically whenever a `var`/`let`/`const` or `proc`/`func`/`iterator`/`converter` name in a template body has a `*` export marker (`{.gensym.}` still overrides if ever written), while local declarations without `*` stay hygienic unless `{.inject.}` or `{.dirty.}` is used. When a module has no explicit `*` in its parsed AST (`moduleHasStarExports` = false) and a top-level template expansion introduces the first `*` declaration, `promoteStarExports` (11) flips `curModule.hasStarExports = true` and clears tentative exports on earlier unmarked symbols/types/generics/templates of that module (n589, n589b). (2) Overloading & proc coexistence: `tmplSigKey` (10) keys parameters by `*` (`untyped`/`typed`) or resolved `$type`; re-declaring the same signature in the same module replaces the old template while keeping other overloads (n590). `matchTemplateCand` / `pickTemplate` score candidates (`+3` exact type, `+2` coerced type or `typed`, `+1` `untyped`, `-1` per unused default; equal top scores from distinct templates raise `ambiguous call to template`). `callWinsAsProc` (10) probes `userProcAccepts` on freshly parsed argument ASTs under `snapshotChecker` when `e.callBlkHi == 0`, so matching procs/generic procs beat a template of the same name without mutating `e` or `fnStack` on failure (n591). (3) Module visibility: `ModuleInfo.ownTemplates` and `ModuleInfo.templates` (08) + `visibleTemplates` / `collectModuleTemplates` (10) + `bindImportItem` / `buildModuleExports` (11) handle `template f*` vs private `template f`, `import`, `from ... import`, `except`, `import nil`, `export`, `include`, and `m.f` (paren, command, trailing `:`, and zero-arg `ekDot`). `TcSnapshot` (21) mirrors `curModule.ownTemplates`, `curModule.templates`, `curModule.hasStarExports`, `curModule.types`, `curModule.ownTypeNames`, `curModule.genericTypes`, and `curModule.genericProcs`. (4) Notes for T6 (`tmpl-6-repl-manual`): use `visibleTemplates(tc, name)` / `m.templates` (and `curModule.ownTemplates` for `:procs`) when adding template support to `19_completion.nim` (`moduleMemberNames`, `fromImportNames`, identifier completion) and `21_repl_engine.nim` (`inspectModule`, `inspectModuleMember`, `inspectSymbol`, `:procs`).""")

p.run()
