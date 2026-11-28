#!/usr/bin/env python3
"""
Build the receiver-first argument list of a builtin method call (`list.add(x)`, `["a"].contains(p)`) once per call site
instead of on every execution (`@[recv] & e.callArgs` allocated a new seq[Expr] each time).

The list holds Expr nodes, not values, so caching it per AST node is safe: the AST is immutable once checked.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-ufcs-args-cache",
          title="cache the receiver-first argument list of method-style builtin calls",
          requires=["perf-compact-obj-fields"])

p.edit("src/04_types_ast.nim", "ekCall: callUfcsArgs cache field",
r"""      callNamed: seq[tuple[name: string, val: Expr]]
      callUser: bool
""",
r"""      callNamed: seq[tuple[name: string, val: Expr]]
      callUser: bool
      callUfcsArgs: seq[Expr]     # runtime cache of @[receiver] & callArgs for `x.f(...)` (filled by the VM on first run)
""")

p.edit("src/14_vm_eval.nim", "use the cached argument list",
r"""      let ufcsArgs = @[recv] & e.callArgs
      if not e.callUser:
        let (isB, bv) = vm.evalBuiltin(fp, curClosure, mname, ufcsArgs, e.line)
        if isB: return bv
      if mname in procRegistry:
        return vm.callProc(fp, curClosure, procRegistry[mname], ufcsArgs, e.line)
""",
r"""      # INVARIANT: the AST is immutable once checked, so the receiver-first list is built once per call site.
      if e.callUfcsArgs.len == 0:
        e.callUfcsArgs = @[recv] & e.callArgs
      if not e.callUser:
        let (isB, bv) = vm.evalBuiltin(fp, curClosure, mname, e.callUfcsArgs, e.line)
        if isB: return bv
      if mname in procRegistry:
        return vm.callProc(fp, curClosure, procRegistry[mname], e.callUfcsArgs, e.line)
""")

p.new_file("tests/new/n94_ufcs_builtin_cache.nash", "same method-call site run with different values",
r"""var ys: seq[int] = @[]
for i in 0 ..< 5:
  ys.add(i * i)
echo ys
for p in @["n", "x", "c"]:
  echo ["n", "c"].contains(p)
var names = @["b", "a"]
names.add("c")
echo names.len
""")

p.new_file("tests/new/n94_ufcs_builtin_cache.expected", "expected output of n94 (hand computed)",
"""@[0, 1, 4, 9, 16]
true
false
true
3
""")

p.edit("ARCHITECTURE.md", "section 7: UFCS argument cache",
r"""falling back to string dispatch (`fboGeneric`).""",
r"""falling back to string dispatch (`fboGeneric`). A method-style call `x.f(a)` that stays an `ekDot` call (builtins) keeps its
  receiver-first argument list in `Expr.callUfcsArgs`, built on first execution (the AST is immutable after checking).""")

p.edit("ARCHITECTURE.md", "decision log row",
r"""objects have few fields |
""",
r"""objects have few fields |
| `x.builtin(a)` keeps its `ekDot` form; the receiver-first argument list is cached in `Expr.callUfcsArgs` | rewriting builtins to plain calls would touch every builtin's typing rule; a per-site cache removes the per-call allocation |
""")

p.edit("ARCHITECTURE.md", "test index",
r"""n93 object fields.""",
r"""n93 object fields, n94 builtin method-call cache.""")

p.run()
