# ==============================================================================
# 24c. Language server: analysis of a document, positions (roadmap 28)
# ==============================================================================

# `n` bytes of `line` in the units of the negotiated encoding.
proc lspUnits(line: string, n: int, utf8: bool): int =
  let k = max(0, min(n, line.len))
  if utf8: return k
  for i in 0 ..< k:
    let b = ord(line[i])
    if (b and 0xC0) != 0x80: inc result     # first byte of a code point
    if b >= 0xF0: inc result                # outside the BMP: a surrogate pair

proc lspIsCont(c: char): bool = (ord(c) and 0xC0) == 0x80

# Lines are 0-based and columns are byte offsets on input. An empty range is widened to one code point.
proc lspRange(lines: seq[string], line0, col0, line1, col1: int, utf8: bool): JsonNode =
  var l0 = max(0, min(line0, lines.high))
  var l1 = max(l0, min(line1, lines.high))
  var b0 = max(0, min(col0, lines[l0].len))
  var b1 = max(0, min(col1, lines[l1].len))
  if l1 == l0 and b1 <= b0:
    while l0 > 0 and lines[l0].len == 0:     # end of file: mark the last character before it
      dec l0
      b0 = lines[l0].len
    l1 = l0
    b1 = b0
    if b0 < lines[l0].len:
      inc b1
      while b1 < lines[l0].len and lspIsCont(lines[l0][b1]): inc b1
    elif b0 > 0:
      dec b0
      while b0 > 0 and lspIsCont(lines[l0][b0]): dec b0
  %*{"start": {"line": l0, "character": lspUnits(lines[l0], b0, utf8)},
     "end": {"line": l1, "character": lspUnits(lines[l1], b1, utf8)}}

# A whole line without its surrounding blanks, for errors that carry a line number only.
proc lspLineRange(lines: seq[string], line0: int, utf8: bool): JsonNode =
  let l = max(0, min(line0, lines.high))
  let first = lines[l].len - lines[l].strip(trailing = false).len
  lspRange(lines, l, first, l, lines[l].strip(leading = false).len, utf8)

# The line of this document that imports `file`, else the first line.
proc lspImportLine(lines: seq[string], file: string): int =
  let name = splitFile(file).name
  for i, raw in lines:
    let s = raw.strip()
    if (s.startsWith("import ") or s.startsWith("from ") or s.startsWith("include ")) and name in s:
      return i

# State that grows with every parse (07); truncated back to its size before the first analysis.
var lspBaseSrc = -1
var lspBaseGen = -1
var lspBaseTmpl = -1

proc lspResetParserState() =
  if lspBaseSrc < 0:
    lspBaseSrc = srcTokens.len
    lspBaseGen = genericSources.len
    lspBaseTmpl = templateSources.len
  else:
    srcTokens.setLen(lspBaseSrc)
    genericSources.setLen(lspBaseGen)
    templateSources.setLen(lspBaseTmpl)
  lastTypeGenerics = @[]
  lastTypePragmas = @[]

proc lspDiagnostic(range: JsonNode, message: string): JsonNode =
  %*{"range": range, "severity": 1, "source": "nash", "message": message}

const lspMaxDiagnostics = 100

proc lspErrorDiag(lines: seq[string], here, file: string, line: int, span: Span, msg: string,
                  utf8: bool): JsonNode =
  var range: JsonNode
  if file.len > 0 and here.len > 0 and normalizedPath(absolutePath(file)) != here:
    range = lspLineRange(lines, lspImportLine(lines, file), utf8)
  elif span.sLine > 0:
    range = lspRange(lines, span.sLine.int - 1, span.sCol.int - 1,
                     span.eLine.int - 1, span.eCol.int - 1, utf8)
  else:
    range = lspLineRange(lines, line - 1, utf8)
  lspDiagnostic(range, msg)

# True when `msg` only reports a name whose declaration already failed.
proc lspIsCascade(msg: string, dropped: seq[string]): bool =
  # "*": an import failed, so any name may be one it would have brought
  if "*" in dropped and ("Undeclared identifier '" in msg or "Unknown type '" in msg): return true
  for n in dropped:
    if ("Undeclared identifier '" & n & "'") in msg or ("Unknown type '" & n & "'") in msg:
      return true

proc lspDeclaredNames(st: Stmt): seq[string] =
  case st.kind
  of skVar: result = st.varNames
  of skProc: result = @[st.procName]
  of skTypeDecl: result = @[st.tdName.split('[')[0]]
  of skImport: result = @["*"]
  else: discard

