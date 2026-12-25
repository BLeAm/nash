# ==============================================================================
# 24d. Language server: hover, definition, outline, links (roadmap 28, L3)
# ==============================================================================
# CONTRACT(24d->08): everything here reads the SemIndex filled while the document was checked; nothing is re-checked.

# The byte offset in `line` of position `units` in the negotiated encoding (the inverse of lspUnits).
proc lspByteCol(line: string, units: int, utf8: bool): int =
  if utf8: return max(0, min(units, line.len))
  var n = 0
  while result < line.len and n < units:
    n += (if ord(line[result]) >= 0xF0: 2 else: 1)
    inc result
    while result < line.len and lspIsCont(line[result]): inc result

proc lspPathToUri(path: string): string =
  result = "file://"
  let p = path.replace('\\', '/')
  if not p.startsWith("/"): result.add('/')
  for c in p:
    if c in {'a'..'z', 'A'..'Z', '0'..'9', '/', '-', '_', '.', '~', ':'}: result.add(c)
    else: result.add('%' & toHex(ord(c), 2))

proc lspFileLines(index: SemIndex, file: string): seq[string] =
  result = index.lines.getOrDefault(file)
  if result.len == 0: result = @[""]

proc lspSpanRange(lines: seq[string], sp: Span, utf8: bool): JsonNode =
  let l0 = max(0, min(sp.sLine.int - 1, lines.high))
  let l1 = max(l0, min(sp.eLine.int - 1, lines.high))
  %*{"start": {"line": l0, "character": lspUnits(lines[l0], sp.sCol.int - 1, utf8)},
     "end": {"line": l1, "character": lspUnits(lines[l1], sp.eCol.int - 1, utf8)}}

# The reference under the cursor. The narrowest one wins; among equals the last recorded, but a symbol beats a builtin.
proc lspRefAt(index: SemIndex, params: JsonNode, utf8: bool): (bool, SemRef) =
  let lines = lspFileLines(index, index.file)
  let line = params{"position"}{"line"}.getInt(-1)
  if line < 0 or line >= lines.len: return
  let col = lspByteCol(lines[line], params{"position"}{"character"}.getInt(0), utf8) + 1
  var best = -1
  var bestScore = high(int)
  for i, r in index.refs:
    if r.file != index.file or r.span.sLine.int != line + 1 or col < r.span.sCol.int or col > r.span.eCol.int: continue
    # a position just behind a name counts only when no name starts there
    var score = (r.span.eCol.int - r.span.sCol.int) * 2
    if col == r.span.eCol.int: score += 1_000_000
    if r.key.startsWith("b:"): score += 1
    if score <= bestScore:
      best = i
      bestScore = score
  if best >= 0: result = (true, index.refs[best])

proc lspTypeStr(t: NType): string =
  if t.isNil: "" else: $t

proc lspTypeBlock(name: string, t: NType): string =
  result = "type " & name
  if t.isNil: return
  case t.kind
  of tkEnum:
    result.add(" = enum\n  " & t.enumMembers.join(", "))
  of tkObject:
    result.add(if t.isRef: " = ref object" else: " = object")
    if not t.objParent.isNil: result.add(" of " & t.objParent.objName)
    for fd in t.objFields: result.add("\n  " & fd.name & ": " & lspTypeStr(fd.typ))
  else:
    result.add(" = " & $t)

# (code, documentation) for a reference.
proc lspDescribe(index: SemIndex, r: SemRef): (string, string) =
  let has = index.decls.hasKey(r.key)
  let d = if has: index.decls[r.key] else: SemDecl()
  if r.key.startsWith("b:"):
    for row in BuiltinDocs:
      if row.name == r.name:
        if result[0].len > 0: result[0].add("\n")
        result[0].add(row.sig)
        result[1] = row.desc
  elif r.key.startsWith("m:"):
    result[0] = "module " & r.name
    result[1] = r.key[2 .. ^1]
  elif r.key.startsWith("tm:"):
    result = ((if has: d.note else: "template " & r.name), "")
  elif r.key.startsWith("t:"):
    result[0] = lspTypeBlock(r.name, (if has and not d.typ.isNil: d.typ else: r.typ))
  elif r.key.startsWith("e:"):
    result[0] = r.key[2 .. ^1]
  elif r.key.startsWith("f:"):
    result[0] = r.key[2 .. ^1] & ": " & lspTypeStr(r.typ)
  else:
    let t = if not r.typ.isNil: r.typ else: d.typ
    if has and d.kind == "proc" and not d.typ.isNil and d.typ.kind == tkProc:
      result = (procSigStr(d.name, d.typ), d.note)
    elif has and d.kind == "proc":
      result = ("proc " & d.name, d.note)
    else:
      let kind = if has: d.kind & " " else: ""
      result[0] = kind & r.name & ": " & lspTypeStr(t)

proc lspHover(index: SemIndex, r: SemRef, utf8: bool): JsonNode =
  let (code, doc) = lspDescribe(index, r)
  if code.len == 0: return newJNull()
  var value = "```nash\n" & code & "\n```"
  if doc.len > 0: value.add("\n\n" & doc)
  %*{"contents": {"kind": "markdown", "value": value},
     "range": lspSpanRange(lspFileLines(index, index.file), r.span, utf8)}

