#!/usr/bin/env python3
"""
Roadmap 28, round L1 (lsp-1-server): `nash --lsp`, VSCode and Neovim clients, test runner.
Base: branch dev-lsp, 0ee5874. The ned client is NOT part of this patch.
Run from the repository root:  python3 tools/patch_lsp_1_server.py [--dry-run | --revert]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-lsp-1-server", title="language server L1")

p.edit('nash.nim', 'include the server',
r'''include "src/24_repl_loop.nim"
''',
r'''include "src/24_repl_loop.nim"
include "src/24b_lsp_rpc.nim"
include "src/24c_lsp_analysis.nim"
''')

p.edit('src/25_cli_main.nim', 'usage',
r'''  echo "  nash -                     read a script from stdin"
''',
r'''  echo "  nash -                     read a script from stdin"
  echo "  nash --lsp                 language server over stdio (for editors)"
''')

p.edit('src/25_cli_main.nim', '--lsp',
r'''  of "-h", "--help":
''',
r'''  of "--lsp":
    quit(lspMain())     # further arguments such as --stdio are ignored
  of "-h", "--help":
''')

p.edit('tools/check_sync.py', 'check 10: editor keywords',
r'''    repl_problems, repl_notes = repl_list_problems(lex_words, docs, comp, read("src/07_parser.nim"))
''',
r'''    # 10: the editor grammars (tools/gen_editor_keywords.py writes them)
    keywords = set(re.findall(r'"([^"]+)"', m2.group(1))) if m2 else set()
    for path, pat, sep in (("editors/vscode/syntaxes/nash.tmLanguage.json", r"\\\\b\(\?:([A-Za-z_|]+)\)\\\\b", "|"),
                           ("editors/neovim/syntax/nash.vim", r"(?m)^syn keyword nashKeyword (.*)$", " ")):
        found = re.search(pat, read(path))
        if not found or set(found.group(1).split(sep)) != keywords:
            problems.append("%s: keywords differ from nashKeywordList (run tools/gen_editor_keywords.py)" % path)

    repl_problems, repl_notes = repl_list_problems(lex_words, docs, comp, read("src/07_parser.nim"))
''')

p.edit('ARCHITECTURE.md', 'file list',
r'''src/25_cli_main.nim           # command line entry point
''',
r'''src/24b_lsp_rpc.nim           # language server: JSON-RPC, lifecycle     (roadmap 28)
src/24c_lsp_analysis.nim      # language server: check a document, positions
src/25_cli_main.nim           # command line entry point
''')

p.edit('docs/roadmaps/28-lsp.md', 'status board',
r'''| L1 – L8 | not started | | |
''',
r'''| L1 | delivered, not run; ned client missing | | 28.14 |
| L2 – L8 | not started | | |
''')

p.edit('docs/roadmaps/28-lsp.md', 'L1 notes',
r'''## 28.11 Questions for the maintainer (unanswered = default)
''',
r'''## 28.14 L1 notes: server

* 24b: framing, lifecycle, full document sync. 24c: checks a document as `checkScript` does (16). On POSIX fd 1 is
  redirected to stderr and the protocol uses a private copy of it.
* One diagnostic: the first error. An error in an imported file is shown on the `import` line. An error without a
  span (most type errors) marks its whole line.
* `editors/vscode`, `editors/neovim`; keyword lists come from `tools/gen_editor_keywords.py` (check 10 of
  `check_sync.py`). Tests: `tools/run_lsp_tests.py`, `tests/lsp/*.json`.
* Open: the ned client (needs the `dart` plugin of ned), which requests ned supports, binary size.
  `shellCompletionAllowed` is not set yet (no completion before L4).

## 28.11 Questions for the maintainer (unanswered = default)
''')

p.new_file('editors/neovim/ftdetect/nash.lua', 'new',
r'''vim.filetype.add({ extension = { nash = "nash", nsh = "nash" } })
''')

p.new_file('editors/neovim/plugin/nash.lua', 'new',
r'''-- Neovim 0.8+. Set vim.g.nash_path when `nash` is not on $PATH.
vim.api.nvim_create_autocmd("FileType", {
  pattern = "nash",
  callback = function(args)
    local cmd = vim.g.nash_path or "nash"
    if vim.fn.executable(cmd) == 0 then
      vim.notify_once("nash: '" .. cmd .. "' not found, no language server", vim.log.levels.WARN)
      return
    end
    local file = vim.api.nvim_buf_get_name(args.buf)
    vim.lsp.start(
      { name = "nash", cmd = { cmd, "--lsp" }, root_dir = vim.fn.fnamemodify(file, ":p:h") },
      { bufnr = args.buf }
    )
  end,
})
''')

p.new_file('editors/neovim/syntax/nash.vim', 'new',
r'''if exists("b:current_syntax") | finish | endif
syn keyword nashKeyword KEYWORDS_NOT_GENERATED
syn match nashComment "#.*$"
syn region nashString start=+"+ skip=+\\.+ end=+"+ oneline
syn match nashNumber "\<\d[0-9_]*\(\.\d\+\)\?\>"
hi def link nashKeyword Keyword
hi def link nashComment Comment
hi def link nashString String
hi def link nashNumber Number
let b:current_syntax = "nash"
''')

p.new_file('editors/vscode/extension.js', 'new',
r'''const vscode = require("vscode");
const { LanguageClient } = require("vscode-languageclient/node");

let client;

function activate() {
  const command = vscode.workspace.getConfiguration("nash").get("path", "nash");
  client = new LanguageClient(
    "nash",
    "Nash",
    { command, args: ["--lsp"] },
    { documentSelector: [{ language: "nash" }] }
  );
  client.start().catch((e) => vscode.window.showErrorMessage(`Nash: cannot start '${command} --lsp': ${e.message}`));
}

function deactivate() {
  return client && client.stop();
}

module.exports = { activate, deactivate };
''')

p.new_file('editors/vscode/language-configuration.json', 'new',
r'''{
  "comments": { "lineComment": "#" },
  "brackets": [["{", "}"], ["[", "]"], ["(", ")"]],
  "autoClosingPairs": [["{", "}"], ["[", "]"], ["(", ")"], ["\"", "\""]],
  "surroundingPairs": [["{", "}"], ["[", "]"], ["(", ")"], ["\"", "\""]]
}
''')

p.new_file('editors/vscode/package.json', 'new',
r'''{
  "name": "nash",
  "displayName": "Nash",
  "description": "Nash language support through nash --lsp",
  "version": "0.1.0",
  "publisher": "nash",
  "engines": { "vscode": "^1.82.0" },
  "main": "./extension.js",
  "activationEvents": [],
  "contributes": {
    "languages": [
      { "id": "nash", "aliases": ["Nash"], "extensions": [".nash", ".nsh"], "configuration": "./language-configuration.json" }
    ],
    "grammars": [
      { "language": "nash", "scopeName": "source.nash", "path": "./syntaxes/nash.tmLanguage.json" }
    ],
    "configuration": {
      "title": "Nash",
      "properties": {
        "nash.path": { "type": "string", "default": "nash", "description": "Path of the nash binary" }
      }
    }
  },
  "dependencies": { "vscode-languageclient": "^9.0.1" }
}
''')

p.new_file('editors/vscode/syntaxes/nash.tmLanguage.json', 'new',
r'''{
  "scopeName": "source.nash",
  "patterns": [
    { "name": "comment.line.number-sign.nash", "match": "#.*$" },
    { "name": "string.quoted.double.nash", "begin": "\"", "end": "\"|$", "patterns": [{ "name": "constant.character.escape.nash", "match": "\\\\." }] },
    { "name": "constant.numeric.nash", "match": "\\b[0-9][0-9_]*(\\.[0-9]+)?\\b" },
    { "name": "keyword.control.nash", "match": "\\b(?:KEYWORDS_NOT_GENERATED)\\b" }
  ]
}
''')

p.new_file('src/24b_lsp_rpc.nim', 'new',
r'''# ==============================================================================
# 24b. Language server: framing, JSON-RPC, lifecycle, dispatch (roadmap 28)
# ==============================================================================
# INVARIANT: the server never creates a VM, and stdout carries protocol messages only (28.4).
type
  LspDoc = object
    path: string          # "" when the URI is not a file: URI
    text: string

  LspServer = object
    output: File
    docs: Table[string, LspDoc]     # by URI
    utf8: bool                      # negotiated position encoding, else UTF-16
    initialized, shuttingDown, done: bool

const LspMaxMessage = 64 * 1024 * 1024

proc lspDiagnostics(path, text: string, utf8: bool): JsonNode   # 24c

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

proc lspAnalyze(srv: LspServer, uri: string) =
  if not srv.docs.hasKey(uri): return
  let doc = srv.docs[uri]
  srv.lspPublish(uri, lspDiagnostics(doc.path, doc.text, srv.utf8))

proc lspNotification(srv: var LspServer, meth: string, params: JsonNode) =
  if meth == "exit":
    srv.done = true
    return
  if not srv.initialized or srv.shuttingDown: return
  let uri = params{"textDocument"}{"uri"}.getStr("")
  if uri.len == 0: return
  case meth
  of "textDocument/didOpen":
    srv.docs[uri] = LspDoc(path: lspUriToPath(uri), text: params{"textDocument"}{"text"}.getStr(""))
    srv.lspAnalyze(uri)
  of "textDocument/didChange":
    # full sync: the last change holds the whole document
    let changes = params{"contentChanges"}.getElems()
    if changes.len > 0 and srv.docs.hasKey(uri):
      srv.docs[uri].text = changes[^1]{"text"}.getStr("")
      srv.lspAnalyze(uri)
  of "textDocument/didSave":
    srv.lspAnalyze(uri)        # files it imports may have changed on disk
  of "textDocument/didClose":
    srv.docs.del(uri)
    srv.lspPublish(uri, newJArray())
  else: discard

proc lspRequest(srv: var LspServer, id: JsonNode, meth: string, params: JsonNode) =
  if srv.shuttingDown:
    srv.lspError(id, -32600, "Server is shutting down")
  elif meth == "initialize":
    for enc in params{"capabilities"}{"general"}{"positionEncodings"}.getElems():
      if enc.getStr("") == "utf-8": srv.utf8 = true
    srv.initialized = true
    srv.lspReply(id, %*{
      "capabilities": {
        "positionEncoding": (if srv.utf8: "utf-8" else: "utf-16"),
        "textDocumentSync": {"openClose": true, "change": 1, "save": true}},
      "serverInfo": {"name": "nash", "version": NashVersion}})
  elif not srv.initialized:
    srv.lspError(id, -32002, "Server not initialized")
  elif meth == "shutdown":
    srv.shuttingDown = true
    srv.lspReply(id, newJNull())
  else:
    srv.lspError(id, -32601, "Method not found: " & meth)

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
    try:
      srv.lspRequest(id, meth, params)
    except CatchableError as ex:
      srv.lspError(id, -32603, ex.msg)

proc lspMain(): int =
  var srv = LspServer(output: stdout)
  when defined(posix):
    # anything else that writes to fd 1 goes to stderr and cannot break the protocol
    let fd = posix.dup(1)
    var private: File
    if fd >= 0 and open(private, FileHandle(fd), fmWrite):
      srv.output = private
      discard posix.dup2(2, 1)
  var body = ""
  while not srv.done and lspReadMessage(body):
    try:
      srv.lspHandle(body)
    except Exception as ex:          # one bad message must not end the server
      stderr.writeLine("nash --lsp: " & $ex.name & ": " & ex.msg)
  if srv.shuttingDown: 0 else: 1
''')

p.new_file('src/24c_lsp_analysis.nim', 'new',
r'''# ==============================================================================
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

# CONTRACT(24c->16): the checker is set up as in `checkScript`.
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

proc lspDiagnostic(range: JsonNode, message: string): JsonNode =
  %*{"range": range, "severity": 1, "source": "nash", "message": message}

# L1: the first error only (L2 adds recovery).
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
''')

p.new_file('tests/lsp/01_lifecycle.json', 'new',
r'''{
 "steps": [
  {
   "send": {
    "id": 5,
    "method": "textDocument/hover",
    "params": {}
   }
  },
  {
   "expect": {
    "id": 5,
    "error": {
     "code": -32002
    }
   }
  },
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
      "positionEncoding": "utf-16"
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
    "id": "a",
    "method": "nash/unknown",
    "params": {}
   }
  },
  {
   "expect": {
    "id": "a",
    "error": {
     "code": -32601
    }
   }
  },
  {
   "raw": "{not json"
  },
  {
   "expect": {
    "id": null,
    "error": {
     "code": -32700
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

p.new_file('tests/lsp/02_exit_without_shutdown.json', 'new',
r'''{
 "exit": 1,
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
      "positionEncoding": "utf-16"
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
    "method": "exit"
   }
  }
 ]
}
''')

p.new_file('tests/lsp/03_sync.json', 'new',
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
      "positionEncoding": "utf-16"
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
      "text": "type Color = enum\n  red, green\nlet c = red\necho c\n"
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
    "method": "textDocument/didChange",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash",
      "version": 2
     },
     "contentChanges": [
      {
       "text": "type Color = enum\n  red, green\nlet c = red\necho c\nlet x: int = \"a\"\n"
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
     "diagnostics": [
      {
       "range": {
        "start": {
         "line": 4,
         "character": 0
        },
        "end": {
         "line": 4,
         "character": 16
        }
       },
       "severity": 1,
       "message": {
        "$contains": "TypeError"
       }
      }
     ]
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
       "text": "type Color = enum\n  red, green\nlet c = red\necho c\n"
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
    "method": "textDocument/didClose",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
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

p.new_file('tests/lsp/04_utf16_thai.json', 'new',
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
      "positionEncoding": "utf-16"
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
      "text": "let s = \"ไทย\" )\n"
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
       "range": {
        "start": {
         "line": 0,
         "character": 14
        },
        "end": {
         "line": 0,
         "character": 15
        }
       },
       "severity": 1,
       "message": {
        "$contains": "ParseError"
       }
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

p.new_file('tests/lsp/05_utf8_thai.json', 'new',
r'''{
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "capabilities": {
      "general": {
       "positionEncodings": [
        "utf-8",
        "utf-16"
       ]
      }
     }
    }
   }
  },
  {
   "expect": {
    "id": 1,
    "result": {
     "capabilities": {
      "positionEncoding": "utf-8"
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
      "text": "let s = \"ไทย\" )\n"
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
       "range": {
        "start": {
         "line": 0,
         "character": 20
        },
        "end": {
         "line": 0,
         "character": 21
        }
       },
       "severity": 1,
       "message": {
        "$contains": "ParseError"
       }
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

p.new_file('tests/lsp/06_utf16_surrogate_crlf.json', 'new',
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
      "positionEncoding": "utf-16"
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
      "text": "echo 1\r\nlet s = \"😀\" )\r\n"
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
       "range": {
        "start": {
         "line": 1,
         "character": 13
        },
        "end": {
         "line": 1,
         "character": 14
        }
       },
       "severity": 1,
       "message": {
        "$contains": "ParseError"
       }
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

p.new_file('tests/lsp/07_error_in_import.json', 'new',
r'''{
 "files": {
  "broken.nash": "let y: int = \"b\"\n"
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
      "positionEncoding": "utf-16"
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
      "text": "echo 1\nimport broken\n"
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
       "range": {
        "start": {
         "line": 1,
         "character": 0
        },
        "end": {
         "line": 1,
         "character": 13
        }
       },
       "severity": 1,
       "message": {
        "$contains": "broken.nash"
       }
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

p.new_file('tools/gen_editor_keywords.py', 'new',
r'''#!/usr/bin/env python3
"""Copy nashKeywordList (src/06_lexer.nim) into the editor grammars. Run from the repository root."""
import re
import sys

LEXER = "src/06_lexer.nim"
TARGETS = [  # (file, pattern whose group 2 is the keyword list, separator)
    ("editors/vscode/syntaxes/nash.tmLanguage.json", r'(\\\\b\(\?:)([A-Za-z_|]+)(\)\\\\b)', "|"),
    ("editors/neovim/syntax/nash.vim", r'(?m)^(syn keyword nashKeyword )(.*)()$', " "),
]


def lexer_keywords():
    with open(LEXER, encoding="utf-8") as f:
        m = re.search(r"const nashKeywordList = \[(.*?)\]", f.read(), re.S)
    if not m:
        sys.exit("nashKeywordList not found in " + LEXER)
    return re.findall(r'"([^"]+)"', m.group(1))


def main():
    words = lexer_keywords()
    for path, pat, sep in TARGETS:
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        new, n = re.subn(pat, lambda m: m.group(1) + sep.join(words) + m.group(3), text)
        if n != 1:
            sys.exit("%s: keyword line matched %d times" % (path, n))
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new)
        print("%s: %d keywords" % (path, len(words)))


if __name__ == "__main__":
    main()
''')

p.new_file('tools/run_lsp_tests.py', 'new',
r'''#!/usr/bin/env python3
"""
Language server tests (roadmap 28.7).  python3 tools/run_lsp_tests.py --nash <binary> [filter]

