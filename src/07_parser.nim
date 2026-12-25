# ==============================================================================
# 5. Parser (Nim Scripting Grammar + Slicing + Arrow Lambdas + Try/Import)
# ==============================================================================
type
  Parser = object
    toks: seq[Token]
    pos: int
    prevLine: int
    file: string
    srcId: int          # index of `toks` in srcTokens; 0 = not registered (see reserveSrc)

# CONTRACT(07->10): section 25, D3 / F12. The tokens of every parse are handed over to `srcTokens[p.srcId]` when the parse is
# finished (a move, no copy), so the span `callSrc` / `callLo` / `callHi` of a call node can be cut out later by the template expansion.
# Index 0 is a placeholder meaning "no stream": a Parser made without reserveSrc records spans that the consumers ignore.
var srcTokens: seq[seq[Token]] = @[newSeq[Token]()]

proc reserveSrc(): int =
  result = srcTokens.len
  srcTokens.add(newSeq[Token]())

proc cur(p: Parser): Token = p.toks[p.pos]
proc peek(p: Parser, offset = 1): Token = p.toks[min(p.pos + offset, p.toks.len - 1)]

proc advance(p: var Parser): Token =
  result = p.toks[p.pos]
  p.prevLine = result.line
  if p.pos < p.toks.len - 1: inc p.pos

proc match(p: var Parser, k: TokKind): bool =
  if p.cur.kind == k:
    discard p.advance()
    return true
  false

# The range from token `lo` to the last consumed token that is not layout. Unknown when either of them is.
proc spanFrom(p: Parser, lo: int): Span =
  var j = (if p.pos == p.toks.len - 1: p.pos else: p.pos - 1)
  while j > lo and p.toks[j].kind in {tokNewline, tokIndent, tokDedent, tokEof}: dec j
  if j < lo: return
  let a = p.toks[lo].span
  let b = p.toks[j].span
  if a.sLine == 0 or b.sLine == 0: return
  Span(sLine: a.sLine, sCol: a.sCol, eLine: b.eLine, eCol: b.eCol)

# Sets the range of a node that has none yet (a node passed through from a deeper parse keeps its own).
proc stamp[T: Expr | Stmt | TypeNode](p: Parser, n: T, lo: int) =
  if not n.isNil and n.span.sLine == 0: n.span = p.spanFrom(lo)

proc expect(p: var Parser, k: TokKind, msg = ""): Token =
  if p.cur.kind != k:
    let m = if msg.len > 0: msg else: "Expected " & $k & ", got '" & p.cur.lexeme & "'"
    cfail("ParseError", m, p.cur.line, p.file, p.cur.span)
  p.advance()

proc parseExpr(p: var Parser, minPrec = 0): Expr
proc parseStmt(p: var Parser): Stmt
proc parseBlock(p: var Parser): seq[Stmt]
proc parseTypeNode(p: var Parser): TypeNode
proc parseExprOrCommand(p: var Parser): Expr
proc isCommandCallStart(p: Parser, inOperand = false): bool
proc parseCommandCall(p: var Parser): Expr

# `{expr:.Nf}` / `.Ne` / `.Ng` (section 23): the spec is only ever the END of the braces, so a `:` inside the expression
# (`if a: 1 else: 2`, `t["a:b"]`) is not mistaken for it. Returns (expression source, FloatFormatMode ordinal, precision);
# mode -1: no spec.
proc splitFormatSpec(code: string, line: int, file: string): (string, int, int) =
  result = (code, -1, 0)
  if code.len < 4: return
  let mode = case code[^1]
    of 'g': 0
    of 'f': 1
    of 'e': 2
    else: -1
  if mode < 0: return
  var i = code.len - 2
  while i >= 0 and code[i] in {'0'..'9'}: dec i
  if i == code.len - 2 or i < 1 or code[i] != '.' or code[i-1] != ':': return
  let digits = code[i+1 ..< code.len-1]
  if digits.len > 2 or parseInt(digits) > 32:
    cfail("ParseError", "format spec precision must be 0..32, got " & digits, line, file)
  result = (code[0 ..< i-1].strip(), mode, parseInt(digits))

# Moves the ranges of the tokens of a `{expr}` (positions inside `code`, first line `line`) to their place in the source.
# `map` holds the source position of every byte of the string; `base` is the offset of `code` in it. Without a usable map
# every token gets the range of the whole literal (`outer`).
proc remapSpans(toks: var seq[Token], code: string, line, base: int, map: InnerMap, rawLen: int, outer: Span) =
  var starts = @[0]
  for k, c in code:
    if c == '\n': starts.add(k + 1)
  for t in toks.mitems:
    let s = t.span
    t.inner = nil
    t.span = outer
    if map.isNil or map.at.len != rawLen or s.sLine == 0: continue
    let a = base + starts[min(int(s.sLine) - line, starts.high)] + int(s.sCol) - 1
    let b = base + starts[min(int(s.eLine) - line, starts.high)] + int(s.eCol) - 1
    if a >= rawLen or b > rawLen: continue
    let first = map.at[a]
    if b > a:
      let last = map.at[b - 1]
      t.span = Span(sLine: first.line, sCol: first.col, eLine: last.line, eCol: last.col + 1)
    else:
      t.span = Span(sLine: first.line, sCol: first.col, eLine: first.line, eCol: first.col)

proc parseInterpolatedParts(raw: string, line: int, file: string, keepBashDollar: bool, src = Token()): seq[Expr] =
  var buf = ""
  var i = 0
  while i < raw.len:
    if raw[i] == '{':
      if i + 1 < raw.len and raw[i+1] == '{':
        buf.add('{'); i += 2; continue
      if keepBashDollar and buf.len > 0 and buf[^1] == '$':
        while i < raw.len and raw[i] != '}':
          buf.add(raw[i]); inc i
        if i < raw.len: buf.add('}'); inc i
        continue
      if buf.len > 0:
        result.add(Expr(line: line, span: src.span, kind: ekStr, strVal: buf))
        buf = ""
      inc i
      let start = i
      var depth = 1
      while i < raw.len and depth > 0:
        if raw[i] == '{': inc depth
        elif raw[i] == '}': dec depth
        if depth > 0: inc i
      if depth != 0:
        cfail("ParseError", "Unclosed '{' in string interpolation", line, file)
      let innerCode = raw[start ..< i].strip()
      var base = start
      while base < i and raw[base] in Whitespace: inc base
      inc i
      # the tokens of `{expr}` carry the line of the string (plus the line breaks before the '{' in a multi-line string),
      # so a parse, type or run time error in it names the right line instead of always 1
      let innerLine = line + raw[0 ..< start].count('\n')
      # shell interpolation (keepBashDollar) has no format specs
      let (exprSrc, fmtMode, fmtPrec) = if keepBashDollar: (innerCode, -1, 0)
                                        else: splitFormatSpec(innerCode, innerLine, file)
      var subToks: seq[Token]
      try:
        subToks = tokenize(exprSrc, file, innerLine)
      except NashCompileError as e:
        e.span = src.span
        raise
      remapSpans(subToks, exprSrc, innerLine, base, src.inner, raw.len, src.span)
      var subParser = Parser(toks: subToks, pos: 0, file: file, srcId: reserveSrc())
      let subExpr = subParser.parseExpr()
      if not keepBashDollar and subParser.cur.kind == tokColon:
        cfail("ParseError", "Unsupported format spec in string interpolation (only {x:.Nf}, {x:.Ne}, {x:.Ng})",
              innerLine, file)
      srcTokens[subParser.srcId] = move(subParser.toks)
      if fmtMode < 0:
        result.add(Expr(line: line, span: subExpr.span, kind: ekUnary, unOp: "$", unExpr: subExpr))
      else:
        # CONTRACT(07->09,13): "fmt:float" is not a valid identifier, so no user proc can take its place
        result.add(Expr(line: line, span: subExpr.span, kind: ekCall, callTarget: Expr(line: line, kind: ekIdent, identName: "fmt:float"),
                        callArgs: @[subExpr, Expr(line: line, kind: ekInt, intVal: fmtMode),
                                    Expr(line: line, kind: ekInt, intVal: fmtPrec)]))
    elif raw[i] == '}' and i + 1 < raw.len and raw[i+1] == '}':
      buf.add('}'); i += 2
    else:
      buf.add(raw[i]); inc i
  if buf.len > 0 or result.len == 0:
    result.add(Expr(line: line, span: src.span, kind: ekStr, strVal: buf))

proc isArrowAfterParen(p: Parser): bool =
  if p.cur.kind != tokLParen: return false
  var idx = p.pos + 1
  var depth = 1
  while idx < p.toks.len and depth > 0:
    if p.toks[idx].kind == tokLParen: inc depth
    elif p.toks[idx].kind == tokRParen: dec depth
    inc idx
  idx < p.toks.len and p.toks[idx].kind == tokArrow

proc parseParamList(p: var Parser, allowUntyped = false): seq[ParamDecl] =
  discard p.expect(tokLParen)
  if not p.match(tokRParen):
    while true:
      var nameToks = @[p.expect(tokIdent, "Expected parameter name")]
      while p.match(tokComma):
        nameToks.add(p.expect(tokIdent, "Expected parameter name"))
      var isVar = false
      var t: TypeNode = nil
      var defExpr: Expr = nil
      var defSrc = ""
      if allowUntyped and p.cur.kind != tokColon:
        discard     # untyped lambda parameter(s): the type comes from the context (hintLambda, 08)
      else:
        discard p.expect(tokColon, "Expected ':' in parameter declaration")
        isVar = p.match(tokVar)
        t = p.parseTypeNode()
        if p.cur.kind == tokAssign and p.cur.lexeme == "=":
          discard p.advance()
          defExpr = p.parseExpr()
          defSrc = exprToSrc(defExpr)
      for n in nameToks:
        result.add(ParamDecl(name: n.lexeme, span: n.span, typ: t, isVar: isVar, defaultExpr: defExpr, defaultSrc: defSrc))
      if not p.match(tokComma): break
    discard p.expect(tokRParen)