# Checks one top-level statement. A failed check leaves the checker inside whatever scope or proc it was in, so
# every per-statement field is put back. No TcSnapshot: that copies the symbol tables for each statement.
# CONTRACT(24c->08): a new TypeChecker field that is changed while checking and not restored on error goes here.
proc lspCheckTop(tc: TypeChecker, st: Stmt, lines: seq[string], here: string, utf8: bool,
                 dropped: var seq[string], diags: JsonNode) =
  if st.kind == skGroup:
    for sub in st.grpStmts:
      lspCheckTop(tc, sub, lines, here, utf8, dropped, diags)
    return
  if diags.len >= lspMaxDiagnostics: return
  let
    semOwnersLen = if semIndex.isNil: 0 else: semIndex.owners.len
    semSitesLen = if semIndex.isNil: 0 else: semIndex.sites.len
    semProcLen = if semIndex.isNil: 0 else: semIndex.procStack.len
    scope = tc.scope
    globalScope = tc.globalScope
    curModule = tc.curModule
    curFile = tc.curFile
    dirStack = tc.dirStack
    loadingStack = tc.loadingStack
    curProcId = tc.curProcId
    curLocalCount = tc.curLocalCount
    curRet = tc.curRet
    curIsIter = tc.curIsIter
    curIsFunc = tc.curIsFunc
    tmplDepth = tc.tmplDepth
    stmtDepth = tc.stmtDepth
    explicitName = tc.explicitName
    explicitTypeArgs = tc.explicitTypeArgs
    iterCallOk = tc.iterCallOk
    iterCallSeen = tc.iterCallSeen
    loopDepth = tc.loopDepth
    blockDepth = tc.blockDepth
    blockLabels = tc.blockLabels
    exprBlockStack = tc.exprBlockStack
    fnStack = tc.fnStack
  var failed = false
  # read before checking: the checker rewrites the statement in place
  let names = lspDeclaredNames(st)
  try:
    tc.checkStmt(st)
  except NashCompileError as ex:
    failed = true
    if not lspIsCascade(ex.msg, dropped):
      diags.add(lspErrorDiag(lines, here, ex.file, ex.line, ex.span, ex.msg, utf8))
  except Exception as ex:
    failed = true
    diags.add(lspDiagnostic(lspLineRange(lines, st.line - 1, utf8), "[" & $ex.name & "] " & ex.msg))
  if failed:
    dropped.add(names)
    tc.scope = scope
    tc.globalScope = globalScope
    tc.curModule = curModule
    tc.curFile = curFile
    tc.dirStack = dirStack
    tc.loadingStack = loadingStack
    tc.curProcId = curProcId
    tc.curLocalCount = curLocalCount
    tc.curRet = curRet
    tc.curIsIter = curIsIter
    tc.curIsFunc = curIsFunc
    tc.tmplDepth = tmplDepth
    tc.stmtDepth = stmtDepth
    tc.pendingInst = @[]
    tc.explicitName = explicitName
    tc.explicitTypeArgs = explicitTypeArgs
    tc.iterCallOk = iterCallOk
    tc.iterCallSeen = iterCallSeen
    tc.loopDepth = loopDepth
    tc.blockDepth = blockDepth
    tc.blockLabels = blockLabels
    tc.exprBlockStack = exprBlockStack
    tc.fnStack = fnStack
    if not semIndex.isNil:
      semIndex.owners.setLen(semOwnersLen)
      semIndex.sites.setLen(semSitesLen)
      semIndex.procStack.setLen(semProcLen)
      semIndex.writeDepth = 0

proc lspSymbols(lines: seq[string], file: string, stmts: seq[Stmt], utf8: bool, into: JsonNode)   # 24d

var lspWantTc = false          # completion asks for the checker of the next analysis
var lspTcOut: TypeChecker

# Every parse error, then one error per failing top-level statement. A lexer error stops the analysis.
proc lspDiagnostics(path, text: string, utf8: bool, index: SemIndex = nil): JsonNode =
  result = newJArray()
  var lines = text.split('\n')
  for l in lines.mitems: l.removeSuffix('\r')
  let here = if path.len > 0: normalizedPath(absolutePath(path)) else: ""
  try:
    lspResetParserState()
    # CONTRACT(24c->16): the checker is set up as in `checkScript`.
    let baseDir =
      if here.len == 0: getCurrentDir()
      elif fileExists(here): parentDir(realFileOf(here))
      else: parentDir(here)
    let tc = newTypeChecker(baseDir)
    if lspWantTc: lspTcOut = tc
    if here.len > 0:
      tc.loadedModules[here] = true
      tc.loadingStack.add(here)
    tc.registerMainModule(here)
    tc.curFile = here
    if not index.isNil:
      index.file = here
      index.lines[here] = lines
      index.symbols = newJArray()
      semIndex = index
    var parseErrs: seq[ParseDiag]
    var dropped: seq[string]
    let stmts = parseProgramRecover(text, here, parseErrs, dropped, lspMaxDiagnostics)
    for e in parseErrs:
      result.add(lspErrorDiag(lines, here, e.file, e.line, e.span, e.msg, utf8))
    if not index.isNil: lspSymbols(lines, here, stmts, utf8, index.symbols)   # 24d
    for st in stmts:
      lspCheckTop(tc, st, lines, here, utf8, dropped, result)
  except NashCompileError as ex:
    result.add(lspErrorDiag(lines, here, ex.file, ex.line, ex.span, ex.msg, utf8))
  except Exception as ex:
    result.add(lspDiagnostic(lspLineRange(lines, 0, utf8), "[" & $ex.name & "] " & ex.msg))
  finally:
    semIndex = nil
