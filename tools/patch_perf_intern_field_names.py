#!/usr/bin/env python3
"""
Object field names are interned: every distinct name is stored once for the whole run and a FieldEntry holds only a
pointer to it, instead of a private heap copy of the name in EVERY object instance.

Per object this removes one small heap allocation per field and 8 bytes per entry (FieldEntry: 16-byte string -> 8-byte
cstring). The public FieldMap API still takes and yields `string`; two internal helpers (`rawPairs`, `findRaw`/`rawVal`)
let clone and equality work on the interned pointers without creating strings.

Interned names are allocated once and never freed (bounded by the number of distinct field names in the program).
Because every key is interned, two keys are equal iff their pointers are equal (used by findRaw).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-intern-field-names",
          title="FieldMap keys are interned (shared) names",
          requires=["perf-compact-obj-fields"])

p.edit("src/04_types_ast.nim", "FieldEntry.key is an interned cstring",
r"""  FieldEntry = object
    key: string
    val: Val
""",
r"""  FieldEntry = object
    key: cstring     # interned (see internField): one shared, never-freed copy per distinct field name
    val: Val
""")

p.edit("src/04_types_ast.nim", "intern table + string/raw key helpers",
r"""proc initFieldMap(cap: int = 0): FieldMap =
  result.items = newSeqOfCap[FieldEntry](cap)

proc findField(m: FieldMap, key: string): int {.inline.} =
  for i in 0 ..< m.items.len:
    if m.items[i].key == key: return i
  -1
""",
r"""var fieldNameTab = initTable[string, cstring]()

# INVARIANT: every FieldEntry.key comes from internField, so equal names have equal pointers.
proc internField(key: string): cstring =
  {.cast(gcsafe).}:
    result = fieldNameTab.getOrDefault(key, nil)
    if result.isNil:
      let buf = alloc0(key.len + 1)
      if key.len > 0: copyMem(buf, unsafeAddr key[0], key.len)
      result = cast[cstring](buf)
      fieldNameTab[key] = result

proc keyEq(c: cstring, s: string): bool {.inline.} =
  if s.len == 0: return c[0] == '\0'
  equalMem(cast[pointer](c), unsafeAddr s[0], s.len) and c[s.len] == '\0'

proc initFieldMap(cap: int = 0): FieldMap =
  result.items = newSeqOfCap[FieldEntry](cap)

proc findField(m: FieldMap, key: string): int {.inline.} =
  for i in 0 ..< m.items.len:
    if keyEq(m.items[i].key, key): return i
  -1

# raw access on interned keys (no string creation): used by clone and equality
proc findRaw(m: FieldMap, key: cstring): int {.inline.} =
  for i in 0 ..< m.items.len:
    if cast[pointer](m.items[i].key) == cast[pointer](key): return i
  -1

proc rawVal(m: FieldMap, i: int): Val {.inline.} = m.items[i].val

proc rawAdd(m: var FieldMap, key: cstring, v: Val) {.inline.} =
  m.items.add(FieldEntry(key: key, val: v))

iterator rawPairs(m: FieldMap): (cstring, Val) =
  for e in m.items: yield (e.key, e.val)
""")

p.edit("src/04_types_ast.nim", "[]= interns a new key",
r"""  else: m.items.add(FieldEntry(key: key, val: v))
""",
r"""  else: m.items.add(FieldEntry(key: internField(key), val: v))
""")

p.edit("src/04_types_ast.nim", "pairs yields strings",
r"""  for e in m.items: yield (e.key, e.val)

proc `$`(t: NType): string =""",
r"""  for e in m.items: yield ($e.key, e.val)

proc `$`(t: NType): string =""")

p.edit("src/05_values_json.nim", "equality on interned keys",
r"""    for k, v in a.vObj.fields:
      if k notin b.vObj.fields or b.vObj.fields[k] != v: return false
""",
r"""    for k, v in a.vObj.fields.rawPairs:
      let j = b.vObj.fields.findRaw(k)
      if j < 0 or b.vObj.fields.rawVal(j) != v: return false
""")

p.edit("src/05_values_json.nim", "clone on interned keys",
r"""    for k, val in v.vObj.fields: tab[k] = cloneValueSemantics(val)
""",
r"""    for k, val in v.vObj.fields.rawPairs: tab.rawAdd(k, cloneValueSemantics(val))
""")

p.new_file("tests/new/n97_object_field_names.nash", "same field names in several types, nested objects, copies",
r"""type
  P = object
    x: int
    name: string
  Q = object
    name: string
    x: int
  R = object
    inner: P
    n: int

var p = P(x: 1, name: "a")
var q = Q(name: "b", x: 2)
echo p
echo q
var p2 = p
echo p == p2
p2.x = 5
echo p == p2
echo p2.name
echo p.x
var r = R(inner: P(x: 7, name: "deep"), n: 3)
var r2 = r
echo r == r2
r2.inner.name = "other"
echo r == r2
echo r.inner.name
echo r2.inner.name
echo r.n
var all: seq[Q] = @[]
for i in 0 ..< 4:
  all.add(Q(name: "q" & $i, x: i * 2))
echo all[3].name
echo all[3].x
echo all[0] == all[1]
""")

p.new_file("tests/new/n97_object_field_names.expected", "expected output of n97 (hand computed)",
"""P(x: 1, name: "a")
Q(name: "b", x: 2)
true
false
a
1
true
false
deep
other
3
q3
6
false
""")

p.edit("ARCHITECTURE.md", "section 5: interned keys",
r"""Create one with `initFieldMap(capacity)`, never with `initOrderedTable`.""",
r"""Create one with `initFieldMap(capacity)`, never with `initOrderedTable`. Entry keys are interned (`internField`, 04): one shared,
  never-freed copy per distinct field name, so an entry holds a pointer instead of its own string; the API still takes/yields `string`,
  `rawPairs`/`findRaw` work on the interned pointers (equality, clone). Every key must come from `internField` (`[]=` does it).""")

p.edit("ARCHITECTURE.md", "decision log row",
r"""removes the per-call `argVals` allocation |
""",
r"""removes the per-call `argVals` allocation |
| `FieldMap` keys are interned (shared) names | every object instance used to own a heap copy of each of its field names |
""")

p.edit("ARCHITECTURE.md", "test index",
r"""n96 nested call arguments.""",
r"""n96 nested call arguments, n97 object field names.""")

p.run()
