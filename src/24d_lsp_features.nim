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
    if r.span.sLine.int != line + 1 or col < r.span.sCol.int or col > r.span.eCol.int: continue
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
    result = (false, newJNull())
