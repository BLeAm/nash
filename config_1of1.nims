This is a consolidated file that combines the contents of multiple files into one for easier sharing/sending. 
Each file's content separated by a #=========== (filename) ======== comment.

#branch: dev-import_namespace
#hash:70b442f

#files: src/07_parser.nim, src/08_typechecker_core.nim, src/11_typechecker_stmt.nim, src/15_vm_exec.nim

#========== begin - src/07_parser.nim ============
# ==============================================================================
# 5. Parser (Nim Scripting Grammar + Slicing + Arrow Lambdas + Try/Import)
# ==============================================================================
type
  Parser = object
    toks: seq[Token]
    pos: int
    prevLine: int
    file: string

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

proc expect(p: var Parser, k: TokKind, msg = ""): Token =
  if p.cur.kind != k:
    let m = if msg.len > 0: msg else: "Expected " & $k & ", got '" & p.cur.lexeme & "'"
    cfail("ParseError", m, p.cur.line, p.file)
  p.advance()

proc parseExpr(p: var Parser, minPrec = 0): Expr
proc parseStmt(p: var Parser): Stmt
proc parseBlock(p: var Parser): seq[Stmt]
proc parseTypeNode(p: var Parser): TypeNode

proc parseInterpolatedParts(raw: string, line: int, file: string, keepBashDollar: bool): seq[Expr] =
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
        result.add(Expr(line: line, kind: ekStr, strVal: buf))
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
      inc i
      var subParser = Parser(toks: tokenize(innerCode, file), pos: 0, file: file)
      let subExpr = subParser.parseExpr()
      result.add(Expr(line: line, kind: ekUnary, unOp: "$", unExpr: subExpr))
    elif raw[i] == '}' and i + 1 < raw.len and raw[i+1] == '}':
      buf.add('}'); i += 2
    else:
      buf.add(raw[i]); inc i
  if buf.len > 0 or result.len == 0:
    result.add(Expr(line: line, kind: ekStr, strVal: buf))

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
      var names = @[p.expect(tokIdent, "Expected parameter name").lexeme]
      while p.match(tokComma):
        names.add(p.expect(tokIdent, "Expected parameter name").lexeme)
      var isVar = false
      var t: TypeNode = nil
      var defExpr: Expr = nil
      if allowUntyped and p.cur.kind != tokColon:
        discard     # untyped lambda parameter(s): the type comes from the context (hintLambda, 08)
      else:
        discard p.expect(tokColon, "Expected ':' in parameter declaration")
        isVar = p.match(tokVar)
        t = p.parseTypeNode()
        if p.cur.kind == tokAssign and p.cur.lexeme == "=":
          discard p.advance()
          defExpr = p.parseExpr()
      for n in names:
        result.add(ParamDecl(name: n, typ: t, isVar: isVar, defaultExpr: defExpr))
      if not p.match(tokComma): break
    discard p.expect(tokRParen)

proc parseTypeNode(p: var Parser): TypeNode =
  let ln = p.cur.line
  if p.match(tokTuple):
    discard p.expect(tokLBracket, "Expected '[' after 'tuple'")
    var fields: seq[tuple[name: string, typ: TypeNode]]
    if not p.match(tokRBracket):
      while true:
        if p.cur.kind == tokIdent and (p.peek().kind == tokColon or p.peek().kind == tokComma):
          var names = @[p.advance().lexeme]
          while p.match(tokComma): names.add(p.expect(tokIdent).lexeme)
          discard p.expect(tokColon)
          let ft = p.parseTypeNode()
          for n in names: fields.add((n, ft))
        else:
          fields.add(("", p.parseTypeNode()))
        if not p.match(tokComma): break
      discard p.expect(tokRBracket)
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
    cfail("TypeError", "'" & name & "' is not supported in Nash (use 'ref')", ln, p.file)
  if name == "ref":
    let inner = p.parseTypeNode()
    inner.isRef = true
    return inner
  if name == "array":
    cfail("TypeError", "'array' is not supported; use 'seq[T]' instead", ln, p.file)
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

proc parsePrimary(p: var Parser): Expr =
  let ln = p.cur.line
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
    let parts = parseInterpolatedParts(raw, ln, p.file, keepBashDollar = false)
    result = parts[0]
    for k in 1 ..< parts.len:
      result = Expr(line: ln, kind: ekBinary, binOp: "&", binLeft: result, binRight: parts[k])
  of tokShellCode:
    let raw = p.advance().lexeme
    result = Expr(line: ln, kind: ekShell, shMode: smExitCode,
                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true))
  of tokShellOut:
    let raw = p.advance().lexeme
    result = Expr(line: ln, kind: ekShell, shMode: smOutput,
                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true))
  of tokShellBoth:
    let raw = p.advance().lexeme
    result = Expr(line: ln, kind: ekShell, shMode: smBoth,
                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true))
  of tokBangOut:
    let raw = p.advance().lexeme
    result = Expr(line: ln, kind: ekShell, shMode: smOutput,
                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true))
  of tokBangBoth:
    let raw = p.advance().lexeme
    result = Expr(line: ln, kind: ekShell, shMode: smBoth,
                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true))
  of tokIf:
    let ifStart = p.pos
    let ifPrev = p.prevLine
    discard p.advance()
    let cond = p.parseExpr()
    discard p.expect(tokColon, "Expected ':' in inline 'if' expression")
    if p.cur.kind == tokNewline:
      # multi-line `if ...:` / `elif` / `else:` used as an expression:
      # re-parse it as a statement and wrap it into a block expression
      p.pos = ifStart
      p.prevLine = ifPrev
      return Expr(line: ln, kind: ekBlock, blkLabel: "", blkBody: @[p.parseStmt()])
    let tExpr = p.parseExpr()
    discard p.expect(tokElse, "Inline 'if' expression requires 'else:'")
    discard p.expect(tokColon, "Expected ':' after 'else'")
    let eExpr = p.parseExpr()
    result = Expr(line: ln, kind: ekIfExpr, ifeCond: cond, ifeThen: tExpr, ifeElse: eExpr)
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
                    lamBody: @[Stmt(line: ln, kind: skExpr, exprStmt: lamBodyExpr)])
    else:
      result = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  of tokProc:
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
      body = @[Stmt(line: ln, kind: skExpr, exprStmt: e)]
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
                    lamBody: @[Stmt(line: ln, kind: skExpr, exprStmt: bodyExpr)])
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
    cfail("ParseError", "Unexpected token '" & p.cur.lexeme & "' in expression", ln, p.file)

  # Postfix chain: .field, .fromJson(T), [idx], [a..b], (args)
  while true:
    if p.match(tokDot):
      let f = p.expect(tokIdent, "Expected field or method name after '.'")
      if f.lexeme == "fromJson" and p.cur.kind == tokLParen:
        discard p.advance()
        let tn = p.parseTypeNode()
        discard p.expect(tokRParen)
        result = Expr(line: f.line, kind: ekFromJson, fjExpr: result, fjTypeNode: tn)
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
      result = Expr(line: cln, kind: ekCall, callTarget: result, callArgs: args, callNamed: named)
    else:
      break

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
  if p.cur.kind == tokNot or p.cur.kind == tokDollar or (p.cur.kind == tokOp and isPrefixOpLexeme(p.cur.lexeme)):
    let op = p.advance().lexeme
    return Expr(line: ln, kind: ekUnary, unOp: op, unExpr: p.parseUnary())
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
  result = p.parseUnary()
  while true:
    let prec = binPrec(p.cur)
    if prec < minPrec: break
    let opTok = p.advance()
    let rhs = p.parseExpr(prec + 1)
    result = Expr(line: opTok.line, kind: ekBinary, binOp: opTok.lexeme, binLeft: result, binRight: rhs)

# ---- command-call syntax:  `foo a, b`  ==  `foo(a, b)` ----
# Recognised at the start of a statement and as the right-hand side of `=` / var / let / return / yield / discard, never inside a
# larger expression. Rule: a dotted name, WHITESPACE, then a token of the same line that can only start an argument.
# `foo (x)` is an ordinary call already; `foo -x` / `foo +x` stay binary operators (write `foo(-x)`).
# CONTRACT(06->07): relies on Token.spBefore, set by tokenize.
# Does the token at index `j` start the first argument of a command call? (whitespace before it, on line `line`,
# and a token that can only start an argument.)
proc startsCommandArg(p: Parser, j: int, line: int): bool =
  if j >= p.toks.len: return false
  let t = p.toks[j]
  if not t.spBefore or t.line != line: return false
  if t.kind == tokLParen:
    # `foo (x) => x + 1`: only when the matching ')' is followed by '=>' (otherwise `foo (x)` is an ordinary call)
    return p.parenIsLambdaHead(j)
  case t.kind
  of tokInt, tokFloat, tokStr, tokFmtStr, tokBool, tokNil, tokIdent, tokShellCode, tokShellOut, tokShellBoth,
     tokNot, tokAt, tokLBracket, tokLBrace, tokDollar:
    result = true
  else:
    result = false

proc isCommandCallStart(p: Parser): bool =
  if p.cur.kind != tokIdent: return false
  var j = p.pos + 1
  while j + 1 < p.toks.len and p.toks[j].kind == tokDot and p.toks[j + 1].kind == tokIdent:
    j += 2
  result = p.startsCommandArg(j, p.cur.line)

# The arguments of a command call (`a, b, name = v` up to the end of the line); `target` is the callee expression.
proc parseCommandArgs(p: var Parser, target: Expr, ln: int): Expr =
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
  result = Expr(line: ln, kind: ekCall, callTarget: target, callArgs: args, callNamed: named)

proc parseCommandCall(p: var Parser): Expr =
  let ln = p.cur.line
  var target = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  while p.cur.kind == tokDot:
    discard p.advance()
    let f = p.expect(tokIdent, "Expected a method name after '.'")
    target = Expr(line: f.line, kind: ekDot, dotTarget: target, dotField: f.lexeme)
  result = p.parseCommandArgs(target, ln)

