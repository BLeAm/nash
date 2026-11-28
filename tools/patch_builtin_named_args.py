#!/usr/bin/env python3
"""
Named arguments for builtins:  split(s, sep = ","),  xs.add(item = 3),  getEnv("K", default = "x"),
for i in countup(1, 9, step = 2).

Parameter names and default texts come from the `sig` text of the builtin's BuiltinDocs row (16).
The type checker (10) arranges the arguments into parameter order (skipped parameters get their parsed
default) and clears `callNamed`, so 09/13 (typing and runtime of builtins) and the VM are unchanged.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-builtin-named-args",
          title="named arguments for builtin functions",
          requires=[])

# base commit seen by the author: not known (snapshot = code.txt + ARCHITECTURE.md rev 16, 98 tests)

# ---------------------------------------------------------------- 10: helper procs
p.edit("src/10_typechecker_expr.nim", "builtin named-argument helpers after arrangeNamedArgs",
r"""  result = slots[0 .. hi]

# Like Nim's overload resolution: a user proc whose signature accepts the call wins over a
""",
r"""  result = slots[0 .. hi]

# ---- named arguments for builtins ----
# Parameter names and defaults are read from the `sig` text of the builtin's BuiltinDocs row.
type
  BuiltinParamInfo = object
    name: string
    hasDefault: bool
    defaultText: string        # source text of the default value; "" when the parameter has none

# CONTRACT(10->16): defined in 16 (BuiltinDocs lives there); forward-declared because 16 comes after 10.
proc nashBuiltinParamInfo(name: string): seq[BuiltinParamInfo]

# Builtins with special typing (no positional parameter list to arrange into) or that are not plain calls.
const builtinNoNamed = ["newException", "getCurrentException", "getCurrentExceptionMsg", "fromJson",
                        "initHashSet", "initOrderedSet", "mitems", "mpairs", "mvalues"]

proc builtinAcceptsNamed(name: string): bool =
  name notin builtinNoNamed and nashBuiltinParamInfo(name).len > 0

# Arranges `args` + `named` into the positional order of builtin `name`. Skipped parameters in the middle get their
# default (parsed from the sig text). With soft = true a failure returns @[] instead of raising (a user proc of the
# same name exists, so its own error message stays the better one). A success is never empty (a named argument exists).
proc arrangeBuiltinNamed(tc: TypeChecker, name: string, args: seq[Expr],
                         named: seq[tuple[name: string, val: Expr]], line: int, soft: bool): seq[Expr] =
  var ps: seq[ProcParamType]
  for pi in nashBuiltinParamInfo(name):
    var d: Expr = nil
    if pi.hasDefault and pi.defaultText.len > 0:
      var dp = Parser(toks: tokenize(pi.defaultText, ""), pos: 0, file: "")
      d = dp.parseExpr()
    ps.add(ProcParamType(name: pi.name, hasDefault: pi.hasDefault, defaultExpr: d))
  try:
    result = tc.arrangeNamedArgs(ps, args, named, line, "'" & name & "'")
  except NashCompileError:
    if not soft: raise
    result = @[]

# Like Nim's overload resolution: a user proc whose signature accepts the call wins over a
""")

# ---------------------------------------------------------------- 10: `x.f(key = v)` form
p.edit("src/10_typechecker_expr.nim", "method-call form: arrange named arguments of a builtin",
r"""        if hasNamed:
          cfail("TypeError", "No proc '" & mname & "' accepts these arguments (named arguments are only " &
                "supported for user-defined procs; check the parameter names and types)", e.line, tc.curFile)
""",
r"""        if hasNamed and builtinAcceptsNamed(mname):
          let barr = tc.arrangeBuiltinNamed(mname, ufcsArgs, e.callNamed, e.line,
                                            tc.collectProcCandidates(mname).len > 0)
          if barr.len > 0:
            ufcsArgs = barr                 # receiver first, then the arguments in parameter order
            e.callArgs = barr[1 .. ^1]      # the ekDot call keeps its form; the VM builds callUfcsArgs from this
            e.callNamed = @[]
        if e.callNamed.len > 0:
          cfail("TypeError", "No proc '" & mname & "' accepts these arguments (named arguments are only " &
                "supported for user-defined procs; check the parameter names and types)", e.line, tc.curFile)
""")

# ---------------------------------------------------------------- 10: `f(key = v)` form
p.edit("src/10_typechecker_expr.nim", "plain-call form: arrange named arguments of a builtin",
r"""      if hasNamed:
        let only = tc.collectProcCandidates(fnName)
