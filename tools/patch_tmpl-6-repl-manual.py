#!/usr/bin/env python3
"""
Roadmap 25, round T6: `tmpl-6-repl-manual`. Run from the repository root:
    python3 tools/patch_tmpl-6-repl-manual.py --dry-run     then without the flag.

REPL and manual support for templates: highlighter (17), Tab completion (19), `?name` / `?alias` / `?alias.name` (21),
`:procs` (24), the `:full_help` manual (22), `tools/check_sync.py` (check 9), the docs of the round and the REPL tests
n595-n599 (tests/repl). No language, checker or VM change.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-6-repl-manual",
          title="templates in the REPL (highlight, Tab, ?name, :procs), manual, check_sync check 9, docs, tests n595-n599",
          requires=["tmpl-5-decl-modules"])

# base: branch dev-template, T1..T5 applied (ARCHITECTURE.md rev 149)

# ----------------------------------------------------------------------------------------------------------------------
# 17_repl_highlight.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/17_repl_highlight.nim", "17: isTemplateName helper before the highlighter",
'''proc highlightNashLine(line: string, tc: TypeChecker = nil): string =
  if line.len == 0: return ""
''',
'''# CONTRACT(10->17): `visibleTemplates` (10) says whether the current module may call `name` as a template; the highlighter
# colours such a name like a proc.
proc isTemplateName(tc: TypeChecker, name: string): bool =
  if tc.isNil or tc.curModule.isNil: return false
  visibleTemplates(tc, name).len > 0

proc highlightNashLine(line: string, tc: TypeChecker = nil): string =
  if line.len == 0: return ""
''')

p.edit("src/17_repl_highlight.nim", "17: untyped / typed are coloured like types",
'''      elif word in NashBuiltinTypes or (not tc.isNil and word in tc.types):
''',
'''      elif word in NashBuiltinTypes or word in ["untyped", "typed"] or (not tc.isNil and word in tc.types):
''')

p.edit("src/17_repl_highlight.nim", "17: a template name is coloured like a proc",
'''      elif word in NashBuiltinFuncs or (not tc.isNil and word in procRegistry):
''',
'''      elif word in NashBuiltinFuncs or (not tc.isNil and word in procRegistry) or isTemplateName(tc, word):
''')

p.edit("src/17_repl_highlight.nim", "17: pragma list {. ... .}",
'''    if c in {'=', '+', '-', '*', '/', '<', '>', '!', '&', '|', '@', '^', ':'}:
      result.add(CCyan & $c & CReset)
''',
'''    if c == '{' and i + 1 < line.len and line[i+1] == '.' and (i + 2 >= line.len or line[i+2] notin {'.', '0'..'9'}):
      # CONTRACT(06->17): `{.` starts a pragma list (a `{` followed by `.` and then neither `.` nor a digit), `.}` ends it;
      # an unfinished list is coloured to the end of the line.
      let start = i
      let close = line.find(".}", i + 2)
      i = if close < 0: line.len else: close + 2
      result.add(CMagenta & line[start ..< i] & CReset)
      continue
    if c in {'=', '+', '-', '*', '/', '<', '>', '!', '&', '|', '@', '^', ':'}:
      result.add(CCyan & $c & CReset)
''')

# ----------------------------------------------------------------------------------------------------------------------
# 19_completion.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/19_completion.nim", "19: template name helpers, pragma names",
'''# CONTRACT(19->21): `?alias` and `:modules` (21) count and group the same tables: exportScope(m), m.types, m.genericTypes, m.genericProcs.
proc moduleMemberNames(mods: seq[ModuleInfo]): seq[string] =
''',
'''# CONTRACT(19->07): the pragma names that `{.` offers; 07 (`supportedPragmas`) accepts exactly these (tools/check_sync.py, check 9).
const NashPragmaNames = ["inject", "gensym", "dirty", "inline", "noinline", "noSideEffect"]

# The templates a module EXPORTS (`ModuleInfo.templates`, D8 of section 25); a native module has none.
proc moduleTemplateNames(m: ModuleInfo): seq[string] =
  if m.isNil or m.isNative: return @[]
  for name, _ in m.templates:
    addMemberName(result, name)

# The template names the current module can call: its own, its exported ones and the registry, kept only when `visibleTemplates` (10)
# agrees (an import filter or a private template of another module hides a name). Sorted.
proc visibleTemplateNames(tc: TypeChecker): seq[string] =
  if tc.isNil or tc.curModule.isNil: return @[]
  var seen: seq[string]
  for name, _ in tc.templates: seen.add(name)
  for name, _ in tc.curModule.ownTemplates: seen.add(name)
  for name, _ in tc.curModule.templates: seen.add(name)
  for name in seen:
    if name notin result and not isCompilerGenName(name) and visibleTemplates(tc, name).len > 0: result.add(name)
  result.sort()

# CONTRACT(19->21): `?alias` and `:modules` (21) count and group the same tables: exportScope(m), m.types, m.genericTypes, m.genericProcs,
# m.templates.
proc moduleMemberNames(mods: seq[ModuleInfo]): seq[string] =
''')

p.edit("src/19_completion.nim", "19: an imported module's exported templates are member names",
'''    for name, _ in m.genericProcs: addMemberName(result, name)
  result.sort()
''',
'''    for name, _ in m.genericProcs: addMemberName(result, name)
    for name in moduleTemplateNames(m): addMemberName(result, name)
  result.sort()
''')

p.edit("src/19_completion.nim", "19: `template <Tab>` and `{.<Tab>`",
'''  # Inside quotes -> file path completion if it looks like a path
''',
'''  # 2a. `template <prefix>`: the template names, to redefine or overload one (a new name has nothing to complete)
  if trimmedHead.startsWith("template "):
    let rest = trimmedHead["template ".len .. ^1].strip(leading = true, trailing = false)
    var plain = true
    for ch in rest:
      if ch notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}: plain = false
    if plain:
      var m: seq[string]
      for name in visibleTemplateNames(tc):
        if name.startsWith(rest): m.add(name)
      return (cursor - rest.len, m)

  # 2b. `{.` opens a pragma list (06: a `{` followed by `.` and then neither `.` nor a digit): offer the pragma names
  let pragOpen = head.rfind("{.")
  if pragOpen >= 0 and head.find(".}", pragOpen + 2) < 0:
    let inList = head[pragOpen + 2 .. ^1]
    let seg = inList[inList.rfind(',') + 1 .. ^1].strip(leading = true, trailing = false)
    var plain = true
    for ch in seg:
      if ch notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}: plain = false
    if plain and (inList.len == 0 or inList[0] notin {'.', '0'..'9'}):
      var m: seq[string]
      for pn in NashPragmaNames:
        if pn.startsWith(seg): m.add(pn)
      m.sort()
      return (cursor - seg.len, m)

  # Inside quotes -> file path completion if it looks like a path
''')

p.edit("src/19_completion.nim", "19: template names in the identifier pool",
'''      if nativeTypeShown(tc, name, t): pool.add(name)
''',
'''      if nativeTypeShown(tc, name, t): pool.add(name)
    for name in visibleTemplateNames(tc): pool.add(name)
''')

# ----------------------------------------------------------------------------------------------------------------------
# 21_repl_engine.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/21_repl_engine.nim", "21: templateSigStr",
'''proc colorSig(tc: TypeChecker, sig: string): string =
''',
'''# `template name(a: untyped, n: int = 0): untyped {.dirty.}` of a template declaration (the parsed header; the body is not shown).
proc templateSigStr(name: string, s: Stmt): string =
  var ps: seq[string]
  for p in s.procParams:
    var x = p.name & ": " & (if p.isVar: "var " else: "") & typeNodeSrc(p.typ)
    if not p.defaultExpr.isNil:
      var ds = p.defaultSrc
      if ds.len == 0: ds = exprToSrc(p.defaultExpr)
      if ds.len == 0: ds = "..."
      x.add(" = " & ds)
    ps.add(x)
  result = "template " & procDeclName(name) & "(" & ps.join(", ") & ")"
  if not s.procRet.isNil and not (s.procRet.kind == tnNamed and s.procRet.tnName == "void"):
    result.add(": " & typeNodeSrc(s.procRet))
  if s.procPragmas.len > 0:
    result.add(" {." & s.procPragmas.join(", ") & ".}")

proc colorSig(tc: TypeChecker, sig: string): string =
''')

p.edit("src/21_repl_engine.nim", "21: printTemplates",
'''# `?alias`: file, import filters and the exported names of a module, grouped.
proc inspectModule(''',
'''# One `Signature:` (+ `Docstring:`) block per template of the overload set.
proc printTemplates(tc: TypeChecker, name: string, tmpls: seq[Stmt]) =
  for s in tmpls:
    if s.isNil or s.kind != skProc: continue
    echo CBold & CCyan & "Signature:" & CReset & "  " & colorSig(tc, templateSigStr(name, s))
    printDocstring(s.procDoc)

# `?alias`: file, import filters and the exported names of a module, grouped.
proc inspectModule(''')

p.edit("src/21_repl_engine.nim", "21: ?alias, the var line",
'''    var procs, vars, enumVals, types, genTypes, genProcs, reex: seq[string]
''',
'''    var procs, vars, enumVals, types, genTypes, genProcs, tmpls, reex: seq[string]
''')

p.edit("src/21_repl_engine.nim", "21: ?alias, collect the templates",
'''    for name, _ in m.genericProcs: genProcs.add(name)
''',
'''    for name, _ in m.genericProcs: genProcs.add(name)
    tmpls = moduleTemplateNames(m)
''')

p.edit("src/21_repl_engine.nim", "21: ?alias, print the templates",
'''    printMemberLine("generic procs", genProcs)
''',
'''    printMemberLine("generic procs", genProcs)
    printMemberLine("templates", tmpls)
''')

p.edit("src/21_repl_engine.nim", "21: ?alias.name for a template",
'''    printGenericTemplates(tc, member, gps)

# Section 20:''',
'''    printGenericTemplates(tc, member, gps)
  var tms: seq[Stmt]
  for m in mods:
    if not m.isNil and not m.isNative and member in m.templates: tms.add(m.templates[member])
  if tms.len > 0:
    result = true
    echo CBold & CCyan & "Template:" & CReset & "   " & CBold & CYellow & qn & CReset
    printTemplates(tc, member, tms)

# Section 20:''')

p.edit("src/21_repl_engine.nim", "21: ?name for a template",
'''    printGenericTemplates(tc, name, tc.genericProcs[name])

  if name in tc.globalScope.syms:''',
'''    printGenericTemplates(tc, name, tc.genericProcs[name])

  if not tc.curModule.isNil:
    let tmplsHere = visibleTemplates(tc, name)
    if tmplsHere.len > 0:
      foundAny = true
      echo CBold & CCyan & "Template:" & CReset & "   " & CBold & CYellow & name & CReset
      printTemplates(tc, name, tmplsHere)

  if name in tc.globalScope.syms:''')

# ----------------------------------------------------------------------------------------------------------------------
# 24_repl_loop.nim (`:procs`)
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/24_repl_loop.nim", "24: :procs lists the templates after the procs",
'''            echo "  ", procSigColored(tc, name, info.typ), (if pdoc.len > 0: CDim & "   # " & pdoc & CReset else: "")
      of ":pwd":
''',
'''            echo "  ", procSigColored(tc, name, info.typ), (if pdoc.len > 0: CDim & "   # " & pdoc & CReset else: "")
        for tn in visibleTemplateNames(tc):
          for ts in visibleTemplates(tc, tn):
            if ts.isNil or ts.kind != skProc: continue
            let tdoc = docFirstLine(ts.procDoc)
            echo "  ", colorSig(tc, templateSigStr(tn, ts)), (if tdoc.len > 0: CDim & "   # " & tdoc & CReset else: "")
      of ":pwd":
''')

# ----------------------------------------------------------------------------------------------------------------------
# 22_pager_manual.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/22_pager_manual.nim", "22: Templates part of section 6",
'''  instantiation f[int](x). Generic procs cannot be nested inside procs.

## 7. DATA TYPES
''',
'''  instantiation f[int](x). Generic procs cannot be nested inside procs.

### Templates
  A template is source text with parameters. A call is replaced by the
  body, with the arguments pasted in, and the result is checked like
  hand-written code: the VM never sees a template. Declare it at the top
  level (a template inside a proc is an error).
```
template sq(x: untyped): untyped = x * x      # sq(1+2) is (1+2) * (1+2)
template twice(body: untyped) =               # a statement template
  body
  body
template show(x: untyped) =
  let tmp = x                                 # hygienic: the caller never sees tmp
  echo tmp, " ", tmp
template mkVar(n: untyped, v: int) =
  var n {.inject.} = v                        # n is the caller's own name
template counter(n: untyped) {.dirty.} =      # dirty: no name is renamed
  var n = 0
twice: echo "hi"                              # block argument (`:` form)
show 1 + 2
```
  Parameters: `untyped` (any source), `typed` or an ordinary type (the
  argument is checked against it), defaults and named arguments. The
  result type is `untyped`, omitted, or a type the expansion must have. An
  argument is pasted at EVERY use of its parameter, so a side effect
  repeats: sq(next()) calls next() twice. An argument of several tokens is
  put in ( ) when it lands inside an expression.
  Calls: t(a, b)   t a, b   x.t(a) (x is the first argument)   t   and a
  trailing block `t a:` + indented statements, which the last `untyped`
  parameter receives (statement position only, no `do:`).
  Hygiene: a name the body declares (var let const, for variables, except
  e, local procs, lambda parameters) is renamed per expansion, so it can
  neither clash with nor capture a name of the caller. `{.inject.}` after
  a declared name keeps it, `{.gensym.}` renames it inside a dirty
  template, `{.dirty.}` on the template renames nothing, and a declaration
  marked with `*` is injected. Free names of the body (a proc or variable
  it only uses) resolve at the CALL site, not where the template is
  written. The pragmas inline, noinline and noSideEffect are accepted and
  ignored; any other pragma name is an error.
  Declarations: a template may declare procs, vars and types at the top
  level (`proc n*(): int = 5`); they belong to the caller's scope.
  Overloading: templates of one name may differ in parameter count and
  types (`untyped` matches anything). A proc whose parameters accept the
  arguments wins over a template of the same name (not with a block). The
  same signature again replaces the template, also in the REPL. Equal best
  matches are `ambiguous call to template`.
  Modules: `template f*` is exported like a proc; import, from ... import,
  except, import nil, export, include and `m.f(a)` work as for procs.
  Errors point at the call line; an error inside an expansion ends with
  (in template 'name'). Expansions nest up to 100 deep.
  REPL: ?name and ?alias.name show the signature (parameters, defaults,
  pragmas) and the doc string, :procs lists templates after the procs,
  ?alias has a `templates` line, Tab completes the names (also after
  `template ` and inside `{.`), and a failed input removes the template it
  declared.

## 7. DATA TYPES
''')

p.edit("src/22_pager_manual.nim", "22: Tab completion lists templates",
'''  keywords, builtins, types, your variables, procs and types
                    (times, json, html names once imported)
''',
'''  keywords, builtins, types, your variables, procs, templates and types
                    (times, json, html names once imported)
  template <Tab>    the template names (to redefine or overload one)
  {.<Tab>           pragma names: inject gensym dirty inline noinline
                    noSideEffect
''')

p.edit("src/22_pager_manual.nim", "22: ?name for a template",
'''                    a user proc: parameter names, defaults, doc string
''',
'''                    a user proc or template: parameter names, defaults,
                    pragmas, doc string
''')

p.edit("src/22_pager_manual.nim", "22: :procs lists templates",
'''  :procs            user procs: signature and first line of the doc string
''',
'''  :procs            user procs and templates: signature and first line
                    of the doc string
''')

p.edit("src/22_pager_manual.nim", "22: known limits of templates",
'''  expression and not as `foo x:` blocks; `foo -x` is a subtraction.
"""
''',
'''  expression and not as `foo x:` blocks; `foo -x` is a subtraction.
  Templates: substitution only. There is no macro, quote do, bind, mixin,
  static, `when` in a body, varargs[untyped], typedesc parameter, generic
  template (template f[T]) or template operator: each is an error. A
  template is declared at the top level only, and a trailing block is
  parsed in statement position only (not in `let x = t:`). Free names of a
  body resolve at the call site (Nim: where the template is written), so a
  template of a module that calls a private helper of that module fails
  where the helper is not visible. Renaming goes by NAME, not by scope: a
  name the body declares is renamed everywhere in it, and a name inside an
  fmt"..." or &"..." string is neither renamed nor replaced (use `$`, `&`
  or {.inject.}). A local type of a body and the parameters of its local
  named procs keep their names (they leak). An argument that is not
  `untyped` is checked on a separate parse, so an int literal is not
  converted for a float parameter. An error may show a generated name such
  as _tm3_t0. ?name never shows the body of a template.
