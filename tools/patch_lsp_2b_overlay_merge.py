#!/usr/bin/env python3
"""
lsp-2b-overlay-merge (roadmap 28, L2b): imports see unsaved buffers, waiting changes are analysed once, and a
full collect follows each analysis. Run from the repository root, --dry-run first.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-lsp-2b-overlay-merge", title="LSP: unsaved imports, merged changes, collect",
          requires=["claude-lsp-2a-recovery"])

# base: branch dev-lsp, 0ee5874 + claude-lsp-2a-recovery

p.edit('src/11_typechecker_stmt.nim', 'overlay of unsaved buffers',
r"""# CONTRACT(11->importers): `import`, `include`, `export`""",
r"""# Roadmap 28 (L2): the language server puts its open documents here (24b), so that an import of a file with
# unsaved changes is checked as the editor shows it. Empty outside the server. Keys are normalised absolute paths.
var sourceOverlay: Table[string, string]
var sourceReads: seq[string]      # files read for imports since the server last cleared it

proc readSource(path: string): string =
  if path notin sourceReads: sourceReads.add(path)
  if path in sourceOverlay: sourceOverlay[path] else: readFile(path)

# CONTRACT(11->importers): `import`, `include`, `export`""")

p.edit('src/11_typechecker_stmt.nim', 'pre-scan reads through the overlay',
r"""        let sub = parseProgram(readFile(absPath), absPath)
""",
r"""        let sub = parseProgram(readSource(absPath), absPath)
""")

p.edit('src/11_typechecker_stmt.nim', 'include reads through the overlay',
r"""  let subStmts = parseProgram(readFile(absPath), absPath)
  tc.loadingStack.add(absPath)""",
r"""  let subStmts = parseProgram(readSource(absPath), absPath)
  tc.loadingStack.add(absPath)""")

p.edit('src/11_typechecker_stmt.nim', 'import reads through the overlay',
r"""        let subStmts = parseProgram(readFile(absPath), absPath)
        m.hasStarExports""",
r"""        let subStmts = parseProgram(readSource(absPath), absPath)
        m.hasStarExports""")

p.edit('src/24c_lsp_analysis.nim', 'cascade after a failed import',
r"""  for n in dropped:
    if""",
r"""  # "*": an import failed, so any name may be one it would have brought
  if "*" in dropped and ("Undeclared identifier '" in msg or "Unknown type '" in msg): return true
  for n in dropped:
    if""")

p.edit('src/24c_lsp_analysis.nim', 'a failed import',
r"""  of skTypeDecl: result = @[st.tdName.split('[')[0]]
""",
r"""  of skTypeDecl: result = @[st.tdName.split('[')[0]]
  of skImport: result = @["*"]
""")

p.edit('src/24b_lsp_rpc.nim', 'deps of a document',
r"""    text: string

  LspServer""",
r"""    text: string
    deps: seq[string]     # files its last analysis read

  LspServer""")

p.edit('src/24b_lsp_rpc.nim', 'pending documents',
r"""    utf8: bool                      # negotiated""",
r"""    dirty: seq[string]              # URIs to analyse once no more input is waiting
    utf8: bool                      # negotiated""")

p.edit('src/24b_lsp_rpc.nim', 'overlay, dependents, merged analysis',
r"""proc lspAnalyze(srv: LspServer, uri: string) =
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

""",
r"""proc lspAnalyze(srv: var LspServer, uri: string) =
  if not srv.docs.hasKey(uri): return
  let doc = srv.docs[uri]
  sourceReads.setLen(0)
  let diagnostics = lspDiagnostics(doc.path, doc.text, srv.utf8)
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

""")

p.edit('src/24b_lsp_rpc.nim', 'a request sees the diagnostics first',
r"""    try:
      srv.lspRequest(id, meth, params)""",
r"""    srv.lspFlush()
    try:
      srv.lspRequest(id, meth, params)""")

p.edit('src/24b_lsp_rpc.nim', 'input poll',
r"""proc lspMain(): int =
""",
r"""when defined(posix):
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
""")

p.edit('src/24b_lsp_rpc.nim', 'unbuffered stdin',
r"""    let fd = posix.dup(1)""",
r"""    discard lspSetVBuf(stdin, nil, lspUnbuffered, 0)
    let fd = posix.dup(1)""")

p.edit('src/24b_lsp_rpc.nim', 'analyse when idle',
r"""      srv.lspHandle(body)
    except Exception as ex:          # one bad message must not end the server
      stderr.writeLine("nash --lsp: " & $ex.name & ": " & ex.msg)
""",
r"""      srv.lspHandle(body)
      if not lspInputPending(): srv.lspFlush()
    except Exception as ex:          # one bad message must not end the server
      stderr.writeLine("nash --lsp: " & $ex.name & ": " & ex.msg)
""")

