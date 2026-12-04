#!/usr/bin/env python3
"""
Round 2 of Section 19 (mod-2-qualified-exp):
Qualified module access `mod.sym`, `mod.proc(args)`, `mod.generic[T](args)`, `mod.EnumType.member`,
and assignment `mod.varName = ...` / `mod.varName += ...`.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-2-qualified-exp",
          title="Qualified module access mod.sym, mod.proc(args), mod.Enum.member and mod.var assignment",
          requires=[])

# base commit seen by the author: d6bb966 (branch: dev-import_namespace)

# ----------------------------------------------------------------------
# 1. src/08_typechecker_core.nim
# ----------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "init genericProcs table in newModuleInfo",
"""  result = ModuleInfo(absPath: absPath,
                      shortName: (if absPath.len > 0: splitFile(absPath).name else: ""),
                      scope: sc)""",
"""  result = ModuleInfo(absPath: absPath,
                      shortName: (if absPath.len > 0: splitFile(absPath).name else: ""),
                      scope: sc,
                      genericProcs: initTable[string, seq[Stmt]]())""")

p.edit("src/08_typechecker_core.nim", "add module export & alias lookup helpers",
"""# INVARIANT: lookup funnel (19.2) — the local scope chain first, then the DIRECT imports of the module that owns
# the chain's root scope (not transitive). Until mod-6 a later import wins over an earlier one (old behaviour).
proc lookupSym(s: TypeScope, name: string): (bool, SymInfo) =""",
"""# CONTRACT(mod-2->mod-4): exported scope of module `m` (`m.exports` once mod-4 fills it, `m.scope` until then).
proc exportScope(m: ModuleInfo): TypeScope {.inline.} =
  if not m.exports.isNil: m.exports else: m.scope

# True if `name` is bound in the local scope chain of `s` (without searching imported modules).
proc isLocalSym(s: TypeScope, name: string): bool =
  var cur = s
  while not cur.isNil:
    if name in cur.syms: return true
    cur = cur.parent
  false

# Returns the modules bound to `alias` in the current module when `alias` is not shadowed by a local symbol.
proc lookupModuleAlias(tc: TypeChecker, alias: string): seq[ModuleInfo] =
  if tc.curModule.isNil or alias notin tc.curModule.moduleAliases: return @[]
  if tc.scope.isLocalSym(alias): return @[]
  tc.curModule.moduleAliases[alias]

# Looks up symbol `name` inside the modules bound to `alias` (later import under the same alias wins).
proc lookupQualifiedSym(tc: TypeChecker, mods: seq[ModuleInfo], name: string): (bool, SymInfo) =
  for i in countdown(mods.high, 0):
    let es = mods[i].exportScope()
    if name in es.syms: return (true, es.syms[name])
  (false, SymInfo())

