#!/usr/bin/env python3
"""
perf-vm-6a-field-hint (roadmap 27, round R6, step 1): the checker puts the position and the interned name of an object
field on the `ekDot` node; the VM compares one pointer instead of searching the FieldMap by name.
The position is only a HINT: a mismatch falls back to the search by name, so no behaviour changes.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-vm-6a-field-hint", title="field index hint from the checker (R6 step 1)")

# base commit seen by the author: 9dd7597 (branch perf-vm)

p.edit("src/04_types_ast.nim", "Expr: dotKey / dotIdx",
"""      dotTarget: Expr
      dotField: string
""",
"""      dotTarget: Expr
      dotField: string
      dotKey: cstring       # object field: its interned name (internField), set by the checker (10); nil = no hint
      dotIdx: int           # position of the field in `objFields`: a HINT, `findHinted` verifies it against dotKey
""")

p.edit("src/04_types_ast.nim", "findHinted",
"""proc rawVal(m: FieldMap, i: int): Val {.inline.} = m.items[i].val
""",
"""proc rawVal(m: FieldMap, i: int): Val {.inline.} = m.items[i].val

# Lookup with the checker's hint (27.5 R6). An instance with another layout (case object, no hint) is searched by name.
proc findHinted(m: FieldMap, key: cstring, hint: int, name: string): int {.inline.} =
  if hint < m.items.len and cast[pointer](m.items[hint].key) == cast[pointer](key): return hint
  m.findField(name)