"""
''')

# ----------------------------------------------------------------------------------------------------------------------
# tools/check_sync.py: check 9
# ----------------------------------------------------------------------------------------------------------------------
p.edit("tools/check_sync.py", "check_sync: docstring, check 9",
'''Exit code 0 = everything in sync.
''',
'''  9. REPL lists       : the hand-written REPL lists follow the lexer and the parser: every word of REPL_KEYWORDS_REQUIRED that the lexer
                        knows is in NashKeywords (src/16_runner_docs.nim); NashPragmaNames (src/19_completion.nim) equals the pragma
                        names that src/07_parser.nim accepts (a note, not an error, when `supportedPragmas` is not found there).
                        The other lexer words that NashKeywords lacks are printed as a note.
Exit code 0 = everything in sync.
''')

p.edit("tools/check_sync.py", "check_sync: check 9 function",
'''def main():
    problems = []
''',
'''# Words that must be in NashKeywords (16) so that the highlighter and Tab know them. "Every lexer word" would fail today (func,
# iterator, yield ... are lexed but not listed), so only this set is enforced; the rest of the gap is printed as a note.
REPL_KEYWORDS_REQUIRED = {"template"}


def repl_list_problems(lex_words, docs_text, comp_text, parser_text):
    """Check 9. Returns (problems, notes)."""
    problems, notes = [], []
    mk = re.search(r"NashKeywords = \\[(.*?)\\]", docs_text, re.S)
    if not mk:
        problems.append("NashKeywords not found in src/16_runner_docs.nim")
    else:
        listed = set(re.findall(r'"([^"]+)"', mk.group(1)))
        for w in sorted((REPL_KEYWORDS_REQUIRED & lex_words) - listed):
            problems.append("keyword '%s' is lexed but missing from NashKeywords (16)" % w)
        gap = sorted(lex_words - listed)
        if gap:
            notes.append("%d lexer words are not in NashKeywords (16, not enforced): %s" % (len(gap), ", ".join(gap)))
    mp = re.search(r"NashPragmaNames = \\[(.*?)\\]", comp_text, re.S)
    if not mp:
        problems.append("NashPragmaNames not found in src/19_completion.nim")
    else:
        ms = re.search(r"supportedPragmas\\s*(?::[^=\\n]*)?=\\s*\\[(.*?)\\]", parser_text, re.S)
        if not ms:
            notes.append("supportedPragmas not found in src/07_parser.nim: NashPragmaNames (19) was not compared")
        else:
            offered = set(re.findall(r'"([^"]+)"', mp.group(1)))
            accepted = set(re.findall(r'"([^"]+)"', ms.group(1)))
            for w in sorted(accepted - offered):
                problems.append("pragma '%s' is accepted by 07 but missing from NashPragmaNames (19)" % w)
            for w in sorted(offered - accepted):
                problems.append("NashPragmaNames (19) offers '%s' which 07 does not accept" % w)
    return problems, notes


def main():
    problems = []
''')

p.edit("tools/check_sync.py", "check_sync: run check 9",
'''    if problems:
        print("OUT OF SYNC:")
''',
'''    repl_problems, repl_notes = repl_list_problems(lex_words, docs, comp, read("src/07_parser.nim"))
    problems += repl_problems
    for note in repl_notes:
        print("note:", note)

    if problems:
        print("OUT OF SYNC:")
''')

# ----------------------------------------------------------------------------------------------------------------------
# docs
# ----------------------------------------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "docs: revision 150",
'''**Revision 149** (2026-12-20).''',
'''**Revision 150** (2026-12-20).''')

p.edit("ARCHITECTURE.md", "docs 6.2: the template row of the rewrite table",
'''| generic instantiation | statement wrapped in `skGroup [instances…, original]` |
''',
'''| generic instantiation | statement wrapped in `skGroup [instances…, original]` |
| template call `t(a)`, `t a`, `x.t(a)`, `t a:` + block (section 25) | replaced by its expansion: the tokens of the body with the call-site tokens pasted in are re-parsed; an `ekBlock{blkNoScope}` in an expression, an `skGroup` at statement level (`expandTemplate`, `tryExpandTemplateStmt`, 10); the VM never sees a template |
''')

p.edit("ARCHITECTURE.md", "docs 13: REPL notes of T6",
'''overloads, generic template, `:procs`.''',
'''overloads, generic template, `:procs`.
* Done (rev 150, section 25 round T6): templates in the REPL. The highlighter (17) colours a visible template name like a proc (`isTemplateName`, `visibleTemplates` of 10), `untyped` / `typed` like types, and `{. ... .}` as one pragma token (the lexer rule of 06). Tab (19): `visibleTemplateNames` (the registry, `curModule.ownTemplates` and `.templates`, kept when `visibleTemplates` agrees) joins the identifier pool, `template <Tab>` offers the same names, `{.<Tab>` offers `NashPragmaNames`, and `moduleMemberNames` includes `ModuleInfo.templates` (so `alias.<Tab>`, `from M import <Tab>`, the export count of `?alias` and `:modules` count them). `?name` prints `Template:` + one `Signature:` per overload (`templateSigStr`: parameters, defaults, result type, pragmas; `printTemplates`) + `Docstring:`; `?alias` has a `templates` line; `?alias.name` a `Template:` block from `m.templates`; `:procs` (24) lists the templates after the procs. A template is registered in `TcSnapshot` tables, so a failed input rolls it back (n599). The body is never printed. Tests n595-n599 in `tests/repl/` (`tools/run_repl_tests.py`). Not covered: UFCS completion of a template after a receiver (`x.<Tab>`), `?` of a template found only through `x.name`.''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.2: F14 done",
'''or in T6 at the latest | DOC | T2a, T6 |''',
'''or in T6 at the latest | DOC (done in T6: `template` was already in `NashKeywords`; `tools/check_sync.py` check 9 now fails when a keyword of `REPL_KEYWORDS_REQUIRED` is missing there) | T2a, T6 |''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.7: T6 row",
'''| T6 | `tmpl-6-repl-manual` | not started | n595-n599 | |''',
'''| T6 | `tmpl-6-repl-manual` | delivered (rev 150, base `f0176d3` + T1..T5); NOT yet run by the maintainer | n595, n595b, n596, n596b, n597, n598, n599 (REPL transcripts in `tests/repl/`, helper `tests/repl/lib/m596_tmpllib.nash`) | 17, 19, 21, 22, 24, `tools/check_sync.py`, docs; hand-off: 25.9 |''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.9: T6 notes",
'''an overloaded template checks its typed arguments once per candidate and once more in the expansion (compile time only).''',
'''an overloaded template checks its typed arguments once per candidate and once more in the expansion (compile time only).
* **T6 (rev 150; NOT yet run by the maintainer).** (1) Where: 17 (`isTemplateName`, the pragma token, `untyped` / `typed`), 19 (`NashPragmaNames`, `moduleTemplateNames`, `visibleTemplateNames`, steps 2a / 2b of `getCompletions`, the pool, `moduleMemberNames`), 21 (`templateSigStr`, `printTemplates`, `?name`, `?alias`, `?alias.name`), 24 (`:procs`), 22 (manual: a `### Templates` part in section 6, the Tab and `?` lines of section 12, the limits in section 13), `tools/check_sync.py` (check 9). (2) Assumptions that were NOT verified in the sources (10 and 08 were not in the pack): `ModuleInfo.templates` holds exactly the templates the module exports (D8) and a native module has none; `visibleTemplates(tc, name)` may be called while `tc.curModule` is set; `Stmt.procPragmas` is a `seq[string]` (D10); a doc string of a template is stored in `Stmt.procDoc` like for a proc (T2a note 2). If a test fails, look at these first. (3) The REPL transcripts use one-line declarations only (a block in a piped REPL is not exercised by `tools/run_repl_tests.py`), so the `Docstring:` line of a template and the `{.` colour are not tested (ANSI is stripped by the runner). (4) The output format of `:complete` (24) was not in the pack: n596 / n596b match with `~name` (a line that contains the name). (5) `?name` prints the overloads in the order `visibleTemplates` returns them (n595b assumes declaration order). (6) `check_sync.py` check 9 enforces only `template` in `NashKeywords` (the other lexer words that the list lacks are a printed note: send the output so that a later patch can close the gap, see the work board row for the exported lists) and compares `NashPragmaNames` with `supportedPragmas` of 07 when that constant is found.''')

p.edit("docs/HISTORY.md", "docs: history entry rev 150",
'''T5 is the base of T6.''',
'''T5 is the base of T6.
* **Rev 150** (2026-12-20), `tmpl-6-repl-manual` (roadmap 25, round T6; base `f0176d3` + T1..T5; NOT yet run by the maintainer): templates in the REPL and the manual. Highlighter (17): a visible template name is coloured like a proc, `untyped` / `typed` like types, a pragma list `{. .}` is one token. Tab (19): template names in the identifier pool, after `template `, in `alias.<Tab>` and `from M import <Tab>` (`moduleMemberNames` includes `ModuleInfo.templates`), pragma names after `{.` (`NashPragmaNames`). `?name`, `?alias`, `?alias.name` (21) and `:procs` (24) show the signature of a template (`templateSigStr`: parameters, defaults, result type, pragmas) and its doc string. Manual (22): a Templates part in section 6, the Tab and `?` lines of section 12, the limits in section 13. `tools/check_sync.py` check 9 (`template` in `NashKeywords`, `NashPragmaNames` against 07). Docs: 6.2 row, section 13 note, 25.2 F14, 25.7, 25.9, 8 (Templates entry), 15 (limits), 17 (rows for D1-D13), 12 (test index n550-n599). Tests n595-n599 (REPL transcripts, 7 files). No language, checker or VM change.''')

p.edit("docs/STATUS.md", "docs: work board, T6 delivered",
'''confirmed green at rev 149: 536 tests, 20 REPL tests); state per round: 25.7 |''',
'''confirmed green at rev 149: 536 tests, 20 REPL tests); T6 `tmpl-6-repl-manual` delivered (rev 150, REPL / manual / check_sync / docs, tests n595-n599 in `tests/repl/`, not yet run); state per round: 25.7 |''')

p.edit("docs/FEATURE_NOTES.md", "docs 8: Templates entry",
'''Tests n460-n465, n470.
''',
'''Tests n460-n465, n470.
* **Templates (rev 138-150, section 25).** `template name[*](params)[: result] [{.pragmas.}] = body` is source text with parameters; a call (`t(a)`, `t a, b`, `x.t(a)`, `t a:` + block) is replaced by its expansion inside the type checker (10): the body tokens, hygiene applied, with the call-site argument tokens pasted in, are re-parsed (an `ekBlock{blkNoScope}` in an expression, an `skGroup` at statement level), so the VM never sees a template. Parameters: `untyped`, `typed`, an ordinary type (checked after the paste), defaults, named arguments; every use of a parameter pastes the argument again (a side effect repeats, as in Nim). Hygiene by renaming (`_tm<N>_x`): names a body declares are private to the expansion unless `{.inject.}`, `{.dirty.}` or a `*` marker; `{.gensym.}` forces the rename; free names resolve at the CALL site. A trailing block goes to the last `untyped` parameter (statement position only). A template may declare procs / vars / types at the top level. Overloading by arity and types, a matching proc wins over a template (no block), the same signature replaces; visibility follows `*`, `import`, `from`, `except`, `import nil`, `export`, `include`, `m.t(a)` (`ModuleInfo.ownTemplates` / `templates`). Not supported (an error): macros, `quote do`, `bind`, `mixin`, `static`, `when` in a body, `varargs[untyped]`, `typedesc`, generic templates, template operators, `do:` blocks. REPL: highlight, Tab (`template <Tab>`, `{.<Tab>`, `alias.<Tab>`), `?name`, `?alias`, `?alias.name`, `:procs`, rollback of a failed input; the manual has a Templates part in section 6. Tests n550-n599 (REPL transcripts n594c-n594e, n595-n599).
''')

p.edit("docs/DECISIONS.md", "docs 17: decisions of section 25",
'''no highlighting or completion for `when` |''',
'''no highlighting or completion for `when` |
| (rev 138, section 25 D1-D2) `template` is lexed as `tokProc` with the lexeme `template` and a declaration is an `skProc` with `procIsTemplate`, `procTemplateDirty`, `procTemplateId`; no new enum member (R9); expansion is a type-checker feature and the VM runs nothing for a template | R9 and "new features lower to existing AST nodes" (earlier rows); the expanded code is ordinary code that the rest of the checker, the VM, `:whos` and the REPL already handle | one guard in 15 (a declaration runs nothing); a script that used `template` as an identifier breaks (F13: only two `.expected` files of the tests did) |
| (rev 138, D3) Substitution works on the TOKENS of the call site that the parser records (`Expr.callSrc` / `callLo` / `callHi` / `callArg`, `srcTokens`), not on an AST clone of the body | Nash has no generic `Expr` / `Stmt` deep clone (writing one touches every field of 04) and generics re-parse for the same reason; `exprToSrc` of an argument is not complete enough | three ints per call node and the token lists stay in memory (measured with `tests/bench/parse_calls.nash`) |
| (rev 138, D4-D5) Parameters are `untyped`, `typed` or an ordinary type, with defaults and named arguments; EVERY use of a parameter pastes the argument again, nothing is evaluated once; a multi-token argument is parenthesised inside an expression | Nim's behaviour is the goal (the earlier idea "typed evaluates once" is not Nim) | a side effect in an argument repeats; `typed` is only checked after the paste |
| (rev 138, D6-D7) A template name is decided at the call site before the arguments are checked, after a local variable of that name has lost; the expansion becomes an `ekBlock{blkNoScope}` (an expression) or, at statement level, an `skGroup` (rev 146) | the result may be a statement list or one expression; an `ekBlock` blocked `return` / `break` / `continue` in an expansion, so statement templates expand into `skGroup` | `Expr.lowered` is set (invariant 4: rewrite after the choice) |
| (rev 138 / rev 148, D8) Templates are kept per module (`ModuleInfo.ownTemplates` for everything declared or included, `templates` for the exported ones) and in `tc.templates` as a fast guard; `visibleTemplates` / `collectModuleTemplates` (10) apply `*`, `import`, `from`, `except`, `import nil`, `export`, `include` and `m.t(a)` | the roadmap first planned one global registry like generics; T5 chose real visibility because modules were already per-module for procs | `TcSnapshot` mirrors both tables; free names of a body still resolve at the call site (D9), so a template that needs a private helper of its module must call an exported one |
| (rev 138 / rev 145, D9) Hygiene is the default and is done by renaming the names a body declares (`_tm<N>_x`, hidden like `_for_tN`) on the body TOKENS before the arguments are pasted; `{.inject.}` keeps a name, `{.gensym.}` renames one, `{.dirty.}` renames none; a `*`-marked declaration counts as injected (rev 148); free names bind at the call site | the checker has no definition-site binding for the pasted code and an argument must never be captured; Nim's `mixin`-like default for free names is the cheapest rule | the renaming is by NAME, not by scope; names in `fmt` / `&` strings are not renamed (25.9 lists the false hits) |
| (rev 138, D10) The pragma syntax `{. .}` (T1) is general and its meaning small: names `inject`, `gensym`, `dirty`, `inline`, `noinline`, `noSideEffect` (the last three parsed and ignored); `name: value` pragmas are not parsed; `{.` / `.}` are `tokLBrace` / `tokRBrace` with those lexemes, `.}` only while a `{.` is open | a table or set literal must never change meaning (`{.5: 1}`, `{..}`) | a leading dot or `..` right after a `{` is not a pragma list |
| (rev 138, D11-D13) Errors point at the call line and an error inside an expansion ends with `(in template 'name')`; the expansion depth is 100; every round measures the cost it risks; tests n550-n599 | a template is a compile-time cost per call site, never a run-time cost | the generated names `_tm<N>_x` can show in a message |
| (rev 150, section 25 round T6) The REPL treats a template like a proc: highlight, Tab, `?name`, `:procs`; the name lists come from `visibleTemplates` and `ModuleInfo.templates`, the signature is printed from the parsed header (`templateSigStr`), the body is never shown; `check_sync.py` enforces only `template` in `NashKeywords` and compares the pragma names with 07 | the full "every lexer word is in NashKeywords" check would fail today (func, iterator, yield ... are lexed but not listed) and listing them changes highlighting outside this task | the other lexer words that the REPL list lacks stay a printed note until a task closes the gap |''')

p.edit("docs/LIMITATIONS.md", "docs 15: template limits",
'''the body of a generic proc is kept or dropped by the module that defines the generic (`HomeContext`, 10; not tested).
''',
'''the body of a generic proc is kept or dropped by the module that defines the generic (`HomeContext`, 10; not tested).
* Templates (section 25): substitution only. Not supported, each an error: `macro`, `quote do:`, `bind`, `mixin`, `static`, `when` in a body, `varargs[untyped]`, `typedesc` parameters, generic templates (`template f[T]`), template operators, `do:` blocks. A template is declared at the top level only; a trailing block (`t a:`) is parsed in statement position only. Free names of a body resolve at the CALL site (Nim: where the template is written); a template of a module that needs a private helper of that module fails where the helper is invisible. Hygiene renames by NAME, not scope (a name the body declares is renamed everywhere in the body), does not touch a name inside an `fmt"..."` / `&"..."` string, and leaves a local type of a body and the parameters of its local named procs unrenamed (they leak); an error may show a generated name (`_tm3_t0`). A `typed` / ordinary-type argument is checked on a separate parse, so an int literal is not converted for a `float` parameter. An overloaded template checks its typed arguments once per candidate and once more in the expansion (compile time only). The REPL does not complete a template after a receiver (`x.<Tab>`), prints no template body, and `tools/check_sync.py` enforces only `template` in `NashKeywords` (other lexer words such as `func` and `iterator` are missing there; a note lists them).
''')

p.edit("docs/TESTING.md", "docs 12: test index n550-n599",
'''the identifier completion under the gate.
''',
'''the identifier completion under the gate.
* n550-n599 (section 25, templates; expected output written by hand, green at rev 149: 536 tests): n550-n559 pragma syntax (n554, n556, n558, n559 are error tests, n555 text that only looks like a pragma, n557 a generic proc); n560-n563 declaration (n561-n563 are error tests); n564-n573 expansion (expression, statement, named / default arguments, UFCS, nesting, a body that declares a name; n567, n568, n571, n572 are error tests); n574-n581 + n579b hygiene (clash, `{.inject.}`, `{.dirty.}` / `{.gensym.}`, an argument is not captured, the position rule, declaration kinds, a template in a generic proc; n577 is an error test); n582-n587 + n583b, n586b, n587b block arguments (n586, n586b, n587b are error tests); n588-n594 + variants declaration templates, overloading, proc coexistence and modules (helpers in `lib/m588_*` ..., the `*b` / `*c` ... variants with `_err` in the name are error tests); n594c-n594e REPL transcripts (redefinition and overload, a failed line rolls its template back, a template-made `*`). Round T6 (REPL transcripts in `tests/repl/`, helper `tests/repl/lib/m596_tmpllib.nash`): n595 `?name` shows a signature with a default and a pragma, n595b `?name` of two overloads, n596 `:complete` (identifier pool, after `template `, after `{.`), n596b an imported module (`?alias` has a `templates` line and not the private one, `?alias.name`, `alias.<Tab>`, a qualified call), n597 `:procs` lists a template after a proc, n598 the same signature replaces a template, n599 a failed expansion rolls the line back and the template stays.
''')

# ----------------------------------------------------------------------------------------------------------------------
# tests (REPL transcripts, tools/run_repl_tests.py)
# ----------------------------------------------------------------------------------------------------------------------
p.new_file("tests/repl/n595_tmpl_repl_inspect.repl", "n595: ?name of a template (default value, result type, pragma)",
'''echo "== inspect"
template wrap(x: untyped, n: int = 1): untyped {.dirty.} = x
?wrap
echo "== end"
''')
p.new_file("tests/repl/n595_tmpl_repl_inspect.expected", "n595 expected",
'''~== inspect
~Template: && wrap
~Signature: && template wrap(x: untyped, n: int = 1): untyped {.dirty.}
~== end
NOT: Docstring:
''')

p.new_file("tests/repl/n595b_tmpl_repl_overloads.repl", "n595b: ?name of two overloads",
'''echo "== overloads"
template tag(x: string): string = "[" & x & "]"
template tag(k: string, x: string): string = k & ":" & x
?tag
echo "== end"
''')
p.new_file("tests/repl/n595b_tmpl_repl_overloads.expected", "n595b expected",
'''~== overloads
~Template: && tag
~Signature: && template tag(x: string): string
~Signature: && template tag(k: string, x: string): string
~== end
''')

p.new_file("tests/repl/n596_tmpl_repl_complete.repl", "n596: :complete offers templates and pragma names",
'''echo "== complete"
template greet(x: untyped): untyped = x
template grumble(x: untyped): untyped = x
:complete gr
:complete template gre
:complete template tag(x: untyped) {.di
echo "== end"
''')
p.new_file("tests/repl/n596_tmpl_repl_complete.expected", "n596 expected",
'''~== complete
~greet
~greet
~dirty
~== end
NOT: _tm
''')

p.new_file("tests/repl/lib/m596_tmpllib.nash", "n596b helper module: one exported and one private template",
'''template dbl*(x: untyped): untyped = x * 2
template hid(x: untyped): untyped = x * 3
''')
p.new_file("tests/repl/n596b_tmpl_repl_module.repl", "n596b: templates of an imported module",
'''import lib/m596_tmpllib as tl
echo "== module"
?tl
?tl.dbl
:complete tl.d
echo "r=", tl.dbl(4)
echo "== end"
''')
p.new_file("tests/repl/n596b_tmpl_repl_module.expected", "n596b expected",
'''~== module
~templates && dbl
~Template: && tl.dbl
~Signature: && template dbl(x: untyped): untyped
~dbl
~r=8
~== end
NOT: hid
''')

p.new_file("tests/repl/n597_tmpl_repl_procs.repl", "n597: :procs lists templates after procs",
'''echo "== procs"
proc plusOne(x: int): int = x + 1
template tag(x: string): string = "[" & x & "]"
:procs
echo "== end"
''')
p.new_file("tests/repl/n597_tmpl_repl_procs.expected", "n597 expected",
'''~== procs
~proc plusOne(x: int): int
~template tag(x: string): string
~== end
''')

p.new_file("tests/repl/n598_tmpl_repl_redefine.repl", "n598: the same signature replaces the template",
'''echo "== redefine"
template tag(x: string): string = "[" & x & "]"
template tag(y: string): string = "<" & y & ">"
?tag
echo "== end"
''')
p.new_file("tests/repl/n598_tmpl_repl_redefine.expected", "n598 expected",
'''~== redefine
~Signature: && template tag(y: string): string
~== end
NOT: template tag(x: string)
''')

p.new_file("tests/repl/n599_tmpl_repl_failed_expansion.repl", "n599: a failed expansion rolls the line back, the template stays",
'''echo "== failed"
template bad(x: int): int = x + undefinedName
echo bad(1)
echo "after"
?bad
echo "== end"
''')
p.new_file("tests/repl/n599_tmpl_repl_failed_expansion.expected", "n599 expected",
'''~== failed
~after
~Signature: && template bad(x: int): int
~== end
''')
p.new_file("tests/repl/n599_tmpl_repl_failed_expansion.stderr", "n599 stderr",
'''Undeclared identifier 'undefinedName'
''')

p.run()
