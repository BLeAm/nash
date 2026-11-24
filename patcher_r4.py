#!/usr/bin/env python3
"""
Nash patcher - ROUND 4  (overloading, func, converter)   -- apply AFTER rounds 1, 2 and 3
  * proc / iterator OVERLOADING: several procs with the same name and different parameter types
    or counts (default parameters count). Overloads in enclosing scopes are visible too.
    The best match wins (exact types beat `any`, fewer unused defaults win); a tie is an error;
    redefining a proc with the SAME signature replaces it (REPL friendly).
    Works for plain calls  f(x)  and for UFCS calls  x.f() .
  * `func`: a proc without side effects. A func may not: use `echo` / shell commands / I/O builtins,
    read or write global or captured `var`s, or call anything that is not itself a `func`.
    (It may modify its own locals and `var` parameters.)
  * `converter name(x: A): B = ...`: implicit conversion A -> B when passing arguments to procs,
    in `let x: B = a`, in assignments, in object-construction fields and in return values.

Usage (run from the project root, the folder that contains nash.nim and src/):
    python3 patcher_r4.py --dry-run     # check every anchor, change nothing
    python3 patcher_r4.py               # apply (originals saved to .patch_backup/r4/)
    python3 patcher_r4.py --revert      # restore the originals saved by this round

The patch is all-or-nothing: if any anchor is missing or ambiguous, NO file is touched.
"""
import argparse
import os
import shutil
import sys

ROUND = "r4"
REQUIRES = "r3"
MARKER = ".nash_patches_applied"
BACKUP_DIR = os.path.join(".patch_backup", ROUND)

# (file, description, old, new)  -- `old` must occur EXACTLY once in that file.
EDITS = []


def edit(path, desc, old, new):
    EDITS.append((path, desc, old, new))


# --------------------------------------------------------------------------- 04_types_ast
edit("src/04_types_ast.nim", "NType proc: pure (func) flag",
"""      procRet: NType
      procIsIter: bool
""",
"""      procRet: NType
      procIsIter: bool
      procIsPure: bool
""")

edit("src/04_types_ast.nim", "skProc: func / converter flags",
"""      procBody: seq[Stmt]
      procIsIter: bool
""",
"""      procBody: seq[Stmt]
      procIsIter: bool
      procIsFunc: bool
      procIsConv: bool
""")

# --------------------------------------------------------------------------- 06_lexer
edit("src/06_lexer.nim", "keywords: func, converter (parsed as proc)",
"""        of "proc", "iterator": tokProc
""",
"""        of "proc", "iterator", "func", "converter": tokProc
""")

# --------------------------------------------------------------------------- 07_parser
edit("src/07_parser.nim", "parser: func / converter declarations (flags)",
"""    let isIterDecl = p.cur.lexeme == "iterator"
    discard p.advance()
""",
"""    let isIterDecl = p.cur.lexeme == "iterator"
    let isFuncDecl = p.cur.lexeme == "func"
    let isConvDecl = p.cur.lexeme == "converter"
    discard p.advance()
""")

edit("src/07_parser.nim", "parser: func / converter declarations (stmt)",
"""                procIsIter: isIterDecl)
""",
"""                procIsIter: isIterDecl, procIsFunc: isFuncDecl, procIsConv: isConvDecl)
""")

# --------------------------------------------------------------------------- 08_typechecker_core
edit("src/08_typechecker_core.nim", "TypeScope: overload sets",
"""  TypeScope = ref object
    syms: Table[string, SymInfo]
    parent: TypeScope
""",
"""  TypeScope = ref object
    syms: Table[string, SymInfo]
    overloads: Table[string, seq[SymInfo]]   # every proc of that name declared in THIS scope
    parent: TypeScope
""")

edit("src/08_typechecker_core.nim", "newScope: init overload table",
"""  TypeScope(syms: initTable[string, SymInfo](), parent: parent)
""",
"""  TypeScope(syms: initTable[string, SymInfo](), overloads: initTable[string, seq[SymInfo]](), parent: parent)
""")

edit("src/08_typechecker_core.nim", "TypeChecker: func state + converters",
"""    curIsIter: bool          # inside an `iterator` body (where `yield` is allowed)
""",
"""    curIsIter: bool          # inside an `iterator` body (where `yield` is allowed)
    curIsFunc: bool          # inside a `func` body (no side effects allowed)
    convs: seq[tuple[name: string, info: SymInfo]]   # declared converters
""")

