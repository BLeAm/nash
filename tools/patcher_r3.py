#!/usr/bin/env python3
"""
Nash patcher - ROUND 3  (iterators + full `for`)   -- apply AFTER rounds 1 and 2
  * `iterator name(params): T =` with `yield` (Nim-style INLINE iterators: the loop body runs at each yield,
    so infinite iterators, break / continue / return / labelled break and try/finally all work)
  * for x in myIter(args)  /  for a, b in myIter() (iterator yields a tuple)  /  for x in obj.myIter()
  * for x in obj  ->  calls a user-defined `iterator items(o: Obj)`   (2 vars -> `iterator pairs(o: Obj)`)
  * tuple patterns:  for (a, b) in xs  /  for i, (a, b) in xs  /  for ((a, b), c) in xs
  * builtin helpers: countup / countdown (lazy inside `for`), pairs, enumerate, zip, items
      for k, v in pairs(table)     for i, x in enumerate(xs)     for a, b in zip(xs, ys)

Not included (needs coroutines / generics): closure iterators (.next / finished), mitems / mpairs,
generic iterators (round 6).

Usage (run from the project root, the folder that contains nash.nim and src/):
    python3 patcher_r3.py --dry-run     # check every anchor, change nothing
    python3 patcher_r3.py               # apply (originals saved to .patch_backup/r3/)
    python3 patcher_r3.py --revert      # restore the originals saved by this round

The patch is all-or-nothing: if any anchor is missing or ambiguous, NO file is touched.
"""
import argparse
import os
import shutil
import sys

ROUND = "r3"
REQUIRES = "r2"
MARKER = ".nash_patches_applied"
BACKUP_DIR = os.path.join(".patch_backup", ROUND)

# (file, description, old, new)  -- `old` must occur EXACTLY once in that file.
EDITS = []


def edit(path, desc, old, new):
    EDITS.append((path, desc, old, new))


# --------------------------------------------------------------------------- 04_types_ast
edit("src/04_types_ast.nim", "NType proc: iterator flag",
"""    of tkProc:
      procParams: seq[ProcParamType]
      procRet: NType
""",
"""    of tkProc:
      procParams: seq[ProcParamType]
      procRet: NType
      procIsIter: bool
""")

edit("src/04_types_ast.nim", "skFor: iterator / counting / unpack flags",
"""      forIter: Expr
      forBody: seq[Stmt]
""",
"""      forIter: Expr
      forBody: seq[Stmt]
      forIsIter: bool       # iterating a user-defined inline iterator
      forCount: int         # 1 = countup(...), 2 = countdown(...): allocation-free counting loop
      forUnpack: bool       # items are tuples unpacked into the loop variables (pairs/enumerate/zip)
""")

edit("src/04_types_ast.nim", "skProc: iterator flag",
"""      procUsesUp: bool
      procBody: seq[Stmt]
""",
"""      procUsesUp: bool
      procBody: seq[Stmt]
      procIsIter: bool
""")

edit("src/04_types_ast.nim", "skReturn: yield flag",
"""    of skReturn:
      retExpr: Expr
""",
"""    of skReturn:
      retExpr: Expr
      retIsYield: bool      # `yield expr` (inside an iterator)
""")

# --------------------------------------------------------------------------- 06_lexer
edit("src/06_lexer.nim", "keywords: iterator (as proc), yield (as return)",
"""        of "proc": tokProc
        of "return": tokReturn
""",
"""        of "proc", "iterator": tokProc
        of "return", "yield": tokReturn
""")

