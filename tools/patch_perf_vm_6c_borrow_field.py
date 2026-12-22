#!/usr/bin/env python3
"""
perf-vm-6c-borrow-field (roadmap 27, R6c): `obj.field` and `xs[i].field` are read and assigned in place, without a
temporary Val that holds a reference to the object (each drop of such a reference feeds the ORC cycle collector).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-vm-6c-borrow-field", title="borrow object fields in place",
          requires=["docs-perf-vm-r6a-result"])

# base commit seen by the author: 9dd7597 (branch perf-vm), R6a reverted

p.edit("src/13_vm_builtins.nim", "borrowField",
"""proc strOperand(vm: VM, fp: int, curClosure: ProcRef, e: Expr): ptr Val =
""",
"""# 27 R6c: the same borrow (INVARIANT 1-3) for object fields. `{.cursor.}` = no reference count change.
proc objOperand(vm: VM, fp: int, curClosure: ProcRef, e: Expr): ptr Val =
  ## The object Val named by `obj` or `xs[i]` (`obj`, `xs` plain variables, pure index). nil = not borrowable.
  if strReadVar(e):
    let p = vm.strReadSlot(fp, e)
    if p[].kind == vkObject: return p
  elif e.kind == ekIndex and strReadVar(e.idxTarget) and vm.strReadSlot(fp, e.idxTarget)[].kind == vkSeq and
       strReadPureInt(e.idxExpr):
    let k = vm.evalExpr(fp, curClosure, e.idxExpr).vInt
    let xs {.cursor.} = vm.strReadSlot(fp, e.idxTarget)[].vSeq
    let i = if e.idxFromBack: sqLen(xs) - k else: k
    if not xs.isPacked and i >= 0 and i < xs.data.len and xs.data[i].kind == vkObject: return addr xs.data[i]
  return nil

proc borrowField(vm: VM, fp: int, curClosure: ProcRef, e: Expr): ptr Val =
  ## The stored Val of the field named by the `ekDot` node `e`. nil = take the general path, which reports every error
  ## and handles case objects and the `name` of an exception.
  let o = vm.objOperand(fp, curClosure, e.dotTarget)
  if o.isNil or o[].vObj.typ.discName.len != 0: return nil
  let i = o[].vObj.fields.findField(e.dotField)
  if i < 0: return nil
  return addr o[].vObj.fields.items[i].val

proc strOperand(vm: VM, fp: int, curClosure: ProcRef, e: Expr): ptr Val =
""")

p.edit("src/13_vm_builtins.nim", "strOperand: field of xs[i] too",
"""  elif e.kind == ekDot and strReadVar(e.dotTarget):
    let o = vm.strReadSlot(fp, e.dotTarget)
    # variant objects keep the general path: it checks that the field is active
    if o[].kind == vkObject and o[].vObj.typ.discName.len == 0 and o[].vObj.fields.hasKey(e.dotField):
      let i = o[].vObj.fields.findField(e.dotField)
      if o[].vObj.fields.items[i].val.kind == vkStr: return addr o[].vObj.fields.items[i].val
""",
"""  elif e.kind == ekDot:
    let p = vm.borrowField(fp, curClosure, e)
    if not p.isNil and p[].kind == vkStr: return p
""")

p.edit("src/14_vm_eval.nim", "field read in place",
"""      if not p.isNil: return Val(kind: vkInt, vInt: p[].vStr.len)
    let t = vm.evalExpr(fp, curClosure, e.dotTarget)
""",
"""      if not p.isNil: return Val(kind: vkInt, vInt: p[].vStr.len)
    let f = vm.borrowField(fp, curClosure, e)
    if not f.isNil: return f[]            # a copy of the field, as before
    let t = vm.evalExpr(fp, curClosure, e.dotTarget)
""")

p.edit("src/15_vm_exec.nim", "field assignment in place",
"""  of ekDot:
    let t = vm.evalExpr(fp, curClosure, target.dotTarget)
    let fname = target.dotField
    case t.kind
    of vkTuple:
      for i in 0 ..< t.vTup.fields.len:
        if t.vTup.fields[i].name == fname:
          t.vTup.fields[i].val = applyAssignOp(op, t.vTup.fields[i].val, rhs)
""",
"""  of ekDot:
    let f = vm.borrowField(fp, curClosure, target)
    if not f.isNil:
      # a separate local: the result must not be built in the slot it is read from
      let nv = applyAssignOp(op, f[], rhs)
      f[] = nv
      return
    let t = vm.evalExpr(fp, curClosure, target.dotTarget)
    let fname = target.dotField
    case t.kind
    of vkTuple:
      for i in 0 ..< t.vTup.fields.len:
        if t.vTup.fields[i].name == fname:
          t.vTup.fields[i].val = applyAssignOp(op, t.vTup.fields[i].val, rhs)
""")

# ---- tests ----

p.new_file("tests/new/n719_borrow_field.nash", "fields of obj and xs[i], value and ref objects",
"""type Item = object
  qty: int
  name: string
  tags: seq[string]

type Node = ref object
  n: int

var one = Item(qty: 1, name: "solo")
one.qty += 2
echo one.qty, " ", one.name.len

