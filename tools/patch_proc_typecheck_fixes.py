#!/usr/bin/env python3
"""
Fixes three related bugs found while checking TcSnapshot (core bugs, reproducible in script files too):

  1. `proc f(x: string): string = 5` was accepted: a last-expression whose type does not match the
     declared return type was silently ignored (result stayed ""). Now: TypeError "Return type mismatch".
  2. `converter c(x: int): string = 5` was accepted and SEGFAULTED when used: the converter was registered
     in tc.convs BEFORE its own body was checked, so coerceTo() wrapped the body `5` into `c(5)` -> infinite
     recursion at run time. Now the converter is registered after its body has been checked.
  3. `proc s(a: string) = echo a` (statement on the same line as `=`) was a parse error because the
     one-line body was parsed with parseExpr; now parseStmt (same as parseBlock's single-line form).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-proc-typecheck-fixes",
          title="implicit return mismatch error, converter self-recursion, one-line proc body statement",
          requires=[])

# base commit seen by the author: unknown (snapshot taken from the uploaded code.txt)

# ---- 1. implicit return: mismatching non-void last expression is an error ---------------------------------
p.edit("src/11_typechecker_stmt.nim", "error when the last expression does not match the return type",
"""        if tc.coerceTo(s.procBody[i].exprStmt, exprT, retT):
          s.procBody[i] = Stmt(line: s.procBody[i].line, kind: skReturn, retExpr: s.procBody[i].exprStmt)
          continue
""",
"""        if tc.coerceTo(s.procBody[i].exprStmt, exprT, retT):
          s.procBody[i] = Stmt(line: s.procBody[i].line, kind: skReturn, retExpr: s.procBody[i].exprStmt)
          continue
        # NOTE(design): a void last expression is fine (`result` was assigned earlier); any other type must fit.
        if not exprT.isNil and exprT.kind notin {tkVoid, tkNil}:
          cfail("TypeError", "Return type mismatch: expected " & $retT & ", got " & $exprT,
                s.procBody[i].line, tc.curFile)
""")

# ---- 2. converter: register in tc.convs only after its body was checked --------------------------------
p.edit("src/11_typechecker_stmt.nim", "do not register the converter before its body (removes the early block)",
"""    s.procSlot = pSlot
    if s.procIsConv:
      var keptConvs: seq[tuple[name: string, info: SymInfo]]
      for cv in tc.convs:
        if not (cv.name == s.procName and sigKey(cv.info.typ) == sigKey(fnT)): keptConvs.add(cv)
      keptConvs.add((s.procName, tc.scope.syms[s.procName]))
      tc.convs = keptConvs

    let savedScope = tc.scope
""",
"""    s.procSlot = pSlot
    # INVARIANT: a converter is added to tc.convs only AFTER its body was checked (see the end of this
    # branch); otherwise coerceTo() could wrap the body into a call of the converter itself.
    let convInfo = (if s.procIsConv: tc.scope.syms[s.procName] else: SymInfo())

    let savedScope = tc.scope
""")

p.edit("src/11_typechecker_stmt.nim", "register the converter after its body was checked",
"""    tc.curProcId = savedProcId
    tc.curLocalCount = savedLocalCount

  of skReturn:
""",
"""    tc.curProcId = savedProcId
    tc.curLocalCount = savedLocalCount
    if s.procIsConv:
      var keptConvs: seq[tuple[name: string, info: SymInfo]]
      for cv in tc.convs:
        if not (cv.name == s.procName and sigKey(cv.info.typ) == sigKey(fnT)): keptConvs.add(cv)
      keptConvs.add((s.procName, convInfo))
      tc.convs = keptConvs

  of skReturn:
""")

# ---- 3. one-line proc body may be any statement (echo, assignment, ...) --------------------------------
p.edit("src/07_parser.nim", "single-line proc body: parse a statement, not only an expression",
"""    else:
      let e = p.parseExpr()
      discard p.match(tokNewline)
      body = @[Stmt(line: ln, kind: skExpr, exprStmt: e)]
    var genId = 0
""",
"""    else:
      body = @[p.parseStmt()]      # parseStmt consumes the line end itself (same as parseBlock's one-line form)
    var genId = 0
""")

# ---- tests ---------------------------------------------------------------------------------------------
p.new_file("tests/new/n60_proc_tail_mismatch.nash", "implicit return of the wrong type is an error",
"""# expect-error: Return type mismatch
proc f(x: string): string = 5
echo f("a")
""")

p.new_file("tests/new/n61_converter_self_recursion.nash", "converter whose body has the wrong type is an error",
"""# expect-error: Return type mismatch
converter c(x: int): string = 5
echo 1
""")

p.new_file("tests/new/n62_proc_oneline_stmt.nash", "one-line proc body may be a statement",
"""proc s(a: string) = echo a
proc t(a: int) = echo a + 1
s("hi")
t(2)
""")

p.new_file("tests/new/n62_proc_oneline_stmt.expected", "expected output of n62",
"""hi
3
""")

p.new_file("tests/new/n63_call_without_converter.nash", "int passed to a string parameter without a converter is an error",
"""# expect-error: expects string
proc s(a: string) =
  echo a
s(1)
""")

p.new_file("tests/new/n64_converter_still_works.nash", "regression: a valid converter still applies",
"""converter toStr(x: int): string = $x
proc s(a: string) =
  echo a
s(5)
""")

p.new_file("tests/new/n64_converter_still_works.expected", "expected output of n64",
"""5
""")

p.run()
