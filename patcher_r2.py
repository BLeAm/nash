#!/usr/bin/env python3
"""
Nash patcher - ROUND 2  (exceptions)   -- apply AFTER round 1
  * Real exception hierarchy: Exception > CatchableError / Defect > ValueError, IOError, OSError,
    KeyError, JsonParsingError, IndexDefect, DivByZeroDefect, ...
  * User exception types:   type MyError = object of CatchableError     (optionally with fields)
  * raise <exception object> | raise newException(T, "msg") | bare `raise` (re-raise) | raise "msg" (legacy)
  * except T:  /  except A, B as e:  /  several except branches  /  bare except:  -> real type filtering
  * `e of T` type test, e.msg, e.name, getCurrentException(), getCurrentExceptionMsg()
  * Runtime errors carry a type (division by zero -> DivByZeroDefect, bad index -> IndexDefect,
    missing key -> KeyError, parseInt -> ValueError, file errors -> IOError/OSError, ...)
  * `type X = object of Parent` inheritance (fields are inherited)

Usage (run from the project root, the folder that contains nash.nim and src/):
    python3 patcher_r2.py --dry-run     # check every anchor, change nothing
    python3 patcher_r2.py               # apply (originals saved to .patch_backup/r2/)
    python3 patcher_r2.py --revert      # restore the originals saved by this round

The patch is all-or-nothing: if any anchor is missing or ambiguous, NO file is touched.
"""
import argparse
import os
import shutil
import sys

ROUND = "r2"
REQUIRES = "r1"
MARKER = ".nash_patches_applied"
BACKUP_DIR = os.path.join(".patch_backup", ROUND)

# (file, description, old, new)  -- `old` must occur EXACTLY once in that file.
EDITS = []


def edit(path, desc, old, new):
    EDITS.append((path, desc, old, new))


def rf(path, old_call, exc):
    """Give an existing rfail(...) call site an exception type: rfail(msg, line) -> rfail(msg, line, "Type")."""
    assert old_call.endswith(")")
    edit(path, "runtime error type %s" % exc, old_call, old_call[:-1] + ', "%s")' % exc)


# --------------------------------------------------------------------------- 01_diagnostics
edit("src/01_diagnostics.nim", "NashRuntimeError carries exception type + bare message",
"""  NashRuntimeError = object of CatchableError
    line: int
""",
"""  NashRuntimeError = object of CatchableError
    line: int
    excType: string      # Nash exception type name ("" = generic runtime error)
    bareMsg: string      # message without the "[RuntimeError line N]" prefix
""")

edit("src/01_diagnostics.nim", "rfail(msg, line, exc)",
"""proc rfail(msg: string, line = 0) {.noreturn.} =
  var e = newException(NashRuntimeError, if line > 0: "[RuntimeError line " & $line & "] " & msg else: msg)
  e.line = line
  raise e
""",
"""proc rfail(msg: string, line = 0, exc = "") {.noreturn.} =
  var e = newException(NashRuntimeError, if line > 0: "[RuntimeError line " & $line & "] " & msg else: msg)
  e.line = line
  e.excType = exc
  e.bareMsg = msg
  raise e
""")

# --------------------------------------------------------------------------- 04_types_ast
edit("src/04_types_ast.nim", "FastBinOp: fboOf",
"""    fboAndInt, fboOrInt, fboXorInt, fboXorBool, fboShlInt, fboShrInt, fboAshrInt
""",
"""    fboAndInt, fboOrInt, fboXorInt, fboXorBool, fboShlInt, fboShrInt, fboAshrInt, fboOf
""")

edit("src/04_types_ast.nim", "NType object: parent type",
"""      objFields: seq[ObjectFieldDef]
    of tkProc:
""",
"""      objFields: seq[ObjectFieldDef]
      objParent: NType            # `object of Parent` (nil = no parent)
    of tkProc:
""")

edit("src/04_types_ast.nim", "TypeNode object: parent name",
"""      tnBranches: seq[ObjBranchSyntax]
    of tnProc:
""",
"""      tnBranches: seq[ObjBranchSyntax]
      tnParent: string
    of tnProc:
""")

