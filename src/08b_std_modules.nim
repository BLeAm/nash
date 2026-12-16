# ==============================================================================
# 6b. Native Standard-Library Module Registry (Section 20: times, json, html)
# ==============================================================================
# CONTRACT(08b->16,check_sync): every BuiltinDocs row of category "HTML" -> "html", "Date/Time" -> "times",
# "JSON" -> "json" must be listed here (enforced by check 7 of tools/check_sync.py).
# Categories that stay always-available core (""): Regex, Unicode, OS/Path, OS/Env, File I/O, Process, Shell, Set, etc.
# Mixed category "Table/JSON" (6 rows, all stay in core "" because Table[K, V] uses them):
#   hasKey       -> "" (core: Table[K, V] and JsonNode)
#   keys         -> "" (core: Table[K, V] and JsonNode)
#   values       -> "" (core: Table[K, V])
#   getOrDefault -> "" (core: Table[K, V])
#   del          -> "" (core: Table[K, V] and JsonNode)
#   clear        -> "" (core: Table[K, V])

const
  NativeHtmlBuiltins = [
    "parseHtml", "loadHtml", "tag", "nodeKind", "attr", "hasAttr", "attrs",
    "classes", "hasClass", "text", "innerHtml", "outerHtml", "children",
    "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText",
    "select", "selectFirst", "matches", "closest",
    "texts", "attrValues", "filterSel", "notSel", "siblings", "parents",
    "nextAll", "prevAll", "descendants", "rootNode", "indexInParent",
    "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass",
    "setText", "setHtml", "remove",
    "append", "prepend", "before", "after", "replaceWith", "newElement",
    "newText", "cloneNode", "parseHtmlFragment", "prettyHtml",
    "fromHtmlTable", "htmlToJson"
  ]

  NativeTimesBuiltins = [
    "now", "utcNow", "epochTime", "utc", "local", "fixedZone",
    "initDateTime", "initDuration", "initTimeInterval", "fromUnix", "toUnix",
    "inZone", "toUtc", "toLocal", "isLeapYear", "getDaysInMonth",
    "getDaysInYear", "getDayOfWeek", "getDayOfYear", "isoWeek",
    "monthNumber", "toMonth", "isNegative", "inWeeks", "inDays", "inHours",
    "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds",
    "inNanoseconds", "format", "parse", "parseIso"
  ]

  NativeJsonBuiltins = [
    "toJson", "toJsonPretty", "parseJson", "fromJson",
    "getStr", "getInt", "getFloat", "getBool", "toJsonNode"
  ]

  # Section 23 (round M1). The functions are documented rows (category "Math"); the constants are not procs: they have no
  # BuiltinDocs row and are turned into float literals by the ekIdent / ekDot branches of 10 (mathConstVal).
  NativeMathBuiltins = [
    "sin", "cos", "tan", "arcsin", "arccos", "arctan", "arctan2", "sinh", "cosh", "tanh",
    "arcsinh", "arccosh", "arctanh", "exp", "ln", "log", "log2", "log10", "pow", "sqrt", "cbrt", "hypot",
    "floor", "ceil", "round", "trunc", "isNaN", "isInf", "degToRad", "radToDeg",
    "floorDiv", "floorMod", "euclDiv", "euclMod", "divmod", "gcd", "lcm", "sgn", "clamp", "isqrt"
  ]
  NativeMathConsts = ["PI", "E", "TAU", "Inf", "NegInf", "NaN"]
  # Section 23 (round R1), BuiltinDocs category "Random".
  NativeRandomBuiltins = ["randomize", "rand", "sample", "shuffle", "gauss"]
  # Section 23 (round S1), BuiltinDocs category "Stats". `sum`, `min`, `max` over a seq are core on purpose (D15): listing them
  # here would hide the scalar `min` / `max` behind `import stats`.
  NativeStatsBuiltins = ["prod", "mean", "median", "variance", "varianceS", "stddev", "stddevS", "dot", "cumsum",
                         "linspace", "argmin", "argmax"]

# Round 3 (20.2 item 6): the types of the native modules. The enum constants `mJan..mDec` and `dMon..dSun` are the members of
# the types `Month` and `WeekDay` and belong to `times` as well (they are read from those types, never listed twice).
# `Regex`, `Rune`, `Process`, `HashSet` stay core.
const
  NativeHtmlTypes = ["HtmlNode"]
  NativeJsonTypes = ["JsonNode"]
  NativeTimesTypes = ["DateTime", "Duration", "TimeInterval", "Timezone", "Month", "WeekDay"]

