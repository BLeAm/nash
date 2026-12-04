#!/usr/bin/env python3
"""
mod-import3 (std-3-types): native TYPES and ENUM CONSTANTS of the stdlib modules `times`, `json`, `html`.

  * 08b registry: HtmlNode -> html, JsonNode -> json, DateTime/Duration/TimeInterval/Timezone/Month/WeekDay -> times;
    the enum constants mJan..mDec / dMon..dSun belong to `times`.
  * a native ModuleInfo now carries its types (`ModuleInfo.types`) and the enum constants (its scope), so `html.HtmlNode`,
    `times.Month`, `times.mJan` and `times.Month.mJan` resolve through the ordinary qualified-lookup code (no new code in 10 for that).
  * unqualified use is gated (only with --strict-std): type names in resolveTypeBase (08) / exprToType, `Month.mJan` (10),
    constructors `DateTime(...)` (10), enum constants in the ekIdent branch (10).
  * no new TypeChecker field (TcSnapshot unchanged), no new enum member (R9).

base commit seen by the author: cb2cb38 (branch dev-native_builtin_mod_namespace)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-import3",
          title="native stdlib modules round 3: gated types and enum constants (HtmlNode, JsonNode, DateTime, Month, ...)",
          requires=["mod-import2"])

# ------------------------------------------------------------------ 08
p.edit("src/08_typechecker_core.nim", "forward declaration of the native type gate (defined in 08b)",
'''proc resolveType(tc: TypeChecker, tn: TypeNode): NType

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int, tmpl: Stmt = nil): NType
''',
'''proc resolveType(tc: TypeChecker, tn: TypeNode): NType

# Defined in 08b (section 20): an error for a native stdlib type used without its import (only with strictStd).
proc requireNativeType(tc: TypeChecker, name: string, line: int)

proc instantiateGenericType(tc: TypeChecker, name: string, args: seq[NType], line: int, tmpl: Stmt = nil): NType
''')

p.edit("src/08_typechecker_core.nim", "gate the unqualified type name in resolveTypeBase",
'''    tc.checkAmbiguousType(tn.tnName, tn.line)
    if tn.tnArgs.len > 0:
      var targs: seq[NType]
''',
'''    tc.requireNativeType(tn.tnName, tn.line)      # INVARIANT(20.2 item 6): a qualified type (above) never asks this gate
    tc.checkAmbiguousType(tn.tnName, tn.line)
    if tn.tnArgs.len > 0:
      var targs: seq[NType]
''')

# ------------------------------------------------------------------ 08b
p.edit("src/08b_std_modules.nim", "type registry tables and helpers (round 3)",
'''proc nativeModuleNames(): seq[string] =
  @["times", "json", "html"]
''',
'''# Round 3 (20.2 item 6): the types of the native modules. The enum constants `mJan..mDec` and `dMon..dSun` are the members of
# the types `Month` and `WeekDay` and belong to `times` as well (they are read from those types, never listed twice).
# `Regex`, `Rune`, `Process`, `HashSet` stay core.
const
  NativeHtmlTypes = ["HtmlNode"]
  NativeJsonTypes = ["JsonNode"]
  NativeTimesTypes = ["DateTime", "Duration", "TimeInterval", "Timezone", "Month", "WeekDay"]

proc nativeTypeNames(modName: string): seq[string] =
  case modName
  of "html": @NativeHtmlTypes
  of "times": @NativeTimesTypes
  of "json": @NativeJsonTypes
  else: @[]

# Owner of a type name (\"\" = core or not a native type).
proc nativeTypeOwner(name: string): string =
  if name in NativeHtmlTypes: return "html"
  if name in NativeTimesTypes: return "times"
  if name in NativeJsonTypes: return "json"
  ""

# The canonical NType of a native type (NOT tc.types[name]: a user type of the same name may have replaced that entry).
proc nativeTypeValue(name: string): NType =
  case name
  of "HtmlNode": tHtml
  of "JsonNode": tJson
  of "DateTime": tDateTime
  of "Duration": tDuration
  of "TimeInterval": tTimeInterval
  of "Timezone": tTimezone
  of "Month": tMonth
  of "WeekDay": tWeekDay
  else: NType(nil)

proc nativeModuleNames(): seq[string] =
  @["times", "json", "html"]
''')

p.edit("src/08b_std_modules.nim", "native ModuleInfo carries its types and enum constants",
'''  result = ModuleInfo(absPath: key, shortName: name, scope: sc, exports: sc,
                      genericProcs: initTable[string, seq[Stmt]](),
                      isNative: true, nativeName: name)
  sc.homeModule = result
  tc.modules[key] = result
''',
'''  result = ModuleInfo(absPath: key, shortName: name, scope: sc, exports: sc,
                      genericProcs: initTable[string, seq[Stmt]](),
                      isNative: true, nativeName: name)
  sc.homeModule = result
  # Round 3: `html.HtmlNode`, `times.Month`, `times.mJan` ... use the ordinary qualified lookup (lookupModuleType /
  # lookupQualifiedSym), which reads these two tables. An unqualified enum constant is still found in the seeded scope of the
  # importing module; the gate for it sits in the ekIdent branch of 10 (checkNativeConst).
  for tn in nativeTypeNames(name):
    result.types[tn] = nativeTypeValue(tn)
  if name == "times":
    for tt in [tMonth, tWeekDay]:
      for idx, mem in tt.enumMembers:
        sc.syms[mem] = SymInfo(typ: tt, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)
  tc.modules[key] = result
''')

p.edit("src/08b_std_modules.nim", "visibility of native types and enum constants (round 3)",
'''  \" (builtin of module '\" & owner & \"': add 'import \" & owner & \"')\"
''',
'''  \" (builtin of module '\" & owner & \"': add 'import \" & owner & \"')\"

# Same rule as nativeVisible, for any name that the import filters (`except`, `from M import a, b`, `from M import nil`) apply to.
proc nativeOwnerVisible(tc: TypeChecker, owner, name: string): bool =
  if not tc.strictStd or tc.curModule.isNil: return true
  for b in tc.curModule.activeImports:
    if not b.modInfo.isNative or b.modInfo.nativeName != owner: continue
    if not b.importAllows(name): continue
    if b.isFrom or b.modInfo in tc.curModule.moduleAliases.getOrDefault(owner): return true
  false

# INVARIANT(20.2 item 6): a native type name written WITHOUT a module qualifier needs the import of its module, unless the
# current module declares a type of that name itself. Qualified names (`html.HtmlNode`) go through resolveQualifiedType and never
# ask. Only the type NAMES are gated: a value of such a type (returned by a module that imported it) needs no import.
proc requireNativeType(tc: TypeChecker, name: string, line: int) =
  let owner = nativeTypeOwner(name)
  if owner.len == 0 or not tc.strictStd or tc.curModule.isNil: return
  if name in tc.curModule.ownTypeNames: return
  if tc.nativeOwnerVisible(owner, name): return
  cfail("TypeError", "Unknown type '" & name & "' (type of module '" & owner & "': add 'import " & owner & "')",
        line, tc.curFile)

# The enum constants `mJan..mDec` / `dMon..dSun` (checked by identity of their enum type: a user enum with a member of the
# same name is not affected). Called on the FIRST visit of an ekIdent (10); a node rewritten from `times.mJan` is already bound.
proc checkNativeConst(tc: TypeChecker, name: string, info: SymInfo, line: int) =
  if not tc.strictStd or not info.isEnumConst or info.typ.isNil: return
  if info.typ != tMonth and info.typ != tWeekDay: return
  if tc.nativeOwnerVisible("times", name): return
  cfail("TypeError", "Undeclared identifier '" & name & "' (constant of module 'times': add 'import times')",
        line, tc.curFile)
''')

# ------------------------------------------------------------------ 10
p.edit("src/10_typechecker_expr.nim", "gate an unqualified enum constant (first visit of the identifier)",
'''    if e.typ.isNil: tc.checkAmbiguousSym(e.identName, e.line)
    tc.bindIdent(e, info)
''',
'''    if e.typ.isNil:
      tc.checkAmbiguousSym(e.identName, e.line)
      tc.checkNativeConst(e.identName, info, e.line)     # INVARIANT(20.2 item 6): mJan..dSun need `import times`
    tc.bindIdent(e, info)
''')

p.edit("src/10_typechecker_expr.nim", "gate a type name used as an expression (exprToType)",
'''    if e.identName notin tc.types:
      cfail("TypeError", "Unknown type '" & e.identName & "'", e.line, tc.curFile)
    return tc.types[e.identName]
''',
'''    if e.identName notin tc.types:
      cfail("TypeError", "Unknown type '" & e.identName & "'", e.line, tc.curFile)
    tc.requireNativeType(e.identName, e.line)
    return tc.types[e.identName]
''')

p.edit("src/10_typechecker_expr.nim", "gate `Month.mJan` (enum type name as the dot target)",
'''      if et.kind == tkEnum:
        if e.dotField notin et.enumMembers:
          cfail("TypeError", "'" & e.dotField & "' is not a member of enum '" & et.enumName & "'", e.line, tc.curFile)
        e.typ = et; return e.typ
''',
'''      if et.kind == tkEnum:
        tc.requireNativeType(e.dotTarget.identName, e.line)
        if e.dotField notin et.enumMembers:
          cfail("TypeError", "'" & e.dotField & "' is not a member of enum '" & et.enumName & "'", e.line, tc.curFile)
        e.typ = et; return e.typ
''')

p.edit("src/10_typechecker_expr.nim", "gate an object constructor `DateTime(...)`; a qualified one is marked callStd",
'''        if okT and qt.kind == tkObject:
          e.callTarget = Expr(line: e.line, kind: ekIdent, identName: qt.objName)
    if e.callTarget.kind == ekIdent and e.callTarget.identName in tc.types:
      let ot = tc.types[e.callTarget.identName]
      if ot.kind == tkObject:
        if e.callArgs.len > 0:
''',
'''        if okT and qt.kind == tkObject:
          e.callTarget = Expr(line: e.line, kind: ekIdent, identName: qt.objName)
          e.callStd = true      # INVARIANT(20.2 item 6): the rewritten node must not ask the native type gate when re-checked (6.2)
    if e.callTarget.kind == ekIdent and e.callTarget.identName in tc.types:
      let ot = tc.types[e.callTarget.identName]
      if ot.kind == tkObject:
        if not e.callStd: tc.requireNativeType(e.callTarget.identName, e.line)
        if e.callArgs.len > 0:
''')

p.edit("src/08_typechecker_core.nim", "comment: the date/time types are no longer unconditionally visible",
'''  # NOTE(design): the date/time types are always visible (no import); see 04b_times.nim
''',
'''  # NOTE(design): the date/time types are visible without an import unless strictStd is on (section 20; the gate is
  # requireNativeType / checkNativeConst in 08b); see 04b_times.nim
''')

# ------------------------------------------------------------------ tests (all but n328b run with --strict-std)
H = "# nash-flags: --strict-std\n"

def err(name, msg, body, extra=""):
    p.new_file("tests/new/%s.nash" % name, "error test " + name,
               "# expect-error: " + msg + "\n" + H + body)

def ok(name, body, expected, flags=True):
    p.new_file("tests/new/%s.nash" % name, "test " + name, (H if flags else "") + body)
    p.new_file("tests/new/%s.expected" % name, "expected output of " + name, expected)

err("n326_gate_type_err",
    "Unknown type 'DateTime' (type of module 'times': add 'import times')",
    "# a native type name needs the import of its module (here in a proc signature)\n"
    "proc show(d: DateTime) =\n"
    "  echo \"never\"\n")

ok("n326b_gate_user_type_shadows",
   "# a type declared by the script itself is never hidden, even when a native type has the same name\n"
   "type Duration = object\n"
   "  secs: int\n"
   "type Month = enum Jan, Feb, Mar\n"
   "let d = Duration(secs: 90)\n"
   "echo d.secs\n"
   "let m: Month = Feb\n"
   "echo ord(m)\n"
   "echo m == Feb\n",
   "90\n1\ntrue\n")

ok("n326c_gate_core_types_free",
   "# Regex, Rune, seq and Table are core types: no import needed even in strict mode\n"
   "let r: Regex = re\"a+\"\n"
   "let u: Rune = \"a\"\n"
   "let ws: seq[Rune] = @[u, u]\n"
   "echo u\n"
   "echo ws.len\n"
   "echo \"core ok\"\n",
   "a\n2\ncore ok\n")

ok("n327_gate_types_ok",
   "# with the imports every native type name and enum constant can be written unqualified\n"
   "import times\n"
   "import html\n"
   "import json\n"
   "\n"
   "type Holder = object\n"
   "  m: Month\n"
   "  w: WeekDay\n"
   "\n"
   "proc describe(m: Month): string =\n"
   "  \"month \" & $m\n"
   "\n"
   "proc firstPara(doc: HtmlNode): string =\n"
   "  text(selectFirst(doc, \"p\"))\n"
   "\n"
   "let h = Holder(m: mMar, w: dSun)\n"
   "echo describe(h.m)\n"
   "echo h.w\n"
   "let doc: HtmlNode = parseHtml(\"<p>hi</p>\")\n"
   "echo firstPara(doc)\n"
   "let j: JsonNode = parseJson(\"[1, 2, 3]\")\n"
   "echo j.len\n"
   "let t: DateTime = now()\n"
   "let ms: seq[Month] = @[mJan, mFeb]\n"
   "echo ms.len\n"
   "echo mDec\n"
   "echo Month.mApr\n",
   "month March\nSunday\nhi\n3\n2\nDecember\nApril\n")

ok("n328_gate_qualified_types",
   "# qualified types and constants work under an alias, where the bare names are hidden\n"
   "import times as t\n"
   "import html as h\n"
   "import json as j\n"
   "\n"
   "var m: t.Month = t.mJan\n"
   "echo m\n"
   "echo t.Month.mFeb\n"
   "echo t.dSun\n"
   "let w: t.WeekDay = t.dMon\n"
   "echo w\n"
   "let doc: h.HtmlNode = h.parseHtml(\"<p>x</p>\")\n"
   "echo h.text(h.selectFirst(doc, \"p\"))\n"
   "let js: j.JsonNode = j.parseJson(\"[1, 2]\")\n"
   "echo js.len\n"
   "let stamp: t.DateTime = t.now\n"
   "echo \"ok\"\n",
   "January\nFebruary\nSunday\nMonday\nx\n2\nok\n")

ok("n328b_qualified_types_default_mode",
   "# no --strict-std: qualified native types resolve too, and the bare names stay usable without an import\n"
   "import times\n"
   "var m: times.Month = times.mMar\n"
   "echo m\n"
   "echo times.Month.mJul\n"
   "var d: DateTime = now()\n"
   "let doc: HtmlNode = parseHtml(\"<b>y</b>\")\n"
   "echo text(selectFirst(doc, \"b\"))\n"
   "echo mSep\n",
   "March\nJuly\ny\nSeptember\n", flags=False)

err("n329_gate_enum_const_err",
    "Undeclared identifier 'mJan' (constant of module 'times': add 'import times')",
    "# an enum constant of module times needs the import\n"
    "echo mJan\n")

err("n330_gate_alias_hides_type_err",
    "Unknown type 'Month' (type of module 'times': add 'import times')",
    "# `import times as t` offers t.Month and t.mJan, but not the bare type name\n"
    "import times as t\n"
    "echo t.mJan\n"
    "var m: Month = t.mJan\n")

ok("n331_gate_from_import_types",
   "# `from times import Month, mJan, WeekDay`: those names unqualified, everything else qualified\n"
   "from times import Month, mJan, WeekDay\n"
   "var m: Month = mJan\n"
   "echo m\n"
   "echo Month.mDec\n"
   "let w: WeekDay = times.dSun\n"
   "echo w\n"
   "echo WeekDay.dMon\n",
   "January\nDecember\nSunday\nMonday\n")

err("n332_gate_from_import_hides_type_err",
    "Unknown type 'JsonNode' (type of module 'json': add 'import json')",
    "# `from json import toJson` does not offer the type name JsonNode (Nim semantics of `from M import a`)\n"
    "from json import toJson\n"
    "proc keep(j: JsonNode) =\n"
    "  echo \"never\"\n")

p.new_file("tests/new/lib/m333_mk.nash", "helper of n333",
"""# helper of n333: a module with its own imports; no `*`, so everything is exported
import times
import html