# INVARIANT: lookup funnel (19.2) — the local scope chain first, then the DIRECT imports of the module that owns
# the chain's root scope (not transitive). Until mod-6 a later import wins over an earlier one (old behaviour).
proc lookupSym(s: TypeScope, name: string): (bool, SymInfo) =""")

p.edit("src/08_typechecker_core.nim", "teach isMutableLVal about qualified module variables (mod.varName)",
"""  of ekDot:
    if tc.checkExpr(e.dotTarget).isRef: return true
    tc.isMutableLVal(e.dotTarget)""",
"""  of ekDot:
    if e.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.identName)
      if mods.len > 0:
        let (ok, info) = tc.lookupQualifiedSym(mods, e.dotField)
        return ok and info.mutable and not info.isEnumConst
    if tc.checkExpr(e.dotTarget).isRef: return true
    tc.isMutableLVal(e.dotTarget)""")

# ----------------------------------------------------------------------
# 2. src/10_typechecker_expr.nim
# ----------------------------------------------------------------------
p.edit("src/10_typechecker_expr.nim", "support mod.Enum.member and qualified enum in staticLiteralTag",
"""  of ekDot:
    if e.dotTarget.kind == ekIdent and e.dotTarget.identName in tc.types:
      let et = tc.types[e.dotTarget.identName]
      if et.kind == tkEnum and e.dotField in et.enumMembers:
        return (true, e.dotField)""",
"""  of ekDot:
    if e.dotTarget.kind == ekIdent and e.dotTarget.identName in tc.types:
      let et = tc.types[e.dotTarget.identName]
      if et.kind == tkEnum and e.dotField in et.enumMembers:
        return (true, e.dotField)
    if e.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.identName)
      if mods.len > 0:
        let (ok, info) = tc.lookupQualifiedSym(mods, e.dotField)
        if ok and info.typ.kind == tkEnum and e.dotField in info.typ.enumMembers:
          return (true, e.dotField)
    if e.dotTarget.kind == ekDot and e.dotTarget.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.dotTarget.identName)
      if mods.len > 0 and e.dotTarget.dotField in tc.types:
        let et = tc.types[e.dotTarget.dotField]
        if et.kind == tkEnum and e.dotField in et.enumMembers:
          return (true, e.dotField)""")

p.edit("src/10_typechecker_expr.nim", "add collectModuleProcCandidates, collectModuleGenericProcs and optional mods filter to userProcAccepts",
"""proc userProcAccepts(tc: TypeChecker, name: string, args: seq[Expr], line: int,
                     named: seq[tuple[name: string, val: Expr]] = @[]): (bool, NType) =
  let cands = tc.collectProcCandidates(name)
  let tmpls = tc.genericProcs.getOrDefault(name)""",
"""# Every exported proc called `name` in `mods` (used by qualified calls `mod.f(...)`).
proc collectModuleProcCandidates(mods: seq[ModuleInfo], name: string): seq[SymInfo] =
  for i in countdown(mods.high, 0):
    let es = mods[i].exportScope()
    var here: seq[SymInfo]
    if name in es.overloads: here = es.overloads[name]
    elif name in es.syms: here = @[es.syms[name]]
    for c in here:
      if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst: continue
      var dup = false
      for o in result:
        if sigKey(o.typ) == sigKey(c.typ): dup = true
      if not dup: result.add(c)

# Generic proc templates called `name` declared in `mods`.
proc collectModuleGenericProcs(mods: seq[ModuleInfo], name: string): seq[Stmt] =
  for i in countdown(mods.high, 0):
    if name in mods[i].genericProcs:
      for tmpl in mods[i].genericProcs[name]:
        result.add(tmpl)

