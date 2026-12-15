#!/usr/bin/env python3
"""
Generic procs: declaration-time name check + correct redefinition (REPL).

Fixes two problems seen in the REPL:
  1. `proc e[T]() = echo i` was accepted (the body is only checked when the proc is instantiated), an ordinary proc reports
     `Undeclared identifier 'i'` at once. Now a conservative walk of the body reports undeclared identifiers (values only) at the
     declaration. Type errors still wait for the instantiation.
  2. Declaring a generic proc again appended a second template (`?e` showed 2 templates and the OLD one was used) and the instances
     made from the old template stayed in the scope and won the overload tie (the old body kept running). Now a template with the
     same signature (type parameters renamed by position) replaces the old one and the old instances are dropped.

Behaviour changes (R5):
  * a generic proc that uses a name which is not declared when the proc is DECLARED (e.g. a global declared later) is now a
    TypeError at the declaration, like an ordinary proc; before, it worked if the name existed when the proc was instantiated;
  * a second generic proc with the same signature in the same module replaces the first (templates no longer accumulate).

Files: src/04_types_ast.nim (Stmt.procInst), src/10_typechecker_expr.nim (instantiateGenericProc records the instance),
src/11_typechecker_stmt.nim (helpers + skProc branch), tests/new/n900..n902, tests/repl/n903.
Docs to update after applying (R8): ARCHITECTURE section 6.4 ("Generic procs ... are only stored as templates") and section 10 item 8.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-generic-decl-check",
          title="generic procs: check names at the declaration, replace a redefined template and its instances",
          requires=[])

# base commit seen by the author: 8c4937f (master)

p.edit('src/04_types_ast.nim', 'Stmt (skProc): remember the instances made from a generic template',
"""      procDoc: string             # doc string (cleaned), empty when the proc has none; see the rule at the `tokProc` branch of parseStmt (07)
    of skTry:
""",
"""      procDoc: string             # doc string (cleaned), empty when the proc has none; see the rule at the `tokProc` branch of parseStmt (07)
      procInst: seq[tuple[slot: int, key: string]]   # generic template: its instances (global slot, sigKey); see dropGenericInstances (11)
    of skTry:
""")

p.edit('src/10_typechecker_expr.nim', 'instantiateGenericProc: record the instance in its template',
"""    info = tc.globalScope.syms[fresh.procName]
  finally:
    tc.leaveHome(ctx)
  tc.pendingInst.add(fresh)
""",
"""    info = tc.globalScope.syms[fresh.procName]
    gc.tmpl.procInst.add((slot: info.slot, key: sigKey(info.typ)))
  finally:
    tc.leaveHome(ctx)
  tc.pendingInst.add(fresh)
""")

p.edit('src/11_typechecker_stmt.nim', 'declaration check and redefinition helpers (before the checkStmtInner forward declaration)',
"""proc checkStmtInner(tc: TypeChecker, s: Stmt)

proc moduleHasStarExports(stmts: seq[Stmt]): bool =
""",
"""# ---- generic procs: definition-time check of names (rev: generic-decl-check) ----
# RULE(generic declaration check): the body of a generic proc is only type-checked when the proc is instantiated (10), so a plain
# mistake such as an undeclared variable used to surface at the first call (or never). `checkGenericBodyNames` walks the body when
# the proc is DECLARED and reports `Undeclared identifier` for an identifier used as a value, like an ordinary proc does.
# It is deliberately conservative (no false positives are acceptable, type errors stay with the instantiation):
#   * only identifiers in value position are looked at: callees (`f(x)`, `f[int](x)`), the target of `x.f` and the target of `x[i]`
#     when it is not a known value (a type application such as `Box[int]`) are skipped; shell parts and `case` patterns are skipped;
#   * a name is known when it is a local of the walk (parameter, `result`, the proc itself, `var`/`let`, loop variable, lambda
#     parameter, `except` variable, nested proc), a type parameter, or anything the checker itself would resolve at this point
#     (`lookupSym`, a type, a generic type / proc, a module alias);
#   * a statement the walk cannot model (`type`, `import` / `include` / `from`, a nested generic proc) stops it silently.
type
  GenWalk = object
    scopes: seq[seq[string]]
    gnames: seq[string]
    stop: bool
    found: bool
    badName: string
    badLine: int

proc gwDeclare(w: var GenWalk, name: string) =
  if w.scopes.len == 0: w.scopes.add(newSeq[string]())
  w.scopes[^1].add(name)

