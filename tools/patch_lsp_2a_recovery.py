#!/usr/bin/env python3
"""
lsp-2a-recovery (roadmap 28, L2a): the language server reports several errors, and resets the parser's
global state before each analysis. Run from the repository root, --dry-run first.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-lsp-2a-recovery", title="LSP: several diagnostics, parser state reset")

# base: branch dev-lsp, 0ee5874

p.edit('src/07_parser.nim', 'parser recovery',
r"""proc parseProgram(src: string, file = ""): seq[Stmt] =
  var p = Parser(toks: tokenize(src, file), pos: 0, file: file, srcId: reserveSrc())
  while p.cur.kind != tokEof:
    if p.match(tokNewline): continue
    result.add(p.parseStmt())
  srcTokens[p.srcId] = move(p.toks)
  result = applyDefers(result)
""",
r"""proc parseProgram(src: string, file = ""): seq[Stmt] =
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
""")

p.edit('src/24c_lsp_analysis.nim', 'reset of parser state (replaces lspCheck)',
r"""# CONTRACT(24c->16): the checker is set up as in `checkScript`.
proc lspCheck(path, text: string) =
  let absPath = if path.len > 0: normalizedPath(absolutePath(path)) else: ""
  let baseDir =
    if absPath.len == 0: getCurrentDir()
    elif fileExists(absPath): parentDir(realFileOf(absPath))
    else: parentDir(absPath)
  let tc = newTypeChecker(baseDir)
  if absPath.len > 0:
    tc.loadedModules[absPath] = true
    tc.loadingStack.add(absPath)
  tc.registerMainModule(absPath)
  tc.curFile = absPath
  let stmts = parseProgram(text, absPath)
  for st in stmts: tc.checkStmt(st)

""",
r"""# State that grows with every parse (07); truncated back to its size before the first analysis.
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

""")

p.edit('src/24c_lsp_analysis.nim', 'recovering diagnostics',
r"""# L1: the first error only (L2 adds recovery).
proc lspDiagnostics(path, text: string, utf8: bool): JsonNode =
  result = newJArray()
  var lines = text.split('\n')
  for l in lines.mitems: l.removeSuffix('\r')
  try:
    lspCheck(path, text)
  except NashCompileError as ex:
    let here = if path.len > 0: normalizedPath(absolutePath(path)) else: ""
    var range: JsonNode
    if ex.file.len > 0 and here.len > 0 and normalizedPath(absolutePath(ex.file)) != here:
      range = lspLineRange(lines, lspImportLine(lines, ex.file), utf8)
    elif ex.span.sLine > 0:
      range = lspRange(lines, ex.span.sLine.int - 1, ex.span.sCol.int - 1,
                       ex.span.eLine.int - 1, ex.span.eCol.int - 1, utf8)
    else:
      range = lspLineRange(lines, ex.line - 1, utf8)
    result.add(lspDiagnostic(range, ex.msg))
  except Exception as ex:
    result.add(lspDiagnostic(lspLineRange(lines, 0, utf8), "[" & $ex.name & "] " & ex.msg))
""",
r"""const lspMaxDiagnostics = 100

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
  for n in dropped:
    if ("Undeclared identifier '" & n & "'") in msg or ("Unknown type '" & n & "'") in msg:
      return true

proc lspDeclaredNames(st: Stmt): seq[string] =
  case st.kind
  of skVar: result = st.varNames
  of skProc: result = @[st.procName]
  of skTypeDecl: result = @[st.tdName.split('[')[0]]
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

# Every parse error, then one error per failing top-level statement. A lexer error stops the analysis.
proc lspDiagnostics(path, text: string, utf8: bool): JsonNode =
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
    if here.len > 0:
      tc.loadedModules[here] = true
      tc.loadingStack.add(here)
    tc.registerMainModule(here)
    tc.curFile = here
    var parseErrs: seq[ParseDiag]
    var dropped: seq[string]
    let stmts = parseProgramRecover(text, here, parseErrs, dropped, lspMaxDiagnostics)
    for e in parseErrs:
      result.add(lspErrorDiag(lines, here, e.file, e.line, e.span, e.msg, utf8))
    for st in stmts:
      lspCheckTop(tc, st, lines, here, utf8, dropped, result)
  except NashCompileError as ex:
    result.add(lspErrorDiag(lines, here, ex.file, ex.line, ex.span, ex.msg, utf8))
  except Exception as ex:
    result.add(lspDiagnostic(lspLineRange(lines, 0, utf8), "[" & $ex.name & "] " & ex.msg))
