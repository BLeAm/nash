#!/usr/bin/env python3
"""
Patch tmpl-10-varargs (roadmap 25, round T10): `varargs[untyped]` in templates (D17).
Base: dev-template, hash 8bf1b1c (T1..T9 applied). NOT built or run by the author.
Run from the repository root:  python3 tools/patch_tmpl_10_varargs.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-10-varargs", title="varargs[untyped] parameter of a template (section 25, round T10)", requires=[])

# ---------------------------------------------------------------- 07 parser: validate the declaration
p.edit("src/07_parser.nim", "template: validate varargs parameters",
"""cfail("ParseError", "Duplicate parameter '" & params[i].name & "' in template '" & name & "'", ln, p.file)""",
"""cfail("ParseError", "Duplicate parameter '" & params[i].name & "' in template '" & name & "'", ln, p.file)
    # T10 (D17, section 25): `varargs[untyped]` takes every remaining argument of a call as one comma list. It must be the last
    # parameter (an `untyped` block parameter may follow it); any other element type is "not supported yet".
    if isTmplDecl:
      for i in 0 ..< params.len:
        let pt = params[i].typ
        if not pt.isNil and pt.kind == tnNamed and pt.tnModule.len == 0 and pt.tnName == "varargs":
          if pt.tnArgs.len != 1:
            cfail("ParseError", "template '" & name & "': 'varargs' needs an element type: varargs[untyped]", ln, p.file)
          let el = pt.tnArgs[0]
          let elName = (if el.kind == tnNamed and el.tnModule.len == 0 and el.tnArgs.len == 0: el.tnName else: "...")
          if elName != "untyped":
            cfail("ParseError", "template '" & name & "': varargs[" & elName & "] is not supported yet (only varargs[untyped])", ln, p.file)
          if params[i].defaultSrc.len > 0 or params[i].isVar:
            cfail("ParseError", "template '" & name & "': the varargs parameter '" & params[i].name & "' cannot have a default value or be 'var'", ln, p.file)
          var lastOk = i == params.len - 1
          if i == params.len - 2:
            let lt = params[i + 1].typ
            lastOk = lt.isNil or (lt.kind == tnNamed and lt.tnModule.len == 0 and lt.tnArgs.len == 0 and lt.tnName == "untyped")
          if not lastOk:
            cfail("ParseError", "template '" & name & "': the varargs parameter '" & params[i].name & "' must be the last parameter (only an untyped block parameter may follow it)", ln, p.file)""")

# ---------------------------------------------------------------- 10 checker
p.edit("src/10_typechecker_expr.nim", "tmplIsVariadic + tmplTypeName",
"""# The name of a template parameter's type when it is a plain name (`untyped`, `typed`, `int`, ...); "" for a composite type.
proc tmplTypeName(p: ParamDecl): string =
  if p.typ.isNil: result = "untyped"
""",
"""# T10 (D17): is `p` the `varargs[untyped]` parameter of a template? (07 accepts no other `varargs`.)
proc tmplIsVariadic(p: ParamDecl): bool =
  not p.typ.isNil and p.typ.kind == tnNamed and p.typ.tnModule.len == 0 and p.typ.tnName == "varargs"

# The name of a template parameter's type when it is a plain name (`untyped`, `typed`, `int`, ...); "" for a composite type.
proc tmplTypeName(p: ParamDecl): string =
  if p.typ.isNil: result = "untyped"
  elif tmplIsVariadic(p): result = "untyped"      # T10: a variadic parameter counts as `untyped` everywhere
""")

p.edit("src/10_typechecker_expr.nim", "tmplSigKey: variadic is its own signature",
"""    if tn in ["untyped", "typed"]:
      result.add("*;")
""",
"""    if tmplIsVariadic(p):
      result.add("*...;")
    elif tn in ["untyped", "typed"]:
      result.add("*;")
""")

p.edit("src/10_typechecker_expr.nim", "tmplSigStr: print varargs[untyped]",
"""    var tn = tmplTypeName(p)
    if tn.len == 0:
""",
"""    var tn = tmplTypeName(p)
    if tmplIsVariadic(p): tn = "varargs[untyped]"
    elif tn.len == 0:
