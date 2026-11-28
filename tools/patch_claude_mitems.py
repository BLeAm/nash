#!/usr/bin/env python3
"""
Mutable iteration:  for x in mitems(xs)        for i, x in mpairs(xs)
                    for k, v in mpairs(t)      for v in mvalues(t)       (also  xs.mitems  /  xs.mpairs() )

NOTE(design): Nash has value semantics and no aliasing, so there are no `var` references. Instead the type checker lowers the
iterator call to `Stmt.forMut` + the plain container expression, gives the last loop variable `mutable = true`, and the VM
(`execMutFor`, 15) copies that variable back into the container after every iteration - also when the body breaks,
returns or raises. The container must be a mutable (var) variable / field / element.

Files: 04 (Stmt.forMut), 09 (clear error outside `for`), 11 (checker), 15 (VM), 16 (BuiltinDocs, NashBuiltinFuncs),
       ARCHITECTURE.md, interfaces.txt, tests n110-n117.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-mitems",
          title="mitems / mpairs / mvalues (mutable iteration, written back)",
          requires=["claude-untyped-lambda"])

# base commit seen by the author: ARCHITECTURE.md revision 12 (patch claude-untyped-lambda applied)

# ---------------------------------------------------------------- 04: AST
p.edit("src/04_types_ast.nim", "Stmt.forMut",
r"""      forUnpack: bool       # items are tuples unpacked into the loop variables (pairs/enumerate/zip)
""",
r"""      forUnpack: bool       # items are tuples unpacked into the loop variables (pairs/enumerate/zip)
      forMut: int           # 0 = normal, 1 = mitems, 2 = mpairs, 3 = mvalues: the LAST loop variable is written back (execMutFor)
""")

# ---------------------------------------------------------------- 09: builtin names outside a for loop
p.edit("src/09_typechecker_builtins.nim", "mitems/mpairs/mvalues outside a `for` loop: clear error",
r"""  of "enumerate":
    reqCount(1, 2)
""",
r"""  of "mitems", "mpairs", "mvalues":
    # the `for` statement lowers these calls itself (11); anywhere else there is nothing to write back into
    cfail("TypeError", "'" & name & "' can only be used as the iterator of a 'for' loop, e.g. for x in " & name & "(xs):",
          line, tc.curFile)
  of "enumerate":
    reqCount(1, 2)
""")

# ---------------------------------------------------------------- 11: type checker
p.edit("src/11_typechecker_stmt.nim", "mutIterParts helper",
r"""  nm in ["pairs", "enumerate", "zip"] and not tc.scope.lookupSym(nm)[0]
""",
r"""  nm in ["pairs", "enumerate", "zip"] and not tc.scope.lookupSym(nm)[0]

# `mitems(xs)` / `mpairs(xs)` / `mvalues(xs)` / `xs.mitems` / `xs.mitems()`  ->  (iterator name, container expression);
# ("", nil) for anything else. The caller still has to check that no user proc of that name exists.
proc mutIterParts(e: Expr): (string, Expr) =
  const mutNames = ["mitems", "mpairs", "mvalues"]
  if e.kind == ekCall and e.callNamed.len == 0:
    if e.callTarget.kind == ekIdent and e.callTarget.identName in mutNames and e.callArgs.len == 1:
      return (e.callTarget.identName, e.callArgs[0])
    if e.callTarget.kind == ekDot and e.callTarget.dotField in mutNames and e.callArgs.len == 0:
      return (e.callTarget.dotField, e.callTarget.dotTarget)
  elif e.kind == ekDot and e.dotField in mutNames:
    return (e.dotField, e.dotTarget)
  ("", nil)
""")

p.edit("src/11_typechecker_stmt.nim", "for: mitems / mpairs / mvalues",
r"""  of skFor:
    s.forSlots = @[]
    s.forIsGlobal = (tc.curProcId == 0)
    s.forIsRange = false
