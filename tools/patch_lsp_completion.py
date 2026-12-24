#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-lsp-4-completion", title="LSP completion and signature help (roadmap 28, L4)")
# base commit seen by the author: 7b8119f (dev-lsp)

p.edit('src/24c_lsp_analysis.nim', 'checker hand-over variables',
r"""# Every parse error, then one error per failing top-level statement. A lexer error stops the analysis.
""",
r"""var lspWantTc = false          # completion asks for the checker of the next analysis
var lspTcOut: TypeChecker

# Every parse error, then one error per failing top-level statement. A lexer error stops the analysis.
""")

p.edit('src/24c_lsp_analysis.nim', 'keep the checker when asked',
r"""    let tc = newTypeChecker(baseDir)
""",
r"""    let tc = newTypeChecker(baseDir)
    if lspWantTc: lspTcOut = tc
""")

p.edit('src/24b_lsp_rpc.nim', 'forward declarations',
r"""proc lspFeature(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode)   # 24d
""",
r"""proc lspFeature(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode)   # 24d
proc lspAssist(path, text: string, last: SemIndex, meth: string, params: JsonNode, utf8: bool): JsonNode   # 24d
proc lspResolve(item: JsonNode): JsonNode   # 24d
""")

p.edit('src/24b_lsp_rpc.nim', 'capabilities',
r"""        "hoverProvider": true,
""",
r"""        "completionProvider": {"triggerCharacters": ["."], "resolveProvider": true},
        "signatureHelpProvider": {"triggerCharacters": ["(", ","]},
        "hoverProvider": true,
""")

p.edit('src/24b_lsp_rpc.nim', 'dispatch',
r"""    srv.lspReply(id, newJNull())
  else:
    let uri""",
r"""    srv.lspReply(id, newJNull())
  elif meth == "completionItem/resolve":
    srv.lspReply(id, lspResolve(params))
  elif meth in ["textDocument/completion", "textDocument/signatureHelp"]:
    let uri = params{"textDocument"}{"uri"}.getStr("")
    if not srv.docs.hasKey(uri):
      srv.lspReply(id, newJNull())
      return
    let doc = srv.docs[uri]
    srv.lspReply(id, lspAssist(doc.path, doc.text, doc.index, meth, params, srv.utf8))
    when declared(GC_fullCollect): GC_fullCollect()
  else:
    let uri""")

p.edit('src/24b_lsp_rpc.nim', 'no shell completion in the server',
r"""  var srv = LspServer(output: stdout)
""",
r"""  var srv = LspServer(output: stdout)
  shellCompletionAllowed = false   # completion must never start bash
""")