A scenario is tests/lsp/*.json:
  {"files": {"name": "content"},          optional, written to a temporary directory
   "steps": [{"send": {...}},             a JSON-RPC message ("jsonrpc" is added)
             {"raw": "text"},             a message body sent as it is
             {"expect": {...}}],          the next message of the server must contain this
   "exit": 0}                             expected exit status (default 0)
Objects match as subsets, arrays need the same length, {"$contains": "x"} matches a string holding x.
${DIR} in any string is the URI of the temporary directory.
"""
import argparse
import glob
import json
import os
import pathlib
import queue
import subprocess
import sys
import tempfile
import threading

TIMEOUT = 10


def subst(v, d):
    if isinstance(v, str):
        return v.replace("${DIR}", d)
    if isinstance(v, list):
        return [subst(x, d) for x in v]
    if isinstance(v, dict):
        return {k: subst(x, d) for k, x in v.items()}
    return v


def matches(want, got):
    if isinstance(want, dict):
        if "$contains" in want:
            return isinstance(got, str) and want["$contains"] in got
        return isinstance(got, dict) and all(k in got and matches(v, got[k]) for k, v in want.items())
    if isinstance(want, list):
        return isinstance(got, list) and len(want) == len(got) and all(map(matches, want, got))
    return type(want) is type(got) and want == got


def reader(stream, out):
    while True:
        length = None
        while True:
            line = stream.readline()
            if not line:
                return out.put(None)
            if line == b"\r\n":
                break
            name, _, value = line.partition(b":")
            if name.lower() != b"content-length":
                return out.put({"not a protocol header": repr(line)})
            length = int(value)
        out.put(json.loads(stream.read(length).decode("utf-8")))


def run(nash, path):
    """Returns None on success, else a description of the failure."""
    with open(path, encoding="utf-8") as f:
        sc = json.load(f)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = os.path.realpath(tmp)
        for name, content in sc.get("files", {}).items():
            with open(os.path.join(tmp, name), "w", encoding="utf-8", newline="") as f:
                f.write(content)
        uri = pathlib.Path(tmp).as_uri()
        p = subprocess.Popen([nash, "--lsp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=tmp)
        out = queue.Queue()
        threading.Thread(target=reader, args=(p.stdout, out), daemon=True).start()
        try:
            for i, step in enumerate(sc["steps"], 1):
                if "expect" in step:
                    want = subst(step["expect"], uri)
                    try:
                        got = out.get(timeout=TIMEOUT)
                    except queue.Empty:
                        return "step %d: no answer" % i
                    if not matches(want, got):
                        return "step %d:\n  want %s\n  got  %s" % (
                            i, json.dumps(want, ensure_ascii=False), json.dumps(got, ensure_ascii=False))
                    continue
                if "raw" in step:
                    body = step["raw"]
                else:
                    body = json.dumps(subst(dict(step["send"], jsonrpc="2.0"), uri), ensure_ascii=False)
                data = body.encode("utf-8")
                p.stdin.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
                p.stdin.flush()
            p.stdin.close()
            code = p.wait(timeout=TIMEOUT)
            if code != sc.get("exit", 0):
                return "exit status %d, expected %d" % (code, sc.get("exit", 0))
            extra = out.get(timeout=TIMEOUT)
            if extra is not None:
                return "unexpected message: %s" % json.dumps(extra, ensure_ascii=False)
        except (BrokenPipeError, subprocess.TimeoutExpired, queue.Empty) as e:
            return "server %s" % type(e).__name__
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", required=True)
    ap.add_argument("filter", nargs="?", default="")
    args = ap.parse_args()
    nash = os.path.abspath(args.nash)
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests", "lsp")
    paths = [p for p in sorted(glob.glob(os.path.join(root, "*.json"))) if args.filter in os.path.basename(p)]
    failed = 0
    for path in paths:
        err = run(nash, path)
        if err:
            failed += 1
            print("FAIL %s: %s" % (os.path.basename(path), err))
    print("%d passed, %d failed" % (len(paths) - failed, failed))
    sys.exit(1 if failed or not paths else 0)


if __name__ == "__main__":
    main()
''')

p.run()