# --------------------------------------------------------------------------- 10_typechecker_expr
edit("src/10_typechecker_expr.nim", "overload / converter / func helpers",
"""proc checkProcCallSig(tc: TypeChecker, fnT: NType, args: seq[Expr], line: int, label: string) =
  var minArgs = 0
""",
"""# ---- overloading, converters, func purity ----
var lastCandInfo: SymInfo        # the overload chosen by the last successful userProcAccepts

const impureBuiltins = ["readLine", "readKey", "readPassword", "sh", "shOut", "shExec", "sleep",
  "readFile", "writeFile", "appendFile", "readLines", "writeLines", "copyFile", "moveFile",
  "removeFile", "createDir", "removeDir", "fileExists", "dirExists", "listFiles", "listDir",
  "walkFiles", "getEnv", "putEnv", "getCurrentDir", "setCurrentDir", "args", "quit", "findExe",
  "fileSize", "fileMtime", "walkDirRec", "parseArgs", "startProcess", "startShell", "running",
  "wait", "exitCode", "pid", "readStdout", "readStderr", "readStdoutAll", "readStderrAll",
  "writeStdin", "closeStdin", "kill", "terminate", "close"]

proc checkFuncBuiltin(tc: TypeChecker, name: string, line: int) =
  if tc.curIsFunc and name in impureBuiltins:
    cfail("TypeError", "a 'func' cannot call '" & name & "' (side effect)", line, tc.curFile)

proc sigKey(t: NType): string =
  result = ""
  for p in t.procParams:
    result.add((if p.isVar: "var " else: "") & $p.typ & ";")

# Every proc called `name` visible from the current scope (inner scopes first).
proc collectProcCandidates(tc: TypeChecker, name: string): seq[SymInfo] =
  var cur = tc.scope
  while not cur.isNil:
    var here: seq[SymInfo]
    if name in cur.overloads: here = cur.overloads[name]
    elif name in cur.syms: here = @[cur.syms[name]]
    for c in here:
      if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst:
        if here.len == 1: return result        # a non-proc symbol of that name hides outer procs
        continue
      var dup = false
      for o in result:
        if sigKey(o.typ) == sigKey(c.typ): dup = true
      if not dup: result.add(c)
    cur = cur.parent

# Higher = better match: exact parameter types beat `any`/nil, unused default parameters cost a point.
proc overloadScore(fnT: NType, args: seq[Expr]): int =
  for i in 0 ..< args.len:
    let pt = fnT.procParams[i].typ
    let at = args[i].typ
    if at.isNil: continue
    if pt.kind == tkAny or at.kind == tkAny or at.kind == tkNil: result += 1
    elif sameType(pt, at): result += 3
  result -= (fnT.procParams.len - args.len)

# Declares a proc symbol. A second proc of the same name in the same scope becomes an overload;
# the same signature replaces the earlier definition (REPL redefinition).
proc declareProcSym(tc: TypeChecker, name: string, fnT: NType): (bool, int) =
  var existing: seq[SymInfo]
  if name in tc.scope.overloads:
    existing = tc.scope.overloads[name]
  elif name in tc.scope.syms:
    let old = tc.scope.syms[name]
    if not old.typ.isNil and old.typ.kind == tkProc and not old.isEnumConst: existing = @[old]
  let res = tc.allocVarSlot(name, fnT, false)
  if existing.len > 0:
    let newInfo = tc.scope.syms[name]
    let key = sigKey(fnT)
    var list: seq[SymInfo]
    var replaced = false
    for old in existing:
      if sigKey(old.typ) == key:
        list.add(newInfo)
        replaced = true
      else:
        list.add(old)
    if not replaced: list.add(newInfo)
    tc.scope.overloads[name] = list
  res

# index into tc.convs of a converter `actual -> expected`, or -1
proc findConverter(tc: TypeChecker, actual, expected: NType): int =
  if actual.isNil or expected.isNil or tc.convs.len == 0: return -1
  for i in 0 ..< tc.convs.len:
    let ft = tc.convs[i].info.typ
    if ft.procParams.len == 1 and sameType(ft.procParams[0].typ, actual) and
       sameType(ft.procRet, expected) and not sameType(actual, expected):
      return i
  -1

proc checkProcCallSig(tc: TypeChecker, fnT: NType, args: seq[Expr], line: int, label: string) =
  var minArgs = 0
""")

