#!/usr/bin/env python3
"""
Sets: HashSet[T], OrderedSet[T] and set[T] (one implementation: all three names are the same type).

Run from the repository root:  python3 tools/patch_hashset.py --dry-run   then without the flag.

Design (R9: flags, not new enum members): a set is a TABLE with a flag. NType(kind: tkTable) gets
`tabIsSet` (tabVal is tBool and unused); TabRef gets `isSet`. Elements are the keys of the OrderedTable, so
iteration order is the insertion order (deterministic output). Everything that already works on tables
(`len`, `in`, `for x in s`, `clear`, `del`, value semantics / clone) works on sets for free; only what is
different needs code: printing `{1, 2}`, the set literal `{1, 2}`, the builtins, the operators, `s[k]` (rejected).

  types     HashSet[T] / OrderedSet[T] / set[T]         T: int, string, bool, enum, float, tuple
  literals  {1, 2, 3}   (no colon = set; `{}` stays an empty Table)   initHashSet[T]()   toHashSet(xs)
  builtins  incl excl contains containsOrIncl missingOrExcl len card items union intersection
            difference symmetricDifference disjoint isSubset isStrictSubset
  operators a + b (union)  a * b (intersection)  a - b (difference)  a <= b  a < b  a >= b  a > b  == !=  in notin
            (lowered to the builtins above by the type checker, so the VM needs no operator code)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("hashset",
          title="set[T] / HashSet[T] / OrderedSet[T]: types, literals, builtins, operators",
          requires=[])

# base commit seen by the author: not given (sources taken from the packed code.txt of 2026-11-27, ARCHITECTURE rev 6)

# ================================================================ 04 types / AST
p.edit("src/04_types_ast.nim", "NType: set flag on tkTable",
"""    of tkTable:
      tabKey: NType
      tabVal: NType
""",
"""    of tkTable:
      tabKey: NType
      tabVal: NType
      tabIsSet: bool              # HashSet[T] / set[T]: tabKey is the element type, tabVal is tBool (unused)
""")

p.edit("src/04_types_ast.nim", "TabRef: set flag",
"""  TabRef = ref object
    data: OrderedTable[Val, Val]
    shared: bool
""",
"""  TabRef = ref object
    data: OrderedTable[Val, Val]
    shared: bool
    isSet: bool                   # a set: the keys are the elements, every value is `true`
""")

p.edit("src/04_types_ast.nim", "type display",
"""  of tkTable: result = "Table[" & $t.tabKey & ", " & $t.tabVal & "]"
""",
"""  of tkTable:
    if t.tabIsSet: result = "HashSet[" & $t.tabKey & "]"
    else: result = "Table[" & $t.tabKey & ", " & $t.tabVal & "]"
""")

# ================================================================ 05 values
p.edit("src/05_values_json.nim", "hash tuples (sets of tuples)",
"""  of vkEnum: hash(v.vEnumType.enumName) !& hash(v.vEnumOrd)
  else: Hash(0)
""",
"""  of vkEnum: hash(v.vEnumType.enumName) !& hash(v.vEnumOrd)
  of vkTuple:
    var th: Hash = 0
    for f in v.vTup.fields: th = th !& hash(f.val)
    !$th
  else: Hash(0)
""")

p.edit("src/05_values_json.nim", "default value of a set type keeps the flag",
"""  of tkTable: Val(kind: vkTable, vTab: TabRef(data: initOrderedTable[Val, Val]()))
""",
"""  of tkTable: Val(kind: vkTable, vTab: TabRef(data: initOrderedTable[Val, Val](), isSet: t.tabIsSet))
""")

p.edit("src/05_values_json.nim", "newSetVal helper",
"""proc refType(t: NType): NType =
""",
"""proc newSetVal(data: OrderedTable[Val, Val]): Val =
  Val(kind: vkTable, vTab: TabRef(data: data, isSet: true))

proc refType(t: NType): NType =
""")

p.edit("src/05_values_json.nim", "cloneDeep keeps the set flag",
"""    Val(kind: vkTable, vTab: TabRef(data: t))
""",
"""    Val(kind: vkTable, vTab: TabRef(data: t, isSet: v.vTab.isSet))
""")

p.edit("src/05_values_json.nim", "valToStr prints sets as {1, 2}",
"""  of vkTable:
    if v.vTab.data.len == 0: return "{:}"
