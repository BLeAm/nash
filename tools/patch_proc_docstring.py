#!/usr/bin/env python3
"""
proc-docstring (rev 71): `?someProc` shows parameter names, `var`, default values and the doc string of a user proc.

  * 07: a plain string literal ALONE on the first line of a block body is the doc string of the proc when
        (more statements follow  OR  the proc returns void); it is dropped from the body when more statements follow.
        A one-line body (`proc f() = "x"`) and a string that is the only statement of a value-returning proc
        (`proc f(): string =` + `"x"`) are values, never docs. `{` has no meaning: only `fmt"..."` / `&"..."` interpolate.
        `ParamDecl.defaultSrc` records the default value as source text (before the checker rewrites the expression).
  * 04: `NType.procDoc` (tkProc), `ProcParamType.defaultSrc`, `ParamDecl.defaultSrc`, `Stmt.procDoc`, helpers
        `exprToSrc` and `cleanDocString`. `$` of a proc type is NOT changed (error messages, sigKey).
  * 11: copies `procDoc` / `defaultSrc` into the declared proc type.
  * 21: `?name`, `?alias.name`: `proc name(a: int, b: string = "x"): int` + `Docstring:`; all overloads; generic templates.
  * 24: `:procs` prints the same signature (+ first doc line).
  * 22 / ARCHITECTURE.md: manual and docs (rev 71).

Run from the repository root:  python3 tools/patch_proc_docstring.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-proc-docstring",
          title="doc strings of procs + parameter names and defaults in `?proc` / `:procs`",
          requires=[])

# base commit seen by the author: 12a41ab (ARCHITECTURE.md rev 70)

# ----------------------------------------------------------------------------------------------------------------------
# 04_types_ast.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/04_types_ast.nim", "ProcParamType: default value as source text",
r"""    hasDefault: bool
    defaultExpr: Expr

  NType = ref object
""",
r"""    hasDefault: bool
    defaultExpr: Expr
    defaultSrc: string          # the default value as written (display only: `?name`, `:procs`; empty = not recorded)

  NType = ref object
""")

p.edit("src/04_types_ast.nim", "NType tkProc: doc string",
r"""      procIsIter: bool
      procIsPure: bool

  TypeNodeKind = enum
""",
r"""      procIsIter: bool
      procIsPure: bool
      procDoc: string             # doc string of a user proc (07 extracts it, 11 copies it); display only, not part of the type identity

  TypeNodeKind = enum
""")

p.edit("src/04_types_ast.nim", "ParamDecl: default value as source text",
r"""    isVar: bool
    defaultExpr: Expr
""",
r"""    isVar: bool
    defaultExpr: Expr
    defaultSrc: string          # exprToSrc(defaultExpr), taken by the parser before the checker can rewrite the expression
""")

p.edit("src/04_types_ast.nim", "Stmt skProc: doc string",
r"""      procGenericId: int          # index into the parser's table of generic declaration tokens
""",
r"""      procGenericId: int          # index into the parser's table of generic declaration tokens
      procDoc: string             # doc string (cleaned), empty when the proc has none; see the rule at the `tokProc` branch of parseStmt (07)
""")

p.edit("src/04_types_ast.nim", "helpers exprToSrc / cleanDocString (display only)",
r"""  if t.isRef and t.kind != tkHtml: result = "ref " & result
""",
r"""  if t.isRef and t.kind != tkHtml: result = "ref " & result

# ---- display helpers: a default value as source text, and a doc string without its source indentation (rev 71) ----
# `exprToSrc` is called by the parser (07) right after it parsed a default value, i.e. BEFORE the checker rewrites the expression
# in place (6.2), and by `?name` / `:procs` (21) as a fallback. It is display only: a form it does not know prints as `...`.
proc exprToSrc(e: Expr): string

proc srcOperand(x: Expr): string =
  if not x.isNil and x.kind in {ekBinary, ekIfExpr}: "(" & exprToSrc(x) & ")"
  else: exprToSrc(x)