proc firstMonth(): Month =
  mFeb

proc makeDoc(): HtmlNode =
  parseHtml("<p>hello</p>")

proc paraText(doc: HtmlNode): string =
  text(selectFirst(doc, "p"))
""")
ok("n333_gate_value_without_import",
   "# values of native types flow through a module; the script never writes a type name, so it needs no import\n"
   "import m333_mk\n"
   "let m = firstMonth()\n"
   "echo m\n"
   "let doc = makeDoc()\n"
   "echo paraText(doc)\n"
   "let ms = @[firstMonth(), firstMonth()]\n"
   "echo ms.len\n",
   "February\nhello\n2\n")

p.new_file("tests/new/lib/m334_noimport.nash", "helper of n334",
"""# helper of n334: writes a native type name without importing its module
proc width(m: Month): int =
  1
""")
err("n334_gate_lib_needs_import_err",
    "Unknown type 'Month' (type of module 'times': add 'import times')",
    "# a module needs its OWN import: the import of the script does not count for it\n"
    "import times\n"
    "import m334_noimport\n"
    "echo \"never\"\n")

p.new_file("tests/new/lib/m335_generic.nash", "helper of n335",
"""# helper of n335: a generic type and proc of a module that imports `times` itself
import times

type Wrap[T] = object
  item: T
  month: Month

