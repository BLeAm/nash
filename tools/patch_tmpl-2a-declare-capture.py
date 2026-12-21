#!/usr/bin/env python3
"""
Round T2a of roadmap 25 (docs/roadmaps/25-templates.md): the `template` keyword, template declarations, call-span capture.

Base: branch dev-template, hash f0176d3 + T1 (rev 139/140, green).   NOT compiled or run by the author (R1).

What it does
  * 06 lexer: `template` is lexed as tokProc (lexeme `template`) and is a keyword (nashKeywordList).
  * 04 AST: Stmt.procIsTemplate / procTemplateDirty / procTemplateId; Expr.callSrc / callLo / callHi (ekCall).
  * 07 parser: `template name[*][(params)][: ret] [{.pragmas.}] = body` -> skProc with the template flags and the token
    slice of the body (`templateSources`); `srcTokens` (token streams) + the span of every parsed call (D3, F12).
  * 08 / 21: `TypeChecker.templates` and its mirror in `TcSnapshot`.
  * 11: the declaration is registered in `tc.templates` and checked no further; 15: the VM runs nothing for it.
  * 16: `NashKeywords`.  Tests n560-n563, bench `tests/bench/parse_calls.nash` (+ RSS column in tools/run_bench.py),
    tools/scan_template_names.py, docs (rev 141).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-2a-declare-capture",
          title="template keyword, declaration capture, call spans (roadmap 25, round T2a)",
          requires=[])

# =====================================================================================================================
# 04_types_ast.nim  (hotspot: fields only)
# =====================================================================================================================
p.edit("src/04_types_ast.nim", "Expr: span of a parsed call in a token stream (D3)",
"""      callStd: bool               # section 20: rewritten from a qualified native call (`html.f(x)`, `times.now`); a re-check skips the import gate
    of ekShell:
""",
"""      callStd: bool               # section 20: rewritten from a qualified native call (`html.f(x)`, `times.now`); a re-check skips the import gate
      # CONTRACT(07->10): section 25, D3. The WHOLE call as tokens: `srcTokens[callSrc][callLo ..< callHi]` (07). Recorded only when
      # callHi > 0 and callSrc > 0; a call built by the parser itself (`fmt:float`, `fromJson`) and any node made by the checker has none.
      callSrc: int
      callLo: int
      callHi: int
    of ekShell:
""")

p.edit("src/04_types_ast.nim", "Stmt: template declaration fields",
"""      procInst: seq[tuple[slot: int, key: string]]   # generic template: its instances (global slot, sigKey); see dropGenericInstances (11)
""",
"""      procIsTemplate: bool        # `template` declaration (07, section 25): source for the checker, never code (VM guard in 15)
      procTemplateDirty: bool     # `{.dirty.}` was given (read by T3)
      procTemplateId: int         # index into the parser's `templateSources`: the tokens of the body (after the `=`)
      procInst: seq[tuple[slot: int, key: string]]   # generic template: its instances (global slot, sigKey); see dropGenericInstances (11)
""")

# =====================================================================================================================
# 06_lexer.nim
# =====================================================================================================================
p.edit("src/06_lexer.nim", "template is a keyword (list)",
"""\"func", "converter", "return", "yield", "break\"""",
"""\"func", "converter", "template", "return", "yield", "break\"""")

p.edit("src/06_lexer.nim", "template is lexed as tokProc",
"""        of "proc", "iterator", "func", "converter": tokProc
""",
"""        of "proc", "iterator", "func", "converter", "template": tokProc
""")

# =====================================================================================================================
# 07_parser.nim
# =====================================================================================================================
p.edit("src/07_parser.nim", "Parser.srcId, srcTokens, reserveSrc",
"""  Parser = object
    toks: seq[Token]
    pos: int
    prevLine: int
    file: string

proc cur(p: Parser): Token = p.toks[p.pos]
""",
"""  Parser = object
    toks: seq[Token]
    pos: int
    prevLine: int
    file: string
    srcId: int          # index of `toks` in srcTokens; 0 = not registered (see reserveSrc)

# CONTRACT(07->10): section 25, D3 / F12. The tokens of every parse are handed over to `srcTokens[p.srcId]` when the parse is
# finished (a move, no copy), so the span `callSrc` / `callLo` / `callHi` of a call node can be cut out later by the template expansion.
# Index 0 is a placeholder meaning "no stream": a Parser made without reserveSrc records spans that the consumers ignore.
var srcTokens: seq[seq[Token]] = @[newSeq[Token]()]

proc reserveSrc(): int =
  result = srcTokens.len
  srcTokens.add(newSeq[Token]())

proc cur(p: Parser): Token = p.toks[p.pos]
""")