proc run() =
  var items: seq[Item] = @[]
  for i in 0 ..< 3:
    items.add(Item(qty: i, name: "item"))
  var total = 0
  for i in 0 ..< items.len:
    items[i].qty += 1
    total += items[i].qty * items[i].name.len
  echo total
  var dup = items
  dup[0].qty = 50
  dup[0].name = "changed"
  echo items[0].qty, " ", items[0].name, " ", dup[0].qty, " ", dup[0].name
  items[^1].qty -= 1
  items[^1].tags.add("x")
  echo items[^1].qty, " ", items[2].tags.len, " ", items[1].name[0], " ", items[1].name[1 .. 2]
  var names = items[0].tags
  names.add("y")
  echo names.len, " ", items[0].tags.len

run()

var a = Node(n: 1)
var nodes: seq[Node] = @[a, a]
nodes[0].n += 4
echo a.n, " ", nodes[1].n
""")

p.new_file("tests/new/n719_borrow_field.expected", "expected output",
"""3 4
24
1 item 50 changed
2 1 i te
1 0
5 5
""")

p.new_file("tests/new/n720_borrow_field_variant.nash", "case objects keep the general path",
"""type Kind = enum
  kA, kB

type Shape = object
  id: int
  case kind: Kind
  of kA:
    a: int
  of kB:
    b: string

var xs: seq[Shape] = @[Shape(id: 1, kind: kA, a: 5), Shape(id: 2, kind: kB, b: "bee")]
xs[0].a += 1
echo xs[0].id, " ", xs[0].a
echo xs[1].id, " ", xs[1].b, " ", xs[1].b.len
xs[0].kind = kB
xs[0].b = "new"
echo xs[0].b
""")

p.new_file("tests/new/n720_borrow_field_variant.expected", "expected output",
"""1 6
2 bee 3
new
""")

p.new_file("tests/new/n721_borrow_field_bounds.nash", "index out of bounds still reported",
"""# expect-error: out of bounds
type Item = object
  qty: int

var items: seq[Item] = @[Item(qty: 1)]
var i = 3
echo items[i].qty
""")

# ---- docs (R8) ----

p.edit("ARCHITECTURE.md", "revision", "**Revision 191** (2026-12-23).", "**Revision 192** (2026-12-23).")

p.edit("ARCHITECTURE.md", "section 5: borrowed fields",
"""`rawPairs`/`findRaw` work on the interned pointers (equality, clone). Every key must come from `internField` (`[]=` does it).
""",
"""`rawPairs`/`findRaw` work on the interned pointers (equality, clone). Every key must come from `internField` (`[]=` does it).
  `borrowField` (13) reads and assigns `obj.field` / `xs[i].field` in place; its contract is the string borrow's (INVARIANT 1-3).
""")

p.edit("docs/roadmaps/27-perf-vm.md", "status row",
"""| R6b | design only (27.13) | removes the key from `FieldEntry`; needs the maintainer's yes |
""",
"""| R6b | design only (27.13) | removes the key from `FieldEntry`; needs the maintainer's yes |
| R6c | delivered, not measured | `perf-vm-6c-borrow-field` (27.14); tests n719-n721 |
""")

p.edit("docs/roadmaps/27-perf-vm.md", "27.14",
"""## 27.13 R6b design""",
"""## 27.14 R6c: what the `objects` profile showed, the design, the plan

**Measured** (maintainer, `-g` non-PGO build, about 1K samples, so rough; symbols summed):
`evalExpr` 16%, cycle collector (`rememberCycle`, `rttiTrace`, `scanBlack`, `eqtrace`) 16%, value copy / destroy / sink /
wasMoved 13%, lookup and hashing by name at most 10%, `memcmp` 4% (caller unknown). `sizeof(Val)` = 24.

**Findings.**
* The collector is reached from `assignLVal`, `tryAssignInt` / `evalInt` and `items.add` (call graph).
* Likely cause (from the code, not proven by the profile): `xs[i].field` builds a temporary `Val` that references the object.
* `xs[i].name.len` copied the string: `strOperand` borrowed only `obj.field` of a plain `obj`.
* R6b would save about 5-6 MB of 60 MB on `objects` (calculated): not worth its size now.

**Design.** `objOperand` / `borrowField` (13) return a pointer to the stored field for `obj.field` and `xs[i].field`
(plain variables, pure int index). Used by the field read (14), the field assignment (15) and `strOperand` (13).
Everything else (case object, captured variable, deeper target, missing field, bad index) takes the old path.

**Plan.** 1. Apply, run the tests. 2. `bench.py --compare` against the reference build without R6c. 3. Keep it if
`objects` is at least 10% faster and no case is more than 5% slower; else revert and record it here.
Later, one patch each and only with profile evidence: `add` on a plain variable without the temporary `Val`; object
construction (14) without the temporary `provided` map and the `internField` lookup per field.

## 27.13 R6b design""")

p.edit("docs/TESTING.md", "test index",
"""* n713-n715 (""",
"""* n719-n721 (`perf-vm-6c-borrow-field`): field reads and assignments on `obj` and `xs[i]`, value copies and `ref object`
  aliases; case objects (general path); index out of bounds.
* n713-n715 (""")

p.edit("docs/HISTORY.md", "rev 192",
"""and reverted; R6b design in 27.13.
""",
"""and reverted; R6b design in 27.13.
- **Rev 192** (2026-12-23) `perf-vm-6c-borrow-field` (roadmap 27 R6c, base `9dd7597`; NOT yet run by the maintainer):
  profile findings, design and plan in 27.14; `obj.field` / `xs[i].field` are read and assigned in place (13, 14, 15).
  No behaviour change intended; tests n719-n721.
""")

p.run()