# Does the tuple field list at the cursor start with named fields (`a: int` / `a, b: int`)? Otherwise it is a list of types
# (`tuple[string, int]`, `(string, seq[int])`).
proc tupleFieldIsNamed(p: Parser): bool =
  var j = p.pos
  while j + 1 < p.toks.len and p.toks[j].kind == tokIdent and p.toks[j + 1].kind == tokComma: j += 2
  result = j + 1 < p.toks.len and p.toks[j].kind == tokIdent and p.toks[j + 1].kind == tokColon

# The fields of a tuple type after its opening bracket, up to and including `closer` (']' of `tuple[..]`, ')' of `(..)`).
proc parseTupleFieldList(p: var Parser, closer: TokKind): seq[tuple[name: string, typ: TypeNode]] =
  if p.match(closer): return
  while true:
    if p.tupleFieldIsNamed():
      var names = @[p.advance().lexeme]
      while p.match(tokComma): names.add(p.expect(tokIdent).lexeme)
      discard p.expect(tokColon)
      let ft = p.parseTypeNode()
      for n in names: result.add((n, ft))
    else:
      result.add(("", p.parseTypeNode()))
    if not p.match(tokComma): break
    if p.cur.kind == closer: break
  discard p.expect(closer)

proc parseTypeNodeRaw(p: var Parser): TypeNode =
  let ln = p.cur.line
  if p.match(tokTuple):
    discard p.expect(tokLBracket, "Expected '[' after 'tuple'")
    let fields = p.parseTupleFieldList(tokRBracket)
    return TypeNode(line: ln, kind: tnTuple, tnTupFields: fields)

  if p.match(tokLParen):
    # Nim's tuple type without the keyword: `(string, int)`, `(name: string, age: int)`; `(T)` is just T
    let fields = p.parseTupleFieldList(tokRParen)
    if fields.len == 0:
      cfail("ParseError", "Expected a type, got '()'", ln, p.file)
    if fields.len == 1 and fields[0].name.len == 0:
      return fields[0].typ
    return TypeNode(line: ln, kind: tnTuple, tnTupFields: fields)

  if p.match(tokProc):
    discard p.expect(tokLParen)
    var params: seq[tuple[isVar: bool, typ: TypeNode]]
    if not p.match(tokRParen):
      while true:
        if p.cur.kind == tokIdent and p.peek().kind == tokColon:
          discard p.advance(); discard p.expect(tokColon)
        let isVar = p.match(tokVar)
        params.add((isVar, p.parseTypeNode()))
        if not p.match(tokComma): break
      discard p.expect(tokRParen)
    var ret = TypeNode(line: ln, kind: tnNamed, tnName: "void")
    if p.match(tokColon): ret = p.parseTypeNode()
    return TypeNode(line: ln, kind: tnProc, tnProcParams: params, tnProcRet: ret)

  let nameTok = p.expect(tokIdent, "Expected type name")
  let name = nameTok.lexeme
  if name in ["ptr", "pointer"]:
    cfail("TypeError", "'" & name & "' is not supported in Nash (use 'ref')", ln, p.file, nameTok.span)
  if name == "ref":
    let inner = p.parseTypeNode()
    inner.isRef = true
    return inner
  if name == "array":
    cfail("TypeError", "'array' is not supported; use 'seq[T]' instead", ln, p.file, nameTok.span)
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
  var modName = ""
  var baseName = name
  if p.cur.kind == tokDot and p.cur.line == p.prevLine and p.peek().kind == tokIdent:
    discard p.advance()
    modName = name
    baseName = p.advance().lexeme
  if p.cur.kind == tokLBracket and p.cur.line == p.prevLine:
    discard p.advance()
    var targs = @[p.parseTypeNode()]
    while p.match(tokComma): targs.add(p.parseTypeNode())
    discard p.expect(tokRBracket, "Expected ']' after the type arguments")
    return TypeNode(line: ln, kind: tnNamed, tnModule: modName, tnName: baseName, tnArgs: targs)
  TypeNode(line: ln, kind: tnNamed, tnModule: modName, tnName: baseName)

proc parseTypeNode(p: var Parser): TypeNode =
  let lo = p.pos
  result = p.parseTypeNodeRaw()
  p.stamp(result, lo)

# The '(' at token index `j` follows whitespace and its matching ')' is followed by '=>' (the head of `(x) => ...`).
# CONTRACT(06->07): relies on Token.spBefore. Used by command-call syntax and by the postfix loop of parsePrimary,
# which must not take such a '(' for the arguments of a call.
proc parenIsLambdaHead(p: Parser, j: int): bool =
  if j >= p.toks.len or p.toks[j].kind != tokLParen or not p.toks[j].spBefore: return false
  var depth = 1
  var k = j + 1
  while k < p.toks.len and depth > 0:
    if p.toks[k].kind == tokLParen: inc depth
    elif p.toks[k].kind == tokRParen: dec depth
    inc k
  result = k < p.toks.len and p.toks[k].kind == tokArrow

# A multi-line inline `if` expression: `elif` / `else:` may start the next line, at the same indentation as the `if`
# (`var s = if a: 1` NEWLINE `elif b: 2` NEWLINE `else: 3`) or indented (the lexer then emits an INDENT, and a DEDENT after the
# last branch). Moves to that `elif` / `else` and returns the number of INDENT tokens it passed; otherwise it changes nothing.
# NOTE(design): an inline `if` without `else:` is an error anyway, so looking for the next line can't take a token of an
# enclosing statement.
proc skipToElifElse(p: var Parser): int =
  var j = p.pos
  var ind = 0
  while j < p.toks.len and p.toks[j].kind in {tokNewline, tokIndent}:
    if p.toks[j].kind == tokIndent: inc ind
    inc j
  if j > p.pos and j < p.toks.len and p.toks[j].kind in {tokElif, tokElse}:
    p.pos = j
    return ind
  0