proc parseExprOrCommand(p: var Parser): Expr =
  if p.isCommandCallStart(): return p.parseCommandCall()
  result = p.parseExpr()
  # A method chain on any expression followed by arguments without parentheses: `"a.bak".endsWith ".bak"`,
  # `walkDirRec(d).filter (e) => e.len > 3`, `xs[0].add 5`. Only a plain `.name` result qualifies (not `a.b + c`).
  if result.kind == ekDot and p.startsCommandArg(p.pos, p.prevLine):
    result = p.parseCommandArgs(result, result.line)

# `defer: X` followed by statements S  ==>  `try: S finally: X`  (runs X when the block is left)
proc applyDefers(stmts: seq[Stmt]): seq[Stmt] =
  for i in 0 ..< stmts.len:
    if stmts[i].kind == skDefer:
      let rest = applyDefers(stmts[i + 1 .. ^1])
      result.add(Stmt(line: stmts[i].line, kind: skTry, tryBody: rest, excVar: "",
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

proc parseSingleVar(p: var Parser, isLet: bool): Stmt =
  let ln = p.cur.line
  var names: seq[string]
  if p.match(tokLParen):
    names.add(p.expect(tokIdent).lexeme)
    while p.match(tokComma): names.add(p.expect(tokIdent).lexeme)
    discard p.expect(tokRParen)
    discard p.expect(tokAssign, "Expected '=' after tuple unpacking")
    let init = p.parseExprOrCommand()
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skVar, varIsLet: isLet, varNames: names, varInit: init)

  names.add(p.expect(tokIdent, "Expected variable name").lexeme)
  let exported = p.parseExportMarker()
  var tn: TypeNode = nil
  var init: Expr = nil
  if p.match(tokColon): tn = p.parseTypeNode()
  if p.match(tokAssign): init = p.parseExprOrCommand()
  if tn.isNil and init.isNil:
    cfail("ParseError", "Variable declaration requires a type or '= value'", ln, p.file)
  discard p.match(tokNewline)
  Stmt(line: ln, kind: skVar, varIsLet: isLet, varNames: names, varExported: @[exported],
       varType: tn, varInit: init)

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
  result = p.parseSingleTypeDeclBody()
  result.tdGenericParams = lastTypeGenerics
  lastTypeGenerics = @[]

var genericSources: seq[seq[Token]]    # token slices of generic proc declarations (re-parsed per instantiation)

var forTmpCounter = 0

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
  case p.cur.kind
  of tokBangOut:
    let raw = p.advance().lexeme
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skExpr, exprStmt: Expr(line: ln, kind: ekShell, shMode: smExitCode,
                shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true)))
  of tokBangBoth:
    let raw = p.advance().lexeme
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skExpr, exprStmt: Expr(line: ln, kind: ekShell, shMode: smBoth,
                shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true)))
  of tokImport:
    # NOTE(design): `from`/`include`/`export` share tokImport (R9); the lexeme tells them apart.
    let kw = p.advance().lexeme
    if kw == "include" or kw == "export":
      cfail("ParseError", "'" & kw & "' statements are not supported yet", ln, p.file)
    var items: seq[ImportItem]
    if kw == "from":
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
      args.add(p.parseExpr())
      while p.match(tokComma): args.add(p.parseExpr())
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skEcho, echoArgs: args)

  of tokIf:
    discard p.advance()
    var branches: seq[tuple[cond: Expr, body: seq[Stmt]]]
    var elseBody: seq[Stmt]
    let c0 = p.parseExpr()
    discard p.expect(tokColon, "Expected ':' after 'if' condition")
    branches.add((c0, p.parseBlock()))
    while true:
      while p.match(tokNewline): discard
      if p.match(tokElif):
        let ec = p.parseExpr()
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
    let cond = p.parseExpr()
    discard p.expect(tokColon, "Expected ':' after 'while' condition")
    return Stmt(line: ln, kind: skWhile, whileCond: cond, whileBody: p.parseBlock())

  of tokFor:
    discard p.advance()
    var unpack: seq[Stmt]
    var vars = @[p.parseForTarget(unpack)]
    while p.match(tokComma):
      vars.add(p.parseForTarget(unpack))
    discard p.expect(tokIn, "Expected 'in' in 'for' loop")
    let iter = p.parseExpr()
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
    discard p.advance()
    let name = (if p.cur.kind in {tokOp, tokDollar, tokCaret}: p.advance().lexeme
                else: p.expect(tokIdent, (if isIterDecl: "Expected iterator name" else: "Expected proc name")).lexeme)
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
    let params = p.parseParamList()
    var ret = TypeNode(line: ln, kind: tnNamed, tnName: "void")
    if p.match(tokColon): ret = p.parseTypeNode()
    discard p.expect(tokAssign, "Expected '=' before proc body")
    var body: seq[Stmt]
    if p.cur.kind == tokNewline:
      body = p.parseBlock()
    else:
      body = @[p.parseStmt()]      # parseStmt consumes the line end itself (same as parseBlock's one-line form)
    var genId = 0
    if gNames.len > 0:
      genId = genericSources.len
      genericSources.add(p.toks[procStartPos ..< p.pos])
    return Stmt(line: ln, kind: skProc, procName: name, procExported: exported,
                procParams: params, procRet: ret, procBody: body,
                procIsIter: isIterDecl, procIsFunc: isFuncDecl, procIsConv: isConvDecl,
                procGenericNames: gNames, procGenericConstraints: gCons, procGenericId: genId)

  of tokReturn:
    let isYield = p.cur.lexeme == "yield"
    discard p.advance()
    var e: Expr = nil
    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      e = p.parseExprOrCommand()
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
      discardArg = p.parseExprOrCommand()
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skDiscard, discardExpr: discardArg)

  else:
    let lhs = p.parseExprOrCommand()
    if p.cur.kind == tokAssign:
      let op = p.advance().lexeme
      let rhs = p.parseExprOrCommand()
      discard p.match(tokNewline)
      return Stmt(line: ln, kind: skAssign, asgnTarget: lhs, asgnOp: op, asgnVal: rhs)
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skExpr, exprStmt: lhs)

# A fresh AST of a generic proc declaration (every instantiation is type-checked on its own copy).
proc reparseGeneric(id: int, file: string): Stmt =
  var toks = genericSources[id]
  toks.add(Token(kind: tokEof, line: toks[^1].line))
  var p2 = Parser(toks: toks, pos: 0, file: file)
  p2.parseStmt()

proc parseProgram(src: string, file = ""): seq[Stmt] =
  var p = Parser(toks: tokenize(src, file), pos: 0, file: file)
  while p.cur.kind != tokEof:
    if p.match(tokNewline): continue
    result.add(p.parseStmt())
  result = applyDefers(result)


#========== end - src/07_parser.nim ============

#========== begin - src/08_typechecker_core.nim ============
# ==============================================================================
# 6. Static Type Checker + Compile-Time Register Slot & Fast-Op Optimizer
# ==============================================================================
type
  SymInfo = object
    typ: NType
    mutable: bool
    isGlobal: bool
    isEnumConst: bool
    slot: int
    ownerProcId: int
    isExported: bool
    ownerFile: string

  # NOTE(design): one ModuleInfo per compiled file (section 19.2). No new TypeKind/ValKind (R9): module
  # symbols keep their flat global slots in vm.globals; ModuleInfo only controls compile-time visibility.
  ModuleInfo = ref object
    absPath: string                      # "" for the REPL / an unnamed main script
    shortName: string                    # splitFile(absPath).name
    scope: TypeScope                     # the module's top level (== tc.globalScope while it is checked)
    exports: TypeScope                   # filled by mod-4-export-star (nil until then)
    types: Table[string, NType]          # exported types declared by this module (for `mod.T`); tc.types stays global
    genericTypes: Table[string, Stmt]    # exported generic types; tc.genericTypes stays global
    genericProcs: Table[string, seq[Stmt]]   # exported generic procs
    mixinFrom: ModuleInfo                # non-nil only while a generic of this module is instantiated for another
    convs: seq[tuple[name: string, info: SymInfo]]   # mod-3; until then tc.convs
    hasStarExports: bool                 # mod-4
    ownTypeNames: Table[string, bool]    # mod-6: every type (also generic / private) declared at this module's top level
    activeImports: seq[ImportBinding]    # modules imported BY this module (direct only, in import order)
    moduleAliases: Table[string, seq[ModuleInfo]]   # alias/shortName -> modules (used from mod-2)

  ImportBinding = object
    modInfo: ModuleInfo
    alias: string
    isFrom: bool                         # mod-5: `from M import ...`
    allowed: seq[string]                 # mod-5: `from M import a, b`
    excluded: seq[string]                # mod-5: `import M except a, b`
    isNilImport: bool                    # mod-5: `from M import nil`

  TypeScope = ref object
    homeModule: ModuleInfo   # INVARIANT: set only on a module's top-level scope (root of every scope chain); nil elsewhere
    syms: Table[string, SymInfo]
    overloads: Table[string, seq[SymInfo]]   # every proc of that name declared in THIS scope
    parent: TypeScope

  TypeChecker = ref object
    types: Table[string, NType]
    scope: TypeScope
    globalScope: TypeScope
    nextGlobalSlot: int
    nextProcId: int
    curProcId: int
    curLocalCount: int
    curRet: NType
    curIsIter: bool          # inside an `iterator` body (where `yield` is allowed)
    curIsFunc: bool          # inside a `func` body (no side effects allowed)
    genericTypes: Table[string, Stmt]        # `type Box[T] = ...` templates
    genericProcs: Table[string, seq[Stmt]]   # `proc f[T](...)` templates by name
    pendingInst: seq[Stmt]   # instantiated generic procs that must be defined before the current statement runs
    stmtDepth: int
    explicitName: string     # generic proc named in an explicit instantiation  f[int](x)
    explicitTypeArgs: seq[NType]
    convs: seq[tuple[name: string, info: SymInfo]]   # declared converters
    iterCallOk: bool         # the `for` header is being checked: one iterator call is allowed
    iterCallSeen: bool       # an iterator call was accepted while checking the `for` header
    loopDepth: int
    blockDepth: int
    blockLabels: seq[string]
    exprBlockStack: seq[tuple[loopBase: int, labelBase: int]]
    fnStack: seq[tuple[procId: int, usesUp: bool]]
    curFile: string
    dirStack: seq[string]
    loadedModules: Table[string, bool]
    loadingStack: seq[string]
    modules: Table[string, ModuleInfo]   # every compiled module by absPath (19.2)
    curModule: ModuleInfo                # INVARIANT: never nil; curModule.scope == globalScope