p.edit('src/24d_lsp_features.nim', 'completion and signature help',
r"""  else:
    result = (false, newJNull())
""",
r'''  else:
    result = (false, newJNull())

# ---- completion, signature help (roadmap 28, L4) ----
# NOTE(design): each request checks a copy of the document with the cursor line replaced, so half-typed code does not
# matter; 19 then completes against that checker. Locals are gone after checking: they come from the index and are
# scoped by indentation.
const LspWordChars = {'a'..'z', 'A'..'Z', '0'..'9', '_'}

type LspSig = object
  label, doc: string
  params: seq[string]

# `line` with the contents of string literals replaced and the comment cut; byte positions are kept.
proc lspMask(line: string): tuple[text: string, open: bool] =
  var quoted = false
  var i = 0
  while i < line.len:
    let c = line[i]
    if quoted:
      if c == '\\' and i + 1 < line.len:
        result.text.add("__")
        i += 2
        continue
      if c == '"': quoted = false
      result.text.add(if c == '"': '"' else: '_')
    elif c == '#': break
    else:
      if c == '"': quoted = true
      result.text.add(c)
    inc i
  result.open = quoted

proc lspIndent(s: string): int = s.len - s.strip(trailing = false).len

proc lspStartsAny(s: string, words: openArray[string]): bool =
  for w in words:
    if s.startsWith(w): return true

proc lspVisible(lines: seq[string], d: SemDecl, cur, curIndent: int): bool =
  var at = d.span.sLine.int - 1
  if at < 0 or at > cur or at >= lines.len: return false
  var need = 0
  if d.kind == "param":
    while at > 0 and not lines[at].strip().lspStartsAny(["proc ", "func ", "iterator ", "template ", "converter "]) and
          '(' notin lines[at]:
      dec at
    need = lspIndent(lines[at]) + 1
  else:
    let s = lines[at].strip()
    need = lspIndent(lines[at])
    if s.lspStartsAny(["for ", "while ", "if ", "elif ", "of ", "except "]): inc need
    elif not s.lspStartsAny(["var ", "let ", "const "]):
      var h = at - 1        # a member of a `var` / `let` section belongs to the block of the section
      while h >= 0 and (lines[h].strip().len == 0 or lspIndent(lines[h]) >= need): dec h
      if h >= 0 and lines[h].strip() in ["var", "let", "const"]: need = lspIndent(lines[h])
  if at == cur: return true
  for l in at + 1 ..< cur:
    let s = lines[l].strip()
    if s.len == 0 or s[0] in {'#', ')'}: continue
    if lspIndent(lines[l]) < need: return false
  curIndent >= need

proc lspLocals(index: SemIndex, lines: seq[string], cur, curIndent: int): Table[string, SemDecl] =
  for key, d in index.decls:
    if d.file != index.file or d.kind notin ["var", "let", "const", "param"]: continue
    if not lspVisible(lines, d, cur, curIndent): continue
    if d.name notin result or result[d.name].span.sLine < d.span.sLine: result[d.name] = d

# Splits the text of a parameter list at top-level commas.
proc lspSplitParams(s: string): seq[string] =
  var depth = 0
  var cur = ""
  var quoted = false
  for c in s:
    if c == '"': quoted = not quoted
    if not quoted:
      if c in {'(', '[', '{'}: inc depth
      elif c in {')', ']', '}'}: dec depth
      elif c in {',', ';'} and depth == 0:
        if cur.strip().len > 0: result.add(cur.strip())
        cur = ""
        continue
    cur.add(c)
  if cur.strip().len > 0: result.add(cur.strip())

# The signature written in `text` from byte `start`: parameter list and what follows it up to the body.
proc lspParseSig(name, text: string, start: int, sig: var LspSig): bool =
  var i = start
  var brackets = 0
  while i < text.len and (brackets > 0 or text[i] != '('):
    if text[i] == '[': inc brackets
    elif text[i] == ']': dec brackets
    elif brackets == 0 and text[i] in {'=', '\n'}: return false
    inc i
  if i >= text.len: return false
  let first = i + 1
  var depth = 0
  while i < text.len:
    if text[i] == '(': inc depth
    elif text[i] == ')':
      dec depth
      if depth == 0: break
    inc i
  if i >= text.len: return false
  sig.params = lspSplitParams(text[first ..< i].replace("\n", " "))
  var tail = text[i + 1 .. ^1].split('\n')[0]
  let pragma = tail.find("{.")
  if pragma >= 0: tail = tail[0 ..< pragma]
  let eq = tail.find('=')
  if eq >= 0: tail = tail[0 ..< eq]
  sig.label = name & "(" & sig.params.join(", ") & ")" & tail.strip(leading = false)
  true

proc lspParamName(p: string): string = p.split({':', '='})[0].strip()

# Declared procs of that name (all overloads), else the builtin rows, else the fields of an object type.
proc lspSignatures(tc: TypeChecker, index: SemIndex, name: string): tuple[sigs: seq[LspSig], isObject: bool] =
  var decls: seq[SemDecl]
  for key, d in index.decls:
    if d.name == name and d.kind == "proc": decls.add(d)
  decls.sort(proc (a, b: SemDecl): int =
    result = cmp(a.file, b.file)
    if result == 0: result = cmp(a.span.sLine, b.span.sLine))
  for d in decls:
    let lines = lspFileLines(index, d.file)
    let l = d.span.sLine.int - 1
    if l < 0 or l >= lines.len: continue
    let text = lines[l ..< min(lines.len, l + 20)].join("\n")
    var sig = LspSig(doc: d.note)
    if lspParseSig(name, text, max(0, d.span.eCol.int - 1), sig): result.sigs.add(sig)
  if result.sigs.len > 0: return
  if name in tc.types and tc.types[name].kind == tkObject and nativeTypeShown(tc, name, tc.types[name]):
    var sig: LspSig
    for f in tc.types[name].objFields: sig.params.add(f.name & ": " & lspTypeStr(f.typ))
    sig.label = name & "(" & sig.params.join(", ") & ")"
    return (@[sig], true)
  if not nativeNameShown(tc, name): return
  for row in BuiltinDocs:
    if row.name != name: continue
    var sig = LspSig(doc: row.desc)
    if lspParseSig(name, row.sig, 0, sig):
      sig.label = row.sig
      result.sigs.add(sig)

# The call whose argument list holds the cursor.
proc lspCallAt(lines: seq[string], line, col: int): tuple[name: string, isMethod: bool, args: seq[string]] =
  var parts: seq[string]
  for l in max(0, line - 30) .. line:
    let s = if l == line: lines[l][0 ..< col] else: lines[l]
    parts.add(lspMask(s).text)
  let text = parts.join("\n")
  var depth = 0
  var last = text.len
  var i = text.len - 1
  while i >= 0:
    let c = text[i]
    if c in {')', ']', '}'}: inc depth
    elif c in {'(', '[', '{'}:
      if depth > 0: dec depth
      elif c == '(': break
      else:                      # inside a list literal: its commas are not argument separators
        result.args.setLen(0)
        last = i
    elif c == ',' and depth == 0:
      result.args.insert(text[i + 1 ..< last].strip(), 0)
      last = i
    dec i
  if i < 0: return ("", false, newSeq[string]())
  result.args.insert(text[i + 1 ..< last].strip(), 0)
  var j = i - 1
  if j >= 0 and text[j] == ']':             # explicit instantiation  f[int](x)
    while j >= 0 and text[j] != '[': dec j
    dec j
  var k = j
  while k >= 0 and text[k] in LspWordChars: dec k
  result.name = text[k + 1 .. j]
  result.isMethod = k >= 0 and text[k] == '.'
  let before = text[0 .. k].strip(leading = false)
  if before.endsWith("proc") or before.endsWith("func") or before.endsWith("iterator") or before.endsWith("template"):
    result.name = ""

proc lspSignatureHelp(tc: TypeChecker, index: SemIndex, lines: seq[string], line, col: int): JsonNode =
  let call = lspCallAt(lines, line, col)
  if call.name.len == 0: return newJNull()
  let found = lspSignatures(tc, index, call.name)
  if found.sigs.len == 0: return newJNull()
  var arg = call.args.len - 1 + (if call.isMethod: 1 else: 0)
  var named = ""
  let cur = call.args[^1]
  let sep = cur.find(if found.isObject: ':' else: '=')
  if sep > 0: named = cur[0 ..< sep].strip()
  var active = -1
  var activeArg = arg
  var sigs = newJArray()
  for i, s in found.sigs:
    var params = newJArray()
    var at = -1
    for n, p in s.params:
      params.add(%*{"label": p})
      if named.len > 0 and lspParamName(p) == named: at = n
    if active < 0 and (at >= 0 or (named.len == 0 and arg < s.params.len)):
      active = i
      if at >= 0: activeArg = at
    var item = %*{"label": s.label, "parameters": params}
    if s.doc.len > 0: item["documentation"] = %s.doc
    sigs.add(item)
  %*{"signatures": sigs, "activeSignature": max(active, 0), "activeParameter": activeArg}

# The type of the expression that ends just before the dot at `dot`: `a`, `a.b`, `f(x).b`, `xs[0]`, `"text"`.
proc lspRecvType(tc: TypeChecker, head: string, dot: int): NType =
  var segs: seq[tuple[name, ops: string]]
  var i = dot - 1
  while true:
    var ops = ""
    while i >= 0 and head[i] in {')', ']'}:
      let isCall = head[i] == ')'
      var depth = 0
      while i >= 0:
        if head[i] in {')', ']'}: inc depth
        elif head[i] in {'(', '['}:
          dec depth
          if depth == 0: break
        dec i
      ops = (if isCall: "(" else: "[") & ops
      dec i
    if i >= 0 and head[i] == '"':
      segs.insert((name: "\"", ops: ops), 0)
      break
    var j = i
    while j >= 0 and head[j] in LspWordChars: dec j
    if j == i: return nil
    segs.insert((name: head[j + 1 .. i], ops: ops), 0)
    if j >= 0 and head[j] == '.': i = j - 1
    else: break
  var t: NType = nil
  var first = 0
  var ops = segs[0].ops
  let mods = tc.lookupModuleAlias(segs[0].name)
  if mods.len > 0:
    if segs.len < 2: return nil
    let (ok, info) = tc.lookupQualifiedSym(mods, segs[1].name)
    if not ok: return nil
    t = info.typ
    ops = segs[1].ops
    first = 1
  elif segs[0].name == "\"":
    t = tStr
  else:
    let (ok, info) = tc.scope.lookupSym(segs[0].name)
    if ok: t = info.typ
    elif segs[0].name in tc.types:
      t = tc.types[segs[0].name]
      if ops.startsWith("("): ops = ops[1 .. ^1]
  for n in first ..< segs.len:
    if n > first:
      var next: NType = nil
      if not t.isNil and t.kind == tkObject:
        for f in t.objFields:
          if f.name == segs[n].name: next = f.typ
      elif not t.isNil and t.kind == tkTuple:
        for f in t.tupFields:
          if f.name == segs[n].name: next = f.typ
      if next.isNil:
        let (ok, info) = tc.scope.lookupSym(segs[n].name)
        if ok and symIsProc(info): next = info.typ
      t = next
      ops = segs[n].ops
    if not t.isNil and t.kind == tkProc:
      t = t.procRet
      if ops.startsWith("("): ops = ops[1 .. ^1]
    for op in ops:
      if op != '[' or t.isNil: continue
      if t.kind == tkSeq: t = t.seqElem
      elif t.kind == tkTable: t = t.tabVal
  t

proc lspBuiltinSig(name: string): string =
  for row in BuiltinDocs:
    if row.name == name: return row.sig

# CompletionItemKind: 2 method, 3 function, 5 field, 6 variable, 7 class, 9 module, 13 enum, 14 keyword,
# 17 file, 19 folder, 20 enum member, 22 struct
proc lspItem(label: string, kind: int, detail = ""): JsonNode =
  result = %*{"label": label, "kind": kind}
  if detail.len > 0: result["detail"] = %detail

proc lspNameItem(tc: TypeChecker, index: SemIndex, locals: Table[string, SemDecl], name: string): JsonNode =
  if name in locals: return lspItem(name, 6, lspTypeStr(locals[name].typ))
  let (ok, info) = tc.scope.lookupSym(name)
  if ok:
    if info.isEnumConst: return lspItem(name, 20, lspTypeStr(info.typ))
    if symIsProc(info):
      let s = lspSignatures(tc, index, name).sigs
      return lspItem(name, 3, if s.len > 0: s[0].label else: lspTypeStr(info.typ))
    return lspItem(name, 6, lspTypeStr(info.typ))
  if name in tc.types:
    let k = tc.types[name].kind
    return lspItem(name, if k == tkEnum: 13 elif k == tkObject: 22 else: 7)
  if not tc.curModule.isNil and name in tc.curModule.moduleAliases: return lspItem(name, 9)
  if name in NashKeywords: return lspItem(name, 14)
  let sig = lspBuiltinSig(name)
  if sig.len > 0:
    result = lspItem(name, 3, sig)
    result["data"] = %*{"builtin": name}
    return
  lspItem(name, 3)

# Methods and fields of a value of type `t`.
proc lspMemberItems(tc: TypeChecker, index: SemIndex, t: NType, prefix: string): seq[JsonNode] =
  if t.isNil: return
  var names = methodsForType(t)
  addExtraMethods(tc, t, names)
  var scopes = @[tc.globalScope]
  if not tc.curModule.isNil:
    for b in tc.curModule.activeImports:
      if not b.modInfo.isNil and not b.modInfo.isNative: scopes.add(exportScope(b.modInfo))
  var procs: seq[string]
  for sc in scopes:
    for name, info in sc.syms:
      if symIsProc(info) and info.typ.procParams.len > 0 and sameType(info.typ.procParams[0].typ, t):
        procs.add(name)
    for name, infos in sc.overloads:
      for info in infos:
        if symIsProc(info) and info.typ.procParams.len > 0 and sameType(info.typ.procParams[0].typ, t):
          procs.add(name)
  for p in procs:
    if p notin names: names.add(p)
  names.sort()
  for i, name in names:
    if not name.startsWith(prefix) or isCompilerGenName(name) or names.find(name) != i: continue
    var item: JsonNode = nil
    if t.kind == tkObject:
      for f in t.objFields:
        if f.name == name: item = lspItem(name, 5, lspTypeStr(f.typ))
    elif t.kind == tkEnum and name in t.enumMembers:
      item = lspItem(name, 20, lspTypeStr(t))
    if item.isNil and name in procs:
      let s = lspSignatures(tc, index, name).sigs
      item = lspItem(name, 2, if s.len > 0: s[0].label else: "")
    if item.isNil:
      item = lspItem(name, 2, lspBuiltinSig(name))
      if item.hasKey("detail"): item["data"] = %*{"builtin": name}
    result.add(item)

# `name = ` (calls) or `name: ` (object construction) while an argument name is being typed.
proc lspNamedItems(tc: TypeChecker, index: SemIndex, lines: seq[string], line, col: int,
                   prefix: string): seq[JsonNode] =
  let call = lspCallAt(lines, line, col)
  if call.name.len == 0 or call.args[^1] != prefix: return
  let found = lspSignatures(tc, index, call.name)
  var used: seq[string]
  for i in 0 ..< call.args.high:
    used.add(call.args[i].split({':', '='})[0].strip())
  let positional = if call.isMethod: 1 else: 0
  var seen: seq[string]
  for s in found.sigs:
    for n, p in s.params:
      let name = lspParamName(p)
      if n < positional or name in used or name in seen or not name.startsWith(prefix): continue
      seen.add(name)
      let text = name & (if found.isObject: ": " else: " = ")
      result.add(%*{"label": text.strip(), "kind": 5, "detail": p, "insertText": text,
                    "filterText": name, "sortText": "0" & name})

proc lspCompletionItems(tc: TypeChecker, index: SemIndex, lines: seq[string], line, col: int,
                        locals: Table[string, SemDecl]): tuple[start: int, items: seq[JsonNode]] =
  let text = lines[line]
  let head = text[0 ..< col]
  let trimmed = head.strip(trailing = false)
  result.start = col
  if trimmed.len > 0 and trimmed[0] in {':', '%', '!'}: return      # REPL commands are not part of a file
  let isImport = trimmed.lspStartsAny(["import ", "include ", "from ", "export "])
  if not isImport:
    let m = lspMask(head)
    if m.open or m.text.len < head.len: return                       # inside a string or a comment
  var start = col
  while start > 0 and text[start - 1] in LspWordChars: dec start
  let prefix = text[start ..< col]
  let dot = start - 1
  let isDot = dot >= 0 and text[dot] == '.'
  result.start = start
  if isDot and not isImport:
    var r = dot
    while r > 0 and text[r - 1] in LspWordChars: dec r
    let recv = text[r ..< dot]
    let plain = recv.len > 0 and (r == 0 or text[r - 1] != '.')
    let isNamespace = plain and (tc.lookupModuleAlias(recv).len > 0 or
                                 (recv in tc.types and tc.types[recv].kind == tkEnum))
    if not isNamespace:
      result.items = lspMemberItems(tc, index, lspRecvType(tc, head, dot), prefix)
      return
  if not isImport and not isDot:
    result.items = lspNamedItems(tc, index, lines, line, col, prefix)
  var names: seq[string]
  if prefix.len == 0 and not isImport and not isDot:
    # nothing typed yet: only what the program itself declares
    for name in locals.keys: names.add(name)
    for name, info in tc.globalScope.syms:
      if not info.isEnumConst and not isCompilerGenName(name) and name notin names: names.add(name)
    names.sort()
  else:
    let (at, matches) = getCompletions(text, col, tc)
    result.start = at
    names = matches
    if not isImport and not isDot:
      for name in locals.keys:
        if name.startsWith(prefix) and name notin names: names.add(name)
      names.sort()
  var previous = ""
  for name in names:
    if name == previous: continue
    previous = name
    if isImport and (not trimmed.startsWith("from ") or " import " notin trimmed):
      result.items.add(lspItem(name, if name.endsWith("/"): 19 else: 9))
    else:
      result.items.add(lspNameItem(tc, index, locals, name))

# The document with the cursor line replaced by something that parses.
proc lspProbe(lines: seq[string], line, col: int): string =
  var copy = lines
  let s = lines[line].strip()
  let indent = if s.len == 0: col else: lspIndent(lines[line])
  var deeper = false
  for l in line + 1 ..< lines.len:
    if lines[l].strip().len > 0:
      deeper = lspIndent(lines[l]) > indent
      break
  let at = s.find(" import ")
  let body =
    if s.startsWith("from ") and at > 0: "import " & s[5 ..< at]
    elif s.startsWith("else") or s.startsWith("elif "): (if deeper: "else:" else: "else: discard")
    elif deeper: "if true:"
    else: "discard"
  copy[line] = repeat(' ', indent) & body
  copy.join("\n")

proc lspAssist(path, text: string, last: SemIndex, meth: string, params: JsonNode, utf8: bool): JsonNode =
  var lines = text.split('\n')
  for l in lines.mitems: l.removeSuffix('\r')
  let line = params{"position"}{"line"}.getInt(-1)
  if line < 0 or line >= lines.len: return newJNull()
  let col = lspByteCol(lines[line], params{"position"}{"character"}.getInt(0), utf8)
  let index = SemIndex()
  lspWantTc = true
  try: discard lspDiagnostics(path, lspProbe(lines, line, col), utf8, index)
  finally: lspWantTc = false
  var tc = lspTcOut
  lspTcOut = nil
  if tc.isNil: tc = newTypeChecker()
  # a declaration that the probe lost (the cursor line was part of it) is taken from the last analysis
  if not last.isNil:
    for key, d in last.decls:
      if d.kind == "proc" and key notin index.decls:
        index.decls[key] = d
        if d.file notin index.lines: index.lines[d.file] = lspFileLines(last, d.file)
  let curIndent = if lines[line].strip().len == 0: col else: lspIndent(lines[line])
  let locals = lspLocals(index, lines, line, curIndent)
  let scope = newScope(tc.globalScope)
  for name, d in locals:
    scope.syms[name] = SymInfo(typ: d.typ, mutable: d.kind == "var")
  tc.scope = scope
  if meth == "textDocument/signatureHelp":
    return lspSignatureHelp(tc, index, lines, line, col)
  let found = lspCompletionItems(tc, index, lines, line, col, locals)
  let range = lspRange(@[lines[line]], 0, found.start, 0, col, utf8)
  if found.start >= col:                 # lspRange widens an empty range
    range["start"]["character"] = %lspUnits(lines[line], col, utf8)
    range["end"]["character"] = %lspUnits(lines[line], col, utf8)
  range["start"]["line"] = %line
  range["end"]["line"] = %line
  var items = newJArray()
  for item in found.items:
    let newText = if item.hasKey("insertText"): item["insertText"].getStr("") else: item["label"].getStr("")
    item["textEdit"] = %*{"range": range, "newText": newText}
    items.add(item)
  %*{"isIncomplete": false, "items": items}

# completionItem/resolve: the documentation of a builtin is long, so it is sent only for the selected item.
proc lspResolve(item: JsonNode): JsonNode =
  result = item
  let name = item{"data"}{"builtin"}.getStr("")
  if name.len == 0: return
  var doc = ""
  for row in BuiltinDocs:
    if row.name != name: continue
    if doc.len > 0: doc.add("\n\n")
    doc.add("```nash\n" & row.sig & "\n```\n" & row.desc)
  if doc.len > 0: result["documentation"] = %*{"kind": "markdown", "value": doc}
''')

