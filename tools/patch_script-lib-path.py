#!/usr/bin/env python3
"""script-lib-path: getScrLibPath()."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("script-lib-path", title="getScrLibPath", requires=["script-paths"])
p.edit('src/10_typechecker_expr.nim', 'resolve at check time',
'      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line, e.callStd)\n',
'      # getScrLibPath(): only the checker knows which file a call is written in, so it becomes a string literal here. With no\n      # file (REPL, -e, stdin) it stays a builtin call and the VM (13) answers with nash\'s start directory.\n      if fnName == "getScrLibPath" and e.callArgs.len == 0 and tc.curFile.len > 0:\n        e[] = Expr(line: e.line, kind: ekStr, strVal: parentDir(normalizedPath(tc.curFile)), typ: tStr)[]\n        return e.typ\n      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line, e.callStd)\n')
p.edit('src/09_typechecker_builtins.nim', 'types',
'  of "getScriptPath", "getNashBinPath":\n',
'  of "getScriptPath", "getNashBinPath", "getScrLibPath":\n')
p.edit('src/13_vm_builtins.nim', 'eval',
'    of "getNashBinPath": return (true, Val(kind: vkStr, vStr: getAppDir()))\n',
'    of "getNashBinPath": return (true, Val(kind: vkStr, vStr: getAppDir()))\n    of "getScrLibPath": return (true, Val(kind: vkStr, vStr: nashScriptDir))   # file-less code only (see 10)\n')
p.edit('src/16_runner_docs.nim', 'name list',
'"getScriptPath", "getNashBinPath",\n',
'"getScriptPath", "getNashBinPath", "getScrLibPath",\n')
p.edit('src/16_runner_docs.nim', 'docs',
'  BuiltinDoc(name: "args", sig:',
'  BuiltinDoc(name: "getScrLibPath", sig: "getScrLibPath(): string", category: "OS/Env", desc: "Return the absolute directory of the file that contains this call, e.g. of an imported library."),\n  BuiltinDoc(name: "args", sig:')
p.edit('src/22_pager_manual.nim', 'manual',
'\n## 3. SOURCE BASICS\n',
"  getScrLibPath() is the directory of the file the call is written in: in\n  an imported library it is the library's directory. Code without a file\n  (REPL, -e, stdin) gets the same value as getScriptPath(); an `include`d\n  file counts as the file that includes it.\n\n## 3. SOURCE BASICS\n")
p.edit('ARCHITECTURE.md', 'revision',
'**Revision 68**',
'**Revision 69**')
p.edit('ARCHITECTURE.md', 'history',
'rev 68 = `script-paths`: core builtins `getScriptPath()` (main script directory; start directory for REPL / `-e` / stdin; global `nashScriptDir` in 12, set by 25) and `getNashBinPath()` (binary directory); n342, n342b (confirmed green).\n',
'rev 68 = `script-paths`: core builtins `getScriptPath()` (main script directory; start directory for REPL / `-e` / stdin; global `nashScriptDir` in 12, set by 25) and `getNashBinPath()` (binary directory); n342, n342b (confirmed green).\nrev 69 = `script-lib-path`: core builtin `getScrLibPath()` (directory of the file containing the call; rewritten to a literal by the checker (10), a VM builtin only for file-less code); n343, n343b (not yet run).\n')
p.edit('ARCHITECTURE.md', 'verified state',
'Last verified state (rev 68: 266 passed, REPL 10 tests, check_sync.py 48 / 244 / 250): `python3 run_tests.py --nash <binary>` reports 265 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/run_repl_tests.py` reports 9 tests, 0 failed; `python3 tools/check_sync.py` is in sync (48 lexer words, 242 builtins typed, 248 documented rows).\n',
'Last verified state (rev 68, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 266 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/run_repl_tests.py` reports 10 tests, 0 failed; `python3 tools/check_sync.py` is in sync (48 lexer words, 244 builtins typed, 250 documented rows).\n')
p.new_file('tests/new/lib/m343_lib.nash', 'test',
'let m343Top = getScrLibPath()\nproc m343Dir(): string = getScrLibPath()\n')
p.new_file('tests/new/n343_script_lib_path.nash', 'test',
'import m343_lib\necho extractFilename(m343Dir())\necho extractFilename(m343Top)\necho extractFilename(getScrLibPath())\necho getScrLibPath() == getScriptPath()\n')
p.new_file('tests/new/n343_script_lib_path.expected', 'test',
'lib\nlib\nnew\ntrue\n')
p.new_file('tests/repl/lib/m343_replib.nash', 'test',
'proc m343ReplDir(): string = getScrLibPath()\n')
p.new_file('tests/repl/n343b_script_lib_path.repl', 'test',
'import m343_replib\nextractFilename(m343ReplDir())\ngetScrLibPath() == getScriptPath()\n')
p.new_file('tests/repl/n343b_script_lib_path.expected', 'test',
'~lib\n~true\n')
p.run()
