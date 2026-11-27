#!/usr/bin/env python3
"""
Named arguments for proc calls:  f(a, key = value)   obj.f(key = value)   pick[int](b = 2, a = 1)

Run from the repository root:  python3 tools/patch_named_args.py --dry-run   then without the flag.

Design (see ARCHITECTURE.md 6.2/6.3): the parser stores `name = value` (and the existing `name: value`) in
Expr.callNamed. The type checker lowers a named call to a plain positional call AFTER an overload was chosen:
every candidate gets its own "arranged" argument list (positional arguments first, then the named ones put
into parameter order, skipped parameters filled with the callee's default expression). The VM never sees
callNamed for proc calls, so nothing changes at run time.

Supported callees: user procs (overloads, generic procs, UFCS `x.f(k = v)`), proc-valued variables/lambdas
whose parameters have names. Not supported: builtins (clear error message).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("named-args",
          title="named arguments for user procs, generic procs, UFCS calls and lambdas",
          requires=[])

# base commit seen by the author: not given (sources taken from the packed code.txt of 2026-11-27, ARCHITECTURE rev 6)

# ---------------------------------------------------------------- 07 parser
p.edit("src/07_parser.nim", "call arguments: accept `name = value`",
"""          if p.cur.kind == tokIdent and p.peek().kind == tokColon:
            let n = p.advance().lexeme
            discard p.expect(tokColon)
            named.add((n, p.parseExpr()))
""",
"""          if p.cur.kind == tokIdent and p.peek().kind == tokColon:
            let n = p.advance().lexeme
            discard p.expect(tokColon)
            named.add((n, p.parseExpr()))
          elif p.cur.kind == tokIdent and p.peek().kind == tokAssign and p.peek().lexeme == "=":
            # proc call with a named argument:  f(a, key = value)
            let n = p.advance().lexeme
            discard p.advance()
            named.add((n, p.parseExpr()))
""")

# ---------------------------------------------------------------- 10 typechecker: state + arrangement
p.edit("src/10_typechecker_expr.nim", "global holding the argument list of the chosen overload",
"""var lastCandInfo: SymInfo        # the overload chosen by the last successful userProcAccepts
""",
"""var lastCandInfo: SymInfo        # the overload chosen by the last successful userProcAccepts
var lastCandArgs: seq[Expr]      # CONTRACT(userProcAccepts->callers): the arguments of that overload in parameter order
""")

p.edit("src/10_typechecker_expr.nim", "arrangeNamedArgs helper (after checkProcCallSig)",
"""# Like Nim's overload resolution: a user proc whose signature accepts the call wins over a
""",
"""# Named arguments: puts `args` (positional) and `named` into parameter order for the callee `params`.
# A skipped parameter is filled with its default expression. Raises a TypeError when a name is unknown, given
# twice, or a skipped parameter has no default. Pure: it does not touch the AST nodes it was given.
proc arrangeNamedArgs(tc: TypeChecker, params: seq[ProcParamType], args: seq[Expr],
                      named: seq[tuple[name: string, val: Expr]], line: int, label: string): seq[Expr] =
  if args.len > params.len:
    cfail("TypeError", label & " expects at most " & $params.len & " arg(s), got " & $args.len,
          line, tc.curFile)
  var slots = newSeq[Expr](params.len)
  for i in 0 ..< args.len: slots[i] = args[i]
  var hi = args.len - 1
  for na in named:
    var idx = -1
    for i in 0 ..< params.len:
      if params[i].name == na.name:
        idx = i
        break
    if idx < 0:
      cfail("TypeError", label & " has no parameter named '" & na.name & "'", line, tc.curFile)
    if not slots[idx].isNil:
      cfail("TypeError", "Parameter '" & na.name & "' of " & label & " is given more than once",
            line, tc.curFile)
    slots[idx] = na.val
    if idx > hi: hi = idx
  for i in 0 .. hi:
    if slots[i].isNil:
      if not params[i].hasDefault or params[i].defaultExpr.isNil:
        cfail("TypeError", "Missing argument '" & params[i].name & "' in call of " & label,
              line, tc.curFile)
      slots[i] = params[i].defaultExpr
  result = slots[0 .. hi]

