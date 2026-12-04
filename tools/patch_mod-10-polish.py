#!/usr/bin/env python3
"""
Round 10 of the module system (ARCHITECTURE.md section 19): `mod-10-polish`.

  * src/22_pager_manual.nim : the `:full_help` manual describes the module system (section 9 rewritten),
                              the REPL module features (section 12) and the module limits (section 13)
  * tools/check_sync.py     : new check 6 on ManualSource (78 columns, numbered headings, placeholders, fences)
  * tests/new/n300-n302     : three end-to-end module tests (+ helper modules in tests/new/lib/m30x_*.nash)
  * ARCHITECTURE.md         : revision 57; sections 6 (6.3, new 6.5), 8, 12, 13, 15, 17, 19 (19.2, 19.5, 19.6 + Round 10 notes)

No compiler source changes, no new TypeChecker / TypeScope field (TcSnapshot unchanged).
Run from the repository root:  python3 tools/patch_mod-10-polish.py --dry-run   then without the flag.
Afterwards:  python3 tools/check_sync.py ; build ; python3 run_tests.py --nash <binary>   (expected: 231 tests)

# base commit seen by the author: not given with the task (sources = uploaded snapshot after the green rev 56 run).
# `requires` is empty on purpose: the earlier module patches are already merged into master (14.10).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-10-polish",
          title="modules round 10: :full_help manual, check_sync manual check, 3-level module tests, docs",
          requires=[])

# ======================================================================================================
# 1. src/22_pager_manual.nim  (ManualSource)
# ======================================================================================================
M = "src/22_pager_manual.nim"

p.edit(M, "manual 3: contextual word `as` is also used by import",
r"""  Contextual words: as (in `except T as e`), ref.
""",
r"""  Contextual words: as (in `except T as e` and `import M as A`), ref.
""")

p.edit(M, "manual 9: MODULES section rewritten",
r"""## 9. MODULES
  import helpers      import lib/util      import "dir/file.nash"
  import a, b
  The file is looked up as name.nash then name.nsh, first next to the
  importing file, then in the current directory. Import is allowed only at
  top level, a module is loaded once, a circular import is an error. All
  names of a module are merged into one scope (no namespaces yet): a later
  definition silently wins.
""",
r"""## 9. MODULES
  A module is a .nash (or .nsh) file checked in its own scope. `m.name` is
  resolved before the program runs, so modules cost nothing at run time.
```
import helpers                  # helpers.f(1) and f(1)
import lib/util, "dir/x.nash"   # a path; the modules are named util, x
import lib/math as m            # m.sin(x)
import util except tmp, Tmp     # every exported name but these
from lib/math import sin, cos   # sin, cos unqualified; math.cos(x) too
from lib/math as m import nil   # qualified only: m.sin(x)
include "snippets/head.nash"    # the file's text, in THIS scope
export util                     # re-export (also: export util except a)
```
  Qualified      m.x (read, assign, m.x += 1), m.f(a), m.f[int](a), m.T,
                 m.Box[int], m.Obj(x: 1), m.Color.red, `except m.Err`,
                 `x of m.T`. A local variable named like a module hides
                 the module name in that scope.
  Visibility     a module that marks one declaration with `*` (proc,
                 iterator, func, converter, var, let, const, type, field:
                 `id*: int`) exports ONLY the marked ones; a module
                 without any `*` exports everything. A private object
                 field cannot be read or built outside its module. The
                 main script is never strict.
  Names          a name declared in the current file hides an imported
                 one. Procs of one name from several modules form one
                 overload set (the same signature twice is an `ambiguous
                 call`). A variable or type that two imports provide is an
                 `Ambiguous identifier` / `Ambiguous type` error: write
                 m.x, or use except / from import.
  Search         `import foo/bar` tries foo/bar.nash, foo/bar.nsh, then
                 foo/bar/bar.nash in: the importing file's directory, its
                 lib/, the current directory, the NASH_PATH directories,
                 std/ and lib/ next to the nash binary. "./x" and "../x"
                 are relative to the importing file only, an absolute path
                 is used as is. `Module not found` lists the directories.
  Rules          import, include and export are top-level only. A module
                 runs once however often it is imported; a circular import
                 or include is an error. `include` shares the private names
                 of the including file and runs again at every execution.
                 `export M` needs M imported first and forwards ALL of its
                 exports.
  REPL           alias.<Tab>, import <Tab>, ?alias, ?alias.name, :modules
                 and :complete: see section 12.
