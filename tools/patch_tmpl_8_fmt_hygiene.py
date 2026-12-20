#!/usr/bin/env python3
"""
Round T8 (`tmpl-8-fmt-hygiene`) of section 25:
  * hygiene renaming and parameter substitution inside `fmt"..."` / `&"..."` and shell (`$"..."`, `$$"..."`, `$$?"..."`, `!cmd`, `!?cmd`)
    interpolations `{...}`, preserving `{{`, `}}`, `${bash}` and float format specs `{x:.Nf}` / `.Ne` / `.Ng` (D15, F15, F16);
  * carry-over test n610 for an exported generic template (`template f*[T]`) across modules (25.9 T7 note 6);
  * tests n610-n619 (including error test n618b and REPL transcript n619) and documentation updates (rev 157).

Base branch / commit seen by author: dev-template @ 8bf1b1c (rev 156).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-8-fmt-hygiene",
          title="Section 25 Round T8: hygiene and parameter substitution in fmt/&/shell interpolations + exported generic template test",
          requires=[])

p.edit('src/10_typechecker_expr.nim', 'scan declarations inside interpolated string/shell tokens',
r"""# Every declaration in the body tokens. Forms: var / let / const (one name, a list, a tuple pattern, the block form), `for a, b in`,
# `except e:` and `except T as e:`, `proc name(...)` (the NAME is declared, its parameters are only `protect`ed), an anonymous `proc (a)`
# and the lambda parameters of `x => ...` and `(a, b) => ...`. Type declarations are not scanned: they keep their names (25.9).
proc scanTemplateDecls(body: seq[Token]): TmplDecls =""",
r"""const tmplInterpKinds = {tokFmtStr, tokShellCode, tokShellOut, tokShellBoth, tokBangOut, tokBangBoth}

proc scanTemplateDecls(body: seq[Token]): TmplDecls

# Collects declarations inside `{expr}` parts of an interpolated string / shell token (`fmt"{xs.map(k => k + 1)}"`, `fmt"{(let z = 1; z)}"`).
# Index offsets in `declAt` stay scoped to that sub-stream; `scanTemplateDecls` only merges `names`, `inject`, `gensym` and `protect`.
proc tmplMergeInterpDecls(raw: string, keepBashDollar: bool, d: var TmplDecls) =
  if '{' notin raw: return
  var i = 0
  while i < raw.len:
    if raw[i] == '{':
      if i + 1 < raw.len and raw[i + 1] == '{':
        i += 2; continue
      if keepBashDollar and i > 0 and raw[i - 1] == '$':
        while i < raw.len and raw[i] != '}': inc i
        if i < raw.len: inc i
        continue
      inc i
      let start = i
      var depth = 1
      while i < raw.len and depth > 0:
        if raw[i] == '{': inc depth
        elif raw[i] == '}': dec depth
        if depth > 0: inc i
      if depth == 0:
        let innerCode = raw[start ..< i].strip()
        inc i
        var exprSrc = innerCode
        if not keepBashDollar:
          try: exprSrc = splitFormatSpec(innerCode, 1, "")[0]
          except NashCompileError: discard
        if exprSrc.len > 0:
          try:
            let sub = scanTemplateDecls(tokenize(exprSrc, "", 1))
            for nm in sub.names:
              if nm notin d.names: d.names.add(nm)
            for nm in sub.inject:
              if nm notin d.inject: d.inject.add(nm)
            for nm in sub.gensym:
              if nm notin d.gensym: d.gensym.add(nm)
            for nm in sub.protect:
              if nm notin d.protect: d.protect.add(nm)
          except NashCompileError:
            discard
      continue
    elif raw[i] == '}' and i + 1 < raw.len and raw[i + 1] == '}':
      i += 2
    else:
      inc i

# Every declaration in the body tokens. Forms: var / let / const (one name, a list, a tuple pattern, the block form), `for a, b in`,
# `except e:` and `except T as e:`, `proc name(...)` (the NAME is declared, its parameters are only `protect`ed), an anonymous `proc (a)`
# and the lambda parameters of `x => ...` and `(a, b) => ...`. Type declarations are not scanned: they keep their names (25.9).
proc scanTemplateDecls(body: seq[Token]): TmplDecls =""")

p.edit('src/10_typechecker_expr.nim', 'call tmplMergeInterpDecls in scanTemplateDecls',
r"""    of tokArrow:
      if body[i].lexeme == "=>" and i > 0:
        if body[i - 1].kind == tokIdent:
          result.tmplAddDecl(body[i - 1].lexeme, i - 1, @[])
        elif body[i - 1].kind == tokRParen:
          let o = tmplOpenBefore(body, i - 1)
          if o >= 0:
            var closeIdx = n
            let poss = tmplParamPositions(body, o, closeIdx)
            for pos in poss: result.tmplAddDecl(body[pos].lexeme, pos, @[])
    else: discard""",
r"""    of tokArrow:
      if body[i].lexeme == "=>" and i > 0:
        if body[i - 1].kind == tokIdent:
          result.tmplAddDecl(body[i - 1].lexeme, i - 1, @[])
        elif body[i - 1].kind == tokRParen:
          let o = tmplOpenBefore(body, i - 1)
          if o >= 0:
            var closeIdx = n
            let poss = tmplParamPositions(body, o, closeIdx)
            for pos in poss: result.tmplAddDecl(body[pos].lexeme, pos, @[])
    of tokFmtStr:
      tmplMergeInterpDecls(body[i].lexeme, false, result)
    of tokShellCode, tokShellOut, tokShellBoth, tokBangOut, tokBangBoth:
      tmplMergeInterpDecls(body[i].lexeme, true, result)
    else: discard""")

p.edit('src/10_typechecker_expr.nim', 'define tmplTokensToSrc and tmplRenameInterpStr',
r"""# The body with the names of `ren` renamed to `prefix & name`. A declaration position is always renamed. Any other occurrence follows
# the position rule of D9 (the same one `substituteTemplateBody` uses): not after a `.` (a field or method), not when a `:` or `=`
# follows it directly inside `(` (a named argument or an object-construction field, `Point(x: x)` renames only the second `x`).
proc renameTemplateBody(body: seq[Token], d: TmplDecls, ren: seq[string], prefix: string): seq[Token] =""",
r"""# Section 25, round T8 (D15): renders a slice of tokens back to Nash source so `renameTemplateBody` and `substituteTemplateBody` can
# rewrite `{expr}` inside `tokFmtStr` and shell tokens (`parseInterpolatedParts` in 07 re-tokenizes the updated `Token.lexeme`).
proc tmplEscStrLit(s: string): string =
  result = newStringOfCap(s.len + 2)
  result.add('"')
  for c in s:
    case c
    of '\\': result.add("\\\\")
    of '"': result.add("\\\"")
    of '\n': result.add("\\n")
    of '\r': result.add("\\r")
    of '\t': result.add("\\t")
    of '\x1b': result.add("\\e")
    else:
      if ord(c) < 32: result.add("\\x" & toHex(ord(c), 2).toLowerAscii())
      else: result.add(c)
  result.add('"')

