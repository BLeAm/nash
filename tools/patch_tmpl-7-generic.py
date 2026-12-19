#!/usr/bin/env python3
"""
Roadmap 25, round T7: `tmpl-7-generic`. Run from the repository root:
    python3 tools/patch_tmpl-7-generic.py --dry-run     then without the flag.

Generic templates: `template forEach[T](list: seq[T], body: untyped) = ...`, called as `forEach(xs): ...` (T is inferred from a typed
argument) or `forEach[int](xs): ...` (T given). Parser (07): the `[T, U]` after the name is stored in `Stmt.procTmplGenerics` (04)
instead of the error `generic templates are not supported yet`. Checker (10): `T` is bound as an ordinary type name for the whole
expansion (pick, argument checks, expansion check, result type), exactly like the instantiation of a generic proc binds it. The body is
NOT substituted. REPL (21): `?name` / `:procs` print `template f[T](...)`. Manual (22) and docs. No VM change.

base: branch dev-template, T1..T6 applied (ARCHITECTURE.md rev 152).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-7-generic",
          title="generic templates template f[T](xs: seq[T], ...), f[int](x); tests n600-n609, manual, docs",
          requires=["docs-t6-confirm"])

# ----------------------------------------------------------------------------------------------------------------------
# 04_types_ast.nim: one field
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/04_types_ast.nim", "04: Stmt.procTmplGenerics",
'''      procTemplateId: int         # index into the parser's `templateSources`: the tokens of the body (after the `=`)
''',
'''      procTemplateId: int         # index into the parser's `templateSources`: the tokens of the body (after the `=`)
      procTmplGenerics: seq[string]   # `template f[T, U](...)` (07, T7): the type parameter names; NOT `procGenericNames` (that one means "generic proc, not code")
''')

# ----------------------------------------------------------------------------------------------------------------------
# 07_parser.nim: parse [T, U] of a template, no constraints
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/07_parser.nim", "07: no error for `template f[`",
'''    if isTmplDecl and p.cur.kind == tokLBracket:
      cfail("ParseError", "generic templates are not supported yet", ln, p.file)
    var gNames: seq[string]
''',
'''    var gNames: seq[string]
''')

p.edit("src/07_parser.nim", "07: a template keeps its type parameter names apart from a generic proc",
'''      discard p.expect(tokRBracket, "Expected ']' after the generic parameters")
    # `template f = ...` and `template f: untyped = ...` have no parameter list (D4)
''',
'''      discard p.expect(tokRBracket, "Expected ']' after the generic parameters")
    # T7 (D14): the names of a generic template go to `procTmplGenerics`; `procGenericNames` stays empty (11, 15, 21 read it as "a generic
    # proc, not code") and no `genericSources` entry is made. A constraint (`[T: SomeInteger]`) is not supported.
    var tmplGen: seq[string]
    if isTmplDecl and gNames.len > 0:
      for i in 0 ..< gNames.len:
        if i < gCons.len and gCons[i].len > 0:
          cfail("ParseError", "generic template parameter '" & gNames[i] & "' cannot have a constraint (not supported yet)", ln, p.file)
        for j in 0 ..< i:
          if gNames[j] == gNames[i]:
            cfail("ParseError", "Duplicate generic parameter '" & gNames[i] & "' in template '" & name & "'", ln, p.file)
      tmplGen = gNames
      gNames = @[]
    # `template f = ...` and `template f: untyped = ...` have no parameter list (D4)
''')

p.edit("src/07_parser.nim", "07: store procTmplGenerics",
'''                procTemplateId: tmplId)''',
'''                procTemplateId: tmplId, procTmplGenerics: tmplGen)''')

# ----------------------------------------------------------------------------------------------------------------------
# 10_typechecker_expr.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/10_typechecker_expr.nim", "10: tmplSigKey / tmplSigStr know generic templates",
'''proc tmplSigKey(tc: TypeChecker, s: Stmt): string =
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
  result = t.procName & "(" & parts.join(", ") & ")"
''',
'''# T7: the text of a parameter type that needs no type resolution (the type of a generic template mentions `T`, which means nothing
# outside a call). The names in `gnames` are written as `$0`, `$1`, ... so that `[T](x: seq[T])` and `[U](x: seq[U])` have one key.
proc tmplTypeNodeText(tn: TypeNode, gnames: seq[string]): string =
  if tn.isNil: return "untyped"
  case tn.kind
  of tnNamed:
    var gi = -1
    if tn.tnModule.len == 0 and tn.tnArgs.len == 0:
      for k in 0 ..< gnames.len:
        if gnames[k] == tn.tnName: gi = k
    if gi >= 0:
      result = "$" & $gi
    else:
      result = (if tn.tnModule.len > 0: tn.tnModule & "." else: "") & tn.tnName
      if tn.tnArgs.len > 0:
        var a: seq[string]
        for x in tn.tnArgs: a.add(tmplTypeNodeText(x, gnames))
        result.add("[" & a.join(", ") & "]")
  of tnSeq:
    result = "seq[" & tmplTypeNodeText(tn.tnSeqElem, gnames) & "]"
  of tnTable:
    result = "Table[" & tmplTypeNodeText(tn.tnTabKey, gnames) & ", " & tmplTypeNodeText(tn.tnTabVal, gnames) & "]"
  of tnTuple:
    var a: seq[string]
    for f in tn.tnTupFields: a.add((if f.name.len > 0: f.name & ": " else: "") & tmplTypeNodeText(f.typ, gnames))
    result = "tuple[" & a.join(", ") & "]"
  of tnProc:
    var a: seq[string]
    for f in tn.tnProcParams: a.add((if f.isVar: "var " else: "") & tmplTypeNodeText(f.typ, gnames))
    result = "proc(" & a.join(", ") & ")"
    if not tn.tnProcRet.isNil and not (tn.tnProcRet.kind == tnNamed and tn.tnProcRet.tnName == "void"):
      result.add(": " & tmplTypeNodeText(tn.tnProcRet, gnames))
  of tnEnum: result = "enum"
  of tnObject: result = "object"
  if tn.isRef: result = "ref " & result

proc tmplSigKey(tc: TypeChecker, s: Stmt): string =
  for p in s.procParams:
    let tn = tmplTypeName(p)
    if tn in ["untyped", "typed"]:
      result.add("*;")
    elif s.procTmplGenerics.len > 0:
      result.add(tmplTypeNodeText(p.typ, s.procTmplGenerics) & ";")
    else:
      try: result.add($tc.resolveType(p.typ) & ";")
      except NashCompileError: result.add(tn & ";")

proc tmplSigStr(tc: TypeChecker, t: Stmt): string =
  var parts: seq[string]
  for p in t.procParams:
    var tn = tmplTypeName(p)
    if tn.len == 0:
      if t.procTmplGenerics.len > 0:
        tn = tmplTypeNodeText(p.typ, @[])
      else:
        try: tn = $tc.resolveType(p.typ)
        except NashCompileError: tn = "?"
    var s = p.name & ": " & tn
    if p.defaultSrc.len > 0: s &= " = " & p.defaultSrc
    parts.add(s)
  result = t.procName & (if t.procTmplGenerics.len > 0: "[" & t.procTmplGenerics.join(", ") & "]" else: "") &
           "(" & parts.join(", ") & ")"
''')

p.edit("src/10_typechecker_expr.nim", "10: T7 block (generic template inference and binding) before matchTemplateCand",
'''# Scores template candidate `t` against `args` without side effects on the call node: returns (matches, score).
''',
'''# ==============================================================================
# Section 25, round T7 (D14): generic templates `template f[T](xs: seq[T], body: untyped)`.
# The type parameters are NOT substituted into the body: while a call is picked, its arguments checked and its expansion checked, the
# names are bound as ordinary type names (`bindTypeParams`, as the instantiation of a generic proc does), so `T` in a parameter type,
# in the result type and in the body is the real type. Each name is inferred from the non-`untyped` arguments whose declared type
# mentions it (`unifyTypeNode`, the unifier of generic procs) or given as `f[int](x)`.
# ==============================================================================
type
  TmplGen = object
    names: seq[string]
    saved: seq[NType]

# Does the type node mention one of the generic parameter `names`?
proc tmplMentions(tn: TypeNode, names: seq[string]): bool =
  if tn.isNil: return false
  case tn.kind
  of tnNamed:
    if tn.tnModule.len == 0 and tn.tnArgs.len == 0:
      for n in names:
        if n == tn.tnName: return true
    for a in tn.tnArgs:
      if tmplMentions(a, names): return true
  of tnSeq:
    return tmplMentions(tn.tnSeqElem, names)
  of tnTable:
    return tmplMentions(tn.tnTabKey, names) or tmplMentions(tn.tnTabVal, names)
  of tnTuple:
    for f in tn.tnTupFields:
      if tmplMentions(f.typ, names): return true
  of tnProc:
    for f in tn.tnProcParams:
      if tmplMentions(f.typ, names): return true
    return tmplMentions(tn.tnProcRet, names)
  else: discard
  false

# Maps the call `args` onto the parameters of `t` the way `matchTemplateCand` does: (fits, token lists, given, block).
proc tmplMapArgs(t: Stmt, args: seq[TmplArg]): (bool, seq[seq[Token]], seq[bool], seq[bool]) =
  let np = t.procParams.len
  var got = newSeq[seq[Token]](np)
  var has = newSeq[bool](np)
  var blk = newSeq[bool](np)
  var pos = 0
  for a in args:
    var idx = -1
    if a.isBlock:
      if np == 0 or has[np - 1]: return (false, got, has, blk)
      idx = (if pos < np - 1: np - 1 else: pos)
      pos = idx + 1
    elif a.name.len == 0:
      if pos >= np: return (false, got, has, blk)
      idx = pos
      inc pos
    else:
      for i in 0 ..< np:
        if t.procParams[i].name == a.name: idx = i
      if idx < 0: return (false, got, has, blk)
    if has[idx]: return (false, got, has, blk)
    got[idx] = a.toks
    blk[idx] = a.isBlock
    has[idx] = true
  (true, got, has, blk)

# The types of the type parameters of generic template `t` for a call. `explicit` are the `[int]` of `f[int](x)`. Raises a TypeError when a
# name cannot be inferred or an argument does not fit; returns @[] for a non-generic template and for a call whose arguments do not
# map onto the parameters (the arity error is reported by `expandTemplateStmts`).
proc tmplInferGenerics(tc: TypeChecker, t: Stmt, args: seq[TmplArg], explicit: seq[NType], ln: int): seq[NType] =
  let names = t.procTmplGenerics
  if names.len == 0: return
  if explicit.len > names.len:
    cfail("TypeError", "template '" & t.procName & "' takes " & $names.len & " type argument(s), the call gives " & $explicit.len,
          ln, tc.curFile)
  var binds = initTable[string, NType]()
  for i in 0 ..< explicit.len: binds[names[i]] = explicit[i]
  let (fits, got, has, blk) = tmplMapArgs(t, args)
  if not fits: return
  for i in 0 ..< t.procParams.len:
    if not has[i] or blk[i]: continue
    let p = t.procParams[i]
    if not tmplMentions(p.typ, names): continue
    var at: NType = nil
    let snap = tc.snapshotChecker()
    try:
      let ax = parseExprTokens(got[i], tc.curFile, ln)
      at = tc.checkExpr(ax)
    finally:
      tc.restoreChecker(snap)
    if at.isNil or at.kind in {tkNil, tkVoid}: continue
    if not tc.unifyTypeNode(p.typ, at, names, binds):
      cfail("TypeError", "template '" & t.procName & "': argument '" & p.name & "' has type " & $at &
            ", which does not fit " & tmplTypeNodeText(p.typ, @[]), ln, tc.curFile)
  for n in names:
    if n notin binds:
      cfail("TypeError", "template '" & t.procName & "': cannot infer type parameter '" & n &
            "' from the arguments (a typed argument fixes it; or write " & t.procName & "[...](...))", ln, tc.curFile)
    result.add(binds[n])

# Binds the type parameters of `t` for this call (nothing for a non-generic template). Every bind needs a matching
# `unbindTemplateGenerics` in a `finally`.
proc bindTemplateGenerics(tc: TypeChecker, t: Stmt, args: seq[TmplArg], explicit: seq[NType], ln: int): TmplGen =
  if t.procTmplGenerics.len == 0: return
  let types = tc.tmplInferGenerics(t, args, explicit, ln)
  if types.len != t.procTmplGenerics.len: return
  result.names = t.procTmplGenerics
  result.saved = tc.bindTypeParams(result.names, types)

proc unbindTemplateGenerics(tc: TypeChecker, g: TmplGen) =
  if g.names.len > 0: tc.unbindTypeParams(g.names, g.saved)

# The `[int, string]` of a call written `f[int, string](x)` (the callee is an index expression); @[] for every other call.
proc tmplExplicitTypes(tc: TypeChecker, e: Expr): seq[NType] =
  if e.kind == ekCall and not e.callTarget.isNil and e.callTarget.kind == ekIndex:
    result = tc.typeArgsFromExpr(e.callTarget.idxExpr)

# Scores template candidate `t` against `args` without side effects on the call node: returns (matches, score).
''')

p.edit("src/10_typechecker_expr.nim", "10: matchTemplateCand binds the type parameters while it scores",
'''proc matchTemplateCand(tc: TypeChecker, t: Stmt, args: seq[TmplArg], ln: int): (bool, int) =
  let np = t.procParams.len
''',
'''proc matchTemplateCand(tc: TypeChecker, t: Stmt, args: seq[TmplArg], ln: int, explicit: seq[NType] = @[]): (bool, int) =
  var gen: TmplGen
  if t.procTmplGenerics.len > 0:
    try: gen = tc.bindTemplateGenerics(t, args, explicit, ln)
    except NashCompileError: return (false, 0)
  defer: tc.unbindTemplateGenerics(gen)
  let np = t.procParams.len
''')

p.edit("src/10_typechecker_expr.nim", "10: a generic candidate scores one less than an equal plain one",
'''  (true, score)

# Chooses the best template overload from `cands` for `args`''',
'''  if t.procTmplGenerics.len > 0: dec score       # T7: the plain template wins a tie, as in Nim
  (true, score)

# Chooses the best template overload from `cands` for `args`''')

p.edit("src/10_typechecker_expr.nim", "10: pickTemplate takes the explicit type arguments",
'''proc pickTemplate(tc: TypeChecker, cands: seq[Stmt], name: string, args: seq[TmplArg], ln: int): Stmt =''',
'''proc pickTemplate(tc: TypeChecker, cands: seq[Stmt], name: string, args: seq[TmplArg], ln: int, explicit: seq[NType] = @[]): Stmt =''')

p.edit("src/10_typechecker_expr.nim", "10: pickTemplate passes them on",
'''    let (ok, sc) = tc.matchTemplateCand(c, args, ln)''',
'''    let (ok, sc) = tc.matchTemplateCand(c, args, ln, explicit)''')

p.edit("src/10_typechecker_expr.nim", "10: expandTemplate binds the type parameters",
'''proc expandTemplate(tc: TypeChecker, e: Expr, cands: seq[Stmt], name: string, args: seq[TmplArg]) =
  let ln = e.line
  let t = tc.pickTemplate(cands, name, args, ln)
  inc tc.tmplDepth
  try:
    let stmts = tc.expandTemplateStmts(t, name, args, ln)
''',
'''proc expandTemplate(tc: TypeChecker, e: Expr, cands: seq[Stmt], name: string, args: seq[TmplArg]) =
  let ln = e.line
  let explicit = tc.tmplExplicitTypes(e)
  let t = tc.pickTemplate(cands, name, args, ln, explicit)
  inc tc.tmplDepth
  var gen: TmplGen
  try:
    gen = tc.bindTemplateGenerics(t, args, explicit, ln)
    let stmts = tc.expandTemplateStmts(t, name, args, ln)
''')

p.edit("src/10_typechecker_expr.nim", "10: expandTemplate unbinds",
'''    raise
  finally:
    dec tc.tmplDepth

# D6 + T5: resolves the callee''',
'''    raise
  finally:
    tc.unbindTemplateGenerics(gen)
    dec tc.tmplDepth

# D6 + T5: resolves the callee''')

p.edit("src/10_typechecker_expr.nim", "10: templateCallee knows `f[int](x)`",
'''    let cands = tc.visibleTemplates(ct.dotField)
    if cands.len > 0 and not tc.callWinsAsProc(e, ct.dotField, true, @[]):
      return (ct.dotField, true, cands)
  result = ("", false, @[])''',
'''    let cands = tc.visibleTemplates(ct.dotField)
    if cands.len > 0 and not tc.callWinsAsProc(e, ct.dotField, true, @[]):
      return (ct.dotField, true, cands)
  elif ct.kind == ekIndex and ct.idxTarget.kind == ekIdent:
    # T7: `f[int](x)` gives the type arguments of a generic template (an unqualified name only)
    let gn = ct.idxTarget.identName
    let (gok, ginfo) = tc.scope.lookupSym(gn)
    if not (gok and not ginfo.isGlobal):
      var gcs: seq[Stmt]
      for c in tc.visibleTemplates(gn):
        if c.procTmplGenerics.len > 0: gcs.add(c)
      if gcs.len > 0: return (gn, false, gcs)
  result = ("", false, @[])''')

p.edit("src/10_typechecker_expr.nim", "10: callTemplateArgs steps over the [int] before the (",
'''  let nameIdx = (if isParen: argLo - 2 else: argLo - 1)
  if nameIdx < 0 or sl[nameIdx].kind != tokIdent:
    cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
''',
'''  var nameIdx = (if isParen: argLo - 2 else: argLo - 1)
  if nameIdx > 0 and sl[nameIdx].kind == tokRBracket:
    # T7: `f[int](x)`: step back over the explicit type arguments to the template name
    var depth = 0
    var k = nameIdx
    while k >= 0:
      if sl[k].kind == tokRBracket: inc depth
      elif sl[k].kind == tokLBracket:
        dec depth
        if depth == 0: break
      dec k
    nameIdx = k - 1
  if nameIdx < 0 or sl[nameIdx].kind != tokIdent:
    cfail("TypeError", "cannot expand template '" & name & "' here: malformed call tokens", e.line, tc.curFile)
''')

p.edit("src/10_typechecker_expr.nim", "10: tryExpandTemplateStmt binds the type parameters",
'''  let ln = e.line
  let t = tc.pickTemplate(cands, name, args, ln)
  if tc.tmplDepth >= MaxTemplateDepth:
    cfail("TypeError", "template expansion too deep (recursive template '" & name & "'?)", ln, tc.curFile)
  inc tc.tmplDepth
  try:
    let stmts = tc.expandTemplateStmts(t, name, args, ln)
    s[] = Stmt(line: ln, kind: skGroup, grpStmts: stmts)[]
''',
'''  let ln = e.line
  let explicit = tc.tmplExplicitTypes(e)
  let t = tc.pickTemplate(cands, name, args, ln, explicit)
  if tc.tmplDepth >= MaxTemplateDepth:
    cfail("TypeError", "template expansion too deep (recursive template '" & name & "'?)", ln, tc.curFile)
  inc tc.tmplDepth
  var gen: TmplGen
  try:
    gen = tc.bindTemplateGenerics(t, args, explicit, ln)
    let stmts = tc.expandTemplateStmts(t, name, args, ln)
    s[] = Stmt(line: ln, kind: skGroup, grpStmts: stmts)[]
''')

p.edit("src/10_typechecker_expr.nim", "10: tryExpandTemplateStmt unbinds",
'''  finally:
    dec tc.tmplDepth
  true
''',
'''  finally:
    tc.unbindTemplateGenerics(gen)
    dec tc.tmplDepth
  true
''')

# ----------------------------------------------------------------------------------------------------------------------
# 21_repl_engine.nim: `?name` and `:procs` print the type parameters
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/21_repl_engine.nim", "21: templateSigStr prints [T]",
'''  result = "template " & procDeclName(name) & "(" & ps.join(", ") & ")"
''',
'''  result = "template " & procDeclName(name) & (if s.procTmplGenerics.len > 0: "[" & s.procTmplGenerics.join(", ") & "]" else: "") &
           "(" & ps.join(", ") & ")"
''')

# ----------------------------------------------------------------------------------------------------------------------
# 22_pager_manual.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/22_pager_manual.nim", "22: generic templates in the Templates part",
'''  parameter receives (statement position only, no `do:`).
''',
'''  parameter receives (statement position only, no `do:`).
  Generic: `template each[T](xs: seq[T], body: untyped)` binds T from a
  typed argument (each(nums): with nums: seq[int] gives T = int) or from
  each[int](nums): . T can be used in the other parameter types, in the
  result type and in the body. No constraint ([T: SomeInteger]).
''')

p.edit("src/22_pager_manual.nim", "22: limits of generic templates",
'''  static, `when` in a body, varargs[untyped], typedesc parameter, generic
  template (template f[T]) or template operator: each is an error. A
''',
'''  static, `when` in a body, varargs[untyped], typedesc parameter or
  template operator: each is an error. A generic template takes no
  constraint, and T is fixed by a typed argument or f[int](x) only (not by
  an untyped one or the result type); f[int](x) works for a plain name,
  not m.f[int](x). A
''')

# ----------------------------------------------------------------------------------------------------------------------
# tests (tests/new: .nash + .expected or an `# expect-error:` header; REPL transcripts in tests/repl)
# ----------------------------------------------------------------------------------------------------------------------
p.new_file("tests/new/n600_tmpl_generic_foreach.nash", "n600: forEach[T] binds T from a seq argument, trailing block, {.inject.}",
'''template forEach[T](list: seq[T], body: untyped) =
  for i in 0..<list.len:
    var it {.inject.} = list[i]
    body

let nums = @[1, 2, 3]
forEach(nums):
  echo it * 10
let words = @["a", "bc"]
forEach(words):
  echo it & "!"
''')
p.new_file("tests/new/n600_tmpl_generic_foreach.expected", "n600 expected",
'''10
20
30
a!
bc!
''')

p.new_file("tests/new/n601_tmpl_generic_result.nash", "n601: T in the result type, one expression body",
'''template head[T](xs: seq[T]): T = xs[0]
template pick[T](a: T, b: T): T = a

echo head(@[7, 8])
echo head(@["x", "y"])
echo pick(1, 2)
echo pick("p", "q")
''')
p.new_file("tests/new/n601_tmpl_generic_result.expected", "n601 expected",
'''7
x
1
p
''')

p.new_file("tests/new/n602_tmpl_generic_dirty_decl.nash", "n602: T in a declaration of the caller's scope ({.dirty.})",
'''template declList[T](name: untyped, proto: T) {.dirty.} =
  var name: seq[T] = @[]
  name.add(proto)

declList(xs, 5)
echo xs.len
echo xs[0]
declList(ys, "q")
echo ys.len
echo ys[0]
''')
p.new_file("tests/new/n602_tmpl_generic_dirty_decl.expected", "n602 expected",
'''1
5
1
q
''')

p.new_file("tests/new/n603_tmpl_generic_explicit.nash", "n603: f[int](x) gives T, T is the type of a declaration",
'''template mkVar[T](name: untyped) {.dirty.} =
  var name: T

mkVar[int](a)
mkVar[string](b)
a = 3
b = "hi"
echo a
echo b
''')
p.new_file("tests/new/n603_tmpl_generic_explicit.expected", "n603 expected",
'''3
hi
''')

p.new_file("tests/new/n604_tmpl_generic_cannot_infer.nash", "n604: error, T is fixed by no typed argument",
'''# expect-error: cannot infer type parameter 'T'
template bad[T](x: untyped): untyped = x
echo bad(1)
''')

p.new_file("tests/new/n605_tmpl_generic_mismatch.nash", "n605: error, the second argument does not fit the T bound by the first",
'''# expect-error: does not fit T
template pick[T](a: T, b: T): T = a
echo pick(1, "x")
''')

p.new_file("tests/new/n606_tmpl_generic_constraint.nash", "n606: error, a constraint is not supported",
'''# expect-error: cannot have a constraint
template f[T: SomeInteger](x: T) =
  discard x
f(1)
''')

p.new_file("tests/new/n607_tmpl_generic_overload.nash", "n607: a plain template beats a generic one, the generic one serves the rest",
'''template show[T](x: T) =
  echo "generic ", x

template show(x: int) =
  echo "int ", x

show(1)
show("s")
''')
p.new_file("tests/new/n607_tmpl_generic_overload.expected", "n607 expected",
'''int 1
generic s
''')

p.new_file("tests/repl/n608_tmpl_generic_repl.repl", "n608: ?name shows [T], a call infers T",
'''echo "== generic"
template pick[T](a: T, b: T): T = a
?pick
echo pick(1, 2)
echo "== end"
''')
p.new_file("tests/repl/n608_tmpl_generic_repl.expected", "n608 expected",
'''~== generic
~Template: && pick
~Signature: && template pick[T](a: T, b: T): T
~1
~== end
''')

p.new_file("tests/new/n609_tmpl_generic_too_many_type_args.nash", "n609: error, more type arguments than parameters",
'''# expect-error: takes 1 type argument(s), the call gives 2
template pick[T](a: T, b: T): T = a
echo pick[int, string](1, 2)
''')

# ----------------------------------------------------------------------------------------------------------------------
# docs
# ----------------------------------------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "docs: revision 153",
'''**Revision 152** (2026-12-20).''',
'''**Revision 153** (2026-12-20).''')

p.edit("ARCHITECTURE.md", "docs 13: T7 note",
'''`?` of a template found only through `x.name`.''',
'''`?` of a template found only through `x.name`.
* Done (rev 153, section 25 round T7): generic templates in the REPL. `?name` and `:procs` print `template f[T](xs: seq[T], ...)` (`templateSigStr`, 21: the names are `Stmt.procTmplGenerics`). Nothing else in the REPL changed: Tab, the highlighter and `?alias` work on names.''')

p.edit("docs/HISTORY.md", "docs: history entry rev 153",
'''(literals, coloured by 17 on their own). Test n596c.''',
'''(literals, coloured by 17 on their own). Test n596c.
* **Rev 153** (2026-12-20), `tmpl-7-generic` (roadmap 25, round T7; base `f0176d3` + T1..T6; NOT yet run by the maintainer): generic templates `template forEach[T](list: seq[T], body: untyped)`. 07 parses `[T, U]` into `Stmt.procTmplGenerics` (04) instead of the error `generic templates are not supported yet` (a constraint `[T: SomeInteger]` is a ParseError). 10: `T` is inferred from the typed arguments whose parameter type mentions it (`unifyTypeNode`) or given as `f[int](x)`, and is bound as an ordinary type name for the pick, the argument checks, the expansion and the result type (`bindTypeParams`); the body is not substituted. A generic candidate scores one less than a plain one. 21: `?name` / `:procs` print `template f[T](...)`. Manual (22) section 6 and 13. Tests n600-n609. No VM change.''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.1: generic templates are no longer a non-goal",
'''generic templates (`template f[T](...)`), template operators''',
'''template operators''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.1: sentence after the non-goals",
'''Some can be added later as their own round.''',
'''Some can be added later as their own round. Generic templates were added in round T7 (rev 153, D14).''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.4: generic row",
'''| `?name`, `:procs`, Tab completion, highlighting, manual | yes | T6 |''',
'''| `?name`, `:procs`, Tab completion, highlighting, manual | yes | T6 |
| generic template `template f[T](xs: seq[T], body: untyped)`, `f[int](x)` | yes: `T` from a typed argument or given; no constraint | T7 |''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.4: not supported row",
'''`typedesc`, generic templates, template operators, `when` in a body''',
'''`typedesc`, template operators, `when` in a body''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.3: D14",
'''**Questions for the maintainer** (answer in the task brief''',
'''* **D14 — Generic templates (round T7, rev 153).** `template f[T, U](params)`: the names are kept in `Stmt.procTmplGenerics`, NOT in `procGenericNames` (11, 15 and 21 read that one as "a generic proc, not code"), and no `genericSources` entry is made. At a call, `tmplInferGenerics` (10) infers each name from the non-`untyped` arguments whose declared type mentions it (the argument is checked on its own like `checkTemplateArg`, then `unifyTypeNode`, the unifier of generic procs) or takes it from `f[int](x)`; `bindTemplateGenerics` then binds the names as ordinary type names (`bindTypeParams`) for the overload pick, the argument checks, the expansion check and the result-type check, and `unbindTemplateGenerics` removes them in a `finally`. The body is NOT substituted: `T` resolves through the bound name, so every type works (proc types, user types, generic objects). No constraint (`[T: SomeInteger]` is a ParseError); a name that no typed argument fixes is an error (`cannot infer type parameter`); a generic candidate scores one less than an equal plain one (as in Nim); the signature key writes the names as `$0`, `$1` so `[T](x: seq[T])` and `[U](x: seq[U])` are one signature.

**Questions for the maintainer** (answer in the task brief''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.5: T7 round",
'''* **After every green run:**''',
'''* **T7 — `tmpl-7-generic` (medium; added after T6).** D14. Parser: `[T, U]` after the template name (04: `procTmplGenerics`). Checker (10): inference, binding, `f[int](x)`, scoring, the signature key. REPL (21): `?name` / `:procs`. Manual (22). Tests `n600`-`n609`. **Files:** 04, 07, 10, 21, 22 (the current ones), ARCHITECTURE.md, this file.
* **After every green run:**''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.7: T7 row",
'''hand-off: 25.9 |

### 25.8 How to continue in a fresh chat (hand-off)''',
'''hand-off: 25.9 |
| T7 | `tmpl-7-generic` | delivered (rev 153, base `f0176d3` + T1..T6); NOT yet run by the maintainer | n600-n607, n609 (tests/new), n608 (REPL transcript) | 04 (`procTmplGenerics`), 07, 10, 21, 22, docs; hand-off: 25.9 |

### 25.8 How to continue in a fresh chat (hand-off)''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.9: T7 notes",
'''Still by hand only: the `Docstring:` line of `?name` for a template.''',
'''Still by hand only: the `Docstring:` line of `?name` for a template.
* **T7 (rev 153; NOT yet run by the maintainer).** (1) Where: 04 (one field), 07 (the header of `template`, the `tokProc` branch of `parseStmt`), 10 (`tmplTypeNodeText`, `tmplSigKey`, `tmplSigStr`, the T7 block before `matchTemplateCand`: `TmplGen`, `tmplMentions`, `tmplMapArgs`, `tmplInferGenerics`, `bindTemplateGenerics`, `unbindTemplateGenerics`, `tmplExplicitTypes`; changed: `matchTemplateCand`, `pickTemplate`, `expandTemplate`, `templateCallee`, `callTemplateArgs`, `tryExpandTemplateStmt`), 21 (`templateSigStr`), 22. (2) How it works: see D14. `T` stays in the body tokens and resolves through `tc.types` while the expansion is checked; a type named like the parameter is shadowed during that time (a caller's own type `T` in a pasted argument would resolve to the bound one). (3) Assumptions NOT verified in the sources (08 and 11 were not in the pack): 11 does not resolve the parameter types of a template at its declaration (a failure there would be `Unknown type 'T'` on the declaration line: send the `skProc` template branch of 11); `snapshotChecker` / `restoreChecker` keep `tc.types` as it is when the snapshot is taken (the binding is made before the probes in `matchTemplateCand`, and the inference probes run before the binding); `parseExprTokens(toks, file, line)` of a token list that came from a call with explicit type arguments records spans like any other stream. (4) The test numbers `n600`-`n609` were chosen because nothing in the docs uses them: check `ls tests/new | grep n6` before applying. The `# expect-error:` texts are substrings of the messages written in 10 and 07. (5) Not supported, each an error or a plain "no template": a constraint `[T: SomeInteger]`; `m.f[int](x)` and `x.f[int]()`; `f[int]` as a command call (`f[int] x`); `T` fixed only by an `untyped` argument, by a default value or by the result type (use `f[int](x)`). An explicit call whose name is also a proc does not compare the proc first (`callWinsAsProc` cannot read the tokens of an indexed callee). (6) A generic template that is exported (`template f*[T]`) goes through the same tables as any template; no test (a helper module under `tests/new/lib/` would be the n610 candidate).''')

p.edit("docs/DECISIONS.md", "docs 17: D14 row",
'''`true` / `false` stay out, 17 colours them as literals) |''',
'''`true` / `false` stay out, 17 colours them as literals) |
| (rev 153, section 25 round T7, D14) A generic template keeps its type parameter names in `Stmt.procTmplGenerics`; at a call they are inferred from typed arguments (`unifyTypeNode`) or given as `f[int](x)` and bound as ordinary type names while the call is picked, its arguments checked and its expansion checked; the body is not substituted | the checker already binds type parameters this way for generic procs (`bindTypeParams`), so every type works and no printing of a type back to source is needed; `procGenericNames` is read by 11, 15 and 21 as "generic proc, not code", so reusing it would hide the template | a caller's own type with the name of the parameter is shadowed during the expansion; no constraints; `T` cannot be fixed by an `untyped` argument or by the result type |''')

p.edit("docs/LIMITATIONS.md", "docs 15: generic templates",
'''`typedesc` parameters, generic templates (`template f[T]`), template operators, `do:` blocks.''',
'''`typedesc` parameters, template operators, `do:` blocks. Generic templates (`template f[T](xs: seq[T], ...)`, rev 153) take no constraint (`[T: SomeInteger]` is a ParseError); `T` is fixed by a typed argument or by `f[int](x)` only (not by an `untyped` argument, a default value or the result type); `f[int](x)` works for an unqualified name (not `m.f[int](x)`, `x.f[int]()` or `f[int] x`); a type of the caller with the name of the parameter is shadowed during the expansion.''')

p.edit("docs/FEATURE_NOTES.md", "docs 8: generic templates",
'''`typedesc`, generic templates, template operators, `do:` blocks.''',
'''`typedesc`, template operators, `do:` blocks. Generic templates (rev 153, round T7): `template forEach[T](list: seq[T], body: untyped)`; `T` is inferred from the typed arguments or given as `forEach[int](xs): ...`, bound as a type name for the expansion (the body is not substituted), no constraints.''')

p.edit("docs/TESTING.md", "docs 12: n600-n609",
'''(words that `NashKeywords` gained in rev 152)''',
'''(words that `NashKeywords` gained in rev 152). n600-n609 (round T7, generic templates; expected output written by hand): n600 `forEach[T]` with a trailing block and `{.inject.}` over a `seq[int]` and a `seq[string]`, n601 `T` in the result type, n602 `T` in a `{.dirty.}` declaration, n603 `mkVar[int](a)` (explicit type argument), n604-n606 and n609 are error tests (cannot infer, argument does not fit, constraint, too many type arguments), n607 a plain template beats a generic one, n608 REPL transcript (`?pick` shows `[T]`)''')

p.run()