""",
"""  of vkTable:
    if v.vTab.isSet:
      var elems: seq[string]
      for k in v.vTab.data.keys: elems.add(valToStr(k, true))
      return "{" & elems.join(", ") & "}"
    if v.vTab.data.len == 0: return "{:}"
""")

p.edit("src/05_values_json.nim", "toJson of a set is an array",
"""  of vkTable:
    result = newJObject()
    for k, val in v.vTab.data:
      result[valToStr(k)] = valToJsonNode(val)
""",
"""  of vkTable:
    if v.vTab.isSet:
      result = newJArray()
      for k in v.vTab.data.keys: result.add(valToJsonNode(k))
    else:
      result = newJObject()
      for k, val in v.vTab.data:
        result[valToStr(k)] = valToJsonNode(val)
""")

# ================================================================ 06 lexer lists
p.edit("src/06_lexer.nim", "type names for the REPL lists",
"""  @["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "seq", "Table", "ref"]
""",
"""  @["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "seq", "Table", "ref",
    "HashSet", "OrderedSet", "set"]
""")

# ================================================================ 07 parser: set literal {a, b}
p.edit("src/07_parser.nim", "set literal {a, b, c}",
"""    while true:
      let k = p.parseExpr()
      discard p.expect(tokColon, "Expected ':' in Table literal {key: val}")
""",
"""    while true:
      let k = p.parseExpr()
      if pairs.len == 0 and p.cur.kind in {tokComma, tokRBrace}:
        # set literal {a, b, c}: an ekTableLit whose values are nil (the elements are the keys)
        pairs.add((k, Expr(nil)))
        while p.match(tokComma):
          if p.cur.kind == tokRBrace: break
          pairs.add((p.parseExpr(), Expr(nil)))
        break
      discard p.expect(tokColon, "Expected ':' in Table literal {key: val}")
""")

# ================================================================ 08 typechecker core
p.edit("src/08_typechecker_core.nim", "sameType: sets and tables are different types",
"""  of tkTable: sameType(a.tabKey, b.tabKey) and sameType(a.tabVal, b.tabVal)
""",
"""  of tkTable: a.tabIsSet == b.tabIsSet and sameType(a.tabKey, b.tabKey) and sameType(a.tabVal, b.tabVal)
""")

p.edit("src/08_typechecker_core.nim", "set type constructor + element check; HashSet[T] / OrderedSet[T] / set[T] in resolveType",
"""proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
""",
"""proc newSetType(elem: NType): NType =
  NType(kind: tkTable, tabKey: elem, tabVal: tBool, tabIsSet: true)

# Elements need `==` and a hash: scalars, enums and tuples (objects/seqs are not supported).
proc setElemOk(t: NType): bool =
  not t.isNil and not t.isRef and t.kind in {tkInt, tkStr, tkBool, tkEnum, tkFloat, tkTuple}

proc resolveTypeBase(tc: TypeChecker, tn: TypeNode): NType =
  if tn.isNil: return tVoid
""")

p.edit("src/08_typechecker_core.nim", "resolveType: set type names",
"""      for a in tn.tnArgs: targs.add(tc.resolveType(a))
      return tc.instantiateGenericType(tn.tnName, targs, tn.line)
""",
"""      for a in tn.tnArgs: targs.add(tc.resolveType(a))
      if tn.tnName in ["HashSet", "OrderedSet", "set"] and tn.tnName notin tc.genericTypes:
        if targs.len != 1:
          cfail("TypeError", "'" & tn.tnName & "' expects one element type, e.g. " & tn.tnName & "[int]",
                tn.line, tc.curFile)
        if not setElemOk(targs[0]):
          cfail("TypeError", "Set element type must be int, string, bool, enum, float or tuple, got '" &
                $targs[0] & "'", tn.line, tc.curFile)
        return newSetType(targs[0])
      return tc.instantiateGenericType(tn.tnName, targs, tn.line)
""")

# ================================================================ 09 builtin typing
p.edit("src/09_typechecker_builtins.nim", "contains on sets",
"""    if t0.kind == tkSeq and sameType(t0.seqElem, t1): return (true, tBool)
    cfail("TypeError", "'contains' requires (string, string) or (seq[T], T)", line, tc.curFile)
""",
"""    if t0.kind == tkSeq and sameType(t0.seqElem, t1): return (true, tBool)
    if t0.kind == tkTable and t0.tabIsSet and sameType(t0.tabKey, t1): return (true, tBool)
    cfail("TypeError", "'contains' requires (string, string), (seq[T], T) or (HashSet[T], T)", line, tc.curFile)
""")

p.edit("src/09_typechecker_builtins.nim", "items on sets",
"""    if t0.kind == tkStr: return (true, NType(kind: tkSeq, seqElem: tStr))
    cfail("TypeError", "'items' requires seq[T] or string", line, tc.curFile)
""",
"""    if t0.kind == tkStr: return (true, NType(kind: tkSeq, seqElem: tStr))
    if t0.kind == tkTable and t0.tabIsSet: return (true, NType(kind: tkSeq, seqElem: t0.tabKey))
    cfail("TypeError", "'items' requires seq[T], string or HashSet[T]", line, tc.curFile)
""")

p.edit("src/09_typechecker_builtins.nim", "set builtins (typing)",
"""    cfail("TypeError", "'enumerate' requires seq[T] or string", line, tc.curFile)
  else:
    return (false, nil)
""",
"""    cfail("TypeError", "'enumerate' requires seq[T] or string", line, tc.curFile)
  # Sets (HashSet[T] / set[T]): a Table whose tabIsSet flag is true
  of "incl", "excl", "containsOrIncl", "missingOrExcl":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t0.kind != tkTable or not t0.tabIsSet or not sameType(t0.tabKey, t1):
      cfail("TypeError", "'" & name & "' requires (var HashSet[T], T)", line, tc.curFile)
    if not tc.isMutableLVal(args[0]):
      cfail("TypeError", "'" & name & "' requires a mutable (var) set", line, tc.curFile)
    return (true, (if name == "incl" or name == "excl": tVoid else: tBool))
  of "toHashSet", "toOrderedSet":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkSeq or not setElemOk(t0.seqElem):
      cfail("TypeError", "'" & name & "' requires seq[T] with T: int, string, bool, enum, float or tuple",
            line, tc.curFile)
    return (true, newSetType(t0.seqElem))
  of "union", "intersection", "difference", "symmetricDifference", "disjoint", "isSubset", "isStrictSubset":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    if t0.kind != tkTable or not t0.tabIsSet or not sameType(t0, t1):
      cfail("TypeError", "'" & name & "' requires two sets of the same type, got (" & $t0 & ", " & $t1 & ")",
            line, tc.curFile)
    return (true, (if name in ["disjoint", "isSubset", "isStrictSubset"]: tBool else: t0))
  of "card":
    reqCount(1, 1)
    let t0 = argT(0)
    if t0.kind != tkTable or not t0.tabIsSet:
      cfail("TypeError", "'card' requires a HashSet[T], got '" & $t0 & "'", line, tc.curFile)
    return (true, tInt)
  else:
    return (false, nil)
""")

# ================================================================ 10 typechecker expressions
p.edit("src/10_typechecker_expr.nim", "unifyTypeNode: HashSet[T] parameters of generic procs",
"""    if t.kind != tkObject or t.objGenName != tn.tnName or t.objGenArgs.len != tn.tnArgs.len: return false
""",
"""    if tn.tnName in ["HashSet", "OrderedSet", "set"] and tn.tnArgs.len == 1 and tn.tnName notin tc.genericTypes:
      if t.kind != tkTable or not t.tabIsSet: return false
      return tc.unifyTypeNode(tn.tnArgs[0], t.tabKey, gnames, binds)
    if t.kind != tkObject or t.objGenName != tn.tnName or t.objGenArgs.len != tn.tnArgs.len: return false
""")

p.edit("src/10_typechecker_expr.nim", "ekCall: initHashSet[T]() / initOrderedSet[T]()",
"""      elif gname in tc.genericProcs:
        tc.explicitName = gname
        tc.explicitTypeArgs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gname)