# --------------------------------------------------------------------------- 07_parser
edit("src/07_parser.nim", "parser: loop-variable patterns",
"""proc parseStmt(p: var Parser): Stmt =
  while p.match(tokNewline): discard
  let ln = p.cur.line
""",
"""var forTmpCounter = 0

# One loop target: a name, or a (possibly nested) tuple pattern like `(a, (b, c))`.
# A pattern becomes a hidden loop variable plus `let (a, ...) = <hidden>` statements that are
# added to `unpack` (they are placed at the top of the loop body).
proc parseForTarget(p: var Parser, unpack: var seq[Stmt]): string =
  if p.cur.kind != tokLParen:
    return p.expect(tokIdent, "Expected loop variable").lexeme
  let ln = p.cur.line
  discard p.advance()
  var names: seq[string]
  var subUnpack: seq[Stmt]
  names.add(p.parseForTarget(subUnpack))
  while p.match(tokComma): names.add(p.parseForTarget(subUnpack))
  discard p.expect(tokRParen, "Expected ')' to close the loop pattern")
  inc forTmpCounter
  let tmp = "_for_t" & $forTmpCounter
  unpack.add(Stmt(line: ln, kind: skVar, varIsLet: true, varNames: names,
                  varInit: Expr(line: ln, kind: ekIdent, identName: tmp)))
  for sub in subUnpack: unpack.add(sub)
  return tmp

proc parseStmt(p: var Parser): Stmt =
  while p.match(tokNewline): discard
  let ln = p.cur.line
""")

edit("src/07_parser.nim", "parser: for with any number of targets / patterns",
"""    var vars = @[p.expect(tokIdent, "Expected loop variable").lexeme]
    if p.match(tokComma):
      vars.add(p.expect(tokIdent, "Expected second loop variable").lexeme)
    discard p.expect(tokIn, "Expected 'in' in 'for' loop")
    let iter = p.parseExpr()
    discard p.expect(tokColon, "Expected ':' after 'for' header")
    return Stmt(line: ln, kind: skFor, forVars: vars, forIter: iter, forBody: p.parseBlock())
""",
"""    var unpack: seq[Stmt]
    var vars = @[p.parseForTarget(unpack)]
    while p.match(tokComma):
      vars.add(p.parseForTarget(unpack))
    discard p.expect(tokIn, "Expected 'in' in 'for' loop")
    let iter = p.parseExpr()
    discard p.expect(tokColon, "Expected ':' after 'for' header")
    let loopBody = unpack & p.parseBlock()
    return Stmt(line: ln, kind: skFor, forVars: vars, forIter: iter, forBody: loopBody)
""")

edit("src/07_parser.nim", "parser: `iterator` declaration",
"""  of tokProc:
    discard p.advance()
    let name = p.expect(tokIdent, "Expected proc name").lexeme
""",
"""  of tokProc:
    let isIterDecl = p.cur.lexeme == "iterator"
    discard p.advance()
    let name = p.expect(tokIdent, (if isIterDecl: "Expected iterator name" else: "Expected proc name")).lexeme
""")

edit("src/07_parser.nim", "parser: iterator flag on the proc statement",
"""    return Stmt(line: ln, kind: skProc, procName: name, procParams: params, procRet: ret, procBody: body)
""",
"""    return Stmt(line: ln, kind: skProc, procName: name, procParams: params, procRet: ret, procBody: body,
                procIsIter: isIterDecl)
""")

edit("src/07_parser.nim", "parser: `yield`",
"""  of tokReturn:
    discard p.advance()
    var e: Expr = nil
    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      e = p.parseExpr()
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skReturn, retExpr: e)
""",
"""  of tokReturn:
    let isYield = p.cur.lexeme == "yield"
    discard p.advance()
    var e: Expr = nil
    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      e = p.parseExpr()
    elif isYield:
      cfail("ParseError", "'yield' requires a value", ln, p.file)
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skReturn, retExpr: e, retIsYield: isYield)
""")

# --------------------------------------------------------------------------- 08_typechecker_core
edit("src/08_typechecker_core.nim", "TypeChecker: iterator state",
"""    curRet: NType
    loopDepth: int
""",
"""    curRet: NType
    curIsIter: bool          # inside an `iterator` body (where `yield` is allowed)
    iterCallOk: bool         # the `for` header is being checked: one iterator call is allowed
    iterCallSeen: bool       # an iterator call was accepted while checking the `for` header
    loopDepth: int
""")