proc parsePrimaryRaw(p: var Parser): Expr =
  let ln = p.cur.line
  let primStart = p.pos          # first token of the postfix chain: the start of a call `r.f(a)` (callLo)
  case p.cur.kind
  of tokInt:
    result = Expr(line: ln, kind: ekInt, intVal: parseInt(p.advance().lexeme))
  of tokFloat:
    result = Expr(line: ln, kind: ekFloat, floatVal: parseFloat(p.advance().lexeme))
  of tokBool:
    result = Expr(line: ln, kind: ekBool, boolVal: p.advance().lexeme == "true")
  of tokStr:
    result = Expr(line: ln, kind: ekStr, strVal: p.advance().lexeme)
  of tokNil:
    discard p.advance()
    result = Expr(line: ln, kind: ekNil)
  of tokBlock:
    discard p.advance()
    var blabel = ""
    if p.cur.kind == tokIdent: blabel = p.advance().lexeme
    discard p.expect(tokColon, "Expected ':' after 'block'")
    return Expr(line: ln, kind: ekBlock, blkLabel: blabel, blkBody: p.parseBlock())
  of tokTry, tokCase:
    # `try:` / `case` used as an expression (Nim: `var x = try: f() except: 0`).
    # Wrapped into a block expression whose only (= tail) statement is that
    # statement; the type checker / VM then use the tail as the block's value.
    return Expr(line: ln, kind: ekBlock, blkLabel: "", blkBody: @[p.parseStmt()])
  of tokFmtStr:
    let raw = p.advance().lexeme
    let parts = parseInterpolatedParts(raw, ln, p.file, keepBashDollar = false, src = p.toks[p.pos - 1])
    result = parts[0]
    for k in 1 ..< parts.len:
      result = Expr(line: ln, span: p.toks[p.pos - 1].span, kind: ekBinary, binOp: "&", binLeft: result, binRight: parts[k])
  of tokShellCode:
    let raw = p.advance().lexeme
    result = Expr(line: ln, kind: ekShell, shMode: smExitCode,
                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = p.toks[p.pos - 1]))
  of tokShellOut:
    let raw = p.advance().lexeme
    result = Expr(line: ln, kind: ekShell, shMode: smOutput,
                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = p.toks[p.pos - 1]))
  of tokShellBoth:
    let raw = p.advance().lexeme
    result = Expr(line: ln, kind: ekShell, shMode: smBoth,
                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = p.toks[p.pos - 1]))
  of tokBangOut:
    let raw = p.advance().lexeme
    result = Expr(line: ln, kind: ekShell, shMode: smOutput,
                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = p.toks[p.pos - 1]))
  of tokBangBoth:
    let raw = p.advance().lexeme
    result = Expr(line: ln, kind: ekShell, shMode: smBoth,
                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = p.toks[p.pos - 1]))
  of tokIf:
    let ifStart = p.pos
    let ifPrev = p.prevLine
    discard p.advance()
    let cond = p.parseExprOrCommand()
    discard p.expect(tokColon, "Expected ':' in inline 'if' expression")
    if p.cur.kind == tokNewline:
      # multi-line `if ...:` / `elif` / `else:` used as an expression:
      # re-parse it as a statement and wrap it into a block expression
      p.pos = ifStart
      p.prevLine = ifPrev
      return Expr(line: ln, kind: ekBlock, blkLabel: "", blkBody: @[p.parseStmt()])
    let tExpr = p.parseExpr()
    result = Expr(line: ln, kind: ekIfExpr, ifeCond: cond, ifeThen: tExpr)
    var tail = result
    var openIndents = p.skipToElifElse()
    while p.cur.kind == tokElif:
      # `if a: x elif b: y else: z` is nested ekIfExpr nodes: the `elif` is the `else` of the one before
      let elifAt = p.pos
      let eln = p.advance().line
      let c2 = p.parseExprOrCommand()
      discard p.expect(tokColon, "Expected ':' after 'elif' condition")
      let t2 = p.parseExpr()
      let node = Expr(line: eln, kind: ekIfExpr, ifeCond: c2, ifeThen: t2)
      p.stamp(node, elifAt)
      tail.ifeElse = node
      tail = node
      openIndents += p.skipToElifElse()
    discard p.expect(tokElse, "Inline 'if' expression requires 'else:'")
    discard p.expect(tokColon, "Expected ':' after 'else'")
    tail.ifeElse = p.parseExpr()
    while openIndents > 0:
      # the DEDENT that closes an indented `elif` / `else:` continuation
      var j = p.pos
      while j < p.toks.len and p.toks[j].kind == tokNewline: inc j
      if j < p.toks.len and p.toks[j].kind == tokDedent:
        p.pos = j + 1
        dec openIndents
      else: break
  of tokIdent:
    if p.cur.lexeme == "fromJson" and p.peek().kind == tokLParen:
      discard p.advance(); discard p.advance()
      let srcExpr = p.parseExpr()
      discard p.expect(tokComma, "Expected ',' before target type in fromJson(str, Type)")
      let tn = p.parseTypeNode()
      discard p.expect(tokRParen)
      result = Expr(line: ln, kind: ekFromJson, fjExpr: srcExpr, fjTypeNode: tn)
    elif p.peek().kind == tokArrow:
      # `x => x * 2`: a lambda with one untyped parameter
      let pname = p.advance().lexeme
      discard p.advance()
      let lamBodyExpr = p.parseExpr()
      result = Expr(line: ln, kind: ekLambda, lamInferRet: true,
                    lamParams: @[ParamDecl(name: pname, typ: nil)],
                    lamBody: @[Stmt(line: ln, span: lamBodyExpr.span, kind: skExpr, exprStmt: lamBodyExpr)])
    else:
      result = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  of tokProc:
    if p.cur.lexeme == "template":
      cfail("ParseError", "'template' can only start a declaration at the beginning of a statement", ln, p.file)
    discard p.advance()
    let params = p.parseParamList()
    var ret = TypeNode(line: ln, kind: tnNamed, tnName: "void")
    if p.match(tokColon): ret = p.parseTypeNode()
    discard p.expect(tokAssign, "Expected '=' in anonymous proc")
    var body: seq[Stmt]
    if p.cur.kind == tokNewline:
      body = p.parseBlock()
    else:
      let e = p.parseExpr()
      body = @[Stmt(line: ln, span: e.span, kind: skExpr, exprStmt: e)]
    result = Expr(line: ln, kind: ekLambda, lamInferRet: false, lamParams: params, lamRet: ret, lamBody: body)
  of tokLParen:
    if p.cur.lexeme == "(;":
      # `( stmt; stmt; value )`: the lexer marks a '(' that holds statements with the lexeme "(;". A block expression that
      # opens no scope (blkNoScope), so the names it declares stay visible after it, as in Nim.
      discard p.advance()
      var body: seq[Stmt]
      while p.cur.kind notin {tokRParen, tokEof}:
        if p.match(tokNewline): continue
        let st = p.parseStmt()
        if st.kind == skDefer:
          cfail("ParseError", "'defer' is not allowed inside a statement-list expression", st.line, p.file)
        body.add(st)
      discard p.expect(tokRParen, "Expected ')' to close the statement list")
      result = Expr(line: ln, kind: ekBlock, blkLabel: "", blkNoScope: true, blkBody: body)
    elif p.isArrowAfterParen():
      let params = p.parseParamList(allowUntyped = true)
      discard p.expect(tokArrow, "Expected '=>' in arrow lambda")
      let bodyExpr = p.parseExpr()
      result = Expr(line: ln, kind: ekLambda, lamInferRet: true, lamParams: params,
                    lamBody: @[Stmt(line: ln, span: bodyExpr.span, kind: skExpr, exprStmt: bodyExpr)])
    else:
      discard p.advance()
      if p.cur.kind == tokIdent and p.peek().kind == tokColon:
        var items: seq[tuple[name: string, val: Expr]]
        while true:
          let fn = p.expect(tokIdent).lexeme
          discard p.expect(tokColon)
          items.add((fn, p.parseExpr()))
          if not p.match(tokComma): break
          if p.cur.kind == tokRParen: break
        discard p.expect(tokRParen)
        result = Expr(line: ln, kind: ekTupleLit, tupItems: items)
      else:
        let first = p.parseExpr()
        if p.match(tokComma):
          var items: seq[tuple[name: string, val: Expr]] = @[("", first)]
          if p.cur.kind != tokRParen:
            while true:
              items.add(("", p.parseExpr()))
              if not p.match(tokComma): break
              if p.cur.kind == tokRParen: break
          discard p.expect(tokRParen)
          result = Expr(line: ln, kind: ekTupleLit, tupItems: items)
        else:
          discard p.expect(tokRParen)
          result = first
  of tokAt, tokLBracket:
    if p.cur.kind == tokAt: discard p.advance()
    discard p.expect(tokLBracket, "Expected '[' for seq literal")
    var items: seq[Expr]
    if not p.match(tokRBracket):
      while true:
        items.add(p.parseExpr())
        if not p.match(tokComma): break
        if p.cur.kind == tokRBracket: break
      discard p.expect(tokRBracket)
    result = Expr(line: ln, kind: ekSeqLit, seqItems: items)
  of tokLBrace:
    if p.cur.lexeme == "{.":
      cfail("ParseError", "A pragma list '{. .}' is only allowed after the name of a proc, var, let, const or type declaration, or after a proc's return type", ln, p.file)
    discard p.advance()
    var pairs: seq[tuple[k: Expr, v: Expr]]
    if p.match(tokRBrace):
      return Expr(line: ln, kind: ekTableLit, tabPairs: pairs)
    if p.cur.kind == tokColon and p.peek().kind == tokRBrace:
      discard p.advance(); discard p.advance()
      return Expr(line: ln, kind: ekTableLit, tabPairs: pairs)
    while true:
      let k = p.parseExpr()
      if pairs.len == 0 and p.cur.kind in {tokComma, tokRBrace}:
        # set literal {a, b, c}: an ekTableLit whose values are nil (the elements are the keys)
        pairs.add((k, Expr(nil)))
        while p.match(tokComma):
          if p.cur.kind == tokRBrace: break
          pairs.add((p.parseExpr(), Expr(nil)))
        break
      discard p.expect(tokColon, "Expected ':' in Table literal {key: val}")
      let v = p.parseExpr()
      pairs.add((k, v))
      if not p.match(tokComma): break
      if p.cur.kind == tokRBrace: break
    discard p.expect(tokRBrace)
    result = Expr(line: ln, kind: ekTableLit, tabPairs: pairs)
  else:
    cfail("ParseError", "Unexpected token '" & p.cur.lexeme & "' in expression", ln, p.file, p.cur.span)

  # Postfix chain: .field, .fromJson(T), [idx], [a..b], (args)
  while true:
    p.stamp(result, primStart)     # every link of the chain: `a`, `a.b`, `a.b(c)`
    if p.match(tokDot):
      let f = p.expect(tokIdent, "Expected field or method name after '.'")
      if f.lexeme == "fromJson" and p.cur.kind == tokLParen:
        let openPos = p.pos
        let openPrev = p.prevLine
        discard p.advance()
        # UFCS `s.fromJson(T)` has a single TypeNode argument; qualified `m.fromJson(s, T)` has `(expr, TypeNode)`.
        var isUfcsType = false
        try:
          let tn = p.parseTypeNode()
          if p.cur.kind == tokRParen:
            discard p.advance()
            result = Expr(line: f.line, kind: ekFromJson, fjExpr: result, fjTypeNode: tn)
            isUfcsType = true
        except NashCompileError:
          discard
        if not isUfcsType:
          p.pos = openPos
          p.prevLine = openPrev
          discard p.advance()
          let srcExpr = p.parseExpr()
          discard p.expect(tokComma, "Expected ',' before target type in fromJson(str, Type)")
          let tn2 = p.parseTypeNode()
          discard p.expect(tokRParen)
          let fj = Expr(line: f.line, kind: ekFromJson, fjExpr: srcExpr, fjTypeNode: tn2)
          result = Expr(line: f.line, kind: ekCall,
                        callTarget: Expr(line: f.line, kind: ekDot, dotTarget: result, dotField: "fromJson"),
                        callArgs: @[fj])
          p.stamp(fj, primStart)
          p.stamp(result.callTarget, primStart)
      else:
        result = Expr(line: f.line, kind: ekDot, dotTarget: result, dotField: f.lexeme)
    elif p.cur.kind == tokLBracket and p.cur.line == p.prevLine:
      let bln = p.advance().line
      let startBack = p.match(tokCaret)
      let first = p.parseExpr(5) # stop before '..' / '..<'
      if p.cur.kind == tokOp and p.cur.lexeme in ["..", "..<"]:
        let isExcl = p.advance().lexeme == "..<"
        let endBack = p.match(tokCaret)
        let second = p.parseExpr(5)
        discard p.expect(tokRBracket)
        result = Expr(line: bln, kind: ekSlice, slTarget: result, slStart: first,
                      slStartBack: startBack, slEnd: second, slEndBack: endBack, slExcl: isExcl)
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
    elif p.cur.kind == tokLParen and p.cur.line == p.prevLine and not p.parenIsLambdaHead(p.pos):
      let cln = p.advance().line
      let argLo = p.pos                  # first token after `(` (callArg)
      var args: seq[Expr]
      var named: seq[tuple[name: string, val: Expr]]
      if not p.match(tokRParen):
        while true:
          if p.cur.kind == tokIdent and p.peek().kind == tokColon:
            let n = p.advance().lexeme
            discard p.expect(tokColon)
            named.add((n, p.parseExpr()))
          elif p.cur.kind == tokIdent and p.peek().kind == tokAssign and p.peek().lexeme == "=":
            # proc call with a named argument:  f(a, key = value)
            let n = p.advance().lexeme
            discard p.advance()
            named.add((n, p.parseExpr()))
          else:
            args.add(p.parseExpr())
          if not p.match(tokComma): break
          if p.cur.kind == tokRParen: break
        discard p.expect(tokRParen)
      result = Expr(line: cln, kind: ekCall, callTarget: result, callArgs: args, callNamed: named,
                    callSrc: p.srcId, callLo: primStart, callHi: p.pos, callArg: argLo)
    else:
      break

