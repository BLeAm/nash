#!/usr/bin/env python3
"""
lsp-3-navigate (roadmap 28, L3): semantic index, hover, definition, declaration, typeDefinition,
documentSymbol, documentLink.
Run from the repository root:  python3 tools/patch_lsp-3-navigate.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("lsp-3-navigate", title="language server: hover, definition, outline (roadmap 28 L3)")

# base commit seen by the author: 8288701 (branch dev-lsp)
C = "src/08_typechecker_core.nim"
E = "src/10_typechecker_expr.nim"
S = "src/11_typechecker_stmt.nim"
R = "src/24b_lsp_rpc.nim"
A = "src/24c_lsp_analysis.nim"

SEM = r"""# ---- semantic index for the language server (roadmap 28, L3) ----
# NOTE(design): a global like `sourceOverlay` (11), not a TypeChecker field: it is nil outside the language server, so
# TcSnapshot has nothing to mirror. Every span is compared with the source text before it is stored, so a node without
# a real position (template expansion, a synthesized callee) records nothing instead of a wrong place.
var semIndex: SemIndex

proc readSource(path: string): string   # 11

# The file whose text the spans of the current statement refer to.
proc semFile(tc: TypeChecker): string =
  if semIndex.incFile.len > 0: semIndex.incFile else: tc.curFile

proc semInDoc(tc: TypeChecker): bool = semFile(tc) == semIndex.file

proc semLoad(file: string) =
  if file in semIndex.lines: return
  var ls: seq[string]
  if file.len > 0:
    try: ls = readSource(file).split('\n')
    except CatchableError: discard
    for l in ls.mitems: l.removeSuffix('\r')
  semIndex.lines[file] = ls

proc semSpan(line, col0, len: int): Span =
  Span(sLine: int32(line), sCol: int32(col0 + 1), eLine: int32(line), eCol: int32(col0 + 1 + len))

proc semTextAt(file: string, sp: Span, name: string): bool =
  if sp.sLine <= 0 or name.len == 0: return false
  semLoad(file)
  let l = sp.sLine.int - 1
  let c = sp.sCol.int - 1
  if l >= semIndex.lines[file].len or c < 0 or c + name.len > semIndex.lines[file][l].len: return false
  semIndex.lines[file][l][c ..< c + name.len] == name

# The first whole word `name` from line / column of `within` to its last line, outside comments and string literals.
# `prefix`: only lines that start with it (after blanks). Unknown span when there is none.
proc semFind(file: string, within: Span, name: string, prefix = ""): Span =
  if within.sLine <= 0 or name.len == 0: return
  semLoad(file)
  const word = {'a'..'z', 'A'..'Z', '0'..'9', '_', '\128'..'\255'}
  for l in within.sLine.int - 1 ..< min(within.eLine.int, semIndex.lines[file].len):
    let text = semIndex.lines[file][l]
    if prefix.len > 0 and not text.strip().startsWith(prefix): continue
    var i = if l == within.sLine.int - 1: within.sCol.int - 1 else: 0
    var quoted = false
    while i < text.len:
      if quoted:
        if text[i] == '\\': inc i
        elif text[i] == '"': quoted = false
      elif text[i] == '"': quoted = true
      elif text[i] == '#': break
      elif text[i] in word:
        var j = i
        while j < text.len and text[j] in word: inc j
        if j - i == name.len and text[i ..< j] == name: return semSpan(l + 1, i, name.len)
        i = j
        continue
      inc i

# The span of `name` when it is the last token of `sp` (the field of `x.name`).
proc semTail(sp: Span, name: string): Span =
  if sp.sLine <= 0: return
  semSpan(sp.eLine.int, sp.eCol.int - 1 - name.len, name.len)

proc semAddRef(tc: TypeChecker, sp: Span, key, name: string, typ: NType) =
  if not semInDoc(tc) or not semTextAt(semIndex.file, sp, name): return
  semIndex.refs.add(SemRef(span: sp, key: key, name: name, typ: typ))

proc semAddDecl(tc: TypeChecker, sp: Span, key, name, kind: string, typ: NType, note = "") =
  let file = semFile(tc)
  if not semTextAt(file, sp, name): return
  semIndex.decls[key] = SemDecl(file: file, span: sp, name: name, kind: kind, typ: typ, note: note)
  semAddRef(tc, sp, key, name, typ)

proc semKey(info: SymInfo, name: string): string =
  if info.isEnumConst: "e:" & info.typ.enumName & "." & name
  elif info.isGlobal: "g:" & $info.slot
  else: "l:" & $info.ownerProcId & ":" & $info.slot

