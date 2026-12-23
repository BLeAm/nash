proc readPasswordCompat(prompt: string): string =
  var pw = ""
  discard readPasswordFromStdin(prompt, pw)
  pw

# Numeric core builtins and the `math` module (section 23, round M1): bindings of the C99 libm functions, as std/math itself
# does. NOTE(design): `std/math` is NOT imported (its many exported names would join the one compilation unit); `round` is the
# C function (half away from zero) and nothing here raises: the results follow IEEE 754 (D4). `-lm` is requested here so that the
# link does not depend on another module having imported std/math.
when not defined(windows): {.passL: "-lm".}
proc nmcSin(x: cdouble): cdouble {.importc: "sin", header: "<math.h>".}
proc nmcCos(x: cdouble): cdouble {.importc: "cos", header: "<math.h>".}
proc nmcTan(x: cdouble): cdouble {.importc: "tan", header: "<math.h>".}
proc nmcAsin(x: cdouble): cdouble {.importc: "asin", header: "<math.h>".}
proc nmcAcos(x: cdouble): cdouble {.importc: "acos", header: "<math.h>".}
proc nmcAtan(x: cdouble): cdouble {.importc: "atan", header: "<math.h>".}
proc nmcSinh(x: cdouble): cdouble {.importc: "sinh", header: "<math.h>".}
proc nmcCosh(x: cdouble): cdouble {.importc: "cosh", header: "<math.h>".}
proc nmcTanh(x: cdouble): cdouble {.importc: "tanh", header: "<math.h>".}
proc nmcAsinh(x: cdouble): cdouble {.importc: "asinh", header: "<math.h>".}
proc nmcAcosh(x: cdouble): cdouble {.importc: "acosh", header: "<math.h>".}
proc nmcAtanh(x: cdouble): cdouble {.importc: "atanh", header: "<math.h>".}
proc nmcExp(x: cdouble): cdouble {.importc: "exp", header: "<math.h>".}
proc nmcLog(x: cdouble): cdouble {.importc: "log", header: "<math.h>".}
proc nmcLog2(x: cdouble): cdouble {.importc: "log2", header: "<math.h>".}
proc nmcLog10(x: cdouble): cdouble {.importc: "log10", header: "<math.h>".}
proc nmcSqrt(x: cdouble): cdouble {.importc: "sqrt", header: "<math.h>".}
proc nmcCbrt(x: cdouble): cdouble {.importc: "cbrt", header: "<math.h>".}
proc nmcFloor(x: cdouble): cdouble {.importc: "floor", header: "<math.h>".}
proc nmcCeil(x: cdouble): cdouble {.importc: "ceil", header: "<math.h>".}
proc nmcRound(x: cdouble): cdouble {.importc: "round", header: "<math.h>".}
proc nmcTrunc(x: cdouble): cdouble {.importc: "trunc", header: "<math.h>".}
proc nmcFabs(x: cdouble): cdouble {.importc: "fabs", header: "<math.h>".}
proc nmcPow(x, y: cdouble): cdouble {.importc: "pow", header: "<math.h>".}
proc nmcAtan2(x, y: cdouble): cdouble {.importc: "atan2", header: "<math.h>".}
proc nmcHypot(x, y: cdouble): cdouble {.importc: "hypot", header: "<math.h>".}

proc nmApply1(name: string, x: float): float =
  case name
  of "sin": nmcSin(x)
  of "cos": nmcCos(x)
  of "tan": nmcTan(x)
  of "arcsin": nmcAsin(x)
  of "arccos": nmcAcos(x)
  of "arctan": nmcAtan(x)
  of "sinh": nmcSinh(x)
  of "cosh": nmcCosh(x)
  of "tanh": nmcTanh(x)
  of "arcsinh": nmcAsinh(x)
  of "arccosh": nmcAcosh(x)
  of "arctanh": nmcAtanh(x)
  of "exp": nmcExp(x)
  of "ln": nmcLog(x)
  of "log2": nmcLog2(x)
  of "log10": nmcLog10(x)
  of "sqrt": nmcSqrt(x)
  of "cbrt": nmcCbrt(x)
  of "floor": nmcFloor(x)
  of "ceil": nmcCeil(x)
  of "round": nmcRound(x)
  of "trunc": nmcTrunc(x)
  of "degToRad": x * (3.14159265358979323846 / 180.0)
  of "radToDeg": x * (180.0 / 3.14159265358979323846)
  else: x      # unreachable: the type checker lets only the names above through

# round(x * 10^places) / 10^places, as Nim's math.round(x, places). Unlike Nim, an overflowing scale returns x
# and a vanishing one returns a signed zero (Nim would give NaN).
proc nmRoundPlaces(x: float, places: int): float =
  if x - x != 0.0 or places == 0: return nmcRound(x)     # NaN / Inf pass through nmcRound unchanged
  let mult = nmcPow(10.0, float(places))
  if mult == 0.0: return x * 0.0
  let y = x * mult
  if y - y != 0.0: return x
  nmcRound(y) / mult

# NaN / Inf are spelled as `$` spells them: C printf may give "-nan" for a NaN with the sign bit set.
proc nmFormatFloat(x: float, mode, precision: int): string =
  if x != x: return "nan"
  if x - x != 0.0: return (if x > 0.0: "inf" else: "-inf")
  strutils.formatFloat(x, FloatFormatMode(mode), precision)

proc nmApply2(name: string, a, b: float): float =
  case name
  of "pow": nmcPow(a, b)
  of "arctan2": nmcAtan2(a, b)
  of "hypot": nmcHypot(a, b)
  of "log": nmcLog(a) / nmcLog(b)
  else: a      # unreachable

# ---- 26 S2 / S3a: borrowed reads of strings (roadmap 26, option A); used by 13 (builtins) and 14 (index, slice, len) ----
# INVARIANT 1: every other operand (index, bounds, needle) is evaluated BEFORE the borrow that is used. The fast paths only run when
#   those operands cannot run user code or assign a variable, so `s[f()]` keeps today's order via the general path (n674).
# INVARIANT 2: a borrowed pointer lives inside one evalExpr / evalBuiltin branch; nothing that can run user code, push a frame or
#   grow `vm.regs` / `vm.globals` / the owning seq or object happens while it is held.
# INVARIANT 3: a borrowed value is never stored or returned; the branches build a fresh `Val`.
# INVARIANT 4: anything else (captured variable, nested target, table, tuple, variant object, converter, call, non-string) goes
#   through `evalExpr`, which also reports every error of the operand.
proc strReadVar(e: Expr): bool {.inline.} =
  ## A plain local / global variable: reading it runs no user code and cannot fail.
  e.kind == ekIdent and e.vaKind in {vaLocal, vaGlobal}

proc strReadSlot(vm: VM, fp: int, e: Expr): ptr Val {.inline.} =
  ## Borrow the slot of a `strReadVar` expression without copying its `Val` (INVARIANT 2, 3).
  if e.vaKind == vaLocal: addr vm.regs[fp + e.vaSlot] else: addr vm.globals[e.vaSlot]

proc strReadPureInt(e: Expr): bool =
  ## An index / bound whose evaluation runs no user code and assigns nothing: int literal, variable, `len` of a string
  ## variable, built-in int arithmetic.
  case e.kind
  of ekInt: true
  of ekIdent: e.vaKind in {vaLocal, vaGlobal, vaOuterLocal}
  of ekDot:
    e.dotField == "len" and strReadVar(e.dotTarget) and not e.dotTarget.typ.isNil and e.dotTarget.typ.kind == tkStr
  of ekBinary:
    e.wrapBits == 0 and e.fastOp in {fboAddInt, fboSubInt, fboMulInt, fboDivInt, fboModInt} and
      strReadPureInt(e.binLeft) and strReadPureInt(e.binRight)
  else: false

# 27 R6c: the same borrow (INVARIANT 1-3) for object fields. `{.cursor.}` = no reference count change.
proc objOperand(vm: VM, fp: int, curClosure: ProcRef, e: Expr): ptr Val =
  ## The object Val named by `obj` or `xs[i]` (`obj`, `xs` plain variables, pure index). nil = not borrowable.
  if strReadVar(e):
    let p = vm.strReadSlot(fp, e)
    if p[].kind == vkObject: return p
  elif e.kind == ekIndex and strReadVar(e.idxTarget) and vm.strReadSlot(fp, e.idxTarget)[].kind == vkSeq and
       strReadPureInt(e.idxExpr):
    let k = vm.evalExpr(fp, curClosure, e.idxExpr).vInt
    let xs {.cursor.} = vm.strReadSlot(fp, e.idxTarget)[].vSeq
    let i = if e.idxFromBack: sqLen(xs) - k else: k
    if not xs.isPacked and i >= 0 and i < xs.data.len and xs.data[i].kind == vkObject: return addr xs.data[i]
  return nil

proc borrowField(vm: VM, fp: int, curClosure: ProcRef, e: Expr): ptr Val =
  ## The stored Val of the field named by the `ekDot` node `e`. nil = take the general path, which reports every error
  ## and handles case objects and the `name` of an exception.
  let o = vm.objOperand(fp, curClosure, e.dotTarget)
  if o.isNil or o[].vObj.typ.discName.len != 0: return nil
  let i = o[].vObj.fields.findField(e.dotField)
  if i < 0: return nil
  return addr o[].vObj.fields.items[i].val

proc strOperand(vm: VM, fp: int, curClosure: ProcRef, e: Expr): ptr Val =
  ## The string Val named by `s`, `obj.field` or `xs[i]` (`s`, `obj`, `xs` plain variables), read in place.
  ## nil = not borrowable: the caller takes its general path.
  if strReadVar(e):
    let p = vm.strReadSlot(fp, e)
    if p[].kind == vkStr: return p
  elif e.kind == ekDot:
    let p = vm.borrowField(fp, curClosure, e)
    if not p.isNil and p[].kind == vkStr: return p
  elif e.kind == ekIndex and strReadVar(e.idxTarget) and vm.strReadSlot(fp, e.idxTarget)[].kind == vkSeq and
       strReadPureInt(e.idxExpr):
    let k = vm.evalExpr(fp, curClosure, e.idxExpr).vInt
    let xs = vm.strReadSlot(fp, e.idxTarget)[].vSeq
    let i = if e.idxFromBack: sqLen(xs) - k else: k
    if not xs.isPacked and i >= 0 and i < xs.data.len and xs.data[i].kind == vkStr: return addr xs.data[i]
  return nil

proc strReadPair(vm: VM, fp: int, curClosure: ProcRef, args: seq[Expr]): tuple[hay: ptr Val, needle: Val] =
  ## Two-argument string builtins (`find`, `contains`, ...): borrowed receiver plus a string needle that is a literal or a
  ## variable. `hay == nil` = take the general path (regex, seq, call, ...).
  if args.len != 2 or not (args[1].kind == ekStr or strReadVar(args[1])): return
  if vm.strOperand(fp, curClosure, args[0]).isNil: return
  result.needle = vm.evalExpr(fp, curClosure, args[1])
  if result.needle.kind == vkStr:
    result.hay = vm.strOperand(fp, curClosure, args[0])     # borrowed AFTER the needle (INVARIANT 1)