""",
r"""  of skFor:
    s.forSlots = @[]
    s.forIsGlobal = (tc.curProcId == 0)
    s.forIsRange = false
    # Mutable iteration. The iterator call is lowered to `forMut` + the plain container expression (so a re-check of
    # this statement sees forMut != 0); the VM writes the last loop variable back after every iteration (execMutFor, 15).
    if s.forMut == 0:
      let (mnm, mcont) = mutIterParts(s.forIter)
      if mnm.len > 0 and not tc.scope.lookupSym(mnm)[0] and mnm notin tc.genericProcs:
        s.forMut = (if mnm == "mitems": 1 elif mnm == "mpairs": 2 else: 3)
        s.forIter = mcont
    if s.forMut != 0:
      let mname = (if s.forMut == 1: "mitems" elif s.forMut == 2: "mpairs" else: "mvalues")
      s.forCount = 0
      s.forIsIter = false
      s.forUnpack = false
      let mt = tc.checkExpr(s.forIter)
      if not tc.isMutableLVal(s.forIter):
        cfail("TypeError", "'" & mname & "' needs a mutable (var) container: declare it with 'var' " &
              "and pass the variable itself, not a call result", s.line, tc.curFile)
      let wantVars = (if s.forMut == 2: 2 else: 1)
      if s.forVars.len != wantVars:
        cfail("TypeError", "'" & mname & "' needs " & $wantVars & " loop variable(s)" &
              (if s.forMut == 2: " (for i, x in mpairs(xs))" else: ""), s.line, tc.curFile)
      let mIsTab = (mt.kind == tkTable and not mt.tabIsSet)
      if s.forMut == 1 and mt.kind != tkSeq:
        cfail("TypeError", "'mitems' requires a seq[T] (use mvalues or mpairs for a Table), got '" & $mt & "'",
              s.line, tc.curFile)
      if s.forMut == 3 and not mIsTab:
        cfail("TypeError", "'mvalues' requires a Table[K, V], got '" & $mt & "'", s.line, tc.curFile)
      if s.forMut == 2 and mt.kind != tkSeq and not mIsTab:
        cfail("TypeError", "'mpairs' requires a seq[T] or a Table[K, V], got '" & $mt & "'", s.line, tc.curFile)
      let mSaved = tc.scope
      tc.scope = newScope(mSaved)
      if s.forMut == 1:
        let (_, slE) = tc.allocVarSlot(s.forVars[0], mt.seqElem, true)
        s.forSlots = @[slE]
      elif s.forMut == 3:
        let (_, slV) = tc.allocVarSlot(s.forVars[0], mt.tabVal, true)
        s.forSlots = @[slV]
      else:
        let (_, slA) = tc.allocVarSlot(s.forVars[0], (if mIsTab: mt.tabKey else: tInt), false)
        let (_, slB) = tc.allocVarSlot(s.forVars[1], (if mIsTab: mt.tabVal else: mt.seqElem), true)
        s.forSlots = @[slA, slB]
      inc tc.loopDepth
      for st in s.forBody: tc.checkStmt(st)
      dec tc.loopDepth
      tc.scope = mSaved
      return
""")

# ---------------------------------------------------------------- 15: VM
p.edit("src/15_vm_exec.nim", "execMutFor (written back after every iteration)",
r"""proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
""",
r"""proc getSlotVal(vm: VM, isGlobal: bool, slot: int, fp: int): Val {.inline.} =
  if isGlobal: vm.globals[slot] else: vm.regs[fp + slot]

