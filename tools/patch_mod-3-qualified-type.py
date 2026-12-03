#!/usr/bin/env python3
"""
Round 3 (mod-3-qualified-types): Qualified types `mod.Type`, `mod.Box[T]` & constructors `mod.Obj(f: v)`.
Base commit: d0c2100 (branch dev-import_namespace)
Run from the repository root:
    python3 tools/patch_mod-3-qualified-type.py --dry-run
    python3 tools/patch_mod-3-qualified-type.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-3-qualified-types",
          title="Qualified types mod.Type, mod.Box[T], constructors mod.Obj(f: v), and cross-module generic instantiation",
          requires=[])

# base commit seen by the author: d0c2100 (branch dev-import_namespace)

# ----------------------------------------------------------------------
# 1. src/04_types_ast.nim — Add tnModule to TypeNode(tnNamed)
# ----------------------------------------------------------------------
p.edit("src/04_types_ast.nim", "add tnModule to TypeNode tnNamed variant",
"""    of tnNamed:
      tnName: string
      tnArgs: seq[TypeNode]       # Box[int, string]""",
"""    of tnNamed:
      tnModule: string            # mod.TypeName / mod.Box[T] ("" when unqualified)
      tnName: string
      tnArgs: seq[TypeNode]       # Box[int, string]""")

# ----------------------------------------------------------------------
# 2. src/07_parser.nim — Parse qualified types in parseTypeNode, object of, and except
# ----------------------------------------------------------------------
p.edit("src/07_parser.nim", "parse qualified type m.Type and m.Box[T] in parseTypeNode",
"""  let nameTok = p.expect(tokIdent, "Expected type name")
  let name = nameTok.lexeme
  if name in ["ptr", "pointer"]:
    cfail("TypeError", "'" & name & "' is not supported in Nash (use 'ref')", ln, p.file)
  if name == "ref":
    let inner = p.parseTypeNode()
    inner.isRef = true
    return inner
  if name == "array":
    cfail("TypeError", "'array' is not supported; use 'seq[T]' instead", ln, p.file)
  if name == "seq":
    discard p.expect(tokLBracket, "Expected '[T]' after 'seq'")
    let elem = p.parseTypeNode()
    discard p.expect(tokRBracket)
    return TypeNode(line: ln, kind: tnSeq, tnSeqElem: elem)
  if name == "Table":
    discard p.expect(tokLBracket, "Expected '[K, V]' after 'Table'")
    let kt = p.parseTypeNode()
    discard p.expect(tokComma, "Expected ',' in Table[K, V]")
    let vt = p.parseTypeNode()
    discard p.expect(tokRBracket)
    return TypeNode(line: ln, kind: tnTable, tnTabKey: kt, tnTabVal: vt)
  if p.cur.kind == tokLBracket and p.cur.line == p.prevLine:
    discard p.advance()
    var targs = @[p.parseTypeNode()]
    while p.match(tokComma): targs.add(p.parseTypeNode())
    discard p.expect(tokRBracket, "Expected ']' after the type arguments")
    return TypeNode(line: ln, kind: tnNamed, tnName: name, tnArgs: targs)
  TypeNode(line: ln, kind: tnNamed, tnName: name)""",
"""  let nameTok = p.expect(tokIdent, "Expected type name")
  var modName = ""
  var name = nameTok.lexeme
  if name in ["ptr", "pointer"]:
    cfail("TypeError", "'" & name & "' is not supported in Nash (use 'ref')", ln, p.file)
  if name == "ref":
    let inner = p.parseTypeNode()
    inner.isRef = true
    return inner
  if p.cur.kind == tokDot and p.cur.line == p.prevLine:
    discard p.advance()
    modName = name
    name = p.expect(tokIdent, "Expected type name after '.'").lexeme
  if modName.len == 0:
    if name == "array":
      cfail("TypeError", "'array' is not supported; use 'seq[T]' instead", ln, p.file)
    if name == "seq":
      discard p.expect(tokLBracket, "Expected '[T]' after 'seq'")
      let elem = p.parseTypeNode()
      discard p.expect(tokRBracket)
      return TypeNode(line: ln, kind: tnSeq, tnSeqElem: elem)
    if name == "Table":
      discard p.expect(tokLBracket, "Expected '[K, V]' after 'Table'")
      let kt = p.parseTypeNode()
      discard p.expect(tokComma, "Expected ',' in Table[K, V]")
      let vt = p.parseTypeNode()
      discard p.expect(tokRBracket)
      return TypeNode(line: ln, kind: tnTable, tnTabKey: kt, tnTabVal: vt)
  if p.cur.kind == tokLBracket and p.cur.line == p.prevLine:
    discard p.advance()
    var targs = @[p.parseTypeNode()]
    while p.match(tokComma): targs.add(p.parseTypeNode())
    discard p.expect(tokRBracket, "Expected ']' after the type arguments")
    return TypeNode(line: ln, kind: tnNamed, tnModule: modName, tnName: name, tnArgs: targs)
  TypeNode(line: ln, kind: tnNamed, tnModule: modName, tnName: name)""")

p.edit("src/07_parser.nim", "support qualified parent type object of m.Parent",
"""  if p.match(tokObject):
    var parentName = ""
    if p.match(tokOf):
      parentName = p.expect(tokIdent, "Expected parent type name after 'of'").lexeme""",
"""  if p.match(tokObject):
    var parentName = ""
    if p.match(tokOf):
      parentName = p.expect(tokIdent, "Expected parent type name after 'of'").lexeme
      if p.cur.kind == tokDot and p.cur.line == p.prevLine:
        discard p.advance()
        parentName.add("." & p.expect(tokIdent, "Expected type name after '.'").lexeme)""")

p.edit("src/07_parser.nim", "support qualified exception types except m.MyErr:",
"""      if p.cur.kind != tokColon:
        let first = p.expect(tokIdent, "Expected exception type").lexeme
        if p.cur.kind == tokColon and not first[0].isUpperAscii():
          bVar = first                         # legacy form `except e:`  (e is the message string)
        else:
          bTypes.add(first)
          while p.match(tokComma): bTypes.add(p.expect(tokIdent, "Expected exception type").lexeme)
          if p.cur.kind == tokIdent and p.cur.lexeme == "as":
            discard p.advance()
            bVar = p.expect(tokIdent).lexeme""",
"""      if p.cur.kind != tokColon:
        var first = p.expect(tokIdent, "Expected exception type").lexeme
        if p.cur.kind == tokDot and p.cur.line == p.prevLine:
          discard p.advance()
          first.add("." & p.expect(tokIdent, "Expected exception type after '.'").lexeme)
        if p.cur.kind == tokColon and '.' notin first and not first[0].isUpperAscii():
          bVar = first                         # legacy form `except e:`  (e is the message string)
        else:
          bTypes.add(first)
          while p.match(tokComma):
            var nxt = p.expect(tokIdent, "Expected exception type").lexeme
            if p.cur.kind == tokDot and p.cur.line == p.prevLine:
              discard p.advance()
              nxt.add("." & p.expect(tokIdent, "Expected exception type after '.'").lexeme)
            bTypes.add(nxt)
          if p.cur.kind == tokIdent and p.cur.lexeme == "as":
            discard p.advance()
            bVar = p.expect(tokIdent).lexeme""")

# ----------------------------------------------------------------------
# 3. src/08_typechecker_core.nim — ModuleInfo tables & qualified type lookup
# ----------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "initialize types and genericTypes tables in newModuleInfo",
"""  result = ModuleInfo(absPath: absPath,
                      shortName: (if absPath.len > 0: splitFile(absPath).name else: ""),
                      scope: sc,
                      genericProcs: initTable[string, seq[Stmt]]())""",
"""  result = ModuleInfo(absPath: absPath,
                      shortName: (if absPath.len > 0: splitFile(absPath).name else: ""),
                      scope: sc,
                      types: initTable[string, NType](),
                      genericTypes: initTable[string, Stmt](),
                      genericProcs: initTable[string, seq[Stmt]]())""")