proc tmplNeedsBackticks(lex: string): bool =
  if lex.len == 0: return false
  if lex[0] notin {'a'..'z', 'A'..'Z', '_'}: return true
  for c in lex:
    if c notin {'a'..'z', 'A'..'Z', '0'..'9', '_'}: return true
  lex in nashKeywordList

proc tmplIsWordChars(s: string): bool =
  s.len > 0 and s[0] in {'a'..'z', 'A'..'Z', '0'..'9', '_'}

proc tmplIsOpChars(s: string): bool =
  s.len > 0 and s[0] in {'+', '-', '*', '/', '=', '<', '>', '%', '|', '~', '?', '&', '^', '@', '$', '!', '.'}

proc tmplTokText(t: Token): string =
  case t.kind
  of tokStr: tmplEscStrLit(t.lexeme)
  of tokFmtStr: "fmt" & tmplEscStrLit(t.lexeme)
  of tokShellCode: "$" & tmplEscStrLit(t.lexeme)
  of tokShellOut: "$$" & tmplEscStrLit(t.lexeme)
  of tokShellBoth: "$$?" & tmplEscStrLit(t.lexeme)
  of tokBangOut: "!" & t.lexeme
  of tokBangBoth: "!?" & t.lexeme
  of tokLParen: "("
  of tokIdent: (if tmplNeedsBackticks(t.lexeme): "`" & t.lexeme & "`" else: t.lexeme)
  else: t.lexeme

proc tmplTokensToSrc(toks: seq[Token]): string =
  var ind = 0
  var prevKind = tokEof
  var prevTxt = ""
  var atNl = false
  for i in 0 ..< toks.len:
    let t = toks[i]
    case t.kind
    of tokEof: continue
    of tokIndent:
      inc ind
      continue
    of tokDedent:
      if ind > 0: dec ind
      atNl = true
      continue
    of tokNewline:
      if i + 1 < toks.len and toks[i + 1].kind != tokEof:
        atNl = true
      continue
    else: discard
    let txt = tmplTokText(t)
    if result.len > 0:
      if atNl:
        if ind > 0:
          result.add('\n')
          for _ in 0 ..< ind * 2: result.add(' ')
        else:
          result.add("; ")
        atNl = false
      elif t.spBefore:
        result.add(' ')
      elif prevKind == tokStr or (tmplIsWordChars(prevTxt) and tmplIsWordChars(txt)) or
           (tmplIsWordChars(prevTxt) and txt.len > 0 and txt[0] in {'"', '\''}) or
           (tmplIsOpChars(prevTxt) and tmplIsOpChars(txt)) or
           (prevTxt == "{" and txt.startsWith(".")) or
           (prevTxt.endsWith(".") and txt == "}"):
        result.add(' ')
    result.add(txt)
    prevKind = t.kind
    prevTxt = txt

proc renameTemplateBody(body: seq[Token], d: TmplDecls, ren: seq[string], prefix: string): seq[Token]

proc tmplFormatSuffix(mode, prec: int): string =
  if mode < 0: return ""
  let ch = (if mode == 0: 'g' elif mode == 1: 'f' else: 'e')
  ":." & $prec & ch

# Rewrites every `{expr}` inside an interpolated string `raw` by tokenizing `expr`, renaming `ren` with `renameTemplateBody`, and
# rendering back to source while preserving `{{`, `}}`, `${bash}` (when `keepBashDollar`) and `:spec` (`.Nf` / `.Ne` / `.Ng`).
proc tmplRenameInterpStr(raw: string, keepBashDollar: bool, ren: seq[string], prefix: string, line: int): string =
  var i = 0
  while i < raw.len:
    if raw[i] == '{':
      if i + 1 < raw.len and raw[i + 1] == '{':
        result.add("{{"); i += 2; continue
      if keepBashDollar and i > 0 and raw[i - 1] == '$':
        while i < raw.len and raw[i] != '}':
          result.add(raw[i]); inc i
        if i < raw.len: result.add('}'); inc i
        continue
      inc i
      let start = i
      var depth = 1
      while i < raw.len and depth > 0:
        if raw[i] == '{': inc depth
        elif raw[i] == '}': dec depth
        if depth > 0: inc i
      if depth != 0:
        result.add('{')
        result.add(raw[start ..< i])
        break
      let innerCode = raw[start ..< i].strip()
      inc i
      var exprSrc = innerCode
      var fmtMode = -1
      var fmtPrec = 0
      if not keepBashDollar:
        try: (exprSrc, fmtMode, fmtPrec) = splitFormatSpec(innerCode, line, "")
        except NashCompileError: exprSrc = innerCode
      var newInner = innerCode
      if exprSrc.len > 0:
        try:
          var subToks = tokenize(exprSrc, "", line)
          while subToks.len > 0 and subToks[^1].kind in {tokEof, tokNewline}:
            subToks.setLen(subToks.len - 1)
          let subD = scanTemplateDecls(subToks)
          let renToks = renameTemplateBody(subToks, subD, ren, prefix)
          newInner = tmplTokensToSrc(renToks) & tmplFormatSuffix(fmtMode, fmtPrec)
        except NashCompileError:
          discard
      result.add('{')
      result.add(newInner)
      result.add('}')
    elif raw[i] == '}' and i + 1 < raw.len and raw[i + 1] == '}':
      result.add("}}"); i += 2
    else:
      result.add(raw[i]); inc i