p.edit("src/07_parser.nim", "string interpolation: register the sub-parser's tokens",
"""      var subParser = Parser(toks: tokenize(exprSrc, file, innerLine), pos: 0, file: file)
      let subExpr = subParser.parseExpr()
      if not keepBashDollar and subParser.cur.kind == tokColon:
        cfail("ParseError", "Unsupported format spec in string interpolation (only {x:.Nf}, {x:.Ne}, {x:.Ng})",
              innerLine, file)
""",
"""      var subParser = Parser(toks: tokenize(exprSrc, file, innerLine), pos: 0, file: file, srcId: reserveSrc())
      let subExpr = subParser.parseExpr()
      if not keepBashDollar and subParser.cur.kind == tokColon:
        cfail("ParseError", "Unsupported format spec in string interpolation (only {x:.Nf}, {x:.Ne}, {x:.Ng})",
              innerLine, file)
      srcTokens[subParser.srcId] = move(subParser.toks)
""")

p.edit("src/07_parser.nim", "parsePrimary: remember where the primary starts",
"""proc parsePrimary(p: var Parser): Expr =
  let ln = p.cur.line
  case p.cur.kind
  of tokInt:
""",
"""proc parsePrimary(p: var Parser): Expr =
  let ln = p.cur.line
  let primStart = p.pos          # first token of the postfix chain: the start of a call `r.f(a)` (callLo)
  case p.cur.kind
  of tokInt:
""")

p.edit("src/07_parser.nim", "anonymous proc: `template` is not an expression",
"""  of tokProc:
    discard p.advance()
    let params = p.parseParamList()
    var ret = TypeNode(line: ln, kind: tnNamed, tnName: "void")
""",
"""  of tokProc:
    if p.cur.lexeme == "template":
      cfail("ParseError", "'template' can only start a declaration at the beginning of a statement", ln, p.file)
    discard p.advance()
    let params = p.parseParamList()
    var ret = TypeNode(line: ln, kind: tnNamed, tnName: "void")
""")

p.edit("src/07_parser.nim", "postfix call records its span",
"""      result = Expr(line: cln, kind: ekCall, callTarget: result, callArgs: args, callNamed: named)
""",
"""      result = Expr(line: cln, kind: ekCall, callTarget: result, callArgs: args, callNamed: named,
                    callSrc: p.srcId, callLo: primStart, callHi: p.pos)
""")

p.edit("src/07_parser.nim", "command call records its span",
"""proc parseCommandArgs(p: var Parser, target: Expr, ln: int): Expr =
""",
"""proc parseCommandArgs(p: var Parser, target: Expr, ln: int, lo: int): Expr =      # `lo`: the first token of the whole call
""")

p.edit("src/07_parser.nim", "command call records its span (2)",
"""  result = Expr(line: ln, kind: ekCall, callTarget: target, callArgs: args, callNamed: named)

proc parseCommandCall(p: var Parser): Expr =
  let ln = p.cur.line
  var target = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  while p.cur.kind == tokDot:
    discard p.advance()
    let f = p.expect(tokIdent, "Expected a method name after '.'")
    target = Expr(line: f.line, kind: ekDot, dotTarget: target, dotField: f.lexeme)
  result = p.parseCommandArgs(target, ln)
""",
"""  result = Expr(line: ln, kind: ekCall, callTarget: target, callArgs: args, callNamed: named,
                callSrc: p.srcId, callLo: lo, callHi: p.pos)

proc parseCommandCall(p: var Parser): Expr =
  let ln = p.cur.line
  let lo = p.pos
  var target = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  while p.cur.kind == tokDot:
    discard p.advance()
    let f = p.expect(tokIdent, "Expected a method name after '.'")
    target = Expr(line: f.line, kind: ekDot, dotTarget: target, dotField: f.lexeme)
  result = p.parseCommandArgs(target, ln, lo)
""")