p.edit("src/08_typechecker_core.nim", "add type and genericType lookup helpers and update resolveTypeBase",
"""proc resolveType(tc: TypeChecker, tn: TypeNode): NType

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int): NType

proc newSetType(elem: NType): NType =
  NType(kind: tkTable, tabKey: elem, tabVal: tBool, tabIsSet: true)

# Elements need `==` and a hash: scalars, enums and tuples (objects/seqs are not supported).
proc setElemOk(t: NType): bool =
  not t.isNil and not t.isRef and t.kind in {tkInt, tkStr, tkBool, tkEnum, tkFloat, tkTuple}

# seq[T] and HashSet[T] share the read-only builtins (map, filter, any, all, foldl)
proc isSeqLike(t: NType): bool =
  t.kind == tkSeq or (t.kind == tkTable and t.tabIsSet)

proc elemOf(t: NType): NType =
  if t.kind == tkSeq: t.seqElem else: t.tabKey

proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
  case tn.kind
  of tnNamed:
    if tn.tnArgs.len > 0:
      var targs: seq[NType]
      for a in tn.tnArgs: targs.add(tc.resolveType(a))
      if tn.tnName in ["HashSet", "OrderedSet", "set"] and tn.tnName notin tc.genericTypes:
        if targs.len != 1:
          cfail("TypeError", "'" & tn.tnName & "' expects one element type, e.g. " & tn.tnName & "[int]",
                tn.line, tc.curFile)
        if not setElemOk(targs[0]):
          cfail("TypeError", "Set element type must be int, string, bool, enum, float or tuple, got '" &
                $targs[0] & "'", tn.line, tc.curFile)
        return newSetType(targs[0])
      return tc.instantiateGenericType(tn.tnName, targs, tn.line)
    if tn.tnName in tc.genericTypes and tn.tnName notin tc.types:
      cfail("TypeError", "Generic type '" & tn.tnName & "' needs type arguments (e.g. " & tn.tnName & "[int])",
            tn.line, tc.curFile)
    if tn.tnName notin tc.types:
      cfail("TypeError", "Unknown type '" & tn.tnName & "'", tn.line, tc.curFile)
    tc.types[tn.tnName]""",
"""# Looks up type `name` in `mods` (later import under the same alias wins).
proc lookupQualifiedType(tc: TypeChecker, mods: seq[ModuleInfo], name: string): (bool, NType) =
  for i in countdown(mods.high, 0):
    if name in mods[i].types: return (true, mods[i].types[name])
  (false, nil)

# Looks up generic type template `name` in `mods`, returning its (Stmt, homeModule).
proc lookupQualifiedGenericType(tc: TypeChecker, mods: seq[ModuleInfo], name: string): (bool, Stmt, ModuleInfo) =
  for i in countdown(mods.high, 0):
    if name in mods[i].genericTypes: return (true, mods[i].genericTypes[name], mods[i])
  (false, nil, nil)

# Unqualified type lookup: current module's types first, then direct activeImports, then global built-in/registered types.
proc lookupType(tc: TypeChecker, name: string): (bool, NType) =
  if not tc.curModule.isNil:
    if name in tc.curModule.types: return (true, tc.curModule.types[name])
    let imps = tc.curModule.activeImports
    for i in countdown(imps.high, 0):
      if name in imps[i].modInfo.types and imps[i].importAllows(name):
        return (true, imps[i].modInfo.types[name])
  if name in tc.types: return (true, tc.types[name])
  (false, nil)

# Unqualified generic type template lookup: current module first, then direct activeImports, then tc.genericTypes.
proc lookupGenericType(tc: TypeChecker, name: string): (bool, Stmt, ModuleInfo) =
  if not tc.curModule.isNil:
    if name in tc.curModule.genericTypes: return (true, tc.curModule.genericTypes[name], tc.curModule)
    let imps = tc.curModule.activeImports
    for i in countdown(imps.high, 0):
      if name in imps[i].modInfo.genericTypes and imps[i].importAllows(name):
        return (true, imps[i].modInfo.genericTypes[name], imps[i].modInfo)
  if name in tc.genericTypes:
    var owner = tc.curModule
    for _, m in tc.modules:
      if name in m.genericTypes and m.genericTypes[name] == tc.genericTypes[name]:
        owner = m
        break
    return (true, tc.genericTypes[name], owner)
  (false, nil, nil)

# Resolves a possibly module-qualified type name ("Type" or "mod.Type").
proc lookupNamedOrQualifiedType(tc: TypeChecker, rawName: string): (bool, NType) =
  let dot = rawName.find('.')
  if dot > 0:
    let mname = rawName[0 ..< dot]
    let tname = rawName[dot + 1 .. ^1]
    let mods = tc.lookupModuleAlias(mname)
    if mods.len > 0: return tc.lookupQualifiedType(mods, tname)
    return (false, nil)
  tc.lookupType(rawName)

proc resolveType(tc: TypeChecker, tn: TypeNode): NType

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int,
                            mods: seq[ModuleInfo] = @[]): NType

proc newSetType(elem: NType): NType =
  NType(kind: tkTable, tabKey: elem, tabVal: tBool, tabIsSet: true)

# Elements need `==` and a hash: scalars, enums and tuples (objects/seqs are not supported).
proc setElemOk(t: NType): bool =
  not t.isNil and not t.isRef and t.kind in {tkInt, tkStr, tkBool, tkEnum, tkFloat, tkTuple}

# seq[T] and HashSet[T] share the read-only builtins (map, filter, any, all, foldl)
proc isSeqLike(t: NType): bool =
  t.kind == tkSeq or (t.kind == tkTable and t.tabIsSet)

proc elemOf(t: NType): NType =
  if t.kind == tkSeq: t.seqElem else: t.tabKey

proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
  case tn.kind
  of tnNamed:
    var qmods: seq[ModuleInfo]
    if tn.tnModule.len > 0:
      qmods = tc.lookupModuleAlias(tn.tnModule)
      if qmods.len == 0:
        cfail("TypeError", "Unknown module '" & tn.tnModule & "' in type '" & tn.tnModule & "." & tn.tnName & "'",
              tn.line, tc.curFile)
    if tn.tnArgs.len > 0:
      var targs: seq[NType]
      for a in tn.tnArgs: targs.add(tc.resolveType(a))
      if tn.tnModule.len == 0 and tn.tnName in ["HashSet", "OrderedSet", "set"] and
         not tc.lookupGenericType(tn.tnName)[0]:
        if targs.len != 1:
          cfail("TypeError", "'" & tn.tnName & "' expects one element type, e.g. " & tn.tnName & "[int]",
                tn.line, tc.curFile)
        if not setElemOk(targs[0]):
          cfail("TypeError", "Set element type must be int, string, bool, enum, float or tuple, got '" &
                $targs[0] & "'", tn.line, tc.curFile)
        return newSetType(targs[0])
      return tc.instantiateGenericType(tn.tnName, targs, tn.line, qmods)
    if tn.tnModule.len > 0:
      let (gOk, _, _) = tc.lookupQualifiedGenericType(qmods, tn.tnName)
      let (tOk, qt) = tc.lookupQualifiedType(qmods, tn.tnName)
      if gOk and not tOk:
        cfail("TypeError", "Generic type '" & tn.tnModule & "." & tn.tnName &
              "' needs type arguments (e.g. " & tn.tnModule & "." & tn.tnName & "[int])", tn.line, tc.curFile)
      if not tOk:
        cfail("TypeError", "Unknown type '" & tn.tnName & "' in module '" & tn.tnModule & "'", tn.line, tc.curFile)
      return qt
    let (gOk, _, _) = tc.lookupGenericType(tn.tnName)
    let (tOk, ut) = tc.lookupType(tn.tnName)
    if gOk and not tOk:
      cfail("TypeError", "Generic type '" & tn.tnName & "' needs type arguments (e.g. " & tn.tnName & "[int])",
            tn.line, tc.curFile)
    if not tOk:
      cfail("TypeError", "Unknown type '" & tn.tnName & "'", tn.line, tc.curFile)
    ut""")

# ----------------------------------------------------------------------
# 4. src/10_typechecker_expr.nim — Cross-module generic instantiation,
#    qualified constructors, `of mod.Type`, `newException(mod.MyErr, ...)`
# ----------------------------------------------------------------------
p.edit("src/10_typechecker_expr.nim", "use lookupType and lookupQualifiedType in staticLiteralTag",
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
          return (true, e.dotField)""",
"""  of ekDot:
    if e.dotTarget.kind == ekIdent:
      let (tOk, et) = tc.lookupType(e.dotTarget.identName)
      if tOk and et.kind == tkEnum and e.dotField in et.enumMembers:
        return (true, e.dotField)
    if e.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.identName)
      if mods.len > 0:
        let (ok, info) = tc.lookupQualifiedSym(mods, e.dotField)
        if ok and info.typ.kind == tkEnum and e.dotField in info.typ.enumMembers:
          return (true, e.dotField)
    if e.dotTarget.kind == ekDot and e.dotTarget.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.dotTarget.identName)
      if mods.len > 0:
        let (tOk, et) = tc.lookupQualifiedType(mods, e.dotTarget.dotField)
        if tOk and et.kind == tkEnum and e.dotField in et.enumMembers:
          return (true, e.dotField)""")

p.edit("src/10_typechecker_expr.nim", "save curModule/globalScope/curFile in CheckerSnapshot and bindTypeParams in curModule",
"""type
  CheckerSnapshot = object
    scope: TypeScope
    curProcId, curLocalCount, loopDepth, blockDepth: int
    curRet: NType
    curIsIter, curIsFunc, iterCallOk, iterCallSeen: bool
    blockLabels: seq[string]
    exprBlockStack: seq[tuple[loopBase: int, labelBase: int]]
    fnStack: seq[tuple[procId: int, usesUp: bool]]

