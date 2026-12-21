#!/usr/bin/env python3
"""
tmpl-3-hygiene: roadmap 25, round T3 - hygiene of template expansions (D9): `{.inject.}`, `{.gensym.}`, `{.dirty.}` get their meaning.
Base: dev-template, f0176d3 + T1 + T2a + T2b (rev 143, confirmed green at rev 144 by docs-tmpl-2b-green). Run from the repository root:

    python3 tools/patch_tmpl_3_hygiene.py --dry-run
    python3 tools/patch_tmpl_3_hygiene.py
    python3 tools/gen_template_hygiene_bench.py       # writes tests/bench/template_hygiene.nash and template_hygiene_hand.nash

Files: 10 (the renaming, one hook in expandTemplate), 19 (`isCompilerGenName`), 21 (three places hide generated names), tests n574-n581,
n579b and the REPL transcript n581b, tools/gen_template_hygiene_bench.py, docs (rev 145).
Expected after the build: run_tests.py 500 passed (491 + 9: n574 n575 n576 n577 n578 n579 n579b n580 n581), check_sync unchanged,
run_repl_tests.py one more test (n581b).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-3-hygiene",
          title="templates: hygiene by renaming, inject / gensym / dirty (T3)",
          requires=["docs-tmpl-2b-green"])

# base commit seen by the author: f0176d3 + T1 + T2a + T2b

# ---------------------------------------------------------------------------------------------------------------- 10: the renaming
p.edit('src/10_typechecker_expr.nim', 'hygiene block before substituteTemplateBody',
r"""# The body with every parameter replaced by its argument tokens (D5, D9 position rule): a name is NOT replaced after a `.` (a field or
""",
r"""# ==============================================================================
# Section 25, round T3: hygiene (D9). The names a template body DECLARES (var / let / const, `for` variables, `except e`, local proc
# names, lambda parameters) get a fresh name `_tm<N>_<name>` per expansion, so they can neither capture nor hide a name of the caller.
# The renaming is done on the tokens of the BODY before the arguments are pasted: an identifier of an argument is never touched.
# NOTE(design): the declared names come from a scan of the body TOKENS, not from the AST of the declaration-time parse: a token scan
# also sees the declarations inside expressions (lambda parameters, statement-list expressions, `try` / `case` / `if` used as values).
# ==============================================================================
type
  TmplDecls = object
    names: seq[string]       # every name the body declares (parameters included; `templateRenames` removes them)
    declAt: seq[int]         # the token indexes where a name is declared: renamed whatever the position rule says
    inject: seq[string]      # names with `{.inject.}` on a declaration
    gensym: seq[string]      # names with `{.gensym.}` on a declaration
    protect: seq[string]     # parameter names of local named procs: a call may name them, so they are never renamed

var tmplHygieneSeq = 0       # the N of `_tm<N>_x`: counts the expansions that renamed something; never reset (a REPL rollback keeps it)

# `body[i]` is `{.`: the pragma names up to the closing `.}` are added to `names`; returns the index after `.}`. When there is no
# pragma list at `i`, nothing is added and `i` itself is returned.
proc tmplPragmaAt(body: seq[Token], i: int, names: var seq[string]): int =
  if i >= body.len or not (body[i].kind == tokLBrace and body[i].lexeme == "{."): return i
  var j = i + 1
  while j < body.len and not (body[j].kind == tokRBrace and body[j].lexeme == ".}"):
    if body[j].kind == tokIdent: names.add(body[j].lexeme)
    inc j
  result = min(j + 1, body.len)

proc tmplAddDecl(d: var TmplDecls, name: string, at: int, prag: seq[string]) =
  d.declAt.add(at)
  if name notin d.names: d.names.add(name)
  if "inject" in prag and name notin d.inject: d.inject.add(name)
  if "gensym" in prag and name notin d.gensym: d.gensym.add(name)

