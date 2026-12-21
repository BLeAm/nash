#!/usr/bin/env python3
"""
tmpl-1-pragma-syntax (roadmap 25, round T1): pragma lists `{. name, name .}` after a proc header, after the name of a
var / let / const and after a type name. Syntax only: the names are parsed, validated and stored; nothing uses them yet (T3).
Run from the repository root:  python3 tools/patch_tmpl_1_pragma_syntax.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-1-pragma-syntax",
          title="pragma lists {. .} after proc headers, var/let/const names and type names (syntax only)",
          requires=[])

# base commit seen by the author: f0176d3 (branch dev-template)

# ---------------------------------------------------------------- 04: AST fields (names only, no semantics yet)
p.edit("src/04_types_ast.nim", "skVar: pragma names of the declared name",
r'''      varInit: Expr
    of skTypeDecl:
''',
r'''      varInit: Expr
      varPragmas: seq[string]     # pragma names of the (single) declared name, `let x {.inject.} = 1`; empty when none; tuple unpacking has none (07, 25)
    of skTypeDecl:
''')

p.edit("src/04_types_ast.nim", "skTypeDecl: pragma names after the type name",
r'''      tdGenericParams: seq[string]
    of skAssign:
''',
r'''      tdGenericParams: seq[string]
      tdPragmas: seq[string]      # pragma names after the type name, `type T {.inject.} = object`; empty when none (07, 25)
    of skAssign:
''')

p.edit("src/04_types_ast.nim", "skProc: pragma names after the header",
r'''      procInst: seq[tuple[slot: int, key: string]]''',
r'''      procPragmas: seq[string]    # pragma names after the header, `proc f() {.inline.} =`; empty when none (07, 25)
      procInst: seq[tuple[slot: int, key: string]]''')

# ---------------------------------------------------------------- 06: lexer
p.edit("src/06_lexer.nim", "document the pragma bracket kind",
r'''    parenKinds: seq[char]     # innermost bracket kind: '(' '[' '{'
''',
r'''    parenKinds: seq[char]     # innermost bracket kind: '(' '[' '{', 'P' = a pragma list `{. .}` (25)
''')

p.edit("src/06_lexer.nim", "`{.` opens a pragma list",
r'''    of '{':
      inc parenDepth
      parenKinds.add('{')
      result.add(Token(kind: tokLBrace, lexeme: "{", line: line)); inc i
''',
r'''    of '{':
      inc parenDepth
      # NOTE(design): `{.` (not followed by '.' or a digit) opens a pragma list: tokLBrace with the lexeme "{." (25, D1/D10).
      # No valid set / table literal starts with `{.`: a float needs a digit on both sides of its '.', so `.5` is a tokDot.
      if i + 2 < src.len and src[i+1] == '.' and src[i+2] notin {'.', '0'..'9'}:
        parenKinds.add('P')
        result.add(Token(kind: tokLBrace, lexeme: "{.", line: line)); i += 2
      else:
        parenKinds.add('{')
        result.add(Token(kind: tokLBrace, lexeme: "{", line: line)); inc i
''')

p.edit("src/06_lexer.nim", "`.}` closes a pragma list (only while one is open)",
r'''    of '.':
      if i + 2 < src.len and src[i+1] == '.' and src[i+2] == '<':
''',
r'''    of '.':
      # INVARIANT: `.}` is recognised only while a `{.` is the innermost open bracket, so a table / set literal never sees it.
      if i + 1 < src.len and src[i+1] == '}' and parenKinds.len > 0 and parenKinds[^1] == 'P':
        dec parenDepth
        discard parenKinds.pop()
        result.add(Token(kind: tokRBrace, lexeme: ".}", line: line)); i += 2
      elif i + 2 < src.len and src[i+1] == '.' and src[i+2] == '<':
''')

# ---------------------------------------------------------------- 07: parser
p.edit("src/07_parser.nim", "parsePragmaList next to parseExportMarker",
r'''proc parseExportMarker(p: var Parser): bool =
  if p.cur.kind == tokOp and p.cur.lexeme == "*":
    discard p.advance()
    return true
  false
''',
r'''proc parseExportMarker(p: var Parser): bool =
  if p.cur.kind == tokOp and p.cur.lexeme == "*":
    discard p.advance()
    return true
  false

# NOTE(design): pragma syntax of roadmap 25 (D10). `inject`, `gensym`, `dirty` get their meaning in round T3; the other names are
# accepted and ignored. `name: value` pragmas are not parsed (a ParseError, as is every unknown name).
const supportedPragmas = ["inject", "gensym", "dirty", "inline", "noinline", "noSideEffect"]

# `{. name, name .}` at the cursor: the names; an empty seq when the cursor is not at `{.`.
proc parsePragmaList(p: var Parser): seq[string] =
  if not (p.cur.kind == tokLBrace and p.cur.lexeme == "{."): return
  discard p.advance()
  while true:
    let nameTok = p.expect(tokIdent, "Expected a pragma name after '{.'")
    if nameTok.lexeme notin supportedPragmas:
      cfail("ParseError", "unsupported pragma '" & nameTok.lexeme & "'", nameTok.line, p.file)
    result.add(nameTok.lexeme)
    if not p.match(tokComma): break
  if not (p.cur.kind == tokRBrace and p.cur.lexeme == ".}"):
    cfail("ParseError", "Expected ',' or '.}' in a pragma list", p.cur.line, p.file)
  discard p.advance()
''')

p.edit("src/07_parser.nim", "a pragma list in expression position is an error",
r'''  of tokLBrace:
    discard p.advance()
    var pairs: seq[tuple[k: Expr, v: Expr]]
''',
r'''  of tokLBrace:
    if p.cur.lexeme == "{.":
      cfail("ParseError", "A pragma list '{. .}' is only allowed after the name of a proc, var, let, const or type declaration, or after a proc's return type", ln, p.file)
    discard p.advance()
    var pairs: seq[tuple[k: Expr, v: Expr]]
''')

p.edit("src/07_parser.nim", "lastTypePragmas next to lastTypeGenerics",
r'''var lastTypeGenerics: seq[string]      # generic parameter names of the type declaration being parsed
''',
r'''var lastTypeGenerics: seq[string]      # generic parameter names of the type declaration being parsed
var lastTypePragmas: seq[string]       # pragma names of the type declaration being parsed (same hand-over as lastTypeGenerics)
''')

p.edit("src/07_parser.nim", "type declaration: pragma list after the name (Nim order: before the generic parameters)",
r'''  let exported = p.parseExportMarker()
  lastTypeGenerics = @[]
''',
r'''  let exported = p.parseExportMarker()
  lastTypeGenerics = @[]
  lastTypePragmas = p.parsePragmaList()
''')

p.edit("src/07_parser.nim", "type declaration: hand the pragma names to the Stmt",
r'''proc parseSingleTypeDecl(p: var Parser): Stmt =
  result = p.parseSingleTypeDeclBody()
  result.tdGenericParams = lastTypeGenerics
  lastTypeGenerics = @[]
''',
r'''proc parseSingleTypeDecl(p: var Parser): Stmt =
  result = p.parseSingleTypeDeclBody()
  result.tdGenericParams = lastTypeGenerics
  lastTypeGenerics = @[]
  result.tdPragmas = lastTypePragmas
  lastTypePragmas = @[]
''')

p.edit("src/07_parser.nim", "var / let / const: pragma list after the first name",
r'''  names.add(p.expect(tokIdent, "Expected variable name").lexeme)
  var marks = @[p.parseExportMarker()]
''',
r'''  names.add(p.expect(tokIdent, "Expected variable name").lexeme)
  var marks = @[p.parseExportMarker()]
  var prags = @[p.parsePragmaList()]
''')

p.edit("src/07_parser.nim", "var / let / const: pragma list after each further name",
r'''    names.add(p.expect(tokIdent, "Expected variable name after ','").lexeme)
    marks.add(p.parseExportMarker())
''',
r'''    names.add(p.expect(tokIdent, "Expected variable name after ','").lexeme)
    marks.add(p.parseExportMarker())
    prags.add(p.parsePragmaList())
''')

p.edit("src/07_parser.nim", "var / let / const: store the pragma names",
r'''    decls.add(Stmt(line: ln, kind: skVar, varIsLet: isLet, varNames: @[nm], varExported: @[marks[i]],
                   varType: tn, varInit: init))
''',
r'''    decls.add(Stmt(line: ln, kind: skVar, varIsLet: isLet, varNames: @[nm], varExported: @[marks[i]],
                   varType: tn, varInit: init, varPragmas: prags[i]))
''')

p.edit("src/07_parser.nim", "proc / func / iterator / converter: pragma list after the return type, before '='",
r'''    if p.match(tokColon): ret = p.parseTypeNode()
    discard p.expect(tokAssign, "Expected '=' before proc body")
''',
r'''    if p.match(tokColon): ret = p.parseTypeNode()
    let procPragmas = p.parsePragmaList()
    discard p.expect(tokAssign, "Expected '=' before proc body")
''')

p.edit("src/07_parser.nim", "proc: store the pragma names",
r'''                procDoc: procDoc)
''',
r'''                procDoc: procDoc, procPragmas: procPragmas)
''')

# ---------------------------------------------------------------- tests n550-n559
p.new_file("tests/new/n550_pragma_proc.nash", "pragma list after a proc / func header",
r'''# T1: a pragma list after a proc header is accepted and changes nothing
proc inc1(x: int): int {.inline.} =
  x + 1

proc greet(name: string) {.noinline.} =
  echo name

func sq(x: int): int {.noSideEffect.} =
  x * x

proc both(a, b: int): int {.inline, noinline.} = a * 10 + b

echo inc1(4)
greet("bob")
echo sq(7)
echo both(3, 4)
''')
p.new_file("tests/new/n550_pragma_proc.expected", "expected output of n550",
r'''5
bob
49
34
''')

p.new_file("tests/new/n551_pragma_var.nash", "pragma list after var / let / const names",
r'''# T1: a pragma list after the name (and the export marker) of var / let / const
let a {.inject.} = 1
var b {.gensym.}: int = 2
const c {.inject.} = 3
var d* {.inject.} = 4
var e {.inject.}, f {.gensym.} = 5
var
  g {.inject.} = 6
  h {.inject, gensym.}: int = 7
b = b + 10
echo a
echo b
echo c
echo d
echo e
echo f
echo g
echo h
''')
p.new_file("tests/new/n551_pragma_var.expected", "expected output of n551",
r'''1
12
3
4
5
5
6
7
''')

p.new_file("tests/new/n552_pragma_type.nash", "pragma list after a type name",
r'''# T1: a pragma list after the name (and the export marker) of a type
type
  Pt {.inject.} = object
    x: int
    y: int
  Box* {.inject, gensym.} = object
    w: int

type Solo {.inject.} = object
  n: int

let p = Pt(x: 3, y: 4)
let b = Box(w: 5)
let s = Solo(n: 6)
echo p.x + p.y
echo b.w
echo s.n
''')
p.new_file("tests/new/n552_pragma_type.expected", "expected output of n552",
r'''7
5
6
''')

p.new_file("tests/new/n553_pragma_several.nash", "several names, spacing and a list that spans lines",
r'''# T1: several names, free spacing, and a list spanning lines (newlines inside `{. .}` are ignored)
let a {.inject, gensym.} = 1
let b {. inject , gensym .} = 2
let c {.inject,
        gensym.} = 3
proc f(x: int): int {.
  inline,
  noinline.} = x * 2
echo a + b + c
echo f(21)
''')
p.new_file("tests/new/n553_pragma_several.expected", "expected output of n553",
r'''6
42
''')

p.new_file("tests/new/n554_err_unknown_pragma.nash", "an unknown pragma name is a ParseError",
r'''# expect-error: unsupported pragma 'raises'
proc f(): int {.raises: [].} = 1
echo f()
''')

p.new_file("tests/new/n555_pragma_text_unchanged.nash", "`{.` in strings, comments and literals keeps its old meaning",
r'''# `{.inject.}` in a comment is text
echo "a {.b.} c"   # and here .} too
echo """x {.y.} z"""
let t = {"k": 1.5, "m": 2.5}
let s = {1, 2, 3}
let u = {t.len: "x"}
echo t["k"]
echo 2 in s
echo u[2]
''')
p.new_file("tests/new/n555_pragma_text_unchanged.expected", "expected output of n555",
r'''a {.b.} c
x {.y.} z
1.5
true
x
''')

p.new_file("tests/new/n556_err_pragma_in_expression.nash", "a pragma list in expression position is a ParseError",
r'''# expect-error: only allowed after
let y = {.inject.}
echo y
''')

p.new_file("tests/new/n557_pragma_generic_proc.nash", "a pragma in a generic proc header survives the re-parse per instance",
r'''# T1: a generic proc is re-parsed per instantiation from its tokens; the pragma tokens must survive that
proc twice[T](x: T): T {.inline.} =
  x + x

proc same[T](a: T, b: T): bool {.inline, noSideEffect.} = a == b

echo twice(21)
echo same(2, 2)
echo same("a", "b")
''')
p.new_file("tests/new/n557_pragma_generic_proc.expected", "expected output of n557",
r'''42
true
false
''')

p.new_file("tests/new/n558_err_pragma_unclosed.nash", "a pragma list closed with a plain `}` is a ParseError",
r'''# expect-error: Expected ',' or '.}'
let x {.inject} = 1
echo x
''')

p.new_file("tests/new/n559_err_pragma_next_line.nash", "a pragma list on the line after a proc header is still an error",
r'''# expect-error: Expected '=' before proc body
proc f(): int
  {.inline.} =
    1
echo f()
''')

# ---------------------------------------------------------------- docs (R8)
p.edit("ARCHITECTURE.md", "revision line",
r'''**Revision 138** (2026-12-19).''',
r'''**Revision 139** (2026-12-19).''')

p.edit("docs/HISTORY.md", "history entry rev 139",
r'''the sources of 06, 07, 10 and 11 were NOT read. Nothing compiled or run.
''',
r'''the sources of 06, 07, 10 and 11 were NOT read. Nothing compiled or run.
* **Rev 139** (2026-12-19), `tmpl-1-pragma-syntax` (roadmap 25, round T1; base `f0176d3`, NOT yet run by the maintainer): pragma lists `{. name, name .}` after a proc / func / iterator / converter header (after the return type, before `=`), after the name (and `*`) of a `var` / `let` / `const`, and after a type name (before the generic parameters, as in Nim). Lexer (06): `{.` (not followed by `.` or a digit) is a `tokLBrace` with the lexeme `{.` and the bracket kind `'P'`; `.}` is a `tokRBrace` with the lexeme `.}` and only while a `'P'` is the innermost open bracket, so table / set literals are untouched. Parser (07): `parsePragmaList`, names `inject`, `gensym`, `dirty`, `inline`, `noinline`, `noSideEffect`, any other name is `ParseError: unsupported pragma 'x'`; a `{.` in expression position is a ParseError. AST (04): `Stmt.varPragmas`, `Stmt.tdPragmas`, `Stmt.procPragmas` (names only, no semantics until T3). No new keyword, no new enum member. Tests n550-n559 (expected: 466 + 10 = 476 passed if the baseline is still 466).
''')

p.edit("docs/roadmaps/25-templates.md", "F1 status",
r'''printed nothing | REPORTED | T1 |''',
r'''printed nothing | REPORTED; fixed by T1 (rev 139, `tmpl-1-pragma-syntax`, not yet run) | T1 |''')

p.edit("docs/roadmaps/25-templates.md", "F2 status",
r'''| REPORTED + UNVERIFIED | T1 |''',
r'''| REPORTED + VERIFIED by T1 (rev 139): neither `.5` nor `1.` is a float, so `{.` and `.}` never occur in a literal; see 25.9 | T1 |''')

p.edit("docs/roadmaps/25-templates.md", "D10: final shape of the stored names",
r'''(T1 chooses the field shape, one `seq[string]` per declaration and one per declared variable name)''',
r'''(`Stmt.procPragmas`, `Stmt.tdPragmas` and, for the single name of a `var` / `let` / `const` statement, `Stmt.varPragmas`, each a `seq[string]`, empty when there is no pragma; the order in a declaration is Nim's: `type T* {.p.}[A] =`, `var x* {.p.}: int`, `proc f[A](a: A): R {.p.} =`)''')

p.edit("docs/roadmaps/25-templates.md", "25.7 status row T1",
r'''| T1 | `tmpl-1-pragma-syntax` | not started | n550-n559 | |''',
r'''| T1 | `tmpl-1-pragma-syntax` | delivered (rev 139, base `f0176d3`); NOT yet run by the maintainer | n550-n559 (expected 476 = 466 + 10) | 04 (3 fields), 06, 07; hand-off: 25.9 |''')

p.edit("docs/roadmaps/25-templates.md", "25.9 notes of T1",
r'''* **Known false hits of the renaming rule** (filled by T3): none yet.
''',
r'''* **Known false hits of the renaming rule** (filled by T3): none yet.
* **T1 (rev 139, not yet run).** F2 verified in `06_lexer.nim`: a number is a float only with a digit on both sides of the `.`, so `.5` and `1.` lex as `tokDot` plus a number and a valid literal never contains `{.` or `.}`. The lexer rule: `{` followed by `.` and then neither `.` nor a digit starts a pragma list (`tokLBrace`, lexeme `{.`, bracket kind `'P'` in `parenKinds`); `.}` is recognised only while `'P'` is innermost (`tokRBrace`, lexeme `.}`). `parenKinds` is compared only against `'('` elsewhere (newline and `;` handling), so `'P'` changes nothing there; inside a pragma list newlines are ignored like in `{ }`. A pragma list must stay on one logical line before `=`: a `{.` on the next line is the old error `Expected '=' before proc body` (n559). `dotContinuation` is not reached inside braces, so a `.}` at the start of a continuation line is safe. The parser stores names only; T3 reads `procPragmas` / `tdPragmas` / `varPragmas`. Pragmas are accepted on any of the three declaration kinds with any supported name (`{.dirty.}` on a `var` is not rejected). Not covered, by D10: pragmas on parameters, `for` variables, `except e`, lambdas and anonymous procs, and `name: value` pragmas. F13 (the `template` keyword) was NOT touched: the maintainer's grep found `template` in `tests/` only in `n352_inspect_proc_doc.expected` and `n903_generic_redefine.expected` (text of expected output), no script uses it as an identifier; T2a still lists it under Behaviour changes. Generic procs: `genericSources` slices include the pragma tokens, so `reparseGeneric` parses the pragma again (n557). Compile risks to check first if the build fails: `const supportedPragmas` + `notin` on an array of strings (07), the set `{'.', '0'..'9'}` in the lexer, the three new `Stmt` fields.
''')

p.edit("docs/STATUS.md", "work board: branch and state of the templates row",
r'''| chosen by the maintainer at T1 |''',
r'''| dev-template (base `f0176d3`) |''')

p.edit("docs/STATUS.md", "work board: state of the templates row",
r'''| plan delivered (rev 138); no round started; state per round: 25.7 |''',
r'''| plan delivered (rev 138); T1 `tmpl-1-pragma-syntax` delivered (rev 139, not yet run); state per round: 25.7 |''')

p.run()