# The body with the names of `ren` renamed to `prefix & name`. A declaration position is always renamed. Any other occurrence follows
# the position rule of D9 (the same one `substituteTemplateBody` uses): not after a `.` (a field or method), not when a `:` or `=`
# follows it directly inside `(` (a named argument or an object-construction field, `Point(x: x)` renames only the second `x`).
proc renameTemplateBody(body: seq[Token], d: TmplDecls, ren: seq[string], prefix: string): seq[Token] =""")

p.edit('src/10_typechecker_expr.nim', 'call tmplRenameInterpStr in renameTemplateBody',
r"""        var r = retoken(t, t.line)
        r.lexeme = prefix & t.lexeme
        result.add(r)
        continue
    result.add(t)

# The tokens of the body of template `t` with hygiene applied (the input of `substituteTemplateBody`). Costs one scan of the body.
proc hygienicTemplateBody(t: Stmt): seq[Token] =""",
r"""        var r = retoken(t, t.line)
        r.lexeme = prefix & t.lexeme
        result.add(r)
        continue
    elif t.kind in tmplInterpKinds and '{' in t.lexeme:
      var r = retoken(t, t.line)
      r.lexeme = tmplRenameInterpStr(t.lexeme, t.kind != tokFmtStr, ren, prefix, t.line)
      result.add(r)
      continue
    result.add(t)

# The tokens of the body of template `t` with hygiene applied (the input of `substituteTemplateBody`). Costs one scan of the body.
proc hygienicTemplateBody(t: Stmt): seq[Token] =""")

p.edit('src/10_typechecker_expr.nim', 'add tmplSubstInterpStr helper before substituteTemplateBody',
r"""# The body with every parameter replaced by its argument tokens (D5, D9 position rule): a name is NOT replaced after a `.` (a field or
# method) or when a `:` / `=` follows it directly inside `(` (a named argument or an object-construction field). A block argument (T4)
# must appear as a standalone statement; in an inline slot (`if c: body`) it is wrapped in NEWLINE INDENT ... DEDENT when multi-statement.
proc substituteTemplateBody(body: seq[Token], pasted: Table[string, seq[Token]],
                            blkParams: seq[string], tmplName, file: string, line: int): seq[Token] =""",
r"""proc substituteTemplateBody(body: seq[Token], pasted: Table[string, seq[Token]],
                            blkParams: seq[string], tmplName, file: string, line: int): seq[Token]

# Section 25, round T8 (D15): substitutes `pasted` parameters inside `{expr}` parts of an interpolated string / shell token. A block
# parameter inside `{...}` raises the same TypeError as any other expression position (`cannot be used as an expression`).
proc tmplSubstInterpStr(raw: string, keepBashDollar: bool, pasted: Table[string, seq[Token]],
                        blkParams: seq[string], tmplName, file: string, line: int): string =
  var i = 0
  while i < raw.len:
    if raw[i] == '{':
      if i + 1 < raw.len and raw[i + 1] == '{':
        result.add("{{"); i += 2; continue
      if keepBashDollar and i > 0 and raw[i - 1] == '$':
        while i < raw.len and raw[i] != '}':
          result.add(raw[i]); inc i
        if i < raw.len: result.add('}'); inc i
        continue
      inc i
      let start = i
      var depth = 1
      while i < raw.len and depth > 0:
        if raw[i] == '{': inc depth
        elif raw[i] == '}': dec depth
        if depth > 0: inc i
      if depth != 0:
        cfail("ParseError", "Unclosed '{' in string interpolation", line, file)
      let innerCode = raw[start ..< i].strip()
      inc i
      let innerLine = line + raw[0 ..< start].count('\n')
      let (exprSrc, fmtMode, fmtPrec) = if keepBashDollar: (innerCode, -1, 0)
                                        else: splitFormatSpec(innerCode, innerLine, file)
      var subToks = tokenize(exprSrc, file, line)
      while subToks.len > 0 and subToks[^1].kind in {tokEof, tokNewline}:
        subToks.setLen(subToks.len - 1)
      for st in subToks:
        if st.kind == tokIdent and st.lexeme in blkParams:
          cfail("TypeError", "template '" & tmplName & "': block argument for '" & st.lexeme &
                "' cannot be used as an expression", line, file)
      let substToks = substituteTemplateBody(subToks, pasted, blkParams, tmplName, file, line)
      result.add('{')
      result.add(tmplTokensToSrc(substToks))
      result.add(tmplFormatSuffix(fmtMode, fmtPrec))
      result.add('}')
    elif raw[i] == '}' and i + 1 < raw.len and raw[i + 1] == '}':
      result.add("}}"); i += 2
    else:
      result.add(raw[i]); inc i