proc gwKnownValue(tc: TypeChecker, w: GenWalk, name: string): bool =
  for sc in w.scopes:
    if name in sc: return true
  if name in w.gnames: return true
  tc.scope.lookupSym(name)[0]

proc gwKnown(tc: TypeChecker, w: GenWalk, name: string): bool =
  if tc.gwKnownValue(w, name): return true
  if name in tc.types or name in tc.genericTypes or name in tc.genericProcs: return true
  tc.lookupModuleAlias(name).len > 0

proc gwExpr(tc: TypeChecker, w: var GenWalk, e: Expr)
proc gwStmt(tc: TypeChecker, w: var GenWalk, s: Stmt)

proc gwStmts(tc: TypeChecker, w: var GenWalk, stmts: seq[Stmt]) =
  for st in stmts:
    if w.stop: return
    tc.gwStmt(w, st)

proc gwScoped(tc: TypeChecker, w: var GenWalk, stmts: seq[Stmt]) =
  w.scopes.add(newSeq[string]())
  tc.gwStmts(w, stmts)
  discard w.scopes.pop()

proc gwExpr(tc: TypeChecker, w: var GenWalk, e: Expr) =
  if e.isNil or w.stop: return
  case e.kind
  of ekInt, ekFloat, ekBool, ekStr, ekNil, ekShell: discard
  of ekIdent:
    if not tc.gwKnown(w, e.identName):
      w.stop = true
      w.found = true
      w.badName = e.identName
      w.badLine = e.line
  of ekUnary: tc.gwExpr(w, e.unExpr)
  of ekBinary:
    tc.gwExpr(w, e.binLeft)
    if e.binOp != "of": tc.gwExpr(w, e.binRight)     # `x of T`: the right side is a type
  of ekIfExpr:
    tc.gwExpr(w, e.ifeCond)
    tc.gwExpr(w, e.ifeThen)
    tc.gwExpr(w, e.ifeElse)
  of ekSeqLit:
    for it in e.seqItems: tc.gwExpr(w, it)
  of ekTableLit:
    for kv in e.tabPairs:
      tc.gwExpr(w, kv.k)
      tc.gwExpr(w, kv.v)
  of ekTupleLit:
    for f in e.tupItems: tc.gwExpr(w, f.val)
  of ekIndex:
    if e.idxTarget.kind == ekIdent:
      # `xs[i]` with a known value: check the index; anything else (`Box[int]`, `seq[T]`) is a type application
      if tc.gwKnownValue(w, e.idxTarget.identName): tc.gwExpr(w, e.idxExpr)
    else:
      tc.gwExpr(w, e.idxTarget)
      tc.gwExpr(w, e.idxExpr)
  of ekSlice:
    tc.gwExpr(w, e.slTarget)
    tc.gwExpr(w, e.slStart)
    tc.gwExpr(w, e.slEnd)
  of ekDot:
    # `m.f`, `Color.red`, `x.field`: a bare identifier may be a module alias or a type, so only a compound target is walked
    if e.dotTarget.kind != ekIdent: tc.gwExpr(w, e.dotTarget)
  of ekCall:
    if e.callTarget.kind notin {ekIdent, ekIndex}: tc.gwExpr(w, e.callTarget)
    for a in e.callArgs: tc.gwExpr(w, a)
    for n in e.callNamed: tc.gwExpr(w, n.val)
  of ekLambda:
    w.scopes.add(newSeq[string]())
    for p in e.lamParams: w.gwDeclare(p.name)
    w.gwDeclare("result")
    tc.gwStmts(w, e.lamBody)
    discard w.scopes.pop()
  of ekFromJson: tc.gwExpr(w, e.fjExpr)
  of ekBlock:
    if e.blkNoScope: tc.gwStmts(w, e.blkBody) else: tc.gwScoped(w, e.blkBody)

