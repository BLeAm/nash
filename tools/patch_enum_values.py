#!/usr/bin/env python3
"""
Enum members with explicit integer values:  `tnCat = 3`, `tnDog = 4`, `tnFox` (= 5).

Run from the repository root:  python3 tools/patch_enum_values.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-enum-values",
          title="enum members may carry explicit integer values (ParseError: Expected enum member)",
          requires=[])

# base commit seen by the author: 09984f8 (branch dev-htmlparser)

# ---------------------------------------------------------------- 04: AST / type fields
p.edit("src/04_types_ast.nim", "NType: explicit enum ordinals",
"""      enumName: string
      enumMembers: seq[string]
""",
"""      enumName: string
      enumMembers: seq[string]
      enumValues: seq[int]        # explicit ordinals (`a = 3`); empty = the ordinal of a member is its index
""")

p.edit("src/04_types_ast.nim", "TypeNode: explicit enum ordinals",
"""    of tnEnum:
      tnEnumMembers: seq[string]
""",
"""    of tnEnum:
      tnEnumMembers: seq[string]
      tnEnumValues: seq[int]      # one per member when any member has `= <int>`, else empty
""")

# ---------------------------------------------------------------- 07: parser
p.edit("src/07_parser.nim", "helper that parses `name [= int]`",
"""var lastTypeGenerics: seq[string]      # generic parameter names of the type declaration being parsed
""",
"""var lastTypeGenerics: seq[string]      # generic parameter names of the type declaration being parsed

# NOTE(design): `vEnumOrd` stays the member index everywhere; explicit values only change what `ord` / `int` /
# JSON integers report (enumOrdinal in 05). Values are computed here as in Nim: previous + 1, ascending.
proc parseEnumMember(p: var Parser, members: var seq[string], values: var seq[int], explicit: var bool) =
  let ln = p.cur.line
  let name = p.expect(tokIdent, "Expected enum member").lexeme
  var v = if values.len == 0: 0 else: values[^1] + 1
  if p.cur.kind == tokAssign:
    discard p.advance()
    var neg = false
    if p.cur.kind == tokOp and p.cur.lexeme == "-":
      discard p.advance()
      neg = true
    v = parseInt(p.expect(tokInt, "Expected an integer value after '=' for enum member '" & name & "'").lexeme)
    if neg: v = -v
    if values.len > 0 and v <= values[^1]:
      cfail("ParseError", "Enum values must be in ascending order ('" & name & "' = " & $v & ")", ln, p.file)
    explicit = true
  members.add(name)
  values.add(v)
""")

p.edit("src/07_parser.nim", "enum declaration accepts `= <int>`",
"""  if p.match(tokEnum):
    var members: seq[string]
    if p.match(tokNewline):
      discard p.expect(tokIndent)
      while p.cur.kind notin {tokDedent, tokEof}:
        if p.match(tokNewline): continue
        members.add(p.expect(tokIdent, "Expected enum member").lexeme)
        discard p.match(tokComma)
      discard p.expect(tokDedent)
    else:
      members.add(p.expect(tokIdent, "Expected enum member").lexeme)
      while p.match(tokComma):
        if p.cur.kind == tokNewline: break
        members.add(p.expect(tokIdent).lexeme)
      discard p.match(tokNewline)
    return Stmt(line: ln, kind: skTypeDecl, tdName: name,
                tdBody: TypeNode(line: ln, kind: tnEnum, tnEnumMembers: members))
""",
"""  if p.match(tokEnum):
    var members: seq[string]
    var values: seq[int]
    var explicit = false
    if p.match(tokNewline):
      discard p.expect(tokIndent)
      while p.cur.kind notin {tokDedent, tokEof}:
        if p.match(tokNewline): continue
        p.parseEnumMember(members, values, explicit)
        discard p.match(tokComma)
      discard p.expect(tokDedent)
    else:
      p.parseEnumMember(members, values, explicit)
      while p.match(tokComma):
        if p.cur.kind == tokNewline: break
        p.parseEnumMember(members, values, explicit)
      discard p.match(tokNewline)
    return Stmt(line: ln, kind: skTypeDecl, tdName: name,
                tdBody: TypeNode(line: ln, kind: tnEnum, tnEnumMembers: members,
                                 tnEnumValues: (if explicit: values else: @[])))
""")

# ---------------------------------------------------------------- 11: type declaration
p.edit("src/11_typechecker_stmt.nim", "copy the explicit values into the enum type",
"""      let et = NType(kind: tkEnum, enumName: s.tdName, enumMembers: s.tdBody.tnEnumMembers)
""",
"""      let et = NType(kind: tkEnum, enumName: s.tdName, enumMembers: s.tdBody.tnEnumMembers,
                     enumValues: s.tdBody.tnEnumValues)
""")

# ---------------------------------------------------------------- 05: helpers + JSON integers
p.edit("src/05_values_json.nim", "enumOrdinal / enumIndexOfOrdinal helpers",
"""func hash(v: Val): Hash