proc userProcAccepts(tc: TypeChecker, name: string, args: seq[Expr], line: int,
                     named: seq[tuple[name: string, val: Expr]] = @[],
                     mods: seq[ModuleInfo] = @[]): (bool, NType) =
  let cands = if mods.len > 0: collectModuleProcCandidates(mods, name) else: tc.collectProcCandidates(name)
  let tmpls = if mods.len > 0: collectModuleGenericProcs(mods, name) else: tc.genericProcs.getOrDefault(name)""")

p.edit("src/10_typechecker_expr.nim", "resolve mod.sym and mod.EnumType.member in checkExpr(ekDot)",
"""  of ekDot:
    if e.dotTarget.kind == ekIdent and e.dotTarget.identName in tc.types:
      let et = tc.types[e.dotTarget.identName]
      if et.kind == tkEnum:
        if e.dotField notin et.enumMembers:
          cfail("TypeError", "'" & e.dotField & "' is not a member of enum '" & et.enumName & "'", e.line, tc.curFile)
        e.typ = et; return e.typ""",
"""  of ekDot:
    if e.dotTarget.kind == ekDot and e.dotTarget.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.dotTarget.identName)
      if mods.len > 0 and e.dotTarget.dotField in tc.types:
        let et = tc.types[e.dotTarget.dotField]
        if et.kind == tkEnum:
          let idx = et.enumMembers.find(e.dotField)
          if idx < 0:
            cfail("TypeError", "'" & e.dotField & "' is not a member of enum '" & et.enumName & "'", e.line, tc.curFile)
          let idNode = Expr(line: e.line, kind: ekIdent, identName: e.dotField)
          tc.bindIdent(idNode, SymInfo(typ: et, mutable: false, isGlobal: true, isEnumConst: true, slot: idx))
          e[] = idNode[]
          return e.typ
    if e.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.identName)
      if mods.len > 0:
        let mname = e.dotTarget.identName
        let fname = e.dotField
        let (ok, info) = tc.lookupQualifiedSym(mods, fname)
        if ok:
          let cands = collectModuleProcCandidates(mods, fname)
          if cands.len <= 1 and (info.typ.isNil or info.typ.kind != tkProc or info.isEnumConst):
            let idNode = Expr(line: e.line, kind: ekIdent, identName: fname)
            tc.bindIdent(idNode, info)
            e[] = idNode[]
            return e.typ
          # Zero-arg parenthesis-less call `mod.procName` or first-class proc value `let fn = mod.procName`
          let (uOk, _) = tc.userProcAccepts(fname, @[], e.line, @[], mods)
          if uOk:
            let dotCopy = Expr(line: e.line, kind: ekDot, dotTarget: e.dotTarget, dotField: fname)
            let callNode = Expr(line: e.line, kind: ekCall, callTarget: dotCopy, callArgs: @[], callNamed: @[])
            e[] = callNode[]
            return tc.checkExpr(e)
          let idNode = Expr(line: e.line, kind: ekIdent, identName: fname)
          tc.bindIdent(idNode, info)
          e[] = idNode[]
          return e.typ
        let (uOk, _) = tc.userProcAccepts(fname, @[], e.line, @[], mods)
        if uOk:
          let dotCopy = Expr(line: e.line, kind: ekDot, dotTarget: e.dotTarget, dotField: fname)
          let callNode = Expr(line: e.line, kind: ekCall, callTarget: dotCopy, callArgs: @[], callNamed: @[])
          e[] = callNode[]
          return tc.checkExpr(e)
        cfail("TypeError", "Undeclared identifier '" & fname & "' in module '" & mname & "'", e.line, tc.curFile)
    if e.dotTarget.kind == ekIdent and e.dotTarget.identName in tc.types:
      let et = tc.types[e.dotTarget.identName]
      if et.kind == tkEnum:
        if e.dotField notin et.enumMembers:
          cfail("TypeError", "'" & e.dotField & "' is not a member of enum '" & et.enumName & "'", e.line, tc.curFile)
        e.typ = et; return e.typ""")

p.edit("src/10_typechecker_expr.nim", "support explicit generic instantiation mod.fn[T](...) and mod.Box[T](...)",
"""  of ekCall:
    # explicit instantiation:  Box[int](...)   newBox[int](x)   Pair[int, string](...)
    if e.callTarget.kind == ekIndex and e.callTarget.idxTarget.kind == ekIdent:""",
"""  of ekCall:
    # explicit instantiation on a qualified callee:  mod.Box[int](...)   mod.first[int](xs)
    if e.callTarget.kind == ekIndex and e.callTarget.idxTarget.kind == ekDot and
       e.callTarget.idxTarget.dotTarget.kind == ekIdent:
      let qmods = tc.lookupModuleAlias(e.callTarget.idxTarget.dotTarget.identName)
      if qmods.len > 0:
        let gname = e.callTarget.idxTarget.dotField
        if gname in tc.genericTypes:
          let gtargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
          let gt = tc.instantiateGenericType(gname, gtargs, e.line)
          e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gt.objName)
        elif collectModuleGenericProcs(qmods, gname).len > 0:
          tc.explicitName = gname
          tc.explicitTypeArgs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
          e.callTarget = Expr(line: e.line, kind: ekDot,
                              dotTarget: e.callTarget.idxTarget.dotTarget, dotField: gname)
    # explicit instantiation:  Box[int](...)   newBox[int](x)   Pair[int, string](...)
    if e.callTarget.kind == ekIndex and e.callTarget.idxTarget.kind == ekIdent:""")

p.edit("src/10_typechecker_expr.nim", "resolve qualified proc calls mod.fn(args) in checkExpr(ekCall)",
"""    if e.callTarget.kind == ekDot:
      let recv = e.callTarget.dotTarget
      let mname = e.callTarget.dotField
      let recvT = tc.checkExpr(recv)""",
"""    if e.callTarget.kind == ekDot:
      let recv = e.callTarget.dotTarget
      let mname = e.callTarget.dotField
      if recv.kind == ekIdent:
        let mods = tc.lookupModuleAlias(recv.identName)
        if mods.len > 0:
          let modAlias = recv.identName
          let (userOk, userT) = tc.userProcAccepts(mname, e.callArgs, e.line, e.callNamed, mods)
          if userOk:
            if hasNamed:
              e.callArgs = lastCandArgs
              e.callNamed = @[]
            let uIdent = Expr(line: e.line, kind: ekIdent, identName: mname)
            tc.bindIdent(uIdent, lastCandInfo)
            tc.applyArgConversions(lastCandInfo.typ, e.callArgs)
            e.callTarget = uIdent
            e.callUser = true
            e.typ = userT
            return e.typ
          let overloadSet = collectModuleProcCandidates(mods, mname)
          let modGens = collectModuleGenericProcs(mods, mname)
          if hasNamed and overloadSet.len == 1 and modGens.len == 0:
            let oargs = tc.arrangeNamedArgs(overloadSet[0].typ.procParams, e.callArgs, e.callNamed, e.line,
                                            "'" & modAlias & "." & mname & "'")
            tc.checkProcCallSig(overloadSet[0].typ, oargs, e.line, "'" & modAlias & "." & mname & "'")
          if overloadSet.len > 1:
            var sigs: seq[string]
            for c in overloadSet: sigs.add($c.typ)
            cfail("TypeError", "No overload of '" & modAlias & "." & mname &
                  "' accepts these arguments; candidates: " & sigs.join(", "), e.line, tc.curFile)
          if overloadSet.len == 1:
            tc.checkProcCallSig(overloadSet[0].typ, e.callArgs, e.line, "'" & modAlias & "." & mname & "'")
          let (okSym, symInfo) = tc.lookupQualifiedSym(mods, mname)
          if okSym and not symInfo.typ.isNil and symInfo.typ.kind == tkProc and not symInfo.isEnumConst:
            let uIdent = Expr(line: e.line, kind: ekIdent, identName: mname)
            tc.bindIdent(uIdent, symInfo)
            e.callTarget = uIdent
            if hasNamed:
              e.callArgs = tc.arrangeNamedArgs(symInfo.typ.procParams, e.callArgs, e.callNamed, e.line, "proc")
              e.callNamed = @[]
            tc.checkProcCallSig(symInfo.typ, e.callArgs, e.line, "proc")
            if tc.curIsFunc and not symInfo.typ.procIsPure:
              cfail("TypeError", "a 'func' can only call other funcs (this call may have side effects)",
                    e.line, tc.curFile)
            tc.applyArgConversions(symInfo.typ, e.callArgs)
            e.typ = symInfo.typ.procRet
            return e.typ
          if modGens.len > 0:
            cfail("TypeError", "No instantiation of generic proc '" & modAlias & "." & mname &
                  "' accepts these arguments", e.line, tc.curFile)
          if okSym:
            cfail("TypeError", "Cannot call non-proc value '" & modAlias & "." & mname & "' of type '" &
                  $symInfo.typ & "'", e.line, tc.curFile)
          cfail("TypeError", "Undeclared proc '" & mname & "' in module '" & modAlias & "'", e.line, tc.curFile)
      let recvT = tc.checkExpr(recv)""")

# ----------------------------------------------------------------------
# 3. src/11_typechecker_stmt.nim
# ----------------------------------------------------------------------
p.edit("src/11_typechecker_stmt.nim", "record generic proc templates in curModule.genericProcs as well",
"""  of skProc:
    if s.procGenericNames.len > 0:
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "generic procs must be declared at the top level", s.line, tc.curFile)
      var tmplList = tc.genericProcs.getOrDefault(s.procName)
      tmplList.add(s)
      tc.genericProcs[s.procName] = tmplList   # type-checked when instantiated
      return""",
"""  of skProc:
    if s.procGenericNames.len > 0:
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "generic procs must be declared at the top level", s.line, tc.curFile)
      var tmplList = tc.genericProcs.getOrDefault(s.procName)
      tmplList.add(s)
      tc.genericProcs[s.procName] = tmplList   # type-checked when instantiated
      if not tc.curModule.isNil:
        var mList = tc.curModule.genericProcs.getOrDefault(s.procName)
        mList.add(s)
        tc.curModule.genericProcs[s.procName] = mList
      return""")

# ----------------------------------------------------------------------
# 4. Tests n272 - n274
# ----------------------------------------------------------------------
p.new_file("tests/new/lib/mod_q2_a.nash", "helper module A for n272-n274",
"""var counter = 10
let tag = "modA"