# --------------------------------------------------------------------------- 10_typechecker_expr
edit("src/10_typechecker_expr.nim", "iterator calls only in `for`",
"""  try:
    tc.checkProcCallSig(sinfo.typ, args, line, "'" & name & "'")
    return (true, sinfo.typ.procRet)
  except NashCompileError:
    return (false, nil)
""",
"""  try:
    tc.checkProcCallSig(sinfo.typ, args, line, "'" & name & "'")
  except NashCompileError:
    return (false, nil)
  if sinfo.typ.procIsIter:
    if not tc.iterCallOk:
      cfail("TypeError", "iterator '" & name & "' can only be used in a 'for' loop", line, tc.curFile)
    tc.iterCallOk = false
    tc.iterCallSeen = true
  return (true, sinfo.typ.procRet)
""")

edit("src/10_typechecker_expr.nim", "lambda: yield is not allowed inside (save)",
"""    let savedRet = tc.curRet
    let savedProcId = tc.curProcId
    let savedLocalCount = tc.curLocalCount
    let newPid = tc.nextProcId; inc tc.nextProcId
    tc.curProcId = newPid
""",
"""    let savedRet = tc.curRet
    let savedIterL = tc.curIsIter
    tc.curIsIter = false
    let savedProcId = tc.curProcId
    let savedLocalCount = tc.curLocalCount
    let newPid = tc.nextProcId; inc tc.nextProcId
    tc.curProcId = newPid
""")

edit("src/10_typechecker_expr.nim", "lambda: restore iterator state",
"""    tc.curRet = savedRet
    tc.curProcId = savedProcId
    tc.curLocalCount = savedLocalCount
    e.typ = NType(kind: tkProc, procParams: pTypes, procRet: retT)
""",
"""    tc.curRet = savedRet
    tc.curIsIter = savedIterL
    tc.curProcId = savedProcId
    tc.curLocalCount = savedLocalCount
    e.typ = NType(kind: tkProc, procParams: pTypes, procRet: retT)
""")

# --------------------------------------------------------------------------- 09_typechecker_builtins
edit("src/09_typechecker_builtins.nim", "builtins: countup, countdown, items, pairs, enumerate",
"""    return (true, NType(kind: tkSeq, seqElem: t0.tabVal))
  else:
    return (false, nil)
""",
"""    return (true, NType(kind: tkSeq, seqElem: t0.tabVal))
  of "countup", "countdown":
    reqCount(2, 3)
    for i in 0 ..< args.len:
      if not sameType(argT(i), tInt):
        cfail("TypeError", "'" & name & "' arguments must be int", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tInt))
  of "items":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind == tkSeq: return (true, t0)
    if t0.kind == tkStr: return (true, NType(kind: tkSeq, seqElem: tStr))
    cfail("TypeError", "'items' requires seq[T] or string", line, tc.curFile)
  of "pairs":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind == tkSeq:
      return (true, NType(kind: tkSeq, seqElem: NType(kind: tkTuple, tupFields: @[("", tInt), ("", t0.seqElem)])))
    if t0.kind == tkStr:
      return (true, NType(kind: tkSeq, seqElem: NType(kind: tkTuple, tupFields: @[("", tInt), ("", tStr)])))
    if t0.kind == tkTable:
      return (true, NType(kind: tkSeq, seqElem: NType(kind: tkTuple, tupFields: @[("", t0.tabKey), ("", t0.tabVal)])))
    cfail("TypeError", "'pairs' requires seq[T], string or Table[K, V]", line, tc.curFile)
  of "enumerate":
    reqCount(1, 2)
    if args.len == 2 and not sameType(argT(1), tInt):
      cfail("TypeError", "'enumerate' start must be int", line, tc.curFile)
    let t0 = argT(0)
    if t0.kind == tkSeq:
      return (true, NType(kind: tkSeq, seqElem: NType(kind: tkTuple, tupFields: @[("", tInt), ("", t0.seqElem)])))
    if t0.kind == tkStr:
      return (true, NType(kind: tkSeq, seqElem: NType(kind: tkTuple, tupFields: @[("", tInt), ("", tStr)])))
    cfail("TypeError", "'enumerate' requires seq[T] or string", line, tc.curFile)
  else:
    return (false, nil)
""")