proc lspLocation(index: SemIndex, key: string, utf8: bool): JsonNode =
  if not index.decls.hasKey(key): return newJNull()
  let d = index.decls[key]
  if d.file.len == 0: return newJNull()       # an untitled document
  semIndex = index                            # semLoad fills the line cache of this index
  try: semLoad(d.file)
  finally: semIndex = nil
  %*{"uri": lspPathToUri(d.file), "range": lspSpanRange(lspFileLines(index, d.file), d.span, utf8)}

# The object or enum a value of type `t` is about: `seq[Point]` -> Point.
proc lspNamedType(t: NType): string =
  if t.isNil: return ""
  case t.kind
  of tkObject: t.objName.split('[')[0]
  of tkEnum: t.enumName
  of tkSeq: lspNamedType(t.seqElem)
  of tkTable: lspNamedType(if t.tabIsSet: t.tabKey else: t.tabVal)
  of tkProc: lspNamedType(t.procRet)
  else: ""

# ---- outline: built from the parsed statements, BEFORE the checker rewrites them ----
proc lspSymbol(lines: seq[string], name: string, kind: int, whole, nameSpan: Span, utf8: bool): JsonNode =
  let sel = if nameSpan.sLine > 0: nameSpan else: whole
  var full = whole
  if full.sLine <= 0: full = sel
  %*{"name": name, "kind": kind, "range": lspSpanRange(lines, full, utf8),
     "selectionRange": lspSpanRange(lines, sel, utf8), "children": newJArray()}

proc lspSymbols(lines: seq[string], file: string, stmts: seq[Stmt], utf8: bool, into: JsonNode) =
  # LSP SymbolKind: 5 class, 8 field, 10 enum, 12 function, 13 variable, 14 constant, 22 enum member, 23 struct
  # semFind reads lines through `semIndex`, which is nil when a file is only parsed (not checked)
  let ownIndex = semIndex.isNil
  if ownIndex: semIndex = SemIndex()
  defer:
    if ownIndex: semIndex = nil
  for s in stmts:
    case s.kind
    of skGroup: lspSymbols(lines, file, s.grpStmts, utf8, into)
    of skVar:
      for n in s.varNames:
        var sp = s.nameSpan
        if s.varNames.len > 1 or sp.sLine == 0: sp = semFind(file, s.span, n)
        if sp.sLine > 0:
          into.add(lspSymbol(lines, n, (if s.varIsLet: 14 else: 13), s.span, sp, utf8))
    of skProc:
      if s.span.sLine > 0:
        let sym = lspSymbol(lines, s.procName, 12, s.span, s.nameSpan, utf8)
        lspSymbols(lines, file, s.procBody, utf8, sym["children"])
        into.add(sym)
    of skTypeDecl:
      if s.span.sLine > 0:
        let name = s.tdName.split('[')[0]
        let body = s.tdBody
        let kind = if body.kind == tnEnum: 10 elif body.kind == tnObject: 23 else: 5
        let sym = lspSymbol(lines, name, kind, s.span, s.nameSpan, utf8)
        var members: seq[string]
        var memberKind = 8
        if body.kind == tnEnum:
          members = body.tnEnumMembers
          memberKind = 22
        elif body.kind == tnObject:
          for f in body.tnCommonFields: members.add(f.name)
          if body.tnDiscName.len > 0: members.add(body.tnDiscName)
          for br in body.tnBranches:
            for f in br.fields: members.add(f.name)
        var rest = s.span
        if s.nameSpan.sLine > 0:
          rest.sLine = s.nameSpan.eLine
          rest.sCol = s.nameSpan.eCol
        for m in members:
          let sp = semFind(file, rest, m)
          if sp.sLine > 0:
            sym["children"].add(lspSymbol(lines, m, memberKind, sp, sp, utf8))
            rest.sLine = sp.eLine
            rest.sCol = sp.eCol
        into.add(sym)
    else: discard

proc lspExtras(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode)

proc lspFeature(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode) =
  case meth
  of "textDocument/documentSymbol":
    result = (true, if index.isNil: newJArray() else: index.symbols)
  of "textDocument/documentLink":
    result = (true, newJArray())
    if index.isNil: return
    for link in index.links:
      result[1].add(%*{"range": lspSpanRange(lspFileLines(index, index.file), link.span, utf8),
                       "target": lspPathToUri(link.path)})
  of "textDocument/hover", "textDocument/definition", "textDocument/declaration", "textDocument/typeDefinition":
    result = (true, newJNull())
    if index.isNil: return
    let (ok, r) = lspRefAt(index, params, utf8)
    if not ok: return
    if meth == "textDocument/hover":
      result[1] = lspHover(index, r, utf8)
    elif meth == "textDocument/typeDefinition":
      var t = r.typ
      if t.isNil and index.decls.hasKey(r.key): t = index.decls[r.key].typ
      result[1] = lspLocation(index, "t:" & lspNamedType(t), utf8)
    else:
      result[1] = lspLocation(index, r.key, utf8)
  else:
    result = lspExtras(index, meth, params, utf8)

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