type
  Tone = enum
    tnLow, tnMid, tnHigh

proc bump(delta: int = 1): int =
  counter += delta
  counter

proc combine(a: int, b: int): int =
  a + b + counter

proc combine(a: string, b: string): string =
  tag & ":" & a & "-" & b

proc pickFirst[T](xs: seq[T]): T =
  xs[0]

iterator upto(n: int): int =
  var i = 1
  while i <= n:
    yield i * 10
    i += 1
""")

p.new_file("tests/new/lib/mod_q2_b.nash", "helper module B for n272-n273",
"""var counter = 100
let tag = "modB"

proc combine(a: int, b: int): int =
  a * b + counter
""")

p.new_file("tests/new/n272_mod_qualified_vars.nash", "qualified module variable read/write, shadowing, and enum access",
"""import lib/mod_q2_a
import lib/mod_q2_b

# Local variables with the same name as module symbols
var counter = 1
let tag = "local"

echo counter, " ", mod_q2_a.counter, " ", mod_q2_b.counter
echo tag, " ", mod_q2_a.tag, " ", mod_q2_b.tag

# Direct and compound assignments to qualified module variables
mod_q2_a.counter = 20
mod_q2_a.counter += 5
mod_q2_b.counter += 50
counter += 2

echo counter, " ", mod_q2_a.counter, " ", mod_q2_b.counter

