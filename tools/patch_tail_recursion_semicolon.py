#!/usr/bin/env python3
"""
Follow-up to claude-proc-typecheck-fixes:

  1. `proc f(x: int): string = if x > 0: 1 else: 2` (also case / try as the last statement) was accepted and
     silently returned "". Now: TypeError "Return type mismatch".
  2. Unbounded recursion (`proc r(n: int): int = r(n + 1) + 1`) crashed the interpreter with SIGSEGV. Now a
     catchable runtime error ResourceExhaustedError "recursion too deep" is raised once the native stack use
     exceeds a fixed budget.
  3. `echo "a"; echo "b"` : `;` separates statements on one line (lexed as a line break).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-tail-recursion-semicolon",
          title="tail if/case/try type mismatch, recursion depth limit, ';' statement separator",
          requires=["claude-proc-typecheck-fixes"])

# base commit seen by the author: unknown (uploaded code.txt + claude-proc-typecheck-fixes applied)

# ---- 1. tail if/case/try: read-only mismatch finder (10) + use it in skProc (11) ---------------------------
p.edit("src/10_typechecker_expr.nim", "helper: first tail leaf whose type cannot be the proc result",
"""proc convertTailValue(stmts: var seq[Stmt], retT: NType) =
  if stmts.len > 0 and tailValueKind(stmts[^1], retT) == 1:
    applyTailReturn(stmts)
""",
"""proc convertTailValue(stmts: var seq[Stmt], retT: NType) =
  if stmts.len > 0 and tailValueKind(stmts[^1], retT) == 1:
    applyTailReturn(stmts)

# Read-only. The type of the first value-producing tail leaf (inside a complete if / exhaustive case / try)
# that does not match `retT`, or nil. Mirrors the shape rules of tailValueKind; void/nil leaves are ignored.
proc tailMismatch(st: Stmt, retT: NType): NType
proc tailMismatchSeq(stmts: seq[Stmt], retT: NType): NType =
  if stmts.len == 0: return nil
  tailMismatch(stmts[^1], retT)

proc tailMismatch(st: Stmt, retT: NType): NType =
  case st.kind
  of skExpr:
    let t = st.exprStmt.typ
    if t.isNil or t.kind in {tkVoid, tkNil} or sameType(retT, t): return nil
    return t
  of skIf:
    if st.ifElse.len == 0: return nil
    for br in st.ifBranches:
      let r = tailMismatchSeq(br.body, retT)
      if not r.isNil: return r
    return tailMismatchSeq(st.ifElse, retT)
  of skCase:
    let ct = st.caseExpr.typ
    if not (st.caseElse.len > 0 or (not ct.isNil and ct.kind == tkEnum)): return nil
    for br in st.caseBranches:
      let r = tailMismatchSeq(br.body, retT)
      if not r.isNil: return r
    return tailMismatchSeq(st.caseElse, retT)
  of skTry:
    var r = tailMismatchSeq(st.tryBody, retT)
    if not r.isNil: return r
    if st.hasExcept:
      r = tailMismatchSeq(st.exceptBody, retT)
      if not r.isNil: return r
    for br in st.excMore:
      r = tailMismatchSeq(br.body, retT)
      if not r.isNil: return r
    return nil
  else:
    return nil
""")

p.edit("src/11_typechecker_stmt.nim", "error when a tail if/case/try yields the wrong type",
"""      tc.checkStmt(s.procBody[i])
      if i == s.procBody.len - 1 and retT.kind != tkVoid and not s.procIsIter:
        convertTailValue(s.procBody, retT)
""",
"""      tc.checkStmt(s.procBody[i])
      if i == s.procBody.len - 1 and retT.kind != tkVoid and not s.procIsIter:
        let badTail = tailMismatch(s.procBody[i], retT)
        if not badTail.isNil:
          cfail("TypeError", "Return type mismatch: expected " & $retT & ", got " & $badTail,
                s.procBody[i].line, tc.curFile)
        convertTailValue(s.procBody, retT)
""")

# ---- 2. recursion limit (12) ---------------------------------------------------------------------------
p.edit("src/12_vm_core.nim", "native stack budget check, called by callProc / callProcVals",
"""proc callProc(vm: VM, callerFp: int, callerClosure: ProcRef, fn: ProcRef, argExprs: seq[Expr], line: int): Val =
""",
"""# NOTE(design): Nash calls recurse on the native Nim stack (callProc -> execStmt -> evalExpr -> callProc), so
# unbounded recursion would segfault. The real stack use is measured (the native frame size per Nash call
# varies a lot, so counting vm.frames would need a magic number). Assumes the usual downward-growing stack
# and an 8 MB main-thread stack; the budget leaves headroom for builtins and for unwinding.
const maxNativeStackBytes = 6 * 1024 * 1024
var stackBaseAddr: uint = 0