proc parsePrimary(p: var Parser): Expr =
  let lo = p.pos
  result = p.parsePrimaryRaw()
  p.stamp(result, lo)

# Precedence of a user-definable operator, decided by its FIRST character (as in Nim); -1 = not an operator.
proc customOpPrec(lex: string): int =
  if lex.len == 0: return -1
  let c = lex[0]
  if c notin {'+', '-', '*', '/', '<', '>', '=', '~', '|', '%', '&', '^', '@', '$', '?'}: return -1
  if lex.len >= 2 and lex[^1] == '=' and c notin {'=', '<', '>'}: return 1     # assignment-like
  case c
  of '$', '^': 8
  of '*', '/', '%': 7
  of '+', '-', '~', '|': 6
  of '&': 5
  of '=', '<', '>': 3
  else: 1

# Operators that may also appear in prefix position (`-x`, `~x`, user-defined `%x` ...).
proc isPrefixOpLexeme(lex: string): bool =
  if lex in ["-", "+", "~"]: return true
  if lex in ["==", "!=", "<", "<=", ">", ">=", "..", "..<", "&", "*", "/", "shl", "shr", "ashr", "xor"]:
    return false
  customOpPrec(lex) >= 0

proc parseUnary(p: var Parser): Expr =
  let ln = p.cur.line
  let lo = p.pos
  if p.cur.kind == tokNot or p.cur.kind == tokDollar or (p.cur.kind == tokOp and isPrefixOpLexeme(p.cur.lexeme)):
    let op = p.advance().lexeme
    # NOTE(design): Nim accepts a command call as the operand of a prefix operator (`not w.endsWith "x"`).
    if p.isCommandCallStart(inOperand = true):
      result = Expr(line: ln, kind: ekUnary, unOp: op, unExpr: p.parseCommandCall())
    else:
      result = Expr(line: ln, kind: ekUnary, unOp: op, unExpr: p.parseUnary())
    p.stamp(result, lo)
    return
  p.parsePrimary()

proc binPrec(t: Token): int =
  case t.kind
  of tokOr: 1
  of tokAnd: 2
  of tokIn, tokNotin, tokOf: 3
  of tokDiv, tokMod: 7
  of tokOp:
    case t.lexeme
    of "==", "!=", "<", "<=", ">", ">=": 3
    of "..", "..<": 4
    of "&": 5
    of "+", "-": 6
    of "*", "/": 7
    of "shl", "shr", "ashr": 7
    of "xor": 1
    else: customOpPrec(t.lexeme)
  of tokCaret: 8
  else: -1

proc parseExpr(p: var Parser, minPrec = 0): Expr =
  let lo = p.pos
  result = p.parseUnary()
  while true:
    let prec = binPrec(p.cur)
    if prec < minPrec: break
    let opTok = p.advance()
    # NOTE(design): as in Nim, a command call may be the right operand (`2 == plusOne 1`, `1 + foo a`); its arguments run to the
    # end of the expression, so `1 + foo 2 + 3` is `1 + foo(2 + 3)`.
    let rhs = if p.isCommandCallStart(inOperand = true): p.parseCommandCall() else: p.parseExpr(prec + 1)
    result = Expr(line: opTok.line, kind: ekBinary, binOp: opTok.lexeme, binLeft: result, binRight: rhs)
    p.stamp(result, lo)

# ---- command-call syntax:  `foo a, b`  ==  `foo(a, b)` ----
# Recognised at the start of a statement, as the right-hand side of `=` / var / let / return / yield / discard, as the condition of
# `if` / `elif` / `while`, as the iterable of `for`, and (rev 73) as the right operand of a binary operator or the operand of a prefix
# operator (`inOperand`). Rule: a dotted name, WHITESPACE, then a token of the same line that can only start an argument.
# `foo (x)` is an ordinary call already; `foo -x` / `foo +x` stay binary operators (write `foo(-x)`).
# CONTRACT(06->07): relies on Token.spBefore, set by tokenize.
# Does the token at index `j` start the first argument of a command call? (whitespace before it, on line `line`,
# and a token that can only start an argument.)
proc startsCommandArg(p: Parser, j: int, line: int, inOperand = false): bool =
  if j >= p.toks.len: return false
  let t = p.toks[j]
  if not t.spBefore or t.line != line: return false
  # Section 25, T11: `f do:` / `r.f do:` / `f x do:`: an identifier `do` directly followed by `:` is the block marker (not an argument).
  if t.kind == tokIdent and t.lexeme == "do" and j + 1 < p.toks.len and p.toks[j + 1].kind == tokColon: return false
  # INVARIANT: in operand position `xs [1]` stays an index (`5 + xs [1]`), as before rev 73.
  if inOperand and t.kind == tokLBracket: return false
  if t.kind == tokLParen:
    # `foo (x) => x + 1`: only when the matching ')' is followed by '=>' (otherwise `foo (x)` is an ordinary call)
    return p.parenIsLambdaHead(j)
  case t.kind
  of tokInt, tokFloat, tokStr, tokFmtStr, tokBool, tokNil, tokIdent, tokShellCode, tokShellOut, tokShellBoth,
     tokNot, tokAt, tokLBracket, tokLBrace, tokDollar:
    result = true
  else:
    result = false

proc isCommandCallStart(p: Parser, inOperand = false): bool =
  if p.cur.kind != tokIdent: return false
  var j = p.pos + 1
  while j + 1 < p.toks.len and p.toks[j].kind == tokDot and p.toks[j + 1].kind == tokIdent:
    j += 2
  result = p.startsCommandArg(j, p.cur.line, inOperand)

# The arguments of a command call (`a, b, name = v` up to the end of the line); `target` is the callee expression.
proc parseCommandArgs(p: var Parser, target: Expr, ln: int, lo: int): Expr =      # `lo`: the first token of the whole call
  let argLo = p.pos                    # the first argument token (callArg)
  var args: seq[Expr]
  var named: seq[tuple[name: string, val: Expr]]
  while true:
    if p.cur.kind == tokIdent and p.peek().kind == tokAssign and p.peek().lexeme == "=":
      # `say "x", level = 2`: a named argument
      let n = p.advance().lexeme
      discard p.advance()
      named.add((n, p.parseExpr()))
    else:
      args.add(p.parseExpr())
    if not p.match(tokComma): break
  result = Expr(line: ln, kind: ekCall, callTarget: target, callArgs: args, callNamed: named,
                callSrc: p.srcId, callLo: lo, callHi: p.pos, callArg: argLo)
  p.stamp(result, lo)

proc parseCommandCall(p: var Parser): Expr =
  let ln = p.cur.line
  let lo = p.pos
  var target = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  p.stamp(target, lo)
  while p.cur.kind == tokDot:
    discard p.advance()
    let f = p.expect(tokIdent, "Expected a method name after '.'")
    target = Expr(line: f.line, kind: ekDot, dotTarget: target, dotField: f.lexeme)
    p.stamp(target, lo)
  result = p.parseCommandArgs(target, ln, lo)

proc parseExprOrCommand(p: var Parser): Expr =
  if p.isCommandCallStart(): return p.parseCommandCall()
  let exprLo = p.pos
  result = p.parseExpr()
  # A method chain on any expression followed by arguments without parentheses: `"a.bak".endsWith ".bak"`,
  # `walkDirRec(d).filter (e) => e.len > 3`, `xs[0].add 5`. Only a plain `.name` result qualifies (not `a.b + c`).
  if result.kind == ekDot and p.startsCommandArg(p.pos, p.prevLine):
    result = p.parseCommandArgs(result, result.line, exprLo)

# An argument of `echo`: a command call is allowed (`echo plusOne 1`, `echo w.startsWith "a"`), but `[` never starts its first
# argument, so `echo xs [1] + 1` is still an index. The arguments of a command call run to the end of the line, as in Nim
# (`echo add3 1, 2, 3` passes all three numbers to add3).
proc parseEchoArg(p: var Parser): Expr =
  if p.isCommandCallStart(inOperand = true): return p.parseCommandCall()
  let exprLo = p.pos
  result = p.parseExpr()
  if result.kind == ekDot and p.startsCommandArg(p.pos, p.prevLine, inOperand = true):
    result = p.parseCommandArgs(result, result.line, exprLo)

# `defer: X` followed by statements S  ==>  `try: S finally: X`  (runs X when the block is left)
proc applyDefers(stmts: seq[Stmt]): seq[Stmt] =
  for i in 0 ..< stmts.len:
    if stmts[i].kind == skDefer:
      let rest = applyDefers(stmts[i + 1 .. ^1])
      result.add(Stmt(line: stmts[i].line, span: stmts[i].span, kind: skTry, tryBody: rest, excVar: "",
                      hasExcept: false, exceptBody: @[], finallyBody: stmts[i].deferBody))
      return
    result.add(stmts[i])

proc parseBlock(p: var Parser): seq[Stmt] =
  if p.match(tokNewline):
    discard p.expect(tokIndent, "Expected indented block")
    while p.cur.kind notin {tokDedent, tokEof}:
      if p.match(tokNewline): continue
      result.add(p.parseStmt())
    discard p.expect(tokDedent, "Expected end of indented block")
  else:
    result.add(p.parseStmt())
  result = applyDefers(result)