# Module's own proc sees the updated module variable
echo mod_q2_a.bump(3)
echo mod_q2_a.counter

# Qualified enum access: both mod.member and mod.EnumType.member
let t1 = mod_q2_a.tnMid
let t2 = mod_q2_a.Tone.tnHigh
echo t1, " ", ord(t1), " ", t2, " ", ord(t2)

case t2
of mod_q2_a.Tone.tnLow:
  echo "low"
of mod_q2_a.tnMid:
  echo "mid"
of mod_q2_a.Tone.tnHigh:
  echo "high"

# Local variable named after a module shadows the module alias inside a scope
proc testLocalShadow(): int =
  var mod_q2_a = (counter: 777)
  mod_q2_a.counter

echo testLocalShadow()
echo mod_q2_a.counter
""")

p.new_file("tests/new/n272_mod_qualified_vars.expected", "expected output for n272",
"""1 10 100
local modA modB
3 25 150
28
28
tnMid 1 tnHigh 2
high
777
28
""")

p.new_file("tests/new/n273_mod_qualified_calls.nash", "qualified proc calls, overloads, named args, generics, and iterators",
"""import lib/mod_q2_a
import lib/mod_q2_b

proc combine(a: int, b: int): int =
  a - b

# Disambiguating same-signature procs across modules and local scope
echo combine(10, 3)
echo mod_q2_a.combine(10, 3)
echo mod_q2_b.combine(10, 3)

# Overloaded proc in module A (string overload + named arguments)
echo mod_q2_a.combine("hello", "world")
echo mod_q2_a.combine(b = "two", a = "one")
echo mod_q2_a.bump(delta = 5)
echo mod_q2_a.bump()

# Generic proc call (inferred and explicit type arguments)
echo mod_q2_a.pickFirst(@[42, 99])
echo mod_q2_a.pickFirst[string](@["alpha", "beta"])

# Qualified iterator call in a for loop
var acc: seq[int] = @[]
for x in mod_q2_a.upto(3):
  acc.add(x)
echo acc
""")

p.new_file("tests/new/n273_mod_qualified_calls.expected", "expected output for n273",
"""7
23
130
modA:hello-world
modA:one-two
15
16
42
alpha
@[10, 20, 30]
""")

p.new_file("tests/new/n274_mod_qualified_err.nash", "error on unknown symbol in module",
"""# expect-error: Undeclared identifier 'nonExistent' in module 'mod_q2_a'
import lib/mod_q2_a

