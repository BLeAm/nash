#!/usr/bin/env python3
"""
?name of a proc / generic proc / variable that the current module sees only through an import
(`import m`, `from m import x`) printed the old `Expression:` / `Type: proc(string, bool): void` form.
It now prints the same Signature / Docstring blocks as a local proc.
Base: branch docStrInREPL, 12a41ab.
Run from the repository root:  python3 tools/patch_import_inspect.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("import-inspect-doc",
          title="? of an unqualified imported proc shows parameter names and docstring",
          requires=["proc-docstring"])

p.edit("src/21_repl_engine.nim", "describe names reached only through an import",
"""  if not foundAny:
    let snap = tc.snapshot()
""",
"""  # A proc, generic proc or variable that this module sees only through an import (`import m`,
  # `from m import x`) is not in globalScope.syms; describe it like a local one.
  if name notin tc.globalScope.syms and not tc.curModule.isNil:
    var impMods: seq[ModuleInfo]
    for b in tc.curModule.activeImports:
      if b.modInfo.isNil or b.modInfo.isNative or b.isNilImport: continue
      if importAllows(b, name) and b.modInfo notin impMods: impMods.add(b.modInfo)
    let impProcs = tc.collectProcCandidates(name)
    if impProcs.len > 0:
      foundAny = true
      echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & name & CReset
      printUserProcOverloads(tc, name, impProcs[0])
    let impGen = collectModuleGenericProcs(impMods, name)
    if impGen.len > 0:
      foundAny = true
      echo CBold & CCyan & "Generic proc:" & CReset & " " & CBold & CYellow & name & CReset &
           CDim & "  (" & $impGen.len & " template(s))" & CReset
      printGenericTemplates(tc, name, impGen)
    if impProcs.len == 0 and impGen.len == 0:
      let (okSym, sinfo) = lookupSym(tc.scope, name)
      if okSym and not sinfo.typ.isNil and not sinfo.isEnumConst and sinfo.typ.kind != tkProc:
        foundAny = true
        let vStr = if sinfo.slot < vm.globals.len: valToColorStr(vm.globals[sinfo.slot], true) else: "<uninit>"
        echo CBold & CCyan & "Variable:" & CReset & "   " &
             (if sinfo.mutable: "var " else: "let ") & CBold & name & CReset
        echo CBold & CCyan & "Type:" & CReset & "       " & CCyan & $sinfo.typ & CReset
        echo CBold & CCyan & "Value:" & CReset & "      " & vStr

  if not foundAny:
    let snap = tc.snapshot()
""")

p.new_file("tests/repl/lib/m353_imp.nash", "helper module of n353",
'''proc impAdd(a: int, b: int = 1): int =
  "Add two numbers.\\nSecond line."
  a + b

proc impFirst[T](xs: seq[T]): T =
  "First element."
  xs[0]

var impCounter = 5
''')

p.new_file("tests/repl/n353_inspect_imported.repl", "REPL transcript: ? of unqualified imported names",
"""import m353_imp
impAdd?
impFirst?
impCounter?
""")

p.new_file("tests/repl/n353_inspect_imported.expected", "expected output of n353",
"""~Procedure: && impAdd
~Signature: && proc impAdd(a: int, b: int = 1): int
~Docstring: && Add two numbers.
~Second line.
~Generic proc: && impFirst
~Signature: && proc impFirst[T]
~Docstring: && First element.
~Variable: && impCounter
~Type: && int
~Value: && 5
NOT: Expression:
""")

p.edit("ARCHITECTURE.md", "revision line",
"**Revision 71** (2026-12-06).",
"**Revision 72** (2026-12-06).")

p.edit("ARCHITECTURE.md", "history entry rev 72",
"helper `tests/repl/lib/m352_docs.nash`; not yet run).\n> Audience:",
"helper `tests/repl/lib/m352_docs.nash`; not yet run).\n"
"rev 72 = `import-inspect-doc`: `?name` of a proc, generic proc or variable that the current module reaches only through an import "
"(`import m`, `from m import x`; not in `globalScope.syms`) prints the same Signature / Docstring blocks as a local proc "
"(`inspectSymbol`, 21: `collectProcCandidates`, `collectModuleGenericProcs`, `lookupSym`); n353 (REPL transcript, helper `tests/repl/lib/m353_imp.nash`; not yet run).\n"
"> Audience:")

p.run()
