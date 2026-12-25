#!/usr/bin/env python3
"""Roadmap 28 L8 `lsp-8-polish`: completion gaps, manual, docs, latency tool."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-lsp-8-polish", title="roadmap 28 L8: polish", requires=[])

# base commit seen by the author: be610c5 (docs at rev 225)

p.edit('src/24d_lsp_features.nim', 'long strings and `result`',
r'''# The document with the cursor line replaced by something that parses.
''',
r'''# True when byte `col` of `line` is inside a triple-quoted string. lspMask sees one line only.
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
''')

p.edit('src/24d_lsp_features.nim', 'no completion inside a long string',
r'''  let col = lspByteCol(lines[line], params{"position"}{"character"}.getInt(0), utf8)
  let index = SemIndex()
  lspWantTc = true
''',
r'''  let col = lspByteCol(lines[line], params{"position"}{"character"}.getInt(0), utf8)
  if meth == "textDocument/completion" and lspInLongString(lines, line, col):
    return %*{"isIncomplete": false, "items": []}
  let index = SemIndex()
  lspWantTc = true
''')

p.edit('src/24d_lsp_features.nim', 'offer `result`',
r'''  let locals = lspLocals(index, lines, line, curIndent)
''',
r'''  var locals = lspLocals(index, lines, line, curIndent)
  lspAddResult(index, lines, line, curIndent, locals)
''')

p.edit('src/22_pager_manual.nim', 'command line: server and formatter',
r'''  nash --check script.nash   type-check a script and its imports, no run
''',
r'''  nash --check script.nash   type-check a script and its imports, no run
  nash --lsp                 language server on stdin / stdout (14)
  nash --fmt file.nash ...   format files in place (-: stdin to stdout) (14)
  nash --fmt-check file...   exit 1 if --fmt would change a file
''')

p.edit('src/22_pager_manual.nim', 'contents line',
r'''  (10, generated from the same table as `?name`), shell commands (11),
  the REPL (12), limits (13). Press q to leave. Search like vim: /text''',
r'''  (10, generated from the same table as `?name`), shell commands (11),
  the REPL (12), limits (13), editors and formatter (14). Press q to
  leave. Search like vim: /text''')

p.edit('src/22_pager_manual.nim', 'manual section 14',
r'''  name = value is a named argument, not a list element.
"""''',
r'''  name = value is a named argument, not a list element.

## 14. EDITORS AND FORMATTER

### Language server
  `nash --lsp` is a language server inside the nash binary. It parses and
  type-checks your files and never runs them. It offers diagnostics while
  you type (also with unsaved imports), completion, signature help, hover,
  go to definition / declaration / type, outline, links, references,
  highlight, rename, workspace symbols, call hierarchy, semantic tokens,
  folding, selection ranges, inlay hints, a quick fix that adds a missing
  `import`, and formatting (whole file, range, on Enter).

### Editors
  Clients are in the editors/ directory of the sources.
  VSCode        editors/vscode; setting nash.path. On-type formatting
                needs editor.formatOnType.
  Neovim        editors/neovim: filetype, syntax and server start.
  ned           editors/ned/nash.nims; setting plugins.nash.path. Install
                it as a regular file (not a symlink) and grant the "shell"
                permission when ned asks.
  Any other LSP client can start `nash --lsp` over stdio.