# --------------------------------------------------------------------------- 11_typechecker_stmt
edit("src/11_typechecker_stmt.nim", "isIterBuiltinCall helper",
"""proc checkStmt(tc: TypeChecker, s: Stmt) =
  ensureExcTypes(tc)
  case s.kind
""",
"""# `pairs(x)` / `enumerate(x)` / `zip(a, b)` (builtin): `for a, b in ...` unpacks each yielded tuple.
proc isIterBuiltinCall(tc: TypeChecker, e: Expr): bool =
  if e.kind != ekCall: return false
  var nm = ""
  if e.callTarget.kind == ekIdent: nm = e.callTarget.identName
  elif e.callTarget.kind == ekDot: nm = e.callTarget.dotField
  nm in ["pairs", "enumerate", "zip"] and not tc.scope.lookupSym(nm)[0]

proc checkStmt(tc: TypeChecker, s: Stmt) =
  ensureExcTypes(tc)
  case s.kind
""")

edit("src/11_typechecker_stmt.nim", "for: counting loops, iterators, user items/pairs",
"""    let it = tc.checkExpr(s.forIter)
    let saved = tc.scope
    tc.scope = newScope(saved)
    if s.forVars.len == 1:
      let elemT = case it.kind
""",
"""    s.forUnpack = false
    # countup / countdown: allocation-free counting loops
    if s.forVars.len == 1 and s.forIter.kind == ekCall and s.forIter.callTarget.kind == ekIdent and
       s.forIter.callTarget.identName in ["countup", "countdown"] and
       s.forIter.callArgs.len in 2 .. 3 and not tc.scope.lookupSym(s.forIter.callTarget.identName)[0]:
      for a in s.forIter.callArgs:
        if not sameType(tc.checkExpr(a), tInt):
          cfail("TypeError", "'" & s.forIter.callTarget.identName & "' arguments must be int", s.line, tc.curFile)
      s.forCount = (if s.forIter.callTarget.identName == "countup": 1 else: 2)
      let savedC = tc.scope
      tc.scope = newScope(savedC)
      let (_, slC) = tc.allocVarSlot(s.forVars[0], tInt, false)
      s.forSlots.add(slC)
      inc tc.loopDepth
      for st in s.forBody: tc.checkStmt(st)
      dec tc.loopDepth
      tc.scope = savedC
      return
    s.forCount = 0
    tc.iterCallOk = (s.forIter.kind == ekCall)
    tc.iterCallSeen = false
    let it = tc.checkExpr(s.forIter)
    tc.iterCallOk = false
    s.forIsIter = tc.iterCallSeen
    tc.iterCallSeen = false
    if not s.forIsIter and it.kind notin {tkSeq, tkStr, tkTable, tkJson}:
      # a user-defined `iterator items(o: T)` / `iterator pairs(o: T)` makes `for x in obj` work
      let aname = (if s.forVars.len == 1: "items" else: "pairs")
      let (okA, ainfo) = tc.scope.lookupSym(aname)
      if okA and not ainfo.typ.isNil and ainfo.typ.kind == tkProc and ainfo.typ.procIsIter:
        s.forIter = Expr(line: s.line, kind: ekCall,
                         callTarget: Expr(line: s.line, kind: ekIdent, identName: aname),
                         callArgs: @[s.forIter])
        tc.checkStmt(s)
        return
    let saved = tc.scope
    tc.scope = newScope(saved)
    if s.forIsIter:
      if s.forVars.len == 1:
        let (_, slI) = tc.allocVarSlot(s.forVars[0], it, false)
        s.forSlots.add(slI)
      else:
        if it.kind != tkTuple or it.tupFields.len != s.forVars.len:
          cfail("TypeError", "the iterator yields " & $it & ", which cannot be unpacked into " &
                $s.forVars.len & " loop variables", s.line, tc.curFile)
        for vi in 0 ..< s.forVars.len:
          let (_, slI) = tc.allocVarSlot(s.forVars[vi], it.tupFields[vi].typ, false)
          s.forSlots.add(slI)
      inc tc.loopDepth
      for st in s.forBody: tc.checkStmt(st)
      dec tc.loopDepth
      tc.scope = saved
      return
    if s.forVars.len == 1:
      let elemT = case it.kind
""")

