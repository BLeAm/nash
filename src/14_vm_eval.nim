# a - b for a >= 0 without wrapping: saturates at high(int) when b is very negative (also b == low(int)).
proc subSat(a, b: int): int =
  if b < 0 and a > high(int) + b: high(int)
  else: a - b

# ---- bitwise shift helpers: shl/shr are logical (like Nim), ashr is arithmetic ----
# Shift counts >= 64 saturate (shl/shr -> 0, ashr -> 0 or -1); negative counts are an error.
proc nashShl(a, b: int, line: int): int =
  if b < 0: rfail("Negative shift count", line)
  if b >= 64: return 0
  cast[int](cast[uint](a) shl b)

proc nashShr(a, b: int, line: int): int =
  if b < 0: rfail("Negative shift count", line)
  if b >= 64: return 0
  cast[int](cast[uint](a) shr b)

proc nashAshr(a, b: int, line: int): int =
  if b < 0: rfail("Negative shift count", line)
  let n = min(b, 63)
  if a >= 0: cast[int](cast[uint](a) shr n)
  else: not cast[int](cast[uint](not a) shr n)

# 21.8 round B: an ekUnary / ekBinary node of a sized type (`e.wrapBits != 0`, set by `wrapSized`, 10). Only the operators that the
# checker marks are handled here. The result is the same as the conversion builtin (13) of the type applied to the plain operation.
proc evalWrapped(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  var n = 0
  if e.kind == ekUnary:
    let v = vm.evalExpr(fp, curClosure, e.unExpr).vInt
    n = (if e.unOp == "not": not v else: -v)
  else:
    case e.fastOp
    of fboAddFloat, fboSubFloat, fboMulFloat:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vFloat
      let r = vm.evalExpr(fp, curClosure, e.binRight).vFloat
      var f = 0.0
      if e.fastOp == fboAddFloat: f = l + r
      elif e.fastOp == fboSubFloat: f = l - r
      else: f = l * r
      return Val(kind: vkFloat, vFloat: float(float32(f)))
    of fboDivFloat:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      let rv = vm.evalExpr(fp, curClosure, e.binRight)
      let lf = if lv.kind == vkInt: float(lv.vInt) else: lv.vFloat
      let rf = if rv.kind == vkInt: float(rv.vInt) else: rv.vFloat
      if rf == 0.0: rfail("Division by zero", e.line, "DivByZeroDefect")
      return Val(kind: vkFloat, vFloat: float(float32(lf / rf)))
    else:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      case e.fastOp
      of fboAddInt: n = l + r
      of fboSubInt: n = l - r
      of fboMulInt: n = l * r
      of fboDivInt:
        if r == 0: rfail("Integer division by zero", e.line, "DivByZeroDefect")
        n = l div r
      of fboModInt:
        if r == 0: rfail("Modulo by zero", e.line, "DivByZeroDefect")
        n = l mod r
      of fboAndInt: n = l and r
      of fboOrInt: n = l or r
      of fboXorInt: n = l xor r
      of fboShlInt: n = nashShl(l, r, e.line)
      of fboShrInt: n = nashShr(l, r, e.line)
      of fboAshrInt: n = nashAshr(l, r, e.line)
      else: rfail("internal error: operator '" & e.binOp & "' cannot be wrapped", e.line)
  # wrapToBits (13) leaves 64 bits unchanged; only uint64 has that width here, and its result carries the flag
  Val(kind: vkInt, vInt: wrapToBits(n, int(e.wrapBits), e.wrapUns), vUns: e.wrapBits == 64)

# ---- 26 S2 (str-2-borrow-index): borrowed read of a string variable (roadmap 26, option A) ----
# INVARIANT 1: every other operand (index, bounds) is evaluated BEFORE the borrow. The fast paths only run when those operands
#   cannot run user code or assign a variable (`strReadPureInt`), so `s[f()]` keeps today's order via the general path (n674).
# INVARIANT 2: a borrow (`strReadSlot`) lives inside one evalExpr branch; nothing that can run user code, push a frame or grow
#   `vm.regs` / `vm.globals` happens while the pointer is held.
# INVARIANT 3: a borrowed value is never stored or returned; the branches build a fresh `Val` (one char, a slice, an int).
# INVARIANT 4: anything else (captured variable, field, element, converter, call, non-string slot) goes through `evalExpr` as before.
proc strReadVar(e: Expr): bool {.inline.} =
  ## A plain local / global variable: reading it runs no user code and cannot fail.
  e.kind == ekIdent and e.vaKind in {vaLocal, vaGlobal}

proc strReadSlot(vm: VM, fp: int, e: Expr): ptr Val {.inline.} =
  ## Borrow the slot of a `strReadVar` expression without copying its `Val` (INVARIANT 2, 3).
  if e.vaKind == vaLocal: addr vm.regs[fp + e.vaSlot] else: addr vm.globals[e.vaSlot]

proc strReadPureInt(e: Expr): bool =
  ## An index / bound whose evaluation runs no user code and assigns nothing: int literal, variable, built-in int arithmetic.
  case e.kind
  of ekInt: true
  of ekIdent: e.vaKind in {vaLocal, vaGlobal, vaOuterLocal}
  of ekBinary:
    e.wrapBits == 0 and e.fastOp in {fboAddInt, fboSubInt, fboMulInt, fboDivInt, fboModInt} and
      strReadPureInt(e.binLeft) and strReadPureInt(e.binRight)
  else: false

proc evalExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val =
  case e.kind
  of ekInt: Val(kind: vkInt, vInt: e.intVal)
  of ekFloat: Val(kind: vkFloat, vFloat: e.floatVal)
  of ekBool: Val(kind: vkBool, vBool: e.boolVal)
  of ekStr: Val(kind: vkStr, vStr: e.strVal)
  of ekIdent:
    case e.vaKind
    of vaLocal: vm.regs[fp + e.vaSlot]
    of vaGlobal: vm.globals[e.vaSlot]
    of vaEnumConst: Val(kind: vkEnum, vEnumOrd: e.vaSlot, vEnumType: e.vaEnumType)
    of vaOuterLocal:
      for i in countdown(vm.frames.len - 1, 0):
        if vm.frames[i].procId == e.vaOwnerProc:
          return vm.regs[vm.frames[i].fp + e.vaSlot]
      if curClosure.isNil or e.vaOwnerProc notin curClosure.savedFrames:
        rfail("Captured variable '" & e.identName & "' is no longer available", e.line)
      curClosure.savedFrames[e.vaOwnerProc][e.vaSlot]
    of vaUnresolved: rfail("Unresolved symbol '" & e.identName & "'", e.line)
  of ekShell:
    var cmd = ""
    for p in e.shParts: cmd.add(valToStr(vm.evalExpr(fp, curClosure, p)))
    case e.shMode
    of smExitCode: Val(kind: vkInt, vInt: runShellExitCode(cmd))
    of smOutput: Val(kind: vkStr, vStr: runShellOutput(cmd))
    of smBoth:
      let (o, c) = runShellBoth(cmd)
      Val(kind: vkTuple, vTup: TupRef(fields: @[
        ("output", Val(kind: vkStr, vStr: o)), ("code", Val(kind: vkInt, vInt: c))]))
  of ekFromJson:
    let raw = vm.evalExpr(fp, curClosure, e.fjExpr).vStr
    fromJsonFast(raw, e.fjTargetType, e.line)
  of ekIfExpr:
    if vm.evalExpr(fp, curClosure, e.ifeCond).vBool: vm.evalExpr(fp, curClosure, e.ifeThen)
    else: vm.evalExpr(fp, curClosure, e.ifeElse)
  of ekUnary:
    if e.wrapBits != 0: return vm.evalWrapped(fp, curClosure, e)
    let v = vm.evalExpr(fp, curClosure, e.unExpr)
    case e.unOp
    of "not":
      if v.kind == vkInt: Val(kind: vkInt, vInt: not v.vInt)
      else: Val(kind: vkBool, vBool: not v.vBool)
    of "-":
      if v.kind == vkInt: Val(kind: vkInt, vInt: -v.vInt)
      else: Val(kind: vkFloat, vFloat: -v.vFloat)
    of "$": Val(kind: vkStr, vStr: valToStr(v))
    else: Val(kind: vkVoid)
  of ekBinary:
    if e.wrapBits != 0: return vm.evalWrapped(fp, curClosure, e)
    case e.fastOp
    of fboAddInt:
      return Val(kind: vkInt, vInt: vm.evalExpr(fp, curClosure, e.binLeft).vInt + vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboSubInt:
      return Val(kind: vkInt, vInt: vm.evalExpr(fp, curClosure, e.binLeft).vInt - vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboMulInt:
      return Val(kind: vkInt, vInt: vm.evalExpr(fp, curClosure, e.binLeft).vInt * vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboDivInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      if r == 0: rfail("Integer division by zero", e.line, "DivByZeroDefect")
      return Val(kind: vkInt, vInt: l div r)
    of fboModInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      if r == 0: rfail("Modulo by zero", e.line, "DivByZeroDefect")
      return Val(kind: vkInt, vInt: l mod r)
    of fboAddFloat:
      return Val(kind: vkFloat, vFloat: vm.evalExpr(fp, curClosure, e.binLeft).vFloat + vm.evalExpr(fp, curClosure, e.binRight).vFloat)
    of fboSubFloat:
      return Val(kind: vkFloat, vFloat: vm.evalExpr(fp, curClosure, e.binLeft).vFloat - vm.evalExpr(fp, curClosure, e.binRight).vFloat)
    of fboMulFloat:
      return Val(kind: vkFloat, vFloat: vm.evalExpr(fp, curClosure, e.binLeft).vFloat * vm.evalExpr(fp, curClosure, e.binRight).vFloat)
    of fboDivFloat:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      let rv = vm.evalExpr(fp, curClosure, e.binRight)
      let lf = if lv.kind == vkInt: float(lv.vInt) else: lv.vFloat
      let rf = if rv.kind == vkInt: float(rv.vInt) else: rv.vFloat
      if rf == 0.0: rfail("Division by zero", e.line, "DivByZeroDefect")
      return Val(kind: vkFloat, vFloat: lf / rf)
    of fboEqInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt == vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboNeInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt != vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboLtInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt < vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboLeInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt <= vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboGtInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt > vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboGeInt:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vInt >= vm.evalExpr(fp, curClosure, e.binRight).vInt)
    of fboLtFloat:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vFloat < vm.evalExpr(fp, curClosure, e.binRight).vFloat)
    of fboLeFloat:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vFloat <= vm.evalExpr(fp, curClosure, e.binRight).vFloat)
    of fboGtFloat:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vFloat > vm.evalExpr(fp, curClosure, e.binRight).vFloat)
    of fboGeFloat:
      return Val(kind: vkBool, vBool: vm.evalExpr(fp, curClosure, e.binLeft).vFloat >= vm.evalExpr(fp, curClosure, e.binRight).vFloat)
    of fboConcatStr:
      return Val(kind: vkStr, vStr: vm.evalExpr(fp, curClosure, e.binLeft).vStr &
                                    vm.evalExpr(fp, curClosure, e.binRight).vStr)
    of fboConcatSeq:
      return sqConcatVal(vm.evalExpr(fp, curClosure, e.binLeft).vSeq,
                         vm.evalExpr(fp, curClosure, e.binRight).vSeq)
    of fboJoinPath:
      return Val(kind: vkStr, vStr: vm.evalExpr(fp, curClosure, e.binLeft).vStr /
                                    vm.evalExpr(fp, curClosure, e.binRight).vStr)
    of fboAnd:
      let l = vm.evalExpr(fp, curClosure, e.binLeft)
      if not l.vBool: return l
      return vm.evalExpr(fp, curClosure, e.binRight)
    of fboOr:
      let l = vm.evalExpr(fp, curClosure, e.binLeft)
      if l.vBool: return l
      return vm.evalExpr(fp, curClosure, e.binRight)
    of fboAndInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: l and r)
    of fboOrInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: l or r)
    of fboXorInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: l xor r)
    of fboXorBool:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vBool
      let r = vm.evalExpr(fp, curClosure, e.binRight).vBool
      return Val(kind: vkBool, vBool: l xor r)
    of fboShlInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: nashShl(l, r, e.line))
    of fboShrInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: nashShr(l, r, e.line))
    of fboAshrInt:
      let l = vm.evalExpr(fp, curClosure, e.binLeft).vInt
      let r = vm.evalExpr(fp, curClosure, e.binRight).vInt
      return Val(kind: vkInt, vInt: nashAshr(l, r, e.line))
    of fboOf:
      let lv = vm.evalExpr(fp, curClosure, e.binLeft)
      if lv.kind != vkObject: return Val(kind: vkBool, vBool: false)
      return Val(kind: vkBool, vBool: excParentChainHas(lv.vObj.typ, e.binRight.identName))
    of fboGeneric:
      # NOTE(design): `x in a .. b` is a comparison, the range is never built. Decided from the static types (all three
      # operands int), so nothing is evaluated twice; every other shape takes the generic path below unchanged.
      if e.binRight.kind == ekBinary and (e.binOp == "in" or e.binOp == "notin") and
         (e.binRight.binOp == ".." or e.binRight.binOp == "..<") and
         e.binRight.wrapBits == 0 and e.binRight.fastOp == fboGeneric and
         not e.binLeft.typ.isNil and e.binLeft.typ.kind == tkInt and
         not e.binRight.binLeft.typ.isNil and e.binRight.binLeft.typ.kind == tkInt and
         not e.binRight.binRight.typ.isNil and e.binRight.binRight.typ.kind == tkInt:
        let xv = vm.evalExpr(fp, curClosure, e.binLeft)
        let lov = vm.evalExpr(fp, curClosure, e.binRight.binLeft)
        let hiv = vm.evalExpr(fp, curClosure, e.binRight.binRight)
        let inclHi = e.binRight.binOp == ".."
        # no arithmetic on the bounds, so nothing can wrap; uint64 values compare as unsigned
        let inR =
          if xv.vUns or lov.vUns or hiv.vUns:
            cast[uint64](xv.vInt) >= cast[uint64](lov.vInt) and
              (if inclHi: cast[uint64](xv.vInt) <= cast[uint64](hiv.vInt) else: cast[uint64](xv.vInt) < cast[uint64](hiv.vInt))
          else:
            xv.vInt >= lov.vInt and (if inclHi: xv.vInt <= hiv.vInt else: xv.vInt < hiv.vInt)
        return Val(kind: vkBool, vBool: if e.binOp == "in": inR else: not inR)
      let l = vm.evalExpr(fp, curClosure, e.binLeft)
      let r = vm.evalExpr(fp, curClosure, e.binRight)
      case e.binOp
      of "..", "..<":
        # INVARIANT: an empty range never computes `hi`, so `r.vInt - 1` cannot wrap (24.3 D2, D4).
        let inclHi = e.binOp == ".."
        if (if inclHi: l.vInt > r.vInt else: l.vInt >= r.vInt):
          return newSeqVal(@[])
        let hi = if inclHi: r.vInt else: r.vInt - 1
        let span = cast[uint64](hi) - cast[uint64](l.vInt)          # modular, exact because l.vInt <= hi
        # the capacity is only a hint: clamped, an exact preallocation of a gigantic span only moves the failure earlier
        var xs = newSeqOfCap[Val](if span >= uint64(1 shl 24): 1 shl 24 else: int(span) + 1)
        var n = l.vInt
        while true:
          xs.add(Val(kind: vkInt, vInt: n))
          if n == hi: break                              # never increments past hi (hi may be high(int))
          inc n
        return newSeqVal(xs)
      of "==": return Val(kind: vkBool, vBool: l == r)
      of "!=": return Val(kind: vkBool, vBool: l != r)
      of "<":
        let b = case l.kind
          of vkStr: l.vStr < r.vStr
          of vkEnum: l.vEnumOrd < r.vEnumOrd
          of vkInt: l.vInt < r.vInt
          of vkFloat: l.vFloat < r.vFloat
          else: false
        return Val(kind: vkBool, vBool: b)
      of "<=":
        let b = case l.kind
          of vkStr: l.vStr <= r.vStr
          of vkEnum: l.vEnumOrd <= r.vEnumOrd
          of vkInt: l.vInt <= r.vInt
          of vkFloat: l.vFloat <= r.vFloat
          else: false
        return Val(kind: vkBool, vBool: b)
      of ">":
        let b = case l.kind
          of vkStr: l.vStr > r.vStr
          of vkEnum: l.vEnumOrd > r.vEnumOrd
          of vkInt: l.vInt > r.vInt
          of vkFloat: l.vFloat > r.vFloat
          else: false
        return Val(kind: vkBool, vBool: b)
      of ">=":
        let b = case l.kind
          of vkStr: l.vStr >= r.vStr
          of vkEnum: l.vEnumOrd >= r.vEnumOrd
          of vkInt: l.vInt >= r.vInt
          of vkFloat: l.vFloat >= r.vFloat
          else: false
        return Val(kind: vkBool, vBool: b)
      of "in", "notin":
        let found = case r.kind
          of vkSeq: sqHas(r.vSeq, l)
          of vkTable: r.vTab.data.hasKey(l)
          of vkJson: r.vJson.kind == JObject and r.vJson.hasKey(l.vStr)
          of vkStr: l.vStr in r.vStr
          else: false
        return Val(kind: vkBool, vBool: if e.binOp == "in": found else: not found)
      else:
        return Val(kind: vkVoid)

  of ekSeqLit:
    var xs = newSeqOfCap[Val](e.seqItems.len)
    for it in e.seqItems: xs.add(cloneFor(it, vm.evalExpr(fp, curClosure, it)))
    if isBytesSeqType(e.typ) and sqPackable(xs): newBytesFromVals(xs)
    else: newSeqVal(xs)

  of ekTableLit:
    var tab = initOrderedTable[Val, Val]()
    var isSetLit = false
    for p in e.tabPairs:
      if p.v.isNil:
        isSetLit = true      # set literal: the parser left the values nil, the elements are the keys
        tab[cloneFor(p.k, vm.evalExpr(fp, curClosure, p.k))] = Val(kind: vkBool, vBool: true)
      else:
        tab[vm.evalExpr(fp, curClosure, p.k)] = cloneFor(p.v, vm.evalExpr(fp, curClosure, p.v))
    Val(kind: vkTable, vTab: TabRef(data: tab, isSet: isSetLit))

  of ekTupleLit:
    var fs = newSeqOfCap[tuple[name: string, val: Val]](e.tupItems.len)
    for it in e.tupItems:
      fs.add((it.name, cloneFor(it.val, vm.evalExpr(fp, curClosure, it.val))))
    Val(kind: vkTuple, vTup: TupRef(fields: fs))

  of ekIndex:
    # 26 S2: `s[i]` on a string variable with a pure index reads the slot in place (INVARIANT 1-4 above evalExpr).
    if strReadVar(e.idxTarget) and vm.strReadSlot(fp, e.idxTarget)[].kind == vkStr and strReadPureInt(e.idxExpr):
      let k = vm.evalExpr(fp, curClosure, e.idxExpr)
      let p = vm.strReadSlot(fp, e.idxTarget)      # borrowed AFTER the index (INVARIANT 1)
      let idx = if e.idxFromBack: p[].vStr.len - k.vInt else: k.vInt
      if idx < 0 or idx >= p[].vStr.len:
        rfail("String index " & $idx & " out of bounds", e.line, "IndexDefect")
      return Val(kind: vkStr, vStr: $p[].vStr[idx])
    let t = vm.evalExpr(fp, curClosure, e.idxTarget)
    let k = vm.evalExpr(fp, curClosure, e.idxExpr)
    if t.kind == vkVoid: rfail("nil dereference: cannot index nil", e.line, "NilAccessDefect")
    case t.kind
    of vkSeq:
      let idx = if e.idxFromBack: sqLen(t.vSeq) - k.vInt else: k.vInt
      if idx < 0 or idx >= sqLen(t.vSeq):
        rfail("Seq index " & $idx & " out of bounds (len=" & $sqLen(t.vSeq) & ")", e.line, "IndexDefect")
      sqGet(t.vSeq, idx)
    of vkStr:
      let idx = if e.idxFromBack: t.vStr.len - k.vInt else: k.vInt
      if idx < 0 or idx >= t.vStr.len:
        rfail("String index " & $idx & " out of bounds", e.line, "IndexDefect")
      Val(kind: vkStr, vStr: $t.vStr[idx])
    of vkTable:
      if not t.vTab.data.hasKey(k):
        rfail("Key '" & valToStr(k) & "' not found in Table", e.line, "KeyError")
      t.vTab.data[k]
    of vkJson:
      if k.kind == vkStr:
        if t.vJson.kind != JObject or not t.vJson.hasKey(k.vStr):
          rfail("JSON key '" & k.vStr & "' not found", e.line, "KeyError")
        Val(kind: vkJson, vJson: t.vJson[k.vStr])
      else:
        if t.vJson.kind != JArray or k.vInt < 0 or k.vInt >= t.vJson.len:
          rfail("JSON array index " & $k.vInt & " out of bounds", e.line, "IndexDefect")
        Val(kind: vkJson, vJson: t.vJson[k.vInt])
    of vkTuple:
      t.vTup.fields[k.vInt].val
    else:
      Val(kind: vkVoid)

  of ekSlice:
    # 26 S2: `s[a .. b]` on a string variable with pure bounds copies only the slice (INVARIANT 1-4 above evalExpr).
    # Bounds logic is the same as the general path below.
    if strReadVar(e.slTarget) and vm.strReadSlot(fp, e.slTarget)[].kind == vkStr and
       strReadPureInt(e.slStart) and strReadPureInt(e.slEnd):
      let sRaw = vm.evalExpr(fp, curClosure, e.slStart).vInt
      let eRaw = vm.evalExpr(fp, curClosure, e.slEnd).vInt
      let p = vm.strReadSlot(fp, e.slTarget)       # borrowed AFTER the bounds (INVARIANT 1)
      let totalLen = p[].vStr.len
      let lo = max(0, if e.slStartBack: subSat(totalLen, sRaw) else: sRaw)
      var hi = if e.slEndBack: subSat(totalLen, eRaw) else: eRaw
      if e.slExcl:
        if hi == low(int): hi = -1
        else: dec hi
      hi = min(totalLen - 1, hi)
      if lo > hi or totalLen == 0: return Val(kind: vkStr, vStr: "")
      return Val(kind: vkStr, vStr: p[].vStr[lo .. hi])
    let t = vm.evalExpr(fp, curClosure, e.slTarget)
    let sRaw = vm.evalExpr(fp, curClosure, e.slStart).vInt
    let eRaw = vm.evalExpr(fp, curClosure, e.slEnd).vInt
    let totalLen = if t.kind == vkStr: t.vStr.len else: sqLen(t.vSeq)
    let lo = max(0, if e.slStartBack: subSat(totalLen, sRaw) else: sRaw)
    var hi = if e.slEndBack: subSat(totalLen, eRaw) else: eRaw
    if e.slExcl:
      if hi == low(int): hi = -1          # `a ..< low(int)` is empty (lo >= 0 > hi); `dec hi` would wrap
      else: dec hi
    hi = min(totalLen - 1, hi)
    if t.kind == vkStr:
      if lo > hi or totalLen == 0: Val(kind: vkStr, vStr: "")
      else: Val(kind: vkStr, vStr: t.vStr[lo .. hi])
    else:
      if lo > hi or totalLen == 0: newSeqVal(@[])
      else: sqSliceVal(t.vSeq, lo, hi)

  of ekDot:
    # CONTRACT(10->14): the checker binds an identifier it reads as a value (`bindIdent` sets `vaKind`); a type name (`Color.red`)
    # stays vaUnresolved. So a bound target never needs the string lookup in `vm.types` (24.3 D5).
    if e.dotTarget.kind == ekIdent and e.dotTarget.vaKind == vaUnresolved and e.dotTarget.identName in vm.types:
      let et = vm.types[e.dotTarget.identName]
      if et.kind == tkEnum:
        return Val(kind: vkEnum, vEnumOrd: et.enumMembers.find(e.dotField), vEnumType: et)
    # 26 S2: `s.len` of a string variable reads the slot in place (same result as the `len` branch below; INVARIANT 2, 3).
    if e.dotField == "len" and strReadVar(e.dotTarget):
      let p = vm.strReadSlot(fp, e.dotTarget)
      if p[].kind == vkStr: return Val(kind: vkInt, vInt: p[].vStr.len)
    let t = vm.evalExpr(fp, curClosure, e.dotTarget)
    if t.kind == vkVoid:
      rfail("nil dereference: cannot read '." & e.dotField & "' of nil", e.line, "NilAccessDefect")
    if e.dotField == "len" and t.kind in {vkSeq, vkStr, vkTable, vkTuple, vkJson}:
      let n = case t.kind
        of vkSeq: sqLen(t.vSeq)
        of vkStr: t.vStr.len
        of vkTable: t.vTab.data.len
        of vkTuple: t.vTup.fields.len
        of vkJson: t.vJson.len
        else: 0
      return Val(kind: vkInt, vInt: n)
    case t.kind
    of vkTuple:
      for f in t.vTup.fields:
        if f.name == e.dotField: return f.val
      Val(kind: vkVoid)
    of vkObject:
      let ot = t.vObj.typ
      if ot.discName.len > 0 and e.dotField != ot.discName:
        let activeTag = discTagOf(t.vObj.fields[ot.discName])
        for fd in ot.objFields:
          if fd.name == e.dotField and not isStaticFieldActive(ot, activeTag, fd):
            rfail("Cannot access inactive variant field '" & e.dotField &
                  "' when '" & ot.discName & "' is '" & activeTag & "'", e.line)
      if e.dotField == "name" and not t.vObj.fields.hasKey("name") and excParentChainHas(ot, "Exception"):
        return Val(kind: vkStr, vStr: ot.objName)
      t.vObj.fields[e.dotField]
    else:
      Val(kind: vkVoid)

  of ekNil:
    Val(kind: vkVoid)

  of ekBlock:
    let blkLen = e.blkBody.len
    for bi in 0 ..< blkLen:
      let bst = e.blkBody[bi]
      if bi == blkLen - 1 and bst.kind == skExpr:
        return vm.evalExpr(fp, curClosure, bst.exprStmt)
      if bi == blkLen - 1 and bst.kind in {skIf, skCase, skTry}:
        vm.lastTail = defaultVal(e.typ)                 # value when no branch yields one
        let tsig = vm.execStmt(fp, curClosure, bst)     # flagged tail exprs fill vm.lastTail
        if tsig.kind == sigBreak and tsig.label.len > 0 and tsig.label == e.blkLabel:
          return defaultVal(e.typ)
        if tsig.kind != sigNone:
          rfail("'return', 'break' and 'continue' cannot leave a block expression", e.line)
        return vm.lastTail
      let bsig = vm.execStmt(fp, curClosure, bst)
      if bsig.kind == sigBreak and bsig.label.len > 0 and bsig.label == e.blkLabel:
        return defaultVal(e.typ)      # `break <name>` inside a block expression yields the type's default value
      if bsig.kind != sigNone:
        rfail("'return', 'break' and 'continue' cannot leave a block expression", e.line)
    Val(kind: vkVoid)

  of ekLambda:
    Val(kind: vkProc, vProc: ProcRef(
      procId: e.lamProcId,
      localCount: e.lamLocalCount,
      resultSlot: e.lamResultSlot,
      params: e.typ.procParams,
      retType: e.typ.procRet,
      body: e.lamBody,
      savedFrames: (if e.lamUsesUp: captureActiveFrames(vm, curClosure) else: initTable[int, seq[Val]]())
    ))

  of ekCall:
    # A user proc call (`callUser`) and a call through a variable are never object constructors (24.3 D5).
    if not e.callUser and e.callTarget.kind == ekIdent and e.callTarget.vaKind == vaUnresolved and
       e.callTarget.identName in vm.types:
      let ot = vm.types[e.callTarget.identName]
      if ot.kind == tkObject:
        var provided = initFieldMap(e.callNamed.len + 1)
        for na in e.callNamed:
          provided[na.name] = cloneFor(na.val, vm.evalExpr(fp, curClosure, na.val))
        var activeTag = ""
        if ot.discName.len > 0:
          let dv = if ot.discName in provided: provided[ot.discName] else: defaultVal(ot.discType)
          provided[ot.discName] = dv
          activeTag = discTagOf(dv)
        var objTab = initFieldMap(ot.objFields.len)
        for fd in ot.objFields:
          if isStaticFieldActive(ot, activeTag, fd):
            objTab[fd.name] = if fd.name in provided: provided[fd.name] else: defaultVal(fd.typ)
          elif fd.name in provided:
            rfail("Cannot initialize inactive variant field '" & fd.name &
                  "' when '" & ot.discName & "' is '" & activeTag & "'", e.line)
        return Val(kind: vkObject, vObj: ObjRef(typ: ot, fields: objTab))

    if e.callTarget.kind == ekIndex and e.callTarget.idxTarget.kind == ekIdent and
       e.callTarget.idxTarget.identName in ["initHashSet", "initOrderedSet"]:
      return newSetVal(initOrderedTable[Val, Val]())      # initHashSet[T]() (typed in 10)

    if e.callTarget.kind == ekDot:
      let recv = e.callTarget.dotTarget
      let mname = e.callTarget.dotField
      let recvT = recv.typ
      var isFieldProc = false
      if not recvT.isNil:
        if recvT.kind == tkObject:
          for fd in recvT.objFields:
            if fd.name == mname and fd.typ.kind == tkProc: isFieldProc = true
        elif recvT.kind == tkTuple:
          for fd in recvT.tupFields:
            if fd.name == mname and fd.typ.kind == tkProc: isFieldProc = true
      if isFieldProc:
        let fnVal = vm.evalExpr(fp, curClosure, e.callTarget)
        return vm.callProc(fp, curClosure, fnVal.vProc, e.callArgs, e.line)
      # INVARIANT: the AST is immutable once checked, so the receiver-first list is built once per call site.
      if e.callUfcsArgs.len == 0:
        e.callUfcsArgs = @[recv] & e.callArgs
      if not e.callUser:
        let (isB, bv) = vm.evalBuiltin(fp, curClosure, mname, e.callUfcsArgs, e.line)
        if isB: return bv
      if mname in procRegistry:
        return vm.callProc(fp, curClosure, procRegistry[mname], e.callUfcsArgs, e.line)
      rfail("UFCS proc '" & mname & "' resolution failed", e.line)

    if e.callTarget.kind == ekIdent and not e.callUser:
      let (isB, bv) = vm.evalBuiltin(fp, curClosure, e.callTarget.identName, e.callArgs, e.line)
      if isB: return bv

    let fnVal = vm.evalExpr(fp, curClosure, e.callTarget)
    vm.callProc(fp, curClosure, fnVal.vProc, e.callArgs, e.line)

# UFCS entry point kept for statement-level callers (delegates to evalExpr so object proc fields win)
proc callUfcsOrExpr(vm: VM, fp: int, curClosure: ProcRef, e: Expr): Val {.inline.} =
  vm.evalExpr(fp, curClosure, e)