# True when byte `col` of `line` is inside a triple-quoted string. lspMask sees one line only.
proc lspInLongString(lines: seq[string], line, col: int): bool =
  for l in 0 .. line:
    let s = lines[l]
    let stop = if l == line: col else: s.len
    var i = 0
    var quoted = false
    var raw = false
    while i < stop:
      if result:
        if s.continuesWith("\"\"\"", i) and not s.continuesWith("\"", i + 3):
          result = false
          i += 3
        else: inc i
      elif quoted:
        if s[i] == '\\' and not raw: i += 2
        else:
          if s[i] == '"': quoted = false
          inc i
      elif s[i] == '#': break
      elif s.continuesWith("\"\"\"", i):
        result = true
        i += 3
      elif s[i] == '"':
        quoted = true
        raw = i > 0 and s[i - 1] in LspWordChars      # r"..", fmt"..": no escapes
        inc i
      elif s[i] == '\'' and (i == 0 or s[i - 1] notin LspWordChars):
        inc i                                          # a character literal, not the suffix of 1'u8
        while i < s.len and s[i] != '\'': i += (if s[i] == '\\': 2 else: 1)
        inc i
      else: inc i

# `result` has no declaration in the source, so it is taken from the header of the enclosing proc.
proc lspAddResult(index: SemIndex, lines: seq[string], cur, curIndent: int,
                  locals: var Table[string, SemDecl]) =
  if "result" in locals: return
  var need = curIndent
  for l in countdown(cur - 1, 0):
    let s = lines[l].strip()
    if s.len == 0 or s[0] in {'#', ')'}: continue
    let ind = lspIndent(lines[l])
    if ind >= need: continue
    need = ind
    if s.lspStartsAny(["proc ", "func "]):
      for key, d in index.decls:
        if d.kind == "proc" and d.file == index.file and d.span.sLine.int - 1 == l:
          if not d.typ.isNil and d.typ.kind == tkProc and not d.typ.procRet.isNil and
             d.typ.procRet.kind != tkVoid:
            locals["result"] = SemDecl(name: "result", kind: "var", typ: d.typ.procRet,
                                       file: d.file, span: d.span)
          return
      return
    # an anonymous proc or another routine: the outer `result` is not the one meant here
    if s.startsWith("iterator ") or s.startsWith("template ") or s.startsWith("converter ") or
       ((" proc(" in s or " proc (" in s) and s.endsWith("=")): return
    if ind == 0: return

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
  if meth == "textDocument/completion" and lspInLongString(lines, line, col):
    return %*{"isIncomplete": false, "items": []}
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
  var locals = lspLocals(index, lines, line, curIndent)
  lspAddResult(index, lines, line, curIndent, locals)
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

# ---- semantic tokens, folding, selection, inlay hints (roadmap 28, L6) ----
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
type
  LspSymId = object
    kind: string       # "decl" | "key"
    file: string
    span: Span
    key: string

proc lspSymId(index: SemIndex, key: string): LspSymId =
  if key.startsWith("b:") or key.startsWith("m:") or key.startsWith("tf:"):
    return LspSymId(kind: "key", key: key)
  if index.decls.hasKey(key):
    let d = index.decls[key]
    return LspSymId(kind: "decl", file: d.file, span: d.span, key: key)
  LspSymId(kind: "key", key: key)

proc lspSameSym(a, b: LspSymId): bool =
  if a.kind != b.kind: return false
  if a.kind == "decl": a.file == b.file and a.span == b.span
  else: a.key == b.key

proc lspWalkNashFiles(dir: string, res: var seq[string]) =
  for (kind, path) in globList(dir):
    let name = extractFilename(path)
    if name.len == 0 or name[0] == '.': continue
    case kind
    of pcFile, pcLinkToFile:
      if name.endsWith(".nash"):
        let np = normalizedPath(absolutePath(path))
        if np notin res: res.add(np)
    of pcDir:
      lspWalkNashFiles(path, res)
    of pcLinkToDir:
      discard

proc lspWorkspaceIndexes(roots: seq[string], docs: Table[string, LspDoc], utf8: bool): seq[SemIndex] =
  var covered = initTable[string, bool]()
  var openByPath = initTable[string, SemIndex]()
  for uri, doc in docs:
    if not doc.index.isNil:
      let key = if doc.path.len > 0: normalizedPath(absolutePath(doc.path)) else: uri
      openByPath[key] = doc.index
  for key, idx in openByPath:
    result.add(idx)
    for f in idx.lines.keys:
      if f.len > 0: covered[f] = true
  var diskFiles: seq[string]
  for r in roots:
    if dirExists(r): lspWalkNashFiles(r, diskFiles)
  diskFiles.sort()
  for f in diskFiles:
    if f in covered: continue
    var text = ""
    try: text = readSource(f)
    except CatchableError: continue
    let idx = SemIndex()
    discard lspDiagnostics(f, text, utf8, idx)
    result.add(idx)
    for lf in idx.lines.keys:
      if lf.len > 0: covered[lf] = true