""",
"""      elif gname in tc.genericProcs:
        tc.explicitName = gname
        tc.explicitTypeArgs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        e.callTarget = Expr(line: e.line, kind: ekIdent, identName: gname)
      elif gname in ["initHashSet", "initOrderedSet"]:
        # the node keeps its `initHashSet[T]` callee (idempotent re-checks); the VM recognises it by shape
        let sargs = tc.typeArgsFromExpr(e.callTarget.idxExpr)
        if sargs.len != 1 or not setElemOk(sargs[0]):
          cfail("TypeError", "'" & gname & "[T]()' needs one element type: int, string, bool, enum, float or tuple",
                e.line, tc.curFile)
        if e.callArgs.len > 1 or e.callNamed.len > 0:
          cfail("TypeError", "'" & gname & "' takes at most the optional initialSize: int", e.line, tc.curFile)
        for ia in e.callArgs:
          if not sameType(tc.checkExpr(ia), tInt):
            cfail("TypeError", "'" & gname & "' initialSize must be int", e.line, tc.curFile)
        e.typ = newSetType(sargs[0])
        return e.typ
""")

p.edit("src/10_typechecker_expr.nim", "binary operators on sets are lowered to builtin calls",
"""    e.fastOp = fboGeneric
    if tc.tryUserBinary(e): return e.typ