edit("src/04_types_ast.nim", "ExcBranch type",
"""  CasePattern = object
    isRange: bool
""",
"""  # One `except` branch. Branch 0 of a `try` lives in Stmt.excTypes/excVar/excSlot/excIsGlobal/exceptBody,
  # branches 1.. live in Stmt.excMore.
  ExcBranch = object
    types: seq[string]     # empty = bare `except:` / legacy `except e:`
    varName: string
    slot: int
    isGlobal: bool
    body: seq[Stmt]

  CasePattern = object
    isRange: bool
""")

edit("src/04_types_ast.nim", "skTry: exception type filter + extra branches",
"""      finallyBody: seq[Stmt]
    of skRaise:
""",
"""      finallyBody: seq[Stmt]
      excTypes: seq[string]
      excMore: seq[ExcBranch]
    of skRaise:
""")

# --------------------------------------------------------------------------- 07_parser
edit("src/07_parser.nim", "parser: `of` type-test operator",
"""  of tokIn, tokNotin: 3
""",
"""  of tokIn, tokNotin, tokOf: 3
""")

edit("src/07_parser.nim", "parser: object of Parent (+ body-less declaration)",
"""  if p.match(tokObject):
    discard p.expect(tokNewline)
    discard p.expect(tokIndent)
""",
"""  if p.match(tokObject):
    var parentName = ""
    if p.match(tokOf):
      parentName = p.expect(tokIdent, "Expected parent type name after 'of'").lexeme
      if not (p.cur.kind == tokNewline and p.peek().kind == tokIndent):
        # `type MyError = object of CatchableError` with no fields
        discard p.match(tokNewline)
        return Stmt(line: ln, kind: skTypeDecl, tdName: name,
                    tdBody: TypeNode(line: ln, kind: tnObject, isRef: refDecl, tnParent: parentName,
                                     tnCommonFields: @[], tnDiscName: "", tnDiscType: nil, tnBranches: @[]))
    discard p.expect(tokNewline)
    discard p.expect(tokIndent)
""")

edit("src/07_parser.nim", "parser: object type keeps its parent",
"""                tdBody: TypeNode(line: ln, kind: tnObject, isRef: refDecl, tnCommonFields: common,
""",
"""                tdBody: TypeNode(line: ln, kind: tnObject, isRef: refDecl, tnParent: parentName, tnCommonFields: common,
""")

edit("src/07_parser.nim", "parser: multiple except branches with type lists",
"""    while p.match(tokNewline): discard
    if p.match(tokExcept):
      hasExc = true
      if p.cur.kind != tokColon:
        let first = p.expect(tokIdent).lexeme
        if p.cur.kind == tokIdent and p.cur.lexeme == "as":
          discard p.advance()
          excVar = p.expect(tokIdent).lexeme
        elif not first[0].isUpperAscii():
          excVar = first
      discard p.expect(tokColon, "Expected ':' after 'except'")
      eBody = p.parseBlock()
    while p.match(tokNewline): discard
""",
"""    while p.match(tokNewline): discard
    var eTypes: seq[string]
    var eMore: seq[ExcBranch]
    while p.match(tokExcept):
      var bTypes: seq[string]
      var bVar = ""
      if p.cur.kind != tokColon:
        let first = p.expect(tokIdent, "Expected exception type").lexeme
        if p.cur.kind == tokColon and not first[0].isUpperAscii():
          bVar = first                         # legacy form `except e:`  (e is the message string)
        else:
          bTypes.add(first)
          while p.match(tokComma): bTypes.add(p.expect(tokIdent, "Expected exception type").lexeme)
          if p.cur.kind == tokIdent and p.cur.lexeme == "as":
            discard p.advance()
            bVar = p.expect(tokIdent).lexeme
      discard p.expect(tokColon, "Expected ':' after 'except'")
      let bBody = p.parseBlock()
      if not hasExc:
        hasExc = true
        eTypes = bTypes
        excVar = bVar
        eBody = bBody
      else:
        eMore.add(ExcBranch(types: bTypes, varName: bVar, body: bBody))
      while p.match(tokNewline): discard
""")