proc exprToSrc(e: Expr): string =
  if e.isNil: return ""
  case e.kind
  of ekInt: result = $e.intVal
  of ekFloat: result = $e.floatVal
  of ekBool: result = $e.boolVal
  of ekNil: result = "nil"
  of ekStr:
    result = "\"" & e.strVal.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n") & "\""
  of ekIdent: result = e.identName
  of ekUnary:
    let sp = if e.unOp.len > 0 and e.unOp[^1] in {'a'..'z', 'A'..'Z'}: " " else: ""
    result = e.unOp & sp & srcOperand(e.unExpr)
  of ekBinary:
    result = srcOperand(e.binLeft) & " " & e.binOp & " " & srcOperand(e.binRight)
  of ekIfExpr:
    result = "if " & exprToSrc(e.ifeCond) & ": " & exprToSrc(e.ifeThen) & " else: " & exprToSrc(e.ifeElse)
  of ekSeqLit:
    var items: seq[string]
    for x in e.seqItems: items.add(exprToSrc(x))
    result = "@[" & items.join(", ") & "]"
  of ekTupleLit:
    var items: seq[string]
    for ti in e.tupItems: items.add((if ti.name.len > 0: ti.name & ": " else: "") & exprToSrc(ti.val))
    result = "(" & items.join(", ") & ")"
  of ekDot:
    result = srcOperand(e.dotTarget) & "." & e.dotField
  of ekCall:
    var args: seq[string]
    for a in e.callArgs: args.add(exprToSrc(a))
    for na in e.callNamed: args.add(na.name & " = " & exprToSrc(na.val))
    result = exprToSrc(e.callTarget) & "(" & args.join(", ") & ")"
  else:
    result = "..."

# Python's `inspect.cleandoc`: the first line is stripped, the common indentation of the other lines is removed, blank lines at
# the start and at the end are dropped. A one-line doc string stays as it is (trimmed).
proc cleanDocString(s: string): string =
  let lines = s.replace("\r", "").split('\n')
  var minInd = high(int)
  for i in 1 ..< lines.len:
    let st = lines[i].strip(trailing = false)
    if st.len > 0: minInd = min(minInd, lines[i].len - st.len)
  if minInd == high(int): minInd = 0
  var cleaned: seq[string]
  for i, l in lines:
    if i == 0: cleaned.add(l.strip())
    else: cleaned.add((if l.len > minInd: l.substr(minInd) else: "").strip(leading = false))
  while cleaned.len > 0 and cleaned[0].len == 0: cleaned.delete(0)
  while cleaned.len > 0 and cleaned[^1].len == 0: cleaned.setLen(cleaned.len - 1)
  result = cleaned.join("\n")
""")

# ----------------------------------------------------------------------------------------------------------------------
# 07_parser.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/07_parser.nim", "parseParamList: remember the default as source text (1/3)",
r"""      var defExpr: Expr = nil
""",
r"""      var defExpr: Expr = nil
      var defSrc = ""
""")

p.edit("src/07_parser.nim", "parseParamList: remember the default as source text (2/3)",
r"""          defExpr = p.parseExpr()
""",
r"""          defExpr = p.parseExpr()
          defSrc = exprToSrc(defExpr)
""")

p.edit("src/07_parser.nim", "parseParamList: remember the default as source text (3/3)",
r"""        result.add(ParamDecl(name: n, typ: t, isVar: isVar, defaultExpr: defExpr))""",
r"""        result.add(ParamDecl(name: n, typ: t, isVar: isVar, defaultExpr: defExpr, defaultSrc: defSrc))""")

p.edit("src/07_parser.nim", "proc declaration: extract the doc string",
r"""    var body: seq[Stmt]
    if p.cur.kind == tokNewline:
      body = p.parseBlock()
    else:
      body = @[p.parseStmt()]      # parseStmt consumes the line end itself (same as parseBlock's one-line form)
    var genId = 0