""")

p.edit("src/10_typechecker_expr.nim", "tmplFoldVarargs (new)",
"""# The tokens of the body of template `t` (25.9, T2a note 1)""",
"""# Section 25, round T10 (D17): the index of the `varargs[untyped]` parameter of `t`, or -1.
proc tmplVariadicIdx(t: Stmt): int =
  for i in 0 ..< t.procParams.len:
    if tmplIsVariadic(t.procParams[i]): return i
  -1

# CONTRACT(T10): every place that maps call arguments onto the parameters of a template (`expandTemplateStmts`, `tmplMapArgs`,
# `matchTemplateCand`) first calls this. The positional arguments from the variadic parameter on become ONE positional argument whose
# tokens are the arguments with the commas kept (an argument of several tokens is put in ( ) on its own), so the mappers below see an
# ordinary call. No surplus argument leaves the variadic parameter unfilled: the mappers read that as "empty". `why` is set (and the
# input returned) when the call cannot work: a `:` block for a template whose LAST parameter is the variadic one.
proc tmplFoldVarargs(t: Stmt, args: seq[TmplArg], why: var string): seq[TmplArg] =
  let v = tmplVariadicIdx(t)
  if v < 0: return args
  let np = t.procParams.len
  var nPos = 0
  var mergedAt = -1
  var merged: seq[Token]
  for a in args:
    if a.isBlock:
      if v == np - 1:
        why = "a ':' block cannot be given: the last parameter '" & t.procParams[v].name & "' is varargs"
        return args
      result.add(a)
    elif a.name.len > 0:
      result.add(a)
    elif nPos < v:
      result.add(a)
      inc nPos
    else:
      inc nPos
      let ln = a.toks[0].line
      if mergedAt < 0:
        mergedAt = result.len
        result.add(TmplArg())
      else:
        merged.add(Token(kind: tokComma, lexeme: ",", line: ln))
      if tmplNeedsParens(a.toks):
        merged.add(Token(kind: tokLParen, lexeme: "(", line: ln))
        for x in a.toks: merged.add(x)
        merged.add(Token(kind: tokRParen, lexeme: ")", line: ln))
      else:
        for x in a.toks: merged.add(x)
  if mergedAt >= 0: result[mergedAt].toks = merged

# The tokens of the body of template `t` (25.9, T2a note 1)""")

# expandTemplateStmts
p.edit("src/10_typechecker_expr.nim", "expandTemplateStmts: fold the call arguments",
"""  var pos = 0
  for a in args:
    var idx = -1
    if a.isBlock:
      # T4: as in Nim""",
"""  var fwhy = ""
  let fargs = tmplFoldVarargs(t, args, fwhy)       # T10 (D17)
  if fwhy.len > 0: cfail("TypeError", "template '" & name & "': " & fwhy, ln, tc.curFile)
  var pos = 0
  for a in fargs:
    var idx = -1
    if a.isBlock:
      # T4: as in Nim""")

p.edit("src/10_typechecker_expr.nim", "expandTemplateStmts: a missing varargs is empty",
"""      if p.defaultSrc.len > 0: got[i] = tc.tmplDefaultTokens(p, ln)
      else: cfail(""",
"""      if p.defaultSrc.len > 0: got[i] = tc.tmplDefaultTokens(p, ln)
      elif tmplIsVariadic(p): got[i] = @[]       # T10: no argument for varargs pastes nothing
      else: cfail(""")

p.edit("src/10_typechecker_expr.nim", "expandTemplateStmts: the variadic list is not wrapped again",
"""    var tk = got[i]
    if tmplNeedsParens(tk):""",
"""    var tk = got[i]
    if not tmplIsVariadic(p) and tmplNeedsParens(tk):""")

# tmplMapArgs
p.edit("src/10_typechecker_expr.nim", "tmplMapArgs: fold the call arguments",
"""  var blk = newSeq[bool](np)
  var pos = 0
  for a in args:""",
"""  var blk = newSeq[bool](np)
  var fwhy = ""
  let fargs = tmplFoldVarargs(t, args, fwhy)       # T10 (D17)
  if fwhy.len > 0: return (false, got, has, blk)
  var pos = 0
  for a in fargs:""")

# matchTemplateCand
p.edit("src/10_typechecker_expr.nim", "matchTemplateCand: fold the call arguments",
"""  var pos = 0
  for a in args:
    var idx = -1
    if a.isBlock:
      if np == 0 or has[np - 1]: return (false, 0)""",
"""  var fwhy = ""
  let fargs = tmplFoldVarargs(t, args, fwhy)       # T10 (D17)
  if fwhy.len > 0: return (false, 0)
  var pos = 0
  for a in fargs:
    var idx = -1
    if a.isBlock:
      if np == 0 or has[np - 1]: return (false, 0)""")

p.edit("src/10_typechecker_expr.nim", "matchTemplateCand: a missing varargs is empty",
"""      if p.defaultSrc.len == 0: return (false, 0)
      got[i] = tc.tmplDefaultTokens(p, ln)""",
"""      if tmplIsVariadic(p):
        got[i] = @[]
        continue
      if p.defaultSrc.len == 0: return (false, 0)
      got[i] = tc.tmplDefaultTokens(p, ln)""")