edit("src/07_parser.nim", "parser: try keeps exception filters",
"""    return Stmt(line: ln, kind: skTry, tryBody: tBody, excVar: excVar,
                hasExcept: hasExc, exceptBody: eBody, finallyBody: fBody)
""",
"""    return Stmt(line: ln, kind: skTry, tryBody: tBody, excVar: excVar,
                hasExcept: hasExc, exceptBody: eBody, finallyBody: fBody,
                excTypes: eTypes, excMore: eMore)
""")

edit("src/07_parser.nim", "parser: bare `raise`",
"""  of tokRaise:
    discard p.advance()
    let e = p.parseExpr()
    discard p.match(tokNewline)
""",
"""  of tokRaise:
    discard p.advance()
    var e: Expr = nil                          # bare `raise` re-raises the current exception
    if p.cur.kind notin {tokNewline, tokDedent, tokEof}:
      e = p.parseExpr()
    discard p.match(tokNewline)
""")

# --------------------------------------------------------------------------- 10_typechecker_expr
edit("src/10_typechecker_expr.nim", "exception hierarchy helpers",
"""proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
""",
"""# ---- exceptions: built-in hierarchy (child, parent); parents are listed before children ----
const builtinExcDefs = [
  ("CatchableError", "Exception"), ("Defect", "Exception"),
  ("IOError", "CatchableError"), ("EOFError", "IOError"),
  ("OSError", "CatchableError"), ("LibraryError", "OSError"),
  ("ValueError", "CatchableError"), ("JsonParsingError", "ValueError"),
  ("KeyError", "CatchableError"), ("ResourceExhaustedError", "CatchableError"),
  ("ArithmeticDefect", "Defect"), ("DivByZeroDefect", "ArithmeticDefect"),
  ("OverflowDefect", "ArithmeticDefect"), ("IndexDefect", "Defect"),
  ("FieldDefect", "Defect"), ("RangeDefect", "Defect"), ("AssertionDefect", "Defect"),
  ("NilAccessDefect", "Defect"), ("ReraiseDefect", "Defect")
]

# true when `t` is `name` or inherits from it (walks `object of Parent` links)
proc excParentChainHas(t: NType, name: string): bool =
  var cur = t
  while not cur.isNil and cur.kind == tkObject:
    if cur.objName == name: return true
    cur = cur.objParent
  false

proc isExcType(t: NType): bool =
  not t.isNil and t.kind == tkObject and excParentChainHas(t, "Exception")

proc ensureExcTypes(tc: TypeChecker) =
  if "Exception" in tc.types: return
  tc.types["Exception"] = NType(kind: tkObject, objName: "Exception", isRef: true,
                                objFields: @[ObjectFieldDef(name: "msg", typ: tStr)])
  for (n, parent) in builtinExcDefs:
    let pt = tc.types[parent]
    tc.types[n] = NType(kind: tkObject, objName: n, isRef: true, objParent: pt, objFields: pt.objFields)
  tc.types["IndexError"] = tc.types["IndexDefect"]

proc checkExpr(tc: TypeChecker, e: Expr): NType =
  case e.kind
  of ekInt: e.typ = tInt
""")

edit("src/10_typechecker_expr.nim", "try-as-value: extra except branches (type)",
"""    if st.hasExcept: parts.add(tc.stmtsTailType(st.exceptBody))
""",
"""    if st.hasExcept: parts.add(tc.stmtsTailType(st.exceptBody))
    for br in st.excMore: parts.add(tc.stmtsTailType(br.body))
""")

edit("src/10_typechecker_expr.nim", "implicit result: extra except branches (check)",
"""    if st.hasExcept:
      let ke = tailValueKindSeq(st.exceptBody, retT)
      if ke == 0: return 0
      if ke == 1: anyValue = true
""",
"""    if st.hasExcept:
      let ke = tailValueKindSeq(st.exceptBody, retT)
      if ke == 0: return 0
      if ke == 1: anyValue = true
    for br in st.excMore:
      let km = tailValueKindSeq(br.body, retT)
      if km == 0: return 0
      if km == 1: anyValue = true
""")

