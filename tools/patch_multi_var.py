#!/usr/bin/env python3
"""
claude-multi-var: Nim-style declarations of several names at once.

    var a, b, c: int          var a, b, c: int = 0          var a, b = 0
    let / const the same;  also  var a*, b*: int  and the indented `var` block form.

Before: ParseError "Variable declaration requires a type or '= value'" (the parser only read ONE name).
After:  parseSingleVar (07) reads `name[*] {, name[*]}`, then re-parses the `: type` / `= value` tail once per
        name, so every name becomes its own ordinary single-name `skVar` (own TypeNode, own init Expr, no shared AST
        nodes, the value is evaluated once per name like Nim does). Several statements are returned as ONE `skGroup`
        (the same node the indented `var` block already produces), so the checker (11) and the VM (15) are untouched.
        Tuple unpacking `var (a, b) = t` and the single-name form are unchanged.

Run from the repository root:
    python3 tools/patch_multi_var.py --dry-run
    python3 tools/patch_multi_var.py
base: branch bugfix_timesComplete_getPaths, hash e83f76d (sources 04, 07, 11, 15, 22 as sent).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-multi-var",
          title="var/let/const with several names: var a, b, c: int [= v] and var a, b = v",
          requires=[])

# ---------------------------------------------------------------- parser (07)
p.edit("src/07_parser.nim", "parseSingleVar: several names, one declaration per name",
'''  names.add(p.expect(tokIdent, "Expected variable name").lexeme)
  let exported = p.parseExportMarker()
  var tn: TypeNode = nil
  var init: Expr = nil
  if p.match(tokColon): tn = p.parseTypeNode()
  if p.match(tokAssign): init = p.parseExprOrCommand()
  if tn.isNil and init.isNil:
    cfail("ParseError", "Variable declaration requires a type or '= value'", ln, p.file)
  discard p.match(tokNewline)
  Stmt(line: ln, kind: skVar, varIsLet: isLet, varNames: names, varExported: @[exported],
       varType: tn, varInit: init)
''',
'''  names.add(p.expect(tokIdent, "Expected variable name").lexeme)
  var marks = @[p.parseExportMarker()]
  # CONTRACT(multi-var): `var a, b, c: int [= v]` / `var a, b = v` (Nim). The `: type` / `= value` tail is parsed
  # again for every name (parser position reset to `tailPos`), so each name gets its OWN TypeNode / Expr tree:
  # the checker rewrites Expr nodes in place (6.2), sharing one tree between two statements would be unsafe, and
  # Nim also evaluates the value once per name. Several names -> one `skGroup` of single-name `skVar` statements
  # (like the indented `var` block); `varNames.len > 1` stays reserved for tuple unpacking `var (a, b) = t` above.
  while p.match(tokComma):
    names.add(p.expect(tokIdent, "Expected variable name after ','").lexeme)
    marks.add(p.parseExportMarker())
  let tailPos = p.pos
  var decls: seq[Stmt]
  for i, nm in names:
    if i > 0: p.pos = tailPos
    var tn: TypeNode = nil
    var init: Expr = nil
    if p.match(tokColon): tn = p.parseTypeNode()
    if p.match(tokAssign): init = p.parseExprOrCommand()
    if tn.isNil and init.isNil:
      cfail("ParseError", "Variable declaration requires a type or '= value'", ln, p.file)
    decls.add(Stmt(line: ln, kind: skVar, varIsLet: isLet, varNames: @[nm], varExported: @[marks[i]],
                   varType: tn, varInit: init))
  discard p.match(tokNewline)
  if decls.len == 1: return decls[0]
  Stmt(line: ln, kind: skGroup, grpStmts: decls)
''')

# ---------------------------------------------------------------- manual (22)
p.edit("src/22_pager_manual.nim", "manual section 4: several names in one declaration",
'''let (a, b) = (1, "x")     # tuple destructuring
''',
'''let (a, b) = (1, "x")     # tuple destructuring
var x, y: int = 0         # several names: same type (and same value)
let p, q = "hi"           # the value is evaluated once for each name
''')

# ---------------------------------------------------------------- docs (ARCHITECTURE.md, rule R8)
p.edit("ARCHITECTURE.md", "revision number",
"**Revision 84** (2026-12-08). History:",
"**Revision 85** (2026-12-08). History:")

p.edit("ARCHITECTURE.md", "history line rev 85",
"> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions",
"rev 85 = `claude-multi-var`: Nim-style declarations of several names, `var a, b, c: int`, `var a, b, c: int = 0`, `var a, b = 0`, the same with `let` / `const`, with export markers (`var a*, b*: int`) and in the indented `var` block; `parseSingleVar` (07) re-parses the `: type` / `= value` tail once per name and returns one single-name `skVar` per name (several of them as one `skGroup`), so 08-15 are unchanged; manual section 4 (22); tests n390-n395 (not yet run by the maintainer: expected 302 + 6 = 308 tests; `check_sync.py` unchanged).\n"
"> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions")

p.edit("ARCHITECTURE.md", "6.4 declarations note",
"`Val.vEnumOrd` always stays the member *index*;",
"`var` / `let` / `const` may declare several names at once (`var a, b: int = 0`, `let x, y = f()`): the parser (07) turns\n"
"that into one single-name `skVar` per name (a `skGroup` when there are several), re-parsing the type and the value for\n"
"every name, so each name has its own AST and the value is evaluated once per name (as in Nim). `skVar` with\n"
"`varNames.len > 1` therefore still means only tuple unpacking `var (a, b) = t`.\n"
"`Val.vEnumOrd` always stays the member *index*;")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n390_multi_var.nash", "several names: type, value, let, const",
'''# several names in one var / let / const declaration (Nim)
var a, b, c: int
echo a, " ", b, " ", c
var d, e, f: int = 7
echo d, " ", e, " ", f
var g, h = 3
g += 1
echo g, " ", h
let i, j = "x"
echo i, j
let k, l: string = "ab"
echo k & l
const A, B = 10
echo A + B
var s, t: seq[int]
s.add(1)
echo s.len, " ", t.len
''')
p.new_file("tests/new/n390_multi_var.expected", "expected output",
"""0 0 0
7 7 7
4 3
xx
abab
20
1 0
""")

p.new_file("tests/new/n391_multi_var_forms.nash", "inside a proc, var block, tuple unpacking, export markers",
'''proc f(): int =
  var x, y: int = 2
  let z, w = 5
  x + y + z + w
echo f()
var
  m, n: int = 1
  o = 2
echo m + n + o
var (q, r) = (1, "a")
echo q, r
var u*, v*: int = 2
echo u + v
''')
p.new_file("tests/new/n391_multi_var_forms.expected", "expected output",
"""14
4
1a
4
""")

p.new_file("tests/new/n392_multi_var_independent.nash", "every name has its own value, evaluated once per name",
'''var xs, ys = @[1, 2]
xs.add(3)
echo xs.len, " ", ys.len
var calls = 0
proc tick(): int =
  calls += 1
  calls
var p, q = tick()
echo p, " ", q
echo calls
''')
p.new_file("tests/new/n392_multi_var_independent.expected", "expected output",
"""3 2
1 2
2
""")

p.new_file("tests/new/n393_multi_var_no_type.nash", "error: several names without type and value",
"""# expect-error: Variable declaration requires a type or '= value'
var a, b
""")
p.new_file("tests/new/n394_multi_var_type_mismatch.nash", "error: the type check is done for every name",
"""# expect-error: Variable 'a' declared as
var a, b: int = "x"
""")
p.new_file("tests/new/n395_multi_let_assign.nash", "error: let names are immutable",
"""# expect-error: Cannot assign to immutable target
let a, b = 1
b = 2
""")

p.run()