# Like Nim's overload resolution: a user proc whose signature accepts the call wins over a
""")

# ---------------------------------------------------------------- 10 typechecker: userProcAccepts
p.edit("src/10_typechecker_expr.nim", "userProcAccepts: optional `named` parameter, per-candidate arrangement",
"""proc userProcAccepts(tc: TypeChecker, name: string, args: seq[Expr], line: int): (bool, NType) =
  let cands = tc.collectProcCandidates(name)
  let tmpls = tc.genericProcs.getOrDefault(name)
  if cands.len == 0 and tmpls.len == 0: return (false, nil)
  var accepted: seq[SymInfo]
  var acceptedGen: seq[GenCand]
  for c in cands:
    try:
      tc.checkProcCallSig(c.typ, args, line, "'" & name & "'")
      accepted.add(c)
      acceptedGen.add(GenCand())
    except NashCompileError:
      discard
  for tmpl in tmpls:
    var gc: GenCand
    if tc.inferGenericCall(tmpl, args, line, gc):
      var dupe = false
      for c in accepted:
        if sigKey(c.typ) == sigKey(gc.fnT): dupe = true     # an existing overload / instance wins
      if not dupe:
        accepted.add(SymInfo(typ: gc.fnT))
        acceptedGen.add(gc)
""",
"""proc userProcAccepts(tc: TypeChecker, name: string, args: seq[Expr], line: int,
                     named: seq[tuple[name: string, val: Expr]] = @[]): (bool, NType) =
  let cands = tc.collectProcCandidates(name)
  let tmpls = tc.genericProcs.getOrDefault(name)
  if cands.len == 0 and tmpls.len == 0: return (false, nil)
  var accepted: seq[SymInfo]
  var acceptedGen: seq[GenCand]
  var acceptedArgs: seq[seq[Expr]]      # parallel to `accepted`: the arguments in that candidate's parameter order
  for c in cands:
    try:
      var cargs = args
      if named.len > 0: cargs = tc.arrangeNamedArgs(c.typ.procParams, args, named, line, "'" & name & "'")
      tc.checkProcCallSig(c.typ, cargs, line, "'" & name & "'")
      accepted.add(c)
      acceptedGen.add(GenCand())
      acceptedArgs.add(cargs)
    except NashCompileError:
      discard
  for tmpl in tmpls:
    var gc: GenCand
    var gargs = args
    var arranged = true
    if named.len > 0:
      var gparams: seq[ProcParamType]
      for gp in tmpl.procParams:
        gparams.add(ProcParamType(name: gp.name, hasDefault: not gp.defaultExpr.isNil, defaultExpr: gp.defaultExpr))
      try:
        gargs = tc.arrangeNamedArgs(gparams, args, named, line, "'" & name & "'")
      except NashCompileError:
        arranged = false
    if arranged and tc.inferGenericCall(tmpl, gargs, line, gc):
      var dupe = false
      for c in accepted:
        if sigKey(c.typ) == sigKey(gc.fnT): dupe = true     # an existing overload / instance wins
      if not dupe:
        accepted.add(SymInfo(typ: gc.fnT))
        acceptedGen.add(gc)
        acceptedArgs.add(gargs)
""")

p.edit("src/10_typechecker_expr.nim", "userProcAccepts: score with the arranged arguments",
"""      var sc = overloadScore(accepted[i].typ, args)
""",
"""      var sc = overloadScore(accepted[i].typ, acceptedArgs[i])
""")

p.edit("src/10_typechecker_expr.nim", "userProcAccepts: publish the arranged arguments",
"""  lastCandInfo = best
  return (true, best.typ.procRet)
