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

proc nativeModuleNames(): seq[string] =
  @["times", "json", "html"]

proc nativeMembers(modName: string): seq[string] =
  case modName
  of "html": @NativeHtmlBuiltins
  of "times": @NativeTimesBuiltins
  of "json": @NativeJsonBuiltins
  else: @[]

proc nativeModuleOf(name: string): string =
  if name in NativeHtmlBuiltins: return "html"
  if name in NativeTimesBuiltins: return "times"
  if name in NativeJsonBuiltins: return "json"
  ""

# Resolves a bare module name (`json`) or `std/<name>` (`std/json`) to the native module name, or `""` when it is a file import.
# Explicit relative paths (`./json`, `../json`) and filenames with extensions (`json.nash`) always resolve as files (20.2 item 8).
proc resolveNativeModuleName(raw: string): string =
  if raw.startsWith("./") or raw.startsWith("../") or raw.endsWith(".nash") or raw.endsWith(".nsh"):
    return ""
  let cand = if raw.startsWith("std/"): raw[4 .. ^1] else: raw
  if cand in ["times", "json", "html"]: return cand
  ""

proc getOrCreateNativeModule(tc: TypeChecker, name: string): ModuleInfo =
  let key = "native:" & name
  if key in tc.modules: return tc.modules[key]
  let sc = newScope()
  result = ModuleInfo(absPath: key, shortName: name, scope: sc, exports: sc,
                      genericProcs: initTable[string, seq[Stmt]](),
                      isNative: true, nativeName: name)
  sc.homeModule = result
  tc.modules[key] = result

proc nativeModuleOwns(mods: seq[ModuleInfo], name: string): bool =
  for m in mods:
    if m.isNative and nativeModuleOf(name) == m.nativeName:
      return true
  false

# INVARIANT(20.2 item 4): the ONE visibility gate of the native stdlib builtins. A name that no native module owns (a core
# builtin, an operator-lowering name such as `timeAdd`) is always visible, and so is everything while strictStd is off. Only
# the bindings of the module being checked count (each file has its own imports). A binding counts when `importAllows` passes
# AND the module is bound under its own name (plain `import html`, `from html import ...`) or by an explicit `from` list:
# `import html as h` offers `h.x` but not `x`. Qualified calls never ask this gate (Expr.callStd / Expr.fjStd / viaModule).
proc nativeVisible(tc: TypeChecker, name: string): bool =
  if not tc.strictStd: return true
  let owner = nativeModuleOf(name)
  if owner.len == 0 or tc.curModule.isNil: return true
  for b in tc.curModule.activeImports:
    if not b.modInfo.isNative or b.modInfo.nativeName != owner: continue
    if not b.importAllows(name): continue
    if b.isFrom or b.modInfo in tc.curModule.moduleAliases.getOrDefault(owner): return true
  false

# Suffix of the errors for a native builtin used without its import ("" when the name is visible or not native).
proc nativeHint(tc: TypeChecker, name: string): string =
  if tc.nativeVisible(name): return ""
  let owner = nativeModuleOf(name)
  " (builtin of module '" & owner & "': add 'import " & owner & "')"