# The body with every parameter replaced by its argument tokens (D5, D9 position rule): a name is NOT replaced after a `.` (a field or
# method) or when a `:` / `=` follows it directly inside `(` (a named argument or an object-construction field). A block argument (T4)
# must appear as a standalone statement; in an inline slot (`if c: body`) it is wrapped in NEWLINE INDENT ... DEDENT when multi-statement.
proc substituteTemplateBody(body: seq[Token], pasted: Table[string, seq[Token]],
                            blkParams: seq[string], tmplName, file: string, line: int): seq[Token] =""")

p.edit('src/10_typechecker_expr.nim', 'substitute template parameters inside interpolated string/shell tokens',
r"""        for k in 0 ..< rep.len:
          var r = retoken(rep[k], line)
          if k == 0: r.spBefore = t.spBefore       # `echo x` stays a command call, `f (x)` stays a call, as written by hand
          result.add(r)
        continue
    result.add(retoken(t, line))""",
r"""        for k in 0 ..< rep.len:
          var r = retoken(rep[k], line)
          if k == 0: r.spBefore = t.spBefore       # `echo x` stays a command call, `f (x)` stays a call, as written by hand
          result.add(r)
        continue
    if t.kind in tmplInterpKinds and pasted.len > 0 and '{' in t.lexeme:
      var r = retoken(t, line)
      r.lexeme = tmplSubstInterpStr(t.lexeme, t.kind != tokFmtStr, pasted, blkParams, tmplName, file, line)
      result.add(r)
      continue
    result.add(retoken(t, line))""")

p.edit('src/22_pager_manual.nim', 'update Templates Hygiene paragraph in ManualSource',
r"""  Hygiene: a name the body declares (var let const, for variables, except
  e, local procs, lambda parameters) is renamed per expansion, so it can
  neither clash with nor capture a name of the caller. `{.inject.}` after
  a declared name keeps it, `{.gensym.}` renames it inside a dirty
  template, `{.dirty.}` on the template renames nothing, and a declaration
  marked with `*` is injected. Free names of the body (a proc or variable
  it only uses) resolve at the CALL site, not where the template is
  written. The pragmas inline, noinline and noSideEffect are accepted and
  ignored; any other pragma name is an error.""",
r"""  Hygiene: a name the body declares (var let const, for variables, except
  e, local procs, lambda parameters) is renamed per expansion, also inside
  fmt"..." / &"..." / shell `{...}` interpolations, so it can neither clash
  with nor capture a name of the caller (parameters are substituted there
  too). `{.inject.}` after a declared name keeps it, `{.gensym.}` renames
  it inside a dirty template, `{.dirty.}` on the template renames nothing,
  and a declaration marked with `*` is injected. Free names of the body (a
  proc or variable it only uses) resolve at the CALL site, not where the
  template is written. The pragmas inline, noinline and noSideEffect are
  accepted and ignored; any other pragma name is an error.""")

p.edit('src/22_pager_manual.nim', 'remove fmt/& hygiene limitation from ManualSource section 13',
r"""  where the helper is not visible. Renaming goes by NAME, not by scope: a
  name the body declares is renamed everywhere in it, and a name inside an
  fmt"..." or &"..." string is neither renamed nor replaced (use `$`, `&`
  or {.inject.}). A local type of a body and the parameters of its local
  named procs keep their names (they leak). An argument that is not
  `untyped` is checked on a separate parse, so an int literal is not
  converted for a float parameter. An error may show a generated name such
  as _tm3_t0. ?name never shows the body of a template.""",
r"""  where the helper is not visible. Renaming goes by NAME, not by scope: a
  name the body declares is renamed everywhere in it. A local type of a
  body and the parameters of its local named procs keep their names (they
  leak). An argument that is not `untyped` is checked on a separate parse,
  so an int literal is not converted for a float parameter. An error may
  show a generated name such as _tm3_t0. ?name never shows the body of a
  template.""")

p.edit('ARCHITECTURE.md', 'bump revision to 157',
r"""**Revision 156** (2026-12-20). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.""",
r"""**Revision 157** (2026-12-20). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.""")

p.edit('docs/HISTORY.md', 'append rev 157 entry',
r"""* **Rev 156** (2026-12-20), `docs-dedup-architecture` (docs only): removed the stale duplicate copies of sections 0, 8 and 15 that had been pasted back into `ARCHITECTURE.md` (the authoritative, up-to-date versions with the section 25 template notes live in `docs/COLLABORATION.md`, `docs/FEATURE_NOTES.md` and `docs/LIMITATIONS.md`); fixed the broken section 0 row and added section 14 in the Document map of `ARCHITECTURE.md`; removed duplicate item 10 in section 10; refreshed `docs/STATUS.md` (T6/T7 verified state, section 23 row) and the stale "Planned order" paragraph at the end of `docs/LIMITATIONS.md`. No code change.""",
r"""* **Rev 156** (2026-12-20), `docs-dedup-architecture` (docs only): removed the stale duplicate copies of sections 0, 8 and 15 that had been pasted back into `ARCHITECTURE.md` (the authoritative, up-to-date versions with the section 25 template notes live in `docs/COLLABORATION.md`, `docs/FEATURE_NOTES.md` and `docs/LIMITATIONS.md`); fixed the broken section 0 row and added section 14 in the Document map of `ARCHITECTURE.md`; removed duplicate item 10 in section 10; refreshed `docs/STATUS.md` (T6/T7 verified state, section 23 row) and the stale "Planned order" paragraph at the end of `docs/LIMITATIONS.md`. No code change.
* **Rev 157** (2026-12-20), `tmpl-8-fmt-hygiene` (roadmap 25, round T8; base `8bf1b1c`; NOT yet run by the maintainer): hygiene renaming and parameter substitution inside `fmt"..."` / `&"..."` and shell (`$"..."`, `$$"..."`, `$$?"..."`, `!cmd`, `!?cmd`) `{...}` interpolations (`src/10_typechecker_expr.nim`: `tmplMergeInterpDecls`, `tmplTokensToSrc`, `tmplRenameInterpStr`, `tmplSubstInterpStr`), preserving `{{`, `}}`, `${bash}` and float format specs `{x:.Nf}` / `.Ne` / `.Ng`, and rejecting block arguments inside `{...}` with a clear TypeError; manual (22) sections 6 and 13; carry-over test n610 for an exported generic template (`template f*[T]`) across modules + tests n611-n618, n618b and REPL transcript n619 (expected: 545 + 10 = 555 passed in `run_tests.py`; 30 REPL tests).""")

p.edit('docs/STATUS.md', 'update work board row for T8',
r"""| Nim-style templates: pragma syntax, `template` declaration and expansion, hygiene (`{.inject.}` `{.gensym.}` `{.dirty.}`), block arguments, declaration templates, REPL, generic templates (patches `tmpl-1-pragma-syntax` ... `tmpl-7-generic`; plan in section 25) | Claude (planned; any assistant) | dev-template (base `f0176d3`) | T1: 04 (hotspot), 06, 07; T2a: 04, 07, 08 (`TypeChecker`), 11, 15, 16, 21 (`TcSnapshot`); T2b: 10, 11; T3: 10, 19, 21; T4: 04, 07, 10, 11; T5: 08, 10, 11, 21; T6: 16, 17, 19, 21, 22, tools; T7: 04, 07, 10, 21, 22 | plan delivered (rev 138); T1–T6 done (rev 139–152, 536 tests, 28 REPL tests); T7 `tmpl-7-generic` done (rev 153, confirmed green at rev 154: 545 tests, 29 REPL tests; check_sync in sync: 49 lexer words, 384 builtins typed, 390 documented rows); follow-up plan T8–T12 added (rev 155); state per round: 25.7 |""",
r"""| Nim-style templates: pragma syntax, `template` declaration and expansion, hygiene (`{.inject.}` `{.gensym.}` `{.dirty.}`), block arguments, declaration templates, REPL, generic templates (patches `tmpl-1-pragma-syntax` ... `tmpl-8-fmt-hygiene`; plan in section 25) | Claude / Gemini | dev-template (base `f0176d3`) | T1: 04 (hotspot), 06, 07; T2a: 04, 07, 08 (`TypeChecker`), 11, 15, 16, 21 (`TcSnapshot`); T2b: 10, 11; T3: 10, 19, 21; T4: 04, 07, 10, 11; T5: 08, 10, 11, 21; T6: 16, 17, 19, 21, 22, tools; T7: 04, 07, 10, 21, 22; T8: 10, 22 | plan delivered (rev 138); T1–T7 done (rev 139–154, 545 tests, 29 REPL tests); T8 `tmpl-8-fmt-hygiene` delivered (rev 157, awaiting test run); state per round: 25.7 |""")

p.edit('docs/LIMITATIONS.md', 'remove fmt/& hygiene limitation from section 15',
r"""Hygiene renames by NAME, not scope (a name the body declares is renamed everywhere in the body), does not touch a name inside an `fmt"..."` / `&"..."` string, and leaves a local type of a body and the parameters of its local named procs unrenamed (they leak);""",
r"""Hygiene renames by NAME, not scope (a name the body declares is renamed everywhere in the body) and leaves a local type of a body and the parameters of its local named procs unrenamed (they leak);""")

p.edit('docs/FEATURE_NOTES.md', 'note fmt/&/shell interpolation hygiene and substitution in section 8',
r"""Hygiene by renaming (`_tm<N>_x`): names a body declares are private to the expansion unless `{.inject.}`, `{.dirty.}` or a `*` marker; `{.gensym.}` forces the rename; free names resolve at the CALL site.""",
r"""Hygiene by renaming (`_tm<N>_x`): names a body declares are private to the expansion (including inside `fmt"..."` / `&"..."` / shell `{...}` interpolations, where parameters are substituted too; rev 157, round T8) unless `{.inject.}`, `{.dirty.}` or a `*` marker; `{.gensym.}` forces the rename; free names resolve at the CALL site.""")

p.edit('docs/DECISIONS.md', 'update D9 note and add D15 row for T8',
r"""| (rev 138 / rev 145, D9) Hygiene is the default and is done by renaming the names a body declares (`_tm<N>_x`, hidden like `_for_tN`) on the body TOKENS before the arguments are pasted; `{.inject.}` keeps a name, `{.gensym.}` renames one, `{.dirty.}` renames none; a `*`-marked declaration counts as injected (rev 148); free names bind at the call site | the checker has no definition-site binding for the pasted code and an argument must never be captured; Nim's `mixin`-like default for free names is the cheapest rule | the renaming is by NAME, not by scope; names in `fmt` / `&` strings are not renamed (25.9 lists the false hits) |""",
r"""| (rev 138 / rev 145, D9) Hygiene is the default and is done by renaming the names a body declares (`_tm<N>_x`, hidden like `_for_tN`) on the body TOKENS before the arguments are pasted; `{.inject.}` keeps a name, `{.gensym.}` renames one, `{.dirty.}` renames none; a `*`-marked declaration counts as injected (rev 148); free names bind at the call site | the checker has no definition-site binding for the pasted code and an argument must never be captured; Nim's `mixin`-like default for free names is the cheapest rule | the renaming is by NAME, not by scope (25.9 lists the false hits; `fmt` / `&` / shell interpolations are handled since rev 157) |""")