proc wrap[T](x: T): Wrap[T] =
  Wrap[T](item: x, month: mApr)
""")
ok("n335_gate_generic_home_context",
   "# a generic is checked in the context of its home module: `Month` and `mApr` in its body need the imports of\n"
   "# the lib, not of the script that instantiates it\n"
   "import m335_generic\n"
   "let w = wrap(42)\n"
   "echo w.item\n"
   "echo w.month\n"
   "let s = wrap(\"x\")\n"
   "echo s.item\n",
   "42\nApril\nx\n")

# ------------------------------------------------------------------ ARCHITECTURE.md
A = "ARCHITECTURE.md"
p.edit(A, "revision number", "**Revision 61** (2026-12-05).", "**Revision 62** (2026-12-05).")

p.edit(A, "rev 61 confirmed green + rev 62 history entry",
"not yet run by the maintainer (expected: the total of the green round-1 run + 10; `check_sync.py` unchanged).",
"confirmed green by the maintainer (249 tests passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 242 builtins typed, 248 documented rows).\n"
"rev 62 = native stdlib modules round 3 `mod-import3`: native types and enum constants: registry `NativeHtmlTypes` / `NativeJsonTypes` / `NativeTimesTypes` (08b); a native `ModuleInfo` carries its `types` and the `times` enum constants, so `html.HtmlNode`, `times.Month`, `times.mJan`, `times.Month.mJan` use the ordinary qualified lookup; unqualified type names and `mJan..dSun` are gated by `requireNativeType` / `checkNativeConst` (08, 08b, 10) under `--strict-std`; tests n326–n335, n326b, n326c, n328b (+ helpers `lib/m333_mk.nash`, `lib/m334_noimport.nash`, `lib/m335_generic.nash`); not yet run by the maintainer (expected: 249 + 13 = 262; `check_sync.py` unchanged).")

p.edit(A, "last verified state",
"Last verified state: all 232 tests in `tests/` pass (`python3 run_tests.py --nash <binary>`), plus 2 REPL transcript tests (`python3 tools/run_repl_tests.py --nash <binary>`).",
"Last verified state (rev 61, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 249 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`), and `python3 tools/check_sync.py` is in sync (48 lexer words, 242 builtins typed, 248 documented rows).")

p.edit(A, "20.2 item 6 implemented",
"6. **Types and enum constants (round 3):** `HtmlNode`, `JsonNode`, `DateTime`, `Duration`, `TimeInterval`, `Timezone`, `Month`, `WeekDay` and enum constants `mJan..dSun` are gated in Round 3 (`Regex`, `Rune`, `Process`, `HashSet` stay core). `html.HtmlNode` / `times.DateTime` / `times.Month.mJan` resolve through the native module.",
"6. **Types and enum constants (round 3, implemented in rev 62):** `HtmlNode` (html), `JsonNode` (json), `DateTime`, `Duration`, `TimeInterval`, `Timezone`, `Month`, `WeekDay` (times) and the enum constants `mJan..mDec`, `dMon..dSun` (times; read from `tMonth` / `tWeekDay`, never listed twice) are gated; `Regex`, `Rune`, `Process`, `HashSet` stay core.\n"
"   * Registry (08b): `NativeHtmlTypes` / `NativeJsonTypes` / `NativeTimesTypes`, `nativeTypeNames(module)`, `nativeTypeOwner(name)`, `nativeTypeValue(name)` (the canonical `NType`, never `tc.types[name]`, which a user type of the same name may have replaced).\n"
"   * `getOrCreateNativeModule` (08b) fills `ModuleInfo.types` and, for `times`, the enum constants into the native scope, so `html.HtmlNode`, `times.Month`, `times.mJan` and `times.Month.mJan` use the ordinary qualified lookup of section 19 (`lookupModuleType`, `lookupQualifiedSym`; no new code in 10). `from times import Month, mJan` passes `bindImportItem` (11) for the same reason.\n"
"   * Gate for a type NAME: `requireNativeType` (08b, forward-declared in 08) is called for an UNQUALIFIED name in `resolveTypeBase` (08), `exprToType` (10), `Month.mJan` (10) and an object constructor `DateTime(...)` (10). It passes when `strictStd` is off, when the current module declares a type of that name (`ownTypeNames`), or when `nativeOwnerVisible` finds a binding by the rule of `nativeVisible` (a `from` binding or the module bound under its own name, and `importAllows(binding, TYPE name)`): `from times import now` does NOT offer `DateTime`, and `import times as t` offers only `t.DateTime`.\n"
"   * Gate for a constant: `checkNativeConst` (08b) runs on the FIRST visit of an `ekIdent` (10, `e.typ.isNil`, like `checkAmbiguousSym`) and tests the identity of the enum type (`tMonth` / `tWeekDay`), so a user enum with a member `mJan` is untouched; a node rewritten from `times.mJan` is already bound and never asks again. A qualified constructor `times.DateTime(...)` is rewritten to the plain constructor and marked `callStd` (the field is reused) so that a re-check (6.2) passes.\n"
"   * Errors: `Unknown type 'DateTime' (type of module 'times': add 'import times')`, `Undeclared identifier 'mJan' (constant of module 'times': add 'import times')`.\n"
"   * Only type NAMES are gated, not values: a `Month` returned by a module that imported `times` is usable by a script that never writes the name. A generic of module M is checked in the context of M (`enterHome`, 08), so `Month` inside it needs M's import, not the instantiating script's (n335).\n"
"   * NOT gated, on purpose: `x of T` (native types have no inheritance and the rewritten node cannot be told apart on a re-check), `tc.types` lookups by internal code, generic parameter names.")

p.edit(A, "20.2 item 10: known gaps replaced by what the maintainer verified",
"Known gaps (not verified by a compiler): `export html` in a lib does not give its importer the names (round 1 does not resolve it either); mixed forms of one native module in one file (`import html as h` + `import html`) use the union of both bindings.",
"Verified by the maintainer (rev 62, run without the flag): `import html` + `export html` in a lib gives the importer the html names, and `import html as h` together with `import html` in one file makes both `html.f` and `h.f` work. Still open: under `--strict-std` the gate looks only at the DIRECT native bindings of the current module, so whether a name that arrives through `export html` of a lib passes the gate is not tested (question for round 5).")

p.edit(A, "20.6 status board: round 3 delivered, round 4 note",
"| 3 | `mod-import3` | planned | n326–n335 | send: `08, 08b, 10, 11`; reuse `nativeVisible` / `nativeHint` (08b) and `callStd`-style marking for qualified types; tests keep the header `# nash-flags: --strict-std` |\n"
"| 4 | `mod-import4` | planned | n336–n337 (`tests/repl/`) | send: `16, 17, 19, 21, 22, 24, tools/check_sync.py` |",
"| 3 | `mod-import3` | delivered (rev 62, base `cb2cb38`) — expected: 249 + 13 = 262 tests (`check_sync.py` unchanged) | n326–n335, n326b, n326c, n328b | Files: `08 (forward declaration, gate in resolveTypeBase), 08b (type registry, native types and constants in getOrCreateNativeModule, requireNativeType, checkNativeConst), 10 (ekIdent, exprToType, Month.mJan, constructor), ARCHITECTURE.md` (+ helpers `tests/new/lib/m333_mk.nash`, `m334_noimport.nash`, `m335_generic.nash`); `11` needed no edit; details in 20.2 item 6; all but n328b run with `# nash-flags: --strict-std` |\n"
"| 4 | `mod-import4` | planned | n336–n337 (`tests/repl/`) | send: `16, 17, 19, 21, 22, 24, tools/check_sync.py`; round 3 filled `ModuleInfo.types` and the `times` scope of native modules, so `alias.<Tab>` / `?alias` can list `nativeTypeNames(module)` and the enum constants besides `nativeMembers(module)` |")

p.edit(A, "14.9 work board row",
"rounds 1-2 delivered (`mod-import1` rev 60, `mod-import2` rev 61); next: round 3 `mod-import3` |",
"rounds 1-3 delivered (`mod-import1` rev 60, `mod-import2` rev 61, `mod-import3` rev 62); next: round 4 `mod-import4` |")

p.edit(A, "12 test index",
"n322–n323 share `lib/m322_makenode.nash`). Helper modules",
"n322–n323 share `lib/m322_makenode.nash`), n326–n335 + n326b, n326c, n328b the gate of native TYPES and enum constants (`HtmlNode`, `DateTime`, `Month`, `mJan` ...; run with `--strict-std` except n328b; n326, n329, n330, n332, n334 are error tests; helpers `lib/m333_mk.nash`, `lib/m334_noimport.nash`, `lib/m335_generic.nash`). Helper modules")

p.edit(A, "17 decision log row",
"`import html as h` hides the bare names like Nim |\n",
"`import html as h` hides the bare names like Nim |\n"
"| (rev 62, section 20) Native types are gated by NAME only (`requireNativeType`), native enum constants by `checkNativeConst` on the first visit of an identifier; a native module carries its types and enum constants so qualified use needs no new code; the import filters apply to type and constant names like builtin names (`from times import now` does not offer `DateTime`) | a value of a native type needs no import (a module can hand a `Month` to a script); `tc.types` stays ONE global registry (19.2), so the gate must read the current module's bindings, not `tc.types`; same filter meaning as Nim's `from M import a` |\n")

p.run()
