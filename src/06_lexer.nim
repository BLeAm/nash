# ==============================================================================
# 4. Indentation-Aware Lexer (Supports &"", """...""", r"", $$?"", =>)
# ==============================================================================
type
  TokKind = enum
    tokEof, tokNewline, tokIndent, tokDedent,
    tokInt, tokFloat, tokBool, tokStr, tokFmtStr,
    tokShellCode, tokShellOut, tokShellBoth, tokBangOut, tokBangBoth, tokIdent,
    tokVar, tokLet, tokConst, tokType, tokEnum, tokTuple, tokObject,
    tokCase, tokOf, tokIf, tokElif, tokElse, tokWhile, tokFor, tokIn, tokNotin,
    tokProc, tokReturn, tokBreak, tokContinue, tokDiscard, tokEcho, tokBlock, tokNil, tokDefer,
    tokTry, tokExcept, tokFinally, tokRaise, tokImport,
    tokAnd, tokOr, tokNot, tokDiv, tokMod,
    tokOp, tokAssign, tokArrow, tokColon, tokComma, tokDot, tokCaret, tokAt, tokDollar,
    tokLParen, tokRParen, tokLBracket, tokRBracket, tokLBrace, tokRBrace

  # For an interpolated string or shell token that holds a '{': the source (line, column) of every byte of `lexeme`.
  InnerMap = ref object
    at: seq[tuple[line, col: int32]]

  LexCursor = object   # turns byte offsets into (line, column); only moves forward
    k, line, lineStart: int

  Token = object
    kind: TokKind
    lexeme: string
    line: int
    spBefore: bool    # whitespace (or a line break) directly before the token; used by command-call syntax (07)
    span: Span        # newline / indent / dedent / eof tokens have an empty range
    inner: InnerMap   # nil except as described at InnerMap

# CONTRACT(06->17,19): single source of truth for highlighting/completion. nashKeywordList must contain EXACTLY the
# words that `tokenize` (below) turns into a keyword/operator token; `python3 tools/check_sync.py` verifies it.
const nashKeywordList = ["var", "let", "const", "type", "enum", "tuple", "object", "case", "of", "if", "elif", "else", "while", "for", "in", "notin", "proc", "iterator", "func", "converter", "template", "return", "yield", "break", "continue", "discard", "echo", "block", "nil", "defer", "try", "except", "finally", "raise", "import", "from", "include", "export", "and", "or", "not", "div", "mod", "xor", "shl", "shr", "ashr", "true", "false"]
const nashWordOperatorList = ["and", "or", "not", "xor", "shl", "shr", "ashr", "div", "mod", "in", "notin", "of"]

# All reserved words (including the word operators and true/false).
proc nashKeywords(): seq[string] = @nashKeywordList
# Operators spelled as words.
proc nashWordOperators(): seq[string] = @nashWordOperatorList
# Words that are identifiers to the lexer but have a meaning in the parser.
proc nashContextualWords(): seq[string] = @["as", "ref"]
# Built-in type names (user types, exception types and generic instances live in `tc.types`).
proc nashTypeNames(): seq[string] =
  @["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "HtmlNode", "seq", "Table", "ref",
    "HashSet", "OrderedSet", "set", "Rune",
    "byte", "uint8", "int8", "int16", "uint16", "int32", "uint32", "int64", "uint64", "uint", "float32", "float64"]

# A run of operator characters that forms ONE user-definable operator (`**`, `|>`, `<->` ...).
# Known operators and `<op><unary prefix>` sequences such as `*-`, `=-`, `==&` keep the old lexing.
proc isCustomOpRun(run: string): bool =
  if run.len < 2: return false
  const knownOps = ["==", "<=", ">=", "+=", "-=", "*=", "=>"]
  if run in knownOps: return false
  var k = 1
  if run[0 ..< 2] in knownOps: k = 2
  for ci in k ..< run.len:
    if run[ci] notin {'-', '+', '~', '$', '@', '^', '&'}: return true
  false

proc readEscapedStr(src: string, i: var int, line: var int, file = "", q = '"', offs: ptr seq[int] = nil): string =
  # `offs`: receives, for every byte of the result, its offset in `src`
  if q == '"' and i + 2 < src.len and src[i] == '"' and src[i+1] == '"' and src[i+2] == '"':
    i += 3
    while i < src.len:
      if i + 2 < src.len and src[i] == '"' and src[i+1] == '"' and src[i+2] == '"':
        i += 3
        return
      if src[i] == '\n': inc line
      if src[i] != '\r':
        result.add(src[i])
        if offs != nil: offs[].add(i)
      inc i
    cfail("LexerError", "Unterminated triple-quoted string \"\"\"", line, file)

  inc i # skip the opening quote
  while i < src.len and src[i] != q:
    if src[i] == '\n':
      if q != '"':
        cfail("LexerError", "Newline in '...' string literal; use \"\"\"...\"\"\" for multiline", line, file)
      cfail("LexerError", "Newline in single-quoted string; use \"\"\"...\"\"\" for multiline", line, file)
    if src[i] == '\\':
      inc i
      if i >= src.len: cfail("LexerError", "Unterminated escape sequence", line, file)
      case src[i]
      of 'n': result.add('\n')
      of 'r': result.add('\r')
      of 't': result.add('\t')
      of 'e': result.add('\x1b')
      of '\\': result.add('\\')
      of '"': result.add('"')
      of '\'': result.add('\'')
      of 'x', 'X':
        # `\xHH`: one raw byte, exactly two hex digits (section 21.2 item 3), e.g. "\x89PNG\r\n\x1a\n"
        if i + 2 >= src.len or src[i+1] notin HexDigits or src[i+2] notin HexDigits:
          cfail("LexerError", "'\\x' needs exactly two hex digits (\\xHH)", line, file)
        result.add(chr(parseHexInt(src[i+1 .. i+2])))
        i += 2
      else: result.add(src[i])
    else:
      result.add(src[i])
    if offs != nil:
      while offs[].len < result.len: offs[].add(i)
    inc i
  if i >= src.len: cfail("LexerError", "Unterminated string literal", line, file)
  inc i