# `for x in mitems(xs)` / `for i, x in mpairs(xs)` / `for k, v in mpairs(t)` / `for v in mvalues(t)` (Stmt.forMut != 0).
# NOTE(design): the last loop variable is a normal (mutable) slot; after every iteration its value is stored back into the
# container, also when the body breaks, returns or raises (try/finally). A seq is walked live with its length fixed at loop
# start; a Table over a snapshot of its keys (keys removed by the body are skipped, new keys are not visited).
proc execMutFor(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
  let cont = vm.evalExpr(fp, curClosure, s.forIter)
  if cont.kind != vkSeq and cont.kind != vkTable:
    rfail("'mitems' / 'mpairs' / 'mvalues' need a seq or a Table", s.line)
  let wbSlot = s.forSlots[^1]
  var keys: seq[Val]
  var n = 0
  if cont.kind == vkSeq:
    n = cont.vSeq.data.len
  else:
    for k in cont.vTab.data.keys: keys.add(k)
    n = keys.len
  var idx = 0
  while idx < n:
    if cont.kind == vkSeq:
      if idx >= cont.vSeq.data.len: break
      if s.forMut == 2: vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, Val(kind: vkInt, vInt: idx))
      vm.setSlot(s.forIsGlobal, wbSlot, fp, cont.vSeq.data[idx])
    else:
      if not cont.vTab.data.hasKey(keys[idx]):
        inc idx
        continue
      if s.forMut == 2: vm.setSlot(s.forIsGlobal, s.forSlots[0], fp, keys[idx])
      vm.setSlot(s.forIsGlobal, wbSlot, fp, cont.vTab.data[keys[idx]])
    var outSig = ExecSig(kind: sigNone)
    var stop = false
    try:
      for st in s.forBody:
        let sig = vm.execStmt(fp, curClosure, st)
        if sig.kind == sigReturn:
          outSig = sig
          stop = true
          break
        if sig.kind == sigBreak:
          if sig.label.len > 0: outSig = sig
          stop = true
          break
        if sig.kind == sigContinue: break
    finally:
      let nv = vm.getSlotVal(s.forIsGlobal, wbSlot, fp)
      if cont.kind == vkSeq:
        if idx < cont.vSeq.data.len: cont.vSeq.data[idx] = nv
      elif cont.vTab.data.hasKey(keys[idx]):
        cont.vTab.data[keys[idx]] = nv
    if stop: return outSig
    inc idx
  ExecSig(kind: sigNone)

proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
""")

p.edit("src/15_vm_exec.nim", "skFor: dispatch mutable loops",
r"""  of skFor:
    if s.forIsIter:
      let ce = s.forIter
""",
r"""  of skFor:
    if s.forMut != 0: return vm.execMutFor(fp, curClosure, s)
    if s.forIsIter:
      let ce = s.forIter
""")

# ---------------------------------------------------------------- 16: docs / REPL name list
p.edit("src/16_runner_docs.nim", "BuiltinDocs rows for mitems / mpairs / mvalues",
r"""  BuiltinDoc(name: "items", sig: "items(x: seq[T] | string): seq[T]", category: "Iteration", desc: "The elements of a seq or the characters of a string."),
""",
r"""  BuiltinDoc(name: "items", sig: "items(x: seq[T] | string): seq[T]", category: "Iteration", desc: "The elements of a seq or the characters of a string."),
  BuiltinDoc(name: "mitems", sig: "mitems(x: var seq[T]): T", category: "Iteration", desc: "Mutable iteration, only as the iterator of a `for` loop: `for x in mitems(xs): x = x * 2` writes every change back into `xs`."),
  BuiltinDoc(name: "mpairs", sig: "mpairs(x: var seq[T] | var Table[K,V]): tuple", category: "Iteration", desc: "Like pairs, but the second loop variable is written back: `for i, x in mpairs(xs): x += i`, `for k, v in mpairs(t): v += 1`."),
  BuiltinDoc(name: "mvalues", sig: "mvalues(t: var Table[K,V]): V", category: "Iteration", desc: "Mutable iteration over the values of a Table: `for v in mvalues(t): v = v * 2`."),
""")
p.edit("src/16_runner_docs.nim", "NashBuiltinFuncs: mitems / mpairs / mvalues",
r"""    "isSubset", "isStrictSubset"
  ]
""",
r"""    "isSubset", "isStrictSubset", "mitems", "mpairs", "mvalues"
  ]
