#!/usr/bin/env python3
"""
Modules round 3: qualified types `mod.Type` / `mod.Box[T]`, constructors `mod.Obj(f: v)`, `x of mod.T`,
`except mod.Err`, and generic instantiation in the template's home module (ARCHITECTURE.md section 19).
Base commit seen by the author: d0c2100 (branch dev-import_namespace).
Run from the repository root:  python3 tools/patch_mod-3-qualified-type.py --dry-run
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-3-qualified-type", title="qualified types, constructors and generic home context")

AST = "src/04_types_ast.nim"
PAR = "src/07_parser.nim"
CORE = "src/08_typechecker_core.nim"
EXPR = "src/10_typechecker_expr.nim"
STMT = "src/11_typechecker_stmt.nim"
DOC = "ARCHITECTURE.md"

# ---- 04: AST ----
p.edit(AST, "TypeNode.tnModule",
r'''    of tnNamed:
      tnName: string
''', r'''    of tnNamed:
      tnModule: string            # `mod.Name` / `mod.Box[T]`; "" when unqualified
      tnName: string
''')

# ---- 07: parser ----
p.edit(PAR, "parse mod.Type",
r'''    return TypeNode(line: ln, kind: tnTable, tnTabKey: kt, tnTabVal: vt)
  if p.cur.kind == tokLBracket and p.cur.line == p.prevLine:''',
r'''    return TypeNode(line: ln, kind: tnTable, tnTabKey: kt, tnTabVal: vt)
  var modName = ""
  var baseName = name
  if p.cur.kind == tokDot and p.cur.line == p.prevLine and p.peek().kind == tokIdent:
    discard p.advance()
    modName = name
    baseName = p.advance().lexeme
  if p.cur.kind == tokLBracket and p.cur.line == p.prevLine:''')

p.edit(PAR, "keep the module name in the type node",
r'''    return TypeNode(line: ln, kind: tnNamed, tnName: name, tnArgs: targs)
  TypeNode(line: ln, kind: tnNamed, tnName: name)''',
r'''    return TypeNode(line: ln, kind: tnNamed, tnModule: modName, tnName: baseName, tnArgs: targs)
  TypeNode(line: ln, kind: tnNamed, tnModule: modName, tnName: baseName)''')

p.edit(PAR, "helper for `except mod.Err`",
r'''proc parseImportItem(p: var Parser): string =''',
r'''# `Name` or `mod.Name` after `except`; the checker (11) rewrites the qualified form to the plain type name.
proc parseExcTypeTail(p: var Parser, first: string): string =
  result = first
  if p.cur.kind == tokDot:
    discard p.advance()
    result.add("." & p.expect(tokIdent, "Expected exception type after '.'").lexeme)

proc parseImportItem(p: var Parser): string =''')

p.edit(PAR, "qualified exception types",
r'''          bTypes.add(first)
          while p.match(tokComma): bTypes.add(p.expect(tokIdent, "Expected exception type").lexeme)
''', r'''          bTypes.add(p.parseExcTypeTail(first))
          while p.match(tokComma):
            bTypes.add(p.parseExcTypeTail(p.expect(tokIdent, "Expected exception type").lexeme))
''')

# ---- 08: checker core ----
p.edit(CORE, "ModuleInfo type tables",
r'''    types: Table[string, NType]          # mod-3; until then types stay in tc.types
    genericTypes: Table[string, Stmt]    # mod-3; until then tc.genericTypes
    genericProcs: Table[string, seq[Stmt]]   # mod-3; until then tc.genericProcs
''', r'''    types: Table[string, NType]          # types declared by this module (for `mod.T`); tc.types stays global
    genericTypes: Table[string, Stmt]    # generic types declared by this module; tc.genericTypes stays global
    genericProcs: Table[string, seq[Stmt]]   # generic procs declared by this module
    mixinFrom: ModuleInfo                # non-nil only while a generic of this module is instantiated for another
''')

p.edit(CORE, "instantiateGenericType forward declaration",
r'''proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int): NType

''', r'''proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int, tmpl: Stmt = nil): NType

''')

p.edit(CORE, "qualified type lookup",
r'''proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid''',
r'''# CONTRACT(mod-3->mod-4): qualified type lookup reads the module's own tables; `*` visibility filters here.
proc lookupModuleType(mods: seq[ModuleInfo], name: string): (bool, NType) =
  for i in countdown(mods.high, 0):
    if name in mods[i].types: return (true, mods[i].types[name])
  (false, NType(nil))

proc lookupModuleGenericType(mods: seq[ModuleInfo], name: string): Stmt =
  for i in countdown(mods.high, 0):
    if name in mods[i].genericTypes: return mods[i].genericTypes[name]
  nil

# NOTE(design): in a type position a value symbol cannot be meant, so a local named like the module does not shadow it.
proc resolveQualifiedType(tc: TypeChecker, modName, name: string, targs: seq[NType], line: int): NType =
  let mods = tc.curModule.moduleAliases.getOrDefault(modName)
  if mods.len == 0:
    cfail("TypeError", "Unknown module '" & modName & "' in type '" & modName & "." & name & "'", line, tc.curFile)
  let tmpl = lookupModuleGenericType(mods, name)
  if targs.len > 0:
    if tmpl.isNil:
      cfail("TypeError", "Module '" & modName & "' has no generic type '" & name & "'", line, tc.curFile)
    return tc.instantiateGenericType(name, targs, line, tmpl)
  let (ok, t) = lookupModuleType(mods, name)
  if ok: return t
  if not tmpl.isNil:
    cfail("TypeError", "Generic type '" & modName & "." & name & "' needs type arguments", line, tc.curFile)
  cfail("TypeError", "Unknown type '" & name & "' in module '" & modName & "'", line, tc.curFile)

proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid''')

p.edit(CORE, "resolve tnModule",
r'''  of tnNamed:
    if tn.tnArgs.len > 0:
      var targs: seq[NType]''',
r'''  of tnNamed:
    if tn.tnModule.len > 0:
      var qargs: seq[NType]
      for a in tn.tnArgs: qargs.add(tc.resolveType(a))
      return tc.resolveQualifiedType(tn.tnModule, tn.tnName, qargs, tn.line)
    if tn.tnArgs.len > 0:
      var targs: seq[NType]''')

# ---- 10: expressions ----
p.edit(EXPR, "case tag of mod.Enum.member uses the module's types",
r'''      if mods.len > 0 and e.dotTarget.dotField in tc.types:
        let et = tc.types[e.dotTarget.dotField]
        if et.kind == tkEnum and e.dotField in et.enumMembers:
          return (true, e.dotField)''',
r'''      if mods.len > 0:
        let (okT, et) = lookupModuleType(mods, e.dotTarget.dotField)
        if okT and et.kind == tkEnum and e.dotField in et.enumMembers:
          return (true, e.dotField)''')

p.edit(EXPR, "helper: collect procs of one scope",
r'''proc collectProcCandidates(tc: TypeChecker, name: string): seq[SymInfo] =''',
r'''proc addProcsFrom(res: var seq[SymInfo], s: TypeScope, name: string) =
  var here: seq[SymInfo]
  if name in s.overloads: here = s.overloads[name]
  elif name in s.syms: here = @[s.syms[name]]
  for c in here:
    if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst: continue
    var dup = false
    for o in res:
      if sigKey(o.typ) == sigKey(c.typ): dup = true
    if not dup: res.add(c)

proc collectProcCandidates(tc: TypeChecker, name: string): seq[SymInfo] =''')

p.edit(EXPR, "generic bodies also see the instantiating module's procs",
r'''      var dup = false
      for o in result:
        if sigKey(o.typ) == sigKey(c.typ): dup = true
      if not dup: result.add(c)

# Higher = better match''',
r'''      var dup = false
      for o in result:
        if sigKey(o.typ) == sigKey(c.typ): dup = true
      if not dup: result.add(c)
  # NOTE(design): like Nim's open symbols, a generic body may call procs/operators of the module that
  # instantiates it (variables and constants of that module stay invisible).
  var src = root.homeModule.mixinFrom
  var seen = @[root.homeModule]
  while not src.isNil and src notin seen:
    result.addProcsFrom(src.scope, name)
    for i in countdown(src.activeImports.high, 0):
      if src.activeImports[i].importAllows(name):
        result.addProcsFrom(src.activeImports[i].modInfo.scope, name)
    seen.add(src)
    src = src.mixinFrom

# Higher = better match''')

p.edit(EXPR, "home module context + generic type instantiation",
r'''proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int): NType =
  if name notin tc.genericTypes:
    cfail("TypeError", "'" & name & "' is not a generic type", line, tc.curFile)
  let tmpl = tc.genericTypes[name]''',
r'''type
  HomeContext = object
    switched: bool
    home, module, mixinFrom: ModuleInfo
    globalScope: TypeScope
    file: string

# INVARIANT: every enterHome has a matching leaveHome (use `finally`); tc.scope is restored by the caller.
proc enterHome(tc: TypeChecker, home: ModuleInfo): HomeContext =
  if home.isNil or home == tc.curModule: return
  result = HomeContext(switched: true, home: home, module: tc.curModule, mixinFrom: home.mixinFrom,
                       globalScope: tc.globalScope, file: tc.curFile)
  home.mixinFrom = tc.curModule
  tc.curModule = home
  tc.globalScope = home.scope
  tc.curFile = home.absPath

proc leaveHome(tc: TypeChecker, c: HomeContext) =
  if not c.switched: return
  c.home.mixinFrom = c.mixinFrom
  tc.curModule = c.module
  tc.globalScope = c.globalScope
  tc.curFile = c.file

# The module that declared a generic template; nil for an unnamed main script / the REPL.
proc homeOfGenericType(tc: TypeChecker, name: string, tmpl: Stmt): ModuleInfo =
  for m in tc.modules.values:
    if m.genericTypes.getOrDefault(name) == tmpl: return m
  nil

proc homeOfGenericProc(tc: TypeChecker, tmpl: Stmt): ModuleInfo =
  for m in tc.modules.values:
    for t in m.genericProcs.getOrDefault(tmpl.procName):
      if t == tmpl: return m
  nil

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int, tmpl: Stmt = nil): NType =
  var tmpl = tmpl
  if tmpl.isNil:
    if name notin tc.genericTypes:
      cfail("TypeError", "'" & name & "' is not a generic type", line, tc.curFile)
    tmpl = tc.genericTypes[name]''')

p.edit(EXPR, "check the generic type body in its home module",
r'''  let snap = tc.snapshotChecker()
  tc.enterGlobalContext()
  let saved = tc.bindTypeParams(tmpl.tdGenericParams, args)
  try:
    tc.checkStmt(inst)
  finally:
    tc.unbindTypeParams(tmpl.tdGenericParams, saved)
    tc.restoreChecker(snap)''',
r'''  let snap = tc.snapshotChecker()
  let ctx = tc.enterHome(tc.homeOfGenericType(name, tmpl))
  tc.enterGlobalContext()
  let saved = tc.bindTypeParams(tmpl.tdGenericParams, args)
  try:
    tc.checkStmt(inst)
  finally:
    tc.unbindTypeParams(tmpl.tdGenericParams, saved)
    tc.restoreChecker(snap)
    tc.leaveHome(ctx)''')

p.edit(EXPR, "a qualified name is never a type parameter",
r'''    if tn.tnArgs.len == 0:
      if tn.tnName in gnames:''',
r'''    if tn.tnArgs.len == 0:
      if tn.tnModule.len == 0 and tn.tnName in gnames:''')

p.edit(EXPR, "lambda parameter types resolve in the home module",
r'''    let savedB = tc.bindTypeParams(bnames, btypes)
    try:
      for pp in ptn.tnProcParams: lamTypes.add(tc.resolveType(pp.typ))
    except NashCompileError:
      tc.unbindTypeParams(bnames, savedB)
      return false
    tc.unbindTypeParams(bnames, savedB)''',
r'''    let savedB = tc.bindTypeParams(bnames, btypes)
    let lamCtx = tc.enterHome(tc.homeOfGenericProc(tmpl))
    try:
      for pp in ptn.tnProcParams: lamTypes.add(tc.resolveType(pp.typ))
    except NashCompileError:
      return false
    finally:
      tc.leaveHome(lamCtx)
      tc.unbindTypeParams(bnames, savedB)''')

p.edit(EXPR, "generic signature resolves in the home module",
r'''  let saved = tc.bindTypeParams(names, types)
  try:
    var pTypes: seq[ProcParamType]''',
r'''  let saved = tc.bindTypeParams(names, types)
  let sigCtx = tc.enterHome(tc.homeOfGenericProc(tmpl))
  try:
    var pTypes: seq[ProcParamType]''')

p.edit(EXPR, "leave the home module after the signature",
r'''  except NashCompileError:
    tc.unbindTypeParams(names, saved)
    return false
  tc.unbindTypeParams(names, saved)''',
r'''  except NashCompileError:
    return false
  finally:
    tc.leaveHome(sigCtx)
    tc.unbindTypeParams(names, saved)''')

p.edit(EXPR, "instantiate generic procs in their home module",
r'''  let fresh = reparseGeneric(gc.tmpl.procGenericId, tc.curFile)
  fresh.procGenericNames = @[]
  fresh.procGenericConstraints = @[]
  let snap = tc.snapshotChecker()
  tc.enterGlobalContext()
  let saved = tc.bindTypeParams(gc.names, gc.types)
  try:
    tc.checkStmt(fresh)
  finally:
    tc.unbindTypeParams(gc.names, saved)
    tc.restoreChecker(snap)
  tc.pendingInst.add(fresh)
  tc.globalScope.syms[fresh.procName]''',
r'''  let snap = tc.snapshotChecker()
  let ctx = tc.enterHome(tc.homeOfGenericProc(gc.tmpl))
  var fresh: Stmt
  var info: SymInfo
  try:
    fresh = reparseGeneric(gc.tmpl.procGenericId, tc.curFile)
    fresh.procGenericNames = @[]
    fresh.procGenericConstraints = @[]
    tc.enterGlobalContext()
    let saved = tc.bindTypeParams(gc.names, gc.types)
    try:
      tc.checkStmt(fresh)
    finally:
      tc.unbindTypeParams(gc.names, saved)
      tc.restoreChecker(snap)
    info = tc.globalScope.syms[fresh.procName]
  finally:
    tc.leaveHome(ctx)
  tc.pendingInst.add(fresh)
  info''')

p.edit(EXPR, "qualified type arguments",
r'''proc exprToType(tc: TypeChecker, e: Expr): NType =
  case e.kind''',
r'''proc exprToType(tc: TypeChecker, e: Expr): NType =
  if e.kind == ekDot and e.dotTarget.kind == ekIdent:
    return tc.resolveQualifiedType(e.dotTarget.identName, e.dotField, @[], e.line)
  if e.kind == ekIndex and e.idxTarget.kind == ekDot and e.idxTarget.dotTarget.kind == ekIdent:
    return tc.resolveQualifiedType(e.idxTarget.dotTarget.identName, e.idxTarget.dotField,
                                   tc.typeArgsFromExpr(e.idxExpr), e.line)
  case e.kind''')

p.edit(EXPR, "x of mod.T",
r'''      let lt0 = tc.checkExpr(e.binLeft)
      if e.binRight.kind != ekIdent or''',
r'''      let lt0 = tc.checkExpr(e.binLeft)
      if e.binRight.kind == ekDot and e.binRight.dotTarget.kind == ekIdent:
        let qt = tc.resolveQualifiedType(e.binRight.dotTarget.identName, e.binRight.dotField, @[], e.line)
        if qt.kind == tkObject:
          e.binRight = Expr(line: e.line, kind: ekIdent, identName: qt.objName)
      if e.binRight.kind != ekIdent or''')

p.edit(EXPR, "mod.Enum.member uses the module's types",
r'''      if mods.len > 0 and e.dotTarget.dotField in tc.types:
        let et = tc.types[e.dotTarget.dotField]
        if et.kind == tkEnum:
          let idx''',
r'''      let (okT, et) = lookupModuleType(mods, e.dotTarget.dotField)
      if okT:
        if et.kind == tkEnum:
          let idx''')

p.edit(EXPR, "mod.Box[T](...) takes the template of that module",
r'''        if gname in tc.genericTypes:
          let gtargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
          let gt = tc.instantiateGenericType(gname, gtargs, e.line)
          e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gt.objName)
        elif''',
r'''        let gtmpl = lookupModuleGenericType(qmods, gname)
        if not gtmpl.isNil:
          let gtargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
          let gt = tc.instantiateGenericType(gname, gtargs, e.line, gtmpl)
          e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gt.objName)
        elif''')

p.edit(EXPR, "constructor mod.Obj(f: v)",
r'''    if e.callTarget.kind == ekIdent and e.callTarget.identName in tc.types:
      let ot = tc.types[e.callTarget.identName]''',
r'''    # `mod.Obj(f: v)` becomes the plain constructor, so the VM sees the usual shape
    if e.callTarget.kind == ekDot and e.callTarget.dotTarget.kind == ekIdent:
      let cmods = tc.lookupModuleAlias(e.callTarget.dotTarget.identName)
      if cmods.len > 0:
        let (okT, qt) = lookupModuleType(cmods, e.callTarget.dotField)
        if okT and qt.kind == tkObject:
          e.callTarget = Expr(line: e.line, kind: ekIdent, identName: qt.objName)
    if e.callTarget.kind == ekIdent and e.callTarget.identName in tc.types:
      let ot = tc.types[e.callTarget.identName]''')

p.edit(EXPR, "newException(mod.Err, msg)",
r'''        ensureExcTypes(tc)
        if e.callArgs.len != 2 or e.callArgs[0].kind != ekIdent or''',
r'''        ensureExcTypes(tc)
        if e.callArgs.len == 2 and e.callArgs[0].kind == ekDot and e.callArgs[0].dotTarget.kind == ekIdent:
          let a0 = e.callArgs[0]
          let qt = tc.resolveQualifiedType(a0.dotTarget.identName, a0.dotField, @[], e.line)
          if qt.kind == tkObject:
            e.callArgs[0] = Expr(line: e.line, kind: ekIdent, identName: qt.objName)
        if e.callArgs.len != 2 or e.callArgs[0].kind != ekIdent or''')

# ---- 11: statements ----
p.edit(STMT, "except mod.Err is rewritten to the plain name",
r'''proc checkExcBranch(tc: TypeChecker, types: seq[string], varName: string,
                    body: seq[Stmt], line: int): (bool, int) =
  var vt = tc.types["Exception"]
''', r'''proc checkExcBranch(tc: TypeChecker, types: var seq[string], varName: string,
                    body: seq[Stmt], line: int): (bool, int) =
  var vt = tc.types["Exception"]
  # INVARIANT: the VM matches exceptions by plain type name, so `mod.Err` must not survive checking
  for i in 0 ..< types.len:
    let dot = types[i].find('.')
    if dot < 0: continue
    let qt = tc.resolveQualifiedType(types[i][0 ..< dot], types[i][dot + 1 .. ^1], @[], line)
    if not isExcType(qt):
      cfail("TypeError", "'" & types[i] & "' is not an exception type", line, tc.curFile)
    types[i] = qt.objName
''')

p.edit(STMT, "record generic types of the module",
r'''      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
      return''',
r'''      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
      tc.curModule.genericTypes[s.tdName] = s
      return''')

p.edit(STMT, "record types of the module",
r'''    else:
      tc.types[s.tdName] = tc.resolveType(s.tdBody)

  of skVar:''',
r'''    else:
      tc.types[s.tdName] = tc.resolveType(s.tdBody)
    # top-level declarations only; generic instances ("Box[int]") are not members of a module
    if tc.curProcId == 0 and tc.scope == tc.globalScope and '[' notin s.tdName:
      tc.curModule.types[s.tdName] = tc.types[s.tdName]

  of skVar:''')

# ---- tests ----
p.new_file("tests/new/lib/qshapes.nash", "helper module: types",
'''type
  QPoint = object
    x: int
    y: int
  QKind = enum
    qkSmall, qkBig
  QError = object of CatchableError

proc qSum(p: QPoint): int = p.x + p.y
''')

p.new_file("tests/new/lib/qbox.nash", "helper module: generics",
'''import qshapes

type
  QBox[T] = object
    value: T
  QTagged[T] = object
    item: T
    origin: qshapes.QPoint

let qFactor = 10

proc qOrigin(): qshapes.QPoint = qshapes.QPoint(x: 7, y: 8)
proc qScale[T](v: T): int = v * qFactor
proc qDescribe[T](v: T): string = "<" & qLabel(v) & ">"
proc qShift[T](p: qshapes.QPoint, v: T): int = p.x + v
''')

p.new_file("tests/new/n275_qualified_types.nash", "qualified types and constructors",
'''import lib/qshapes

proc shiftPt(p: qshapes.QPoint, d: int): qshapes.QPoint =
  qshapes.QPoint(x: p.x + d, y: p.y + d)

var a: qshapes.QPoint = qshapes.QPoint(x: 1, y: 2)
let b = shiftPt(a, 10)
echo b.x
echo b.y
echo qshapes.qSum(b)
var pts: seq[qshapes.QPoint] = @[a, b]
echo pts.len
let k: qshapes.QKind = qshapes.QKind.qkBig
echo k == qshapes.qkBig
''')
p.new_file("tests/new/n275_qualified_types.expected", "expected output",
'''11
12
23
2
true
''')

p.new_file("tests/new/n276_qualified_generics.nash", "mod.Box[T] and generic home context",
'''import lib/qbox

let qFactor = 99

proc qLabel(v: int): string = "n=" & $v

var b: qbox.QBox[int] = qbox.QBox[int](value: 5)
echo b.value
let t = qbox.QTagged[string](item: "hi", origin: qbox.qOrigin())
echo t.item
echo t.origin.y
echo qbox.qScale(b.value)
echo qbox.qDescribe(3)
echo qbox.qShift(qbox.qOrigin(), 1)
echo qFactor
''')
p.new_file("tests/new/n276_qualified_generics.expected", "expected output",
'''5
hi
8
50
<n=3>
8
99
''')

p.new_file("tests/new/n277_qualified_except.nash", "except mod.Err and of mod.T",
'''import lib/qshapes

try:
  raise newException(qshapes.QError, "boom")
except qshapes.QError as e:
  echo e.msg
  echo e of qshapes.QError

try:
  raise newException(qshapes.QError, "again")
except ValueError, qshapes.QError:
  echo "caught"
''')
p.new_file("tests/new/n277_qualified_except.expected", "expected output",
'''boom
true
caught
''')

p.new_file("tests/new/n277b_unknown_qualified_type.nash", "error: unknown type in a module",
'''# expect-error: Unknown type 'Nope' in module 'qshapes'
import lib/qshapes
var x: qshapes.Nope
''')

# ---- docs ----
p.edit(DOC, "revision line", "**Revision 48** (2026-12-03).", "**Revision 49** (2026-12-04).")

p.edit(DOC, "history entry",
"`mod.var` assignment/mutation lowered in place to bound `ekIdent`/`ekCall` nodes (08, 10, 11; 19.6); tests n272–n274 (not yet run by the maintainer).\n",
"`mod.var` assignment/mutation lowered in place to bound `ekIdent`/`ekCall` nodes (08, 10, 11; 19.6); tests n272–n274 (not yet run by the maintainer);\n"
"rev 49 = modules round 3 `mod-3-qualified-type`: qualified types `mod.T` / `mod.Box[T]`, constructors `mod.Obj(...)`, `of mod.T`, `except mod.Err`, generic instantiation in the home module (04, 07, 08, 10, 11; 19.6); tests n275–n277b (not yet run by the maintainer).\n")

p.edit(DOC, "work board",
"in progress: round 2/10 delivered (rev 48; status: 19.6) |",
"in progress: round 3/10 delivered (rev 49; status: 19.6) |")

p.edit(DOC, "status board row",
"| 3 | `mod-3-qualified-types` | planned | n275–n277 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md` |",
"| 3 | `mod-3-qualified-type` | delivered (rev 49, base `d0c2100`) — not yet built or run | n275–n277, n277b | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; `TypeNode.tnModule`, `ModuleInfo.types`/`genericTypes`/`mixinFrom`, `resolveQualifiedType`, `enterHome`/`leaveHome` (see notes below) |")

p.edit(DOC, "round 3 notes",
"### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)",
"""**Round 3 notes (rev 49).**
* `mod.T` reads `ModuleInfo.types` / `genericTypes`, filled by `skTypeDecl` (11). `mod-4` must apply `*` visibility in `lookupModuleType` / `lookupModuleGenericType` (08), which do not use `exportScope`.
* `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs` are still global: unqualified type names are visible across modules, and two modules must not declare types of the same name (`sameType` compares names; generic instances are cached by `Name[args]`). This deviates from 19.2 item 2; `mod-6` has to resolve it.
* A generic type or proc of another module is checked in that module's context (`enterHome` / `leaveHome`, 10). Its body may still call procs and operators of the instantiating module (`ModuleInfo.mixinFrom`, `collectProcCandidates`), but not its variables or constants. Generic proc instances are declared in the home module's scope.
* Qualified forms are rewritten to plain type names (constructor, `of`, `newException`, `except`): the VM is unchanged.
* Not done: `object of mod.Parent` (the parser still expects a plain parent name).
* No new `TypeChecker` / `TypeScope` fields, so `TcSnapshot` (21) is unchanged.
* Next is Round 4 (`mod-4-export-star`): regenerate `interfaces.txt`, then provide `04, 07, 08, 10, 11, ARCHITECTURE.md`.

### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)""")

p.run()