# Called by allocVarSlot: the declaration is found in the statement (or lambda) that is being checked.
proc semDeclVar(tc: TypeChecker, name: string, typ: NType, mutable: bool) =
  if semIndex.owners.len == 0 or name notin tc.scope.syms: return
  let o = semIndex.owners[^1]
  let file = semFile(tc)
  var sp: Span
  var kind = if mutable: "var" else: "let"
  for p in o.params:
    if p.name == name:
      sp = p.span
      kind = "param"
  if sp.sLine == 0:
    if name == "result": return
    if o.nameSpan.sLine > 0 and semTextAt(file, o.nameSpan, name): sp = o.nameSpan
    else: sp = semFind(file, o.span, name, o.prefix)
  semAddDecl(tc, sp, semKey(tc.scope.syms[name], name), name, kind, typ)

proc semNoteVar(tc: TypeChecker, name: string, typ: NType, mutable: bool) =
  if not semIndex.isNil: semDeclVar(tc, name, typ, mutable)

# Called by bindIdent, so only for the CHOSEN symbol. A rewritten or synthesized node has no span of its own: the
# position then comes from the innermost expression under check that wrote this name.
proc semBind(tc: TypeChecker, e: Expr, info: SymInfo) =
  var sp = e.span
  for i in countdown(semIndex.sites.high, 0):
    if semIndex.sites[i].name == e.identName:
      semIndex.sites[i].used = true
      if sp.sLine == 0: sp = semIndex.sites[i].span
      break
  semAddRef(tc, sp, semKey(info, e.identName), e.identName, info.typ)

proc semTypeRef(tc: TypeChecker, tn: TypeNode) =
  if not semInDoc(tc): return
  let sp = semFind(semIndex.file, tn.span, tn.tnName)
  semAddRef(tc, sp, "t:" & tn.tnName, tn.tnName, tc.types.getOrDefault(tn.tnName))

proc semTmplKey(t: Stmt): string =
  "tm:" & t.procName & ":" & $t.nameSpan.sLine & ":" & $t.nameSpan.sCol

# A call `e` of template `t`, before the node is replaced by the expansion.
proc semUseTemplate(tc: TypeChecker, e: Expr, t: Stmt) =
  let target = if e.kind == ekCall: e.callTarget else: e
  var sp: Span
  if target.kind == ekIdent: sp = target.span
  elif target.kind == ekDot: sp = semTail(target.span, t.procName)
  if sp.sLine == 0: sp = semFind(semFile(tc), e.span, t.procName)
  semAddRef(tc, sp, semTmplKey(t), t.procName, nil)

proc semProcDecl(tc: TypeChecker, s: Stmt, key: string) =
  semAddDecl(tc, s.nameSpan, key, s.procName, "proc", s.procResolvedType, s.procDoc)

# A module name written before a dot: `helper.f`.
proc semModuleAlias(tc: TypeChecker, e: Expr) =
  if e.kind != ekIdent: return
  let mods = tc.lookupModuleAlias(e.identName)
  if mods.len > 0:
    semAddRef(tc, e.span, "m:" & mods[^1].absPath, e.identName, nil)
  elif e.identName in tc.types and not tc.scope.lookupSym(e.identName)[0]:
    semAddRef(tc, e.span, "t:" & e.identName, e.identName, tc.types[e.identName])

type
  SemPre = object
    name: string
    span: Span
    target: Expr                                  # `target.name`
    named: seq[tuple[name: string, val: Span]]    # `T(name: val)`

# What the node looked like as written: the checker rewrites it in place.
proc semEnter(tc: TypeChecker, e: Expr): SemPre =
  case e.kind
  of ekIdent:
    result.name = e.identName
    result.span = e.span
  of ekDot:
    result.name = e.dotField
    result.span = semTail(e.span, e.dotField)
    result.target = e.dotTarget
  of ekCall:
    var f = e.callTarget
    if f.kind == ekIndex: f = f.idxTarget      # `first[int](xs)`, `Box[int](...)`
    if f.kind == ekIdent:
      result.name = f.identName
      result.span = f.span
    elif f.kind == ekDot:
      result.name = f.dotField
      result.span = semTail(f.span, f.dotField)
      result.target = f.dotTarget
    for na in e.callNamed: result.named.add((na.name, na.val.span))
  else: discard
  if not result.target.isNil: semModuleAlias(tc, result.target)

