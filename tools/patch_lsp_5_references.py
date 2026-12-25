#!/usr/bin/env python3
"""
Patch lsp-5-references (roadmap 28, L5):
  - documentHighlight, references, prepareRename, rename, workspace/symbol, callHierarchy (prepare / incomingCalls / outgoingCalls)
  - workspace root discovery from initialize (workspaceFolders / rootUri / rootPath, fallback getCurrentDir())
  - cross-file symbol identity via declaration site (file, line, col) and read/write + enclosing-proc tracking in SemIndex
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("lsp-5-references",
          title="LSP L5: references, documentHighlight, prepareRename, rename, workspace/symbol, callHierarchy",
          requires=[])

# base commits seen by the author: 7b8119f (code_1of2, code_2of2, arch, tools) / ec16d05 (files, files2)

# ----------------------------------------------------------------------
# 1. src/08_typechecker_core.nim: SemRef file/isWrite/inProc, SemIndex procStack/writeDepth, cross-file recording
# ----------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "extend SemRef and SemIndex for cross-file refs, write tracking, and call hierarchy",
"""  SemRef = object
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
    sites: seq[SemSite]""",
"""  SemRef = object
    file: string
    span: Span
    key, name: string          # key: the identity of the symbol (see semKey)
    typ: NType
    isWrite: bool
    inProc: string             # key of the enclosing named proc ("" at top level)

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
    refs: seq[SemRef]          # of the document and every file checked with it
    lines: Table[string, seq[string]]
    links: seq[tuple[span: Span, path: string]]
    symbols: JsonNode          # the outline
    owners: seq[SemOwner]
    sites: seq[SemSite]
    procStack: seq[string]
    writeDepth: int""")

p.edit("src/08_typechecker_core.nim", "record refs across all checked files with write and enclosing-proc metadata",
"""proc semAddRef(tc: TypeChecker, sp: Span, key, name: string, typ: NType) =
  if not semInDoc(tc) or not semTextAt(semIndex.file, sp, name): return
  semIndex.refs.add(SemRef(span: sp, key: key, name: name, typ: typ))

proc semAddDecl(tc: TypeChecker, sp: Span, key, name, kind: string, typ: NType, note = "") =
  let file = semFile(tc)
  if not semTextAt(file, sp, name): return
  semIndex.decls[key] = SemDecl(file: file, span: sp, name: name, kind: kind, typ: typ, note: note)
  semAddRef(tc, sp, key, name, typ)""",
"""proc semAddRef(tc: TypeChecker, sp: Span, key, name: string, typ: NType, isWrite = false) =
  let file = semFile(tc)
  if file.len == 0 and semIndex.file.len > 0: return
  if not semTextAt(file, sp, name): return
  for i in 0 ..< semIndex.refs.len:
    if semIndex.refs[i].file == file and semIndex.refs[i].span == sp and semIndex.refs[i].key == key:
      if isWrite or semIndex.writeDepth > 0: semIndex.refs[i].isWrite = true
      return
  let inp = if semIndex.procStack.len > 0: semIndex.procStack[^1] else: ""
  semIndex.refs.add(SemRef(file: file, span: sp, key: key, name: name, typ: typ,
                           isWrite: isWrite or semIndex.writeDepth > 0, inProc: inp))

proc semAddDecl(tc: TypeChecker, sp: Span, key, name, kind: string, typ: NType, note = "") =
  let file = semFile(tc)
  if not semTextAt(file, sp, name): return
  semIndex.decls[key] = SemDecl(file: file, span: sp, name: name, kind: kind, typ: typ, note: note)
  semAddRef(tc, sp, key, name, typ, isWrite = kind in ["var", "let", "param"])""")

p.edit("src/08_typechecker_core.nim", "check types and imports across all checked files and include file in semTmplKey",
"""proc semTypeRef(tc: TypeChecker, tn: TypeNode) =
  if not semInDoc(tc): return
  let sp = semFind(semIndex.file, tn.span, tn.tnName)
  semAddRef(tc, sp, "t:" & tn.tnName, tn.tnName, tc.types.getOrDefault(tn.tnName))

proc semTmplKey(t: Stmt): string =
  "tm:" & t.procName & ":" & $t.nameSpan.sLine & ":" & $t.nameSpan.sCol""",
"""proc semTypeRef(tc: TypeChecker, tn: TypeNode) =
  let file = semFile(tc)
  let sp = semFind(file, tn.span, tn.tnName)
  semAddRef(tc, sp, "t:" & tn.tnName, tn.tnName, tc.types.getOrDefault(tn.tnName))

