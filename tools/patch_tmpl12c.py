#!/usr/bin/env python3
"""
Fix of `tmpl-12b-type-conv` (`n661_generic_proc_conv`): explicit generic proc calls (`f[T](x)`) whose `T` appears only in the return type
or body (not in the parameter types).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-12c-fix-generic-explicit",
          title="fix explicit generic proc instantiation when type params only appear in return type / body (n661)",
          requires=["tmpl-12b-type-conv"])

F10 = "src/10_typechecker_expr.nim"

p.edit(F10, "inferGenericCall: require exact type argument count when explicitTypeArgs are given",
"""  let names = tmpl.procGenericNames
  var binds = initTable[string, NType]()
  if tc.explicitName == tmpl.procName:
    for i in 0 ..< min(tc.explicitTypeArgs.len, names.len): binds[names[i]] = tc.explicitTypeArgs[i]
""",
"""  let names = tmpl.procGenericNames
  var binds = initTable[string, NType]()
  if tc.explicitName == tmpl.procName:
    if tc.explicitTypeArgs.len != names.len: return false
    for i in 0 ..< names.len: binds[names[i]] = tc.explicitTypeArgs[i]
""")

p.edit(F10, "instantiateGenericProc: cache and reuse instances by full signature + generic type arguments",
"""proc instantiateGenericProc(tc: TypeChecker, gc: GenCand, line: int): SymInfo =
  let snap = tc.snapshotChecker()
  let ctx = tc.enterHome(tc.homeOfGenericProc(gc.tmpl))
  var fresh: Stmt
  var info: SymInfo
  try:
    fresh = reparseGeneric(gc.tmpl.procGenericId, tc.curFile)
    fresh.procGenericNames = @[]
    fresh.procGenericConstraints = @[]
    tc.enterGlobalContext()
    let saved = tc.bindTypeParams(gc.names, gc.types)
    try:
      tc.checkStmt(fresh)
    finally:
      tc.unbindTypeParams(gc.names, saved)
      tc.restoreChecker(snap)
    info = tc.globalScope.syms[fresh.procName]
    gc.tmpl.procInst.add((slot: info.slot, key: sigKey(info.typ)))
  finally:
    tc.leaveHome(ctx)
  tc.pendingInst.add(fresh)
  info""",
"""proc genericInstKey(gc: GenCand): string =
  result = sigKey(gc.fnT) & "->" & $gc.fnT.procRet
  for t in gc.types: result.add("|" & $t)

proc instantiateGenericProc(tc: TypeChecker, gc: GenCand, line: int): SymInfo =
  let instKey = genericInstKey(gc)
  for inst in gc.tmpl.procInst:
    if inst.key == instKey:
      return SymInfo(typ: gc.fnT, mutable: false, isGlobal: true, slot: inst.slot)
  let snap = tc.snapshotChecker()
  let ctx = tc.enterHome(tc.homeOfGenericProc(gc.tmpl))
  var fresh: Stmt
  var info: SymInfo
  try:
    fresh = reparseGeneric(gc.tmpl.procGenericId, tc.curFile)
    fresh.procGenericNames = @[]
    fresh.procGenericConstraints = @[]
    tc.enterGlobalContext()
    let saved = tc.bindTypeParams(gc.names, gc.types)
    try:
      tc.checkStmt(fresh)
    finally:
      tc.unbindTypeParams(gc.names, saved)
      tc.restoreChecker(snap)
    info = tc.globalScope.syms[fresh.procName]
    gc.tmpl.procInst.add((slot: info.slot, key: instKey))
  finally:
    tc.leaveHome(ctx)
  tc.pendingInst.add(fresh)
  info""")

p.edit(F10, "userProcAccepts: skip non-generic / prior-instance cands on explicit f[T](...) calls",
"""  let cands = if mods.len > 0: collectModuleProcCandidates(mods, name) else: tc.collectProcCandidates(name)
  let tmpls = if mods.len > 0: collectModuleGenericProcs(mods, name) else: tc.genericProcs.getOrDefault(name)
  if cands.len == 0 and tmpls.len == 0: return (false, nil)""",
"""  let isExplicit = tc.explicitName == name
  let cands = if isExplicit: newSeq[SymInfo]()
              elif mods.len > 0: collectModuleProcCandidates(mods, name)
              else: tc.collectProcCandidates(name)
  let tmpls = if mods.len > 0: collectModuleGenericProcs(mods, name) else: tc.genericProcs.getOrDefault(name)
  if cands.len == 0 and tmpls.len == 0:
    if isExplicit:
      tc.explicitName = ""
      tc.explicitTypeArgs = @[]
    return (false, nil)""")

p.new_file("tests/new/n661b_generic_explicit_ret_reuse.nash",
           "explicit generic proc instances differing only in T (return/body) + repeated calls reuse slot",
"""proc conv[T](x: int): T = T(x)

echo conv[float](3)
echo conv[int](4)
echo conv[float](5)
echo conv[bool](0)
echo conv[bool](1)
""")
p.new_file("tests/new/n661b_generic_explicit_ret_reuse.expected",
           "expected output of n661b",
"""3.0
4
5.0
false
true
""")

p.run()