p.edit("src/07_parser.nim", "parseExprOrCommand: command call on a method chain records its span",
"""  if p.isCommandCallStart(): return p.parseCommandCall()
  result = p.parseExpr()
""",
"""  if p.isCommandCallStart(): return p.parseCommandCall()
  let exprLo = p.pos
  result = p.parseExpr()
""")

p.edit("src/07_parser.nim", "parseExprOrCommand: pass the start",
"""  if result.kind == ekDot and p.startsCommandArg(p.pos, p.prevLine):
    result = p.parseCommandArgs(result, result.line)
""",
"""  if result.kind == ekDot and p.startsCommandArg(p.pos, p.prevLine):
    result = p.parseCommandArgs(result, result.line, exprLo)
""")

p.edit("src/07_parser.nim", "parseEchoArg: command call on a method chain records its span",
"""  if p.isCommandCallStart(inOperand = true): return p.parseCommandCall()
  result = p.parseExpr()
  if result.kind == ekDot and p.startsCommandArg(p.pos, p.prevLine, inOperand = true):
    result = p.parseCommandArgs(result, result.line)
""",
"""  if p.isCommandCallStart(inOperand = true): return p.parseCommandCall()
  let exprLo = p.pos
  result = p.parseExpr()
  if result.kind == ekDot and p.startsCommandArg(p.pos, p.prevLine, inOperand = true):
    result = p.parseCommandArgs(result, result.line, exprLo)
""")

p.edit("src/07_parser.nim", "templateSources next to genericSources",
"""var genericSources: seq[seq[Token]]    # token slices of generic proc declarations (re-parsed per instantiation)
""",
"""var genericSources: seq[seq[Token]]    # token slices of generic proc declarations (re-parsed per instantiation)
# Section 25 (D3, F3): the tokens of a template body, from the first token after `=` up to the end of the body (the newline / dedent that
# ends it). `Stmt.procTemplateId` indexes it. T2b parses and substitutes these tokens at each call site.
var templateSources: seq[seq[Token]]
""")

p.edit("src/07_parser.nim", "tokProc branch: template flag, name, no generics, optional parameter list",
"""    let isConvDecl = p.cur.lexeme == "converter"
    discard p.advance()
    let name = (if p.cur.kind in {tokOp, tokDollar, tokCaret}: p.advance().lexeme
                else: p.expect(tokIdent, (if isIterDecl: "Expected iterator name" else: "Expected proc name")).lexeme)
    let exported = p.parseExportMarker()
    var gNames: seq[string]
""",
"""    let isConvDecl = p.cur.lexeme == "converter"
    let isTmplDecl = p.cur.lexeme == "template"
    discard p.advance()
    if isTmplDecl and p.cur.kind in {tokOp, tokDollar, tokCaret}:
      cfail("ParseError", "template operators are not supported yet", ln, p.file)
    let name = (if p.cur.kind in {tokOp, tokDollar, tokCaret}: p.advance().lexeme
                else: p.expect(tokIdent, (if isIterDecl: "Expected iterator name" elif isTmplDecl: "Expected template name" else: "Expected proc name")).lexeme)
    let exported = p.parseExportMarker()
    if isTmplDecl and p.cur.kind == tokLBracket:
      cfail("ParseError", "generic templates are not supported yet", ln, p.file)
    var gNames: seq[string]
""")

p.edit("src/07_parser.nim", "tokProc branch: template parameter list is optional, no duplicates",
"""    let params = p.parseParamList()
    var ret = TypeNode(line: ln, kind: tnNamed, tnName: "void")
    if p.match(tokColon): ret = p.parseTypeNode()
    let procPragmas = p.parsePragmaList()
    discard p.expect(tokAssign, "Expected '=' before proc body")
    var body: seq[Stmt]
""",
"""    # `template f = ...` and `template f: untyped = ...` have no parameter list (D4)
    let params = (if isTmplDecl and p.cur.kind != tokLParen: newSeq[ParamDecl]() else: p.parseParamList())
    if isTmplDecl:
      for i in 1 ..< params.len:
        for j in 0 ..< i:
          if params[i].name == params[j].name:
            cfail("ParseError", "Duplicate parameter '" & params[i].name & "' in template '" & name & "'", ln, p.file)
    var ret = TypeNode(line: ln, kind: tnNamed, tnName: "void")
    if p.match(tokColon): ret = p.parseTypeNode()
    let procPragmas = p.parsePragmaList()
    discard p.expect(tokAssign, "Expected '=' before proc body")
    let bodyStartPos = p.pos
    var body: seq[Stmt]
""")

