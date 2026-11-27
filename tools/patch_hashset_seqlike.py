#!/usr/bin/env python3
"""
Follow-up to patch "hashset": sets behave like sequences where it makes sense.

  toSeq(s)                       seq[T] with the elements (a COPY: changing it does not change the set)
  s.add(x)                       same as incl (mutates the set)
  s.pop()                        removes and returns the most recently added element
  s.map(f)  s.filter(f)          HashSet[R] / HashSet[T]  (a new set; the original is not changed)
  s.any(f)  s.all(f)  s.foldl(init, f)
  and the REPL (highlighting, completion, :help) now knows the set names (the lists in 16 were hand-written).

Run from the repository root:  python3 tools/patch_hashset_seqlike.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("hashset-seqlike",
          title="sets: toSeq, add, pop, map/filter/any/all/foldl + REPL name lists",
          requires=["hashset"])

p.edit('src/05_values_json.nim', 'elemsOf helper',
"""proc newSetVal(data: OrderedTable[Val, Val]): Val =
""",
"""# The elements of a seq or a set as a seq (always a fresh seq for a set; callers must not mutate it).
proc elemsOf(v: Val): seq[Val] =
  if v.kind == vkTable:
    for k in v.vTab.data.keys: result.add(k)
  else:
    result = v.vSeq.data

proc newSetVal(data: OrderedTable[Val, Val]): Val =
""")

p.edit('src/08_typechecker_core.nim', 'isSeqLike / elemOf',
"""proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
""",
"""# seq[T] and HashSet[T] share the read-only builtins (map, filter, any, all, foldl)
proc isSeqLike(t: NType): bool =
  t.kind == tkSeq or (t.kind == tkTable and t.tabIsSet)

proc elemOf(t: NType): NType =
  if t.kind == tkSeq: t.seqElem else: t.tabKey

proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
""")

p.edit('src/09_typechecker_builtins.nim', 'add on sets',
"""    if t0.kind == tkJson and sameType(t1, tJson): return (true, tVoid)
    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'add' on immutable seq; declare with 'var'", line, tc.curFile)
""",
"""    if t0.kind == tkJson and sameType(t1, tJson): return (true, tVoid)
    if t0.kind == tkTable and t0.tabIsSet and sameType(t0.tabKey, t1):
      if not tc.isMutableLVal(args[0]):
        cfail("TypeError", "Cannot call 'add' on immutable set; declare with 'var'", line, tc.curFile)
      return (true, tVoid)
    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'add' on immutable seq; declare with 'var'", line, tc.curFile)
""")

p.edit('src/09_typechecker_builtins.nim', 'pop on sets',
"""    if not tc.isMutableLVal(args[0]) or t0.kind != tkSeq:
      cfail("TypeError", "'pop' requires mutable seq[T]", line, tc.curFile)
    return (true, t0.seqElem)
""",
"""    if t0.kind == tkTable and t0.tabIsSet and tc.isMutableLVal(args[0]): return (true, t0.tabKey)
    if not tc.isMutableLVal(args[0]) or t0.kind != tkSeq:
      cfail("TypeError", "'pop' requires mutable seq[T] or HashSet[T]", line, tc.curFile)
    return (true, t0.seqElem)
