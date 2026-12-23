#!/usr/bin/env python3
"""
A value in a trailing `if` / `case` / `try` that would be silently dropped is now a TypeError (as in Nim).
Run from the repository root:  python3 tools/patch_tail_value.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-tail-value",
          title="error when a trailing if/case/try drops a value")

# base commit seen by the author: 1aaf4e2 (dev-lsp)

p.edit("src/10_typechecker_expr.nim", "a trailing `quit` always leaves",
"""  of skExpr:
    let t = st.exprStmt.typ
    if t.isNil or t.kind == tkVoid: return 0
    if sameType(retT, t): return 1
""",
"""  of skExpr:
    let x = st.exprStmt
    if x.kind == ekCall and not x.callUser and x.callTarget.kind == ekIdent and x.callTarget.identName == "quit":
      return 2                             # never comes back, like `raise`
    let t = x.typ
    if t.isNil or t.kind == tkVoid: return 0
    if sameType(retT, t): return 1
""")

p.edit("src/10_typechecker_expr.nim", "new check: dropped tail value",
"""# ---- exceptions: built-in hierarchy (child, parent); parents are listed before children ----
""",
"""# ---- a tail value that would be dropped ----
# The first value leaf of a tail statement, or nil. Only meaningful when tailValueKind is 0: convertTailValue then
# rewrites nothing, so every such value would be lost. A shell statement that gives an exit code is not counted.
proc droppedTailValue(st: Stmt): Expr
proc droppedTailValueSeq(stmts: seq[Stmt]): Expr =
  if stmts.len == 0: return nil
  droppedTailValue(stmts[^1])

proc droppedTailValue(st: Stmt): Expr =
  case st.kind
  of skGroup:
    return droppedTailValueSeq(st.grpStmts)
  of skExpr:
    let x = st.exprStmt
    if x.typ.isNil or x.typ.kind in {tkVoid, tkNil}: return nil
    if x.kind == ekShell and x.shMode == smExitCode: return nil
    return x
  of skIf:
    for br in st.ifBranches:
      let r = droppedTailValueSeq(br.body)
      if not r.isNil: return r
    return droppedTailValueSeq(st.ifElse)
  of skCase:
    for br in st.caseBranches:
      let r = droppedTailValueSeq(br.body)
      if not r.isNil: return r
    return droppedTailValueSeq(st.caseElse)
  of skTry:
    var r = droppedTailValueSeq(st.tryBody)
    if not r.isNil: return r
    if st.hasExcept:
      r = droppedTailValueSeq(st.exceptBody)
      if not r.isNil: return r
    for br in st.excMore:
      r = droppedTailValueSeq(br.body)
      if not r.isNil: return r
    return nil
  else:
    return nil

# RULE(dropped tail value): in a proc / lambda with a result type, a value in tail position is either returned or an
# error (as in Nim). Call it before convertTailValue.
proc checkTailNotDropped(tc: TypeChecker, stmts: seq[Stmt], retT: NType) =
  if stmts.len == 0 or tailValueKind(stmts[^1], retT) != 0: return
  let x = droppedTailValue(stmts[^1])
  if x.isNil: return
  if not sameType(retT, x.typ):
    cfail("TypeError", "Return type mismatch: expected " & $retT & ", got " & $x.typ, x.line, tc.curFile)
  cfail("TypeError", "Value of type " & $x.typ & " is not used: the trailing 'if' / 'case' / 'try' does not give a value " &
        "on every path (add 'else', or use 'return', 'result =' or 'discard')", x.line, tc.curFile)

# ---- exceptions: built-in hierarchy (child, parent); parents are listed before children ----
""")

p.edit("src/10_typechecker_expr.nim", "check lambda bodies",
"""        if i == e.lamBody.len - 1 and retT.kind != tkVoid:
          convertTailValue(e.lamBody, retT)
""",
"""        if i == e.lamBody.len - 1 and retT.kind != tkVoid:
          tc.checkTailNotDropped(e.lamBody, retT)
          convertTailValue(e.lamBody, retT)
""")

p.edit("src/11_typechecker_stmt.nim", "check proc bodies",
"""                s.procBody[i].line, tc.curFile)
        convertTailValue(s.procBody, retT)
""",
"""                s.procBody[i].line, tc.curFile)
        tc.checkTailNotDropped(s.procBody, retT)
        convertTailValue(s.procBody, retT)
""")

p.new_file("tests/new/n725_tail_value_ok.nash", "valid forms without else",
'''proc early(s: string): string =
  if s == "a":
    return "A"
  elif s == "b":
    return "B"

proc viaResult(s: string): string =
  if s == "a":
    result = "A"

proc dropped(s: string): string =
  result = "kept"
  if s == "a":
    discard "A"

proc leaves(s: string): string =
  if s == "a":
    "A"
  else:
    quit(1)

echo early("b")
echo early("z") & "."
echo viaResult("a")
echo dropped("a")
echo leaves("a")
''')

p.new_file("tests/new/n725_tail_value_ok.expected", "expected output",
"""B
.
A
kept
A
""")

p.new_file("tests/new/n726_tail_if_no_else.nash", "if without else",
'''# expect-error: Value of type string is not used
proc runtime(s: string): string =
  if s == "py":
    "python3"
  elif s == "js":
    return "node"
echo runtime("py")
''')

p.new_file("tests/new/n727_tail_case_no_else.nash", "case without else",
'''# expect-error: Value of type string is not used
proc name(n: int): string =
  case n
  of 1:
    "one"
echo name(1)
''')

p.new_file("tests/new/n728_tail_lambda_no_else.nash", "lambda body",
'''# expect-error: Value of type string is not used
let f = proc(n: int): string =
  if n == 1:
    "one"
echo f(1)
''')

p.new_file("tests/new/n729_tail_void_branch.nash", "complete if with a void branch",
'''# expect-error: Value of type string is not used
proc name(n: int): string =
  if n == 1:
    "one"
  else:
    echo "other"
echo name(1)
''')

p.edit("ARCHITECTURE.md", "6.4: the rule",
"""("Return type mismatch"); a void last expression is allowed when `result` was assigned earlier. A converter is
""",
"""("Return type mismatch"); a void last expression is allowed when `result` was assigned earlier. A value in a trailing
`if` / `case` / `try` that cannot be returned (a missing `else`, a branch without a value) is also a `TypeError`
(`checkTailNotDropped`, 10), for procs and lambdas; a trailing `quit` counts as leaving. A converter is
""")

p.edit("ARCHITECTURE.md", "revision 206", "**Revision 205** (2026-12-24).", "**Revision 206** (2026-12-24).")

p.edit("docs/HISTORY.md", "history entry",
"""  binary 3138336 bytes and the benchmark baseline recorded (28.13).
""",
"""  binary 3138336 bytes and the benchmark baseline recorded (28.13).
- **Rev 206** (2026-12-24) `claude-tail-value` (base `1aaf4e2`; NOT yet run by the maintainer): a value in a trailing
  `if` / `case` / `try` that would be silently dropped is a `TypeError`; tests n725-n729.
""")

p.run()