# Names that bindIdent never saw: fields, enum members, type names, builtins.
proc semLeave(tc: TypeChecker, pre: SemPre, used: bool, typ: NType) =
  if pre.name.len == 0: return
  if not used:
    let tgt = if pre.target.isNil: NType(nil) else: pre.target.typ
    var done = false
    if not tgt.isNil and tgt.kind == tkObject:
      for fd in tgt.objFields:
        if fd.name == pre.name:
          semAddRef(tc, pre.span, "f:" & tgt.objName.split('[')[0] & "." & pre.name, pre.name, fd.typ)
          done = true
          break
    elif not tgt.isNil and tgt.kind == tkTuple:
      for fd in tgt.tupFields:
        if fd.name == pre.name:
          semAddRef(tc, pre.span, "tf:" & pre.name, pre.name, fd.typ)
          done = true
    if not done and not typ.isNil and typ.kind == tkEnum and pre.name in typ.enumMembers:
      semAddRef(tc, pre.span, "e:" & typ.enumName & "." & pre.name, pre.name, typ)
      done = true
    if not done:
      let (ok, info) = tc.scope.lookupSym(pre.name)
      if ok:
        semAddRef(tc, pre.span, semKey(info, pre.name), pre.name, info.typ)
      elif pre.name in tc.types and tc.types[pre.name].kind in {tkObject, tkEnum}:
        semAddRef(tc, pre.span, "t:" & pre.name, pre.name, tc.types[pre.name])
      else:
        semAddRef(tc, pre.span, "b:" & pre.name, pre.name, typ)
  if pre.named.len > 0 and not typ.isNil and typ.kind == tkObject:
    for na in pre.named:
      for fd in typ.objFields:
        if fd.name != na.name or na.val.sLine <= 0: continue
        semLoad(semFile(tc))
        let l = na.val.sLine.int - 1
        if l >= semIndex.lines[semFile(tc)].len: continue
        let text = semIndex.lines[semFile(tc)][l]
        let at = text.rfind(na.name, last = min(text.high, na.val.sCol.int - 2))
        if at >= 0:
          semAddRef(tc, semSpan(l + 1, at, na.name.len),
                    "f:" & typ.objName.split('[')[0] & "." & na.name, na.name, fd.typ)

# A `type` statement after it was checked: the type, its fields and its enum members.
proc semTypeDecl(tc: TypeChecker, s: Stmt) =
  let name = s.tdName.split('[')[0]
  let t = tc.types.getOrDefault(s.tdName)
  semAddDecl(tc, s.nameSpan, "t:" & name, name, "type", t)
  let file = semFile(tc)
  var rest = s.span
  if s.nameSpan.sLine > 0:
    rest.sLine = s.nameSpan.eLine
    rest.sCol = s.nameSpan.eCol
  # members are declared in source order, so each search starts after the previous name
  proc nextAt(n: string): Span =
    result = semFind(file, rest, n)
    if result.sLine > 0:
      rest.sLine = result.eLine
      rest.sCol = result.eCol
  if s.tdBody.kind == tnEnum:
    for m in s.tdBody.tnEnumMembers:
      semAddDecl(tc, nextAt(m), "e:" & name & "." & m, m, "member", t)
  elif s.tdBody.kind == tnObject:
    var names: seq[string]
    for f in s.tdBody.tnCommonFields: names.add(f.name)
    if s.tdBody.tnDiscName.len > 0: names.add(s.tdBody.tnDiscName)
    for br in s.tdBody.tnBranches:
      for f in br.fields: names.add(f.name)
    for n in names:
      var ft: NType = nil
      if not t.isNil and t.kind == tkObject:
        for fd in t.objFields:
          if fd.name == n: ft = fd.typ
      semAddDecl(tc, nextAt(n), "f:" & name & "." & n, n, "field", ft)

# An import statement after it was checked: the module paths, and the names of `from M import a, b`.
proc semImport(tc: TypeChecker, s: Stmt) =
  if not semInDoc(tc): return
  for idx, raw in s.impRawPaths:
    let item = if idx < s.impItems.len: s.impItems[idx] else: ImportItem(path: raw)
    var stem = raw.split('/')[^1]
    stem.removeSuffix(".nash")
    stem.removeSuffix(".nsh")
    let sp = semFind(semIndex.file, s.span, stem)
    var m: ModuleInfo = nil
    if item.kind == 4:
      for done in s.impCompiled:
        if splitFile(done.path).name == stem:
          semIndex.decls["m:" & done.path] = SemDecl(file: done.path, span: semSpan(1, 0, 0), name: stem, kind: "module")
          semAddRef(tc, sp, "m:" & done.path, stem, nil)
          if sp.sLine > 0: semIndex.links.add((sp, done.path))
      continue
    for b in tc.curModule.activeImports:
      if b.modInfo.shortName == stem or (item.alias.len > 0 and b.alias == item.alias): m = b.modInfo
    if m.isNil or m.isNative: continue
    semIndex.decls["m:" & m.absPath] = SemDecl(file: m.absPath, span: semSpan(1, 0, 0), name: stem, kind: "module")
    semAddRef(tc, sp, "m:" & m.absPath, stem, nil)
    if sp.sLine > 0: semIndex.links.add((sp, m.absPath))
    if item.kind == 2:
      let es = m.exportScope()
      for n in item.names:
        if n in es.syms:
          semAddRef(tc, semFind(semIndex.file, s.span, n), semKey(es.syms[n], n), n, es.syms[n].typ)