""",
r"""      if hasNamed and builtinAcceptsNamed(fnName):
        let barr = tc.arrangeBuiltinNamed(fnName, e.callArgs, e.callNamed, e.line,
                                          tc.collectProcCandidates(fnName).len > 0 or fnName in tc.genericProcs)
        if barr.len > 0:
          e.callArgs = barr
          e.callNamed = @[]                 # INVARIANT: after checking, callNamed of a proc/builtin call is empty
      if e.callNamed.len > 0:
        let only = tc.collectProcCandidates(fnName)
""")

# ---------------------------------------------------------------- 11: countup/countdown fast path
p.edit("src/11_typechecker_stmt.nim", "arrange named arguments of countup/countdown before the counting-loop fast path",
r"""    s.forUnpack = false
    # countup / countdown: allocation-free counting loops
""",
r"""    s.forUnpack = false
    # countup(1, 9, step = 2): arrange first, otherwise the fast path below would drop the named argument
    if s.forIter.kind == ekCall and s.forIter.callNamed.len > 0 and s.forIter.callTarget.kind == ekIdent and
       s.forIter.callTarget.identName in ["countup", "countdown"] and
       not tc.scope.lookupSym(s.forIter.callTarget.identName)[0]:
      s.forIter.callArgs = tc.arrangeBuiltinNamed(s.forIter.callTarget.identName, s.forIter.callArgs,
                                                  s.forIter.callNamed, s.line, false)
      s.forIter.callNamed = @[]
    # countup / countdown: allocation-free counting loops
""")

# ---------------------------------------------------------------- 16: parameter info from the sig text
p.edit("src/16_runner_docs.nim", "nashBuiltinParamInfo: parameter names and default texts from the sig text",
r"""proc reportError(ex: ref Exception) =
""",
r"""# One parameter declaration of a sig text: "step: int = 1" -> name "step", default "1"; "sep: string | Regex = \"\"" -> default "\"\"".
proc parseBuiltinParamDecl(part: string): BuiltinParamInfo =
  var depth = 0
  var inStr = false
  var eq = -1
  for i in 0 ..< part.len:
    let c = part[i]
    if inStr:
      if c == '"': inStr = false
    elif c == '"': inStr = true
    elif c in {'(', '[', '{'}: inc depth
    elif c in {')', ']', '}'}: dec depth
    elif c == '=' and depth == 0:
      eq = i
      break
  let head = (if eq >= 0: part[0 ..< eq] else: part).strip()
  result.name = head.split({':', ' '})[0]
  if eq >= 0:
    result.hasDefault = true
    result.defaultText = part[eq + 1 .. ^1].strip()

# CONTRACT(16->10): named arguments of builtins use these names/defaults; a `sig` must list its parameters as
# `name: type` or `name: type = default` with a default that parses as a Nash expression.
proc nashBuiltinParamInfo(name: string): seq[BuiltinParamInfo] =
  for d in BuiltinDocs:
    if d.name != name: continue
    let lp = d.sig.find('(')
    if lp < 0: return
    var depth = 0
    var inStr = false
    var cur = ""
    var i = lp + 1
    while i < d.sig.len:
      let c = d.sig[i]
      if inStr:
        cur.add(c)
        if c == '"': inStr = false
      elif c == '"':
        cur.add(c)
        inStr = true
      elif c in {'(', '[', '{'}:
        inc depth
        cur.add(c)
      elif c in {')', ']', '}'}:
        if depth == 0: break
        dec depth
        cur.add(c)
      elif c == ',' and depth == 0:
        if cur.strip().len > 0: result.add(parseBuiltinParamDecl(cur.strip()))
        cur = ""
      else:
        cur.add(c)
      inc i
    if cur.strip().len > 0: result.add(parseBuiltinParamDecl(cur.strip()))
    return

proc reportError(ex: ref Exception) =
""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n130_builtin_named_args.nash", "named arguments of builtins: call, method and for-loop forms",
r"""let parts = "a,b,c".split(sep = ",")
echo parts.len
echo parts[2]
echo "a-b".replace(sub = "-", by = "+")
echo join(@["a", "b"], sep = "/")
echo getEnv("NASH_UNSET_VAR_XYZ_12345", default = "fallback")
var xs = @[1, 2]
xs.add(item = 3)
echo xs.len
for i in countup(1, 6, step = 2):
  echo i
echo "hello".find(item = "l")
""")
p.new_file("tests/new/n130_builtin_named_args.expected", "expected output of n130",
"3\nc\na+b\na/b\nfallback\n3\n1\n3\n5\n2\n")

p.new_file("tests/new/n131_builtin_named_order.nash", "named builtin arguments in any order; skipped parameter takes its default",
r"""let r = parseArgs(valueOpts = @["x"])
echo r.rest.len
echo r.flags.len
echo replace(by = "+", sub = "-", s = "x-y")
echo "p-q".replace(by = "*", sub = "-")
""")
p.new_file("tests/new/n131_builtin_named_order.expected", "expected output of n131",
"0\n0\nx+y\np*q\n")