proc newScope(parent: TypeScope = nil): TypeScope =
  TypeScope(syms: initTable[string, SymInfo](), overloads: initTable[string, seq[SymInfo]](), parent: parent)

# A fresh module context. Without `scope` a new top-level scope is made and seeded with the built-in
# date/time enum constants (same as newTypeChecker's global scope).
proc newModuleInfo(absPath: string, scope: TypeScope = nil): ModuleInfo =
  let sc = if scope.isNil: newScope() else: scope
  result = ModuleInfo(absPath: absPath,
                      shortName: (if absPath.len > 0: splitFile(absPath).name else: ""),
                      scope: sc,
                      genericProcs: initTable[string, seq[Stmt]]())
  sc.homeModule = result
  if scope.isNil:
    for tt in [tMonth, tWeekDay]:
      for idx, mem in tt.enumMembers:
        sc.syms[mem] = SymInfo(typ: tt, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)

# Unions the unqualified visibility of a repeated import of one module into its existing binding (Nim semantics).
proc mergeImportFilter(b: var ImportBinding, nb: ImportBinding) =
  if nb.isNilImport: return
  if b.isNilImport:
    b.isNilImport = false
    b.isFrom = nb.isFrom
    b.allowed = nb.allowed
    b.excluded = nb.excluded
    return
  let oldSel = b.allowed.len > 0
  let newSel = nb.allowed.len > 0
  if oldSel and newSel:
    for n in nb.allowed:
      if n notin b.allowed: b.allowed.add(n)
  elif oldSel:
    var ex: seq[string]
    for n in nb.excluded:
      if n notin b.allowed: ex.add(n)
    b.allowed = @[]
    b.excluded = ex
    b.isFrom = false
  elif newSel:
    var ex: seq[string]
    for n in b.excluded:
      if n notin nb.allowed: ex.add(n)
    b.excluded = ex
  else:
    var ex: seq[string]
    for n in b.excluded:
      if n in nb.excluded: ex.add(n)
    b.excluded = ex

# Registers `m` as a direct import of the module being checked (one binding per module; diamond imports share one ModuleInfo).
# NOTE(design): `import M as A` registers only `A` for qualified access (Nim); filters come from the ImportItem kind (19.3).
proc addImportBinding(tc: TypeChecker, m: ModuleInfo, item = ImportItem()) =
  if tc.curModule.isNil or m == tc.curModule: return
  let alias = if item.alias.len > 0: item.alias else: m.shortName
  var nb = ImportBinding(modInfo: m, alias: alias)
  case item.kind
  of 1:
    nb.excluded = item.names
  of 2:
    nb.isFrom = true
    nb.allowed = item.names
  of 3:
    nb.isFrom = true
    nb.isNilImport = true
  else:
    discard
  if m notin tc.curModule.moduleAliases.getOrDefault(alias):
    tc.curModule.moduleAliases.mgetOrPut(alias, @[]).add(m)
  for i in 0 ..< tc.curModule.activeImports.len:
    if tc.curModule.activeImports[i].modInfo == m:
      mergeImportFilter(tc.curModule.activeImports[i], nb)
      return
  tc.curModule.activeImports.add(nb)

# Names the main script's module (runner, 16).
proc registerMainModule(tc: TypeChecker, absPath: string) =
  if absPath.len == 0 or tc.curModule.isNil: return
  tc.curModule.absPath = absPath
  tc.curModule.shortName = splitFile(absPath).name
  tc.modules[absPath] = tc.curModule

proc newTypeChecker(baseDir = getCurrentDir()): TypeChecker =
  let g = newScope()
  result = TypeChecker(
    types: initTable[string, NType](),
    scope: g,
    globalScope: g,
    nextGlobalSlot: 0,
    nextProcId: 1,
    curProcId: 0,
    dirStack: @[baseDir],
    loadedModules: initTable[string, bool](),
    genericTypes: initTable[string, Stmt](),
    genericProcs: initTable[string, seq[Stmt]]()
  )
  result.curModule = newModuleInfo("", g)   # g is seeded with the date/time enum constants below
  result.types["int"] = tInt
  result.types["float"] = tFloat
  result.types["bool"] = tBool
  result.types["string"] = tStr
  result.types["void"] = tVoid
  result.types["JsonNode"] = tJson
  result.types["Regex"] = tRegex
  result.types["Process"] = tProcess
  result.types["HtmlNode"] = tHtml
  # NOTE(design): the date/time types are always visible (no import); see 04b_times.nim
  for tt in [tDateTime, tDuration, tTimeInterval, tTimezone, tMonth, tWeekDay]:
    result.types[(if tt.kind == tkEnum: tt.enumName else: tt.objName)] = tt
  for tt in [tMonth, tWeekDay]:
    for idx, m in tt.enumMembers:
      g.syms[m] = SymInfo(typ: tt, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)
  result.types["Rune"] = tStr         # a Rune is a string holding exactly one code point (no char type in Nash)

proc allocVarSlot(tc: TypeChecker, name: string, typ: NType, mutable: bool): (bool, int) =
  if tc.curProcId == 0:
    if name in tc.globalScope.syms and not tc.globalScope.syms[name].isEnumConst:
      # Allow re-binding in REPL / top-level with new type/slot or reuse slot
      let s = tc.nextGlobalSlot
      inc tc.nextGlobalSlot
      tc.scope.syms[name] = SymInfo(typ: typ, mutable: mutable, isGlobal: true, slot: s, ownerProcId: 0)
      return (true, s)
    let s = tc.nextGlobalSlot
    inc tc.nextGlobalSlot
    tc.scope.syms[name] = SymInfo(typ: typ, mutable: mutable, isGlobal: true, slot: s, ownerProcId: 0)
    return (true, s)
  else:
    let s = tc.curLocalCount
    inc tc.curLocalCount
    tc.scope.syms[name] = SymInfo(typ: typ, mutable: mutable, isGlobal: false, slot: s, ownerProcId: tc.curProcId)
    return (false, s)

# CONTRACT(mod-5): the import filters live here so later rounds do not touch the lookup funnel again.
proc importAllows(b: ImportBinding, name: string): bool =
  if b.isNilImport: return false
  if b.allowed.len > 0 and name notin b.allowed: return false
  name notin b.excluded

# CONTRACT(mod-2->mod-4): exported scope of module `m` (`m.exports` once mod-4 fills it, `m.scope` until then).
proc exportScope(m: ModuleInfo): TypeScope {.inline.} =
  if not m.exports.isNil: m.exports else: m.scope

# True if `name` is bound in the local scope chain of `s` (without searching imported modules).
proc isLocalSym(s: TypeScope, name: string): bool =
  var cur = s
  while not cur.isNil:
    if name in cur.syms: return true
    cur = cur.parent
  false

# Returns the modules bound to `alias` in the current module when `alias` is not shadowed by a local symbol.
proc lookupModuleAlias(tc: TypeChecker, alias: string): seq[ModuleInfo] =
  if tc.curModule.isNil or alias notin tc.curModule.moduleAliases: return @[]
  if tc.scope.isLocalSym(alias): return @[]
  tc.curModule.moduleAliases[alias]

# Looks up symbol `name` inside the modules bound to `alias` (later import under the same alias wins).
proc lookupQualifiedSym(tc: TypeChecker, mods: seq[ModuleInfo], name: string): (bool, SymInfo) =
  for i in countdown(mods.high, 0):
    let es = mods[i].exportScope()
    if name in es.syms: return (true, es.syms[name])
  (false, SymInfo())

# INVARIANT: lookup funnel (19.2) — the local scope chain first, then the DIRECT imports of the module that owns
# the chain's root scope (not transitive). When several imports provide the name the LAST import is returned;
# unqualified uses report that conflict first (checkAmbiguousSym / checkAmbiguousType, mod-6).
proc lookupSym(s: TypeScope, name: string): (bool, SymInfo) =
  var cur = s
  var root: TypeScope = nil
  while not cur.isNil:
    if name in cur.syms: return (true, cur.syms[name])
    root = cur
    cur = cur.parent
  if not root.isNil and not root.homeModule.isNil:
    let imps = root.homeModule.activeImports
    for i in countdown(imps.high, 0):
      let ms = imps[i].modInfo.exportScope()
      if name in ms.syms and imps[i].importAllows(name): return (true, ms.syms[name])
  (false, SymInfo())

# CONTRACT(mod-6): identity of an imported symbol. Global slots are unique in the whole compilation, so one
# declaration reached through two modules (diamond import, later re-export) is ONE symbol, never an ambiguity.
proc sameSymbolIdentity(a, b: SymInfo): bool =
  if a.isEnumConst or b.isEnumConst:
    return a.isEnumConst and b.isEnumConst and a.slot == b.slot and a.typ == b.typ
  a.isGlobal and b.isGlobal and a.slot == b.slot

proc symIsProc(i: SymInfo): bool =
  not i.typ.isNil and i.typ.kind == tkProc and not i.isEnumConst

# The distinct symbols called `name` that the direct imports of the module owning scope `s` provide (import filters
# applied, local declarations not considered), in import order, each with the alias to qualify it by.
proc importedSymMatches(s: TypeScope, name: string): seq[tuple[alias: string, info: SymInfo]] =
  var root = s
  while not root.isNil and not root.parent.isNil: root = root.parent
  if root.isNil or root.homeModule.isNil: return
  for b in root.homeModule.activeImports:
    if not b.importAllows(name): continue
    let ms = b.modInfo.exportScope()
    if name notin ms.syms: continue
    let info = ms.syms[name]
    var dup = false
    for o in result:
      if sameSymbolIdentity(o.info, info): dup = true
    if not dup: result.add((alias: b.alias, info: info))