edit("src/10_typechecker_expr.nim", "call args may be converted",
"""    let at = tc.checkExpr(a)
    if not sameType(fnT.procParams[i].typ, at):
      cfail("TypeError", "Argument " & $(i+1) & " of " & label & " expects " &
""",
"""    let at = tc.checkExpr(a)
    if not sameType(fnT.procParams[i].typ, at) and
       (fnT.procParams[i].isVar or tc.findConverter(at, fnT.procParams[i].typ) < 0):
      cfail("TypeError", "Argument " & $(i+1) & " of " & label & " expects " &
""")

edit("src/10_typechecker_expr.nim", "userProcAccepts: overload resolution",
"""proc userProcAccepts(tc: TypeChecker, name: string, args: seq[Expr], line: int): (bool, NType) =
  let (ok, sinfo) = tc.scope.lookupSym(name)
  if not ok or sinfo.typ.isNil or sinfo.typ.kind != tkProc: return (false, nil)
  try:
    tc.checkProcCallSig(sinfo.typ, args, line, "'" & name & "'")
  except NashCompileError:
    return (false, nil)
  if sinfo.typ.procIsIter:
    if not tc.iterCallOk:
      cfail("TypeError", "iterator '" & name & "' can only be used in a 'for' loop", line, tc.curFile)
    tc.iterCallOk = false
    tc.iterCallSeen = true
  return (true, sinfo.typ.procRet)
""",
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
  if tc.curIsFunc and not best.typ.procIsPure:
    cfail("TypeError", "a 'func' can only call other funcs: '" & name &
          "' is not a func (it may have side effects)", line, tc.curFile)
  if best.typ.procIsIter:
    if not tc.iterCallOk:
      cfail("TypeError", "iterator '" & name & "' can only be used in a 'for' loop", line, tc.curFile)
    tc.iterCallOk = false
    tc.iterCallSeen = true
  lastCandInfo = best
  return (true, best.typ.procRet)
""")

edit("src/10_typechecker_expr.nim", "bindIdent / converter application helpers",
"""proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
""",
"""# Resolves an identifier node to a specific symbol (also used to pick one overload).
proc bindIdent(tc: TypeChecker, e: Expr, info: SymInfo) =
  if info.isEnumConst:
    e.vaKind = vaEnumConst
    e.vaSlot = info.slot
    e.vaEnumType = info.typ
  elif info.isGlobal:
    e.vaKind = vaGlobal
    e.vaSlot = info.slot
  elif info.ownerProcId == tc.curProcId:
    e.vaKind = vaLocal
    e.vaSlot = info.slot
  else:
    e.vaKind = vaOuterLocal
    e.vaSlot = info.slot
    e.vaOwnerProc = info.ownerProcId
    var fi = tc.fnStack.len - 1
    while fi >= 0 and tc.fnStack[fi].procId != info.ownerProcId:
      tc.fnStack[fi].usesUp = true
      dec fi
  if tc.curIsFunc and not info.isEnumConst and not info.typ.isNil and info.typ.kind != tkProc and
     info.mutable and (info.isGlobal or info.ownerProcId != tc.curProcId):
    cfail("TypeError", "a 'func' cannot use the mutable variable '" & e.identName &
          "' from outside (side effect)", e.line, tc.curFile)
  e.typ = info.typ

# Wraps expression `e` (in place) into a call of converter number `ci`.
proc wrapConversion(tc: TypeChecker, e: Expr, ci: int, expected: NType) =
  let orig = Expr()
  orig[] = e[]
  let callee = Expr(line: e.line, kind: ekIdent, identName: tc.convs[ci].name)
  tc.bindIdent(callee, tc.convs[ci].info)
  let node = Expr(line: e.line, kind: ekCall, callTarget: callee, callArgs: @[orig],
                  callUser: true, typ: expected)
  e[] = node[]

# true when `e` (of type `actual`) can be used where `expected` is required; applies a converter if needed
proc coerceTo(tc: TypeChecker, e: Expr, actual, expected: NType): bool =
  if sameType(expected, actual): return true
  let ci = tc.findConverter(actual, expected)
  if ci < 0: return false
  tc.wrapConversion(e, ci, expected)
  true

# After an overload was chosen: wrap the arguments that need a converter.
proc applyArgConversions(tc: TypeChecker, fnT: NType, args: seq[Expr]) =
  for i in 0 ..< min(args.len, fnT.procParams.len):
    let pt = fnT.procParams[i]
    if pt.isVar: continue
    let at = args[i].typ
    if not at.isNil and not sameType(pt.typ, at):
      let ci = tc.findConverter(at, pt.typ)
      if ci >= 0: tc.wrapConversion(args[i], ci, pt.typ)

proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
""")

edit("src/10_typechecker_expr.nim", "identifier resolution via bindIdent; no shell in func",
"""    if info.isEnumConst:
      e.vaKind = vaEnumConst
      e.vaSlot = info.slot
      e.vaEnumType = info.typ
    elif info.isGlobal:
      e.vaKind = vaGlobal
      e.vaSlot = info.slot
    elif info.ownerProcId == tc.curProcId:
      e.vaKind = vaLocal
      e.vaSlot = info.slot
    else:
      e.vaKind = vaOuterLocal
      e.vaSlot = info.slot
      e.vaOwnerProc = info.ownerProcId
      var fi = tc.fnStack.len - 1
      while fi >= 0 and tc.fnStack[fi].procId != info.ownerProcId:
        tc.fnStack[fi].usesUp = true
        dec fi
    e.typ = info.typ
  of ekShell:
    for p in e.shParts: discard tc.checkExpr(p)
""",
"""    tc.bindIdent(e, info)
  of ekShell:
    if tc.curIsFunc:
      cfail("TypeError", "a 'func' cannot run shell commands (side effect)", e.line, tc.curFile)
    for p in e.shParts: discard tc.checkExpr(p)
""")

edit("src/10_typechecker_expr.nim", "object construction fields may be converted",
"""              let vt = tc.checkExpr(na.val)
              if not sameType(fd.typ, vt):
""",
"""              let vt = tc.checkExpr(na.val)
              if not tc.coerceTo(na.val, vt, fd.typ):
""")

edit("src/10_typechecker_expr.nim", "UFCS calls resolve to the chosen overload",
"""        if userOk:
          e.callUser = true
          e.typ = userT
          return e.typ
        let (isB, bt) = tc.checkBuiltinCall(mname, ufcsArgs, e.line)
        if isB: e.typ = bt; return e.typ
""",
"""        if userOk:
          # rewrite `x.f(a)` into the plain call `f(x, a)` bound to the chosen overload
          let uIdent = Expr(line: e.line, kind: ekIdent, identName: mname)
          tc.bindIdent(uIdent, lastCandInfo)
          tc.applyArgConversions(lastCandInfo.typ, ufcsArgs)
          e.callTarget = uIdent
          e.callArgs = ufcsArgs
          e.callUser = true
          e.typ = userT
          return e.typ
        let (isB, bt) = tc.checkBuiltinCall(mname, ufcsArgs, e.line)
        if isB:
          tc.checkFuncBuiltin(mname, e.line)
          e.typ = bt; return e.typ
""")

edit("src/10_typechecker_expr.nim", "plain calls bind the chosen overload",
"""      if userOk:
        discard tc.checkExpr(e.callTarget)     # resolves the proc's slot for the runtime call
        e.callUser = true
""",
"""      if userOk:
        tc.bindIdent(e.callTarget, lastCandInfo)   # binds the chosen overload's slot for the runtime call
        tc.applyArgConversions(lastCandInfo.typ, e.callArgs)
        e.callUser = true
""")

edit("src/10_typechecker_expr.nim", "no-overload message, func purity, converters at the generic call path",
"""      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line)
      if isB: e.typ = bt; return e.typ

    let fnT = tc.checkExpr(e.callTarget)
    if fnT.kind != tkProc:
      cfail("TypeError", "Cannot call non-proc value of type '" & $fnT & "'", e.line, tc.curFile)
    tc.checkProcCallSig(fnT, e.callArgs, e.line, "proc")
    e.typ = fnT.procRet
