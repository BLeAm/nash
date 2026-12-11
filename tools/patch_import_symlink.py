#!/usr/bin/env python3
"""import-symlink: follow symbolic links when resolving import / include."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-import-symlink", title="import/include follow symbolic links")

# base commit seen by the author: b3a0256

p.edit('src/11_typechecker_stmt.nim', 'realFileOf + knownPath',
'# CONTRACT(11->importers): `import`, `include`, `export` and the `*` pre-scan all resolve through here.',
'# The file a path really names (symbolic links followed); the path itself when that cannot be determined.\nproc realFileOf(path: string): string =\n  try: normalizedPath(expandFilename(path))\n  except OSError: path\n\n# INVARIANT: one file has one module path. A file reached again through another (symbolic link) path gets the path it\n# was first loaded by, so tc.modules / loadedModules / loadingStack stay keyed by plain paths.\nproc knownPath(tc: TypeChecker, path: string): string =\n  let real = realFileOf(path)\n  for k in tc.loadingStack:\n    if realFileOf(k) == real: return k\n  for k in tc.loadedModules.keys:\n    if realFileOf(k) == real: return k\n  path\n\n# CONTRACT(11->importers): `import`, `include`, `export` and the `*` pre-scan all resolve through here.')

p.edit('src/11_typechecker_stmt.nim', 'resolver returns the known path',
'      if fileExists(c): return normalizedPath(absolutePath(c))\n',
'      if fileExists(c): return tc.knownPath(normalizedPath(absolutePath(c)))\n')

p.edit('src/11_typechecker_stmt.nim', 'star pre-scan searches next to the real file',
'        let sub = parseProgram(readFile(absPath), absPath)\n        tc.dirStack.add(parentDir(absPath))\n',
'        let sub = parseProgram(readFile(absPath), absPath)\n        tc.dirStack.add(parentDir(realFileOf(absPath)))\n')

p.edit('src/11_typechecker_stmt.nim', 'include searches next to the real file',
'  tc.loadingStack.add(absPath)\n  tc.dirStack.add(parentDir(absPath))\n  try:\n    for st in subStmts: tc.checkStmt(st)\n',
'  tc.loadingStack.add(absPath)\n  tc.dirStack.add(parentDir(realFileOf(absPath)))\n  try:\n    for st in subStmts: tc.checkStmt(st)\n')

p.edit('src/11_typechecker_stmt.nim', 'the written name stays the module alias',
'      let item = if idx < s.impItems.len: s.impItems[idx] else: ImportItem(path: raw)\n',
'      var item = if idx < s.impItems.len: s.impItems[idx] else: ImportItem(path: raw)\n')

p.edit('src/11_typechecker_stmt.nim', 'alias from the written name',
'      let absPath = tc.resolveImportPath(raw, s.line)\n      if absPath in tc.loadingStack:\n',
'      let absPath = tc.resolveImportPath(raw, s.line)\n      # another name of an already loaded file must still bind under the name written here\n      if item.alias.len == 0: item.alias = splitFile(raw).name\n      if absPath in tc.loadingStack:\n')

p.edit('src/11_typechecker_stmt.nim', 'import searches next to the real file',
'      tc.loadingStack.add(absPath)\n      tc.dirStack.add(parentDir(absPath))\n      # INVARIANT',
'      tc.loadingStack.add(absPath)\n      tc.dirStack.add(parentDir(realFileOf(absPath)))\n      # INVARIANT')

p.edit('src/16_runner_docs.nim', 'runScript: imports start at the real script directory',
'proc runScript(src, path: string, scriptArgs: seq[string]): int =\n  let absPath = if path.len > 0: absolutePath(path) else: ""\n  let baseDir = if absPath.len > 0: parentDir(absPath) else: getCurrentDir()\n',
'proc runScript(src, path: string, scriptArgs: seq[string]): int =\n  let absPath = if path.len > 0: absolutePath(path) else: ""\n  let baseDir = if absPath.len > 0: parentDir(realFileOf(absPath)) else: getCurrentDir()\n')

p.edit('src/16_runner_docs.nim', 'checkScript: imports start at the real script directory',
'proc checkScript(src, path: string): int =\n  let absPath = if path.len > 0: absolutePath(path) else: ""\n  let baseDir = if absPath.len > 0: parentDir(absPath) else: getCurrentDir()\n',
'proc checkScript(src, path: string): int =\n  let absPath = if path.len > 0: absolutePath(path) else: ""\n  let baseDir = if absPath.len > 0: parentDir(realFileOf(absPath)) else: getCurrentDir()\n')

p.edit('src/25_cli_main.nim', '-i: imports start at the real script directory',
'    let tc = newTypeChecker(parentDir(absPath))\n',
'    let tc = newTypeChecker(parentDir(realFileOf(absPath)))\n')

p.edit('ARCHITECTURE.md', 'revision',
'**Revision 109** (2026-12-11).',
'**Revision 110** (2026-12-11).')

p.edit('ARCHITECTURE.md', 'history',
'rev 109 = docs only, `docs-bin7c-confirm`: `bin-7c-bytes-sink` (rev 108) confirmed green by the maintainer (368 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); the 10 MB `readBytes` script now needs a maximum RSS of 14024 KB (see 21.8.5). No source change.\n',
'rev 109 = docs only, `docs-bin7c-confirm`: `bin-7c-bytes-sink` (rev 108) confirmed green by the maintainer (368 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); the 10 MB `readBytes` script now needs a maximum RSS of 14024 KB (see 21.8.5). No source change.\nrev 110 = `import-symlink` (NOT yet run by the maintainer): `import` / `include` search next to the real file when the script or module was reached through a symbolic link; one file is one module however it is linked (19.4); `tools/run_symlink_tests.py`.\n')

p.edit('ARCHITECTURE.md', '6.5',
'  and `tc.loadingStack`.\n',
'  and `tc.loadingStack`. Symbolic links are followed (19.4).\n')

p.edit('ARCHITECTURE.md', '19.4',
'`./x` and `../x` are looked up only in the directory of the current file; an absolute path is used as is. The result is normalised (19.6, Round 8 notes).\n',
'`./x` and `../x` are looked up only in the directory of the current file; an absolute path is used as is. The result is normalised (19.6, Round 8 notes).\n\n**Symbolic links (rev 110).**\n* "Directory of the current file" is the directory of the REAL file (`realFileOf`, 11). A script linked into `~/bin` finds the modules next to its target; the directory of the link and its `lib/` are no longer searched (the working directory, `NASH_PATH` and the application directories are unchanged). The same holds for a linked module and for `include`.\n* One file is one module. `knownPath` (11) returns the path a file was first loaded by, so a second link to it does not run it again. Each `import` still binds the name written in the statement (`import two` is `two.x`, even if `two.nash` links to an already imported `one.nash`).\n* Module paths themselves are not rewritten: error messages and `getScrLibPath(false)` keep the path through which the file was reached. `getScriptPath()` and `getScrLibPath()` resolve links by default as before.\n* Tests: `python3 tools/run_symlink_tests.py --nash <binary>` (POSIX; `run_tests.py` does not run it). On Windows `expandFilename` does not follow links (not tested).\n')

p.edit('ARCHITECTURE.md', 'known gaps',
'; symbolic links are not resolved, so two links to one file are two modules.',
'.')

p.edit('ARCHITECTURE.md', 'decision log',
'| (rev 104, section 21.8) Read-only builtins that need a `seq[Val]` (`elemsOf`, `reversed`, `zip`, `deduplicate`) call `sqCopyElems`, which never changes the mode; only `sqElems` converts a packed seq in place (D8 I5 fallback) and it is used only for `seq[string]` arguments | `foldl`, `any`, `all`, `sort` of a 10 MB buffer would otherwise turn it into 240 MB for good; `sort` writes back with `sqAssign`, which packs again when every value is a byte | `sqCopyElems` of a packed seq still allocates the expanded `seq[Val]` for the duration of the call |\n',
'| (rev 104, section 21.8) Read-only builtins that need a `seq[Val]` (`elemsOf`, `reversed`, `zip`, `deduplicate`) call `sqCopyElems`, which never changes the mode; only `sqElems` converts a packed seq in place (D8 I5 fallback) and it is used only for `seq[string]` arguments | `foldl`, `any`, `all`, `sort` of a 10 MB buffer would otherwise turn it into 240 MB for good; `sort` writes back with `sqAssign`, which packs again when every value is a byte | `sqCopyElems` of a packed seq still allocates the expanded `seq[Val]` for the duration of the call |\n| (rev 110, section 19.4) Imports are searched next to the real file of a symbolic link; module paths stay as reached and `knownPath` (11) maps another link to the same file onto the first path | a linked script must find its own modules; keeping the reached path leaves `curFile`, `ownerFile` and `getScrLibPath(false)` as they were and needs no new `TypeChecker` field (no `TcSnapshot` change) |\n')

p.new_file("tools/run_symlink_tests.py", "symlink tests",
'#!/usr/bin/env python3\n"""\nSymlink tests for module resolution (run_tests.py cannot do this: imports are resolved before a script\ncould create its own links). Builds a throw-away tree and runs the binary on it. POSIX only.\n\n    python3 tools/run_symlink_tests.py --nash <binary>\n"""\nimport argparse\nimport os\nimport shutil\nimport subprocess\nimport sys\nimport tempfile\n\nFILES = {\n    "proj/main.nash": \'import lib/somelib\\necho somelib.hello()\\ninclude "./extra"\\necho extra\\necho getScriptPath()\\n\',\n    "proj/lib/somelib.nash": \'proc hello(): string = "hello from somelib"\\n\',\n    "proj/extra.nash": \'let extra = "included"\\n\',\n    "store/linked.nash": \'import helper\\nproc info(): string = helper.name()\\n\'\n                         \'proc here(): string = getScrLibPath()\\nproc via(): string = getScrLibPath(false)\\n\',\n    "store/helper.nash": \'proc name(): string = "helper next to the real file"\\n\',\n    "proj2/mod.nash": \'import linked\\necho linked.info()\\necho linked.here()\\necho linked.via()\\n\',\n    "proj3/one.nash": \'echo "loaded"\\nproc f(): int = 1\\n\',\n    "proj3/main.nash": \'import one\\nimport two\\necho one.f() + two.f()\\n\',\n}\nLINKS = {                                   # link -> target, relative to the link\'s directory\n    "bin/tool": "../proj/main.nash",\n    "bin/tool2": "tool",                    # a chain of two links\n    "proj2/linked.nash": "../store/linked.nash",\n    "proj3/two.nash": "one.nash",\n}\n\n\ndef main():\n    ap = argparse.ArgumentParser()\n    ap.add_argument("--nash", required=True)\n    nash = os.path.abspath(ap.parse_args().nash)\n    root = os.path.realpath(tempfile.mkdtemp(prefix="nash_symlink_"))\n    try:\n        for rel, text in FILES.items():\n            p = os.path.join(root, rel)\n            os.makedirs(os.path.dirname(p), exist_ok=True)\n            with open(p, "w", encoding="utf-8") as f:\n                f.write(text)\n        for rel, target in LINKS.items():\n            p = os.path.join(root, rel)\n            os.makedirs(os.path.dirname(p), exist_ok=True)\n            os.symlink(target, p)\n        env = dict(os.environ)\n        env.pop("NASH_PATH", None)\n        env.pop("PWD", None)\n        script = ["hello from somelib", "included", root + "/proj"]\n        cases = [\n            ("script run through a link", ["../bin/tool"], "store", script),\n            ("script run through a chain of links", ["../bin/tool2"], "store", script),\n            ("--check through a link", ["--check", "../bin/tool"], "store", ["Type check passed."]),\n            ("imported module that is a link", ["mod.nash"], "proj2",\n             ["helper next to the real file", root + "/store", root + "/proj2"]),\n            ("two names of one file are one module", ["main.nash"], "proj3", ["loaded", "2"]),\n        ]\n        failed = 0\n        for name, args, cwd, want in cases:\n            r = subprocess.run([nash] + args, cwd=os.path.join(root, cwd), env=env, capture_output=True,\n                               text=True, timeout=30)\n            got = r.stdout.splitlines()\n            if r.returncode == 0 and got == want:\n                print("ok   %s" % name)\n            else:\n                failed += 1\n                print("FAIL %s (exit %d)\\n  want: %r\\n  got:  %r\\n%s" % (name, r.returncode, want, got, r.stderr))\n        print("\\n%d symlink test(s), %d failed" % (len(cases), failed))\n        return 1 if failed else 0\n    finally:\n        shutil.rmtree(root, ignore_errors=True)\n\n\nif __name__ == "__main__":\n    sys.exit(main())\n')

p.run()