proc snapshotChecker(tc: TypeChecker): CheckerSnapshot =
  CheckerSnapshot(scope: tc.scope, curProcId: tc.curProcId, curLocalCount: tc.curLocalCount,
                  loopDepth: tc.loopDepth, blockDepth: tc.blockDepth, curRet: tc.curRet,
                  curIsIter: tc.curIsIter, curIsFunc: tc.curIsFunc, iterCallOk: tc.iterCallOk,
                  iterCallSeen: tc.iterCallSeen, blockLabels: tc.blockLabels,
                  exprBlockStack: tc.exprBlockStack, fnStack: tc.fnStack)

proc enterGlobalContext(tc: TypeChecker) =
  tc.scope = tc.globalScope
  tc.curProcId = 0
  tc.curLocalCount = 0
  tc.curRet = nil
  tc.curIsIter = false
  tc.curIsFunc = false
  tc.iterCallOk = false
  tc.iterCallSeen = false
  tc.loopDepth = 0
  tc.blockDepth = 0
  tc.blockLabels = @[]
  tc.exprBlockStack = @[]
  tc.fnStack = @[]

proc restoreChecker(tc: TypeChecker, s: CheckerSnapshot) =
  tc.scope = s.scope
  tc.curProcId = s.curProcId
  tc.curLocalCount = s.curLocalCount
  tc.loopDepth = s.loopDepth
  tc.blockDepth = s.blockDepth
  tc.curRet = s.curRet
  tc.curIsIter = s.curIsIter
  tc.curIsFunc = s.curIsFunc
  tc.iterCallOk = s.iterCallOk
  tc.iterCallSeen = s.iterCallSeen
  tc.blockLabels = s.blockLabels
  tc.exprBlockStack = s.exprBlockStack
  tc.fnStack = s.fnStack

# Binds type parameter names to concrete types (as ordinary type names); returns the shadowed entries.
proc bindTypeParams(tc: TypeChecker, names: seq[string], types: seq[NType]): seq[NType] =
  for i in 0 ..< names.len:
    result.add(tc.types.getOrDefault(names[i]))
    tc.types[names[i]] = types[i]

proc unbindTypeParams(tc: TypeChecker, names: seq[string], saved: seq[NType]) =
  for i in 0 ..< names.len:
    if saved[i].isNil: tc.types.del(names[i])
    else: tc.types[names[i]] = saved[i]

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int): NType =
  if name notin tc.genericTypes:
    cfail("TypeError", "'" & name & "' is not a generic type", line, tc.curFile)
  let tmpl = tc.genericTypes[name]
  if args.len != tmpl.tdGenericParams.len:
    cfail("TypeError", "Generic type '" & name & "' expects " & $tmpl.tdGenericParams.len &
          " type argument(s), got " & $args.len, line, tc.curFile)
  var mangled = name & "["
  for i in 0 ..< args.len:
    if i > 0: mangled.add(", ")
    mangled.add($args[i])
  mangled.add("]")
  if mangled in tc.types: return tc.types[mangled]
  let inst = Stmt()
  inst[] = tmpl[]
  inst.tdName = mangled
  inst.tdGenericParams = @[]
  let snap = tc.snapshotChecker()
  tc.enterGlobalContext()
  let saved = tc.bindTypeParams(tmpl.tdGenericParams, args)
  try:
    tc.checkStmt(inst)
  finally:
    tc.unbindTypeParams(tmpl.tdGenericParams, saved)
    tc.restoreChecker(snap)
  let t = tc.types[mangled]
  if t.kind == tkObject:
    t.objGenName = name
    t.objGenArgs = args
  t""",
"""type
  CheckerSnapshot = object
    scope: TypeScope
    globalScope: TypeScope
    curModule: ModuleInfo
    curFile: string
    curProcId, curLocalCount, loopDepth, blockDepth: int
    curRet: NType
    curIsIter, curIsFunc, iterCallOk, iterCallSeen: bool
    blockLabels: seq[string]
    exprBlockStack: seq[tuple[loopBase: int, labelBase: int]]
    fnStack: seq[tuple[procId: int, usesUp: bool]]

proc snapshotChecker(tc: TypeChecker): CheckerSnapshot =
  CheckerSnapshot(scope: tc.scope, globalScope: tc.globalScope, curModule: tc.curModule,
                  curFile: tc.curFile, curProcId: tc.curProcId, curLocalCount: tc.curLocalCount,
                  loopDepth: tc.loopDepth, blockDepth: tc.blockDepth, curRet: tc.curRet,
                  curIsIter: tc.curIsIter, curIsFunc: tc.curIsFunc, iterCallOk: tc.iterCallOk,
                  iterCallSeen: tc.iterCallSeen, blockLabels: tc.blockLabels,
                  exprBlockStack: tc.exprBlockStack, fnStack: tc.fnStack)

proc enterGlobalContext(tc: TypeChecker, targetMod: ModuleInfo = nil) =
  if not targetMod.isNil:
    tc.curModule = targetMod
    tc.globalScope = targetMod.scope
    if targetMod.absPath.len > 0: tc.curFile = targetMod.absPath
  tc.scope = tc.globalScope
  tc.curProcId = 0
  tc.curLocalCount = 0
  tc.curRet = nil
  tc.curIsIter = false
  tc.curIsFunc = false
  tc.iterCallOk = false
  tc.iterCallSeen = false
  tc.loopDepth = 0
  tc.blockDepth = 0
  tc.blockLabels = @[]
  tc.exprBlockStack = @[]
  tc.fnStack = @[]

proc restoreChecker(tc: TypeChecker, s: CheckerSnapshot) =
  tc.scope = s.scope
  tc.globalScope = s.globalScope
  tc.curModule = s.curModule
  tc.curFile = s.curFile
  tc.curProcId = s.curProcId
  tc.curLocalCount = s.curLocalCount
  tc.loopDepth = s.loopDepth
  tc.blockDepth = s.blockDepth
  tc.curRet = s.curRet
  tc.curIsIter = s.curIsIter
  tc.curIsFunc = s.curIsFunc
  tc.iterCallOk = s.iterCallOk
  tc.iterCallSeen = s.iterCallSeen
  tc.blockLabels = s.blockLabels
  tc.exprBlockStack = s.exprBlockStack
  tc.fnStack = s.fnStack

# Binds type parameter names to concrete types (as ordinary type names); returns the shadowed entries.
proc bindTypeParams(tc: TypeChecker, names: seq[string], types: seq[NType]): seq[NType] =
  for i in 0 ..< names.len:
    if not tc.curModule.isNil:
      result.add(tc.curModule.types.getOrDefault(names[i]))
      tc.curModule.types[names[i]] = types[i]
    else:
      result.add(tc.types.getOrDefault(names[i]))
    tc.types[names[i]] = types[i]