""")

p.edit('ARCHITECTURE.md', 'revision',
r"""**Revision 208** (2026-12-24)""",
r"""**Revision 209** (2026-12-24)""")

p.edit('docs/HISTORY.md', 'history entry',
r"""  are not checked by hand yet.
""",
r"""  are not checked by hand yet.
- **Rev 209** (2026-12-24) `lsp-2a-recovery` (roadmap 28, base `0ee5874`; NOT yet run by the maintainer): several
  diagnostics per document, parser state reset (28.15); test `tools/check_lsp_recovery.py`.
""")

p.edit('docs/roadmaps/28-lsp.md', 'status board',
r"""| L2 – L8 | not started | | |
""",
r"""| L2a | delivered (rev 209), not run yet | | 28.15 |
| L2b | not started: unsaved imports, message merging | | needs 24b |
| L3 – L8 | not started | | |
""")

p.edit('docs/roadmaps/28-lsp.md', 'L2a notes',
r"""## 28.11 Questions for the maintainer""",
r"""## 28.15 L2a notes: recovery

* `parseProgramRecover` (07) resumes at the next line that starts in column 1. A lexer error still ends the
  analysis. `parseProgram` is unchanged.
* 24c checks each top-level statement on its own: one error per statement, so two errors inside one proc show
  one at a time. `defer` at top level puts the statements after it into one `try`, hence one error for them.
* A failed declaration is not declared as `any` (28.4). Instead later `Undeclared identifier` / `Unknown type`
  errors for its name are dropped.
* `srcTokens`, `genericSources`, `templateSources` are cut back before each analysis.
* L2b: overlay for unsaved imports and merging of `didChange` (both touch 24b).

## 28.11 Questions for the maintainer""")

p.new_file("tools/check_lsp_recovery.py", "test for L2a", r"""#!/usr/bin/env python3
# Test of roadmap 28 L2a: several diagnostics, no state left over, memory over 1000 changes (RSS: Linux only).
import argparse
import json
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("--nash", required=True)
args = ap.parse_args()
srv = subprocess.Popen([args.nash, "--lsp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def send(msg):
    body = json.dumps(dict(msg, jsonrpc="2.0")).encode()
    srv.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    srv.stdin.flush()


def recv():
    length = 0
    while True:
        line = srv.stdout.readline()
        if not line:
            sys.exit("FAIL: the server ended")
        if line == b"\r\n":
            return json.loads(srv.stdout.read(length))
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":")[1])


def diagnostics():
    while True:
        msg = recv()
        if msg.get("method") == "textDocument/publishDiagnostics":
            return msg["params"]["diagnostics"]


uri = "file:///tmp/nash_lsp_l2.nash"
version = 1


def change(text):
    global version
    version += 1
    send({"method": "textDocument/didChange", "params": {
        "textDocument": {"uri": uri, "version": version}, "contentChanges": [{"text": text}]}})
    return diagnostics()


failures = 0


def expect(name, text, lines):
    global failures
    got = change(text)
    found = sorted(d["range"]["start"]["line"] for d in got)
    if found == lines:
        print("ok  ", name)
    else:
        failures += 1
        print("FAIL", name, "expected lines", lines, "got", [(d["range"]["start"]["line"], d["message"]) for d in got])


send({"id": 1, "method": "initialize", "params": {"capabilities": {"general": {"positionEncodings": ["utf-8"]}}}})
recv()
send({"method": "initialized", "params": {}})
send({"method": "textDocument/didOpen", "params": {
    "textDocument": {"uri": uri, "languageId": "nash", "version": 1, "text": "echo 1\n"}}})
diagnostics()

expect("two type errors", 'var a: int = "x"\nvar b: string = 2\n', [0, 1])
expect("two parse errors", 'var = 1\necho 2\nvar = 3\n', [0, 2])
expect("parse and type error", 'var = 1\nvar b: string = 2\n', [0, 1])
expect("error inside a proc", 'proc f() =\n  var a: int = "x"\nreturn\necho 1\n', [1, 2])
expect("no cascade", 'var a: int = "x"\necho a\nvar b = a\necho b\n', [0])
expect("clean after errors", 'proc id[T](x: T): T = x\necho id(1)\necho id("s")\n', [])


def rss():
    try:
        with open("/proc/%d/status" % srv.pid) as f:
            return next(int(s.split()[1]) for s in f if s.startswith("VmRSS:"))
    except OSError:
        return 0


doc = 'proc id[T](x: T): T = x\ntemplate twice(x: untyped) =\n  x\n  x\ntwice:\n  echo id(1)\nvar a: int = "x"\n'
for _ in range(100):
    change(doc)
start = rss()
for _ in range(1000):
    change(doc)
end = rss()
print("RSS after 100 changes: %d KB, after 1100: %d KB" % (start, end))
if start and end > start * 1.2 + 2048:
    failures += 1
    print("FAIL memory grows")

srv.kill()
print("%d failed" % failures)
sys.exit(1 if failures else 0)
""")

p.run()
