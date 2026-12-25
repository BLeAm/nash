# ==============================================================================
# 24b. Language server: framing, JSON-RPC, lifecycle, dispatch (roadmap 28)
# ==============================================================================
# INVARIANT: the server never creates a VM, and stdout carries protocol messages only (28.4).
type
  LspDoc = object
    path: string          # "" when the URI is not a file: URI
    text: string
    deps: seq[string]     # files its last analysis read
    index: SemIndex       # of the last analysis

  LspServer = object
    output: File
    docs: Table[string, LspDoc]     # by URI
    roots: seq[string]              # workspace root directories from initialize
    dirty: seq[string]              # URIs to analyse once no more input is waiting
    utf8: bool                      # negotiated position encoding, else UTF-16
    initialized, shuttingDown, done: bool

const LspMaxMessage = 64 * 1024 * 1024

# CONTRACT(24d->24b): the order of these two lists is the legend announced by `initialize`.
const
  LspTokenTypes = ["namespace", "type", "enum", "struct", "parameter", "variable", "property", "enumMember",
                   "function", "macro"]
  LspTokenModifiers = ["declaration", "readonly", "defaultLibrary"]

proc lspDiagnostics(path, text: string, utf8: bool, index: SemIndex = nil): JsonNode   # 24c
proc lspFeature(index: SemIndex, meth: string, params: JsonNode, utf8: bool): (bool, JsonNode)   # 24d
proc lspAssist(path, text: string, last: SemIndex, meth: string, params: JsonNode, utf8: bool): JsonNode   # 24d
proc lspResolve(item: JsonNode): JsonNode   # 24d
proc lspFormatting(path, text, meth: string, params: JsonNode, utf8: bool): JsonNode   # 24d
proc lspWorkspaceFeature(roots: seq[string], docs: Table[string, LspDoc], meth: string,
                         params: JsonNode, utf8: bool): (bool, int, string, JsonNode)   # 24d

proc lspReadMessage(body: var string): bool =
  var length = -1
  var line = ""
  while true:
    if not stdin.readLine(line): return false
    if line.len == 0:
      if length >= 0: break
      continue
    let colon = line.find(':')
    if colon > 0 and cmpIgnoreCase(line[0 ..< colon].strip(), "Content-Length") == 0:
      try: length = parseInt(line[colon + 1 .. ^1].strip())
      except ValueError: length = -1
  if length > LspMaxMessage: return false
  body = newString(length)
  var got = 0
  while got < length:
    let n = stdin.readBuffer(addr body[got], length - got)
    if n <= 0: return false
    got += n
  true

proc lspSend(srv: LspServer, msg: JsonNode) =
  let body = jsonNodeToStr(msg)
  srv.output.write("Content-Length: " & $body.len & "\r\n\r\n")
  srv.output.write(body)
  srv.output.flushFile()

proc lspReply(srv: LspServer, id, value: JsonNode) =
  srv.lspSend(%*{"jsonrpc": "2.0", "id": id, "result": value})