# Nim's literal type suffix after a number: `'u8`, `'i32`, `'f32` (the apostrophe is optional: `255u8`, `1.5f32`).
# Returns (length of the suffix, name of the conversion builtin it stands for) or (0, "") when there is none.
# NOTE(design): `tokenize` rewrites `0xFF'u8` into the four tokens `uint8 ( 0xFF )`, exactly like `f"x"` becomes `f ( "x" )`, so the parser,
# the checker and the VM need no new syntax (section 21.2 item 3). `allowBareF` is false after a hex / binary / octal literal, where a
# suffix without the apostrophe could be mistaken for digits.
proc numSuffixAt(src: string, i: int, allowBareF: bool): (int, string) =
  var j = i
  let quoted = j < src.len and src[j] == '\''
  if quoted: inc j
  if j >= src.len or src[j] notin {'u', 'i', 'f'}: return (0, "")
  let tag = src[j]
  var k = j + 1
  var width = ""
  while k < src.len and src[k] in {'0'..'9'}:
    width.add(src[k])
    inc k
  if k < src.len and src[k] in {'a'..'z', 'A'..'Z', '_'}: return (0, "")     # `5u8x`: the start of a longer word, not a suffix
  if tag == 'f' and not quoted and not allowBareF: return (0, "")
  var name = ""
  case tag
  of 'u':
    if width in ["8", "16", "32", "64"]: name = "uint" & width
  of 'i':
    if width in ["8", "16", "32", "64"]: name = "int" & width
  else:
    if width in ["32", "64"]: name = "float" & width
  if name.len == 0: return (0, "")
  (k - i, name)

