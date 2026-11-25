#!/usr/bin/env python3
"""
Nash patcher - ROUND 6  (generics)   -- apply AFTER rounds 1-5
  * Generic procs / funcs / iterators / operators:
        proc identity[T](x: T): T = x           proc mapSeq[T, U](xs: seq[T], f: proc(x: T): U): seq[U]
        proc addUp[T: int | float](a, b: T): T  (constraints: a list of types, or SomeInteger / SomeFloat / SomeNumber / Ordinal)
    Type parameters are INFERRED from the arguments (also through seq[T], Table[K, V], tuples, proc types and
    generic types such as Box[T]); explicit instantiation works too: identity[int](4).
  * Generic types:  type Box[T] = object / ref object,  type Pair[A, B] = object
        var b = Box[int](value: 5)        proc get[T](b: Box[T]): T = b.value
  * Implementation = monomorphization: every distinct instantiation is type-checked as its own ordinary
    proc / type (named e.g. Box[int]). A non-generic overload with the same signature wins over a generic one.

Limits: generic procs must be declared at the top level; no generic type aliases (type Stack[T] = seq[T]);
no default type arguments; the body is only type-checked when it is instantiated.

Usage (run from the project root, the folder that contains nash.nim and src/):
    python3 patcher_r6.py --dry-run     # check every anchor, change nothing
    python3 patcher_r6.py               # apply (originals saved to .patch_backup/r6/)
    python3 patcher_r6.py --revert      # restore the originals saved by this round

The patch is all-or-nothing: if any anchor is missing or ambiguous, NO file is touched.
"""
import argparse
import os
import shutil
import sys

ROUND = "r6"
REQUIRES = "r5"
MARKER = ".nash_patches_applied"
BACKUP_DIR = os.path.join(".patch_backup", ROUND)

# (file, description, old, new)  -- `old` must occur EXACTLY once in that file.
EDITS = []


def edit(path, desc, old, new):
    EDITS.append((path, desc, old, new))


# --------------------------------------------------------------------------- 04_types_ast
edit("src/04_types_ast.nim", "NType object: generic instantiation info",
"""      objParent: NType            # `object of Parent` (nil = no parent)
""",
"""      objParent: NType            # `object of Parent` (nil = no parent)
      objGenName: string          # generic type this object was instantiated from ("Box" for Box[int])
      objGenArgs: seq[NType]
""")

edit("src/04_types_ast.nim", "TypeNode named: generic arguments",
"""    of tnNamed:
      tnName: string
""",
"""    of tnNamed:
      tnName: string
      tnArgs: seq[TypeNode]       # Box[int, string]
""")

edit("src/04_types_ast.nim", "skTypeDecl: generic parameters",
"""    of skTypeDecl:
      tdName: string
      tdBody: TypeNode
""",
"""    of skTypeDecl:
      tdName: string
      tdBody: TypeNode
      tdGenericParams: seq[string]
""")

edit("src/04_types_ast.nim", "skProc: generic parameters",
"""      procIsFunc: bool
      procIsConv: bool
""",
"""      procIsFunc: bool
      procIsConv: bool
      procGenericNames: seq[string]
      procGenericConstraints: seq[seq[string]]
      procGenericId: int          # index into the parser's table of generic declaration tokens
""")

# --------------------------------------------------------------------------- 07_parser
edit("src/07_parser.nim", "parser: generic type application  Name[A, B]",
"""  TypeNode(line: ln, kind: tnNamed, tnName: name)

proc parsePrimary(p: var Parser): Expr =
""",
"""  if p.cur.kind == tokLBracket and p.cur.line == p.prevLine:
    discard p.advance()
    var targs = @[p.parseTypeNode()]
    while p.match(tokComma): targs.add(p.parseTypeNode())
    discard p.expect(tokRBracket, "Expected ']' after the type arguments")
    return TypeNode(line: ln, kind: tnNamed, tnName: name, tnArgs: targs)
  TypeNode(line: ln, kind: tnNamed, tnName: name)

proc parsePrimary(p: var Parser): Expr =
""")