proc lspDocIndex(docs: Table[string, LspDoc], uri: string, utf8: bool): (string, SemIndex) =
  if docs.hasKey(uri) and not docs[uri].index.isNil:
    return (docs[uri].path, docs[uri].index)
  let path = lspUriToPath(uri)
  if path.len == 0 or not fileExists(path): return ("", nil)
  let np = normalizedPath(absolutePath(path))
  var text = ""
  try: text = readSource(np)
  except CatchableError: return ("", nil)
  let idx = SemIndex()
  discard lspDiagnostics(np, text, utf8, idx)
  (np, idx)

proc lspUriOf(file, fallbackUri: string): string =
  if file.len > 0: lspPathToUri(file) else: fallbackUri

proc lspValidIdent(name: string): bool =
  if name.len == 0 or name in nashKeywordList: return false
  if name[0] notin {'a'..'z', 'A'..'Z', '_'}: return false
  for c in name:
    if c notin LspWordChars: return false
  true

proc lspCanRename(index: SemIndex, r: SemRef): (bool, string) =
  if r.key.startsWith("b:"): return (false, "Cannot rename a built-in symbol")
  if r.key.startsWith("m:"): return (false, "Cannot rename a module")
  if r.key.startsWith("tf:"): return (false, "Cannot rename a tuple field")
  if not index.decls.hasKey(r.key): return (false, "Symbol declaration not found")
  let d = index.decls[r.key]
  if d.span.sLine <= 0: return (false, "Cannot rename a built-in symbol")
  (true, "")

proc lspCollectRefs(indexes: seq[SemIndex], target: LspSymId, includeDecl: bool): seq[tuple[idx: SemIndex, r: SemRef]] =
  var seen = initTable[string, bool]()
  for idx in indexes:
    for r in idx.refs:
      let sid = lspSymId(idx, r.key)
      if not lspSameSym(sid, target): continue
      if not includeDecl and target.kind == "decl" and r.file == target.file and r.span == target.span:
        continue
      let tag = r.file & ":" & $r.span.sLine & ":" & $r.span.sCol & ":" & $r.span.eCol
      if tag in seen: continue
      seen[tag] = true
      result.add((idx: idx, r: r))
  result.sort(proc (a, b: tuple[idx: SemIndex, r: SemRef]): int =
    result = cmp(a.r.file, b.r.file)
    if result == 0: result = cmp(a.r.span.sLine, b.r.span.sLine)
    if result == 0: result = cmp(a.r.span.sCol, b.r.span.sCol))

proc lspSubseqMatch(name, query: string): bool =
  if query.len == 0: return true
  let nl = name.toLowerAscii()
  let ql = query.toLowerAscii()
  var qi = 0
  for c in nl:
    if c == ql[qi]:
      inc qi
      if qi == ql.len: return true
  false

proc lspCollectWorkspaceSymbols(uri: string, syms: JsonNode, container, query: string, outArr: JsonNode) =
  if syms.isNil or syms.kind != JArray: return
  for s in syms:
    let name = s{"name"}.getStr("")
    let kind = s{"kind"}.getInt(0)
    if lspSubseqMatch(name, query):
      var entry = %*{
        "name": name,
        "kind": kind,
        "location": {"uri": uri, "range": s["selectionRange"]}}
      if container.len > 0: entry["containerName"] = %container
      outArr.add(entry)
    if s.hasKey("children") and s["children"].len > 0:
      lspCollectWorkspaceSymbols(uri, s["children"], name, query, outArr)

proc lspFindProcFullSpan(syms: JsonNode, selRange: JsonNode): (bool, JsonNode) =
  if syms.isNil or syms.kind != JArray: return (false, nil)
  for s in syms:
    if s{"kind"}.getInt(0) == 12 and s{"selectionRange"} == selRange:
      return (true, s{"range"})
    if s.hasKey("children") and s["children"].len > 0:
      let (ok, r) = lspFindProcFullSpan(s["children"], selRange)
      if ok: return (true, r)
  (false, nil)

proc lspCallHierarchyItem(idx: SemIndex, d: SemDecl, fallbackUri: string, utf8: bool): JsonNode =
  let lines = lspFileLines(idx, d.file)
  let selRange = lspSpanRange(lines, d.span, utf8)
  var fullRange = selRange
  if d.file == idx.file and not idx.symbols.isNil:
    let (ok, fr) = lspFindProcFullSpan(idx.symbols, selRange)
    if ok and not fr.isNil: fullRange = fr
  let uri = lspUriOf(d.file, fallbackUri)
  %*{"name": d.name,
     "kind": 12,
     "uri": uri,
     "range": fullRange,
     "selectionRange": selRange,
     "data": {"file": d.file, "sLine": d.span.sLine.int, "sCol": d.span.sCol.int,
              "eLine": d.span.eLine.int, "eCol": d.span.eCol.int}}

proc lspItemSymId(item: JsonNode, docs: Table[string, LspDoc], utf8: bool): LspSymId =
  let data = item{"data"}
  if not data.isNil and data.kind == JObject and data.hasKey("sLine"):
    return LspSymId(kind: "decl",
                    file: data{"file"}.getStr(""),
                    span: Span(sLine: int32(data{"sLine"}.getInt(0)),
                               sCol: int32(data{"sCol"}.getInt(0)),
                               eLine: int32(data{"eLine"}.getInt(0)),
                               eCol: int32(data{"eCol"}.getInt(0))))
  let uri = item{"uri"}.getStr("")
  let (_, idx) = lspDocIndex(docs, uri, utf8)
  if not idx.isNil:
    let fakeParams = %*{"position": item{"selectionRange"}{"start"}}
    let (ok, r) = lspRefAt(idx, fakeParams, utf8)
    if ok: return lspSymId(idx, r.key)
  LspSymId()