"""

FEATURES = r"""# ==============================================================================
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
"""

# ---- 08: types, index procs, hooks ----
p.edit(C, "index types", """  TypeChecker = ref object
    types: Table[string, NType]
""", """  # Semantic index of the language server (roadmap 28, L3).
  SemDecl = object
    file: string
    span: Span                 # the declared name
    name, kind: string
    typ: NType
    note: string               # doc string of a proc, header of a template

  SemRef = object
    span: Span
    key, name: string          # key: the identity of the symbol (see semKey)
    typ: NType

  SemOwner = object            # the statement or lambda whose declarations are being made
    span, nameSpan: Span
    params: seq[ParamDecl]
    prefix: string             # "except" for the variable of a `try`

  SemSite = object             # a name as written, for bindIdent on a node without a span
    name: string
    span: Span
    used: bool

  SemIndex = ref object
    file, incFile: string      # the document; the file being `include`d
    decls: Table[string, SemDecl]
    refs: seq[SemRef]          # of the document only
    lines: Table[string, seq[string]]
    links: seq[tuple[span: Span, path: string]]
    symbols: JsonNode          # the outline
    owners: seq[SemOwner]
    sites: seq[SemSite]

  TypeChecker = ref object
    types: Table[string, NType]
""")

p.edit(C, "index procs before allocVarSlot", """proc allocVarSlot(tc: TypeChecker, name: string, typ: NType, mutable: bool): (bool, int) =
  if tc.curProcId == 0:
""", """# Declared here because allocVarSlot reports to the index; the rest of the index follows lookupModuleAlias.
proc semNoteVar(tc: TypeChecker, name: string, typ: NType, mutable: bool)

proc allocVarSlot(tc: TypeChecker, name: string, typ: NType, mutable: bool): (bool, int) =
  defer: semNoteVar(tc, name, typ, mutable)
  if tc.curProcId == 0:
""")

p.edit(C, "semantic index", """# Defined in 08b (section 20): an error for a native stdlib type used without its import.
""",
       SEM + """# Defined in 08b (section 20): an error for a native stdlib type used without its import.
""")

p.edit(C, "type references", """  of tnNamed:
    if tn.tnModule.len > 0:
      var qargs""", """  of tnNamed:
    if not semIndex.isNil: semTypeRef(tc, tn)
    if tn.tnModule.len > 0:
      var qargs""")

# ---- 10: bindIdent, checkExpr, templates ----
p.edit(E, "bindIdent reports the chosen symbol", """  e.typ = info.typ

# Wraps expression `e` (in place) into a call of converter number `ci`.
""", """  e.typ = info.typ
  if not semIndex.isNil: semBind(tc, e, info)

# Wraps expression `e` (in place) into a call of converter number `ci`.
""")

p.edit(E, "checkExpr becomes checkExprRaw", """proc checkExpr(tc: TypeChecker, e: Expr): NType =
  if e.lowered: return e.typ
""", """proc checkExprRaw(tc: TypeChecker, e: Expr): NType =
  if e.lowered: return e.typ
""")

p.edit(S, "checkExpr wrapper", """proc checkBlockScoped(tc: TypeChecker, stmts: seq[Stmt]) =
""", """# Every expression goes through here; outside the language server it only forwards to checkExprRaw (10).
proc checkExpr(tc: TypeChecker, e: Expr): NType =
  if semIndex.isNil or e.isNil or e.lowered: return tc.checkExprRaw(e)
  let pre = semEnter(tc, e)
  let lambda = e.kind == ekLambda
  if lambda: semIndex.owners.add(SemOwner(span: e.span, params: e.lamParams))
  semIndex.sites.add(SemSite(name: pre.name, span: pre.span))
  let depth = semIndex.sites.len
  var used = false
  try:
    result = tc.checkExprRaw(e)
  finally:
    used = semIndex.sites[depth - 1].used
    semIndex.sites.setLen(depth - 1)
    if lambda: discard semIndex.owners.pop()
  semLeave(tc, pre, used, result)

