#!/usr/bin/env python3
"""
Round 8 `mod-8-search-paths` of the module system (ARCHITECTURE.md section 19): search paths for
import / include / export.

    python3 tools/patch_mod-8-search-paths.py --dry-run
    python3 tools/patch_mod-8-search-paths.py

Source change: `resolveImportPath` (src/11_typechecker_stmt.nim) only (+ three small helpers in front of it).
Tests: n295, n295b, n296, n297, n297b (helper modules in tests/new/lib/). Docs: ARCHITECTURE.md (rev 54, 19.4-19.6).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-8-search-paths",
          title="module search order (file dir, lib/, cwd, NASH_PATH, app std/lib), ./ and ../, directory packages",
          requires=["mod-7-include-export"])

# base commit seen by the author: d47e179 (branch dev-import_namespace)

SRC = "src/11_typechecker_stmt.nim"
DOC = "ARCHITECTURE.md"

# ----------------------------------------------------------------------------------------------------------------------
# 1. resolveImportPath (11)
# ----------------------------------------------------------------------------------------------------------------------
p.edit(SRC, "resolveImportPath: new search order, ./ ../ absolute, directory packages, searched-list error",
"""proc resolveImportPath(tc: TypeChecker, raw: string, line: int): string =
  var fileNames: seq[string]
  if raw.endsWith(".nash") or raw.endsWith(".nsh"): fileNames = @[raw]
  else: fileNames = @[raw & ".nash", raw & ".nsh"]
  var candidates: seq[string]
  for fname in fileNames:
    if tc.dirStack.len > 0:
      candidates.add(tc.dirStack[^1] / fname)
    candidates.add(getCurrentDir() / fname)
  for c in candidates:
    if fileExists(c): return absolutePath(c)
  cfail("ImportError", "Module not found: '" & raw & "'", line, tc.curFile)
""",
"""# Files that `raw` can name inside `dir` (an empty `dir` means `raw` is already a full path): `raw.nash`, `raw.nsh`,
# then the package form `raw/<last component>.nash|.nsh` when `raw` is a directory. A name with an explicit extension is one file.
proc importCandidatesIn(dir, raw: string): seq[string] =
  let stem = if dir.len == 0: raw else: dir / raw
  if raw.endsWith(".nash") or raw.endsWith(".nsh"): return @[stem]
  result = @[stem & ".nash", stem & ".nsh"]
  let last = extractFilename(raw)
  if last.len > 0 and dirExists(stem):
    result.add(stem / (last & ".nash"))
    result.add(stem / (last & ".nsh"))

proc addSearchDir(dirs: var seq[string], d: string) =
  if d.len == 0: return
  let n = normalizedPath(absolutePath(d))
  if n notin dirs: dirs.add(n)

# NOTE(design): search order of 19.4 for a plain name (`foo`, `lib/foo`): the importing file's directory (the working
# directory when there is no current file, as in the REPL), its `lib/`, the working directory, the `NASH_PATH` entries, then
# `std/` and `lib/` next to the nash binary. A directory is searched once even if two steps name it.
proc importSearchDirs(tc: TypeChecker): seq[string] =
  let base = if tc.dirStack.len > 0: tc.dirStack[^1] else: getCurrentDir()
  addSearchDir(result, base)
  addSearchDir(result, base / "lib")
  addSearchDir(result, getCurrentDir())
  for d in getEnv("NASH_PATH").split(PathSep):
    addSearchDir(result, d)
  for sub in ["std", "lib"]:
    let d = getAppDir() / sub
    if dirExists(d): addSearchDir(result, d)

# CONTRACT(11->importers): `import`, `include`, `export` and the `*` pre-scan all resolve through here. The result is
# normalised (no `..`, no `./`) because the absolute path is the key of tc.modules / tc.loadedModules / tc.loadingStack.
# `./x` and `../x` are looked up only relative to the importing file; an absolute path is used as is.
proc resolveImportPath(tc: TypeChecker, raw: string, line: int): string =
  let isAbs = isAbsolute(raw)
  let isRel = raw.startsWith("./") or raw.startsWith("../")
  var dirs: seq[string]
  if isAbs: dirs = @[""]
  elif isRel: addSearchDir(dirs, if tc.dirStack.len > 0: tc.dirStack[^1] else: getCurrentDir())
  else: dirs = tc.importSearchDirs()
  for d in dirs:
    for c in importCandidatesIn(d, raw):
      if fileExists(c): return normalizedPath(absolutePath(c))
  var msg = "Module not found: '" & raw & "' (searched: " & (if isAbs: "absolute path" else: dirs.join(", "))
  if not isAbs and not isRel and getEnv("NASH_PATH").len == 0: msg.add("; NASH_PATH is not set")
  msg.add(")")
  cfail("ImportError", msg, line, tc.curFile)