""",
"""    e.fastOp = fboGeneric
    if tc.tryUserBinary(e): return e.typ
    if lt.kind == tkTable and lt.tabIsSet and rt.kind == tkTable and rt.tabIsSet and
       e.binOp in ["+", "-", "*", "<", "<=", ">", ">="]:
      # NOTE(design): set operators become calls of the set builtins (union, difference, ...); the VM has no set operator code
      if not sameType(lt, rt):
        cfail("TypeError", "'" & e.binOp & "' needs two sets of the same type, got (" & $lt & ", " & $rt & ")",
              e.line, tc.curFile)
      var fname = ""
      var swapArgs = false
      var resT: NType = tBool
      case e.binOp
      of "+": fname = "union"; resT = lt
      of "-": fname = "difference"; resT = lt
      of "*": fname = "intersection"; resT = lt
      of "<": fname = "isStrictSubset"
      of "<=": fname = "isSubset"
      of ">": fname = "isStrictSubset"; swapArgs = true
      else: fname = "isSubset"; swapArgs = true
      let lArg = e.binLeft
      let rArg = e.binRight
      let setCall = Expr(line: e.line, kind: ekCall,
                         callTarget: Expr(line: e.line, kind: ekIdent, identName: fname),
                         callArgs: (if swapArgs: @[rArg, lArg] else: @[lArg, rArg]), typ: resT)
      e[] = setCall[]
      return e.typ
""")

p.edit("src/10_typechecker_expr.nim", "set literal {a, b}",
"""  of ekTableLit:
    if e.tabPairs.len == 0:
""",
"""  of ekTableLit:
    if e.tabPairs.len > 0 and e.tabPairs[0].v.isNil:
      # set literal {a, b, c} (the parser leaves the values nil)
      let s0 = tc.checkExpr(e.tabPairs[0].k)
      if not setElemOk(s0):
        cfail("TypeError", "Set element must be int, string, bool, enum, float or tuple, got '" & $s0 & "'",
              e.line, tc.curFile)
      for i in 1 ..< e.tabPairs.len:
        let si = tc.checkExpr(e.tabPairs[i].k)
        if not sameType(s0, si):
          cfail("TypeError", "Set elements must all have the same type: expected " & $s0 & ", got " & $si,
                e.line, tc.curFile)
      e.typ = newSetType(s0)
    elif e.tabPairs.len == 0:
""")

p.edit("src/10_typechecker_expr.nim", "a set cannot be indexed",
"""    of tkTable:
      if e.idxFromBack: cfail("TypeError", "'^' index is not valid on Table", e.line, tc.curFile)
""",
"""    of tkTable:
      if tt.tabIsSet: cfail("TypeError", "A set cannot be indexed; use 'x in s' or contains(s, x)", e.line, tc.curFile)
      if e.idxFromBack: cfail("TypeError", "'^' index is not valid on Table", e.line, tc.curFile)
""")

# ================================================================ 11 typechecker statements
p.edit("src/11_typechecker_stmt.nim", "for k, v in set is an error",
"""      of tkTable:
        let (_, sl0) = tc.allocVarSlot(s.forVars[0], it.tabKey, false)
""",
"""      of tkTable:
        if it.tabIsSet:
          cfail("TypeError", "A set has no values: iterate it with a single loop variable (for x in s)",
                s.line, tc.curFile)
        let (_, sl0) = tc.allocVarSlot(s.forVars[0], it.tabKey, false)
""")

# ================================================================ 13 VM builtins
p.edit("src/13_vm_builtins.nim", "contains on sets",
"""      return (true, Val(kind: vkBool, vBool: b in a.vSeq.data))
""",
"""      if a.kind == vkTable: return (true, Val(kind: vkBool, vBool: a.vTab.data.hasKey(b)))
      return (true, Val(kind: vkBool, vBool: b in a.vSeq.data))