proc unbindTypeParams(tc: TypeChecker, names: seq[string], saved: seq[NType]) =
  for i in 0 ..< names.len:
    if saved[i].isNil:
      tc.types.del(names[i])
      if not tc.curModule.isNil: tc.curModule.types.del(names[i])
    else:
      tc.types[names[i]] = saved[i]
      if not tc.curModule.isNil: tc.curModule.types[names[i]] = saved[i]

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int,
                            mods: seq[ModuleInfo] = @[]): NType =
  let (ok, tmpl, ownerMod) = (if mods.len > 0: tc.lookupQualifiedGenericType(mods, name)
                              else: tc.lookupGenericType(name))
  if not ok:
    cfail("TypeError", "'" & name & "' is not a generic type", line, tc.curFile)
  if args.len != tmpl.tdGenericParams.len:
    cfail("TypeError", "Generic type '" & name & "' expects " & $tmpl.tdGenericParams.len &
          " type argument(s), got " & $args.len, line, tc.curFile)
  var mangled = name & "["
  for i in 0 ..< args.len:
    if i > 0: mangled.add(", ")
    mangled.add($args[i])
  mangled.add("]")
  if not ownerMod.isNil and mangled in ownerMod.types:
    let existing = ownerMod.types[mangled]
    tc.types[mangled] = existing
    if not tc.curModule.isNil: tc.curModule.types[mangled] = existing
    return existing
  if ownerMod.isNil and mangled in tc.types: return tc.types[mangled]
  let inst = Stmt()
  inst[] = tmpl[]
  inst.tdName = mangled
  inst.tdGenericParams = @[]
  let snap = tc.snapshotChecker()
  tc.enterGlobalContext(ownerMod)
  let saved = tc.bindTypeParams(tmpl.tdGenericParams, args)
  try:
    tc.checkStmt(inst)
  finally:
    tc.unbindTypeParams(tmpl.tdGenericParams, saved)
    tc.restoreChecker(snap)
  let t = (if not ownerMod.isNil and mangled in ownerMod.types: ownerMod.types[mangled] else: tc.types[mangled])
  if t.kind == tkObject:
    t.objGenName = name
    t.objGenArgs = args
  tc.types[mangled] = t
  if not tc.curModule.isNil: tc.curModule.types[mangled] = t
  t""")

p.edit("src/10_typechecker_expr.nim", "update satisfiesConstraint and instantiateGenericProc for cross-module generics",
"""    elif c in tc.types and sameType(tc.types[c], t):
      return true""",
"""    else:
      let (cOk, ct) = tc.lookupNamedOrQualifiedType(c)
      if cOk and sameType(ct, t): return true""")

p.edit("src/10_typechecker_expr.nim", "switch module context when checking and instantiating a generic proc",
"""# Can the generic proc `tmpl` be called with `args`? Infers the type arguments and builds the signature.
proc inferGenericCall(tc: TypeChecker, tmpl: Stmt, args: seq[Expr], line: int, gc: var GenCand): bool =
  let names = tmpl.procGenericNames
  var binds = initTable[string, NType]()
  if tc.explicitName == tmpl.procName:
    for i in 0 ..< min(tc.explicitTypeArgs.len, names.len): binds[names[i]] = tc.explicitTypeArgs[i]
  if args.len > tmpl.procParams.len: return false
  var lamArgs: seq[int]          # untyped lambdas wait until the other arguments have bound their type parameters
  for i in 0 ..< args.len:
    if args[i].isUntypedLambda():
      lamArgs.add(i)
      continue
    var at: NType = nil
    try:
      at = tc.checkExpr(args[i])
    except NashCompileError:
      return false
    if at.isNil or at.kind == tkNil: continue
    if not tc.unifyTypeNode(tmpl.procParams[i].typ, at, names, binds): return false
  for li in lamArgs:
    # proc(a: T): R  with T already bound: resolve the parameter types, check the lambda, unify its type to bind R
    let ptn = tmpl.procParams[li].typ
    if ptn.isNil or ptn.kind != tnProc or ptn.tnProcParams.len != args[li].lamParams.len: return false
    var bnames: seq[string]
    var btypes: seq[NType]
    for n in names:
      if n in binds:
        bnames.add(n)
        btypes.add(binds[n])
    var lamTypes: seq[NType]
    let savedB = tc.bindTypeParams(bnames, btypes)
    try:
      for pp in ptn.tnProcParams: lamTypes.add(tc.resolveType(pp.typ))
    except NashCompileError:
      tc.unbindTypeParams(bnames, savedB)
      return false
    tc.unbindTypeParams(bnames, savedB)
    hintLambdaTypes(args[li], lamTypes)
    var lamT: NType = nil
    try:
      lamT = tc.checkExpr(args[li])
    except NashCompileError:
      return false
    if not tc.unifyTypeNode(ptn, lamT, names, binds): return false
  var types: seq[NType]
  for n in names:
    if n notin binds: return false
    types.add(binds[n])
  for i in 0 ..< names.len:
    if i < tmpl.procGenericConstraints.len and tmpl.procGenericConstraints[i].len > 0:
      if not tc.satisfiesConstraint(tmpl.procGenericConstraints[i], types[i]): return false
  var fnT: NType = nil
  let saved = tc.bindTypeParams(names, types)
  try:
    var pTypes: seq[ProcParamType]
    for p in tmpl.procParams:
      pTypes.add(ProcParamType(name: p.name, typ: tc.resolveType(p.typ), isVar: p.isVar,
                               hasDefault: not p.defaultExpr.isNil, defaultExpr: p.defaultExpr))
    fnT = NType(kind: tkProc, procParams: pTypes, procRet: tc.resolveType(tmpl.procRet),
                procIsIter: tmpl.procIsIter, procIsPure: tmpl.procIsFunc)
  except NashCompileError:
    tc.unbindTypeParams(names, saved)
    return false
  tc.unbindTypeParams(names, saved)
  try:
    tc.checkProcCallSig(fnT, args, line, "'" & tmpl.procName & "'")
  except NashCompileError:
    return false
  gc = GenCand(tmpl: tmpl, names: names, types: types, fnT: fnT)
  true

# Type-checks a fresh copy of the generic proc with the type parameters bound; the copy is defined
# (as a normal global proc) right before the statement that needed it.
proc instantiateGenericProc(tc: TypeChecker, gc: GenCand, line: int): SymInfo =
  let fresh = reparseGeneric(gc.tmpl.procGenericId, tc.curFile)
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
  tc.globalScope.syms[fresh.procName]""",
"""# Finds the ModuleInfo that owns generic proc template `tmpl` (or tc.curModule if local).
proc findGenericProcModule(tc: TypeChecker, tmpl: Stmt): ModuleInfo =
  if not tc.curModule.isNil and tmpl.procName in tc.curModule.genericProcs:
    for s in tc.curModule.genericProcs[tmpl.procName]:
      if s == tmpl: return tc.curModule
  for _, m in tc.modules:
    if tmpl.procName in m.genericProcs:
      for s in m.genericProcs[tmpl.procName]:
        if s == tmpl: return m
  tc.curModule

# Can the generic proc `tmpl` be called with `args`? Infers the type arguments and builds the signature.
proc inferGenericCall(tc: TypeChecker, tmpl: Stmt, args: seq[Expr], line: int, gc: var GenCand): bool =
  let ownerMod = tc.findGenericProcModule(tmpl)
  let names = tmpl.procGenericNames
  var binds = initTable[string, NType]()
  if tc.explicitName == tmpl.procName:
    for i in 0 ..< min(tc.explicitTypeArgs.len, names.len): binds[names[i]] = tc.explicitTypeArgs[i]
  if args.len > tmpl.procParams.len: return false
  var lamArgs: seq[int]          # untyped lambdas wait until the other arguments have bound their type parameters
  for i in 0 ..< args.len:
    if args[i].isUntypedLambda():
      lamArgs.add(i)
      continue
    var at: NType = nil
    try:
      at = tc.checkExpr(args[i])
    except NashCompileError:
      return false
    if at.isNil or at.kind == tkNil: continue
    if not tc.unifyTypeNode(tmpl.procParams[i].typ, at, names, binds): return false
  for li in lamArgs:
    # proc(a: T): R  with T already bound: resolve the parameter types, check the lambda, unify its type to bind R
    let ptn = tmpl.procParams[li].typ
    if ptn.isNil or ptn.kind != tnProc or ptn.tnProcParams.len != args[li].lamParams.len: return false
    var bnames: seq[string]
    var btypes: seq[NType]
    for n in names:
      if n in binds:
        bnames.add(n)
        btypes.add(binds[n])
    var lamTypes: seq[NType]
    let savedModL = tc.curModule
    if not ownerMod.isNil: tc.curModule = ownerMod
    let savedB = tc.bindTypeParams(bnames, btypes)
    try:
      for pp in ptn.tnProcParams: lamTypes.add(tc.resolveType(pp.typ))
    except NashCompileError:
      tc.unbindTypeParams(bnames, savedB)
      tc.curModule = savedModL
      return false
    tc.unbindTypeParams(bnames, savedB)
    tc.curModule = savedModL
    hintLambdaTypes(args[li], lamTypes)
    var lamT: NType = nil
    try:
      lamT = tc.checkExpr(args[li])
    except NashCompileError:
      return false
    if not tc.unifyTypeNode(ptn, lamT, names, binds): return false
  var types: seq[NType]
  for n in names:
    if n notin binds: return false
    types.add(binds[n])
  let savedMod = tc.curModule
  if not ownerMod.isNil: tc.curModule = ownerMod
  for i in 0 ..< names.len:
    if i < tmpl.procGenericConstraints.len and tmpl.procGenericConstraints[i].len > 0:
      if not tc.satisfiesConstraint(tmpl.procGenericConstraints[i], types[i]):
        tc.curModule = savedMod
        return false
  var fnT: NType = nil
  let saved = tc.bindTypeParams(names, types)
  try:
    var pTypes: seq[ProcParamType]
    for p in tmpl.procParams:
      pTypes.add(ProcParamType(name: p.name, typ: tc.resolveType(p.typ), isVar: p.isVar,
                               hasDefault: not p.defaultExpr.isNil, defaultExpr: p.defaultExpr))
    fnT = NType(kind: tkProc, procParams: pTypes, procRet: tc.resolveType(tmpl.procRet),
                procIsIter: tmpl.procIsIter, procIsPure: tmpl.procIsFunc)
  except NashCompileError:
    tc.unbindTypeParams(names, saved)
    tc.curModule = savedMod
    return false
  tc.unbindTypeParams(names, saved)
  tc.curModule = savedMod
  try:
    tc.checkProcCallSig(fnT, args, line, "'" & tmpl.procName & "'")
  except NashCompileError:
    return false
  gc = GenCand(tmpl: tmpl, names: names, types: types, fnT: fnT)
  true