p.edit("src/07_parser.nim", "tokProc branch: keep the body tokens, set the template flags",
"""    var genId = 0
    if gNames.len > 0:
      genId = genericSources.len
      genericSources.add(p.toks[procStartPos ..< p.pos])
    return Stmt(line: ln, kind: skProc, procName: name, procExported: exported,
                procParams: params, procRet: ret, procBody: body,
                procIsIter: isIterDecl, procIsFunc: isFuncDecl, procIsConv: isConvDecl,
                procGenericNames: gNames, procGenericConstraints: gCons, procGenericId: genId,
                procDoc: procDoc, procPragmas: procPragmas)
""",
"""    var genId = 0
    if gNames.len > 0:
      genId = genericSources.len
      genericSources.add(p.toks[procStartPos ..< p.pos])
    var tmplId = 0
    if isTmplDecl:
      tmplId = templateSources.len
      templateSources.add(p.toks[bodyStartPos ..< p.pos])
    return Stmt(line: ln, kind: skProc, procName: name, procExported: exported,
                procParams: params, procRet: ret, procBody: body,
                procIsIter: isIterDecl, procIsFunc: isFuncDecl, procIsConv: isConvDecl,
                procGenericNames: gNames, procGenericConstraints: gCons, procGenericId: genId,
                procDoc: procDoc, procPragmas: procPragmas,
                procIsTemplate: isTmplDecl, procTemplateDirty: (isTmplDecl and "dirty" in procPragmas),
                procTemplateId: tmplId)
""")

p.edit("src/07_parser.nim", "reparseGeneric registers its stream",
"""  var p2 = Parser(toks: toks, pos: 0, file: file)
  p2.parseStmt()
""",
"""  var p2 = Parser(toks: toks, pos: 0, file: file, srcId: reserveSrc())
  result = p2.parseStmt()
  srcTokens[p2.srcId] = move(p2.toks)
""")

p.edit("src/07_parser.nim", "parseProgram registers its stream",
"""  var p = Parser(toks: tokenize(src, file), pos: 0, file: file)
  while p.cur.kind != tokEof:
    if p.match(tokNewline): continue
    result.add(p.parseStmt())
  result = applyDefers(result)
""",
"""  var p = Parser(toks: tokenize(src, file), pos: 0, file: file, srcId: reserveSrc())
  while p.cur.kind != tokEof:
    if p.match(tokNewline): continue
    result.add(p.parseStmt())
  srcTokens[p.srcId] = move(p.toks)
  result = applyDefers(result)
""")

# =====================================================================================================================
# 08_typechecker_core.nim
# =====================================================================================================================
p.edit("src/08_typechecker_core.nim", "TypeChecker.templates",
"""    genericProcs: Table[string, seq[Stmt]]   # `proc f[T](...)` templates by name
""",
"""    genericProcs: Table[string, seq[Stmt]]   # `proc f[T](...)` templates by name
    templates: Table[string, seq[Stmt]]      # `template f(...)` declarations by name (section 25, D6 / D8); global like genericProcs; T2a keeps one per name
""")

p.edit("src/08_typechecker_core.nim", "newTypeChecker: init templates",
"""    genericTypes: initTable[string, Stmt](),
    genericProcs: initTable[string, seq[Stmt]]()
  )
""",
"""    genericTypes: initTable[string, Stmt](),
    genericProcs: initTable[string, seq[Stmt]](),
    templates: initTable[string, seq[Stmt]]()
  )
""")

# =====================================================================================================================
# 11_typechecker_stmt.nim
# =====================================================================================================================
p.edit("src/11_typechecker_stmt.nim", "GenWalk: a template declaration declares nothing the walk models",
"""    if s.procGenericNames.len > 0:
      w.stop = true
      return
""",
"""    if s.procGenericNames.len > 0 or s.procIsTemplate:
      w.stop = true
      return
""")