""")

p.edit('src/09_typechecker_builtins.nim', 'map/filter/any/all/foldl accept sets',
"""  of "map":
    reqCount(2, 2)
    let t0 = argT(0); let fn = argT(1)
    if t0.kind != tkSeq or fn.kind != tkProc or fn.procParams.len != 1 or
       not sameType(t0.seqElem, fn.procParams[0].typ):
      cfail("TypeError", "'map' requires (seq[T], proc(x: T): R)", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: fn.procRet))
  of "filter":
    reqCount(2, 2)
    let t0 = argT(0); let fn = argT(1)
    if t0.kind != tkSeq or fn.kind != tkProc or fn.procParams.len != 1 or
       not sameType(t0.seqElem, fn.procParams[0].typ) or not sameType(fn.procRet, tBool):
      cfail("TypeError", "'filter' requires (seq[T], proc(x: T): bool)", line, tc.curFile)
    return (true, t0)
  of "any", "all":
    reqCount(2, 2)
    let t0 = argT(0); let fn = argT(1)
    if t0.kind != tkSeq or fn.kind != tkProc or fn.procParams.len != 1 or
       not sameType(t0.seqElem, fn.procParams[0].typ) or not sameType(fn.procRet, tBool):
      cfail("TypeError", "'" & name & "' requires (seq[T], proc(x: T): bool)", line, tc.curFile)
    return (true, tBool)
  of "foldl":
    reqCount(3, 3)
    let t0 = argT(0); let initT = argT(1); let fn = argT(2)
    if t0.kind != tkSeq or fn.kind != tkProc or fn.procParams.len != 2 or
       not sameType(fn.procParams[0].typ, initT) or not sameType(fn.procParams[1].typ, t0.seqElem) or
       not sameType(fn.procRet, initT):
      cfail("TypeError", "'foldl' requires (seq[T], init: R, proc(acc: R, x: T): R)", line, tc.curFile)
    return (true, initT)
""",
"""  of "map":
    reqCount(2, 2)
    let t0 = argT(0); let fn = argT(1)
    if not isSeqLike(t0) or fn.kind != tkProc or fn.procParams.len != 1 or
       not sameType(elemOf(t0), fn.procParams[0].typ):
      cfail("TypeError", "'map' requires (seq[T], proc(x: T): R) or (HashSet[T], proc(x: T): R)", line, tc.curFile)
    if t0.kind == tkTable:
      if not setElemOk(fn.procRet):
        cfail("TypeError", "'map' on a set must return int, string, bool, enum, float or tuple, got '" & $fn.procRet & "'",
              line, tc.curFile)
      return (true, newSetType(fn.procRet))
    return (true, NType(kind: tkSeq, seqElem: fn.procRet))
  of "filter":
    reqCount(2, 2)
    let t0 = argT(0); let fn = argT(1)
    if not isSeqLike(t0) or fn.kind != tkProc or fn.procParams.len != 1 or
       not sameType(elemOf(t0), fn.procParams[0].typ) or not sameType(fn.procRet, tBool):
      cfail("TypeError", "'filter' requires (seq[T], proc(x: T): bool) or (HashSet[T], proc(x: T): bool)", line, tc.curFile)
    return (true, t0)
  of "any", "all":
    reqCount(2, 2)
    let t0 = argT(0); let fn = argT(1)
    if not isSeqLike(t0) or fn.kind != tkProc or fn.procParams.len != 1 or
       not sameType(elemOf(t0), fn.procParams[0].typ) or not sameType(fn.procRet, tBool):
      cfail("TypeError", "'" & name & "' requires (seq[T], proc(x: T): bool) or (HashSet[T], proc(x: T): bool)", line, tc.curFile)
    return (true, tBool)
  of "foldl":
    reqCount(3, 3)
    let t0 = argT(0); let initT = argT(1); let fn = argT(2)
    if not isSeqLike(t0) or fn.kind != tkProc or fn.procParams.len != 2 or
       not sameType(fn.procParams[0].typ, initT) or not sameType(fn.procParams[1].typ, elemOf(t0)) or
       not sameType(fn.procRet, initT):
      cfail("TypeError", "'foldl' requires (seq[T] or HashSet[T], init: R, proc(acc: R, x: T): R)", line, tc.curFile)
    return (true, initT)
""")

p.edit('src/09_typechecker_builtins.nim', 'toSeq',
"""      cfail("TypeError", "'card' requires a HashSet[T], got '" & $t0 & "'", line, tc.curFile)
    return (true, tInt)