p.edit('tools/check_lsp_recovery.py', 'memory per kind of document, merging',
r"""def rss():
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

""",
r"""def rss():
    try:
        with open("/proc/%d/status" % srv.pid) as f:
            return next(int(s.split()[1]) for s in f if s.startswith("VmRSS:"))
    except OSError:
        return 0


# Memory may rise at first; after 500 changes it has to stay level for another 2000.
docs = {
    "plain": "echo 1\n",
    "type error": 'var a: int = "x"\n',
    "generic": "proc id[T](x: T): T = x\necho id(1)\n",
    "template": "template twice(x: untyped) =\n  x\n  x\ntwice:\n  echo 1\n",
}
for name, doc in docs.items():
    for _ in range(500):
        change(doc)
    seen = [rss()]
    for _ in range(4):
        for _ in range(500):
            change(doc)
        seen.append(rss())
    print("RSS (%s), every 500 changes, KB: %s" % (name, seen))
    if seen[-1] - seen[0] > 1024:
        failures += 1
        print("FAIL memory grows:", name)

# Changes that arrive together are analysed together.
many = b""
for i in range(20):
    body = json.dumps({"jsonrpc": "2.0", "method": "textDocument/didChange", "params": {
        "textDocument": {"uri": uri, "version": 100000 + i}, "contentChanges": [{"text": "echo %d\n" % i}]}}).encode()
    many += b"Content-Length: %d\r\n\r\n" % len(body) + body
srv.stdin.write(many)
srv.stdin.flush()
send({"id": 2, "method": "shutdown"})
published = 0
while recv().get("id") != 2:
    published += 1
if 1 <= published <= 2:
    print("ok   merged changes (%d answer(s) for 20)" % published)
else:
    failures += 1
    print("FAIL merged changes: %d answers for 20" % published)

""")

p.new_file('tests/lsp/08_unsaved_import.json', 'unsaved import', r"""{
 "files": {
  "helper.nash": "let y: int = 1\n"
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
      "text": "import helper\necho y\n"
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
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/helper.nash",
      "languageId": "nash",
      "version": 1,
      "text": "let y: int = 1\n"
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
      "uri": "${DIR}/helper.nash",
      "version": 2
     },
     "contentChanges": [
      {
       "text": "let y: int = \"b\"\n"
      }
     ]
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/helper.nash",
     "diagnostics": [
      {
       "range": {
        "start": {
         "line": 0
        }
       }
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
         "line": 0
        }
       }
      }
     ]
    }
   }
  },
  {
   "send": {
    "method": "textDocument/didClose",
    "params": {
     "textDocument": {
      "uri": "${DIR}/helper.nash"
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

p.new_file('tests/lsp/09_two_errors.json', 'two errors', r"""{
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
      "text": "var a: int = \"x\"\nvar b: string = 2\necho a\n"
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
         "line": 0
        }
       }
      },
      {
       "range": {
        "start": {
         "line": 1
        }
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
""")

p.edit('ARCHITECTURE.md', 'revision',
r"""**Revision 209** (2026-12-24)""",
r"""**Revision 210** (2026-12-24)""")

p.edit('docs/HISTORY.md', 'history',
r"""  diagnostics per document, parser state reset (28.15); test `tools/check_lsp_recovery.py`.
""",
r"""  diagnostics per document, parser state reset (28.15); test `tools/check_lsp_recovery.py`.
- **Rev 210** (2026-12-24) `lsp-2b-overlay-merge` (NOT yet run by the maintainer): rev 209 run by the maintainer: 643
  tests, 34 REPL tests, 7 LSP scenarios and `check_sync.py` green; the memory check of `check_lsp_recovery.py` failed
  (5504 -> 12304 KB over 1000 changes). Adds unsaved imports, merged changes, a full collect after each analysis
  (28.16); scenarios 08-09.
""")

p.edit('docs/roadmaps/28-lsp.md', 'status',
r"""| L2a | delivered (rev 209), not run yet | | 28.15 |
| L2b | not started: unsaved imports, message merging | | needs 24b |
""",
r"""| L2a | run (rev 209), memory check failed | | 28.15 |
| L2b | delivered (rev 210), not run yet | | 28.16 |
""")

p.edit('docs/roadmaps/28-lsp.md', 'notes',
r"""## 28.11 Questions for the maintainer""",
r"""## 28.16 L2b notes: unsaved imports, merging

* `sourceOverlay` (11) holds open documents; a change also re-analyses the open documents that read that file.
  A file that does not exist on disk yet is still `Module not found`.
* 24b analyses when `poll` shows no waiting input (POSIX; elsewhere after every message). stdin is unbuffered.
* Memory: cause not yet known. `GC_fullCollect` after each analysis rules out late cycle collection; the check
  prints a series per kind of document.

## 28.11 Questions for the maintainer""")

p.run()