""",
"""  lastCandInfo = best
  lastCandArgs = acceptedArgs[bestIdx]
  return (true, best.typ.procRet)
""")

# ---------------------------------------------------------------- 10 typechecker: ekCall
p.edit("src/10_typechecker_expr.nim", "ekCall: named arguments are allowed beyond object construction",
"""    if e.callNamed.len > 0:
      cfail("TypeError", "Named arguments are only supported for object construction", e.line, tc.curFile)

    if e.callTarget.kind == ekDot:
""",
"""    let hasNamed = e.callNamed.len > 0     # proc call with named arguments: lowered to a positional call below

    if e.callTarget.kind == ekDot:
""")

p.edit("src/10_typechecker_expr.nim", "ekCall: UFCS with named arguments",
"""        let ufcsArgs = @[recv] & e.callArgs
        let (userOk, userT) = tc.userProcAccepts(mname, ufcsArgs, e.line)
        if userOk:
          # rewrite `x.f(a)` into the plain call `f(x, a)` bound to the chosen overload
          let uIdent = Expr(line: e.line, kind: ekIdent, identName: mname)
""",
"""        var ufcsArgs = @[recv] & e.callArgs
        let (userOk, userT) = tc.userProcAccepts(mname, ufcsArgs, e.line, e.callNamed)
        if userOk:
          if hasNamed:
            ufcsArgs = lastCandArgs      # receiver first, then the named arguments in parameter order
            e.callNamed = @[]
          # rewrite `x.f(a)` into the plain call `f(x, a)` bound to the chosen overload
          let uIdent = Expr(line: e.line, kind: ekIdent, identName: mname)
""")

p.edit("src/10_typechecker_expr.nim", "ekCall: UFCS named call without a matching user proc",
"""          e.typ = userT
          return e.typ
        let (isB, bt) = tc.checkBuiltinCall(mname, ufcsArgs, e.line)
""",
"""          e.typ = userT
          return e.typ
        if hasNamed:
          cfail("TypeError", "No proc '" & mname & "' accepts these arguments (named arguments are only " &
                "supported for user-defined procs; check the parameter names and types)", e.line, tc.curFile)
        let (isB, bt) = tc.checkBuiltinCall(mname, ufcsArgs, e.line)
""")

p.edit("src/10_typechecker_expr.nim", "ekCall: plain call with named arguments",
"""      let (userOk, userT) = tc.userProcAccepts(fnName, e.callArgs, e.line)
      if userOk:
        tc.bindIdent(e.callTarget, lastCandInfo)   # binds the chosen overload's slot for the runtime call
""",
"""      let (userOk, userT) = tc.userProcAccepts(fnName, e.callArgs, e.line, e.callNamed)
      if userOk:
        if hasNamed:
          e.callArgs = lastCandArgs     # named arguments, put into parameter order
          e.callNamed = @[]
        tc.bindIdent(e.callTarget, lastCandInfo)   # binds the chosen overload's slot for the runtime call
""")

p.edit("src/10_typechecker_expr.nim", "ekCall: named call that no user proc accepts",
"""        e.callUser = true
        e.typ = userT
        return e.typ
      if fnName == "newException":
""",
"""        e.callUser = true
        e.typ = userT
        return e.typ
      if hasNamed:
        let only = tc.collectProcCandidates(fnName)
        if only.len == 1 and fnName notin tc.genericProcs:
          # a single candidate: report the precise reason (unknown / duplicate / missing argument, type mismatch)
          let oargs = tc.arrangeNamedArgs(only[0].typ.procParams, e.callArgs, e.callNamed, e.line, "'" & fnName & "'")
          tc.checkProcCallSig(only[0].typ, oargs, e.line, "'" & fnName & "'")
        cfail("TypeError", "No proc '" & fnName & "' accepts these arguments (named arguments are only " &
              "supported for user-defined procs; check the parameter names and types)", e.line, tc.curFile)
      if fnName == "newException":