p.edit("src/11_typechecker_stmt.nim", "GenWalk: a template name is a known name",
"""  if name in tc.types or name in tc.genericTypes or name in tc.genericProcs: return true
""",
"""  if name in tc.types or name in tc.genericTypes or name in tc.genericProcs or name in tc.templates: return true
""")

p.edit("src/11_typechecker_stmt.nim", "skProc: register a template declaration",
"""  of skProc:
    if s.procGenericNames.len > 0:
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
""",
"""  of skProc:
    if s.procIsTemplate:
      # NOTE(design): a template is source, not code (section 25, D2): it is only registered here (nothing is declared in a scope, no slot,
      # no overload) and the VM runs nothing for it (15). A later template of the same name replaces it (REPL redefinition); T5 makes this a list.
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
        cfail("TypeError", "templates must be declared at the top level", s.line, tc.curFile)
      tc.templates[s.procName] = @[s]
      return
    if s.procGenericNames.len > 0:
      if tc.curProcId != 0 or tc.scope != tc.globalScope:
""")

# =====================================================================================================================
# 15_vm_exec.nim, 16_runner_docs.nim
# =====================================================================================================================
p.edit("src/15_vm_exec.nim", "VM: a template declaration runs nothing (F6)",
"""    if s.procGenericNames.len > 0: return ExecSig(kind: sigNone)
""",
"""    if s.procGenericNames.len > 0 or s.procIsTemplate: return ExecSig(kind: sigNone)
""")

p.edit("src/16_runner_docs.nim", "NashKeywords: template (F14)",
"""    "and", "or", "not", "div", "mod", "fromJson", "from", "include", "export"
  ]
""",
"""    "and", "or", "not", "div", "mod", "fromJson", "from", "include", "export", "template"
  ]
""")

# =====================================================================================================================
# 21_repl_engine.nim: TcSnapshot (F10)
# =====================================================================================================================
p.edit("src/21_repl_engine.nim", "TcSnapshot field templates",
"""    genericProcs: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
""",
"""    genericProcs: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    templates: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
""")

p.edit("src/21_repl_engine.nim", "snapshot: capture templates",
"""    genericProcs: tc.genericProcs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
""",
"""    genericProcs: tc.genericProcs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    templates: tc.templates, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
""")

p.edit("src/21_repl_engine.nim", "restore: restore templates",
"""  tc.genericProcs = s.genericProcs # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
""",
"""  tc.genericProcs = s.genericProcs # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.templates = s.templates # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
""")

# =====================================================================================================================
# tools
# =====================================================================================================================
p.edit("tools/run_bench.py", "run_bench: max RSS column (D3 / D12)",
'''import argparse
import glob
import os
import subprocess
import sys
import time


def main():''',
'''import argparse
import glob
import os
import subprocess
import sys
import tempfile
import time


def run_once(nash, f):
    """One run of script `f`: (seconds, max RSS in KB or None, exit code, stdout, stderr). RSS needs os.wait4 (Unix)."""
    with tempfile.TemporaryFile("w+") as fo, tempfile.TemporaryFile("w+") as fe:
        t0 = time.perf_counter()
        pr = subprocess.Popen([nash, os.path.basename(f)], cwd=os.path.dirname(f), stdout=fo, stderr=fe)
        rss = None
        if hasattr(os, "wait4"):
            _, status, ru = os.wait4(pr.pid, 0)
            pr.returncode = os.WEXITSTATUS(status) if os.WIFEXITED(status) else 128 + os.WTERMSIG(status)
            rss = ru.ru_maxrss // 1024 if sys.platform == "darwin" else ru.ru_maxrss     # macOS counts bytes, Linux KB
        else:
            pr.wait()
        dt = time.perf_counter() - t0
        fo.seek(0)
        fe.seek(0)
        return dt, rss, pr.returncode, fo.read(), fe.read()


def main():''')