proc lspEnsureSymbols(idx: SemIndex, file: string, utf8: bool): JsonNode =
  if file == idx.file and not idx.symbols.isNil: return idx.symbols
  var text = ""
  try: text = readSource(file)
  except CatchableError: return newJArray()
  var lines = text.split('\n')
  for l in lines.mitems: l.removeSuffix('\r')
  var parseErrs: seq[ParseDiag]
  var dropped: seq[string]
  lspResetParserState()
  let stmts = parseProgramRecover(text, file, parseErrs, dropped, lspMaxDiagnostics)
  result = newJArray()
  lspSymbols(lines, file, stmts, utf8, result)

# ---- code actions: add a missing import (roadmap 28, L6) ----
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
  case meth
  of "textDocument/documentHighlight":
    let uri = params{"textDocument"}{"uri"}.getStr("")
    let (_, idx) = lspDocIndex(docs, uri, utf8)
    let arr = newJArray()
    if idx.isNil: return (true, 0, "", arr)
    let (ok, r) = lspRefAt(idx, params, utf8)
    if not ok: return (true, 0, "", arr)
    let target = lspSymId(idx, r.key)
    let lines = lspFileLines(idx, idx.file)
    for hr in idx.refs:
      if hr.file != idx.file: continue
      if lspSameSym(lspSymId(idx, hr.key), target):
        # DocumentHighlightKind: 2 = Read, 3 = Write
        arr.add(%*{"range": lspSpanRange(lines, hr.span, utf8), "kind": (if hr.isWrite: 3 else: 2)})
    return (true, 0, "", arr)

  of "textDocument/references":
    let uri = params{"textDocument"}{"uri"}.getStr("")
    let (_, idx) = lspDocIndex(docs, uri, utf8)
    let arr = newJArray()
    if idx.isNil: return (true, 0, "", arr)
    let (ok, r) = lspRefAt(idx, params, utf8)
    if not ok: return (true, 0, "", arr)
    let target = lspSymId(idx, r.key)
    let includeDecl = params{"context"}{"includeDeclaration"}.getBool(true)
    var indexes: seq[SemIndex]
    if r.key.startsWith("l:"): indexes = @[idx]
    else: indexes = lspWorkspaceIndexes(roots, docs, utf8)
    for hit in lspCollectRefs(indexes, target, includeDecl):
      let lines = lspFileLines(hit.idx, hit.r.file)
      arr.add(%*{"uri": lspUriOf(hit.r.file, uri),
                 "range": lspSpanRange(lines, hit.r.span, utf8)})
    return (true, 0, "", arr)

  of "textDocument/prepareRename":
    let uri = params{"textDocument"}{"uri"}.getStr("")
    let (_, idx) = lspDocIndex(docs, uri, utf8)
    if idx.isNil: return (true, 0, "", newJNull())
    let (ok, r) = lspRefAt(idx, params, utf8)
    if not ok: return (true, 0, "", newJNull())
    let (canRen, _) = lspCanRename(idx, r)
    if not canRen: return (true, 0, "", newJNull())
    let lines = lspFileLines(idx, idx.file)
    return (true, 0, "", %*{"range": lspSpanRange(lines, r.span, utf8), "placeholder": r.name})

  of "textDocument/rename":
    let newName = params{"newName"}.getStr("")
    if not lspValidIdent(newName):
      return (true, -32602, "Invalid identifier '" & newName & "'", newJNull())
    let uri = params{"textDocument"}{"uri"}.getStr("")
    let (_, idx) = lspDocIndex(docs, uri, utf8)
    if idx.isNil: return (true, 0, "", newJNull())
    let (ok, r) = lspRefAt(idx, params, utf8)
    if not ok: return (true, -32602, "No symbol at position", newJNull())
    let (canRen, why) = lspCanRename(idx, r)
    if not canRen: return (true, -32602, why, newJNull())
    let target = lspSymId(idx, r.key)
    var indexes: seq[SemIndex]
    if r.key.startsWith("l:"): indexes = @[idx]
    else: indexes = lspWorkspaceIndexes(roots, docs, utf8)
    var changes = newJObject()
    for hit in lspCollectRefs(indexes, target, true):
      let fUri = lspUriOf(hit.r.file, uri)
      let lines = lspFileLines(hit.idx, hit.r.file)
      if not changes.hasKey(fUri): changes[fUri] = newJArray()
      changes[fUri].add(%*{"range": lspSpanRange(lines, hit.r.span, utf8), "newText": newName})
    return (true, 0, "", %*{"changes": changes})

  of "textDocument/codeAction":
    return (true, 0, "", lspCodeActions(roots, docs, params, utf8))

  of "workspace/symbol":
    let query = params{"query"}.getStr("")
    let arr = newJArray()
    var seenFiles = initTable[string, bool]()
    for uri, doc in docs:
      let key = if doc.path.len > 0: normalizedPath(absolutePath(doc.path)) else: uri
      if key in seenFiles: continue
      seenFiles[key] = true
      if not doc.index.isNil and not doc.index.symbols.isNil:
        lspCollectWorkspaceSymbols(uri, doc.index.symbols, "", query, arr)
    var diskFiles: seq[string]
    for r in roots:
      if dirExists(r): lspWalkNashFiles(r, diskFiles)
    diskFiles.sort()
    for f in diskFiles:
      if f in seenFiles: continue
      seenFiles[f] = true
      var text = ""
      try: text = readSource(f)
      except CatchableError: continue
      var lines = text.split('\n')
      for l in lines.mitems: l.removeSuffix('\r')
      var parseErrs: seq[ParseDiag]
      var dropped: seq[string]
      lspResetParserState()
      let stmts = parseProgramRecover(text, f, parseErrs, dropped, lspMaxDiagnostics)
      let syms = newJArray()
      lspSymbols(lines, f, stmts, utf8, syms)
      lspCollectWorkspaceSymbols(lspPathToUri(f), syms, "", query, arr)
    return (true, 0, "", arr)

  of "textDocument/prepareCallHierarchy":
    let uri = params{"textDocument"}{"uri"}.getStr("")
    let (_, idx) = lspDocIndex(docs, uri, utf8)
    let arr = newJArray()
    if idx.isNil: return (true, 0, "", arr)
    let (ok, r) = lspRefAt(idx, params, utf8)
    if not ok or not idx.decls.hasKey(r.key): return (true, 0, "", arr)
    let d = idx.decls[r.key]
    if d.kind notin ["proc", "template"] or d.span.sLine <= 0: return (true, 0, "", arr)
    if d.file != idx.file:
      let syms = lspEnsureSymbols(idx, d.file, utf8)
      let lines = lspFileLines(idx, d.file)
      let selRange = lspSpanRange(lines, d.span, utf8)
      let (fok, fr) = lspFindProcFullSpan(syms, selRange)
      var item = lspCallHierarchyItem(idx, d, uri, utf8)
      if fok and not fr.isNil: item["range"] = fr
      arr.add(item)
    else:
      arr.add(lspCallHierarchyItem(idx, d, uri, utf8))
    return (true, 0, "", arr)

  of "callHierarchy/incomingCalls":
    let item = params{"item"}
    let arr = newJArray()
    if item.isNil: return (true, 0, "", arr)
    let target = lspItemSymId(item, docs, utf8)
    if target.kind != "decl": return (true, 0, "", arr)
    let indexes = lspWorkspaceIndexes(roots, docs, utf8)
    type CallerGroup = object
      idx: SemIndex
      decl: SemDecl
      spans: seq[Span]
    var groups: seq[CallerGroup]
    var groupPos = initTable[string, int]()
    var seenSite = initTable[string, bool]()
    for idx in indexes:
      for r in idx.refs:
        if r.inProc.len == 0 or not idx.decls.hasKey(r.inProc): continue
        if not lspSameSym(lspSymId(idx, r.key), target): continue
        let caller = idx.decls[r.inProc]
        if caller.file == r.file and caller.span == r.span: continue    # declaration itself
        let siteKey = r.file & ":" & $r.span.sLine & ":" & $r.span.sCol & ":" & $r.span.eCol
        if siteKey in seenSite: continue
        seenSite[siteKey] = true
        let cKey = caller.file & ":" & $caller.span.sLine & ":" & $caller.span.sCol
        if cKey notin groupPos:
          groupPos[cKey] = groups.len
          groups.add(CallerGroup(idx: idx, decl: caller, spans: @[r.span]))
        else:
          groups[groupPos[cKey]].spans.add(r.span)
    for g in groups:
      let lines = lspFileLines(g.idx, g.decl.file)
      var fromRanges = newJArray()
      for sp in g.spans: fromRanges.add(lspSpanRange(lines, sp, utf8))
      var cItem = lspCallHierarchyItem(g.idx, g.decl, item{"uri"}.getStr(""), utf8)
      if g.decl.file != g.idx.file:
        let syms = lspEnsureSymbols(g.idx, g.decl.file, utf8)
        let (fok, fr) = lspFindProcFullSpan(syms, cItem["selectionRange"])
        if fok and not fr.isNil: cItem["range"] = fr
      arr.add(%*{"from": cItem, "fromRanges": fromRanges})
    return (true, 0, "", arr)

  of "callHierarchy/outgoingCalls":
    let item = params{"item"}
    let arr = newJArray()
    if item.isNil: return (true, 0, "", arr)
    let callerTarget = lspItemSymId(item, docs, utf8)
    if callerTarget.kind != "decl": return (true, 0, "", arr)
    let indexes = lspWorkspaceIndexes(roots, docs, utf8)
    type CalleeGroup = object
      idx: SemIndex
      callerFile: string
      decl: SemDecl
      spans: seq[Span]
    var groups: seq[CalleeGroup]
    var groupPos = initTable[string, int]()
    var seenSite = initTable[string, bool]()
    for idx in indexes:
      for r in idx.refs:
        if r.inProc.len == 0 or not idx.decls.hasKey(r.inProc): continue
        if not lspSameSym(lspSymId(idx, r.inProc), callerTarget): continue
        if not idx.decls.hasKey(r.key): continue
        let callee = idx.decls[r.key]
        if callee.kind notin ["proc", "template"] or callee.span.sLine <= 0: continue
        if callee.file == r.file and callee.span == r.span: continue
        let siteKey = r.file & ":" & $r.span.sLine & ":" & $r.span.sCol & ":" & $r.span.eCol
        if siteKey in seenSite: continue
        seenSite[siteKey] = true
        let cKey = callee.file & ":" & $callee.span.sLine & ":" & $callee.span.sCol
        if cKey notin groupPos:
          groupPos[cKey] = groups.len
          groups.add(CalleeGroup(idx: idx, callerFile: r.file, decl: callee, spans: @[r.span]))
        else:
          groups[groupPos[cKey]].spans.add(r.span)
    for g in groups:
      let callerLines = lspFileLines(g.idx, g.callerFile)
      var fromRanges = newJArray()
      for sp in g.spans: fromRanges.add(lspSpanRange(callerLines, sp, utf8))
      var toItem = lspCallHierarchyItem(g.idx, g.decl, item{"uri"}.getStr(""), utf8)
      if g.decl.file != g.idx.file:
        let syms = lspEnsureSymbols(g.idx, g.decl.file, utf8)
        let (fok, fr) = lspFindProcFullSpan(syms, toItem["selectionRange"])
        if fok and not fr.isNil: toItem["range"] = fr
      arr.add(%*{"to": toItem, "fromRanges": fromRanges})
    return (true, 0, "", arr)

  else:
    return (false, 0, "", newJNull())