# Section 21.8 (round A, D3): a suffixed integer literal must fit its type (`300'u8` is a LexerError; the explicit `byte(300)` still wraps).
# `litMagnitude` is the value of the digits in `radix` (false when it does not fit 64 bits), `suffixedLitFits` the range test:
# a decimal literal of a signed type may use the positive range (or one more when it follows a unary minus: `-128'i8`; int64 stops at
# high(int)), a hex / binary / octal literal or an unsigned type may use all the bits of the type (a bit pattern: `0xFF'i8` is -1 as in Nim).
proc litMagnitude(digits: string, radix: int): (bool, uint64) =
  var v = 0'u64
  let r = uint64(radix)
  for c in digits:
    var d = 99
    case c
    of '0'..'9': d = ord(c) - ord('0')
    of 'a'..'f': d = ord(c) - ord('a') + 10
    of 'A'..'F': d = ord(c) - ord('A') + 10
    else: discard
    if d >= radix: return (false, 0'u64)
    if v > (high(uint64) - uint64(d)) div r: return (false, 0'u64)
    v = v * r + uint64(d)
  (true, v)

proc suffixedLitFits(mag: uint64, fits64: bool, typeName: string, radix: int, negated: bool): bool =
  if not fits64: return false
  var bits = 64
  case typeName
  of "uint8", "int8": bits = 8
  of "uint16", "int16": bits = 16
  of "uint32", "int32": bits = 32
  else: discard
  if radix != 10 or typeName.startsWith("uint"):
    return bits >= 64 or mag <= (1'u64 shl bits) - 1'u64
  if bits >= 64: return mag <= 9223372036854775807'u64
  if negated: return mag <= (1'u64 shl (bits - 1))
  mag <= (1'u64 shl (bits - 1)) - 1'u64

proc readRawStr(src: string, i: var int, line: int, file = "", q = '"'): string =
  inc i # skip the opening quote
  while i < src.len:
    if src[i] == q:
      if i + 1 < src.len and src[i+1] == q:
        result.add(q); i += 2; continue
      inc i
      return
    result.add(src[i])
    inc i
  cfail("LexerError", "Unterminated raw string literal", line, file)

# The raw string after a name: `f"x"`, `f'x'` and Nim's triple-quoted `f"""x"""` (a newline right after the opening quotes is dropped,
# the LAST three quotes of a run close the string, so `f""""x""""` holds `"x"`). `i` is at the opening quote; `line` advances over the
# newlines of a triple-quoted string. A plain `r"""..."""` still goes through readRawStr (unchanged).
proc readGenRawStr(src: string, i: var int, line: var int, file = ""): string =
  if src[i] == '"' and i + 2 < src.len and src[i+1] == '"' and src[i+2] == '"':
    i += 3
    if i < src.len and src[i] == '\r': inc i
    if i < src.len and src[i] == '\n':
      inc i
      inc line
    while i < src.len:
      if i + 2 < src.len and src[i] == '"' and src[i+1] == '"' and src[i+2] == '"':
        while i + 3 < src.len and src[i+3] == '"':
          result.add('"')
          inc i
        i += 3
        return
      if src[i] == '\n': inc line
      if src[i] != '\r': result.add(src[i])
      inc i
    cfail("LexerError", "Unterminated triple-quoted raw string literal", line, file)
  result = readRawStr(src, i, line, file, src[i])

# ---- statement-list parentheses: `( stmt; stmt; value )` and the same over several lines ----
# NOTE(design): line breaks inside brackets are normally dropped. Inside a `(` tokenize emits them as "soft" tokNewline tokens (lexeme
# "s<column of the next line>", or "s;" for an explicit ';'). resolveParenBlocks keeps them, turned into real tokNewline / tokIndent /
# tokDedent, only in a `(` that holds statements and deletes them everywhere else, so every other bracket sees the token stream it always had.
# CONTRACT(06->07): a `(` that holds statements gets the lexeme "(;" (parsePrimary builds a block expression that opens no scope).
type
  ParenFrame = object
    stmtList: bool      # this bracket is a `(` that holds statements
    base: int           # column of its statements; -1 until the first line break inside it
    inds: seq[int]      # columns of the open indented blocks, inds[0] = base

const
  softContinue = {tokOp, tokAssign, tokArrow, tokColon, tokComma, tokDot, tokRParen, tokRBracket, tokRBrace,
                  tokAnd, tokOr, tokIn, tokNotin, tokDiv, tokMod, tokOf, tokElse, tokElif, tokExcept, tokFinally, tokEof}
  softStmtWords = {tokVar, tokLet, tokConst, tokDiscard, tokEcho, tokWhile, tokFor, tokReturn, tokBreak, tokContinue,
                   tokRaise, tokDefer, tokImport, tokType}
  softExprEnds = {tokInt, tokFloat, tokBool, tokStr, tokFmtStr, tokShellCode, tokShellOut, tokShellBoth, tokBangOut,
                  tokBangBoth, tokIdent, tokNil, tokRParen, tokRBracket, tokRBrace, tokBreak, tokContinue}

proc isSoftNl(t: Token): bool = t.kind == tokNewline and t.lexeme.len > 0

# the last token is a unary minus (the one before it does not end an expression): `-128'i8` yes, `x - 128'i8` no (21.8, D3)
proc litNegated(toks: seq[Token]): bool =
  if toks.len == 0 or toks[^1].kind != tokOp or toks[^1].lexeme != "-": return false
  toks.len == 1 or toks[^2].kind notin softExprEnds

# Indentation column of the first line at or after src[start] that is neither blank nor a comment.
proc nextLineIndent(src: string, start: int): int =
  var j = start
  while j < src.len:
    var col = 0
    while j < src.len and src[j] == ' ':
      inc col
      inc j
    if j >= src.len: return 0
    if src[j] in {'\n', '\r', '#'}:
      while j < src.len and src[j] != '\n': inc j
      if j < src.len: inc j
      continue
    return col
  0

# Is the first line at or after src[start] that is neither blank nor a comment a `.name` continuation line?
# pos: index of its '.', or -1; skipped: blank/comment lines before it; col: its indentation.
proc dotContinuation(src: string, start: int): tuple[pos, skipped, col: int] =
  var j = start
  var skipped = 0
  while j < src.len:
    var col = 0
    while j < src.len and src[j] == ' ':
      inc col
      inc j
    if j >= src.len: break
    if src[j] in {'\n', '\r', '#'}:
      while j < src.len and src[j] != '\n': inc j
      inc j
      inc skipped
      continue
    if src[j] == '.' and not (j + 1 < src.len and src[j + 1] == '.'):   # not `..` / `..<`
      return (j, skipped, col)
    break
  (-1, 0, 0)

# Does the `(` at token index `i` (closed at `m`) hold statements? Yes when it starts with a statement keyword, or when a ';' or a line
# break between the end of one expression and the start of the next stands at its top level (nested brackets are skipped).
proc parenHoldsStmts(toks: seq[Token], closeOf: seq[int], i, m: int): bool =
  var f = i + 1
  while f < m and isSoftNl(toks[f]): inc f
  if f >= m: return false
  if toks[f].kind in softStmtWords: return true
  var k = f
  while k < m:
    let tk = toks[k].kind
    if tk in {tokLParen, tokLBracket, tokLBrace}:
      if closeOf[k] <= k: return false
      k = closeOf[k]
    elif isSoftNl(toks[k]):
      if toks[k].lexeme == "s;": return true
      var a = k - 1
      while a > f and isSoftNl(toks[a]): dec a
      var b = k + 1
      while b < m and isSoftNl(toks[b]): inc b
      if toks[a].kind in softExprEnds and toks[b].kind notin softContinue: return true
    inc k
  false

proc resolveParenBlocks(toks: var seq[Token]) =
  var anySoft = false
  for i in 0 ..< toks.len:
    if isSoftNl(toks[i]):
      anySoft = true
      break
  if not anySoft: return

  var closeOf = newSeq[int](toks.len)
  var openStack: seq[int]
  for i in 0 ..< toks.len:
    closeOf[i] = -1
    case toks[i].kind
    of tokLParen, tokLBracket, tokLBrace: openStack.add(i)
    of tokRParen, tokRBracket, tokRBrace:
      if openStack.len > 0: closeOf[openStack.pop()] = i
    else: discard
  var holds = newSeq[bool](toks.len)
  for i in 0 ..< toks.len:
    if toks[i].kind == tokLParen and closeOf[i] > i:
      holds[i] = parenHoldsStmts(toks, closeOf, i, closeOf[i])

  var outp = newSeqOfCap[Token](toks.len)
  var frames: seq[ParenFrame]
  for idx in 0 ..< toks.len:
    let tk = toks[idx].kind
    let ln = toks[idx].line
    let at = Span(sLine: toks[idx].span.sLine, sCol: toks[idx].span.sCol, eLine: toks[idx].span.sLine, eCol: toks[idx].span.sCol)
    if isSoftNl(toks[idx]):
      if frames.len == 0 or not frames[^1].stmtList: continue      # not a statement list: dropped, as before
      var nx = idx + 1
      while nx < toks.len and isSoftNl(toks[nx]): inc nx
      let nextKind = if nx < toks.len: toks[nx].kind else: tokEof
      let atOpen = outp[^1].kind == tokLParen
      if toks[idx].lexeme == "s;":
        if not atOpen and outp[^1].kind notin {tokNewline, tokIndent}:
          outp.add(Token(kind: tokNewline, line: ln, span: at))
        continue
      let col = parseInt(toks[idx].lexeme[1 .. ^1])
      if frames[^1].base < 0:
        frames[^1].base = col
        frames[^1].inds = @[col]
      if nextKind == tokRParen or atOpen: continue                  # the closing ')' flushes pending dedents
      let top = frames[^1].inds[^1]
      if col > top:
        if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln, span: at))
        outp.add(Token(kind: tokIndent, line: ln, span: at))
        frames[^1].inds.add(col)
      elif col < top and frames[^1].inds.len > 1:
        if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln, span: at))
        while frames[^1].inds.len > 1 and col < frames[^1].inds[^1]:
          discard frames[^1].inds.pop()
          outp.add(Token(kind: tokDedent, line: ln, span: at))
      elif outp[^1].kind notin {tokNewline, tokIndent}:
        outp.add(Token(kind: tokNewline, line: ln, span: at))
      continue
    case tk
    of tokLParen, tokLBracket, tokLBrace:
      let isList = tk == tokLParen and holds[idx]
      frames.add(ParenFrame(stmtList: isList, base: -1))
      if isList:
        var opener = toks[idx]
        opener.lexeme = "(;"
        outp.add(opener)
      else:
        outp.add(toks[idx])
    of tokRParen, tokRBracket, tokRBrace:
      if frames.len > 0:
        let fr = frames.pop()
        if fr.stmtList and fr.inds.len > 1:
          if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln, span: at))
          for _ in 1 ..< fr.inds.len: outp.add(Token(kind: tokDedent, line: ln, span: at))
      outp.add(toks[idx])
    else:
      outp.add(toks[idx])
  toks = outp