""")

p.edit("src/13_vm_builtins.nim", "items of a set is a seq of its elements",
"""        for ch in t.vStr: cs.add(Val(kind: vkStr, vStr: $ch))
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cs)))
      return (true, t)
    of "pairs":
""",
"""        for ch in t.vStr: cs.add(Val(kind: vkStr, vStr: $ch))
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cs)))
      if t.kind == vkTable:
        var setElems: seq[Val]
        for k in t.vTab.data.keys: setElems.add(k)
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: setElems)))
      return (true, t)
    of "pairs":
""")

p.edit("src/13_vm_builtins.nim", "set builtins (runtime)",
"""    of "clear":
      av(0).vTab.data.clear()
      return (true, Val(kind: vkVoid))
""",
"""    of "clear":
      av(0).vTab.data.clear()
      return (true, Val(kind: vkVoid))
    # ---- sets: a Table whose values are always true (TabRef.isSet) ----
    of "toHashSet", "toOrderedSet":
      var setTab = initOrderedTable[Val, Val]()
      for x in av(0).vSeq.data: setTab[cloneValueSemantics(x)] = Val(kind: vkBool, vBool: true)
      return (true, newSetVal(setTab))
    of "incl":
      let sv = av(0)
      let ev = av(1)
      sv.vTab.data[cloneValueSemantics(ev)] = Val(kind: vkBool, vBool: true)
      return (true, Val(kind: vkVoid))
    of "excl":
      let sv = av(0)
      let ev = av(1)
      sv.vTab.data.del(ev)
      return (true, Val(kind: vkVoid))
    of "containsOrIncl":
      let sv = av(0)
      let ev = av(1)
      let had = sv.vTab.data.hasKey(ev)
      if not had: sv.vTab.data[cloneValueSemantics(ev)] = Val(kind: vkBool, vBool: true)
      return (true, Val(kind: vkBool, vBool: had))
    of "missingOrExcl":
      let sv = av(0)
      let ev = av(1)
      let had = sv.vTab.data.hasKey(ev)
      if had: sv.vTab.data.del(ev)
      return (true, Val(kind: vkBool, vBool: not had))
    of "card":
      return (true, Val(kind: vkInt, vInt: av(0).vTab.data.len))
    of "union", "intersection", "difference", "symmetricDifference", "disjoint", "isSubset", "isStrictSubset":
      let sa = av(0).vTab
      let sb = av(1).vTab
      var outTab = initOrderedTable[Val, Val]()
      let yes = Val(kind: vkBool, vBool: true)
      case name
      of "union":
        for k in sa.data.keys: outTab[k] = yes
        for k in sb.data.keys: outTab[k] = yes
        return (true, newSetVal(outTab))
      of "intersection":
        for k in sa.data.keys:
          if sb.data.hasKey(k): outTab[k] = yes
        return (true, newSetVal(outTab))
      of "difference":
        for k in sa.data.keys:
          if not sb.data.hasKey(k): outTab[k] = yes
        return (true, newSetVal(outTab))
      of "symmetricDifference":
        for k in sa.data.keys:
          if not sb.data.hasKey(k): outTab[k] = yes
        for k in sb.data.keys:
          if not sa.data.hasKey(k): outTab[k] = yes
        return (true, newSetVal(outTab))
      of "disjoint":
        for k in sa.data.keys:
          if sb.data.hasKey(k): return (true, Val(kind: vkBool, vBool: false))
        return (true, Val(kind: vkBool, vBool: true))
      else:
        # isSubset / isStrictSubset: every element of `a` is in `b`
        for k in sa.data.keys:
          if not sb.data.hasKey(k): return (true, Val(kind: vkBool, vBool: false))
        if name == "isStrictSubset": return (true, Val(kind: vkBool, vBool: sa.data.len < sb.data.len))
        return (true, Val(kind: vkBool, vBool: true))
""")

# ================================================================ 14 VM evaluation
p.edit("src/14_vm_eval.nim", "set literal {a, b}",
"""    var tab = initOrderedTable[Val, Val]()
    for p in e.tabPairs:
      tab[vm.evalExpr(fp, curClosure, p.k)] = cloneFor(p.v, vm.evalExpr(fp, curClosure, p.v))
    Val(kind: vkTable, vTab: TabRef(data: tab))