p.edit('docs/DECISIONS.md', 'append rev 157 D15 row',
r"""| (rev 153, section 25 round T7, D14) A generic template keeps its type parameter names in `Stmt.procTmplGenerics`; at a call they are inferred from typed arguments (`unifyTypeNode`) or given as `f[int](x)` and bound as ordinary type names while the call is picked, its arguments checked and its expansion checked; the body is not substituted | the checker already binds type parameters this way for generic procs (`bindTypeParams`), so every type works and no printing of a type back to source is needed; `procGenericNames` is read by 11, 15 and 21 as "generic proc, not code", so reusing it would hide the template | a caller's own type with the name of the parameter is shadowed during the expansion; no constraints; `T` cannot be fixed by an `untyped` argument or by the result type |""",
r"""| (rev 153, section 25 round T7, D14) A generic template keeps its type parameter names in `Stmt.procTmplGenerics`; at a call they are inferred from typed arguments (`unifyTypeNode`) or given as `f[int](x)` and bound as ordinary type names while the call is picked, its arguments checked and its expansion checked; the body is not substituted | the checker already binds type parameters this way for generic procs (`bindTypeParams`), so every type works and no printing of a type back to source is needed; `procGenericNames` is read by 11, 15 and 21 as "generic proc, not code", so reusing it would hide the template | a caller's own type with the name of the parameter is shadowed during the expansion; no constraints; `T` cannot be fixed by an `untyped` argument or by the result type |
| (rev 157, section 25 round T8, D15) `scanTemplateDecls`, `renameTemplateBody` and `substituteTemplateBody` (10) tokenize each `{expr}` inside `tokFmtStr` and shell tokens (`tokShell*`, `tokBang*`), apply the same D9/D5 token rules, and render the rewritten tokens back into `Token.lexeme` (`tmplTokensToSrc`), preserving `{{`, `}}`, `${bash}` and float format specs | `tokFmtStr` and shell tokens hold their unescaped text in a single `lexeme` that `parseInterpolatedParts` (07) parses only after substitution; rewriting `lexeme` before re-parsing handles both hygiene and parameter pasting with zero lexer/parser/AST changes | an interpolated token without `{` is O(1) skipped |""")

