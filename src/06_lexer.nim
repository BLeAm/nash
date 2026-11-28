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

  Token = object
    kind: TokKind
    lexeme: string
    line: int
    spBefore: bool    # whitespace (or a line break) directly before the token; used by command-call syntax (07)

# CONTRACT(06->17,19): single source of truth for highlighting/completion. nashKeywordList must contain EXACTLY the
# words that `tokenize` (below) turns into a keyword/operator token; `python3 tools/check_sync.py` verifies it.
const nashKeywordList = ["var", "let", "const", "type", "enum", "tuple", "object", "case", "of", "if", "elif", "else", "while", "for", "in", "notin", "proc", "iterator", "func", "converter", "return", "yield", "break", "continue", "discard", "echo", "block", "nil", "defer", "try", "except", "finally", "raise", "import", "and", "or", "not", "div", "mod", "xor", "shl", "shr", "ashr", "true", "false"]
const nashWordOperatorList = ["and", "or", "not", "xor", "shl", "shr", "ashr", "div", "mod", "in", "notin", "of"]

# All reserved words (including the word operators and true/false).
proc nashKeywords(): seq[string] = @nashKeywordList
# Operators spelled as words.
proc nashWordOperators(): seq[string] = @nashWordOperatorList
# Words that are identifiers to the lexer but have a meaning in the parser.
proc nashContextualWords(): seq[string] = @["as", "ref"]
# Built-in type names (user types, exception types and generic instances live in `tc.types`).
proc nashTypeNames(): seq[string] =
  @["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "seq", "Table", "ref",
    "HashSet", "OrderedSet", "set"]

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

proc readEscapedStr(src: string, i: var int, line: var int, file = ""): string =
  if i + 2 < src.len and src[i] == '"' and src[i+1] == '"' and src[i+2] == '"':
    i += 3
    while i < src.len:
      if i + 2 < src.len and src[i] == '"' and src[i+1] == '"' and src[i+2] == '"':
        i += 3
        return
      if src[i] == '\n': inc line
      if src[i] != '\r': result.add(src[i])
      inc i
    cfail("LexerError", "Unterminated triple-quoted string \"\"\"", line, file)

  inc i # skip '"'
  while i < src.len and src[i] != '"':
    if src[i] == '\n':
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
      else: result.add(src[i])
    else:
      result.add(src[i])
    inc i
  if i >= src.len: cfail("LexerError", "Unterminated string literal", line, file)
  inc i

proc readRawStr(src: string, i: var int, line: int, file = ""): string =
  inc i # skip '"'
  while i < src.len:
    if src[i] == '"':
      if i + 1 < src.len and src[i+1] == '"':
        result.add('"'); i += 2; continue
      inc i
      return
    result.add(src[i])
    inc i
  cfail("LexerError", "Unterminated raw string literal", line, file)