proc lspError(srv: LspServer, id: JsonNode, code: int, message: string) =
  srv.lspSend(%*{"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}})

proc lspUriToPath(uri: string): string =
  if not uri.startsWith("file://"): return ""
  var rest = uri[7 .. ^1]
  let slash = rest.find('/')
  if slash < 0: return ""
  rest = rest[slash .. ^1]
  var i = 0
  while i < rest.len:
    if rest[i] == '%' and i + 2 < rest.len and rest[i + 1] in HexDigits and rest[i + 2] in HexDigits:
      result.add(chr(parseHexInt(rest[i + 1 .. i + 2])))
      i += 3
    else:
      result.add(rest[i])
      inc i
  when defined(windows):
    if result.len > 2 and result[0] == '/' and result[2] == ':': result = result[1 .. ^1]

proc lspPublish(srv: LspServer, uri: string, diagnostics: JsonNode) =
  srv.lspSend(%*{"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics",
                 "params": {"uri": uri, "diagnostics": diagnostics}})

proc lspAnalyze(srv: var LspServer, uri: string) =
  if not srv.docs.hasKey(uri): return
  let doc = srv.docs[uri]
  sourceReads.setLen(0)
  let index = SemIndex()
  let diagnostics = lspDiagnostics(doc.path, doc.text, srv.utf8, index)
  srv.docs[uri].index = index
  srv.docs[uri].deps = sourceReads
  srv.lspPublish(uri, diagnostics)

proc lspKey(path: string): string = normalizedPath(absolutePath(path))

proc lspMark(srv: var LspServer, uri: string) =
  if uri notin srv.dirty: srv.dirty.add(uri)

# Marks the other open documents whose last analysis read `path`.
proc lspMarkDependents(srv: var LspServer, uri, path: string) =
  if path.len == 0: return
  let key = lspKey(path)
  var found: seq[string]
  for other, doc in srv.docs:
    if other != uri and key in doc.deps: found.add(other)
  for other in found: srv.lspMark(other)

proc lspSetText(srv: var LspServer, uri, text: string) =
  srv.docs[uri].text = text
  let path = srv.docs[uri].path
  if path.len > 0: sourceOverlay[lspKey(path)] = text
  srv.lspMark(uri)
  srv.lspMarkDependents(uri, path)

proc lspFlush(srv: var LspServer) =
  if srv.dirty.len == 0: return
  let pending = srv.dirty
  srv.dirty = @[]
  for uri in pending: srv.lspAnalyze(uri)
  # the checker leaves reference cycles (scope <-> module); collect them now so memory does not pile up
  when declared(GC_fullCollect): GC_fullCollect()

proc lspNotification(srv: var LspServer, meth: string, params: JsonNode) =
  if meth == "exit":
    srv.done = true
    return
  if not srv.initialized or srv.shuttingDown: return
  let uri = params{"textDocument"}{"uri"}.getStr("")
  if uri.len == 0: return
  case meth
  of "textDocument/didOpen":
    srv.docs[uri] = LspDoc(path: lspUriToPath(uri))
    srv.lspSetText(uri, params{"textDocument"}{"text"}.getStr(""))
  of "textDocument/didChange":
    # full sync: the last change holds the whole document
    let changes = params{"contentChanges"}.getElems()
    if changes.len > 0 and srv.docs.hasKey(uri):
      srv.lspSetText(uri, changes[^1]{"text"}.getStr(""))
  of "textDocument/didSave":
    if srv.docs.hasKey(uri):
      srv.lspMark(uri)         # files it imports may have changed on disk
      srv.lspMarkDependents(uri, srv.docs[uri].path)
  of "textDocument/didClose":
    let path = if srv.docs.hasKey(uri): srv.docs[uri].path else: ""
    if path.len > 0: sourceOverlay.del(lspKey(path))
    srv.docs.del(uri)
    let at = srv.dirty.find(uri)
    if at >= 0: srv.dirty.delete(at)
    srv.lspPublish(uri, newJArray())
    srv.lspMarkDependents(uri, path)
  else: discard

proc lspRequest(srv: var LspServer, id: JsonNode, meth: string, params: JsonNode) =
  if srv.shuttingDown:
    srv.lspError(id, -32600, "Server is shutting down")
  elif meth == "initialize":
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
        "documentLinkProvider": {"resolveProvider": false},
        "semanticTokensProvider": {"legend": {"tokenTypes": LspTokenTypes, "tokenModifiers": LspTokenModifiers},
                                   "full": true, "range": true},
        "foldingRangeProvider": true,
        "selectionRangeProvider": true,
        "inlayHintProvider": true,
        "codeActionProvider": {"codeActionKinds": ["quickfix"]},
        "documentFormattingProvider": true,
        "documentRangeFormattingProvider": true,
        "documentOnTypeFormattingProvider": {"firstTriggerCharacter": "\n"}},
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
  elif meth in ["textDocument/formatting", "textDocument/rangeFormatting", "textDocument/onTypeFormatting"]:
    let uri = params{"textDocument"}{"uri"}.getStr("")
    if not srv.docs.hasKey(uri):
      srv.lspReply(id, newJArray())
      return
    let doc = srv.docs[uri]
    srv.lspReply(id, lspFormatting(doc.path, doc.text, meth, params, srv.utf8))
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
    else: srv.lspError(id, -32601, "Method not found: " & meth)

proc lspHandle(srv: var LspServer, body: string) =
  var msg: JsonNode
  try:
    msg = parseJsonFast(body, 0)
  except CatchableError as ex:
    srv.lspError(newJNull(), -32700, ex.msg)
    return
  if msg.kind != JObject:
    srv.lspError(newJNull(), -32600, "Invalid request")
    return
  let meth = msg{"method"}.getStr("")
  if meth.len == 0: return         # a response from the client
  let id = msg{"id"}
  let params = msg{"params"}
  if id.isNil:
    srv.lspNotification(meth, params)
  else:
    srv.lspFlush()
    try:
      srv.lspRequest(id, meth, params)
    except CatchableError as ex:
      srv.lspError(id, -32603, ex.msg)

when defined(posix):
  proc lspSetVBuf(f: File, buf: pointer, mode: cint, size: csize_t): cint {.importc: "setvbuf", header: "<stdio.h>".}
  var lspUnbuffered {.importc: "_IONBF", header: "<stdio.h>".}: cint

# True when the client has already sent more. stdin is unbuffered, so nothing hides in a stdio buffer.
proc lspInputPending(): bool =
  when defined(posix):
    var fds = posix.TPollfd(fd: 0, events: posix.POLLIN)
    posix.poll(addr fds, posix.Tnfds(1), 0) > 0
  else:
    false

proc lspMain(): int =
  var srv = LspServer(output: stdout)
  shellCompletionAllowed = false   # completion must never start bash
  when defined(posix):
    # anything else that writes to fd 1 goes to stderr and cannot break the protocol
    discard lspSetVBuf(stdin, nil, lspUnbuffered, 0)
    let fd = posix.dup(1)
    var private: File
    if fd >= 0 and open(private, FileHandle(fd), fmWrite):
      srv.output = private
      discard posix.dup2(2, 1)
  var body = ""
  while not srv.done and lspReadMessage(body):
    try:
      srv.lspHandle(body)
      if not lspInputPending(): srv.lspFlush()
    except Exception as ex:          # one bad message must not end the server
      stderr.writeLine("nash --lsp: " & $ex.name & ": " & ex.msg)
  if srv.shuttingDown: 0 else: 1
