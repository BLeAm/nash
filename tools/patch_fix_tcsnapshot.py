#!/usr/bin/env python3

"""
Corrected patch (v3) to fully fix the TcSnapshot bug as described in ARCHITECTURE.md (Section 13).
It adds all missing TypeChecker fields and the globalScope.overloads table to the TcSnapshot type,
and updates its snapshot/restore procedures accordingly.
This patch is based on the absolute latest content of src/21_repl_engine.nim provided in out.txt.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("fix-tcsnapshot-v3",
          title="Complete TcSnapshot fix: include all missing TypeChecker fields and globalScope overloads",
          requires=[])

# Base commit worked from: 8c94160 Generics completed, and this is the safe point before branching dev-Gemini out and try to use Claude and Gemini co-develop this project
# Current state of src/21_repl_engine.nim as provided in out.txt.

# --- src/21_repl_engine.nim ---
# Modify TcSnapshot type to include all missing TypeChecker fields and globalOverloads
p.edit("src/21_repl_engine.nim", "Update TcSnapshot type definition to include all missing TypeChecker fields and globalOverloads",
"""    fnStack: seq[tuple[procId: int, usesUp: bool]]
    globalSyms: Table[string, SymInfo]
    types: Table[string, NType]
    nextGlobalSlot: int
    nextProcId: int
    curProcId: int
    curLocalCount: int
    loopDepth: int
    curRet: NType
    curFile: string
    dirStack: seq[string]
    loadedModules: Table[string, bool]
    loadingStack: seq[string]""",
"""    fnStack: seq[tuple[procId: int, usesUp: bool]]
    globalSyms: Table[string, SymInfo]
    globalOverloads: Table[string, seq[SymInfo]] # CONTRACT(TcSnapshot->TypeScope): must mirror TypeScope's overloads table
    types: Table[string, NType]
    nextGlobalSlot: int
    nextProcId: int
    curProcId: int
    curLocalCount: int
    loopDepth: int
    curRet: NType
    curIsIter: bool # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    curIsFunc: bool # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    genericTypes: Table[string, Stmt] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    genericProcs: Table[string, seq[Stmt]] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    pendingInst: seq[Stmt] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    stmtDepth: int # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    explicitName: string # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    explicitTypeArgs: seq[NType] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    convs: seq[tuple[name: string, info: SymInfo]] # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    iterCallOk: bool # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    iterCallSeen: bool # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field
    curFile: string
    dirStack: seq[string]
    loadedModules: Table[string, bool]
    loadingStack: seq[string]""")

# Update snapshot proc to capture new TcSnapshot fields
p.edit("src/21_repl_engine.nim", "Update snapshot proc to capture all new TcSnapshot fields",
"""    fnStack: tc.fnStack,
    curRet: tc.curRet,
    curFile: tc.curFile,
    dirStack: tc.dirStack,
    loadedModules: tc.loadedModules,
    loadingStack: tc.loadingStack
  )""",
"""    fnStack: tc.fnStack,
    globalOverloads: tc.globalScope.overloads, # CONTRACT(TcSnapshot->TypeScope): copy globalScope's mutable table
    curRet: tc.curRet,
    curIsIter: tc.curIsIter, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curIsFunc: tc.curIsFunc, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    genericTypes: tc.genericTypes, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    genericProcs: tc.genericProcs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    pendingInst: tc.pendingInst, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    stmtDepth: tc.stmtDepth, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    explicitName: tc.explicitName, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    explicitTypeArgs: tc.explicitTypeArgs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    convs: tc.convs, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    iterCallOk: tc.iterCallOk, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    iterCallSeen: tc.iterCallSeen, # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
    curFile: tc.curFile,
    dirStack: tc.dirStack,
    loadedModules: tc.loadedModules,
    loadingStack: tc.loadingStack
  )""")

# Update restore proc to apply new TcSnapshot fields
p.edit("src/21_repl_engine.nim", "Update restore proc to apply all new TcSnapshot fields",
"""  tc.fnStack = s.fnStack
  tc.curRet = s.curRet
  tc.curFile = s.curFile
  tc.dirStack = s.dirStack
  tc.loadedModules = s.loadedModules
  tc.loadingStack = s.loadingStack""",
"""  tc.fnStack = s.fnStack
  tc.globalScope.overloads = s.globalOverloads # CONTRACT(TcSnapshot->TypeScope): restore globalScope's mutable table
  tc.curRet = s.curRet
  tc.curIsIter = s.curIsIter # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.curIsFunc = s.curIsFunc # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.genericTypes = s.genericTypes # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.genericProcs = s.genericProcs # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.pendingInst = s.pendingInst # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.stmtDepth = s.stmtDepth # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.explicitName = s.explicitName # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.explicitTypeArgs = s.explicitTypeArgs # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.convs = s.convs # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.iterCallOk = s.iterCallOk # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.iterCallSeen = s.iterCallSeen # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state
  tc.curFile = s.curFile
  tc.dirStack = s.dirStack
  tc.loadedModules = s.loadedModules
  tc.loadingStack = s.loadingStack""")

p.run()