""")

p.edit("src/10_typechecker_expr.nim", "set the hint on a field access",
"""      for f in tt.objFields:
        if f.name == e.dotField: e.typ = f.typ; return e.typ
      cfail("TypeError", "Object '" """,
"""      for i, f in tt.objFields:
        if f.name == e.dotField:
          e.dotIdx = i
          e.dotKey = internField(f.name)
          e.typ = f.typ
          return e.typ
      cfail("TypeError", "Object '" """)

p.edit("src/13_vm_builtins.nim", "borrowed string field uses the hint",
"""    if o[].kind == vkObject and o[].vObj.typ.discName.len == 0 and o[].vObj.fields.hasKey(e.dotField):
      let i = o[].vObj.fields.findField(e.dotField)
      if o[].vObj.fields.items[i].val.kind == vkStr: return addr o[].vObj.fields.items[i].val
""",
"""    if o[].kind == vkObject and o[].vObj.typ.discName.len == 0:
      let i = o[].vObj.fields.findHinted(e.dotKey, e.dotIdx, e.dotField)
      if i >= 0 and o[].vObj.fields.items[i].val.kind == vkStr: return addr o[].vObj.fields.items[i].val
""")

p.edit("src/14_vm_eval.nim", "field read uses the hint",
"""        return Val(kind: vkStr, vStr: ot.objName)
      t.vObj.fields[e.dotField]
""",
"""        return Val(kind: vkStr, vStr: ot.objName)
      let i = t.vObj.fields.findHinted(e.dotKey, e.dotIdx, e.dotField)
      if i >= 0: t.vObj.fields.rawVal(i)
      else: t.vObj.fields[e.dotField]     # raises the same KeyError as before
""")

p.edit("src/15_vm_exec.nim", "field assignment uses the hint",
"""        t.vObj.fields[fname] = applyAssignOp(op, t.vObj.fields[fname], rhs)
    else: discard
""",
"""        let i = t.vObj.fields.findHinted(target.dotKey, target.dotIdx, fname)
        if i >= 0:
          # a separate local: the result must not be built in the slot it is read from
          let nv = applyAssignOp(op, t.vObj.fields.items[i].val, rhs)
          t.vObj.fields.items[i].val = nv
        else:
          t.vObj.fields[fname] = applyAssignOp(op, t.vObj.fields[fname], rhs)
    else: discard
""")

# ---- tests ----

p.new_file("tests/new/n716_field_hint.nash", "reads and writes of object fields",
"""type Item = object
  name: string
  count: int
  tags: seq[string]

var items: seq[Item]
for i in 0 ..< 3:
  items.add(Item(name: "n" & $i, count: i))

var total = 0
for i in 0 ..< items.len:
  items[i].count += 10
  items[i].name &= "!"
  items[i].tags.add("t")
  total += items[i].count
echo total
for it in items:
  echo it.name, " ", it.name.len, " ", it.count, " ", it.tags.len

var a = items[0]
var b = a
b.count = 99
echo a.count, " ", b.count
""")

p.new_file("tests/new/n716_field_hint.expected", "expected output",
"""33
n0! 3 10 1
n1! 3 11 1
n2! 3 12 1
10 99
""")

p.new_file("tests/new/n717_field_hint_variant.nash", "layouts that differ from the declared order",
"""type Kind = enum
  kA, kB

type Shape = object
  id: int
  case kind: Kind
  of kA:
    a: int
  of kB:
    b: string
    c: int

var x = Shape(id: 1, kind: kA, a: 5)
var y = Shape(id: 2, kind: kB, b: "bee", c: 7)
x.a += 1
y.c += 1
echo x.id, " ", x.a
echo y.id, " ", y.b, " ", y.b.len, " ", y.c

x.kind = kB
x.b = "new"
x.c = 3
echo x.id, " ", x.b, " ", x.c
x.kind = kA
x.a = 4
echo x.id, " ", x.a
""")

p.new_file("tests/new/n717_field_hint_variant.expected", "expected output",
"""1 6
2 bee 3 8
1 new 3
1 4
""")

p.new_file("tests/new/n718_field_hint_inherit.nash", "inherited fields and exception msg",
"""type Animal = object
  name: string
  legs: int

type Dog = object of Animal
  trick: string

var d = Dog(name: "rex", legs: 4, trick: "sit")
d.legs -= 1
echo d.name, " ", d.legs, " ", d.trick

try:
  raise newException(ValueError, "boom")
except ValueError as e:
  echo e.msg, " ", e.msg.len
""")

p.new_file("tests/new/n718_field_hint_inherit.expected", "expected output",
"""rex 3 sit
boom 4
""")

# ---- docs (R8) ----

p.edit("ARCHITECTURE.md", "revision", "**Revision 190** (2026-12-23).", "**Revision 191** (2026-12-23).")

p.edit("ARCHITECTURE.md", "section 5: the hint",
"""`rawPairs`/`findRaw` work on the interned pointers (equality, clone). Every key must come from `internField` (`[]=` does it).
""",
"""`rawPairs`/`findRaw` work on the interned pointers (equality, clone). Every key must come from `internField` (`[]=` does it).
  An `ekDot` that reads or writes an object field carries `dotKey` / `dotIdx` from the checker (10); `findHinted` (04) uses the
  position only when the key there matches, else it searches by name (case objects change their layout).
""")

p.edit("docs/roadmaps/27-perf-vm.md", "status board row",
"""| R5 | closed, kept | 27.12; `ExecSig` itself is unchanged |
""",
"""| R5 | closed, kept | 27.12; `ExecSig` itself is unchanged |
| R6a | delivered, not measured | `perf-vm-6a-field-hint`: position hint on `ekDot`, keys stay in the entries; tests n716-n718 |
| R6b | design only (27.13) | removes the key from `FieldEntry`; needs the maintainer's yes |

## 27.13 R6b design: entries without a key (not implemented)

Goal: a smaller `FieldEntry` (RSS of `objects`). R6a alone saves no memory.

* Layout: every instance holds one slot per field of `typ.objFields`, in that order. Names are read from the type.
  `FieldMap` then is a `seq[Val]`, and the checker's index is exact.
* Case objects: inactive fields keep their slot as `vkVoid`. `$`, `==`, JSON output, clone and field access decide
  visibility from the discriminant (`isStaticFieldActive`), not from the presence of an entry. A switch resets slots.
* Inheritance: parent fields are already flattened first, so an index of the parent type is valid for a child.
* Exceptions: `msg` always has its slot (empty string when not given).
* To verify first: every `ObjRef` has a `typ` whose `objFields` lists all of its fields (`FileStream` in 08, the `times`
  types in 04b, exception values made in 12).
* Cost: a case object with large variants gets bigger; every user of `pairs` / `rawPairs` / `del` changes.
* Size: the entry shrinks by the 8 byte key. With `sizeof(Val)` = 24 (F3, computed, not measured) that is 32 -> 24
  bytes per field. Measure `sizeof(Val)` (`-d:nashSizeofVal`) before deciding.
""")

p.edit("docs/TESTING.md", "test index",
"""* n713-n715 (""",
"""* n716-n718 (`perf-vm-6a-field-hint`): object field reads, writes and borrowed strings; case objects whose layout differs
  from the declared order (also after a discriminant switch); inherited fields and `msg` of an exception.
* n713-n715 (""")

p.edit("docs/HISTORY.md", "rev 191",
"""`tools/perf_probe.sh` now keeps the PGO test log.
""",
"""`tools/perf_probe.sh` now keeps the PGO test log.
- **Rev 191** (2026-12-23) `perf-vm-6a-field-hint` (roadmap 27 R6, step 1; base `9dd7597`; NOT yet run by the maintainer):
  `ekDot` carries the checker's field position and interned name (`dotIdx` / `dotKey`), verified at run time. No behaviour
  change; tests n716-n718. R6b (entries without a key) is a design in 27.13.
""")

p.run()