edit("src/07_parser.nim", "parser: explicit type arguments  f[int, string](...)",
"""                      slStartBack: startBack, slEnd: second, slEndBack: endBack, slExcl: isExcl)
      else:
        discard p.expect(tokRBracket)
        result = Expr(line: bln, kind: ekIndex, idxTarget: result, idxExpr: first, idxFromBack: startBack)
""",
"""                      slStartBack: startBack, slEnd: second, slEndBack: endBack, slExcl: isExcl)
      elif p.cur.kind == tokComma:
        # `Pair[int, string]`: several type arguments are kept as an (unnamed) tuple literal
        var gItems: seq[tuple[name: string, val: Expr]] = @[("", first)]
        while p.match(tokComma): gItems.add(("", p.parseExpr(5)))
        discard p.expect(tokRBracket)
        result = Expr(line: bln, kind: ekIndex, idxTarget: result,
                      idxExpr: Expr(line: bln, kind: ekTupleLit, tupItems: gItems), idxFromBack: startBack)
      else:
        discard p.expect(tokRBracket)
        result = Expr(line: bln, kind: ekIndex, idxTarget: result, idxExpr: first, idxFromBack: startBack)
""")

edit("src/07_parser.nim", "parser: generic type declarations (name + parameters)",
"""proc parseSingleTypeDecl(p: var Parser): Stmt =
  let ln = p.cur.line
  let name = p.expect(tokIdent, "Expected type name").lexeme
  discard p.expect(tokAssign, "Expected '=' in type declaration")
""",
"""var lastTypeGenerics: seq[string]      # generic parameter names of the type declaration being parsed

proc parseSingleTypeDeclBody(p: var Parser): Stmt =
  let ln = p.cur.line
  let name = p.expect(tokIdent, "Expected type name").lexeme
  lastTypeGenerics = @[]
  if p.cur.kind == tokLBracket:
    discard p.advance()
    var gnames = @[p.expect(tokIdent, "Expected generic parameter name").lexeme]
    while p.match(tokComma): gnames.add(p.expect(tokIdent, "Expected generic parameter name").lexeme)
    discard p.expect(tokRBracket, "Expected ']' after the generic parameters")
    lastTypeGenerics = gnames
  discard p.expect(tokAssign, "Expected '=' in type declaration")
""")

edit("src/07_parser.nim", "parser: generic type declaration wrapper + token table for generic procs",
"""var forTmpCounter = 0
""",
"""proc parseSingleTypeDecl(p: var Parser): Stmt =
  result = p.parseSingleTypeDeclBody()
  result.tdGenericParams = lastTypeGenerics
  lastTypeGenerics = @[]

var genericSources: seq[seq[Token]]    # token slices of generic proc declarations (re-parsed per instantiation)

var forTmpCounter = 0
""")

edit("src/07_parser.nim", "parser: remember where a proc declaration starts",
"""    let isIterDecl = p.cur.lexeme == "iterator"
""",
"""    let procStartPos = p.pos
    let isIterDecl = p.cur.lexeme == "iterator"
""")

edit("src/07_parser.nim", "parser: generic parameters of procs",
"""    let params = p.parseParamList()
    var ret = TypeNode(line: ln, kind: tnNamed, tnName: "void")
    if p.match(tokColon): ret = p.parseTypeNode()
    discard p.expect(tokAssign, "Expected '=' before proc body")
""",
"""    var gNames: seq[string]
    var gCons: seq[seq[string]]
    if p.cur.kind == tokLBracket:
      discard p.advance()
      while true:
        gNames.add(p.expect(tokIdent, "Expected generic parameter name").lexeme)
        var cons: seq[string]
        if p.match(tokColon):
          cons.add(p.expect(tokIdent, "Expected a constraint").lexeme)
          while p.cur.kind == tokOp and p.cur.lexeme == "|":
            discard p.advance()
            cons.add(p.expect(tokIdent, "Expected a constraint").lexeme)
        gCons.add(cons)
        if not p.match(tokComma): break
      discard p.expect(tokRBracket, "Expected ']' after the generic parameters")
    let params = p.parseParamList()
    var ret = TypeNode(line: ln, kind: tnNamed, tnName: "void")
    if p.match(tokColon): ret = p.parseTypeNode()
    discard p.expect(tokAssign, "Expected '=' before proc body")
""")