# The positions of the parameter names of the bracketed list that opens at `body[openIdx]`: the identifier right after the opening
# bracket and after every comma of the outermost level (`(a, b: int, c: seq[int] = f(1, 2))` gives a, b, c). `closeIdx` receives the
# index of the matching closing bracket (`body.len` when there is none).
proc tmplParamPositions(body: seq[Token], openIdx: int, closeIdx: var int): seq[int] =
  var depth = 0
  var expectName = false
  var j = openIdx
  closeIdx = body.len
  while j < body.len:
    let k = body[j].kind
    if k == tokLParen or k == tokLBracket or k == tokLBrace:
      inc depth
      if depth == 1: expectName = true
    elif k == tokRParen or k == tokRBracket or k == tokRBrace:
      dec depth
      if depth <= 0:
        closeIdx = j
        break
    elif depth == 1:
      if k == tokIdent and expectName:
        result.add(j)
        expectName = false
      elif k == tokComma: expectName = true
      else: expectName = false
    inc j

# The index of the opening bracket that matches the closing bracket at `body[closeIdx]` (-1 when there is none).
proc tmplOpenBefore(body: seq[Token], closeIdx: int): int =
  var depth = 0
  var j = closeIdx
  while j >= 0:
    let k = body[j].kind
    if k == tokRParen or k == tokRBracket or k == tokRBrace: inc depth
    elif k == tokLParen or k == tokLBracket or k == tokLBrace:
      dec depth
      if depth == 0: return j
    dec j
  result = -1

# Where a name list starts after the `var` / `let` / `const` at `body[kw]`: the next token, or, in the indented block form, the first
# token of every line of the block (`var` NEWLINE INDENT `a = 1` NEWLINE `b = 2` DEDENT).
proc tmplDeclStarts(body: seq[Token], kw: int): seq[int] =
  let n = body.len
  if kw + 2 < n and body[kw + 1].kind == tokNewline and body[kw + 2].kind == tokIndent:
    var ind = 0
    var br = 0
    var lineStart = false
    var j = kw + 1
    while j < n:
      let kj = body[j].kind
      if kj == tokIndent:
        inc ind
        if ind == 1: lineStart = true
      elif kj == tokDedent:
        dec ind
        if ind <= 0: break
        if ind == 1: lineStart = true
      elif kj == tokNewline:
        if ind == 1 and br == 0: lineStart = true
      else:
        if lineStart and ind == 1 and br == 0: result.add(j)
        lineStart = false
        if kj == tokLParen or kj == tokLBracket or kj == tokLBrace: inc br
        elif kj == tokRParen or kj == tokRBracket or kj == tokRBrace: dec br
      inc j
  elif kw + 1 < n:
    result.add(kw + 1)

# The names of one declaration list that starts at `body[s]`: `a`, `a*`, `a {.inject.}`, `a, b`, or the tuple pattern `(a, b)`.
proc tmplScanVarNames(body: seq[Token], s: int, d: var TmplDecls) =
  let n = body.len
  var j = s
  if j >= n: return
  if body[j].kind == tokLParen:
    var m = j + 1
    while m < n and body[m].kind != tokRParen and body[m].kind != tokNewline:
      if body[m].kind == tokIdent: d.tmplAddDecl(body[m].lexeme, m, @[])
      inc m
    return
  while j < n and body[j].kind == tokIdent:
    let nameAt = j
    inc j
    if j < n and body[j].kind == tokOp and body[j].lexeme == "*": inc j
    var prag: seq[string]
    j = tmplPragmaAt(body, j, prag)
    d.tmplAddDecl(body[nameAt].lexeme, nameAt, prag)
    if j < n and body[j].kind == tokComma: inc j
    else: break

