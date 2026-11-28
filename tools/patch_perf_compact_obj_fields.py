#!/usr/bin/env python3
"""
Object fields as a compact insertion-ordered list (FieldMap) instead of one OrderedTable[string, Val] per instance.

An OrderedTable pre-allocates a bucket array (tens of slots of 56 bytes: ~1-2 KB) for EVERY object, and the
constructor call additionally built a second temporary table. Objects have few fields, so a linear list is
smaller and usually faster. The table-like API used by the code base is kept ([], []=, hasKey, in, del,
getOrDefault, pairs, len), iteration order is still insertion order, so printing/JSON/equality are unchanged
and case objects (fields added/removed when the discriminant changes) keep working.
Requires perf-release-frame-regs only for the chained doc rows.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-compact-obj-fields",
          title="ObjRef.fields: FieldMap (small ordered list) instead of OrderedTable",
          requires=["perf-release-frame-regs"])

# ---------------------------------------------------------------- 04: type + API
p.edit("src/04_types_ast.nim", "FieldEntry/FieldMap types, ObjRef.fields uses FieldMap",
r"""  ObjRef = ref object
    typ: NType
    fields: OrderedTable[string, Val]
    shared: bool
""",
r"""  # NOTE(design): object fields are a small insertion-ordered list (FieldMap), not a hash table: an OrderedTable
  # costs kilobytes per instance, objects have few fields, and the order is the declaration order.
  FieldEntry = object
    key: string
    val: Val

  FieldMap = object
    items: seq[FieldEntry]

  ObjRef = ref object
    typ: NType
    fields: FieldMap
    shared: bool
""")

p.edit("src/04_types_ast.nim", "FieldMap procs (table-like API)",
r"""proc `$`(t: NType): string =
  if t.isNil: return "void"
""",
r"""# ---- FieldMap: insertion-ordered (name -> Val) list with the table-like API the code base uses ----
proc initFieldMap(cap: int = 0): FieldMap =
  result.items = newSeqOfCap[FieldEntry](cap)

proc findField(m: FieldMap, key: string): int {.inline.} =
  for i in 0 ..< m.items.len:
    if m.items[i].key == key: return i
  -1

proc len(m: FieldMap): int {.inline.} = m.items.len

proc hasKey(m: FieldMap, key: string): bool {.inline.} = m.findField(key) >= 0

proc contains(m: FieldMap, key: string): bool {.inline.} = m.findField(key) >= 0

proc `[]`(m: FieldMap, key: string): Val =
  let i = m.findField(key)
  if i < 0: raise newException(KeyError, "key not found: " & key)
  m.items[i].val

proc `[]=`(m: var FieldMap, key: string, v: Val) =
  let i = m.findField(key)
  if i >= 0: m.items[i].val = v
  else: m.items.add(FieldEntry(key: key, val: v))

proc del(m: var FieldMap, key: string) =
  let i = m.findField(key)
  if i >= 0: m.items.delete(i)

proc getOrDefault(m: FieldMap, key: string, def: Val): Val =
  let i = m.findField(key)
  if i >= 0: m.items[i].val else: def

iterator pairs(m: FieldMap): (string, Val) =
  for e in m.items: yield (e.key, e.val)

proc `$`(t: NType): string =
  if t.isNil: return "void"
""")

# ---------------------------------------------------------------- 05: construction sites
p.edit("src/05_values_json.nim", "defaultVal: FieldMap",
r"""  of tkObject:
    var tab = initOrderedTable[string, Val]()
    var activeTag = ""
    if t.discName.len > 0:
      let dv = defaultVal(t.discType)
""",
r"""  of tkObject:
    var tab = initFieldMap(t.objFields.len)
    var activeTag = ""
    if t.discName.len > 0:
      let dv = defaultVal(t.discType)