""",
"""      cfail("TypeError", "'card' requires a HashSet[T], got '" & $t0 & "'", line, tc.curFile)
    return (true, tInt)
  of "toSeq":
    reqCount(1, 1)
    let t0 = argT(0)
    if not isSeqLike(t0):
      cfail("TypeError", "'toSeq' requires a HashSet[T] or seq[T], got '" & $t0 & "'", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: elemOf(t0)))
""")

p.edit('src/13_vm_builtins.nim', 'add on sets',
"""      if s.kind == vkJson: s.vJson.add(item.vJson)
      else: s.vSeq.data.add(item)
""",
"""      if s.kind == vkJson: s.vJson.add(item.vJson)
      elif s.kind == vkTable: s.vTab.data[item] = Val(kind: vkBool, vBool: true)
      else: s.vSeq.data.add(item)
""")

p.edit('src/13_vm_builtins.nim', 'pop on sets',
"""    of "pop":
      let s = av(0)
      if s.vSeq.data.len == 0:""",
"""    of "pop":
      let s = av(0)
      if s.kind == vkTable:
        if s.vTab.data.len == 0: rfail("'pop' on empty set", line, "IndexDefect")
        var lastKey: Val
        for k in s.vTab.data.keys: lastKey = k
        s.vTab.data.del(lastKey)
        return (true, lastKey)
      if s.vSeq.data.len == 0:""")

p.edit('src/13_vm_builtins.nim', 'map/filter/any/all/foldl accept sets',
"""    of "map":
      let xs = av(0).vSeq.data; let fn = av(1).vProc
      var res = newSeqOfCap[Val](xs.len)
      for x in xs: res.add(vm.callProcVals(fn, @[x]))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
    of "filter":
      let xs = av(0).vSeq.data; let fn = av(1).vProc
      var res: seq[Val]
      for x in xs:
        if vm.callProcVals(fn, @[x]).vBool: res.add(cloneValueSemantics(x))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
    of "any":
      let xs = av(0).vSeq.data; let fn = av(1).vProc
      for x in xs:
        if vm.callProcVals(fn, @[x]).vBool: return (true, Val(kind: vkBool, vBool: true))
      return (true, Val(kind: vkBool, vBool: false))
    of "all":
      let xs = av(0).vSeq.data; let fn = av(1).vProc
      for x in xs:
        if not vm.callProcVals(fn, @[x]).vBool: return (true, Val(kind: vkBool, vBool: false))
      return (true, Val(kind: vkBool, vBool: true))
    of "foldl":
      let xs = av(0).vSeq.data; var acc = av(1); let fn = av(2).vProc
      for x in xs: acc = vm.callProcVals(fn, @[acc, x])
      return (true, acc)
""",
"""    of "map":
      let msrc = av(0); let fn = av(1).vProc
      if msrc.kind == vkTable:
        var mtab = initOrderedTable[Val, Val]()
        for x in elemsOf(msrc): mtab[vm.callProcVals(fn, @[x])] = Val(kind: vkBool, vBool: true)
        return (true, newSetVal(mtab))
      var res = newSeqOfCap[Val](msrc.vSeq.data.len)
      for x in msrc.vSeq.data: res.add(vm.callProcVals(fn, @[x]))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
    of "filter":
      let fsrc = av(0); let fn = av(1).vProc
      if fsrc.kind == vkTable:
        var ftab = initOrderedTable[Val, Val]()
        for x in elemsOf(fsrc):
          if vm.callProcVals(fn, @[x]).vBool: ftab[x] = Val(kind: vkBool, vBool: true)
        return (true, newSetVal(ftab))
      var res: seq[Val]
      for x in fsrc.vSeq.data:
        if vm.callProcVals(fn, @[x]).vBool: res.add(cloneValueSemantics(x))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: res)))
    of "any":
      let xs = elemsOf(av(0)); let fn = av(1).vProc
      for x in xs:
        if vm.callProcVals(fn, @[x]).vBool: return (true, Val(kind: vkBool, vBool: true))
      return (true, Val(kind: vkBool, vBool: false))
    of "all":
      let xs = elemsOf(av(0)); let fn = av(1).vProc
      for x in xs:
        if not vm.callProcVals(fn, @[x]).vBool: return (true, Val(kind: vkBool, vBool: false))
      return (true, Val(kind: vkBool, vBool: true))
    of "foldl":
      let xs = elemsOf(av(0)); var acc = av(1); let fn = av(2).vProc
      for x in xs: acc = vm.callProcVals(fn, @[acc, x])
      return (true, acc)