proc parseExportMarker(p: var Parser): bool =
  if p.cur.kind == tokOp and p.cur.lexeme == "*":
    discard p.advance()
    return true
  false

# NOTE(design): pragma syntax of roadmap 25 (D10). `inject`, `gensym`, `dirty` get their meaning in round T3; the other names are
# accepted and ignored. `name: value` pragmas are not parsed (a ParseError, as is every unknown name).
const supportedPragmas = ["inject", "gensym", "dirty", "inline", "noinline", "noSideEffect"]

# `{. name, name .}` at the cursor: the names; an empty seq when the cursor is not at `{.`.
proc parsePragmaList(p: var Parser): seq[string] =
  if not (p.cur.kind == tokLBrace and p.cur.lexeme == "{."): return
  discard p.advance()
  while true:
    let nameTok = p.expect(tokIdent, "Expected a pragma name after '{.'")
    if nameTok.lexeme notin supportedPragmas:
      cfail("ParseError", "unsupported pragma '" & nameTok.lexeme & "'", nameTok.line, p.file, nameTok.span)
    result.add(nameTok.lexeme)
    if not p.match(tokComma): break
  if not (p.cur.kind == tokRBrace and p.cur.lexeme == ".}"):
    cfail("ParseError", "Expected ',' or '.}' in a pragma list", p.cur.line, p.file)
  discard p.advance()

proc parseObjFieldList(p: var Parser, exported: var seq[bool]): seq[tuple[name: string, typ: TypeNode]] =
  discard p.expect(tokNewline)
  discard p.expect(tokIndent)
  while p.cur.kind notin {tokDedent, tokEof}:
    if p.match(tokNewline): continue
    if p.match(tokDiscard):
      discard p.match(tokNewline); continue
    var names = @[p.expect(tokIdent, "Expected field name").lexeme]
    var marks = @[p.parseExportMarker()]
    while p.match(tokComma):
      names.add(p.expect(tokIdent).lexeme)
      marks.add(p.parseExportMarker())
    discard p.expect(tokColon)
    let ft = p.parseTypeNode()
    for i, n in names:
      result.add((n, ft))
      exported.add(marks[i])
    discard p.match(tokNewline)
  discard p.expect(tokDedent)

var lastTypeGenerics: seq[string]      # generic parameter names of the type declaration being parsed
var lastTypePragmas: seq[string]       # pragma names of the type declaration being parsed (same hand-over as lastTypeGenerics)

# NOTE(design): `vEnumOrd` stays the member index everywhere; explicit values only change what `ord` / `int` /
# JSON integers report (enumOrdinal in 05). Values are computed here as in Nim: previous + 1, ascending.
proc parseEnumMember(p: var Parser, members: var seq[string], values: var seq[int], explicit: var bool) =
  let ln = p.cur.line
  let name = p.expect(tokIdent, "Expected enum member").lexeme
  var v = if values.len == 0: 0 else: values[^1] + 1
  if p.cur.kind == tokAssign:
    discard p.advance()
    var neg = false
    if p.cur.kind == tokOp and p.cur.lexeme == "-":
      discard p.advance()
      neg = true
    v = parseInt(p.expect(tokInt, "Expected an integer value after '=' for enum member '" & name & "'").lexeme)
    if neg: v = -v
    if values.len > 0 and v <= values[^1]:
      cfail("ParseError", "Enum values must be in ascending order ('" & name & "' = " & $v & ")", ln, p.file)
    explicit = true
  members.add(name)
  values.add(v)

proc parseSingleTypeDeclBody(p: var Parser): Stmt =
  let ln = p.cur.line
  let name = p.expect(tokIdent, "Expected type name").lexeme
  let exported = p.parseExportMarker()
  lastTypeGenerics = @[]
  lastTypePragmas = p.parsePragmaList()
  if p.cur.kind == tokLBracket:
    discard p.advance()
    var gnames = @[p.expect(tokIdent, "Expected generic parameter name").lexeme]
    while p.match(tokComma): gnames.add(p.expect(tokIdent, "Expected generic parameter name").lexeme)
    discard p.expect(tokRBracket, "Expected ']' after the generic parameters")
    lastTypeGenerics = gnames
  discard p.expect(tokAssign, "Expected '=' in type declaration")
  var refDecl = false
  if p.cur.kind == tokIdent and p.cur.lexeme == "ref" and p.peek().kind == tokObject:
    discard p.advance()
    refDecl = true
  if p.match(tokEnum):
    var members: seq[string]
    var values: seq[int]
    var explicit = false
    if p.match(tokNewline):
      discard p.expect(tokIndent)
      while p.cur.kind notin {tokDedent, tokEof}:
        if p.match(tokNewline): continue
        p.parseEnumMember(members, values, explicit)
        discard p.match(tokComma)
      discard p.expect(tokDedent)
    else:
      p.parseEnumMember(members, values, explicit)
      while p.match(tokComma):
        if p.cur.kind == tokNewline: break
        p.parseEnumMember(members, values, explicit)
      discard p.match(tokNewline)
    return Stmt(line: ln, kind: skTypeDecl, tdName: name, tdExported: exported,
                tdBody: TypeNode(line: ln, kind: tnEnum, tnEnumMembers: members,
                                 tnEnumValues: (if explicit: values else: @[])))

  if p.match(tokObject):
    var parentName = ""
    if p.match(tokOf):
      parentName = p.expect(tokIdent, "Expected parent type name after 'of'").lexeme
      if not (p.cur.kind == tokNewline and p.peek().kind == tokIndent):
        # `type MyError = object of CatchableError` with no fields
        discard p.match(tokNewline)
        return Stmt(line: ln, kind: skTypeDecl, tdName: name, tdExported: exported,
                    tdBody: TypeNode(line: ln, kind: tnObject, isRef: refDecl, tnParent: parentName,
                                     tnCommonFields: @[], tnCommonExported: @[],
                                     tnDiscName: "", tnDiscType: nil, tnBranches: @[]))
    discard p.expect(tokNewline)
    discard p.expect(tokIndent)
    var
      common: seq[tuple[name: string, typ: TypeNode]]
      commonExported: seq[bool]
      discName = ""
      discType: TypeNode = nil
      branches: seq[ObjBranchSyntax]
    while p.cur.kind notin {tokDedent, tokEof}:
      if p.match(tokNewline): continue
      if p.match(tokDiscard):
        discard p.match(tokNewline); continue
      if p.match(tokCase):
        if discName.len > 0:
          cfail("ParseError", "Only one 'case' section supported per object", p.cur.line, p.file)
        discName = p.expect(tokIdent, "Expected discriminator field name").lexeme
        discard p.expect(tokColon)
        discType = p.parseTypeNode()
        discard p.match(tokColon)
        discard p.expect(tokNewline)
        let indentedCase = p.match(tokIndent)
        while true:
          while p.match(tokNewline): discard
          if p.match(tokOf):
            var tags: seq[string]
            while true:
              let tk = p.advance()
              if tk.kind notin {tokIdent, tokInt, tokBool}:
                cfail("ParseError", "Expected enum/int/bool literal in 'of' branch", tk.line, p.file)
              tags.add(tk.lexeme)
              if not p.match(tokComma): break
            discard p.expect(tokColon)
            var branchExported: seq[bool]
            let branchFields = p.parseObjFieldList(branchExported)
            branches.add(ObjBranchSyntax(tags: tags, isElse: false, fields: branchFields,
                                         fieldsExported: branchExported))
          elif p.match(tokElse):
            discard p.expect(tokColon)
            var branchExported: seq[bool]
            let branchFields = p.parseObjFieldList(branchExported)
            branches.add(ObjBranchSyntax(tags: @[], isElse: true, fields: branchFields,
                                         fieldsExported: branchExported))
          else:
            break
        if indentedCase: discard p.expect(tokDedent)
      else:
        var names = @[p.expect(tokIdent, "Expected field name").lexeme]
        var marks = @[p.parseExportMarker()]
        while p.match(tokComma):
          names.add(p.expect(tokIdent).lexeme)
          marks.add(p.parseExportMarker())
        discard p.expect(tokColon)
        let ft = p.parseTypeNode()
        for i, n in names:
          common.add((n, ft))
          commonExported.add(marks[i])
        discard p.match(tokNewline)
    discard p.expect(tokDedent)
    return Stmt(line: ln, kind: skTypeDecl, tdName: name, tdExported: exported,
                tdBody: TypeNode(line: ln, kind: tnObject, isRef: refDecl, tnParent: parentName,
                                 tnCommonFields: common, tnCommonExported: commonExported,
                                 tnDiscName: discName, tnDiscType: discType, tnBranches: branches))

  let tn = p.parseTypeNode()
  discard p.match(tokNewline)
  Stmt(line: ln, kind: skTypeDecl, tdName: name, tdExported: exported, tdBody: tn)

# Section 25, T4 / T11 (+ rev 170): a trailing `:` / `do:` + block after a call or a bare / dotted name. `lo` is the first token
# of `lhs`. Returns `lhs` unchanged when no block follows.
proc attachTrailingBlock(p: var Parser, lhs: Expr, lo: int): Expr =
  result = lhs
  let isDoBlock = p.cur.kind == tokIdent and p.cur.lexeme == "do" and p.peek().kind == tokColon
  if not isDoBlock and p.cur.kind != tokColon: return
  if lhs.kind notin {ekCall, ekIdent, ekDot}:
    if isDoBlock:
      cfail("ParseError", "'do:' must follow a call on the same line (`f(x) do:` or `f x do:`)", lhs.line, p.file)
    return
  if lhs.kind in {ekIdent, ekDot}:
    let endHead = p.pos
    result = Expr(line: lhs.line, kind: ekCall, callTarget: lhs, callSrc: p.srcId,
                  callLo: lo, callHi: endHead, callArg: endHead)
  if isDoBlock: discard p.advance()  # 'do'
  discard p.advance()              # ':'
  let blkLo = p.pos
  discard p.parseBlock()           # validates syntax and advances past the closing DEDENT (or the single statement's newline)
  result.callBlkLo = blkLo
  result.callBlkHi = p.pos
  p.stamp(result, lo)