edit("src/10_typechecker_expr.nim", "implicit result: extra except branches (apply)",
"""    if st.hasExcept: applyTailReturn(st.exceptBody)
  else: discard
""",
"""    if st.hasExcept: applyTailReturn(st.exceptBody)
    for bi in 0 ..< st.excMore.len: applyTailReturn(st.excMore[bi].body)
  else: discard
""")

edit("src/10_typechecker_expr.nim", "`e of Type` test",
"""  of ekBinary:
    let lt = tc.checkExpr(e.binLeft)
    let rt = tc.checkExpr(e.binRight)
    e.fastOp = fboGeneric
""",
"""  of ekBinary:
    if e.binOp == "of":
      let lt0 = tc.checkExpr(e.binLeft)
      if e.binRight.kind != ekIdent or e.binRight.identName notin tc.types:
        cfail("TypeError", "the right side of 'of' must be an object type name", e.line, tc.curFile)
      let tt0 = tc.types[e.binRight.identName]
      if lt0.kind != tkObject or tt0.kind != tkObject:
        cfail("TypeError", "'of' requires object types, got " & $lt0 & " of " & $tt0, e.line, tc.curFile)
      e.fastOp = fboOf
      e.typ = tBool
      return e.typ
    let lt = tc.checkExpr(e.binLeft)
    let rt = tc.checkExpr(e.binRight)
    e.fastOp = fboGeneric
""")

edit("src/10_typechecker_expr.nim", "exception .name",
"""    if e.dotField == "len" and tt.kind in {tkSeq, tkStr, tkTable, tkTuple, tkJson}:
      e.typ = tInt; return e.typ
    var hasField = false
""",
"""    if e.dotField == "len" and tt.kind in {tkSeq, tkStr, tkTable, tkTuple, tkJson}:
      e.typ = tInt; return e.typ
    if e.dotField == "name" and isExcType(tt):
      var userName = false
      for f in tt.objFields:
        if f.name == "name": userName = true
      if not userName:
        e.typ = tStr; return e.typ
    var hasField = false
""")

edit("src/10_typechecker_expr.nim", "newException / getCurrentException(Msg)",
"""      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line)
      if isB: e.typ = bt; return e.typ

    let fnT = tc.checkExpr(e.callTarget)
""",
"""      if fnName == "newException":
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
      if isB: e.typ = bt; return e.typ

    let fnT = tc.checkExpr(e.callTarget)
""")

# --------------------------------------------------------------------------- 11_typechecker_stmt
edit("src/11_typechecker_stmt.nim", "checkExcBranch helper + ensure exception types exist",
"""proc checkStmt(tc: TypeChecker, s: Stmt) =
  case s.kind
  of skGroup:
""",
"""# Checks one `except` branch; returns the (isGlobal, slot) of its variable.
# Legacy `except e:` (no type) keeps `e` as the message string; `except T as e:` binds a `ref T`.
proc checkExcBranch(tc: TypeChecker, types: seq[string], varName: string,
                    body: seq[Stmt], line: int): (bool, int) =
  var vt = tc.types["Exception"]
  for tn in types:
    if tn notin tc.types or not isExcType(tc.types[tn]):
      cfail("TypeError", "'" & tn & "' is not an exception type", line, tc.curFile)
  if types.len == 1: vt = tc.types[types[0]]
  elif types.len == 0: vt = tStr
  let saved = tc.scope
  tc.scope = newScope(saved)
  var isG = false
  var sl = 0
  if varName.len > 0:
    let (g, s2) = tc.allocVarSlot(varName, vt, false)
    isG = g
    sl = s2
  for st in body: tc.checkStmt(st)
  tc.scope = saved
  (isG, sl)

proc checkStmt(tc: TypeChecker, s: Stmt) =
  ensureExcTypes(tc)
  case s.kind
  of skGroup:
""")