p.edit("src/10_typechecker_expr.nim", "matchTemplateCand: a fixed overload beats a variadic one",
"""if t.procTmplGenerics.len > 0: dec score""",
"""if tmplVariadicIdx(t) >= 0: dec score       # T10: a fixed overload beats a variadic one
  if t.procTmplGenerics.len > 0: dec score""")

# ---------------------------------------------------------------- 22 manual
p.edit("src/22_pager_manual.nim", "manual section 6: Variadic paragraph",
"""  Hygiene: a name the body declares (var let const, for variables, except
""",
"""  Variadic: the last ordinary parameter may be `varargs[untyped]`. It
  takes every remaining argument, in order, with the commas kept, and is
  pasted as that list: `template log(a: varargs[untyped]) = echo a` makes
  log 1, 2 into echo 1, 2. No argument pastes nothing (g(a) becomes g()).
  An argument of several tokens is put in ( ). A typed element such as
  varargs[int] is an error, and only an `untyped` block parameter may
  follow it (`t a, b:`). A fixed overload beats a variadic one.
  Hygiene: a name the body declares (var let const, for variables, except
""")

p.edit("src/22_pager_manual.nim", "manual section 13: limits",
"""  static, `when` in a body, varargs[untyped], typedesc parameter or
""",
"""  static, `when` in a body, a typed varargs (varargs[int]), typedesc
  parameter or
""")

p.edit("src/22_pager_manual.nim", "manual section 13: varargs limits",
"""?name never shows the body of a
  template.
""",
"""?name never shows the body of a
  template. A varargs[untyped] list is pasted, it is not a seq (no a.len,
  no `for x in a`; write @[a] for that), and an argument written
  name = value is a named argument, not a list element.
""")

# ---------------------------------------------------------------- docs
p.edit("ARCHITECTURE.md", "revision line", "**Revision 160** (2026-12-21)", "**Revision 161** (2026-12-21)")

p.edit("docs/HISTORY.md", "history entry rev 161",
"""`[T: int | string]` is still untested (n622 uses user types).""",
"""`[T: int | string]` is still untested (n622 uses user types).
* **Rev 161** (2026-12-21), `tmpl-10-varargs` (roadmap 25, round T10; base `8bf1b1c` + T8 + T9; NOT yet run by the maintainer): `varargs[untyped]` in templates (D17). 07: the parameter list of a template is validated at the declaration: `varargs[untyped]` only (`varargs[int]` and any other element type is `ParseError: ... is not supported yet (only varargs[untyped])`), it must be the LAST parameter (or the one before a trailing `untyped` block parameter), no default, not `var`. 10: `tmplIsVariadic`, `tmplVariadicIdx` and `tmplFoldVarargs`: before the arguments are mapped onto the parameters (`expandTemplateStmts`, `tmplMapArgs`, `matchTemplateCand`) the surplus positional arguments become ONE argument with the commas kept (an argument of several tokens is put in ( ) on its own); a missing variadic argument is empty (`g(args)` becomes `g()`); a `:` block for a template whose last parameter is the variadic one is a TypeError; a variadic candidate scores one less than an equal fixed one; the signature key has `*...`; `tmplTypeName` says `untyped` for it, so every `untyped` rule applies. 21 needed no change (`typeNodeSrc` prints `varargs[untyped]`). Manual (22) sections 6 and 13. Tests n630-n638, REPL transcript n639. No VM change.""")

p.edit("docs/DECISIONS.md", "decision row D17",
"""| an interpolated token without `{` is O(1) skipped |""",
"""| an interpolated token without `{` is O(1) skipped |
| (rev 161, section 25 round T10, D17) `varargs[untyped]` is the only variadic template parameter: the surplus positional arguments are folded into one comma list (`tmplFoldVarargs`, 10) before the three argument mappers run, pasted at each use of the parameter, empty when there is none; it must be the last parameter (an `untyped` block parameter may follow); `varargs[T]` with another element type is a ParseError at the declaration | the folding leaves the mappers (`expandTemplateStmts`, `tmplMapArgs`, `matchTemplateCand`) almost unchanged and the substitution is the same code as for any parameter; Nim's typed `varargs[int]` is a container (`args.len`, `for a in args`) and an empty one needs an element type, which token substitution cannot give: it would be pasted as `@[...]` with per-argument type checks, a different meaning, so it needs its own decision and round | the pasted list is not a seq (`@[args]` makes one); `echo sep, args` with no variadic argument leaves a trailing comma; `name = value` after the fixed parameters is a named argument, not a list element; no `varargs[untyped]` for procs |""")