""")

p.edit(M, "manual 12: Tab completion of modules",
r"""                    user procs whose first parameter has that type
""",
r"""                    user procs whose first parameter has that type
  alias.<Tab>       the exported names of an imported module (a local
                    variable of that name wins)
  import <Tab>      module files (without extension) and directories of the
                    search path (section 9); also include, from, export
""")

p.edit(M, "manual 12: ?alias introspection",
r"""                    builtin, type or expression (`xs?` lists its methods)
""",
r"""                    builtin, type or expression (`xs?` lists its methods)
  ?alias            an imported module: file, import filters, its exports
  ?alias.name       one member: signature, value, type or documentation
""")

p.edit(M, "manual 12: :modules command",
r"""  :types            user types (enums, objects, aliases)
""",
r"""  :types            user types (enums, objects, aliases)
  :modules          loaded modules: alias, number of exports and notes
                    (strict (*), qualified only, from:, except:,
                    re-exports, indirect)
""")

p.edit(M, "manual 12: :complete command",
r"""  :ast <code>       statement kinds of the parsed code
""",
r"""  :ast <code>       statement kinds of the parsed code
  :complete <line>  print the Tab completions of a line (no terminal
                    needed; put the line in double quotes to keep spaces)
""")

p.edit(M, "manual 12: rollback also covers imports and :load",
r"""  A failed input is rolled back: the session keeps its previous state.
""",
r"""  A failed input (also a failed import or :load) is rolled back: the
  session keeps its previous state.
""")

p.edit(M, "manual 13: module namespaces exist now",
r"""  aliases, no module namespaces (imports merge names), no upcasting of ref
""",
r"""  aliases, no upcasting of ref
""")

p.edit(M, "manual 13: module limits paragraph",
r"""  Sets: `{}` is an empty Table; keys/hasKey/values still typecheck on a set;
""",
r"""  Modules: names, procs and variables are per module, but TYPES and
  converters are not: all modules share one type registry, so two modules
  must not declare a type of the same name, an unqualified type ignores
  `from M import` / `except`, and a converter works everywhere once its
  module is loaded. `export` forwards whole modules only (there is no
  `export m.sin`), and `from M import a` followed by `export M` still
  forwards all of M. `object of m.Parent` is not parsed. With `import a as
  m` and `import b as m` the last module wins for qualified variables. A
  generic proc of two modules with the same instance signature resolves to
  the first. `./` and `../` need `/`; symbolic links are not resolved. In
  the REPL, `from M import <Tab>` does not complete the names of M, and a
  module that fails at RUN time stays loaded (importing it again is a no-op).
  Sets: `{}` is an empty Table; keys/hasKey/values still typecheck on a set;
""")

# ======================================================================================================
# 2. tools/check_sync.py : check 6 (manual)
# ======================================================================================================
C = "tools/check_sync.py"

p.edit(C, "check_sync docstring: item 6",
r"""Exit code 0 = everything in sync.
""",
r"""  6. manual           : ManualSource (src/22_pager_manual.nim) keeps lines <= 78 columns (the pager counts lines),
                        numbered headings `## 1.` .. `## N.` in order, exactly one @@KEYWORDS@@ and one @@BUILTINS@@
                        line, balanced ``` code fences
Exit code 0 = everything in sync.
""")

p.edit(C, "check_sync: manual_problems helper",
r"""def main():
    problems = []
""",
r'''def manual_problems(text, path="src/22_pager_manual.nim"):
    """Structural checks of ManualSource (check 6). Returns a list of problem strings."""
    m = re.search(r'const ManualSource = """\n(.*?)\n"""', text, re.S)
    if not m:
        return ["ManualSource not found in %s" % path]
    first = text[:m.start(1)].count("\n") + 1
    out, nums, fence = [], [], False
    counts = {"@@KEYWORDS@@": 0, "@@BUILTINS@@": 0}
    for i, raw in enumerate(m.group(1).split("\n")):
        no = first + i
        line = raw.replace("TRIPLEQ", '"' * 3)     # the renderer expands TRIPLEQ before printing
        if len(line) > 78:
            out.append("%s:%d: manual line is %d columns (limit 78): %s" % (path, no, len(line), line.strip()[:50]))
        if line.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        if line in counts:
            counts[line] += 1
        if line.startswith("## "):
            h = re.match(r"## (\d+)\. \S", line)
            if not h:
                out.append("%s:%d: manual heading is not of the form `## N. TITLE`: %s" % (path, no, line))
            else:
                nums.append(int(h.group(1)))
    if fence:
        out.append("%s: a ``` code fence in the manual is never closed" % path)
    if nums != list(range(1, len(nums) + 1)):
        out.append("%s: manual headings are not numbered 1..N in order: %s" % (path, nums))
    for k, c in counts.items():
        if c != 1:
            out.append("%s: %s must appear on a line of its own exactly once (found %d)" % (path, k, c))
    return out