edit("src/11_typechecker_stmt.nim", "type X = object of Parent (inherit fields)",
"""      var fields: seq[ObjectFieldDef]
      var seen: Table[string, bool]
""",
"""      var fields: seq[ObjectFieldDef]
      var seen: Table[string, bool]
      let parentName = s.tdBody.tnParent
      if parentName.len > 0 and parentName != "RootObj":
        if parentName notin tc.types or tc.types[parentName].kind != tkObject:
          cfail("TypeError", "Unknown parent type '" & parentName & "' for object '" & s.tdName & "'", s.line, tc.curFile)
        let pt = tc.types[parentName]
        if pt.discName.len > 0:
          cfail("TypeError", "Cannot inherit from case object '" & parentName & "'", s.line, tc.curFile)
        objT.objParent = pt
        if pt.isRef: objT.isRef = true
        for pf in pt.objFields:
          fields.add(pf)
          seen[pf.name] = true
""")

edit("src/11_typechecker_stmt.nim", "try: type-checked except branches",
"""  of skTry:
    tc.checkBlockScoped(s.tryBody)
    if s.hasExcept:
      let saved = tc.scope
      tc.scope = newScope(saved)
      if s.excVar.len > 0:
        let (isG, sl) = tc.allocVarSlot(s.excVar, tStr, false)
        s.excIsGlobal = isG
        s.excSlot = sl
      for st in s.exceptBody: tc.checkStmt(st)
      tc.scope = saved
""",
"""  of skTry:
    tc.checkBlockScoped(s.tryBody)
    if s.hasExcept:
      let r0 = tc.checkExcBranch(s.excTypes, s.excVar, s.exceptBody, s.line)
      s.excIsGlobal = r0[0]
      s.excSlot = r0[1]
      var prevBare = (s.excTypes.len == 0)
      for bi in 0 ..< s.excMore.len:
        if prevBare:
          cfail("TypeError", "A bare 'except:' must be the last except branch", s.line, tc.curFile)
        let rb = tc.checkExcBranch(s.excMore[bi].types, s.excMore[bi].varName, s.excMore[bi].body, s.line)
        s.excMore[bi].isGlobal = rb[0]
        s.excMore[bi].slot = rb[1]
        prevBare = (s.excMore[bi].types.len == 0)
""")

edit("src/11_typechecker_stmt.nim", "raise: exception objects, string (legacy) or bare re-raise",
"""  of skRaise:
    if not sameType(tc.checkExpr(s.raiseExpr), tStr):
      cfail("TypeError", "'raise' message must be string", s.line, tc.curFile)
""",
"""  of skRaise:
    if not s.raiseExpr.isNil:
      let rt = tc.checkExpr(s.raiseExpr)
      if not (sameType(rt, tStr) or isExcType(rt)):
        cfail("TypeError", "'raise' needs an exception object (e.g. newException(ValueError, \\"msg\\")) or a string, got " & $rt,
              s.line, tc.curFile)
""")

# --------------------------------------------------------------------------- 12_vm_core
edit("src/12_vm_core.nim", "VM: stack of exceptions being handled",
"""    lastTail: Val        # value of the last flagged (Stmt.isValue) tail expression
""",
"""    lastTail: Val        # value of the last flagged (Stmt.isValue) tail expression
    excStack: seq[Val]   # exceptions currently being handled (bare `raise`, getCurrentException)
""")