""",
"""      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line)
      if isB:
        tc.checkFuncBuiltin(fnName, e.line)
        e.typ = bt; return e.typ
      let overloadSet = tc.collectProcCandidates(fnName)
      if overloadSet.len > 1:
        var sigs: seq[string]
        for c in overloadSet: sigs.add($c.typ)
        cfail("TypeError", "No overload of '" & fnName & "' accepts these arguments; candidates: " &
              sigs.join(", "), e.line, tc.curFile)

    let fnT = tc.checkExpr(e.callTarget)
    if fnT.kind != tkProc:
      cfail("TypeError", "Cannot call non-proc value of type '" & $fnT & "'", e.line, tc.curFile)
    tc.checkProcCallSig(fnT, e.callArgs, e.line, "proc")
    if tc.curIsFunc and not fnT.procIsPure:
      cfail("TypeError", "a 'func' can only call other funcs (this call may have side effects)", e.line, tc.curFile)
    tc.applyArgConversions(fnT, e.callArgs)
    e.typ = fnT.procRet
""")

# --------------------------------------------------------------------------- 11_typechecker_stmt
edit("src/11_typechecker_stmt.nim", "proc declaration: overload set, func flag, converter registration",
"""    let fnT = NType(kind: tkProc, procParams: pTypes, procRet: retT, procIsIter: s.procIsIter)
    s.procResolvedType = fnT
    let (isG, pSlot) = tc.allocVarSlot(s.procName, fnT, false)
    s.procIsGlobal = isG
    s.procSlot = pSlot