p.new_file("tests/new/n132_builtin_named_user_shadow.nash", "a user proc of the same name does not hide the builtin when its types do not fit",
r"""proc split(n: int, sep: int): int = n + sep
echo split(1, sep = 2)
echo "a,b".split(sep = ",").len
""")
p.new_file("tests/new/n132_builtin_named_user_shadow.expected", "expected output of n132",
"3\n2\n")

p.new_file("tests/new/n133_builtin_named_unknown.nash", "error: unknown parameter name of a builtin",
r"""# expect-error: has no parameter named 'foo'
echo "a,b".split(foo = ",")
""")
p.new_file("tests/new/n134_builtin_named_missing.nash", "error: a required parameter is skipped",
r"""# expect-error: Missing argument 's'
echo replace(by = "+", sub = "-")
""")
p.new_file("tests/new/n135_builtin_named_twice.nash", "error: a parameter is given positionally and by name",
r"""# expect-error: given more than once
echo "a".split(",", sep = ";")
""")

# ---------------------------------------------------------------- docs (rule R8)
A = "ARCHITECTURE.md"
p.edit(A, "revision line", "**Revision 16** (2026-11-28).", "**Revision 17** (2026-11-28).")
p.edit(A, "history entry",
"98 tests. If you were given an older revision",
"98 tests;\nrev 17 = named arguments for builtins (6.3, 8, 9, 15, 17), tests n130-n135. If you were given an older revision")
p.edit(A, "6.3 builtins and named arguments",
"(`checkBuiltinCall` in 09), so user procs shadow builtins of the same name when types fit.",
"(`checkBuiltinCall` in 09), so user procs shadow builtins of the same name when types fit. A call with named arguments that no user\n"
"proc accepts is arranged for the builtin (`arrangeBuiltinNamed`, 10; names/defaults from `nashBuiltinParamInfo`, 16) before `checkBuiltinCall` runs.")
p.edit(A, "section 8 named arguments",
"  Not supported: builtins (clear error). The parser accepts both",
"  Builtins: `split(s, sep = \",\")`, `xs.add(item = 3)`, `for i in countup(1, 9, step = 2)`. The parameter names and the default texts are\n"
"  read from the `sig` text of the builtin's `BuiltinDocs` row (`nashBuiltinParamInfo`, 16; the default text is parsed as a Nash\n"
"  expression); `arrangeBuiltinNamed` (10) arranges them like `arrangeNamedArgs`, so 09/13 still see positional calls. Excluded:\n"
"  `newException`, `getCurrentException*`, `fromJson`, `initHashSet`/`initOrderedSet`, `mitems`/`mpairs`/`mvalues` (`builtinNoNamed`, 10).\n"
"  The parser accepts both")
p.edit(A, "section 9 sig text",
"duplicate `case` labels (a compile error) by name.",
"duplicate `case` labels (a compile error) by name.\n"
"The `sig` text is also parsed for named arguments (`nashBuiltinParamInfo`, 16): list parameters as `name: type` or `name: type = default`\n"
"with a default that parses as a Nash expression, and keep the order the builtin's typing rule in 09 expects.")
p.edit(A, "section 15 not implemented",
"expected), named arguments for builtins, module",
"expected), module")
p.edit(A, "section 15 looseness",
"* Named arguments: builtins are not supported (idea: parameter names from `BuiltinDocs`, default texts would\n  have to be parsed); ",
"* Named arguments: for builtins the names and defaults come from the `sig` text, so a wrong sig breaks the named call of that builtin\n  (the positional call still works); ")
p.edit(A, "section 15 planned order",
"import/namespaces, named arguments for builtins (named arguments for procs and\n`set[T]`/`HashSet[T]` are done).",
"import/namespaces (named arguments for procs and builtins, and\n`set[T]`/`HashSet[T]`, are done).")
p.edit(A, "test index",
"n120–n125 command-call syntax.",
"n120–n125 command-call syntax, n130–n135 named arguments for builtins (n133–n135 are error tests).")
p.edit(A, "decision log",
"cannot change the meaning of any existing expression (`a -1`, `a - 1`, `a[i]`, `f (x)`) |",
"cannot change the meaning of any existing expression (`a -1`, `a - 1`, `a[i]`, `f (x)`) |\n"
"| Named arguments of builtins are arranged in the type checker from the `BuiltinDocs` `sig` text (parameter names, parsed default expressions); 09/13 stay positional | one source of truth for builtin signatures, no per-builtin change; same lowering as user procs |")

p.run()
