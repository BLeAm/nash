#!/usr/bin/env python3
"""
Untyped lambda parameters:  (x) => x * 2   x => x * 2   (a, b) => a + b   (acc: int, x) => acc + x

The parameter types come from the context the lambda is used in (hintLambda):
  * the proc type of the parameter it is passed to (user procs, overloads, named arguments, generic procs),
  * builtins map / filter / any / all / foldl,
  * a declared variable type, an assignment target, a `return` value, the last expression of a proc body.
A lambda used anywhere else (e.g. `let f = (x) => x + 1`) is a TypeError that says how to fix it.

Files: 04 (Expr.lamHint), 07 (parser), 08 (helpers), 09 (builtins), 10 (checkExpr / calls / generics),
       11 (var / assign / return / proc tail), ARCHITECTURE.md, interfaces.txt, tests n100-n105.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-untyped-lambda",
          title="lambdas without parameter types, inferred from the context",
          requires=[])

# base commit seen by the author: ARCHITECTURE.md revision 11 (71 tests green)

# ---------------------------------------------------------------- 04: AST
p.edit("src/04_types_ast.nim", "Expr.lamHint (types for untyped lambda parameters)",
r"""      lamInferRet: bool
      lamParams: seq[ParamDecl]
""",
r"""      lamInferRet: bool
      lamParams: seq[ParamDecl]     # ParamDecl.typ is nil for an untyped parameter (arrow lambdas only)
      lamHint: seq[NType]           # types for the untyped parameters, set by hintLambda before the lambda is checked
""")

# ---------------------------------------------------------------- 07: parser
p.edit("src/07_parser.nim", "parseParamList: allowUntyped",
r"""proc parseParamList(p: var Parser): seq[ParamDecl] =
  discard p.expect(tokLParen)
  if not p.match(tokRParen):
    while true:
      var names = @[p.expect(tokIdent, "Expected parameter name").lexeme]
      while p.match(tokComma):
        names.add(p.expect(tokIdent, "Expected parameter name").lexeme)
      discard p.expect(tokColon, "Expected ':' in parameter declaration")
      let isVar = p.match(tokVar)
      let t = p.parseTypeNode()
      var defExpr: Expr = nil
      if p.cur.kind == tokAssign and p.cur.lexeme == "=":
        discard p.advance()
        defExpr = p.parseExpr()
      for n in names:
""",
r"""proc parseParamList(p: var Parser, allowUntyped = false): seq[ParamDecl] =
  discard p.expect(tokLParen)
  if not p.match(tokRParen):
    while true:
      var names = @[p.expect(tokIdent, "Expected parameter name").lexeme]
      while p.match(tokComma):
        names.add(p.expect(tokIdent, "Expected parameter name").lexeme)
      var isVar = false
      var t: TypeNode = nil
      var defExpr: Expr = nil
      if allowUntyped and p.cur.kind != tokColon:
        discard     # untyped lambda parameter(s): the type comes from the context (hintLambda, 08)
      else:
        discard p.expect(tokColon, "Expected ':' in parameter declaration")
        isVar = p.match(tokVar)
        t = p.parseTypeNode()
        if p.cur.kind == tokAssign and p.cur.lexeme == "=":
          discard p.advance()
          defExpr = p.parseExpr()
      for n in names:
""")

p.edit("src/07_parser.nim", "`x => expr` (single untyped parameter without parentheses)",
r"""    else:
      result = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  of tokProc:
""",
r"""    elif p.peek().kind == tokArrow:
      # `x => x * 2`: a lambda with one untyped parameter
      let pname = p.advance().lexeme
      discard p.advance()
      let lamBodyExpr = p.parseExpr()
      result = Expr(line: ln, kind: ekLambda, lamInferRet: true,
                    lamParams: @[ParamDecl(name: pname, typ: nil)],
                    lamBody: @[Stmt(line: ln, kind: skExpr, exprStmt: lamBodyExpr)])
    else:
      result = Expr(line: ln, kind: ekIdent, identName: p.advance().lexeme)
  of tokProc:
""")

p.edit("src/07_parser.nim", "arrow lambda `(x, y) => ...` may omit the parameter types",
r"""    if p.isArrowAfterParen():
      let params = p.parseParamList()
""",
r"""    if p.isArrowAfterParen():
      let params = p.parseParamList(allowUntyped = true)