""")

p.edit("src/05_values_json.nim", "cloneDeep: FieldMap",
r"""    var tab = initOrderedTable[string, Val]()
    for k, val in v.vObj.fields: tab[k] = cloneValueSemantics(val)
""",
r"""    var tab = initFieldMap(v.vObj.fields.len)
    for k, val in v.vObj.fields: tab[k] = cloneValueSemantics(val)
""")

p.edit("src/05_values_json.nim", "jsonNodeToTypedVal: FieldMap",
r"""    var objTab = initOrderedTable[string, Val]()
""",
r"""    var objTab = initFieldMap(t.objFields.len)
""")

# ---------------------------------------------------------------- 12: exception objects
p.edit("src/12_vm_core.nim", "makeExcVal: FieldMap",
r"""  var tab = initOrderedTable[string, Val]()
  for fd in t.objFields: tab[fd.name] = defaultVal(fd.typ)
""",
r"""  var tab = initFieldMap(t.objFields.len)
  for fd in t.objFields: tab[fd.name] = defaultVal(fd.typ)
""")

# ---------------------------------------------------------------- 14: object construction
p.edit("src/14_vm_eval.nim", "object construction: provided args as FieldMap",
r"""        var provided = initOrderedTable[string, Val]()
""",
r"""        var provided = initFieldMap(e.callNamed.len + 1)
""")

p.edit("src/14_vm_eval.nim", "object construction: result FieldMap",
r"""        var objTab = initOrderedTable[string, Val]()
        for fd in ot.objFields:
""",
r"""        var objTab = initFieldMap(ot.objFields.len)
        for fd in ot.objFields:
""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n93_object_fields.nash", "objects: construct, copy, assign, compare, print, many instances",
r"""type
  Meta = object
    id: int
    name: string
    tags: seq[int]

var a = Meta(id: 1, name: "a")
echo a
var b = a
b.id = 2
b.name = "b"
b.tags.add(7)
b.id += 5
echo a
echo b
var c = a
echo a == c
c.name = "x"
echo a == c
var m = Meta(name: "z", id: 9)
echo m
echo m.id + 1
echo m.name & "!"
var items: seq[Meta] = @[]
for i in 0 ..< 3:
  items.add(Meta(id: i, name: "n" & $i))
echo items.len
echo items[2]
echo items[1].name
""")

p.new_file("tests/new/n93_object_fields.expected", "expected output of n93 (hand computed)",
"""Meta(id: 1, name: "a", tags: @[])
Meta(id: 1, name: "a", tags: @[])
Meta(id: 7, name: "b", tags: @[7])
true
false
Meta(id: 9, name: "z", tags: @[])
10
z!
3
Meta(id: 2, name: "n2", tags: @[])
n1
""")

# ---------------------------------------------------------------- docs (R8)
p.edit("ARCHITECTURE.md", "section 5: FieldMap",
r"""* `Token` (06): `kind`, `lexeme`, `line`.""",
r"""* Object fields (`ObjRef.fields`) are a `FieldMap` (04): an insertion-ordered list of (name, value) entries with the table-like API
  the code already used (`[]`, `[]=`, `hasKey`, `in`, `del`, `getOrDefault`, `pairs`, `len`) and a linear lookup. It replaced an
  `OrderedTable`, which cost kilobytes per instance. Order = declaration order; case objects add/delete entries when the
  discriminant changes. Create one with `initFieldMap(capacity)`, never with `initOrderedTable`.
* `Token` (06): `kind`, `lexeme`, `line`.""")

p.edit("ARCHITECTURE.md", "decision log row",
r"""so memory was never returned |
""",
r"""so memory was never returned |
| Object fields are a `FieldMap` (ordered list), not an `OrderedTable` | a table allocated ~1-2 KB per instance (plus a temporary one per constructor call); objects have few fields |
""")

p.edit("ARCHITECTURE.md", "test index",
r"""n92 frame release.""",
r"""n92 frame release, n93 object fields.""")

p.run()