edit("src/07_parser.nim", "parser: keep the tokens of generic procs",
"""    return Stmt(line: ln, kind: skProc, procName: name, procParams: params, procRet: ret, procBody: body,
                procIsIter: isIterDecl, procIsFunc: isFuncDecl, procIsConv: isConvDecl)
""",
"""    var genId = 0
    if gNames.len > 0:
      genId = genericSources.len
      genericSources.add(p.toks[procStartPos ..< p.pos])
    return Stmt(line: ln, kind: skProc, procName: name, procParams: params, procRet: ret, procBody: body,
                procIsIter: isIterDecl, procIsFunc: isFuncDecl, procIsConv: isConvDecl,
                procGenericNames: gNames, procGenericConstraints: gCons, procGenericId: genId)
""")

edit("src/07_parser.nim", "parser: re-parse a generic declaration",
"""proc parseProgram(src: string, file = ""): seq[Stmt] =
""",
"""# A fresh AST of a generic proc declaration (every instantiation is type-checked on its own copy).
proc reparseGeneric(id: int, file: string): Stmt =
  var toks = genericSources[id]
  toks.add(Token(kind: tokEof, line: toks[^1].line))
  var p2 = Parser(toks: toks, pos: 0, file: file)
  p2.parseStmt()

proc parseProgram(src: string, file = ""): seq[Stmt] =
""")

# --------------------------------------------------------------------------- 08_typechecker_core
edit("src/08_typechecker_core.nim", "TypeChecker: generic state",
"""    curIsFunc: bool          # inside a `func` body (no side effects allowed)
""",
"""    curIsFunc: bool          # inside a `func` body (no side effects allowed)
    genericTypes: Table[string, Stmt]        # `type Box[T] = ...` templates
    genericProcs: Table[string, seq[Stmt]]   # `proc f[T](...)` templates by name
    pendingInst: seq[Stmt]   # instantiated generic procs that must be defined before the current statement runs
    stmtDepth: int
    explicitName: string     # generic proc named in an explicit instantiation  f[int](x)
    explicitTypeArgs: seq[NType]
""")

edit("src/08_typechecker_core.nim", "newTypeChecker: init generic tables",
"""    loadedModules: initTable[string, bool]()
  )
""",
"""    loadedModules: initTable[string, bool](),
    genericTypes: initTable[string, Stmt](),
    genericProcs: initTable[string, seq[Stmt]]()
  )
""")

edit("src/08_typechecker_core.nim", "resolveType: generic type arguments",
"""proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
  case tn.kind
  of tnNamed:
    if tn.tnName notin tc.types:
      cfail("TypeError", "Unknown type '" & tn.tnName & "'", tn.line, tc.curFile)
    tc.types[tn.tnName]
""",
"""proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int): NType

proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
  case tn.kind
  of tnNamed:
    if tn.tnArgs.len > 0:
      var targs: seq[NType]
      for a in tn.tnArgs: targs.add(tc.resolveType(a))
      return tc.instantiateGenericType(tn.tnName, targs, tn.line)
    if tn.tnName in tc.genericTypes and tn.tnName notin tc.types:
      cfail("TypeError", "Generic type '" & tn.tnName & "' needs type arguments (e.g. " & tn.tnName & "[int])",
            tn.line, tc.curFile)
    if tn.tnName notin tc.types:
      cfail("TypeError", "Unknown type '" & tn.tnName & "'", tn.line, tc.curFile)
    tc.types[tn.tnName]
""")