edit("src/11_typechecker_stmt.nim", "for: pairs/enumerate/zip unpack their tuples",
"""      of tkSeq:
        let (_, sl0) = tc.allocVarSlot(s.forVars[0], tInt, false)
        let (_, sl1) = tc.allocVarSlot(s.forVars[1], it.seqElem, false)
        s.forSlots = @[sl0, sl1]
""",
"""      of tkSeq:
        if tc.isIterBuiltinCall(s.forIter) and it.seqElem.kind == tkTuple and
           it.seqElem.tupFields.len == s.forVars.len:
          s.forUnpack = true
          s.forSlots = @[]
          for vi in 0 ..< s.forVars.len:
            let (_, slU) = tc.allocVarSlot(s.forVars[vi], it.seqElem.tupFields[vi].typ, false)
            s.forSlots.add(slU)
        else:
          let (_, sl0) = tc.allocVarSlot(s.forVars[0], tInt, false)
          let (_, sl1) = tc.allocVarSlot(s.forVars[1], it.seqElem, false)
          s.forSlots = @[sl0, sl1]
""")

edit("src/11_typechecker_stmt.nim", "proc: iterator return type / var params",
"""    let retT = tc.resolveType(s.procRet)
    let fnT = NType(kind: tkProc, procParams: pTypes, procRet: retT)
    s.procResolvedType = fnT
""",
"""    let retT = tc.resolveType(s.procRet)
    if s.procIsIter:
      if retT.kind == tkVoid:
        cfail("TypeError", "iterator '" & s.procName & "' must declare the type it yields, e.g. iterator " &
              s.procName & "(...): int", s.line, tc.curFile)
      for ipt in pTypes:
        if ipt.isVar:
          cfail("TypeError", "iterator '" & s.procName & "': 'var' parameters are not supported", s.line, tc.curFile)
    let fnT = NType(kind: tkProc, procParams: pTypes, procRet: retT, procIsIter: s.procIsIter)
    s.procResolvedType = fnT
""")

edit("src/11_typechecker_stmt.nim", "iterators have no `result` variable",
"""    s.procResultSlot = -1
    if retT.kind != tkVoid:
      let (_, rSlot) = tc.allocVarSlot("result", retT, true)
""",
"""    s.procResultSlot = -1
    if retT.kind != tkVoid and not s.procIsIter:
      let (_, rSlot) = tc.allocVarSlot("result", retT, true)
""")

edit("src/11_typechecker_stmt.nim", "proc body: iterator state, no implicit result for iterators",
"""    tc.curRet = retT
    for i in 0 ..< s.procBody.len:
      if i == s.procBody.len - 1 and retT.kind != tkVoid and s.procBody[i].kind == skExpr:
""",
"""    tc.curRet = retT
    let savedIter = tc.curIsIter
    tc.curIsIter = s.procIsIter
    for i in 0 ..< s.procBody.len:
      if i == s.procBody.len - 1 and retT.kind != tkVoid and not s.procIsIter and s.procBody[i].kind == skExpr:
""")

edit("src/11_typechecker_stmt.nim", "proc body: no tail conversion for iterators",
"""      tc.checkStmt(s.procBody[i])
      if i == s.procBody.len - 1 and retT.kind != tkVoid:
        convertTailValue(s.procBody, retT)
""",
"""      tc.checkStmt(s.procBody[i])
      if i == s.procBody.len - 1 and retT.kind != tkVoid and not s.procIsIter:
        convertTailValue(s.procBody, retT)
""")