""")

p.edit('src/13_vm_builtins.nim', 'toSeq',
"""    of "card":
      return (true, Val(kind: vkInt, vInt: av(0).vTab.data.len))
""",
"""    of "card":
      return (true, Val(kind: vkInt, vInt: av(0).vTab.data.len))
    of "toSeq":
      var tsRes: seq[Val]
      for x in elemsOf(av(0)): tsRes.add(cloneValueSemantics(x))
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: tsRes)))
""")

p.edit('src/16_runner_docs.nim', 'docs row toSeq',
"""  BuiltinDoc(name: "card", sig: "card(s: HashSet[T]): int", category: "Set", desc: "Number of elements (same as len)."),
""",
"""  BuiltinDoc(name: "card", sig: "card(s: HashSet[T]): int", category: "Set", desc: "Number of elements (same as len)."),
  BuiltinDoc(name: "toSeq", sig: "toSeq(s: HashSet[T]): seq[T]", category: "Set", desc: "The elements as a new seq (a copy: changing it does not change the set). Also accepts a seq. add, pop, map, filter, any, all and foldl work on sets too: add = incl, pop removes the newest element, map/filter return a new set."),
""")

p.edit('src/16_runner_docs.nim', 'REPL type names',
"""    "JsonNode", "Regex", "Process"
  ]""",
"""    "JsonNode", "Regex", "Process", "HashSet", "OrderedSet", "set"
  ]""")

p.edit('src/16_runner_docs.nim', 'REPL builtin names',
"""    "isNil", "newRef", "deref"
  ]""",
"""    "isNil", "newRef", "deref",
    "initHashSet", "initOrderedSet", "toHashSet", "toOrderedSet", "toSeq", "incl", "excl", "containsOrIncl",
    "missingOrExcl", "card", "union", "intersection", "difference", "symmetricDifference", "disjoint",
    "isSubset", "isStrictSubset"
  ]""")

p.edit('src/19_completion.nim', 'set methods',
""""items", "clear", "toJson", "toJsonPretty"]""",
""""items", "toSeq", "add", "pop", "del", "map", "filter", "any", "all", "foldl", "clear", "toJson",
                "toJsonPretty"]""")

p.new_file("tests/new/n90_set_seqlike.nash", "sets: add, toSeq, map, filter, any, all, foldl, pop, del",
"""var s = toHashSet(@[1, 2, 3, 4])
s.add(5)
s.add(2)
echo s
echo toSeq(s)
let sq = s.map((x: int) => x * x)
echo sq
echo s.filter((x: int) => x mod 2 == 0)
echo s.any((x: int) => x > 4)
echo s.all((x: int) => x > 1)
echo s.foldl(0, (acc: int, x: int) => acc + x)
echo s.pop()
echo s
let names = s.map((x: int) => $x)
echo names
s.del(1)
echo s
var copy = toSeq(s)
copy.add(99)
echo s
echo copy
""")
p.new_file("tests/new/n90_set_seqlike.expected", "expected output",
"""{1, 2, 3, 4, 5}
@[1, 2, 3, 4, 5]
{1, 4, 9, 16, 25}
{2, 4}
true
false
15
5
{1, 2, 3, 4}
{"1", "2", "3", "4"}
{2, 3, 4}
{2, 3, 4}
@[2, 3, 4, 99]
""")
p.new_file("tests/new/n91_err_toseq.nash", "error: toSeq of an int",
"""# expect-error: 'toSeq' requires
echo toSeq(5)
""")

p.run()