proc checkBlockScoped(tc: TypeChecker, stmts: seq[Stmt]) =
""")

p.edit(E, "template call in an expression", """  let t = tc.pickTemplate(cands, name, args, ln, explicit)
  inc tc.tmplDepth
  var gen: TmplGen
""", """  let t = tc.pickTemplate(cands, name, args, ln, explicit)
  if not semIndex.isNil: semUseTemplate(tc, e, t)
  inc tc.tmplDepth
  var gen: TmplGen
""")

p.edit(E, "template call as a statement", """  if tc.tmplDepth >= MaxTemplateDepth:
    cfail("TypeError", "template expansion too deep (recursive template '" & name & "'?)", ln, tc.curFile)
  inc tc.tmplDepth
""", """  if tc.tmplDepth >= MaxTemplateDepth:
    cfail("TypeError", "template expansion too deep (recursive template '" & name & "'?)", ln, tc.curFile)
  if not semIndex.isNil: semUseTemplate(tc, e, t)
  inc tc.tmplDepth
""")

# ---- 11: statements ----
p.edit(S, "checkStmt records declarations", """  inc tc.stmtDepth
  try:
    tc.checkStmtInner(s)
  finally:
    dec tc.stmtDepth
""", """  inc tc.stmtDepth
  var owned = false
  if not semIndex.isNil:
    var o = SemOwner(span: s.span, nameSpan: s.nameSpan)
    if s.kind == skProc: o.params = s.procParams
    if s.kind == skTry: o.prefix = "except"
    owned = s.kind in {skVar, skFor, skTry, skProc}
    if owned: semIndex.owners.add(o)
  let kind = s.kind
  try:
    tc.checkStmtInner(s)
    if not semIndex.isNil:
      if kind == skTypeDecl: semTypeDecl(tc, s)
      elif kind == skImport: semImport(tc, s)
  finally:
    dec tc.stmtDepth
    if owned: discard semIndex.owners.pop()
""")

p.edit(S, "include keeps the file of its spans", """  try:
    for st in subStmts: tc.checkStmt(st)
  finally:
    discard tc.dirStack.pop()
    discard tc.loadingStack.pop()
  s.impCompiled.add((absPath, subStmts))
""", """  let savedInc = if semIndex.isNil: "" else: semIndex.incFile
  if not semIndex.isNil: semIndex.incFile = absPath
  try:
    for st in subStmts: tc.checkStmt(st)
  finally:
    discard tc.dirStack.pop()
    discard tc.loadingStack.pop()
    if not semIndex.isNil: semIndex.incFile = savedInc
  s.impCompiled.add((absPath, subStmts))
""")

p.edit(S, "imported module has its own spans", """      let savedScope = tc.scope
      tc.curFile = absPath
""", """      let savedScope = tc.scope
      let savedInc = if semIndex.isNil: "" else: semIndex.incFile
      if not semIndex.isNil: semIndex.incFile = ""
      tc.curFile = absPath
""")

p.edit(S, "imported module: restore", """        tc.curFile = savedFile
      discard tc.dirStack.pop()
""", """        tc.curFile = savedFile
        if not semIndex.isNil: semIndex.incFile = savedInc
      discard tc.dirStack.pop()
""")

p.edit(S, "template declaration", """      gList.add(s)
      tc.templates[s.procName] = gList
      return
""", """      gList.add(s)
      tc.templates[s.procName] = gList
      if not semIndex.isNil:
        var ps: seq[string]
        for pd in s.procParams: ps.add(pd.name)
        semAddDecl(tc, s.nameSpan, semTmplKey(s), s.procName, "template", nil,
                   "template " & s.procName & "(" & ps.join(", ") & ")")
      return
""")

p.edit(S, "generic proc declaration", """      tmplList.add(s)
      tc.genericProcs[s.procName] = tmplList
""", """      tmplList.add(s)
      tc.genericProcs[s.procName] = tmplList
      if not semIndex.isNil:
        semProcDecl(tc, s, "gp:" & s.procName & ":" & $s.nameSpan.sLine)
""")

p.edit(S, "proc declaration", """    s.procSlot = pSlot
    tc.markSymbolExported(s.procName, tc.shouldExport(s.procExported))
""", """    s.procSlot = pSlot
    tc.markSymbolExported(s.procName, tc.shouldExport(s.procExported))
    if not semIndex.isNil: semProcDecl(tc, s, semKey(tc.scope.syms[s.procName], s.procName))