# Every declaration in the body tokens. Forms: var / let / const (one name, a list, a tuple pattern, the block form), `for a, b in`,
# `except e:` and `except T as e:`, `proc name(...)` (the NAME is declared, its parameters are only `protect`ed), an anonymous `proc (a)`
# and the lambda parameters of `x => ...` and `(a, b) => ...`. Type declarations are not scanned: they keep their names (25.9).
proc scanTemplateDecls(body: seq[Token]): TmplDecls =
  let n = body.len
  var i = 0
  while i < n:
    case body[i].kind
    of tokVar, tokLet, tokConst:
      if not (i > 0 and body[i - 1].kind == tokColon):       # `x: var int` is a type, not a declaration
        for s in tmplDeclStarts(body, i): tmplScanVarNames(body, s, result)
    of tokFor:
      var j = i + 1
      while j < n and body[j].kind != tokIn and body[j].kind != tokNewline and body[j].kind != tokColon:
        if body[j].kind == tokIdent: result.tmplAddDecl(body[j].lexeme, j, @[])
        inc j
    of tokExcept:
      if i + 2 < n and body[i + 1].kind == tokIdent and body[i + 2].kind == tokColon and
         body[i + 1].lexeme.len > 0 and not body[i + 1].lexeme[0].isUpperAscii():
        result.tmplAddDecl(body[i + 1].lexeme, i + 1, @[])   # the legacy form `except e:` (e is the message string)
      else:
        var j = i + 1
        while j + 1 < n and body[j].kind != tokColon and body[j].kind != tokNewline:
          if body[j].kind == tokIdent and body[j].lexeme == "as" and body[j + 1].kind == tokIdent:
            result.tmplAddDecl(body[j + 1].lexeme, j + 1, @[])
          inc j
    of tokProc:
      if body[i].lexeme != "template" and i + 1 < n and not (i > 0 and body[i - 1].kind == tokColon):   # after `:` it is a proc TYPE
        if body[i + 1].kind == tokIdent:
          let nameAt = i + 1
          var j = nameAt + 1
          if j < n and body[j].kind == tokOp and body[j].lexeme == "*": inc j
          if j < n and body[j].kind == tokLParen:
            var closeIdx = n
            let poss = tmplParamPositions(body, j, closeIdx)
            for pos in poss:
              if body[pos].lexeme notin result.protect: result.protect.add(body[pos].lexeme)
            j = closeIdx + 1
          var prag: seq[string]
          while j < n and body[j].kind != tokNewline and not (body[j].kind == tokAssign and body[j].lexeme == "="):
            if body[j].kind == tokLBrace and body[j].lexeme == "{.": j = tmplPragmaAt(body, j, prag)
            else: inc j
          result.tmplAddDecl(body[nameAt].lexeme, nameAt, prag)
        elif body[i + 1].kind == tokLParen:
          var closeIdx = n
          let poss = tmplParamPositions(body, i + 1, closeIdx)
          for pos in poss: result.tmplAddDecl(body[pos].lexeme, pos, @[])
    of tokArrow:
      if body[i].lexeme == "=>" and i > 0:
        if body[i - 1].kind == tokIdent:
          result.tmplAddDecl(body[i - 1].lexeme, i - 1, @[])
        elif body[i - 1].kind == tokRParen:
          let o = tmplOpenBefore(body, i - 1)
          if o >= 0:
            var closeIdx = n
            let poss = tmplParamPositions(body, o, closeIdx)
            for pos in poss: result.tmplAddDecl(body[pos].lexeme, pos, @[])
    else: discard
    inc i

# D9: the names to rename. A parameter is replaced by its argument, never renamed; the parameter of a local proc is never renamed.
# A name is renamed when it has `{.gensym.}` on a declaration, or when it has no `{.inject.}` and the template is not `{.dirty.}`.
proc templateRenames(d: TmplDecls, params: seq[string], dirty: bool): seq[string] =
  for nm in d.names:
    if nm in params or nm in d.protect: continue
    var ren = not dirty
    if nm in d.inject: ren = false
    if nm in d.gensym: ren = true
    if ren: result.add(nm)

# The body with the names of `ren` renamed to `prefix & name`. A declaration position is always renamed. Any other occurrence follows
# the position rule of D9 (the same one `substituteTemplateBody` uses): not after a `.` (a field or method), not when a `:` or `=`
# follows it directly inside `(` (a named argument or an object-construction field, `Point(x: x)` renames only the second `x`).
proc renameTemplateBody(body: seq[Token], d: TmplDecls, ren: seq[string], prefix: string): seq[Token] =
  var isDecl = newSeq[bool](body.len)
  for at in d.declAt: isDecl[at] = true
  var brk: seq[char]
  result = newSeqOfCap[Token](body.len)
  for i in 0 ..< body.len:
    let t = body[i]
    case t.kind
    of tokLParen: brk.add('(')
    of tokLBracket: brk.add('[')
    of tokLBrace: brk.add('{')
    of tokRParen, tokRBracket, tokRBrace:
      if brk.len > 0: brk.setLen(brk.len - 1)
    else: discard
    if t.kind == tokIdent and t.lexeme in ren:
      var doIt = isDecl[i]
      if not doIt:
        let afterDot = i > 0 and body[i - 1].kind == tokDot
        let named = brk.len > 0 and brk[^1] == '(' and i + 1 < body.len and
                    (body[i + 1].kind == tokColon or (body[i + 1].kind == tokAssign and body[i + 1].lexeme == "="))
        doIt = not afterDot and not named
      if doIt:
        var r = retoken(t, t.line)
        r.lexeme = prefix & t.lexeme
        result.add(r)
        continue
    result.add(t)