proc gwStmt(tc: TypeChecker, w: var GenWalk, s: Stmt) =
  if s.isNil or w.stop: return
  case s.kind
  of skVar:
    tc.gwExpr(w, s.varInit)
    for n in s.varNames: w.gwDeclare(n)
  of skAssign:
    tc.gwExpr(w, s.asgnTarget)
    tc.gwExpr(w, s.asgnVal)
  of skExpr: tc.gwExpr(w, s.exprStmt)
  of skEcho:
    for a in s.echoArgs: tc.gwExpr(w, a)
  of skIf:
    for br in s.ifBranches:
      tc.gwExpr(w, br.cond)
      tc.gwScoped(w, br.body)
    tc.gwScoped(w, s.ifElse)
  of skWhile:
    tc.gwExpr(w, s.whileCond)
    tc.gwScoped(w, s.whileBody)
  of skFor:
    tc.gwExpr(w, s.forIter)
    w.scopes.add(newSeq[string]())
    for v in s.forVars: w.gwDeclare(v)
    tc.gwStmts(w, s.forBody)
    discard w.scopes.pop()
  of skCase:
    tc.gwExpr(w, s.caseExpr)
    for br in s.caseBranches: tc.gwScoped(w, br.body)    # the patterns (enum members, ranges) are not looked at
    tc.gwScoped(w, s.caseElse)
  of skProc:
    if s.procGenericNames.len > 0:
      w.stop = true
      return
    w.gwDeclare(s.procName)
    w.scopes.add(newSeq[string]())
    for p in s.procParams: w.gwDeclare(p.name)
    w.gwDeclare("result")
    tc.gwStmts(w, s.procBody)
    discard w.scopes.pop()
  of skTry:
    tc.gwScoped(w, s.tryBody)
    w.scopes.add(newSeq[string]())
    if s.excVar.len > 0: w.gwDeclare(s.excVar)
    tc.gwStmts(w, s.exceptBody)
    discard w.scopes.pop()
    for br in s.excMore:
      w.scopes.add(newSeq[string]())
      if br.varName.len > 0: w.gwDeclare(br.varName)
      tc.gwStmts(w, br.body)
      discard w.scopes.pop()
    tc.gwScoped(w, s.finallyBody)
  of skRaise: tc.gwExpr(w, s.raiseExpr)
  of skReturn: tc.gwExpr(w, s.retExpr)
  of skDiscard: tc.gwExpr(w, s.discardExpr)
  of skBreak, skContinue: discard
  of skGroup: tc.gwStmts(w, s.grpStmts)                  # declares into the enclosing scope (`var a, b = 0`)
  of skBlock: tc.gwScoped(w, s.blockBody)
  of skDefer: tc.gwScoped(w, s.deferBody)
  of skTypeDecl, skImport: w.stop = true                 # declares names the walk does not model

proc checkGenericBodyNames(tc: TypeChecker, s: Stmt) =
  var w = GenWalk(gnames: s.procGenericNames)
  w.scopes.add(newSeq[string]())
  w.gwDeclare(s.procName)
  for p in s.procParams: w.gwDeclare(p.name)
  w.gwDeclare("result")
  tc.gwStmts(w, s.procBody)
  if w.found:
    cfail("TypeError", "Undeclared identifier '" & w.badName & "'" & tc.nativeHint(w.badName), w.badLine, tc.curFile)

# ---- generic procs: redefinition (rev: generic-decl-check) ----
# RULE(generic redefinition): like an ordinary proc (`declareProcSym`), a generic proc whose signature equals that of a template
# already stored REPLACES it, and the instances made from the replaced template are removed from the scope (they would win the
# overload tie against the new template and keep running the old body). The signature is compared with the type parameters
# renamed by position, the return type is not part of it. An instance is remembered as (global slot, sigKey) in `procInst` of its
# template; the key guards against a slot that is reused after a REPL rollback.
proc tnKey(tn: TypeNode, gnames: seq[string]): string =
  if tn.isNil: return "_"
  result = (if tn.isRef: "ref " else: "")
  case tn.kind
  of tnNamed:
    let gi = gnames.find(tn.tnName)
    result.add(tn.tnModule & "." & (if tn.tnModule.len == 0 and gi >= 0: "#" & $gi else: tn.tnName))
    if tn.tnArgs.len > 0:
      result.add("[")
      for a in tn.tnArgs: result.add(tnKey(a, gnames) & ",")
      result.add("]")
  of tnSeq: result.add("seq[" & tnKey(tn.tnSeqElem, gnames) & "]")
  of tnTable: result.add("table[" & tnKey(tn.tnTabKey, gnames) & "," & tnKey(tn.tnTabVal, gnames) & "]")
  of tnTuple:
    result.add("(")
    for f in tn.tnTupFields: result.add(f.name & ":" & tnKey(f.typ, gnames) & ";")
    result.add(")")
  of tnProc:
    result.add("proc(")
    for p in tn.tnProcParams: result.add((if p.isVar: "var " else: "") & tnKey(p.typ, gnames) & ";")
    result.add("):" & tnKey(tn.tnProcRet, gnames))
  of tnEnum, tnObject: result.add("<decl>")

