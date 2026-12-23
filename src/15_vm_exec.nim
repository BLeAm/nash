proc applyAssignOp(op: string, cur, rhs: Val): Val {.inline.} =
  case op
  of "=": rhs
  of "+=":
    if cur.kind == vkInt: Val(kind: vkInt, vInt: cur.vInt + rhs.vInt)
    else: Val(kind: vkFloat, vFloat: cur.vFloat + rhs.vFloat)
  of "-=":
    if cur.kind == vkInt: Val(kind: vkInt, vInt: cur.vInt - rhs.vInt)
    else: Val(kind: vkFloat, vFloat: cur.vFloat - rhs.vFloat)
  of "*=":
    if cur.kind == vkInt: Val(kind: vkInt, vInt: cur.vInt * rhs.vInt)
    else: Val(kind: vkFloat, vFloat: cur.vFloat * rhs.vFloat)
  of "&=":
    if cur.kind == vkStr: Val(kind: vkStr, vStr: cur.vStr & rhs.vStr)
    else: sqConcatRaw(cur.vSeq, rhs.vSeq)
  else: rhs

proc assignLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, op: string, rhs: Val, line: int) =
  if op == "&=" and rhs.kind == vkStr:      # in place; `applyAssignOp` would build a new string
    vm.appendStrLVal(fp, curClosure, target, rhs.vStr, line)
    return
  case target.kind
  of ekIdent:
    case target.vaKind
    of vaLocal:
      let idx = fp + target.vaSlot
      if op == "+=" and vm.regs[idx].kind == vkInt:
        vm.regs[idx].vInt += rhs.vInt
      elif op == "-=" and vm.regs[idx].kind == vkInt:
        vm.regs[idx].vInt -= rhs.vInt
      else:
        vm.regs[idx] = applyAssignOp(op, vm.regs[idx], rhs)
    of vaGlobal:
      let idx = target.vaSlot
      if op == "+=" and vm.globals[idx].kind == vkInt:
        vm.globals[idx].vInt += rhs.vInt
      elif op == "-=" and vm.globals[idx].kind == vkInt:
        vm.globals[idx].vInt -= rhs.vInt
      else:
        vm.globals[idx] = applyAssignOp(op, vm.globals[idx], rhs)
        if vm.globals[idx].kind == vkProc:
          procRegistry[target.identName] = vm.globals[idx].vProc
    of vaOuterLocal:
      var updated = false
      for i in countdown(vm.frames.len - 1, 0):
        if vm.frames[i].procId == target.vaOwnerProc:
          let idx = vm.frames[i].fp + target.vaSlot
          vm.regs[idx] = applyAssignOp(op, vm.regs[idx], rhs)
          updated = true
          break
      if not curClosure.isNil and target.vaOwnerProc in curClosure.savedFrames:
        let curV = curClosure.savedFrames[target.vaOwnerProc][target.vaSlot]
        curClosure.savedFrames[target.vaOwnerProc][target.vaSlot] = applyAssignOp(op, curV, rhs)
        updated = true
      if not updated:
        rfail("Cannot assign outer local '" & target.identName & "'", line)
    else:
      rfail("Invalid assignment target", line)

  of ekIndex:
    let t = vm.evalExpr(fp, curClosure, target.idxTarget)
    let k = vm.evalExpr(fp, curClosure, target.idxExpr)
    case t.kind
    of vkSeq:
      let idx = if target.idxFromBack: sqLen(t.vSeq) - k.vInt else: k.vInt
      if idx < 0 or idx >= sqLen(t.vSeq): rfail("Seq index out of bounds", line, "IndexDefect")
      sqSet(t.vSeq, idx, applyAssignOp(op, sqGet(t.vSeq, idx), rhs))
    of vkTable:
      if op == "=":
        t.vTab.data[k] = rhs
      else:
        if not t.vTab.data.hasKey(k): rfail("Key not found in Table", line, "KeyError")
        t.vTab.data[k] = applyAssignOp(op, t.vTab.data[k], rhs)
    of vkJson:
      let jv = valToJsonNode(rhs)
      if k.kind == vkStr:
        if t.vJson.kind != JObject: rfail("JSON target is not an object", line)
        t.vJson[k.vStr] = jv
      else:
        if t.vJson.kind != JArray or k.vInt < 0 or k.vInt >= t.vJson.len:
          rfail("JSON array index out of bounds", line, "IndexDefect")
        t.vJson.elems[k.vInt] = jv
    of vkTuple:
      t.vTup.fields[k.vInt].val = applyAssignOp(op, t.vTup.fields[k.vInt].val, rhs)
    else: discard

  of ekDot:
    let f = vm.borrowField(fp, curClosure, target)
    if not f.isNil:
      # a separate local: the result must not be built in the slot it is read from
      let nv = applyAssignOp(op, f[], rhs)
      f[] = nv
      return
    let t = vm.evalExpr(fp, curClosure, target.dotTarget)
    let fname = target.dotField
    case t.kind
    of vkTuple:
      for i in 0 ..< t.vTup.fields.len:
        if t.vTup.fields[i].name == fname:
          t.vTup.fields[i].val = applyAssignOp(op, t.vTup.fields[i].val, rhs)
          break
    of vkObject:
      let ot = t.vObj.typ
      if fname == ot.discName:
        let newTag = discTagOf(rhs)
        t.vObj.fields[fname] = rhs
        for fd in ot.objFields:
          if fd.discField.len > 0:
            if isStaticFieldActive(ot, newTag, fd):
              if fd.name notin t.vObj.fields: t.vObj.fields[fd.name] = defaultVal(fd.typ)
            else:
              if fd.name in t.vObj.fields: t.vObj.fields.del(fd.name)
      else:
        if ot.discName.len > 0:
          let activeTag = discTagOf(t.vObj.fields[ot.discName])
          for fd in ot.objFields:
            if fd.name == fname and not isStaticFieldActive(ot, activeTag, fd):
              rfail("Cannot assign inactive variant field '" & fname & "'", line)
        t.vObj.fields[fname] = applyAssignOp(op, t.vObj.fields[fname], rhs)
    else: discard
  else:
    rfail("Invalid assignment target", line)