# The value after `=`, `return`, `yield` or `discard`: an expression or command call, optionally with a trailing block (as in Nim).
# NOT used for `if` / `while` / `for` headers, where the `:` belongs to the statement.
proc parseValue(p: var Parser): Expr =
  let lo = p.pos
  let e = p.parseExprOrCommand()
  result = p.attachTrailingBlock(e, lo)

proc parseSingleVarRaw(p: var Parser, isLet: bool): Stmt =
  let ln = p.cur.line
  var names: seq[string]
  if p.match(tokLParen):
    names.add(p.expect(tokIdent).lexeme)
    while p.match(tokComma): names.add(p.expect(tokIdent).lexeme)
    discard p.expect(tokRParen)
    discard p.expect(tokAssign, "Expected '=' after tuple unpacking")
    let init = p.parseValue()
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skVar, varIsLet: isLet, varNames: names, varInit: init)

  var nameSpans = @[p.cur.span]
  names.add(p.expect(tokIdent, "Expected variable name").lexeme)
  var marks = @[p.parseExportMarker()]
  var prags = @[p.parsePragmaList()]
  # CONTRACT(multi-var): `var a, b, c: int [= v]` / `var a, b = v` (Nim). The `: type` / `= value` tail is parsed
  # again for every name (parser position reset to `tailPos`), so each name gets its OWN TypeNode / Expr tree:
  # the checker rewrites Expr nodes in place (6.2), sharing one tree between two statements would be unsafe, and
  # Nim also evaluates the value once per name. Several names -> one `skGroup` of single-name `skVar` statements
  # (like the indented `var` block); `varNames.len > 1` stays reserved for tuple unpacking `var (a, b) = t` above.
  while p.match(tokComma):
    nameSpans.add(p.cur.span)
    names.add(p.expect(tokIdent, "Expected variable name after ','").lexeme)
    marks.add(p.parseExportMarker())
    prags.add(p.parsePragmaList())
  let tailPos = p.pos
  var decls: seq[Stmt]
  for i, nm in names:
    if i > 0: p.pos = tailPos
    var tn: TypeNode = nil
    var init: Expr = nil
    if p.match(tokColon): tn = p.parseTypeNode()
    if p.match(tokAssign): init = p.parseValue()
    if tn.isNil and init.isNil:
      cfail("ParseError", "Variable declaration requires a type or '= value'", ln, p.file)
    decls.add(Stmt(line: ln, nameSpan: nameSpans[i], kind: skVar, varIsLet: isLet, varNames: @[nm], varExported: @[marks[i]],
                   varType: tn, varInit: init, varPragmas: prags[i]))
  discard p.match(tokNewline)
  if decls.len == 1: return decls[0]
  Stmt(line: ln, kind: skGroup, grpStmts: decls)

proc parseSingleVar(p: var Parser, isLet: bool): Stmt =
  let lo = p.pos
  result = p.parseSingleVarRaw(isLet)
  p.stamp(result, lo)
  if result.kind == skGroup:        # `var a, b: int`: the declarations share the range of the whole line
    for d in result.grpStmts: p.stamp(d, lo)

# `Name` or `mod.Name` after `except`; the checker (11) rewrites the qualified form to the plain type name.
proc parseExcTypeTail(p: var Parser, first: string): string =
  result = first
  if p.cur.kind == tokDot:
    discard p.advance()
    result.add("." & p.expect(tokIdent, "Expected exception type after '.'").lexeme)

proc parseImportItem(p: var Parser): string =
  if p.cur.kind == tokStr: return p.advance().lexeme
  result = p.expect(tokIdent, "Expected module name or path after 'import'").lexeme
  while p.cur.kind == tokOp and p.cur.lexeme == "/":
    discard p.advance()
    result.add("/" & p.expect(tokIdent, "Expected module name after '/'").lexeme)

# One `path [as alias]` of an import-family statement (19.3).
proc parseImportPathAlias(p: var Parser): ImportItem =
  result.path = p.parseImportItem()
  if p.cur.kind == tokIdent and p.cur.lexeme == "as":
    discard p.advance()
    result.alias = p.expect(tokIdent, "Expected module alias after 'as'").lexeme

proc parseImportNames(p: var Parser, after: string): seq[string] =
  result.add(p.expect(tokIdent, "Expected symbol name after '" & after & "'").lexeme)
  while p.match(tokComma):
    result.add(p.expect(tokIdent, "Expected symbol name after ','").lexeme)

proc parseSingleTypeDecl(p: var Parser): Stmt =
  let lo = p.pos
  let nameSpan = p.cur.span
  result = p.parseSingleTypeDeclBody()
  result.nameSpan = nameSpan
  p.stamp(result, lo)
  result.tdGenericParams = lastTypeGenerics
  lastTypeGenerics = @[]
  result.tdPragmas = lastTypePragmas
  lastTypePragmas = @[]

var genericSources: seq[seq[Token]]    # token slices of generic proc declarations (re-parsed per instantiation)
# Section 25 (D3, F3): the tokens of a template body, from the first token after `=` up to the end of the body (the newline / dedent that
# ends it). `Stmt.procTemplateId` indexes it. T2b parses and substitutes these tokens at each call site.
var templateSources: seq[seq[Token]]

var forTmpCounter = 0

# One loop target: a name, or a (possibly nested) tuple pattern like `(a, (b, c))`.
# A pattern becomes a hidden loop variable plus `let (a, ...) = <hidden>` statements that are
# added to `unpack` (they are placed at the top of the loop body).
proc parseForTarget(p: var Parser, unpack: var seq[Stmt]): string =
  if p.cur.kind != tokLParen:
    let name = p.expect(tokIdent, "Expected loop variable").lexeme
    discard p.parsePragmaList()      # `for it {.inject.} in xs`: read by the template hygiene scan (10) from the tokens
    return name
  let ln = p.cur.line
  let lo = p.pos
  discard p.advance()
  var names: seq[string]
  var subUnpack: seq[Stmt]
  names.add(p.parseForTarget(subUnpack))
  while p.match(tokComma): names.add(p.parseForTarget(subUnpack))
  discard p.expect(tokRParen, "Expected ')' to close the loop pattern")
  inc forTmpCounter
  let tmp = "_for_t" & $forTmpCounter
  unpack.add(Stmt(line: ln, span: p.spanFrom(lo), kind: skVar, varIsLet: true, varNames: names,
                  varInit: Expr(line: ln, kind: ekIdent, identName: tmp)))
  for sub in subUnpack: unpack.add(sub)
  return tmp