proc tokenize(src: string, file = ""): seq[Token] =
  var
    i = 0
    line = 1
    indentStack = @[0]
    parenDepth = 0
    atLineStart = true
    spMark = 0          # tokens before this index already carry their spBefore flag
    spCur = false       # whitespace before the character the current iteration starts at

  while i < src.len:
    # NOTE(design): an iteration may add several tokens or none; the flag goes to the first token the previous
    # iteration produced (every `continue` of the loop body ends up here as well).
    if result.len > spMark:
      result[spMark].spBefore = spCur
      spMark = result.len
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

    let ch = src[i]
    case ch
    of ' ', '\t', '\r': inc i
    of '#':
      while i < src.len and src[i] != '\n': inc i
    of '\n':
      if parenDepth == 0:
        if result.len > 0 and result[^1].kind notin {tokNewline, tokIndent}:
          result.add(Token(kind: tokNewline, line: line))
        atLineStart = true
      inc line; inc i
    of '(': inc parenDepth; result.add(Token(kind: tokLParen, lexeme: "(", line: line)); inc i
    of ')': dec parenDepth; result.add(Token(kind: tokRParen, lexeme: ")", line: line)); inc i
    of '[': inc parenDepth; result.add(Token(kind: tokLBracket, lexeme: "[", line: line)); inc i
    of ']': dec parenDepth; result.add(Token(kind: tokRBracket, lexeme: "]", line: line)); inc i
    of '{': inc parenDepth; result.add(Token(kind: tokLBrace, lexeme: "{", line: line)); inc i
    of '}': dec parenDepth; result.add(Token(kind: tokRBrace, lexeme: "}", line: line)); inc i
    of ':': result.add(Token(kind: tokColon, lexeme: ":", line: line)); inc i
    of ',': result.add(Token(kind: tokComma, lexeme: ",", line: line)); inc i
    of ';':
      # NOTE(design): `a; b` is lexed exactly like a line break, so after an inline body (`if c: a; b`)
      # `b` belongs to the enclosing block, not to the body (Nim would put it in the body).
      if parenDepth > 0:
        cfail("LexerError", "Unexpected character ';'", line, file)
      if result.len > 0 and result[^1].kind notin {tokNewline, tokIndent}:
        result.add(Token(kind: tokNewline, line: line))
      inc i
    of '^': result.add(Token(kind: tokCaret, lexeme: "^", line: line)); inc i
    of '@': result.add(Token(kind: tokAt, lexeme: "@", line: line)); inc i
    of '.':
      if i + 2 < src.len and src[i+1] == '.' and src[i+2] == '<':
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
      if i + 1 < src.len and src[i+1] == '"':
        let ln = line; inc i
        let s = readEscapedStr(src, i, line, file)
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
      let ln = line; inc i
      var cStr = ""
      if i < src.len and src[i] == '\\':
        inc i
        if i >= src.len: cfail("LexerError", "Unterminated char literal", ln, file)
        case src[i]
        of 'n': cStr = "\n"
        of 'r': cStr = "\r"
        of 't': cStr = "\t"
        of '\\': cStr = "\\"
        of '\'': cStr = "'"
        else: cStr = $src[i]
        inc i
      elif i < src.len:
        cStr = $src[i]; inc i
      if i >= src.len or src[i] != '\'':
        cfail("LexerError", "Expected closing ''' for char literal", ln, file)
      inc i
      result.add(Token(kind: tokStr, lexeme: cStr, line: ln))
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
        while i < src.len and src[i] in {'0'..'9', 'a'..'z', 'A'..'Z', '_'}: inc i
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
        result.add(Token(kind: tokInt, lexeme: $litVal, line: line))
        continue
      var isFloat = false
      while i < src.len and src[i] in {'0'..'9', '_'}: inc i
      if i + 1 < src.len and src[i] == '.' and src[i+1] in {'0'..'9'}:
        isFloat = true; inc i
        while i < src.len and src[i] in {'0'..'9', '_'}: inc i
      let numStr = src[start ..< i].replace("_", "")
      result.add(Token(kind: (if isFloat: tokFloat else: tokInt), lexeme: numStr, line: line))
    of 'a'..'z', 'A'..'Z', '_':
      let start = i
      while i < src.len and src[i] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}: inc i
      let word = src[start ..< i]
      if word == "r" and i < src.len and src[i] == '"':
        let ln = line
        result.add(Token(kind: tokStr, lexeme: readRawStr(src, i, ln, file), line: ln))
        continue
      if word == "re" and i < src.len and src[i] == '"':
        # re"pattern" (raw string) is sugar for re("pattern")
        let ln = line
        let rawPat = readRawStr(src, i, ln, file)
        result.add(Token(kind: tokIdent, lexeme: "re", line: ln))
        result.add(Token(kind: tokLParen, lexeme: "(", line: ln))
        result.add(Token(kind: tokStr, lexeme: rawPat, line: ln))
        result.add(Token(kind: tokRParen, lexeme: ")", line: ln))
        continue
      if word == "fmt" and i < src.len and src[i] == '"':
        let ln = line
        result.add(Token(kind: tokFmtStr, lexeme: readEscapedStr(src, i, line, file), line: ln))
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
        of "proc", "iterator", "func", "converter": tokProc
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
        of "import": tokImport
        of "and": tokAnd
        of "or": tokOr
        of "not": tokNot
        of "div": tokDiv
        of "mod": tokMod
        of "xor", "shl", "shr", "ashr": tokOp
        of "true", "false": tokBool
        else: tokIdent
      result.add(Token(kind: k, lexeme: word, line: line))
    else:
      cfail("LexerError", "Unexpected character '" & $ch & "'", line, file)

  if result.len > spMark:
    result[spMark].spBefore = spCur
  if result.len > 0 and result[^1].kind != tokNewline:
    result.add(Token(kind: tokNewline, line: line))
  while indentStack.len > 1:
    discard indentStack.pop()
    result.add(Token(kind: tokDedent, line: line))
  result.add(Token(kind: tokEof, line: line))