# `target.add(piece)` on a string: appends to the stored string, so the cost does not grow with its length.
# INVARIANT: the operands of `target` are evaluated once, and the whole string is never read out as a `Val`.
# CONTRACT(13,15->15): the storage cases mirror `assignLVal`; a new assignable form needs a case in both.
proc appendStrLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, piece: string, line: int) =
  case target.kind
  of ekIdent:
    case target.vaKind
    of vaLocal: vm.regs[fp + target.vaSlot].vStr.add(piece)
    of vaGlobal: vm.globals[target.vaSlot].vStr.add(piece)
    of vaOuterLocal:
      var frameIdx = -1
      for i in countdown(vm.frames.len - 1, 0):
        if vm.frames[i].procId == target.vaOwnerProc:
          frameIdx = vm.frames[i].fp + target.vaSlot
          break
      let saved = not curClosure.isNil and target.vaOwnerProc in curClosure.savedFrames
      if frameIdx >= 0:
        vm.regs[frameIdx].vStr.add(piece)
        # the closure's snapshot follows the live variable, as an `=` does (a copy, only in this case)
        if saved: curClosure.savedFrames[target.vaOwnerProc][target.vaSlot] = vm.regs[frameIdx]
      elif saved:
        curClosure.savedFrames[target.vaOwnerProc][target.vaSlot].vStr.add(piece)
      else:
        rfail("Cannot assign outer local '" & target.identName & "'", line)
    else:
      rfail("Invalid assignment target", line)

  of ekIndex:
    let t = vm.evalExpr(fp, curClosure, target.idxTarget)
    let k = vm.evalExpr(fp, curClosure, target.idxExpr)
    case t.kind
    of vkSeq:
      let idx = if target.idxFromBack: sqLen(t.vSeq) - k.vInt else: k.vInt
      if idx < 0 or idx >= sqLen(t.vSeq):
        rfail("Seq index " & $idx & " out of bounds (len=" & $sqLen(t.vSeq) & ")", line, "IndexDefect")
      sqStrAdd(t.vSeq, idx, piece)
    of vkTable:
      if not t.vTab.data.hasKey(k):
        rfail("Key '" & valToStr(k) & "' not found in Table", line, "KeyError")
      t.vTab.data[k].vStr.add(piece)
    of vkTuple:
      t.vTup.fields[k.vInt].val.vStr.add(piece)
    of vkVoid:
      rfail("nil dereference: cannot index nil", line, "NilAccessDefect")
    else:
      rfail("Invalid assignment target", line)

  of ekDot:
    let t = vm.evalExpr(fp, curClosure, target.dotTarget)
    let fname = target.dotField
    case t.kind
    of vkTuple:
      for i in 0 ..< t.vTup.fields.len:
        if t.vTup.fields[i].name == fname:
          t.vTup.fields[i].val.vStr.add(piece)
          break
    of vkObject:
      let ot = t.vObj.typ
      if ot.discName.len > 0:
        let activeTag = discTagOf(t.vObj.fields[ot.discName])
        for fd in ot.objFields:
          if fd.name == fname and not isStaticFieldActive(ot, activeTag, fd):
            rfail("Cannot assign inactive variant field '" & fname & "'", line)
      t.vObj.fields.strAdd(fname, piece)
    of vkVoid:
      rfail("nil dereference: cannot write '." & fname & "' of nil", line, "NilAccessDefect")
    else:
      rfail("Invalid assignment target", line)

  else:
    rfail("Invalid assignment target", line)