edit("src/11_typechecker_stmt.nim", "restore iterator state; yield checks",
"""    tc.curRet = savedRet
    tc.curProcId = savedProcId
    tc.curLocalCount = savedLocalCount

  of skReturn:
    if tc.curProcId == 0:
      cfail("TypeError", "'return' is only allowed inside a proc", s.line, tc.curFile)
""",
"""    tc.curRet = savedRet
    tc.curIsIter = savedIter
    tc.curProcId = savedProcId
    tc.curLocalCount = savedLocalCount

  of skReturn:
    if s.retIsYield and not tc.curIsIter:
      cfail("TypeError", "'yield' is only allowed inside an iterator", s.line, tc.curFile)
    if tc.curProcId == 0:
      cfail("TypeError", "'return' is only allowed inside a proc", s.line, tc.curFile)
    if tc.curIsIter and not s.retIsYield and not s.retExpr.isNil:
      cfail("TypeError", "'return' in an iterator cannot carry a value; use 'yield'", s.line, tc.curFile)
""")

# --------------------------------------------------------------------------- 12_vm_core
edit("src/12_vm_core.nim", "YieldCtx type",
"""  ActiveFrame = object
    procId: int
    fp: int
    localCount: int
""",
"""  # One active `for ... in myIterator(...)` loop: every `yield` runs the loop body in the caller's frame.
  YieldCtx = object
    forStmt: Stmt
    callerFp: int
    callerClosure: ProcRef
    outSig: ExecSig        # how the loop body left the loop (break / return / labelled break)
  ActiveFrame = object
    procId: int
    fp: int
    localCount: int
""")

edit("src/12_vm_core.nim", "VM: yield stack",
"""    excStack: seq[Val]   # exceptions currently being handled (bare `raise`, getCurrentException)
""",
"""    excStack: seq[Val]   # exceptions currently being handled (bare `raise`, getCurrentException)
    yieldStack: seq[YieldCtx]   # active inline-iterator loops (innermost last)
""")

# --------------------------------------------------------------------------- 13_vm_builtins
edit("src/13_vm_builtins.nim", "builtins: countup, countdown, items, pairs, enumerate",
"""    of "keys":
      let t = av(0)
""",
"""    of "countup", "countdown":
      let a = av(0).vInt
      let b = av(1).vInt
      let step = if args.len == 3: av(2).vInt else: 1
      if step <= 0: rfail("'" & name & "' step must be positive", line)
      var res: seq[Val]
      var i = a
      if name == "countup":
        while i <= b:
          res.add(Val(kind: vkInt, vInt: i))
          if i > high(int) - step: break
          i += step
      else:
        while i >= b:
          res.add(Val(kind: vkInt, vInt: i))
          if i < low(int) + step: break
          i -= step
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
    of "items":
      let t = av(0)
      if t.kind == vkStr:
        var cs: seq[Val]
        for ch in t.vStr: cs.add(Val(kind: vkStr, vStr: $ch))
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cs)))
      return (true, t)
    of "pairs":
      let t = av(0)
      var res: seq[Val]
      if t.kind == vkTable:
        for k, v in t.vTab.data:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", k), ("", cloneValueSemantics(v))])))
      elif t.kind == vkStr:
        var i = 0
        for ch in t.vStr:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: i)), ("", Val(kind: vkStr, vStr: $ch))])))
          inc i
      else:
        for i, x in t.vSeq.data:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: i)), ("", x)])))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
    of "enumerate":
      let t = av(0)
      let start = if args.len == 2: av(1).vInt else: 0
      var res: seq[Val]
      if t.kind == vkStr:
        var i = start
        for ch in t.vStr:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: i)), ("", Val(kind: vkStr, vStr: $ch))])))
          inc i
      else:
        for i, x in t.vSeq.data:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: start + i)), ("", x)])))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
    of "keys":
      let t = av(0)
""")