# Evaluates a builtin's argument; the receiver (first argument) may not be nil.
proc evalArg(vm: VM, fp: int, curClosure: ProcRef, e: Expr, name: string, line: int, isReceiver: bool): Val =
  result = vm.evalExpr(fp, curClosure, e)
  if isReceiver and result.kind == vkVoid and name notin ["isNil", "toJson", "toJsonPretty", "toJsonNode"]:
    rfail("nil dereference: '" & name & "' was called on nil", line, "NilAccessDefect")

# The nil node is Val(vkVoid), like every other nil `ref`.
proc htmlVal(n: HtmlNode): Val {.inline.} =
  if n.isNil: Val(kind: vkVoid) else: Val(kind: vkHtml, vHtml: n)

# A `seq[HtmlNode]` value.
proc htmlSeqVal(nodes: seq[HtmlNode]): Val =
  var vals: seq[Val]
  for x in nodes: vals.add(Val(kind: vkHtml, vHtml: x))
  newSeqVal(vals)

# The nodes of a node value or of a `seq[HtmlNode]` value; a nil entry is skipped (like jQuery skips null).
proc htmlNodesOf(v: Val): seq[HtmlNode] =
  if v.kind == vkHtml: return @[v.vHtml]
  if v.kind == vkSeq:
    sqEach(v.vSeq, x):
      if x.kind == vkHtml: result.add(x.vHtml)

# `htmlToJson`: a node as JsonNode: {"type": "element", "tag", "attrs": {name: value}, "children": [...]}, {"type": "text" | "comment" | "doctype", "text"},
# {"type": "document", "children": [...]}. Recurses on tree depth like `htmlWrite`.
proc htmlJsonOf(n: HtmlNode): JsonNode =
  result = newJObject()
  result["type"] = newJString(htmlKindName(n))
  case n.kind
  of hkText, hkComment, hkDoctype:
    result["text"] = newJString(n.text)
  of hkElement, hkDocument:
    if n.kind == hkElement:
      result["tag"] = newJString(n.tag)
      let attrObj = newJObject()
      for a in n.attrs: attrObj[a.name] = newJString(a.value)
      result["attrs"] = attrObj
    let kidArr = newJArray()
    for k in n.kids: kidArr.add(htmlJsonOf(k))
    result["children"] = kidArr

var htmlFetchCount = 0

# `loadHtml("http://...")`: the page is fetched by `curl` into a temporary file, so curl's own messages (it is silent except for errors) never mix
# with the page and the body is binary safe.
# NOTE(design): Nash has no HTTP client. Only http and https are accepted, also for redirects (`--proto`), the URL comes after `--` so it can never be an
# option, and the size is capped at 50 MB.
proc htmlFetchUrl(url: string, timeout: int, line: int): string =
  if timeout < 1 or timeout > 3600:
    rfail("loadHtml: timeout must be between 1 and 3600 seconds, got " & $timeout, line, "ValueError")
  if findExe("curl").len == 0:
    rfail("loadHtml: curl was not found on PATH (it is needed to load a URL)", line, "IOError")
  inc htmlFetchCount
  let tmpPath = getTempDir() / ("nash_html_" & $getCurrentProcessId() & "_" & $htmlFetchCount & ".tmp")
  let cmd = "curl -sS -f -L --max-redirs 10 --max-filesize 52428800 --proto '=http,https' --proto-redir '=http,https' --max-time " & $timeout &
            " -A 'Mozilla/5.0 (compatible; nash)' -o " & quoteShell(tmpPath) & " -- " & quoteShell(url)
  let (curlOut, curlCode) = runShellBoth(cmd)
  if curlCode != 0:
    if fileExists(tmpPath): removeFile(tmpPath)
    rfail("loadHtml: curl failed (exit " & $curlCode & "): " & curlOut.strip(), line, "IOError")
  try:
    result = readFile(tmpPath)
  finally:
    if fileExists(tmpPath): removeFile(tmpPath)

# ---- unicode helpers (std/unicode is imported qualified: `from std/unicode import nil`) ----
# A Nash `Rune` is a string that holds exactly ONE code point (there is no char type).
proc runesAsVals(s: string): seq[Val] =
  for r in unicode.runes(s):
    result.add(Val(kind: vkStr, vStr: unicode.toUTF8(r)))

# True when `s` is not empty and every code point satisfies the predicate called `predName`.
proc uniAll(predName, s: string): bool =
  if s.len == 0: return false
  for r in unicode.runes(s):
    let ok = case predName
      of "isAlpha": unicode.isAlpha(r)
      of "isUpper": unicode.isUpper(r)
      of "isLower": unicode.isLower(r)
      of "isTitle": unicode.isTitle(r)
      of "isWhiteSpace": unicode.isWhiteSpace(r)
      else: unicode.isCombining(r)
    if not ok: return false
  true

# Unicode aware upper/lower case; a pure ASCII string takes the fast path.
proc uniCase(s: string, upper: bool): string =
  var ascii = true
  for c in s:
    if ord(c) >= 128:
      ascii = false
      break
  if ascii:
    return (if upper: s.toUpperAscii() else: s.toLowerAscii())
  for r in unicode.runes(s):
    result.add(unicode.toUTF8(if upper: unicode.toUpper(r) else: unicode.toLower(r)))

# Two's complement wrap of `n` to `bits` bits (sized numeric types, section 21). 64 bits keep the int unchanged.
proc wrapToBits(n, bits: int, unsigned: bool): int =
  if bits >= 64: return n
  let m = n and ((1 shl bits) - 1)
  if unsigned or m < (1 shl (bits - 1)): result = m
  else: result = m - (1 shl bits)

# Float -> integer slot for the conversion builtins (21.8, D6): truncate toward zero; NaN, an infinity and a value outside the 64-bit range
# are a RangeDefect (`uint64` accepts up to 2^64-1 and keeps the value as its two's complement bit pattern); the caller then wraps to the width.
proc floatToIntSlot(f: float, name: string, toU64: bool, line: int): int =
  if (f - f) != 0.0 or f < -9223372036854775808.0 or f >= 18446744073709551616.0 or (not toU64 and f >= 9223372036854775808.0):
    rfail("float " & $f & " is out of range for " & name, line, "RangeDefect")
  if toU64 and f >= 9223372036854775808.0: return cast[int](uint64(f))
  int(f)

# ---- binary helpers (section 21, round 2; the engine is 03e_binary.nim) ----
# A string as a `seq[byte]` value: a packed seq (one byte per element, 21.8 round C2).
# `sink`: the producers pass a temporary (the bytes just read), which is moved into the seq; a plain `string` parameter would copy it.
proc bytesToVal(s: sink string): Val = newBytesVal(s)

# The bytes of a string value or of a `seq[byte]` value, as a string.
proc valToBytes(v: Val): string =
  if v.kind == vkStr: return v.vStr
  result = sqBytes(v.vSeq, 0, sqLen(v.vSeq))

# A new FileStream value (section 21, round 3): a ref object of tFileStream (08); `id` names the open file in the 03e handle table.
proc fileStreamToVal(id: int, path, mode: string): Val =
  var fields = initFieldMap(4)
  fields["id"] = Val(kind: vkInt, vInt: id)
  fields["path"] = Val(kind: vkStr, vStr: path)
  fields["mode"] = Val(kind: vkStr, vStr: mode)
  fields["closed"] = Val(kind: vkBool, vBool: false)
  Val(kind: vkObject, vObj: ObjRef(typ: tFileStream, fields: fields))

proc isFileStreamVal(v: Val): bool =
  v.kind == vkObject and not v.vObj.isNil and v.vObj.typ.objName == "FileStream"

# `n` bytes from `offset` of a string or `seq[byte]` value; reading past the end is an IndexDefect. Only the window is copied, so a parse
# loop over a big buffer stays linear.
proc binWindow(v: Val, offset, n: int, name: string, line: int): string =
  let total = (if v.kind == vkStr: v.vStr.len else: sqLen(v.vSeq))
  if offset < 0 or offset > total - n:
    rfail("'" & name & "' needs " & $n & " byte(s) at offset " & $offset & ", but the buffer has " & $total & " byte(s)", line, "IndexDefect")
  if v.kind == vkStr:
    result = newString(n)
    for i in 0 ..< n: result[i] = v.vStr[offset + i]
  else:
    result = sqBytes(v.vSeq, offset, n)

# CONTRACT(09->13): `add(seq[T], seq[T])` appends the items, `add(seq[seq[T]], seq[T])` pushes one element; only the static types of the
# arguments (set by the checker) tell them apart.
proc addAppends(args: seq[Expr]): bool =
  args.len == 2 and not args[0].typ.isNil and not args[1].typ.isNil and args[0].typ.kind == tkSeq and args[1].typ.kind == tkSeq and
    not args[0].typ.seqElem.isNil and not sameType(args[0].typ.seqElem, args[1].typ)

# CONTRACT(evalBuiltin): no closure inside `evalBuiltin`. A closure that captures one of its parameters or locals makes Nim
# allocate the environment on the heap at EVERY builtin call; put it in a proc of its own, like this one (24, P5).
# `sort` without a compare proc. 27 R7: plain ints (no uint64 flag) are sorted as an int array; equal ints cannot be
# told apart, so the result is the same as the stable sort with `cmpVals`.
proc sortDefault(items: var seq[Val]) =
  for i in 0 ..< items.len:
    if items[i].kind != vkInt or items[i].vUns:
      items.sort(cmpVals)
      return
  var keys = newSeq[int](items.len)
  for i in 0 ..< items.len: keys[i] = items[i].vInt
  keys.sort()
  for i in 0 ..< items.len: items[i].vInt = keys[i]

proc sortByProc(vm: VM, items: var seq[Val], sortFn: ProcRef) =
  items.sort(proc (x, y: Val): int = vm.callProcVals(sortFn, @[x, y]).vInt)