# The tokens of the body of template `t` with hygiene applied (the input of `substituteTemplateBody`). Costs one scan of the body.
proc hygienicTemplateBody(t: Stmt): seq[Token] =
  result = templateBodyTokens(t)
  if result.len == 0: return
  var params: seq[string]
  for pd in t.procParams: params.add(pd.name)
  let d = scanTemplateDecls(result)
  let ren = templateRenames(d, params, t.procTemplateDirty)
  if ren.len == 0: return
  inc tmplHygieneSeq
  result = renameTemplateBody(result, d, ren, "_tm" & $tmplHygieneSeq & "_")

# The body with every parameter replaced by its argument tokens (D5, D9 position rule): a name is NOT replaced after a `.` (a field or
""")
p.edit('src/10_typechecker_expr.nim', 'expandTemplate uses the hygienic body',
r"""substituteTemplateBody(templateBodyTokens(t), pasted, ln)""",
r"""substituteTemplateBody(hygienicTemplateBody(t), pasted, ln)""")

# ------------------------------------------------------------------------------------------------ 19 / 21: hide the generated names
p.edit('src/19_completion.nim', 'isCompilerGenName + addMemberName',
r"""proc addMemberName(res: var seq[string], name: string) =
  if name.len > 0 and not name.startsWith("_for_t") and name notin res: res.add(name)
""",
r"""# NOTE(design): section 25, T3. The names the compiler makes are never shown to the person: `_for_tN` (loop temporaries, 07) and
# `_tm<N>_x` (a name declared by a template body, renamed per expansion, 10). Every list of names (here, `?alias`, `:modules`,
# `:whos`) asks this proc.
proc isCompilerGenName(name: string): bool =
  if name.startsWith("_for_t"): return true
  if not name.startsWith("_tm"): return false
  var i = 3
  while i < name.len and name[i] in {'0'..'9'}: inc i
  result = i > 3 and i < name.len and name[i] == '_'

proc addMemberName(res: var seq[string], name: string) =
  if name.len > 0 and not isCompilerGenName(name) and name notin res: res.add(name)