""")

# ---- 24b ----
p.edit(R, "document keeps its index", """    deps: seq[string]     # files its last analysis read
""", """    deps: seq[string]     # files its last analysis read
    index: SemIndex       # of the last analysis
""")
p.edit(R, "forward declarations", """proc lspDiagnostics(path, text: string, utf8: bool): JsonNode   # 24c
""", """proc lspDiagnostics(path, text: string, utf8: bool, index: SemIndex = nil): JsonNode   # 24c
proc lspFeature(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode)   # 24d
""")
p.edit(R, "analysis fills the index", """  let diagnostics = lspDiagnostics(doc.path, doc.text, srv.utf8)
""", """  let index = SemIndex()
  let diagnostics = lspDiagnostics(doc.path, doc.text, srv.utf8, index)
  srv.docs[uri].index = index
""")
p.edit(R, "capabilities", """        "textDocumentSync": {"openClose": true, "change": 1, "save": true}},
""", """        "textDocumentSync": {"openClose": true, "change": 1, "save": true},
        "hoverProvider": true,
        "definitionProvider": true,
        "declarationProvider": true,
        "typeDefinitionProvider": true,
        "documentSymbolProvider": true,
        "documentLinkProvider": {"resolveProvider": false}},
""")
p.edit(R, "dispatch features", """  else:
    srv.lspError(id, -32601, "Method not found: " & meth)
""", """  else:
    let uri = params{"textDocument"}{"uri"}.getStr("")
    let index = if srv.docs.hasKey(uri): srv.docs[uri].index else: nil
    let (known, value) = lspFeature(index, meth, params, srv.utf8)
    if known: srv.lspReply(id, value)
    else: srv.lspError(id, -32601, "Method not found: " & meth)
""")

# ---- 24c ----
p.edit(A, "analysis signature", """proc lspDiagnostics(path, text: string, utf8: bool): JsonNode =
""", """proc lspDiagnostics(path, text: string, utf8: bool, index: SemIndex = nil): JsonNode =
""")
p.edit(A, "start the index", """    var parseErrs: seq[ParseDiag]
""", """    if not index.isNil:
      index.file = here
      index.lines[here] = lines
      index.symbols = newJArray()
      semIndex = index
    var parseErrs: seq[ParseDiag]
""")
p.edit(A, "outline before checking", """    for st in stmts:
      lspCheckTop(tc, st, lines, here, utf8, dropped, result)
""", """    if not index.isNil: lspSymbols(lines, here, stmts, utf8, index.symbols)   # 24d
    for st in stmts:
      lspCheckTop(tc, st, lines, here, utf8, dropped, result)
""")
p.edit(A, "stop indexing", """  except Exception as ex:
    result.add(lspDiagnostic(lspLineRange(lines, 0, utf8), "[" & $ex.name & "] " & ex.msg))
""", """  except Exception as ex:
    result.add(lspDiagnostic(lspLineRange(lines, 0, utf8), "[" & $ex.name & "] " & ex.msg))
  finally:
    semIndex = nil
""")
p.edit(A, "forward declaration of the outline", """# Every parse error, then one error per failing top-level statement.""",
       """proc lspSymbols(lines: seq[string], file: string, stmts: seq[Stmt], utf8: bool, into: JsonNode)   # 24d

# Every parse error, then one error per failing top-level statement.""")

p.new_file("src/24d_lsp_features.nim", "request handlers", FEATURES)
p.edit("nash.nim", "include 24d", """include "src/24c_lsp_analysis.nim"
""", """include "src/24c_lsp_analysis.nim"
include "src/24d_lsp_features.nim"
""")