proc parseStmtRaw(p: var Parser): Stmt =
  while p.match(tokNewline): discard
  let ln = p.cur.line
  # RULE(section 22, D6 / D9): `when isMainModule:` is the ONLY use of `when`, recognised by its exact token sequence at the start
  # of a statement; any other statement that starts with the identifier `when` (`var when = 1`, `when = 2`) is parsed as before.
  # The body is a plain skGroup (no new scope) flagged for 11, which empties it in a module that is not the main program.
  if p.cur.kind == tokIdent and p.cur.lexeme == "when" and p.peek(1).kind == tokIdent and
     p.peek(1).lexeme == "isMainModule" and p.peek(2).kind == tokColon:
    discard p.advance(); discard p.advance(); discard p.advance()
    return Stmt(line: ln, kind: skGroup, grpStmts: p.parseBlock(), whenMain: true)
  case p.cur.kind
  of tokBangOut:
    let raw = p.advance().lexeme
    let bang = p.toks[p.pos - 1]
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skExpr, exprStmt: Expr(line: ln, span: bang.span, kind: ekShell, shMode: smExitCode,
                shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = bang)))
  of tokBangBoth:
    let raw = p.advance().lexeme
    let bang = p.toks[p.pos - 1]
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skExpr, exprStmt: Expr(line: ln, span: bang.span, kind: ekShell, shMode: smBoth,
                shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = bang)))
  of tokImport:
    # NOTE(design): `from`/`include`/`export` share tokImport (R9); the lexeme tells them apart.
    let kw = p.advance().lexeme
    var items: seq[ImportItem]
    if kw == "include":
      # `include a, "b/c"`: textual inclusion, one item (kind 4) per file; no alias
      items.add(ImportItem(path: p.parseImportItem(), kind: 4))
      while p.match(tokComma):
        items.add(ImportItem(path: p.parseImportItem(), kind: 4))
      if p.cur.kind == tokIdent and p.cur.lexeme == "as":
        cfail("ParseError", "'include' does not accept 'as'", p.cur.line, p.file)
    elif kw == "export":
      # `export M [except a, b]` or `export M, N`: re-export of imported modules (kind 5); no alias
      items.add(ImportItem(path: p.parseImportItem(), kind: 5))
      if p.match(tokExcept):
        items[0].names = p.parseImportNames("except")
      else:
        while p.match(tokComma):
          items.add(ImportItem(path: p.parseImportItem(), kind: 5))
        if p.cur.kind == tokExcept:
          cfail("ParseError", "'except' after 'export' needs a single module", p.cur.line, p.file)
      if p.cur.kind == tokIdent and p.cur.lexeme == "as":
        cfail("ParseError", "'export' does not accept 'as'", p.cur.line, p.file)
    elif kw == "from":
      var item = p.parseImportPathAlias()
      if p.cur.kind != tokImport or p.cur.lexeme != "import":
        cfail("ParseError", "Expected 'import' after 'from " & item.path & "'", p.cur.line, p.file)
      discard p.advance()
      if p.match(tokNil):
        item.kind = 3
      else:
        item.kind = 2
        item.names = p.parseImportNames("import")
      items.add(item)
    else:
      items.add(p.parseImportPathAlias())
      if p.match(tokExcept):
        items[0].kind = 1
        items[0].names = p.parseImportNames("except")
      else:
        while p.match(tokComma):
          items.add(p.parseImportPathAlias())
        if p.cur.kind == tokExcept:
          cfail("ParseError", "'except' after 'import' needs a single module", p.cur.line, p.file)
    discard p.match(tokNewline)
    var paths: seq[string]
    for it in items: paths.add(it.path)
    return Stmt(line: ln, kind: skImport, impRawPaths: paths, impItems: items)

  of tokVar, tokLet, tokConst:
    let isLet = p.advance().kind in {tokLet, tokConst}
    if p.match(tokNewline):
      discard p.expect(tokIndent)
      var list: seq[Stmt]
      while p.cur.kind notin {tokDedent, tokEof}:
        if p.match(tokNewline): continue
        list.add(p.parseSingleVar(isLet))
      discard p.expect(tokDedent)
      return Stmt(line: ln, kind: skGroup, grpStmts: list)
    return p.parseSingleVar(isLet)

  of tokType:
    discard p.advance()
    if p.match(tokNewline):
      discard p.expect(tokIndent)
      var list: seq[Stmt]
      while p.cur.kind notin {tokDedent, tokEof}:
        if p.match(tokNewline): continue
        list.add(p.parseSingleTypeDecl())
      discard p.expect(tokDedent)
      return Stmt(line: ln, kind: skGroup, grpStmts: list)
    return p.parseSingleTypeDecl()

  of tokEcho:
    discard p.advance()
    var args: seq[Expr]
    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      args.add(p.parseEchoArg())
      while p.match(tokComma): args.add(p.parseEchoArg())
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skEcho, echoArgs: args)

  of tokIf:
    discard p.advance()
    var branches: seq[tuple[cond: Expr, body: seq[Stmt]]]
    var elseBody: seq[Stmt]
    let c0 = p.parseExprOrCommand()
    discard p.expect(tokColon, "Expected ':' after 'if' condition")
    branches.add((c0, p.parseBlock()))
    while true:
      while p.match(tokNewline): discard
      if p.match(tokElif):
        let ec = p.parseExprOrCommand()
        discard p.expect(tokColon, "Expected ':' after 'elif' condition")
        branches.add((ec, p.parseBlock()))
      elif p.match(tokElse):
        discard p.expect(tokColon, "Expected ':' after 'else'")
        elseBody = p.parseBlock()
        break
      else: break
    return Stmt(line: ln, kind: skIf, ifBranches: branches, ifElse: elseBody)

  of tokWhile:
    discard p.advance()
    let cond = p.parseExprOrCommand()
    discard p.expect(tokColon, "Expected ':' after 'while' condition")
    return Stmt(line: ln, kind: skWhile, whileCond: cond, whileBody: p.parseBlock())

  of tokFor:
    discard p.advance()
    var unpack: seq[Stmt]
    var vars = @[p.parseForTarget(unpack)]
    while p.match(tokComma):
      vars.add(p.parseForTarget(unpack))
    discard p.expect(tokIn, "Expected 'in' in 'for' loop")
    let iter = p.parseExprOrCommand()
    discard p.expect(tokColon, "Expected ':' after 'for' header")
    let loopBody = unpack & p.parseBlock()
    return Stmt(line: ln, kind: skFor, forVars: vars, forIter: iter, forBody: loopBody)

  of tokCase:
    discard p.advance()
    let target = p.parseExpr()
    discard p.match(tokColon)
    discard p.expect(tokNewline)
    let indented = p.match(tokIndent)
    var branches: seq[tuple[pats: seq[CasePattern], body: seq[Stmt]]]
    var elseBody: seq[Stmt]
    while true:
      while p.match(tokNewline): discard
      if p.match(tokOf):
        var pats: seq[CasePattern]
        while true:
          let v1 = p.parseExpr(5)
          if p.cur.kind == tokOp and p.cur.lexeme == "..":
            discard p.advance()
            pats.add(CasePattern(isRange: true, val: v1, hiVal: p.parseExpr(5)))
          else:
            pats.add(CasePattern(isRange: false, val: v1))
          if not p.match(tokComma): break
        discard p.expect(tokColon, "Expected ':' after 'of' pattern")
        branches.add((pats, p.parseBlock()))
      elif p.match(tokElse):
        discard p.expect(tokColon, "Expected ':' after 'else'")
        elseBody = p.parseBlock()
        break
      else: break
    if indented: discard p.expect(tokDedent)
    return Stmt(line: ln, kind: skCase, caseExpr: target, caseBranches: branches, caseElse: elseBody)

  of tokTry:
    discard p.advance()
    discard p.expect(tokColon, "Expected ':' after 'try'")
    let tBody = p.parseBlock()
    var hasExc = false
    var excVar = ""
    var eBody: seq[Stmt]
    var fBody: seq[Stmt]
    while p.match(tokNewline): discard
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
          bTypes.add(p.parseExcTypeTail(first))
          while p.match(tokComma):
            bTypes.add(p.parseExcTypeTail(p.expect(tokIdent, "Expected exception type").lexeme))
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
    if p.match(tokFinally):
      discard p.expect(tokColon, "Expected ':' after 'finally'")
      fBody = p.parseBlock()
    if not hasExc and fBody.len == 0:
      cfail("ParseError", "'try' requires 'except' or 'finally'", ln, p.file)
    return Stmt(line: ln, kind: skTry, tryBody: tBody, excVar: excVar,
                hasExcept: hasExc, exceptBody: eBody, finallyBody: fBody,
                excTypes: eTypes, excMore: eMore)

  of tokRaise:
    discard p.advance()
    var e: Expr = nil                          # bare `raise` re-raises the current exception
    if p.cur.kind notin {tokNewline, tokDedent, tokEof}:
      e = p.parseExpr()
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skRaise, raiseExpr: e)

  of tokProc:
    let procStartPos = p.pos
    let isIterDecl = p.cur.lexeme == "iterator"
    let isFuncDecl = p.cur.lexeme == "func"
    let isConvDecl = p.cur.lexeme == "converter"
    let isTmplDecl = p.cur.lexeme == "template"
    discard p.advance()
    if isTmplDecl and p.cur.kind in {tokOp, tokDollar, tokCaret}:
      cfail("ParseError", "template operators are not supported yet", ln, p.file)
    let nameSpan = p.cur.span
    let name = (if p.cur.kind in {tokOp, tokDollar, tokCaret}: p.advance().lexeme
                else: p.expect(tokIdent, (if isIterDecl: "Expected iterator name" elif isTmplDecl: "Expected template name" else: "Expected proc name")).lexeme)
    let exported = p.parseExportMarker()
    var gNames: seq[string]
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
    # T7 (D14): the names of a generic template go to `procTmplGenerics`; `procGenericNames` stays empty (11, 15, 21 read it as "a generic
    # proc, not code") and no `genericSources` entry is made. T9 (D16): a constraint (`[T: SomeInteger]`, `[T: A | B]`) goes to
    # `procTmplConstraints` (checked by 10 once T is known); it is stored only when at least one name has one.
    var tmplGen: seq[string]
    var tmplCons: seq[seq[string]]
    if isTmplDecl and gNames.len > 0:
      var anyCons = false
      for i in 0 ..< gNames.len:
        if i < gCons.len and gCons[i].len > 0: anyCons = true
        for j in 0 ..< i:
          if gNames[j] == gNames[i]:
            cfail("ParseError", "Duplicate generic parameter '" & gNames[i] & "' in template '" & name & "'", ln, p.file)
      tmplGen = gNames
      if anyCons: tmplCons = gCons
      gNames = @[]
      gCons = @[]
    # `template f = ...` and `template f: untyped = ...` have no parameter list (D4)
    let params = (if isTmplDecl and p.cur.kind != tokLParen: newSeq[ParamDecl]() else: p.parseParamList())
    if isTmplDecl:
      for i in 1 ..< params.len:
        for j in 0 ..< i:
          if params[i].name == params[j].name:
            cfail("ParseError", "Duplicate parameter '" & params[i].name & "' in template '" & name & "'", ln, p.file)
    # T10 (D17, section 25): `varargs[untyped]` takes every remaining argument of a call as one comma list. It must be the last
    # parameter (an `untyped` block parameter may follow it); any other element type is "not supported yet".
    if isTmplDecl:
      for i in 0 ..< params.len:
        let pt = params[i].typ
        if not pt.isNil and pt.kind == tnNamed and pt.tnModule.len == 0 and pt.tnName == "varargs":
          if pt.tnArgs.len != 1:
            cfail("ParseError", "template '" & name & "': 'varargs' needs an element type: varargs[untyped]", ln, p.file)
          let el = pt.tnArgs[0]
          let elName = (if el.kind == tnNamed and el.tnModule.len == 0 and el.tnArgs.len == 0: el.tnName else: "...")
          if elName != "untyped":
            cfail("ParseError", "template '" & name & "': varargs[" & elName & "] is not supported yet (only varargs[untyped])", ln, p.file)
          if params[i].defaultSrc.len > 0 or params[i].isVar:
            cfail("ParseError", "template '" & name & "': the varargs parameter '" & params[i].name & "' cannot have a default value or be 'var'", ln, p.file)
          var lastOk = i == params.len - 1
          if i == params.len - 2:
            let lt = params[i + 1].typ
            lastOk = lt.isNil or (lt.kind == tnNamed and lt.tnModule.len == 0 and lt.tnArgs.len == 0 and lt.tnName == "untyped")
          if not lastOk:
            cfail("ParseError", "template '" & name & "': the varargs parameter '" & params[i].name & "' must be the last parameter (only an untyped block parameter may follow it)", ln, p.file)
    var ret = TypeNode(line: ln, kind: tnNamed, tnName: "void")
    if p.match(tokColon): ret = p.parseTypeNode()
    let procPragmas = p.parsePragmaList()
    discard p.expect(tokAssign, "Expected '=' before proc body")
    let bodyStartPos = p.pos
    var body: seq[Stmt]
    var procDoc = ""
    if p.cur.kind == tokNewline:
      body = p.parseBlock()
      # RULE(doc string, rev 71; shown by `?name`, 21): a plain string literal (`"..."`, `'...'`, a triple-quoted string, `r"..."`; an
      # interpolated `fmt"..."` / `&"..."` is another token and never matches) that is the whole FIRST statement of a block body
      # is the doc when more statements follow OR the proc returns void. With more statements it is removed from the body (no run
      # time cost); as the only statement of a void proc it stays (an empty body is never produced). As the only statement of a
      # value-returning proc it is the result, and a one-line body (`proc f() = "x"`, the `else` branch) is never a doc.
      if body.len > 0 and body[0].kind == skExpr and body[0].exprStmt.kind == ekStr and
         (body.len > 1 or (ret.kind == tnNamed and ret.tnName == "void")):
        procDoc = cleanDocString(body[0].exprStmt.strVal)
        if body.len > 1: body.delete(0)
    else:
      body = @[p.parseStmt()]      # parseStmt consumes the line end itself (same as parseBlock's one-line form)
    var genId = 0
    if gNames.len > 0:
      genId = genericSources.len
      genericSources.add(p.toks[procStartPos ..< p.pos])
    var tmplId = 0
    if isTmplDecl:
      tmplId = templateSources.len
      templateSources.add(p.toks[bodyStartPos ..< p.pos])
      # RULE(roadmap 28): a node made from a template body has no range (it belongs to the call); arguments keep theirs.
      for t in templateSources[tmplId].mitems:
        t.span = Span()
        t.inner = nil
    return Stmt(line: ln, nameSpan: nameSpan, kind: skProc, procName: name, procExported: exported,
                procParams: params, procRet: ret, procBody: body,
                procIsIter: isIterDecl, procIsFunc: isFuncDecl, procIsConv: isConvDecl,
                procGenericNames: gNames, procGenericConstraints: gCons, procGenericId: genId,
                procDoc: procDoc, procPragmas: procPragmas,
                procIsTemplate: isTmplDecl, procTemplateDirty: (isTmplDecl and "dirty" in procPragmas),
                procTemplateId: tmplId, procTmplGenerics: tmplGen, procTmplConstraints: tmplCons)

  of tokReturn:
    let isYield = p.cur.lexeme == "yield"
    discard p.advance()
    var e: Expr = nil
    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      e = p.parseValue()
    elif isYield:
      cfail("ParseError", "'yield' requires a value", ln, p.file)
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skReturn, retExpr: e, retIsYield: isYield)

  of tokBreak:
    discard p.advance()
    var breakLbl = ""
    if p.cur.kind == tokIdent: breakLbl = p.advance().lexeme
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skBreak, breakLabel: breakLbl)
  of tokDefer:
    discard p.advance()
    discard p.expect(tokColon, "Expected ':' after 'defer'")
    return Stmt(line: ln, kind: skDefer, deferBody: p.parseBlock())
  of tokBlock:
    discard p.advance()
    var blockLbl = ""
    if p.cur.kind == tokIdent: blockLbl = p.advance().lexeme
    discard p.expect(tokColon, "Expected ':' after 'block'")
    return Stmt(line: ln, kind: skBlock, blockLabel: blockLbl, blockBody: p.parseBlock())
  of tokContinue:
    discard p.advance(); discard p.match(tokNewline)
    return Stmt(line: ln, kind: skContinue)
  of tokDiscard:
    discard p.advance()
    var discardArg: Expr = nil
    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      discardArg = p.parseValue()
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skDiscard, discardExpr: discardArg)

  else:
    # Section 25, T11: `do` is a contextual word (still an ordinary identifier everywhere else), so a statement that STARTS with `do:`
    # (a stray marker on its own line, or the rest of `let x = f(1) do:`) is a clear error instead of a call of a name `do`.
    if p.cur.kind == tokIdent and p.cur.lexeme == "do" and p.peek().kind == tokColon:
      cfail("ParseError", "'do:' must follow a call on the same line (`f(x) do:` or `f x do:`)", ln, p.file)
    let stmtLo = p.pos
    var lhs = p.parseExprOrCommand()
    if p.cur.kind == tokAssign:
      let op = p.advance().lexeme
      let rhs = p.parseValue()
      discard p.match(tokNewline)
      return Stmt(line: ln, kind: skAssign, asgnTarget: lhs, asgnOp: op, asgnVal: rhs)
    # Section 25, T4 (F9) / T11 (D18): `foo x:`, `foo(x):`, `r.foo:`, `f(x) do:` ... Because imports are checked after parsing (F12),
    # the parser records the block span on `ekCall` and the checker (10) rejects a non-template callee.
    lhs = p.attachTrailingBlock(lhs, stmtLo)
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skExpr, exprStmt: lhs)