proc genericSigKey(s: Stmt): string =
  result = $s.procGenericNames.len & "|"
  for p in s.procParams:
    result.add((if p.isVar: "var " else: "") & tnKey(p.typ, s.procGenericNames) & ";")

# Removes from `list` the templates with the signature of `s` and returns them. A template of another module is never replaced
# (`tc.genericProcs` is still global, see 6 / known gap 15); one without a recorded home (not exported) belongs to the current module.
proc takeSameSigTemplates(tc: TypeChecker, list: var seq[Stmt], s: Stmt): seq[Stmt] =
  let key = genericSigKey(s)
  var keep: seq[Stmt]
  for old in list:
    if genericSigKey(old) == key:
      let home = tc.homeOfGenericProc(old)
      if home.isNil or home == tc.curModule:
        result.add(old)
        continue
    keep.add(old)
  list = keep

# Removes the instances of the template `old` from the current global scope.
proc dropGenericInstances(tc: TypeChecker, old: Stmt) =
  if old.procInst.len == 0: return
  let name = old.procName
  let gs = tc.globalScope
  proc isInst(c: SymInfo): bool =
    if not c.isGlobal or c.typ.isNil or c.typ.kind != tkProc: return false
    for it in old.procInst:
      if it.slot == c.slot and it.key == sigKey(c.typ): return true
    false
  var keep: seq[SymInfo]
  if name in gs.overloads:
    for c in gs.overloads[name]:
      if not isInst(c): keep.add(c)
    if keep.len > 0: gs.overloads[name] = keep
    else: gs.overloads.del(name)
  if name in gs.syms and isInst(gs.syms[name]):
    if keep.len > 0: gs.syms[name] = keep[^1]
    else: gs.syms.del(name)

proc checkStmtInner(tc: TypeChecker, s: Stmt)

proc moduleHasStarExports(stmts: seq[Stmt]): bool =
""")

p.edit('src/11_typechecker_stmt.nim', 'skProc (generic): check the names, replace a template with the same signature',
"""      var tmplList = tc.genericProcs.getOrDefault(s.procName)
      tmplList.add(s)
      tc.genericProcs[s.procName] = tmplList   # type-checked when instantiated
      if not tc.curModule.isNil and tc.shouldExport(s.procExported):
        var mList = tc.curModule.genericProcs.getOrDefault(s.procName)
        mList.add(s)
""",
"""      tc.checkGenericBodyNames(s)              # undeclared names are reported here; the types are checked when instantiated
      var tmplList = tc.genericProcs.getOrDefault(s.procName)
      for old in tc.takeSameSigTemplates(tmplList, s): tc.dropGenericInstances(old)
      tmplList.add(s)
      tc.genericProcs[s.procName] = tmplList
      if not tc.curModule.isNil and tc.shouldExport(s.procExported):
        var mList = tc.curModule.genericProcs.getOrDefault(s.procName)
        discard tc.takeSameSigTemplates(mList, s)
        mList.add(s)
""")

p.new_file('tests/new/n900_generic_decl_undeclared.nash', 'undeclared name in a generic proc that is never called',
"""# expect-error: Undeclared identifier 'oops'
proc show[T](x: T) =
  echo oops

echo "never reached"
""")

p.new_file('tests/new/n901_generic_decl_undeclared_loop.nash', 'undeclared name inside a loop of a generic proc',
"""# expect-error: Undeclared identifier 'missing'
proc each3[T](x: T) =
  for i in 0..<3:
    echo missing

echo "never reached"
""")

p.new_file('tests/new/n902_generic_decl_valid.nash', 'valid generic procs (locals, result, loop variable) still work',
"""proc pick[T](a: T, b: T, first: bool): T =
  var r = b
  if first:
    r = a
  result = r

proc count[T](x: T, n: int): int =
  var c = 0
  for i in 0..<n:
    c += 1
  result = c

echo pick(1, 2, true)
echo pick("x", "y", false)
echo count(1.5, 3)
""")

p.new_file('tests/new/n902_generic_decl_valid.expected', 'expected output of n902',
"""1
y
3
""")

p.new_file('tests/repl/n903_generic_redefine.repl', 'REPL: redefining a generic proc replaces the template and its instances',
"""proc nn[T]() = echo "old-body"
nn[int]()
proc nn[T]() = echo "new-body"
nn[int]()
?nn
proc bad[T]() = echo nope_undeclared
echo "after-bad"
""")

p.new_file('tests/repl/n903_generic_redefine.expected', 'expected output of n903',
"""old-body
new-body
~Generic proc: && nn && (1 template(s))
after-bad
""")

p.run()