proc semTmplKey(t: Stmt): string =
  "tm:" & t.procName & ":" & $t.nameSpan.sLine & ":" & $t.nameSpan.sCol""")

p.edit("src/08_typechecker_core.nim", "record imports in imported modules too while keeping documentLinks for the open doc",
"""# An import statement after it was checked: the module paths, and the names of `from M import a, b`.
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
          semAddRef(tc, semFind(semIndex.file, s.span, n), semKey(es.syms[n], n), n, es.syms[n].typ)""",
"""# An import statement after it was checked: the module paths, and the names of `from M import a, b`.
proc semImport(tc: TypeChecker, s: Stmt) =
  let file = semFile(tc)
  let inDoc = semInDoc(tc)
  for idx, raw in s.impRawPaths:
    let item = if idx < s.impItems.len: s.impItems[idx] else: ImportItem(path: raw)
    var stem = raw.split('/')[^1]
    stem.removeSuffix(".nash")
    stem.removeSuffix(".nsh")
    let sp = semFind(file, s.span, stem)
    var m: ModuleInfo = nil
    if item.kind == 4:
      for done in s.impCompiled:
        if splitFile(done.path).name == stem:
          semIndex.decls["m:" & done.path] = SemDecl(file: done.path, span: semSpan(1, 0, 0), name: stem, kind: "module")
          semAddRef(tc, sp, "m:" & done.path, stem, nil)
          if inDoc and sp.sLine > 0: semIndex.links.add((sp, done.path))
      continue
    for b in tc.curModule.activeImports:
      if b.modInfo.shortName == stem or (item.alias.len > 0 and b.alias == item.alias): m = b.modInfo
    if m.isNil or m.isNative: continue
    semIndex.decls["m:" & m.absPath] = SemDecl(file: m.absPath, span: semSpan(1, 0, 0), name: stem, kind: "module")
    semAddRef(tc, sp, "m:" & m.absPath, stem, nil)
    if inDoc and sp.sLine > 0: semIndex.links.add((sp, m.absPath))
    if item.kind == 2:
      let es = m.exportScope()
      for n in item.names:
        let nsp = semFind(file, s.span, n)
        if n in es.syms:
          semAddRef(tc, nsp, semKey(es.syms[n], n), n, es.syms[n].typ)
        elif n in m.types:
          semAddRef(tc, nsp, "t:" & n, n, m.types[n])
        elif n in m.templates and m.templates[n].len > 0:
          semAddRef(tc, nsp, semTmplKey(m.templates[n][^1]), n, nil)""")

# ----------------------------------------------------------------------
# 2. src/10_typechecker_expr.nim: suppress SemIndex during speculative overload/template probes and mark var args
# ----------------------------------------------------------------------
p.edit("src/10_typechecker_expr.nim", "suppress semIndex while speculatively checking overload candidates and mark var arguments as writes",
"""  for c in cands:
    try:
      var cargs = args
      if named.len > 0: cargs = tc.arrangeNamedArgs(c.typ.procParams, args, named, line, "'" & name & "'")
      tc.checkProcCallSig(c.typ, cargs, line, "'" & name & "'")
      accepted.add(c)
      acceptedGen.add(GenCand())
      acceptedArgs.add(cargs)
    except NashCompileError:
      discard
  for tmpl in tmpls:
    var gc: GenCand
    var gargs = args
    var arranged = true
    if named.len > 0:
      var gparams: seq[ProcParamType]
      for gp in tmpl.procParams:
        gparams.add(ProcParamType(name: gp.name, hasDefault: not gp.defaultExpr.isNil, defaultExpr: gp.defaultExpr))
      try:
        gargs = tc.arrangeNamedArgs(gparams, args, named, line, "'" & name & "'")
      except NashCompileError:
        arranged = false
    if arranged and tc.inferGenericCall(tmpl, gargs, line, gc):
      var dupe = false
      for c in accepted:
        if sigKey(c.typ) == sigKey(gc.fnT): dupe = true     # an existing overload / instance wins
      if not dupe:
        accepted.add(SymInfo(typ: gc.fnT))
        acceptedGen.add(gc)
        acceptedArgs.add(gargs)""",
"""  let savedSem = semIndex
  if cands.len + tmpls.len > 1: semIndex = nil
  try:
    for c in cands:
      try:
        var cargs = args
        if named.len > 0: cargs = tc.arrangeNamedArgs(c.typ.procParams, args, named, line, "'" & name & "'")
        tc.checkProcCallSig(c.typ, cargs, line, "'" & name & "'")
        accepted.add(c)
        acceptedGen.add(GenCand())
        acceptedArgs.add(cargs)
      except NashCompileError:
        discard
    for tmpl in tmpls:
      var gc: GenCand
      var gargs = args
      var arranged = true
      if named.len > 0:
        var gparams: seq[ProcParamType]
        for gp in tmpl.procParams:
          gparams.add(ProcParamType(name: gp.name, hasDefault: not gp.defaultExpr.isNil, defaultExpr: gp.defaultExpr))
        try:
          gargs = tc.arrangeNamedArgs(gparams, args, named, line, "'" & name & "'")
        except NashCompileError:
          arranged = false
      if arranged and tc.inferGenericCall(tmpl, gargs, line, gc):
        var dupe = false
        for c in accepted:
          if sigKey(c.typ) == sigKey(gc.fnT): dupe = true     # an existing overload / instance wins
        if not dupe:
          accepted.add(SymInfo(typ: gc.fnT))
          acceptedGen.add(gc)
          acceptedArgs.add(gargs)
  finally:
    semIndex = savedSem""")

p.edit("src/10_typechecker_expr.nim", "record chosen candidate argument refs when multiple candidates were probed and mark var args",
"""  lastCandInfo = best
  lastCandArgs = acceptedArgs[bestIdx]
  return (true, best.typ.procRet)""",
"""  lastCandInfo = best
  lastCandArgs = acceptedArgs[bestIdx]
  if not semIndex.isNil:
    for i, a in lastCandArgs:
      let isVar = i < best.typ.procParams.len and best.typ.procParams[i].isVar
      if cands.len + tmpls.len > 1 or isVar:
        if isVar: inc semIndex.writeDepth
        try: discard tc.checkExpr(a)
        finally:
          if isVar: dec semIndex.writeDepth
  return (true, best.typ.procRet)""")

p.edit("src/10_typechecker_expr.nim", "suppress semIndex while checking an instantiated generic copy so template decl is not overwritten",
"""    tc.enterGlobalContext()
    let saved = tc.bindTypeParams(gc.names, gc.types)
    try:
      tc.checkStmt(fresh)
    finally:
      tc.unbindTypeParams(gc.names, saved)
      tc.restoreChecker(snap)""",
"""    tc.enterGlobalContext()
    let saved = tc.bindTypeParams(gc.names, gc.types)
    let savedSem = semIndex
    semIndex = nil
    try:
      tc.checkStmt(fresh)
    finally:
      semIndex = savedSem
      tc.unbindTypeParams(gc.names, saved)
      tc.restoreChecker(snap)""")

p.edit("src/10_typechecker_expr.nim", "suppress semIndex during callWinsAsProc speculative probe",
"""  let savedLastInfo = lastCandInfo
  let savedLastArgs = lastCandArgs
  try:
    let (ok, _) = tc.userProcAccepts(name, posArgs, e.line, namedArgs, mods)
    result = ok
  except NashCompileError:
    result = false
  finally:
    lastCandInfo = savedLastInfo""",
"""  let savedLastInfo = lastCandInfo
  let savedLastArgs = lastCandArgs
  let savedSem = semIndex
  semIndex = nil
  try:
    let (ok, _) = tc.userProcAccepts(name, posArgs, e.line, namedArgs, mods)
    result = ok
  except NashCompileError:
    result = false
  finally:
    semIndex = savedSem
    lastCandInfo = savedLastInfo""")

# ----------------------------------------------------------------------
# 3. src/11_typechecker_stmt.nim: mark assignment/mitems targets as writes and push/pop procStack
# ----------------------------------------------------------------------
p.edit("src/11_typechecker_stmt.nim", "mark assignment target as write in semIndex",
"""    if not tc.isMutableLVal(s.asgnTarget):
      cfail("TypeError", "Cannot assign to immutable target (declare with 'var' to allow mutation)", s.line, tc.curFile)
    let lt = tc.checkExpr(s.asgnTarget)""",
"""    if not tc.isMutableLVal(s.asgnTarget):
      cfail("TypeError", "Cannot assign to immutable target (declare with 'var' to allow mutation)", s.line, tc.curFile)
    if not semIndex.isNil: inc semIndex.writeDepth
    var lt: NType
    try: lt = tc.checkExpr(s.asgnTarget)
    finally:
      if not semIndex.isNil: dec semIndex.writeDepth""")

p.edit("src/11_typechecker_stmt.nim", "mark mutable loop container as write in semIndex",
"""      s.forCount = 0
      s.forIsIter = false
      s.forUnpack = false
      let mt = tc.checkExpr(s.forIter)""",
"""      s.forCount = 0
      s.forIsIter = false
      s.forUnpack = false
      if not semIndex.isNil: inc semIndex.writeDepth
      var mt: NType
      try: mt = tc.checkExpr(s.forIter)
      finally:
        if not semIndex.isNil: dec semIndex.writeDepth""")

p.edit("src/11_typechecker_stmt.nim", "record generic type declarations in semIndex",
"""    if s.tdGenericParams.len > 0:
      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
      if tc.shouldExport(s.tdExported):
        tc.curModule.genericTypes[s.tdName] = s
      return""",
"""    if s.tdGenericParams.len > 0:
      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
      if tc.shouldExport(s.tdExported):
        tc.curModule.genericTypes[s.tdName] = s
      return""")

p.edit("src/11_typechecker_stmt.nim", "push and pop procStack on SemIndex while checking a proc body",
"""    let (isG, pSlot) = tc.declareProcSym(s.procName, fnT)
    s.procIsGlobal = isG
    s.procSlot = pSlot
    tc.markSymbolExported(s.procName, tc.shouldExport(s.procExported))
    if not semIndex.isNil: semProcDecl(tc, s, semKey(tc.scope.syms[s.procName], s.procName))""",
"""    let (isG, pSlot) = tc.declareProcSym(s.procName, fnT)
    s.procIsGlobal = isG
    s.procSlot = pSlot
    tc.markSymbolExported(s.procName, tc.shouldExport(s.procExported))
    let pSemKey = if semIndex.isNil: "" else: semKey(tc.scope.syms[s.procName], s.procName)
    if not semIndex.isNil: semProcDecl(tc, s, pSemKey)""")

p.edit("src/11_typechecker_stmt.nim", "push pSemKey onto semIndex.procStack around procBody check",
"""    let savedFunc = tc.curIsFunc
    tc.curIsFunc = s.procIsFunc
    for i in 0 ..< s.procBody.len:""",
"""    let savedFunc = tc.curIsFunc
    tc.curIsFunc = s.procIsFunc
    if not semIndex.isNil: semIndex.procStack.add(pSemKey)
    defer:
      if not semIndex.isNil and semIndex.procStack.len > 0: discard semIndex.procStack.pop()
    for i in 0 ..< s.procBody.len:""")

# ----------------------------------------------------------------------
# 4. src/24c_lsp_analysis.nim: reset SemIndex transient stacks on statement check failure
# ----------------------------------------------------------------------
p.edit("src/24c_lsp_analysis.nim", "restore semIndex stacks when a top-level statement fails to type-check",
"""  let
    scope = tc.scope""",
"""  let
    semOwnersLen = if semIndex.isNil: 0 else: semIndex.owners.len
    semSitesLen = if semIndex.isNil: 0 else: semIndex.sites.len
    semProcLen = if semIndex.isNil: 0 else: semIndex.procStack.len
    scope = tc.scope""")

p.edit("src/24c_lsp_analysis.nim", "truncate semIndex stacks in failed branch of lspCheckTop",
"""    tc.exprBlockStack = exprBlockStack
    tc.fnStack = fnStack""",
"""    tc.exprBlockStack = exprBlockStack
    tc.fnStack = fnStack
    if not semIndex.isNil:
      semIndex.owners.setLen(semOwnersLen)
      semIndex.sites.setLen(semSitesLen)
      semIndex.procStack.setLen(semProcLen)
      semIndex.writeDepth = 0""")

# ----------------------------------------------------------------------
# 5. src/24b_lsp_rpc.nim: store workspace roots on initialize, capabilities & dispatch for L5
# ----------------------------------------------------------------------
p.edit("src/24b_lsp_rpc.nim", "add roots to LspServer and forward-declare lspWorkspaceFeature",
"""  LspServer = object
    output: File
    docs: Table[string, LspDoc]     # by URI
    dirty: seq[string]              # URIs to analyse once no more input is waiting
    utf8: bool                      # negotiated position encoding, else UTF-16
    initialized, shuttingDown, done: bool