edit("src/12_vm_core.nim", "exception values: NashThrown, makeExcVal, excToVal, excMatches",
"""# Registry of user procs by name (used for UFCS calls like `x.myProc()`)
""",
"""# ---- exceptions ----
type
  NashThrown = ref object of CatchableError
    val: Val          # the exception object (vkObject whose type derives from Exception)

proc excTypeNameOf(v: Val): string =
  if v.kind == vkObject and not v.vObj.typ.isNil: v.vObj.typ.objName else: "Exception"

proc makeExcVal(vm: VM, typeName, msg: string): Val =
  var t = vm.types.getOrDefault(typeName)
  if t.isNil:
    t = NType(kind: tkObject, objName: typeName, isRef: true,
              objFields: @[ObjectFieldDef(name: "msg", typ: tStr)])
  var tab = initOrderedTable[string, Val]()
  for fd in t.objFields: tab[fd.name] = defaultVal(fd.typ)
  tab["msg"] = Val(kind: vkStr, vStr: msg)
  Val(kind: vkObject, vObj: ObjRef(typ: t, fields: tab))

# Turns anything the VM can catch into a Nash exception object.
proc excToVal(vm: VM, ex: ref Exception): Val =
  if ex of NashThrown: return NashThrown(ex).val
  if ex of NashRuntimeError:
    let rt = (ref NashRuntimeError)(ex)
    return vm.makeExcVal(if rt.excType.len > 0: rt.excType else: "CatchableError",
                         if rt.bareMsg.len > 0: rt.bareMsg else: rt.msg)
  var tn = "CatchableError"
  if ex of JsonParsingError: tn = "JsonParsingError"
  elif ex of ValueError: tn = "ValueError"
  elif ex of KeyError: tn = "KeyError"
  elif ex of IOError: tn = "IOError"
  elif ex of OSError: tn = "OSError"
  vm.makeExcVal(tn, ex.msg)

# Empty filter list = bare `except:` / legacy `except e:` -> catches everything.
proc excMatches(v: Val, types: seq[string]): bool =
  if types.len == 0: return true
  if v.kind != vkObject: return false
  for tn in types:
    let canon = if tn == "IndexError": "IndexDefect" else: tn
    if excParentChainHas(v.vObj.typ, canon): return true
  false

# Registry of user procs by name (used for UFCS calls like `x.myProc()`)
""")

# --------------------------------------------------------------------------- 13_vm_builtins
edit("src/13_vm_builtins.nim", "newException / getCurrentException(Msg)",
"""    of "keys":
      let t = av(0)
""",
"""    of "newException":
      return (true, vm.makeExcVal(args[0].identName, av(1).vStr))
    of "getCurrentExceptionMsg":
      if vm.excStack.len == 0: return (true, Val(kind: vkStr, vStr: ""))
      return (true, vm.excStack[^1].vObj.fields.getOrDefault("msg", Val(kind: vkStr, vStr: "")))
    of "getCurrentException":
      if vm.excStack.len == 0: return (true, Val(kind: vkVoid))
      return (true, vm.excStack[^1])
    of "keys":
      let t = av(0)
""")

rf("src/13_vm_builtins.nim", 'rfail("nil dereference: \'" & name & "\' was called on nil", line)', "NilAccessDefect")
rf("src/13_vm_builtins.nim", 'rfail("nil dereference", line)', "NilAccessDefect")
rf("src/13_vm_builtins.nim", 'rfail("fileSize: " & oe.msg, line)', "OSError")
rf("src/13_vm_builtins.nim", 'rfail("fileMtime: " & oe.msg, line)', "OSError")
rf("src/13_vm_builtins.nim", 'rfail("walkDirRec: no such directory \'" & root & "\'", line)', "OSError")
rf("src/13_vm_builtins.nim", 'rfail("Invalid JSON: " & je.msg, line)', "JsonParsingError")
rf("src/13_vm_builtins.nim", 'rfail("\'ord\' called on empty string", line)', "ValueError")
rf("src/13_vm_builtins.nim", 'rfail("\'chr\' out of range 0..255", line)', "RangeDefect")
rf("src/13_vm_builtins.nim", 'rfail("Cannot parse int from \'" & v.vStr & "\'", line)', "ValueError")
rf("src/13_vm_builtins.nim", 'rfail("Cannot parse float from \'" & v.vStr & "\'", line)', "ValueError")
rf("src/13_vm_builtins.nim", 'rfail("Cannot parse bool from \'" & v.vStr & "\'", line)', "ValueError")
rf("src/13_vm_builtins.nim", 'rfail("\'pop\' on empty seq", line)', "IndexDefect")
rf("src/13_vm_builtins.nim", 'rfail("\'delete\' index out of bounds", line)', "IndexDefect")
rf("src/13_vm_builtins.nim", 'rfail(ioe.msg, line)', "IOError")
rf("src/13_vm_builtins.nim", 'rfail(ose.msg, line)', "OSError")