p.edit("tools/run_bench.py", "run_bench: use run_once, print RSS",
'''    print("%-18s %9s %9s  %s" % ("script", "best s", "median s", "output"))
    for f in sorted(glob.glob(os.path.join(root, "*.nash"))):
        times, out = [], ""
        for _ in range(max(1, a.runs)):
            t0 = time.perf_counter()
            r = subprocess.run([nash, os.path.basename(f)], cwd=os.path.dirname(f), capture_output=True, text=True)
            times.append(time.perf_counter() - t0)
            if r.returncode != 0:
                sys.exit("%s failed:\\n%s%s" % (f, r.stdout, r.stderr))
            out = r.stdout.strip()
        times.sort()
        print("%-18s %9.3f %9.3f  %s" % (os.path.basename(f), times[0], times[len(times) // 2], out))
''',
'''    print("%-18s %9s %9s %8s  %s" % ("script", "best s", "median s", "max MB", "output"))
    for f in sorted(glob.glob(os.path.join(root, "*.nash"))):
        times, rsses, out = [], [], ""
        for _ in range(max(1, a.runs)):
            dt, rss, code, so, se = run_once(nash, f)
            times.append(dt)
            if rss is not None:
                rsses.append(rss)
            if code != 0:
                sys.exit("%s failed:\\n%s%s" % (f, so, se))
            out = so.strip()
        times.sort()
        mb = "%8.1f" % (max(rsses) / 1024.0) if rsses else "%8s" % "-"
        print("%-18s %9.3f %9.3f %s  %s" % (os.path.basename(f), times[0], times[len(times) // 2], mb, out))
''')

# The bench: 20000 calls in three forms (paren call, UFCS call, command call).  Generated here, so the patch stays small.
_n = 20000
_lines = ["# D3 / D12 (roadmap 25): parse + check cost of recording call spans. 20000 calls: paren call, UFCS call, command call.",
          "# Expected output (hand-computed): 3 * (6667 + 6667) = 40002 (the command-call lines add nothing).",
          "proc f(a: int, b: int): int = a + b",
          "var acc = 0",
          "var k = 1"]
for _i in range(_n):
    _lines.append(("acc += f(1, 2)", "acc += k.f(2)", "discard f 1, 2")[_i % 3])
_lines.append("echo acc")
p.new_file("tests/bench/parse_calls.nash", "bench: 20000 calls (D3, D12)", "\n".join(_lines) + "\n")

p.new_file("tools/scan_template_names.py", "lists every use of the identifier `template` (F13)", r'''#!/usr/bin/env python3
"""
List every use of the word `template` under tests/ and docs/ (and the sources) so that the effect of the new keyword (section 25, F13,
round T2a) is visible. Run from the repository root:   python3 tools/scan_template_names.py [dir ...]

A hit in a .nash script OUTSIDE a string literal or a comment is a script that the keyword breaks ("BREAKS"). Everything else
(a string, a comment, an .expected / .golden file, a document) is only listed ("text"), and a line that declares a template is "decl".
Exit code 1 when a script breaks.
"""
import os
import re
import sys

WORD = re.compile(r"\btemplate\b")
DECL = re.compile(r"^\s*template\s+[A-Za-z_]\w*\*?\s*[(=:{]")      # a template declaration written for the new keyword


def code_part(line):
    """The part of a Nash source line outside of `#` comments and simple string literals (a heuristic, enough for a scan)."""
    out, i, q = [], 0, None
    while i < len(line):
        c = line[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == "#":
            break
        else:
            out.append(c)
        i += 1
    return "".join(out)


def main():
    roots = sys.argv[1:] or ["tests", "docs", "src"]
    breaks = 0
    for root in roots:
        for dirpath, _, names in os.walk(root):
            for fn in sorted(names):
                path = os.path.join(dirpath, fn)
                if not fn.endswith((".nash", ".nsh", ".expected", ".golden", ".md", ".nim", ".txt", ".py")):
                    continue
                try:
                    lines = open(path, encoding="utf-8").read().splitlines()
                except (OSError, UnicodeDecodeError):
                    continue
                for no, line in enumerate(lines, 1):
                    if not WORD.search(line):
                        continue
                    script = fn.endswith((".nash", ".nsh"))
                    if script and DECL.match(line):
                        kind = "decl"
                    else:
                        kind = "BREAKS" if script and WORD.search(code_part(line)) else "text"
                    if kind == "BREAKS":
                        breaks += 1
                    print("%-6s %s:%d: %s" % (kind, path, no, line.strip()[:100]))
    print("\n%d script line(s) use `template` as a name (the keyword breaks them)" % breaks)
    sys.exit(1 if breaks else 0)


if __name__ == "__main__":
    main()
''')