""")

p.edit("src/10_typechecker_expr.nim", "ekCall: callee expressions (fields, indexed procs) with named arguments",
"""    tc.checkProcCallSig(fnT, e.callArgs, e.line, "proc")
    if tc.curIsFunc and not fnT.procIsPure:
""",
"""    if hasNamed:
      e.callArgs = tc.arrangeNamedArgs(fnT.procParams, e.callArgs, e.callNamed, e.line, "proc")
      e.callNamed = @[]
    tc.checkProcCallSig(fnT, e.callArgs, e.line, "proc")
    if tc.curIsFunc and not fnT.procIsPure:
""")

# ---------------------------------------------------------------- ARCHITECTURE.md (R8)
p.edit("ARCHITECTURE.md", "named arguments: design note (section 8)",
"""currently only for object construction (`Point(x: 1)`).""",
"""object construction (`Point(x: 1)`) and proc calls (`f(a, key = value)`, also `x.f(key = v)`, generic procs,
  lambdas with named parameters). The parser puts `name = value` (and `name: value`) into `Expr.callNamed`; the type
  checker (10, `arrangeNamedArgs` + `userProcAccepts`) arranges the arguments per overload candidate into parameter
  order (skipped parameters get the callee's default expression), publishes them in `lastCandArgs` and clears
  `callNamed`, so the VM only ever sees positional calls. Not supported: builtins (clear error).""")

p.edit("ARCHITECTURE.md", "roadmap: named arguments for procs are done",
"""named arguments for procs, module""",
"""named arguments for builtins, module""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n71_named_basic.nash", "named arguments: order, defaults, skipped defaults",
"""proc greet(name: string, greeting: string = "Hello", punct: string = "!"): string =
  return greeting & ", " & name & punct

echo greet("Ann")
echo greet("Bob", punct = "?")
echo greet(name = "Cy", greeting = "Hi")
echo greet(punct = ".", name = "Di")
echo greet("Ed", "Yo", punct = "...")
""")
p.new_file("tests/new/n71_named_basic.expected", "expected output",
"""Hello, Ann!
Hello, Bob?
Hi, Cy!
Hello, Di.
Yo, Ed...
""")

p.new_file("tests/new/n72_named_ufcs_generic_lambda.nash", "named arguments with UFCS, generic procs, lambdas, overloads",
"""proc scale(x: int, by: int = 2, offset: int = 0): int =
  return x * by + offset

echo 5.scale(offset = 1)
echo scale(by = 3, x = 4)

proc pick[T](a: T, b: T, first: bool = true): T =
  if first:
    return a
  return b

echo pick(1, 2, first = false)
echo pick(b = "y", a = "x")

let f = (a: int, b: int) => a - b
echo f(b = 1, a = 10)

proc area(w: int, h: int): int =
  return w * h

proc area(r: float): float =
  return r * r * 3.0

echo area(h = 3, w = 4)
""")
p.new_file("tests/new/n72_named_ufcs_generic_lambda.expected", "expected output",
"""11
12
2
x
9
12
""")

p.new_file("tests/new/n73_named_unknown_name.nash", "error: unknown parameter name",
"""# expect-error: has no parameter named 'z'
proc f(a: int, b: int = 1): int =
  return a + b

echo f(1, z = 2)
""")
p.new_file("tests/new/n74_named_missing_arg.nash", "error: skipped parameter without default",
"""# expect-error: Missing argument 'a'
proc f(a: int, b: int = 1): int =
  return a + b

echo f(b = 5)
""")
p.new_file("tests/new/n75_named_twice.nash", "error: parameter given positionally and by name",
"""# expect-error: given more than once
proc f(a: int, b: int = 1): int =
  return a + b

echo f(1, a = 2)
""")
p.new_file("tests/new/n76_named_builtin_error.nash", "error: named arguments on a builtin",
"""# expect-error: named arguments are only supported for user-defined procs
echo len(s = "abc")
""")

p.run()