p.edit("docs/FEATURE_NOTES.md", "feature notes: templates entry",
"""`when` in a body, `varargs[untyped]`, `typedesc`, template operators, `do:` blocks.""",
"""`when` in a body, a typed `varargs[T]`, `typedesc`, template operators, `do:` blocks. Variadic templates (rev 161, round T10): `template log(args: varargs[untyped])` takes every remaining argument as one comma list that is pasted at each use of `args` (nothing when there is none); it must be the last parameter, only an `untyped` block parameter may follow.""")

p.edit("docs/LIMITATIONS.md", "limitations: templates list",
"""`when` in a body, `varargs[untyped]`, `typedesc` parameters, template operators, `do:` blocks.""",
"""`when` in a body, `varargs[T]` with a typed element (`varargs[untyped]` works since rev 161: the list is pasted, it is not a seq, an empty list can leave a trailing comma such as `echo sep, args`), `typedesc` parameters, template operators, `do:` blocks.""")

p.edit("docs/LIMITATIONS.md", "limitations: planned order",
"""(section 25) are done; next are the optional template follow-up rounds T10""",
"""(section 25) are done (T10 included); next are the optional template follow-up rounds T11""")

p.edit("docs/TESTING.md", "test index n630-n639",
"""n627 REPL transcript (`?name` shows `[T: SomeInteger]`).""",
"""n627 REPL transcript (`?name` shows `[T: SomeInteger]`). n630-n639 (round T10, `varargs[untyped]`; expected output written by hand, not yet run): n630 forward to `echo` (several, one, mixed arguments), n631 `@[args]` makes a seq, n632 zero arguments (`hello(args)` is `hello()`, `echo args` is an empty line), n633 a fixed parameter before the list (`@[args].join(sep)`), n634 a block parameter after the list, n635 a fixed overload beats a variadic one, n636 (error) `varargs[int]`, n637 (error) the list is not the last parameter, n638 (error) a `:` block for a template whose last parameter is varargs, n639 REPL transcript (`?f` shows `varargs[untyped]`).""")

p.edit("docs/roadmaps/25-templates.md", "25.4 row",
"""Planned (25.5): `varargs[untyped]` in T10, `typedesc` in T12 (a candidate).""",
"""`varargs[untyped]` works since T10 (rev 161); planned (25.5): `typedesc` in T12 (a candidate).""")

p.edit("docs/roadmaps/25-templates.md", "25.7 status row T10",
"""| T10 | `tmpl-10-varargs` | planned (rev 155) | n630-n639 reserved |""",
"""| T10 | `tmpl-10-varargs` | done (rev 161, NOT yet run by the maintainer; base `8bf1b1c` + T8 + T9) | n630-n638 (tests/new), n639 (REPL transcript) |""")