# ---- formatting, rangeFormatting, onTypeFormatting (roadmap 28, L7b) ----
# NOTE(design): edits replace or delete whole lines and keep their line ends. The formatter never splits or joins
# lines, so a line with text pairs with a line with text; only blank lines can disappear.
# `tabSize` and `insertSpaces` of the request are ignored: indentation is 2 spaces.
proc lspFmtLines(s: string): seq[string] =
  result = s.split('\n')
  if result[^1].len == 0: discard result.pop()      # what follows the last line end is not a line
  for l in result.mitems: l.removeSuffix('\r')

# For each line of `a`, its line in `b`, or -1 when the formatter drops it.
proc lspFmtPair(a, b: seq[string], lineMap: var seq[int]): bool =
  lineMap = newSeq[int](a.len)
  var i, j = 0
  while i < a.len:
    if a[i].strip().len > 0:
      if j >= b.len or b[j].strip().len == 0: return false
      lineMap[i] = j
      inc i
      inc j
    else:
      var m, n = 0
      while i + m < a.len and a[i + m].strip().len == 0: inc m
      while j + n < b.len and b[j + n].strip().len == 0: inc n
      if n > m: return false
      for k in 0 ..< m: lineMap[i + k] = (if k < n: j + k else: -1)
      i += m
      j += n
  j == b.len

