#!/usr/bin/env python3
"""mod-import7-cleanup: from-import completion, strictStd removed, status docs."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-import7-cleanup", title="from-import completion, remove strictStd, status", requires=["mod-import6-inspect"])
p.edit('src/08_typechecker_core.nim', 'field',
'    strictStd: bool                      # section 20: always true (builtins of times/json/html need an import); mirrored in 21\n',
'')
p.edit('src/08_typechecker_core.nim', 'comment',
'# Defined in 08b (section 20): an error for a native stdlib type used without its import (only with strictStd).\n',
'# Defined in 08b (section 20): an error for a native stdlib type used without its import.\n')
p.edit('src/08_typechecker_core.nim', 'init',
'    genericProcs: initTable[string, seq[Stmt]](),\n    strictStd: true\n  )\n',
'    genericProcs: initTable[string, seq[Stmt]]()\n  )\n')
p.edit('src/08b_std_modules.nim', 'gate',
'if not tc.strictStd or tc.curModule.isNil: return true\n  for b',
'if tc.curModule.isNil: return true\n  for b')
p.edit('src/08b_std_modules.nim', 'type gate',
'if owner.len == 0 or not tc.strictStd or tc.curModule.isNil: return\n',
'if owner.len == 0 or tc.curModule.isNil: return\n')
p.edit('src/08b_std_modules.nim', 'const gate',
'if not tc.strictStd or not info.isEnumConst',
'if not info.isEnumConst')
p.edit('src/21_repl_engine.nim', 'snapshot field',
'    strictStd: bool # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field\n',
'')
p.edit('src/21_repl_engine.nim', 'snapshot capture',
"    curReexports: tc.curModule.reexports, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq\n    strictStd: tc.strictStd # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state\n",
"    curReexports: tc.curModule.reexports # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq\n")
p.edit('src/21_repl_engine.nim', 'snapshot restore',
'  tc.strictStd = s.strictStd # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state\n',
'')
p.edit('src/19_completion.nim', 'comment',
'# NOTE(design): under --strict-std (TypeChecker.strictStd) the identifier completion offers a native stdlib name (08b) only when the\n# current module may use it unqualified (the predicates of the type checker); with the gate off every name is offered, as before.\n',
'# NOTE(design): the identifier completion offers a native stdlib name (08b) only when the current module may use it\n# unqualified (the predicates of the type checker).\n')
p.edit('src/19_completion.nim', 'predicate',
'  if tc.isNil or not tc.strictStd or tc.curModule.isNil: return true\n  let owner = nativeTypeOwner(name)\n  if owner.len > 0:',
'  if tc.isNil or tc.curModule.isNil: return true\n  let owner = nativeTypeOwner(name)\n  if owner.len > 0:')
p.edit('src/19_completion.nim', 'predicate',
'  if tc.isNil or not tc.strictStd or tc.curModule.isNil: return true\n  let owner = nativeTypeOwner(name)\n  if owner.len == 0 or',
'  if tc.isNil or tc.curModule.isNil: return true\n  let owner = nativeTypeOwner(name)\n  if owner.len == 0 or')
p.edit('src/19_completion.nim', 'predicate',
'  if tc.isNil or not tc.strictStd or tc.curModule.isNil or not info.isEnumConst',
'  if tc.isNil or tc.curModule.isNil or not info.isEnumConst')
p.edit('src/19_completion.nim', 'from-import names',
'proc getCompletions(line: string, cursor: int, tc: TypeChecker): tuple[replaceStart: int, matches: seq[string]] =\n',
'# The names `from <spec> import` can list: a native module (registry, 08b) or a file module that this session has already\n# loaded. Tab never loads, checks or runs a module, so an unloaded file offers nothing.\nproc fromImportNames(spec: string, tc: TypeChecker): seq[string] =\n  var raw = spec.strip()\n  let asPos = raw.find(" as ")\n  if asPos >= 0: raw = raw[0 ..< asPos].strip()\n  raw = raw.strip(chars = {\'"\'})\n  if raw.len == 0: return @[]\n  let natName = resolveNativeModuleName(raw)\n  if natName.len > 0:\n    return moduleMemberNames(@[nativeModuleView(natName)])\n  if tc.isNil: return @[]\n  try:\n    let absPath = resolveImportPath(tc, raw, 0)\n    if absPath notin tc.modules: return @[]\n    let m = tc.modules[absPath]\n    result = moduleMemberNames(@[m])\n    for owner in nativeModuleNames():      # names the module forwards with `export <native>`\n      for name in moduleMemberNames(@[nativeModuleView(owner)]):\n        if forwardsNative(m, owner, name): addMemberName(result, name)\n    result.sort()\n  except CatchableError:\n    result = @[]\n\nproc getCompletions(line: string, cursor: int, tc: TypeChecker): tuple[replaceStart: int, matches: seq[string]] =\n')
p.edit('src/19_completion.nim', 'view helper',
'# Module names for `import <prefix>`: .nash',
"# A throw-away ModuleInfo of a native module, enough for moduleMemberNames (the checker's tables are not touched).\nproc nativeModuleView(name: string): ModuleInfo =\n  ModuleInfo(shortName: name, isNative: true, nativeName: name)\n\n# Module names for `import <prefix>`: .nash")
p.edit('src/19_completion.nim', 'from-import position',
'  # 1b. Module names after',
'  # 1a. `from M import a, b<Tab>`: the names of M\n  if trimmedHead.startsWith("from "):\n    let impPos = trimmedHead.find(" import ")\n    if impPos >= 0:\n      let listed = trimmedHead[impPos + " import ".len .. ^1].split(\',\')\n      let prefix = listed[^1].strip(leading = true, trailing = false)\n      var matches: seq[string]\n      if \' \' notin prefix:\n        var taken: seq[string]\n        for i in 0 ..< listed.high: taken.add(listed[i].strip())\n        for name in fromImportNames(trimmedHead["from ".len ..< impPos], tc):\n          if name.startsWith(prefix) and name notin taken: matches.add(name)\n      return (cursor - prefix.len, matches)\n\n  # 1b. Module names after')
p.edit('src/22_pager_manual.nim', 'manual completion',
'                    but not after include\n',
'                    but not after include\n  from M import <Tab>  names of a native module, or of a file module\n                    that this session has already loaded\n')
p.edit('src/22_pager_manual.nim', 'manual limits',
'  now` does not offer DateTime; the REPL does not complete the names after\n  `from times import`.\n',
'  now` does not offer DateTime.\n')
p.edit('src/22_pager_manual.nim', 'manual old limit',
'the REPL, `from M import <Tab>` does not complete the names of M, and a\n',
'the REPL, `from M import <Tab>` knows only loaded modules, and a\n')
p.edit('ARCHITECTURE.md', 'revision',
'**Revision 66**',
'**Revision 67**')
p.edit('ARCHITECTURE.md', 'history',
'rev 66 = `mod-import6-inspect`: `?name` of a `times` / `json` / `html` name that is not imported also prints which import it needs (21); REPL tests n340, n340b (not yet run).\n',
'rev 66 = `mod-import6-inspect`: `?name` of a `times` / `json` / `html` name that is not imported also prints which import it needs (21); REPL tests n340, n340b (not yet run).\nrev 67 = `mod-import7-cleanup`: `from M import <Tab>` completes native and already loaded modules (19); `TypeChecker.strictStd` removed (08, 08b, 19, 21); work board and verified state updated; REPL tests n341, n341b (not yet run).\n')
p.edit('ARCHITECTURE.md', 'verified',
'Last verified state (rev 64, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 265 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/run_repl_tests.py` reports 5 tests, 0 failed; `python3 tools/check_sync.py` is in sync (48 lexer words, 242 builtins typed, 248 documented rows).\n',
'Last verified state (rev 66, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 265 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/run_repl_tests.py` reports 7 tests, 0 failed; `python3 tools/check_sync.py` is in sync (48 lexer words, 242 builtins typed, 248 documented rows).\n')
p.edit('ARCHITECTURE.md', 'work board',
'| Native standard-library modules: `import times/json/html`, gated builtins, qualified calls & zero-arg `times.now` (patches `mod-import1` … `mod-import5`, plan in section 20) | Claude / Gemini | dev-native_builtin_mod_namespace | 04, 07, 08, 08b (new), 09, 10, 11, 15, 16, 19, 21, 22 | rounds 1-4 delivered (`mod-import1` rev 60, `mod-import2` rev 61, `mod-import3` rev 62, `mod-import4` rev 63); next: round 5 `mod-import5` |\n',
'| Native standard-library modules: `import times/json/html`, gated builtins, qualified calls & zero-arg `times.now` (patches `mod-import1` … `mod-import5`, plan in section 20) | Claude / Gemini | dev-native_builtin_mod_namespace | 04, 07, 08, 08b (new), 09, 10, 11, 15, 16, 19, 21, 22 | done: rounds 1-5 and follow-ups confirmed at rev 66 (265 tests, 7 REPL tests); rev 67 `mod-import7-cleanup` delivered, not yet run |\n')
p.edit('ARCHITECTURE.md', 'item 5',
'   Since rev 64 `TypeChecker.strictStd` (mirrored in `TcSnapshot`, 21) is always `true`; the field can be removed in a later cleanup.\n',
'   Rev 67 removed the transition field `TypeChecker.strictStd`; the gate has no switch.\n')
p.edit('ARCHITECTURE.md', 'decision repl',
'| (rev 63, section 20) The REPL shows a native module through the tables of a file module and reads the names without a scope entry (builtins, the `times` constants) from the 08b registry; under `strictStd` the identifier completion filters native names with the predicates of the type checker (`nativeVisible`, `nativeOwnerVisible`) | one source of truth (08b): completion, inspection and the gate cannot drift; no new `TypeChecker` field, so `TcSnapshot` is untouched; the highlighter needs nothing because a native alias is a key of `moduleAliases` |\n',
'| (rev 63, section 20) The REPL shows a native module through the tables of a file module and reads the names without a scope entry (builtins, the `times` constants) from the 08b registry; the identifier completion filters native names with the predicates of the type checker (`nativeVisible`, `nativeOwnerVisible`) | one source of truth (08b): completion, inspection and the gate cannot drift; no new `TypeChecker` field, so `TcSnapshot` is untouched; the highlighter needs nothing because a native alias is a key of `moduleAliases` |\n')
p.edit('ARCHITECTURE.md', 'item 11',
"    * `?name` (21, rev 66): a builtin, type or `times` constant that is not visible is still described, followed by `Module: <m> (not imported: add 'import <m>')` (`printNeedsImport`).\n",
"    * `?name` (21, rev 66): a builtin, type or `times` constant that is not visible is still described, followed by `Module: <m> (not imported: add 'import <m>')` (`printNeedsImport`).\n    * `from M import <Tab>` (19, rev 67, `fromImportNames`): names of a native module, or of a file module already in `tc.modules` (including names it forwards from a native module). Tab never loads a module.\n")
p.new_file('tests/repl/lib/m341_util.nash', 'REPL test',
'proc m341helper(): int = 1\n')
p.new_file('tests/repl/n341_from_import_complete.repl', 'REPL test',
':complete "from times import initDa"\n:complete "from times import now, DateT"\n:complete "from json import parseJ"\n:complete "from html as h import selectF"\n')
p.new_file('tests/repl/n341_from_import_complete.expected', 'REPL test',
'~initDateTime\n~DateTime\n~parseJson\n~selectFirst\n')
p.new_file('tests/repl/n341b_from_loaded_complete.repl', 'REPL test',
'import m341_util\n:complete "from m341_util import m341"\n')
p.new_file('tests/repl/n341b_from_loaded_complete.expected', 'REPL test',
'~m341helper\n')
p.run()
