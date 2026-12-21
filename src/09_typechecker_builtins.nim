# True for `seq[HtmlNode]`: the HTML builtins of round 3 accept a node list (jQuery-style chaining, section 18).
proc isHtmlList(t: NType): bool =
  (not t.isNil) and t.kind == tkSeq and (not t.seqElem.isNil) and t.seqElem.kind == tkHtml

# NOTE(design): the receiver of an HTML mutator (setText, append, remove, ...) must be a `var` variable, or an element / field of one. A call result
# or a property-style accessor (`n.parent`, `n.children[0]`) is NOT a variable: `isMutableLVal` would accept `n.parent` because an HtmlNode is a ref,
# so the dot and index cases are walked here instead.
proc htmlRecvMutable(tc: TypeChecker, e: Expr): bool =
  case e.kind
  of ekIdent: tc.isMutableLVal(e)
  of ekIndex:
    let idxT = tc.checkExpr(e.idxTarget)
    if idxT.isRef and idxT.kind != tkHtml: true
    else: htmlRecvMutable(tc, e.idxTarget)
  of ekDot:
    let dt = tc.checkExpr(e.dotTarget)
    if dt.kind == tkHtml: false
    elif dt.isRef: true
    else: htmlRecvMutable(tc, e.dotTarget)
  else: false

# CONTRACT(09->05): true when `cmpVals` (05) defines the default order of `t`: int, float, string, bool, enum, tuples of those.
proc sortableType(t: NType): bool =
  if t.isNil: return false
  case t.kind
  of tkInt, tkFloat, tkStr, tkBool, tkEnum: result = true
  of tkTuple:
    result = true
    for f in t.tupFields:
      if not sortableType(f.typ): return false
  else: result = false

# CONTRACT(09->10): defined in 10; rewrites an int / float literal, or a literal seq, in place to a sized type (section 21).
proc litToSized(tc: TypeChecker, e: Expr, t: NType): bool

proc bytesSeqType(): NType = NType(kind: tkSeq, seqElem: tUInt8)

# True for a `seq[byte]`, or for a literal seq whose items fit a byte (`@[72, 105]`), which is rewritten in place to a `seq[byte]`.
proc isBytesArg(tc: TypeChecker, e: Expr, t: NType): bool =
  if t.kind == tkSeq and not t.seqElem.isNil and sameType(t.seqElem, tUInt8): return true
  tc.litToSized(e, bytesSeqType())

# CONTRACT(09->10): defined in 10 (included after this file); forward-declared for the numeric builtins (section 23).
proc intLitToFloat(e: Expr): bool

# One float argument of a numeric builtin: a float, or an int LITERAL that is converted in place (`sqrt(16)`, `pow(2, 3)`).
# A non-literal int and a float32 are TypeErrors (D5).
proc mathFloatArg(tc: TypeChecker, name: string, args: seq[Expr], i, line: int) =
  var t = tc.checkExpr(args[i])
  if t.kind == tkInt and intLitToFloat(args[i]): t = tFloat
  if not sameType(t, tFloat):
    cfail("TypeError", "'" & name & "' argument " & $(i + 1) & " must be float, got " & $t, line, tc.curFile)

# One plain `int` argument of an integer math function (a sized integer needs int(x)).
proc mathIntArg(tc: TypeChecker, name: string, args: seq[Expr], i, line: int) =
  let t = tc.checkExpr(args[i])
  if not sameType(t, tInt):
    cfail("TypeError", "'" & name & "' argument " & $(i + 1) & " must be int, got " & $t, line, tc.curFile)

# The element type (int or float) of a seq argument of the numeric seq builtins (section 23, round S1).
proc statsSeqArg(tc: TypeChecker, name: string, args: seq[Expr], i, line: int): NType =
  let t = tc.checkExpr(args[i])
  if t.kind == tkSeq and not t.seqElem.isNil:
    if sameType(t.seqElem, tInt): return tInt
    if sameType(t.seqElem, tFloat): return tFloat
  cfail("TypeError", "'" & name & "' requires seq[int] or seq[float], got " & $t, line, tc.curFile)

proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int, viaModule = false): (bool, NType) =
  template reqCount(lo, hi: int) =
    if args.len < lo or args.len > hi:
      cfail("TypeError", "'" & name & "' expects " & $lo & (if lo != hi: ".." & $hi else: "") &
            " argument(s), got " & $args.len, line, tc.curFile)
  template argT(idx: int): NType = tc.checkExpr(args[idx])

  if name in tmOpNames:      # the operators on date/time values are lowered to these in 10
    reqCount(1, 2)
    let ta = argT(0)
    let tb = (if args.len > 1: argT(1) else: nil)
    let topRes = tmOpResult(name, ta, tb)
    if topRes.isNil: cfail("TypeError", "no '" & name & "' for these operand types", line, tc.curFile)
    return (true, topRes)

  # INVARIANT(20.2 item 4): the import gate of the native stdlib builtins; `viaModule` = the call was written qualified
  # (`html.f(x)`, `times.now`), which is valid whatever the import filters say. A hidden name is simply "not a builtin" here.
  if not viaModule and not tc.nativeVisible(name): return (false, nil)

  if name == "fmt:float":      # `{x:.3f}`, built by 07 (not a documented builtin)
    let t0 = argT(0)
    if not sameType(t0, tFloat):
      cfail("TypeError", "the format spec .Nf / .Ne / .Ng needs a float, got " & $t0, line, tc.curFile)
    discard argT(1)
    discard argT(2)
    return (true, tStr)

  case name
  # Input & Terminal
  of "readLine", "readKey", "readPassword":
    reqCount(0, 1)
    if args.len == 1 and not sameType(argT(0), tStr):
      cfail("TypeError", "'" & name & "' prompt must be string", line, tc.curFile)
    return (true, tStr)
  # Shell & OS
  of "sh":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'sh' requires string", line, tc.curFile)
    return (true, tInt)
  of "shOut", "quoteShell", "expandTilde", "absolutePath", "parentDir", "extractFilename":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, tStr)
  of "shExec":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'shExec' requires string", line, tc.curFile)
    return (true, NType(kind: tkTuple, tupFields: @[("output", tStr), ("code", tInt)]))
  # Shell-script helpers
  of "sleep":
    reqCount(1, 1)
    if not sameType(argT(0), tInt): cfail("TypeError", "'sleep' requires milliseconds (int)", line, tc.curFile)
    return (true, tVoid)
  of "findExe":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'findExe' requires string", line, tc.curFile)
    return (true, tStr)
  of "fileSize", "fileMtime":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires a path (string)", line, tc.curFile)
    return (true, tInt)
  of "walkDirRec":
    reqCount(1, 2)
    if not sameType(argT(0), tStr) or (args.len == 2 and not sameType(argT(1), tBool)):
      cfail("TypeError", "'walkDirRec' requires (dir: string, yieldDirs: bool = false)", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tStr))
  of "parseArgs":
    reqCount(0, 2)
    let strSeq = NType(kind: tkSeq, seqElem: tStr)
    if (args.len >= 1 and not sameType(argT(0), strSeq)) or (args.len == 2 and not sameType(argT(1), strSeq)):
      cfail("TypeError", "'parseArgs' requires (argv: seq[string] = args(), valueOpts: seq[string] = @[])", line, tc.curFile)
    return (true, NType(kind: tkTuple, tupFields: @[
      ("opts", NType(kind: tkTable, tabKey: tStr, tabVal: tStr)),
      ("flags", strSeq), ("rest", strSeq)]))
  # HTML DOM (HtmlNode, see 03b / ARCHITECTURE.md section 18)
  of "parseHtml", "loadHtml":
    reqCount(1, (if name == "loadHtml": 2 else: 1))
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires a string", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tInt):
      cfail("TypeError", "'loadHtml' requires (path: string, timeout: int = 30)", line, tc.curFile)
    return (true, tHtml)
  of "tag", "nodeKind", "attr", "hasAttr", "attrs", "classes", "hasClass", "text", "innerHtml", "outerHtml",
     "children", "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    case name
    of "attr":
      reqCount(2, 3)
      if not sameType(argT(1), tStr) or (args.len == 3 and not sameType(argT(2), tStr)):
        cfail("TypeError", "'attr' requires (node: HtmlNode, name: string, fallback: string = \"\")", line, tc.curFile)
      return (true, tStr)
    of "hasAttr", "hasClass":
      reqCount(2, 2)
      if not sameType(argT(1), tStr): cfail("TypeError", "'" & name & "' requires a string", line, tc.curFile)
      return (true, tBool)
    of "attrs":
      reqCount(1, 1)
      return (true, NType(kind: tkTable, tabKey: tStr, tabVal: tStr))
    of "classes":
      reqCount(1, 1)
      return (true, NType(kind: tkSeq, seqElem: tStr))
    of "children", "childNodes":
      reqCount(1, 1)
      return (true, NType(kind: tkSeq, seqElem: tHtml))
    of "parent", "nextSibling", "prevSibling":
      reqCount(1, 1)
      return (true, tHtml)
    of "isElement", "isText":
      reqCount(1, 1)
      return (true, tBool)
    else:
      reqCount(1, 1)
      return (true, tStr)
  of "select", "selectFirst", "matches", "closest":
    if args.len == 0: return (false, nil)
    let selT0 = argT(0)
    if selT0.kind != tkHtml and not (isHtmlList(selT0) and name in ["select", "selectFirst"]): return (false, nil)
    reqCount(2, 2)
    if not sameType(argT(1), tStr):
      cfail("TypeError", "'" & name & "' requires (node: HtmlNode, css: string)", line, tc.curFile)
    if name == "select": return (true, NType(kind: tkSeq, seqElem: tHtml))
    if name == "matches": return (true, tBool)
    return (true, tHtml)
  # HTML node lists and traversal (round 3, section 18)
  of "texts", "attrValues", "filterSel", "notSel":
    if args.len == 0 or not isHtmlList(argT(0)): return (false, nil)
    reqCount((if name == "texts": 1 else: 2), (if name == "texts": 1 else: 2))
    if name != "texts" and not sameType(argT(1), tStr):
      cfail("TypeError", "'" & name & "' requires (nodes: seq[HtmlNode], " & (if name == "attrValues": "name" else: "css") & ": string)", line, tc.curFile)
    if name == "texts" or name == "attrValues": return (true, NType(kind: tkSeq, seqElem: tStr))
    return (true, NType(kind: tkSeq, seqElem: tHtml))
  of "siblings", "parents", "nextAll", "prevAll", "descendants":
    if args.len == 0: return (false, nil)
    let travT0 = argT(0)
    if travT0.kind != tkHtml and not isHtmlList(travT0): return (false, nil)
    reqCount(1, 1)
    return (true, NType(kind: tkSeq, seqElem: tHtml))
  of "rootNode":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(1, 1)
    return (true, tHtml)
  of "indexInParent":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(1, 1)
    return (true, tInt)
  # HTML mutation and building (round 4, section 18). A mutator needs a `var` receiver: `let doc = ...; doc.setText("x")` is a TypeError.
  of "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove":
    if args.len == 0: return (false, nil)
    let mutT0 = argT(0)
    if mutT0.kind != tkHtml and not isHtmlList(mutT0): return (false, nil)
    case name
    of "remove": reqCount(1, 1)
    of "setAttr": reqCount(3, 3)
    else: reqCount(2, 2)
    for mi in 1 ..< args.len:
      if not sameType(argT(mi), tStr):
        cfail("TypeError", "'" & name & "' requires string arguments after the node", line, tc.curFile)
    if not tc.htmlRecvMutable(args[0]):
      cfail("TypeError", "Cannot call '" & name & "' on an immutable " & (if mutT0.kind == tkHtml: "HtmlNode" else: "node list") &
            "; declare with 'var'", line, tc.curFile)
    return (true, tVoid)
  of "append", "prepend", "before", "after", "replaceWith":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(2, 2)
    let insT1 = argT(1)
    if insT1.kind != tkHtml and not isHtmlList(insT1):
      cfail("TypeError", "'" & name & "' requires (node: HtmlNode, what: HtmlNode or seq[HtmlNode])", line, tc.curFile)
    if not tc.htmlRecvMutable(args[0]):
      cfail("TypeError", "Cannot call '" & name & "' on an immutable HtmlNode; declare with 'var'", line, tc.curFile)
    return (true, tVoid)
  of "newElement", "newText", "parseHtmlFragment":
    reqCount(1, 1)
    if not sameType(argT(0), tStr):
      cfail("TypeError", "'" & name & "' requires a string", line, tc.curFile)
    if name == "parseHtmlFragment": return (true, NType(kind: tkSeq, seqElem: tHtml))
    return (true, tHtml)
  of "cloneNode":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(1, 2)
    if args.len == 2 and not sameType(argT(1), tBool):
      cfail("TypeError", "'cloneNode' requires (node: HtmlNode, deep: bool = true)", line, tc.curFile)
    return (true, tHtml)
  of "prettyHtml":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(1, 2)
    if args.len == 2 and not sameType(argT(1), tInt):
      cfail("TypeError", "'prettyHtml' requires (node: HtmlNode, indent: int = 2)", line, tc.curFile)
    return (true, tStr)
  # HTML tables and JSON export (round 5, section 18)
  of "fromHtmlTable":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(1, 2)
    if args.len == 2 and not sameType(argT(1), tBool):
      cfail("TypeError", "'fromHtmlTable' requires (table: HtmlNode, expandSpans: bool = true)", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: NType(kind: tkSeq, seqElem: tStr)))
  of "htmlToJson":
    if args.len == 0: return (false, nil)
    let jsonT0 = argT(0)
    if jsonT0.kind != tkHtml and not isHtmlList(jsonT0): return (false, nil)
    reqCount(1, 1)
    return (true, tJson)
  # Reference types
  of "isNil":
    reqCount(1, 1)
    let nt = argT(0)
    if not (nt.isRef or nt.kind == tkNil):
      cfail("TypeError", "'isNil' requires a 'ref' value", line, tc.curFile)
    return (true, tBool)
  of "newRef":
    reqCount(1, 1)
    let nt = argT(0)
    if nt.kind notin {tkSeq, tkTable, tkTuple, tkObject}:
      cfail("TypeError", "'newRef' requires a seq, Table, tuple or object value", line, tc.curFile)
    return (true, refType(nt))
  of "deref":
    reqCount(1, 1)
    let nt = argT(0)
    if not nt.isRef:
      cfail("TypeError", "'deref' requires a 'ref' value", line, tc.curFile)
    return (true, unrefType(nt))
  # Regex
  of "re":
    reqCount(1, 2)
    if not sameType(argT(0), tStr) or (args.len == 2 and not sameType(argT(1), tStr)):
      cfail("TypeError", "'re' requires (pattern: string, flags: string = \"\")", line, tc.curFile)
    return (true, tRegex)
  of "escapeRe":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'escapeRe' requires string", line, tc.curFile)
    return (true, tStr)
  of "match", "findBounds", "findAll", "search":
    if args.len < 2 or argT(1).kind != tkRegex: return (false, nil)
    if name == "findAll":
      reqCount(2, 2)
    else:
      reqCount(2, 3)
    if not sameType(argT(0), tStr) or (args.len == 3 and not sameType(argT(2), tInt)):
      cfail("TypeError", "'" & name & "' requires (string, Regex" & (if name == "findAll": ")" else: ", start: int = 0)"), line, tc.curFile)
    case name
    of "match": return (true, tBool)
    of "findAll": return (true, NType(kind: tkSeq, seqElem: tStr))
    of "findBounds":
      return (true, NType(kind: tkTuple, tupFields: @[("first", tInt), ("last", tInt)]))
    else:
      return (true, NType(kind: tkTuple, tupFields: @[("found", tBool), ("text", tStr),
        ("first", tInt), ("last", tInt), ("groups", NType(kind: tkSeq, seqElem: tStr)),
        ("named", NType(kind: tkTable, tabKey: tStr, tabVal: tStr))]))
  # FileStream and whole-file bytes (section 21, round 3; engine: 03e_binary.nim, runtime: 13). Every one is impure (in `impureBuiltins`).
  of "readBytes":
    reqCount(1, 3)
    if not sameType(argT(0), tStr): cfail("TypeError", "'readBytes' path must be string", line, tc.curFile)
    for i in 1 ..< args.len:
      if argT(i).kind != tkInt: cfail("TypeError", "'readBytes' offset and count must be int, got " & $argT(i), line, tc.curFile)
    return (true, bytesSeqType())
  of "writeBytes", "appendBytes":
    reqCount(2, 2)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' path must be string", line, tc.curFile)
    let t1 = argT(1)
    if not tc.isBytesArg(args[1], t1): cfail("TypeError", "'" & name & "' requires seq[byte], got " & $t1, line, tc.curFile)
    return (true, tVoid)
  of "openStream":
    reqCount(1, 2)
    if not sameType(argT(0), tStr): cfail("TypeError", "'openStream' path must be string", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tStr): cfail("TypeError", "'openStream' mode must be string", line, tc.curFile)
    return (true, tFileStream)
  of "flush", "atEnd", "getPosition", "setPosition", "seek", "streamSize", "readStreamBytes", "readStreamStr",
     "readStreamLine", "readStreamAllBytes", "writeStreamBytes", "writeStreamStr":
    # like the Process branch: another first argument leaves the name to user procs
    if args.len == 0 or not isFileStreamType(argT(0)): return (false, nil)
    case name
    of "flush":
      reqCount(1, 1)
      return (true, tVoid)
    of "atEnd":
      reqCount(1, 1)
      return (true, tBool)
    of "getPosition", "streamSize":
      reqCount(1, 1)
      return (true, tInt)
    of "readStreamLine":
      reqCount(1, 1)
      return (true, tStr)
    of "readStreamAllBytes":
      reqCount(1, 1)
      return (true, bytesSeqType())
    of "setPosition", "seek", "readStreamBytes", "readStreamStr":
      reqCount(2, 2)
      if argT(1).kind != tkInt: cfail("TypeError", "'" & name & "' requires int as the second argument, got " & $argT(1), line, tc.curFile)
      if name == "readStreamBytes": return (true, bytesSeqType())
      if name == "readStreamStr": return (true, tStr)
      return (true, tVoid)
    of "writeStreamBytes":
      reqCount(2, 2)
      let w1 = argT(1)
      if not tc.isBytesArg(args[1], w1): cfail("TypeError", "'writeStreamBytes' requires seq[byte], got " & $w1, line, tc.curFile)
      return (true, tVoid)
    else:
      reqCount(2, 2)
      if not sameType(argT(1), tStr): cfail("TypeError", "'writeStreamStr' requires string, got " & $argT(1), line, tc.curFile)
      return (true, tVoid)
  # Process API
  of "startProcess":
    reqCount(1, 4)
    if not sameType(argT(0), tStr): cfail("TypeError", "'startProcess' command must be string", line, tc.curFile)
    if args.len >= 2 and not sameType(argT(1), NType(kind: tkSeq, seqElem: tStr)):
      cfail("TypeError", "'startProcess' arguments must be seq[string]", line, tc.curFile)
    if args.len >= 3 and not sameType(argT(2), tStr):
      cfail("TypeError", "'startProcess' working directory must be string", line, tc.curFile)
    if args.len == 4 and not sameType(argT(3), tBool):
      cfail("TypeError", "'startProcess' mergeStderr must be bool", line, tc.curFile)
    return (true, tProcess)
  of "startShell":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'startShell' requires string", line, tc.curFile)
    return (true, tProcess)
  of "running", "wait", "exitCode", "pid", "readStdout", "readStderr", "readStdoutAll",
     "readStderrAll", "writeStdin", "closeStdin", "kill", "terminate", "close":
    if name == "close" and args.len >= 1 and isFileStreamType(argT(0)):
      reqCount(1, 1)
      return (true, tVoid)
    if args.len == 0 or argT(0).kind != tkProcess: return (false, nil)
    case name
    of "running":
      reqCount(1, 1)
      return (true, tBool)
    of "wait":
      reqCount(1, 2)
      if args.len == 2 and not sameType(argT(1), tInt):
        cfail("TypeError", "'wait' timeout must be int (milliseconds)", line, tc.curFile)
      return (true, tInt)
    of "exitCode", "pid":
      reqCount(1, 1)
      return (true, tInt)
    of "readStdout", "readStderr", "readStdoutAll", "readStderrAll":
      reqCount(1, 1)
      return (true, tStr)
    of "writeStdin":
      reqCount(2, 2)
      if not sameType(argT(1), tStr): cfail("TypeError", "'writeStdin' requires string", line, tc.curFile)
      return (true, tVoid)
    else:
      reqCount(1, 1)
      return (true, tVoid)
  of "joinPath":
    reqCount(2, 2)
    if not sameType(argT(0), tStr) or not sameType(argT(1), tStr):
      cfail("TypeError", "'joinPath' requires (string, string)", line, tc.curFile)
    return (true, tStr)
  of "splitFile":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'splitFile' requires string", line, tc.curFile)
    return (true, NType(kind: tkTuple, tupFields: @[("dir", tStr), ("name", tStr), ("ext", tStr)]))
  # File & Directory I/O
  of "readFile":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'readFile' requires string", line, tc.curFile)
    return (true, tStr)
  of "readLines", "walkFiles":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tStr))
  of "globMatch", "globFilter":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    let patOk = sameType(t1, tStr) or (t1.kind == tkSeq and sameType(t1.seqElem, tStr))
    if name == "globMatch":
      if not sameType(t0, tStr) or not patOk:
        cfail("TypeError", "'globMatch' requires (word: string, pattern: string | seq[string])", line, tc.curFile)
      return (true, tBool)
    if not (t0.kind == tkSeq and sameType(t0.seqElem, tStr)) or not patOk:
      cfail("TypeError", "'globFilter' requires (words: seq[string], pattern: string | seq[string])", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tStr))
  of "listFiles":
    reqCount(0, 1)
    if args.len == 1 and not sameType(argT(0), tStr): cfail("TypeError", "'listFiles' requires string", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tStr))
  of "listDir":
    reqCount(0, 1)
    if args.len == 1 and not sameType(argT(0), tStr): cfail("TypeError", "'listDir' requires string", line, tc.curFile)
    let entryT = NType(kind: tkTuple, tupFields: @[("kind", tStr), ("path", tStr)])
    return (true, NType(kind: tkSeq, seqElem: entryT))
  of "writeFile", "appendFile", "copyFile", "moveFile", "putEnv":
    reqCount(2, 2)
    if not sameType(argT(0), tStr) or not sameType(argT(1), tStr):
      cfail("TypeError", "'" & name & "' requires (string, string)", line, tc.curFile)
    return (true, tVoid)
  of "writeLines":
    reqCount(2, 2)
    let t1 = argT(1)
    if not sameType(argT(0), tStr) or t1.kind != tkSeq or not sameType(t1.seqElem, tStr):
      cfail("TypeError", "'writeLines' requires (string, seq[string])", line, tc.curFile)
    return (true, tVoid)
  of "removeFile", "createDir", "removeDir", "setCurrentDir":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, tVoid)
  of "fileExists", "dirExists":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, tBool)
  of "getEnv":
    reqCount(1, 2)
    if not sameType(argT(0), tStr): cfail("TypeError", "'getEnv' key must be string", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tStr): cfail("TypeError", "'getEnv' default must be string", line, tc.curFile)
    return (true, tStr)
  of "getCurrentDir":
    reqCount(0, 0); return (true, tStr)
  of "getScriptPath", "getNashBinPath", "getScrLibPath":
    # optional followSymlink: bool (default true). getScrLibPath arrives with 3 args after the rewrite in 10:
    # (followSymlink, realDir, rawDir), the two dirs being string literals made by the checker.
    let slRewritten = name == "getScrLibPath" and args.len == 3 and
                      args[1].kind == ekStr and args[2].kind == ekStr
    if not slRewritten: reqCount(0, 1)
    if args.len >= 1:
      let ft = argT(0)
      if ft.kind != tkBool:
        cfail("TypeError", "'" & name & "' argument 1 (followSymlink) must be bool, got " & $ft, line, tc.curFile)
    return (true, tStr)
  of "args":
    reqCount(0, 0); return (true, NType(kind: tkSeq, seqElem: tStr))
  of "quit":
    reqCount(0, 1)
    if args.len == 1 and not sameType(argT(0), tInt): cfail("TypeError", "'quit' code must be int", line, tc.curFile)
    return (true, tVoid)
  # JSON
  of "toJson":
    reqCount(1, 2)
    if argT(0).kind == tkVoid: cfail("TypeError", "Cannot serialize void to JSON", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tBool): cfail("TypeError", "'toJson' pretty flag must be bool", line, tc.curFile)
    return (true, tStr)
  of "toJsonPretty":
    reqCount(1, 1)
    if argT(0).kind == tkVoid: cfail("TypeError", "Cannot serialize void to JSON", line, tc.curFile)
    return (true, tStr)
  of "parseJson":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'parseJson' requires string", line, tc.curFile)
    return (true, tJson)
  of "toJsonNode":
    reqCount(1, 1)
    if argT(0).kind == tkVoid: cfail("TypeError", "Cannot convert void to JsonNode", line, tc.curFile)
    return (true, tJson)
  of "getStr":
    reqCount(1, 2)
    if not sameType(argT(0), tJson): cfail("TypeError", "'getStr' requires JsonNode", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tStr): cfail("TypeError", "'getStr' default must be string", line, tc.curFile)
    return (true, tStr)
  of "getInt":
    reqCount(1, 2)
    if not sameType(argT(0), tJson): cfail("TypeError", "'getInt' requires JsonNode", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tInt): cfail("TypeError", "'getInt' default must be int", line, tc.curFile)
    return (true, tInt)
  of "getFloat":
    reqCount(1, 2)
    if not sameType(argT(0), tJson): cfail("TypeError", "'getFloat' requires JsonNode", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tFloat): cfail("TypeError", "'getFloat' default must be float", line, tc.curFile)
    return (true, tFloat)
  of "getBool":
    reqCount(1, 2)
    if not sameType(argT(0), tJson): cfail("TypeError", "'getBool' requires JsonNode", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tBool): cfail("TypeError", "'getBool' default must be bool", line, tc.curFile)
    return (true, tBool)
  # Conversions & General
  of "len":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind notin {tkStr, tkSeq, tkTable, tkTuple, tkJson, tkAny}:
      cfail("TypeError", "'len' not supported on type '" & $t0 & "'", line, tc.curFile)
    return (true, tInt)
  of "ord":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind notin {tkEnum, tkInt, tkBool, tkStr}:
      cfail("TypeError", "'ord' requires enum, int, bool, or 1-char string", line, tc.curFile)
    return (true, tInt)
  of "chr":
    reqCount(1, 1)
    if argT(0).kind != tkInt: cfail("TypeError", "'chr' requires int", line, tc.curFile)     # section 21: also a byte or any sized int
    return (true, tStr)
  # unicode (std/unicode): a Rune is a string that holds exactly one code point
  of "toRunes", "runes":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tStr))
  of "runeLen", "validateUtf8":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, tInt)
  of "runeAt", "runeAtPos":
    reqCount(2, 2)
    if not sameType(argT(0), tStr) or not sameType(argT(1), tInt):
      cfail("TypeError", "'" & name & "' requires (string, int)", line, tc.curFile)
    return (true, tStr)
  of "runeSubStr":
    reqCount(2, 3)
    if not sameType(argT(0), tStr) or not sameType(argT(1), tInt) or (args.len == 3 and not sameType(argT(2), tInt)):
      cfail("TypeError", "'runeSubStr' requires (string, int, int)", line, tc.curFile)
    return (true, tStr)
  of "Rune":
    reqCount(1, 1)
    if not sameType(argT(0), tInt): cfail("TypeError", "'Rune' requires int (a code point)", line, tc.curFile)
    return (true, tStr)
  of "isAlpha", "isUpper", "isLower", "isTitle", "isWhiteSpace", "isCombining":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires a Rune or string", line, tc.curFile)
    return (true, tBool)
  of "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint", "float32", "float64":
    # INVARIANT(21.2): the explicit conversions to the sized numeric types. They are also what a literal suffix stands for (the lexer turns
    # `0xFF'u8` into `uint8(0xFF)`) and the wrap-around step of sized arithmetic (`wrapSized`, 10). The result type is the registered type.
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind notin {tkInt, tkFloat, tkBool, tkEnum, tkStr, tkAny}:
      cfail("TypeError", "'" & name & "' requires int, float, bool, enum or string, got " & $t0, line, tc.curFile)
    return (true, tc.types[name])
  # Binary helpers (section 21, round 2; engine: 03e_binary.nim, runtime: 13). Every one is pure (not in `impureBuiltins`).
  of "toBytes":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'toBytes' requires string", line, tc.curFile)
    return (true, bytesSeqType())
  of "fromBytes":
    reqCount(1, 1)
    let t0 = argT(0)
    if not tc.isBytesArg(args[0], t0): cfail("TypeError", "'fromBytes' requires seq[byte], got " & $t0, line, tc.curFile)
    return (true, tStr)
  of "toHex":
    reqCount(1, 2)
    let t0 = argT(0)
    let isIntArg = t0.kind == tkInt
    if not (isIntArg or sameType(t0, tStr) or tc.isBytesArg(args[0], t0)):
      cfail("TypeError", "'toHex' requires string, seq[byte] or int, got " & $t0, line, tc.curFile)
    if args.len == 2:
      if not isIntArg: cfail("TypeError", "'toHex' takes a width only for an int (a string or seq[byte] gives two digits per byte)", line, tc.curFile)
      if argT(1).kind != tkInt: cfail("TypeError", "'toHex' width must be int", line, tc.curFile)
    return (true, tStr)
  of "fromHex", "base64Decode":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, bytesSeqType())
  of "base64DecodeStr":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'base64DecodeStr' requires string", line, tc.curFile)
    return (true, tStr)
  of "base64Encode":
    reqCount(1, 1)
    let t0 = argT(0)
    if not (sameType(t0, tStr) or tc.isBytesArg(args[0], t0)):
      cfail("TypeError", "'base64Encode' requires string or seq[byte], got " & $t0, line, tc.curFile)
    return (true, tStr)
  of "bitnot", "bswap16", "bswap32", "bswap64":
    reqCount(1, 1)
    if argT(0).kind != tkInt: cfail("TypeError", "'" & name & "' requires int", line, tc.curFile)
    return (true, tInt)
  of "rotl32", "rotr32":
    reqCount(2, 2)
    if argT(0).kind != tkInt or argT(1).kind != tkInt: cfail("TypeError", "'" & name & "' requires (int, int)", line, tc.curFile)
    return (true, tInt)
  of "packU16LE", "packU16BE", "packI16LE", "packI16BE", "packU32LE", "packU32BE", "packI32LE", "packI32BE", "packU64LE", "packU64BE", "packI64LE", "packI64BE":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkInt: cfail("TypeError", "'" & name & "' requires int, got " & $t0, line, tc.curFile)
    return (true, bytesSeqType())
  of "packF32LE", "packF32BE", "packF64LE", "packF64BE":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind notin {tkInt, tkFloat}: cfail("TypeError", "'" & name & "' requires float or int, got " & $t0, line, tc.curFile)
    return (true, bytesSeqType())
  of "unpackU16LE", "unpackU16BE", "unpackI16LE", "unpackI16BE", "unpackU32LE", "unpackU32BE", "unpackI32LE", "unpackI32BE", "unpackU64LE", "unpackU64BE", "unpackI64LE", "unpackI64BE", "unpackF32LE", "unpackF32BE", "unpackF64LE", "unpackF64BE":
    reqCount(1, 2)
    let t0 = argT(0)
    if not (sameType(t0, tStr) or tc.isBytesArg(args[0], t0)):
      cfail("TypeError", "'" & name & "' requires seq[byte] or string, got " & $t0, line, tc.curFile)
    if args.len == 2 and argT(1).kind != tkInt: cfail("TypeError", "'" & name & "' offset must be int", line, tc.curFile)
    if name.startsWith("unpackF"): return (true, tFloat)
    if name == "unpackU64LE" or name == "unpackU64BE": return (true, tc.types["uint64"])     # D4 (21.8 round A): unsigned, flagged in 13
    return (true, tInt)
  of "int", "parseInt":
    reqCount(1, 1)
    let t0 = argT(0)
    if name == "parseInt" and not sameType(t0, tStr): cfail("TypeError", "'parseInt' requires string", line, tc.curFile)
    return (true, tInt)
  of "float", "parseFloat":
    reqCount(1, 1)
    let t0 = argT(0)
    if name == "parseFloat" and not sameType(t0, tStr): cfail("TypeError", "'parseFloat' requires string", line, tc.curFile)
    return (true, tFloat)
  of "bool", "parseBool":
    reqCount(1, 1)
    let t0 = argT(0)
    if name == "parseBool" and not sameType(t0, tStr): cfail("TypeError", "'parseBool' requires string", line, tc.curFile)
    return (true, tBool)
  # strutils
  of "strip", "toLower", "toLowerAscii", "toUpper", "toUpperAscii":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, tStr)
  of "isEmptyOrWhitespace":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'isEmptyOrWhitespace' requires string", line, tc.curFile)
    return (true, tBool)
  of "splitLines", "splitWhitespace":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires string", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tStr))
  of "split":
    reqCount(1, 2)
    if not sameType(argT(0), tStr): cfail("TypeError", "'split' requires string", line, tc.curFile)
    if args.len == 2:
      let sepT = argT(1)
      if not (sameType(sepT, tStr) or sameType(sepT, tRegex)):
        cfail("TypeError", "'split' separator must be string or Regex", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tStr))
  of "join":
    reqCount(1, 2)
    let t0 = argT(0)
    if t0.kind != tkSeq or not sameType(t0.seqElem, tStr):
      cfail("TypeError", "'join' requires seq[string]", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tStr):
      cfail("TypeError", "'join' separator must be string", line, tc.curFile)
    return (true, tStr)
  of "replace":
    reqCount(3, 3)
    let patT = argT(1)
    if not sameType(argT(0), tStr) or not (sameType(patT, tStr) or sameType(patT, tRegex)) or
       not sameType(argT(2), tStr):
      cfail("TypeError", "'replace' requires (string, string|Regex, string)", line, tc.curFile)
    return (true, tStr)
  of "startsWith", "endsWith":
    reqCount(2, 2)
    let sufT = argT(1)
    if not sameType(argT(0), tStr) or not (sameType(sufT, tStr) or sameType(sufT, tRegex)):
      cfail("TypeError", "'" & name & "' requires (string, string|Regex)", line, tc.curFile)
    return (true, tBool)
  of "find":
    reqCount(2, 3)
    let t0 = argT(0); let t1 = argT(1)
    if t1.kind == tkRegex and sameType(t0, tStr):
      if args.len == 3 and not sameType(argT(2), tInt):
        cfail("TypeError", "'find' start must be int", line, tc.curFile)
      return (true, tInt)
    if args.len == 3: cfail("TypeError", "'find' takes a start offset only with a Regex", line, tc.curFile)
    if sameType(t0, tStr) and sameType(t1, tStr): return (true, tInt)
    if t0.kind == tkSeq and sameType(t0.seqElem, t1): return (true, tInt)
    if t0.kind == tkSeq and tc.litToSized(args[1], t0.seqElem): return (true, tInt)
    cfail("TypeError", "'find' requires (string, string) or (seq[T], T)", line, tc.curFile)
  of "repeat":
    reqCount(2, 2)
    if not sameType(argT(0), tStr) or not sameType(argT(1), tInt):
      cfail("TypeError", "'repeat' requires (string, int)", line, tc.curFile)
    return (true, tStr)
  of "contains":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t1.kind == tkRegex and sameType(t0, tStr): return (true, tBool)
    if sameType(t0, tStr) and sameType(t1, tStr): return (true, tBool)
    if t0.kind == tkSeq and sameType(t0.seqElem, t1): return (true, tBool)
    if t0.kind == tkTable and t0.tabIsSet and sameType(t0.tabKey, t1): return (true, tBool)
    if t0.kind == tkSeq and tc.litToSized(args[1], t0.seqElem): return (true, tBool)
    cfail("TypeError", "'contains' requires (string, string), (seq[T], T) or (HashSet[T], T)", line, tc.curFile)
  of "count":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t1.kind == tkRegex and sameType(t0, tStr): return (true, tInt)
    if sameType(t0, tStr) and sameType(t1, tStr): return (true, tInt)
    if t0.kind == tkSeq and sameType(t0.seqElem, t1): return (true, tInt)
    if t0.kind == tkSeq and tc.litToSized(args[1], t0.seqElem): return (true, tInt)
    cfail("TypeError", "'count' requires (string, string) or (seq[T], T)", line, tc.curFile)
  # seq & sequtils
  of "add":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t0.kind == tkJson and sameType(t1, tJson): return (true, tVoid)
    if t0.kind == tkStr:
      # CONTRACT(09->13): 13 recognises the string form by `args[0].typ.kind == tkStr`.
      if not sameType(t1, tStr):
        cfail("TypeError", "'add' expects (string, string), got (" & $t0 & ", " & $t1 & ")", line, tc.curFile)
      if not tc.isMutableLVal(args[0]):
        cfail("TypeError", "Cannot call 'add' on immutable string; declare with 'var'", line, tc.curFile)
      return (true, tVoid)
    if t0.kind == tkTable and t0.tabIsSet and sameType(t0.tabKey, t1):
      if not tc.isMutableLVal(args[0]):
        cfail("TypeError", "Cannot call 'add' on immutable set; declare with 'var'", line, tc.curFile)
      return (true, tVoid)
    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'add' on immutable seq; declare with 'var'", line, tc.curFile)
    # section 21: `xs.add(1)` converts the literal for a seq[byte]; `xs.add(ys)` appends all items of a seq[T] (Nim's add(seq, openArray)),
    # while `rows.add(ys)` on a seq[seq[T]] still pushes ONE element. CONTRACT(09->13): 13 tells the two apart by `args[i].typ`.
    var addOk = t0.kind == tkSeq and sameType(t0.seqElem, t1)
    if not addOk and t0.kind == tkSeq:
      addOk = tc.litToSized(args[1], t0.seqElem) or
              (t1.kind == tkSeq and not t1.seqElem.isNil and sameType(t0.seqElem, t1.seqElem)) or
              tc.litToSized(args[1], t0)
    if not addOk:
      cfail("TypeError", "'add' expects (seq[T], T), got (" & $t0 & ", " & $t1 & "); a seq[T] argument appends its items", line, tc.curFile)
    return (true, tVoid)
  of "pop":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind == tkTable and t0.tabIsSet and tc.isMutableLVal(args[0]): return (true, t0.tabKey)
    if not tc.isMutableLVal(args[0]) or t0.kind != tkSeq:
      cfail("TypeError", "'pop' requires mutable seq[T] or HashSet[T]", line, tc.curFile)
    return (true, t0.seqElem)
  of "delete":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if not tc.isMutableLVal(args[0]) or t0.kind != tkSeq or not sameType(t1, tInt):
      cfail("TypeError", "'delete' requires (var seq[T], int)", line, tc.curFile)
    return (true, tVoid)
  of "insert":
    reqCount(2, 3)
    let t0 = argT(0); let t1 = argT(1)
    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'insert' on immutable " & (if t0.kind == tkStr: "string" else: "seq") &
            "; declare with 'var'", line, tc.curFile)
    let insertOnStr = t0.kind == tkStr and sameType(t1, tStr)
    if not insertOnStr and (t0.kind != tkSeq or not (sameType(t0.seqElem, t1) or tc.litToSized(args[1], t0.seqElem))):
      cfail("TypeError", "'insert' expects (seq[T], T[, int]) or (string, string[, int]), got (" & $t0 & ", " & $t1 & ")",
            line, tc.curFile)
    if args.len == 3 and not sameType(argT(2), tInt):
      cfail("TypeError", "'insert' index must be int", line, tc.curFile)
    return (true, tVoid)
  of "deduplicate", "reversed":
    reqCount(1, 1)
    let t0 = argT(0)
    if name == "reversed" and sameType(t0, tStr): return (true, tStr)     # rune-aware string reversal
    if t0.kind != tkSeq: cfail("TypeError", "'" & name & "' requires seq[T]", line, tc.curFile)
    return (true, t0)
  of "concat":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t0.kind != tkSeq or not sameType(t0, t1):
      cfail("TypeError", "'concat' requires two seq[T] of matching element types", line, tc.curFile)
    return (true, t0)
  of "zip":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t0.kind != tkSeq or t1.kind != tkSeq:
      cfail("TypeError", "'zip' requires (seq[A], seq[B])", line, tc.curFile)
    let tup = NType(kind: tkTuple, tupFields: @[("a", t0.seqElem), ("b", t1.seqElem)])
    return (true, NType(kind: tkSeq, seqElem: tup))
  of "map":
    reqCount(2, 2)
    let t0 = argT(0)
    if isSeqLike(t0): hintLambdaTypes(args[1], @[elemOf(t0)])
    let fn = argT(1)
    if not isSeqLike(t0) or fn.kind != tkProc or fn.procParams.len != 1 or
       not sameType(elemOf(t0), fn.procParams[0].typ):
      cfail("TypeError", "'map' requires (seq[T], proc(x: T): R) or (HashSet[T], proc(x: T): R)", line, tc.curFile)
    if t0.kind == tkTable:
      if not setElemOk(fn.procRet):
        cfail("TypeError", "'map' on a set must return int, string, bool, enum, float or tuple, got '" & $fn.procRet & "'",
              line, tc.curFile)
      return (true, newSetType(fn.procRet))
    return (true, NType(kind: tkSeq, seqElem: fn.procRet))
  of "filter":
    reqCount(2, 2)
    let t0 = argT(0)
    if isSeqLike(t0): hintLambdaTypes(args[1], @[elemOf(t0)])
    let fn = argT(1)
    if not isSeqLike(t0) or fn.kind != tkProc or fn.procParams.len != 1 or
       not sameType(elemOf(t0), fn.procParams[0].typ) or not sameType(fn.procRet, tBool):
      cfail("TypeError", "'filter' requires (seq[T], proc(x: T): bool) or (HashSet[T], proc(x: T): bool)", line, tc.curFile)
    return (true, t0)
  of "any", "all":
    reqCount(2, 2)
    let t0 = argT(0)
    if isSeqLike(t0): hintLambdaTypes(args[1], @[elemOf(t0)])
    let fn = argT(1)
    if not isSeqLike(t0) or fn.kind != tkProc or fn.procParams.len != 1 or
       not sameType(elemOf(t0), fn.procParams[0].typ) or not sameType(fn.procRet, tBool):
      cfail("TypeError", "'" & name & "' requires (seq[T], proc(x: T): bool) or (HashSet[T], proc(x: T): bool)", line, tc.curFile)
    return (true, tBool)
  of "foldl":
    reqCount(3, 3)
    let t0 = argT(0); let initT = argT(1)
    if isSeqLike(t0): hintLambdaTypes(args[2], @[initT, elemOf(t0)])
    let fn = argT(2)
    if not isSeqLike(t0) or fn.kind != tkProc or fn.procParams.len != 2 or
       not sameType(fn.procParams[0].typ, initT) or not sameType(fn.procParams[1].typ, elemOf(t0)) or
       not sameType(fn.procRet, initT):
      cfail("TypeError", "'foldl' requires (seq[T] or HashSet[T], init: R, proc(acc: R, x: T): R)", line, tc.curFile)
    return (true, initT)
  of "sort", "sorted":
    reqCount(1, 2)
    let t0 = argT(0)
    if not isSeqLike(t0):
      cfail("TypeError", "'" & name & "' requires seq[T] or HashSet[T], got '" & $t0 & "'", line, tc.curFile)
    if name == "sort" and not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'sort' on immutable " & (if t0.kind == tkTable: "set" else: "seq") &
            "; declare with 'var' (or use 'sorted')", line, tc.curFile)
    let sortElem = elemOf(t0)
    if args.len == 2:
      hintLambdaTypes(args[1], @[sortElem, sortElem])
      let fn = argT(1)
      if fn.kind != tkProc or fn.procParams.len != 2 or not sameType(sortElem, fn.procParams[0].typ) or
         not sameType(sortElem, fn.procParams[1].typ) or not sameType(fn.procRet, tInt):
        cfail("TypeError", "'" & name & "' requires a compare proc(a: T, b: T): int for T = '" & $sortElem & "', got '" & $fn & "'",
              line, tc.curFile)
    elif not sortableType(sortElem):
      cfail("TypeError", "'" & name & "' needs a compare proc for elements of type '" & $sortElem &
            "' (without one, T must be int, float, string, bool, enum or a tuple of those)", line, tc.curFile)
    if name == "sort": return (true, tVoid)
    return (true, NType(kind: tkSeq, seqElem: sortElem))
  # Table & JsonNode operations
  of "hasKey":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t0.kind == tkJson and sameType(t1, tStr): return (true, tBool)
    if t0.kind != tkTable or not sameType(t0.tabKey, t1):
      cfail("TypeError", "'hasKey' requires (Table[K, V], K) or (JsonNode, string)", line, tc.curFile)
    return (true, tBool)
  of "getOrDefault":
    reqCount(3, 3)
    let t0 = argT(0); let t1 = argT(1); let t2 = argT(2)
    if t0.kind != tkTable or not sameType(t0.tabKey, t1) or not sameType(t0.tabVal, t2):
      cfail("TypeError", "'getOrDefault' requires (Table[K, V], K, V)", line, tc.curFile)
    return (true, t0.tabVal)
  of "del":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t0.kind == tkJson and sameType(t1, tStr): return (true, tVoid)
    if not tc.isMutableLVal(args[0]) or t0.kind != tkTable or not sameType(t0.tabKey, t1):
      cfail("TypeError", "'del' requires (var Table[K, V], K) or (JsonNode, string)", line, tc.curFile)
    return (true, tVoid)
  of "clear":
    reqCount(1, 1)
    let t0 = argT(0)
    if not tc.isMutableLVal(args[0]) or t0.kind != tkTable:
      cfail("TypeError", "'clear' requires var Table[K, V]", line, tc.curFile)
    return (true, tVoid)
  of "keys":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind == tkJson: return (true, NType(kind: tkSeq, seqElem: tStr))
    if t0.kind != tkTable: cfail("TypeError", "'keys' requires Table[K, V]", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: t0.tabKey))
  of "values":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkTable: cfail("TypeError", "'values' requires Table[K, V]", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: t0.tabVal))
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
    if t0.kind == tkTable and t0.tabIsSet: return (true, NType(kind: tkSeq, seqElem: t0.tabKey))
    cfail("TypeError", "'items' requires seq[T], string or HashSet[T]", line, tc.curFile)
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
  of "mitems", "mpairs", "mvalues":
    # the `for` statement lowers these calls itself (11); anywhere else there is nothing to write back into
    cfail("TypeError", "'" & name & "' can only be used as the iterator of a 'for' loop, e.g. for x in " & name & "(xs):",
          line, tc.curFile)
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
  # Sets (HashSet[T] / set[T]): a Table whose tabIsSet flag is true
  of "incl", "excl", "containsOrIncl", "missingOrExcl":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t0.kind != tkTable or not t0.tabIsSet or not sameType(t0.tabKey, t1):
      cfail("TypeError", "'" & name & "' requires (var HashSet[T], T)", line, tc.curFile)
    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "'" & name & "' requires a mutable (var) set", line, tc.curFile)
    return (true, (if name == "incl" or name == "excl": tVoid else: tBool))
  of "toHashSet", "toOrderedSet":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkSeq or not setElemOk(t0.seqElem):
      cfail("TypeError", "'" & name & "' requires seq[T] with T: int, string, bool, enum, float or tuple",
            line, tc.curFile)
    return (true, newSetType(t0.seqElem))
  of "union", "intersection", "difference", "symmetricDifference", "disjoint", "isSubset", "isStrictSubset":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t0.kind != tkTable or not t0.tabIsSet or not sameType(t0, t1):
      cfail("TypeError", "'" & name & "' requires two sets of the same type, got (" & $t0 & ", " & $t1 & ")",
            line, tc.curFile)
    return (true, (if name in ["disjoint", "isSubset", "isStrictSubset"]: tBool else: t0))
  of "card":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkTable or not t0.tabIsSet:
      cfail("TypeError", "'card' requires a HashSet[T], got '" & $t0 & "'", line, tc.curFile)
    return (true, tInt)
  of "toSeq":
    reqCount(1, 1)
    let t0 = argT(0)
    if not isSeqLike(t0):
      cfail("TypeError", "'toSeq' requires a HashSet[T] or seq[T], got '" & $t0 & "'", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: elemOf(t0)))
  # Numeric core builtins (no import) and the `math` module (section 23, round M1)
  of "abs":
    reqCount(1, 1)
    let t0 = argT(0)
    if not (sameType(t0, tInt) or sameType(t0, tFloat)):
      cfail("TypeError", "'abs' requires an int or a float, got " & $t0, line, tc.curFile)
    return (true, t0)
  of "min", "max":
    reqCount(1, 2)
    if args.len == 1: return (true, tc.statsSeqArg(name, args, 0, line))
    var t0 = argT(0)
    var t1 = argT(1)
    if t0.kind == tkFloat and t1.kind == tkInt and intLitToFloat(args[1]): t1 = tFloat
    elif t0.kind == tkInt and t1.kind == tkFloat and intLitToFloat(args[0]): t0 = tFloat
    if not ((sameType(t0, tInt) and sameType(t1, tInt)) or (sameType(t0, tFloat) and sameType(t1, tFloat))):
      cfail("TypeError", "'" & name & "' requires two ints or two floats, got " & $t0 & " and " & $t1, line, tc.curFile)
    return (true, t0)
  of "sin", "cos", "tan", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "arcsinh", "arccosh", "arctanh", "exp", "ln", "log2", "log10", "sqrt", "cbrt", "floor", "ceil", "trunc", "degToRad", "radToDeg":
    reqCount(1, 1)
    tc.mathFloatArg(name, args, 0, line)
    return (true, tFloat)
  of "round":
    reqCount(1, 2)
    tc.mathFloatArg(name, args, 0, line)
    if args.len > 1: tc.mathIntArg(name, args, 1, line)
    return (true, tFloat)
  of "randomize":
    reqCount(0, 1)
    if args.len == 1: tc.mathIntArg(name, args, 0, line)
    return (true, tVoid)
  of "rand":
    reqCount(1, 2)
    if args.len == 2:
      tc.mathIntArg(name, args, 0, line)
      tc.mathIntArg(name, args, 1, line)
      return (true, tInt)
    let t0 = argT(0)
    if sameType(t0, tFloat): return (true, tFloat)
    if not sameType(t0, tInt):
      cfail("TypeError", "'rand' argument 1 must be int or float, got " & $t0, line, tc.curFile)
    return (true, tInt)
  of "gauss":
    reqCount(0, 2)
    for i in 0 ..< args.len: tc.mathFloatArg(name, args, i, line)
    return (true, tFloat)
  of "sample":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkSeq or t0.seqElem.isNil:
      cfail("TypeError", "'sample' requires seq[T], got " & $t0, line, tc.curFile)
    return (true, t0.seqElem)
  of "shuffle":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkSeq:
      cfail("TypeError", "'shuffle' requires var seq[T], got " & $t0, line, tc.curFile)
    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'shuffle' on immutable seq; declare with 'var'", line, tc.curFile)
    return (true, tVoid)
  of "formatFloat":
    reqCount(1, 3)
    tc.mathFloatArg(name, args, 0, line)
    if args.len > 1:
      let tm = argT(1)
      if tm.kind != tkEnum or tm.enumMembers != tFloatFormatMode.enumMembers:
        cfail("TypeError", "'formatFloat' argument 2 must be FloatFormatMode, got " & $tm, line, tc.curFile)
    if args.len > 2: tc.mathIntArg(name, args, 2, line)
    return (true, tStr)
  of "isNaN", "isInf":
    reqCount(1, 1)
    tc.mathFloatArg(name, args, 0, line)
    return (true, tBool)
  of "pow", "arctan2", "hypot", "log":
    reqCount(2, 2)
    tc.mathFloatArg(name, args, 0, line)
    tc.mathFloatArg(name, args, 1, line)
    return (true, tFloat)
  of "floorDiv", "floorMod", "euclDiv", "euclMod", "gcd", "lcm":
    reqCount(2, 2)
    tc.mathIntArg(name, args, 0, line)
    tc.mathIntArg(name, args, 1, line)
    return (true, tInt)
  of "divmod":
    reqCount(2, 2)
    tc.mathIntArg(name, args, 0, line)
    tc.mathIntArg(name, args, 1, line)
    return (true, NType(kind: tkTuple, tupFields: @[("", tInt), ("", tInt)]))
  of "isqrt":
    reqCount(1, 1)
    tc.mathIntArg(name, args, 0, line)
    return (true, tInt)
  of "sgn":
    reqCount(1, 1)
    let t0 = argT(0)
    if not (sameType(t0, tInt) or sameType(t0, tFloat)):
      cfail("TypeError", "'sgn' requires an int or a float, got " & $t0, line, tc.curFile)
    return (true, tInt)
  of "clamp":
    reqCount(3, 3)
    var ts = @[argT(0), argT(1), argT(2)]
    if ts[0].kind == tkFloat or ts[1].kind == tkFloat or ts[2].kind == tkFloat:
      for i in 0 .. 2:
        if ts[i].kind == tkInt and intLitToFloat(args[i]): ts[i] = tFloat
    let want = (if ts[0].kind == tkFloat: tFloat else: tInt)
    for t in ts:
      if not sameType(t, want):
        cfail("TypeError", "'clamp' requires three ints or three floats, got " & $ts[0] & ", " & $ts[1] & " and " & $ts[2],
              line, tc.curFile)
    return (true, want)
  # Numeric seq builtins (section 23, round S1): `sum` is core, the others belong to module `stats`
  of "sum", "prod", "cumsum", "argmin", "argmax", "mean", "median", "variance", "varianceS", "stddev", "stddevS":
    reqCount(1, 1)
    let elemT = tc.statsSeqArg(name, args, 0, line)
    if name == "sum" or name == "prod": return (true, elemT)
    if name == "cumsum": return (true, NType(kind: tkSeq, seqElem: elemT))
    if name == "argmin" or name == "argmax": return (true, tInt)
    return (true, tFloat)
  of "dot":
    reqCount(2, 2)
    let t0 = tc.statsSeqArg(name, args, 0, line)
    let t1 = tc.statsSeqArg(name, args, 1, line)
    if not sameType(t0, t1):
      cfail("TypeError", "'dot' requires two seqs of the same element type, got " & $t0 & " and " & $t1, line, tc.curFile)
    return (true, t0)
  of "linspace":
    reqCount(3, 4)
    tc.mathFloatArg(name, args, 0, line)
    tc.mathFloatArg(name, args, 1, line)
    tc.mathIntArg(name, args, 2, line)
    if args.len == 4 and not sameType(argT(3), tBool):
      cfail("TypeError", "'linspace' endpoint must be bool", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tFloat))
  # Date & time (types and signatures: 04b_times.nim)
  of "now", "utcNow", "epochTime", "utc", "local", "fixedZone", "initDateTime", "initDuration", "initTimeInterval", "fromUnix", "toUnix", "inZone", "toUtc", "toLocal", "isLeapYear", "getDaysInMonth", "getDaysInYear", "getDayOfWeek", "getDayOfYear", "isoWeek", "monthNumber", "toMonth", "isNegative", "inWeeks", "inDays", "inHours", "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds", "inNanoseconds", "format", "parse", "parseIso":
    let tsig = tmSigOf(name)
    reqCount(tsig.minArgs, tsig.params.len)
    for i in 0 ..< args.len:
      let at = argT(i)
      if not tmTypeFits(tsig.params[i], at):
        cfail("TypeError", "'" & name & "' argument " & $(i + 1) & " must be " & $tmCodeType(tsig.params[i]) &
              ", got " & $at, line, tc.curFile)
    return (true, tmCodeType(tsig.ret))
  else:
    return (false, nil)