# Does `outp` lex like `src` (the formatter's own safety check)? Formatting only some lines of a block can change it.
proc lspFmtSame(src, outp, file: string): bool =
  try:
    let x = tokenize(src, file)
    let y = tokenize(outp, file)
    var xa, ya: seq[NfmAtom]
    if nfmAtoms(src, x, xa).len > 0 or nfmAtoms(outp, y, ya).len > 0: return false
    nfmDifference(x, y, xa, ya, src, outp).len == 0
  except NashCompileError:
    false

# `text` with other contents for its lines; the line ends stay.
proc lspFmtJoin(text: string, lines: seq[string]): string =
  let raw = text.split('\n')
  for i, l in raw:
    if i > 0: result.add('\n')
    if i >= lines.len: result.add(l)
    else:
      result.add(lines[i])
      if l.endsWith("\r"): result.add('\r')

# The lines `first .. last` of `a` formatted, the others as they are. The new indentation is used when the result still
# lexes like `text`; else the lines keep their indentation and only the rest is formatted; else nothing changes.
proc lspFmtPartial(text, file: string, a, b: seq[string], lineMap: seq[int], first, last: int): seq[string] =
  for keepIndent in [false, true]:
    result = a
    for i in first .. last:
      if lineMap[i] < 0 or a[i] == b[lineMap[i]]: continue
      if keepIndent and a[i].strip().len > 0:
        result[i] = a[i][0 ..< lspIndent(a[i])] & b[lineMap[i]].strip(trailing = false)
      else:
        result[i] = b[lineMap[i]]
    if result == a or lspFmtSame(text, lspFmtJoin(text, result), file): return
  result = a

proc lspFmtEdit(a: seq[string], first, last: int, newText: string, utf8: bool): JsonNode =
  %*{"range": {"start": {"line": first, "character": 0},
               "end": {"line": last, "character": lspUnits(a[last], a[last].len, utf8)}},
     "newText": newText}