# Type-checks a fresh copy of the generic proc with the type parameters bound; the copy is defined
# (as a normal global proc) right before the statement that needed it.
proc instantiateGenericProc(tc: TypeChecker, gc: GenCand, line: int): SymInfo =
  let ownerMod = tc.findGenericProcModule(gc.tmpl)
  let file = (if not ownerMod.isNil and ownerMod.absPath.len > 0: ownerMod.absPath else: tc.curFile)
  let fresh = reparseGeneric(gc.tmpl.procGenericId, file)
  fresh.procGenericNames = @[]
  fresh.procGenericConstraints = @[]
  let snap = tc.snapshotChecker()
  tc.enterGlobalContext(ownerMod)
  let saved = tc.bindTypeParams(gc.names, gc.types)
  try:
    tc.checkStmt(fresh)
  finally:
    tc.unbindTypeParams(gc.names, saved)
    tc.restoreChecker(snap)
  tc.pendingInst.add(fresh)
  if not ownerMod.isNil: ownerMod.scope.syms[fresh.procName]
  else: tc.globalScope.syms[fresh.procName]""")

p.edit("src/10_typechecker_expr.nim", "collect unqualified generic procs from curModule and activeImports",
"""# Generic proc templates called `name` declared in `mods`.
proc collectModuleGenericProcs(mods: seq[ModuleInfo], name: string): seq[Stmt] =
  for i in countdown(mods.high, 0):
    if name in mods[i].genericProcs:
      for tmpl in mods[i].genericProcs[name]:
        result.add(tmpl)

proc userProcAccepts(tc: TypeChecker, name: string, args: seq[Expr], line: int,
                     named: seq[tuple[name: string, val: Expr]] = @[],
                     mods: seq[ModuleInfo] = @[]): (bool, NType) =
  let cands = if mods.len > 0: collectModuleProcCandidates(mods, name) else: tc.collectProcCandidates(name)
  let tmpls = if mods.len > 0: collectModuleGenericProcs(mods, name) else: tc.genericProcs.getOrDefault(name)""",
"""# Generic proc templates called `name` declared in `mods`.
proc collectModuleGenericProcs(mods: seq[ModuleInfo], name: string): seq[Stmt] =
  for i in countdown(mods.high, 0):
    if name in mods[i].genericProcs:
      for tmpl in mods[i].genericProcs[name]:
        result.add(tmpl)

# Every generic proc template called `name` visible unqualified from the current module.
proc collectGenericProcs(tc: TypeChecker, name: string): seq[Stmt] =
  if not tc.curModule.isNil:
    if name in tc.curModule.genericProcs:
      for tmpl in tc.curModule.genericProcs[name]: result.add(tmpl)
    let imps = tc.curModule.activeImports
    for i in countdown(imps.high, 0):
      if imps[i].importAllows(name) and name in imps[i].modInfo.genericProcs:
        for tmpl in imps[i].modInfo.genericProcs[name]:
          if tmpl notin result: result.add(tmpl)
  elif name in tc.genericProcs:
    result = tc.genericProcs[name]

proc userProcAccepts(tc: TypeChecker, name: string, args: seq[Expr], line: int,
                     named: seq[tuple[name: string, val: Expr]] = @[],
                     mods: seq[ModuleInfo] = @[]): (bool, NType) =
  let cands = if mods.len > 0: collectModuleProcCandidates(mods, name) else: tc.collectProcCandidates(name)
  let tmpls = if mods.len > 0: collectModuleGenericProcs(mods, name) else: tc.collectGenericProcs(name)""")

p.edit("src/10_typechecker_expr.nim", "support qualified types in exprToType",
"""proc exprToType(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekIdent:
    if e.identName in tc.genericTypes and e.identName notin tc.types:
      cfail("TypeError", "Generic type '" & e.identName & "' needs type arguments", e.line, tc.curFile)
    if e.identName notin tc.types:
      cfail("TypeError", "Unknown type '" & e.identName & "'", e.line, tc.curFile)
    return tc.types[e.identName]
  of ekIndex:
    if e.idxTarget.kind == ekIdent:
      let gname = e.idxTarget.identName
      let targs = tc.typeArgsFromExpr(e.idxExpr)
      if gname == "seq" and targs.len == 1: return NType(kind: tkSeq, seqElem: targs[0])
      if gname == "Table" and targs.len == 2: return NType(kind: tkTable, tabKey: targs[0], tabVal: targs[1])
      if gname in tc.genericTypes: return tc.instantiateGenericType(gname, targs, e.line)
    cfail("TypeError", "Invalid type argument", e.line, tc.curFile)
  else:
    cfail("TypeError", "Invalid type argument", e.line, tc.curFile)""",
"""proc exprToType(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekIdent:
    let (gOk, _, _) = tc.lookupGenericType(e.identName)
    let (tOk, t) = tc.lookupType(e.identName)
    if gOk and not tOk:
      cfail("TypeError", "Generic type '" & e.identName & "' needs type arguments", e.line, tc.curFile)
    if not tOk:
      cfail("TypeError", "Unknown type '" & e.identName & "'", e.line, tc.curFile)
    return t
  of ekDot:
    if e.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.identName)
      if mods.len > 0:
        let (gOk, _, _) = tc.lookupQualifiedGenericType(mods, e.dotField)
        let (tOk, t) = tc.lookupQualifiedType(mods, e.dotField)
        if gOk and not tOk:
          cfail("TypeError", "Generic type '" & e.dotTarget.identName & "." & e.dotField & "' needs type arguments",
                e.line, tc.curFile)
        if not tOk:
          cfail("TypeError", "Unknown type '" & e.dotField & "' in module '" & e.dotTarget.identName & "'",
                e.line, tc.curFile)
        return t
    cfail("TypeError", "Invalid type argument", e.line, tc.curFile)
  of ekIndex:
    if e.idxTarget.kind == ekIdent:
      let gname = e.idxTarget.identName
      let targs = tc.typeArgsFromExpr(e.idxExpr)
      if gname == "seq" and targs.len == 1: return NType(kind: tkSeq, seqElem: targs[0])
      if gname == "Table" and targs.len == 2: return NType(kind: tkTable, tabKey: targs[0], tabVal: targs[1])
      if tc.lookupGenericType(gname)[0]: return tc.instantiateGenericType(gname, targs, e.line)
    elif e.idxTarget.kind == ekDot and e.idxTarget.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.idxTarget.dotTarget.identName)
      let gname = e.idxTarget.dotField
      if mods.len > 0 and tc.lookupQualifiedGenericType(mods, gname)[0]:
        let targs = tc.typeArgsFromExpr(e.idxExpr)
        return tc.instantiateGenericType(gname, targs, e.line, mods)
    cfail("TypeError", "Invalid type argument", e.line, tc.curFile)
  else:
    cfail("TypeError", "Invalid type argument", e.line, tc.curFile)""")

p.edit("src/10_typechecker_expr.nim", "support qualified object type on the right side of 'of'",
"""    if e.binOp == "of":
      let lt0 = tc.checkExpr(e.binLeft)
      if e.binRight.kind != ekIdent or e.binRight.identName notin tc.types:
        cfail("TypeError", "the right side of 'of' must be an object type name", e.line, tc.curFile)
      let tt0 = tc.types[e.binRight.identName]
      if lt0.kind != tkObject or tt0.kind != tkObject:
        cfail("TypeError", "'of' requires object types, got " & $lt0 & " of " & $tt0, e.line, tc.curFile)
      e.fastOp = fboOf
      e.typ = tBool
      return e.typ""",
"""    if e.binOp == "of":
      let lt0 = tc.checkExpr(e.binLeft)
      var tt0: NType = nil
      if e.binRight.kind == ekIdent:
        let (tOk, t) = tc.lookupType(e.binRight.identName)
        if tOk: tt0 = t
      elif e.binRight.kind == ekDot and e.binRight.dotTarget.kind == ekIdent:
        let mods = tc.lookupModuleAlias(e.binRight.dotTarget.identName)
        if mods.len > 0:
          let (tOk, t) = tc.lookupQualifiedType(mods, e.binRight.dotField)
          if tOk:
            tt0 = t
            e.binRight = Expr(line: e.binRight.line, kind: ekIdent, identName: t.objName)
      if tt0.isNil:
        cfail("TypeError", "the right side of 'of' must be an object type name", e.line, tc.curFile)
      if lt0.kind != tkObject or tt0.kind != tkObject:
        cfail("TypeError", "'of' requires object types, got " & $lt0 & " of " & $tt0, e.line, tc.curFile)
      e.fastOp = fboOf
      e.typ = tBool
      return e.typ""")

p.edit("src/10_typechecker_expr.nim", "use lookupQualifiedType and lookupType for enum access in ekDot",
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
          return e.typ""",