# --------------------------------------------------------------------------- 10_typechecker_expr
edit("src/10_typechecker_expr.nim", "generics: inference, instantiation, new userProcAccepts",
"""proc userProcAccepts(tc: TypeChecker, name: string, args: seq[Expr], line: int): (bool, NType) =
  let cands = tc.collectProcCandidates(name)
  if cands.len == 0: return (false, nil)
  var accepted: seq[SymInfo]
  for c in cands:
    try:
      tc.checkProcCallSig(c.typ, args, line, "'" & name & "'")
      accepted.add(c)
    except NashCompileError:
      discard
  if accepted.len == 0: return (false, nil)
  var best = accepted[0]
  if accepted.len > 1:
    var bestScore = low(int)
    var tie = false
    for c in accepted:
      let sc = overloadScore(c.typ, args)
      if sc > bestScore:
        bestScore = sc
        best = c
        tie = false
      elif sc == bestScore:
        tie = true
    if tie:
      cfail("TypeError", "ambiguous call to '" & name & "': several overloads match equally well", line, tc.curFile)
""",
"""# ---- generics (monomorphization) ----
type
  GenCand = object                 # one applicable generic proc template with its inferred type arguments
    tmpl: Stmt
    names: seq[string]
    types: seq[NType]
    fnT: NType

type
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
  t

# Unifies a parameter type (syntax) with an argument type, filling in the type parameters.
proc unifyTypeNode(tc: TypeChecker, tn: TypeNode, t: NType, gnames: seq[string],
                   binds: var Table[string, NType]): bool =
  if tn.isNil or t.isNil: return true
  case tn.kind
  of tnNamed:
    if tn.tnArgs.len == 0:
      if tn.tnName in gnames:
        if tn.tnName in binds: return sameType(binds[tn.tnName], t)
        binds[tn.tnName] = t
      return true
    if t.kind != tkObject or t.objGenName != tn.tnName or t.objGenArgs.len != tn.tnArgs.len: return false
    for i in 0 ..< tn.tnArgs.len:
      if not tc.unifyTypeNode(tn.tnArgs[i], t.objGenArgs[i], gnames, binds): return false
    return true
  of tnSeq:
    if t.kind != tkSeq: return false
    return tc.unifyTypeNode(tn.tnSeqElem, t.seqElem, gnames, binds)
  of tnTable:
    if t.kind != tkTable: return false
    return tc.unifyTypeNode(tn.tnTabKey, t.tabKey, gnames, binds) and
           tc.unifyTypeNode(tn.tnTabVal, t.tabVal, gnames, binds)
  of tnTuple:
    if t.kind != tkTuple or t.tupFields.len != tn.tnTupFields.len: return false
    for i in 0 ..< tn.tnTupFields.len:
      if not tc.unifyTypeNode(tn.tnTupFields[i].typ, t.tupFields[i].typ, gnames, binds): return false
    return true
  of tnProc:
    if t.kind != tkProc or t.procParams.len != tn.tnProcParams.len: return false
    for i in 0 ..< tn.tnProcParams.len:
      if not tc.unifyTypeNode(tn.tnProcParams[i].typ, t.procParams[i].typ, gnames, binds): return false
    return tc.unifyTypeNode(tn.tnProcRet, t.procRet, gnames, binds)
  else:
    return true

proc satisfiesConstraint(tc: TypeChecker, cons: seq[string], t: NType): bool =
  for c in cons:
    if c == "SomeInteger":
      if t.kind == tkInt: return true
    elif c == "SomeFloat":
      if t.kind == tkFloat: return true
    elif c == "SomeNumber":
      if t.kind in {tkInt, tkFloat}: return true
    elif c == "Ordinal":
      if t.kind in {tkInt, tkEnum, tkBool}: return true
    elif c in tc.types and sameType(tc.types[c], t):
      return true
  false

# Can the generic proc `tmpl` be called with `args`? Infers the type arguments and builds the signature.
proc inferGenericCall(tc: TypeChecker, tmpl: Stmt, args: seq[Expr], line: int, gc: var GenCand): bool =
  let names = tmpl.procGenericNames
  var binds = initTable[string, NType]()
  if tc.explicitName == tmpl.procName:
    for i in 0 ..< min(tc.explicitTypeArgs.len, names.len): binds[names[i]] = tc.explicitTypeArgs[i]
  if args.len > tmpl.procParams.len: return false
  for i in 0 ..< args.len:
    var at: NType = nil
    try:
      at = tc.checkExpr(args[i])
    except NashCompileError:
      return false
    if at.isNil or at.kind == tkNil: continue
    if not tc.unifyTypeNode(tmpl.procParams[i].typ, at, names, binds): return false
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
  tc.globalScope.syms[fresh.procName]

proc userProcAccepts(tc: TypeChecker, name: string, args: seq[Expr], line: int): (bool, NType) =
  let cands = tc.collectProcCandidates(name)
  let tmpls = tc.genericProcs.getOrDefault(name)
  if cands.len == 0 and tmpls.len == 0: return (false, nil)
  var accepted: seq[SymInfo]
  var acceptedGen: seq[GenCand]
  for c in cands:
    try:
      tc.checkProcCallSig(c.typ, args, line, "'" & name & "'")
      accepted.add(c)
      acceptedGen.add(GenCand())
    except NashCompileError:
      discard
  for tmpl in tmpls:
    var gc: GenCand
    if tc.inferGenericCall(tmpl, args, line, gc):
      var dupe = false
      for c in accepted:
        if sigKey(c.typ) == sigKey(gc.fnT): dupe = true     # an existing overload / instance wins
      if not dupe:
        accepted.add(SymInfo(typ: gc.fnT))
        acceptedGen.add(gc)
  if tc.explicitName == name:
    tc.explicitName = ""
    tc.explicitTypeArgs = @[]
  if accepted.len == 0: return (false, nil)
  var bestIdx = 0
  if accepted.len > 1:
    var bestScore = low(int)
    var tie = false
    for i in 0 ..< accepted.len:
      var sc = overloadScore(accepted[i].typ, args)
      if not acceptedGen[i].tmpl.isNil: dec sc          # a non-generic overload wins a tie
      if sc > bestScore:
        bestScore = sc
        bestIdx = i
        tie = false
      elif sc == bestScore:
        tie = true
    if tie:
      cfail("TypeError", "ambiguous call to '" & name & "': several overloads match equally well", line, tc.curFile)
  var best = accepted[bestIdx]
  if not acceptedGen[bestIdx].tmpl.isNil:
    best = tc.instantiateGenericProc(acceptedGen[bestIdx], line)
""")