proc ambiguityMsg(what, name, aliasA, aliasB: string): string =
  "Ambiguous " & what & " '" & name & "' (imported from both '" & aliasA & "' and '" & aliasB &
    "'); qualify it as '" & aliasA & "." & name & "' or '" & aliasB & "." & name & "'"

# Unqualified use of a value `name`: an error when it is not declared locally and two direct imports provide different
# non-proc symbols of that name (procs merge into one overload set instead, see collectProcCandidates in 10).
proc checkAmbiguousSym(tc: TypeChecker, name: string, line: int) =
  if tc.scope.isLocalSym(name): return
  let ms = importedSymMatches(tc.scope, name)
  if ms.len < 2: return
  for x in ms:
    if x.info.symIsProc: return
  cfail("TypeError", ambiguityMsg("identifier", name, ms[0].alias, ms[1].alias), line, tc.curFile)

# Unqualified use of a type `name` (also a generic type): an error when the current module does not declare it itself
# and two direct imports export different types of that name. NOTE(design): tc.types stays ONE global registry, so
# this only detects the clash (19.6, round 6 notes).
proc checkAmbiguousType(tc: TypeChecker, name: string, line: int) =
  if tc.curModule.isNil or name in tc.curModule.ownTypeNames: return
  var seenT: seq[NType]
  var seenG: seq[Stmt]
  var aliases: seq[string]
  for b in tc.curModule.activeImports:
    if not b.importAllows(name): continue
    if name in b.modInfo.types:
      let t = b.modInfo.types[name]
      if t notin seenT:
        seenT.add(t)
        aliases.add(b.alias)
    elif name in b.modInfo.genericTypes:
      let g = b.modInfo.genericTypes[name]
      if g notin seenG:
        seenG.add(g)
        aliases.add(b.alias)
  if aliases.len >= 2:
    cfail("TypeError", ambiguityMsg("type", name, aliases[0], aliases[1]), line, tc.curFile)

proc sameType(a, b: NType): bool =
  if a.isNil or b.isNil: return a.isNil and b.isNil
  if a.kind == tkAny or b.kind == tkAny: return true
  if a.kind == tkNil: return b.isRef or b.kind == tkNil
  if b.kind == tkNil: return a.isRef
  if a.kind != b.kind: return false
  if a.isRef != b.isRef: return false
  case a.kind
  of tkAny, tkVoid, tkInt, tkFloat, tkBool, tkStr, tkJson, tkRegex, tkProcess, tkNil, tkHtml: true
  of tkSeq: sameType(a.seqElem, b.seqElem)
  of tkTable: a.tabIsSet == b.tabIsSet and sameType(a.tabKey, b.tabKey) and sameType(a.tabVal, b.tabVal)
  of tkEnum: a.enumName == b.enumName
  of tkObject: a.objName == b.objName
  of tkTuple:
    if a.tupFields.len != b.tupFields.len: return false
    for i in 0 ..< a.tupFields.len:
      if a.tupFields[i].name.len > 0 and b.tupFields[i].name.len > 0 and
         a.tupFields[i].name != b.tupFields[i].name: return false
      if not sameType(a.tupFields[i].typ, b.tupFields[i].typ): return false
    true
  of tkProc:
    if a.procParams.len != b.procParams.len or not sameType(a.procRet, b.procRet): return false
    for i in 0 ..< a.procParams.len:
      if a.procParams[i].isVar != b.procParams[i].isVar: return false
      if not sameType(a.procParams[i].typ, b.procParams[i].typ): return false
    true

proc resolveType(tc: TypeChecker, tn: TypeNode): NType

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int, tmpl: Stmt = nil): NType

proc newSetType(elem: NType): NType =
  NType(kind: tkTable, tabKey: elem, tabVal: tBool, tabIsSet: true)

# Elements need `==` and a hash: scalars, enums and tuples (objects/seqs are not supported).
proc setElemOk(t: NType): bool =
  not t.isNil and not t.isRef and t.kind in {tkInt, tkStr, tkBool, tkEnum, tkFloat, tkTuple}

# seq[T] and HashSet[T] share the read-only builtins (map, filter, any, all, foldl)
proc isSeqLike(t: NType): bool =
  t.kind == tkSeq or (t.kind == tkTable and t.tabIsSet)

proc elemOf(t: NType): NType =
  if t.kind == tkSeq: t.seqElem else: t.tabKey

# CONTRACT(mod-3->mod-4): qualified type lookup reads module tables populated with exported declarations only.
proc lookupModuleType(mods: seq[ModuleInfo], name: string): (bool, NType) =
  for i in countdown(mods.high, 0):
    if name in mods[i].types: return (true, mods[i].types[name])
  (false, NType(nil))

proc lookupModuleGenericType(mods: seq[ModuleInfo], name: string): Stmt =
  for i in countdown(mods.high, 0):
    if name in mods[i].genericTypes: return mods[i].genericTypes[name]
  nil

# NOTE(design): in a type position a value symbol cannot be meant, so a local named like the module does not shadow it.
proc resolveQualifiedType(tc: TypeChecker, modName, name: string, targs: seq[NType], line: int): NType =
  let mods = tc.curModule.moduleAliases.getOrDefault(modName)
  if mods.len == 0:
    cfail("TypeError", "Unknown module '" & modName & "' in type '" & modName & "." & name & "'", line, tc.curFile)
  let tmpl = lookupModuleGenericType(mods, name)
  if targs.len > 0:
    if tmpl.isNil:
      cfail("TypeError", "Module '" & modName & "' has no generic type '" & name & "'", line, tc.curFile)
    return tc.instantiateGenericType(name, targs, line, tmpl)
  let (ok, t) = lookupModuleType(mods, name)
  if ok: return t
  if not tmpl.isNil:
    cfail("TypeError", "Generic type '" & modName & "." & name & "' needs type arguments", line, tc.curFile)
  cfail("TypeError", "Unknown type '" & name & "' in module '" & modName & "'", line, tc.curFile)

proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
  case tn.kind
  of tnNamed:
    if tn.tnModule.len > 0:
      var qargs: seq[NType]
      for a in tn.tnArgs: qargs.add(tc.resolveType(a))
      return tc.resolveQualifiedType(tn.tnModule, tn.tnName, qargs, tn.line)
    tc.checkAmbiguousType(tn.tnName, tn.line)
    if tn.tnArgs.len > 0:
      var targs: seq[NType]
      for a in tn.tnArgs: targs.add(tc.resolveType(a))
      if tn.tnName in ["HashSet", "OrderedSet", "set"] and tn.tnName notin tc.genericTypes:
        if targs.len != 1:
          cfail("TypeError", "'" & tn.tnName & "' expects one element type, e.g. " & tn.tnName & "[int]",
                tn.line, tc.curFile)
        if not setElemOk(targs[0]):
          cfail("TypeError", "Set element type must be int, string, bool, enum, float or tuple, got '" &
                $targs[0] & "'", tn.line, tc.curFile)
        return newSetType(targs[0])
      return tc.instantiateGenericType(tn.tnName, targs, tn.line)
    if tn.tnName in tc.genericTypes and tn.tnName notin tc.types:
      cfail("TypeError", "Generic type '" & tn.tnName & "' needs type arguments (e.g. " & tn.tnName & "[int])",
            tn.line, tc.curFile)
    if tn.tnName notin tc.types:
      cfail("TypeError", "Unknown type '" & tn.tnName & "'", tn.line, tc.curFile)
    tc.types[tn.tnName]
  of tnSeq:
    NType(kind: tkSeq, seqElem: tc.resolveType(tn.tnSeqElem))
  of tnTable:
    let kt = tc.resolveType(tn.tnTabKey)
    if kt.kind notin {tkInt, tkStr, tkBool, tkEnum}:
      cfail("TypeError", "Table key type must be string, int, bool, or enum", tn.line, tc.curFile)
    NType(kind: tkTable, tabKey: kt, tabVal: tc.resolveType(tn.tnTabVal))
  of tnTuple:
    var fs: seq[tuple[name: string, typ: NType]]
    for f in tn.tnTupFields: fs.add((f.name, tc.resolveType(f.typ)))
    NType(kind: tkTuple, tupFields: fs)
  of tnProc:
    var ps: seq[ProcParamType]
    for p in tn.tnProcParams:
      ps.add(ProcParamType(typ: tc.resolveType(p.typ), isVar: p.isVar))
    NType(kind: tkProc, procParams: ps, procRet: tc.resolveType(tn.tnProcRet))
  of tnEnum, tnObject:
    cfail("TypeError", "Inline enum/object types must be declared in a 'type' block", tn.line, tc.curFile)

proc resolveType(tc: TypeChecker, tn: TypeNode): NType =
  let base = tc.resolveTypeBase(tn)
  if tn.isNil or not tn.isRef or base.isRef: return base
  if base.kind notin {tkSeq, tkTable, tkTuple, tkObject}:
    cfail("TypeError", "'ref' can only be applied to seq, Table, tuple and object types", tn.line, tc.curFile)
  refType(base)

proc checkExpr(tc: TypeChecker, e: Expr): NType
proc checkStmt(tc: TypeChecker, s: Stmt)

proc isMutableLVal(tc: TypeChecker, e: Expr): bool =
  case e.kind
  of ekIdent:
    let (ok, info) = tc.scope.lookupSym(e.identName)
    ok and info.mutable and not info.isEnumConst
  of ekIndex:
    let tt = tc.checkExpr(e.idxTarget)
    if tt.kind == tkJson or tt.isRef: return true
    tc.isMutableLVal(e.idxTarget)
  of ekDot:
    if e.dotTarget.kind == ekIdent:
      let mods = tc.lookupModuleAlias(e.dotTarget.identName)
      if mods.len > 0:
        let (ok, info) = tc.lookupQualifiedSym(mods, e.dotField)
        return ok and info.mutable and not info.isEnumConst
    if tc.checkExpr(e.dotTarget).isRef: return true
    tc.isMutableLVal(e.dotTarget)
  else:
    false

# An arrow lambda with at least one parameter written without a type: `(x) => x * 2`, `x => x * 2`.
proc isUntypedLambda(e: Expr): bool =
  if e.isNil or e.kind != ekLambda: return false
  for lp in e.lamParams:
    if lp.typ.isNil: return true
  false