""")

# ---------------------------------------------------------------- interfaces.txt
p.edit("interfaces.txt", "11: mutIterParts",
r"""proc isIterBuiltinCall(tc: TypeChecker, e: Expr): bool =
""",
r"""proc isIterBuiltinCall(tc: TypeChecker, e: Expr): bool =
proc mutIterParts(e: Expr): (string, Expr) =
""")
p.edit("interfaces.txt", "15: getSlotVal / execMutFor",
r"""proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =

------------- src/16_runner_docs.nim ------------""",
r"""proc getSlotVal(vm: VM, isGlobal: bool, slot: int, fp: int): Val {.inline.} =
proc execMutFor(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =
proc execStmt(vm: VM, fp: int, curClosure: ProcRef, s: Stmt): ExecSig =

------------- src/16_runner_docs.nim ------------""")

# ---------------------------------------------------------------- ARCHITECTURE.md
p.edit("ARCHITECTURE.md", "revision line",
r"""**Revision 12** (2026-11-28).""",
r"""**Revision 13** (2026-11-28).""")
p.edit("ARCHITECTURE.md", "history entry",
r"""rev 12 = untyped lambdas (8, 10, 15, 17). If you were given an older revision""",
r"""rev 12 = untyped lambdas (8, 10, 15, 17);
rev 13 = `mitems`/`mpairs`/`mvalues` (7.3, 8, 15, 17). If you were given an older revision""")
p.edit("ARCHITECTURE.md", "section 7.3: runtime",
r"""## 8. Feature notes
""",
r"""### 7.3 Mutable iteration (`mitems` / `mpairs` / `mvalues`)

There are no `var` references, so mutable iteration is a copy-back loop: the checker (11) lowers `for x in mitems(xs)` (also
`xs.mitems`, `xs.mitems()`) to `Stmt.forMut` (1 `mitems`, 2 `mpairs`, 3 `mvalues`) + the plain container expression and allocates the
LAST loop variable as mutable. `execMutFor` (15) stores it into the container after every iteration, in a `finally`, so a `break`,
`return`, `continue` or an exception keeps the changes made so far. The container must satisfy `isMutableLVal` (a `var`, a `var`
parameter, a field or element of one). A seq is walked live (length fixed at loop start), a Table over a snapshot of its keys.
A user proc named `mitems`/`mpairs`/`mvalues` takes precedence. Outside a `for` the names are a TypeError (09).

## 8. Feature notes
""")
p.edit("ARCHITECTURE.md", "section 15: no longer missing",
r"""Not implemented: closure iterators (`.next`), `mitems`/`mpairs`, generic type aliases""",
r"""Not implemented: closure iterators (`.next`), generic type aliases""")
p.edit("ARCHITECTURE.md", "section 15: mitems limits + planned order",
r"""Planned order (language side): `mitems`/`mpairs`,
command-call syntax,""",
r"""`mitems` / `mpairs` / `mvalues` work on a seq or a Table only (not on strings or sets); the iterator-call form is recognised only as the
iterable of a `for` (a user iterator of the same name wins); a closure that captures the mutable loop variable and assigns to it is not
written back.

Planned order (language side): command-call syntax,""")
p.edit("ARCHITECTURE.md", "section 12: test index",
r"""n100–n105 untyped lambdas (n103–n104 are error tests).""",
r"""n100–n105 untyped lambdas (n103–n104 are error tests), n110–n117 mitems/mpairs/mvalues (n115–n117 are error tests).""")
p.edit("ARCHITECTURE.md", "work board: mitems",
r"""| Untyped lambdas (patch `claude-untyped-lambda`) | Claude | master | 04, 07–11 | delivered (rev 12), waiting for the maintainer's build and test run |""",
r"""| Untyped lambdas (patch `claude-untyped-lambda`) | Claude | master | 04, 07–11 | delivered (rev 12), waiting for the maintainer's build and test run |
| `mitems`/`mpairs`/`mvalues` (patch `claude-mitems`, requires the row above) | Claude | master | 04, 09, 11, 15, 16 | delivered (rev 13), waiting for the maintainer's build and test run |""")
p.edit("ARCHITECTURE.md", "decision log",
r"""so that `T` is already bound |""",
r"""so that `T` is already bound |
| `mitems`/`mpairs`/`mvalues` are a copy-back `for` loop (`Stmt.forMut`, `execMutFor`), not aliasing references | value semantics without `var` references; the write-back in a `finally` keeps partial changes on `break`/`return`/exceptions like Nim's aliasing would |""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n110_mitems_seq.nash", "mitems over seqs (call form, method form, break)",
r"""var xs = @[1, 2, 3]
for x in mitems(xs):
  x = x * 2
echo xs
for x in xs.mitems:
  x += 1
echo xs
var names = @["a", "b"]
for n in mitems(names):
  n = n & "!"
echo names
for x in mitems(xs):
  if x > 5: break
  x = 0
echo xs
""")
p.new_file("tests/new/n110_mitems_seq.expected", "expected output",
r"""@[2, 4, 6]
@[3, 5, 7]
@["a!", "b!"]
@[0, 0, 7]
""")
p.new_file("tests/new/n111_mpairs_seq.nash", "mpairs over a seq",
r"""var xs = @[10, 20, 30]
for i, x in mpairs(xs):
  x = x + i
echo xs
for i, x in xs.mpairs:
  if i == 1: x = 0 - 1
echo xs
""")
p.new_file("tests/new/n111_mpairs_seq.expected", "expected output",
r"""@[10, 21, 32]
@[10, -1, 32]
""")
p.new_file("tests/new/n112_mpairs_table.nash", "mpairs and mvalues over a Table",
r"""var t = {"a": 1, "b": 2}
for k, v in mpairs(t):
  v = v * 10
echo t["a"]
echo t["b"]
for v in mvalues(t):
  v += 1
echo t["a"]
echo t["b"]
""")
p.new_file("tests/new/n112_mpairs_table.expected", "expected output",
r"""10
20
11
21
""")
p.new_file("tests/new/n113_mitems_objects.nash", "mitems over objects and nested seqs",
r"""type P = object
  x: int

var ps = @[P(x: 1), P(x: 2)]
for p in mitems(ps):
  p.x = p.x + 10
echo ps[0].x
echo ps[1].x

var grid = @[@[1, 2], @[3]]
for row in mitems(grid):
  row.add(0)
echo grid
for row in mitems(grid):
  row = @[9]
echo grid
""")
p.new_file("tests/new/n113_mitems_objects.expected", "expected output",
r"""11
12
@[@[1, 2, 0], @[3, 0]]
@[@[9], @[9]]
""")
p.new_file("tests/new/n114_mitems_in_proc.nash", "mitems inside procs: var parameter, return, continue",
r"""proc double(xs: var seq[int]) =
  for x in mitems(xs):
    x *= 2

proc firstBig(xs: var seq[int]): int =
  for i, x in mpairs(xs):
    x += 1
    if x > 5: return i
  return -1

var a = @[1, 2, 3]
double(a)
echo a
echo firstBig(a)
echo a
var c = @[1, 2, 3]
for x in mitems(c):
  if x == 2: continue
  x = 7
echo c
""")
p.new_file("tests/new/n114_mitems_in_proc.expected", "expected output",
r"""@[2, 4, 6]
2
@[3, 5, 7]
@[7, 2, 7]
""")
p.new_file("tests/new/n115_mitems_let.nash", "error: mitems needs a var container",
r"""# expect-error: needs a mutable (var) container
let xs = @[1, 2]
for x in mitems(xs):
  echo x
""")
p.new_file("tests/new/n116_mitems_table.nash", "error: mitems on a Table",
r"""# expect-error: 'mitems' requires a seq[T]
var t = {"a": 1}
for v in mitems(t):
  echo v
""")
p.new_file("tests/new/n117_mitems_outside_for.nash", "error: mitems outside a for loop",
r"""# expect-error: can only be used as the iterator of a 'for' loop
var xs = @[1]
let ys = mitems(xs)
""")

p.run()