edit("src/10_typechecker_expr.nim", "explicit type arguments helpers",
"""# ---- operator overloading: operators are procs named after the operator ----
""",
"""# ---- explicit type arguments:  Box[int](...)   identity[int](4)   Pair[int, string](...) ----
proc typeArgsFromExpr(tc: TypeChecker, e: Expr): seq[NType]

proc exprToType(tc: TypeChecker, e: Expr): NType =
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
    cfail("TypeError", "Invalid type argument", e.line, tc.curFile)

proc typeArgsFromExpr(tc: TypeChecker, e: Expr): seq[NType] =
  if e.kind == ekTupleLit:
    for it in e.tupItems: result.add(tc.exprToType(it.val))
  else:
    result.add(tc.exprToType(e))

# ---- operator overloading: operators are procs named after the operator ----
""")

edit("src/10_typechecker_expr.nim", "calls: explicit instantiation of generic types and procs",
"""  of ekCall:
    if e.callTarget.kind == ekIdent and e.callTarget.identName in tc.types:
      let ot = tc.types[e.callTarget.identName]
""",
"""  of ekCall:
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
    if e.callTarget.kind == ekIdent and e.callTarget.identName in tc.types:
      let ot = tc.types[e.callTarget.identName]
""")

edit("src/10_typechecker_expr.nim", "calls: message when no generic instantiation fits",
"""      let overloadSet = tc.collectProcCandidates(fnName)
      if overloadSet.len > 1:
""",
"""      if fnName in tc.genericProcs:
        cfail("TypeError", "No instantiation of generic proc '" & fnName & "' accepts these arguments " &
              "(the type parameters cannot be inferred, or a constraint is not satisfied)", e.line, tc.curFile)
      let overloadSet = tc.collectProcCandidates(fnName)
      if overloadSet.len > 1:
""")

# --------------------------------------------------------------------------- 11_typechecker_stmt
edit("src/11_typechecker_stmt.nim", "checkStmt wrapper: define instantiated generic procs before the statement",
"""proc checkStmt(tc: TypeChecker, s: Stmt) =
  ensureExcTypes(tc)
  case s.kind
""",
"""proc checkStmtInner(tc: TypeChecker, s: Stmt)

proc checkStmt(tc: TypeChecker, s: Stmt) =
  inc tc.stmtDepth
  try:
    tc.checkStmtInner(s)
  finally:
    dec tc.stmtDepth
  if tc.stmtDepth == 0 and tc.pendingInst.len > 0:
    # generic procs instantiated while checking this top-level statement are defined right before it
    let orig = Stmt()
    orig[] = s[]
    var grp = tc.pendingInst
    tc.pendingInst = @[]
    grp.add(orig)
    s[] = Stmt(line: s.line, kind: skGroup, grpStmts: grp)[]

proc checkStmtInner(tc: TypeChecker, s: Stmt) =
  ensureExcTypes(tc)
  case s.kind
""")

