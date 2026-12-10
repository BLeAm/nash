#!/usr/bin/env python3
"""
Section 21.8 round C1: every read and write of `SeqRef.data` goes through accessors in 05. Refactor only, no behaviour change.
Base: 988d8f5 (branch dev-byte_uint8) + bin-6a, bin-6b, docs-bin6-confirm, bin-6c-recheck-lowered. Rebuild after applying.
Run from the repository root:  python3 tools/patch_bin7a_seq_accessors.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-7a-seq-accessors", title="seq storage behind accessors (21.8 C1)", requires=["bin-6c-recheck-lowered"])

# ---- src/04_types_ast.nim ----
p.edit("src/04_types_ast.nim", "invariant on SeqRef.data 1/1",
r'''    data: seq[Val]
''',
r'''    data: seq[Val]    # INVARIANT: read and written only by the accessors of 05 (`sq*`, `newSeqVal`; 21.8, round C1)
''')


# ---- src/05_values_json.nim ----
p.edit("src/05_values_json.nim", "seq accessors 1/14",
r'''
func `==`(a, b: Val): bool =
''',
r'''
# ---- seq storage accessors (21.8, round C1) ----
# CONTRACT(05->13,14,15,17): `SeqRef.data` is touched only here and in `sqSliceVal` / `sqConcatVal` below; round C2 puts the packed byte mode
# behind these names. The templates expand to the plain field access, so C1 changes neither behaviour nor speed.
template sqLen(s: SeqRef): int = s.data.len
template sqGet(s: SeqRef, i: int): Val = s.data[i]
template sqSet(s: SeqRef, i: int, x: Val) = s.data[i] = x
template sqAdd(s: SeqRef, x: Val) = s.data.add(x)
template sqAddAll(s: SeqRef, xs: seq[Val]) = s.data.add(xs)
template sqPop(s: SeqRef): Val = s.data.pop()
template sqDelete(s: SeqRef, i: int) = s.data.delete(i)
template sqInsert(s: SeqRef, x: Val, i: int) = s.data.insert(x, i)
template sqHas(s: SeqRef, x: Val): bool = x in s.data
template sqSame(a, b: SeqRef): bool = a.data == b.data
# The whole storage as a seq[Val], for operations that need one (sort, reversed, zip, ...): in C2 a packed seq is converted in place first.
# Loops, printing, JSON and byte windows use `sqItems` / `sqGet` / `sqBytes` instead, which stay on the buffer.
template sqElems(s: SeqRef): seq[Val] = s.data
template sqAssign(s: SeqRef, xs: seq[Val]) = s.data = xs

iterator sqItems(s: SeqRef): lent Val =
  for x in s.data: yield x

func newSeqVal(xs: sink seq[Val]): Val {.inline.} = Val(kind: vkSeq, vSeq: SeqRef(data: xs))

# `n` elements from `offset` of a byte seq as a string; the caller checks the bounds.
proc sqBytes(s: SeqRef, offset, n: int): string =
  result = newString(n)
  for i in 0 ..< n: result[i] = char(s.data[offset + i].vInt and 0xFF)

# `-d:nashSizeofVal` prints the element cost of an unpacked seq at start-up (21.8, finding 12).
when defined(nashSizeofVal): echo "sizeof(Val) = ", sizeof(Val), " bytes"

func `==`(a, b: Val): bool =
''')

p.edit("src/05_values_json.nim", "seq accessors 2/14",
r'''    a.vSeq.data == b.vSeq.data
''',
r'''    sqSame(a.vSeq, b.vSeq)
''')

p.edit("src/05_values_json.nim", "seq accessors 3/14",
r'''  of tkSeq: Val(kind: vkSeq, vSeq: SeqRef(data: @[]))
''',
r'''  of tkSeq: newSeqVal(@[])
''')

p.edit("src/05_values_json.nim", "seq accessors 4/14",
r'''    result = v.vSeq.data
''',
r'''    result = sqElems(v.vSeq)
''')

p.edit("src/05_values_json.nim", "seq accessors 5/14",
r'''    var d = newSeqOfCap[Val](v.vSeq.data.len)
    for x in v.vSeq.data: d.add(cloneValueSemantics(x))
    Val(kind: vkSeq, vSeq: SeqRef(data: d))
''',
r'''    var d = newSeqOfCap[Val](sqLen(v.vSeq))
    for x in sqItems(v.vSeq): d.add(cloneValueSemantics(x))
    newSeqVal(d)
''')

p.edit("src/05_values_json.nim", "seq accessors 6/14",
r'''  for x in xs: result.add(cloneValueSemantics(x))

''',
r'''  for x in xs: result.add(cloneValueSemantics(x))

# Slice and concatenation of seq values: new storage, nested containers cloned (value semantics).
proc sqSliceVal(s: SeqRef, lo, hi: int): Val = newSeqVal(cloneElems(s.data[lo .. hi]))
proc sqConcatVal(a, b: SeqRef): Val = newSeqVal(cloneElems(a.data & b.data))

''')

p.edit("src/05_values_json.nim", "seq accessors 7/14",
r'''    "@[" & v.vSeq.data.mapIt(valToStr(it, true)).join(", ") & "]"
''',
r'''    var parts = newSeqOfCap[string](sqLen(v.vSeq))
    for x in sqItems(v.vSeq): parts.add(valToStr(x, true))
    "@[" & parts.join(", ") & "]"
''')

p.edit("src/05_values_json.nim", "seq accessors 8/14",
r'''    let n = v.vSeq.data.len
''',
r'''    let n = sqLen(v.vSeq)
''')

p.edit("src/05_values_json.nim", "seq accessors 9/14",
r'''        writeValJson(buf, v.vSeq.data[i], false, 0)
''',
r'''        writeValJson(buf, sqGet(v.vSeq, i), false, 0)
''')

p.edit("src/05_values_json.nim", "seq accessors 10/14",
r'''        writeValJson(buf, v.vSeq.data[i], true, depth + 1)
''',
r'''        writeValJson(buf, sqGet(v.vSeq, i), true, depth + 1)
''')

p.edit("src/05_values_json.nim", "seq accessors 11/14",
r'''    for item in v.vSeq.data: result.add(valToJsonNode(item))
''',
r'''    for item in sqItems(v.vSeq): result.add(valToJsonNode(item))
''')

p.edit("src/05_values_json.nim", "seq accessors 12/14",
r'''    for elem in jn.items: xs.add(jsonNodeToTypedVal(elem, t.seqElem, line))
    return Val(kind: vkSeq, vSeq: SeqRef(data: xs))
  of tkTable:
''',
r'''    for elem in jn.items: xs.add(jsonNodeToTypedVal(elem, t.seqElem, line))
    return newSeqVal(xs)
  of tkTable:
''')

p.edit("src/05_values_json.nim", "seq accessors 13/14",
r'''      return Val(kind: vkSeq, vSeq: SeqRef(data: xs))
''',
r'''      return newSeqVal(xs)
''')

p.edit("src/05_values_json.nim", "seq accessors 14/14",
r'''    return Val(kind: vkSeq, vSeq: SeqRef(data: xs))
''',
r'''    return newSeqVal(xs)
''')


# ---- src/13_vm_builtins.nim ----
p.edit("src/13_vm_builtins.nim", "use the accessors 1/51",
r'''  Val(kind: vkSeq, vSeq: SeqRef(data: vals))
''',
r'''  newSeqVal(vals)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 2/51",
r'''    for x in v.vSeq.data:
''',
r'''    for x in sqItems(v.vSeq):
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 3/51",
r'''  Val(kind: vkSeq, vSeq: SeqRef(data: items))
''',
r'''  newSeqVal(items)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 4/51",
r'''  result = newString(v.vSeq.data.len)
  for i in 0 ..< result.len: result[i] = char(v.vSeq.data[i].vInt and 0xFF)
''',
r'''  result = sqBytes(v.vSeq, 0, sqLen(v.vSeq))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 5/51",
r'''  let total = (if v.kind == vkStr: v.vStr.len else: v.vSeq.data.len)
  if offset < 0 or offset > total - n:
    rfail("'" & name & "' needs " & $n & " byte(s) at offset " & $offset & ", but the buffer has " & $total & " byte(s)", line, "IndexDefect")
  result = newString(n)
  if v.kind == vkStr:
    for i in 0 ..< n: result[i] = v.vStr[offset + i]
  else:
    for i in 0 ..< n: result[i] = char(v.vSeq.data[offset + i].vInt and 0xFF)
''',
r'''  let total = (if v.kind == vkStr: v.vStr.len else: sqLen(v.vSeq))
  if offset < 0 or offset > total - n:
    rfail("'" & name & "' needs " & $n & " byte(s) at offset " & $offset & ", but the buffer has " & $total & " byte(s)", line, "IndexDefect")
  if v.kind == vkStr:
    result = newString(n)
    for i in 0 ..< n: result[i] = v.vStr[offset + i]
  else:
    result = sqBytes(v.vSeq, offset, n)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 6/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: found.mapIt(Val(kind: vkStr, vStr: it)))))
''',
r'''      return (true, newSeqVal(found.mapIt(Val(kind: vkStr, vStr: it))))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 7/51",
r'''        for x in av(0).vSeq.data: argv.add(x.vStr)
''',
r'''        for x in sqItems(av(0).vSeq): argv.add(x.vStr)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 8/51",
r'''        for x in av(1).vSeq.data: valueOpts.add(x.vStr)
''',
r'''        for x in sqItems(av(1).vSeq): valueOpts.add(x.vStr)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 9/51",
r'''        ("flags", Val(kind: vkSeq, vSeq: SeqRef(data: flagVals))),
        ("rest", Val(kind: vkSeq, vSeq: SeqRef(data: restVals)))])))
''',
r'''        ("flags", newSeqVal(flagVals)),
        ("rest", newSeqVal(restVals))])))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 10/51",
r'''        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cl)))
''',
r'''        return (true, newSeqVal(cl))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 11/51",
r'''        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: kidVals)))
''',
r'''        return (true, newSeqVal(kidVals))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 12/51",
r'''        for x in cssSelectAll(sNode, sSel, false): found.add(Val(kind: vkHtml, vHtml: x))
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: found)))
      of "selectFirst":
''',
r'''        for x in cssSelectAll(sNode, sSel, false): found.add(Val(kind: vkHtml, vHtml: x))
        return (true, newSeqVal(found))
      of "selectFirst":
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 13/51",
r'''        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: tvals)))
''',
r'''        return (true, newSeqVal(tvals))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 14/51",
r'''        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: avals)))
''',
r'''        return (true, newSeqVal(avals))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 15/51",
r'''          tblRows.add(Val(kind: vkSeq, vSeq: SeqRef(data: cellVals)))
      except HtmlError as he:
        rfail(he.msg, line, "ValueError")
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: tblRows)))
''',
r'''          tblRows.add(newSeqVal(cellVals))
      except HtmlError as he:
        rfail(he.msg, line, "ValueError")
      return (true, newSeqVal(tblRows))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 16/51",
r'''        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: found)))
''',
r'''        return (true, newSeqVal(found))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 17/51",
r'''          ("groups", Val(kind: vkSeq, vSeq: SeqRef(data: groups))),
''',
r'''          ("groups", newSeqVal(groups)),
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 18/51",
r'''        for x in av(1).vSeq.data: pargs.add(x.vStr)
''',
r'''        for x in sqItems(av(1).vSeq): pargs.add(x.vStr)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 19/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: ls)))
    of "writeLines":
      let content = av(1).vSeq.data.mapIt(it.vStr).join("\n") & "\n"
''',
r'''      return (true, newSeqVal(ls))
    of "writeLines":
      let content = sqElems(av(1).vSeq).mapIt(it.vStr).join("\n") & "\n"
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 20/51",
r'''        if kind in {pcFile, pcLinkToFile}: fs.add(Val(kind: vkStr, vStr: path))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: fs)))
    of "listDir":
''',
r'''        if kind in {pcFile, pcLinkToFile}: fs.add(Val(kind: vkStr, vStr: path))
      return (true, newSeqVal(fs))
    of "listDir":
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 21/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: entries)))
''',
r'''      return (true, newSeqVal(entries))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 22/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: fs)))
''',
r'''      return (true, newSeqVal(fs))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 23/51",
r'''      try:
        let gp = if pv.kind == vkSeq: globCompilePattern(pv.vSeq.data.mapIt(it.vStr)) else: globCompileCached(pv.vStr)
        ok = globMatchWord(gp, wv.vStr)
''',
r'''      try:
        let gp = if pv.kind == vkSeq: globCompilePattern(sqElems(pv.vSeq).mapIt(it.vStr)) else: globCompileCached(pv.vStr)
        ok = globMatchWord(gp, wv.vStr)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 24/51",
r'''        let gp = if pv.kind == vkSeq: globCompilePattern(pv.vSeq.data.mapIt(it.vStr)) else: globCompileCached(pv.vStr)
        for x in ws.vSeq.data:
''',
r'''        let gp = if pv.kind == vkSeq: globCompilePattern(sqElems(pv.vSeq).mapIt(it.vStr)) else: globCompileCached(pv.vStr)
        for x in sqItems(ws.vSeq):
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 25/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: kept)))
''',
r'''      return (true, newSeqVal(kept))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 26/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: vm.scriptArgs.mapIt(Val(kind: vkStr, vStr: it)))))
''',
r'''      return (true, newSeqVal(vm.scriptArgs.mapIt(Val(kind: vkStr, vStr: it))))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 27/51",
r'''        of vkSeq: v.vSeq.data.len
''',
r'''        of vkSeq: sqLen(v.vSeq)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 28/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: runesAsVals(av(0).vStr))))
''',
r'''      return (true, newSeqVal(runesAsVals(av(0).vStr)))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 29/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: parts.mapIt(Val(kind: vkStr, vStr: it)))))
    of "splitWhitespace":
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: av(0).vStr.splitWhitespace().mapIt(Val(kind: vkStr, vStr: it)))))
''',
r'''      return (true, newSeqVal(parts.mapIt(Val(kind: vkStr, vStr: it))))
    of "splitWhitespace":
      return (true, newSeqVal(av(0).vStr.splitWhitespace().mapIt(Val(kind: vkStr, vStr: it))))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 30/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: parts.mapIt(Val(kind: vkStr, vStr: it)))))
    of "join":
      let sep = if args.len == 2: av(1).vStr else: ""
      return (true, Val(kind: vkStr, vStr: av(0).vSeq.data.mapIt(it.vStr).join(sep)))
''',
r'''      return (true, newSeqVal(parts.mapIt(Val(kind: vkStr, vStr: it))))
    of "join":
      let sep = if args.len == 2: av(1).vStr else: ""
      return (true, Val(kind: vkStr, vStr: sqElems(av(0).vSeq).mapIt(it.vStr).join(sep)))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 31/51",
r'''      for i, x in a.vSeq.data:
        if x == b: return (true, Val(kind: vkInt, vInt: i))
''',
r'''      var i = 0
      for x in sqItems(a.vSeq):
        if x == b: return (true, Val(kind: vkInt, vInt: i))
        inc i
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 32/51",
r'''      return (true, Val(kind: vkBool, vBool: b in a.vSeq.data))
''',
r'''      return (true, Val(kind: vkBool, vBool: sqHas(a.vSeq, b)))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 33/51",
r'''      for x in a.vSeq.data:
''',
r'''      for x in sqItems(a.vSeq):
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 34/51",
r'''        let extra = item.vSeq.data          # a copy: `xs.add(xs)` must not read what it is appending to
        s.vSeq.data.add(extra)
      else: s.vSeq.data.add(item)
''',
r'''        let extra = sqElems(item.vSeq)      # a copy: `xs.add(xs)` must not read what it is appending to
        sqAddAll(s.vSeq, extra)
      else: sqAdd(s.vSeq, item)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 35/51",
r'''      if s.vSeq.data.len == 0: rfail("'pop' on empty seq", line, "IndexDefect")
      return (true, s.vSeq.data.pop())
    of "delete":
      let s = av(0); let idx = av(1).vInt
      if idx < 0 or idx >= s.vSeq.data.len: rfail("'delete' index out of bounds", line, "IndexDefect")
      s.vSeq.data.delete(idx)
''',
r'''      if sqLen(s.vSeq) == 0: rfail("'pop' on empty seq", line, "IndexDefect")
      return (true, sqPop(s.vSeq))
    of "delete":
      let s = av(0); let idx = av(1).vInt
      if idx < 0 or idx >= sqLen(s.vSeq): rfail("'delete' index out of bounds", line, "IndexDefect")
      sqDelete(s.vSeq, idx)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 36/51",
r'''      if idx < 0 or idx > s.vSeq.data.len: rfail("'insert' index out of bounds", line, "IndexDefect")
      s.vSeq.data.insert(item, idx)
      return (true, Val(kind: vkVoid))
    of "deduplicate":
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cloneElems(av(0).vSeq.data.deduplicate()))))
''',
r'''      if idx < 0 or idx > sqLen(s.vSeq): rfail("'insert' index out of bounds", line, "IndexDefect")
      sqInsert(s.vSeq, item, idx)
      return (true, Val(kind: vkVoid))
    of "deduplicate":
      return (true, newSeqVal(cloneElems(sqElems(av(0).vSeq).deduplicate())))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 37/51",
r'''      var cp = rvSrc.vSeq.data
      for i in 0 ..< cp.len div 2: swap(cp[i], cp[cp.len - 1 - i])
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cloneElems(cp))))
''',
r'''      var cp = sqElems(rvSrc.vSeq)
      for i in 0 ..< cp.len div 2: swap(cp[i], cp[cp.len - 1 - i])
      return (true, newSeqVal(cloneElems(cp)))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 38/51",
r'''        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cloneElems(sortItems))))
''',
r'''        return (true, newSeqVal(cloneElems(sortItems)))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 39/51",
r'''        sortSrc.vSeq.data = sortItems
      return (true, Val(kind: vkVoid))
    of "concat":
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cloneElems(av(0).vSeq.data & av(1).vSeq.data))))
    of "zip":
      let a = av(0).vSeq.data; let b = av(1).vSeq.data
''',
r'''        sqAssign(sortSrc.vSeq, sortItems)
      return (true, Val(kind: vkVoid))
    of "concat":
      return (true, sqConcatVal(av(0).vSeq, av(1).vSeq))
    of "zip":
      let a = sqElems(av(0).vSeq); let b = sqElems(av(1).vSeq)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 40/51",
r'''        res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("a", cloneValueSemantics(a[i])), ("b", cloneValueSemantics(b[i]))])))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
    of "map":
''',
r'''        res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("a", cloneValueSemantics(a[i])), ("b", cloneValueSemantics(b[i]))])))
      return (true, newSeqVal(res))
    of "map":
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 41/51",
r'''      var res = newSeqOfCap[Val](msrc.vSeq.data.len)
      for x in msrc.vSeq.data: res.add(vm.callProcVals(fn, @[x]))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
''',
r'''      var res = newSeqOfCap[Val](sqLen(msrc.vSeq))
      for x in sqItems(msrc.vSeq): res.add(vm.callProcVals(fn, @[x]))
      return (true, newSeqVal(res))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 42/51",
r'''      for x in fsrc.vSeq.data:
        if vm.callProcVals(fn, @[x]).vBool: res.add(cloneValueSemantics(x))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
''',
r'''      for x in sqItems(fsrc.vSeq):
        if vm.callProcVals(fn, @[x]).vBool: res.add(cloneValueSemantics(x))
      return (true, newSeqVal(res))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 43/51",
r'''      for x in av(0).vSeq.data: setTab[cloneValueSemantics(x)] = Val(kind: vkBool, vBool: true)
''',
r'''      for x in sqItems(av(0).vSeq): setTab[cloneValueSemantics(x)] = Val(kind: vkBool, vBool: true)
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 44/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: tsRes)))
''',
r'''      return (true, newSeqVal(tsRes))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 45/51",
r'''          i -= step
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
    of "items":
''',
r'''          i -= step
      return (true, newSeqVal(res))
    of "items":
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 46/51",
r'''        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cs)))
''',
r'''        return (true, newSeqVal(cs))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 47/51",
r'''        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: setElems)))
''',
r'''        return (true, newSeqVal(setElems))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 48/51",
r'''        for i, x in t.vSeq.data:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: i)), ("", x)])))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
''',
r'''        var i = 0
        for x in sqItems(t.vSeq):
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: i)), ("", x)])))
          inc i
      return (true, newSeqVal(res))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 49/51",
r'''        for i, x in t.vSeq.data:
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: start + i)), ("", x)])))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
''',
r'''        var i = 0
        for x in sqItems(t.vSeq):
          res.add(Val(kind: vkTuple, vTup: TupRef(fields: @[("", Val(kind: vkInt, vInt: start + i)), ("", x)])))
          inc i
      return (true, newSeqVal(res))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 50/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: ks)))
''',
r'''      return (true, newSeqVal(ks))
''')

p.edit("src/13_vm_builtins.nim", "use the accessors 51/51",
r'''      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: vs)))
''',
r'''      return (true, newSeqVal(vs))
''')


# ---- src/14_vm_eval.nim ----
p.edit("src/14_vm_eval.nim", "use the accessors 1/8",
r'''      return Val(kind: vkSeq, vSeq: SeqRef(
        data: cloneElems(vm.evalExpr(fp, curClosure, e.binLeft).vSeq.data &
                         vm.evalExpr(fp, curClosure, e.binRight).vSeq.data)))
''',
r'''      return sqConcatVal(vm.evalExpr(fp, curClosure, e.binLeft).vSeq,
                         vm.evalExpr(fp, curClosure, e.binRight).vSeq)
''')

p.edit("src/14_vm_eval.nim", "use the accessors 2/8",
r'''        return Val(kind: vkSeq, vSeq: SeqRef(data: xs))
''',
r'''        return newSeqVal(xs)
''')

p.edit("src/14_vm_eval.nim", "use the accessors 3/8",
r'''          of vkSeq: l in r.vSeq.data
''',
r'''          of vkSeq: sqHas(r.vSeq, l)
''')

p.edit("src/14_vm_eval.nim", "use the accessors 4/8",
r'''    Val(kind: vkSeq, vSeq: SeqRef(data: xs))
''',
r'''    newSeqVal(xs)
''')

p.edit("src/14_vm_eval.nim", "use the accessors 5/8",
r'''      let idx = if e.idxFromBack: t.vSeq.data.len - k.vInt else: k.vInt
      if idx < 0 or idx >= t.vSeq.data.len:
        rfail("Seq index " & $idx & " out of bounds (len=" & $t.vSeq.data.len & ")", e.line, "IndexDefect")
      t.vSeq.data[idx]
''',
r'''      let idx = if e.idxFromBack: sqLen(t.vSeq) - k.vInt else: k.vInt
      if idx < 0 or idx >= sqLen(t.vSeq):
        rfail("Seq index " & $idx & " out of bounds (len=" & $sqLen(t.vSeq) & ")", e.line, "IndexDefect")
      sqGet(t.vSeq, idx)
''')

p.edit("src/14_vm_eval.nim", "use the accessors 6/8",
r'''    let totalLen = if t.kind == vkStr: t.vStr.len else: t.vSeq.data.len
''',
r'''    let totalLen = if t.kind == vkStr: t.vStr.len else: sqLen(t.vSeq)
''')

p.edit("src/14_vm_eval.nim", "use the accessors 7/8",
r'''      if lo > hi or totalLen == 0: Val(kind: vkSeq, vSeq: SeqRef(data: @[]))
      else: Val(kind: vkSeq, vSeq: SeqRef(data: cloneElems(t.vSeq.data[lo .. hi])))
''',
r'''      if lo > hi or totalLen == 0: newSeqVal(@[])
      else: sqSliceVal(t.vSeq, lo, hi)
''')

p.edit("src/14_vm_eval.nim", "use the accessors 8/8",
r'''        of vkSeq: t.vSeq.data.len
''',
r'''        of vkSeq: sqLen(t.vSeq)
''')


# ---- src/15_vm_exec.nim ----
p.edit("src/15_vm_exec.nim", "use the accessors 1/7",
r'''    else: Val(kind: vkSeq, vSeq: SeqRef(data: cur.vSeq.data & rhs.vSeq.data))
''',
r'''    else: newSeqVal(sqElems(cur.vSeq) & sqElems(rhs.vSeq))
''')

p.edit("src/15_vm_exec.nim", "use the accessors 2/7",
r'''      let idx = if target.idxFromBack: t.vSeq.data.len - k.vInt else: k.vInt
      if idx < 0 or idx >= t.vSeq.data.len: rfail("Seq index out of bounds", line, "IndexDefect")
      t.vSeq.data[idx] = applyAssignOp(op, t.vSeq.data[idx], rhs)
''',
r'''      let idx = if target.idxFromBack: sqLen(t.vSeq) - k.vInt else: k.vInt
      if idx < 0 or idx >= sqLen(t.vSeq): rfail("Seq index out of bounds", line, "IndexDefect")
      sqSet(t.vSeq, idx, applyAssignOp(op, sqGet(t.vSeq, idx), rhs))
''')

p.edit("src/15_vm_exec.nim", "use the accessors 3/7",
r'''    n = cont.vSeq.data.len
''',
r'''    n = sqLen(cont.vSeq)
''')

p.edit("src/15_vm_exec.nim", "use the accessors 4/7",
r'''      if idx >= cont.vSeq.data.len: break
      if s.forMut == 2: vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
      vm.setSlot(s.forIsGlobal, wbSlot, fp, cont.vSeq.data[idx])
''',
r'''      if idx >= sqLen(cont.vSeq): break
      if s.forMut == 2: vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
      vm.setSlot(s.forIsGlobal, wbSlot, fp, sqGet(cont.vSeq, idx))
''')

p.edit("src/15_vm_exec.nim", "use the accessors 5/7",
r'''        if idx < cont.vSeq.data.len: cont.vSeq.data[idx] = nv
''',
r'''        if idx < sqLen(cont.vSeq): sqSet(cont.vSeq, idx, nv)
''')

p.edit("src/15_vm_exec.nim", "use the accessors 6/7",
r'''      let seqLen = seqRef.data.len
''',
r'''      let seqLen = sqLen(seqRef)
''')

p.edit("src/15_vm_exec.nim", "use the accessors 7/7",
r'''        if idx >= seqLen or idx >= seqRef.data.len: break
        let item = seqRef.data[idx]
''',
r'''        if idx >= seqLen or idx >= sqLen(seqRef): break
        let item = sqGet(seqRef, idx)
''')


# ---- src/17_repl_highlight.nim ----
p.edit("src/17_repl_highlight.nim", "use the accessors 1/1",
r'''    if v.vSeq.data.len == 0: return CBold & "@[]" & CReset
    var items: seq[string]
    for it in v.vSeq.data:
      items.add(valToColorStr(it, true, depth + 1))
    let oneLine = "@[" & items.join(", ") & "]"
    if oneLine.len > 100 and depth < 2 and v.vSeq.data.len > 3:
''',
r'''    if sqLen(v.vSeq) == 0: return CBold & "@[]" & CReset
    var items: seq[string]
    for it in sqItems(v.vSeq):
      items.add(valToColorStr(it, true, depth + 1))
    let oneLine = "@[" & items.join(", ") & "]"
    if oneLine.len > 100 and depth < 2 and sqLen(v.vSeq) > 3:
''')

p.new_file("tests/new/n440_seq_accessors.nash", "seq operations behind the accessors",
r'''# seq operations that go through the storage accessors (21.8 round C1): same output as before the refactor
import json
var xs: seq[int] = @[]
echo xs.len
echo xs
echo 3 in xs
echo xs.find(3)
echo xs[0 ..< 0]
xs.add(3)
xs.add(1)
xs.add(@[4, 1, 5])
echo xs
xs.insert(9)
xs.insert(8, 6)
echo xs
echo xs.pop()
xs.delete(0)
echo xs
echo xs.count(1)
echo xs.find(4)
echo 5 in xs
echo 7 notin xs
echo xs[1 .. 99]
echo xs[^2 .. ^1]
echo xs[3 .. 1]
xs[0] = 7
xs[1] += 10
echo xs
for x in mitems(xs):
  x *= 2
echo xs
echo xs.sorted()
echo xs.reversed()
echo xs.deduplicate()
echo xs.map((x) => x div 2)
echo xs.filter((x) => x > 8)
echo concat(xs, @[1])
echo xs & @[2]
xs &= @[6]
echo xs
for i, x in xs:
  if i < 2:
    echo $i & "=" & $x
var ys = xs
ys.add(100)
echo xs.len
echo ys.len
var s = @[1, 2]
s.add(s)
echo s
echo s == @[1, 2, 1, 2]
echo toJson(s)
echo zip(@[1, 2], @[3, 4, 5]).len
echo @["a", "b"].join("-")
var b: seq[byte] = @[72, 105]
echo b
echo fromBytes(b)
echo b.find(105)
echo toBytes("abc")
''')
p.new_file("tests/new/n440_seq_accessors.expected", "expected output",
r'''0
@[]
false
-1
@[]
@[3, 1, 4, 1, 5]
@[9, 3, 1, 4, 1, 5, 8]
8
@[3, 1, 4, 1, 5]
2
2
true
true
@[1, 4, 1, 5]
@[1, 5]
@[]
@[7, 11, 4, 1, 5]
@[14, 22, 8, 2, 10]
@[2, 8, 10, 14, 22]
@[10, 2, 8, 22, 14]
@[14, 22, 8, 2, 10]
@[7, 11, 4, 1, 5]
@[14, 22, 10]
@[14, 22, 8, 2, 10, 1]
@[14, 22, 8, 2, 10, 2]
@[14, 22, 8, 2, 10, 6]
0=14
1=22
6
7
@[1, 2, 1, 2]
true
[1,2,1,2]
2
a-b
@[72, 105]
Hi
1
@[97, 98, 99]
''')

# ---- ARCHITECTURE.md ----
p.edit("ARCHITECTURE.md", "revision",
r'''**Revision 102** (2026-12-10)''',
r'''**Revision 103** (2026-12-10)''')

p.edit("ARCHITECTURE.md", "history",
r'''test n431.
''',
r'''test n431.
rev 103 = `bin-7a-seq-accessors` (21.8 round C1, NOT yet run by the maintainer): rev 102 confirmed green by the maintainer (361 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); `SeqRef.data` is now reached only through the accessors of 05 (templates `sq*`, iterator `sqItems`, `newSeqVal`, `sqBytes`, `sqSliceVal`, `sqConcatVal`) in 05, 13, 14, 15, 17; no behaviour change; `-d:nashSizeofVal` prints `sizeof(Val)`; memory baseline in 21.8.5; test n440.
''')

p.edit("ARCHITECTURE.md", "last verified state",
r'''Last verified state (rev 100, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 360 passed''',
r'''Last verified state (rev 102, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 361 passed''')

p.edit("ARCHITECTURE.md", "section 5: seq storage",
r'''* `Val` (kind `vk*`): ints/floats/strings/bools plus ref wrappers (`SeqRef`, `TabRef`, `TupRef`, `ObjRef`, …).
''',
r'''* `Val` (kind `vk*`): ints/floats/strings/bools plus ref wrappers (`SeqRef`, `TabRef`, `TupRef`, `ObjRef`, …).
  The elements of a `SeqRef` are reached only through the accessors of 05 (`sqLen`, `sqGet`, `sqSet`, `sqItems`, `sqElems`, ...); build a seq value with
  `newSeqVal(items)`, never with `SeqRef(data: ...)` (section 10, item 17).
''')

p.edit("ARCHITECTURE.md", "invariant 17",
r'''every `(` that does not hold statements exactly as they were.
''',
r'''every `(` that does not hold statements exactly as they were.
17. `SeqRef.data` is touched only by the accessor blocks of 05 (21.8, round C1). New runtime code that reads `.data` of a seq directly would read nothing
   from a packed `seq[byte]` once round C2 exists. Use `sqItems` / `sqGet` / `sqBytes` for loops and windows, `sqElems` only where a `seq[Val]` is needed.
''')

p.edit("ARCHITECTURE.md", "test index",
r'''* n431 (rev 102)''',
r'''* n440 (21.8 round C1, rev 103): seq operations behind the storage accessors (empty seq, slice past the end, add / insert / pop /
  delete, `mitems`, sort / map / filter / concat, self-append, JSON, a `seq[byte]`).
* n431 (rev 102)''')

p.edit("ARCHITECTURE.md", "work board",
r'''C planned; state per round''',
r'''C1 delivered (rev 103), C2 open; state per round''')

p.edit("ARCHITECTURE.md", "decision log",
r'''| (rev 98, section 21.8) Typed JSON:''',
r'''| (rev 103, section 21.8) The seq accessors of round C1 are templates that expand to the plain `data` access | a refactor must not change behaviour, copies or speed; C2 replaces the bodies | Do not read C1 as the final API shape: C2 turns the templates that differ per mode into procs |
| (rev 98, section 21.8) Typed JSON:''')

p.edit("ARCHITECTURE.md", "C1 notes and baseline",
r'''#### 21.8.6 What the three rounds do and do not give''',
r'''**C1 as delivered (rev 103).** Accessor block before `func ==` in 05: templates `sqLen`, `sqGet`, `sqSet`, `sqAdd`, `sqAddAll`, `sqPop`, `sqDelete`, `sqInsert`, `sqHas`, `sqSame`, `sqElems`, `sqAssign`; iterator `sqItems`; `newSeqVal`; `sqBytes` (used by `valToBytes` and `binWindow`). After `cloneElems`: `sqSliceVal`, `sqConcatVal`. No `.vSeq.data` / `SeqRef(data: ...)` is left outside these blocks in 04, 05, 13, 14, 15, 17; the maintainer's `grep -rnE "vSeq|SeqRef" src/ nash.nim` showed no other file. `vSeq.shared` and reference comparison of `vSeq` stay direct (they do not read elements).

**Baseline before C1** (maintainer, `-d:danger`, `/usr/bin/time -v`; script `let b = readBytes("/tmp/big.bin")` + `echo b.len`, file of 10485760 random bytes): maximum RSS 260232 KB (about 25 bytes per input byte), user 0.08 s, system 0.11 s, elapsed 0.19 s, 64202 minor page faults. `sizeof(Val)`: not yet reported (`nim c -d:danger -d:nashSizeofVal ...`, then run any script).

**Notes for C2.**
* `sqGet` is a template over `data[i]`; in packed mode it has to build a `Val`, so it becomes an inline proc. `sqItems` then has to yield a built value: check that `lent Val` still compiles, or return `Val`.
* I5 lists `&` and `add` as common operations, but two sites still go through `sqElems` (which would unpack): `&=` in `applyAssignOp` (15) and the append branch of `add(seq, seq)` (13, together with `sqAddAll`). Give them their own accessors.
* `sqSliceVal`, `sqConcatVal`, `sqSame`, `sqHas` need a packed path and must also work when only one side is packed. `cloneDeep` (05) builds its copy with `newSeqVal`: keep a packed source packed.
* `bytesToVal` (13) is still the one-`Val`-per-byte producer.

#### 21.8.6 What the three rounds do and do not give''')

p.edit("ARCHITECTURE.md", "status board",
r'''| C1 | `bin-7a-seq-accessors` | open (next) | none new | 21.8.5; baseline memory numbers are part of the hand-off |''',
r'''| C1 | `bin-7a-seq-accessors` | delivered (rev 103, base `988d8f5` + `bin-6c-recheck-lowered`), NOT yet run | n440 | 21.8.5 (notes and baseline); rev 102 confirmed green first: 361 passed, 0 failed, 0 skipped |''')

p.run()