p.new_file("tests/lsp/10_hover.json", "scenario", r"""{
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
      "text": "type Point = object\n  x: int\ntype Color = enum\n  red, green\nproc area(p: Point, k: int = 2): int =\n  \"Area of p.\"\n  p.x * k\nproc area(s: string): int =\n  len(s)\nlet pt = Point(x: 3)\necho area(pt)\necho area(\"ab\")\necho pt.x\nlet c = Color.red\necho pt.area(4)\n"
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
    "method": "textDocument/hover",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 10,
      "character": 5
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": {
     "contents": {
      "kind": "markdown",
      "value": {
       "$contains": "Area of p."
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 11,
    "method": "textDocument/hover",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 6,
      "character": 8
     }
    }
   }
  },
  {
   "expect": {
    "id": 11,
    "result": {
     "contents": {
      "kind": "markdown",
      "value": {
       "$contains": "param k: int"
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 12,
    "method": "textDocument/hover",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 10,
      "character": 10
     }
    }
   }
  },
  {
   "expect": {
    "id": 12,
    "result": {
     "contents": {
      "kind": "markdown",
      "value": {
       "$contains": "let pt: Point"
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 13,
    "method": "textDocument/hover",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 12,
      "character": 8
     }
    }
   }
  },
  {
   "expect": {
    "id": 13,
    "result": {
     "contents": {
      "kind": "markdown",
      "value": {
       "$contains": "Point.x: int"
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 14,
    "method": "textDocument/hover",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 13,
      "character": 14
     }
    }
   }
  },
  {
   "expect": {
    "id": 14,
    "result": {
     "contents": {
      "kind": "markdown",
      "value": {
       "$contains": "Color.red"
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 15,
    "method": "textDocument/hover",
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
    "id": 15,
    "result": {
     "contents": {
      "kind": "markdown",
      "value": {
       "$contains": "type Point = object"
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 16,
    "method": "textDocument/hover",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 8,
      "character": 2
     }
    }
   }
  },
  {
   "expect": {
    "id": 16,
    "result": {
     "contents": {
      "kind": "markdown",
      "value": {
       "$contains": "len("
      }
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
""")
p.new_file("tests/lsp/11_definition.json", "scenario", r"""{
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
      "text": "type Point = object\n  x: int\ntype Color = enum\n  red, green\nproc area(p: Point, k: int = 2): int =\n  \"Area of p.\"\n  p.x * k\nproc area(s: string): int =\n  len(s)\nlet pt = Point(x: 3)\necho area(pt)\necho area(\"ab\")\necho pt.x\nlet c = Color.red\necho pt.area(4)\n"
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
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 10,
      "character": 5
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": {
     "uri": "${DIR}/main.nash",
     "range": {
      "start": {
       "line": 4,
       "character": 5
      },
      "end": {
       "line": 4,
       "character": 9
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 11,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 11,
      "character": 5
     }
    }
   }
  },
  {
   "expect": {
    "id": 11,
    "result": {
     "uri": "${DIR}/main.nash",
     "range": {
      "start": {
       "line": 7,
       "character": 5
      },
      "end": {
       "line": 7,
       "character": 9
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 12,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 14,
      "character": 8
     }
    }
   }
  },
  {
   "expect": {
    "id": 12,
    "result": {
     "uri": "${DIR}/main.nash",
     "range": {
      "start": {
       "line": 4,
       "character": 5
      },
      "end": {
       "line": 4,
       "character": 9
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 13,
    "method": "textDocument/declaration",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 10,
      "character": 10
     }
    }
   }
  },
  {
   "expect": {
    "id": 13,
    "result": {
     "uri": "${DIR}/main.nash",
     "range": {
      "start": {
       "line": 9,
       "character": 4
      },
      "end": {
       "line": 9,
       "character": 6
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 14,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 6,
      "character": 2
     }
    }
   }
  },
  {
   "expect": {
    "id": 14,
    "result": {
     "uri": "${DIR}/main.nash",
     "range": {
      "start": {
       "line": 4,
       "character": 10
      },
      "end": {
       "line": 4,
       "character": 11
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 15,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 12,
      "character": 8
     }
    }
   }
  },
  {
   "expect": {
    "id": 15,
    "result": {
     "uri": "${DIR}/main.nash",
     "range": {
      "start": {
       "line": 1,
       "character": 2
      },
      "end": {
       "line": 1,
       "character": 3
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 16,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 9,
      "character": 15
     }
    }
   }
  },
  {
   "expect": {
    "id": 16,
    "result": {
     "uri": "${DIR}/main.nash",
     "range": {
      "start": {
       "line": 1,
       "character": 2
      },
      "end": {
       "line": 1,
       "character": 3
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 17,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 4,
      "character": 13
     }
    }
   }
  },
  {
   "expect": {
    "id": 17,
    "result": {
     "uri": "${DIR}/main.nash",
     "range": {
      "start": {
       "line": 0,
       "character": 5
      },
      "end": {
       "line": 0,
       "character": 10
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 18,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 13,
      "character": 14
     }
    }
   }
  },
  {
   "expect": {
    "id": 18,
    "result": {
     "uri": "${DIR}/main.nash",
     "range": {
      "start": {
       "line": 3,
       "character": 2
      },
      "end": {
       "line": 3,
       "character": 5
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 19,
    "method": "textDocument/typeDefinition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 10,
      "character": 10
     }
    }
   }
  },
  {
   "expect": {
    "id": 19,
    "result": {
     "uri": "${DIR}/main.nash",
     "range": {
      "start": {
       "line": 0,
       "character": 5
      },
      "end": {
       "line": 0,
       "character": 10
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 20,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 8,
      "character": 2
     }
    }
   }
  },
  {
   "expect": {
    "id": 20,
    "result": null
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
""")
p.new_file("tests/lsp/12_symbols.json", "scenario", r"""{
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
      "text": "type Point = object\n  x: int\nproc f(n: int): int =\n  n\nlet a = 1\n"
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
    "method": "textDocument/documentSymbol",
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
      "name": "Point",
      "kind": 23,
      "children": [
       {
        "name": "x",
        "kind": 8,
        "children": []
       }
      ]
     },
     {
      "name": "f",
      "kind": 12,
      "children": []
     },
     {
      "name": "a",
      "kind": 14,
      "children": []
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
""")
p.new_file("tests/lsp/13_import_navigate.json", "scenario", r"""{
 "files": {
  "helper.nash": "proc twice*(n: int): int =\n  n * 2\n"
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
      "text": "import helper\necho twice(4)\necho helper.twice(5)\n"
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
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 1,
      "character": 5
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": {
     "uri": "${DIR}/helper.nash",
     "range": {
      "start": {
       "line": 0,
       "character": 5
      },
      "end": {
       "line": 0,
       "character": 10
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 11,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 2,
      "character": 12
     }
    }
   }
  },
  {
   "expect": {
    "id": 11,
    "result": {
     "uri": "${DIR}/helper.nash",
     "range": {
      "start": {
       "line": 0,
       "character": 5
      },
      "end": {
       "line": 0,
       "character": 10
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 12,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 0,
      "character": 7
     }
    }
   }
  },
  {
   "expect": {
    "id": 12,
    "result": {
     "uri": "${DIR}/helper.nash",
     "range": {
      "start": {
       "line": 0,
       "character": 0
      },
      "end": {
       "line": 0,
       "character": 0
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 13,
    "method": "textDocument/definition",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 2,
      "character": 5
     }
    }
   }
  },
  {
   "expect": {
    "id": 13,
    "result": {
     "uri": "${DIR}/helper.nash",
     "range": {
      "start": {
       "line": 0,
       "character": 0
      },
      "end": {
       "line": 0,
       "character": 0
      }
     }
    }
   }
  },
  {
   "send": {
    "id": 14,
    "method": "textDocument/documentLink",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     }
    }
   }
  },
  {
   "expect": {
    "id": 14,
    "result": [
     {
      "range": {
       "start": {
        "line": 0,
        "character": 7
       },
       "end": {
        "line": 0,
        "character": 13
       }
      },
      "target": "${DIR}/helper.nash"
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
""")