### Formatter
  Indents blocks by 2 spaces (whatever the editor's tab size), normalises
  spacing and keeps your line breaks and comments. At most one blank line
  in a row. It returns a file unchanged when it cannot keep the meaning.

### Limits of the server
  Bodies of templates, and of generic procs that are never instantiated,
  have no hover, references or local completion. Only the first error of a
  top-level statement is shown. Templates have no signature help.
"""''')

p.edit('docs/roadmaps/28-lsp.md', 'status row',
r'''| L8 | not started | | |''',
r'''| L8 | patch `lsp-8-polish` delivered, not yet built or run | not reported | 28.25 |''')

p.edit('docs/roadmaps/28-lsp.md', 'L8 notes',
r'''## 28.11 Questions for the maintainer (unanswered = default)''',
r'''## 28.25 L8 notes: polish (rev 226)

* Gaps closed: completion offers `result` inside a `proc` / `func` that returns a value; no completion inside a
  triple-quoted string.
* Manual: section 14 and the command line lines in 22. Recipe for new syntax and builtins in section 11.
* Latency: `python3 tools/bench_lsp.py --nash <binary>` measures it. No figures yet, and no optimisation made.
* Tests: `python3 tools/check_lsp_polish.py --nash <binary>` (not part of `tests/lsp/`).
* Still open: templates have no signature help; bodies of templates and uninstantiated generics are not indexed; a
  one-line `proc f(): int = res` does not offer `result`; editors not tried for L4, L6 and L7b features.

## 28.11 Questions for the maintainer (unanswered = default)''')

p.edit('ARCHITECTURE.md', 'revision',
r'''**Revision 225** (2026-12-25).''',
r'''**Revision 226** (2026-12-25).''')

p.edit('ARCHITECTURE.md', 'recipe: editor support',
r'''text appears in the message.
''',
r'''text appears in the message.

**Keep the language server in step (new syntax or builtin):** (1) index hooks (`semIndex`, 08 / 10 / 11) so that a new
name is found, (2) `python3 tools/gen_editor_keywords.py` for a new keyword, (3) the formatter (24e) and a pair in
`tests/fmt/`, (4) a scenario in `tests/lsp/`, (5) manual section 14 if users see a difference.
''')

p.edit('docs/HISTORY.md', 'history',
r'''  34 REPL tests, 30 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync, `check_fmt.py` OK.
''',
r'''  34 REPL tests, 30 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync, `check_fmt.py` OK.
- **Rev 226** (2026-12-25) `lsp-8-polish` (roadmap 28, L8, base `be610c5`; NOT yet run by the maintainer): completion
  of `result`, none inside triple-quoted strings, manual section 14, recipe in 11, `tools/check_lsp_polish.py`,
  `tools/bench_lsp.py` (28.25).
''')

p.edit('docs/STATUS.md', 'work board',
r'''L8 open (L7 protocol: 28.22)''',
r'''L8 `lsp-8-polish` delivered, not yet run (28.25)''')

p.new_file('tools/check_lsp_polish.py', 'L8 checks',
r'''#!/usr/bin/env python3
"""Roadmap 28 L8: completion of `result` and no completion inside triple-quoted strings.

    python3 tools/check_lsp_polish.py --nash <binary>
"""
import argparse
import json
import os
import pathlib
import queue
import subprocess
import sys
import tempfile
import threading


class Lsp:
    def __init__(self, nash, timeout=30):
        self.p = subprocess.Popen([os.path.abspath(nash), "--lsp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.q = queue.Queue()
        self.timeout = timeout
        self.seq = 0
        self.dir = tempfile.TemporaryDirectory()
        threading.Thread(target=self._read, daemon=True).start()
        self.request("initialize", {"rootUri": pathlib.Path(self.dir.name).as_uri(),
                                    "capabilities": {"general": {"positionEncodings": ["utf-8"]}}})
        self.notify("initialized", {})

    def _read(self):
        out = self.p.stdout
        while True:
            length = None
            while True:
                line = out.readline()
                if not line:
                    self.q.put(None)
                    return
                if not line.strip():
                    break
                key, _, value = line.decode().partition(":")
                if key.lower() == "content-length":
                    length = int(value)
            self.q.put(json.loads(out.read(length)))

    def send(self, msg):
        body = json.dumps(dict(msg, jsonrpc="2.0")).encode()
        self.p.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        self.p.stdin.flush()

    def notify(self, method, params):
        self.send({"method": method, "params": params})

    def wait(self, match):
        while True:
            msg = self.q.get(timeout=self.timeout)
            if msg is None:
                raise RuntimeError("the server ended")
            if match(msg):
                return msg

    def request(self, method, params):
        self.seq += 1
        seq = self.seq
        self.send({"id": seq, "method": method, "params": params})
        msg = self.wait(lambda m: m.get("id") == seq and "method" not in m)
        if "error" in msg:
            raise RuntimeError("%s: %s" % (method, msg["error"]))
        return msg.get("result")

    def diagnostics(self, uri):
        return self.wait(lambda m: m.get("method") == "textDocument/publishDiagnostics"
                         and m["params"]["uri"] == uri)["params"]["diagnostics"]

    def open(self, name, text):
        uri = pathlib.Path(self.dir.name, name).as_uri()
        self.notify("textDocument/didOpen",
                    {"textDocument": {"uri": uri, "languageId": "nash", "version": 1, "text": text}})
        self.diagnostics(uri)
        return uri

    def close(self):
        try:
            self.request("shutdown", None)
            self.notify("exit", None)
            self.p.wait(timeout=10)
        finally:
            self.p.kill()
            self.dir.cleanup()


Q = '"' * 3
# (name, source with | at the cursor, label, expected detail or None when the label must be absent)
CASES = [
    ("result in a proc", "proc f(a: int): string =\n  res|\n", "result", "string"),
    ("result in a nested block", "proc f(a: int): int =\n  if a > 0:\n    res|\n", "result", "int"),
    ("no result in a void proc", "proc g(a: int) =\n  res|\n", "result", None),
    ("no result at top level", "proc f(): int = 1\nres|\n", "result", None),
    ("member of result", "proc f(): string =\n  result.l|\n", "len", ""),
    ("inside a long string", "let alpha = 1\nlet s = " + Q + "\nalp|\n" + Q + "\n", "alpha", None),
    ("after a long string", "let s = " + Q + "\nx\n" + Q + "\nlet alpha = 1\nalp|\n", "alpha", ""),
    ("after a quote char literal", "let c = '\"'\nlet alpha = 1\nalp|\n", "alpha", ""),
    ("quotes in a comment", "# " + Q + "\nlet alpha = 1\nalp|\n", "alpha", ""),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", required=True)
    args = ap.parse_args()
    lsp = Lsp(args.nash)
    failed = 0
    try:
        for n, (name, marked, label, detail) in enumerate(CASES):
            before, after = marked.split("|")
            uri = lsp.open("case%d.nash" % n, before + after)
            pos = {"line": before.count("\n"), "character": len(before.rsplit("\n", 1)[-1])}
            res = lsp.request("textDocument/completion", {"textDocument": {"uri": uri}, "position": pos})
            found = {i["label"]: i.get("detail", "") for i in (res or {}).get("items", [])}
            if detail is None:
                ok = label not in found
            else:
                ok = label in found and (detail == "" or found[label] == detail)
            if not ok:
                failed += 1
                print("FAIL %s: %s = %r, labels %s" % (name, label, found.get(label), sorted(found)[:15]))
    finally:
        lsp.close()
    print("%d cases, %d failed" % (len(CASES), failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
''')

p.new_file('tools/bench_lsp.py', 'latency measurement',
r'''#!/usr/bin/env python3
"""Latency of `nash --lsp` requests on generated documents (roadmap 28 L8).

    python3 tools/bench_lsp.py --nash <binary> [--procs 50 200 800] [--runs 10]
"""
import argparse
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_lsp_polish import Lsp


def source(procs):
    out = []
    for i in range(procs):
        out.append("proc work%d(n: int): int =\n  var total = 0\n  for k in 0 ..< n:\n"
                   "    total += k * %d\n  result = total\n\n" % (i, i))
    out.append("let value = work0(10)\necho value\n")
    return "".join(out)


def timed(runs, action):
    ms = []
    for i in range(runs):
        start = time.perf_counter()
        action(i)
        ms.append((time.perf_counter() - start) * 1000)
    return "%8.1f %8.1f" % (statistics.median(ms), max(ms))


def bench(nash, procs, runs):
    text = source(procs)
    lsp = Lsp(nash, timeout=300)
    try:
        uri = lsp.open("bench.nash", text)
        doc = {"textDocument": {"uri": uri}}
        line = text.count("\n") - 1
        at = dict(doc, position={"line": line, "character": 7})

        def change(i):
            lsp.notify("textDocument/didChange", {"textDocument": {"uri": uri, "version": i + 2},
                                                  "contentChanges": [{"text": text + "# %d\n" % i}]})

        def diagnose(i):
            change(i)
            lsp.diagnostics(uri)

        def type_and_complete(i):
            change(i)
            lsp.request("textDocument/completion", at)

        cases = [("change -> diagnostics", diagnose),
                 ("change + completion", type_and_complete),
                 ("completion", lambda i: lsp.request("textDocument/completion", at)),
                 ("hover", lambda i: lsp.request("textDocument/hover", at)),
                 ("semanticTokens/full", lambda i: lsp.request("textDocument/semanticTokens/full", doc)),
                 ("formatting", lambda i: lsp.request("textDocument/formatting", dict(doc, options={})))]
        print("\n%d procs, %d lines (ms)" % (procs, line + 2))
        print("  %-24s %8s %8s" % ("case", "median", "max"))
        for name, action in cases:
            print("  %-24s %s" % (name, timed(runs, action)))
    finally:
        lsp.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nash", required=True)
    ap.add_argument("--procs", type=int, nargs="+", default=[50, 200, 800])
    ap.add_argument("--runs", type=int, default=10)
    args = ap.parse_args()
    for procs in args.procs:
        bench(args.nash, procs, args.runs)


if __name__ == "__main__":
    main()
''')

p.run()