# --------------------------------------------------------------------------- 14_vm_eval
rf("src/14_vm_eval.nim", 'rfail("Invalid JSON: " & je.msg, e.line)', "JsonParsingError")
rf("src/14_vm_eval.nim", 'rfail("Integer division by zero", e.line)', "DivByZeroDefect")
rf("src/14_vm_eval.nim", 'rfail("Modulo by zero", e.line)', "DivByZeroDefect")
rf("src/14_vm_eval.nim", 'rfail("Division by zero", e.line)', "DivByZeroDefect")
rf("src/14_vm_eval.nim", 'rfail("nil dereference: cannot index nil", e.line)', "NilAccessDefect")
rf("src/14_vm_eval.nim", 'rfail("Seq index " & $idx & " out of bounds (len=" & $t.vSeq.data.len & ")", e.line)', "IndexDefect")
rf("src/14_vm_eval.nim", 'rfail("String index " & $idx & " out of bounds", e.line)', "IndexDefect")
rf("src/14_vm_eval.nim", 'rfail("Key \'" & valToStr(k) & "\' not found in Table", e.line)', "KeyError")
rf("src/14_vm_eval.nim", 'rfail("JSON key \'" & k.vStr & "\' not found", e.line)', "KeyError")
rf("src/14_vm_eval.nim", 'rfail("JSON array index " & $k.vInt & " out of bounds", e.line)', "IndexDefect")
rf("src/14_vm_eval.nim", 'rfail("nil dereference: cannot read \'." & e.dotField & "\' of nil", e.line)', "NilAccessDefect")

edit("src/14_vm_eval.nim", "VM: `e of Type`",
"""    of fboGeneric:
""",
"""    of fboOf:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      if lv.kind != vkObject: return Val(kind: vkBool, vBool: false)
      return Val(kind: vkBool, vBool: excParentChainHas(lv.vObj.typ, e.binRight.identName))
    of fboGeneric:
""")

edit("src/14_vm_eval.nim", "VM: exception .name",
"""      t.vObj.fields[e.dotField]
    else:
      Val(kind: vkVoid)

  of ekNil:
""",
"""      if e.dotField == "name" and not t.vObj.fields.hasKey("name") and excParentChainHas(ot, "Exception"):
        return Val(kind: vkStr, vStr: ot.objName)
      t.vObj.fields[e.dotField]
    else:
      Val(kind: vkVoid)

  of ekNil:
""")

# --------------------------------------------------------------------------- 15_vm_exec
rf("src/15_vm_exec.nim", 'rfail("Seq index out of bounds", line)', "IndexDefect")
rf("src/15_vm_exec.nim", 'rfail("Key not found in Table", line)', "KeyError")
rf("src/15_vm_exec.nim", 'rfail("JSON array index out of bounds", line)', "IndexDefect")

edit("src/15_vm_exec.nim", "runExceptBody helper",
"""proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
  case s.kind
""",
"""# Runs one matching `except` branch: binds its variable and tracks the exception being handled.
proc runExceptBody(vm: VM, fp: int, curClosure: ProcRef, ev: Val, rawMsg: string,
                   types: seq[string], varName: string, isGlobal: bool, slot: int,
                   body: seq[Stmt]): ExecSig =
  result = ExecSig(kind: sigNone)
  if varName.len > 0:
    # legacy `except e:` (no type) -> e is the message string; `except T as e:` -> the exception object
    vm.setSlot(isGlobal, slot, fp, (if types.len == 0: Val(kind: vkStr, vStr: rawMsg) else: ev))
  vm.excStack.add(ev)
  try:
    for st in body:
      let sig = vm.execStmt(fp, curClosure, st)
      if sig.kind != sigNone:
        return sig
  finally:
    discard vm.excStack.pop()

proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
  case s.kind
""")

