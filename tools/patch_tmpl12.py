#!/usr/bin/env python3
"""
Round T12 (section 25, `tmpl-12-typedesc`, decision D19): `typedesc` parameters of templates.

    template mk(T: typedesc, name: untyped, v: T) = var name: T = v
    mk(int, a, 5)          mk(seq[string], xs, @["a"])

The argument of a `typedesc` parameter must be a TYPE expression (`exprToType`, the resolver of `f[int](x)`). While the call is
picked, its arguments checked and its expansion checked, the parameter name is bound as an ordinary type name (`bindTypeParams`,
the T7 mechanism), so `T` works in the other parameter types and in the result type. The tokens of the argument are ALSO pasted
at each use of the parameter, like any other parameter, so `T(x)` in the body is `float(x)` when the argument is `float`.
No new value kind; `default(T)` / `sizeof(T)` do not exist in Nash and are not added. 10 and 22 only (07 needs no change:
`typedesc` is an ordinary type name there).

base commit seen by the author: 8bf1b1c + T8 + T9 + T10 + T11 (the files of the pack at rev 165). NOT compiled, NOT run:
every expected output of the tests is computed by hand.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-12-typedesc",
          title="templates: typedesc parameters (section 25, round T12, D19)",
          requires=[])

F10 = "src/10_typechecker_expr.nim"
F22 = "src/22_pager_manual.nim"

# ---------------------------------------------------------------- 10: helpers --------------------------------------------------
p.edit(F10, "T12: tmplIsTypedesc / tmplHasTypedesc after tmplTypeName",
'''  elif p.typ.kind == tnNamed: result = p.typ.tnName
  else: result = ""

''',
'''  elif p.typ.kind == tnNamed: result = p.typ.tnName
  else: result = ""

# T12 (D19): is `p` a `typedesc` parameter of a template? The argument is a type (`mk(int, a)`); see `tmplTypedescType`.
proc tmplIsTypedesc(p: ParamDecl): bool =
  not p.typ.isNil and p.typ.kind == tnNamed and p.typ.tnModule.len == 0 and p.typ.tnArgs.len == 0 and p.typ.tnName == "typedesc"

proc tmplHasTypedesc(t: Stmt): bool =
  for p in t.procParams:
    if tmplIsTypedesc(p): return true

''')

p.edit(F10, "T12: tmplSigKey, a typedesc parameter is its own key part (`typedesc` and `untyped` overloads differ)",
'''    elif tn in ["untyped", "typed"]:
      result.add("*;")
''',
'''    elif tmplIsTypedesc(p):
      result.add("typedesc;")
    elif tn in ["untyped", "typed"]:
      result.add("*;")
''')

# ---------------------------------------------------------------- 10: resolve the argument -------------------------------------
p.edit(F10, "T12: tmplTypedescType before expandTemplateStmts",
'''# Builds the expanded `seq[Stmt]` of calling template `t` (`name`) with `args` at `ln` (checks arity, defaults, non-`untyped` args,''',
'''# T12 (D19): the type that the argument tokens `toks` of `typedesc` parameter `p` name. The argument is read as a TYPE expression, the
# way the `[int]` of `f[int](x)` is (`exprToType`: a type name, `seq[T]`, `Table[K, V]`, a generic type with arguments, `m.Type`); a
# value is an error that names the parameter. No scope is touched, so there is nothing to snapshot.
proc tmplTypedescType(tc: TypeChecker, t: Stmt, p: ParamDecl, toks: seq[Token], ln: int): NType =
  try:
    let ax = parseExprTokens(toks, tc.curFile, ln)
    result = tc.exprToType(ax)
  except NashCompileError as err:
    err.msg &= " (argument '" & p.name & "' of template '" & t.procName & "' must be a type)"
    raise

# Builds the expanded `seq[Stmt]` of calling template `t` (`name`) with `args` at `ln` (checks arity, defaults, non-`untyped` args,''')

p.edit(F10, "T12: expandTemplateStmts checks a typedesc argument as a type (it is still pasted like `untyped`)",
'''    if tmplTypeName(p) != "untyped": tc.checkTemplateArg(t, p, got[i], ln)
''',
'''    if tmplIsTypedesc(p): discard tc.tmplTypedescType(t, p, got[i], ln)      # T12 (D19): must name a type; pasted like `untyped`
    elif tmplTypeName(p) != "untyped": tc.checkTemplateArg(t, p, got[i], ln)
''')

# ---------------------------------------------------------------- 10: binding ---------------------------------------------------
p.edit(F10, "T12: bindTemplateGenerics also binds the typedesc parameters",
'''proc bindTemplateGenerics(tc: TypeChecker, t: Stmt, args: seq[TmplArg], explicit: seq[NType], ln: int): TmplGen =
  if t.procTmplGenerics.len == 0: return
  let types = tc.tmplInferGenerics(t, args, explicit, ln)
  if types.len != t.procTmplGenerics.len: return
  result.names = t.procTmplGenerics
  result.saved = tc.bindTypeParams(result.names, types)
''',
'''proc bindTemplateGenerics(tc: TypeChecker, t: Stmt, args: seq[TmplArg], explicit: seq[NType], ln: int): TmplGen =
  var names: seq[string]
  var types: seq[NType]
  if t.procTmplGenerics.len > 0:
    let gtypes = tc.tmplInferGenerics(t, args, explicit, ln)
    if gtypes.len == t.procTmplGenerics.len:
      names = t.procTmplGenerics
      types = gtypes
  # T12 (D19): the name of a `typedesc` parameter is bound to the type its argument (or its default) names, so it is a type name in
  # the other parameter types, in the result type and in the body. A call that does not map onto the parameters, a `:` block for it
  # and a missing argument are reported by `expandTemplateStmts`; a value is an error here (no match among overloads).
  if tmplHasTypedesc(t):
    let (fits, got, has, blk) = tmplMapArgs(t, args)
    if fits:
      for i in 0 ..< t.procParams.len:
        let pd = t.procParams[i]
        if not tmplIsTypedesc(pd): continue
        var toks: seq[Token]
        if has[i]:
          if blk[i]: continue
          toks = got[i]
        elif pd.defaultSrc.len > 0:
          toks = tc.tmplDefaultTokens(pd, ln)
        else:
          continue
        names.add(pd.name)
        types.add(tc.tmplTypedescType(t, pd, toks, ln))
  if names.len == 0: return
  result.names = names
  result.saved = tc.bindTypeParams(names, types)
''')

p.edit(F10, "T12: matchTemplateCand binds for a typedesc template too",
'''  var gen: TmplGen
  if t.procTmplGenerics.len > 0:
    try: gen = tc.bindTemplateGenerics(t, args, explicit, ln)''',
'''  var gen: TmplGen
  if t.procTmplGenerics.len > 0 or tmplHasTypedesc(t):
    try: gen = tc.bindTemplateGenerics(t, args, explicit, ln)''')

p.edit(F10, "T12: matchTemplateCand scores a typedesc argument +2 (it already resolved as a type while binding)",
'''    elif ptn == "untyped":
      score += 1
    else:
      let snap = tc.snapshotChecker()''',
'''    elif ptn == "untyped":
      score += 1
    elif tmplIsTypedesc(p):
      score += 2        # T12: a type argument beats `untyped`; a value never got here (the bind above failed: no match)
    else:
      let snap = tc.snapshotChecker()''')

# ---------------------------------------------------------------- 22: manual ----------------------------------------------------
p.edit(F22, "T12: manual, Templates part: the typedesc paragraph",
'''  Hygiene: a name the body declares (var let const, for variables, except
''',
'''  Type parameter: `template mk(T: typedesc, name: untyped, v: T)` takes
  a TYPE as its argument: mk(int, a, 5), mk(seq[string], xs, @["a"]). T is
  bound to it while the call is checked, so T can be used in the other
  parameter types, in the result type and in the body (`var name: T = v`).
  The type is also pasted where T is written, so T(x) in the body is
  float(x) for the argument float. A default is allowed (`T: typedesc =
  int`). An argument that is not a type is an error, and among overloads
  a typedesc parameter beats an `untyped` one for a type. There is no
  default(T) or sizeof(T) in Nash.
  Hygiene: a name the body declares (var let const, for variables, except
''')

p.edit(F22, "T12: manual, limits: typedesc is no longer an error",
'''  static, `when` in a body, a typed varargs (varargs[int]), typedesc
  parameter or
  template operator: each is an error. An unknown constraint name is an
  error. T is fixed by a typed argument or f[int](x) only (not by
  an untyped one or the result type); f[int](x) works for a plain name,
''',
'''  static, `when` in a body, a typed varargs (varargs[int]) or a
  template operator: each is an error. An unknown constraint name is an
  error. A typedesc parameter is a type name and a pasted copy: T(x)
  works only where float(x) would (a builtin type name; F(x) for a type
  alias fails outside templates too). T is fixed by a typed argument or
  f[int](x) only (not by an untyped one or the result type); f[int](x)
  works for a plain name,
''')

# ---------------------------------------------------------------- tests ---------------------------------------------------------
p.new_file("tests/new/n650_typedesc_var.nash", "T12: typedesc in a declaration template; T in a parameter type",
'''template mkVar(T: typedesc, name: untyped, v: T) =
  var name: T = v

mkVar(int, a, 5)
mkVar(string, s, "hi")
mkVar(seq[int], xs, @[1, 2, 3])
mkVar(float, f, 2.5)
a = a + 1
echo a
echo s & "!"
echo xs.len
echo f
''')
p.new_file("tests/new/n650_typedesc_var.expected", "T12: expected output of n650",
'''6
hi!
3
2.5
''')

p.new_file("tests/new/n651_typedesc_result.nash", "T12: T as the result type and T(x) in the body",
'''template zero(T: typedesc): T = T(0)

echo zero(int)
echo zero(float)
''')
p.new_file("tests/new/n651_typedesc_result.expected", "T12: expected output of n651",
'''0
0.0
''')

p.new_file("tests/new/n652_typedesc_overload.nash", "T12: a typedesc overload beats untyped for a type, loses for a value",
'''template which(x: untyped): string = "untyped"
template which(T: typedesc): string = "typedesc"

echo which(int)
echo which(5)
echo which(seq[string])
''')
p.new_file("tests/new/n652_typedesc_overload.expected", "T12: expected output of n652",
'''typedesc
untyped
typedesc
''')

p.new_file("tests/new/n653_typedesc_conv.nash", "T12: T(x) pastes as a builtin conversion",
'''template conv(T: typedesc, x: untyped): T = T(x)

echo conv(float, 3)
echo conv(int, 7)
''')
p.new_file("tests/new/n653_typedesc_conv.expected", "T12: expected output of n653",
'''3.0
7
''')

p.new_file("tests/new/n654_typedesc_default.nash", "T12: a typedesc parameter with a default",
'''template castTo(x: untyped, T: typedesc = float): T = T(x)

echo castTo(4)
echo castTo(4, int)
''')
p.new_file("tests/new/n654_typedesc_default.expected", "T12: expected output of n654",
'''4.0
4
''')

p.new_file("tests/new/n655_typedesc_object.nash", "T12: a user object type as the argument",
'''type Point = object
  x, y: int

template mkPoint(T: typedesc, name: untyped) =
  var name = T(x: 1, y: 2)

mkPoint(Point, p)
echo p.x + p.y
''')
p.new_file("tests/new/n655_typedesc_object.expected", "T12: expected output of n655",
'''3
''')

p.new_file("tests/new/n656_typedesc_twice.nash", "T12: two typedesc parameters and two expansions in one scope",
'''template pair(A: typedesc, B: typedesc, a: untyped, b: untyped, x: A, y: B) =
  var a: A = x
  var b: B = y

pair(int, string, n1, s1, 4, "four")
pair(string, int, s2, n2, "two", 2)
echo n1, " ", s1
echo s2, " ", n2
''')
p.new_file("tests/new/n656_typedesc_twice.expected", "T12: expected output of n656",
'''4 four
two 2
''')

p.new_file("tests/new/n657_typedesc_not_a_type_err.nash", "T12 (error): a value for a typedesc parameter",
'''# expect-error: must be a type
template mkVar(T: typedesc, name: untyped, v: T) =
  var name: T = v

mkVar(5, a, 1)
''')

p.new_file("tests/new/n658_typedesc_unknown_err.nash", "T12 (error): an unknown type name",
'''# expect-error: Unknown type 'Foo'
template mkVar(T: typedesc, name: untyped, v: T) =
  var name: T = v

mkVar(Foo, a, 1)
''')

p.new_file("tests/new/n659_typedesc_block_err.nash", "T12 (error): a ':' block cannot go to a typedesc parameter",
'''# expect-error: cannot receive a ':' block
template t(T: typedesc) =
  echo 1

t:
  echo 2
''')

p.run()