"""  of ekDot:
    if e.dotTarget.kind == ekDot and e.dotTarget.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.dotTarget.identName)
      if mods.len > 0:
        let (tOk, et) = tc.lookupQualifiedType(mods, e.dotTarget.dotField)
        if tOk and et.kind == tkEnum:
          let idx = et.enumMembers.find(e.dotField)
          if idx < 0:
            cfail("TypeError", "'" & e.dotField & "' is not a member of enum '" & et.enumName & "'", e.line, tc.curFile)
          let idNode = Expr(line: e.line, kind: ekIdent, identName: e.dotField)
          tc.bindIdent(idNode, SymInfo(typ: et, mutable: false, isGlobal: true, isEnumConst: true, slot: idx))
          e[] = idNode[]
          return e.typ""")

p.edit("src/10_typechecker_expr.nim", "use lookupType for unqualified EnumType.member in ekDot",
"""    if e.dotTarget.kind == ekIdent and e.dotTarget.identName in tc.types:
      let et = tc.types[e.dotTarget.identName]
      if et.kind == tkEnum:
        if e.dotField notin et.enumMembers:
          cfail("TypeError", "'" & e.dotField & "' is not a member of enum '" & et.enumName & "'", e.line, tc.curFile)
        e.typ = et; return e.typ""",
"""    if e.dotTarget.kind == ekIdent:
      let (tOk, et) = tc.lookupType(e.dotTarget.identName)
      if tOk and et.kind == tkEnum:
        if e.dotField notin et.enumMembers:
          cfail("TypeError", "'" & e.dotField & "' is not a member of enum '" & et.enumName & "'", e.line, tc.curFile)
        e.typ = et; return e.typ""")

