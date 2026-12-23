# ==============================================================================
# 7. Fast Register-Slot Virtual Machine
# ==============================================================================
type
  SigKind = enum sigNone, sigReturn, sigBreak, sigContinue
  ExecSig = object
    kind: SigKind
    hasRetVal: bool
    label: string
    val: Val

  # One active `for ... in myIterator(...)` loop: every `yield` runs the loop body in the caller's frame.
  YieldCtx = object
    forStmt: Stmt
    callerFp: int
    callerClosure: ProcRef
    outSig: ExecSig        # how the loop body left the loop (break / return / labelled break)
  ActiveFrame = object
    procId: int
    fp: int
    localCount: int

  VM = ref object
    types: Table[string, NType]
    globals: seq[Val]
    regs: seq[Val]
    sp: int
    frames: seq[ActiveFrame]
    scriptArgs: seq[string]
    executedModules: Table[string, bool]
    lastTail: Val        # value of the last flagged (Stmt.isValue) tail expression
    excStack: seq[Val]   # exceptions currently being handled (bare `raise`, getCurrentException)
    yieldStack: seq[YieldCtx]   # active inline-iterator loops (innermost last)

# getScriptPath(): the directory of the main script, or the directory nash was started in (REPL, -e, stdin).
# Set once by main() (25); a global because `:reset` (24) builds a new VM.
# nashScriptDir: as invoked (symlinks NOT resolved) -> getScriptPath(false)
# nashScriptDirReal: symlinks resolved              -> getScriptPath() / getScriptPath(true)
var nashScriptDir = ""
var nashScriptDirReal = ""
# Directory of the nash binary as invoked (argv[0] / $PATH entry, symlinks NOT resolved) -> getNashBinPath(false).
# The resolved one is getAppDir().
var nashBinDirRaw = ""

proc newVM(tc: TypeChecker, scriptArgs: seq[string] = @[]): VM =
  result = VM(
    types: tc.types,
    globals: newSeq[Val](max(64, tc.nextGlobalSlot + 16)),
    regs: newSeq[Val](4096),
    sp: 0,
    scriptArgs: scriptArgs,
    executedModules: initTable[string, bool]()
  )

proc syncWithTypeChecker(vm: VM, tc: TypeChecker) =
  vm.types = tc.types
  if vm.globals.len < tc.nextGlobalSlot:
    vm.globals.setLen(tc.nextGlobalSlot + 32)

proc setSlot(vm: VM, isGlobal: bool, slot: int, fp: int, v: Val) {.inline.} =
  if isGlobal:
    if slot >= vm.globals.len: vm.globals.setLen(slot + 32)
    vm.globals[slot] = v
  else:
    vm.regs[fp + slot] = v

# ---- exceptions ----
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
  var tab = initFieldMap(t.objFields.len)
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
var procRegistry = initTable[string, ProcRef]()

proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val
proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig
proc evalInt(vm: VM, fp: int, curClosure: ProcRef, e: Expr): int      # 14 (27, R4)
proc assignLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, op: string, rhs: Val, line: int)
proc appendStrLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, piece: string, line: int)

proc captureActiveFrames(vm: VM, parentClosure: ProcRef): Table[int, seq[Val]] =
  result = initTable[int, seq[Val]]()
  if not parentClosure.isNil:
    for k, v in parentClosure.savedFrames: result[k] = v
  for fr in vm.frames:
    result[fr.procId] = vm.regs[fr.fp ..< fr.fp + fr.localCount]

# INVARIANT: a frame's register slots are released when its call ends. Otherwise the values of a finished call
# (seqs, objects, strings) stay reachable from vm.regs until a later call happens to reuse the same slots.
proc releaseFrame(vm: VM, fp, count: int) {.inline.} =
  for i in fp ..< fp + count:
    if vm.regs[i].kind >= vkStr:
      vm.regs[i] = Val(kind: vkVoid)

# NOTE(design): Nash calls recurse on the native Nim stack (callProc -> execStmt -> evalExpr -> callProc), so
# unbounded recursion would segfault. The real stack use is measured (the native frame size per Nash call
# varies a lot, so counting vm.frames would need a magic number). Assumes the usual downward-growing stack
# and an 8 MB main-thread stack; the budget leaves headroom for builtins and for unwinding.
const maxNativeStackBytes = 6 * 1024 * 1024
var stackBaseAddr: uint = 0

proc checkStackDepth(line: int) =
  var marker: byte = 0
  let here = cast[uint](addr marker)
  if stackBaseAddr == 0:
    stackBaseAddr = here
  elif here < stackBaseAddr and stackBaseAddr - here > uint(maxNativeStackBytes):
    rfail("recursion too deep (stack limit reached)", line, "ResourceExhaustedError")