edit("src/11_typechecker_stmt.nim", "type declarations: generic templates",
"""  of skTypeDecl:
    case s.tdBody.kind
    of tnEnum:
""",
"""  of skTypeDecl:
    if s.tdGenericParams.len > 0:
      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
      return
    case s.tdBody.kind
    of tnEnum:
""")

edit("src/11_typechecker_stmt.nim", "proc declarations: generic templates",
"""  of skProc:
    var pTypes: seq[ProcParamType]
    var seenDefault = false
""",
"""  of skProc:
    if s.procGenericNames.len > 0:
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "generic procs must be declared at the top level", s.line, tc.curFile)
      var tmplList = tc.genericProcs.getOrDefault(s.procName)
      tmplList.add(s)
      tc.genericProcs[s.procName] = tmplList   # type-checked when instantiated
      return
    var pTypes: seq[ProcParamType]
    var seenDefault = false
""")

# --------------------------------------------------------------------------- 15_vm_exec
edit("src/15_vm_exec.nim", "generic proc templates are not executable",
"""  of skProc:
    let pr = ProcRef(
""",
"""  of skProc:
    if s.procGenericNames.len > 0: return ExecSig(kind: sigNone)
    let pr = ProcRef(
""")


# =========================================================================== engine
def read(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def main():
    ap = argparse.ArgumentParser(description="Nash patcher (round %s)" % ROUND)
    ap.add_argument("--root", default=".", help="project root (contains nash.nim and src/)")
    ap.add_argument("--dry-run", action="store_true", help="check anchors only, change nothing")
    ap.add_argument("--revert", action="store_true", help="restore files saved by this round")
    ap.add_argument("--force", action="store_true", help="apply even if this round is marked as applied")
    args = ap.parse_args()
    os.chdir(args.root)

    if args.revert:
        if not os.path.isdir(BACKUP_DIR):
            sys.exit("Nothing to revert: %s not found" % BACKUP_DIR)
        for dirpath, _, files in os.walk(BACKUP_DIR):
            for fn in files:
                src = os.path.join(dirpath, fn)
                dst = os.path.relpath(src, BACKUP_DIR)
                shutil.copy2(src, dst)
                print("restored", dst)
        if os.path.exists(MARKER):
            lines = [l for l in read(MARKER).splitlines() if l.strip() != ROUND]
            write(MARKER, "\n".join(lines) + ("\n" if lines else ""))
        return

    applied = read(MARKER).split() if os.path.exists(MARKER) else []
    if REQUIRES not in applied and not args.force:
        sys.exit("Round %s must be applied first." % REQUIRES)
    if ROUND in applied and not args.force:
        sys.exit("Round %s is already applied (use --revert first, or --force)." % ROUND)

    files = {}
    problems = []
    for path, desc, old, new in EDITS:
        if path not in files:
            if not os.path.isfile(path):
                problems.append("%s: file not found (run from the project root)" % path)
                continue
            files[path] = read(path)
        text = files[path]
        crlf = "\r\n" in text
        o = old.replace("\n", "\r\n") if crlf else old
        n = new.replace("\n", "\r\n") if crlf else new
        cnt = text.count(o)
        if cnt != 1:
            problems.append("%s: [%s] anchor matched %d times (expected exactly 1)" % (path, desc, cnt))
            continue
        files[path] = text.replace(o, n, 1)
        print("ok   %-34s %s" % (path, desc))

    if problems:
        print("\nPATCH ABORTED - no file was changed:")
        for p in problems:
            print("  -", p)
        print("\nThe source probably differs from the version the patch was written for.")
        print("Send me the failing file(s) again and I will adjust the patch.")
        sys.exit(1)

    if args.dry_run:
        print("\nDry run OK: all %d edits match. Nothing written." % len(EDITS))
        return

    for path in files:
        bak = os.path.join(BACKUP_DIR, path)
        os.makedirs(os.path.dirname(bak), exist_ok=True)
        if not os.path.exists(bak):
            shutil.copy2(path, bak)
        write(path, files[path])
    with open(MARKER, "a", encoding="utf-8") as f:
        f.write(ROUND + "\n")
    print("\nApplied %d edits to %d files. Backups: %s" % (len(EDITS), len(files), BACKUP_DIR))
    print("Next: rebuild nash, then run  python3 run_tests.py")


if __name__ == "__main__":
    main()
