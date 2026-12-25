#!/usr/bin/env python3
"""lsp-6-extras (roadmap 28, L6). base commit seen by the author: ec16d05"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("lsp-6-extras", title="semantic tokens, folding, selection, inlay hints, code actions")

p.edit('src/24b_lsp_rpc.nim', 'token legend',
r'''const LspMaxMessage = 64 * 1024 * 1024
''',
r'''const LspMaxMessage = 64 * 1024 * 1024

# CONTRACT(24d->24b): the order of these two lists is the legend announced by `initialize`.
const
  LspTokenTypes = ["namespace", "type", "enum", "struct", "parameter", "variable", "property", "enumMember",
                   "function", "macro"]
  LspTokenModifiers = ["declaration", "readonly", "defaultLibrary"]
''')

p.edit('src/24b_lsp_rpc.nim', 'capabilities',
r'''        "documentLinkProvider": {"resolveProvider": false}},
''',
r'''        "documentLinkProvider": {"resolveProvider": false},
        "semanticTokensProvider": {"legend": {"tokenTypes": LspTokenTypes, "tokenModifiers": LspTokenModifiers},
                                   "full": true, "range": true},
        "foldingRangeProvider": true,
        "selectionRangeProvider": true,
        "inlayHintProvider": true,
        "codeActionProvider": {"codeActionKinds": ["quickfix"]}},
''')

p.edit('src/24d_lsp_features.nim', 'forward declaration',
r'''proc lspFeature(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode) =
''',
r'''proc lspExtras(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode)

proc lspFeature(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode) =
''')

p.edit('src/24d_lsp_features.nim', 'dispatch L6 requests',
r'''      result[1] = lspLocation(index, r.key, utf8)
  else:
    result = (false, newJNull())
''',
r'''      result[1] = lspLocation(index, r.key, utf8)
  else:
    result = lspExtras(index, meth, params, utf8)
''')

p.edit('src/24d_lsp_features.nim', 'tokens, folding, selection, hints',
r'''# ---- references, highlight, rename, workspace symbols, call hierarchy (roadmap 28, L5) ----
''',
r'''# ---- semantic tokens, folding, selection, inlay hints (roadmap 28, L6) ----
# (index into LspTokenTypes or -1, modifier bits) of a reference.
proc lspTokenClass(index: SemIndex, r: SemRef): (int, int) =
  let has = index.decls.hasKey(r.key)
  let d = if has: index.decls[r.key] else: SemDecl()
  var kind = -1
  var mods = 0
  if has and d.file == r.file and d.span == r.span: mods = 1
  if r.key.startsWith("b:"):
    for row in BuiltinDocs:
      if row.name == r.name: return (8, 4)
    return (-1, 0)
  elif r.key.startsWith("m:"): kind = 0
  elif r.key.startsWith("tm:"): kind = 9
  elif r.key.startsWith("t:"):
    let t = if has and not d.typ.isNil: d.typ else: r.typ
    kind = if t.isNil: 1 elif t.kind == tkEnum: 2 elif t.kind == tkObject: 3 else: 1
    if not has: mods = mods or 4
  elif r.key.startsWith("e:"): kind = 7
  elif r.key.startsWith("f:") or r.key.startsWith("tf:"): kind = 6
  elif has and d.kind == "proc": kind = 8
  elif has and d.kind == "param": kind = 4
  elif has and d.kind == "let":
    kind = 5
    mods = mods or 2
  elif has: kind = 5
  elif not r.typ.isNil and r.typ.kind == tkProc: kind = 8
  else: kind = 5
  (kind, mods)

# Only names are sent; keywords, literals and comments are left to the grammar of the client.
proc lspSemanticTokens(index: SemIndex, params: JsonNode, utf8: bool): JsonNode =
  var data = newJArray()
  if index.isNil: return %*{"data": data}
  let lines = lspFileLines(index, index.file)
  let first = params{"range"}{"start"}{"line"}.getInt(0)
  let last = params{"range"}{"end"}{"line"}.getInt(high(int))
  var found: seq[tuple[line, col, len, kind, mods: int]]
  for r in index.refs:
    let l = r.span.sLine.int - 1
    if r.file != index.file or r.span.eLine != r.span.sLine or l < max(0, first) or l > last or l >= lines.len:
      continue
    let (kind, mods) = lspTokenClass(index, r)
    if kind < 0: continue
    let col = lspUnits(lines[l], r.span.sCol.int - 1, utf8)
    let width = lspUnits(lines[l], r.span.eCol.int - 1, utf8) - col
    if width > 0: found.add((line: l, col: col, len: width, kind: kind, mods: mods))
  # one token per position; a symbol (recorded with a lower type index than a builtin function) wins
  found.sort(proc (a, b: tuple[line, col, len, kind, mods: int]): int =
    result = cmp(a.line, b.line)
    if result == 0: result = cmp(a.col, b.col)
    if result == 0: result = cmp(a.mods and 4, b.mods and 4))
  var line = 0
  var col = 0
  var stop = 0          # end of the previous token on `line`: tokens must not overlap
  for t in found:
    if t.line == line and t.col < stop: continue
    if t.line != line: col = 0
    for v in [t.line - line, t.col - col, t.len, t.kind, t.mods]: data.add(%v)
    line = t.line
    col = t.col
    stop = t.col + t.len
  %*{"data": data}

type LspFold = tuple[first, last: int, kind: string]

proc lspIsImportLine(s: string): bool = s.lspStartsAny(["import ", "from ", "include "])

# Indented blocks, comment blocks and import groups. Text only, so it also works on a file with errors.
proc lspFolds(lines: seq[string]): seq[LspFold] =
  var open: seq[tuple[line, indent: int]]
  var prev = -1          # last line that belongs to the open blocks
  for i, raw in lines:
    let s = raw.strip()
    if s.len == 0: continue
    let ind = lspIndent(raw)
    # a comment that is indented less than the block does not end it
    if s[0] == '#' and open.len > 0 and ind <= open[^1].indent: continue
    while open.len > 0 and ind <= open[^1].indent:
      let top = open.pop()
      if prev > top.line: result.add((first: top.line, last: prev, kind: ""))
    if s[0] != '#': open.add((line: i, indent: ind))
    prev = i
  while open.len > 0:
    let top = open.pop()
    if prev > top.line: result.add((first: top.line, last: prev, kind: ""))
  for group in ["comment", "imports"]:
    var start = -1
    for i in 0 .. lines.len:
      var inside = false
      if i < lines.len:
        inside = if group == "comment": lines[i].strip().startsWith("#") else: lspIsImportLine(lines[i])
      if inside:
        if start < 0: start = i
      else:
        if start >= 0 and i - start > 1: result.add((first: start, last: i - 1, kind: group))
        start = -1
  result.sort(proc (a, b: LspFold): int =
    result = cmp(a.first, b.first)
    if result == 0: result = cmp(a.last, b.last))

proc lspFoldingRanges(index: SemIndex): JsonNode =
  result = newJArray()
  if index.isNil: return
  for f in lspFolds(lspFileLines(index, index.file)):
    var item = %*{"startLine": f.first, "endLine": f.last}
    if f.kind.len > 0: item["kind"] = %f.kind
    result.add(item)

# For each position: word, string, bracket contents, line, enclosing blocks, document; each holds the one before.
proc lspSelectionRanges(index: SemIndex, params: JsonNode, utf8: bool): JsonNode =
  result = newJArray()
  if index.isNil: return
  let lines = lspFileLines(index, index.file)
  var starts: seq[int]         # offset of each line in the text joined with '\n'
  var masked: seq[string]      # same length as the line; string contents and comments blanked
  var total = 0
  for l in lines:
    starts.add(total)
    total += l.len + 1
    var m = lspMask(l).text
    while m.len < l.len: m.add(' ')
    masked.add(m)
  dec total
  var spans: seq[(int, int)]   # candidates that do not depend on the position
  var brackets: seq[tuple[at: int, c: char]]
  for n, m in masked:
    for i, c in m:
      if c in {'(', '[', '{'}: brackets.add((at: starts[n] + i, c: c))
      elif c in {')', ']', '}'} and brackets.len > 0:
        let b = brackets.pop()
        let stop = starts[n] + i
        spans.add((b.at + 1, stop))
        spans.add((b.at, stop + 1))
        var w = b.at - starts[n]          # `name(...)` as a whole, when `name` is on this line
        if w >= 0 and b.c != '{':
          while w > 0 and m[w - 1] in LspWordChars + {'.'}: dec w
          spans.add((starts[n] + w, stop + 1))
  for f in lspFolds(lines):
    let stop = starts[f.last] + lines[f.last].len
    spans.add((starts[f.first] + lspIndent(lines[f.first]), stop))
    if f.kind.len == 0:
      var body = f.first + 1
      while body < f.last and lines[body].strip().len == 0: inc body
      spans.add((starts[body] + lspIndent(lines[body]), stop))
  spans.add((0, total))
  for pos in params{"positions"}.getElems():
    let n = max(0, min(pos{"line"}.getInt(0), lines.high))
    let text = lines[n]
    let col = lspByteCol(text, pos{"character"}.getInt(0), utf8)
    let at = starts[n] + col
    var cands = spans
    var a = col
    var b = col
    while a > 0 and text[a - 1] in LspWordChars: dec a
    while b < text.len and text[b] in LspWordChars: inc b
    if b > a: cands.add((starts[n] + a, starts[n] + b))
    var quote = -1
    for i, c in masked[n]:
      if c != '"': continue
      if quote < 0: quote = i
      else:
        cands.add((starts[n] + quote, starts[n] + i + 1))
        quote = -1
    cands.add((starts[n] + lspIndent(text), starts[n] + text.strip(leading = false).len))
    cands.sort(proc (x, y: (int, int)): int =
      result = cmp(x[1] - x[0], y[1] - y[0])
      if result == 0: result = cmp(x[0], y[0]))
    var chain: seq[(int, int)]
    for c in cands:
      if c[0] > at or c[1] < at or c[1] < c[0]: continue
      if chain.len > 0 and (c[0] > chain[^1][0] or c[1] < chain[^1][1] or c == chain[^1]): continue
      chain.add(c)
    var node: JsonNode = nil
    for k in countdown(chain.high, 0):
      var l0 = 0
      while l0 < starts.high and starts[l0 + 1] <= chain[k][0]: inc l0
      var l1 = l0
      while l1 < starts.high and starts[l1 + 1] <= chain[k][1]: inc l1
      var item = %*{"range": {
        "start": {"line": l0, "character": lspUnits(lines[l0], chain[k][0] - starts[l0], utf8)},
        "end": {"line": l1, "character": lspUnits(lines[l1], chain[k][1] - starts[l1], utf8)}}}
      if not node.isNil: item["parent"] = node
      node = item
    result.add(node)

# The arguments of the list opened at `lines[line][at]`: where each starts, and its text.
proc lspArgsAt(lines: seq[string], line, at: int): seq[tuple[line, col: int, text: string]] =
  var depth = 0
  var cur: tuple[line, col: int, text: string] = (line: -1, col: 0, text: "")
  for l in line ..< min(lines.len, line + 30):
    let m = lspMask(lines[l]).text
    var i = if l == line: at else: 0
    while i < m.len:
      let c = m[i]
      if c in {'(', '[', '{'}:
        inc depth
        if depth == 1:
          inc i
          continue
      elif c in {')', ']', '}'}:
        dec depth
        if depth == 0:
          if cur.line >= 0: result.add(cur)
          return
      elif c == ',' and depth == 1:
        result.add(cur)
        cur = (line: -1, col: 0, text: "")
        inc i
        continue
      if cur.line < 0 and c != ' ': cur = (line: l, col: i, text: "")
      if cur.line >= 0: cur.text.add(c)
      inc i
  result.setLen(0)        # not closed

proc lspIsLiteral(s: string): bool =
  if s.len == 0: return false
  if s[0] in {'0'..'9', '"', '\''} or s.strip() in ["true", "false", "nil"]: return true
  s.len > 1 and s[0] == '-' and s[1] in {'0'..'9'}

# Inferred types of `var` / `let` / `const`, and parameter names in front of literal arguments.
proc lspInlayHints(index: SemIndex, params: JsonNode, utf8: bool): JsonNode =
  result = newJArray()
  if index.isNil: return
  let lines = lspFileLines(index, index.file)
  let first = params{"range"}{"start"}{"line"}.getInt(0)
  let last = params{"range"}{"end"}{"line"}.getInt(high(int))
  var hints: seq[tuple[line, col, kind: int, label: string]]
  for key, d in index.decls:
    let l = d.span.sLine.int - 1
    if d.file != index.file or d.kind notin ["var", "let"] or d.typ.isNil or l < 0 or l >= lines.len: continue
    var col = d.span.eCol.int - 1
    if col < lines[l].len and lines[l][col] == '*': inc col
    if col > lines[l].len: continue
    let rest = lines[l][col .. ^1].strip()
    if not rest.startsWith("=") or rest.startsWith("=="): continue
    let typ = lspTypeStr(d.typ)
    if typ.len > 0: hints.add((line: l, col: col, kind: 1, label: ": " & typ))
  var methodDots: Table[string, bool]        # "line:col" of module names, so `mod.f(x)` is not a method call
  for r in index.refs:
    if r.file == index.file and r.key.startsWith("m:"):
      methodDots[$r.span.sLine & ":" & $r.span.eCol] = true
  for r in index.refs:
    let l = r.span.sLine.int - 1
    if r.file != index.file or l < 0 or l >= lines.len or not index.decls.hasKey(r.key): continue
    let d = index.decls[r.key]
    if d.kind != "proc" or (d.file == r.file and d.span == r.span): continue
    var open = r.span.eCol.int - 1
    let text = lines[l]
    if open < text.len and text[open] == '[':
      while open < text.len and text[open] != ']': inc open
      inc open
    if open >= text.len or text[open] != '(': continue
    let decl = lspFileLines(index, d.file)
    let dl = d.span.sLine.int - 1
    if dl < 0 or dl >= decl.len: continue
    var sig: LspSig
    if not lspParseSig(d.name, decl[dl ..< min(decl.len, dl + 20)].join("\n"), max(0, d.span.eCol.int - 1), sig):
      continue
    let dot = r.span.sCol.int - 2
    let isMethod = dot >= 0 and text[dot] == '.' and ($r.span.sLine & ":" & $(dot + 1)) notin methodDots
    for n, arg in lspArgsAt(lines, l, open):
      let p = n + (if isMethod: 1 else: 0)
      if p >= sig.params.len: break
      if arg.line >= 0 and lspIsLiteral(arg.text):
        hints.add((line: arg.line, col: arg.col, kind: 2, label: lspParamName(sig.params[p]) & ":"))
  hints.sort(proc (a, b: tuple[line, col, kind: int, label: string]): int =
    result = cmp(a.line, b.line)
    if result == 0: result = cmp(a.col, b.col))
  for h in hints:
    if h.line < first or h.line > last: continue
    var item = %*{"position": {"line": h.line, "character": lspUnits(lines[h.line], h.col, utf8)},
                  "label": h.label, "kind": h.kind}
    if h.kind == 2: item["paddingRight"] = %true
    result.add(item)

proc lspExtras(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode) =
  case meth
  of "textDocument/semanticTokens/full", "textDocument/semanticTokens/range":
    (true, lspSemanticTokens(index, params, utf8))
  of "textDocument/foldingRange": (true, lspFoldingRanges(index))
  of "textDocument/selectionRange": (true, lspSelectionRanges(index, params, utf8))
  of "textDocument/inlayHint": (true, lspInlayHints(index, params, utf8))
  else: (false, newJNull())

# ---- references, highlight, rename, workspace symbols, call hierarchy (roadmap 28, L5) ----
''')

p.edit('src/24d_lsp_features.nim', 'code actions',
r'''proc lspWorkspaceFeature(roots: seq[string], docs: Table[string, LspDoc], meth: string,
                         params: JsonNode, utf8: bool): (bool, int, string, JsonNode) =
''',
r'''# ---- code actions: add a missing import (roadmap 28, L6) ----
proc lspQuoted(msg, prefix: string): string =
  let at = msg.find(prefix)
  if at < 0: return ""
  let start = at + prefix.len
  let stop = msg.find('\'', start)
  if stop < 0: return ""
  msg[start ..< stop]

# How a file in directory `dir` writes the import of `file`; "" when the path cannot be written unquoted.
proc lspImportPath(dir, file: string): string =
  result = relativePath(file, dir).replace('\\', '/')
  result.removeSuffix(".nash")
  for c in result:
    if c notin LspWordChars + {'/', '.'}: return ""
  if result in nativeModuleNames() or (result.startsWith("std/") and result[4 .. ^1] in nativeModuleNames()):
    result = "./" & result

proc lspStarred(lines: seq[string], sym: JsonNode): bool =
  let stop = sym["selectionRange"]["end"]
  let l = stop["line"].getInt(0)
  let col = lspByteCol(lines[l], stop["character"].getInt(0), false)
  col < lines[l].len and lines[l][col] == '*'

# True when the module at `file` exports a top-level `name`. `typeOnly`: only types count.
# CONTRACT(24d->11): one `*` makes a module strict; without any, everything is exported.
proc lspExports(file, name: string, typeOnly: bool): bool =
  var text = ""
  try: text = readSource(file)
  except CatchableError: return false
  if name notin text: return false
  var lines = text.split('\n')
  for l in lines.mitems: l.removeSuffix('\r')
  var parseErrs: seq[ParseDiag]
  var dropped: seq[string]
  lspResetParserState()
  let syms = newJArray()
  semIndex = SemIndex()          # lspSymbols looks names up through the line cache of an index
  try:
    lspSymbols(lines, file, parseProgramRecover(text, file, parseErrs, dropped, lspMaxDiagnostics), false, syms)
  except CatchableError: return false
  finally: semIndex = nil
  var strict = false
  var found = false
  var starred = false
  for s in syms:
    let star = lspStarred(lines, s)
    if star: strict = true
    for m in s["children"]:
      if m{"kind"}.getInt(0) in [8, 22] and lspStarred(lines, m): strict = true
    let kind = s{"kind"}.getInt(0)
    if s{"name"}.getStr("") == name and (not typeOnly or kind in [5, 10, 23]):
      found = true
      if star: starred = true
    if kind == 10 and not typeOnly:
      for m in s["children"]:
        if m{"name"}.getStr("") == name:
          found = true
          if star: starred = true
  found and (starred or not strict)

# The workspace modules that would provide `name`, as import paths.
proc lspModulesFor(roots: seq[string], docs: Table[string, LspDoc], self, name: string, typeOnly: bool): seq[string] =
  var files: seq[string]
  for r in roots:
    if dirExists(r): lspWalkNashFiles(r, files)
  for uri, doc in docs:
    if doc.path.len > 0:
      let p = normalizedPath(absolutePath(doc.path))
      if p.endsWith(".nash") and p notin files: files.add(p)
  files.sort()
  let dir = parentDir(self)
  for f in files:
    if f == self: continue
    let path = lspImportPath(dir, f)
    if path.len == 0: continue
    # the module's own name (`helper.f` without the import), else a name it exports
    if (not typeOnly and splitFile(f).name == name) or lspExports(f, name, typeOnly):
      result.add(path)
      if result.len >= 10: break

# The 0-based line a new `import` goes to: after the last top-level import, else after the leading comments.
proc lspImportSlot(lines: seq[string]): int =
  var head = true
  var after = -1
  for i, l in lines:
    if head and l.startsWith("#"): result = i + 1
    else: head = false
    if lspIsImportLine(l) or (after == i and l.startsWith(" ") and l.strip().len > 0):
      after = i + 1
  if after >= 0: result = after

proc lspCodeActions(roots: seq[string], docs: Table[string, LspDoc], params: JsonNode, utf8: bool): JsonNode =
  result = newJArray()
  let uri = params{"textDocument"}{"uri"}.getStr("")
  if not docs.hasKey(uri): return
  let only = params{"context"}{"only"}.getElems()
  if only.len > 0:
    var wanted = false
    for k in only:
      if k.getStr("-") in ["", "quickfix"]: wanted = true
    if not wanted: return
  let doc = docs[uri]
  let eol = if "\r\n" in doc.text: "\r\n" else: "\n"
  var lines = doc.text.split('\n')
  for l in lines.mitems: l.removeSuffix('\r')
  let slot = lspImportSlot(lines)
  var done: seq[string]
  for diag in params{"context"}{"diagnostics"}.getElems():
    let msg = diag{"message"}.getStr("")
    var paths: seq[string]
    let native = lspQuoted(msg, "add 'import ")
    if native.len > 0:
      paths.add(native)
    elif doc.path.len > 0 and "' in module '" notin msg:
      var name = lspQuoted(msg, "Undeclared identifier '")
      let typeOnly = name.len == 0
      if typeOnly: name = lspQuoted(msg, "Unknown type '")
      if name.len > 0:
        paths = lspModulesFor(roots, docs, normalizedPath(absolutePath(doc.path)), name, typeOnly)
    for path in paths:
      let stmt = "import " & path
      if path in done: continue
      done.add(path)
      var present = false
      for l in lines:
        if l.strip() == stmt: present = true
      if present: continue
      var line = slot
      var col = 0
      var newText = stmt & eol
      if line > lines.high:          # no line break at the end of the document
        line = lines.high
        col = lspUnits(lines[line], lines[line].len, utf8)
        newText = eol & stmt
      var changes = newJObject()
      changes[uri] = %*[{"range": {"start": {"line": line, "character": col},
                                   "end": {"line": line, "character": col}}, "newText": newText}]
      result.add(%*{"title": "Add '" & stmt & "'", "kind": "quickfix", "diagnostics": [diag],
                    "edit": {"changes": changes}})

proc lspWorkspaceFeature(roots: seq[string], docs: Table[string, LspDoc], meth: string,
                         params: JsonNode, utf8: bool): (bool, int, string, JsonNode) =
''')

p.edit('src/24d_lsp_features.nim', 'dispatch codeAction',
r'''  of "workspace/symbol":
    let query''',
r'''  of "textDocument/codeAction":
    return (true, 0, "", lspCodeActions(roots, docs, params, utf8))

  of "workspace/symbol":
    let query''')

p.new_file('tests/lsp/19_semantic_tokens.json', 'scenario 19_semantic_tokens',
r'''{
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "capabilities": {}
    }
   }
  },
  {
   "expect": {
    "id": 1,
    "result": {}
   }
  },
  {
   "send": {
    "method": "initialized",
    "params": {}
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash",
      "languageId": "nash",
      "version": 1,
      "text": "let n = 1\nvar m = n\necho m\necho \"ก\", m\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/main.nash",
     "diagnostics": []
    }
   }
  },
  {
   "send": {
    "id": 10,
    "method": "textDocument/semanticTokens/full",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": {
     "data": [
      0,
      4,
      1,
      5,
      3,
      1,
      4,
      1,
      5,
      1,
      0,
      4,
      1,
      5,
      2,
      1,
      5,
      1,
      5,
      0,
      1,
      10,
      1,
      5,
      0
     ]
    }
   }
  },
  {
   "send": {
    "id": 99,
    "method": "shutdown"
   }
  },
  {
   "expect": {
    "id": 99,
    "result": null
   }
  },
  {
   "send": {
    "method": "exit"
   }
  }
 ]
}
''')

p.new_file('tests/lsp/20_folding_selection.json', 'scenario 20_folding_selection',
r'''{
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "capabilities": {}
    }
   }
  },
  {
   "expect": {
    "id": 1,
    "result": {}
   }
  },
  {
   "send": {
    "method": "initialized",
    "params": {}
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash",
      "languageId": "nash",
      "version": 1,
      "text": "# a\n# b\nproc f(x: int) =\n  if x > 0:\n    echo x\n\nf(1)\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/main.nash",
     "diagnostics": []
    }
   }
  },
  {
   "send": {
    "id": 10,
    "method": "textDocument/foldingRange",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": [
     {
      "startLine": 0,
      "endLine": 1,
      "kind": "comment"
     },
     {
      "startLine": 2,
      "endLine": 4
     },
     {
      "startLine": 3,
      "endLine": 4
     }
    ]
   }
  },
  {
   "send": {
    "id": 11,
    "method": "textDocument/selectionRange",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "positions": [
      {
       "line": 4,
       "character": 9
      }
     ]
    }
   }
  },
  {
   "expect": {
    "id": 11,
    "result": [
     {
      "range": {
       "start": {
        "line": 4,
        "character": 9
       },
       "end": {
        "line": 4,
        "character": 10
       }
      },
      "parent": {
       "range": {
        "start": {
         "line": 4,
         "character": 4
        },
        "end": {
         "line": 4,
         "character": 10
        }
       },
       "parent": {
        "range": {
         "start": {
          "line": 3,
          "character": 2
         },
         "end": {
          "line": 4,
          "character": 10
         }
        },
        "parent": {
         "range": {
          "start": {
           "line": 2,
           "character": 0
          },
          "end": {
           "line": 4,
           "character": 10
          }
         },
         "parent": {
          "range": {
           "start": {
            "line": 0,
            "character": 0
           },
           "end": {
            "line": 7,
            "character": 0
           }
          }
         }
        }
       }
      }
     }
    ]
   }
  },
  {
   "send": {
    "id": 99,
    "method": "shutdown"
   }
  },
  {
   "expect": {
    "id": 99,
    "result": null
   }
  },
  {
   "send": {
    "method": "exit"
   }
  }
 ]
}
''')

p.new_file('tests/lsp/21_inlay_hints.json', 'scenario 21_inlay_hints',
r'''{
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "capabilities": {}
    }
   }
  },
  {
   "expect": {
    "id": 1,
    "result": {}
   }
  },
  {
   "send": {
    "method": "initialized",
    "params": {}
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash",
      "languageId": "nash",
      "version": 1,
      "text": "proc plus(a: int, b: int): int =\n  a + b\nlet n = plus(1, 2)\nvar s: string = \"x\"\necho n, s\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/main.nash",
     "diagnostics": []
    }
   }
  },
  {
   "send": {
    "id": 10,
    "method": "textDocument/inlayHint",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "range": {
      "start": {
       "line": 0,
       "character": 0
      },
      "end": {
       "line": 5,
       "character": 0
      }
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": [
     {
      "position": {
       "line": 2,
       "character": 5
      },
      "label": ": int",
      "kind": 1
     },
     {
      "position": {
       "line": 2,
       "character": 13
      },
      "label": "a:",
      "kind": 2
     },
     {
      "position": {
       "line": 2,
       "character": 16
      },
      "label": "b:",
      "kind": 2
     }
    ]
   }
  },
  {
   "send": {
    "id": 99,
    "method": "shutdown"
   }
  },
  {
   "expect": {
    "id": 99,
    "result": null
   }
  },
  {
   "send": {
    "method": "exit"
   }
  }
 ]
}
''')

p.new_file('tests/lsp/22_action_native_import.json', 'scenario 22_action_native_import',
r'''{
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "capabilities": {}
    }
   }
  },
  {
   "expect": {
    "id": 1,
    "result": {}
   }
  },
  {
   "send": {
    "method": "initialized",
    "params": {}
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash",
      "languageId": "nash",
      "version": 1,
      "text": "echo parseJson(\"1\")\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/main.nash",
     "diagnostics": [
      {
       "message": {
        "$contains": "add 'import json'"
       }
      }
     ]
    }
   }
  },
  {
   "send": {
    "id": 10,
    "method": "textDocument/codeAction",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "range": {
      "start": {
       "line": 0,
       "character": 0
      },
      "end": {
       "line": 0,
       "character": 1
      }
     },
     "context": {
      "diagnostics": [
       {
        "range": {
         "start": {
          "line": 0,
          "character": 0
         },
         "end": {
          "line": 0,
          "character": 1
         }
        },
        "message": "x (builtin of module 'json': add 'import json')"
       }
      ]
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": [
     {
      "title": "Add 'import json'",
      "kind": "quickfix",
      "edit": {
       "changes": {
        "${DIR}/main.nash": [
         {
          "range": {
           "start": {
            "line": 0,
            "character": 0
           },
           "end": {
            "line": 0,
            "character": 0
           }
          },
          "newText": "import json\n"
         }
        ]
       }
      }
     }
    ]
   }
  },
  {
   "send": {
    "id": 99,
    "method": "shutdown"
   }
  },
  {
   "expect": {
    "id": 99,
    "result": null
   }
  },
  {
   "send": {
    "method": "exit"
   }
  }
 ]
}
''')

p.new_file('tests/lsp/23_action_workspace_import.json', 'scenario 23_action_workspace_import',
r'''{
 "files": {
  "helper.nash": "proc twice*(n: int): int =\n  n * 2\n",
  "other.nash": "proc twice(n: int): int =\n  n\n\nproc unused*() =\n  discard\n"
 },
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "capabilities": {}
    }
   }
  },
  {
   "expect": {
    "id": 1,
    "result": {}
   }
  },
  {
   "send": {
    "method": "initialized",
    "params": {}
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash",
      "languageId": "nash",
      "version": 1,
      "text": "echo twice(4)\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/main.nash",
     "diagnostics": [
      {
       "message": {
        "$contains": "Undeclared identifier 'twice'"
       }
      }
     ]
    }
   }
  },
  {
   "send": {
    "id": 10,
    "method": "textDocument/codeAction",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "range": {
      "start": {
       "line": 0,
       "character": 0
      },
      "end": {
       "line": 0,
       "character": 1
      }
     },
     "context": {
      "diagnostics": [
       {
        "range": {
         "start": {
          "line": 0,
          "character": 0
         },
         "end": {
          "line": 0,
          "character": 1
         }
        },
        "message": "Undeclared identifier 'twice'"
       }
      ]
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": [
     {
      "title": "Add 'import helper'",
      "kind": "quickfix",
      "edit": {
       "changes": {
        "${DIR}/main.nash": [
         {
          "range": {
           "start": {
            "line": 0,
            "character": 0
           },
           "end": {
            "line": 0,
            "character": 0
           }
          },
          "newText": "import helper\n"
         }
        ]
       }
      }
     }
    ]
   }
  },
  {
   "send": {
    "id": 99,
    "method": "shutdown"
   }
  },
  {
   "expect": {
    "id": 99,
    "result": null
   }
  },
  {
   "send": {
    "method": "exit"
   }
  }
 ]
}
''')

p.edit('docs/roadmaps/28-lsp.md', 'status board',
r'''| L6 – L8 | not started | | |
''',
r'''| L6 | delivered (rev 218), NOT yet run by the maintainer | not reported | 28.21 |
| L7 – L8 | not started | | |
''')

p.edit('docs/roadmaps/28-lsp.md', 'L6 notes',
r'''## 28.11 Questions for the maintainer''',
r'''## 28.21 L6 notes: extras (rev 218)

* Requests: `semanticTokens/full` and `/range` (names only, from the semantic index), `foldingRange` and
  `selectionRange` (from the text, so they work on a file with errors), `inlayHint` (inferred types of `var` / `let` /
  `const`; parameter names before literal arguments), `codeAction` (quick fix that adds a missing `import`).
* The code action reads the diagnostics the client sends back: `add 'import X'` for a native module, else an
  `Undeclared identifier` / `Unknown type` name is looked up among the modules under the workspace roots (parsed,
  not checked; export rule of `*` applied).
* Gaps: no tokens or hints inside template bodies or uninstantiated generics; no hints for builtins, templates,
  loop variables or tuple unpacking; an error from a method call of an unimported proc may have another message and
  then gets no quick fix; re-exported names are not followed. Scenarios 19-23.

## 28.11 Questions for the maintainer''')

p.edit('ARCHITECTURE.md', 'revision',
r'''**Revision 217** (2026-12-24).''',
r'''**Revision 218** (2026-12-25).''')

p.edit('docs/HISTORY.md', 'history',
r'''  scenarios, `check_lsp_recovery.py` 0 failed (RSS ~4.6 MB), `check_sync.py` in sync (49 / 384 / 390).
''',
r'''  scenarios, `check_lsp_recovery.py` 0 failed (RSS ~4.6 MB), `check_sync.py` in sync (49 / 384 / 390).
- **Rev 218** (2026-12-25) `lsp-6-extras` (roadmap 28, L6, base `ec16d05`; NOT yet run by the maintainer): semantic
  tokens, folding and selection ranges, inlay hints, code action that adds a missing `import` (28.21); LSP scenarios 19-23.
''')

p.edit('docs/STATUS.md', 'work board',
r'''L6–L8 open''',
r'''L6 `lsp-6-extras` delivered (rev 218, not yet run); L7–L8 open''')

p.run()