p.edit("docs/roadmaps/25-templates.md", "25.9 T10 note",
"""* **Plan of T8-T12 (rev 155).**""",
"""* **T10 (rev 161, `tmpl-10-varargs`, NOT yet run by the maintainer; D17 confirmed by the maintainer).** (1) F18 verified in the sources: three places map call arguments onto parameters, `expandTemplateStmts`, `tmplMapArgs` and `matchTemplateCand`; instead of teaching each a variadic rule, `tmplFoldVarargs` (10) rewrites the argument list first (surplus positional arguments -> one argument, commas kept, each multi-token argument in its own ( )), so the mappers are almost unchanged. (2) `varargs[untyped]` needs no parser change for its TYPE: `parseTypeNode` already reads `varargs[untyped]` as a `tnNamed` with one argument; 07 only validates the template header (element type, last position, no default, not `var`). (3) A variadic parameter reports `untyped` from `tmplTypeName`, so scoring, the block rule and the `checkTemplateArg` skip work unchanged; its signature key is `*...` (a fixed `untyped` parameter is `*`), its score is one less than an equal fixed candidate. (4) ASSUMPTIONS NOT verified (11 was not in the pack): the template branch of `checkStmtInner` (11) does not resolve parameter types at the declaration (T7 relied on this for `seq[T]`; a failure would be `Unknown type 'varargs'` on the declaration line); `tmplSigKey` is what 11 uses to replace a template of the same signature. (5) Why not `varargs[int]`: in Nim it is a container (`args.len`, `for a in args`) and an empty list needs an element type; substitution has neither, so it would have to be pasted as `@[...]` with per-argument checks, a different meaning: a round of its own, only if a real script needs it. (6) Known edges: `echo sep, args` with no variadic argument leaves a trailing comma (ParseError at the call); a `name = value` argument after the fixed ones is a named argument and an error unless the template has that parameter; a template whose variadic parameter is last cannot take a `:` block (TypeError). (7) Next round (`T11`, `tmpl-11-do-block`): send `04`, `06`, `07` (statement `else:` branch of T4, `parseBlock`, `parseExprOrCommand`), `10` (`templateBlockTokens`, `tmplMapArgs`, `tmplFoldVarargs`), `16` (`NashKeywords`), `17`, `tools/check_sync.py`, and this hand-off; answer Q8 first.

* **Plan of T8-T12 (rev 155).**""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n630_tmpl_varargs_echo.nash", "n630 forward varargs to echo",
"""template say(args: varargs[untyped]) =
  echo args

say "a", 1, 2 + 3
say "only"
say 1.5, true
""")
p.new_file("tests/new/n630_tmpl_varargs_echo.expected", "n630 expected",
"""a15
only
1.5true
""")

p.new_file("tests/new/n631_tmpl_varargs_seq.nash", "n631 @[args] makes a seq",
"""template items3(args: varargs[untyped]): untyped = @[args]

let xs = items3(1, 2, 3)
echo xs.len
var total = 0
for x in xs: total += x
echo total
let one = items3(7)
echo one.len, " ", one[0]
""")
p.new_file("tests/new/n631_tmpl_varargs_seq.expected", "n631 expected",
"""3
6
1 7
""")

p.new_file("tests/new/n632_tmpl_varargs_empty.nash", "n632 no arguments",
"""proc hello(): string = "hello"
proc add2(a: int, b: int): int = a + b

template callHello(args: varargs[untyped]): untyped = hello(args)
template callAdd(args: varargs[untyped]): untyped = add2(args)
template blank(args: varargs[untyped]) =
  echo args
  echo "end"

echo callHello()
echo callAdd(2, 3)
echo "start"
blank()
blank 7
""")
p.new_file("tests/new/n632_tmpl_varargs_empty.expected", "n632 expected",
"""hello
5
start

end
7
end
""")

p.new_file("tests/new/n633_tmpl_varargs_fixed_first.nash", "n633 a fixed parameter before the list",
"""template joinAll(sep: string, args: varargs[untyped]): untyped =
  @[args].join(sep)

echo joinAll("-", "a", "b", "c")
echo joinAll("+", "x")
""")
p.new_file("tests/new/n633_tmpl_varargs_fixed_first.expected", "n633 expected",
"""a-b-c
x
""")

p.new_file("tests/new/n634_tmpl_varargs_block.nash", "n634 a block parameter after the list",
"""template section(title: string, args: varargs[untyped], body: untyped) =
  echo "[", title, "]"
  echo args
  body
  echo "[/]"

section "S", 1, 2:
  echo "inside"

section "T":
  echo "in2"
""")
p.new_file("tests/new/n634_tmpl_varargs_block.expected", "n634 expected",
"""[S]
12
inside
[/]
[T]

in2
[/]
""")

p.new_file("tests/new/n635_tmpl_varargs_overload.nash", "n635 a fixed overload beats a variadic one",
"""template pick(a: untyped): untyped = "one"
template pick(args: varargs[untyped]): untyped = "many"

echo pick(1)
echo pick(1, 2)
echo pick()
""")
p.new_file("tests/new/n635_tmpl_varargs_overload.expected", "n635 expected",
"""one
many
many
""")

p.new_file("tests/new/n636_tmpl_varargs_int_err.nash", "n636 varargs[int] is not supported yet",
"""# expect-error: is not supported yet
template f(xs: varargs[int]) =
  echo xs

f 1
""")

p.new_file("tests/new/n637_tmpl_varargs_not_last_err.nash", "n637 the list must be the last parameter",
"""# expect-error: must be the last parameter
template f(xs: varargs[untyped], n: int) =
  echo n

f 1
""")

p.new_file("tests/new/n638_tmpl_varargs_block_err.nash", "n638 a block for a template whose last parameter is varargs",
"""# expect-error: last parameter
template f(xs: varargs[untyped]) =
  echo xs

f 1:
  echo 2
""")

p.new_file("tests/repl/n639_tmpl_varargs_repl.repl", "n639 REPL transcript",
"""template f(sep: string, args: varargs[untyped]) = echo sep
?f
f "x", 1, 2
""")
p.new_file("tests/repl/n639_tmpl_varargs_repl.expected", "n639 expected",
"""~Signature: && template f(sep: string, args: varargs[untyped])
x
""")

p.run()