func `==`(a, b: Val): bool =
""",
"""func hash(v: Val): Hash

# CONTRACT(05->13): Val.vEnumOrd is the member INDEX; the Nim-visible ordinal (`ord`, `int`, JSON integers) is
# enumOrdinal(type, index), which differs from the index only for enums declared with explicit values.
func enumOrdinal(t: NType, idx: int): int =
  if t.enumValues.len == 0: idx else: t.enumValues[idx]

func enumIndexOfOrdinal(t: NType, o: int): int =
  if t.enumValues.len == 0:
    (if o >= 0 and o < t.enumMembers.len: o else: -1)
  else:
    t.enumValues.find(o)

func `==`(a, b: Val): bool =
""")

p.edit("src/05_values_json.nim", "JSON integer -> enum by ordinal (tree decoder)",
"""      let idx = int(jn.getBiggestInt())
      if idx < 0 or idx >= t.enumMembers.len: rfail("Enum ordinal out of range for " & t.enumName, line)
""",
"""      let idx = t.enumIndexOfOrdinal(int(jn.getBiggestInt()))
      if idx < 0: rfail("Enum ordinal out of range for " & t.enumName, line)
""")

p.edit("src/05_values_json.nim", "JSON integer -> enum by ordinal (fast decoder)",
"""        let idx = int(iv)
        if idx < 0 or idx >= t.enumMembers.len:
""",
"""        let idx = t.enumIndexOfOrdinal(int(iv))
        if idx < 0:
""")

# ---------------------------------------------------------------- 13: ord / int
p.edit("src/13_vm_builtins.nim", "ord(enum) returns the explicit value",
"""        of vkEnum: v.vEnumOrd
        of vkInt: v.vInt
""",
"""        of vkEnum: v.vEnumType.enumOrdinal(v.vEnumOrd)
        of vkInt: v.vInt
""")

p.edit("src/13_vm_builtins.nim", "int(enum) returns the explicit value",
"""      of vkBool: return (true, Val(kind: vkInt, vInt: ord(v.vBool)))
      of vkStr:
        try: return (true, Val(kind: vkInt, vInt: parseInt(v.vStr.strip())))
""",
"""      of vkBool: return (true, Val(kind: vkInt, vInt: ord(v.vBool)))
      of vkEnum: return (true, Val(kind: vkInt, vInt: v.vEnumType.enumOrdinal(v.vEnumOrd)))
      of vkStr:
        try: return (true, Val(kind: vkInt, vInt: parseInt(v.vStr.strip())))
""")

# ---------------------------------------------------------------- docs (R8)
p.edit("ARCHITECTURE.md", "skTypeDecl: explicit enum values",
"""`skTypeDecl` handles enum /
object (with `object of Parent`, inherited fields flattened) / aliases; generic types are stored as templates.
""",
"""`skTypeDecl` handles enum /
object (with `object of Parent`, inherited fields flattened) / aliases; generic types are stored as templates.
Enum members may carry explicit integer values (`tnCat = 3`; later members continue from the previous value, values
must ascend, checked in the parser): `TypeNode.tnEnumValues` -> `NType.enumValues` (empty = ordinal is the index).
`Val.vEnumOrd` always stays the member *index*; only `ord`, `int` and JSON integers use `enumOrdinal` / `enumIndexOfOrdinal` (05).
""")

p.edit("ARCHITECTURE.md", "revision line",
"""(185 tests, check_sync in sync: 242 builtins typed, 248 documented rows)
""",
"""(185 tests, check_sync in sync: 242 builtins typed, 248 documented rows)
rev 43 = enum members with explicit integer values (`tnCat = 3`): `TypeNode.tnEnumValues`, `NType.enumValues`, `enumOrdinal` / `enumIndexOfOrdinal` (05), `ord` / `int` / JSON integers use the value (04, 05, 07, 11, 13), tests n261-n262 (not yet run by the maintainer);
""")

# ---------------------------------------------------------------- tests (R2)
p.new_file("tests/new/n261_enum_values.nash", "explicit enum values: ord, comparison, continuation, inline form",
"""type
  TEN = enum
    tnCat = 3
    tnDog = 4
    tnFox
    tnEel = 10

echo tnCat
echo ord(tnCat)
echo ord(tnDog)
echo ord(tnFox)
echo ord(tnEel)
let lt = tnCat < tnDog
echo lt
type Plain = enum pa, pb, pc
echo ord(pc)
type Inline = enum ia = 5, ib, ic = 9
echo ord(ib)
echo ord(ic)
""")

p.new_file("tests/new/n261_enum_values.expected", "expected output of n261",
"""tnCat
3
4
5
10
true
2
6
9
""")

p.new_file("tests/new/n262_enum_values_not_ascending.nash", "error test: values must ascend",
"""# expect-error: ascending
type
  Bad = enum
    ba = 5
    bb = 3
""")

p.run()