p.edit('docs/TESTING.md', 'index tests n610-n619 in section 12',
r"""n608 REPL transcript (`?pick` shows `[T]`), n596b an imported module (`?alias` has a `templates` line and not the private one, `?alias.name`, `alias.<Tab>`, a qualified call), n597 `:procs` lists a template after a proc, n598 the same signature replaces a template, n599 a failed expansion rolls the line back and the template stays.""",
r"""n608 REPL transcript (`?pick` shows `[T]`), n596b an imported module (`?alias` has a `templates` line and not the private one, `?alias.name`, `alias.<Tab>`, a qualified call), n597 `:procs` lists a template after a proc, n598 the same signature replaces a template, n599 a failed expansion rolls the line back and the template stays. n610-n619 (round T8, `fmt` / `&` / shell interpolation hygiene and substitution + exported generic template): n610 exported generic template `template f*[T]` across modules (`lib/m610_genexp.nash`: unqualified, `m.f`, explicit `f[T]`, private generic hidden), n611 renamed local read in `fmt"..."` (no clash with caller local, lambda/stmt-list decl inside braces), n612 `&"..."` single/double/triple-quoted hygiene, n613 `{.inject.}`, `{.dirty.}` and `{.gensym.}` inside `fmt`/`&`, n614 parameter substitution inside `fmt`/`&` (multi-token parens, side effect, argument not captured by body local, position rule `p.x` / `Point(x: x)`), n615 `{{` and `}}` braces + `.Nf`/`.Ne`/`.Ng` format specs, n616 nested calls and template-in-template inside `{...}`, n617 two expansions in one scope + generic template using `fmt`, n618 shell interpolation (`$"..."`, `$$"..."`, `$$?"..."`, `!cmd` with `${bash}` untouched), n618b error test (block argument used inside `fmt"{body}"`), n619 REPL transcript.""")

p.edit('docs/roadmaps/25-templates.md', 'update status board 25.7 for T8',
r"""| T8 | `tmpl-8-fmt-hygiene` | planned (rev 155); nothing written | n610-n619 reserved | 10, 06 / 07 (read), docs; 25.5 |""",
r"""| T8 | `tmpl-8-fmt-hygiene` | delivered (rev 157, base `8bf1b1c`; awaiting maintainer test run) | n610-n618, n618b (tests/new), n619 (REPL transcript) | 10 (`tmplRenameInterpStr`, `tmplSubstInterpStr`, `tmplTokensToSrc`), 22, docs; hand-off: 25.9 |""")

p.edit('docs/roadmaps/25-templates.md', 'update false-hit (4) in 25.9',
r"""(4) A name inside an interpolated string (`fmt"{t0}"`, `&".."`) is not renamed and not replaced: a renamed local mentioned there is an `Undeclared identifier`; use `$`, `&` or `echo a, b`, or `{.inject.}`.""",
r"""(4) Fixed in T8 (rev 157): names and parameters inside `fmt"..."`, `&"..."` and shell `{...}` interpolations are scanned, renamed and substituted.""")