const LspMaxMessage = 64 * 1024 * 1024

proc lspDiagnostics(path, text: string, utf8: bool, index: SemIndex = nil): JsonNode   # 24c
proc lspFeature(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode)   # 24d
proc lspAssist(path, text: string, last: SemIndex, meth: string, params: JsonNode, utf8: bool): JsonNode   # 24d
proc lspResolve(item: JsonNode): JsonNode   # 24d""",
"""  LspServer = object
    output: File
    docs: Table[string, LspDoc]     # by URI
    roots: seq[string]              # workspace root directories from initialize
    dirty: seq[string]              # URIs to analyse once no more input is waiting
    utf8: bool                      # negotiated position encoding, else UTF-16
    initialized, shuttingDown, done: bool

const LspMaxMessage = 64 * 1024 * 1024

proc lspDiagnostics(path, text: string, utf8: bool, index: SemIndex = nil): JsonNode   # 24c
proc lspFeature(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode)   # 24d
proc lspAssist(path, text: string, last: SemIndex, meth: string, params: JsonNode, utf8: bool): JsonNode   # 24d
proc lspResolve(item: JsonNode): JsonNode   # 24d
proc lspWorkspaceFeature(roots: seq[string], docs: Table[string, LspDoc], meth: string,
                         params: JsonNode, utf8: bool): (bool, int, string, JsonNode)   # 24d""")

