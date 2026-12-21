#!/usr/bin/env python3
"""add(var string, string) appends in place; index/target evaluated once. Test n703. Also fixes literal \\n left in three docs."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-add-inplace", title="in-place string add", requires=["str-add-fix"])

p.edit("src/05_values_json.nim", "append to a string element",
'''proc sqAdd(s: SeqRef, x: Val) =''',
'''# Appends to the string element `i` in place; the caller checks the bounds. A string element means the seq is unpacked.
proc sqStrAdd(s: SeqRef, i: int, piece: string) =
  sqUnpack(s)
  s.data[i].vStr.add(piece)

proc sqAdd(s: SeqRef, x: Val) =''')

p.edit("src/04_types_ast.nim", "append to a string field",
'''proc del(m: var FieldMap, key: string) =''',
'''proc strAdd(m: var FieldMap, key: string, piece: string) =
  let i = m.findField(key)
  if i < 0: raise newException(KeyError, "key not found: " & key)
  m.items[i].val.vStr.add(piece)

proc del(m: var FieldMap, key: string) =''')

p.edit("src/12_vm_core.nim", "forward declaration",
'''proc assignLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, op: string, rhs: Val, line: int)
''',
'''proc assignLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, op: string, rhs: Val, line: int)
proc appendStrLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, piece: string, line: int)
''')

p.edit("src/13_vm_builtins.nim", "call the in-place append",
'''        # NOTE(perf): copies the string on every append; `assignLVal` has no string `+=`. In-place append needs 14.
        let piece = av(1).vStr          # first: the argument may assign the target
        vm.assignLVal(fp, curClosure, args[0], "=", Val(kind: vkStr, vStr: av(0).vStr & piece), line)''',
'''        let piece = av(1).vStr          # first: the argument may assign the target
        vm.appendStrLVal(fp, curClosure, args[0], piece, line)''')

p.edit("src/15_vm_exec.nim", "appendStrLVal",
'''# `for <vars> in myIterator(args): body`''',
'''# `target.add(piece)` on a string: appends to the stored string, so the cost does not grow with its length.
# INVARIANT: the operands of `target` are evaluated once, and the whole string is never read out as a `Val`.
# CONTRACT(13->15): the storage cases mirror `assignLVal`; a new assignable form needs a case in both.
proc appendStrLVal(vm: VM, fp: int, curClosure: ProcRef, target: Expr, piece: string, line: int) =
  case target.kind
  of ekIdent:
    case target.vaKind
    of vaLocal: vm.regs[fp + target.vaSlot].vStr.add(piece)
    of vaGlobal: vm.globals[target.vaSlot].vStr.add(piece)
    of vaOuterLocal:
      var frameIdx = -1
      for i in countdown(vm.frames.len - 1, 0):
        if vm.frames[i].procId == target.vaOwnerProc:
          frameIdx = vm.frames[i].fp + target.vaSlot
          break
      let saved = not curClosure.isNil and target.vaOwnerProc in curClosure.savedFrames
      if frameIdx >= 0:
        vm.regs[frameIdx].vStr.add(piece)
        # the closure's snapshot follows the live variable, as an `=` does (a copy, only in this case)
        if saved: curClosure.savedFrames[target.vaOwnerProc][target.vaSlot] = vm.regs[frameIdx]
      elif saved:
        curClosure.savedFrames[target.vaOwnerProc][target.vaSlot].vStr.add(piece)
      else:
        rfail("Cannot assign outer local '" & target.identName & "'", line)
    else:
      rfail("Invalid assignment target", line)

  of ekIndex:
    let t = vm.evalExpr(fp, curClosure, target.idxTarget)
    let k = vm.evalExpr(fp, curClosure, target.idxExpr)
    case t.kind
    of vkSeq:
      let idx = if target.idxFromBack: sqLen(t.vSeq) - k.vInt else: k.vInt
      if idx < 0 or idx >= sqLen(t.vSeq):
        rfail("Seq index " & $idx & " out of bounds (len=" & $sqLen(t.vSeq) & ")", line, "IndexDefect")
      sqStrAdd(t.vSeq, idx, piece)
    of vkTable:
      if not t.vTab.data.hasKey(k):
        rfail("Key '" & valToStr(k) & "' not found in Table", line, "KeyError")
      t.vTab.data[k].vStr.add(piece)
    of vkTuple:
      t.vTup.fields[k.vInt].val.vStr.add(piece)
    of vkVoid:
      rfail("nil dereference: cannot index nil", line, "NilAccessDefect")
    else:
      rfail("Invalid assignment target", line)

  of ekDot:
    let t = vm.evalExpr(fp, curClosure, target.dotTarget)
    let fname = target.dotField
    case t.kind
    of vkTuple:
      for i in 0 ..< t.vTup.fields.len:
        if t.vTup.fields[i].name == fname:
          t.vTup.fields[i].val.vStr.add(piece)
          break
    of vkObject:
      let ot = t.vObj.typ
      if ot.discName.len > 0:
        let activeTag = discTagOf(t.vObj.fields[ot.discName])
        for fd in ot.objFields:
          if fd.name == fname and not isStaticFieldActive(ot, activeTag, fd):
            rfail("Cannot assign inactive variant field '" & fname & "'", line)
      t.vObj.fields.strAdd(fname, piece)
    of vkVoid:
      rfail("nil dereference: cannot write '." & fname & "' of nil", line, "NilAccessDefect")
    else:
      rfail("Invalid assignment target", line)

  else:
    rfail("Invalid assignment target", line)

# `for <vars> in myIterator(args): body`''')

p.new_file("tests/new/n703_str_add_inplace.nash", "test n703", '''var calls = 0
proc pick(): int =
  calls += 1
  return 0
var xs = @["a", "b"]
xs[pick()].add("1")
echo xs[0]
echo calls
xs[^1].add("2")
echo xs[1]
var ys = xs
ys[0].add("!")
echo xs[0]
echo ys[0]
var t = {"k": "v"}
var u = t
t["k"].add("w")
echo t["k"]
echo u["k"]
var pr = (name: "n", id: 1)
var q = pr
pr.name.add("m")
echo pr.name
echo q.name
proc outer() =
  var s = "o"
  proc inner() =
    s.add("i")
  inner()
  inner()
  echo s
outer()
var g = "g"
proc touch() =
  g.add("!")
touch()
echo g
var n = "ab"
for i in 0 ..< 3:
  n.add(n)
echo n.len
''')
p.new_file("tests/new/n703_str_add_inplace.expected", "expected n703", "a1\n1\nb2\na1\na1!\nvw\nv\nnm\nn\noii\ng!\n16\n")

# the str-add patches wrote a literal backslash-n instead of a line break in three places
p.edit("docs/HISTORY.md", "line break", "No change in `src/`.\\n* **Rev 176**", "No change in `src/`.\n* **Rev 176**")
p.edit("docs/TESTING.md", "line break", "and a non-string item.\\n* n670-n679", "and a non-string item.\n* n703 (`str-add-inplace`; expected output written by hand, not yet run): in-place `add` on elements, table values, tuple fields, captured and global variables; the index is evaluated once.\n* n670-n679")
p.edit("docs/roadmaps/26-perf-string-read.md", "status",
       "findings in 26.3 |\\n| add | delivered, not run | n700-n702 | `add(var string, string)`; check that `str_append` scales x2 |",
       "findings in 26.3 |\n| add | in place: delivered, not run | n700-n703 | `add(var string, string)` (green at 614 before the in-place change); check that `str_append` scales x2 |")
p.edit("ARCHITECTURE.md", "revision", "**Revision 177** (2026-12-21).", "**Revision 178** (2026-12-21).")
last = "Correct but still copies; in-place append is open."
p.edit("docs/HISTORY.md", "history", last,
       last + "\n* **Rev 178**, `str-add-inplace` (NOT yet run by the maintainer): string `add` appends in place (`appendStrLVal`, 15) and evaluates the target's operands once; test n703. Fixes literal `\\\\n` in HISTORY, TESTING and roadmap 26.")

p.run()