# The indentation for the empty line `cur` that Enter has just opened, -1 to leave it alone. `lines` is the document
# after the edit of the finished line; `have` is what the editor put on the new line.
proc lspFmtNewIndent(atoms: seq[NfmAtom], lines: seq[string], cur, have: int): int =
  var
    depth = 0
    start = 0                 # first line of the last logical line before `cur`
    lastLine = 0
    final = -1                # last token atom before `cur`
  for i, at in atoms:
    if at.line > cur:
      if at.isComment: continue
      break
    if at.endLine > cur: return -1                  # inside a string that goes on
    if at.isComment: continue
    if at.line > lastLine and depth == 0: start = at.line - 1
    lastLine = at.endLine
    depth += at.depth
    if at.isTok: final = i
  if final < 0: return -1
  let base = lspIndent(lines[start])
  if depth > 0:
    let at = atoms[final]
    return (if at.last in nfmOpeners and at.endLine == cur: lspIndent(lines[cur - 1]) + 2 else: -1)
  # a comment line between the code and the cursor keeps the indentation the editor chose
  if lines[cur - 1].strip().startsWith("#"): return -1
  let tail = atoms[final].lex
  if atoms[final].last in {tokColon, tokArrow} or (atoms[final].last == tokAssign and tail == "=") or
     lines[atoms[final].endLine - 1].strip() in ["var", "let", "const", "type"] or
     tail in ["enum", "object", "do"]:
    return base + 2
  if have >= base: return base
  # the editor went back one or more blocks: take the nearest earlier line at or left of that column
  var k = start - 1
  while k >= 0:
    let s = lines[k].strip()
    if s.len > 0 and s[0] != '#' and lspIndent(lines[k]) <= have: return lspIndent(lines[k])
    dec k
  0

proc lspFormatting(path, text, meth: string, params: JsonNode, utf8: bool): JsonNode =
  result = newJArray()
  let r = nfmFormat(text, path)
  if not r.ok: return
  let a = lspFmtLines(text)
  let b = lspFmtLines(r.text)
  var lineMap: seq[int]
  if a.len == 0 or not lspFmtPair(a, b, lineMap): return

  case meth
  of "textDocument/formatting":
    let noEol = not text.endsWith("\n")
    let eol = (if "\r\n" in r.text: "\r\n" else: "\n")
    var i = 0
    while i < a.len:
      if lineMap[i] < 0:
        var j = i
        while j + 1 < a.len and lineMap[j + 1] < 0: inc j
        if j + 1 < a.len or not noEol:
          result.add(%*{"range": {"start": {"line": i, "character": 0}, "end": {"line": j + 1, "character": 0}},
                        "newText": ""})
        else:
          result.add(lspFmtEdit(a, i, j, "", utf8))     # the line end before these lines becomes the last one
        i = j + 1
      else:
        let addEol = noEol and i == a.high
        if a[i] != b[lineMap[i]] or addEol:
          result.add(lspFmtEdit(a, i, i, b[lineMap[i]] & (if addEol: eol else: ""), utf8))
        inc i

  of "textDocument/rangeFormatting":
    let first = max(0, params{"range"}{"start"}{"line"}.getInt(0))
    var last = params{"range"}{"end"}{"line"}.getInt(a.high)
    # a selection that ends at column 0 does not include that line
    if last > first and params{"range"}{"end"}{"character"}.getInt(0) == 0: dec last
    last = min(last, a.high)
    if first > last: return
    let done = lspFmtPartial(text, path, a, b, lineMap, first, last)
    var i = first
    while i <= last:
      if lineMap[i] < 0:
        var j = i
        while j < last and lineMap[j + 1] < 0: inc j
        if j + 1 < a.len:
          result.add(%*{"range": {"start": {"line": i, "character": 0}, "end": {"line": j + 1, "character": 0}},
                        "newText": ""})
        else:
          result.add(lspFmtEdit(a, i, j, "", utf8))
        i = j + 1
      else:
        if done[i] != a[i]: result.add(lspFmtEdit(a, i, i, done[i], utf8))
        inc i

  of "textDocument/onTypeFormatting":
    let cur = params{"position"}{"line"}.getInt(0)    # the line Enter has just opened
    if cur < 1 or cur > a.len: return
    # the new line may not exist in `a`: an empty last line has no line end after it
    let typed = (if cur < a.len: a[cur] else: "")
    let split = typed.strip().len > 0                 # Enter in the middle of a line: both halves are formatted
    var done = lspFmtPartial(text, path, a, b, lineMap, cur - 1, (if split: cur else: cur - 1))
    for i in cur - 1 .. (if split: cur else: cur - 1):
      # blank lines are never removed while typing
      if a[i].strip().len > 0 and done[i] != a[i]: result.add(lspFmtEdit(a, i, i, done[i], utf8))
    if split: return
    var atoms: seq[NfmAtom]
    if nfmAtoms(text, tokenize(text, path), atoms).len > 0: return
    let want = lspFmtNewIndent(atoms, done, cur, typed.len)
    if want >= 0 and typed != spaces(want):
      result.add(%*{"range": {"start": {"line": cur, "character": 0},
                              "end": {"line": cur, "character": lspUnits(typed, typed.len, utf8)}},
                    "newText": spaces(want)})
  else: discard