p.edit("src/24b_lsp_rpc.nim", "capture workspace roots in initialize, advertise L5 capabilities, and dispatch L5 requests",
"""  elif meth == "initialize":
    for enc in params{"capabilities"}{"general"}{"positionEncodings"}.getElems():
      if enc.getStr("") == "utf-8": srv.utf8 = true
    srv.initialized = true
    srv.lspReply(id, %*{
      "capabilities": {
        "positionEncoding": (if srv.utf8: "utf-8" else: "utf-16"),
        "textDocumentSync": {"openClose": true, "change": 1, "save": true},
        "completionProvider": {"triggerCharacters": ["."], "resolveProvider": true},
        "signatureHelpProvider": {"triggerCharacters": ["(", ","]},
        "hoverProvider": true,
        "definitionProvider": true,
        "declarationProvider": true,
        "typeDefinitionProvider": true,
        "documentSymbolProvider": true,
        "documentLinkProvider": {"resolveProvider": false}},
      "serverInfo": {"name": "nash", "version": NashVersion}})
  elif not srv.initialized:
    srv.lspError(id, -32002, "Server not initialized")
  elif meth == "shutdown":
    srv.shuttingDown = true
    srv.lspReply(id, newJNull())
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
    let uri = params{"textDocument"}{"uri"}.getStr("")
    let index = if srv.docs.hasKey(uri): srv.docs[uri].index else: nil
    let (known, value) = lspFeature(index, meth, params, srv.utf8)
    if known: srv.lspReply(id, value)
    else: srv.lspError(id, -32601, "Method not found: " & meth)""",
"""  elif meth == "initialize":
    for enc in params{"capabilities"}{"general"}{"positionEncodings"}.getElems():
      if enc.getStr("") == "utf-8": srv.utf8 = true
    srv.roots = @[]
    for wf in params{"workspaceFolders"}.getElems():
      let p = lspUriToPath(wf{"uri"}.getStr(""))
      if p.len > 0:
        let np = normalizedPath(absolutePath(p))
        if np notin srv.roots: srv.roots.add(np)
    let rUri = lspUriToPath(params{"rootUri"}.getStr(""))
    if rUri.len > 0:
      let np = normalizedPath(absolutePath(rUri))
      if np notin srv.roots: srv.roots.add(np)
    let rPath = params{"rootPath"}.getStr("")
    if srv.roots.len == 0 and rPath.len > 0:
      srv.roots.add(normalizedPath(absolutePath(rPath)))
    if srv.roots.len == 0:
      srv.roots.add(normalizedPath(getCurrentDir()))
    srv.initialized = true
    srv.lspReply(id, %*{
      "capabilities": {
        "positionEncoding": (if srv.utf8: "utf-8" else: "utf-16"),
        "textDocumentSync": {"openClose": true, "change": 1, "save": true},
        "completionProvider": {"triggerCharacters": ["."], "resolveProvider": true},
        "signatureHelpProvider": {"triggerCharacters": ["(", ","]},
        "hoverProvider": true,
        "definitionProvider": true,
        "declarationProvider": true,
        "typeDefinitionProvider": true,
        "referencesProvider": true,
        "documentHighlightProvider": true,
        "renameProvider": {"prepareProvider": true},
        "workspaceSymbolProvider": true,
        "callHierarchyProvider": true,
        "documentSymbolProvider": true,
        "documentLinkProvider": {"resolveProvider": false}},
      "serverInfo": {"name": "nash", "version": NashVersion}})
  elif not srv.initialized:
    srv.lspError(id, -32002, "Server not initialized")
  elif meth == "shutdown":
    srv.shuttingDown = true
    srv.lspReply(id, newJNull())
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
    let (wKnown, errCode, errMsg, wVal) = lspWorkspaceFeature(srv.roots, srv.docs, meth, params, srv.utf8)
    if wKnown:
      if errCode != 0: srv.lspError(id, errCode, errMsg)
      else: srv.lspReply(id, wVal)
      when declared(GC_fullCollect): GC_fullCollect()
      return
    let uri = params{"textDocument"}{"uri"}.getStr("")
    let index = if srv.docs.hasKey(uri): srv.docs[uri].index else: nil
    let (known, value) = lspFeature(index, meth, params, srv.utf8)
    if known: srv.lspReply(id, value)
    else: srv.lspError(id, -32601, "Method not found: " & meth)""")