proc evalBuiltin(vm: VM, fp: int, curClosure: ProcRef, name: string, args: seq[Expr], line: int): (bool, Val) =
  template av(i: int): Val = vm.evalArg(fp, curClosure, args[i], name, line, i == 0)
  try:
    case name
    of "readLine":
      if args.len == 1: stdout.write(av(0).vStr); stdout.flushFile()
      var lineStr = ""
      discard stdin.readLine(lineStr)
      return (true, Val(kind: vkStr, vStr: lineStr))
    of "readKey":
      if args.len == 1: stdout.write(av(0).vStr); stdout.flushFile()
      let ch = if stdin.isatty(): getch() else: stdin.readChar()
      return (true, Val(kind: vkStr, vStr: $ch))
    of "readPassword":
      let prompt = if args.len == 1: av(0).vStr else: ""
      return (true, Val(kind: vkStr, vStr: readPasswordCompat(prompt)))
    # ---- Shell-script helpers ----
    of "sleep":
      stdout.flushFile()
      sleep(av(0).vInt)
      return (true, Val(kind: vkVoid))
    # ---- Numeric core builtins and the `math` module (section 23) ----
    of "sin", "cos", "tan", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "arcsinh", "arccosh", "arctanh", "exp", "ln", "log2", "log10", "sqrt", "cbrt", "floor", "ceil", "trunc", "degToRad", "radToDeg":
      return (true, Val(kind: vkFloat, vFloat: nmApply1(name, av(0).vFloat)))
    of "round":
      let x = av(0).vFloat
      let places = (if args.len > 1: av(1).vInt else: 0)
      return (true, Val(kind: vkFloat, vFloat: nmRoundPlaces(x, places)))
    # ---- random (section 23; the engine is 03g_random.nim) ----
    of "randomize":
      if args.len == 0: rngSeedFromClock()
      else: rngSeed(cast[uint64](av(0).vInt))
      return (true, Val(kind: vkVoid))
    of "rand":
      let a = av(0)
      if args.len == 2:
        let hi = av(1).vInt
        if hi < a.vInt:
          rfail("rand: the upper bound is below the lower one (" & $a.vInt & ", " & $hi & ")", line, "RangeDefect")
        return (true, Val(kind: vkInt, vInt: rngRange(a.vInt, hi)))
      if a.kind == vkFloat:
        if not (a.vFloat >= 0.0) or a.vFloat - a.vFloat != 0.0:
          rfail("rand: max must be a finite number >= 0, got " & $a.vFloat, line, "RangeDefect")
        return (true, Val(kind: vkFloat, vFloat: a.vFloat * rngFloat()))
      if a.vInt < 0: rfail("rand: max must be >= 0, got " & $a.vInt, line, "RangeDefect")
      return (true, Val(kind: vkInt, vInt: rngRange(0, a.vInt)))
    of "gauss":
      let mu = (if args.len > 0: av(0).vFloat else: 0.0)
      let sigma = (if args.len > 1: av(1).vFloat else: 1.0)
      if not (sigma >= 0.0) or sigma - sigma != 0.0:
        rfail("gauss: sigma must be a finite number >= 0, got " & $sigma, line, "RangeDefect")
      # The value is drawn even when sigma is 0, so the sequence does not depend on the arguments.
      return (true, Val(kind: vkFloat, vFloat: mu + sigma * rngGauss()))
    of "sample":
      let src = av(0)
      let n = sqLen(src.vSeq)
      if n == 0: rfail("sample: empty seq", line, "IndexDefect")
      return (true, cloneValueSemantics(sqGet(src.vSeq, rngRange(0, n - 1))))
    of "shuffle":
      # INVARIANT: the draw order (i from the end, j in 0 .. i) is part of the seeded sequence.
      let src = av(0)
      var items = sqCopyElems(src.vSeq)
      for i in countdown(items.len - 1, 1):
        swap(items[i], items[rngRange(0, i)])
      sqAssign(src.vSeq, items)
      return (true, Val(kind: vkVoid))
    of "fmt:float":
      return (true, Val(kind: vkStr, vStr: nmFormatFloat(av(0).vFloat, av(1).vInt, av(2).vInt)))
    of "formatFloat":
      let x = av(0).vFloat
      let mode = (if args.len > 1: av(1).vEnumOrd else: 0)
      let precision = (if args.len > 2: av(2).vInt else: 16)
      if precision < -1 or precision > 32:
        rfail("formatFloat: precision must be in -1..32, got " & $precision, line, "RangeDefect")
      return (true, Val(kind: vkStr, vStr: nmFormatFloat(x, mode, precision)))
    of "pow", "arctan2", "hypot", "log":
      let a = av(0).vFloat
      let b = av(1).vFloat
      return (true, Val(kind: vkFloat, vFloat: nmApply2(name, a, b)))
    of "isNaN":
      let x = av(0).vFloat
      return (true, Val(kind: vkBool, vBool: x != x))
    of "isInf":
      let x = av(0).vFloat
      let inf = mathConstVal("Inf")[1]
      return (true, Val(kind: vkBool, vBool: x == inf or x == -inf))
    of "abs":
      let v = av(0)
      if v.kind == vkFloat: return (true, Val(kind: vkFloat, vFloat: nmcFabs(v.vFloat)))
      return (true, Val(kind: vkInt, vInt: (if v.vInt < 0: 0 - v.vInt else: v.vInt)))
    of "min", "max":
      if args.len == 1:
        let s = av(0).vSeq
        return (true, sqGet(s, stExtreme(s, stIsFloat(args[0]), name == "max", name, line)))
      let a = av(0)
      let b = av(1)
      if a.kind == vkFloat:
        let x = a.vFloat
        let y = b.vFloat
        if x != x or y != y: return (true, Val(kind: vkFloat, vFloat: mathConstVal("NaN")[1]))
        let takeA = (if name == "min": x <= y else: x >= y)
        return (true, Val(kind: vkFloat, vFloat: (if takeA: x else: y)))
      let takeFirst = (if name == "min": a.vInt <= b.vInt else: a.vInt >= b.vInt)
      return (true, (if takeFirst: a else: b))
    # ---- numeric seq builtins (section 23, round S1; the engine is 05b_stats.nim) ----
    of "sum":
      return (true, stSum(av(0).vSeq, stIsFloat(args[0])))
    of "prod":
      return (true, stProd(av(0).vSeq, stIsFloat(args[0])))
    of "cumsum":
      return (true, stCumsum(av(0).vSeq, stIsFloat(args[0])))
    of "argmin", "argmax":
      return (true, stIntVal(stExtreme(av(0).vSeq, stIsFloat(args[0]), name == "argmax", name, line)))
    of "mean":
      return (true, stFloatVal(stMean(av(0).vSeq, line)))
    of "median":
      return (true, stFloatVal(stMedian(av(0).vSeq, line)))
    of "variance", "varianceS":
      return (true, stFloatVal(stVariance(av(0).vSeq, name == "varianceS", name, line)))
    of "stddev", "stddevS":
      return (true, stFloatVal(nmcSqrt(stVariance(av(0).vSeq, name == "stddevS", name, line))))
    of "dot":
      let a = av(0)
      let b = av(1)
      return (true, stDot(a.vSeq, b.vSeq, stIsFloat(args[0]) or stIsFloat(args[1]), line))
    of "linspace":
      let a = av(0).vFloat
      let b = av(1).vFloat
      let n = av(2).vInt
      let endpoint = args.len < 4 or av(3).vBool
      return (true, stLinspace(a, b, n, endpoint, line))
    # ---- Integer math (section 23; the engine is 03f_math.nim, its MathIntError is caught at the end of evalBuiltin) ----
    of "floorDiv", "floorMod", "euclDiv", "euclMod", "gcd", "lcm":
      let a = av(0).vInt
      let b = av(1).vInt
      let n = case name
        of "floorDiv": miFloorDiv(a, b)
        of "floorMod": miFloorMod(a, b)
        of "euclDiv": miEuclDiv(a, b)
        of "euclMod": miEuclMod(a, b)
        of "gcd": miGcd(a, b)
        else: miLcm(a, b)
      return (true, Val(kind: vkInt, vInt: n))
    of "divmod":
      let a = av(0).vInt
      let b = av(1).vInt
      let (q, r) = miDivMod(a, b)
      return (true, Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: q)), ("", Val(kind: vkInt, vInt: r))])))
    of "isqrt":
      return (true, Val(kind: vkInt, vInt: miIsqrt(av(0).vInt)))
    of "sgn":
      let v = av(0)
      return (true, Val(kind: vkInt, vInt: (if v.kind == vkFloat: miSgnF(v.vFloat) else: miSgn(v.vInt))))
    of "clamp":
      let x = av(0)
      let lo = av(1)
      let hi = av(2)
      if x.kind == vkFloat: return (true, Val(kind: vkFloat, vFloat: miClampF(x.vFloat, lo.vFloat, hi.vFloat)))
      return (true, Val(kind: vkInt, vInt: miClamp(x.vInt, lo.vInt, hi.vInt)))
    # ---- Date & time (04b_times.nim) ----
    of "now", "utcNow", "epochTime", "utc", "local", "fixedZone", "initDateTime", "initDuration", "initTimeInterval", "fromUnix", "toUnix", "inZone", "toUtc", "toLocal", "isLeapYear", "getDaysInMonth", "getDaysInYear", "getDayOfWeek", "getDayOfYear", "isoWeek", "monthNumber", "toMonth", "isNegative", "inWeeks", "inDays", "inHours", "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds", "inNanoseconds", "format", "parse", "parseIso", "timeAdd", "timeSub", "timeMul", "timeNeg", "timeLt", "timeLe", "timeEq":
      var timeArgs: seq[Val]
      for i in 0 ..< args.len: timeArgs.add(av(i))
      return (true, evalTimeBuiltin(name, timeArgs, line))
    of "findExe":
      return (true, Val(kind: vkStr, vStr: findExe(av(0).vStr)))
    of "fileSize":
      try:
        return (true, Val(kind: vkInt, vInt: int(getFileSize(av(0).vStr))))
      except OSError as oe:
        rfail("fileSize: " & oe.msg, line, "OSError")
    of "fileMtime":
      try:
        return (true, Val(kind: vkInt, vInt: int(getLastModificationTime(av(0).vStr).toUnix)))
      except OSError as oe:
        rfail("fileMtime: " & oe.msg, line, "OSError")
    of "walkDirRec":
      let root = av(0).vStr
      if not dirExists(root): rfail("walkDirRec: no such directory '" & root & "'", line, "OSError")
      let filter = (if args.len == 2 and av(1).vBool: {pcFile, pcLinkToFile, pcDir}
                    else: {pcFile, pcLinkToFile})
      var found: seq[string]
      for entry in walkDirRec(root, yieldFilter = filter): found.add(entry)
      found.sort()
      return (true, newSeqVal(found.mapIt(Val(kind: vkStr, vStr: it))))
    of "parseArgs":
      var argv: seq[string]
      if args.len >= 1:
        sqEach(av(0).vSeq, x): argv.add(x.vStr)
      else:
        argv = vm.scriptArgs
      var valueOpts: seq[string]
      if args.len == 2:
        sqEach(av(1).vSeq, x): valueOpts.add(x.vStr)
      var optTab = initOrderedTable[Val, Val]()
      var flagVals: seq[Val]
      var restVals: seq[Val]
      var ai = 0
      var onlyRest = false
      while ai < argv.len:
        let a = argv[ai]
        if onlyRest or a == "-" or not a.startsWith("-"):
          restVals.add(Val(kind: vkStr, vStr: a))
        elif a == "--":
          onlyRest = true
        else:
          let isLong = a.startsWith("--")
          let body = a.strip(leading = true, trailing = false, chars = {'-'})
          let sepAt = body.find({'=', ':'})
          if sepAt >= 0:
            optTab[Val(kind: vkStr, vStr: body[0 ..< sepAt])] = Val(kind: vkStr, vStr: body[sepAt + 1 .. ^1])
          elif isLong:
            if body in valueOpts and ai + 1 < argv.len:
              inc ai
              optTab[Val(kind: vkStr, vStr: body)] = Val(kind: vkStr, vStr: argv[ai])
            else:
              flagVals.add(Val(kind: vkStr, vStr: body))
          else:
            for ci in 0 ..< body.len:
              let ch = $body[ci]
              if ch in valueOpts and ci == body.len - 1 and ai + 1 < argv.len:
                inc ai
                optTab[Val(kind: vkStr, vStr: ch)] = Val(kind: vkStr, vStr: argv[ai])
              else:
                flagVals.add(Val(kind: vkStr, vStr: ch))
        inc ai
      return (true, Val(kind: vkTuple, vTup: TupRef(fields: @[
        ("opts", Val(kind: vkTable, vTab: TabRef(data: optTab))),
        ("flags", newSeqVal(flagVals)),
        ("rest", newSeqVal(restVals))])))
    # ---- HTML DOM (HtmlNode, 03b) ----
    of "parseHtml":
      return (true, Val(kind: vkHtml, vHtml: parseHtmlDoc(av(0).vStr)))
    of "loadHtml":
      let loadSrc = av(0).vStr
      let loadTimeout = (if args.len == 2: av(1).vInt else: 30)
      if loadSrc.startsWith("http://") or loadSrc.startsWith("https://"):
        return (true, Val(kind: vkHtml, vHtml: parseHtmlDoc(htmlFetchUrl(loadSrc, loadTimeout, line))))
      return (true, Val(kind: vkHtml, vHtml: parseHtmlDoc(readFile(loadSrc))))
    of "tag", "nodeKind", "attr", "hasAttr", "attrs", "classes", "hasClass", "text", "innerHtml", "outerHtml",
       "children", "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText":
      let hv = av(0)
      if hv.kind != vkHtml: return (false, Val(kind: vkVoid))
      let hn = hv.vHtml
      case name
      of "tag": return (true, Val(kind: vkStr, vStr: hn.tag))
      of "nodeKind": return (true, Val(kind: vkStr, vStr: htmlKindName(hn)))
      of "attr":
        let ai = htmlAttrIdx(hn, av(1).vStr)
        if ai >= 0: return (true, Val(kind: vkStr, vStr: hn.attrs[ai].value))
        return (true, Val(kind: vkStr, vStr: (if args.len == 3: av(2).vStr else: "")))
      of "hasAttr": return (true, Val(kind: vkBool, vBool: htmlAttrIdx(hn, av(1).vStr) >= 0))
      of "attrs":
        var atab = initOrderedTable[Val, Val]()
        for a in hn.attrs:
          atab[Val(kind: vkStr, vStr: a.name)] = Val(kind: vkStr, vStr: a.value)
        return (true, Val(kind: vkTable, vTab: TabRef(data: atab)))
      of "classes":
        var cl: seq[Val]
        for c in htmlClasses(hn): cl.add(Val(kind: vkStr, vStr: c))
        return (true, newSeqVal(cl))
      of "hasClass": return (true, Val(kind: vkBool, vBool: htmlHasClass(hn, av(1).vStr)))
      of "text": return (true, Val(kind: vkStr, vStr: htmlTextOf(hn)))
      of "innerHtml": return (true, Val(kind: vkStr, vStr: htmlInner(hn)))
      of "outerHtml": return (true, Val(kind: vkStr, vStr: htmlOuter(hn)))
      of "children", "childNodes":
        var kidVals: seq[Val]
        for k in hn.kids:
          if name == "childNodes" or k.kind == hkElement: kidVals.add(Val(kind: vkHtml, vHtml: k))
        return (true, newSeqVal(kidVals))
      of "parent": return (true, htmlVal(hn.parent))
      of "nextSibling": return (true, htmlVal(htmlSibling(hn, 1)))
      of "prevSibling": return (true, htmlVal(htmlSibling(hn, -1)))
      of "isElement": return (true, Val(kind: vkBool, vBool: hn.kind == hkElement))
      of "isText": return (true, Val(kind: vkBool, vBool: hn.kind == hkText))
      else: return (false, Val(kind: vkVoid))
    # ---- CSS selectors on HtmlNode (03c) ----
    of "select", "selectFirst", "matches", "closest":
      let sv0 = av(0)
      let sIsList = sv0.kind == vkSeq and (name == "select" or name == "selectFirst")
      if sv0.kind != vkHtml and not sIsList: return (false, Val(kind: vkVoid))
      var sSel: CssSel
      try:
        sSel = cssCompile(av(1).vStr)
      except CssError as ce:
        rfail(ce.msg, line, "ValueError")
      if sIsList:
        let lHits = cssSelectMany(htmlNodesOf(sv0), sSel, name == "selectFirst")
        if name == "select": return (true, htmlSeqVal(lHits))
        return (true, (if lHits.len > 0: htmlVal(lHits[0]) else: Val(kind: vkVoid)))
      let sNode = sv0.vHtml
      case name
      of "select":
        var found: seq[Val]
        for x in cssSelectAll(sNode, sSel, false): found.add(Val(kind: vkHtml, vHtml: x))
        return (true, newSeqVal(found))
      of "selectFirst":
        let firstHit = cssSelectAll(sNode, sSel, true)
        return (true, (if firstHit.len > 0: htmlVal(firstHit[0]) else: Val(kind: vkVoid)))
      of "matches": return (true, Val(kind: vkBool, vBool: cssMatches(sNode, sSel)))
      else: return (true, htmlVal(cssClosest(sNode, sSel)))
    # ---- HTML node lists and traversal (round 3, section 18) ----
    of "texts", "attrValues", "filterSel", "notSel":
      let lv = av(0)
      if lv.kind != vkSeq: return (false, Val(kind: vkVoid))
      let lNodes = htmlNodesOf(lv)
      case name
      of "texts":
        var tvals: seq[Val]
        for x in lNodes: tvals.add(Val(kind: vkStr, vStr: htmlTextOf(x)))
        return (true, newSeqVal(tvals))
      of "attrValues":
        let wantAttr = av(1).vStr
        var avals: seq[Val]
        for x in lNodes:
          let ai = htmlAttrIdx(x, wantAttr)
          if ai >= 0: avals.add(Val(kind: vkStr, vStr: x.attrs[ai].value))
        return (true, newSeqVal(avals))
      else:
        var fSel: CssSel
        try:
          fSel = cssCompile(av(1).vStr)
        except CssError as ce:
          rfail(ce.msg, line, "ValueError")
        return (true, htmlSeqVal(cssFilterNodes(lNodes, fSel, name == "filterSel")))
    of "siblings", "parents", "nextAll", "prevAll", "descendants":
      let tv0 = av(0)
      if tv0.kind != vkHtml and tv0.kind != vkSeq: return (false, Val(kind: vkVoid))
      return (true, htmlSeqVal(travApply(name, htmlNodesOf(tv0))))
    of "rootNode":
      let rv = av(0)
      if rv.kind != vkHtml: return (false, Val(kind: vkVoid))
      return (true, htmlVal(travRoot(rv.vHtml)))
    of "indexInParent":
      let iv = av(0)
      if iv.kind != vkHtml: return (false, Val(kind: vkVoid))
      return (true, Val(kind: vkInt, vInt: travIndexInParent(iv.vHtml)))
    # ---- HTML mutation and building (round 4, section 18) ----
    of "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove":
      let mutRecv = av(0)
      if mutRecv.kind != vkHtml and mutRecv.kind != vkSeq: return (false, Val(kind: vkVoid))
      let mutA = (if args.len > 1: av(1).vStr else: "")
      let mutB = (if args.len > 2: av(2).vStr else: "")
      try:
        htmlMutate(name, htmlNodesOf(mutRecv), mutA, mutB)
      except HtmlError as he:
        rfail(he.msg, line, "ValueError")
      return (true, Val(kind: vkVoid))
    of "append", "prepend", "before", "after", "replaceWith":
      let insRecv = av(0)
      if insRecv.kind != vkHtml: return (false, Val(kind: vkVoid))
      let insWhat = av(1)
      if insWhat.kind == vkVoid: rfail(name & ": the node to insert is nil", line, "ValueError")
      try:
        let insNodes = htmlNodesOf(insWhat)
        case name
        of "append": htmlAppendNodes(insRecv.vHtml, insNodes, false, name)
        of "prepend": htmlAppendNodes(insRecv.vHtml, insNodes, true, name)
        of "before": htmlInsertNear(insRecv.vHtml, insNodes, false, name)
        of "after": htmlInsertNear(insRecv.vHtml, insNodes, true, name)
        else: htmlReplaceWith(insRecv.vHtml, insNodes)
      except HtmlError as he:
        rfail(he.msg, line, "ValueError")
      return (true, Val(kind: vkVoid))
    of "newElement", "newText", "parseHtmlFragment":
      let ctorArg = av(0).vStr
      var ctorRes: Val
      try:
        case name
        of "newElement": ctorRes = Val(kind: vkHtml, vHtml: htmlNewElement(ctorArg))
        of "newText": ctorRes = Val(kind: vkHtml, vHtml: newHtmlNode(hkText, "", ctorArg))
        else: ctorRes = htmlSeqVal(htmlParseFragment(ctorArg))
      except HtmlError as he:
        rfail(he.msg, line, "ValueError")
      return (true, ctorRes)
    of "cloneNode":
      let cloneRecv = av(0)
      if cloneRecv.kind != vkHtml: return (false, Val(kind: vkVoid))
      let cloneDeepFlag = (if args.len == 2: av(1).vBool else: true)
      return (true, Val(kind: vkHtml, vHtml: htmlClone(cloneRecv.vHtml, cloneDeepFlag)))
    of "prettyHtml":
      let prettyRecv = av(0)
      if prettyRecv.kind != vkHtml: return (false, Val(kind: vkVoid))
      let prettyStep = (if args.len == 2: av(1).vInt else: 2)
      if prettyStep < 0: rfail("prettyHtml: indent must not be negative, got " & $prettyStep, line, "ValueError")
      return (true, Val(kind: vkStr, vStr: htmlPretty(prettyRecv.vHtml, prettyStep)))
    of "fromHtmlTable":
      let tblRecv = av(0)
      if tblRecv.kind != vkHtml: return (false, Val(kind: vkVoid))
      let tblSpans = (if args.len == 2: av(1).vBool else: true)
      let tblNode = tblRecv.vHtml
      if tblNode.kind != hkElement or tblNode.tag != "table":
        rfail("fromHtmlTable: expected a <table> element, got " & htmlSummary(tblNode), line, "ValueError")
      var tblRows: seq[Val]
      try:
        for row in htmlTableRows(tblNode, tblSpans):
          var cellVals: seq[Val]
          for c in row: cellVals.add(Val(kind: vkStr, vStr: c))
          tblRows.add(newSeqVal(cellVals))
      except HtmlError as he:
        rfail(he.msg, line, "ValueError")
      return (true, newSeqVal(tblRows))
    of "htmlToJson":
      let jsonRecv = av(0)
      if jsonRecv.kind == vkHtml:
        return (true, Val(kind: vkJson, vJson: htmlJsonOf(jsonRecv.vHtml)))
      if jsonRecv.kind != vkSeq: return (false, Val(kind: vkVoid))
      let jsonList = newJArray()
      for x in htmlNodesOf(jsonRecv): jsonList.add(htmlJsonOf(x))
      return (true, Val(kind: vkJson, vJson: jsonList))
    # ---- Reference types ----
    of "isNil":
      return (true, Val(kind: vkBool, vBool: av(0).kind == vkVoid))
    of "newRef":
      let nv = cloneDeep(av(0))
      case nv.kind
      of vkSeq: nv.vSeq.shared = true
      of vkTable: nv.vTab.shared = true
      of vkTuple: nv.vTup.shared = true
      of vkObject: nv.vObj.shared = true
      else: discard
      return (true, nv)
    of "deref":
      let rv = av(0)
      if rv.kind == vkVoid: rfail("nil dereference", line, "NilAccessDefect")
      return (true, cloneDeep(rv))
    # ---- Regex ----
    of "re":
      let reFlags = if args.len == 2: av(1).vStr else: ""
      return (true, Val(kind: vkRegex, vRegex: rxGet(av(0).vStr, reFlags)))
    of "escapeRe":
      return (true, Val(kind: vkStr, vStr: rxEscape(av(0).vStr)))
    of "match", "findBounds", "findAll", "search":
      let rv = av(1)
      if rv.kind != vkRegex: return (false, Val(kind: vkVoid))
      let subject = av(0).vStr
      let rx = rv.vRegex
      let startAt = if args.len == 3: av(2).vInt else: 0
      case name
      of "match":
        return (true, Val(kind: vkBool, vBool: rxMatchAt(rx, subject, startAt).len > 0))
      of "findAll":
        var found: seq[Val]
        for c in rxFindAllCaps(rx, subject):
          found.add(Val(kind: vkStr, vStr: subject[c[0] ..< c[1]]))
        return (true, newSeqVal(found))
      of "findBounds":
        let c = rxSearch(rx, subject, startAt)
        let first = if c.len > 0: c[0] else: -1
        let last = if c.len > 0: c[1] - 1 else: -1
        return (true, Val(kind: vkTuple, vTup: TupRef(fields: @[
          ("first", Val(kind: vkInt, vInt: first)), ("last", Val(kind: vkInt, vInt: last))])))
      else:
        let c = rxSearch(rx, subject, startAt)
        let ok = c.len > 0
        var groups: seq[Val]
        var named = initOrderedTable[Val, Val]()
        if ok:
          for g in 1 .. rx.ngroups:
            groups.add(Val(kind: vkStr, vStr: rxGroupText(subject, c, g)))
          for nm in rx.names:
            named[Val(kind: vkStr, vStr: nm.name)] = Val(kind: vkStr, vStr: rxGroupText(subject, c, nm.idx))
        return (true, Val(kind: vkTuple, vTup: TupRef(fields: @[
          ("found", Val(kind: vkBool, vBool: ok)),
          ("text", Val(kind: vkStr, vStr: (if ok: subject[c[0] ..< c[1]] else: ""))),
          ("first", Val(kind: vkInt, vInt: (if ok: c[0] else: -1))),
          ("last", Val(kind: vkInt, vInt: (if ok: c[1] - 1 else: -1))),
          ("groups", newSeqVal(groups)),
          ("named", Val(kind: vkTable, vTab: TabRef(data: named)))])))
    # ---- Process API ----
    of "startProcess":
      var pargs: seq[string]
      if args.len >= 2:
        sqEach(av(1).vSeq, x): pargs.add(x.vStr)
      let cwd = if args.len >= 3: av(2).vStr else: ""
      let merge = if args.len == 4: av(3).vBool else: false
      return (true, Val(kind: vkProcess, vHandle: phStart(av(0).vStr, pargs, cwd, merge)))
    of "startShell":
      let (shExe, shArgs) = shArgv(av(0).vStr)
      return (true, Val(kind: vkProcess, vHandle: phStart(shExe, shArgs, "", false)))
    of "running", "wait", "exitCode", "pid", "readStdout", "readStderr", "readStdoutAll",
       "readStderrAll", "writeStdin", "closeStdin", "kill", "terminate", "close":
      let pv = av(0)
      if name == "close" and pv.kind == vkObject and not pv.vObj.isNil and pv.vObj.typ.objName == "FileStream":
        # the object is shared (isRef), so every alias sees `closed`; closing twice does nothing
        binStreamClose(pv.vObj.fields["id"].vInt)
        pv.vObj.fields["closed"] = Val(kind: vkBool, vBool: true)
        return (true, Val(kind: vkVoid))
      if pv.kind != vkProcess: return (false, Val(kind: vkVoid))
      let h = pv.vHandle
      if h.isNil: rfail("Process was never started", line)
      case name
      of "running":
        return (true, Val(kind: vkBool, vBool: phRunning(h)))
      of "wait":
        let timeoutMs = if args.len == 2: av(1).vInt else: -1
        return (true, Val(kind: vkInt, vInt: phWait(h, timeoutMs)))
      of "exitCode":
        discard phRunning(h)
        return (true, Val(kind: vkInt, vInt: h.exitCode))
      of "pid":
        return (true, Val(kind: vkInt, vInt: h.p.processID))
      of "readStdout":
        return (true, Val(kind: vkStr, vStr: phTakeOut(h)))
      of "readStderr":
        return (true, Val(kind: vkStr, vStr: phTakeErr(h)))
      of "readStdoutAll":
        return (true, Val(kind: vkStr, vStr: phReadAllOut(h)))
      of "readStderrAll":
        return (true, Val(kind: vkStr, vStr: phReadAllErr(h)))
      of "writeStdin":
        h.p.inputStream.write(av(1).vStr)
        h.p.inputStream.flush()
        return (true, Val(kind: vkVoid))
      of "closeStdin":
        h.p.inputStream.close()
        return (true, Val(kind: vkVoid))
      of "kill":
        h.p.kill()
        return (true, Val(kind: vkVoid))
      of "terminate":
        h.p.terminate()
        return (true, Val(kind: vkVoid))
      else:
        h.p.close()
        return (true, Val(kind: vkVoid))
    of "sh":
      return (true, Val(kind: vkInt, vInt: runShellExitCode(av(0).vStr)))
    of "shOut":
      return (true, Val(kind: vkStr, vStr: runShellOutput(av(0).vStr)))
    of "shExec":
      let (o, c) = runShellBoth(av(0).vStr)
      return (true, Val(kind: vkTuple, vTup: TupRef(fields: @[
        ("output", Val(kind: vkStr, vStr: o)), ("code", Val(kind: vkInt, vInt: c))])))
    of "quoteShell": return (true, Val(kind: vkStr, vStr: quoteShell(av(0).vStr)))
    of "expandTilde": return (true, Val(kind: vkStr, vStr: expandTilde(av(0).vStr)))
    of "absolutePath": return (true, Val(kind: vkStr, vStr: absolutePath(av(0).vStr)))
    of "parentDir": return (true, Val(kind: vkStr, vStr: parentDir(av(0).vStr)))
    of "extractFilename": return (true, Val(kind: vkStr, vStr: extractFilename(av(0).vStr)))
    of "joinPath": return (true, Val(kind: vkStr, vStr: av(0).vStr / av(1).vStr))
    of "splitFile":
      let (d, n, e) = splitFile(av(0).vStr)
      return (true, Val(kind: vkTuple, vTup: TupRef(fields: @[
        ("dir", Val(kind: vkStr, vStr: d)),
        ("name", Val(kind: vkStr, vStr: n)),
        ("ext", Val(kind: vkStr, vStr: e))])))
    of "readFile": return (true, Val(kind: vkStr, vStr: readFile(av(0).vStr)))
    of "writeFile": writeFile(av(0).vStr, av(1).vStr); return (true, Val(kind: vkVoid))
    of "appendFile":
      let f = open(av(0).vStr, fmAppend)
      try: f.write(av(1).vStr)
      finally: f.close()
      return (true, Val(kind: vkVoid))
    of "readLines":
      var ls: seq[Val]
      for ln in lines(av(0).vStr): ls.add(Val(kind: vkStr, vStr: ln))
      return (true, newSeqVal(ls))
    of "writeLines":
      let content = sqElems(av(1).vSeq).mapIt(it.vStr).join("\n") & "\n"
      writeFile(av(0).vStr, content)
      return (true, Val(kind: vkVoid))
    of "copyFile": copyFile(av(0).vStr, av(1).vStr); return (true, Val(kind: vkVoid))
    of "moveFile": moveFile(av(0).vStr, av(1).vStr); return (true, Val(kind: vkVoid))
    of "removeFile": removeFile(av(0).vStr); return (true, Val(kind: vkVoid))
    of "createDir": createDir(av(0).vStr); return (true, Val(kind: vkVoid))
    of "removeDir": removeDir(av(0).vStr); return (true, Val(kind: vkVoid))
    of "fileExists": return (true, Val(kind: vkBool, vBool: fileExists(av(0).vStr)))
    of "dirExists": return (true, Val(kind: vkBool, vBool: dirExists(av(0).vStr)))
    of "listFiles":
      let dir = if args.len == 1: av(0).vStr else: "."
      var fs: seq[Val]
      for kind, path in walkDir(dir):
        if kind in {pcFile, pcLinkToFile}: fs.add(Val(kind: vkStr, vStr: path))
      return (true, newSeqVal(fs))
    of "listDir":
      let dir = if args.len == 1: av(0).vStr else: "."
      var entries: seq[Val]
      for kind, path in walkDir(dir):
        let ks = case kind
          of pcFile: "file"
          of pcDir: "dir"
          else: "symlink"
        entries.add(Val(kind: vkTuple, vTup: TupRef(fields: @[
          ("kind", Val(kind: vkStr, vStr: ks)), ("path", Val(kind: vkStr, vStr: path))])))
      return (true, newSeqVal(entries))
    of "walkFiles":
      var fs: seq[Val]
      try:
        for p in globFiles(av(0).vStr): fs.add(Val(kind: vkStr, vStr: p))
      except GlobError as e:
        rfail("walkFiles: " & e.msg, line, "ValueError")
      return (true, newSeqVal(fs))
    of "globMatch":
      let wv = av(0); let pv = av(1)
      var ok = false
      try:
        let gp = if pv.kind == vkSeq: globCompilePattern(sqElems(pv.vSeq).mapIt(it.vStr)) else: globCompileCached(pv.vStr)
        ok = globMatchWord(gp, wv.vStr)
      except GlobError as e:
        rfail("globMatch: " & e.msg, line, "ValueError")
      return (true, Val(kind: vkBool, vBool: ok))
    of "globFilter":
      let ws = av(0); let pv = av(1)
      var kept: seq[Val]
      try:
        let gp = if pv.kind == vkSeq: globCompilePattern(sqElems(pv.vSeq).mapIt(it.vStr)) else: globCompileCached(pv.vStr)
        sqEach(ws.vSeq, x):
          if globMatchWord(gp, x.vStr): kept.add(cloneValueSemantics(x))
      except GlobError as e:
        rfail("globFilter: " & e.msg, line, "ValueError")
      return (true, newSeqVal(kept))
    of "getEnv":
      let def = if args.len == 2: av(1).vStr else: ""
      return (true, Val(kind: vkStr, vStr: getEnv(av(0).vStr, def)))
    of "putEnv": putEnv(av(0).vStr, av(1).vStr); return (true, Val(kind: vkVoid))
    of "getCurrentDir": return (true, Val(kind: vkStr, vStr: getCurrentDir()))
    of "getScriptPath":
      let follow = args.len == 0 or av(0).vBool
      return (true, Val(kind: vkStr, vStr: (if follow: nashScriptDirReal else: nashScriptDir)))
    of "getNashBinPath":
      let follow = args.len == 0 or av(0).vBool
      return (true, Val(kind: vkStr, vStr: (if follow: getAppDir() else: nashBinDirRaw)))
    of "getScrLibPath":
      let follow = args.len == 0 or av(0).vBool
      if args.len == 3:   # rewritten by the checker (10): (followSymlink, realDir, rawDir)
        return (true, Val(kind: vkStr, vStr: (if follow: av(1).vStr else: av(2).vStr)))
      # file-less code (REPL, -e, stdin): same as getScriptPath
      return (true, Val(kind: vkStr, vStr: (if follow: nashScriptDirReal else: nashScriptDir)))
    of "setCurrentDir": setCurrentDir(av(0).vStr); return (true, Val(kind: vkVoid))
    of "args":
      return (true, newSeqVal(vm.scriptArgs.mapIt(Val(kind: vkStr, vStr: it))))
    of "quit":
      quit(if args.len == 1: av(0).vInt else: 0)
    # JSON
    of "toJson":
      let v0 = av(0)
      let prettyFlag = args.len == 2 and av(1).vBool
      return (true, Val(kind: vkStr, vStr: valToJsonStr(v0, prettyFlag)))
    of "toJsonPretty":
      return (true, Val(kind: vkStr, vStr: valToJsonStr(av(0), true)))
    of "parseJson":
      return (true, Val(kind: vkJson, vJson: parseJsonFast(av(0).vStr, line)))
    of "toJsonNode":
      return (true, Val(kind: vkJson, vJson: valToJsonNode(av(0))))
    of "getStr":
      let def = if args.len == 2: av(1).vStr else: ""
      return (true, Val(kind: vkStr, vStr: av(0).vJson.getStr(def)))
    of "getInt":
      let def = if args.len == 2: av(1).vInt else: 0
      return (true, Val(kind: vkInt, vInt: av(0).vJson.getInt(def)))
    of "getFloat":
      let def = if args.len == 2: av(1).vFloat else: 0.0
      return (true, Val(kind: vkFloat, vFloat: av(0).vJson.getFloat(def)))
    of "getBool":
      let def = if args.len == 2: av(1).vBool else: false
      return (true, Val(kind: vkBool, vBool: av(0).vJson.getBool(def)))
    # Conversions
    of "len":
      if args.len == 1:
        let p = vm.strOperand(fp, curClosure, args[0])
        if not p.isNil: return (true, Val(kind: vkInt, vInt: p[].vStr.len))
      let v = av(0)
      let n = case v.kind
        of vkStr: v.vStr.len
        of vkSeq: sqLen(v.vSeq)
        of vkTable: v.vTab.data.len
        of vkTuple: v.vTup.fields.len
        of vkJson: v.vJson.len
        else: 0
      return (true, Val(kind: vkInt, vInt: n))
    of "ord":
      if args.len == 1:
        let p = vm.strOperand(fp, curClosure, args[0])
        # empty string and non-ASCII keep the general path (error message, rune decoding)
        if not p.isNil and p[].vStr.len > 0 and ord(p[].vStr[0]) < 0x80:
          return (true, Val(kind: vkInt, vInt: ord(p[].vStr[0])))
      let v = av(0)
      let n = case v.kind
        of vkEnum: v.vEnumType.enumOrdinal(v.vEnumOrd)
        of vkInt: v.vInt
        of vkBool: ord(v.vBool)
        of vkStr:
          if v.vStr.len == 0: rfail("'ord' called on empty string", line, "ValueError")
          if ord(v.vStr[0]) >= 0x80: int(unicode.runeAt(v.vStr, 0))     # a Rune: its code point
          else: ord(v.vStr[0])
        else: 0
      return (true, Val(kind: vkInt, vInt: n))
    # ---- unicode (std/unicode): a Rune is a string that holds exactly one code point ----
    of "toRunes", "runes":
      return (true, newSeqVal(runesAsVals(av(0).vStr)))
    of "runeLen":
      return (true, Val(kind: vkInt, vInt: unicode.runeLen(av(0).vStr)))
    of "runeAt":
      let ras = av(0).vStr
      let rai = av(1).vInt
      if rai < 0 or rai >= ras.len:
        rfail("'runeAt' index " & $rai & " is out of bounds for a string of " & $ras.len & " byte(s)", line, "IndexDefect")
      return (true, Val(kind: vkStr, vStr: unicode.toUTF8(unicode.runeAt(ras, rai))))
    of "runeAtPos":
      let rps = av(0).vStr
      let rpi = av(1).vInt
      let rpn = unicode.runeLen(rps)
      if rpi < 0 or rpi >= rpn:
        rfail("'runeAtPos' position " & $rpi & " is out of bounds for a string of " & $rpn & " rune(s)", line, "IndexDefect")
      return (true, Val(kind: vkStr, vStr: unicode.toUTF8(unicode.runeAtPos(rps, rpi))))
    of "runeSubStr":
      let rss = av(0).vStr
      let rsp = av(1).vInt
      let rsl = if args.len == 3: av(2).vInt else: high(int)
      return (true, Val(kind: vkStr, vStr: unicode.runeSubStr(rss, rsp, rsl)))
    of "Rune":
      let rcode = av(0).vInt
      if rcode < 0 or rcode > 0x10FFFF:
        rfail("'Rune' code point " & $rcode & " is out of range 0..0x10FFFF", line, "RangeDefect")
      return (true, Val(kind: vkStr, vStr: unicode.toUTF8(unicode.Rune(int32(rcode)))))
    of "isAlpha", "isUpper", "isLower", "isTitle", "isWhiteSpace", "isCombining":
      return (true, Val(kind: vkBool, vBool: uniAll(name, av(0).vStr)))
    of "validateUtf8":
      return (true, Val(kind: vkInt, vInt: unicode.validateUtf8(av(0).vStr)))
    of "chr":
      let code = av(0).vInt
      if code < 0 or code > 255: rfail("'chr' out of range 0..255", line, "RangeDefect")
      return (true, Val(kind: vkStr, vStr: $chr(code)))
    # ---- binary helpers (section 21, round 2; a BinError of 03e is turned into a Nash exception at the end of evalBuiltin) ----
    # FileStream and whole-file bytes (section 21, round 3; engine: 03e_binary.nim). A bad mode, a closed stream or a failed read /
    # write raises BinError (caught at the end of evalBuiltin); a failed open in writeBytes / appendBytes raises Nim's IOError.
    of "readBytes":
      let rpath = av(0).vStr
      let roff = (if args.len >= 2: av(1).vInt else: 0)
      let rcount = (if args.len == 3: av(2).vInt else: -1)
      return (true, bytesToVal(binReadFileSlice(rpath, roff, rcount)))
    of "writeBytes":
      let wpath = av(0).vStr
      writeFile(wpath, valToBytes(av(1)))
      return (true, Val(kind: vkVoid))
    of "appendBytes":
      let apath = av(0).vStr
      let adata = valToBytes(av(1))
      let af = open(apath, fmAppend)
      try: af.write(adata)
      finally: af.close()
      return (true, Val(kind: vkVoid))
    of "openStream":
      let opath = av(0).vStr
      let omode = (if args.len == 2: av(1).vStr else: "rb")
      return (true, fileStreamToVal(binStreamOpen(opath, omode), opath, omode))
    of "flush", "atEnd", "getPosition", "setPosition", "seek", "streamSize", "readStreamBytes", "readStreamStr",
       "readStreamLine", "readStreamAllBytes", "writeStreamBytes", "writeStreamStr":
      let fsv = av(0)
      if not isFileStreamVal(fsv): return (false, Val(kind: vkVoid))
      let fid = fsv.vObj.fields["id"].vInt
      case name
      of "flush":
        binStreamFlush(fid)
      of "atEnd":
        return (true, Val(kind: vkBool, vBool: binStreamAtEnd(fid)))
      of "getPosition":
        return (true, Val(kind: vkInt, vInt: binStreamPos(fid)))
      of "streamSize":
        return (true, Val(kind: vkInt, vInt: binStreamSize(fid)))
      of "setPosition", "seek":
        binStreamSetPos(name, fid, av(1).vInt)
      of "readStreamBytes":
        return (true, bytesToVal(binStreamRead(name, fid, av(1).vInt)))
      of "readStreamStr":
        return (true, Val(kind: vkStr, vStr: binStreamRead(name, fid, av(1).vInt)))
      of "readStreamLine":
        return (true, Val(kind: vkStr, vStr: binStreamReadLine(fid)))
      of "readStreamAllBytes":
        return (true, bytesToVal(binStreamReadAll(fid)))
      of "writeStreamBytes":
        binStreamWrite(name, fid, valToBytes(av(1)))
      else:
        binStreamWrite(name, fid, av(1).vStr)
      return (true, Val(kind: vkVoid))
    of "toBytes":
      return (true, bytesToVal(av(0).vStr))
    of "fromBytes":
      return (true, Val(kind: vkStr, vStr: valToBytes(av(0))))
    of "toHex":
      let hv = av(0)
      if hv.kind == vkInt:
        let hw = (if args.len == 2: av(1).vInt else: 0)
        if hw < 0 or hw > 64: rfail("'toHex' width must be 0..64, got " & $hw, line, "ValueError")
        return (true, Val(kind: vkStr, vStr: binIntToHex(hv.vInt, hw)))
      return (true, Val(kind: vkStr, vStr: binToHex(valToBytes(hv))))
    of "fromHex":
      return (true, bytesToVal(binFromHex(av(0).vStr)))
    of "base64Encode":
      return (true, Val(kind: vkStr, vStr: binBase64Encode(valToBytes(av(0)))))
    of "base64Decode":
      return (true, bytesToVal(binBase64Decode(av(0).vStr)))
    of "base64DecodeStr":
      return (true, Val(kind: vkStr, vStr: binBase64Decode(av(0).vStr)))
    of "bitnot": return (true, Val(kind: vkInt, vInt: not av(0).vInt))
    of "bswap16": return (true, Val(kind: vkInt, vInt: binBswap16(av(0).vInt)))
    of "bswap32": return (true, Val(kind: vkInt, vInt: binBswap32(av(0).vInt)))
    of "bswap64": return (true, Val(kind: vkInt, vInt: binBswap64(av(0).vInt)))
    of "rotl32": return (true, Val(kind: vkInt, vInt: binRotl32(av(0).vInt, av(1).vInt)))
    of "rotr32": return (true, Val(kind: vkInt, vInt: binRotr32(av(0).vInt, av(1).vInt)))
    of "packU16LE", "packU16BE", "packI16LE", "packI16BE", "packU32LE", "packU32BE", "packI32LE", "packI32BE", "packU64LE", "packU64BE", "packI64LE", "packI64BE":
      # name = pack<U|I><16|32|64><LE|BE>
      let pnb = (if name[5] == '1': 2 elif name[5] == '3': 4 else: 8)
      return (true, bytesToVal(binPackInt(name, av(0).vInt, pnb, name[7] == 'L', name[4] == 'I')))
    of "packF32LE", "packF32BE", "packF64LE", "packF64BE":
      let pf = av(0)
      let pfx = (if pf.kind == vkInt: float(pf.vInt) else: pf.vFloat)
      return (true, bytesToVal(binPackFloat(pfx, (if name[5] == '3': 4 else: 8), name[7] == 'L')))
    of "unpackU16LE", "unpackU16BE", "unpackI16LE", "unpackI16BE", "unpackU32LE", "unpackU32BE", "unpackI32LE", "unpackI32BE", "unpackU64LE", "unpackU64BE", "unpackI64LE", "unpackI64BE", "unpackF32LE", "unpackF32BE", "unpackF64LE", "unpackF64BE":
      # name = unpack<U|I|F><16|32|64><LE|BE>
      let ubuf = av(0)
      let uoff = (if args.len == 2: av(1).vInt else: 0)
      let unb = (if name[7] == '1': 2 elif name[7] == '3': 4 else: 8)
      let uchunk = binWindow(ubuf, uoff, unb, name, line)
      if name[6] == 'F': return (true, Val(kind: vkFloat, vFloat: binUnpackFloat(uchunk, name[9] == 'L')))
      return (true, Val(kind: vkInt, vInt: binUnpackInt(uchunk, name[9] == 'L', name[6] == 'I'), vUns: name[6] == 'U' and name[7] == '6'))
    of "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint":
      # section 21: an integer wraps to the width of the type (two's complement); a string is parsed and range-checked
      let v = av(0)
      let toU64 = name == "uint64" or name == "uint"
      var n = 0
      case v.kind
      of vkInt: n = v.vInt
      of vkFloat: n = floatToIntSlot(v.vFloat, name, toU64, line)     # above high(int) a uint64 keeps its two's complement bit pattern (rev 96)
      of vkBool: n = ord(v.vBool)
      of vkEnum: n = v.vEnumType.enumOrdinal(v.vEnumOrd)
      of vkStr:
        try:
          if toU64: n = cast[int](parseBiggestUInt(v.vStr.strip()))
          else: n = parseInt(v.vStr.strip())
        except ValueError: rfail("Cannot parse " & name & " from '" & v.vStr & "'", line, "ValueError")
      else: discard
      var bits = 64
      var uns = false
      case name
      of "byte", "uint8": bits = 8; uns = true
      of "int8": bits = 8
      of "int16": bits = 16
      of "uint16": bits = 16; uns = true
      of "int32": bits = 32
      of "uint32": bits = 32; uns = true
      else: discard
      if v.kind == vkStr and wrapToBits(n, bits, uns) != n:
        rfail("'" & v.vStr.strip() & "' is out of range for " & name, line, "RangeDefect")
      return (true, Val(kind: vkInt, vInt: wrapToBits(n, bits, uns), vUns: toU64))
    # ---- uint64 (rev 96): internal builtins; the checker (10) rewrites `a div b`, `a mod b` and `a / b` on uint64 to these, so they are not typed in 09 ----
    of "u64div", "u64mod":
      let ul = cast[uint64](av(0).vInt)
      let ur = cast[uint64](av(1).vInt)
      if ur == 0'u64: rfail((if name == "u64div": "Integer division by zero" else: "Modulo by zero"), line, "DivByZeroDefect")
      let uq = (if name == "u64div": ul div ur else: ul mod ur)
      return (true, Val(kind: vkInt, vInt: cast[int](uq), vUns: true))
    of "u64float":
      return (true, Val(kind: vkFloat, vFloat: float(cast[uint64](av(0).vInt))))
    of "float32", "float64":
      let v = av(0)
      var f = 0.0
      case v.kind
      of vkFloat: f = v.vFloat
      of vkInt: f = intValToFloat(v)
      of vkBool: f = (if v.vBool: 1.0 else: 0.0)
      of vkEnum: f = float(v.vEnumType.enumOrdinal(v.vEnumOrd))
      of vkStr:
        try: f = parseFloat(v.vStr.strip())
        except ValueError: rfail("Cannot parse " & name & " from '" & v.vStr & "'", line, "ValueError")
      else: discard
      if name == "float32": f = float(float32(f))      # round to single precision; the value stays a vkFloat
      return (true, Val(kind: vkFloat, vFloat: f))
    of "int", "parseInt":
      let v = av(0)
      case v.kind
      of vkInt: return (true, Val(kind: vkInt, vInt: v.vInt))      # a new Val: the result is a plain int, not a uint64 (rev 96)
      of vkFloat: return (true, Val(kind: vkInt, vInt: floatToIntSlot(v.vFloat, name, false, line)))
      of vkBool: return (true, Val(kind: vkInt, vInt: ord(v.vBool)))
      of vkEnum: return (true, Val(kind: vkInt, vInt: v.vEnumType.enumOrdinal(v.vEnumOrd)))
      of vkStr:
        try: return (true, Val(kind: vkInt, vInt: parseInt(v.vStr.strip())))
        except ValueError: rfail("Cannot parse int from '" & v.vStr & "'", line, "ValueError")
      else: return (true, Val(kind: vkInt, vInt: 0))
    of "float", "parseFloat":
      let v = av(0)
      case v.kind
      of vkFloat: return (true, v)
      of vkInt: return (true, Val(kind: vkFloat, vFloat: intValToFloat(v)))
      of vkStr:
        try: return (true, Val(kind: vkFloat, vFloat: parseFloat(v.vStr.strip())))
        except ValueError: rfail("Cannot parse float from '" & v.vStr & "'", line, "ValueError")
      else: return (true, Val(kind: vkFloat, vFloat: 0.0))
    of "bool", "parseBool":
      let v = av(0)
      case v.kind
      of vkBool: return (true, v)
      of vkInt: return (true, Val(kind: vkBool, vBool: v.vInt != 0))
      of vkStr:
        try: return (true, Val(kind: vkBool, vBool: parseBool(v.vStr.strip())))
        except ValueError: rfail("Cannot parse bool from '" & v.vStr & "'", line, "ValueError")
      else: return (true, Val(kind: vkBool, vBool: false))
    # strutils
    of "strip": return (true, Val(kind: vkStr, vStr: av(0).vStr.strip()))
    of "toLowerAscii": return (true, Val(kind: vkStr, vStr: av(0).vStr.toLowerAscii()))
    of "toUpperAscii": return (true, Val(kind: vkStr, vStr: av(0).vStr.toUpperAscii()))
    of "toLower": return (true, Val(kind: vkStr, vStr: uniCase(av(0).vStr, false)))
    of "toUpper": return (true, Val(kind: vkStr, vStr: uniCase(av(0).vStr, true)))
    of "isEmptyOrWhitespace": return (true, Val(kind: vkBool, vBool: av(0).vStr.isEmptyOrWhitespace()))
    of "splitLines":
      let s = av(0).vStr
      let parts = if s.len == 0: newSeq[string]() else: s.splitLines()
      return (true, newSeqVal(parts.mapIt(Val(kind: vkStr, vStr: it))))
    of "splitWhitespace":
      return (true, newSeqVal(av(0).vStr.splitWhitespace().mapIt(Val(kind: vkStr, vStr: it))))
    of "split":
      let s = av(0).vStr
      var parts: seq[string]
      if args.len == 2:
        let sepV = av(1)
        if sepV.kind == vkRegex: parts = rxSplit(sepV.vRegex, s)
        elif sepV.vStr.len == 0: parts = s.splitWhitespace()
        else: parts = s.split(sepV.vStr)
      else:
        parts = s.splitWhitespace()
      return (true, newSeqVal(parts.mapIt(Val(kind: vkStr, vStr: it))))
    of "join":
      let sep = if args.len == 2: av(1).vStr else: ""
      return (true, Val(kind: vkStr, vStr: sqElems(av(0).vSeq).mapIt(it.vStr).join(sep)))
    of "replace":
      let patV = av(1)
      if patV.kind == vkRegex:
        return (true, Val(kind: vkStr, vStr: rxReplace(patV.vRegex, av(0).vStr, av(2).vStr)))
      return (true, Val(kind: vkStr, vStr: av(0).vStr.replace(patV.vStr, av(2).vStr)))
    of "startsWith":
      let (hay, needle) = vm.strReadPair(fp, curClosure, args)
      if not hay.isNil: return (true, Val(kind: vkBool, vBool: hay[].vStr.startsWith(needle.vStr)))
      let a = av(0).vStr; let b = av(1)
      if b.kind == vkRegex: return (true, Val(kind: vkBool, vBool: rxMatchAt(b.vRegex, a, 0).len > 0))
      return (true, Val(kind: vkBool, vBool: a.startsWith(b.vStr)))
    of "endsWith":
      let (hay, needle) = vm.strReadPair(fp, curClosure, args)
      if not hay.isNil: return (true, Val(kind: vkBool, vBool: hay[].vStr.endsWith(needle.vStr)))
      let a = av(0).vStr; let b = av(1)
      if b.kind == vkRegex: return (true, Val(kind: vkBool, vBool: rxEndsWith(b.vRegex, a)))
      return (true, Val(kind: vkBool, vBool: a.endsWith(b.vStr)))
    of "repeat": return (true, Val(kind: vkStr, vStr: av(0).vStr.repeat(max(0, av(1).vInt))))
    of "find":
      let (hay, needle) = vm.strReadPair(fp, curClosure, args)
      if not hay.isNil: return (true, Val(kind: vkInt, vInt: hay[].vStr.find(needle.vStr)))
      let a = av(0); let b = av(1)
      if a.kind == vkStr and b.kind == vkRegex:
        let startAt = if args.len == 3: av(2).vInt else: 0
        let fcaps = rxSearch(b.vRegex, a.vStr, startAt)
        return (true, Val(kind: vkInt, vInt: (if fcaps.len > 0: fcaps[0] else: -1)))
      if a.kind == vkStr: return (true, Val(kind: vkInt, vInt: a.vStr.find(b.vStr)))
      var i = 0
      sqEach(a.vSeq, x):
        if x == b: return (true, Val(kind: vkInt, vInt: i))
        inc i
      return (true, Val(kind: vkInt, vInt: -1))
    of "contains":
      let (hay, needle) = vm.strReadPair(fp, curClosure, args)
      if not hay.isNil: return (true, Val(kind: vkBool, vBool: needle.vStr in hay[].vStr))
      let a = av(0); let b = av(1)
      if a.kind == vkStr and b.kind == vkRegex:
        return (true, Val(kind: vkBool, vBool: rxSearch(b.vRegex, a.vStr, 0).len > 0))
      if a.kind == vkStr: return (true, Val(kind: vkBool, vBool: b.vStr in a.vStr))
      if a.kind == vkTable: return (true, Val(kind: vkBool, vBool: a.vTab.data.hasKey(b)))
      return (true, Val(kind: vkBool, vBool: sqHas(a.vSeq, b)))
    of "count":
      let (hay, needle) = vm.strReadPair(fp, curClosure, args)
      if not hay.isNil: return (true, Val(kind: vkInt, vInt: hay[].vStr.count(needle.vStr)))
      let a = av(0); let b = av(1)
      if a.kind == vkStr and b.kind == vkRegex:
        return (true, Val(kind: vkInt, vInt: rxFindAllCaps(b.vRegex, a.vStr).len))
      if a.kind == vkStr: return (true, Val(kind: vkInt, vInt: a.vStr.count(b.vStr)))
      var c = 0
      sqEach(a.vSeq, x):
        if x == b: inc c
      return (true, Val(kind: vkInt, vInt: c))
    # seq & sequtils
    of "add":
      if not args[0].typ.isNil and args[0].typ.kind == tkStr:
        let piece = av(1).vStr          # first: the argument may assign the target
        vm.appendStrLVal(fp, curClosure, args[0], piece, line)
        return (true, Val(kind: vkVoid))
      let s = av(0); let item = cloneFor(args[1], av(1))
      if s.kind == vkJson: s.vJson.add(item.vJson)
      elif s.kind == vkTable: s.vTab.data[item] = Val(kind: vkBool, vBool: true)
      elif s.kind == vkSeq and item.kind == vkSeq and addAppends(args):
        sqAppend(s.vSeq, item.vSeq)         # copies first when both are the same seq: `xs.add(xs)`
      else: sqAdd(s.vSeq, item)
      return (true, Val(kind: vkVoid))
    of "pop":
      let s = av(0)
      if s.kind == vkTable:
        if s.vTab.data.len == 0: rfail("'pop' on empty set", line, "IndexDefect")
        var lastKey: Val
        for k in s.vTab.data.keys: lastKey = k
        s.vTab.data.del(lastKey)
        return (true, lastKey)
      if sqLen(s.vSeq) == 0: rfail("'pop' on empty seq", line, "IndexDefect")
      return (true, sqPop(s.vSeq))
    of "delete":
      let s = av(0); let idx = av(1).vInt
      if idx < 0 or idx >= sqLen(s.vSeq): rfail("'delete' index out of bounds", line, "IndexDefect")
      sqDelete(s.vSeq, idx)
      return (true, Val(kind: vkVoid))
    of "insert":
      let s = av(0); let item = cloneFor(args[1], av(1))
      let idx = if args.len > 2: av(2).vInt else: 0
      if s.kind == vkStr:
        # a string is a value: build the new text and store it back into the variable
        if idx < 0 or idx > s.vStr.len: rfail("'insert' index out of bounds", line, "IndexDefect")
        vm.assignLVal(fp, curClosure, args[0], "=",
                      Val(kind: vkStr, vStr: s.vStr[0 ..< idx] & item.vStr & s.vStr[idx .. ^1]), line)
        return (true, Val(kind: vkVoid))
      if idx < 0 or idx > sqLen(s.vSeq): rfail("'insert' index out of bounds", line, "IndexDefect")
      sqInsert(s.vSeq, item, idx)
      return (true, Val(kind: vkVoid))
    of "deduplicate":
      return (true, newSeqVal(cloneElems(sqCopyElems(av(0).vSeq).deduplicate())))
    of "reversed":
      let rvSrc = av(0)
      if rvSrc.kind == vkStr: return (true, Val(kind: vkStr, vStr: unicode.reversed(rvSrc.vStr)))
      var cp = sqCopyElems(rvSrc.vSeq)
      for i in 0 ..< cp.len div 2: swap(cp[i], cp[cp.len - 1 - i])
      return (true, newSeqVal(cloneElems(cp)))
    of "sort", "sorted":
      # INVARIANT: the container is only changed AFTER the sort finished, so a compare proc that raises leaves it untouched.
      # NOTE(design): Nim's `sort` is a stable merge sort; a set is sorted by rebuilding its insertion order.
      let sortSrc = av(0)
      var sortItems = elemsOf(sortSrc)
      if args.len == 2:
        vm.sortByProc(sortItems, av(1).vProc)
      else:
        sortItems.sortDefault()
      if name == "sorted":
        return (true, newSeqVal(cloneElems(sortItems)))
      if sortSrc.kind == vkTable:
        sortSrc.vTab.data.clear()
        for x in sortItems: sortSrc.vTab.data[x] = Val(kind: vkBool, vBool: true)
      else:
        sqAssign(sortSrc.vSeq, sortItems)
      return (true, Val(kind: vkVoid))
    of "concat":
      return (true, sqConcatVal(av(0).vSeq, av(1).vSeq))
    of "zip":
      let a = sqCopyElems(av(0).vSeq); let b = sqCopyElems(av(1).vSeq)
      let n = min(a.len, b.len)
      var res = newSeqOfCap[Val](n)
      for i in 0 ..< n:
        res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("a", cloneValueSemantics(a[i])), ("b", cloneValueSemantics(b[i]))])))
      return (true, newSeqVal(res))
    of "map":
      let msrc = av(0); let fn = av(1).vProc
      if msrc.kind == vkTable:
        var mtab = initOrderedTable[Val, Val]()
        for x in elemsOf(msrc): mtab[vm.callProcVals(fn, @[x])] = Val(kind: vkBool, vBool: true)
        return (true, newSetVal(mtab))
      var res = newSeqOfCap[Val](sqLen(msrc.vSeq))
      sqEach(msrc.vSeq, x): res.add(vm.callProcVals(fn, @[x]))
      return (true, newSeqVal(res))
    of "filter":
      let fsrc = av(0); let fn = av(1).vProc
      if fsrc.kind == vkTable:
        var ftab = initOrderedTable[Val, Val]()
        for x in elemsOf(fsrc):
          if vm.callProcVals(fn, @[x]).vBool: ftab[x] = Val(kind: vkBool, vBool: true)
        return (true, newSetVal(ftab))
      var res: seq[Val]
      sqEach(fsrc.vSeq, x):
        if vm.callProcVals(fn, @[x]).vBool: res.add(cloneValueSemantics(x))
      return (true, newSeqVal(res))
    of "any":
      let xs = elemsOf(av(0)); let fn = av(1).vProc
      for x in xs:
        if vm.callProcVals(fn, @[x]).vBool: return (true, Val(kind: vkBool, vBool: true))
      return (true, Val(kind: vkBool, vBool: false))
    of "all":
      let xs = elemsOf(av(0)); let fn = av(1).vProc
      for x in xs:
        if not vm.callProcVals(fn, @[x]).vBool: return (true, Val(kind: vkBool, vBool: false))
      return (true, Val(kind: vkBool, vBool: true))
    of "foldl":
      let xs = elemsOf(av(0)); var acc = av(1); let fn = av(2).vProc
      for x in xs: acc = vm.callProcVals(fn, @[acc, x])
      return (true, acc)
    # Table & JsonNode
    of "hasKey":
      let t = av(0); let k = av(1)
      if t.kind == vkJson: return (true, Val(kind: vkBool, vBool: t.vJson.kind == JObject and t.vJson.hasKey(k.vStr)))
      return (true, Val(kind: vkBool, vBool: t.vTab.data.hasKey(k)))
    of "getOrDefault":
      let t = av(0); let k = av(1); let def = av(2)
      return (true, cloneValueSemantics(if t.vTab.data.hasKey(k): t.vTab.data[k] else: def))
    of "del":
      let t = av(0); let k = av(1)
      if t.kind == vkJson: t.vJson.delete(k.vStr)
      else: t.vTab.data.del(k)
      return (true, Val(kind: vkVoid))
    of "clear":
      av(0).vTab.data.clear()
      return (true, Val(kind: vkVoid))
    # ---- sets: a Table whose values are always true (TabRef.isSet) ----
    of "toHashSet", "toOrderedSet":
      var setTab = initOrderedTable[Val, Val]()
      sqEach(av(0).vSeq, x): setTab[cloneValueSemantics(x)] = Val(kind: vkBool, vBool: true)
      return (true, newSetVal(setTab))
    of "incl":
      let sv = av(0)
      let ev = av(1)
      sv.vTab.data[cloneValueSemantics(ev)] = Val(kind: vkBool, vBool: true)
      return (true, Val(kind: vkVoid))
    of "excl":
      let sv = av(0)
      let ev = av(1)
      sv.vTab.data.del(ev)
      return (true, Val(kind: vkVoid))
    of "containsOrIncl":
      let sv = av(0)
      let ev = av(1)
      let had = sv.vTab.data.hasKey(ev)
      if not had: sv.vTab.data[cloneValueSemantics(ev)] = Val(kind: vkBool, vBool: true)
      return (true, Val(kind: vkBool, vBool: had))
    of "missingOrExcl":
      let sv = av(0)
      let ev = av(1)
      let had = sv.vTab.data.hasKey(ev)
      if had: sv.vTab.data.del(ev)
      return (true, Val(kind: vkBool, vBool: not had))
    of "card":
      return (true, Val(kind: vkInt, vInt: av(0).vTab.data.len))
    of "toSeq":
      var tsRes: seq[Val]
      for x in elemsOf(av(0)): tsRes.add(cloneValueSemantics(x))
      return (true, newSeqVal(tsRes))
    of "union", "intersection", "difference", "symmetricDifference", "disjoint", "isSubset", "isStrictSubset":
      let sa = av(0).vTab
      let sb = av(1).vTab
      var outTab = initOrderedTable[Val, Val]()
      let yes = Val(kind: vkBool, vBool: true)
      case name
      of "union":
        for k in sa.data.keys: outTab[k] = yes
        for k in sb.data.keys: outTab[k] = yes
        return (true, newSetVal(outTab))
      of "intersection":
        for k in sa.data.keys:
          if sb.data.hasKey(k): outTab[k] = yes
        return (true, newSetVal(outTab))
      of "difference":
        for k in sa.data.keys:
          if not sb.data.hasKey(k): outTab[k] = yes
        return (true, newSetVal(outTab))
      of "symmetricDifference":
        for k in sa.data.keys:
          if not sb.data.hasKey(k): outTab[k] = yes
        for k in sb.data.keys:
          if not sa.data.hasKey(k): outTab[k] = yes
        return (true, newSetVal(outTab))
      of "disjoint":
        for k in sa.data.keys:
          if sb.data.hasKey(k): return (true, Val(kind: vkBool, vBool: false))
        return (true, Val(kind: vkBool, vBool: true))
      else:
        # isSubset / isStrictSubset: every element of `a` is in `b`
        for k in sa.data.keys:
          if not sb.data.hasKey(k): return (true, Val(kind: vkBool, vBool: false))
        if name == "isStrictSubset": return (true, Val(kind: vkBool, vBool: sa.data.len < sb.data.len))
        return (true, Val(kind: vkBool, vBool: true))
    of "newException":
      return (true, vm.makeExcVal(args[0].identName, av(1).vStr))
    of "getCurrentExceptionMsg":
      if vm.excStack.len == 0: return (true, Val(kind: vkStr, vStr: ""))
      return (true, vm.excStack[^1].vObj.fields.getOrDefault("msg", Val(kind: vkStr, vStr: "")))
    of "getCurrentException":
      if vm.excStack.len == 0: return (true, Val(kind: vkVoid))
      return (true, vm.excStack[^1])
    of "countup", "countdown":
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
      return (true, newSeqVal(res))
    of "items":
      let t = av(0)
      if t.kind == vkStr:
        var cs: seq[Val]
        for ch in t.vStr: cs.add(Val(kind: vkStr, vStr: $ch))
        return (true, newSeqVal(cs))
      if t.kind == vkTable:
        var setElems: seq[Val]
        for k in t.vTab.data.keys: setElems.add(k)
        return (true, newSeqVal(setElems))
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
        var i = 0
        sqEach(t.vSeq, x):
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: i)), ("", x)])))
          inc i
      return (true, newSeqVal(res))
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
        var i = 0
        sqEach(t.vSeq, x):
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: start + i)), ("", x)])))
          inc i
      return (true, newSeqVal(res))
    of "keys":
      let t = av(0)
      var ks: seq[Val]
      if t.kind == vkJson:
        for k, _ in t.vJson.pairs: ks.add(Val(kind: vkStr, vStr: k))
      else:
        for k in t.vTab.data.keys: ks.add(k)
      return (true, newSeqVal(ks))
    of "values":
      var vs: seq[Val]
      for v in av(0).vTab.data.values: vs.add(cloneValueSemantics(v))
      return (true, newSeqVal(vs))
    else:
      return (false, Val(kind: vkVoid))
  except IOError as ioe:
    rfail(ioe.msg, line, "IOError")
  except OSError as ose:
    rfail(ose.msg, line, "OSError")
  except BinError as be:
    rfail(be.msg, line, be.excName)
  except MathIntError as me:
    rfail(me.msg, line, me.excName)

