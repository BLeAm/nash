#!/usr/bin/env python3
"""
mod-import4 (std-4-repl-docs): native stdlib modules in the REPL and the manual, and ARCHITECTURE.md rev 63
(which also records that round 3 is green: 262 passed, 0 failed, 0 skipped).

Run from the repository root:  python3 tools/patch_mod-import4.py --dry-run   then without the flag.

Source files changed: src/19_completion.nim, src/21_repl_engine.nim, src/22_pager_manual.nim, tools/run_repl_tests.py (header `# nash-flags:`).
Looked at and NOT changed: 16, 17, 24, tools/check_sync.py, TcSnapshot (no new TypeChecker field).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-import4",
          title="native stdlib modules: REPL completion/inspection, :modules, manual, REPL tests n336-n337, docs rev 63",
          requires=[])

# base commit seen by the author: b3902fa (pack header of the round 4 sources); ARCHITECTURE.md rev 62

# ======================================================================================================================
# src/19_completion.nim
# ======================================================================================================================

p.edit("src/19_completion.nim", "moduleMemberNames: native module members come from the 08b registry",
r"""proc moduleMemberNames(mods: seq[ModuleInfo]): seq[string] =
  for m in mods:
    if m.isNil: continue
    let ex = exportScope(m)
""",
r"""proc moduleMemberNames(mods: seq[ModuleInfo]): seq[string] =
  for m in mods:
    if m.isNil: continue
    if m.isNative:
      # CONTRACT(19->08b): a native module has no scope entry for its builtins; its names are the registry of 08b
      # (builtins, type names and the enum constants of its enum types).
      for name in nativeMembers(m.nativeName): addMemberName(result, name)
      for tn in nativeTypeNames(m.nativeName):
        addMemberName(result, tn)
        let nt = nativeTypeValue(tn)
        if not nt.isNil and nt.kind == tkEnum:
          for c in nt.enumMembers: addMemberName(result, c)
      continue
    let ex = exportScope(m)
""")

p.edit("src/19_completion.nim", "gate predicates for the identifier completion (strict mode)",
r"""# Module names for `import <prefix>`: .nash / .nsh files without the extension, directories with a trailing `/`.
""",
r"""# NOTE(design): under --strict-std (TypeChecker.strictStd) the identifier completion offers a native stdlib name (08b) only when the
# current module may use it unqualified (the predicates of the type checker); with the gate off every name is offered, as before.
proc sameNativeRef(a, b: NType): bool =
  cast[pointer](a) == cast[pointer](b)

proc nativeNameShown(tc: TypeChecker, name: string): bool =
  if tc.isNil or not tc.strictStd or tc.curModule.isNil: return true
  let owner = nativeTypeOwner(name)
  if owner.len > 0: return nativeOwnerVisible(tc, owner, name)
  nativeVisible(tc, name)

# A user type that replaced a native type of the same name in tc.types is not the native one and stays visible.
proc nativeTypeShown(tc: TypeChecker, name: string, t: NType): bool =
  if tc.isNil or not tc.strictStd or tc.curModule.isNil: return true
  let owner = nativeTypeOwner(name)
  if owner.len == 0 or not sameNativeRef(t, nativeTypeValue(name)): return true
  nativeOwnerVisible(tc, owner, name)

# The constants mJan..mDec / dMon..dSun are identified by the enum type (a user enum with such a member is untouched).
proc nativeConstShown(tc: TypeChecker, name: string, info: SymInfo): bool =
  if tc.isNil or not tc.strictStd or tc.curModule.isNil or not info.isEnumConst: return true
  if sameNativeRef(info.typ, nativeTypeValue("Month")) or sameNativeRef(info.typ, nativeTypeValue("WeekDay")):
    return nativeOwnerVisible(tc, "times", name)
  true