# ----------------------------------------------------------------------
# 6. src/24d_lsp_features.nim: filter lspRefAt to index.file, add L5 features
# ----------------------------------------------------------------------
p.edit("src/24d_lsp_features.nim", "restrict lspRefAt to references in index.file",
"""  for i, r in index.refs:
    if r.span.sLine.int != line + 1 or col < r.span.sCol.int or col > r.span.eCol.int: continue""",
"""  for i, r in index.refs:
    if r.file != index.file or r.span.sLine.int != line + 1 or col < r.span.sCol.int or col > r.span.eCol.int: continue""")

p.edit("src/24d_lsp_features.nim", "add documentHighlight to lspFeature and implement workspace references, rename, workspace/symbol, and callHierarchy",
"""proc lspResolve(item: JsonNode): JsonNode =
  result = item
  let name = item{"data"}{"builtin"}.getStr("")
  if name.len == 0: return
  var doc = ""
  for row in BuiltinDocs:
    if row.name != name: continue
    if doc.len > 0: doc.add("\\n\\n")
    doc.add("```nash\\n" & row.sig & "\\n```\\n" & row.desc)
  if doc.len > 0: result["documentation"] = %*{"kind": "markdown", "value": doc}""",
"""proc lspResolve(item: JsonNode): JsonNode =
  result = item
  let name = item{"data"}{"builtin"}.getStr("")
  if name.len == 0: return
  var doc = ""
  for row in BuiltinDocs:
    if row.name != name: continue
    if doc.len > 0: doc.add("\\n\\n")
    doc.add("```nash\\n" & row.sig & "\\n```\\n" & row.desc)
  if doc.len > 0: result["documentation"] = %*{"kind": "markdown", "value": doc}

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
  var lines = text.split('\\n')
  for l in lines.mitems: l.removeSuffix('\\r')
  var parseErrs: seq[ParseDiag]
  var dropped: seq[string]
  lspResetParserState()
  let stmts = parseProgramRecover(text, file, parseErrs, dropped, lspMaxDiagnostics)
  result = newJArray()
  lspSymbols(lines, file, stmts, utf8, result)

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
      var lines = text.split('\\n')
      for l in lines.mitems: l.removeSuffix('\\r')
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
    return (false, 0, "", newJNull())""")

