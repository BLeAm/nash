#!/usr/bin/env python3
"""script-paths: getScriptPath() and getNashBinPath(). Base: 5ab8bbf (dev-getScr_Bin_path)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("script-paths", title="getScriptPath / getNashBinPath")
p.edit('src/12_vm_core.nim', 'script dir global',
'proc newVM(tc: TypeChecker, scriptArgs: seq[string] = @[]): VM =\n',
'# getScriptPath(): the directory of the main script, or the directory nash was started in (REPL, -e, stdin).\n# Set once by main() (25); a global because `:reset` (24) builds a new VM.\nvar nashScriptDir = ""\n\nproc newVM(tc: TypeChecker, scriptArgs: seq[string] = @[]): VM =\n')
p.edit('src/09_typechecker_builtins.nim', 'types',
'  of "getCurrentDir":\n    reqCount(0, 0); return (true, tStr)\n',
'  of "getCurrentDir":\n    reqCount(0, 0); return (true, tStr)\n  of "getScriptPath", "getNashBinPath":\n    reqCount(0, 0); return (true, tStr)\n')
p.edit('src/13_vm_builtins.nim', 'eval',
'    of "getCurrentDir": return (true, Val(kind: vkStr, vStr: getCurrentDir()))\n',
'    of "getCurrentDir": return (true, Val(kind: vkStr, vStr: getCurrentDir()))\n    of "getScriptPath": return (true, Val(kind: vkStr, vStr: nashScriptDir))\n    of "getNashBinPath": return (true, Val(kind: vkStr, vStr: getAppDir()))\n')
p.edit('src/16_runner_docs.nim', 'name list',
'"getCurrentDir", "setCurrentDir", "args", "quit",\n',
'"getCurrentDir", "setCurrentDir", "args", "quit",\n    "getScriptPath", "getNashBinPath",\n')
p.edit('src/16_runner_docs.nim', 'docs',
'  BuiltinDoc(name: "args", sig:',
'  BuiltinDoc(name: "getScriptPath", sig: "getScriptPath(): string", category: "OS/Env", desc: "Return the absolute directory of the main script (REPL, -e and stdin: the directory nash was started in)."),\n  BuiltinDoc(name: "getNashBinPath", sig: "getNashBinPath(): string", category: "OS/Env", desc: "Return the absolute directory that holds the nash binary."),\n  BuiltinDoc(name: "args", sig:')
p.edit('src/25_cli_main.nim', 'start dir',
'  let argv = commandLineParams()\n',
'  let argv = commandLineParams()\n  nashScriptDir = getCurrentDir()      # replaced below when a script file is run\n')
p.edit('src/25_cli_main.nim', '-i',
'    let absPath = absolutePath(path)\n',
'    let absPath = absolutePath(path)\n    nashScriptDir = parentDir(normalizedPath(absPath))\n')
p.edit('src/25_cli_main.nim', 'script',
'      quit(2)\n    quit(runScript(readFile(path), path, argv[1 .. ^1]))\n',
'      quit(2)\n    nashScriptDir = parentDir(normalizedPath(absolutePath(path)))\n    quit(runScript(readFile(path), path, argv[1 .. ^1]))\n')
p.edit('src/22_pager_manual.nim', 'manual',
'\n## 3. SOURCE BASICS\n',
"  getScriptPath() is the directory of the main script, also when an\n  imported module calls it; in the REPL, with -e and with stdin it is the\n  directory nash was started in (`-i script.nash`: the script's).\n  getNashBinPath() is the directory of the nash binary. Both are absolute.\n\n## 3. SOURCE BASICS\n")
p.edit('ARCHITECTURE.md', 'revision',
'**Revision 67**',
'**Revision 68**')
p.edit('ARCHITECTURE.md', 'history',
'rev 67 = `mod-import7-cleanup`: `from M import <Tab>` completes native and already loaded modules (19); `TypeChecker.strictStd` removed (08, 08b, 19, 21); work board and verified state updated; REPL tests n341, n341b (confirmed green).\n',
'rev 67 = `mod-import7-cleanup`: `from M import <Tab>` completes native and already loaded modules (19); `TypeChecker.strictStd` removed (08, 08b, 19, 21); work board and verified state updated; REPL tests n341, n341b (confirmed green).\nrev 68 = `script-paths`: core builtins `getScriptPath()` (main script directory; start directory for REPL / `-e` / stdin; global `nashScriptDir` in 12, set by 25) and `getNashBinPath()` (binary directory); n342, n342b (not yet run).\n')
p.edit('ARCHITECTURE.md', 'verified count',
'Last verified state (rev 67, 265 passed, REPL 9 tests): `python3 run_tests.py --nash <binary>` reports 265 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/run_repl_tests.py` reports 7 tests, 0 failed; `python3 tools/check_sync.py` is in sync (48 lexer words, 242 builtins typed, 248 documented rows).\n',
'Last verified state (rev 67, 265 passed, REPL 9 tests): `python3 run_tests.py --nash <binary>` reports 265 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/run_repl_tests.py` reports 9 tests, 0 failed; `python3 tools/check_sync.py` is in sync (48 lexer words, 242 builtins typed, 248 documented rows).\n')
p.new_file('tests/new/lib/m342_where.nash', 'test',
'proc libScriptDir(): string = getScriptPath()\n')
p.new_file('tests/new/n342_script_paths.nash', 'test',
'import m342_where\nlet here = getScriptPath()\necho extractFilename(here)\necho fileExists(here / "n342_script_paths.nash")\necho libScriptDir() == here\nlet bin = getNashBinPath()\necho dirExists(bin), " ", absolutePath(bin) == bin\nsetCurrentDir("..")\necho getScriptPath() == here\n')
p.new_file('tests/new/n342_script_paths.expected', 'test',
'new\ntrue\ntrue\ntrue true\ntrue\n')
p.new_file('tests/repl/n342b_script_path.repl', 'test',
':cd ..\nextractFilename(getScriptPath())\n')
p.new_file('tests/repl/n342b_script_path.expected', 'test',
'~repl\n')
p.run()