p.edit('ARCHITECTURE.md', 'revision 214',
r"""**Revision 213** (2026-12-24).""",
r"""**Revision 214** (2026-12-24).""")

p.edit('docs/HISTORY.md', 'history entry',
r"""and it now declares its "shell" permission (28.18).
""",
r"""and it now declares its "shell" permission (28.18).
- **Rev 214** (2026-12-24) `lsp-4-completion` (roadmap 28, L4, base `7b8119f`; NOT yet run by the maintainer):
  completion, completionItem/resolve, signatureHelp (28.19); scenarios 14-15.
""")

p.edit('docs/roadmaps/28-lsp.md', 'files to send for L4',
r"""| 08b, 09, 16, 19, 24c, 24d | `x.`""",
r"""| 04, 08, 08b, 09, 10, 16, 19, 24b, 24c, 24d, `run_lsp_tests.py`, `tests/lsp/` | `x.`""")

p.edit('docs/roadmaps/28-lsp.md', 'status board',
r"""| L4 – L8 | not started | | |
""",
r"""| L4 | written (rev 214), not yet run | | 28.19 |
| L5 – L8 | not started | | |
""")

p.edit('docs/roadmaps/28-lsp.md', 'L4 notes',
r"""## 28.11 Questions for the maintainer""",
r"""## 28.19 L4 notes: completion and signature help (rev 214)

* Each completion / signatureHelp request checks a copy of the document with the cursor line replaced (`discard`,
  `if true:`, `else:`, or `import M` for `from M import`), so half-typed code does not matter. Cost: one analysis per
  request. 24c hands the checker over through `lspWantTc` / `lspTcOut`; `completionItem/resolve` needs no analysis.
* General names come from `getCompletions` (19); `shellCompletionAllowed` is now false in the server.
* Locals are gone after a check: they come from the semantic index and are scoped by indentation (`lspVisible`).
* Member completion follows `a.b`, `f(x).`, `xs[0].` and `"text".`; a builtin call in the chain gives nothing.
* Gaps: the body of a generic proc is not checked without an instance, so its locals are missing; `result` is not
  offered as a local; a multi-line string around the cursor is not detected; templates have no signature help.

## 28.11 Questions for the maintainer""")