# =====================================================================================================================
# tests n560-n563  (hand-computed; REPL redefinition transcripts come with T6)
# =====================================================================================================================
p.new_file("tests/new/n560_template_decl.nash", "template declarations: params, no params, result type, `*`, pragmas, redefinition",
'''# T2a: a template declaration is accepted and runs nothing. Calling a template is round T2b.
template twice(body: untyped) =
  echo "never printed: twice"
  body
  body

template timed(name: string, body: untyped): untyped =
  let t0 = 1
  echo "never printed: ", name
  body

template declareCounter(n: untyped) {.dirty.} =
  var n = 0

template makeVar*(n: untyped, v: int): untyped =
  var n {.inject.} = v

template noParams = echo "never printed: noParams"
template noParamsTyped: untyped = echo "never printed: noParamsTyped"
template withDefault(x: int = 5): untyped = x + 1
template pair(a, b: untyped): untyped = a + b

# the same name again replaces the template (no error); the body is never run
template twice(body: untyped) =
  echo "never printed: twice again"
  body

proc keep(x: int): int = x + 1
echo keep(41)
echo "declared"
''',)
p.new_file("tests/new/n560_template_decl.expected", "expected output of n560", "42\ndeclared\n")

p.new_file("tests/new/n561_err_template_dup_param.nash", "error: duplicate template parameter",
'''# expect-error: Duplicate parameter 'x' in template 'bad'
template bad(x: untyped, y: int, x: string) =
  echo y
echo 1
''')

p.new_file("tests/new/n562_err_template_as_var.nash", "error: `template` is a keyword now, so it is no variable name",
'''# expect-error: Expected variable name
var template = 1
echo template
''')

p.new_file("tests/new/n563_err_template_in_proc.nash", "error: a template must be declared at the top level",
'''# expect-error: templates must be declared at the top level
proc outer() =
  template inner() = echo 1
  echo 2
outer()
''')

# =====================================================================================================================
# docs (R8): revision 141
# =====================================================================================================================
p.edit("ARCHITECTURE.md", "revision line", "**Revision 140** (2026-12-19).", "**Revision 141** (2026-12-19).")

p.edit("docs/HISTORY.md", "history entry rev 141",
"""477 = 467 + 10, so the baseline before T1 was 467, not the 466 of rev 137.
""",
"""477 = 467 + 10, so the baseline before T1 was 467, not the 466 of rev 137.
* **Rev 141** (2026-12-19), `tmpl-2a-declare-capture` (roadmap 25, round T2a; base `f0176d3` + T1; NOT yet run by the maintainer): `template` is a keyword (06: lexed as `tokProc`, in `nashKeywordList`; 16 `NashKeywords`) and a declaration `template name[*][(params)][: ret] [{.pragmas.}] = body` is parsed (07) into an `skProc` with `procIsTemplate`, `procTemplateDirty` (`{.dirty.}`) and `procTemplateId` (04); the tokens of the body are kept in `templateSources`. Generic templates and template operators are a ParseError, a duplicate parameter name is a ParseError, `template` in expression position is a ParseError. The checker (11) registers the declaration in the new global `tc.templates` (08, mirrored in `TcSnapshot`, 21), only at the top level (TypeError otherwise), a later template of the same name replaces it; the VM (15) runs nothing for it. Call spans (D3 option B): the parser keeps the tokens of every parse in `srcTokens` (07, one stream per `parseProgram`, `reparseGeneric` and string-interpolation sub-parse) and every paren call, UFCS call and command call records `Expr.callSrc` / `callLo` / `callHi` (04). No expansion yet: a call of a template is still an ordinary unknown-name call (T2b). `tools/scan_template_names.py`, bench `tests/bench/parse_calls.nash` and a max-RSS column in `tools/run_bench.py`. Tests n560-n563 (expected: 477 + 4 = 481 passed). Behaviour change: `template` is no longer an identifier.
""")