# CONTRACT(hintLambda->ekLambda): the lambda check (10) takes the types of its untyped parameters from
# Expr.lamHint; call this BEFORE checkExpr of an argument / initialiser / return value that may be an untyped lambda.
# Harmless for every other expression; the hint stays on the node, so re-checking stays idempotent.
proc hintLambdaTypes(e: Expr, ptypes: seq[NType]) =
  if not e.isUntypedLambda() or e.lamParams.len != ptypes.len: return
  e.lamHint = ptypes

proc hintLambda(e: Expr, expected: NType) =
  if expected.isNil or expected.kind != tkProc or not e.isUntypedLambda(): return
  var ptypes: seq[NType]
  for pp in expected.procParams: ptypes.add(pp.typ)
  e.hintLambdaTypes(ptypes)


#========== end - src/08_typechecker_core.nim ============

#========== begin - src/11_typechecker_stmt.nim ============
proc checkBlockScoped(tc: TypeChecker, stmts: seq[Stmt]) =
  let saved = tc.scope
  tc.scope = newScope(saved)
  for st in stmts: tc.checkStmt(st)
  tc.scope = saved

# Binds module `m` for one ImportItem; every name of `from M import a, b` must be exported by M.
proc bindImportItem(tc: TypeChecker, m: ModuleInfo, item: ImportItem, line: int) =
  if item.kind == 2:
    let es = m.exportScope()
    for name in item.names:
      if name notin es.syms and name notin es.overloads and name notin m.types and
          name notin m.genericTypes and name notin m.genericProcs:
        cfail("ImportError", "Module '" & m.shortName & "' has no exported symbol '" & name & "'", line, tc.curFile)
  tc.addImportBinding(m, item)

proc resolveImportPath(tc: TypeChecker, raw: string, line: int): string =
  var fileNames: seq[string]
  if raw.endsWith(".nash") or raw.endsWith(".nsh"): fileNames = @[raw]
  else: fileNames = @[raw & ".nash", raw & ".nsh"]
  var candidates: seq[string]
  for fname in fileNames:
    if tc.dirStack.len > 0:
      candidates.add(tc.dirStack[^1] / fname)
    candidates.add(getCurrentDir() / fname)
  for c in candidates:
    if fileExists(c): return absolutePath(c)
  cfail("ImportError", "Module not found: '" & raw & "'", line, tc.curFile)

# Checks one `except` branch; returns the (isGlobal, slot) of its variable.
# Legacy `except e:` (no type) keeps `e` as the message string; `except T as e:` binds a `ref T`.
proc checkExcBranch(tc: TypeChecker, types: var seq[string], varName: string,
                    body: seq[Stmt], line: int): (bool, int) =
  var vt = tc.types["Exception"]
  # INVARIANT: the VM matches exceptions by plain type name, so `mod.Err` must not survive checking
  for i in 0 ..< types.len:
    let dot = types[i].find('.')
    if dot < 0: continue
    let qt = tc.resolveQualifiedType(types[i][0 ..< dot], types[i][dot + 1 .. ^1], @[], line)
    if not isExcType(qt):
      cfail("TypeError", "'" & types[i] & "' is not an exception type", line, tc.curFile)
    types[i] = qt.objName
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

# `pairs(x)` / `enumerate(x)` / `zip(a, b)` (builtin): `for a, b in ...` unpacks each yielded tuple.
proc isIterBuiltinCall(tc: TypeChecker, e: Expr): bool =
  if e.kind != ekCall: return false
  var nm = ""
  if e.callTarget.kind == ekIdent: nm = e.callTarget.identName
  elif e.callTarget.kind == ekDot: nm = e.callTarget.dotField
  nm in ["pairs", "enumerate", "zip"] and not tc.scope.lookupSym(nm)[0]

# `mitems(xs)` / `mpairs(xs)` / `mvalues(xs)` / `xs.mitems` / `xs.mitems()`  ->  (iterator name, container expression);
# ("", nil) for anything else. The caller still has to check that no user proc of that name exists.
proc mutIterParts(e: Expr): (string, Expr) =
  const mutNames = ["mitems", "mpairs", "mvalues"]
  if e.kind == ekCall and e.callNamed.len == 0:
    if e.callTarget.kind == ekIdent and e.callTarget.identName in mutNames and e.callArgs.len == 1:
      return (e.callTarget.identName, e.callArgs[0])
    if e.callTarget.kind == ekDot and e.callTarget.dotField in mutNames and e.callArgs.len == 0:
      return (e.callTarget.dotField, e.callTarget.dotTarget)
  elif e.kind == ekDot and e.dotField in mutNames:
    return (e.dotField, e.dotTarget)
  ("", nil)

proc checkStmtInner(tc: TypeChecker, s: Stmt)

proc moduleHasStarExports(stmts: seq[Stmt]): bool =
  for st in stmts:
    case st.kind
    of skGroup:
      if moduleHasStarExports(st.grpStmts): return true
    of skVar:
      for flag in st.varExported:
        if flag: return true
    of skProc:
      if st.procExported: return true
    of skTypeDecl:
      if st.tdExported: return true
      if st.tdBody.kind == tnObject:
        for flag in st.tdBody.tnCommonExported:
          if flag: return true
        for branch in st.tdBody.tnBranches:
          for flag in branch.fieldsExported:
            if flag: return true
    else:
      discard
  false

proc shouldExport(tc: TypeChecker, marked: bool): bool {.inline.} =
  not tc.curModule.hasStarExports or marked

proc markSymbolExported(tc: TypeChecker, name: string, exported: bool) =
  if tc.curProcId != 0 or tc.scope != tc.globalScope: return
  if name in tc.scope.syms:
    var info = tc.scope.syms[name]
    info.isExported = exported
    info.ownerFile = tc.curFile
    tc.scope.syms[name] = info
    if name in tc.scope.overloads:
      var overloads = tc.scope.overloads[name]
      for i in 0 ..< overloads.len:
        if overloads[i].slot == info.slot:
          overloads[i].isExported = exported
          overloads[i].ownerFile = tc.curFile
      tc.scope.overloads[name] = overloads