""",
r"""    var body: seq[Stmt]
    var procDoc = ""
    if p.cur.kind == tokNewline:
      body = p.parseBlock()
      # RULE(doc string, rev 71; shown by `?name`, 21): a plain string literal (`"..."`, `'...'`, a triple-quoted string, `r"..."`; an
      # interpolated `fmt"..."` / `&"..."` is another token and never matches) that is the whole FIRST statement of a block body
      # is the doc when more statements follow OR the proc returns void. With more statements it is removed from the body (no run
      # time cost); as the only statement of a void proc it stays (an empty body is never produced). As the only statement of a
      # value-returning proc it is the result, and a one-line body (`proc f() = "x"`, the `else` branch) is never a doc.
      if body.len > 0 and body[0].kind == skExpr and body[0].exprStmt.kind == ekStr and
         (body.len > 1 or (ret.kind == tnNamed and ret.tnName == "void")):
        procDoc = cleanDocString(body[0].exprStmt.strVal)
        if body.len > 1: body.delete(0)
    else:
      body = @[p.parseStmt()]      # parseStmt consumes the line end itself (same as parseBlock's one-line form)
    var genId = 0
""")

p.edit("src/07_parser.nim", "proc declaration: store the doc string",
r"""procGenericNames: gNames, procGenericConstraints: gCons, procGenericId: genId)""",
r"""procGenericNames: gNames, procGenericConstraints: gCons, procGenericId: genId,
                procDoc: procDoc)""")

# ----------------------------------------------------------------------------------------------------------------------
# 11_typechecker_stmt.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/11_typechecker_stmt.nim", "declared proc type keeps the default source text",
r"""hasDefault: not p.defaultExpr.isNil, defaultExpr: p.defaultExpr))""",
r"""hasDefault: not p.defaultExpr.isNil, defaultExpr: p.defaultExpr,
                               defaultSrc: p.defaultSrc))""")

p.edit("src/11_typechecker_stmt.nim", "declared proc type keeps the doc string",
r"""procIsPure: s.procIsFunc)
    s.procResolvedType = fnT""",
r"""procIsPure: s.procIsFunc, procDoc: s.procDoc)
    s.procResolvedType = fnT""")

# ----------------------------------------------------------------------------------------------------------------------
# 21_repl_engine.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/21_repl_engine.nim", "helpers: signature with parameter names, defaults and doc string",
r"""# `?alias`: file, import filters and the exported names of a module, grouped.
proc inspectModule(""",
r"""# ---- user procs in `?name`, `?alias.name` and `:procs` (rev 71): parameter names, `var`, defaults and the doc string ----
# NOTE(design): `$` of a proc type (04) stays `proc(string, int): string` (error messages, sigKey); only these helpers print names.
proc typeNodeSrc(tn: TypeNode): string =
  if tn.isNil: return "?"
  case tn.kind
  of tnNamed:
    result = (if tn.tnModule.len > 0: tn.tnModule & "." else: "") & tn.tnName
    if tn.tnArgs.len > 0:
      var a: seq[string]
      for x in tn.tnArgs: a.add(typeNodeSrc(x))
      result.add("[" & a.join(", ") & "]")
  of tnSeq:
    result = "seq[" & typeNodeSrc(tn.tnSeqElem) & "]"
  of tnTable:
    result = "Table[" & typeNodeSrc(tn.tnTabKey) & ", " & typeNodeSrc(tn.tnTabVal) & "]"
  of tnTuple:
    var a: seq[string]
    for f in tn.tnTupFields: a.add((if f.name.len > 0: f.name & ": " else: "") & typeNodeSrc(f.typ))
    result = "tuple[" & a.join(", ") & "]"
  of tnProc:
    var a: seq[string]
    for f in tn.tnProcParams: a.add((if f.isVar: "var " else: "") & typeNodeSrc(f.typ))
    result = "proc(" & a.join(", ") & ")"
    if not tn.tnProcRet.isNil and not (tn.tnProcRet.kind == tnNamed and tn.tnProcRet.tnName == "void"):
      result.add(": " & typeNodeSrc(tn.tnProcRet))
  of tnEnum: result = "enum"
  of tnObject: result = "object"
  if tn.isRef: result = "ref " & result

proc procDeclName(name: string): string =
  if isPlainIdent(name): name else: "`" & name & "`"

# `proc add2(a: int, b: int = 1): int` (iterator / func likewise); a void result is not printed.
proc procSigStr(name: string, t: NType): string =
  let kw = if t.procIsIter: "iterator" elif t.procIsPure: "func" else: "proc"
  var ps: seq[string]
  for p in t.procParams:
    var s = (if p.name.len > 0: p.name & ": " else: "") & (if p.isVar: "var " else: "") & $p.typ
    if p.hasDefault:
      var ds = p.defaultSrc
      if ds.len == 0 and not p.defaultExpr.isNil: ds = exprToSrc(p.defaultExpr)
      if ds.len == 0: ds = "..."
      s.add(" = " & ds)
    ps.add(s)
  result = kw & " " & procDeclName(name) & "(" & ps.join(", ") & ")"
  if not t.procRet.isNil and t.procRet.kind != tkVoid: result.add(": " & $t.procRet)

# `proc name[T: A | B](x: T, n: int = 0): T` of a generic template (still the parsed declaration).
proc genericProcSigStr(name: string, s: Stmt): string =
  let kw = if s.procIsIter: "iterator" elif s.procIsFunc: "func" elif s.procIsConv: "converter" else: "proc"
  var gs: seq[string]
  for i, g in s.procGenericNames:
    var c = g
    if i < s.procGenericConstraints.len and s.procGenericConstraints[i].len > 0:
      c.add(": " & s.procGenericConstraints[i].join(" | "))
    gs.add(c)
  var ps: seq[string]
  for p in s.procParams:
    var x = p.name & ": " & (if p.isVar: "var " else: "") & typeNodeSrc(p.typ)
    if not p.defaultExpr.isNil:
      var ds = p.defaultSrc
      if ds.len == 0: ds = exprToSrc(p.defaultExpr)
      if ds.len == 0: ds = "..."
      x.add(" = " & ds)
    ps.add(x)
  result = kw & " " & procDeclName(name) & "[" & gs.join(", ") & "](" & ps.join(", ") & ")"
  if not s.procRet.isNil and not (s.procRet.kind == tnNamed and s.procRet.tnName == "void"):
    result.add(": " & typeNodeSrc(s.procRet))

proc colorSig(tc: TypeChecker, sig: string): string =
  result = sig
  try: result = highlightNashLine(sig, tc)
  except CatchableError: discard

proc procSigColored(tc: TypeChecker, name: string, t: NType): string =
  colorSig(tc, procSigStr(name, t))

proc docFirstLine(doc: string): string =
  let nl = doc.find('\n')
  if nl < 0: doc else: doc[0 ..< nl]

proc printDocstring(doc: string) =
  if doc.len == 0: return
  let lines = doc.split('\n')
  echo CBold & CCyan & "Docstring:" & CReset & "  " & lines[0]
  for i in 1 ..< lines.len: echo " ".repeat(12) & lines[i]

proc printProcSigDoc(tc: TypeChecker, name: string, t: NType) =
  echo CBold & CCyan & "Signature:" & CReset & "  " & procSigColored(tc, name, t)
  printDocstring(t.procDoc)

# Every overload of `name` that the checker offers (`info` first), one `Signature:` (+ `Docstring:`) block each.
proc printUserProcOverloads(tc: TypeChecker, name: string, info: SymInfo) =
  var cands = @[info]
  cands.add(tc.collectProcCandidates(name))
  var seen: seq[string]
  for c in cands:
    if c.typ.isNil or c.typ.kind != tkProc: continue
    let k = sigKey(c.typ)
    if k in seen: continue
    seen.add(k)
    printProcSigDoc(tc, name, c.typ)

proc printGenericTemplates(tc: TypeChecker, name: string, tmpls: seq[Stmt]) =
  for s in tmpls:
    if s.isNil or s.kind != skProc: continue
    echo CBold & CCyan & "Signature:" & CReset & "  " & colorSig(tc, genericProcSigStr(name, s))
    printDocstring(s.procDoc)

# `?alias`: file, import filters and the exported names of a module, grouped.
proc inspectModule(""")

p.edit("src/21_repl_engine.nim", "?alias.member: all overloads with names, defaults and doc",
r"""    echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & qn & CReset
    for c in cands:
      echo CBold & CCyan & "Signature:" & CReset & "  " & $c.typ
""",
r"""    echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & qn & CReset
    for c in cands:
      printProcSigDoc(tc, member, c.typ)
""")

p.edit("src/21_repl_engine.nim", "?alias.member: a single procedure",
r"""        echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & qn & CReset
        echo CBold & CCyan & "Signature:" & CReset & "  " & $info.typ
""",
r"""        echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & qn & CReset
        printProcSigDoc(tc, member, info.typ)
""")

p.edit("src/21_repl_engine.nim", "?alias.member: generic templates",
r"""    echo CBold & CCyan & "Generic proc:" & CReset & " " & qn & CDim & "  (" & $gps.len & " template(s))" & CReset
""",
r"""    echo CBold & CCyan & "Generic proc:" & CReset & " " & qn & CDim & "  (" & $gps.len & " template(s))" & CReset
    printGenericTemplates(tc, member, gps)
""")

p.edit("src/21_repl_engine.nim", "?name: generic procs",
r"""  if name in tc.globalScope.syms:
""",
r"""  if name in tc.genericProcs:
    foundAny = true
    echo CBold & CCyan & "Generic proc:" & CReset & " " & CBold & CYellow & name & CReset &
         CDim & "  (" & $tc.genericProcs[name].len & " template(s))" & CReset
    printGenericTemplates(tc, name, tc.genericProcs[name])

  if name in tc.globalScope.syms:
""")

p.edit("src/21_repl_engine.nim", "?name: a user proc (all overloads, names, defaults, doc)",
r"""      echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & name & CReset
      echo CBold & CCyan & "Signature:" & CReset & "  " & $info.typ
""",
r"""      echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & name & CReset
      printUserProcOverloads(tc, name, info)
""")

# ----------------------------------------------------------------------------------------------------------------------
# 24_repl_loop.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/24_repl_loop.nim", ":procs prints the same signature as ?name",
r"""            echo "  ", CYellow & name & CReset, ": ", $info.typ
""",
r"""            let pdoc = docFirstLine(info.typ.procDoc)
            echo "  ", procSigColored(tc, name, info.typ), (if pdoc.len > 0: CDim & "   # " & pdoc & CReset else: "")
""")

# ----------------------------------------------------------------------------------------------------------------------
# 22_pager_manual.nim (keep lines <= 78 columns, check_sync check 6)
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/22_pager_manual.nim", "manual, section 6: doc strings",
r"""  User procs shadow builtins of the same name when their types fit.
""",
r"""  User procs shadow builtins of the same name when their types fit.
  Doc string: a string literal alone on the first line of a block body,
  followed by more statements (or in a proc that returns nothing), is the
  documentation of the proc; `?name` prints it. As the only statement of a
  proc that returns a value it is the result, not a doc; a one-line body
  (`proc f() = "x"`) is never a doc. Only fmt"..." / &"..." interpolate.
""")

p.edit("src/22_pager_manual.nim", "manual, section 12: ?name of a proc",
r"""                    builtin, type or expression (`xs?` lists its methods)
""",
r"""                    builtin, type or expression (`xs?` lists its methods)
                    a user proc: parameter names, defaults, doc string
""")

p.edit("src/22_pager_manual.nim", "manual, section 12: :procs",
r"""  :procs            user procs and their types
""",
r"""  :procs            user procs: signature and first line of the doc string
""")

# ----------------------------------------------------------------------------------------------------------------------
# ARCHITECTURE.md (R8)
# ----------------------------------------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "revision number",
r"""**Revision 70** (2026-12-06)""",
r"""**Revision 71** (2026-12-06)""")

p.edit("ARCHITECTURE.md", "history line rev 71",
r"""n344, n344b, n345-n350 (confirmed green: 275 passed, `check_sync` in sync).
""",
r"""n344, n344b, n345-n350 (confirmed green: 275 passed, `check_sync` in sync).
rev 71 = `proc-docstring`: doc strings of procs (a plain string literal alone on the first line of a block body, followed by more statements or in a void proc: `Stmt.procDoc`, `NType.procDoc`, `cleanDocString`, 04/07/11); `?name`, `?alias.name` and `:procs` print parameter names, `var`, default values (`ParamDecl.defaultSrc`, `ProcParamType.defaultSrc`, `exprToSrc`) and the doc string for every overload and for generic templates (`procSigStr`, `genericProcSigStr`, `printUserProcOverloads`, 21; 24); manual sections 6 and 12 (22); test n351 (not yet run by the maintainer: expected 276 tests = 275 + 1; REPL transcript tests still to add).
""")

p.edit("ARCHITECTURE.md", "section 8: doc string rule",
r"""  importing file is searched before the working directory.

---

## 9. Builtins and docs""",
r"""  importing file is searched before the working directory.
* **Doc strings of procs (rev 71, 07 `tokProc` branch).** `proc f(x: int): int =` followed on the next lines by a plain string literal (`"..."`, `'...'`, a triple-quoted string, `r"..."`; NOT `fmt"..."` / `&"..."`, which are `tokFmtStr`, so a `{` inside a plain string means nothing) that is the whole first statement of the block body. It is the doc when more statements follow, or when the proc returns void; with more statements it is removed from `procBody` (nothing runs at call time), as the only statement of a void proc it stays as a no-op (an empty body is never produced). It is NOT a doc when it is the only statement of a value-returning proc (`proc f(): string =` + `"hello"`: the result), or when the body is on the `=` line (`proc f() = "x"`). The text goes through `cleanDocString` (04, like Python's `inspect.cleandoc`: the common indentation of lines 2.. is removed, blank edge lines dropped) into `Stmt.procDoc` and, at declaration, `NType.procDoc` (11). Generic procs keep it on the template `Stmt` (printed from `tc.genericProcs`). `procDoc` and `defaultSrc` are display only: `sameType` / `sigKey` / `$` of a proc type do not look at them (error messages keep the form `proc(string, int): string`). Not done: docs of types, fields, modules and local procs (a local proc has a doc but cannot be reached by `?`).

---

## 9. Builtins and docs""")

p.edit("ARCHITECTURE.md", "section 13: REPL side bullet",
r"""A new key binding goes into `ManualSource` (sections 1, 12).
""",
r"""A new key binding goes into `ManualSource` (sections 1, 12).
* Done (rev 71): `?name` / `?alias.name` of a user proc print `proc name(a: int, b: string = "x"): int` (parameter names, `var`, defaults as written, no `: void`) for every overload (`printUserProcOverloads`, `sigKey` removes duplicates) followed by `Docstring:` (21); `?genericName` lists the templates (`genericProcSigStr`); `:procs` uses the same signature and the first doc line (24). Checked by hand until a REPL transcript test exists: `proc f(a: int, b = ...)` shapes, an overload pair, a multi-line triple-quoted doc (continuation lines are indented under the first), a proc without doc (no `Docstring:` line).
""")

# ----------------------------------------------------------------------------------------------------------------------
# tests
# ----------------------------------------------------------------------------------------------------------------------
p.new_file("tests/new/n351_proc_docstring.nash", "doc strings must never change what a proc returns",
r'''# Doc strings of procs (07): a plain string literal alone on the first line of a block body is documentation,
# unless it is the value of the proc. None of this may change the result of a call.
proc oneLiner(): string = "hello"

proc onlyValue(): string =
  "value"

proc docThenValue(): string =
  "this is a doc"
  "value2"

proc docVoid() =
  "doc of a void proc"

proc docVoidThenEcho() =
  "prints something"
  echo "in docVoidThenEcho"

proc docBlock(x: int): int =
  """
  Multi line
  doc.
  """
  result = x + 1

proc plainBraces(): string =
  "text with {braces} is still a plain string"
  "ok"

proc fmtValue(n: int): string =
  &"n={n}"

proc withDefault(a: int, b: int = 10): int =
  "adds a and b"
  a + b

iterator countTo(n: int): int =
  "yields 1..n"
  for i in 1 .. n:
    yield i

proc first[T](xs: seq[T]): T =
  "first element of a seq"
  xs[0]

echo oneLiner()
echo onlyValue()
echo docThenValue()
docVoid()
echo "after docVoid"
docVoidThenEcho()
echo docBlock(41)
echo plainBraces()
echo fmtValue(3)
echo withDefault(1)
echo withDefault(1, 2)
for i in countTo(3): echo i
echo first(@[7, 8, 9])
''')

p.new_file("tests/new/n351_proc_docstring.expected", "expected output of n351",
r'''hello
value
value2
after docVoid
in docVoidThenEcho
42
ok
n=3
11
3
1
2
3
7
''')

p.run()