""",
"""    var tab = initOrderedTable[Val, Val]()
    var isSetLit = false
    for p in e.tabPairs:
      if p.v.isNil:
        isSetLit = true      # set literal: the parser left the values nil, the elements are the keys
        tab[cloneFor(p.k, vm.evalExpr(fp, curClosure, p.k))] = Val(kind: vkBool, vBool: true)
      else:
        tab[vm.evalExpr(fp, curClosure, p.k)] = cloneFor(p.v, vm.evalExpr(fp, curClosure, p.v))
    Val(kind: vkTable, vTab: TabRef(data: tab, isSet: isSetLit))
""")

p.edit("src/14_vm_eval.nim", "initHashSet[T]() / initOrderedSet[T]()",
"""    if e.callTarget.kind == ekDot:
      let recv = e.callTarget.dotTarget
      let mname = e.callTarget.dotField
      let recvT = recv.typ
""",
"""    if e.callTarget.kind == ekIndex and e.callTarget.idxTarget.kind == ekIdent and
       e.callTarget.idxTarget.identName in ["initHashSet", "initOrderedSet"]:
      return newSetVal(initOrderedTable[Val, Val]())      # initHashSet[T]() (typed in 10)

    if e.callTarget.kind == ekDot:
      let recv = e.callTarget.dotTarget
      let mname = e.callTarget.dotField
      let recvT = recv.typ
""")

# ================================================================ 16 BuiltinDocs
p.edit("src/16_runner_docs.nim", "BuiltinDocs rows for the set builtins",
"""  BuiltinDoc(name: "clear", sig: "clear(t: var Table[K,V])", category: "Table/JSON", desc: "Remove every entry of a Table."),
""",
"""  BuiltinDoc(name: "clear", sig: "clear(t: var Table[K,V])", category: "Table/JSON", desc: "Remove every entry of a Table."),
  BuiltinDoc(name: "initHashSet", sig: "initHashSet(): HashSet[T]", category: "Set", desc: "An empty set; the element type is written in brackets: initHashSet[int](). set[T] and OrderedSet[T] are the same type; elements keep insertion order."),
  BuiltinDoc(name: "initOrderedSet", sig: "initOrderedSet(): HashSet[T]", category: "Set", desc: "Same as initHashSet: initOrderedSet[string]()."),
  BuiltinDoc(name: "toHashSet", sig: "toHashSet(xs: seq[T]): HashSet[T]", category: "Set", desc: "A set with the distinct elements of `xs`. T: int, string, bool, enum, float or tuple. A literal {1, 2, 3} also makes a set."),
  BuiltinDoc(name: "toOrderedSet", sig: "toOrderedSet(xs: seq[T]): HashSet[T]", category: "Set", desc: "Same as toHashSet."),
  BuiltinDoc(name: "incl", sig: "incl(s: var HashSet[T], x: T)", category: "Set", desc: "Add `x` to the set."),
  BuiltinDoc(name: "excl", sig: "excl(s: var HashSet[T], x: T)", category: "Set", desc: "Remove `x` from the set (no error when it is missing)."),
  BuiltinDoc(name: "containsOrIncl", sig: "containsOrIncl(s: var HashSet[T], x: T): bool", category: "Set", desc: "Add `x`; returns true when it was already in the set."),
  BuiltinDoc(name: "missingOrExcl", sig: "missingOrExcl(s: var HashSet[T], x: T): bool", category: "Set", desc: "Remove `x`; returns true when it was NOT in the set."),
  BuiltinDoc(name: "card", sig: "card(s: HashSet[T]): int", category: "Set", desc: "Number of elements (same as len)."),
  BuiltinDoc(name: "union", sig: "union(a: HashSet[T], b: HashSet[T]): HashSet[T]", category: "Set", desc: "Elements of `a` or `b` (operator: a + b)."),
  BuiltinDoc(name: "intersection", sig: "intersection(a: HashSet[T], b: HashSet[T]): HashSet[T]", category: "Set", desc: "Elements in both `a` and `b` (operator: a * b)."),
  BuiltinDoc(name: "difference", sig: "difference(a: HashSet[T], b: HashSet[T]): HashSet[T]", category: "Set", desc: "Elements of `a` that are not in `b` (operator: a - b)."),
  BuiltinDoc(name: "symmetricDifference", sig: "symmetricDifference(a: HashSet[T], b: HashSet[T]): HashSet[T]", category: "Set", desc: "Elements in exactly one of `a` and `b`."),
  BuiltinDoc(name: "disjoint", sig: "disjoint(a: HashSet[T], b: HashSet[T]): bool", category: "Set", desc: "True when `a` and `b` share no element."),
  BuiltinDoc(name: "isSubset", sig: "isSubset(a: HashSet[T], b: HashSet[T]): bool", category: "Set", desc: "True when every element of `a` is in `b` (operator: a <= b; a >= b swaps the arguments)."),
  BuiltinDoc(name: "isStrictSubset", sig: "isStrictSubset(a: HashSet[T], b: HashSet[T]): bool", category: "Set", desc: "Subset that is not equal to `b` (operator: a < b; a > b swaps the arguments)."),