# --------------------------------------------------------------------------- 15_vm_exec
edit("src/15_vm_exec.nim", "runIterator",
"""# Runs one matching `except` branch: binds its variable and tracks the exception being handled.
""",
"""# `for <vars> in myIterator(args): body`
# The iterator body runs in its own frame; every `yield` (see skReturn) runs the loop body in the
# caller's frame, so break / continue / return / labelled break / exceptions behave like Nim's inline iterators.
proc runIterator(vm: VM, fp: int, curClosure: ProcRef, fn: ProcRef, argExprs: seq[Expr],
                 forStmt: Stmt, line: int): ExecSig =
  var argVals = newSeqOfCap[Val](fn.params.len)
  for i in 0 ..< fn.params.len:
    let p = fn.params[i]
    if i < argExprs.len:
      argVals.add(vm.evalExpr(fp, curClosure, argExprs[i]))
    else:
      if p.defaultExpr.isNil:
        rfail("Missing argument " & $(i + 1) & " in iterator call", line)
      argVals.add(cloneValueSemantics(vm.evalExpr(fp, curClosure, p.defaultExpr)))
  let newFp = vm.sp
  let needed = newFp + fn.localCount
  if vm.regs.len < needed:
    vm.regs.setLen(max(needed + 1024, vm.regs.len * 2))
  for i in 0 ..< fn.params.len:
    vm.regs[newFp + i] = argVals[i]
  vm.sp = needed
  vm.frames.add(ActiveFrame(procId: fn.procId, fp: newFp, localCount: fn.localCount))
  vm.yieldStack.add(YieldCtx(forStmt: forStmt, callerFp: fp, callerClosure: curClosure))
  var outSig = ExecSig(kind: sigNone)
  try:
    for st in fn.body:
      let sig = vm.execStmt(newFp, fn, st)
      if sig.kind == sigReturn: break
  finally:
    outSig = vm.yieldStack.pop().outSig
    discard vm.frames.pop()
    vm.sp = newFp
  if outSig.kind == sigBreak and outSig.label.len == 0:
    return ExecSig(kind: sigNone)
  return outSig

# Runs one matching `except` branch: binds its variable and tracks the exception being handled.
""")

edit("src/15_vm_exec.nim", "for: iterators and counting loops",
"""  of skFor:
    # Fast zero-allocation integer range loop
    if s.forIsRange:
""",
"""  of skFor:
    if s.forIsIter:
      let ce = s.forIter
      var itFn: ProcRef
      var itArgs: seq[Expr]
      if ce.callTarget.kind == ekDot:
        let mname = ce.callTarget.dotField
        if mname notin procRegistry: rfail("iterator '" & mname & "' not found", s.line)
        itFn = procRegistry[mname]
        itArgs = @[ce.callTarget.dotTarget] & ce.callArgs
      else:
        itFn = vm.evalExpr(fp, curClosure, ce.callTarget).vProc
        itArgs = ce.callArgs
      return vm.runIterator(fp, curClosure, itFn, itArgs, s, s.line)

    if s.forCount != 0:
      let ca = s.forIter.callArgs
      let a0 = vm.callUfcsOrExpr(fp, curClosure, ca[0]).vInt
      let b0 = vm.callUfcsOrExpr(fp, curClosure, ca[1]).vInt
      let step = if ca.len == 3: vm.callUfcsOrExpr(fp, curClosure, ca[2]).vInt else: 1
      if step <= 0: rfail("countup/countdown step must be positive", s.line)
      var cidx = a0
      while (if s.forCount == 1: cidx <= b0 else: cidx >= b0):
        vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: cidx))
        for st in s.forBody:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind == sigReturn: return sig
          if sig.kind == sigBreak:
            if sig.label.len > 0: return sig
            return ExecSig(kind: sigNone)
          if sig.kind == sigContinue: break
        if s.forCount == 1:
          if cidx > high(int) - step: break
          cidx += step
        else:
          if cidx < low(int) + step: break
          cidx -= step
      return ExecSig(kind: sigNone)

    # Fast zero-allocation integer range loop
    if s.forIsRange:
""")

