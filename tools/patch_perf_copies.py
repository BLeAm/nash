#!/usr/bin/env python3
"""
Perf: stop copying AST data on every `if` execution and on every proc call (found with perf on fib(35)).
Run from the repository root:  python3 tools/patch_perf_copies.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-perf-copies",
          title="no per-execution copies of if-branches and proc parameters",
          requires=[])

# base commit seen by the author: unknown (sources from a consolidated code.txt without pack header; ARCHITECTURE rev 10)

# ---- 15: execStmt / skIf -------------------------------------------------------------------------------
p.edit("src/15_vm_exec.nim", "skIf: index the branches instead of binding a copy per branch",
"""    for br in s.ifBranches:
      if vm.callUfcsOrExpr(fp, curClosure, br.cond).vBool:
        for st in br.body:
          let sig = vm.execStmt(fp, curClosure, st)
          if sig.kind != sigNone: return sig
        return ExecSig(kind: sigNone)
""",
"""    # NOTE(design): index access on purpose; `for br in s.ifBranches` binds a COPY of the (cond, body) tuple, i.e. a
    # seq allocation plus a refcount per statement, on every execution of an `if`.
    for bi in 0 ..< s.ifBranches.len:
      if vm.callUfcsOrExpr(fp, curClosure, s.ifBranches[bi].cond).vBool:
        for si in 0 ..< s.ifBranches[bi].body.len:
          let sig = vm.execStmt(fp, curClosure, s.ifBranches[bi].body[si])
          if sig.kind != sigNone: return sig
        return ExecSig(kind: sigNone)
""")

# ---- 12: callProc --------------------------------------------------------------------------------------
p.edit("src/12_vm_core.nim", "callProc: read parameters in place instead of copying a ProcParamType per argument",
"""      let p = fn.params[i]
      var argVal: Val
      if i < argExprs.len:
        argVal = vm.evalExpr(callerFp, callerClosure, argExprs[i])   # non-var parameters are immutable, so sharing is safe
      else:
        if p.defaultExpr.isNil:
          rfail("Missing argument " & $(i + 1) & " in call", line)
        argVal = cloneValueSemantics(vm.evalExpr(callerFp, callerClosure, p.defaultExpr))
      vm.regs[newFp + paramOffset + i] = argVal
      if p.isVar and i < argExprs.len:
""",
"""      # NOTE(design): no `let p = fn.params[i]`: that copies the ProcParamType (with its name string) on every call.
      var argVal: Val
      if i < argExprs.len:
        argVal = vm.evalExpr(callerFp, callerClosure, argExprs[i])   # non-var parameters are immutable, so sharing is safe
      else:
        if fn.params[i].defaultExpr.isNil:
          rfail("Missing argument " & $(i + 1) & " in call", line)
        argVal = cloneValueSemantics(vm.evalExpr(callerFp, callerClosure, fn.params[i].defaultExpr))
      vm.regs[newFp + paramOffset + i] = argVal
      if fn.params[i].isVar and i < argExprs.len:
""")

# ---- test ----------------------------------------------------------------------------------------------
p.new_file("tests/new/n98_if_branches_params.nash", "if/elif/else execution, default and var parameters, recursion",
"""proc classify(n: int): string =
  if n < 0:
    echo "neg"
    return "negative"
  elif n == 0:
    return "zero"
  elif n < 10:
    var s = "small"
    return s
  else:
    return "big"

echo classify(-5)
echo classify(0)
echo classify(7)
echo classify(100)

proc bump(x: var int, by: int = 2) =
  x += by

var a = 1
bump(a)
bump(a, 10)
echo a

proc fib(n: int): int = if n <= 1: n else: fib(n-1) + fib(n-2)
echo fib(15)
""")
p.new_file("tests/new/n98_if_branches_params.expected", "expected output of n98 (hand-computed)",
"""neg
negative
zero
small
big
13
610
""")

# ---- docs (R8) -----------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "revision number", "**Revision 10** (2026-11-28).", "**Revision 11** (2026-11-28).")
p.edit("ARCHITECTURE.md", "revision history entry",
"interned field names (5, 7, 10, 15, 17). If you were given",
"interned field names (5, 7, 10, 15, 17);\nrev 11 = perf round 2 from a real profile: no per-execution copies in `skIf` / `callProc` (17). If you were given")
p.edit("ARCHITECTURE.md", "test index", "n97 object field names.", "n97 object field names, n98 if branches / parameters.")
p.edit("ARCHITECTURE.md", "decision log row",
"| `FieldMap` keys are interned (shared) names | every object instance used to own a heap copy of each of its field names |\n",
"| `FieldMap` keys are interned (shared) names | every object instance used to own a heap copy of each of its field names |\n"
"| In hot VM paths never bind a heap-owning element of an AST seq/field with `for x in ...` or `let x = seq[i]` (use index access) | perf on `fib(35)`: the copy of `s.ifBranches` entries and of `ProcParamType` showed up as allocation, `rememberCycle` and `eqcopy_`/`eqdestroy_` time; first profile top: `evalExpr` 25%, `callProc` 11%, `=destroy(Val)` 11%, `execStmt` 11% |\n")

p.run()