# ----------------------------------------------------------------------
# 7. LSP test scenarios (16, 17, 18)
# ----------------------------------------------------------------------
p.new_file("tests/lsp/16_references_highlight.json",
           "LSP scenario: documentHighlight (read/write) and cross-file references including unopened importer",
"""{
 "files": {
  "helper.nash": "proc twice*(n: int): int =\\n  n * 2\\n",
  "unopened.nash": "import helper\\necho twice(9)\\n"
 },
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "rootUri": "${DIR}",
     "capabilities": {}
    }
   }
  },
  {
   "expect": {
    "id": 1,
    "result": {
     "capabilities": {
      "referencesProvider": true,
      "documentHighlightProvider": true,
      "renameProvider": {
       "prepareProvider": true
      },
      "workspaceSymbolProvider": true,
      "callHierarchyProvider": true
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
      "text": "import helper\\nvar acc = twice(3)\\nacc = acc + helper.twice(4)\\necho acc\\n"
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
    "method": "textDocument/documentHighlight",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 1,
      "character": 4
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": [
     {
      "range": {
       "start": {
        "line": 1,
        "character": 4
       },
       "end": {
        "line": 1,
        "character": 7
       }
      },
      "kind": 3
     },
     {
      "range": {
       "start": {
        "line": 2,
        "character": 0
       },
       "end": {
        "line": 2,
        "character": 3
       }
      },
      "kind": 3
     },
     {
      "range": {
       "start": {
        "line": 2,
        "character": 6
       },
       "end": {
        "line": 2,
        "character": 9
       }
      },
      "kind": 2
     },
     {
      "range": {
       "start": {
        "line": 3,
        "character": 5
       },
       "end": {
        "line": 3,
        "character": 8
       }
      },
      "kind": 2
     }
    ]
   }
  },
  {
   "send": {
    "id": 11,
    "method": "textDocument/references",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 1,
      "character": 10
     },
     "context": {
      "includeDeclaration": true
     }
    }
   }
  },
  {
   "expect": {
    "id": 11,
    "result": [
     {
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
     },
     {
      "uri": "${DIR}/main.nash",
      "range": {
       "start": {
        "line": 1,
        "character": 10
       },
       "end": {
        "line": 1,
        "character": 15
       }
      }
     },
     {
      "uri": "${DIR}/main.nash",
      "range": {
       "start": {
        "line": 2,
        "character": 19
       },
       "end": {
        "line": 2,
        "character": 24
       }
      }
     },
     {
      "uri": "${DIR}/unopened.nash",
      "range": {
       "start": {
        "line": 1,
        "character": 5
       },
       "end": {
        "line": 1,
        "character": 10
       }
      }
     }
    ]
   }
  },
  {
   "send": {
    "id": 12,
    "method": "textDocument/references",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 1,
      "character": 10
     },
     "context": {
      "includeDeclaration": false
     }
    }
   }
  },
  {
   "expect": {
    "id": 12,
    "result": [
     {
      "uri": "${DIR}/main.nash",
      "range": {
       "start": {
        "line": 1,
        "character": 10
       }
      }
     },
     {
      "uri": "${DIR}/main.nash",
      "range": {
       "start": {
        "line": 2,
        "character": 19
       }
      }
     },
     {
      "uri": "${DIR}/unopened.nash",
      "range": {
       "start": {
        "line": 1,
        "character": 5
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
""")