# ---- documents ----
p.edit("ARCHITECTURE.md", "revision", "**Revision 211**", "**Revision 212**")
p.edit("ARCHITECTURE.md", "layout", """src/24c_lsp_analysis.nim      # language server: check a document, positions
""", """src/24c_lsp_analysis.nim      # language server: check a document, positions
src/24d_lsp_features.nim      # language server: hover, definition, outline, links
""")
p.edit("docs/roadmaps/28-lsp.md", "status", """| L3 – L8 | not started | | |
""", """| L3 | patch `lsp-3-navigate` (rev 212), not yet run | to report | 28.17 |
| L4 – L8 | not started | | |
""")
p.edit("docs/roadmaps/28-lsp.md", "notes", """## 28.11 Questions for the maintainer""", """## 28.17 L3 notes: navigation

* The index is `var semIndex` (08), not a `TypeChecker` field, so `TcSnapshot` is unchanged. It is nil outside `--lsp`.
* Hooks: `allocVarSlot`, `resolveTypeBase` (08); `bindIdent`, template expansion (10); `checkExpr` (now a wrapper in 11
  around `checkExprRaw`), `checkStmt`, proc / template / import branches (11). Requests are answered by 24d.
* A position is stored only when the source text there is that name, so template expansions record nothing.
* Not covered: names inside template bodies; bodies of generic procs that are never instantiated; `case` object branch
  tags; type names in `except`; the alias of `import m as a` on the import line; `mod.T` in a type position links the
  type name only. Scenarios 10-13.

## 28.11 Questions for the maintainer""")
p.edit("docs/HISTORY.md", "history", """9 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync.""", """9 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync.
- **Rev 212** (2026-12-24) `lsp-3-navigate` (roadmap 28, L3, base `8288701`; NOT yet run by the maintainer): semantic
  index, hover, definition, declaration, typeDefinition, documentSymbol, documentLink (28.17); scenarios 10-13.""")

p.run()