proc posAt(c: var LexCursor, src: string, k: int): tuple[line, col: int32] =
  while c.k < k and c.k < src.len:
    if src[c.k] == '\n':
      inc c.line
      c.lineStart = c.k + 1
    inc c.k
  (int32(c.line), int32(k - c.lineStart + 1))

proc innerMap(src: string, file: string, start: int, startCur: LexCursor, t: Token): InnerMap =
  var offs: seq[int]
  var q = start
  if t.kind in {tokBangOut, tokBangBoth}:
    q += (if t.kind == tokBangBoth: 2 else: 1)
    while q < src.len and src[q] in Whitespace: inc q
    for k in 0 ..< t.lexeme.len: offs.add(q + k)
  else:
    while q < src.len and src[q] notin {'"', '\''}: inc q
    if q >= src.len: return nil
    var j = q
    var ignored = 0
    discard readEscapedStr(src, j, ignored, file, src[q], addr offs)
  var c = startCur
  result = InnerMap()
  for o in offs: result.at.add(c.posAt(src, o))

# Gives the tokens added since index `first` the range from `start` (cursor `startCur`) to offset `stop`.
proc setSpans(toks: var seq[Token], first: int, src, file: string, start: int, startCur: LexCursor, stop: int) =
  if first >= toks.len: return
  var c = startCur
  let s = c.posAt(src, start)
  let e = c.posAt(src, stop)
  for k in first ..< toks.len:
    let empty = toks[k].kind in {tokNewline, tokIndent, tokDedent, tokEof}
    toks[k].span = Span(sLine: s.line, sCol: s.col, eLine: (if empty: s.line else: e.line), eCol: (if empty: s.col else: e.col))
    if toks[k].kind in {tokFmtStr, tokShellCode, tokShellOut, tokShellBoth, tokBangOut, tokBangBoth} and '{' in toks[k].lexeme:
      toks[k].inner = innerMap(src, file, start, startCur, toks[k])