""")

# ----------------------------------------------------------------------------------------------------------------------
# 2. tests (helper modules live in tests/new/lib/, never run directly)
# ----------------------------------------------------------------------------------------------------------------------
# n295: `lib/` next to the importing file; the file's own directory wins over its lib/
p.new_file("tests/new/n295_search_lib.nash", "test: lib/ lookup and precedence (own dir before lib/)",
"""# a plain name is found in lib/ next to the importing file; the importer's own directory wins over its lib/
import outer295
echo outer295Sum()
echo outer295Which()
""")
p.new_file("tests/new/n295_search_lib.expected", "expected output of n295",
"""42
dir
""")
p.new_file("tests/new/lib/outer295.nash", "n295 helper: imports through its own lib/",
"""import inner295
import prec295
proc outer295Sum(): int = inner295Val() + 1
proc outer295Which(): string = prec295Which()
""")
p.new_file("tests/new/lib/prec295.nash", "n295 helper: found in the importer's own directory",
"""proc prec295Which(): string = "dir"
""")
p.new_file("tests/new/lib/lib/inner295.nash", "n295 helper: only reachable through lib/ next to outer295.nash",
"""proc inner295Val(): int = 41
""")
p.new_file("tests/new/lib/lib/prec295.nash", "n295 helper: shadowed by lib/prec295.nash (own directory first)",
"""proc prec295Which(): string = "lib"
""")

# n295b: include uses the same search order
p.new_file("tests/new/n295b_include_lib.nash", "test: include resolves through lib/ too",
"""# include uses the same search order as import
include inc295
echo inc295Val()
""")
p.new_file("tests/new/n295b_include_lib.expected", "expected output of n295b",
"""7
""")
p.new_file("tests/new/lib/inc295.nash", "n295b helper",
"""proc inc295Val(): int = 7
""")

# n296: directory package
p.new_file("tests/new/n296_package_dir.nash", "test: import pkg finds pkg/pkg.nash",
"""# `import pkg296` finds lib/pkg296/pkg296.nash; the package imports a sibling file of its own directory
import pkg296
echo pkg296Name()
echo pkg296Twice(21)
""")
p.new_file("tests/new/n296_package_dir.expected", "expected output of n296",
"""pkg296
42
""")
p.new_file("tests/new/lib/pkg296/pkg296.nash", "n296 helper: the package module",
"""import helper296
proc pkg296Name(): string = "pkg296"
proc pkg296Twice(x: int): int = helper296Double(x)
""")
p.new_file("tests/new/lib/pkg296/helper296.nash", "n296 helper: sibling of the package module",
"""proc helper296Double(x: int): int = x * 2
""")

# n297: ./ and ../ relative to the importing file
p.new_file("tests/new/n297_relative_import.nash", "test: ./x and ../x relative to the importing file",
"""# deep297 imports "../sibling297" and "./leaf297": both are resolved against deep297's own directory
import lib/rel297/deep/deep297
echo deep297Sum()
""")
p.new_file("tests/new/n297_relative_import.expected", "expected output of n297",
"""42
""")
p.new_file("tests/new/lib/rel297/deep/deep297.nash", "n297 helper: uses ../ and ./",
"""import "../sibling297"
import "./leaf297"
proc deep297Sum(): int = sibling297Val() + leaf297Val()
""")
p.new_file("tests/new/lib/rel297/sibling297.nash", "n297 helper: reached by ../",
"""proc sibling297Val(): int = 30
""")
p.new_file("tests/new/lib/rel297/deep/leaf297.nash", "n297 helper: reached by ./",
"""proc leaf297Val(): int = 12
""")

# n297b: not found lists the searched directories
p.new_file("tests/new/n297b_missing_module.nash", "test: Module not found lists the searched locations",
"""# expect-error: 'n297_missing' (searched:
import n297_missing
""")

# ----------------------------------------------------------------------------------------------------------------------
# 3. ARCHITECTURE.md (R8): revision, history, work board, 19.4, 19.5, 19.6 (+ Round 8 notes)
# ----------------------------------------------------------------------------------------------------------------------
p.edit(DOC, "revision number",
"""**Revision 53** (2026-12-04).""",
"""**Revision 54** (2026-12-04).""")

p.edit(DOC, "history entry rev 54",
"""(222 passed, green: expected 222 tests, in sync: 48 lexer words, 242 builtins typed, 248 documented rows).
> Audience:""",
"""(222 passed, green: expected 222 tests, in sync: 48 lexer words, 242 builtins typed, 248 documented rows).
rev 54 = modules round 8 `mod-8-search-paths`: `resolveImportPath` (11) searches the importing file's directory, its `lib/`, the working directory, the `NASH_PATH` entries, then `std/` and `lib/` next to the binary; `./x` / `../x` are strictly relative to the importing file, an absolute path is used as is, `import pkg` finds `pkg/pkg.nash` when `pkg` is a directory, resolved paths are normalised (`..` no longer creates a second `tc.modules` key), `Module not found` lists the searched directories; `include`, `export` and the `*` pre-scan share the resolver (11; 19.4-19.6); tests n295-n297b added (expected: 227 tests = 222 + 5 new, not yet run by the maintainer; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows).
> Audience:""")

p.edit(DOC, "work board: round 8/10",
"""in progress: round 7/10 delivered (rev 53; status: 19.6)""",
"""in progress: round 8/10 delivered (rev 54; status: 19.6)""")

p.edit(DOC, "19.4: search order now matches the round 8 plan",
"""Module lookup order for `import foo/bar` (when not an explicit relative `./` or `../` or absolute path):
1. Directory of the current file (`tc.dirStack[^1]`, if any)
2. Current working directory (`getCurrentDir()`)
3. `lib/` subdirectory next to the current file (`tc.dirStack[^1] / "lib"`)
4. Colon-separated directories in environment variable `NASH_PATH` (if set)
5. Standard library directory next to the `nash` binary (`getAppDir() / "std"` and `getAppDir() / "lib"`, if they exist)
Extensions tried in each directory: `.nash`, `.nsh` (unless already ending in `.nash`/`.nsh`).
""",
"""Module lookup order for `import foo/bar` (when not an explicit relative `./` or `../` or absolute path). `import`, `include`, `export` and the `*` pre-scan all use `resolveImportPath` (11):
1. Directory of the current file (`tc.dirStack[^1]`; the working directory when there is no current file, e.g. in the REPL)
2. `lib/` subdirectory next to the current file (`tc.dirStack[^1] / "lib"`)
3. Current working directory (`getCurrentDir()`)
4. Directories in environment variable `NASH_PATH` (if set; separated by `PathSep`, empty entries skipped)
5. Standard library directories next to the `nash` binary (`getAppDir() / "std"` and `getAppDir() / "lib"`, if they exist)
Extensions tried in each directory: `.nash`, `.nsh` (unless already ending in `.nash`/`.nsh`). If `foo/bar` is a directory, `foo/bar/bar.nash` / `.nsh` is tried after the plain file names of the same directory (package form).
`./x` and `../x` are looked up only in the directory of the current file; an absolute path is used as is. The result is normalised (19.6, Round 8 notes).
""")

p.edit(DOC, "19.5 round 8: delivered tests",
"""  * **Tests:** `n295`–`n297` (`lib/` lookup, directory package `pkg/pkg.nash`, relative `../` import, `NASH_PATH` via `putEnv` or test layout).""",
"""  * **Tests:** `n295`–`n297` (`lib/` lookup, directory package `pkg/pkg.nash`, relative `../` import, `NASH_PATH` via `putEnv` or test layout). Delivered as n295 (`lib/` next to the importing file, own directory before `lib/`), n295b (`include` through `lib/`), n296 (`import pkg` -> `pkg/pkg.nash`, the package imports a sibling), n297 (`\"../x\"` and `\"./x\"`), n297b (`Module not found` lists the searched directories); `NASH_PATH` has no automatic test (Nash has no `putEnv`, see the Round 8 notes).""")

p.edit(DOC, "19.6 status row of round 8",
"""| 8 | `mod-8-search-paths` | planned | n295–n297 | Files: `11, ARCHITECTURE.md` |""",
"""| 8 | `mod-8-search-paths` | delivered (rev 54, base `d47e179`) — not yet run by the maintainer (expected: 227 tests = 222 + 5 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n295–n297, n295b, n297b | Files: `11, ARCHITECTURE.md` (+ helper modules in `tests/new/lib/`); `resolveImportPath` rewritten, new helpers `importCandidatesIn` / `addSearchDir` / `importSearchDirs` (11); order: file dir → its `lib/` → cwd → `NASH_PATH` → app `std/`, `lib/`; `./` `../` strict, absolute paths, `pkg/pkg.nash`, normalised result, searched-list error; no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps: see the Round 8 notes below |""")

p.edit(DOC, "19.6: Round 8 notes before 19.7",
"""### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)""",
"""**Round 8 notes (rev 54).**
* Order (11, `importSearchDirs`): directory of the importing file (`tc.dirStack[^1]`; the working directory when `dirStack` is empty), its `lib/`, the working directory, the `NASH_PATH` entries (`PathSep`-separated, empty entries skipped, relative entries are relative to the working directory), `getAppDir() / "std"` and `getAppDir() / "lib"` (only when they exist). A directory named twice is searched once. 19.4 used to put the working directory second; it now follows the Round 8 plan above (the project's own `lib/` wins over a stray file in the working directory). Behaviour change: before, the candidates alternated `dir/x.nash`, `cwd/x.nash`, `dir/x.nsh`, `cwd/x.nsh`; now every directory is tried completely (`.nash`, `.nsh`, package form) before the next one.
* Inside one directory (`importCandidatesIn`): `raw.nash`, `raw.nsh`, then, only when `raw` has no `.nash` / `.nsh` extension and `dir/raw` is a directory, `dir/raw/<last component of raw>.nash` / `.nsh` (`import pkg` -> `pkg/pkg.nash`, `import lib/pkg` -> `lib/pkg/pkg.nash`). A plain file wins over a package of the same name in the same directory.
* `./x` and `../x` are searched only in the importing file's directory (working directory without a current file); a path that `isAbsolute` is used as is (nothing is searched). These two forms are what `"../x"` / `"./x"` mean in `import "../x"` / `include "./x"`.
* CONTRACT: the returned path is `normalizedPath(absolutePath(file))`. The path is the key of `tc.modules`, `tc.loadedModules` and `tc.loadingStack`, so `lib/a` imported from two directories (or through `../`) is one module, and the circular-import text shows a clean path.
* Error: `ImportError: Module not found: 'x' (searched: <dir>, <dir>, ...)` lists every searched directory (an absolute path says `absolute path`); for a plain name it ends with `; NASH_PATH is not set` when the variable is empty. The text still starts with the old `Module not found: 'x'`.
* `include`, `export M` (when `M` is a path) and the star pre-scan of `include`d files (`includedHasStarExports`) call the same `resolveImportPath`, so they follow the new order.
* Not tested automatically: `NASH_PATH`, the application's `std/` / `lib/` and absolute paths (Nash has no `putEnv`/`getEnv` builtin and the runner cannot set the environment; absolute paths depend on the machine). Manual check for `NASH_PATH`: put `proc np297(): int = 1` into `/tmp/np/np297.nash`, then run a script with `import np297` and `echo np297()` as `NASH_PATH=/tmp/np <nash> script.nash`.
* Known gaps: only `/` separators are recognised for `./` and `../`; the parser's handling of `./` and `../` paths (07, `parseImportItem`, not changed here) is only exercised with quoted paths (n297); a `:`-separated `NASH_PATH` is split with `PathSep` of the build platform; the REPL has no current file, so it searches the working directory, its `lib/`, `NASH_PATH` and the application directories (completion of module names is Round 9); symbolic links are not resolved, so two links to one file are two modules.
* Next is Round 9 (`mod-9-repl`): regenerate `interfaces.txt` (new `importCandidatesIn` / `addSearchDir` / `importSearchDirs` in `11`), then provide `16, 17, 19, 21, 24, ARCHITECTURE.md`. `import <Tab>` completion can reuse `importSearchDirs(tc)` (11 comes before 19 in the include order).

### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)""")

p.run()