""")

# ================================================================ 17 / 19 REPL
p.edit("src/17_repl_highlight.nim", "coloured set values",
"""  of vkTable:
    if v.vTab.data.len == 0: return CBold & "{:}" & CReset
""",
"""  of vkTable:
    if v.vTab.isSet:
      var setParts: seq[string]
      for k in v.vTab.data.keys: setParts.add(valToColorStr(k, true, depth + 1))
      return CBold & "{" & CReset & setParts.join(", ") & CBold & "}" & CReset
    if v.vTab.data.len == 0: return CBold & "{:}" & CReset
""")

p.edit("src/19_completion.nim", "completion methods of a set",
"""  JsonMethods = [""",
"""  SetMethods = ["len", "card", "incl", "excl", "contains", "containsOrIncl", "missingOrExcl", "union",
                "intersection", "difference", "symmetricDifference", "disjoint", "isSubset", "isStrictSubset",
                "items", "clear", "toJson", "toJsonPretty"]
  JsonMethods = [""")

p.edit("src/19_completion.nim", "methodsForType: sets",
"""  of tkTable: result = @TabMethods
""",
"""  of tkTable: result = (if t.tabIsSet: @SetMethods else: @TabMethods)
""")

# ================================================================ ARCHITECTURE.md (R8)
p.edit("ARCHITECTURE.md", "sets: design note (section 8)",
"""* **Named arguments:**""",
"""* **Sets:** `HashSet[T]`, `OrderedSet[T]` and `set[T]` are ONE type: a `tkTable` with `NType.tabIsSet` (the value
  type is `tBool`, unused) at run time a `TabRef` with `isSet`. Elements are the table keys, so everything that
  works on tables (`len`, `in`, `for x in s`, `clear`, `del`, copy on assignment) works on sets; `s[k]` and
  `for k, v in s` are rejected. Element types: int, string, bool, enum, float, tuple (`hash(Val)` covers tuples).
  A set literal is an `ekTableLit` whose `tabPairs[i].v` is nil (`{1, 2}`; `{}` is still an empty Table);
  `initHashSet[T]()` keeps its `ekIndex` callee and is recognised by shape in 10 and 14. The operators
  `+ - * < <= > >=` on two sets are lowered by the type checker to calls of `union`, `difference`,
  `intersection`, `isStrictSubset`, `isSubset` (swapped for `>`/`>=`); `==`, `in` need no change. Builtins live in 09/13
  (`incl excl containsOrIncl missingOrExcl card toHashSet toOrderedSet union intersection difference
  symmetricDifference disjoint isSubset isStrictSubset`); `symmetricDifference` has no operator (`-+-` is not lexed
  as one token). Because a set is a table, `keys`, `hasKey`, `values`, `pairs` still typecheck on a set (harmless).
* **Named arguments:**""")

p.edit("ARCHITECTURE.md", "roadmap: set[T] is done",
"""`set[T]`, command-call syntax""",
"""command-call syntax""")

p.edit("ARCHITECTURE.md", "roadmap order: sets are done",
"""`mpairs`, `set[T]`/`HashSet[T]`,
command-call syntax, import/namespaces.""",
"""`mpairs`,
command-call syntax, import/namespaces (`set[T]`/`HashSet[T]` are done).""")

# ================================================================ tests
p.new_file("tests/new/n80_set_basic.nash", "set basics: toHashSet, in, incl, excl, len, card, containsOrIncl, missingOrExcl",
"""var s = toHashSet(@[3, 1, 2, 3, 1])
echo s
echo s.len
echo 2 in s
echo 5 in s
s.incl(5)
s.incl(1)
s.excl(3)
echo s
echo s.len
echo card(s)
echo contains(s, 5)
echo s.containsOrIncl(7)
echo s.containsOrIncl(7)
echo s.missingOrExcl(100)
echo s.missingOrExcl(1)
echo s
""")
p.new_file("tests/new/n80_set_basic.expected", "expected output",
"""{3, 1, 2}
3
true
false
{1, 2, 5}
3
3
true
false
true
true
false
{2, 5, 7}
""")

p.new_file("tests/new/n81_set_ops.nash", "set operators and algebra",
"""let a = toHashSet(@[1, 2, 3, 4])
let b = toHashSet(@[3, 4, 5])
echo a + b
echo a * b
echo a - b
echo b - a
echo symmetricDifference(a, b)
echo union(a, b) == a + b
echo disjoint(a, b)
echo disjoint(a, toHashSet(@[9]))
echo toHashSet(@[3, 4]) <= a
echo toHashSet(@[3, 4]) < b
echo a < a
echo a <= a
echo a >= toHashSet(@[1])
echo a > a
echo a == toHashSet(@[4, 3, 2, 1])
echo a != b
""")
p.new_file("tests/new/n81_set_ops.expected", "expected output",
"""{1, 2, 3, 4, 5}
{3, 4}
{1, 2}
{5}
{1, 2, 5}
true
false
true
true
true
false
true
true
false
true
true
""")

p.new_file("tests/new/n82_set_types_literals.nash", "set types, literals, initHashSet, tuple elements",
"""var names: HashSet[string] = toHashSet(@["b", "a"])
names.incl("c")
echo names
var nums: set[int]
echo nums
nums.incl(10)
echo nums
let lit = {1, 2, 3}
echo lit
echo 2 in lit
echo 9 notin lit
let e = initHashSet[int]()
echo e
echo e.len
var seen = initHashSet[string]()
seen.incl("x")
echo seen
let pts = {(1, 2), (3, 4)}
echo (3, 4) in pts
echo (4, 3) in pts
""")
p.new_file("tests/new/n82_set_types_literals.expected", "expected output",
"""{"b", "a", "c"}
{}
{10}
{1, 2, 3}
true
true
{}
0
{"x"}
true
false
""")

p.new_file("tests/new/n83_set_value_semantics.nash", "sets: copy on assignment, loops, items, clear, var parameter",
"""var a = toHashSet(@[1, 2, 3])
var b = a
b.incl(4)
echo a
echo b
var total = 0
for x in a:
  total += x
echo total
var strs = ""
for x in items(b):
  strs = strs & $x & ","
echo strs
b.clear()
echo b
echo b.len
echo $a

proc addTwo(s: var HashSet[int]) =
  s.incl(100)
  s.incl(200)

addTwo(a)
echo a
""")
p.new_file("tests/new/n83_set_value_semantics.expected", "expected output",
"""{1, 2, 3}
{1, 2, 3, 4}
6
1,2,3,4,
{}
0
{1, 2, 3}
{1, 2, 3, 100, 200}
""")

p.new_file("tests/new/n84_set_generic_proc.nash", "HashSet[T] parameter of a generic proc",
"""proc total[T](s: HashSet[T]): int =
  return s.len

echo total(toHashSet(@[1, 2, 3]))
echo total(toHashSet(@["a"]))
""")
p.new_file("tests/new/n84_set_generic_proc.expected", "expected output",
"""3
1
""")

p.new_file("tests/new/n85_set_error_index.nash", "error: a set cannot be indexed",
"""# expect-error: A set cannot be indexed
let s = toHashSet(@[1, 2])
echo s[0]
""")
p.new_file("tests/new/n86_set_error_elem_type.nash", "error: wrong element type for incl",
"""# expect-error: 'incl' requires (var HashSet[T], T)
var s = toHashSet(@[1, 2])
s.incl("a")
""")
p.new_file("tests/new/n87_set_error_let.nash", "error: incl on an immutable set",
"""# expect-error: requires a mutable (var) set
let s = toHashSet(@[1, 2])
s.incl(3)
""")
p.new_file("tests/new/n88_set_error_table_literal.nash", "error: {} is a Table, not a set",
"""# expect-error: declared as HashSet[int]
var s: HashSet[int] = {}
""")
p.new_file("tests/new/n89_set_error_two_vars.nash", "error: iterating a set with two loop variables",
"""# expect-error: A set has no values
let s = toHashSet(@[1, 2])
for k, v in s:
  echo k
""")

p.run()