edit("src/15_vm_exec.nim", "try: filter by exception type, several branches",
"""      except CatchableError as ex:
        if not s.hasExcept: raise
        if s.excVar.len > 0:
          vm.setSlot(s.excIsGlobal, s.excSlot, fp, Val(kind: vkStr, vStr: ex.msg))
        for st in s.exceptBody:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind != sigNone:
            outSig = sig
            break
    finally:
""",
"""      except CatchableError as ex:
        if not s.hasExcept: raise
        let ev = vm.excToVal(ex)
        var branchIdx = -2                    # -2 = no handler matches, -1 = first branch, 0.. = excMore
        if excMatches(ev, s.excTypes):
          branchIdx = -1
        else:
          for bi in 0 ..< s.excMore.len:
            if excMatches(ev, s.excMore[bi].types):
              branchIdx = bi
              break
        if branchIdx == -2: raise             # not handled here: propagate (finally still runs)
        var hsig = ExecSig(kind: sigNone)
        if branchIdx == -1:
          hsig = vm.runExceptBody(fp, curClosure, ev, ex.msg, s.excTypes, s.excVar,
                                  s.excIsGlobal, s.excSlot, s.exceptBody)
        else:
          let br = s.excMore[branchIdx]
          hsig = vm.runExceptBody(fp, curClosure, ev, ex.msg, br.types, br.varName,
                                  br.isGlobal, br.slot, br.body)
        if hsig.kind != sigNone: outSig = hsig
    finally:
""")

edit("src/15_vm_exec.nim", "raise: exception objects / bare re-raise / legacy string",
"""  of skRaise:
    let msgVal = vm.callUfcsOrExpr(fp, curClosure, s.raiseExpr)
    rfail(valToStr(msgVal), s.line)
""",
"""  of skRaise:
    if s.raiseExpr.isNil:
      if vm.excStack.len == 0: rfail("No exception to re-raise", s.line, "ReraiseDefect")
      let cur = vm.excStack[^1]
      raise NashThrown(msg: valToStr(cur.vObj.fields.getOrDefault("msg", Val(kind: vkStr, vStr: ""))), val: cur)
    let msgVal = vm.callUfcsOrExpr(fp, curClosure, s.raiseExpr)
    if msgVal.kind == vkObject:
      raise NashThrown(msg: valToStr(msgVal.vObj.fields.getOrDefault("msg", Val(kind: vkStr, vStr: ""))), val: msgVal)
    rfail(valToStr(msgVal), s.line)
""")

# --------------------------------------------------------------------------- 16_runner_docs
edit("src/16_runner_docs.nim", "uncaught exception message (Nim style)",
"""  let msg = if ex of NashCompileError or ex of NashRuntimeError: ex.msg
            else: "[" & $ex.name & "] " & ex.msg
""",
"""  let msg = if ex of NashCompileError or ex of NashRuntimeError: ex.msg
            elif ex of NashThrown:
              "Error: unhandled exception: " & ex.msg & " [" & excTypeNameOf(NashThrown(ex).val) & "]"
            else: "[" & $ex.name & "] " & ex.msg
""")

edit("src/16_runner_docs.nim", "help: document the exception builtins",
"""desc: "Return an independent value copy of what a `ref` points to.")
]
""",
"""desc: "Return an independent value copy of what a `ref` points to."),
  BuiltinDoc(name: "newException", sig: "newException(T, msg: string): ref T", category: "Exceptions", desc: "Create an exception object of type T (ValueError, IOError, or your own `object of CatchableError`). Use with `raise`."),
  BuiltinDoc(name: "getCurrentException", sig: "getCurrentException(): ref Exception", category: "Exceptions", desc: "The exception being handled by the innermost `except` branch (nil outside one)."),
  BuiltinDoc(name: "getCurrentExceptionMsg", sig: "getCurrentExceptionMsg(): string", category: "Exceptions", desc: "Message of the exception being handled by the innermost `except` branch (empty outside one).")
]
""")

edit("src/16_runner_docs.nim", "help: builtin docs array size 81 -> 84",
"""const BuiltinDocs: array[81, BuiltinDoc] = [
""",
"""const BuiltinDocs: array[84, BuiltinDoc] = [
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
        sys.exit("Round %s must be applied first (run patcher.py from round 1)." % REQUIRES)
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