# `errAt` / `errCur`: where the token being read starts, for the range of a LexerError.
proc tokenizeRaw(src, file: string, firstLine: int, errAt: var int, errCur: var LexCursor): seq[Token] =
  var
    i = 0
    line = firstLine       # `firstLine` > 1 for the {expr} of an interpolated string (07), so its errors name the real line
    indentStack = @[0]
    parenDepth = 0
    parenKinds: seq[char]     # innermost bracket kind: '(' '[' '{', 'P' = a pragma list `{. .}` (25)
    atLineStart = true
    spMark = 0          # tokens before this index already carry their spBefore flag
    spCur = false       # whitespace before the character the current iteration starts at
    cursor = LexCursor(line: firstLine)
    tokStart = 0        # offset where the current token starts
    tokCur = cursor     # `cursor` at that offset
    tokFirst = 0        # index of the first token made from it

  while i < src.len:
    # NOTE(design): an iteration may add several tokens or none; the flag goes to the first token the previous
    # iteration produced (every `continue` of the loop body ends up here as well).
    if result.len > spMark:
      result[spMark].spBefore = spCur
      spMark = result.len
    setSpans(result, tokFirst, src, file, tokStart, tokCur, i)    # the tokens of the previous iteration
    tokFirst = result.len
    tokStart = i
    discard cursor.posAt(src, i)
    tokCur = cursor
    errAt = i
    errCur = cursor
    spCur = i > 0 and src[i - 1] in {' ', '\t', '\n', '\r'}
    if atLineStart and parenDepth == 0:
      var spaces = 0
      while i < src.len and (src[i] == ' ' or src[i] == '\t'):
        if src[i] == '\t':
          cfail("LexerError", "Tabs are not allowed for indentation; use spaces", line, file)
        inc spaces; inc i
      if i >= src.len: break
      if src[i] == '\r': inc i; continue
      if src[i] == '\n': inc line; inc i; continue
      if src[i] == '#':
        while i < src.len and src[i] != '\n': inc i
        continue

      atLineStart = false
      if spaces > indentStack[^1]:
        indentStack.add(spaces)
        result.add(Token(kind: tokIndent, line: line))
      else:
        while spaces < indentStack[^1]:
          discard indentStack.pop()
          result.add(Token(kind: tokDedent, line: line))
        if spaces != indentStack[^1]:
          cfail("LexerError", "Inconsistent indentation level", line, file)

    setSpans(result, tokFirst, src, file, i, cursor, i)          # indent / dedent tokens
    tokFirst = result.len
    tokStart = i
    discard cursor.posAt(src, i)
    tokCur = cursor
    errAt = i
    errCur = cursor
    let ch = src[i]
    case ch
    of ' ', '\t', '\r': inc i
    of '#':
      while i < src.len and src[i] != '\n': inc i
    of '\n':
      let cont = dotContinuation(src, i + 1)
      if parenDepth == 0:
        # No tokNewline / tokIndent: the parser sees one logical line; token line numbers stay the real ones.
        if cont.pos >= 0 and cont.col > indentStack[^1] and result.len > 0 and result[^1].kind notin {tokNewline, tokIndent}:
          line += 1 + cont.skipped
          i = cont.pos
          continue
        if result.len > 0 and result[^1].kind notin {tokNewline, tokIndent}:
          result.add(Token(kind: tokNewline, line: line))
        atLineStart = true
      elif cont.pos < 0 and parenKinds.len > 0 and parenKinds[^1] == '(' and not (result.len > 0 and isSoftNl(result[^1])):
        result.add(Token(kind: tokNewline, lexeme: "s" & $nextLineIndent(src, i + 1), line: line))
      inc line; inc i
    of '(':
      inc parenDepth
      parenKinds.add('(')
      result.add(Token(kind: tokLParen, lexeme: "(", line: line)); inc i
    of ')':
      dec parenDepth
      if parenKinds.len > 0: discard parenKinds.pop()
      result.add(Token(kind: tokRParen, lexeme: ")", line: line)); inc i
    of '[':
      inc parenDepth
      parenKinds.add('[')
      result.add(Token(kind: tokLBracket, lexeme: "[", line: line)); inc i
    of ']':
      dec parenDepth
      if parenKinds.len > 0: discard parenKinds.pop()
      result.add(Token(kind: tokRBracket, lexeme: "]", line: line)); inc i
    of '{':
      inc parenDepth
      # NOTE(design): `{.` (not followed by '.' or a digit) opens a pragma list: tokLBrace with the lexeme "{." (25, D1/D10).
      # No valid set / table literal starts with `{.`: a float needs a digit on both sides of its '.', so `.5` is a tokDot.
      if i + 2 < src.len and src[i+1] == '.' and src[i+2] notin {'.', '0'..'9'}:
        parenKinds.add('P')
        result.add(Token(kind: tokLBrace, lexeme: "{.", line: line)); i += 2
      else:
        parenKinds.add('{')
        result.add(Token(kind: tokLBrace, lexeme: "{", line: line)); inc i
    of '}':
      dec parenDepth
      if parenKinds.len > 0: discard parenKinds.pop()
      result.add(Token(kind: tokRBrace, lexeme: "}", line: line)); inc i
    of ':': result.add(Token(kind: tokColon, lexeme: ":", line: line)); inc i
    of ',': result.add(Token(kind: tokComma, lexeme: ",", line: line)); inc i
    of ';':
      # NOTE(design): `a; b` is lexed exactly like a line break, so after an inline body (`if c: a; b`)
      # `b` belongs to the enclosing block, not to the body (Nim would put it in the body).
      if parenDepth > 0:
        if parenKinds.len == 0 or parenKinds[^1] != '(':
          cfail("LexerError", "Unexpected character ';'", line, file)
        result.add(Token(kind: tokNewline, lexeme: "s;", line: line))      # soft: see resolveParenBlocks
      elif result.len > 0 and result[^1].kind notin {tokNewline, tokIndent}:
        result.add(Token(kind: tokNewline, line: line))
      inc i
    of '^': result.add(Token(kind: tokCaret, lexeme: "^", line: line)); inc i
    of '@': result.add(Token(kind: tokAt, lexeme: "@", line: line)); inc i
    of '.':
      # INVARIANT: `.}` is recognised only while a `{.` is the innermost open bracket, so a table / set literal never sees it.
      if i + 1 < src.len and src[i+1] == '}' and parenKinds.len > 0 and parenKinds[^1] == 'P':
        dec parenDepth
        discard parenKinds.pop()
        result.add(Token(kind: tokRBrace, lexeme: ".}", line: line)); i += 2
      elif i + 2 < src.len and src[i+1] == '.' and src[i+2] == '<':
        result.add(Token(kind: tokOp, lexeme: "..<", line: line)); i += 3
      elif i + 1 < src.len and src[i+1] == '.':
        result.add(Token(kind: tokOp, lexeme: "..", line: line)); i += 2
      else:
        result.add(Token(kind: tokDot, lexeme: ".", line: line)); inc i
    of '$':
      if i + 3 < src.len and src[i+1] == '$' and src[i+2] == '?' and src[i+3] == '"':
        let ln = line; i += 3
        let s = readEscapedStr(src, i, line, file)
        result.add(Token(kind: tokShellBoth, lexeme: s, line: ln))
      elif i + 2 < src.len and src[i+1] == '$' and src[i+2] == '"':
        let ln = line; i += 2
        let s = readEscapedStr(src, i, line, file)
        result.add(Token(kind: tokShellOut, lexeme: s, line: ln))
      elif i + 1 < src.len and src[i+1] == '"':
        let ln = line; inc i
        let s = readEscapedStr(src, i, line, file)
        result.add(Token(kind: tokShellCode, lexeme: s, line: ln))
      else:
        result.add(Token(kind: tokDollar, lexeme: "$", line: line)); inc i
    of '&':
      if i + 1 < src.len and src[i+1] in {'"', '\''}:
        let ln = line; inc i
        let s = readEscapedStr(src, i, line, file, src[i])
        result.add(Token(kind: tokFmtStr, lexeme: s, line: ln))
      elif i + 1 < src.len and src[i+1] == '=':
        result.add(Token(kind: tokAssign, lexeme: "&=", line: line)); i += 2
      else:
        result.add(Token(kind: tokOp, lexeme: "&", line: line)); inc i
    of '`':
      let ln = line
      inc i
      let nameStart = i
      while i < src.len and src[i] != '`' and src[i] != '\n': inc i
      if i >= src.len or src[i] != '`':
        cfail("LexerError", "Unterminated backtick name", ln, file)
      let quoted = src[nameStart ..< i]
      inc i
      if quoted.len == 0: cfail("LexerError", "Empty backtick name", ln, file)
      result.add(Token(kind: tokIdent, lexeme: quoted, line: ln))
    of '\'':
      # NOTE(design): there is no char type, so '...' is just another way to write a string (same escapes as "...").
      let ln = line
      let s = readEscapedStr(src, i, line, file, '\'')
      result.add(Token(kind: tokStr, lexeme: s, line: ln))
    of '"':
      let ln = line
      let s = readEscapedStr(src, i, line, file)
      result.add(Token(kind: tokStr, lexeme: s, line: ln))
    of '!':
      let two = if i + 1 < src.len: src[i .. i+1] else: ""
      if two == "!=":
        result.add(Token(kind: tokOp, lexeme: "!=", line: line)); i += 2
      elif i + 1 < src.len and src[i+1] == '?':
        let ln = line; i += 2
        let start = i
        while i < src.len and src[i] notin {'\n', '\r'}: inc i
        let raw = src[start ..< i].strip()
        result.add(Token(kind: tokBangBoth, lexeme: raw, line: ln))
      else:
        let ln = line; inc i
        let start = i
        while i < src.len and src[i] notin {'\n', '\r'}: inc i
        let raw = src[start ..< i].strip()
        result.add(Token(kind: tokBangOut, lexeme: raw, line: ln))
    of '+', '-', '*', '/', '=', '<', '>', '%', '|', '~', '?':
      var runEnd = i
      while runEnd < src.len and src[runEnd] in {'+', '-', '*', '/', '=', '<', '>', '%', '|', '~', '?', '&', '^', '@', '$'}:
        inc runEnd
      let two = if i + 1 < src.len: src[i .. i+1] else: ""
      if isCustomOpRun(src[i ..< runEnd]):
        result.add(Token(kind: tokOp, lexeme: src[i ..< runEnd], line: line)); i = runEnd
      elif ch in {'%', '|', '~', '?'}:
        result.add(Token(kind: tokOp, lexeme: $ch, line: line)); inc i
      elif two == "=>":
        result.add(Token(kind: tokArrow, lexeme: "=>", line: line)); i += 2
      elif two in ["==", "!=", "<=", ">="]:
        result.add(Token(kind: tokOp, lexeme: two, line: line)); i += 2
      elif two in ["+=", "-=", "*="]:
        result.add(Token(kind: tokAssign, lexeme: two, line: line)); i += 2
      elif ch == '=':
        result.add(Token(kind: tokAssign, lexeme: "=", line: line)); inc i
      else:
        result.add(Token(kind: tokOp, lexeme: $ch, line: line)); inc i
    of '0'..'9':
      let start = i
      if src[i] == '0' and i + 1 < src.len and src[i+1] in {'x', 'X', 'b', 'B', 'o', 'O'}:
        let radix = src[i+1].toLowerAscii()
        i += 2
        let dStart = i
        while i < src.len and src[i] in {'0'..'9', 'a'..'z', 'A'..'Z', '_'}:
          if src[i] in {'u', 'i'} and numSuffixAt(src, i, false)[0] > 0: break      # `0xFFu8`: the suffix is not a digit
          inc i
        let digits = src[dStart ..< i].replace("_", "")
        var litVal = 0
        try:
          if digits.len == 0: raise newException(ValueError, "empty literal")
          litVal = case radix
            of 'x': parseHexInt(digits)
            of 'b': parseBinInt(digits)
            else: parseOctInt(digits)
        except ValueError:
          cfail("LexerError", "Invalid integer literal '" & src[start ..< i] & "'", line, file)
        let (hexSufLen, hexSufName) = numSuffixAt(src, i, false)
        if hexSufLen > 0:
          if hexSufName.startsWith("float"):
            cfail("LexerError", "a float suffix cannot follow the integer literal '" & src[start ..< i] & "'", line, file)
          let radixN = (if radix == 'x': 16 elif radix == 'b': 2 else: 8)
          let (fitsH, magH) = litMagnitude(digits, radixN)
          if not suffixedLitFits(magH, fitsH, hexSufName, radixN, false):
            cfail("LexerError", "Integer literal '" & src[start ..< i + hexSufLen] & "' is out of range for " & hexSufName, line, file)
          i += hexSufLen
          result.add(Token(kind: tokIdent, lexeme: hexSufName, line: line))
          result.add(Token(kind: tokLParen, lexeme: "(", line: line))
          result.add(Token(kind: tokInt, lexeme: $litVal, line: line))
          result.add(Token(kind: tokRParen, lexeme: ")", line: line))
          continue
        result.add(Token(kind: tokInt, lexeme: $litVal, line: line))
        continue
      var isFloat = false
      while i < src.len and src[i] in {'0'..'9', '_'}: inc i
      if i + 1 < src.len and src[i] == '.' and src[i+1] in {'0'..'9'}:
        isFloat = true; inc i
        while i < src.len and src[i] in {'0'..'9', '_'}: inc i
      let numStr = src[start ..< i].replace("_", "")
      let (decSufLen, decSufName) = numSuffixAt(src, i, true)
      if decSufLen > 0:
        if isFloat and not decSufName.startsWith("float"):
          cfail("LexerError", "an integer suffix cannot follow the float literal '" & numStr & "'", line, file)
        i += decSufLen
        if not isFloat and not decSufName.startsWith("float") and decSufName != "uint64":
          let (fitsD, magD) = litMagnitude(numStr, 10)
          if not suffixedLitFits(magD, fitsD, decSufName, 10, litNegated(result)):
            cfail("LexerError", "Integer literal '" & src[start ..< i] & "' is out of range for " & decSufName, line, file)
        # `18446744073709551615'u64`: above high(int) the token carries the two's complement bit pattern (a negative number), the same
        # as a hex literal such as 0xFFFFFFFFFFFFFFFF'u64; above 2^64-1 it is a LexerError (rev 96).
        var litLex = numStr
        if not isFloat and decSufName == "uint64" and numStr.len >= 19:
          try:
            let bigU = parseBiggestUInt(numStr)
            if bigU > uint64(high(int)): litLex = $cast[int](bigU)
          except ValueError:
            cfail("LexerError", "Integer literal '" & numStr & "' is out of range for uint64", line, file)
        result.add(Token(kind: tokIdent, lexeme: decSufName, line: line))
        result.add(Token(kind: tokLParen, lexeme: "(", line: line))
        result.add(Token(kind: (if isFloat: tokFloat else: tokInt), lexeme: litLex, line: line))
        result.add(Token(kind: tokRParen, lexeme: ")", line: line))
        continue
      result.add(Token(kind: (if isFloat: tokFloat else: tokInt), lexeme: numStr, line: line))
    of 'a'..'z', 'A'..'Z', '_':
      let start = i
      while i < src.len and src[i] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}: inc i
      let word = src[start ..< i]
      if word == "r" and i < src.len and src[i] in {'"', '\''}:
        let ln = line
        result.add(Token(kind: tokStr, lexeme: readRawStr(src, i, ln, file, src[i]), line: ln))
        continue
      if word == "re" and i < src.len and src[i] in {'"', '\''}:
        # re"pattern" (raw string) is sugar for re("pattern")
        let ln = line
        let rawPat = readRawStr(src, i, ln, file, src[i])
        result.add(Token(kind: tokIdent, lexeme: "re", line: ln))
        result.add(Token(kind: tokLParen, lexeme: "(", line: ln))
        result.add(Token(kind: tokStr, lexeme: rawPat, line: ln))
        result.add(Token(kind: tokRParen, lexeme: ")", line: ln))
        continue
      if word == "fmt" and i < src.len and src[i] in {'"', '\''}:
        let ln = line
        result.add(Token(kind: tokFmtStr, lexeme: readEscapedStr(src, i, line, file, src[i]), line: ln))
        continue
      let k = case word
        of "var": tokVar
        of "let": tokLet
        of "const": tokConst
        of "type": tokType
        of "enum": tokEnum
        of "tuple": tokTuple
        of "object": tokObject
        of "case": tokCase
        of "of": tokOf
        of "if": tokIf
        of "elif": tokElif
        of "else": tokElse
        of "while": tokWhile
        of "for": tokFor
        of "in": tokIn
        of "notin": tokNotin
        of "proc", "iterator", "func", "converter", "template": tokProc
        of "return", "yield": tokReturn
        of "break": tokBreak
        of "continue": tokContinue
        of "discard": tokDiscard
        of "echo": tokEcho
        of "block": tokBlock
        of "nil": tokNil
        of "defer": tokDefer
        of "try": tokTry
        of "except": tokExcept
        of "finally": tokFinally
        of "raise": tokRaise
        of "import", "from", "include", "export": tokImport
        of "and": tokAnd
        of "or": tokOr
        of "not": tokNot
        of "div": tokDiv
        of "mod": tokMod
        of "xor", "shl", "shr", "ashr": tokOp
        of "true", "false": tokBool
        else: tokIdent
      if k == tokIdent and i < src.len and src[i] in {'"', '\''}:
        # NOTE(design): Nim's generalized raw string literal: `f"text"` is `f(r"text")` (no escapes, a doubled quote is one quote).
        # The `(` has no whitespace before it (spBefore stays false), so the result is an ordinary call, never a command call.
        let ln = line
        let rawArg = readGenRawStr(src, i, line, file)
        result.add(Token(kind: tokIdent, lexeme: word, line: ln))
        result.add(Token(kind: tokLParen, lexeme: "(", line: ln))
        result.add(Token(kind: tokStr, lexeme: rawArg, line: ln))
        result.add(Token(kind: tokRParen, lexeme: ")", line: ln))
        continue
      result.add(Token(kind: k, lexeme: word, line: line))
    else:
      cfail("LexerError", "Unexpected character '" & $ch & "'", line, file)

  if result.len > spMark:
    result[spMark].spBefore = spCur
  setSpans(result, tokFirst, src, file, tokStart, tokCur, min(i, src.len))
  resolveParenBlocks(result)
  tokFirst = result.len
  if result.len > 0 and result[^1].kind != tokNewline:
    result.add(Token(kind: tokNewline, line: line))
  while indentStack.len > 1:
    discard indentStack.pop()
    result.add(Token(kind: tokDedent, line: line))
  result.add(Token(kind: tokEof, line: line))
  setSpans(result, tokFirst, src, file, src.len, cursor, src.len)

proc tokenize(src: string, file = "", firstLine = 1): seq[Token] =
  var errAt = 0
  var errCur = LexCursor(line: firstLine)
  try:
    result = tokenizeRaw(src, file, firstLine, errAt, errCur)
  except NashCompileError as e:
    var c = errCur
    let s = c.posAt(src, errAt)
    var width = 1'i32        # the whole UTF-8 character
    while errAt + width < src.len and (ord(src[errAt + width]) and 0xC0) == 0x80: inc width
    e.span = Span(sLine: s.line, sCol: s.col, eLine: s.line, eCol: s.col + width)
    raise