p.new_file("tests/lsp/17_rename.json",
           "LSP scenario: prepareRename, cross-file rename (including unopened file), builtin/keyword rejection, and post-rename validity",
"""{
 "files": {
  "helper.nash": "proc twice*(n: int): int =\\n  n * 2\\n",
  "other.nash": "from helper import twice\\necho twice(7)\\n"
 },
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "rootUri": "${DIR}",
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
      "text": "import helper\\necho twice(4)\\necho len(\\"ab\\")\\n"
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
    "method": "textDocument/prepareRename",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 1,
      "character": 6
     }
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": {
     "range": {
      "start": {
       "line": 1,
       "character": 5
      },
      "end": {
       "line": 1,
       "character": 10
      }
     },
     "placeholder": "twice"
    }
   }
  },
  {
   "send": {
    "id": 11,
    "method": "textDocument/prepareRename",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 2,
      "character": 6
     }
    }
   }
  },
  {
   "expect": {
    "id": 11,
    "result": null
   }
  },
  {
   "send": {
    "id": 12,
    "method": "textDocument/rename",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 1,
      "character": 6
     },
     "newName": "while"
    }
   }
  },
  {
   "expect": {
    "id": 12,
    "error": {
     "code": -32602
    }
   }
  },
  {
   "send": {
    "id": 13,
    "method": "textDocument/rename",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 1,
      "character": 6
     },
     "newName": "doubled"
    }
   }
  },
  {
   "expect": {
    "id": 13,
    "result": {
     "changes": {
      "${DIR}/helper.nash": [
       {
        "range": {
         "start": {
          "line": 0,
          "character": 5
         },
         "end": {
          "line": 0,
          "character": 10
         }
        },
        "newText": "doubled"
       }
      ],
      "${DIR}/main.nash": [
       {
        "range": {
         "start": {
          "line": 1,
          "character": 5
         },
         "end": {
          "line": 1,
          "character": 10
         }
        },
        "newText": "doubled"
       }
      ],
      "${DIR}/other.nash": [
       {
        "range": {
         "start": {
          "line": 0,
          "character": 19
         },
         "end": {
          "line": 0,
          "character": 24
         }
        },
        "newText": "doubled"
       },
       {
        "range": {
         "start": {
          "line": 1,
          "character": 5
         },
         "end": {
          "line": 1,
          "character": 10
         }
        },
        "newText": "doubled"
       }
      ]
     }
    }
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/helper.nash",
      "languageId": "nash",
      "version": 1,
      "text": "proc doubled*(n: int): int =\\n  n * 2\\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/helper.nash",
     "diagnostics": []
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/main.nash"
    }
   }
  },
  {
   "send": {
    "method": "textDocument/didChange",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash",
      "version": 2
     },
     "contentChanges": [
      {
       "text": "import helper\\necho doubled(4)\\necho len(\\"ab\\")\\n"
      }
     ]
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

p.new_file("tests/lsp/18_workspace_calls.json",
           "LSP scenario: workspace/symbol and callHierarchy (prepare, incomingCalls, outgoingCalls) across files",
"""{
 "files": {
  "helper.nash": "proc leaf*(x: int): int =\\n  x + 1\\nproc mid*(x: int): int =\\n  leaf(x) + leaf(x * 2)\\n"
 },
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "rootUri": "${DIR}",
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
      "text": "import helper\\nproc top(): int =\\n  mid(3)\\necho top()\\n"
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
    "method": "workspace/symbol",
    "params": {
     "query": "lf"
    }
   }
  },
  {
   "expect": {
    "id": 10,
    "result": [
     {
      "name": "leaf",
      "kind": 12,
      "location": {
       "uri": "${DIR}/helper.nash"
      }
     }
    ]
   }
  },
  {
   "send": {
    "id": 11,
    "method": "textDocument/prepareCallHierarchy",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "position": {
      "line": 2,
      "character": 3
     }
    }
   }
  },
  {
   "expect": {
    "id": 11,
    "result": [
     {
      "name": "mid",
      "kind": 12,
      "uri": "${DIR}/helper.nash",
      "selectionRange": {
       "start": {
        "line": 2,
        "character": 5
       },
       "end": {
        "line": 2,
        "character": 8
       }
      }
     }
    ]
   }
  },
  {
   "send": {
    "id": 12,
    "method": "callHierarchy/incomingCalls",
    "params": {
     "item": {
      "name": "mid",
      "kind": 12,
      "uri": "${DIR}/helper.nash",
      "range": {
       "start": {
        "line": 2,
        "character": 0
       },
       "end": {
        "line": 3,
        "character": 23
       }
      },
      "selectionRange": {
       "start": {
        "line": 2,
        "character": 5
       },
       "end": {
        "line": 2,
        "character": 8
       }
      },
      "data": {
       "file": "",
       "sLine": 0
      }
     }
    }
   }
  },
  {
   "expect": {
    "id": 12,
    "result": []
   }
  },
  {
   "send": {
    "id": 13,
    "method": "callHierarchy/incomingCalls",
    "params": {
     "item": {
      "name": "mid",
      "kind": 12,
      "uri": "${DIR}/helper.nash",
      "range": {
       "start": {
        "line": 2,
        "character": 5
       },
       "end": {
        "line": 2,
        "character": 8
       }
      },
      "selectionRange": {
       "start": {
        "line": 2,
        "character": 5
       },
       "end": {
        "line": 2,
        "character": 8
       }
      }
     }
    }
   }
  },
  {
   "expect": {
    "id": 13,
    "result": [
     {
      "from": {
       "name": "top",
       "uri": "${DIR}/main.nash"
      },
      "fromRanges": [
       {
        "start": {
         "line": 2,
         "character": 2
        },
        "end": {
         "line": 2,
         "character": 5
        }
       }
      ]
     }
    ]
   }
  },
  {
   "send": {
    "id": 14,
    "method": "callHierarchy/outgoingCalls",
    "params": {
     "item": {
      "name": "mid",
      "kind": 12,
      "uri": "${DIR}/helper.nash",
      "range": {
       "start": {
        "line": 2,
        "character": 5
       },
       "end": {
        "line": 2,
        "character": 8
       }
      },
      "selectionRange": {
       "start": {
        "line": 2,
        "character": 5
       },
       "end": {
        "line": 2,
        "character": 8
       }
      }
     }
    }
   }
  },
  {
   "expect": {
    "id": 14,
    "result": [
     {
      "to": {
       "name": "leaf",
       "uri": "${DIR}/helper.nash"
      },
      "fromRanges": [
       {
        "start": {
         "line": 3,
         "character": 2
        },
        "end": {
         "line": 3,
         "character": 6
        }
       },
       {
        "start": {
         "line": 3,
         "character": 12
        },
        "end": {
         "line": 3,
         "character": 16
        }
       }
      ]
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

# ----------------------------------------------------------------------
# 8. Documentation updates (R8 / 14.4)
# ----------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "bump revision to 216",
"""**Revision 215** (2026-12-24). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.""",
"""**Revision 216** (2026-12-24). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.""")

p.edit("docs/roadmaps/28-lsp.md", "update status board and add 28.20 L5 notes",
"""| L4 | done (rev 214, confirmed rev 215) | 3347320 | 28.19; editors not reported |
| L5 – L8 | not started | | |""",
"""| L4 | done (rev 214, confirmed rev 215) | 3347320 | 28.19; editors not reported |
| L5 | delivered (rev 216, not yet run) | not reported | 28.20 |
| L6 – L8 | not started | | |""")

p.edit("docs/roadmaps/28-lsp.md", "append section 28.20 L5 notes",
"""* Gaps: the body of a generic proc is not checked without an instance, so its locals are missing; `result` is not
  offered as a local; a multi-line string around the cursor is not detected; templates have no signature help.

## 28.11 Questions for the maintainer (unanswered = default)""",
"""* Gaps: the body of a generic proc is not checked without an instance, so its locals are missing; `result` is not
  offered as a local; a multi-line string around the cursor is not detected; templates have no signature help.

## 28.20 L5 notes: references, rename, workspace symbols, call hierarchy (rev 216)

* `initialize` (24b) records workspace root directories from `workspaceFolders`, `rootUri` or `rootPath` (fallback:
  `getCurrentDir()`). Cross-file operations walk `.nash` files under those roots (`globList`, skipping hidden and
  symlinked directories) and combine them with open documents (`srv.docs` / `sourceOverlay`).
* `SemIndex` (08) now records `SemRef`s for every file checked in an analysis (`file`, `isWrite`, `inProc`), while
  `lspRefAt` and `documentHighlight` filter to `index.file`. Speculative overload and template probes (10) temporarily
  suspend `semIndex` so failed candidates never pollute references, and `instantiateGenericProc` suspends it so an
  instantiated copy does not overwrite the generic template's declaration.
* Cross-file symbol identity matches by canonical declaration `(file, span)` (`LspSymId`) because global slot numbers
  differ across independent `TypeChecker` runs.
* Supported requests: `textDocument/documentHighlight` (Read=2, Write=3 for declarations, assignment targets, `mitems`
  containers and `var` call arguments), `textDocument/references` (`includeDeclaration`), `textDocument/prepareRename`
  and `textDocument/rename` (rejects builtins, modules, tuple fields, keywords and invalid identifiers),
  `workspace/symbol` (case-insensitive subsequence match without type-checking unopened files), and
  `textDocument/prepareCallHierarchy` / `callHierarchy/incomingCalls` / `callHierarchy/outgoingCalls`.
* Gaps: uninstantiated generic bodies and template bodies have no semantic references; top-level calls outside any proc
  have no caller item in `incomingCalls`; renaming a module file itself is not supported. Scenarios 16-18.

## 28.11 Questions for the maintainer (unanswered = default)""")

p.edit("docs/HISTORY.md", "append rev 216 entry",
"""- **Rev 215** (2026-12-24) `docs-lsp-4-close` (docs only): L4 (rev 214) green: 643 tests, 34 REPL tests, 15 LSP
  scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync; binary 3347320 bytes.""",
"""- **Rev 215** (2026-12-24) `docs-lsp-4-close` (docs only): L4 (rev 214) green: 643 tests, 34 REPL tests, 15 LSP
  scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync; binary 3347320 bytes.
- **Rev 216** (2026-12-24) `lsp-5-references` (roadmap 28, L5, base `7b8119f`/`ec16d05`; NOT yet run by the maintainer):
  workspace root discovery in `initialize`, cross-file `references`, `documentHighlight`, `prepareRename`, `rename`,
  `workspace/symbol`, and `callHierarchy` (`prepareCallHierarchy`, `incomingCalls`, `outgoingCalls`) (28.20); scenarios
  16-18.""")

p.run()