proc parseStmt(p: var Parser): Stmt =
  while p.match(tokNewline): discard
  let lo = p.pos
  result = p.parseStmtRaw()
  p.stamp(result, lo)

# A fresh AST of a generic proc declaration (every instantiation is type-checked on its own copy).
proc reparseGeneric(id: int, file: string): Stmt =
  var toks = genericSources[id]
  toks.add(Token(kind: tokEof, line: toks[^1].line, span: toks[^1].span))
  var p2 = Parser(toks: toks, pos: 0, file: file, srcId: reserveSrc())
  result = p2.parseStmt()
  srcTokens[p2.srcId] = move(p2.toks)

proc parseProgram(src: string, file = ""): seq[Stmt] =
  var p = Parser(toks: tokenize(src, file), pos: 0, file: file, srcId: reserveSrc())
  while p.cur.kind != tokEof:
    if p.match(tokNewline): continue
    result.add(p.parseStmt())
  srcTokens[p.srcId] = move(p.toks)
  result = applyDefers(result)

# Error recovery for the language server (roadmap 28, L2). `parseProgram` keeps failing at the first error.
type ParseDiag = tuple[file: string, line: int, span: Span, msg: string]

# Skips to the next token that starts a line in column 1 and can begin a statement. Always moves past `start`.
proc resyncTopLevel(p: var Parser, start: int) =
  let startLine = p.toks[start].span.sLine
  while p.cur.kind != tokEof:
    if p.pos > start and p.cur.span.sCol == 1 and p.cur.span.sLine > startLine and
       p.cur.kind notin {tokNewline, tokIndent, tokDedent, tokElif, tokElse, tokExcept, tokFinally, tokOf,
                         tokRParen, tokRBracket, tokRBrace}:
      return
    discard p.advance()

# The name a statement starting at token `i` would declare ("" when there is none).
proc declaredNameAt(p: Parser, i: int): string =
  var j = i
  let t = p.toks[i]
  if t.kind in {tokVar, tokLet, tokConst, tokProc, tokType} or
     (t.kind == tokIdent and t.lexeme in ["func", "iterator", "converter", "template"]):
    inc j
    while j < p.toks.len - 1 and p.toks[j].kind in {tokNewline, tokIndent}: inc j
    if p.toks[j].kind == tokIdent: return p.toks[j].lexeme

# A LexerError is still raised: without tokens there is nothing to resume from.
proc parseProgramRecover(src, file: string, errs: var seq[ParseDiag], dropped: var seq[string],
                         maxErrs: int): seq[Stmt] =
  var p = Parser(toks: tokenize(src, file), pos: 0, file: file, srcId: reserveSrc())
  while p.cur.kind != tokEof and errs.len < maxErrs:
    if p.cur.kind in {tokNewline, tokDedent}:
      discard p.advance()
      continue
    let start = p.pos
    try:
      result.add(p.parseStmt())
    except NashCompileError as e:
      errs.add((e.file, e.line, e.span, e.msg))
      let name = p.declaredNameAt(start)
      if name.len > 0: dropped.add(name)
      p.resyncTopLevel(start)
  srcTokens[p.srcId] = move(p.toks)
  result = applyDefers(result)

# CONTRACT(07->10): section 25, T2b (template expansion, 10). Both procs parse a token list that the checker built (the argument of a
# template call, or the body of a template with the arguments pasted in). The tokens become a stream of `srcTokens` of their own, so
# a call inside keeps a valid span and a nested template call can be expanded. Every error points at `line`, the line of the call.
proc parseExprTokens(toks: seq[Token], file: string, line: int): Expr =
  var ts = toks
  ts.add(Token(kind: tokEof, line: line))
  var p = Parser(toks: ts, pos: 0, file: file, srcId: reserveSrc())
  result = p.parseExpr()
  let stray = p.cur.kind != tokEof
  let strayLex = p.cur.lexeme
  let straySpan = p.cur.span
  srcTokens[p.srcId] = move(p.toks)
  if stray: cfail("ParseError", "Unexpected token '" & strayLex & "' in a template argument", line, file, straySpan)

proc parseStmtsTokens(toks: seq[Token], file: string, line: int): seq[Stmt] =
  var ts = toks
  ts.add(Token(kind: tokEof, line: line))
  var p = Parser(toks: ts, pos: 0, file: file, srcId: reserveSrc())
  while p.cur.kind != tokEof:
    if p.match(tokNewline): continue
    result.add(p.parseStmt())
  srcTokens[p.srcId] = move(p.toks)
  result = applyDefers(result)