""",
"""    if s.procIsConv and (pTypes.len != 1 or pTypes[0].isVar or retT.kind == tkVoid):
      cfail("TypeError", "converter '" & s.procName & "' must take exactly one (non-var) parameter and return a value",
            s.line, tc.curFile)
    let fnT = NType(kind: tkProc, procParams: pTypes, procRet: retT, procIsIter: s.procIsIter,
                    procIsPure: s.procIsFunc)
    s.procResolvedType = fnT
    let (isG, pSlot) = tc.declareProcSym(s.procName, fnT)
    s.procIsGlobal = isG
    s.procSlot = pSlot
    if s.procIsConv:
      var keptConvs: seq[tuple[name: string, info: SymInfo]]
      for cv in tc.convs:
        if not (cv.name == s.procName and sigKey(cv.info.typ) == sigKey(fnT)): keptConvs.add(cv)
      keptConvs.add((s.procName, tc.scope.syms[s.procName]))
      tc.convs = keptConvs
""")

edit("src/11_typechecker_stmt.nim", "proc body: func state (set)",
"""    let savedIter = tc.curIsIter
    tc.curIsIter = s.procIsIter
""",
"""    let savedIter = tc.curIsIter
    tc.curIsIter = s.procIsIter
    let savedFunc = tc.curIsFunc
    tc.curIsFunc = s.procIsFunc
""")

edit("src/11_typechecker_stmt.nim", "proc body: func state (restore)",
"""    tc.curIsIter = savedIter
    tc.curProcId = savedProcId
""",
"""    tc.curIsIter = savedIter
    tc.curIsFunc = savedFunc
    tc.curProcId = savedProcId
""")

edit("src/11_typechecker_stmt.nim", "implicit result may be converted",
"""        let exprT = tc.checkExpr(s.procBody[i].exprStmt)
        if sameType(retT, exprT):
""",
"""        let exprT = tc.checkExpr(s.procBody[i].exprStmt)
        if tc.coerceTo(s.procBody[i].exprStmt, exprT, retT):
""")

edit("src/11_typechecker_stmt.nim", "let x: T = value may be converted",
"""          if not sameType(declT, initT):
""",
"""          if not tc.coerceTo(s.varInit, initT, declT):
""")

edit("src/11_typechecker_stmt.nim", "assignment may convert",
"""      elif not sameType(lt, rt):
        cfail("TypeError", "Cannot assign '" & $rt & "' to '" & $lt & "'", s.line, tc.curFile)
""",
"""      elif not tc.coerceTo(s.asgnVal, rt, lt):
        cfail("TypeError", "Cannot assign '" & $rt & "' to '" & $lt & "'", s.line, tc.curFile)
""")

edit("src/11_typechecker_stmt.nim", "return value may be converted",
"""      let rt = tc.checkExpr(s.retExpr)
      if not sameType(tc.curRet, rt):
        cfail("TypeError", "Return type mismatch: expected " & $tc.curRet & ", got " & $rt, s.line, tc.curFile)
""",
"""      let rt = tc.checkExpr(s.retExpr)
      if not tc.coerceTo(s.retExpr, rt, tc.curRet):
        cfail("TypeError", "Return type mismatch: expected " & $tc.curRet & ", got " & $rt, s.line, tc.curFile)
""")

edit("src/11_typechecker_stmt.nim", "no echo in func",
"""  of skEcho:
    for a in s.echoArgs:
""",
"""  of skEcho:
    if tc.curIsFunc:
      cfail("TypeError", "a 'func' cannot use 'echo' (side effect)", s.line, tc.curFile)
    for a in s.echoArgs:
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