p.edit("src/10_typechecker_expr.nim", "support mod.Box[T](...) and mod.Obj(f: v) in ekCall",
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
    if e.callTarget.kind == ekIndex and e.callTarget.idxTarget.kind == ekIdent:
      let gname = e.callTarget.idxTarget.identName
      if gname in tc.genericTypes:
        let gtargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        let gt = tc.instantiateGenericType(gname, gtargs, e.line)
        e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gt.objName)
      elif gname in tc.genericProcs:
        tc.explicitName = gname
        tc.explicitTypeArgs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gname)
      elif gname in ["initHashSet", "initOrderedSet"]:
        # the node keeps its `initHashSet[T]` callee (idempotent re-checks); the VM recognises it by shape
        let sargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        if sargs.len != 1 or not setElemOk(sargs[0]):
          cfail("TypeError", "'" & gname & "[T]()' needs one element type: int, string, bool, enum, float or tuple",
                e.line, tc.curFile)
        if e.callArgs.len > 1 or e.callNamed.len > 0:
          cfail("TypeError", "'" & gname & "' takes at most the optional initialSize: int", e.line, tc.curFile)
        for ia in e.callArgs:
          if not sameType(tc.checkExpr(ia), tInt):
            cfail("TypeError", "'" & gname & "' initialSize must be int", e.line, tc.curFile)
        e.typ = newSetType(sargs[0])
        return e.typ
    if e.callTarget.kind == ekIdent and e.callTarget.identName in tc.types:
      let ot = tc.types[e.callTarget.identName]
      if ot.kind == tkObject:""",
"""  of ekCall:
    # explicit instantiation on a qualified callee:  mod.Box[int](...)   mod.first[int](xs)
    if e.callTarget.kind == ekIndex and e.callTarget.idxTarget.kind == ekDot and
       e.callTarget.idxTarget.dotTarget.kind == ekIdent:
      let qmods = tc.lookupModuleAlias(e.callTarget.idxTarget.dotTarget.identName)
      if qmods.len > 0:
        let gname = e.callTarget.idxTarget.dotField
        if tc.lookupQualifiedGenericType(qmods, gname)[0]:
          let gtargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
          let gt = tc.instantiateGenericType(gname, gtargs, e.line, qmods)
          e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gt.objName)
        elif collectModuleGenericProcs(qmods, gname).len > 0:
          tc.explicitName = gname
          tc.explicitTypeArgs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
          e.callTarget = Expr(line: e.line, kind: ekDot,
                              dotTarget: e.callTarget.idxTarget.dotTarget, dotField: gname)
    # explicit instantiation:  Box[int](...)   newBox[int](x)   Pair[int, string](...)
    if e.callTarget.kind == ekIndex and e.callTarget.idxTarget.kind == ekIdent:
      let gname = e.callTarget.idxTarget.identName
      if tc.lookupGenericType(gname)[0]:
        let gtargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        let gt = tc.instantiateGenericType(gname, gtargs, e.line)
        e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gt.objName)
      elif tc.collectGenericProcs(gname).len > 0:
        tc.explicitName = gname
        tc.explicitTypeArgs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gname)
      elif gname in ["initHashSet", "initOrderedSet"]:
        # the node keeps its `initHashSet[T]` callee (idempotent re-checks); the VM recognises it by shape
        let sargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        if sargs.len != 1 or not setElemOk(sargs[0]):
          cfail("TypeError", "'" & gname & "[T]()' needs one element type: int, string, bool, enum, float or tuple",
                e.line, tc.curFile)
        if e.callArgs.len > 1 or e.callNamed.len > 0:
          cfail("TypeError", "'" & gname & "' takes at most the optional initialSize: int", e.line, tc.curFile)
        for ia in e.callArgs:
          if not sameType(tc.checkExpr(ia), tInt):
            cfail("TypeError", "'" & gname & "' initialSize must be int", e.line, tc.curFile)
        e.typ = newSetType(sargs[0])
        return e.typ
    # qualified object construction `mod.Point(x: 1)` -> rewrite callTarget to `Point`
    if e.callTarget.kind == ekDot and e.callTarget.dotTarget.kind == ekIdent:
      let qmods = tc.lookupModuleAlias(e.callTarget.dotTarget.identName)
      if qmods.len > 0:
        let (tOk, qot) = tc.lookupQualifiedType(qmods, e.callTarget.dotField)
        if tOk and qot.kind == tkObject and
           (e.callNamed.len > 0 or (e.callArgs.len == 0 and
            collectModuleProcCandidates(qmods, e.callTarget.dotField).len == 0 and
            collectModuleGenericProcs(qmods, e.callTarget.dotField).len == 0 and
            not tc.lookupQualifiedSym(qmods, e.callTarget.dotField)[0])):
          e.callTarget = Expr(line: e.line, kind: ekIdent, identName: qot.objName)
    if e.callTarget.kind == ekIdent:
      let (tOk, ot) = tc.lookupType(e.callTarget.identName)
      if tOk and ot.kind == tkObject and
         (e.callNamed.len > 0 or (e.callArgs.len == 0 and
          tc.collectProcCandidates(e.callTarget.identName).len == 0 and
          tc.collectGenericProcs(e.callTarget.identName).len == 0 and
          not tc.scope.lookupSym(e.callTarget.identName)[0])):""")

p.edit("src/10_typechecker_expr.nim", "support newException(mod.MyErr, msg) and use collectGenericProcs",
"""      if hasNamed and builtinAcceptsNamed(fnName):
        let barr = tc.arrangeBuiltinNamed(fnName, e.callArgs, e.callNamed, e.line,
                                          tc.collectProcCandidates(fnName).len > 0 or fnName in tc.genericProcs)
        if barr.len > 0:
          e.callArgs = barr
          e.callNamed = @[]                 # INVARIANT: after checking, callNamed of a proc/builtin call is empty
      if e.callNamed.len > 0:
        let only = tc.collectProcCandidates(fnName)
        if only.len == 1 and fnName notin tc.genericProcs:
          # a single candidate: report the precise reason (unknown / duplicate / missing argument, type mismatch)
          let oargs = tc.arrangeNamedArgs(only[0].typ.procParams, e.callArgs, e.callNamed, e.line, "'" & fnName & "'")
          tc.checkProcCallSig(only[0].typ, oargs, e.line, "'" & fnName & "'")
        cfail("TypeError", "No proc '" & fnName & "' accepts these arguments (named arguments are only " &
              "supported for user-defined procs; check the parameter names and types)", e.line, tc.curFile)
      if fnName == "newException":
        ensureExcTypes(tc)
        if e.callArgs.len != 2 or e.callArgs[0].kind != ekIdent or
           e.callArgs[0].identName notin tc.types or not isExcType(tc.types[e.callArgs[0].identName]):
          cfail("TypeError", "newException(ExceptionType, message: string) expects an exception type and a string", e.line, tc.curFile)
        if not sameType(tc.checkExpr(e.callArgs[1]), tStr):
          cfail("TypeError", "newException message must be a string", e.line, tc.curFile)
        e.typ = tc.types[e.callArgs[0].identName]; return e.typ
      if fnName == "getCurrentExceptionMsg" and e.callArgs.len == 0:
        e.typ = tStr; return e.typ
      if fnName == "getCurrentException" and e.callArgs.len == 0:
        ensureExcTypes(tc)
        e.typ = tc.types["Exception"]; return e.typ
      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line)
      if isB:
        tc.checkFuncBuiltin(fnName, e.line)
        e.typ = bt; return e.typ
      if fnName in tc.genericProcs:""",
"""      if hasNamed and builtinAcceptsNamed(fnName):
        let barr = tc.arrangeBuiltinNamed(fnName, e.callArgs, e.callNamed, e.line,
                                          tc.collectProcCandidates(fnName).len > 0 or tc.collectGenericProcs(fnName).len > 0)
        if barr.len > 0:
          e.callArgs = barr
          e.callNamed = @[]                 # INVARIANT: after checking, callNamed of a proc/builtin call is empty
      if e.callNamed.len > 0:
        let only = tc.collectProcCandidates(fnName)
        if only.len == 1 and tc.collectGenericProcs(fnName).len == 0:
          # a single candidate: report the precise reason (unknown / duplicate / missing argument, type mismatch)
          let oargs = tc.arrangeNamedArgs(only[0].typ.procParams, e.callArgs, e.callNamed, e.line, "'" & fnName & "'")
          tc.checkProcCallSig(only[0].typ, oargs, e.line, "'" & fnName & "'")
        cfail("TypeError", "No proc '" & fnName & "' accepts these arguments (named arguments are only " &
              "supported for user-defined procs; check the parameter names and types)", e.line, tc.curFile)
      if fnName == "newException":
        ensureExcTypes(tc)
        var excT: NType = nil
        if e.callArgs.len == 2:
          if e.callArgs[0].kind == ekIdent:
            let (tOk, t) = tc.lookupType(e.callArgs[0].identName)
            if tOk: excT = t
          elif e.callArgs[0].kind == ekDot and e.callArgs[0].dotTarget.kind == ekIdent:
            let qmods = tc.lookupModuleAlias(e.callArgs[0].dotTarget.identName)
            if qmods.len > 0:
              let (tOk, t) = tc.lookupQualifiedType(qmods, e.callArgs[0].dotField)
              if tOk:
                excT = t
                e.callArgs[0] = Expr(line: e.callArgs[0].line, kind: ekIdent, identName: t.objName)
        if excT.isNil or not isExcType(excT):
          cfail("TypeError", "newException(ExceptionType, message: string) expects an exception type and a string", e.line, tc.curFile)
        if not sameType(tc.checkExpr(e.callArgs[1]), tStr):
          cfail("TypeError", "newException message must be a string", e.line, tc.curFile)
        e.typ = excT; return e.typ
      if fnName == "getCurrentExceptionMsg" and e.callArgs.len == 0:
        e.typ = tStr; return e.typ
      if fnName == "getCurrentException" and e.callArgs.len == 0:
        ensureExcTypes(tc)
        e.typ = tc.types["Exception"]; return e.typ
      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line)
      if isB:
        tc.checkFuncBuiltin(fnName, e.line)
        e.typ = bt; return e.typ
      if tc.collectGenericProcs(fnName).len > 0:""")

# ----------------------------------------------------------------------
# 5. src/11_typechecker_stmt.nim — Support qualified exception types in
#    checkExcBranch (normalizing in place for the VM) and populate curModule.types
# ----------------------------------------------------------------------
p.edit("src/11_typechecker_stmt.nim", "resolve qualified exception types in checkExcBranch and normalize names for the VM",
"""proc checkExcBranch(tc: TypeChecker, types: seq[string], varName: string,
                    body: seq[Stmt], line: int): (bool, int) =
  var vt = tc.types["Exception"]
  for tn in types:
    if tn notin tc.types or not isExcType(tc.types[tn]):
      cfail("TypeError", "'" & tn & "' is not an exception type", line, tc.curFile)
  if types.len == 1: vt = tc.types[types[0]]
  elif types.len == 0: vt = tStr""",
"""proc checkExcBranch(tc: TypeChecker, types: var seq[string], varName: string,
                    body: seq[Stmt], line: int): (bool, int) =
  var vt = tc.types["Exception"]
  for i in 0 ..< types.len:
    let tn = types[i]
    let (tOk, et) = tc.lookupNamedOrQualifiedType(tn)
    if not tOk or not isExcType(et):
      cfail("TypeError", "'" & tn & "' is not an exception type", line, tc.curFile)
    types[i] = et.objName
    if types.len == 1: vt = et
  if types.len == 0: vt = tStr""")

p.edit("src/11_typechecker_stmt.nim", "populate curModule.types and curModule.genericTypes in skTypeDecl",
"""  of skTypeDecl:
    if s.tdGenericParams.len > 0:
      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
      return
    case s.tdBody.kind
    of tnEnum:
      if s.tdBody.tnEnumMembers.len == 0:
        cfail("TypeError", "Enum '" & s.tdName & "' must have at least one member", s.line, tc.curFile)
      let et = NType(kind: tkEnum, enumName: s.tdName, enumMembers: s.tdBody.tnEnumMembers,
                     enumValues: s.tdBody.tnEnumValues)
      tc.types[s.tdName] = et
      for idx, m in et.enumMembers:
        tc.scope.syms[m] = SymInfo(typ: et, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)
    of tnObject:
      let objT = NType(kind: tkObject, objName: s.tdName, isRef: s.tdBody.isRef)
      tc.types[s.tdName] = objT       # registered early so `ref object` types can refer to themselves
      var fields: seq[ObjectFieldDef]
      var seen: Table[string, bool]
      let parentName = s.tdBody.tnParent
      if parentName.len > 0 and parentName != "RootObj":
        if parentName notin tc.types or tc.types[parentName].kind != tkObject:
          cfail("TypeError", "Unknown parent type '" & parentName & "' for object '" & s.tdName & "'", s.line, tc.curFile)
        let pt = tc.types[parentName]""",
"""  of skTypeDecl:
    if s.tdGenericParams.len > 0:
      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
      if not tc.curModule.isNil: tc.curModule.genericTypes[s.tdName] = s
      return
    case s.tdBody.kind
    of tnEnum:
      if s.tdBody.tnEnumMembers.len == 0:
        cfail("TypeError", "Enum '" & s.tdName & "' must have at least one member", s.line, tc.curFile)
      let et = NType(kind: tkEnum, enumName: s.tdName, enumMembers: s.tdBody.tnEnumMembers,
                     enumValues: s.tdBody.tnEnumValues)
      tc.types[s.tdName] = et
      if not tc.curModule.isNil: tc.curModule.types[s.tdName] = et
      for idx, m in et.enumMembers:
        tc.scope.syms[m] = SymInfo(typ: et, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)
    of tnObject:
      let objT = NType(kind: tkObject, objName: s.tdName, isRef: s.tdBody.isRef)
      tc.types[s.tdName] = objT       # registered early so `ref object` types can refer to themselves
      if not tc.curModule.isNil: tc.curModule.types[s.tdName] = objT
      var fields: seq[ObjectFieldDef]
      var seen: Table[string, bool]
      let parentName = s.tdBody.tnParent
      if parentName.len > 0 and parentName != "RootObj":
        let (pOk, pt) = tc.lookupNamedOrQualifiedType(parentName)
        if not pOk or pt.kind != tkObject:
          cfail("TypeError", "Unknown parent type '" & parentName & "' for object '" & s.tdName & "'", s.line, tc.curFile)""")

p.edit("src/11_typechecker_stmt.nim", "populate curModule.types for type aliases",
"""    else:
      tc.types[s.tdName] = tc.resolveType(s.tdBody)""",
"""    else:
      let aliasT = tc.resolveType(s.tdBody)
      tc.types[s.tdName] = aliasT
      if not tc.curModule.isNil: tc.curModule.types[s.tdName] = aliasT""")

# ----------------------------------------------------------------------
# 6. Tests n275–n277 (and helper modules in tests/new/lib/)
# ----------------------------------------------------------------------
p.new_file("tests/new/lib/mod_qtypes.nash", "helper module for qualified types and constructors (n275)",
"""type
  Color = enum
    red, green, blue

  Point = object
    x, y: int

  Node = ref object
    val: int
    next: Node

  IntList = seq[int]

proc makePoint(x, y: int): Point =
  Point(x: x, y: y)

proc sumPoint(p: Point): int =
  p.x + p.y
""")

p.new_file("tests/new/n275_qualified_types_and_ctor.nash", "qualified types in var/proc signatures, object construction, ref object, and fromJson",
"""import lib/mod_qtypes

# Local types with the same names do not clobber qualified mod_qtypes.* types
type
  Point = object
    label: string

var localP = Point(label: "local")
var qp: mod_qtypes.Point = mod_qtypes.Point(x: 10, y: 20)
echo localP.label, " ", qp.x, ",", qp.y

proc scale(p: mod_qtypes.Point, factor: int): mod_qtypes.Point =
  mod_qtypes.Point(x: p.x * factor, y: p.y * factor)

let sp = scale(qp, 3)
echo mod_qtypes.sumPoint(sp)

var c: mod_qtypes.Color = mod_qtypes.Color.green
echo c