""")
p.edit('src/19_completion.nim', 'identifier completion hides generated names',
r"""      if nativeConstShown(tc, name, info): pool.add(name)
""",
r"""      if nativeConstShown(tc, name, info) and not isCompilerGenName(name): pool.add(name)
""")
p.edit('src/21_repl_engine.nim', 'inspectModule hides generated names (1/2)',
r"""        if name.startsWith("_for_t") or (info.isEnumConst and""",
r"""        if isCompilerGenName(name) or (info.isEnumConst and""")
p.edit('src/21_repl_engine.nim', 'inspectModule hides generated names (2/2)',
r"""if name notin procs and not name.startsWith("_for_t"): procs.add(name)""",
r"""if name notin procs and not isCompilerGenName(name): procs.add(name)""")
p.edit('src/21_repl_engine.nim', ':whos hides generated names',
r"""    if info.isEnumConst: continue
    if name in ["_", "__", "___"]""",
r"""    if info.isEnumConst or isCompilerGenName(name): continue
    if name in ["_", "__", "___"]""")

# ---------------------------------------------------------------------------------------------------------------------------- tests
p.edit('tests/new/n573_template_declares_name.nash', 'comment: n is a parameter',
r"""the body declares it. There is no hygiene
# yet (T3): the declared name is visible after the call, as with `{.inject.}` in Nim.
""",
r"""the body declares it. `n` is a
# parameter, so it is replaced by the caller's name and (T3) never renamed: the declared name is visible after the call.
""")
p.new_file("tests/new/n574_template_hygiene_clash.nash", "test", r"""# Section 25, T3: a name that the body declares is renamed per expansion (D9). The caller's own `t0` is neither captured nor hidden,
# and three expansions in one scope do not clash with each other.
template addTemp(x: untyped) =
  var t0 = 100
  t0 = t0 + x
  echo t0
var t0 = 1
addTemp(t0)
echo t0
addTemp(5)
addTemp(t0 + 10)
echo t0
""")
p.new_file("tests/new/n574_template_hygiene_clash.expected", "expected output", r"""101
1
105
111
1
""")
p.new_file("tests/new/n575_template_hygiene_expr.nash", "test", r"""# Section 25, T3: an expression template with a local. The argument `s` is the caller's `s`, not the template's.
template sumPair(a: untyped, b: untyped): untyped =
  let s = a + b
  s * s
let s = 10
echo sumPair(1, 2)
echo sumPair(s, 1)
echo s
""")
p.new_file("tests/new/n575_template_hygiene_expr.expected", "expected output", r"""9
121
10
""")
p.new_file("tests/new/n576_template_inject.nash", "test", r"""# Section 25, T3: `{.inject.}` on one declared name keeps that name, the rest of the body stays hygienic.
template setup(v: int) =
  var hidden = v * 2
  var shown {.inject.} = v + 1
  echo hidden
setup(10)
echo shown
""")
p.new_file("tests/new/n576_template_inject.expected", "expected output", r"""20
11
""")
p.new_file("tests/new/n577_err_template_hidden_name.nash", "test", r"""# expect-error: Undeclared identifier 'hidden'
# A name the body declares without `{.inject.}` is not visible to the caller after the call (D9).
template setup(v: int) =
  var hidden = v * 2
  echo hidden
setup(3)
echo hidden
""")
p.new_file("tests/new/n578_template_dirty_gensym.nash", "test", r"""# Section 25, T3: `{.dirty.}` turns the renaming off for every name of the body, `{.gensym.}` turns it on again for one name.
template declareAll(n: untyped) {.dirty.} =
  var n = 1
  var extra = 5
  var secret {.gensym.} = 7
  echo secret + extra
declareAll(total)
echo total
echo extra
""")
p.new_file("tests/new/n578_template_dirty_gensym.expected", "expected output", r"""12
1
5
""")
p.new_file("tests/new/n579_template_arg_not_captured.nash", "test", r"""# Section 25, T3: the renaming is done on the body before the arguments are pasted, so an argument that mentions the same name
# as a body-local variable means the CALLER's variable.
template withLocal(delta: untyped) =
  var acc = 100
  acc = acc + delta
  echo acc
var acc = 1
withLocal(acc * 2)
echo acc
""")
p.new_file("tests/new/n579_template_arg_not_captured.expected", "expected output", r"""102
1
""")
p.new_file("tests/new/n579b_template_position_rule.nash", "test", r"""# Section 25, T3: the position rule of D9. A field name (`p.x`), an object-construction field (`Point(x: ...)`) and a named argument
# (`scaled(x = ...)`) are not renamed, even though the body declares a local `x`; the value `x` and the declaration are.
type Point = object
  x: int
  y: int
proc scaled(x: int, factor: int = 1): int =
  return x * factor
template mk(v: untyped): untyped =
  let x = v
  let p = Point(x: x, y: 2)
  scaled(x = p.x, factor = 3)
echo mk(5)
""")
p.new_file("tests/new/n579b_template_position_rule.expected", "expected output", r"""15
""")
p.new_file("tests/new/n580_template_decl_kinds.nash", "test", r"""# Section 25, T3: `var`, a `for` variable, `except e`, a lambda parameter and a local proc declared by a body are all renamed; the
# caller's `i`, `sum` and `k` live in the same proc scope and are untouched. The parameter `a` of the local proc is not renamed.
template tally(n: untyped): untyped =
  var sum = 0
  for i in 1 .. n:
    sum = sum + i
  try:
    sum = sum + 0
  except e:
    echo e
  let double = (k: int) => k * 2
  proc bump(a: int): int =
    return a + 1
  bump(double(sum))

proc compute(n: int): int =
  var i = 100
  var sum = 7
  var k = 3
  return tally(n) + i + sum + k
echo compute(4)
""")
p.new_file("tests/new/n580_template_decl_kinds.expected", "expected output", r"""131
""")
p.new_file("tests/new/n581_template_in_generic.nash", "test", r"""# Section 25, T3: hygiene inside a generic proc. The instance is parsed again from its tokens and the template is expanded there;
# the body's `tmp` and the proc's own `tmp` live in one scope.
template twiceLocal(x: untyped): untyped =
  let tmp = x
  tmp + tmp
proc doubled[T](a: T): T =
  let tmp = a
  return twiceLocal(tmp)
echo doubled(21)
echo doubled(4)
""")
p.new_file("tests/new/n581_template_in_generic.expected", "expected output", r"""42
8
""")
p.new_file("tests/repl/n581b_template_hidden_names.repl", "REPL transcript: generated names are hidden", r"""template stamp(v: int): untyped = (var tmpx = v; tmpx + 1)
echo stamp(3)
:whos
:complete _t
""")
p.new_file("tests/repl/n581b_template_hidden_names.expected", "REPL expected", r"""# a name `_tm<N>_tmpx` was made by the expansion; it is shown nowhere (:whos, completion)
4
NOT: _tm
""")

# --------------------------------------------------------------------------------------------------------------------------- bench
p.new_file('tools/gen_template_hygiene_bench.py', 'D12 bench generator (hygiene)', r'''#!/usr/bin/env python3
"""
Writes the two scripts of the T3 bench of roadmap 25 (D12): the cost of the hygiene renaming per call site.

    python3 tools/gen_template_hygiene_bench.py     # writes tests/bench/template_hygiene.nash and tests/bench/template_hygiene_hand.nash

template_hygiene.nash:       10000 call sites of `bumpBy(1)`, a template whose body declares a local (renamed per expansion).
template_hygiene_hand.nash:  the same program with the expansion written by hand (a different local name at every site).
Both print 20000 (hand-computed: 10000 * (1 + 1)). Compare the run times (tools/run_bench.py or `time ./nash <file>`); the difference is
the cost of expansion plus renaming. Compare also with tests/bench/template_calls.nash (no local, tools/gen_template_bench.py).
tests/bench/ is not run by run_tests.py.
"""
import os

N = 10000
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests", "bench")
os.makedirs(root, exist_ok=True)

with open(os.path.join(root, "template_hygiene.nash"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# T3 bench: %d call sites of a template that declares a local (expected output: %d)\n" % (N, 2 * N))
    f.write("var total = 0\n")
    f.write("template bumpBy(x: untyped) =\n")
    f.write("  var t = x\n")
    f.write("  t = t + x\n")
    f.write("  total = total + t\n")
    for _ in range(N):
        f.write("bumpBy(1)\n")
    f.write("echo total\n")

with open(os.path.join(root, "template_hygiene_hand.nash"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# T3 bench: the same program with the expansion written by hand (expected output: %d)\n" % (2 * N))
    f.write("var total = 0\n")
    for i in range(N):
        f.write("var h%d = 1\n" % i)
        f.write("h%d = h%d + 1\n" % (i, i))
        f.write("total = total + h%d\n" % i)
    f.write("echo total\n")

print("written: tests/bench/template_hygiene.nash, tests/bench/template_hygiene_hand.nash (%d call sites each)" % N)
''')

# ----------------------------------------------------------------------------------------------------------------------------- docs
p.edit("ARCHITECTURE.md", "revision number 144 -> 145",
r"""**Revision 144** (2026-12-19).""",
r"""**Revision 145** (2026-12-19).""")

p.edit("docs/HISTORY.md", "rev 145 entry",
r"""T2b is the base of T3.""",
r"""T2b is the base of T3.
* **Rev 145** (2026-12-19), `tmpl-3-hygiene` (roadmap 25, round T3; base `f0176d3` + T1 + T2a + T2b; NOT yet run by the maintainer): hygiene of template expansions (D9). Before the arguments are pasted, `expandTemplate` (10) renames the names the template body DECLARES to `_tm<N>_<name>` (`N` counts the expansions that renamed something): `var` / `let` / `const` names (one name, a list, a tuple pattern, the indented block form), `for` variables, `except e:` / `except T as e:`, the NAME of a local `proc` / `func` / `iterator`, and the parameters of lambdas (`x => ..`, `(a, b) => ..`) and of anonymous procs. Not renamed: parameters of the template (they are replaced), parameters of a local named proc (a call may name them), names declared by a type declaration. `{.inject.}` on a declaration (`var shown {.inject.} = 1`, also on a local proc header) keeps the name, `{.gensym.}` renames it even in a `{.dirty.}` template, `{.dirty.}` (T1 stored it, T2a made it `procTemplateDirty`) turns the renaming off for every other name. A renamed identifier is renamed everywhere in the body except after a `.` and in a named-argument / object-construction-field position inside `(`; a declaration position is always renamed. The declared names are found by a scan of the body TOKENS (`scanTemplateDecls`), not by the AST (decision recorded in D9 and 25.9). The generated names are hidden from the REPL: `isCompilerGenName` (19) replaces the `_for_t` test in the member lists of 19 and 21 and also hides `_tm<N>_x` from `:whos` and from identifier completion. No new field of `TypeChecker` / `TcSnapshot` (the counter is a module variable: a REPL rollback may leave a gap in the numbers, never a repeat). Behaviour change: the names a body declares no longer leak into the caller's scope (T2b leaked them); `{.inject.}` or `{.dirty.}` brings the old behaviour back. Tests n574-n581, n579b and the REPL transcript n581b (expected: 491 + 9 = 500 passed in `run_tests.py`; one more REPL test); bench `tools/gen_template_hygiene_bench.py`.""")

p.edit("docs/STATUS.md", "work board: T3 delivered",
r"""T2b `tmpl-2b-expand` done (rev 143, confirmed green at rev 144); state per round: 25.7""",
r"""T2b `tmpl-2b-expand` done (rev 143, confirmed green at rev 144); T3 `tmpl-3-hygiene` delivered (rev 145, not yet run); state per round: 25.7""")
p.edit("docs/STATUS.md", "work board: T3 hotspots",
r"""T3: 10, 11;""",
r"""T3: 10, 19, 21;""")

p.edit("docs/roadmaps/25-templates.md", "F7 row",
r"""REPORTED (names) + UNVERIFIED (reuse) | T3 |""",
r"""REPORTED (names); T3 (rev 145) did NOT reuse it: the declared names come from a token scan, see D9 and 25.9 | T3 |""")
p.edit("docs/roadmaps/25-templates.md", "D9 amendment",
r"""If this heuristic proves too fragile, the fall-back is to rename on the AST after the re-parse with the argument tokens marked (a flag on `Token`), which is bigger; T3 decides with test evidence.""",
r"""If this heuristic proves too fragile, the fall-back is to rename on the AST after the re-parse with the argument tokens marked (a flag on `Token`), which is bigger; T3 decides with test evidence.
  * **T3 decision (rev 145).** The set of declared names is NOT taken from the AST of the declaration-time parse but from a scan of the body TOKENS (`scanTemplateDecls`, 10): the `Stmt` / `Expr` field lists of 04 and the body of `gwExpr` were not part of the pack, and a token scan also sees declarations inside expressions (lambda parameters, statement-list expressions, `try` / `case` / `if` used as values) without a walker over every `Expr` kind. A DECLARATION position is always renamed, also where the position rule would skip it (the `k` of `(k: int) => ..`); every other occurrence follows the position rule. Two deviations from the list above: the parameters of a LOCAL NAMED proc are not renamed (a call may name them, `helper(a = 1)`), and neither are the names of a local type declaration (types and enum members are keyed by name in the checker); they leak as in T2b. The known false hits are in 25.9.""")
p.edit("docs/roadmaps/25-templates.md", "25.7 row T3",
r"""| T3 | `tmpl-3-hygiene` | not started | n574-n581 | |""",
r"""| T3 | `tmpl-3-hygiene` | delivered (rev 145, base `f0176d3` + T1 + T2a + T2b), NOT yet run; expected 500 tests | n574-n581, n579b; REPL n581b | 10 (hygiene), 19 + 21 (hidden names); bench `tools/gen_template_hygiene_bench.py`; hand-off: 25.9 |""")
p.edit("docs/roadmaps/25-templates.md", "25.9 known false hits",
r"""* **Known false hits of the renaming rule** (filled by T3): none yet.""",
r"""* **Known false hits of the renaming rule** (filled by T3, rev 145). (1) The renaming is by NAME, not by scope: a name the body declares anywhere is renamed everywhere in the body, also at a place where the same word means something outside (a global `x` read before the body declares its own `x`). Escape: `{.inject.}` on the declaration, or another name. (2) A name that is the parameter of a local named proc AND is declared elsewhere in the body (`proc h(a: int)` and `let a`) is left unrenamed altogether: no hygiene for that name. (3) A type declared by a body, and its enum members, keep their names (they leak). (4) A name inside an interpolated string (`fmt"{t0}"`, `&".."`) is not renamed and not replaced: a renamed local mentioned there is an `Undeclared identifier`; use `$`, `&` or `echo a, b`, or `{.inject.}`. (5) A proc TYPE after a colon (`var f: proc(x: int)`) is skipped, but a lambda `x => ..` or `(x) => ..` is always taken as a declaration of its parameters. (6) An error message may show the generated name (`_tm3_t0`). (7) `GenWalk` (11) still does not know the names a template call declares (T2b note 4).""")
p.edit("docs/roadmaps/25-templates.md", "25.9 T3 note",
r"""The bench numbers (D12) are to be written here after the run of `tools/gen_template_bench.py`.""",
r"""The bench numbers (D12) are to be written here after the run of `tools/gen_template_bench.py`.
* **T3 (rev 145, NOT yet run).** (1) Where: all the code is in 10, one block before `substituteTemplateBody` (`TmplDecls`, `tmplPragmaAt`, `tmplAddDecl`, `tmplParamPositions`, `tmplOpenBefore`, `tmplDeclStarts`, `tmplScanVarNames`, `scanTemplateDecls`, `templateRenames`, `renameTemplateBody`, `hygienicTemplateBody`), and ONE changed call in `expandTemplate` (`hygienicTemplateBody(t)` instead of `templateBodyTokens(t)`). The scan runs at every expansion (one pass over the body tokens, no cache); the counter is the module variable `tmplHygieneSeq`. (2) The order that matters: rename the BODY first, then paste the arguments (`substituteTemplateBody`), so a token of an argument is never renamed and a parameter name never collides with a renamed one (parameters are excluded from the renamed set). (3) Pragmas: T1 stored them on the `Stmt`, but T3 reads them from the body TOKENS (`{.` ... `.}` right after a declared name, or in a local proc header before `=`); `procTemplateDirty` is the only field of the template itself that T3 reads. (4) Hiding: `isCompilerGenName` (19) is the one test of "is this name made by the compiler"; 19 (`addMemberName`, the identifier pool), 21 (`inspectModule`, `printWhosTable`) use it. NOT checked, because the files were not in the pack: other lists of user names (`:procs`, `:vars` or similar in 21 / 24, `?name` for a local proc): `grep -n "globalScope.syms\|globalScope.overloads" src/*.nim` finds them; T6 hides what is left. (5) Risks the maintainer should look at first if a test fails: n575 and n579b (a `let` declared by an expression-position `ekBlock{blkNoScope}` at the top level, as n573 does at statement level), n580 (a local proc and a lambda declared inside an expansion that sits in a `return` expression; `except e:` in an expansion), n581 (a template expanded in the re-parsed body of a generic instance; the check `checkGenericBodyNames` sees only `twiceLocal(tmp)`). A failure that prints `_tm<N>_x` in an `Undeclared identifier` message means that a USE of a declared name was not renamed (position rule) or a declaration was not found (scan): the generated name tells which. (6) For T4 (block arguments): a block argument is pasted as tokens like any argument, after the renaming, so the block cannot capture the body's locals; the scan must keep working on a body whose last parameter is used as a statement (`body` on a line of its own).""")

p.run()