""")

# ---------------------------------------------------------------- 08: helpers (before 09, which uses them)
p.edit("src/08_typechecker_core.nim", "isUntypedLambda / hintLambdaTypes / hintLambda",
r"""  of ekDot:
    if tc.checkExpr(e.dotTarget).isRef: return true
    tc.isMutableLVal(e.dotTarget)
  else:
    false
""",
r"""  of ekDot:
    if tc.checkExpr(e.dotTarget).isRef: return true
    tc.isMutableLVal(e.dotTarget)
  else:
    false

# An arrow lambda with at least one parameter written without a type: `(x) => x * 2`, `x => x * 2`.
proc isUntypedLambda(e: Expr): bool =
  if e.isNil or e.kind != ekLambda: return false
  for lp in e.lamParams:
    if lp.typ.isNil: return true
  false

# CONTRACT(hintLambda->ekLambda): the lambda check (10) takes the types of its untyped parameters from
# Expr.lamHint; call this BEFORE checkExpr of an argument / initialiser / return value that may be an untyped lambda.
# Harmless for every other expression; the hint stays on the node, so re-checking stays idempotent.
proc hintLambdaTypes(e: Expr, ptypes: seq[NType]) =
  if not e.isUntypedLambda() or e.lamParams.len != ptypes.len: return
  e.lamHint = ptypes

proc hintLambda(e: Expr, expected: NType) =
  if expected.isNil or expected.kind != tkProc or not e.isUntypedLambda(): return
  var ptypes: seq[NType]
  for pp in expected.procParams: ptypes.add(pp.typ)
  e.hintLambdaTypes(ptypes)
""")

# ---------------------------------------------------------------- 09: builtins map / filter / any / all / foldl
p.edit("src/09_typechecker_builtins.nim", "map: hint an untyped lambda with the element type",
r"""  of "map":
    reqCount(2, 2)
    let t0 = argT(0); let fn = argT(1)
""",
r"""  of "map":
    reqCount(2, 2)
    let t0 = argT(0)
    if isSeqLike(t0): hintLambdaTypes(args[1], @[elemOf(t0)])
    let fn = argT(1)
""")
p.edit("src/09_typechecker_builtins.nim", "filter: hint an untyped lambda with the element type",
r"""  of "filter":
    reqCount(2, 2)
    let t0 = argT(0); let fn = argT(1)
""",
r"""  of "filter":
    reqCount(2, 2)
    let t0 = argT(0)
    if isSeqLike(t0): hintLambdaTypes(args[1], @[elemOf(t0)])
    let fn = argT(1)
""")
p.edit("src/09_typechecker_builtins.nim", "any/all: hint an untyped lambda with the element type",
r"""  of "any", "all":
    reqCount(2, 2)
    let t0 = argT(0); let fn = argT(1)
""",
r"""  of "any", "all":
    reqCount(2, 2)
    let t0 = argT(0)
    if isSeqLike(t0): hintLambdaTypes(args[1], @[elemOf(t0)])
    let fn = argT(1)
""")
p.edit("src/09_typechecker_builtins.nim", "foldl: hint an untyped lambda with (type of init, element type)",
r"""    reqCount(3, 3)
    let t0 = argT(0); let initT = argT(1); let fn = argT(2)
""",
r"""    reqCount(3, 3)
    let t0 = argT(0); let initT = argT(1)
    if isSeqLike(t0): hintLambdaTypes(args[2], @[initT, elemOf(t0)])
    let fn = argT(2)
""")

# ---------------------------------------------------------------- 10: checkExpr(ekLambda), user proc calls, generics
p.edit("src/10_typechecker_expr.nim", "lambda: untyped parameters take their type from lamHint",
r"""    for p in e.lamParams:
      let pt = tc.resolveType(p.typ)
""",
r"""    for pi in 0 ..< e.lamParams.len:
      let p = e.lamParams[pi]
      var pt: NType
      if p.typ.isNil:
        # untyped parameter: the type comes from the context (hintLambda in 08)
        if pi < e.lamHint.len and not e.lamHint[pi].isNil:
          pt = e.lamHint[pi]
        else:
          cfail("TypeError", "Cannot infer the type of lambda parameter '" & p.name & "': write it as (" & p.name &
                ": T) => ..., or use the lambda where its proc type is known (an argument of map/filter/any/all/foldl " &
                "or of a proc with a proc-typed parameter, a variable or return value with a declared proc type)",
                e.line, tc.curFile)
      else:
        pt = tc.resolveType(p.typ)