proc buildModuleExports(m: ModuleInfo) =
  let ex = newScope()
  for name, info in m.scope.syms:
    if not m.hasStarExports or info.isExported:
      ex.syms[name] = info
  for name, items in m.scope.overloads:
    var visible: seq[SymInfo]
    for info in items:
      if not m.hasStarExports or info.isExported:
        visible.add(info)
    if visible.len > 0:
      ex.overloads[name] = visible
      ex.syms[name] = visible[^1]
  m.exports = ex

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
  of skGroup:
    for sub in s.grpStmts: tc.checkStmt(sub)

  of skImport:
    if tc.curProcId != 0:
      cfail("ImportError", "'import' is only allowed at top level", s.line, tc.curFile)
    s.impCompiled = @[]
    for idx, raw in s.impRawPaths:
      # CONTRACT(07->11): statements built outside the parser may omit impItems (plain import then).
      let item = if idx < s.impItems.len: s.impItems[idx] else: ImportItem(path: raw)
      let absPath = tc.resolveImportPath(raw, s.line)
      if absPath in tc.loadingStack:
        cfail("ImportError", "Circular import detected: " & absPath, s.line, tc.curFile)
      if absPath in tc.modules:              # already compiled (diamond / repeated import): bind only
        tc.bindImportItem(tc.modules[absPath], item, s.line)
        continue
      if absPath in tc.loadedModules: continue
      tc.loadedModules[absPath] = true
      tc.loadingStack.add(absPath)
      tc.dirStack.add(parentDir(absPath))
      # INVARIANT: an imported file is checked in its own top-level scope (19.2); it sees only its own
      # declarations, the builtins and its own imports — never the importer's symbols.
      let m = newModuleInfo(absPath)
      tc.modules[absPath] = m
      let savedFile = tc.curFile
      let savedModule = tc.curModule
      let savedGlobal = tc.globalScope
      let savedScope = tc.scope
      tc.curFile = absPath
      tc.curModule = m
      tc.globalScope = m.scope
      tc.scope = m.scope
      try:
        let subStmts = parseProgram(readFile(absPath), absPath)
        m.hasStarExports = moduleHasStarExports(subStmts)
        for st in subStmts: tc.checkStmt(st)
        m.buildModuleExports()
        s.impCompiled.add((absPath, subStmts))
      finally:
        tc.scope = savedScope
        tc.globalScope = savedGlobal
        tc.curModule = savedModule
        tc.curFile = savedFile
      discard tc.dirStack.pop()
      discard tc.loadingStack.pop()
      tc.bindImportItem(m, item, s.line)

  of skTypeDecl:
    if tc.curProcId == 0 and tc.scope == tc.globalScope and '[' notin s.tdName:
      tc.curModule.ownTypeNames[s.tdName] = true     # a type of this module shadows imported types of that name
    if s.tdGenericParams.len > 0:
      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
      if tc.shouldExport(s.tdExported):
        tc.curModule.genericTypes[s.tdName] = s
      return
    case s.tdBody.kind
    of tnEnum:
      if s.tdBody.tnEnumMembers.len == 0:
        cfail("TypeError", "Enum '" & s.tdName & "' must have at least one member", s.line, tc.curFile)
      let et = NType(kind: tkEnum, enumName: s.tdName, enumMembers: s.tdBody.tnEnumMembers,
                     enumValues: s.tdBody.tnEnumValues)
      tc.types[s.tdName] = et
      for idx, m in et.enumMembers:
        tc.scope.syms[m] = SymInfo(typ: et, mutable: false, isGlobal: true, isEnumConst: true,
                                   slot: idx, isExported: tc.shouldExport(s.tdExported), ownerFile: tc.curFile)
    of tnObject:
      let objT = NType(kind: tkObject, objName: s.tdName, isRef: s.tdBody.isRef)
      tc.types[s.tdName] = objT       # registered early so `ref object` types can refer to themselves
      var fields: seq[ObjectFieldDef]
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
      for i, cf in s.tdBody.tnCommonFields:
        if cf.name in seen: cfail("TypeError", "Duplicate field '" & cf.name & "'", s.line, tc.curFile)
        seen[cf.name] = true
        let marked = i < s.tdBody.tnCommonExported.len and s.tdBody.tnCommonExported[i]
        fields.add(ObjectFieldDef(name: cf.name, typ: tc.resolveType(cf.typ),
                                  isPrivate: tc.curModule.hasStarExports and not marked,
                                  ownerFile: tc.curFile))
      var dType: NType = nil
      let dName = s.tdBody.tnDiscName
      if dName.len > 0:
        if dName in seen: cfail("TypeError", "Duplicate discriminator field '" & dName & "'", s.line, tc.curFile)
        seen[dName] = true
        dType = tc.resolveType(s.tdBody.tnDiscType)
        if dType.kind notin {tkEnum, tkInt, tkBool}:
          cfail("TypeError", "Case object discriminator must be enum, int, or bool", s.line, tc.curFile)
        fields.add(ObjectFieldDef(name: dName, typ: dType,
                                  isPrivate: tc.curModule.hasStarExports, ownerFile: tc.curFile))
        for br in s.tdBody.tnBranches:
          if not br.isElse and dType.kind == tkEnum:
            for tg in br.tags:
              if tg notin dType.enumMembers:
                cfail("TypeError", "'" & tg & "' is not a member of enum '" & dType.enumName & "'", s.line, tc.curFile)
          for bi, bf in br.fields:
            if bf.name in seen:
              cfail("TypeError", "Duplicate field '" & bf.name & "' in object '" & s.tdName & "'", s.line, tc.curFile)
            seen[bf.name] = true
            let marked = bi < br.fieldsExported.len and br.fieldsExported[bi]
            fields.add(ObjectFieldDef(name: bf.name, typ: tc.resolveType(bf.typ),
                                      discField: dName, discTags: br.tags, isElse: br.isElse,
                                      isPrivate: tc.curModule.hasStarExports and not marked,
                                      ownerFile: tc.curFile))
      objT.discName = dName
      objT.discType = dType
      objT.objFields = fields
      if not objT.isRef:
        for f in fields:
          if f.typ.kind == tkObject and f.typ.objName == s.tdName and not f.typ.isRef:
            cfail("TypeError", "Object '" & s.tdName & "' cannot contain itself; declare it as 'ref object'", s.line, tc.curFile)
    else:
      tc.types[s.tdName] = tc.resolveType(s.tdBody)
    # top-level declarations only; generic instances ("Box[int]") are not members of a module
    if tc.curProcId == 0 and tc.scope == tc.globalScope and '[' notin s.tdName and tc.shouldExport(s.tdExported):
      tc.curModule.types[s.tdName] = tc.types[s.tdName]

  of skVar:
    s.varIsGlobal = @[]
    s.varSlots = @[]
    if s.varNames.len > 1:
      let it = tc.checkExpr(s.varInit)
      if it.kind != tkTuple or it.tupFields.len != s.varNames.len:
        cfail("TypeError", "Tuple unpacking expects tuple of " & $s.varNames.len & " elements, got " & $it, s.line, tc.curFile)
      for i, nm in s.varNames:
        let (isG, sl) = tc.allocVarSlot(nm, it.tupFields[i].typ, not s.varIsLet)
        tc.markSymbolExported(nm, false)
        s.varIsGlobal.add(isG)
        s.varSlots.add(sl)
    else:
      let nm = s.varNames[0]
      var declT: NType = nil
      if not s.varType.isNil: declT = tc.resolveType(s.varType)
      if not s.varInit.isNil:
        hintLambda(s.varInit, declT)
        let initT = tc.checkExpr(s.varInit)
        if initT.kind == tkVoid:
          cfail("TypeError", "Cannot initialize '" & nm & "' with void expression", s.line, tc.curFile)
        if declT.isNil:
          if (initT.kind == tkSeq and initT.seqElem.kind == tkAny) or
             (initT.kind == tkTable and initT.tabKey.kind == tkAny):
            cfail("TypeError", "Empty seq/Table requires explicit type annotation on '" & nm & "'", s.line, tc.curFile)
          declT = initT
        else:
          if not tc.coerceTo(s.varInit, initT, declT):
            cfail("TypeError", "Variable '" & nm & "' declared as " & $declT & ", got " & $initT, s.line, tc.curFile)
      s.varResolvedType = declT
      let (isG, sl) = tc.allocVarSlot(nm, declT, not s.varIsLet)
      let marked = s.varExported.len > 0 and s.varExported[0]
      tc.markSymbolExported(nm, tc.shouldExport(marked))
      s.varIsGlobal.add(isG)
      s.varSlots.add(sl)

  of skAssign:
    # user-defined `[]=`:  x[i] = v
    if s.asgnOp == "=" and s.asgnTarget.kind == ekIndex and not s.asgnTarget.idxFromBack:
      let tt0 = tc.checkExpr(s.asgnTarget.idxTarget)
      if tt0.kind notin {tkSeq, tkStr, tkTable, tkJson, tkTuple}:
        let setArgs = @[s.asgnTarget.idxTarget, s.asgnTarget.idxExpr, s.asgnVal]
        let (okSet, _) = tc.userProcAccepts("[]=", setArgs, s.line)
        if okSet:
          let callSet = Expr(line: s.line, kind: ekCall)
          tc.rewriteToUserCall(callSet, "[]=", setArgs, tVoid)
          s[] = Stmt(line: s.line, kind: skExpr, exprStmt: callSet)[]
          return
    # compound assignment on a user type: a user-defined `+=`, or  a = a + b
    if s.asgnOp in ["+=", "-=", "*=", "&="]:
      var userTarget = false                  # x[i] op= v where x is a user type (uses its [] and []=)
      if s.asgnTarget.kind == ekIndex:
        let ct0 = tc.checkExpr(s.asgnTarget.idxTarget)
        userTarget = ct0.kind notin {tkSeq, tkStr, tkTable, tkJson, tkTuple}
      let readCopy = Expr()
      readCopy[] = s.asgnTarget[]
      let lt0 = tc.checkExpr(readCopy)
      if userTarget or lt0.kind notin {tkInt, tkFloat, tkStr, tkSeq, tkJson}:
        let compArgs = @[s.asgnTarget, s.asgnVal]
        let (okC, _) = tc.userProcAccepts(s.asgnOp, compArgs, s.line)
        if okC and s.asgnTarget.kind != ekIndex:
          let callC = Expr(line: s.line, kind: ekCall)
          tc.rewriteToUserCall(callC, s.asgnOp, compArgs, tVoid)
          s[] = Stmt(line: s.line, kind: skExpr, exprStmt: callC)[]
          return
        s.asgnVal = Expr(line: s.line, kind: ekBinary, binOp: s.asgnOp[0 ..< s.asgnOp.len - 1],
                         binLeft: readCopy, binRight: s.asgnVal)
        s.asgnOp = "="
        tc.checkStmt(s)
        return
    if not tc.isMutableLVal(s.asgnTarget):
      cfail("TypeError", "Cannot assign to immutable target (declare with 'var' to allow mutation)", s.line, tc.curFile)
    let lt = tc.checkExpr(s.asgnTarget)
    hintLambda(s.asgnVal, lt)
    let rt = tc.checkExpr(s.asgnVal)
    case s.asgnOp
    of "=":
      if lt.kind == tkJson and rt.kind in {tkJson, tkStr, tkInt, tkFloat, tkBool}: discard
      elif not tc.coerceTo(s.asgnVal, rt, lt):
        cfail("TypeError", "Cannot assign '" & $rt & "' to '" & $lt & "'", s.line, tc.curFile)
    of "+=", "-=", "*=":
      if lt.kind == tkFloat and rt.kind == tkInt and intLitToFloat(s.asgnVal): discard
      elif lt.kind notin {tkInt, tkFloat} or not sameType(lt, rt):
        cfail("TypeError", "'" & s.asgnOp & "' requires matching int or float", s.line, tc.curFile)
    of "&=":
      if sameType(lt, tStr) and sameType(rt, tStr): discard
      elif lt.kind == tkSeq and sameType(lt, rt): discard
      else: cfail("TypeError", "'&=' requires (string, string) or (seq[T], seq[T])", s.line, tc.curFile)
    else: discard

  of skEcho:
    if tc.curIsFunc:
      cfail("TypeError", "a 'func' cannot use 'echo' (side effect)", s.line, tc.curFile)
    for a in s.echoArgs:
      let echoT = tc.checkExpr(a)
      if echoT.kind == tkVoid:
        cfail("TypeError", "Cannot echo a void expression", s.line, tc.curFile)
      if echoT.kind notin {tkStr, tkInt, tkFloat, tkBool}: tc.tryUserStringify(a)

  of skExpr:
    discard tc.checkExpr(s.exprStmt)

  of skIf:
    for br in s.ifBranches:
      if not sameType(tc.checkExpr(br.cond), tBool):
        cfail("TypeError", "'if'/'elif' condition must be bool", s.line, tc.curFile)
      tc.checkBlockScoped(br.body)
    if s.ifElse.len > 0: tc.checkBlockScoped(s.ifElse)

  of skWhile:
    if not sameType(tc.checkExpr(s.whileCond), tBool):
      cfail("TypeError", "'while' condition must be bool", s.line, tc.curFile)
    inc tc.loopDepth
    tc.checkBlockScoped(s.whileBody)
    dec tc.loopDepth

  of skFor:
    s.forSlots = @[]
    s.forIsGlobal = (tc.curProcId == 0)
    s.forIsRange = false
    # Mutable iteration. The iterator call is lowered to `forMut` + the plain container expression (so a re-check of
    # this statement sees forMut != 0); the VM writes the last loop variable back after every iteration (execMutFor, 15).
    if s.forMut == 0:
      let (mnm, mcont) = mutIterParts(s.forIter)
      if mnm.len > 0 and not tc.scope.lookupSym(mnm)[0] and mnm notin tc.genericProcs:
        s.forMut = (if mnm == "mitems": 1 elif mnm == "mpairs": 2 else: 3)
        s.forIter = mcont
    if s.forMut != 0:
      let mname = (if s.forMut == 1: "mitems" elif s.forMut == 2: "mpairs" else: "mvalues")
      s.forCount = 0
      s.forIsIter = false
      s.forUnpack = false
      let mt = tc.checkExpr(s.forIter)
      if not tc.isMutableLVal(s.forIter):
        cfail("TypeError", "'" & mname & "' needs a mutable (var) container: declare it with 'var' " &
              "and pass the variable itself, not a call result", s.line, tc.curFile)
      let wantVars = (if s.forMut == 2: 2 else: 1)
      if s.forVars.len != wantVars:
        cfail("TypeError", "'" & mname & "' needs " & $wantVars & " loop variable(s)" &
              (if s.forMut == 2: " (for i, x in mpairs(xs))" else: ""), s.line, tc.curFile)
      let mIsTab = (mt.kind == tkTable and not mt.tabIsSet)
      if s.forMut == 1 and mt.kind != tkSeq:
        cfail("TypeError", "'mitems' requires a seq[T] (use mvalues or mpairs for a Table), got '" & $mt & "'",
              s.line, tc.curFile)
      if s.forMut == 3 and not mIsTab:
        cfail("TypeError", "'mvalues' requires a Table[K, V], got '" & $mt & "'", s.line, tc.curFile)
      if s.forMut == 2 and mt.kind != tkSeq and not mIsTab:
        cfail("TypeError", "'mpairs' requires a seq[T] or a Table[K, V], got '" & $mt & "'", s.line, tc.curFile)
      let mSaved = tc.scope
      tc.scope = newScope(mSaved)
      if s.forMut == 1:
        let (_, slE) = tc.allocVarSlot(s.forVars[0], mt.seqElem, true)
        s.forSlots = @[slE]
      elif s.forMut == 3:
        let (_, slV) = tc.allocVarSlot(s.forVars[0], mt.tabVal, true)
        s.forSlots = @[slV]
      else:
        let (_, slA) = tc.allocVarSlot(s.forVars[0], (if mIsTab: mt.tabKey else: tInt), false)
        let (_, slB) = tc.allocVarSlot(s.forVars[1], (if mIsTab: mt.tabVal else: mt.seqElem), true)
        s.forSlots = @[slA, slB]
      inc tc.loopDepth
      for st in s.forBody: tc.checkStmt(st)
      dec tc.loopDepth
      tc.scope = mSaved
      return
    if s.forVars.len == 1 and s.forIter.kind == ekBinary and s.forIter.binOp in ["..", "..<"]:
      discard tc.checkExpr(s.forIter)
      s.forIsRange = true
      s.forRangeIncl = (s.forIter.binOp == "..")
      let saved = tc.scope
      tc.scope = newScope(saved)
      let (_, sl) = tc.allocVarSlot(s.forVars[0], tInt, false)
      s.forSlots.add(sl)
      inc tc.loopDepth
      for st in s.forBody: tc.checkStmt(st)
      dec tc.loopDepth
      tc.scope = saved
      return

    s.forUnpack = false
    # countup(1, 9, step = 2): arrange first, otherwise the fast path below would drop the named argument
    if s.forIter.kind == ekCall and s.forIter.callNamed.len > 0 and s.forIter.callTarget.kind == ekIdent and
       s.forIter.callTarget.identName in ["countup", "countdown"] and
       not tc.scope.lookupSym(s.forIter.callTarget.identName)[0]:
      s.forIter.callArgs = tc.arrangeBuiltinNamed(s.forIter.callTarget.identName, s.forIter.callArgs,
                                                  s.forIter.callNamed, s.line, false)
      s.forIter.callNamed = @[]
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
        of tkSeq: it.seqElem
        of tkStr: tStr
        of tkTable: it.tabKey
        of tkJson: tJson
        else: cfail("TypeError", "Cannot iterate over '" & $it & "'", s.line, tc.curFile)
      let (_, sl) = tc.allocVarSlot(s.forVars[0], elemT, false)
      s.forSlots.add(sl)
    else:
      case it.kind
      of tkTable:
        if it.tabIsSet:
          cfail("TypeError", "A set has no values: iterate it with a single loop variable (for x in s)",
                s.line, tc.curFile)
        let (_, sl0) = tc.allocVarSlot(s.forVars[0], it.tabKey, false)
        let (_, sl1) = tc.allocVarSlot(s.forVars[1], it.tabVal, false)
        s.forSlots = @[sl0, sl1]
      of tkSeq:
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
      of tkJson:
        let (_, sl0) = tc.allocVarSlot(s.forVars[0], tStr, false)
        let (_, sl1) = tc.allocVarSlot(s.forVars[1], tJson, false)
        s.forSlots = @[sl0, sl1]
      else:
        cfail("TypeError", "Two-variable 'for' requires seq[T], Table[K, V], or JsonNode", s.line, tc.curFile)
    inc tc.loopDepth
    for st in s.forBody: tc.checkStmt(st)
    dec tc.loopDepth
    tc.scope = saved

  of skCase:
    let ct = tc.checkExpr(s.caseExpr)
    var coveredEnums: seq[string]
    for br in s.caseBranches:
      for pat in br.pats:
        let vt = tc.checkExpr(pat.val)
        if not sameType(ct, vt):
          cfail("TypeError", "'of' branch value " & $vt & " does not match 'case' type " & $ct, s.line, tc.curFile)
        if pat.isRange:
          let ht = tc.checkExpr(pat.hiVal)
          if not sameType(ct, ht) or ct.kind notin {tkInt, tkEnum, tkStr}:
            cfail("TypeError", "'of a..b' range requires matching int, enum, or string", s.line, tc.curFile)
          if ct.kind == tkEnum:
            let (ok1, t1) = tc.staticLiteralTag(pat.val)
            let (ok2, t2) = tc.staticLiteralTag(pat.hiVal)
            if ok1 and ok2:
              for idx in ct.enumMembers.find(t1) .. ct.enumMembers.find(t2):
                if ct.enumMembers[idx] notin coveredEnums: coveredEnums.add(ct.enumMembers[idx])
        elif ct.kind == tkEnum:
          let (ok, tg) = tc.staticLiteralTag(pat.val)
          if ok and tg notin coveredEnums: coveredEnums.add(tg)
      tc.checkBlockScoped(br.body)
    if s.caseElse.len > 0:
      tc.checkBlockScoped(s.caseElse)
    elif ct.kind == tkEnum:
      var missing: seq[string]
      for m in ct.enumMembers:
        if m notin coveredEnums: missing.add(m)
      if missing.len > 0:
        cfail("TypeError", "Non-exhaustive 'case' for enum '" & ct.enumName &
              "'; missing: " & missing.join(", "), s.line, tc.curFile)

  of skTry:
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
    if s.finallyBody.len > 0:
      tc.checkBlockScoped(s.finallyBody)

  of skRaise:
    if not s.raiseExpr.isNil:
      let rt = tc.checkExpr(s.raiseExpr)
      if not (sameType(rt, tStr) or isExcType(rt)):
        cfail("TypeError", "'raise' needs an exception object (e.g. newException(ValueError, \"msg\")) or a string, got " & $rt,
              s.line, tc.curFile)

  of skProc:
    if s.procGenericNames.len > 0:
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "generic procs must be declared at the top level", s.line, tc.curFile)
      var tmplList = tc.genericProcs.getOrDefault(s.procName)
      tmplList.add(s)
      tc.genericProcs[s.procName] = tmplList   # type-checked when instantiated
      if not tc.curModule.isNil and tc.shouldExport(s.procExported):
        var mList = tc.curModule.genericProcs.getOrDefault(s.procName)
        mList.add(s)
        tc.curModule.genericProcs[s.procName] = mList
      return
    var pTypes: seq[ProcParamType]
    var seenDefault = false
    for p in s.procParams:
      let pt = tc.resolveType(p.typ)
      if not p.defaultExpr.isNil:
        seenDefault = true
        if p.isVar: cfail("TypeError", "'var' parameter cannot have a default value", s.line, tc.curFile)
        if not sameType(pt, tc.checkExpr(p.defaultExpr)):
          cfail("TypeError", "Default value type mismatch for '" & p.name & "'", s.line, tc.curFile)
      elif seenDefault:
        cfail("TypeError", "Required parameter '" & p.name & "' cannot follow default parameter", s.line, tc.curFile)
      pTypes.add(ProcParamType(name: p.name, typ: pt, isVar: p.isVar,
                               hasDefault: not p.defaultExpr.isNil, defaultExpr: p.defaultExpr))
    let retT = tc.resolveType(s.procRet)
    if s.procIsIter:
      if retT.kind == tkVoid:
        cfail("TypeError", "iterator '" & s.procName & "' must declare the type it yields, e.g. iterator " &
              s.procName & "(...): int", s.line, tc.curFile)
      for ipt in pTypes:
        if ipt.isVar:
          cfail("TypeError", "iterator '" & s.procName & "': 'var' parameters are not supported", s.line, tc.curFile)
    if s.procIsConv and (pTypes.len != 1 or pTypes[0].isVar or retT.kind == tkVoid):
      cfail("TypeError", "converter '" & s.procName & "' must take exactly one (non-var) parameter and return a value",
            s.line, tc.curFile)
    let fnT = NType(kind: tkProc, procParams: pTypes, procRet: retT, procIsIter: s.procIsIter,
                    procIsPure: s.procIsFunc)
    s.procResolvedType = fnT
    let (isG, pSlot) = tc.declareProcSym(s.procName, fnT)
    s.procIsGlobal = isG
    s.procSlot = pSlot
    tc.markSymbolExported(s.procName, tc.shouldExport(s.procExported))
    # INVARIANT: a converter is added to tc.convs only AFTER its body was checked (see the end of this
    # branch); otherwise coerceTo() could wrap the body into a call of the converter itself.
    let convInfo = (if s.procIsConv: tc.scope.syms[s.procName] else: SymInfo())

    let savedScope = tc.scope
    let savedRet = tc.curRet
    let savedProcId = tc.curProcId
    let savedLocalCount = tc.curLocalCount
    let newPid = tc.nextProcId; inc tc.nextProcId
    s.procId = newPid
    tc.curProcId = newPid
    tc.curLocalCount = 0
    tc.scope = newScope(savedScope)
    let savedExprBlocks = tc.exprBlockStack
    tc.exprBlockStack = @[]
    tc.fnStack.add((newPid, false))
    s.procResultSlot = -1
    if retT.kind != tkVoid and not s.procIsIter:
      let (_, rSlot) = tc.allocVarSlot("result", retT, true)
      s.procResultSlot = rSlot
    for p in pTypes:
      discard tc.allocVarSlot(p.name, p.typ, p.isVar)
    tc.curRet = retT
    let savedIter = tc.curIsIter
    tc.curIsIter = s.procIsIter
    let savedFunc = tc.curIsFunc
    tc.curIsFunc = s.procIsFunc
    for i in 0 ..< s.procBody.len:
      if i == s.procBody.len - 1 and retT.kind != tkVoid and not s.procIsIter and s.procBody[i].kind == skExpr:
        hintLambda(s.procBody[i].exprStmt, retT)
        let exprT = tc.checkExpr(s.procBody[i].exprStmt)
        if tc.coerceTo(s.procBody[i].exprStmt, exprT, retT):
          s.procBody[i] = Stmt(line: s.procBody[i].line, kind: skReturn, retExpr: s.procBody[i].exprStmt)
          continue
        # NOTE(design): a void last expression is fine (`result` was assigned earlier); any other type must fit.
        if not exprT.isNil and exprT.kind notin {tkVoid, tkNil}:
          cfail("TypeError", "Return type mismatch: expected " & $retT & ", got " & $exprT,
                s.procBody[i].line, tc.curFile)
      tc.checkStmt(s.procBody[i])
      if i == s.procBody.len - 1 and retT.kind != tkVoid and not s.procIsIter:
        let badTail = tailMismatch(s.procBody[i], retT)
        if not badTail.isNil:
          cfail("TypeError", "Return type mismatch: expected " & $retT & ", got " & $badTail,
                s.procBody[i].line, tc.curFile)
        convertTailValue(s.procBody, retT)
    s.procLocalCount = tc.curLocalCount
    s.procUsesUp = tc.fnStack[^1].usesUp
    discard tc.fnStack.pop()
    tc.exprBlockStack = savedExprBlocks
    tc.scope = savedScope
    tc.curRet = savedRet
    tc.curIsIter = savedIter
    tc.curIsFunc = savedFunc
    tc.curProcId = savedProcId
    tc.curLocalCount = savedLocalCount
    if s.procIsConv:
      var keptConvs: seq[tuple[name: string, info: SymInfo]]
      for cv in tc.convs:
        if not (cv.name == s.procName and sigKey(cv.info.typ) == sigKey(fnT)): keptConvs.add(cv)
      keptConvs.add((s.procName, convInfo))
      tc.convs = keptConvs

  of skReturn:
    if s.retIsYield and not tc.curIsIter:
      cfail("TypeError", "'yield' is only allowed inside an iterator", s.line, tc.curFile)
    if tc.curProcId == 0:
      cfail("TypeError", "'return' is only allowed inside a proc", s.line, tc.curFile)
    if tc.curIsIter and not s.retIsYield and not s.retExpr.isNil:
      cfail("TypeError", "'return' in an iterator cannot carry a value; use 'yield'", s.line, tc.curFile)
    if tc.exprBlockStack.len > 0:
      cfail("TypeError", "'return' cannot leave a block expression", s.line, tc.curFile)
    if s.retExpr.isNil:
      if tc.curRet.kind != tkVoid and false: discard # bare 'return' returns 'result'!
    else:
      hintLambda(s.retExpr, tc.curRet)
      let rt = tc.checkExpr(s.retExpr)
      if not tc.coerceTo(s.retExpr, rt, tc.curRet):
        cfail("TypeError", "Return type mismatch: expected " & $tc.curRet & ", got " & $rt, s.line, tc.curFile)

  of skBreak:
    if s.breakLabel.len > 0:
      if s.breakLabel notin tc.blockLabels:
        cfail("TypeError", "'break " & s.breakLabel & "': no enclosing block with that label", s.line, tc.curFile)
      if tc.exprBlockStack.len > 0:
        var li = tc.blockLabels.len - 1
        while li >= 0 and tc.blockLabels[li] != s.breakLabel: dec li
        if li < tc.exprBlockStack[^1].labelBase:
          cfail("TypeError", "'break " & s.breakLabel & "' cannot leave a block expression", s.line, tc.curFile)
    elif tc.loopDepth == 0 and tc.blockDepth == 0:
      cfail("TypeError", "'break' only allowed inside a loop or a block", s.line, tc.curFile)
  of skContinue:
    if tc.loopDepth == 0:
      cfail("TypeError", "'continue' only allowed inside a loop", s.line, tc.curFile)
    if tc.exprBlockStack.len > 0 and tc.loopDepth <= tc.exprBlockStack[^1].loopBase:
      cfail("TypeError", "'continue' cannot leave a block expression", s.line, tc.curFile)
  of skDefer:
    cfail("ParseError", "'defer' must be written inside a statement block", s.line, tc.curFile)
  of skBlock:
    inc tc.blockDepth
    if s.blockLabel.len > 0: tc.blockLabels.add(s.blockLabel)
    tc.checkBlockScoped(s.blockBody)
    if s.blockLabel.len > 0: tc.blockLabels.setLen(tc.blockLabels.len - 1)
    dec tc.blockDepth
  of skDiscard:
    if not s.discardExpr.isNil: discard tc.checkExpr(s.discardExpr)


