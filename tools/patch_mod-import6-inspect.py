#!/usr/bin/env python3
"""mod-import6-inspect: `?name` says which import a native name needs."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-import6-inspect", title="?name shows the needed import", requires=["mod-import5-docs"])
p.edit('src/21_repl_engine.nim', 'note helper',
'proc inspectSymbol(tc: TypeChecker, vm: VM, rawTarget: string) =\n',
'# Section 20: `?` still describes a native name that is not imported, and says which import makes it usable.\nproc printNeedsImport(owner: string) =\n  echo CBold & CCyan & "Module:" & CReset & "     " & owner & CDim & " (not imported: add \'import " & owner & "\')" & CReset\n\nproc inspectSymbol(tc: TypeChecker, vm: VM, rawTarget: string) =\n')
p.edit('src/21_repl_engine.nim', 'builtin note',
'      echo CBold & CCyan & "Docstring:" & CReset & "  " & doc.desc\n      break\n\n  if name in tc.types:\n',
'      echo CBold & CCyan & "Docstring:" & CReset & "  " & doc.desc\n      if not nativeNameShown(tc, name): printNeedsImport(nativeModuleOf(name))\n      break\n\n  if name in tc.types:\n')
p.edit('src/21_repl_engine.nim', 'type note',
'    else:\n      echo CBold & CCyan & "Definition:" & CReset & " " & $t\n\n  if name in tc.globalScope.syms:\n',
'    else:\n      echo CBold & CCyan & "Definition:" & CReset & " " & $t\n    if not nativeTypeShown(tc, name, t): printNeedsImport(nativeTypeOwner(name))\n\n  if name in tc.globalScope.syms:\n')
p.edit('src/21_repl_engine.nim', 'constant note',
'           " (ord = " & $info.slot & ", type = " & $info.typ & ")"\n    elif info.typ.kind == tkProc:\n      echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & name & CReset\n',
'           " (ord = " & $info.slot & ", type = " & $info.typ & ")"\n      if not nativeConstShown(tc, name, info): printNeedsImport("times")\n    elif info.typ.kind == tkProc:\n      echo CBold & CCyan & "Procedure:" & CReset & "  " & CBold & CYellow & name & CReset\n')
p.edit('ARCHITECTURE.md', 'revision',
'**Revision 65**',
'**Revision 66**')
p.edit('ARCHITECTURE.md', 'history',
'rev 65 = docs only (`mod-import5-docs`): manual (22) and section 20 describe the permanent gate; round 5 confirmed green.\n',
'rev 65 = docs only (`mod-import5-docs`): manual (22) and section 20 describe the permanent gate; round 5 confirmed green.\nrev 66 = `mod-import6-inspect`: `?name` of a `times` / `json` / `html` name that is not imported also prints which import it needs (21); REPL tests n340, n340b (not yet run).\n')
p.edit('ARCHITECTURE.md', 'item 11',
'    * `:modules` (21): native rows (`ModuleInfo.nativeName`, note `native`, path `(built in)`), also found through `curModule.moduleAliases` when the module is not a key of `tc.modules`; rows are ordered by path, then by name (the native rows share one path). `?alias` prints `(built in, native module)`; `?alias.name` of a builtin prints its `BuiltinDocs` row (`nativeModuleOwns`).\n',
"    * `:modules` (21): native rows (`ModuleInfo.nativeName`, note `native`, path `(built in)`), also found through `curModule.moduleAliases` when the module is not a key of `tc.modules`; rows are ordered by path, then by name (the native rows share one path). `?alias` prints `(built in, native module)`; `?alias.name` of a builtin prints its `BuiltinDocs` row (`nativeModuleOwns`).\n    * `?name` (21, rev 66): a builtin, type or `times` constant that is not visible is still described, followed by `Module: <m> (not imported: add 'import <m>')` (`printNeedsImport`).\n")
p.new_file('tests/repl/n340_inspect_not_imported.repl', 'REPL test',
'DateTime?\nmMar?\n?parseHtml\n?JsonNode\n')
p.new_file('tests/repl/n340_inspect_not_imported.expected', 'REPL test',
"~Type: && DateTime\n~Module: && add 'import times'\n~Enum Value: && mMar\n~Module: && add 'import times'\n~Built-in: && parseHtml\n~Module: && add 'import html'\n~Type: && JsonNode\n~Module: && add 'import json'\n")
p.new_file('tests/repl/n340b_inspect_imported.repl', 'REPL test',
'import times\nDateTime?\nmMar?\n?now\n')
p.new_file('tests/repl/n340b_inspect_imported.expected', 'REPL test',
'~Type: && DateTime\n~Enum Value: && mMar\n~Built-in: && now\nNOT: not imported\n')
p.run()