""")

p.edit("src/10_typechecker_expr.nim", "checkProcCallSig: hint a lambda argument with the parameter's proc type",
r"""  for i, a in args:
    let at = tc.checkExpr(a)
    if not sameType(fnT.procParams[i].typ, at) and
""",
r"""  for i, a in args:
    hintLambda(a, fnT.procParams[i].typ)
    let at = tc.checkExpr(a)
    if not sameType(fnT.procParams[i].typ, at) and
""")

p.edit("src/10_typechecker_expr.nim", "inferGenericCall: untyped lambda arguments are checked after the other arguments bound T",
r"""  if args.len > tmpl.procParams.len: return false
  for i in 0 ..< args.len:
    var at: NType = nil
    try:
      at = tc.checkExpr(args[i])
    except NashCompileError:
      return false
    if at.isNil or at.kind == tkNil: continue
    if not tc.unifyTypeNode(tmpl.procParams[i].typ, at, names, binds): return false
  var types: seq[NType]
""",
r"""  if args.len > tmpl.procParams.len: return false
  var lamArgs: seq[int]          # untyped lambdas wait until the other arguments have bound their type parameters
  for i in 0 ..< args.len:
    if args[i].isUntypedLambda():
      lamArgs.add(i)
      continue
    var at: NType = nil
    try:
      at = tc.checkExpr(args[i])
    except NashCompileError:
      return false
    if at.isNil or at.kind == tkNil: continue
    if not tc.unifyTypeNode(tmpl.procParams[i].typ, at, names, binds): return false
  for li in lamArgs:
    # proc(a: T): R  with T already bound: resolve the parameter types, check the lambda, unify its type to bind R
    let ptn = tmpl.procParams[li].typ
    if ptn.isNil or ptn.kind != tnProc or ptn.tnProcParams.len != args[li].lamParams.len: return false
    var bnames: seq[string]
    var btypes: seq[NType]
    for n in names:
      if n in binds:
        bnames.add(n)
        btypes.add(binds[n])
    var lamTypes: seq[NType]
    let savedB = tc.bindTypeParams(bnames, btypes)
    try:
      for pp in ptn.tnProcParams: lamTypes.add(tc.resolveType(pp.typ))
    except NashCompileError:
      tc.unbindTypeParams(bnames, savedB)
      return false
    tc.unbindTypeParams(bnames, savedB)
    hintLambdaTypes(args[li], lamTypes)
    var lamT: NType = nil
    try:
      lamT = tc.checkExpr(args[li])
    except NashCompileError:
      return false
    if not tc.unifyTypeNode(ptn, lamT, names, binds): return false
  var types: seq[NType]
""")

# ---------------------------------------------------------------- 11: var / assignment / return / proc tail
p.edit("src/11_typechecker_stmt.nim", "var/let with a declared proc type: hint the initialiser lambda",
r"""      if not s.varInit.isNil:
        let initT = tc.checkExpr(s.varInit)
""",
r"""      if not s.varInit.isNil:
        hintLambda(s.varInit, declT)
        let initT = tc.checkExpr(s.varInit)
""")
p.edit("src/11_typechecker_stmt.nim", "assignment: hint the right-hand side lambda with the target's proc type",
r"""    let lt = tc.checkExpr(s.asgnTarget)
    let rt = tc.checkExpr(s.asgnVal)
""",
r"""    let lt = tc.checkExpr(s.asgnTarget)
    hintLambda(s.asgnVal, lt)
    let rt = tc.checkExpr(s.asgnVal)
""")
p.edit("src/11_typechecker_stmt.nim", "return: hint the returned lambda with the proc's declared return type",
r"""    else:
      let rt = tc.checkExpr(s.retExpr)
      if not tc.coerceTo(s.retExpr, rt, tc.curRet):
""",
r"""    else:
      hintLambda(s.retExpr, tc.curRet)
      let rt = tc.checkExpr(s.retExpr)
      if not tc.coerceTo(s.retExpr, rt, tc.curRet):
""")
p.edit("src/11_typechecker_stmt.nim", "implicit last expression of a proc body: hint a lambda with the return type",
r"""        let exprT = tc.checkExpr(s.procBody[i].exprStmt)
        if tc.coerceTo(s.procBody[i].exprStmt, exprT, retT):
""",
r"""        hintLambda(s.procBody[i].exprStmt, retT)
        let exprT = tc.checkExpr(s.procBody[i].exprStmt)
        if tc.coerceTo(s.procBody[i].exprStmt, exprT, retT):