#========== end - src/11_typechecker_stmt.nim ============

#========== begin - src/15_vm_exec.nim ============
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
    else: Val(kind: vkSeq, vSeq: SeqRef(data: cur.vSeq.data & rhs.vSeq.data))
  else: rhs

proc assignLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, op: string, rhs: Val, line: int) =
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
      let idx = if target.idxFromBack: t.vSeq.data.len - k.vInt else: k.vInt
      if idx < 0 or idx >= t.vSeq.data.len: rfail("Seq index out of bounds", line, "IndexDefect")
      t.vSeq.data[idx] = applyAssignOp(op, t.vSeq.data[idx], rhs)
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
    n = cont.vSeq.data.len
  else:
    for k in cont.vTab.data.keys: keys.add(k)
    n = keys.len
  var idx = 0
  while idx < n:
    if cont.kind == vkSeq:
      if idx >= cont.vSeq.data.len: break
      if s.forMut == 2: vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
      vm.setSlot(s.forIsGlobal, wbSlot, fp, cont.vSeq.data[idx])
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
        if idx < cont.vSeq.data.len: cont.vSeq.data[idx] = nv
      elif cont.vTab.data.hasKey(keys[idx]):
        cont.vTab.data[keys[idx]] = nv
    if stop: return outSig
    inc idx
  ExecSig(kind: sigNone)

proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
  case s.kind
  of skGroup:
    for sub in s.grpStmts:
      let sig = vm.execStmt(fp, curClosure, sub)
      if sig.kind != sigNone: return sig

  of skImport:
    for item in s.impCompiled:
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
      if vm.callUfcsOrExpr(fp, curClosure, s.ifBranches[bi].cond).vBool:
        for si in 0 ..< s.ifBranches[bi].body.len:
          let sig = vm.execStmt(fp, curClosure, s.ifBranches[bi].body[si])
          if sig.kind != sigNone: return sig
        return ExecSig(kind: sigNone)
    for st in s.ifElse:
      let sig = vm.execStmt(fp, curClosure, st)
      if sig.kind != sigNone: return sig

  of skWhile:
    while vm.callUfcsOrExpr(fp, curClosure, s.whileCond).vBool:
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
      let lo = vm.callUfcsOrExpr(fp, curClosure, s.forIter.binLeft).vInt
      var hi = vm.callUfcsOrExpr(fp, curClosure, s.forIter.binRight).vInt
      if not s.forRangeIncl: dec hi
      let slot = s.forSlots[0]
      var idx = lo
      while idx <= hi:
        if s.forIsGlobal: vm.globals[slot] = Val(kind: vkInt, vInt: idx)
        else: vm.regs[fp + slot] = Val(kind: vkInt, vInt: idx)
        for st in s.forBody:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind == sigReturn: return sig
          if sig.kind == sigBreak:
            if sig.label.len > 0: return sig
            return ExecSig(kind: sigNone)
          if sig.kind == sigContinue: break
        inc idx
      return ExecSig(kind: sigNone)

    let it = vm.callUfcsOrExpr(fp, curClosure, s.forIter)
    case it.kind
    of vkSeq:
      # NOTE(design): walks the live seq by index, length fixed at loop start (no copy of the whole seq).
      let seqRef = it.vSeq
      let seqLen = seqRef.data.len
      var idx = -1
      while true:
        inc idx
        if idx >= seqLen or idx >= seqRef.data.len: break
        let item = seqRef.data[idx]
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
    for br in s.caseBranches:
      var matched = false
      for pat in br.pats:
        let pv = vm.callUfcsOrExpr(fp, curClosure, pat.val)
        if pat.isRange:
          let hv = vm.callUfcsOrExpr(fp, curClosure, pat.hiVal)
          case cv.kind
          of vkInt: matched = cv.vInt >= pv.vInt and cv.vInt <= hv.vInt
          of vkEnum: matched = cv.vEnumOrd >= pv.vEnumOrd and cv.vEnumOrd <= hv.vEnumOrd
          of vkStr: matched = cv.vStr >= pv.vStr and cv.vStr <= hv.vStr
          else: discard
        else:
          matched = (cv == pv)
        if matched: break
      if matched:
        for st in br.body:
          let sig = vm.execStmt(fp, curClosure, st)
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
    if s.procGenericNames.len > 0: return ExecSig(kind: sigNone)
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
      if sig.kind == sigBreak and (sig.label.len == 0 or sig.label == s.blockLabel):
        return ExecSig(kind: sigNone)
      if sig.kind != sigNone: return sig

  of skContinue:
    return ExecSig(kind: sigContinue)



#========== end - src/15_vm_exec.nim ============