var head: mod_qtypes.Node = mod_qtypes.Node(val: 7, next: nil)
var second: ref mod_qtypes.Point = newRef(mod_qtypes.Point(x: 1, y: 2))
echo head.val, " ", second.x + second.y

var xs: mod_qtypes.IntList = @[4, 5, 6]
echo xs.len, " ", xs[1]

let jp = fromJson("{\"x\": 8, \"y\": 9}", mod_qtypes.Point)
echo jp.x * jp.y
""")

p.new_file("tests/new/n275_qualified_types_and_ctor.expected", "expected output for n275",
"""local 10,20
90
green
7 3
3 5
72
""")

p.new_file("tests/new/lib/mod_qgen_err.nash", "helper module for generic types and exceptions across modules (n276)",
"""type
  SecretTag = object
    code: int

  Box[T] = object
    item: T
    tag: SecretTag

  Pair[A, B] = object
    first: A
    second: B

  AppError = object of CatchableError
    code: int

  DbError = object of AppError
    table: string

proc makeBox[T](x: T, code: int): Box[T] =
  Box[T](item: x, tag: SecretTag(code: code))

proc unbox[T](b: Box[T]): T =
  b.item

proc failDb(tbl: string, c: int) =
  var e = newException(DbError, "db failure on " & tbl)
  e.code = c
  e.table = tbl
  raise e
""")

p.new_file("tests/new/n276_qualified_generics_and_exc.nash", "qualified generic types mod.Box[T], cross-module instantiation, of mod.Err, and except mod.Err",
"""import lib/mod_qgen_err

# SecretTag is only used inside mod_qgen_err; define a conflicting local SecretTag
type
  SecretTag = object
    name: string

  LocalSubErr = object of mod_qgen_err.AppError
    detail: string

var b1: mod_qgen_err.Box[int] = mod_qgen_err.makeBox(42, 7)
echo b1.item, " ", b1.tag.code, " ", mod_qgen_err.unbox(b1)

var b2 = mod_qgen_err.Box[string](item: "hello", tag: mod_qgen_err.SecretTag(code: 99))
echo b2.item, " ", b2.tag.code

var pr: mod_qgen_err.Pair[int, string] = mod_qgen_err.Pair[int, string](first: 5, second: "five")
echo pr.first, ":", pr.second

try:
  mod_qgen_err.failDb("users", 503)
except mod_qgen_err.DbError as e:
  echo "caught DbError: ", e.msg, " code=", e.code, " tbl=", e.table
  echo e of mod_qgen_err.AppError, " ", e of mod_qgen_err.DbError

try:
  var le = newException(mod_qgen_err.AppError, "app boom")
  le.code = 400
  raise le
except mod_qgen_err.AppError as e:
  echo "caught AppError: ", e.msg, " code=", e.code

var sub = LocalSubErr(msg: "sub", code: 11, detail: "info")
echo sub of mod_qgen_err.AppError, " ", sub.detail
""")

p.new_file("tests/new/n276_qualified_generics_and_exc.expected", "expected output for n276",
"""42 7 42
hello 99
5:five
caught DbError: db failure on users code=503 tbl=users
true true
caught AppError: app boom code=400
true info
""")

p.new_file("tests/new/n277_qualified_type_err.nash", "error on unknown type in imported module",
"""# expect-error: Unknown type 'NoSuchType' in module 'mod_qtypes'
import lib/mod_qtypes

var x: mod_qtypes.NoSuchType
""")

# ----------------------------------------------------------------------
# 7. ARCHITECTURE.md — Update revision, history, work board, and 19.6
# ----------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "bump revision to 49 and record Round 3 in history",
"""**Revision 48** (2026-12-03). History: rev 1 = architecture + first collaboration rules; rev 2 = chat-based workflow, tools/, comment conventions; rev 3 = exported keyword/builtin lists, `tools/check_sync.py`, fresh-chat rule, work board;""",
"""**Revision 49** (2026-12-03). History: rev 1 = architecture + first collaboration rules; rev 2 = chat-based workflow, tools/, comment conventions; rev 3 = exported keyword/builtin lists, `tools/check_sync.py`, fresh-chat rule, work board;""")

p.edit("ARCHITECTURE.md", "append rev 49 to history header",
"""rev 48 = modules round 2 `mod-2-qualified-exp`: qualified module access `mod.sym`, `mod.proc(args)`, `mod.generic[T](args)`, `mod.EnumType.member`, and `mod.var` assignment/mutation lowered in place to bound `ekIdent`/`ekCall` nodes (08, 10, 11; 19.6); tests n272–n274 (not yet run by the maintainer).""",
"""rev 48 = modules round 2 `mod-2-qualified-exp`: qualified module access `mod.sym`, `mod.proc(args)`, `mod.generic[T](args)`, `mod.EnumType.member`, and `mod.var` assignment/mutation lowered in place to bound `ekIdent`/`ekCall` nodes (08, 10, 11; 19.6); tests n272–n274 (192 tests green);
rev 49 = modules round 3 `mod-3-qualified-types`: qualified types `mod.Type` / `mod.Box[T]`, qualified object constructors `mod.Point(x: 1)`, `mod.Box[int](...)`, `object of mod.Parent`, `x of mod.Type`, `newException(mod.MyErr, msg)`, `except mod.MyErr:`, and cross-module generic type/proc instantiation in the defining module's scope (`TypeNode.tnModule`, `ModuleInfo.types`/`genericTypes`; 04, 07, 08, 10, 11; 19.6); tests n275–n277 (not yet run by the maintainer).""")

p.edit("ARCHITECTURE.md", "update work board in 14.9 for round 3/10",
"""| Nim-grade modules, `import`/`from`/`include`/`export` & namespaces (patches `mod-1-isolation` … `mod-10-polish`, plan in section 19) | Claude / Gemini | master | 04, 06, 07, 08, 10, 11, 14, 15, 16, 17, 19, 21, 22, 24 | in progress: round 2/10 delivered (rev 48; status: 19.6) |""",
"""| Nim-grade modules, `import`/`from`/`include`/`export` & namespaces (patches `mod-1-isolation` … `mod-10-polish`, plan in section 19) | Claude / Gemini | master | 04, 06, 07, 08, 10, 11, 14, 15, 16, 17, 19, 21, 22, 24 | in progress: round 3/10 delivered (rev 49; status: 19.6) |""")

p.edit("ARCHITECTURE.md", "update Section 19.6 status board and add Round 3 notes",
"""| 3 | `mod-3-qualified-types` | planned | n275–n277 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md` |""",
"""| 3 | `mod-3-qualified-types` | delivered (rev 49, base `d0c2100`) | n275–n277 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; `TypeNode.tnModule`, `ModuleInfo.types`/`genericTypes`, `lookupType`, `lookupQualifiedType`, `lookupGenericType`, `lookupQualifiedGenericType`, `lookupNamedOrQualifiedType`, `collectGenericProcs`, cross-module generic instantiation (see notes below) |""")

p.edit("ARCHITECTURE.md", "append Round 3 notes after Round 2 notes in 19.6",
"""* Next is Round 3 (`mod-3-qualified-types`): regenerate `interfaces.txt` first (new helpers in `08` and `10`), then provide `04, 07, 08, 10, 11, ARCHITECTURE.md`.""",
"""* Next is Round 3 (`mod-3-qualified-types`): regenerate `interfaces.txt` first (new helpers in `08` and `10`), then provide `04, 07, 08, 10, 11, ARCHITECTURE.md`.

**Round 3 notes (rev 49).**
* `TypeNode.tnModule` (04/07) holds the module alias on `tnNamed` (`""` when unqualified); `parseTypeNode` (07) also handles `ref mod.Type` and `mod.Box[T]`, `parseSingleTypeDeclBody` handles `object of mod.Parent`, and `tokTry` handles `except mod.MyErr:`.
* `ModuleInfo.types` and `ModuleInfo.genericTypes` are populated in `skTypeDecl` (11) alongside `tc.types` (which the VM still reads via `syncWithTypeChecker`). `lookupType` / `lookupGenericType` (08) check `tc.curModule` first, then direct `activeImports` (via `importAllows`), and finally `tc.types` / `tc.genericTypes` for built-in types (`int`, `DateTime`, `Exception`, etc.).
* `instantiateGenericType` and `instantiateGenericProc` (10) switch `tc.curModule`, `tc.globalScope`, and `tc.curFile` (`enterGlobalContext(ownerMod)`) to the defining module while checking the instantiated declaration, so private/local helper types and symbols of the defining module are visible even when the caller has conflicting local names.
* Qualified object construction `mod.Point(x: 1)`, generic construction `mod.Box[int](...)`, `x of mod.Type`, `newException(mod.MyErr, msg)`, and `except mod.MyErr:` normalize the resolved type name in place to `ot.objName` so the VM (12/14/15) needs zero changes.
* Next is Round 4 (`mod-4-export-star`): regenerate `interfaces.txt` first, then provide `04, 07, 08, 10, 11, ARCHITECTURE.md`.""")

p.run()