edit("src/15_vm_exec.nim", "for over seq: unpack tuples (pairs / enumerate / zip)",
"""        if s.forVars.len == 1:
          vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, item)
        else:
          vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
""",
"""        if s.forUnpack:
          for vi in 0 ..< s.forVars.len:
            vm.setSlot(s.forIsGlobal, s.forSlots[vi], fp, item.vTup.fields[vi].val)
        elif s.forVars.len == 1:
          vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, item)
        else:
          vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
""")

edit("src/15_vm_exec.nim", "yield",
"""  of skReturn:
    if s.retExpr.isNil:
      return ExecSig(kind: sigReturn, hasRetVal: false)
""",
"""  of skReturn:
    if s.retIsYield:
      let yv = cloneFor(s.retExpr, vm.callUfcsOrExpr(fp, curClosure, s.retExpr))
      # While the loop body runs, `yield` statements in it belong to the ENCLOSING iterator:
      # take our own context off the stack for the duration.
      var ctx = vm.yieldStack.pop()
      let fs = ctx.forStmt
      if fs.forVars.len == 1:
        vm.setSlot(fs.forIsGlobal, fs.forSlots[0], ctx.callerFp, yv)
      else:
        for vi in 0 ..< fs.forVars.len:
          vm.setSlot(fs.forIsGlobal, fs.forSlots[vi], ctx.callerFp, yv.vTup.fields[vi].val)
      var res = ExecSig(kind: sigNone)
      try:
        for st in fs.forBody:
          let sig = vm.execStmt(ctx.callerFp, ctx.callerClosure, st)
          if sig.kind == sigReturn or sig.kind == sigBreak:
            res = sig
            break
          if sig.kind == sigContinue: break
      finally:
        vm.yieldStack.add(ctx)
      if res.kind != sigNone:
        vm.yieldStack[^1].outSig = res
        return ExecSig(kind: sigReturn, hasRetVal: false)   # unwinds the iterator body
      return ExecSig(kind: sigNone)
    if s.retExpr.isNil:
      return ExecSig(kind: sigReturn, hasRetVal: false)
""")

# --------------------------------------------------------------------------- 16_runner_docs
edit("src/16_runner_docs.nim", "help: builtin docs array size 84 -> 90",
"""const BuiltinDocs: array[84, BuiltinDoc] = [
""",
"""const BuiltinDocs: array[90, BuiltinDoc] = [
""")

edit("src/16_runner_docs.nim", "help: document the iteration builtins",
"""desc: "Message of the exception being handled by the innermost `except` branch (empty outside one).")
]
""",
"""desc: "Message of the exception being handled by the innermost `except` branch (empty outside one)."),
  BuiltinDoc(name: "countup", sig: "countup(a: int, b: int, step: int = 1)", category: "Iteration", desc: "a, a+step, ... up to b. Allocation-free inside `for i in countup(1, 10, 2)`."),
  BuiltinDoc(name: "countdown", sig: "countdown(a: int, b: int, step: int = 1)", category: "Iteration", desc: "a, a-step, ... down to b. Allocation-free inside `for i in countdown(10, 1, 2)`."),
  BuiltinDoc(name: "pairs", sig: "pairs(x: seq[T] | string | Table[K,V]): seq[tuple]", category: "Iteration", desc: "(index, item) or (key, value) pairs: `for i, x in pairs(xs)`, `for k, v in pairs(t)`."),
  BuiltinDoc(name: "enumerate", sig: "enumerate(x: seq[T] | string, start: int = 0): seq[tuple[int, T]]", category: "Iteration", desc: "Like pairs with a custom first index: `for i, x in enumerate(xs, 1)`."),
  BuiltinDoc(name: "zip", sig: "zip(a: seq[A], b: seq[B]): seq[tuple[A, B]]", category: "Iteration", desc: "Pair up two seqs (shortest wins): `for x, y in zip(xs, ys)`."),
  BuiltinDoc(name: "items", sig: "items(x: seq[T] | string): seq[T]", category: "Iteration", desc: "The elements of a seq or the characters of a string.")
]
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