echo mod_q2_a.nonExistent
""")

# ----------------------------------------------------------------------
# 5. ARCHITECTURE.md (revision 48 + work board + section 19.6 status board)
# ----------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "bump revision to 48 and record mod-2-qualified-exp in history",
"""**Revision 47** (2026-12-03). History: rev 1 = architecture + first collaboration rules;""",
"""**Revision 48** (2026-12-03). History: rev 1 = architecture + first collaboration rules;""")

p.edit("ARCHITECTURE.md", "append rev 48 entry to revision history",
"""rev 47 = modules round 1 `mod-1-isolation`: every imported file is type-checked in its own `ModuleInfo` scope; `lookupSym` / `collectProcCandidates` search the local scope chain first, then the direct `activeImports`; `TcSnapshot` mirrors `globalScope`, `modules`, `curModule` and the main module's imports (08, 10, 11, 16, 21; 19.6); tests n270–n271 (not yet run by the maintainer).""",
"""rev 47 = modules round 1 `mod-1-isolation`: every imported file is type-checked in its own `ModuleInfo` scope; `lookupSym` / `collectProcCandidates` search the local scope chain first, then the direct `activeImports`; `TcSnapshot` mirrors `globalScope`, `modules`, `curModule` and the main module's imports (08, 10, 11, 16, 21; 19.6); tests n270–n271 (189 tests green);
rev 48 = modules round 2 `mod-2-qualified-exp`: qualified module access `mod.sym`, `mod.proc(args)`, `mod.generic[T](args)`, `mod.EnumType.member`, and `mod.var` assignment/mutation lowered in place to bound `ekIdent`/`ekCall` nodes (08, 10, 11; 19.6); tests n272–n274 (not yet run by the maintainer).""")

p.edit("ARCHITECTURE.md", "update work board (14.9) for round 2/10",
"""| Nim-grade modules, `import`/`from`/`include`/`export` & namespaces (patches `mod-1-isolation` … `mod-10-polish`, plan in section 19) | Claude / Gemini | master | 04, 06, 07, 08, 10, 11, 14, 15, 16, 17, 19, 21, 22, 24 | in progress: round 1/10 delivered (rev 47; status: 19.6) |""",
"""| Nim-grade modules, `import`/`from`/`include`/`export` & namespaces (patches `mod-1-isolation` … `mod-10-polish`, plan in section 19) | Claude / Gemini | master | 04, 06, 07, 08, 10, 11, 14, 15, 16, 17, 19, 21, 22, 24 | in progress: round 2/10 delivered (rev 48; status: 19.6) |""")

p.edit("ARCHITECTURE.md", "update section 19.6 status board and round 2 notes",
"""| 2 | `mod-2-qualified-expr` | planned | n272–n274 | Files: `08, 10, 11, ARCHITECTURE.md` |""",
"""| 2 | `mod-2-qualified-exp` | delivered (rev 48, base `d6bb966`) | n272–n274 | Files: `08, 10, 11, ARCHITECTURE.md`; `exportScope`, `isLocalSym`, `lookupModuleAlias`, `lookupQualifiedSym`, `collectModuleProcCandidates`, `collectModuleGenericProcs`; `mod.sym` / `mod.proc(...)` / `mod.fn[T](...)` / `mod.Enum.member` / `mod.var = ...` rewritten in place (see notes below) |""")

p.edit("ARCHITECTURE.md", "add Round 2 notes to section 19.6",
"""* REPL: `whos` lists only the REPL module's own globals (imported symbols are no longer copied into it); full REPL handling is `mod-9`.""",
"""* REPL: `whos` lists only the REPL module's own globals (imported symbols are no longer copied into it); full REPL handling is `mod-9`.

**Round 2 notes (rev 48).**
* `exportScope(m)` (08) returns `m.exports` when non-nil and falls back to `m.scope`, so `mod-4` only needs to populate `m.exports` and all qualified lookups automatically respect `*` visibility.
* `lookupModuleAlias(tc, alias)` checks `isLocalSym(tc.scope, alias)` first: a local variable or parameter with the same name as an imported module shadows the module alias inside that scope, whereas another imported symbol of the same name does not.
* `ModuleInfo.genericProcs` is now populated alongside `tc.genericProcs` in `skProc` (11), and `collectModuleGenericProcs(mods, name)` (10) selects generic proc templates belonging to `mods` for `mod.fn(...)` and `mod.fn[T](...)`.
* Qualified variable reads/writes (`mod.x`, `mod.x = v`, `mod.x += 1`, `for x in mod.xs.mitems`), enum members (`mod.member` and `mod.EnumType.member`, including in `case` pattern tags via `staticLiteralTag`), proc/overload/iterator calls (`mod.f(a, k = v)`), and explicit generic calls (`mod.f[T](x)`) are all rewritten in place into bound `ekIdent`/`ekCall` nodes — the VM needed no changes.
* Next is Round 3 (`mod-3-qualified-types`): regenerate `interfaces.txt` first (new helpers in `08` and `10`), then provide `04, 07, 08, 10, 11, ARCHITECTURE.md`.""")

if __name__ == "__main__":
    p.run()