# Module names for `import <prefix>`: .nash / .nsh files without the extension, directories with a trailing `/`.
""")

p.edit("src/19_completion.nim", "completeModuleName: parameter withNative",
r"""proc completeModuleName(prefix: string, tc: TypeChecker): seq[string] =
""",
r"""proc completeModuleName(prefix: string, tc: TypeChecker, withNative = true): seq[string] =
""")

p.edit("src/19_completion.nim", "completeModuleName: offer times / json / html (and std/times ...)",
r"""    except OSError:
      discard
  result.sort()

proc getCompletions(""",
r"""    except OSError:
      discard
  # Native stdlib modules (08b): `import ti<Tab>` -> times, `import std/js<Tab>` -> std/json. Not after `include` (it reads a file).
  if withNative and (dirPart.len == 0 or dirPart == "std/"):
    for n in nativeModuleNames():
      if n.startsWith(base) and (dirPart & n) notin result: result.add(dirPart & n)
  result.sort()

proc getCompletions(""")

p.edit("src/19_completion.nim", "module position of import/include/from/export: no native names after include",
r"""        return (cursor - segTrim.len, completeModuleName(segTrim, tc))
""",
r"""        return (cursor - segTrim.len, completeModuleName(segTrim, tc, kw != "include "))
""")

p.edit("src/19_completion.nim", "identifier completion: gate native names, native bindings are covered by the filters above",
r"""  for bt in NashBuiltinTypes: pool.add(bt)
  for bf in NashBuiltinFuncs: pool.add(bf)
  pool.add("true")
  pool.add("false")
  if not tc.isNil:
    for name, _ in tc.globalScope.syms: pool.add(name)
    for name, _ in tc.types: pool.add(name)
    if not tc.curModule.isNil:
      for alias, _ in tc.curModule.moduleAliases: pool.add(alias)
      for b in tc.curModule.activeImports:
        if b.isNilImport or b.modInfo.isNil: continue
        for name in moduleMemberNames(@[b.modInfo]):
""",
r"""  for bt in NashBuiltinTypes:
    if nativeNameShown(tc, bt): pool.add(bt)
  for bf in NashBuiltinFuncs:
    if nativeNameShown(tc, bf): pool.add(bf)
  pool.add("true")
  pool.add("false")
  if not tc.isNil:
    for name, info in tc.globalScope.syms:
      if nativeConstShown(tc, name, info): pool.add(name)
    for name, t in tc.types:
      if nativeTypeShown(tc, name, t): pool.add(name)
    if not tc.curModule.isNil:
      for alias, _ in tc.curModule.moduleAliases: pool.add(alias)
      for b in tc.curModule.activeImports:
        if b.isNilImport or b.modInfo.isNil: continue
        if b.modInfo.isNative: continue   # its builtins, types and constants are offered (and gated) above
        for name in moduleMemberNames(@[b.modInfo]):
""")

# ======================================================================================================================
# src/21_repl_engine.nim
# ======================================================================================================================

p.edit("src/21_repl_engine.nim", "moduleBindingNotes: note `native`",
r"""proc moduleBindingNotes(tc: TypeChecker, m: ModuleInfo): string =
  var notes: seq[string]
""",
r"""proc moduleBindingNotes(tc: TypeChecker, m: ModuleInfo): string =
  var notes: seq[string]
  if m.isNative: notes.add("native")
""")

p.edit("src/21_repl_engine.nim", ":modules lists native modules (name, `(built in)`, deterministic row order)",
r"""  var rows: seq[ModRow]
  for key, m in tc.modules:
    if m.isNil or m == tc.curModule: continue
    if not tc.curModule.isNil and m.absPath == tc.curModule.absPath: continue
    let aliases = moduleAliasNames(tc, m)
    let notes = moduleBindingNotes(tc, m)
    let shown = if aliases.len > 0: aliases.join(", ") else: "-"
    let noteText = if aliases.len > 0: notes
                   elif notes.len > 0: "indirect; " & notes
                   else: "indirect"
    rows.add((m.shortName, shown, $moduleMemberNames(@[m]).len, noteText, (if m.absPath.len > 0: m.absPath else: key)))
""",
r"""  var rows: seq[ModRow]
  var seenNative: seq[string]
  proc rowOf(m: ModuleInfo, key: string): ModRow =
    let aliases = moduleAliasNames(tc, m)
    let notes = moduleBindingNotes(tc, m)
    let shown = if aliases.len > 0: aliases.join(", ") else: "-"
    let noteText = if aliases.len > 0: notes
                   elif notes.len > 0: "indirect; " & notes
                   else: "indirect"
    let modName = if m.isNative: m.nativeName else: m.shortName
    let modPath = if m.isNative: "(built in)" elif m.absPath.len > 0: m.absPath else: key
    (modName, shown, $moduleMemberNames(@[m]).len, noteText, modPath)
  for key, m in tc.modules:
    if m.isNil or m == tc.curModule: continue
    if not m.isNative and not tc.curModule.isNil and m.absPath == tc.curModule.absPath: continue
    if m.isNative: seenNative.add(m.nativeName)
    rows.add(rowOf(m, key))
  # a native module that the current module binds is listed even when it is not a key of tc.modules
  if not tc.curModule.isNil:
    for _, mods in tc.curModule.moduleAliases:
      for m in mods:
        if m.isNil or not m.isNative or m.nativeName in seenNative: continue
        seenNative.add(m.nativeName)
        rows.add(rowOf(m, "native:" & m.nativeName))
""")

p.edit("src/21_repl_engine.nim", ":modules: row order by path, then by name (native rows share one path)",
r"""    rows.sort(proc(a, b: ModRow): int = cmp(a.path, b.path))
""",
r"""    proc cmpRows(a, b: ModRow): int =
      result = cmp(a.path, b.path)
      if result == 0: result = cmp(a.name, b.name)
    rows.sort(cmpRows)
""")

p.edit("src/21_repl_engine.nim", "?alias: header and file line of a native module",
r"""    echo CBold & CCyan & "Module:" & CReset & "     " & CUnder & CBold & CCyan & alias & CReset &
         (if m.shortName != alias: CDim & "  (" & m.shortName & ")" & CReset else: "")
    echo CBold & CCyan & "File:" & CReset & "       " & m.absPath
""",
r"""    let dispName = if m.isNative: m.nativeName else: m.shortName
    echo CBold & CCyan & "Module:" & CReset & "     " & CUnder & CBold & CCyan & alias & CReset &
         (if dispName != alias: CDim & "  (" & dispName & ")" & CReset else: "")
    echo CBold & CCyan & "File:" & CReset & "       " & (if m.isNative: "(built in, native module)" else: m.absPath)
""")

p.edit("src/21_repl_engine.nim", "?alias: groups of a native module from the 08b registry",
r"""    printMemberLine("procs", procs)
""",
r"""    if m.isNative:
      for n in nativeMembers(m.nativeName):
        if n notin procs: procs.add(n)
      for tn in nativeTypeNames(m.nativeName):
        let nt = nativeTypeValue(tn)
        if not nt.isNil and nt.kind == tkEnum:
          for c in nt.enumMembers:
            if c notin enumVals: enumVals.add(c)
    printMemberLine("procs", procs)
""")

p.edit("src/21_repl_engine.nim", "?alias.name: a builtin of a native module shows its BuiltinDocs row",
r"""  let (tok, t) = lookupModuleType(mods, member)
  if tok and not t.isNil:
""",
r"""  if nativeModuleOwns(mods, member):
    for doc in BuiltinDocs:
      if doc.name == member:
        result = true
        echo CBold & CCyan & "Built-in:" & CReset & "   " & CBold & CYellow & qn & CReset &
             "  " & CDim & "[" & doc.category & "]" & CReset
        echo CBold & CCyan & "Signature:" & CReset & "  " & highlightNashLine(doc.sig, tc)
        echo CBold & CCyan & "Docstring:" & CReset & "  " & doc.desc
        break
  let (tok, t) = lookupModuleType(mods, member)
  if tok and not t.isNil:
""")

# ======================================================================================================================
# src/22_pager_manual.nim (every line <= 78 columns, check 6 of tools/check_sync.py)
# ======================================================================================================================

p.edit("src/22_pager_manual.nim", "manual section 9: native modules",
r"""  REPL           alias.<Tab>, import <Tab>, ?alias, ?alias.name, :modules
                 and :complete: see section 12.
""",
r"""  Native         times, json and html are native modules: no file is
                 read. They take every import form above (`import
                 times`, `from json import toJson`, `import html as h`)
                 and work qualified: times.now, html.HtmlNode,
                 times.Month.mJan. Their names are visible without an
                 import, unless the temporary switch --strict-std is
                 given: then a name of a module that is not imported is
                 an error (`Unknown proc 'parseHtml' (builtin of module
                 'html': add 'import html')`).
  REPL           alias.<Tab>, import <Tab>, ?alias, ?alias.name, :modules
                 and :complete: see section 12.
""")

p.edit("src/22_pager_manual.nim", "manual section 12: identifier completion under --strict-std",
r"""  keywords, builtins, types, your variables, procs and types
""",
r"""  keywords, builtins, types, your variables, procs and types (with
                    --strict-std: times, json, html names once imported)
""")

p.edit("src/22_pager_manual.nim", "manual section 12: alias.<Tab> for native modules",
r"""  alias.<Tab>       the exported names of an imported module (a local
                    variable of that name wins)
""",
r"""  alias.<Tab>       the exported names of an imported module (a local
                    variable of that name wins); for times, json and
                    html: their builtins, types and enum constants
""")

p.edit("src/22_pager_manual.nim", "manual section 12: import <Tab> offers the native modules",
r"""                    search path (section 9); also include, from, export
""",
r"""                    search path (section 9); also include, from, export.
                    times, json, html (and std/times ...) are offered too,
                    but not after include
""")

p.edit("src/22_pager_manual.nim", "manual section 12: ?alias of a native module",
r"""  ?alias            an imported module: file, import filters, its exports
""",
r"""  ?alias            an imported module: file, import filters, its exports
                    (a native module shows `built in` as its file)
""")

p.edit("src/22_pager_manual.nim", "manual section 12: :modules note native",
r"""                    (strict (*), qualified only, from:, except:,
                    re-exports, indirect)
""",
r"""                    (native, strict (*), qualified only, from:, except:,
                    re-exports, indirect)
""")

p.edit("src/22_pager_manual.nim", "manual section 13: limits of the native modules",
r"""  loadHtml(url) shells out to curl (no cookies, headers or POST).
""",
r"""  loadHtml(url) shells out to curl (no cookies, headers or POST).
  Native modules (--strict-std): a type NAME needs the import, a VALUE of
  that type does not; `x of DateTime` is not checked for the import;
  whether names forwarded by `export html` of another file pass the check
  is untested; the REPL does not complete the names after `from times
  import`.
""")

# ======================================================================================================================
# tests/repl (run by tools/run_repl_tests.py; the REPL runs WITHOUT --strict-std)
# ======================================================================================================================

p.new_file("tests/repl/n336_native_modules.repl", "REPL: :modules, alias.<Tab>, import <Tab>, ?alias of native modules",
r"""import times, json, html
echo "== modules"
:modules
echo "== members"
:complete "times.epochT"
:complete "times.mJ"
:complete "times.Mon"
:complete "times.Month.mA"
:complete "html.Html"
:complete "json.Json"
:complete "json.toJ"
echo "== import"
:complete "import ti"
:complete "import std/js"
:complete "from ht"
echo "== inspect"
?times
?times.epochTime
?times.Month
?times.mJan
?times.nope
echo "== plain"
:complete "parseH"
echo "== end"
""")

p.new_file("tests/repl/n336_native_modules.expected", "expected output of n336 (hand-computed, substring lines)",
r"""~== modules
~Module && Imported as
~html && native
~json && native
~times && native
~== members
~replace from col 6
~epochTime
~mJan
~mJul
~mJun
~Month
~mApr
~mAug
~HtmlNode
~JsonNode
~toJson
~== import
~replace from col 7
~times
~std/json
~html
~== inspect
~Module: && times
~File: && built in
~Import: && native
~Exports:
~procs && epochTime
~enum values && mJan && mDec
~types && Month
~Built-in: && times.epochTime && Date/Time
~Signature: && epochTime(
~Kind: && enum
~Members: && mJan && mDec
~Enum Value: && times.mJan
~== plain
~parseHtml
~== end
""")

p.new_file("tests/repl/n336_native_modules.stderr", "stderr substring of n336",
r"""does not export 'nope'
""")

p.new_file("tests/repl/n337_native_bindings.repl", "REPL: native modules bound with as / from / from nil",
r"""import json as j
from times import nil
from html import parseHtml
echo "== modules"
:modules
echo "== alias"
:complete "j.toJ"
:complete "times.Mon"
:complete "html.Html"
?j
echo "== end"
""")

p.new_file("tests/repl/n337_native_bindings.expected", "expected output of n337 (hand-computed, substring lines)",
r"""~== modules
~Module && Imported as
~html && native && from: parseHtml
~json && j && native
~times && native && qualified only
~== alias
~toJson
~Month
~HtmlNode
~Module: && j && json
~Import: && native
~== end
""")

p.new_file("tests/repl/n337b_native_strict.repl", "REPL under --strict-std: identifier completion respects the imports",
r"""# nash-flags: --strict-std
echo "== before"
:complete "Dat"
:complete "mJ"
:complete "parseH"
import times
echo "== times"
:complete "Dat"
:complete "mJ"
import html as h
echo "== alias"
:complete "parseH"
:complete "h.parseH"
from json import toJson
echo "== from"
:complete "toJ"
:complete "parseJ"
echo "== end"
""")

p.new_file("tests/repl/n337b_native_strict.expected", "expected output of n337b (hand-computed)",
r"""~== before
~(none)
~(none)
~(none)
~== times
~DateTime
~mJan
~== alias
~(none)
~parseHtml
~== from
~toJson
~(none)
~== end
NOT: toJsonPretty
""")

p.edit("tools/run_repl_tests.py", "docstring: header line",
r"""A Nim crash trace in stderr fails the test.
""",
r"""A Nim crash trace in stderr fails the test.
A `.repl` file may carry the header line `# nash-flags: --strict-std` among its first 5 lines: the flags are put before the
default arguments (a leading switch of the binary) and the line is removed from the input.
""")

p.edit("tools/run_repl_tests.py", "FLAGS regex",
r"""CRASH = ("Traceback (most recent call last)", "SIGSEGV", "SIGABRT")
""",
r"""CRASH = ("Traceback (most recent call last)", "SIGSEGV", "SIGABRT")
FLAGS = re.compile(r"#\s*nash-flags:\s*(.*)$")
""")

p.edit("tools/run_repl_tests.py", "read the header flags",
r"""    with open(repl_file, encoding="utf-8") as f:
        src = f.read()
""",
r"""    with open(repl_file, encoding="utf-8") as f:
        src = f.read()
    flags = []
    lines = src.split("\n")
    for i in range(min(5, len(lines))):
        m = FLAGS.match(lines[i])
        if m:
            flags += m.group(1).split()
            lines[i] = ""
    src = "\n".join(lines)
""")

p.edit("tools/run_repl_tests.py", "pass the flags before the default arguments",
r"""    proc = subprocess.run([nash] + extra, input=src,""",
r"""    proc = subprocess.run([nash] + flags + extra, input=src,""")

# ======================================================================================================================
# ARCHITECTURE.md (rev 63)
# ======================================================================================================================

p.edit("ARCHITECTURE.md", "revision number",
r"""**Revision 62** (2026-12-05).""",
r"""**Revision 63** (2026-12-05).""")

p.edit("ARCHITECTURE.md", "history entry rev 63",
r"""not yet run by the maintainer (expected: 249 + 13 = 262; `check_sync.py` unchanged).
> Audience:""",
r"""not yet run by the maintainer (expected: 249 + 13 = 262; `check_sync.py` unchanged).
rev 63 = native stdlib modules round 4 `mod-import4`: REPL and manual: a native module is completed, inspected and listed like a file module (`moduleMemberNames` / `completeModuleName` in 19, `moduleBindingNotes` / `printModulesTable` / `inspectModule` / `inspectModuleMember` in 21); `alias.<Tab>` offers the builtins, types and enum constants of `times` / `json` / `html` from the 08b registry; `import <Tab>` offers `times`, `json`, `html`, `std/...` (not after `include`); `:modules` has native rows with the note `native` and the path `(built in)`; under `--strict-std` the identifier completion hides the native names whose module is not imported (`nativeNameShown`, `nativeTypeShown`, `nativeConstShown`, 19); `ManualSource` (22) sections 9, 12, 13; no change in 16, 17, 24 and `TcSnapshot`; round `mod-import3` confirmed green by the maintainer (262 passed, 0 failed, 0 skipped); the assumptions of round 3 that the maintainer has not confirmed are recorded in 20.2 item 6; tests n336–n337 in `tests/repl/` plus n337b, the strict-mode completion (a `.repl` file may carry the header line `# nash-flags: --strict-std` among its first 5 lines, which `tools/run_repl_tests.py` turns into a leading switch of the binary and removes from the input); not yet run: expected `run_tests.py` unchanged at 262, `tools/run_repl_tests.py`: n298, n299, n336, n337, n337b ok; `check_sync.py` unchanged.
> Audience:""")

p.edit("ARCHITECTURE.md", "last verified state",
r"""Last verified state (rev 61, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 249 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`), and `python3 tools/check_sync.py` is in sync (48 lexer words, 242 builtins typed, 248 documented rows).""",
r"""Last verified state (rev 62, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 262 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`). `python3 tools/check_sync.py` was not re-reported for rev 62 (the patch did not touch what it checks); its last reported output (rev 61) is in sync (48 lexer words, 242 builtins typed, 248 documented rows).""")

p.edit("ARCHITECTURE.md", "20.2 item 6: confirmed green, open assumptions",
r"""`tc.types` lookups by internal code, generic parameter names.
7. **The VM changes at most in one place.**""",
r"""`tc.types` lookups by internal code, generic parameter names.
   * Confirmed green by the maintainer (rev 62: 262 passed, 0 failed, 0 skipped).
   * Behaviour chosen in round 3 that the maintainer has NOT yet confirmed (he did not answer the questions; the implemented default stays until he does, then fix this list): (1) the import filters apply to type names, so `from times import now` hides `DateTime`; (2) `x of DateTime` is not checked for the import; (3) a value of a native type that comes through a lib is usable without the import as long as its type name is not written; (4) whether names forwarded by `export html` pass the gate under `--strict-std` (item 10, manual check there).
7. **The VM changes at most in one place.**""")

p.edit("ARCHITECTURE.md", "20.2 item 10 manual check, new item 11 (REPL)",
r"""is not tested (question for round 5).

### 20.3 Maintainer decisions""",
r"""is not tested (question for round 5).
    Manual check (a minute, no test needed): `lib/e.nash` holds the two lines `import html` and `export html`; `main.nash` holds `import "lib/e"`, `let n = parseHtml("<p>hi</p>")` and `echo n.text`; run `nash --strict-std main.nash`. It prints `hi` when the forwarded names pass the gate, and `Unknown proc 'parseHtml' (builtin of module 'html': add 'import html')` when they do not. Report which one happens; round 5 decides what is wanted.
11. **REPL and manual (round 4, implemented in rev 63).** A native module is shown by the REPL through the tables a file module uses (`moduleAliases`, `activeImports`, `ModuleInfo.types`); the names that have no scope entry are read from the registry of 08b, so completion, inspection and the checker cannot drift.
    * `moduleMemberNames` (19): for `m.isNative` the names are `nativeMembers(m.nativeName)`, `nativeTypeNames` and the members of the enum types (`mJan..dSun`; the file-module code hides them because every scope is seeded with them). `alias.<Tab>`, the count of `?alias` and of `:modules` all use it.
    * `completeModuleName` (19) takes `withNative` (false after `include`): bare `ti` -> `times`, `std/js` -> `std/json`; a file module of the same name is not listed twice.
    * Identifier completion (19): the pools of builtin types, builtin functions, `tc.globalScope.syms` (the seeded constants) and `tc.types` pass `nativeNameShown` / `nativeConstShown` / `nativeTypeShown`, which call the gate predicates of 08b (`nativeVisible`, `nativeOwnerVisible`) only when `tc.strictStd` is on; a user type or enum that replaced a native name is recognised by reference identity and stays visible. A native binding is skipped in the loop over `activeImports` because those pools already cover it.
    * `:modules` (21): native rows (`ModuleInfo.nativeName`, note `native`, path `(built in)`), also found through `curModule.moduleAliases` when the module is not a key of `tc.modules`; rows are ordered by path, then by name (the native rows share one path). `?alias` prints `(built in, native module)`; `?alias.name` of a builtin prints its `BuiltinDocs` row (`nativeModuleOwns`).
    * Not changed: 16, 17 (a native alias is a key of `curModule.moduleAliases`, which the highlighter reads: check by hand that `times` is underlined after `import times`), 24, `TcSnapshot`.
    * REPL tests: n336–n337 run without `--strict-std`; n337b (`# nash-flags: --strict-std`) covers the gate of the identifier completion: hidden before the import, `DateTime` / `mJan` after `import times`, nothing unqualified after `import html as h` (only `h.parseHtml`), `from json import toJson` offers `toJson` and not `toJsonPretty`. Still by hand: the highlighter (`times` underlined after `import times`).

### 20.3 Maintainer decisions""")

p.edit("ARCHITECTURE.md", "20.4 round 4: delivered note",
r"""* **Tests:** `n336`-`n337` as REPL transcripts in `tests/repl/` (`tools/run_repl_tests.py`).
""",
r"""* **Tests:** `n336`-`n337` as REPL transcripts in `tests/repl/` (`tools/run_repl_tests.py`).
  * **Delivered in rev 63:** changes in 19, 21, 22 only (details: 20.2 item 11); 16, 17, 24 and `tools/check_sync.py` were sent and needed no edit.
""")

p.edit("ARCHITECTURE.md", "20.6 round 3 row: confirmed",
r"""| 3 | `mod-import3` | delivered (rev 62, base `cb2cb38`) — expected: 249 + 13 = 262 tests (`check_sync.py` unchanged) |""",
r"""| 3 | `mod-import3` | confirmed green (rev 62, base `cb2cb38`; reported at rev 63: 262 passed, 0 failed, 0 skipped) |""")

p.edit("ARCHITECTURE.md", "20.6 round 4 row: delivered",
r"""| 4 | `mod-import4` | planned | n336–n337 (`tests/repl/`) | send: `16, 17, 19, 21, 22, 24, tools/check_sync.py`; round 3 filled `ModuleInfo.types` and the `times` scope of native modules, so `alias.<Tab>` / `?alias` can list `nativeTypeNames(module)` and the enum constants besides `nativeMembers(module)` |""",
r"""| 4 | `mod-import4` | delivered (rev 63, base `b3902fa`) — expected: `run_tests.py` unchanged (262), `tools/run_repl_tests.py`: n298, n299, n336, n337, n337b ok, `check_sync.py` unchanged (manual lines <= 78 columns, check 6) | n336–n337, n337b (`tests/repl/`) | Files: `19 (moduleMemberNames, completeModuleName, nativeNameShown / nativeTypeShown / nativeConstShown, identifier pool), 21 (moduleBindingNotes, printModulesTable, inspectModule, inspectModuleMember), 22 (ManualSource sections 9, 12, 13), tools/run_repl_tests.py (header `# nash-flags:`), ARCHITECTURE.md`; 16, 17, 24 and `tools/check_sync.py` need no edit; no new `TypeChecker` field; details in 20.2 item 11. n337b runs with the header `# nash-flags: --strict-std`; `tools/run_repl_tests.py` also changed (header support) |""")

p.edit("ARCHITECTURE.md", "20.6 round 5 row: open questions",
r"""| 5 | `mod-import5` | planned | n338–n339 | send: `08, 08b, 25, run_tests.py` + failing existing test `.nash` files |""",
r"""| 5 | `mod-import5` | planned | n338–n339 | send: `08, 08b, 25, run_tests.py` + failing existing test `.nash` files; open from round 3: the four unconfirmed assumptions of 20.2 item 6, among them `export html` under the gate (manual check in item 10); when the flag is gone, remove the header line of `tests/repl/n337b_native_strict.repl` |""")

p.edit("ARCHITECTURE.md", "14.9 work board: round 4 delivered",
r"""10, 11, 15, 16, 21 (+ 17, 19, 22, 24 in round 4) | rounds 1-3 delivered (`mod-import1` rev 60, `mod-import2` rev 61, `mod-import3` rev 62); next: round 4 `mod-import4` |""",
r"""10, 11, 15, 16, 19, 21, 22 | rounds 1-4 delivered (`mod-import1` rev 60, `mod-import2` rev 61, `mod-import3` rev 62, `mod-import4` rev 63); next: round 5 `mod-import5` |""")

p.edit("ARCHITECTURE.md", "section 12: REPL tests n336-n337",
r"""Tab itself needs a terminal, so completion is tested through `:complete <line>`.""",
r"""Tab itself needs a terminal, so completion is tested through `:complete <line>`. n336 (a native module in the REPL: `:modules`, `alias.<Tab>` for `times` / `html` / `json`, `import <Tab>`, `?times`, `?times.epochTime`, `?times.Month`, `?times.mJan`, an unknown member), n337 (`import json as j`, `from times import nil`, `from html import parseHtml`: `:modules` notes, completion through the aliases, `?j`); both run without `--strict-std`. n337b (header `# nash-flags: --strict-std`, same rule as in `tests/new`: among the first 5 lines; the runner puts the flags before `-i _start.nash` and drops the line from the input): the identifier completion under the gate.""")

p.edit("ARCHITECTURE.md", "section 13: done mod-import4",
r"""* Done: the `:full_help` manual (22) is the markup text `ManualSource`""",
r"""* Done (mod-import4): native stdlib modules in the REPL: `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name` and `:modules` treat `times` / `json` / `html` like a file module (names from the 08b registry, `:modules` note `native`, path `(built in)`); under `--strict-std` the identifier completion offers a native name only when its module is imported; `ManualSource` sections 9, 12 and 13 describe it. Details and the by-hand check of the strict completion: 20.2 item 11.
* Done: the `:full_help` manual (22) is the markup text `ManualSource`""")

p.edit("ARCHITECTURE.md", "decision log: rev 63",
r"""same filter meaning as Nim's `from M import a` |
""",
r"""same filter meaning as Nim's `from M import a` |
| (rev 63, section 20) The REPL shows a native module through the tables of a file module and reads the names without a scope entry (builtins, the `times` constants) from the 08b registry; under `strictStd` the identifier completion filters native names with the predicates of the type checker (`nativeVisible`, `nativeOwnerVisible`) | one source of truth (08b): completion, inspection and the gate cannot drift; no new `TypeChecker` field, so `TcSnapshot` is untouched; the highlighter needs nothing because a native alias is a key of `moduleAliases` |
""")

p.run()