proc checkStackDepth(line: int) =
  var marker: byte = 0
  let here = cast[uint](addr marker)
  if stackBaseAddr == 0:
    stackBaseAddr = here
  elif here < stackBaseAddr and stackBaseAddr - here > uint(maxNativeStackBytes):
    rfail("recursion too deep (stack limit reached)", line, "ResourceExhaustedError")

proc callProc(vm: VM, callerFp: int, callerClosure: ProcRef, fn: ProcRef, argExprs: seq[Expr], line: int): Val =
  checkStackDepth(line)
""")

p.edit("src/12_vm_core.nim", "stack check in callProcVals",
"""proc callProcVals(vm: VM, fn: ProcRef, vals: seq[Val]): Val =
  let newFp = vm.sp
""",
"""proc callProcVals(vm: VM, fn: ProcRef, vals: seq[Val]): Val =
  checkStackDepth(0)
  let newFp = vm.sp
""")

# ---- 3. ';' separates statements on one line (06) -------------------------------------------------------
p.edit("src/06_lexer.nim", "lex ';' as a statement separator (a line break) outside brackets",
"""    of ',': result.add(Token(kind: tokComma, lexeme: ",", line: line)); inc i
""",
"""    of ',': result.add(Token(kind: tokComma, lexeme: ",", line: line)); inc i
    of ';':
      # NOTE(design): `a; b` is lexed exactly like a line break, so after an inline body (`if c: a; b`)
      # `b` belongs to the enclosing block, not to the body (Nim would put it in the body).
      if parenDepth > 0:
        cfail("LexerError", "Unexpected character ';'", line, file)
      if result.len > 0 and result[^1].kind notin {tokNewline, tokIndent}:
        result.add(Token(kind: tokNewline, line: line))
      inc i
""")

# ---- tests ---------------------------------------------------------------------------------------------
p.new_file("tests/new/n65_err_tail_if_mismatch.nash", "tail if with wrong branch type is an error",
"""# expect-error: Return type mismatch
proc f(x: int): string =
  if x > 0:
    1
  else:
    2
echo f(1)
""")

p.new_file("tests/new/n66_tail_values_ok.nash", "regression: valid tail if/case/try values still work",
"""proc sign(x: int): string =
  if x > 0:
    "pos"
  elif x < 0:
    "neg"
  else:
    "zero"
proc nameOf(n: int): string =
  case n
  of 1:
    "one"
  of 2:
    "two"
  else:
    "many"
proc safe(a: int): int =
  try:
    10 div a
  except:
    -1
echo sign(5)
echo sign(-3)
echo sign(0)
echo nameOf(2)
echo nameOf(9)
echo safe(2)
echo safe(0)
""")

p.new_file("tests/new/n66_tail_values_ok.expected", "expected output of n66",
"""pos
neg
zero
two
many
5
-1
""")

p.new_file("tests/new/n67_semicolon.nash", "';' separates statements on one line",
"""echo "a"; echo "b"; echo "c"
var x = 1; var y = 2; echo x + y
proc g() =
  echo 1; echo 2
g()
echo "a;b"
echo "end";
""")

p.new_file("tests/new/n67_semicolon.expected", "expected output of n67",
"""a
b
c
3
1
2
a;b
end
""")

p.new_file("tests/new/n68_err_semicolon_in_parens.nash", "';' inside brackets is still an error",
"""# expect-error: Unexpected character
echo (1; 2)
""")

p.new_file("tests/new/n69_err_infinite_recursion.nash", "unbounded recursion is a runtime error, not a crash",
"""# expect-error: recursion too deep
proc r(n: int): int =
  r(n + 1) + 1
echo r(0)
""")

p.new_file("tests/new/n70_recursion_catchable.nash", "the recursion error can be caught and the program continues",
"""proc r(n: int): int =
  r(n + 1) + 1
try:
  echo r(0)
except ResourceExhaustedError:
  echo "caught"
echo "after"
""")

p.new_file("tests/new/n70_recursion_catchable.expected", "expected output of n70",
"""caught
after
""")

p.run()