p.edit("docs/STATUS.md", "work board: T1 green, T2a delivered",
"""plan delivered (rev 138); T1 `tmpl-1-pragma-syntax` delivered (rev 139, not yet run); state per round: 25.7 |""",
"""plan delivered (rev 138); T1 `tmpl-1-pragma-syntax` done (rev 139, confirmed green at rev 140); T2a `tmpl-2a-declare-capture` delivered (rev 141, not yet run); state per round: 25.7 |""")

p.edit("docs/roadmaps/25-templates.md", "25.7: T2a row",
"""| T2a | `tmpl-2a-declare-capture` | not started | n560-n563 | bench `parse_calls` |""",
"""| T2a | `tmpl-2a-declare-capture` | delivered (rev 141, base `f0176d3` + T1), NOT yet run; expected 481 tests | n560-n563 | 04 (6 fields), 06, 07, 08, 11, 15, 16, 21; bench `parse_calls` (numbers: after the maintainer's run); hand-off: 25.9 |""")

p.edit("docs/roadmaps/25-templates.md", "25.9: T2a notes",
"""Compile risks to check first if the build fails: `const supportedPragmas` + `notin` on an array of strings (07), the set `{'.', '0'..'9'}` in the lexer, the three new `Stmt` fields.""",
"""Compile risks to check first if the build fails: `const supportedPragmas` + `notin` on an array of strings (07), the set `{'.', '0'..'9'}` in the lexer, the three new `Stmt` fields.
* **T2a (rev 141, NOT yet run).** Done as planned: the keyword, the declaration, `tc.templates` (+ `TcSnapshot`), the VM guard, the call spans (D3, option B, no fall-back needed yet: the cost is to be measured with `tests/bench/parse_calls.nash` and `tools/run_bench.py`, which now prints the max RSS; run it before and after the patch and write the numbers here). Details a later round needs: (1) the tokens of a template BODY are `templateSources[s.procTemplateId]`, from the first token after `=` to the end of the body: a one-line body ends with its newline, a block body starts with `tokNewline`, `tokIndent` and ends with the closing `tokDedent`; the parameters are in `procParams` (types `untyped` / `typed` stay `tnNamed`, they are resolved nowhere in T2a); `procPragmas` holds the names given after the header and `procTemplateDirty` is `"dirty" in procPragmas`. (2) The body was parsed once with the ordinary statement parser, so a body that does not parse as statements is rejected at the declaration (D3 validation); `procBody` is that AST (unchecked, like the body of a generic proc). A doc string is cut off the body AST like for a proc, but NOT from `templateSources`. (3) Spans: `srcTokens[e.callSrc][e.callLo ..< e.callHi]` is the whole call, valid only when `callHi > 0 and callSrc > 0`. Recorded for the paren call (postfix loop of `parsePrimary`, `callLo` = first token of the postfix chain, so `r.f(a)` and `f(a)(b)` start at `r` / `f`), for the command call (`parseCommandCall`, and the method-chain form in `parseExprOrCommand` / `parseEchoArg`); NOT recorded for the internal `fmt:float` and `x.fromJson(...)` calls. The streams: `parseProgram`, `reparseGeneric` (every instance makes a stream) and the sub-parser of a string interpolation each register their own (`reserveSrc`, tokens moved in when the parse ends; index 0 is a placeholder). A string-interpolation call `"{tmpl(x)}"` therefore has its own stream and the span is relative to it. The tokens of a stream are the tokens as parsed, i.e. after `resolveParenBlocks`. (4) Registry: `tc.templates: Table[string, seq[Stmt]]`, one entry per name (`@[s]`), declared only at the top level; a template does NOT enter any scope, so it neither clashes with nor hides a proc, a variable or a type at declaration time (D6: the call-site decision comes with T2b). (5) `tc.templates` is consulted by `gwKnown` (11) only, so a generic body may call a template name. (6) NOT done from the T2a text: the call of a template does not report `template expansion is not implemented yet` (the head of the `ekCall` branch in 10 was not sent); a call is today an ordinary unknown-name call. T2b writes that decision point anyway. (7) F13: the only uses of the word in `tests/` are two `.expected` files (T1 note); `tools/scan_template_names.py` re-checks that. Behaviour changes: `template` is a keyword, so `var template`, `proc template`, a parameter or field named `template` and `x.template` are now errors.""")

p.run()