p.edit('docs/roadmaps/25-templates.md', 'append T8 verification and hand-off notes at end of 25.9',
r"""(6) A generic template that is exported (`template f*[T]`) goes through the same tables as any template; no test (a helper module under `tests/new/lib/` would be the n610 candidate).""",
r"""(6) A generic template that is exported (`template f*[T]`) goes through the same tables as any template; tested by n610 (`lib/m610_genexp.nash`) in T8.
* **T8 (rev 157, `tmpl-8-fmt-hygiene`, base `8bf1b1c`; awaiting maintainer run).** (1) F15 & F16 verified in `06_lexer.nim` and `07_parser.nim`: `tokFmtStr` (from `fmt"..."`, `fmt'...'`, `&"..."`, `&'...'`, triple-quoted included) and the five shell tokens (`tokShellCode`, `tokShellOut`, `tokShellBoth`, `tokBangOut`, `tokBangBoth`) store the unescaped text in a single `Token.lexeme`; `parseInterpolatedParts` (07) splits `{expr}` and calls `splitFormatSpec` + `tokenize` only when the token is parsed into AST (i.e. at template declaration validation AND again when the expanded tokens are parsed by `parseStmtsTokens`). Therefore rewriting `Token.lexeme` on `tmplInterpKinds` tokens in `10_typechecker_expr.nim` handles both hygiene and parameter substitution cleanly with zero changes to `04`, `06` or `07`. (2) Where: `10_typechecker_expr.nim` (`tmplInterpKinds`, `tmplMergeInterpDecls` called from `scanTemplateDecls`, `tmplTokensToSrc` / `tmplRenameInterpStr` called from `renameTemplateBody`, and `tmplSubstInterpStr` called from `substituteTemplateBody`), `22_pager_manual.nim` (Templates Hygiene paragraph and section 13 limits). Fast path: tokens whose `lexeme` has no `'{'` are skipped in O(1), so `tools/gen_template_hygiene_bench.py` pays zero extra allocations on non-interpolated tokens. (3) Details: `{{` and `}}` stay untouched; in shell tokens `${VAR}` (`keepBashDollar`) stays untouched; float format specs (`{x:.2f}`, `.Ne`, `.Ng`) are split via `splitFormatSpec` before tokenizing `expr` and re-attached via `tmplFormatSuffix`; declarations inside `{...}` (e.g. `fmt"{xs.map(k => k + 1)}"` or `fmt"{(let z = 1; z)}"`) are merged into `TmplDecls` and renamed; multi-token pasted arguments already carry `( ... )` from `expandTemplateStmts`; a block argument referenced inside `{...}` raises `TypeError: template '...': block argument for '...' cannot be used as an expression` (n618b). (4) Next round (`T9`, `tmpl-9-constraint`): send `04_types_ast.nim`, `07_parser.nim` (the `tokProc` template header), `10_typechecker_expr.nim` (`satisfiesConstraint` at line 530, `inferGenericCall`, and the T7 generic-template block), `21_repl_engine.nim` (`templateSigStr`), `22_pager_manual.nim` (Templates Generic paragraph and section 13 limits), and `tests/new/n606_tmpl_generic_constraint.nash`.""")

p.new_file('tests/new/lib/m610_genexp.nash', 'helper module exporting generic templates for n610',
r"""template collectMapped*[T](xs: seq[T], it: untyped, expr: untyped): untyped =
  var outSeq: seq[string] = @[]
  for elem in xs:
    let it {.inject.} = elem
    outSeq.add(fmt"{expr}")
  outSeq

template firstOr*[T](xs: seq[T], fallback: T): T =
  if xs.len > 0: xs[0] else: fallback

template secretTag[T](xs: seq[T]): int =
  xs.len
""")

p.new_file('tests/new/n610_tmpl_generic_exported.nash', 'T7 carry-over: exported generic templates across modules',
r"""import m610_genexp
import m610_genexp as gx

let nums = @[10, 20, 30]
let words = @["aa", "bbb"]
echo collectMapped(nums, v, v * 2).join(",")
echo gx.collectMapped(words, w, w.len).join(",")
echo firstOr(nums, 99)
let empty: seq[int] = @[]
echo firstOr[int](empty, 77)
echo gx.firstOr(words, "none")
""")

p.new_file('tests/new/n610_tmpl_generic_exported.expected', 'expected output of n610',
r"""20,40,60
2,3
10
77
aa
""")

p.new_file('tests/new/n611_tmpl_fmt_hygiene.nash', 'renamed local variables read inside fmt strings',
r"""template fmtLocal(v: int): string =
  let tag = v * 3
  let msg = fmt"tag={tag}, next={tag + 1}"
  msg

template fmtInnerDecl(xs: seq[int]): string =
  let base = 10
  fmt"mapped={xs.map(k => k + base).join(\"-\")}, blk={(let z = base + 5; z)}"

let tag = 999
let base = -1
let k = 500
let z = 600
echo fmtLocal(4)
echo tag
echo fmtInnerDecl(@[1, 2, 3])
echo fmt"{base},{k},{z}"
""")

p.new_file('tests/new/n611_tmpl_fmt_hygiene.expected', 'expected output of n611',
r"""tag=12, next=13
999
mapped=11-12-13, blk=15
-1,500,600
""")

p.new_file('tests/new/n612_tmpl_amp_hygiene.nash', 'hygiene inside &"...", &\'...\' and triple-quoted fmt/& strings',
r'''template ampForms(n: int): string =
  let loc = n + 10
  let a = &"dbl={loc}"
  let b = &'sgl={loc * 2}'
  let c = fmt"""tri={loc + 1}"""
  a & "|" & b & "|" & c

let loc = 42
echo ampForms(5)
echo loc
''')

p.new_file('tests/new/n612_tmpl_amp_hygiene.expected', 'expected output of n612',
r"""dbl=15|sgl=30|tri=16
42
""")

p.new_file('tests/new/n613_tmpl_fmt_inject_dirty.nash', '{.inject.}, {.dirty.} and {.gensym.} with fmt/& strings',
r"""template makeExposed(v: int): string =
  let exposed {.inject.} = v + 1
  let hidden = v + 100
  fmt"exposed={exposed}, hidden={hidden}"

template dirtyFmt(v: int): string {.dirty.} =
  let dval = v * 2
  let priv {.gensym.} = v * 10
  &"dval={dval}, priv={priv}"

let hidden = 7
let priv = 8
echo makeExposed(10)
echo exposed
echo hidden
echo dirtyFmt(6)
echo dval
echo priv
""")

