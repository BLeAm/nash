#!/usr/bin/env python3
"""Roadmap 28, round L0 (lsp-0-positions): source ranges in the lexer, parser and AST.
Base: dev-lsp 1aaf4e2. Run from the repository root (--dry-run first)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("lsp-0-positions", title="source ranges (roadmap 28, L0)")

p.edit('src/01_diagnostics.nim', "hunk 1",
'type\n  NashCompileError = object of CatchableError\n',
'type\n  # A source range (roadmap 28, L0). Lines and columns are 1-based, columns count BYTES, the end is exclusive.\n  # `sLine == 0` means "unknown" (nodes and tokens made by the program itself).\n  Span = object\n    sLine, sCol, eLine, eCol: int32\n\n  NashCompileError = object of CatchableError\n')

p.edit('src/01_diagnostics.nim', "hunk 2",
'    file: string\n\n',
'    file: string\n    span: Span          # where the error is; unknown = only `line` is valid. Not part of the message text.\n\n')

p.edit('src/01_diagnostics.nim', "hunk 3",
'\nproc cfail(kind, msg: string, line = 0, file = "") {.noreturn.} =\n  let loc = (if file.len > 0: extractFilename(file) & ":" else: "") &\n',
'\nproc cfail(kind, msg: string, line = 0, file = "", span = Span()) {.noreturn.} =\n  let loc = (if file.len > 0: extractFilename(file) & ":" else: "") &\n')

p.edit('src/01_diagnostics.nim', "hunk 4",
'  e.file = file\n  raise e\n',
'  e.file = file\n  e.span = span\n  raise e\n')

p.edit('src/04_types_ast.nim', "hunk 1",
'    line: int\n    isRef: bool\n',
'    line: int\n    span: Span\n    isRef: bool\n')

p.edit('src/04_types_ast.nim', "hunk 2",
'    name: string\n    typ: TypeNode\n',
'    name: string\n    span: Span                  # the parameter name\n    typ: TypeNode\n')

p.edit('src/04_types_ast.nim', "hunk 3",
'  Expr = ref object\n    line: int\n    typ: NType\n',
'  Expr = ref object\n    line: int                   # the line error messages use (for some nodes the line of the operator or bracket)\n    span: Span                  # the whole expression as written, without surrounding parentheses\n    typ: NType\n')

p.edit('src/04_types_ast.nim', "hunk 4",
'    line: int\n    isValue: bool        # tail expression whose value feeds a block expression (if/case/try)\n',
'    line: int\n    span: Span           # first to last token of the statement, its blocks included\n    nameSpan: Span       # the declared name of an skProc, skTypeDecl or single-name skVar; unknown otherwise\n    isValue: bool        # tail expression whose value feeds a block expression (if/case/try)\n')

p.edit('src/06_lexer.nim', "hunk 1",
'\n  Token = object\n',
"\n  # For an interpolated string or shell token that holds a '{': the source (line, column) of every byte of `lexeme`.\n  InnerMap = ref object\n    at: seq[tuple[line, col: int32]]\n\n  LexCursor = object   # turns byte offsets into (line, column); only moves forward\n    k, line, lineStart: int\n\n  Token = object\n")

p.edit('src/06_lexer.nim', "hunk 2",
'    spBefore: bool    # whitespace (or a line break) directly before the token; used by command-call syntax (07)\n\n',
'    spBefore: bool    # whitespace (or a line break) directly before the token; used by command-call syntax (07)\n    span: Span        # newline / indent / dedent / eof tokens have an empty range\n    inner: InnerMap   # nil except as described at InnerMap\n\n')

p.edit('src/06_lexer.nim', "hunk 3",
'\nproc readEscapedStr(src: string, i: var int, line: var int, file = "", q = \'"\'): string =\n  if q == \'"\' and i + 2 < src.len and src[i] == \'"\' and src[i+1] == \'"\' and src[i+2] == \'"\':\n',
'\nproc readEscapedStr(src: string, i: var int, line: var int, file = "", q = \'"\', offs: ptr seq[int] = nil): string =\n  # `offs`: receives, for every byte of the result, its offset in `src`\n  if q == \'"\' and i + 2 < src.len and src[i] == \'"\' and src[i+1] == \'"\' and src[i+2] == \'"\':\n')

p.edit('src/06_lexer.nim', "hunk 4",
'        return\n      if src[i] == \'\\n\': inc line\n      if src[i] != \'\\r\': result.add(src[i])\n      inc i\n    cfail("LexerError", "Unterminated triple-quoted string \\"\\"\\"", line, file)\n',
'        return\n      if src[i] == \'\\n\': inc line\n      if src[i] != \'\\r\':\n        result.add(src[i])\n        if offs != nil: offs[].add(i)\n      inc i\n    cfail("LexerError", "Unterminated triple-quoted string \\"\\"\\"", line, file)\n')

p.edit('src/06_lexer.nim', "hunk 5",
'      result.add(src[i])\n    inc i\n',
'      result.add(src[i])\n    if offs != nil:\n      while offs[].len < result.len: offs[].add(i)\n    inc i\n')

p.edit('src/06_lexer.nim', "hunk 6",
'    let ln = toks[idx].line\n    if isSoftNl(toks[idx]):\n',
'    let ln = toks[idx].line\n    let at = Span(sLine: toks[idx].span.sLine, sCol: toks[idx].span.sCol, eLine: toks[idx].span.sLine, eCol: toks[idx].span.sCol)\n    if isSoftNl(toks[idx]):\n')

p.edit('src/06_lexer.nim', "hunk 7",
'        if not atOpen and outp[^1].kind notin {tokNewline, tokIndent}:\n          outp.add(Token(kind: tokNewline, line: ln))\n        continue\n',
'        if not atOpen and outp[^1].kind notin {tokNewline, tokIndent}:\n          outp.add(Token(kind: tokNewline, line: ln, span: at))\n        continue\n')

p.edit('src/06_lexer.nim', "hunk 8",
'      if col > top:\n        if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln))\n        outp.add(Token(kind: tokIndent, line: ln))\n        frames[^1].inds.add(col)\n      elif col < top and frames[^1].inds.len > 1:\n        if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln))\n        while frames[^1].inds.len > 1 and col < frames[^1].inds[^1]:\n          discard frames[^1].inds.pop()\n          outp.add(Token(kind: tokDedent, line: ln))\n      elif outp[^1].kind notin {tokNewline, tokIndent}:\n        outp.add(Token(kind: tokNewline, line: ln))\n      continue\n',
'      if col > top:\n        if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln, span: at))\n        outp.add(Token(kind: tokIndent, line: ln, span: at))\n        frames[^1].inds.add(col)\n      elif col < top and frames[^1].inds.len > 1:\n        if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln, span: at))\n        while frames[^1].inds.len > 1 and col < frames[^1].inds[^1]:\n          discard frames[^1].inds.pop()\n          outp.add(Token(kind: tokDedent, line: ln, span: at))\n      elif outp[^1].kind notin {tokNewline, tokIndent}:\n        outp.add(Token(kind: tokNewline, line: ln, span: at))\n      continue\n')

p.edit('src/06_lexer.nim', "hunk 9",
'        if fr.stmtList and fr.inds.len > 1:\n          if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln))\n          for _ in 1 ..< fr.inds.len: outp.add(Token(kind: tokDedent, line: ln))\n      outp.add(toks[idx])\n',
'        if fr.stmtList and fr.inds.len > 1:\n          if outp[^1].kind notin {tokNewline, tokIndent}: outp.add(Token(kind: tokNewline, line: ln, span: at))\n          for _ in 1 ..< fr.inds.len: outp.add(Token(kind: tokDedent, line: ln, span: at))\n      outp.add(toks[idx])\n')

p.edit('src/06_lexer.nim', "hunk 10",
'\nproc tokenize(src: string, file = "", firstLine = 1): seq[Token] =\n  var\n',
'\nproc posAt(c: var LexCursor, src: string, k: int): tuple[line, col: int32] =\n  while c.k < k and c.k < src.len:\n    if src[c.k] == \'\\n\':\n      inc c.line\n      c.lineStart = c.k + 1\n    inc c.k\n  (int32(c.line), int32(k - c.lineStart + 1))\n\nproc innerMap(src: string, file: string, start: int, startCur: LexCursor, t: Token): InnerMap =\n  var offs: seq[int]\n  var q = start\n  if t.kind in {tokBangOut, tokBangBoth}:\n    q += (if t.kind == tokBangBoth: 2 else: 1)\n    while q < src.len and src[q] in Whitespace: inc q\n    for k in 0 ..< t.lexeme.len: offs.add(q + k)\n  else:\n    while q < src.len and src[q] notin {\'"\', \'\\\'\'}: inc q\n    if q >= src.len: return nil\n    var j = q\n    var ignored = 0\n    discard readEscapedStr(src, j, ignored, file, src[q], addr offs)\n  var c = startCur\n  result = InnerMap()\n  for o in offs: result.at.add(c.posAt(src, o))\n\n# Gives the tokens added since index `first` the range from `start` (cursor `startCur`) to offset `stop`.\nproc setSpans(toks: var seq[Token], first: int, src, file: string, start: int, startCur: LexCursor, stop: int) =\n  if first >= toks.len: return\n  var c = startCur\n  let s = c.posAt(src, start)\n  let e = c.posAt(src, stop)\n  for k in first ..< toks.len:\n    let empty = toks[k].kind in {tokNewline, tokIndent, tokDedent, tokEof}\n    toks[k].span = Span(sLine: s.line, sCol: s.col, eLine: (if empty: s.line else: e.line), eCol: (if empty: s.col else: e.col))\n    if toks[k].kind in {tokFmtStr, tokShellCode, tokShellOut, tokShellBoth, tokBangOut, tokBangBoth} and \'{\' in toks[k].lexeme:\n      toks[k].inner = innerMap(src, file, start, startCur, toks[k])\n\n# `errAt` / `errCur`: where the token being read starts, for the range of a LexerError.\nproc tokenizeRaw(src, file: string, firstLine: int, errAt: var int, errCur: var LexCursor): seq[Token] =\n  var\n')

p.edit('src/06_lexer.nim', "hunk 11",
'    spCur = false       # whitespace before the character the current iteration starts at\n\n',
'    spCur = false       # whitespace before the character the current iteration starts at\n    cursor = LexCursor(line: firstLine)\n    tokStart = 0        # offset where the current token starts\n    tokCur = cursor     # `cursor` at that offset\n    tokFirst = 0        # index of the first token made from it\n\n')

p.edit('src/06_lexer.nim', "hunk 12",
"      spMark = result.len\n    spCur = i > 0 and src[i - 1] in {' ', '\\t', '\\n', '\\r'}\n",
"      spMark = result.len\n    setSpans(result, tokFirst, src, file, tokStart, tokCur, i)    # the tokens of the previous iteration\n    tokFirst = result.len\n    tokStart = i\n    discard cursor.posAt(src, i)\n    tokCur = cursor\n    errAt = i\n    errCur = cursor\n    spCur = i > 0 and src[i - 1] in {' ', '\\t', '\\n', '\\r'}\n")

p.edit('src/06_lexer.nim', "hunk 13",
'\n    let ch = src[i]\n',
'\n    setSpans(result, tokFirst, src, file, i, cursor, i)          # indent / dedent tokens\n    tokFirst = result.len\n    tokStart = i\n    discard cursor.posAt(src, i)\n    tokCur = cursor\n    errAt = i\n    errCur = cursor\n    let ch = src[i]\n')

p.edit('src/06_lexer.nim', "hunk 14",
'    result[spMark].spBefore = spCur\n  resolveParenBlocks(result)\n  if result.len > 0 and result[^1].kind != tokNewline:\n',
'    result[spMark].spBefore = spCur\n  setSpans(result, tokFirst, src, file, tokStart, tokCur, min(i, src.len))\n  resolveParenBlocks(result)\n  tokFirst = result.len\n  if result.len > 0 and result[^1].kind != tokNewline:\n')

p.edit('src/06_lexer.nim', "hunk 15",
'  result.add(Token(kind: tokEof, line: line))\n\n',
'  result.add(Token(kind: tokEof, line: line))\n  setSpans(result, tokFirst, src, file, src.len, cursor, src.len)\n\nproc tokenize(src: string, file = "", firstLine = 1): seq[Token] =\n  var errAt = 0\n  var errCur = LexCursor(line: firstLine)\n  try:\n    result = tokenizeRaw(src, file, firstLine, errAt, errCur)\n  except NashCompileError as e:\n    var c = errCur\n    let s = c.posAt(src, errAt)\n    var width = 1\'i32        # the whole UTF-8 character\n    while errAt + width < src.len and (ord(src[errAt + width]) and 0xC0) == 0x80: inc width\n    e.span = Span(sLine: s.line, sCol: s.col, eLine: s.line, eCol: s.col + width)\n    raise\n\n')

p.edit('src/07_parser.nim', "hunk 1",
'\nproc expect(p: var Parser, k: TokKind, msg = ""): Token =\n',
'\n# The range from token `lo` to the last consumed token that is not layout. Unknown when either of them is.\nproc spanFrom(p: Parser, lo: int): Span =\n  var j = (if p.pos == p.toks.len - 1: p.pos else: p.pos - 1)\n  while j > lo and p.toks[j].kind in {tokNewline, tokIndent, tokDedent, tokEof}: dec j\n  if j < lo: return\n  let a = p.toks[lo].span\n  let b = p.toks[j].span\n  if a.sLine == 0 or b.sLine == 0: return\n  Span(sLine: a.sLine, sCol: a.sCol, eLine: b.eLine, eCol: b.eCol)\n\n# Sets the range of a node that has none yet (a node passed through from a deeper parse keeps its own).\nproc stamp[T: Expr | Stmt | TypeNode](p: Parser, n: T, lo: int) =\n  if not n.isNil and n.span.sLine == 0: n.span = p.spanFrom(lo)\n\nproc expect(p: var Parser, k: TokKind, msg = ""): Token =\n')

p.edit('src/07_parser.nim', "hunk 2",
'    let m = if msg.len > 0: msg else: "Expected " & $k & ", got \'" & p.cur.lexeme & "\'"\n    cfail("ParseError", m, p.cur.line, p.file)\n  p.advance()\n',
'    let m = if msg.len > 0: msg else: "Expected " & $k & ", got \'" & p.cur.lexeme & "\'"\n    cfail("ParseError", m, p.cur.line, p.file, p.cur.span)\n  p.advance()\n')

p.edit('src/07_parser.nim', "hunk 3",
'\nproc parseInterpolatedParts(raw: string, line: int, file: string, keepBashDollar: bool): seq[Expr] =\n  var buf = ""\n',
'\n# Moves the ranges of the tokens of a `{expr}` (positions inside `code`, first line `line`) to their place in the source.\n# `map` holds the source position of every byte of the string; `base` is the offset of `code` in it. Without a usable map\n# every token gets the range of the whole literal (`outer`).\nproc remapSpans(toks: var seq[Token], code: string, line, base: int, map: InnerMap, rawLen: int, outer: Span) =\n  var starts = @[0]\n  for k, c in code:\n    if c == \'\\n\': starts.add(k + 1)\n  for t in toks.mitems:\n    let s = t.span\n    t.inner = nil\n    t.span = outer\n    if map.isNil or map.at.len != rawLen or s.sLine == 0: continue\n    let a = base + starts[min(int(s.sLine) - line, starts.high)] + int(s.sCol) - 1\n    let b = base + starts[min(int(s.eLine) - line, starts.high)] + int(s.eCol) - 1\n    if a >= rawLen or b > rawLen: continue\n    let first = map.at[a]\n    if b > a:\n      let last = map.at[b - 1]\n      t.span = Span(sLine: first.line, sCol: first.col, eLine: last.line, eCol: last.col + 1)\n    else:\n      t.span = Span(sLine: first.line, sCol: first.col, eLine: first.line, eCol: first.col)\n\nproc parseInterpolatedParts(raw: string, line: int, file: string, keepBashDollar: bool, src = Token()): seq[Expr] =\n  var buf = ""\n')

p.edit('src/07_parser.nim', "hunk 4",
'      if buf.len > 0:\n        result.add(Expr(line: line, kind: ekStr, strVal: buf))\n        buf = ""\n',
'      if buf.len > 0:\n        result.add(Expr(line: line, span: src.span, kind: ekStr, strVal: buf))\n        buf = ""\n')

p.edit('src/07_parser.nim', "hunk 5",
'      let innerCode = raw[start ..< i].strip()\n      inc i\n',
'      let innerCode = raw[start ..< i].strip()\n      var base = start\n      while base < i and raw[base] in Whitespace: inc base\n      inc i\n')

p.edit('src/07_parser.nim', "hunk 6",
'                                        else: splitFormatSpec(innerCode, innerLine, file)\n      var subParser = Parser(toks: tokenize(exprSrc, file, innerLine), pos: 0, file: file, srcId: reserveSrc())\n      let subExpr = subParser.parseExpr()\n',
'                                        else: splitFormatSpec(innerCode, innerLine, file)\n      var subToks: seq[Token]\n      try:\n        subToks = tokenize(exprSrc, file, innerLine)\n      except NashCompileError as e:\n        e.span = src.span\n        raise\n      remapSpans(subToks, exprSrc, innerLine, base, src.inner, raw.len, src.span)\n      var subParser = Parser(toks: subToks, pos: 0, file: file, srcId: reserveSrc())\n      let subExpr = subParser.parseExpr()\n')

p.edit('src/07_parser.nim', "hunk 7",
'      if fmtMode < 0:\n        result.add(Expr(line: line, kind: ekUnary, unOp: "$", unExpr: subExpr))\n      else:\n        # CONTRACT(07->09,13): "fmt:float" is not a valid identifier, so no user proc can take its place\n        result.add(Expr(line: line, kind: ekCall, callTarget: Expr(line: line, kind: ekIdent, identName: "fmt:float"),\n                        callArgs: @[subExpr, Expr(line: line, kind: ekInt, intVal: fmtMode),\n',
'      if fmtMode < 0:\n        result.add(Expr(line: line, span: subExpr.span, kind: ekUnary, unOp: "$", unExpr: subExpr))\n      else:\n        # CONTRACT(07->09,13): "fmt:float" is not a valid identifier, so no user proc can take its place\n        result.add(Expr(line: line, span: subExpr.span, kind: ekCall, callTarget: Expr(line: line, kind: ekIdent, identName: "fmt:float"),\n                        callArgs: @[subExpr, Expr(line: line, kind: ekInt, intVal: fmtMode),\n')

p.edit('src/07_parser.nim', "hunk 8",
'  if buf.len > 0 or result.len == 0:\n    result.add(Expr(line: line, kind: ekStr, strVal: buf))\n\n',
'  if buf.len > 0 or result.len == 0:\n    result.add(Expr(line: line, span: src.span, kind: ekStr, strVal: buf))\n\n')

p.edit('src/07_parser.nim', "hunk 9",
'    while true:\n      var names = @[p.expect(tokIdent, "Expected parameter name").lexeme]\n      while p.match(tokComma):\n        names.add(p.expect(tokIdent, "Expected parameter name").lexeme)\n      var isVar = false\n',
'    while true:\n      var nameToks = @[p.expect(tokIdent, "Expected parameter name")]\n      while p.match(tokComma):\n        nameToks.add(p.expect(tokIdent, "Expected parameter name"))\n      var isVar = false\n')

p.edit('src/07_parser.nim', "hunk 10",
'          defSrc = exprToSrc(defExpr)\n      for n in names:\n        result.add(ParamDecl(name: n, typ: t, isVar: isVar, defaultExpr: defExpr, defaultSrc: defSrc))\n      if not p.match(tokComma): break\n',
'          defSrc = exprToSrc(defExpr)\n      for n in nameToks:\n        result.add(ParamDecl(name: n.lexeme, span: n.span, typ: t, isVar: isVar, defaultExpr: defExpr, defaultSrc: defSrc))\n      if not p.match(tokComma): break\n')

p.edit('src/07_parser.nim', "hunk 11",
'\nproc parseTypeNode(p: var Parser): TypeNode =\n  let ln = p.cur.line\n',
'\nproc parseTypeNodeRaw(p: var Parser): TypeNode =\n  let ln = p.cur.line\n')

p.edit('src/07_parser.nim', "hunk 12",
'  if name in ["ptr", "pointer"]:\n    cfail("TypeError", "\'" & name & "\' is not supported in Nash (use \'ref\')", ln, p.file)\n  if name == "ref":\n',
'  if name in ["ptr", "pointer"]:\n    cfail("TypeError", "\'" & name & "\' is not supported in Nash (use \'ref\')", ln, p.file, nameTok.span)\n  if name == "ref":\n')

p.edit('src/07_parser.nim', "hunk 13",
'  if name == "array":\n    cfail("TypeError", "\'array\' is not supported; use \'seq[T]\' instead", ln, p.file)\n  if name == "seq":\n',
'  if name == "array":\n    cfail("TypeError", "\'array\' is not supported; use \'seq[T]\' instead", ln, p.file, nameTok.span)\n  if name == "seq":\n')

p.edit('src/07_parser.nim', "hunk 14",
'  TypeNode(line: ln, kind: tnNamed, tnModule: modName, tnName: baseName)\n\n',
'  TypeNode(line: ln, kind: tnNamed, tnModule: modName, tnName: baseName)\n\nproc parseTypeNode(p: var Parser): TypeNode =\n  let lo = p.pos\n  result = p.parseTypeNodeRaw()\n  p.stamp(result, lo)\n\n')

p.edit('src/07_parser.nim', "hunk 15",
'\nproc parsePrimary(p: var Parser): Expr =\n  let ln = p.cur.line\n',
'\nproc parsePrimaryRaw(p: var Parser): Expr =\n  let ln = p.cur.line\n')

p.edit('src/07_parser.nim', "hunk 16",
'    let raw = p.advance().lexeme\n    let parts = parseInterpolatedParts(raw, ln, p.file, keepBashDollar = false)\n    result = parts[0]\n    for k in 1 ..< parts.len:\n      result = Expr(line: ln, kind: ekBinary, binOp: "&", binLeft: result, binRight: parts[k])\n  of tokShellCode:\n',
'    let raw = p.advance().lexeme\n    let parts = parseInterpolatedParts(raw, ln, p.file, keepBashDollar = false, src = p.toks[p.pos - 1])\n    result = parts[0]\n    for k in 1 ..< parts.len:\n      result = Expr(line: ln, span: p.toks[p.pos - 1].span, kind: ekBinary, binOp: "&", binLeft: result, binRight: parts[k])\n  of tokShellCode:\n')

p.edit('src/07_parser.nim', "hunk 17",
'    result = Expr(line: ln, kind: ekShell, shMode: smExitCode,\n                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true))\n  of tokShellOut:\n',
'    result = Expr(line: ln, kind: ekShell, shMode: smExitCode,\n                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = p.toks[p.pos - 1]))\n  of tokShellOut:\n')

p.edit('src/07_parser.nim', "hunk 18",
'    result = Expr(line: ln, kind: ekShell, shMode: smOutput,\n                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true))\n  of tokShellBoth:\n',
'    result = Expr(line: ln, kind: ekShell, shMode: smOutput,\n                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = p.toks[p.pos - 1]))\n  of tokShellBoth:\n')

p.edit('src/07_parser.nim', "hunk 19",
'    result = Expr(line: ln, kind: ekShell, shMode: smBoth,\n                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true))\n  of tokBangOut:\n',
'    result = Expr(line: ln, kind: ekShell, shMode: smBoth,\n                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = p.toks[p.pos - 1]))\n  of tokBangOut:\n')

p.edit('src/07_parser.nim', "hunk 20",
'    result = Expr(line: ln, kind: ekShell, shMode: smOutput,\n                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true))\n  of tokBangBoth:\n',
'    result = Expr(line: ln, kind: ekShell, shMode: smOutput,\n                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = p.toks[p.pos - 1]))\n  of tokBangBoth:\n')

p.edit('src/07_parser.nim', "hunk 21",
'    result = Expr(line: ln, kind: ekShell, shMode: smBoth,\n                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true))\n  of tokIf:\n',
'    result = Expr(line: ln, kind: ekShell, shMode: smBoth,\n                  shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = p.toks[p.pos - 1]))\n  of tokIf:\n')

p.edit('src/07_parser.nim', "hunk 22",
'      # `if a: x elif b: y else: z` is nested ekIfExpr nodes: the `elif` is the `else` of the one before\n      let eln = p.advance().line\n',
'      # `if a: x elif b: y else: z` is nested ekIfExpr nodes: the `elif` is the `else` of the one before\n      let elifAt = p.pos\n      let eln = p.advance().line\n')

p.edit('src/07_parser.nim', "hunk 23",
'      let node = Expr(line: eln, kind: ekIfExpr, ifeCond: c2, ifeThen: t2)\n      tail.ifeElse = node\n',
'      let node = Expr(line: eln, kind: ekIfExpr, ifeCond: c2, ifeThen: t2)\n      p.stamp(node, elifAt)\n      tail.ifeElse = node\n')

p.edit('src/07_parser.nim', "hunk 24",
'                    lamParams: @[ParamDecl(name: pname, typ: nil)],\n                    lamBody: @[Stmt(line: ln, kind: skExpr, exprStmt: lamBodyExpr)])\n    else:\n',
'                    lamParams: @[ParamDecl(name: pname, typ: nil)],\n                    lamBody: @[Stmt(line: ln, span: lamBodyExpr.span, kind: skExpr, exprStmt: lamBodyExpr)])\n    else:\n')

p.edit('src/07_parser.nim', "hunk 25",
'      let e = p.parseExpr()\n      body = @[Stmt(line: ln, kind: skExpr, exprStmt: e)]\n    result = Expr(line: ln, kind: ekLambda, lamInferRet: false, lamParams: params, lamRet: ret, lamBody: body)\n',
'      let e = p.parseExpr()\n      body = @[Stmt(line: ln, span: e.span, kind: skExpr, exprStmt: e)]\n    result = Expr(line: ln, kind: ekLambda, lamInferRet: false, lamParams: params, lamRet: ret, lamBody: body)\n')

p.edit('src/07_parser.nim', "hunk 26",
'      result = Expr(line: ln, kind: ekLambda, lamInferRet: true, lamParams: params,\n                    lamBody: @[Stmt(line: ln, kind: skExpr, exprStmt: bodyExpr)])\n    else:\n',
'      result = Expr(line: ln, kind: ekLambda, lamInferRet: true, lamParams: params,\n                    lamBody: @[Stmt(line: ln, span: bodyExpr.span, kind: skExpr, exprStmt: bodyExpr)])\n    else:\n')

p.edit('src/07_parser.nim', "hunk 27",
'  else:\n    cfail("ParseError", "Unexpected token \'" & p.cur.lexeme & "\' in expression", ln, p.file)\n\n',
'  else:\n    cfail("ParseError", "Unexpected token \'" & p.cur.lexeme & "\' in expression", ln, p.file, p.cur.span)\n\n')

p.edit('src/07_parser.nim', "hunk 28",
'  while true:\n    if p.match(tokDot):\n',
'  while true:\n    p.stamp(result, primStart)     # every link of the chain: `a`, `a.b`, `a.b(c)`\n    if p.match(tokDot):\n')

p.edit('src/07_parser.nim', "hunk 29",
'                        callArgs: @[fj])\n      else:\n',
'                        callArgs: @[fj])\n          p.stamp(fj, primStart)\n          p.stamp(result.callTarget, primStart)\n      else:\n')

p.edit('src/07_parser.nim', "hunk 30",
'\n# Precedence of a user-definable operator, decided by its FIRST character (as in Nim); -1 = not an operator.\n',
'\nproc parsePrimary(p: var Parser): Expr =\n  let lo = p.pos\n  result = p.parsePrimaryRaw()\n  p.stamp(result, lo)\n\n# Precedence of a user-definable operator, decided by its FIRST character (as in Nim); -1 = not an operator.\n')

p.edit('src/07_parser.nim', "hunk 31",
'  let ln = p.cur.line\n  if p.cur.kind == tokNot or p.cur.kind == tokDollar or (p.cur.kind == tokOp and isPrefixOpLexeme(p.cur.lexeme)):\n',
'  let ln = p.cur.line\n  let lo = p.pos\n  if p.cur.kind == tokNot or p.cur.kind == tokDollar or (p.cur.kind == tokOp and isPrefixOpLexeme(p.cur.lexeme)):\n')

p.edit('src/07_parser.nim', "hunk 32",
'    if p.isCommandCallStart(inOperand = true):\n      return Expr(line: ln, kind: ekUnary, unOp: op, unExpr: p.parseCommandCall())\n    return Expr(line: ln, kind: ekUnary, unOp: op, unExpr: p.parseUnary())\n  p.parsePrimary()\n',
'    if p.isCommandCallStart(inOperand = true):\n      result = Expr(line: ln, kind: ekUnary, unOp: op, unExpr: p.parseCommandCall())\n    else:\n      result = Expr(line: ln, kind: ekUnary, unOp: op, unExpr: p.parseUnary())\n    p.stamp(result, lo)\n    return\n  p.parsePrimary()\n')

p.edit('src/07_parser.nim', "hunk 33",
'proc parseExpr(p: var Parser, minPrec = 0): Expr =\n  result = p.parseUnary()\n',
'proc parseExpr(p: var Parser, minPrec = 0): Expr =\n  let lo = p.pos\n  result = p.parseUnary()\n')

p.edit('src/07_parser.nim', "hunk 34",
'    result = Expr(line: opTok.line, kind: ekBinary, binOp: opTok.lexeme, binLeft: result, binRight: rhs)\n\n',
'    result = Expr(line: opTok.line, kind: ekBinary, binOp: opTok.lexeme, binLeft: result, binRight: rhs)\n    p.stamp(result, lo)\n\n')

p.edit('src/07_parser.nim', "hunk 35",
'                callSrc: p.srcId, callLo: lo, callHi: p.pos, callArg: argLo)\n\n',
'                callSrc: p.srcId, callLo: lo, callHi: p.pos, callArg: argLo)\n  p.stamp(result, lo)\n\n')

p.edit('src/07_parser.nim', "hunk 36",
'  var target = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)\n  while p.cur.kind == tokDot:\n',
'  var target = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)\n  p.stamp(target, lo)\n  while p.cur.kind == tokDot:\n')

p.edit('src/07_parser.nim', "hunk 37",
'    target = Expr(line: f.line, kind: ekDot, dotTarget: target, dotField: f.lexeme)\n  result = p.parseCommandArgs(target, ln, lo)\n',
'    target = Expr(line: f.line, kind: ekDot, dotTarget: target, dotField: f.lexeme)\n    p.stamp(target, lo)\n  result = p.parseCommandArgs(target, ln, lo)\n')

p.edit('src/07_parser.nim', "hunk 38",
'      let rest = applyDefers(stmts[i + 1 .. ^1])\n      result.add(Stmt(line: stmts[i].line, kind: skTry, tryBody: rest, excVar: "",\n                      hasExcept: false, exceptBody: @[], finallyBody: stmts[i].deferBody))\n',
'      let rest = applyDefers(stmts[i + 1 .. ^1])\n      result.add(Stmt(line: stmts[i].line, span: stmts[i].span, kind: skTry, tryBody: rest, excVar: "",\n                      hasExcept: false, exceptBody: @[], finallyBody: stmts[i].deferBody))\n')

p.edit('src/07_parser.nim', "hunk 39",
'    if nameTok.lexeme notin supportedPragmas:\n      cfail("ParseError", "unsupported pragma \'" & nameTok.lexeme & "\'", nameTok.line, p.file)\n    result.add(nameTok.lexeme)\n',
'    if nameTok.lexeme notin supportedPragmas:\n      cfail("ParseError", "unsupported pragma \'" & nameTok.lexeme & "\'", nameTok.line, p.file, nameTok.span)\n    result.add(nameTok.lexeme)\n')

p.edit('src/07_parser.nim', "hunk 40",
'  result.callBlkHi = p.pos\n\n',
'  result.callBlkHi = p.pos\n  p.stamp(result, lo)\n\n')

p.edit('src/07_parser.nim', "hunk 41",
'\nproc parseSingleVar(p: var Parser, isLet: bool): Stmt =\n  let ln = p.cur.line\n',
'\nproc parseSingleVarRaw(p: var Parser, isLet: bool): Stmt =\n  let ln = p.cur.line\n')

p.edit('src/07_parser.nim', "hunk 42",
'\n  names.add(p.expect(tokIdent, "Expected variable name").lexeme)\n',
'\n  var nameSpans = @[p.cur.span]\n  names.add(p.expect(tokIdent, "Expected variable name").lexeme)\n')

p.edit('src/07_parser.nim', "hunk 43",
'  while p.match(tokComma):\n    names.add(p.expect(tokIdent, "Expected variable name after \',\'").lexeme)\n',
'  while p.match(tokComma):\n    nameSpans.add(p.cur.span)\n    names.add(p.expect(tokIdent, "Expected variable name after \',\'").lexeme)\n')

p.edit('src/07_parser.nim', "hunk 44",
'      cfail("ParseError", "Variable declaration requires a type or \'= value\'", ln, p.file)\n    decls.add(Stmt(line: ln, kind: skVar, varIsLet: isLet, varNames: @[nm], varExported: @[marks[i]],\n                   varType: tn, varInit: init, varPragmas: prags[i]))\n',
'      cfail("ParseError", "Variable declaration requires a type or \'= value\'", ln, p.file)\n    decls.add(Stmt(line: ln, nameSpan: nameSpans[i], kind: skVar, varIsLet: isLet, varNames: @[nm], varExported: @[marks[i]],\n                   varType: tn, varInit: init, varPragmas: prags[i]))\n')

p.edit('src/07_parser.nim', "hunk 45",
'  Stmt(line: ln, kind: skGroup, grpStmts: decls)\n\n',
'  Stmt(line: ln, kind: skGroup, grpStmts: decls)\n\nproc parseSingleVar(p: var Parser, isLet: bool): Stmt =\n  let lo = p.pos\n  result = p.parseSingleVarRaw(isLet)\n  p.stamp(result, lo)\n  if result.kind == skGroup:        # `var a, b: int`: the declarations share the range of the whole line\n    for d in result.grpStmts: p.stamp(d, lo)\n\n')

p.edit('src/07_parser.nim', "hunk 46",
'proc parseSingleTypeDecl(p: var Parser): Stmt =\n  result = p.parseSingleTypeDeclBody()\n  result.tdGenericParams = lastTypeGenerics\n',
'proc parseSingleTypeDecl(p: var Parser): Stmt =\n  let lo = p.pos\n  let nameSpan = p.cur.span\n  result = p.parseSingleTypeDeclBody()\n  result.nameSpan = nameSpan\n  p.stamp(result, lo)\n  result.tdGenericParams = lastTypeGenerics\n')

p.edit('src/07_parser.nim', "hunk 47",
'  let ln = p.cur.line\n  discard p.advance()\n',
'  let ln = p.cur.line\n  let lo = p.pos\n  discard p.advance()\n')

p.edit('src/07_parser.nim', "hunk 48",
'  let tmp = "_for_t" & $forTmpCounter\n  unpack.add(Stmt(line: ln, kind: skVar, varIsLet: true, varNames: names,\n                  varInit: Expr(line: ln, kind: ekIdent, identName: tmp)))\n',
'  let tmp = "_for_t" & $forTmpCounter\n  unpack.add(Stmt(line: ln, span: p.spanFrom(lo), kind: skVar, varIsLet: true, varNames: names,\n                  varInit: Expr(line: ln, kind: ekIdent, identName: tmp)))\n')

p.edit('src/07_parser.nim', "hunk 49",
'\nproc parseStmt(p: var Parser): Stmt =\n  while p.match(tokNewline): discard\n',
'\nproc parseStmtRaw(p: var Parser): Stmt =\n  while p.match(tokNewline): discard\n')

p.edit('src/07_parser.nim', "hunk 50",
'  of tokBangOut:\n    let raw = p.advance().lexeme\n    discard p.match(tokNewline)\n    return Stmt(line: ln, kind: skExpr, exprStmt: Expr(line: ln, kind: ekShell, shMode: smExitCode,\n                shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true)))\n  of tokBangBoth:\n    let raw = p.advance().lexeme\n    discard p.match(tokNewline)\n    return Stmt(line: ln, kind: skExpr, exprStmt: Expr(line: ln, kind: ekShell, shMode: smBoth,\n                shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true)))\n  of tokImport:\n',
'  of tokBangOut:\n    let raw = p.advance().lexeme\n    let bang = p.toks[p.pos - 1]\n    discard p.match(tokNewline)\n    return Stmt(line: ln, kind: skExpr, exprStmt: Expr(line: ln, span: bang.span, kind: ekShell, shMode: smExitCode,\n                shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = bang)))\n  of tokBangBoth:\n    let raw = p.advance().lexeme\n    let bang = p.toks[p.pos - 1]\n    discard p.match(tokNewline)\n    return Stmt(line: ln, kind: skExpr, exprStmt: Expr(line: ln, span: bang.span, kind: ekShell, shMode: smBoth,\n                shParts: parseInterpolatedParts(raw, ln, p.file, keepBashDollar = true, src = bang)))\n  of tokImport:\n')

p.edit('src/07_parser.nim', "hunk 51",
'      cfail("ParseError", "template operators are not supported yet", ln, p.file)\n    let name = (if p.cur.kind in {tokOp, tokDollar, tokCaret}: p.advance().lexeme\n',
'      cfail("ParseError", "template operators are not supported yet", ln, p.file)\n    let nameSpan = p.cur.span\n    let name = (if p.cur.kind in {tokOp, tokDollar, tokCaret}: p.advance().lexeme\n')

p.edit('src/07_parser.nim', "hunk 52",
'      templateSources.add(p.toks[bodyStartPos ..< p.pos])\n    return Stmt(line: ln, kind: skProc, procName: name, procExported: exported,\n                procParams: params, procRet: ret, procBody: body,\n',
'      templateSources.add(p.toks[bodyStartPos ..< p.pos])\n      # RULE(roadmap 28): a node made from a template body has no range (it belongs to the call); arguments keep theirs.\n      for t in templateSources[tmplId].mitems:\n        t.span = Span()\n        t.inner = nil\n    return Stmt(line: ln, nameSpan: nameSpan, kind: skProc, procName: name, procExported: exported,\n                procParams: params, procRet: ret, procBody: body,\n')

p.edit('src/07_parser.nim', "hunk 53",
'\n# A fresh AST of a generic proc declaration (every instantiation is type-checked on its own copy).\n',
'\nproc parseStmt(p: var Parser): Stmt =\n  while p.match(tokNewline): discard\n  let lo = p.pos\n  result = p.parseStmtRaw()\n  p.stamp(result, lo)\n\n# A fresh AST of a generic proc declaration (every instantiation is type-checked on its own copy).\n')

p.edit('src/07_parser.nim', "hunk 54",
'  var toks = genericSources[id]\n  toks.add(Token(kind: tokEof, line: toks[^1].line))\n  var p2 = Parser(toks: toks, pos: 0, file: file, srcId: reserveSrc())\n',
'  var toks = genericSources[id]\n  toks.add(Token(kind: tokEof, line: toks[^1].line, span: toks[^1].span))\n  var p2 = Parser(toks: toks, pos: 0, file: file, srcId: reserveSrc())\n')

p.edit('src/07_parser.nim', "hunk 55",
'  let strayLex = p.cur.lexeme\n  srcTokens[p.srcId] = move(p.toks)\n  if stray: cfail("ParseError", "Unexpected token \'" & strayLex & "\' in a template argument", line, file)\n\n',
'  let strayLex = p.cur.lexeme\n  let straySpan = p.cur.span\n  srcTokens[p.srcId] = move(p.toks)\n  if stray: cfail("ParseError", "Unexpected token \'" & strayLex & "\' in a template argument", line, file, straySpan)\n\n')

p.edit('docs/roadmaps/28-lsp.md', "hunk 1",
'|---|---|---|---|\n| L0 | not started | | |\n| L1 – L8 | not started | | |\n\n',
'|---|---|---|---|\n| L0 | implemented (rev 204), NOT yet built or run by the maintainer | | see 28.12 |\n| L1 – L8 | not started | | |\n\n## 28.12 L0 notes: positions\n\n* `Span` (01) = `sLine, sCol, eLine, eCol: int32`; 1-based, byte columns, exclusive end; `sLine == 0` = unknown.\n  It is a field of `Token`, `Expr`, `Stmt`, `TypeNode`, `ParamDecl`; `Stmt.nameSpan` covers the declared name of a proc,\n  type or single variable; `NashCompileError.span` replaces the planned `col`. `line` keeps its old meaning and\n  error message text is unchanged.\n* Spans count real source lines. `line` can differ after a multi-line `r"..."` (the lexer does not count its\n  line breaks; not changed here).\n* Errors with a span: every LexerError, `expect`, unexpected token, pragma name, `ptr` / `array`. Other parser\n  errors have `line` only.\n* Template body tokens have no span, so nodes made from them have none; L3 (10) gives them the span of the call.\n  Also for 10 / 11: a node replaced by `e[] = other[]` takes `other`\'s span, and template defaults re-tokenized from\n  `defaultSrc` get positions relative to that text.\n* No span: the hidden loop variable of `for (a, b)`. No `nameSpan`: loop variables, object fields, enum members,\n  tuple unpacking (find them in `srcTokens` or add them in L3).\n* Measured by the assistant (Nim 2.2.16, lexer and parser only, 25,600 generated lines): tokenize 12 -> 26 ms,\n  `parseProgram` 33 -> 54 ms, `Token` 40 -> 64 bytes, `Expr` 144 -> 160, `Stmt` 280 -> 312.\n\n')

p.edit('ARCHITECTURE.md', "hunk 1",
'\n**Revision 203** (2026-12-23). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.\n\n',
'\n**Revision 204** (2026-12-24). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.\n\n')

p.edit('docs/HISTORY.md', "hunk 1",
'- **Rev 203** (2026-12-23) `docs-lsp-roadmap` (docs only): roadmap 28, the built-in language server. No source change.\n',
'- **Rev 203** (2026-12-23) `docs-lsp-roadmap` (docs only): roadmap 28, the built-in language server. No source change.\n- **Rev 204** (2026-12-24) `lsp-0-positions` (base `1aaf4e2`; NOT yet run by the maintainer): source ranges on tokens and\n  AST nodes, `NashCompileError.span` (28.12); test n724. No behaviour change.\n')

p.new_file('tests/new/n724_lsp0_positions.nash', "L0 test",
'# roadmap 28, L0: forms whose parsing records source ranges; behaviour must not change\nvar a, b = 2\necho &"ก a={a + b}"\nlet s = if a > 5: "x" elif a > 1: "y" else: "z"\necho s\nlet xs = @[1, 2, 3].filter((e) => e > 1).map(x => x * 2)\necho xs.len\necho xs[0]\nfor (k, v) in @[(1, "one")]:\n  echo &"{k}:{v}"\ntemplate twice(body: untyped) =\n  body\n  body\ntwice:\n  echo &"t {a}"\n')

p.new_file('tests/new/n724_lsp0_positions.expected', "L0 test",
'ก a=4\ny\n2\n4\n1:one\nt 2\nt 2\n')

p.run()