def main():
    problems = []
''')

p.edit(C, "check_sync: run check 6",
r"""    if problems:
        print("OUT OF SYNC:")
""",
r"""    problems += manual_problems(read("src/22_pager_manual.nim"))

    if problems:
        print("OUT OF SYNC:")
""")

# ======================================================================================================
# 3. tests (helper modules + scripts + expected output; all expected output is hand-computed)
# ======================================================================================================
p.new_file("tests/new/lib/m300_base.nash", "n300 helper, level 1 (no `*`): type, converter, generic procs",
r"""# Level 1 of the n300 chain. No `*` anywhere: legacy module, everything is exported.
type Celsius = object
  deg: int

converter intToCelsius(x: int): Celsius = Celsius(deg: x)

proc tempText(c: Celsius): string = $(c.deg) & "C"

proc headOf[T](xs: seq[T]): T = xs[0]

proc pairUp[T](a: T, b: T): seq[T] = @[a, b]
""")

p.new_file("tests/new/lib/m300_mid.nash", "n300 helper, level 2: uses level 1, forwards it with `export`",
r"""# Level 2 of the n300 chain: its own type built from a level-1 type, generic call on its own type.
import m300_base

type Reading = object
  label: string
  temp: Celsius

proc makeReading(label: string, t: Celsius): Reading =
  Reading(label: label, temp: t)

proc describe(r: Reading): string =
  r.label & "=" & tempText(r.temp)

proc firstLabel(rs: seq[Reading]): string =
  headOf(rs).label

proc hottest(rs: seq[Reading]): Reading =
  result = rs[0]
  for r in rs:
    if r.temp.deg > result.temp.deg:
      result = r

export m300_base
""")

p.new_file("tests/new/n300_module_chain_generics.nash", "n300: 3-level chain, converter + generic procs + export",
r"""# Three levels (main -> m300_mid -> m300_base) without `*`: a converter, generic procs and an
# object type travel through `export`; the int literals are converted to Celsius by the converter.
import m300_mid

let r1 = makeReading("room", 21)
let rs = @[r1, makeReading("out", 5), makeReading("oven", 180)]
echo describe(r1)
echo firstLabel(rs)
echo describe(hottest(rs))
echo tempText(30)
echo m300_mid.tempText(40)
echo headOf(@[7, 8, 9])
echo pairUp("a", "b").join("+")
echo headOf(rs).label
""")

p.new_file("tests/new/n300_module_chain_generics.expected", "n300 expected output",
r"""room=21C
room
oven=180C
30C
40C
7
a+b
room
""")

p.new_file("tests/new/lib/m301_gen.nash", "n301 helper, level 1 (strict): iterator and closure factory",
r"""# Level 1 of the n301 chain. One `*` makes the module strict: only starred names are exported.
iterator countTo*(n: int): int =
  for i in 1..n:
    yield i

proc makeAdder*(k: int): proc(x: int): int =
  result = (x: int) => x + k

proc hiddenBase(n: int): int = n * 100

proc bigStep*(n: int): int = hiddenBase(n) + 1
""")

p.new_file("tests/new/lib/m301_mid.nash", "n301 helper, level 2 (strict): iterator over an imported iterator, compose",
r"""# Level 2 of the n301 chain (strict): an iterator that loops over an iterator of level 1, a closure
# built from two closures, and a re-export of level 1.
import m301_gen

iterator evensTo*(n: int): int =
  for x in countTo(n):
    if x mod 2 == 0:
      yield x

proc compose*(f: proc(x: int): int, g: proc(x: int): int): proc(x: int): int =
  result = (x: int) => g(f(x))

export m301_gen
""")

p.new_file("tests/new/n301_module_closures_iterators.nash", "n301: closures and iterators across strict modules",
r"""# Closures and iterators across a 3-level chain of strict modules (main -> m301_mid -> m301_gen).
import m301_mid

let add10 = makeAdder(10)
let times2 = (x: int) => x * 2
let f = compose(add10, times2)
let g = compose(times2, add10)
echo f(5)
echo g(5)
var total = 0
for v in evensTo(12):
  total += v
echo total
for v in countTo(3):
  echo v
for v in m301_mid.evensTo(4):
  echo v
echo bigStep(2)
""")

p.new_file("tests/new/n301_module_closures_iterators.expected", "n301 expected output",
r"""30
20
42
1
2
3
2
4
201
""")

p.new_file("tests/new/lib/m302_core.nash", "n302 helper, level 1 (strict): exception types and raising procs",
r"""# Level 1 of the n302 chain (strict): an exception hierarchy and procs that raise it.
type AppError* = object of CatchableError
type NotFoundError* = object of AppError

proc scaled(n: int): int = n * 2

proc lookupAge*(tbl: Table[string, int], key: string): int =
  if key notin tbl:
    raise newException(NotFoundError, "missing " & key)
  tbl[key]

proc checkedDouble*(n: int): int =
  if n < 0:
    raise newException(AppError, "negative")
  scaled(n)
""")

p.new_file("tests/new/lib/m302_mid.nash", "n302 helper, level 2 (strict): catches level-1 errors, re-raises another type",
r"""# Level 2 of the n302 chain (strict): catches exceptions of another module and re-raises.
import m302_core

proc safeLookup*(tbl: Table[string, int], key: string): string =
  try:
    result = $(lookupAge(tbl, key))
  except NotFoundError:
    result = "none:" & getCurrentExceptionMsg()

proc wrapDouble*(n: int): int =
  try:
    result = checkedDouble(n)
  except AppError:
    raise newException(ValueError, "wrapped: " & getCurrentExceptionMsg())
""")

p.new_file("tests/new/n302_module_exceptions.nash", "n302: exceptions across strict modules (diamond import)",
r"""# Exceptions across strict modules: parent/child types of another module, a diamond import
# (main imports m302_core directly and through m302_mid), a qualified `except`, a re-raise as another type.
import m302_core
import m302_mid

var ages = {"ann": 31, "bob": 42}
echo safeLookup(ages, "ann")
echo safeLookup(ages, "zed")
echo wrapDouble(4)
try:
  echo wrapDouble(-1)
except ValueError as e:
  echo e.msg
try:
  echo lookupAge(ages, "nobody")
except m302_core.AppError:
  echo "caught base: ", getCurrentExceptionMsg()
finally:
  echo "done"
try:
  discard checkedDouble(-5)
except m302_core.NotFoundError:
  echo "wrong"
except AppError:
  echo "right"
""")

p.new_file("tests/new/n302_module_exceptions.expected", "n302 expected output",
r"""31
none:missing zed
8
wrapped: negative
caught base: missing nobody
done
right
""")

# ======================================================================================================
# 4. ARCHITECTURE.md
# ======================================================================================================
A = "ARCHITECTURE.md"

# ---- revision line + history ----
p.edit(A, "revision 56 -> 57",
r"""**Revision 56** (2026-12-04). History:""",
r"""**Revision 57** (2026-12-04). History:""")

p.edit(A, "history entry rev 57",
r"""the expected count after round 9 is therefore 228.
> Audience:""",
r"""the expected count after round 9 is therefore 228.
rev 57 = modules round 10 `mod-10-polish`: the `:full_help` manual (22) describes the module system (manual section 9 rewritten), `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules`, `:complete` and the module limits (manual sections 12-13); `tools/check_sync.py` check 6 (`manual_problems`: 78 columns, numbered headings, placeholders, fences); end-to-end tests n300-n302 (3-level module chains: converters, generic procs, closures, iterators, exceptions, legacy and strict modules); sections 6 (6.3, new 6.5), 8, 12, 13, 15, 17 and 19 (19.2, 19.5, 19.6, Round 10 notes) describe the finished module system (not yet run by the maintainer: expected 231 tests = 228 + 3 new; `check_sync.py` output unchanged: 48 lexer words, 242 builtins typed, 248 documented rows).
> Audience:""")

# ---- section 6 ----
p.edit(A, "6.3 step 1: imports take part in collectProcCandidates",
r"""1. `collectProcCandidates(name)` — every proc of that name visible in the scope chain
   (`scope.overloads`, de-duplicated by signature key).""",
r"""1. `collectProcCandidates(name)` — every proc of that name visible in the scope chain
   (`scope.overloads`) plus the procs of the direct imports that pass the import filters (`exportScope`, `importAllows`). A LOCAL proc hides an imported
   one with the same signature; imported procs are de-duplicated by global slot (the same declaration reached twice), not by signature key, so two modules
   exporting one signature tie in `overloadScore` and give `ambiguous call` (19.6, Round 6 notes).""")

p.edit(A, "6.5 modules summary",
r"""`Val.vEnumOrd` always stays the member *index*; only `ord`, `int` and JSON integers use `enumOrdinal` / `enumIndexOfOrdinal` (05).
""",
r"""`Val.vEnumOrd` always stays the member *index*; only `ord`, `int` and JSON integers use `enumOrdinal` / `enumIndexOfOrdinal` (05).

### 6.5 Modules (summary; design and per-round notes are in section 19)

* Every imported file is checked in its own `ModuleInfo` (08) with its own top-level `TypeScope`. Globals and procs still take their slots from the one
  `tc.nextGlobalSlot`, so the VM has no notion of a module (R9: no `tkModule` / `vkModule`).
* Unqualified lookup (`lookupSym`, `collectProcCandidates`): the local scope chain first, then the DIRECT imports of the module (`activeImports`, filtered through
  `exportScope` / `importAllows`, so `*` visibility, `except`, `from ... import` and `import nil` apply). A local name hides an imported one. A value or type name
  that two imports provide is a TypeError (`checkAmbiguousSym` / `checkAmbiguousType`); procs of one name merge into one overload set.
* Qualified use (`m.x`, `m.x = v`, `m.f(a)`, `m.f[T](a)`, `m.T`, `m.Obj(...)`, `m.Enum.member`) is resolved by the checker and rewritten in place (6.2) to a bound
  `ekIdent` / `ekCall`; qualified type names are rewritten to plain names. A local variable named like a module hides the module name (`lookupModuleAlias`).
* `include` checks the file's statements in the CURRENT scope and module; `export M` records a `ReExport` that `buildModuleExports` merges into `exports`.
  `resolveImportPath` (11, 19.4) is the only place that turns a module name into a file; its normalised path is the key of `tc.modules`, `tc.loadedModules`
  and `tc.loadingStack`.
* Still global (known gap, 15): `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`. A new per-module field of `TypeChecker` / `TypeScope` must be
  mirrored in `TcSnapshot` (21, section 13).
""")

# ---- section 8 ----
p.edit(A, "8: modules feature note",
r"""the Nim code itself has not been compiled by its author (R1).
""",
r"""the Nim code itself has not been compiled by its author (R1).
* **Modules (04, 06, 07, 08, 10, 11, 15; design and rounds in 19):** `from`, `include` and `export` are lexed as `tokImport` (the lexeme tells them apart, like
  `func`/`iterator` with `tokProc`) and are listed in `nashKeywordList`. All six forms are ONE statement kind, `skImport`: `ImportItem.kind` is 0 `import M`,
  1 `import M except ...`, 2 `from M import a, b`, 3 `from M import nil`, 4 `include`, 5 `export` (`impRawPaths` stays parallel to `impItems`); the VM executes a
  plain import once and an `include` in place at every execution. `*` after a name is parsed into `varExported` / `procExported` / `tdExported` /
  `tnCommonExported` / `fieldsExported`; export is opt-in per module (one `*` makes the whole module strict, a module without `*` exports everything), so the
  helper modules written before `*` existed keep working. Qualified types are `TypeNode.tnModule`. Behaviour changes to remember when you read an old script:
  before mod-1 all imported names were merged into one scope and the later definition silently won; now an unqualified value or type that two imports provide
  is a TypeError (qualify it, or use `except` / `from ... import`), procs of one name merge into one overload set, and the `lib/` directory next to the
  importing file is searched before the working directory.
""")

# ---- section 12 ----
p.edit(A, "12: test index for the module tests",
r"""`loadHtml` (n255 needs no network: it only checks the error paths and a file).
""",
r"""`loadHtml` (n255 needs no network: it only checks the error paths and a file), n270–n297b the module system round by round (19.6), n298–n299 REPL transcripts in `tests/repl/` (below), n300–n302 end-to-end module chains of three levels (n300: converter, generic procs and an object type through `export`, no `*`; n301: strict modules, an iterator over an imported iterator, closure factories, a qualified iterator call; n302: strict modules, exception types with a parent, a diamond import, a qualified `except`, a re-raise as another type). Helper modules of a test `nXXX` live in `tests/new/lib/` and are named `mXXX_*.nash` where a name clash would be possible.
""")

# ---- section 13 ----
p.edit(A, "13: manual now describes modules",
r"""NOT updated yet: `ManualSource` (22) does not mention `:modules`, `?mod`, `:complete` (planned for mod-10, rule of this section).""",
r"""`ManualSource` (22) was brought up to date in mod-10: manual section 9 describes the module system, section 12 `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules` and `:complete`, section 13 the module limits.""")

p.edit(A, "13: check_sync covers the manual",
r"""  updates `ManualSource` in the same patch. Keep its lines within 78 columns (the pager counts lines, not wrapped rows).
""",
r"""  updates `ManualSource` in the same patch. Keep its lines within 78 columns (the pager counts lines, not wrapped rows). `python3 tools/check_sync.py` enforces
  this since mod-10 (check 6): lines <= 78 columns (TRIPLEQ expanded), headings `## N. TITLE` numbered 1..N, one `@@KEYWORDS@@` and one `@@BUILTINS@@` line, closed code fences.
""")

# ---- section 15 ----
p.edit(A, "15: namespaces are implemented",
r"""module
namespaces (`lib.f()`, `from lib import f`; today `import` merges everything into one scope and a later
definition silently wins), """,
r"""per-module
type and converter registries (modules have namespaces since section 19, but types, generic types and converters are still global; see the module list below), """)

p.edit(A, "15: known gaps of the module system",
r"""every new
  builtin must be added there too (recipe in 11) until the work-board task for the exported lists is done.
""",
r"""every new
  builtin must be added there too (recipe in 11) until the work-board task for the exported lists is done.
* Modules (section 19; the full list with the rounds that found each gap is in the Round 10 notes of 19.6): `tc.types`, `tc.genericTypes`, `tc.genericProcs` and
  `tc.convs` are global, so two modules must not declare types of the same name (only the clash of two IMPORTED unqualified names is reported), an unqualified
  type ignores `from M import` / `except`, and a converter applies everywhere once its module is loaded; `export` forwards whole modules only; `object of m.Parent`
  is not parsed; `import a as m` + `import b as m` lets the last module win for qualified variables; generic procs of two modules with equal instance signatures
  resolve to the first; `NASH_PATH`, the application's `std/` and absolute paths have no automatic test; in the REPL `from M import <Tab>` does not complete names.
""")

p.edit(A, "15: planned order",
r"""Planned order (language side): Nim-grade import/namespaces (10-round plan and architecture in section 19; named arguments for procs and builtins, and
`set[T]`/`HashSet[T]`, are done). REPL side:""",
r"""Planned order (language side): the Nim-grade import/namespace system is done (10 rounds, section 19; its open gaps are listed above and in the Round 10 notes);
named arguments for procs and builtins, and `set[T]`/`HashSet[T]`, are done too. REPL side:""")

# ---- section 17 ----
p.edit(A, "17: decision log rows for the module system",
r"""an exception raised inside the discarded call propagates as in Nim |
""",
r"""an exception raised inside the discarded call propagates as in Nim |
| The module system is compile-time only: every file gets a `ModuleInfo`, `m.x` / `m.f(a)` / `m.T` are rewritten in place to bound `ekIdent` / `ekCall` / plain type names, and all module globals live in the one `vm.globals` | R9 (no `tkModule` / `vkModule`), zero run-time cost; the VM changed in one place only (`include` runs in place) during the ten rounds |
| `*` export is opt-in per module: ONE `*` makes the module strict (only starred names, and the enum members of a starred enum, are exported), a module without any `*` exports everything; the main script is never strict | the helper modules written before `*` existed (and their tests) keep working unchanged while a module that wants Nim's rule gets it; a pre-scan is needed because a later `*` also makes the earlier declarations private |
| `from`, `include` and `export` are keywords lexed as `tokImport`; all forms share `skImport` and `ImportItem.kind` (0-5) | R9: no new `TokKind` / `StmtKind`, so the highlighter, completion and every exhaustive `case` stayed untouched |
| `include` checks the file in the includer's scope and does NOT switch `tc.curFile` | private object fields and `SymInfo.ownerFile` compare with `curFile`; an included declaration belongs to the including module, as in Nim. Cost: an error inside an included file names the includer's file with the included file's line |
| `export M` forwards a whole module (`ReExport` merged by `buildModuleExports`), not single symbols | one table merge reuses every qualified lookup unchanged; `export m.sin` would need per-symbol tables and a decision on `from M import a` + `export M`. Do not propose it without a real need |
| `resolveImportPath` (11) is the only module resolver; its normalised absolute path is the key of `tc.modules` / `tc.loadedModules` / `tc.loadingStack`; order: file directory, its `lib/`, working directory, `NASH_PATH`, application `std/` and `lib/` | one module = one key however it was reached (`../`, two directories); the project's own `lib/` must win over a stray file in the working directory |
| Types, generic types, generic procs and converters stay in one global registry (`tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`); only the clash of two imported unqualified names is reported (`Ambiguous type`) | a per-module registry would need unique internal type names (`sameType` compares names, generic instances are cached by `Name[args]`, a qualified constructor is rewritten to the plain name) and touch every `NType` consumer; deferred, see the Round 10 notes. Do not propose a quick fix |
| `ManualSource` (22) is checked by `tools/check_sync.py` (check 6): 78 columns, numbered headings, one `@@KEYWORDS@@` and one `@@BUILTINS@@`, closed code fences | the pager counts lines, so a long line breaks the layout; the width rule of section 13 was only a convention and had already been broken once |
""")

# ---- section 19 ----
p.edit(A, "19.2 item 2: deviation note",
r"""`tc.nextGlobalSlot` and `tc.nextProcId` remain global across the whole compilation.
""",
r"""`tc.nextGlobalSlot` and `tc.nextProcId` remain global across the whole compilation.
   DEVIATION (final state, see the Round 3 and Round 10 notes): `tc.types`, `tc.genericTypes`, `tc.genericProcs` and `tc.convs` are NOT swapped; they stay global, and the `ModuleInfo.types` / `genericTypes` / `genericProcs` tables are only used for qualified lookup and for the ambiguity check.
""")

p.edit(A, "19.5 Round 10: delivered",
r"""  * **Tests:** `n300`–`n302` (end-to-end multi-module stress test: converters, generic procs, closures, iterators, and exceptions across modules).
""",
r"""  * **Tests:** `n300`–`n302` (end-to-end multi-module stress test: converters, generic procs, closures, iterators, and exceptions across modules). Delivered as n300 (3-level chain without `*`: a converter, generic procs and an object type forwarded by `export`, a qualified call through the re-export), n301 (strict modules: an iterator over an imported iterator, closure factories and `compose`, a private helper used by an exported proc, a qualified iterator call), n302 (strict modules: exception types with a parent, a diamond import, a qualified `except`, a re-raise as another type, `finally`); helper modules `tests/new/lib/m300_*`, `m301_*`, `m302_*`. Also delivered, beyond the plan text: check 6 of `tools/check_sync.py` (the manual's structure and the 78-column rule); `interfaces.txt` needs no regeneration (no signature changed).
""")

p.edit(A, "19.6 status board: round 10",
r"""| 10 | `mod-10-polish` | planned | n300–n302 | Files: `22, tools/check_sync.py, ARCHITECTURE.md` |""",
r"""| 10 | `mod-10-polish` | delivered (rev 57; base = the sources after the green rev 56 run, the short hash was not given to the author) — NOT RUN YET (expected: 231 tests = 228 + 3 new; `tools/run_repl_tests.py`: n298, n299 ok as before; `check_sync.py` output unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n300–n302 | Files: `22, tools/check_sync.py, ARCHITECTURE.md` (+ helper modules `tests/new/lib/m300_*`, `m301_*`, `m302_*`); `ManualSource` (22): manual section 9 MODULES rewritten, section 12 gets `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules`, `:complete`, section 13 gets the module limits; `manual_problems` (check 6 of `check_sync.py`: 78 columns, numbered headings, one `@@KEYWORDS@@` and one `@@BUILTINS@@`, closed fences); no compiler source change and no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps of the whole workstream: Round 10 notes below |""")

p.edit(A, "19.6 Round 9 notes: manual is done",
r"""`ManualSource` (22) is not updated yet (mod-10); a module whose body""",
r"""`ManualSource` (22) was not updated yet (done in mod-10); a module whose body""")

p.edit(A, "19.6 Round 10 notes",
r"""the manual must also describe `:modules`, `?mod`, `?mod.sym` and `:complete`.
""",
r"""the manual must also describe `:modules`, `?mod`, `?mod.sym` and `:complete`.

**Round 10 notes (rev 57).**
* Manual (22): `ManualSource` section 9 (MODULES) now covers the five import forms, `include` / `export`, qualified use, `*` visibility, name clashes, the search order and the top-level rules; section 12 lists `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules`, `:complete` and that a failed import / `:load` is rolled back; section 13 lists the module limits. The lines of the manual are checked by check 6 of `tools/check_sync.py` (`manual_problems`).
* Tests: n300 (legacy modules), n301 and n302 (strict modules) are written to work with the GLOBAL type and converter registry: n300 relies on a converter of `m300_base` applying in `main` although `main` only imports `m300_mid`; n302 never reads `e.msg` of a type declared in a strict module (it uses `getCurrentExceptionMsg()`), because an inherited `msg` field of such a type might be flagged private by the Round 4 rule. If one of them fails, first check whether the failure is one of the gaps below before changing the test.
* Final state of the module system (what is true after round 10): per-module scopes with `ModuleInfo` (1); qualified values, procs, generics, enum members and assignment (2); qualified types, constructors, `of`, `except` (3); opt-in strict `*` visibility and private object fields (4); `import as` / `except`, `from import`, `from import nil` (5); overload merging and ambiguity errors (6); `include` and `export` (7); search paths and packages (8); REPL completion, `?alias`, `:modules`, `:complete`, rollback (9); manual and checks (10). The VM changed in one place (`include`).
* Consolidated known gaps (each was found in the round named; none is a regression): (a) types, generic types, generic procs and converters are global (rounds 1, 3, 6): same-named types of two modules overwrite each other in `tc.types`, a qualified constructor is rewritten to the plain name, unqualified types ignore `from M import` / `except`, a converter of a loaded module applies in every module; (b) generic procs of two modules whose instances have one signature resolve to the first, and `import a as m` + `import b as m` lets the last module win for qualified variables (6); (c) a qualified read `m.x` is rewritten to an `ekIdent` named `x`, so a second check of the same argument re-resolves it by the unqualified name; an ambiguity raised while an argument is checked speculatively shows up as that call's "No overload ... accepts" error (6); (d) `object of m.Parent` is not parsed (3); (e) `export` forwards whole modules only, `from M import a` + `export M` forwards all of M, `export` in the main script / REPL has no effect, `export M except nope` does not check `nope`, `include` inside a top-level block is accepted (7); (f) `./` and `../` need `/`, symbolic links are not resolved, `NASH_PATH` / absolute paths / the application's `std/` have no automatic test (8); (g) REPL: `from M import <Tab>` and `export <Tab>` do not complete names, a module that fails at run time stays in `tc.loadedModules`, `:modules` does not list the names a filter hides, the other `ModuleInfo` tables of the REPL's own module are not rolled back (9).
* A per-module type registry (gap a) is the natural next project: give every declared type a unique internal name (module path + name), keep the printed name, and make `resolveTypeBase` / `sameType` / the generic caches use it. It touches 04, 05, 08, 10, 11 and every place that compares `NType.name`; plan it as its own roadmap section, not as a quick fix.
* `interfaces.txt` needs no regeneration for this round (no Nim signature changed). The work board row in 14.9 still says "round 9/10 delivered": the maintainer updates it after the green run (14.3 step 6), together with the "Last verified state" test count.
""")

p.run()