""")

# ---------------------------------------------------------------- interfaces.txt
p.edit("interfaces.txt", "07: parseParamList signature",
r"""proc parseParamList(p: var Parser): seq[ParamDecl] =
""",
r"""proc parseParamList(p: var Parser, allowUntyped = false): seq[ParamDecl] =
""")
p.edit("interfaces.txt", "08: new lambda-hint helpers",
r"""proc isMutableLVal(tc: TypeChecker, e: Expr): bool =
""",
r"""proc isMutableLVal(tc: TypeChecker, e: Expr): bool =
proc isUntypedLambda(e: Expr): bool =
proc hintLambdaTypes(e: Expr, ptypes: seq[NType]) =
proc hintLambda(e: Expr, expected: NType) =
""")

# ---------------------------------------------------------------- ARCHITECTURE.md
p.edit("ARCHITECTURE.md", "revision line",
r"""**Revision 11** (2026-11-28).""",
r"""**Revision 12** (2026-11-28).""")
p.edit("ARCHITECTURE.md", "history entry",
r"""no per-execution copies in `skIf` / `callProc` (17). If you were given an older revision""",
r"""no per-execution copies in `skIf` / `callProc` (17);
rev 12 = untyped lambdas (8, 10, 15, 17). If you were given an older revision""")
p.edit("ARCHITECTURE.md", "section 8: untyped lambdas",
r"""Not supported: builtins (clear error). The parser accepts both `name = value` and `name: value` in every call.
""",
r"""Not supported: builtins (clear error). The parser accepts both `name = value` and `name: value` in every call.
* **Untyped lambdas:** `(x) => x * 2`, `x => x * 2`, `(a, b) => a + b`, mixed `(acc: int, x) => ...`. The parser leaves
  `ParamDecl.typ` nil for an untyped parameter (`parseParamList(allowUntyped = true)`, arrow lambdas only; `proc(x) = ...` still needs
  types). The type checker never infers parameter types from the body: `hintLambda` / `hintLambdaTypes` (08) store the expected
  parameter types in `Expr.lamHint` BEFORE the lambda is checked, and the `ekLambda` branch of `checkExpr` (10) reads them (error
  "Cannot infer the type of lambda parameter" without a hint). Hint sources: `checkProcCallSig` (every user-proc call, overloads and
  named arguments included), `inferGenericCall` (untyped lambdas are checked AFTER the other arguments bound the type parameters;
  the lambda's type then binds the rest, e.g. `R` of `proc(a: T): R`), builtins `map filter any all foldl` (09), a declared `var`/`let`
  type, an assignment target, `return` and the last expression of a proc body (11). Not hinted (annotate the parameters there): seq/table
  literals, object-construction fields, `case`/`if` branches, lambdas nested as the body of another lambda.
""")
p.edit("ARCHITECTURE.md", "section 15: no longer missing",
r"""`ref` objects (a `ref ValueError` where `ref Exception` is expected), lambdas without parameter types
(`(x) => x * 2`), command-call syntax (`foo a, b`),""",
r"""`ref` objects (a `ref ValueError` where `ref Exception` is expected), command-call syntax (`foo a, b`),""")
p.edit("ARCHITECTURE.md", "section 15: planned order",
r"""Planned order (language side): untyped lambdas, `mitems`/`mpairs`,""",
r"""Planned order (language side): `mitems`/`mpairs`,""")
p.edit("ARCHITECTURE.md", "section 12: test index",
r"""n97 object field names, n98 if branches / parameters.""",
r"""n97 object field names, n98 if branches / parameters, n100–n105 untyped lambdas (n103–n104 are error tests).""")
p.edit("ARCHITECTURE.md", "section 10: gotcha 14",
r"""   otherwise the values of the finished call stay reachable from `vm.regs` and the memory is never freed.
""",
r"""   otherwise the values of the finished call stay reachable from `vm.regs` and the memory is never freed.
14. An untyped lambda can only be checked after `hintLambda` gave it its parameter types. A new place that checks an expression against
   a known proc type (a new kind of call, an initialiser, a field) must call `hintLambda(e, expectedType)` before `checkExpr(e)`.
""")
p.edit("ARCHITECTURE.md", "work board: untyped lambdas",
r"""| Untyped lambdas | Claude | master | 07, 09, 10, 13 | ready (touches different files than the row above, so it need not wait) |""",
r"""| Untyped lambdas (patch `claude-untyped-lambda`) | Claude | master | 04, 07–11 | delivered (rev 12), waiting for the maintainer's build and test run |""")
p.edit("ARCHITECTURE.md", "decision log",
r"""first profile top: `evalExpr` 25%, `callProc` 11%, `=destroy(Val)` 11%, `execStmt` 11% |""",
r"""first profile top: `evalExpr` 25%, `callProc` 11%, `=destroy(Val)` 11%, `execStmt` 11% |
| Untyped lambda parameters are never inferred from the body; the expected proc type is pushed down (`hintLambda`, `Expr.lamHint`) before the lambda is checked | Nim-like (`sugar`) lambdas without a bidirectional inference engine; generic calls check lambdas last so that `T` is already bound |""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n100_untyped_lambda_builtins.nash", "untyped lambdas in map/filter/any/all/foldl",
r"""let xs = @[1, 2, 3, 4]
echo xs.map((x) => x * 2)
echo xs.filter(x => x mod 2 == 0)
echo xs.map(x => $x & "!")
echo xs.foldl(0, (acc, x) => acc + x)
echo xs.any(x => x > 3)
echo xs.all((x) => x > 3)
let names = @["bob", "al"]
echo names.map(n => n.len)
echo map(xs, (x) => x + 1)
""")
p.new_file("tests/new/n100_untyped_lambda_builtins.expected", "expected output",
r"""@[2, 4, 6, 8]
@[2, 4]
@["1!", "2!", "3!", "4!"]
10
true
false
@[3, 2]
@[2, 3, 4, 5]
""")
p.new_file("tests/new/n101_untyped_lambda_context.nash", "untyped lambdas: user proc arguments, typed var, assignment, return",
r"""proc apply(x: int, f: proc(a: int): int): int =
  f(x)

proc twice(f: proc(a: int): int, x: int): int =
  f(f(x))

echo apply(5, (n) => n * n)
echo twice(n => n + 3, 1)
let k = 10
echo apply(2, (n) => n + k)
echo apply(x = 3, f = (n) => n - 1)

var g: proc(a: int, b: int): int = (a, b) => a * b
echo g(6, 7)
g = (p, q) => p - q
echo g(6, 7)

proc makeAdder(n: int): proc(x: int): int =
  return (x) => x + n

let add5 = makeAdder(5)
echo add5(1)

proc makeMul(n: int): proc(x: int): int =
  (x) => x * n

let m3 = makeMul(3)
echo m3(4)
""")
p.new_file("tests/new/n101_untyped_lambda_context.expected", "expected output",
r"""25
7
12
2
42
-1
6
12
""")
p.new_file("tests/new/n102_untyped_lambda_generic.nash", "untyped lambdas passed to generic procs",
r"""proc mapAll[T, R](xs: seq[T], f: proc(a: T): R): seq[R] =
  var res: seq[R]
  for x in xs:
    res.add(f(x))
  return res

echo mapAll(@[1, 2, 3], (x) => x * 10)
echo mapAll(@["a", "bb"], s => s.len)

proc applyTo[T](x: T, f: proc(a: T): T): T =
  f(x)

echo applyTo(4, (v) => v + 1)
echo applyTo("ab", (s) => s & "c")
""")
p.new_file("tests/new/n102_untyped_lambda_generic.expected", "expected output",
r"""@[10, 20, 30]
@[1, 2]
5
abc
""")
p.new_file("tests/new/n103_untyped_lambda_no_context.nash", "error: an untyped lambda without a known proc type",
r"""# expect-error: Cannot infer the type of lambda parameter 'x'
let f = (x) => x + 1
echo f(1)
""")
p.new_file("tests/new/n104_untyped_lambda_wrong_body.nash", "error: the hinted lambda is still type-checked by the builtin",
r"""# expect-error: 'filter' requires
let xs = @[1, 2, 3]
echo xs.filter(x => x + 1)
""")
p.new_file("tests/new/n105_untyped_lambda_mixed.nash", "partially typed lambda parameters",
r"""let xs = @[1, 2, 3]
echo xs.foldl(0, (acc: int, x) => acc + x)
echo xs.foldl(1, (acc, x: int) => acc * (x + 1))
""")
p.new_file("tests/new/n105_untyped_lambda_mixed.expected", "expected output",
r"""6
24
""")

p.run()