# NOTE(design): Inf / NaN are built from their IEEE bit patterns (no dependency on what `system` exports under these names).
proc mathConstVal(name: string): (bool, float) =
  case name
  of "PI": return (true, 3.14159265358979323846)
  of "E": return (true, 2.71828182845904523536)
  of "TAU": return (true, 6.28318530717958647692)
  of "Inf": return (true, cast[float](0x7FF0000000000000'u64))
  of "NegInf": return (true, cast[float](0xFFF0000000000000'u64))
  of "NaN": return (true, cast[float](0x7FF8000000000000'u64))
  else: return (false, 0.0)

proc nativeTypeNames(modName: string): seq[string] =
  case modName
  of "html": @NativeHtmlTypes
  of "times": @NativeTimesTypes
  of "json": @NativeJsonTypes
  else: @[]

# Owner of a type name ("" = core or not a native type).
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
  @["times", "json", "html", "math", "random", "stats"]

proc nativeMembers(modName: string): seq[string] =
  case modName
  of "html": @NativeHtmlBuiltins
  of "times": @NativeTimesBuiltins
  of "json": @NativeJsonBuiltins
  of "math": @NativeMathBuiltins & @NativeMathConsts
  of "random": @NativeRandomBuiltins
  of "stats": @NativeStatsBuiltins
  else: @[]

proc nativeModuleOf(name: string): string =
  if name in NativeHtmlBuiltins: return "html"
  if name in NativeTimesBuiltins: return "times"
  if name in NativeJsonBuiltins: return "json"
  if name in NativeMathBuiltins or name in NativeMathConsts: return "math"
  if name in NativeRandomBuiltins: return "random"
  if name in NativeStatsBuiltins: return "stats"
  ""

# Resolves a bare module name (`json`) or `std/<name>` (`std/json`) to the native module name, or `""` when it is a file import.
# Explicit relative paths (`./json`, `../json`) and filenames with extensions (`json.nash`) always resolve as files (20.2 item 8).
proc resolveNativeModuleName(raw: string): string =
  if raw.startsWith("./") or raw.startsWith("../") or raw.endsWith(".nash") or raw.endsWith(".nsh"):
    return ""
  let cand = if raw.startsWith("std/"): raw[4 .. ^1] else: raw
  if cand in ["times", "json", "html", "math", "random", "stats"]: return cand
  ""

proc getOrCreateNativeModule(tc: TypeChecker, name: string): ModuleInfo =
  let key = "native:" & name
  if key in tc.modules: return tc.modules[key]
  let sc = newScope()
  result = ModuleInfo(absPath: key, shortName: name, scope: sc, exports: sc,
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

# True when `m` is the native module `owner`, or re-exports it (`export`, also through a chain) without excluding `name`.
proc forwardsNative(m: ModuleInfo, owner, name: string, seen: var seq[ModuleInfo]): bool =
  if m.isNative: return m.nativeName == owner
  if m in seen: return false
  seen.add(m)
  for rx in m.reexports:
    if name notin rx.excluded and forwardsNative(rx.modInfo, owner, name, seen): return true
  false

proc forwardsNative(m: ModuleInfo, owner, name: string): bool =
  var seen: seq[ModuleInfo]
  forwardsNative(m, owner, name, seen)

proc nativeModuleOwns(mods: seq[ModuleInfo], name: string): bool =
  let owner = nativeModuleOf(name)
  if owner.len == 0: return false
  for m in mods:
    if forwardsNative(m, owner, name): return true
  false

# Same rule for any name that the import filters (`except`, `from M import a, b`, `from M import nil`) apply to. Only the
# bindings of the module being checked count. A native binding counts when it is bound under its own name or by a `from`
# list (`import html as h` offers `h.x` but not `x`); a file module counts when it re-exports the native module.
proc nativeOwnerVisible(tc: TypeChecker, owner, name: string): bool =
  if tc.curModule.isNil: return true
  for b in tc.curModule.activeImports:
    if not b.importAllows(name): continue
    if b.modInfo.isNative:
      if b.modInfo.nativeName == owner and
         (b.isFrom or b.modInfo in tc.curModule.moduleAliases.getOrDefault(owner)): return true
    elif forwardsNative(b.modInfo, owner, name):
      return true
  false

# INVARIANT(20.2 item 4): the ONE visibility gate of the native stdlib builtins. A name that no native module owns (a core
# builtin, an operator-lowering name such as `timeAdd`) is always visible. Qualified calls never ask this gate
# (Expr.callStd / Expr.fjStd / viaModule).
proc nativeVisible(tc: TypeChecker, name: string): bool =
  let owner = nativeModuleOf(name)
  owner.len == 0 or tc.nativeOwnerVisible(owner, name)

# Suffix of the errors for a native builtin used without its import ("" when the name is visible or not native).
proc nativeHint(tc: TypeChecker, name: string): string =
  if tc.nativeVisible(name): return ""
  let owner = nativeModuleOf(name)
  " (builtin of module '" & owner & "': add 'import " & owner & "')"

# INVARIANT(20.2 item 6): a native type name written WITHOUT a module qualifier needs the import of its module, unless the
# current module declares a type of that name itself. Qualified names (`html.HtmlNode`) go through resolveQualifiedType and never
# ask. Only the type NAMES are gated: a value of such a type (returned by a module that imported it) needs no import.
proc requireNativeType(tc: TypeChecker, name: string, line: int) =
  let owner = nativeTypeOwner(name)
  if owner.len == 0 or tc.curModule.isNil: return
  if name in tc.curModule.ownTypeNames: return
  if tc.nativeOwnerVisible(owner, name): return
  cfail("TypeError", "Unknown type '" & name & "' (type of module '" & owner & "': add 'import " & owner & "')",
        line, tc.curFile)

# The enum constants `mJan..mDec` / `dMon..dSun` (checked by identity of their enum type: a user enum with a member of the
# same name is not affected). Called on the FIRST visit of an ekIdent (10); a node rewritten from `times.mJan` is already bound.
proc checkNativeConst(tc: TypeChecker, name: string, info: SymInfo, line: int) =
  if not info.isEnumConst or info.typ.isNil: return
  if info.typ != tMonth and info.typ != tWeekDay: return
  if tc.nativeOwnerVisible("times", name): return
  cfail("TypeError", "Undeclared identifier '" & name & "' (constant of module 'times': add 'import times')",
        line, tc.curFile)