p.new_file("tests/lsp/14_completion.json", "member, local, named argument, signature",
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
    "result": {
     "capabilities": {
      "completionProvider": {
       "resolveProvider": true
      }
     }
    }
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
      "text": "type Point = object\n  x: int\n  y: int\nproc area(p: Point): int =\n  p.x * p.y\nproc box(width: int, height: int = 1): int =\n  width * height\nproc f(n: int) =\n  let zzcount = n\n  echo zz\nlet pt = Point(x: 1, y: 2)\necho pt.\necho box(2, hei)\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics"
   }
  },
  {
   "send": {
    "id": 10,
    "method": "textDocument/completion",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 11,
      "character": 8
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": {
     "items": [
      {
       "label": "area"
      },
      {
       "label": "x"
      },
      {
       "label": "y"
      }
     ]
    }
   }
  },
  {
   "send": {
    "id": 11,
    "method": "textDocument/completion",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 9,
      "character": 9
     }
    }
   }
  },
  {
   "expect": {
    "id": 11,
    "result": {
     "items": [
      {
       "label": "zzcount"
      }
     ]
    }
   }
  },
  {
   "send": {
    "id": 12,
    "method": "textDocument/completion",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 12,
      "character": 15
     }
    }
   }
  },
  {
   "expect": {
    "id": 12,
    "result": {
     "items": [
      {
       "label": "height ="
      }
     ]
    }
   }
  },
  {
   "send": {
    "id": 13,
    "method": "textDocument/signatureHelp",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 12,
      "character": 12
     }
    }
   }
  },
  {
   "expect": {
    "id": 13,
    "result": {
     "activeParameter": 1,
     "signatures": [
      {
       "label": "box(width: int, height: int = 1): int"
      }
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

p.new_file("tests/lsp/15_completion_modules.json", "module members, import, resolve",
r'''{
 "files": {
  "helper.nash": "proc greet*(n: string): string =\n  \"hi \" & n\n"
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
    "result": {
     "capabilities": {
      "completionProvider": {
       "resolveProvider": true
      }
     }
    }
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
      "text": "import helper\necho helper.\nimport hel\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics"
   }
  },
  {
   "send": {
    "id": 10,
    "method": "textDocument/completion",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 1,
      "character": 12
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": {
     "items": [
      {
       "label": "greet"
      }
     ]
    }
   }
  },
  {
   "send": {
    "id": 11,
    "method": "textDocument/completion",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 2,
      "character": 10
     }
    }
   }
  },
  {
   "expect": {
    "id": 11,
    "result": {
     "items": [
      {
       "label": "helper"
      }
     ]
    }
   }
  },
  {
   "send": {
    "id": 12,
    "method": "completionItem/resolve",
    "params": {
     "label": "len",
     "data": {
      "builtin": "len"
     }
    }
   }
  },
  {
   "expect": {
    "id": 12,
    "result": {
     "label": "len",
     "documentation": {
      "kind": "markdown"
     }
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

p.run()