proc callProc(vm: VM, callerFp: int, callerClosure: ProcRef, fn: ProcRef, argExprs: seq[Expr], line: int): Val =
  checkStackDepth(line)
  let newFp = vm.sp
  let needed = newFp + fn.localCount
  if vm.regs.len < needed:
    vm.regs.setLen(max(needed + 1024, vm.regs.len * 2))
  let paramOffset = if fn.resultSlot >= 0: 1 else: 0
  var writeBacks: seq[tuple[paramSlot: int, targetExpr: Expr, orig: Val]]
  var framePushed = false
  # INVARIANT: the callee frame is reserved BEFORE the arguments are evaluated and every argument is stored straight
  # into it. A nested call inside an argument builds its frame at the new vm.sp (above `needed`), so it cannot overwrite
  # this frame. The frame goes on vm.frames only when the body starts.
  vm.sp = needed
  try:
    for i in 0 ..< fn.params.len:
      # NOTE(design): no `let p = fn.params[i]`: that copies the ProcParamType (with its name string) on every call.
      # Fast paths (27, R5): no temporary Val. They must store what `evalExpr` would return: an int literal, a plain
      # int `+ - *`, or a copy of a local that holds no ref.
      if i < argExprs.len and not fn.params[i].isVar:
        let a = argExprs[i]
        if a.kind == ekInt or (a.kind == ekBinary and a.wrapBits == 0 and a.fastOp in {fboAddInt, fboSubInt, fboMulInt}):
          let n = vm.evalInt(callerFp, callerClosure, a)   # first: a nested call may grow vm.regs
          vm.regs[newFp + paramOffset + i] = Val(kind: vkInt, vInt: n)
          continue
        if a.kind == ekIdent and a.vaKind == vaLocal and vm.regs[callerFp + a.vaSlot].kind < vkStr:
          vm.regs[newFp + paramOffset + i] = vm.regs[callerFp + a.vaSlot]
          continue
      var argVal: Val
      if i < argExprs.len:
        argVal = vm.evalExpr(callerFp, callerClosure, argExprs[i])   # non-var parameters are immutable, so sharing is safe
      else:
        if fn.params[i].defaultExpr.isNil:
          rfail("Missing argument " & $(i + 1) & " in call", line)
        argVal = cloneValueSemantics(vm.evalExpr(callerFp, callerClosure, fn.params[i].defaultExpr))
      if fn.params[i].isVar and i < argExprs.len:
        # `orig` is only compared by `sameInstance`, which is false for every other kind: do not copy a string for it
        writeBacks.add((paramOffset + i, argExprs[i],
                        if argVal.kind in {vkSeq, vkTable, vkTuple, vkObject}: argVal else: Val(kind: vkVoid)))
      # NOTE(design): `move` avoids a second copy of a string argument. The slot still owns its own copy, because the
      # body may change the caller's variable. `argVal` must not be read after this line.
      vm.regs[newFp + paramOffset + i] = move(argVal)
    if fn.resultSlot >= 0:
      vm.regs[newFp + fn.resultSlot] = defaultVal(fn.retType)
    vm.frames.add(ActiveFrame(procId: fn.procId, fp: newFp, localCount: fn.localCount))
    framePushed = true
    for st in fn.body:
      # (27, R5) `return a + b` directly in the body. Other expressions keep the execStmt path.
      if st.kind == skReturn and not st.retIsYield and not st.retExpr.isNil:
        let e = st.retExpr
        if e.kind == ekBinary and e.wrapBits == 0 and e.fastOp in {fboAddInt, fboSubInt, fboMulInt}:
          let n = vm.evalInt(newFp, fn, e)
          result = Val(kind: vkInt, vInt: n)
          return
      let sig = vm.execStmt(newFp, fn, st)
      if sig.kind == sigReturn:
        if sig.hasRetVal:
          result = sig.val
        elif fn.resultSlot >= 0:
          result = vm.regs[newFp + fn.resultSlot]
        else:
          result = Val(kind: vkVoid)
        return
    if fn.resultSlot >= 0:
      result = vm.regs[newFp + fn.resultSlot]
    else:
      result = Val(kind: vkVoid)
  finally:
    var wbIdx: seq[int]
    var wbVals: seq[Val]
    if framePushed:
      for wi in 0 ..< writeBacks.len:
        let slot = newFp + writeBacks[wi].paramSlot
        if not sameInstance(vm.regs[slot], writeBacks[wi].orig):
          wbIdx.add(wi)
          wbVals.add(move(vm.regs[slot]))     # the frame is released below
      discard vm.frames.pop()
    vm.sp = newFp
    vm.releaseFrame(newFp, fn.localCount)
    for j in 0 ..< wbIdx.len:
      let target = writeBacks[wbIdx[j]].targetExpr
      # a string into a local or global: what `assignLVal` with "=" does, without its copy
      if wbVals[j].kind == vkStr and target.kind == ekIdent and target.vaKind == vaLocal:
        vm.regs[callerFp + target.vaSlot] = move(wbVals[j])
      elif wbVals[j].kind == vkStr and target.kind == ekIdent and target.vaKind == vaGlobal:
        vm.globals[target.vaSlot] = move(wbVals[j])
      else:
        vm.assignLVal(callerFp, callerClosure, target, "=", wbVals[j], line)

proc callProcVals(vm: VM, fn: ProcRef, vals: seq[Val]): Val =
  checkStackDepth(0)
  let newFp = vm.sp
  let needed = newFp + fn.localCount
  if vm.regs.len < needed:
    vm.regs.setLen(max(needed + 1024, vm.regs.len * 2))
  if fn.resultSlot >= 0:
    vm.regs[newFp + fn.resultSlot] = defaultVal(fn.retType)
  let paramOffset = if fn.resultSlot >= 0: 1 else: 0
  for i, v in vals:
    vm.regs[newFp + paramOffset + i] = v
  vm.sp = needed
  vm.frames.add(ActiveFrame(procId: fn.procId, fp: newFp, localCount: fn.localCount))
  try:
    for st in fn.body:
      let sig = vm.execStmt(newFp, fn, st)
      if sig.kind == sigReturn:
        return if sig.hasRetVal: sig.val elif fn.resultSlot >= 0: vm.regs[newFp + fn.resultSlot] else: Val(kind: vkVoid)
    return if fn.resultSlot >= 0: vm.regs[newFp + fn.resultSlot] else: Val(kind: vkVoid)
  finally:
    discard vm.frames.pop()
    vm.sp = newFp
    vm.releaseFrame(newFp, fn.localCount)

