#!/usr/bin/env python3
"""Roadmap 28, L7b: LSP formatting, rangeFormatting, onTypeFormatting.

Base: dev-lsp be610c5 (L7a, rev 223).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("lsp-7b-format-lsp", title="LSP formatting requests (roadmap 28, L7b)")

p.edit('src/24b_lsp_rpc.nim', 'forward declaration',
r"""proc lspResolve(item: JsonNode): JsonNode   # 24d
""",
r"""proc lspResolve(item: JsonNode): JsonNode   # 24d
proc lspFormatting(path, text, meth: string, params: JsonNode, utf8: bool): JsonNode   # 24d
""")

p.edit('src/24b_lsp_rpc.nim', 'capabilities',
r"""        "codeActionProvider": {"codeActionKinds": ["quickfix"]}},
""",
r"""        "codeActionProvider": {"codeActionKinds": ["quickfix"]},
        "documentFormattingProvider": true,
        "documentRangeFormattingProvider": true,
        "documentOnTypeFormattingProvider": {"firstTriggerCharacter": "\n"}},
""")

p.edit('src/24b_lsp_rpc.nim', 'dispatch the formatting requests',
r"""    when declared(GC_fullCollect): GC_fullCollect()
  else:
    let (wKnown, errCode,""",
r"""    when declared(GC_fullCollect): GC_fullCollect()
  elif meth in ["textDocument/formatting", "textDocument/rangeFormatting", "textDocument/onTypeFormatting"]:
    let uri = params{"textDocument"}{"uri"}.getStr("")
    if not srv.docs.hasKey(uri):
      srv.lspReply(id, newJArray())
      return
    let doc = srv.docs[uri]
    srv.lspReply(id, lspFormatting(doc.path, doc.text, meth, params, srv.utf8))
    when declared(GC_fullCollect): GC_fullCollect()
  else:
    let (wKnown, errCode,""")

p.edit('src/24d_lsp_features.nim', 'formatting handlers',
r"""  else:
    return (false, 0, "", newJNull())
""",
r"""  else:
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
""")

p.edit('nash.nim', 'include 24e before the server',
r"""include "src/24_repl_loop.nim"
""",
r"""include "src/24_repl_loop.nim"
include "src/24e_format.nim"       # before 24b-24d: the server calls nfmFormat
""")

p.edit('nash.nim', 'drop the old include of 24e',
r"""include "src/24d_lsp_features.nim"
include "src/24e_format.nim"
""",
r"""include "src/24d_lsp_features.nim"
""")

p.new_file('tests/lsp/26_format_document.json', 'LSP scenario',
r"""{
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
      "documentFormattingProvider": true,
      "documentRangeFormattingProvider": true,
      "documentOnTypeFormattingProvider": {
       "firstTriggerCharacter": "\n"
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
      "text": "\n\nlet   x=1\n\n\n\nif x>0 :\n    echo( x )   \n\n\n"
     }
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
    "id": 2,
    "method": "textDocument/formatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     }
    }
   }
  },
  {
   "expect": {
    "id": 2,
    "result": [
     {
      "range": {
       "start": {
        "line": 0,
        "character": 0
       },
       "end": {
        "line": 2,
        "character": 0
       }
      },
      "newText": ""
     },
     {
      "range": {
       "start": {
        "line": 2,
        "character": 0
       },
       "end": {
        "line": 2,
        "character": 9
       }
      },
      "newText": "let x = 1"
     },
     {
      "range": {
       "start": {
        "line": 4,
        "character": 0
       },
       "end": {
        "line": 6,
        "character": 0
       }
      },
      "newText": ""
     },
     {
      "range": {
       "start": {
        "line": 6,
        "character": 0
       },
       "end": {
        "line": 6,
        "character": 8
       }
      },
      "newText": "if x > 0:"
     },
     {
      "range": {
       "start": {
        "line": 7,
        "character": 0
       },
       "end": {
        "line": 7,
        "character": 16
       }
      },
      "newText": "  echo(x)"
     },
     {
      "range": {
       "start": {
        "line": 8,
        "character": 0
       },
       "end": {
        "line": 10,
        "character": 0
       }
      },
      "newText": ""
     }
    ]
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/done.nash",
      "languageId": "nash",
      "version": 1,
      "text": "let x = 1\n\nif x > 0:\n  echo(x)\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/done.nash"
    }
   }
  },
  {
   "send": {
    "id": 3,
    "method": "textDocument/formatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/done.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     }
    }
   }
  },
  {
   "expect": {
    "id": 3,
    "result": []
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/noeol.nash",
      "languageId": "nash",
      "version": 1,
      "text": "let y=2"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/noeol.nash"
    }
   }
  },
  {
   "send": {
    "id": 4,
    "method": "textDocument/formatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/noeol.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     }
    }
   }
  },
  {
   "expect": {
    "id": 4,
    "result": [
     {
      "range": {
       "start": {
        "line": 0,
        "character": 0
       },
       "end": {
        "line": 0,
        "character": 7
       }
      },
      "newText": "let y = 2\n"
     }
    ]
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/bad.nash",
      "languageId": "nash",
      "version": 1,
      "text": "let   x=1\nlet s = \"abc\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/bad.nash"
    }
   }
  },
  {
   "send": {
    "id": 5,
    "method": "textDocument/formatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/bad.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     }
    }
   }
  },
  {
   "expect": {
    "id": 5,
    "result": []
   }
  },
  {
   "send": {
    "id": 6,
    "method": "textDocument/rangeFormatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/bad.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     },
     "range": {
      "start": {
       "line": 0,
       "character": 0
      },
      "end": {
       "line": 0,
       "character": 9
      }
     }
    }
   }
  },
  {
   "expect": {
    "id": 6,
    "result": []
   }
  },
  {
   "send": {
    "id": 7,
    "method": "textDocument/onTypeFormatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/bad.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     },
     "position": {
      "line": 1,
      "character": 0
     },
     "ch": "\n"
    }
   }
  },
  {
   "expect": {
    "id": 7,
    "result": []
   }
  },
  {
   "send": {
    "id": 8,
    "method": "textDocument/formatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/never_opened.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     }
    }
   }
  },
  {
   "expect": {
    "id": 8,
    "result": []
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

p.new_file('tests/lsp/27_format_thai_utf16.json', 'LSP scenario',
r"""{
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
      "text": "let   s=\"ไทย\"\necho( s )\n"
     }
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
    "id": 2,
    "method": "textDocument/formatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     }
    }
   }
  },
  {
   "expect": {
    "id": 2,
    "result": [
     {
      "range": {
       "start": {
        "line": 0,
        "character": 0
       },
       "end": {
        "line": 0,
        "character": 13
       }
      },
      "newText": "let s = \"ไทย\""
     },
     {
      "range": {
       "start": {
        "line": 1,
        "character": 0
       },
       "end": {
        "line": 1,
        "character": 9
       }
      },
      "newText": "echo(s)"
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

p.new_file('tests/lsp/28_format_thai_utf8_crlf.json', 'LSP scenario',
r"""{
 "steps": [
  {
   "send": {
    "id": 1,
    "method": "initialize",
    "params": {
     "capabilities": {
      "general": {
       "positionEncodings": [
        "utf-8"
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
      "text": "let   s=\"ไทย\"\r\necho( s )\r\n"
     }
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
    "id": 2,
    "method": "textDocument/formatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     }
    }
   }
  },
  {
   "expect": {
    "id": 2,
    "result": [
     {
      "range": {
       "start": {
        "line": 0,
        "character": 0
       },
       "end": {
        "line": 0,
        "character": 19
       }
      },
      "newText": "let s = \"ไทย\""
     },
     {
      "range": {
       "start": {
        "line": 1,
        "character": 0
       },
       "end": {
        "line": 1,
        "character": 9
       }
      },
      "newText": "echo(s)"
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

p.new_file('tests/lsp/29_format_range.json', 'LSP scenario',
r"""{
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
      "text": "if true:\n    let a=1\n    let b=2\n"
     }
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
    "id": 2,
    "method": "textDocument/rangeFormatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     },
     "range": {
      "start": {
       "line": 2,
       "character": 0
      },
      "end": {
       "line": 2,
       "character": 11
      }
     }
    }
   }
  },
  {
   "expect": {
    "id": 2,
    "result": [
     {
      "range": {
       "start": {
        "line": 2,
        "character": 0
       },
       "end": {
        "line": 2,
        "character": 11
       }
      },
      "newText": "    let b = 2"
     }
    ]
   }
  },
  {
   "send": {
    "id": 3,
    "method": "textDocument/rangeFormatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/main.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     },
     "range": {
      "start": {
       "line": 1,
       "character": 0
      },
      "end": {
       "line": 3,
       "character": 0
      }
     }
    }
   }
  },
  {
   "expect": {
    "id": 3,
    "result": [
     {
      "range": {
       "start": {
        "line": 1,
        "character": 0
       },
       "end": {
        "line": 1,
        "character": 11
       }
      },
      "newText": "  let a = 1"
     },
     {
      "range": {
       "start": {
        "line": 2,
        "character": 0
       },
       "end": {
        "line": 2,
        "character": 11
       }
      },
      "newText": "  let b = 2"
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

p.new_file('tests/lsp/30_format_on_type.json', 'LSP scenario',
r"""{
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
      "uri": "${DIR}/a.nash",
      "languageId": "nash",
      "version": 1,
      "text": "let x=1\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/a.nash"
    }
   }
  },
  {
   "send": {
    "id": 11,
    "method": "textDocument/onTypeFormatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/a.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     },
     "position": {
      "line": 1,
      "character": 0
     },
     "ch": "\n"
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
        "line": 0,
        "character": 0
       },
       "end": {
        "line": 0,
        "character": 7
       }
      },
      "newText": "let x = 1"
     }
    ]
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/bb.nash",
      "languageId": "nash",
      "version": 1,
      "text": "if true:\n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/bb.nash"
    }
   }
  },
  {
   "send": {
    "id": 12,
    "method": "textDocument/onTypeFormatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/bb.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     },
     "position": {
      "line": 1,
      "character": 0
     },
     "ch": "\n"
    }
   }
  },
  {
   "expect": {
    "id": 12,
    "result": [
     {
      "range": {
       "start": {
        "line": 1,
        "character": 0
       },
       "end": {
        "line": 1,
        "character": 0
       }
      },
      "newText": "  "
     }
    ]
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/ccc.nash",
      "languageId": "nash",
      "version": 1,
      "text": "if true:\n    let y=1\n    \n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/ccc.nash"
    }
   }
  },
  {
   "send": {
    "id": 13,
    "method": "textDocument/onTypeFormatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/ccc.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     },
     "position": {
      "line": 2,
      "character": 0
     },
     "ch": "\n"
    }
   }
  },
  {
   "expect": {
    "id": 13,
    "result": [
     {
      "range": {
       "start": {
        "line": 1,
        "character": 0
       },
       "end": {
        "line": 1,
        "character": 11
       }
      },
      "newText": "  let y = 1"
     },
     {
      "range": {
       "start": {
        "line": 2,
        "character": 0
       },
       "end": {
        "line": 2,
        "character": 4
       }
      },
      "newText": "  "
     }
    ]
   }
  },
  {
   "send": {
    "method": "textDocument/didOpen",
    "params": {
     "textDocument": {
      "uri": "${DIR}/dddd.nash",
      "languageId": "nash",
      "version": 1,
      "text": "if true:\n    let a=1\n    let b=2\n    \n"
     }
    }
   }
  },
  {
   "expect": {
    "method": "textDocument/publishDiagnostics",
    "params": {
     "uri": "${DIR}/dddd.nash"
    }
   }
  },
  {
   "send": {
    "id": 14,
    "method": "textDocument/onTypeFormatting",
    "params": {
     "textDocument": {
      "uri": "${DIR}/dddd.nash"
     },
     "options": {
      "tabSize": 8,
      "insertSpaces": false
     },
     "position": {
      "line": 3,
      "character": 0
     },
     "ch": "\n"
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
        "line": 2,
        "character": 0
       },
       "end": {
        "line": 2,
        "character": 11
       }
      },
      "newText": "    let b = 2"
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

p.edit('ARCHITECTURE.md', 'revision',
r"""**Revision 223** (2026-12-25).""",
r"""**Revision 224** (2026-12-25).""")

p.edit('ARCHITECTURE.md', 'include order of 24e',
r"""src/24e_format.nim            # formatter: nash --fmt, --fmt-check""",
r"""src/24e_format.nim            # formatter: nash --fmt, --fmt-check, LSP (included before 24b)""")

p.edit('docs/roadmaps/28-lsp.md', 'status board',
r"""| L7b | not started (L7a is green) | | 28.22 |""",
r"""| L7b | delivered (rev 224), not run | | 28.24 |""")

p.edit('docs/roadmaps/28-lsp.md', 'L7b notes',
r"""## 28.11 Questions for the maintainer (unanswered = default)
""",
r"""## 28.24 L7b notes: formatting requests (rev 224)

* `textDocument/formatting`, `rangeFormatting`, `onTypeFormatting` (trigger `\n`); handlers at the end of 24d. 24e is
  included before 24b. `tabSize` / `insertSpaces` are ignored.
* Edits replace or delete whole lines and keep their line ends. A document that `nfmFormat` refuses, or that is not
  open, gives `[]`. `nfmFormat` only lexes, so a file with a parse error that lexes is still formatted.
* Range and on-type formatting check the partial result with `nfmDifference`. If the new indentation of some lines of a
  block would change the tokens (a 4-space file), those lines keep their indentation and only their spacing changes.
  Formatting the whole document or a whole block converts it to 2 spaces.
* On-type: the finished line (both halves when Enter splits a line), then the indentation of an empty new line: one
  level deeper after `:`, `=`, `=>`, `enum`, `object`, `do`, a section word or an open bracket; else the level of the
  line before, or the earlier block the editor went back to. Blank lines are never removed while typing.
* Scenarios 26-30. Editors: not tried (VSCode needs `editor.formatOnType` for on-type formatting).

## 28.11 Questions for the maintainer (unanswered = default)
""")

p.edit('docs/STATUS.md', 'work board',
r"""L7b, L8 open (L7 protocol: 28.22)""",
r"""L7b `lsp-7b-format-lsp` delivered (rev 224, not run); L8 open (L7 protocol: 28.22)""")

p.edit('docs/HISTORY.md', 'history entry',
r"""  binary 3552192 bytes.
""",
r"""  binary 3552192 bytes.
- **Rev 224** (2026-12-25) `lsp-7b-format-lsp` (roadmap 28, L7b, base `be610c5`; NOT yet run by the maintainer):
  `textDocument/formatting`, `rangeFormatting`, `onTypeFormatting` (28.24); 24e is included before 24b; scenarios 26-30.
""")

p.run()