# `for <vars> in myIterator(args): body`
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
    vm.releaseFrame(newFp, fn.localCount)
  if outSig.kind == sigBreak and outSig.label.len == 0:
    return ExecSig(kind: sigNone)
  return outSig

# Runs one matching `except` branch: binds its variable and tracks the exception being handled.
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

proc getSlotVal(vm: VM, isGlobal: bool, slot: int, fp: int): Val {.inline.} =
  if isGlobal: vm.globals[slot] else: vm.regs[fp + slot]

# `for x in mitems(xs)` / `for i, x in mpairs(xs)` / `for k, v in mpairs(t)` / `for v in mvalues(t)` (Stmt.forMut != 0).
# NOTE(design): the last loop variable is a normal (mutable) slot; after every iteration its value is stored back into the
# container, also when the body breaks, returns or raises (try/finally). A seq is walked live with its length fixed at loop
# start; a Table over a snapshot of its keys (keys removed by the body are skipped, new keys are not visited).
proc execMutFor(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
  let cont = vm.evalExpr(fp, curClosure, s.forIter)
  if cont.kind != vkSeq and cont.kind != vkTable:
    rfail("'mitems' / 'mpairs' / 'mvalues' need a seq or a Table", s.line)
  let wbSlot = s.forSlots[^1]
  var keys: seq[Val]
  var n = 0
  if cont.kind == vkSeq:
    n = sqLen(cont.vSeq)
  else:
    for k in cont.vTab.data.keys: keys.add(k)
    n = keys.len
  var idx = 0
  while idx < n:
    if cont.kind == vkSeq:
      if idx >= sqLen(cont.vSeq): break
      if s.forMut == 2: vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
      vm.setSlot(s.forIsGlobal, wbSlot, fp, sqGet(cont.vSeq, idx))
    else:
      if not cont.vTab.data.hasKey(keys[idx]):
        inc idx
        continue
      if s.forMut == 2: vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, keys[idx])
      vm.setSlot(s.forIsGlobal, wbSlot, fp, cont.vTab.data[keys[idx]])
    var outSig = ExecSig(kind: sigNone)
    var stop = false
    try:
      for st in s.forBody:
        let sig = vm.execStmt(fp, curClosure, st)
        if sig.kind == sigReturn:
          outSig = sig
          stop = true
          break
        if sig.kind == sigBreak:
          if sig.label.len > 0: outSig = sig
          stop = true
          break
        if sig.kind == sigContinue: break
    finally:
      let nv = vm.getSlotVal(s.forIsGlobal, wbSlot, fp)
      if cont.kind == vkSeq:
        if idx < sqLen(cont.vSeq): sqSet(cont.vSeq, idx, nv)
      elif cont.vTab.data.hasKey(keys[idx]):
        cont.vTab.data[keys[idx]] = nv
    if stop: return outSig
    inc idx
  ExecSig(kind: sigNone)

# `x = <int op>`, `x += <int>`, `x -= <int>` on an int local / global: the slot is updated in place (27, R4).
# INVARIANT: returns false only BEFORE anything is evaluated, so the general path never evaluates twice.
proc tryAssignInt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): bool =
  let target = s.asgnTarget
  if target.kind != ekIdent or target.vaKind notin {vaLocal, vaGlobal}: return false
  let rhs = s.asgnVal
  if rhs.typ.isNil or rhs.typ.kind != tkInt: return false
  var op = 0
  if s.asgnOp == "=":
    if not isPlainIntOp(rhs): return false
  elif s.asgnOp == "+=": op = 1
  elif s.asgnOp == "-=": op = 2
  else: return false
  let isLocal = target.vaKind == vaLocal
  let kind = if isLocal: vm.regs[fp + target.vaSlot].kind else: vm.globals[target.vaSlot].kind
  if kind != vkInt: return false
  let n = vm.evalInt(fp, curClosure, rhs)
  # the address is taken AFTER the evaluation: a call in `rhs` may grow `vm.regs`
  let p = if isLocal: addr vm.regs[fp + target.vaSlot] else: addr vm.globals[target.vaSlot]
  case op
  of 1: p[].vInt += n
  of 2: p[].vInt -= n
  else:
    p[].vInt = n
    p[].vUns = false
  true

proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
  case s.kind
  of skGroup:
    for sub in s.grpStmts:
      let sig = vm.execStmt(fp, curClosure, sub)
      if sig.kind != sigNone: return sig

  of skImport:
    # CONTRACT(11->15): an `include` statement (impItems kind 4) runs its statements in place each time it is
    # executed; imported modules run once per file.
    let isInclude = s.impItems.len > 0 and s.impItems[0].kind == 4
    for item in s.impCompiled:
      if not isInclude:
        if item.path in vm.executedModules: continue
        vm.executedModules[item.path] = true
      for st in item.stmts:
        let sig = vm.execStmt(0, nil, st)
        if sig.kind != sigNone: return sig

  of skTypeDecl:
    discard

  of skDiscard:
    if not s.discardExpr.isNil: discard vm.callUfcsOrExpr(fp, curClosure, s.discardExpr)

  of skVar:
    if s.varNames.len > 1:
      let tv = vm.callUfcsOrExpr(fp, curClosure, s.varInit)
      for i in 0 ..< s.varNames.len:
        let v = cloneValueSemantics(tv.vTup.fields[i].val)
        vm.setSlot(s.varIsGlobal[i], s.varSlots[i], fp, v)
        if s.varIsGlobal[i] and v.kind == vkProc:
          procRegistry[s.varNames[i]] = v.vProc
    else:
      var v: Val
      if not s.varInit.isNil:
        v = cloneFor(s.varInit, vm.callUfcsOrExpr(fp, curClosure, s.varInit))
        if not s.varResolvedType.isNil and s.varResolvedType.kind == tkTuple and v.kind == vkTuple:
          for i in 0 ..< v.vTup.fields.len:
            v.vTup.fields[i].name = s.varResolvedType.tupFields[i].name
      else:
        v = defaultVal(s.varResolvedType)
      vm.setSlot(s.varIsGlobal[0], s.varSlots[0], fp, v)
      if s.varIsGlobal[0] and v.kind == vkProc:
        procRegistry[s.varNames[0]] = v.vProc

  of skAssign:
    if vm.tryAssignInt(fp, curClosure, s): return
    var rhs = vm.callUfcsOrExpr(fp, curClosure, s.asgnVal)
    if s.asgnOp == "=": rhs = cloneFor(s.asgnVal, rhs)
    vm.assignLVal(fp, curClosure, s.asgnTarget, s.asgnOp, rhs, s.line)

  of skEcho:
    var outStr = ""
    for a in s.echoArgs:
      outStr.add(valToStr(vm.callUfcsOrExpr(fp, curClosure, a)))
    echo outStr

  of skExpr:
    if s.isValue: vm.lastTail = vm.callUfcsOrExpr(fp, curClosure, s.exprStmt)
    else: discard vm.callUfcsOrExpr(fp, curClosure, s.exprStmt)

  of skIf:
    # NOTE(design): index access on purpose; `for br in s.ifBranches` binds a COPY of the (cond, body) tuple, i.e. a
    # seq allocation plus a refcount per statement, on every execution of an `if`.
    for bi in 0 ..< s.ifBranches.len:
      if vm.evalBool(fp, curClosure, s.ifBranches[bi].cond):
        for si in 0 ..< s.ifBranches[bi].body.len:
          let sig = vm.execStmt(fp, curClosure, s.ifBranches[bi].body[si])
          if sig.kind != sigNone: return sig
        return ExecSig(kind: sigNone)
    for st in s.ifElse:
      let sig = vm.execStmt(fp, curClosure, st)
      if sig.kind != sigNone: return sig

  of skWhile:
    while vm.evalBool(fp, curClosure, s.whileCond):
      for st in s.whileBody:
        let sig = vm.execStmt(fp, curClosure, st)
        if sig.kind == sigReturn: return sig
        if sig.kind == sigBreak:
          if sig.label.len > 0: return sig
          return ExecSig(kind: sigNone)
        if sig.kind == sigContinue: break

  of skFor:
    if s.forMut != 0: return vm.execMutFor(fp, curClosure, s)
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
      let a0 = vm.evalInt(fp, curClosure, ca[0])
      let b0 = vm.evalInt(fp, curClosure, ca[1])
      let step = if ca.len == 3: vm.evalInt(fp, curClosure, ca[2]) else: 1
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
      let lo = vm.evalInt(fp, curClosure, s.forIter.binLeft)
      let rawHi = vm.evalInt(fp, curClosure, s.forIter.binRight)
      let hasItems = if s.forRangeIncl: lo <= rawHi else: lo < rawHi
      if hasItems:
        # INVARIANT: `hi` is computed only for a non-empty range (lo < rawHi, so rawHi > low(int)), and idx is
        # compared with hi BEFORE it is incremented, so neither step can wrap (24.3 D2).
        let hi = if s.forRangeIncl: rawHi else: rawHi - 1
        let slot = s.forSlots[0]
        var idx = lo
        while true:
          if s.forIsGlobal: vm.globals[slot] = Val(kind: vkInt, vInt: idx)
          else: vm.regs[fp + slot] = Val(kind: vkInt, vInt: idx)
          for st in s.forBody:
            let sig = vm.execStmt(fp, curClosure, st)
            if sig.kind == sigReturn: return sig
            if sig.kind == sigBreak:
              if sig.label.len > 0: return sig
              return ExecSig(kind: sigNone)
            if sig.kind == sigContinue: break
          if idx == hi: break
          inc idx
      return ExecSig(kind: sigNone)

    let it = vm.callUfcsOrExpr(fp, curClosure, s.forIter)
    case it.kind
    of vkSeq:
      # NOTE(design): walks the live seq by index, length fixed at loop start (no copy of the whole seq).
      let seqRef = it.vSeq
      let seqLen = sqLen(seqRef)
      var idx = -1
      while true:
        inc idx
        if idx >= seqLen or idx >= sqLen(seqRef): break
        let item = sqGet(seqRef, idx)
        if s.forUnpack:
          for vi in 0 ..< s.forVars.len:
            vm.setSlot(s.forIsGlobal, s.forSlots[vi], fp, item.vTup.fields[vi].val)
        elif s.forVars.len == 1:
          vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, item)
        else:
          vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
          vm.setSlot(s.forIsGlobal, s.forSlots[1], fp, item)
        for st in s.forBody:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind == sigReturn: return sig
          if sig.kind == sigBreak:
            if sig.label.len > 0: return sig
            return ExecSig(kind: sigNone)
          if sig.kind == sigContinue: break
    of vkStr:
      let strCopy = it.vStr
      for ch in strCopy:
        vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkStr, vStr: $ch))
        for st in s.forBody:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind == sigReturn: return sig
          if sig.kind == sigBreak:
            if sig.label.len > 0: return sig
            return ExecSig(kind: sigNone)
          if sig.kind == sigContinue: break
    of vkTable:
      var tabEntries: seq[(Val, Val)]
      for k, v in it.vTab.data: tabEntries.add((k, v))
      for (k, v) in tabEntries:
        if s.forVars.len == 1:
          vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, k)
        else:
          vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, k)
          vm.setSlot(s.forIsGlobal, s.forSlots[1], fp, v)
        for st in s.forBody:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind == sigReturn: return sig
          if sig.kind == sigBreak:
            if sig.label.len > 0: return sig
            return ExecSig(kind: sigNone)
          if sig.kind == sigContinue: break
    of vkJson:
      let jn = it.vJson
      let single = s.forVars.len == 1
      var kvs: seq[(Val, Val)]
      case jn.kind
      of JObject:
        for k, v in jn.pairs:
          if single: kvs.add((Val(kind: vkJson, vJson: newJString(k)), Val(kind: vkVoid)))
          else: kvs.add((Val(kind: vkStr, vStr: k), Val(kind: vkJson, vJson: v)))
      of JArray:
        for i, v in jn.elems:
          if single: kvs.add((Val(kind: vkJson, vJson: v), Val(kind: vkVoid)))
          else: kvs.add((Val(kind: vkStr, vStr: $i), Val(kind: vkJson, vJson: v)))
      else:
        rfail("Cannot iterate over JSON value of kind " & $jn.kind, s.line)
      for (a, b) in kvs:
        vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, a)
        if not single:
          vm.setSlot(s.forIsGlobal, s.forSlots[1], fp, b)
        for st in s.forBody:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind == sigReturn: return sig
          if sig.kind == sigBreak:
            if sig.label.len > 0: return sig
            return ExecSig(kind: sigNone)
          if sig.kind == sigContinue: break
    else:
      rfail("Cannot iterate over this value", s.line)

  of skCase:
    let cv = vm.callUfcsOrExpr(fp, curClosure, s.caseExpr)
    # NOTE(design): index access on purpose, like skIf: `for br in s.caseBranches` binds a COPY of the (pats, body) tuple.
    for bi in 0 ..< s.caseBranches.len:
      var matched = false
      for pj in 0 ..< s.caseBranches[bi].pats.len:
        let pv = vm.callUfcsOrExpr(fp, curClosure, s.caseBranches[bi].pats[pj].val)
        if s.caseBranches[bi].pats[pj].isRange:
          let hv = vm.callUfcsOrExpr(fp, curClosure, s.caseBranches[bi].pats[pj].hiVal)
          case cv.kind
          of vkInt: matched = cv.vInt >= pv.vInt and cv.vInt <= hv.vInt
          of vkEnum: matched = cv.vEnumOrd >= pv.vEnumOrd and cv.vEnumOrd <= hv.vEnumOrd
          of vkStr: matched = cv.vStr >= pv.vStr and cv.vStr <= hv.vStr
          else: discard
        else:
          matched = (cv == pv)
        if matched: break
      if matched:
        for si in 0 ..< s.caseBranches[bi].body.len:
          let sig = vm.execStmt(fp, curClosure, s.caseBranches[bi].body[si])
          if sig.kind != sigNone: return sig
        return ExecSig(kind: sigNone)
    for st in s.caseElse:
      let sig = vm.execStmt(fp, curClosure, st)
      if sig.kind != sigNone: return sig

  of skTry:
    var outSig = ExecSig(kind: sigNone)
    try:
      try:
        for st in s.tryBody:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind != sigNone:
            outSig = sig
            break
      except CatchableError as ex:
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
      let keepTail = vm.lastTail            # a `finally` must not clobber a block-expression value
      for st in s.finallyBody:
        let sig = vm.execStmt(fp, curClosure, st)
        if sig.kind != sigNone:
          outSig = sig
          break
      vm.lastTail = keepTail
    return outSig

  of skRaise:
    if s.raiseExpr.isNil:
      if vm.excStack.len == 0: rfail("No exception to re-raise", s.line, "ReraiseDefect")
      let cur = vm.excStack[^1]
      raise NashThrown(msg: valToStr(cur.vObj.fields.getOrDefault("msg", Val(kind: vkStr, vStr: ""))), val: cur)
    let msgVal = vm.callUfcsOrExpr(fp, curClosure, s.raiseExpr)
    if msgVal.kind == vkObject:
      raise NashThrown(msg: valToStr(msgVal.vObj.fields.getOrDefault("msg", Val(kind: vkStr, vStr: ""))), val: msgVal)
    rfail(valToStr(msgVal), s.line)

  of skProc:
    if s.procGenericNames.len > 0 or s.procIsTemplate: return ExecSig(kind: sigNone)
    let pr = ProcRef(
      procId: s.procId,
      localCount: s.procLocalCount,
      resultSlot: s.procResultSlot,
      params: s.procResolvedType.procParams,
      retType: s.procResolvedType.procRet,
      body: s.procBody,
      savedFrames: (if s.procUsesUp: captureActiveFrames(vm, curClosure)
                    else: initTable[int, seq[Val]]()))
    vm.setSlot(s.procIsGlobal, s.procSlot, fp, Val(kind: vkProc, vProc: pr))
    procRegistry[s.procName] = pr

  of skReturn:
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
    return ExecSig(kind: sigReturn, hasRetVal: true,
                   val: cloneFor(s.retExpr, vm.callUfcsOrExpr(fp, curClosure, s.retExpr)))

  of skBreak:
    return ExecSig(kind: sigBreak, label: s.breakLabel)

  of skDefer:
    discard

  of skBlock:
    for st in s.blockBody:
      let sig = vm.execStmt(fp, curClosure, st)
      if sig.kind == sigBreak and sig.label.len > 0 and sig.label == s.blockLabel:
        return ExecSig(kind: sigNone)
      if sig.kind != sigNone: return sig

  of skContinue:
    return ExecSig(kind: sigContinue)