p.new_file('tests/new/n613_tmpl_fmt_inject_dirty.expected', 'expected output of n613',
r"""exposed=11, hidden=110
11
7
dval=12, priv=60
12
8
""")

p.new_file('tests/new/n614_tmpl_fmt_param_subst.nash', 'parameter substitution, parens, side effects and position rules in fmt/&',
r"""type Box = object
  x: int

proc step(c: var int): int =
  c += 1
  c

template showTwice(x: untyped): string =
  let tmp = 100
  fmt"first={x * 2}, second={x}, loc={tmp}"

template posRule(x: int): string =
  let b = Box(x: x)
  fmt"field={b.x}, ctor={Box(x: x + 1).x}"

var calls = 0
let tmp = 5
echo showTwice(1 + 2)
echo showTwice(tmp)
echo showTwice(step(calls))
echo calls
echo posRule(20)
""")

p.new_file('tests/new/n614_tmpl_fmt_param_subst.expected', 'expected output of n614',
r"""first=6, second=3, loc=100
first=10, second=5, loc=100
first=2, second=2, loc=100
2
field=20, ctor=21
""")

p.new_file('tests/new/n615_tmpl_fmt_braces_spec.nash', 'escaped {{ }} braces and float format specs (.Nf, .Ne, .Ng) in templates',
r"""template fmtMetric(label: string, val: float): string =
  let scaled = val * 2.0
  fmt"{{ {label}: raw={val:.2f}, scaled={scaled:.3f}, sci={scaled:.1e}, gen={val:.3g} }}"

let scaled = 999.0
echo fmtMetric("pi_half", 1.57)
echo fmt"{scaled:.1f}"
""")

p.new_file('tests/new/n615_tmpl_fmt_braces_spec.expected', 'expected output of n615',
r"""{ pi_half: raw=1.57, scaled=3.140, sci=3.1e+00, gen=1.57 }
999.0
""")

p.new_file('tests/new/n616_tmpl_fmt_nested.nash', 'nested calls, table literals and template-calling-template inside fmt',
r"""template innerTag(a: untyped): string =
  let tag = a + 10
  fmt"[{tag}]"

template outerTag(x: untyped): string =
  let tag = x * 2
  let tab = {"k": tag}
  fmt"outer={tag}, inner={innerTag(tag + 1)}, look={tab[\"k\"]}"

let tag = -5
echo outerTag(3)
echo tag
""")

p.new_file('tests/new/n616_tmpl_fmt_nested.expected', 'expected output of n616',
r"""outer=6, inner=[17], look=6
-5
""")

p.new_file('tests/new/n617_tmpl_fmt_two_expansions.nash', 'two expansions in one scope + generic template with fmt and block',
r"""template pairStr(a, b: int): string =
  var acc = a
  acc += b
  fmt"({a}+{b}={acc})"

template summarize[T](name: string, xs: seq[T], body: untyped): string =
  let n = xs.len
  body
  fmt"{name}<{n}>"

let acc = 0
let n = 77
var log: seq[string] = @[]
let s1 = summarize("ints", @[10, 20, 30]):
  log.add(pairStr(1, 2) & " " & pairStr(3, 4))
echo s1
echo log[0]
echo fmt"{acc},{n}"
""")

p.new_file('tests/new/n617_tmpl_fmt_two_expansions.expected', 'expected output of n617',
r"""ints<3>
(1+2=3) (3+4=7)
0,77
""")

p.new_file('tests/new/n618_tmpl_shell_interp.nash', 'hygiene and parameter substitution in shell interpolations ($/$$/$$?/!)',
r"""template shCapture(word: untyped): string =
  let pfx = "SH"
  $$"SH_ENV=ok; printf '%s:%s:%s' {pfx} {word} ${SH_ENV}"

template shPair(n: int): (string, int) =
  let v = n + 5
  $$?"printf 'v=%d' {v}"

let pfx = "OUTER"
let v = 99
echo shCapture("hello")
let (outStr, code) = shPair(7)
echo fmt"{outStr}:{code}"
echo fmt"{pfx}:{v}"
""")

p.new_file('tests/new/n618_tmpl_shell_interp.expected', 'expected output of n618',
r"""SH:hello:ok
v=12:0
OUTER:99
""")

p.new_file('tests/new/n618b_tmpl_fmt_block_err.nash', "error when a trailing ':' block argument is interpolated inside fmt",
r"""# expect-error: block argument for 'body' cannot be used as an expression
template badFmt(body: untyped): string =
  fmt"res={body}"

badFmt:
  echo 1
""")

p.new_file('tests/repl/n619_tmpl_fmt_repl.repl', 'REPL transcript: fmt/& template hygiene, substitution and rollback',
r"""template badge(x: untyped): string = (let tag = x * 10; fmt"[{x}=>{tag:.1f}]")
let tag = 42.0
badge(1.25 + 0.25)
tag
:whos
template badBlk(body: untyped): string = fmt"{body}"
badBlk: echo 1
badge(2.0)
""")

p.new_file('tests/repl/n619_tmpl_fmt_repl.expected', 'expected output of REPL test n619',
r"""~[1.5=>15.0]
42.0
~tag && float && 42.0
NOT: _tm
~[2.0=>20.0]
""")

p.new_file('tests/repl/n619_tmpl_fmt_repl.stderr', 'expected stderr of REPL test n619',
r"""block argument for 'body' cannot be used as an expression
""")

p.run()
