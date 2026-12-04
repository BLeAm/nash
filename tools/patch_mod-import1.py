#!/usr/bin/env python3
"""
Round 1 of Section 20 (`mod-import1` / `std-1-registry-import`):
  * Native standard-library module registry in `src/08b_std_modules.nim` (`html`, `times`, `json`)
  * `ModuleInfo.isNative` and `ModuleInfo.nativeName` (`src/08_typechecker_core.nim`)
  * Native module resolution in `skImport`, `bindImportItem`, and `exportModule` (`src/11_typechecker_stmt.nim`)
  * Qualified native calls (`html.parseHtml(x)`, `json.fromJson(s, T)`) and zero-arg dot calls (`times.now`) (`src/07_parser.nim`, `src/10_typechecker_expr.nim`)
  * Check 7 in `tools/check_sync.py` verifying `08b_std_modules.nim` against `BuiltinDocs`
  * Tests `n310`–`n315` (+ `n313b` error test and helper `tests/new/lib/json.nash`)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-import1",
          title="Native stdlib modules round 1: registry (times, json, html), import, qualified & zero-arg calls",
          requires=[])

# base commit seen by the author: 20cfcd6 (branch: dev-native_builtin_mod_namespace)

p.edit("nash.nim", "include src/08b_std_modules.nim after 08_typechecker_core.nim",
"""include "src/08_typechecker_core.nim"
include "src/09_typechecker_builtins.nim"
""",
"""include "src/08_typechecker_core.nim"
include "src/08b_std_modules.nim"
include "src/09_typechecker_builtins.nim"
""")

p.new_file("src/08b_std_modules.nim", "native standard-library module registry (times, json, html)",
"""# ==============================================================================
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
""")

p.edit("src/07_parser.nim", "support qualified m.fromJson(s, T) alongside UFCS x.fromJson(T)",
"""      if f.lexeme == "fromJson" and p.cur.kind == tokLParen:
        discard p.advance()
        let tn = p.parseTypeNode()
        discard p.expect(tokRParen)
        result = Expr(line: f.line, kind: ekFromJson, fjExpr: result, fjTypeNode: tn)
""",
"""      if f.lexeme == "fromJson" and p.cur.kind == tokLParen:
        let openPos = p.pos
        let openPrev = p.prevLine
        discard p.advance()
        # UFCS `s.fromJson(T)` has a single TypeNode argument; qualified `m.fromJson(s, T)` has `(expr, TypeNode)`.
        var isUfcsType = false
        try:
          let tn = p.parseTypeNode()
          if p.cur.kind == tokRParen:
            discard p.advance()
            result = Expr(line: f.line, kind: ekFromJson, fjExpr: result, fjTypeNode: tn)
            isUfcsType = true
        except NashCompileError:
          discard
        if not isUfcsType:
          p.pos = openPos
          p.prevLine = openPrev
          discard p.advance()
          let srcExpr = p.parseExpr()
          discard p.expect(tokComma, "Expected ',' before target type in fromJson(str, Type)")
          let tn2 = p.parseTypeNode()
          discard p.expect(tokRParen)
          let fj = Expr(line: f.line, kind: ekFromJson, fjExpr: srcExpr, fjTypeNode: tn2)
          result = Expr(line: f.line, kind: ekCall,
                        callTarget: Expr(line: f.line, kind: ekDot, dotTarget: result, dotField: "fromJson"),
                        callArgs: @[fj])
""")

p.edit("src/08_typechecker_core.nim", "add isNative and nativeName fields to ModuleInfo",
"""    activeImports: seq[ImportBinding]    # modules imported BY this module (direct only, in import order)
    moduleAliases: Table[string, seq[ModuleInfo]]   # alias/shortName -> modules (used from mod-2)
    reexports: seq[ReExport]             # mod-7: `export M [except ...]` statements of this module
""",
"""    activeImports: seq[ImportBinding]    # modules imported BY this module (direct only, in import order)
    moduleAliases: Table[string, seq[ModuleInfo]]   # alias/shortName -> modules (used from mod-2)
    reexports: seq[ReExport]             # mod-7: `export M [except ...]` statements of this module
    isNative: bool                       # section 20: true for built-in stdlib modules (times, json, html)
    nativeName: string                   # section 20: canonical native module name ("times", "json", "html")
""")

p.edit("src/10_typechecker_expr.nim", "support zero-arg native dot call (e.g. times.now) in ekDot",
"""        let (uOk, _) = tc.userProcAccepts(fname, @[], e.line, @[], mods)
        if uOk:
          let dotCopy = Expr(line: e.line, kind: ekDot, dotTarget: e.dotTarget, dotField: fname)
          let callNode = Expr(line: e.line, kind: ekCall, callTarget: dotCopy, callArgs: @[], callNamed: @[])
          e[] = callNode[]
          return tc.checkExpr(e)
        cfail("TypeError", "Undeclared identifier '" & fname & "' in module '" & mname & "'", e.line, tc.curFile)
""",
"""        let (uOk, _) = tc.userProcAccepts(fname, @[], e.line, @[], mods)
        if uOk:
          let dotCopy = Expr(line: e.line, kind: ekDot, dotTarget: e.dotTarget, dotField: fname)
          let callNode = Expr(line: e.line, kind: ekCall, callTarget: dotCopy, callArgs: @[], callNamed: @[])
          e[] = callNode[]
          return tc.checkExpr(e)
        if nativeModuleOwns(mods, fname):
          let (bOk, bt) = tc.checkBuiltinCall(fname, @[], e.line)
          if bOk:
            tc.checkFuncBuiltin(fname, e.line)
            let callNode = Expr(line: e.line, kind: ekCall,
                                callTarget: Expr(line: e.line, kind: ekIdent, identName: fname),
                                callArgs: @[], callNamed: @[], typ: bt)
            e[] = callNode[]
            return e.typ
        cfail("TypeError", "Undeclared identifier '" & fname & "' in module '" & mname & "'", e.line, tc.curFile)
""")

p.edit("src/10_typechecker_expr.nim", "support qualified native builtin calls (e.g. html.parseHtml(s), json.fromJson(s, T)) in ekCall",
"""          if modGens.len > 0:
            cfail("TypeError", "No instantiation of generic proc '" & modAlias & "." & mname &
                  "' accepts these arguments", e.line, tc.curFile)
          if okSym:
            cfail("TypeError", "Cannot call non-proc value '" & modAlias & "." & mname & "' of type '" &
                  $symInfo.typ & "'", e.line, tc.curFile)
          cfail("TypeError", "Undeclared proc '" & mname & "' in module '" & modAlias & "'", e.line, tc.curFile)
""",
"""          if modGens.len > 0:
            cfail("TypeError", "No instantiation of generic proc '" & modAlias & "." & mname &
                  "' accepts these arguments", e.line, tc.curFile)
          if okSym:
            cfail("TypeError", "Cannot call non-proc value '" & modAlias & "." & mname & "' of type '" &
                  $symInfo.typ & "'", e.line, tc.curFile)
          if nativeModuleOwns(mods, mname):
            if mname == "fromJson" and e.callArgs.len == 1 and e.callArgs[0].kind == ekFromJson:
              let fj = e.callArgs[0]
              e[] = fj[]
              return tc.checkExpr(e)
            var bArgs = e.callArgs
            if hasNamed:
              if not builtinAcceptsNamed(mname):
                cfail("TypeError", "'" & mname & "' does not accept named arguments", e.line, tc.curFile)
              bArgs = tc.arrangeBuiltinNamed(mname, e.callArgs, e.callNamed, e.line, false)
            let (isB, bt) = tc.checkBuiltinCall(mname, bArgs, e.line)
            if isB:
              tc.checkFuncBuiltin(mname, e.line)
              e.callTarget = Expr(line: e.line, kind: ekIdent, identName: mname)
              e.callArgs = bArgs
              e.callNamed = @[]
              e.typ = bt
              return e.typ
          cfail("TypeError", "Undeclared proc '" & mname & "' in module '" & modAlias & "'", e.line, tc.curFile)
""")

p.edit("src/11_typechecker_stmt.nim", "validate native module members in bindImportItem and support re-exporting native modules",
"""# Binds module `m` for one ImportItem; every name of `from M import a, b` must be exported by M.
proc bindImportItem(tc: TypeChecker, m: ModuleInfo, item: ImportItem, line: int) =
  if item.kind == 2:
    let es = m.exportScope()
    for name in item.names:
      if name notin es.syms and name notin es.overloads and name notin m.types and
          name notin m.genericTypes and name notin m.genericProcs:
        cfail("ImportError", "Module '" & m.shortName & "' has no exported symbol '" & name & "'", line, tc.curFile)
  tc.addImportBinding(m, item)
""",
"""# Binds module `m` for one ImportItem; every name of `from M import a, b` must be exported by M.
proc bindImportItem(tc: TypeChecker, m: ModuleInfo, item: ImportItem, line: int) =
  if item.kind == 2:
    let es = m.exportScope()
    for name in item.names:
      let inNative = m.isNative and nativeModuleOf(name) == m.nativeName
      if not inNative and name notin es.syms and name notin es.overloads and name notin m.types and
          name notin m.genericTypes and name notin m.genericProcs:
        cfail("ImportError", "Module '" & m.shortName & "' has no exported symbol '" & name & "'", line, tc.curFile)
  tc.addImportBinding(m, item)
""")

p.edit("src/11_typechecker_stmt.nim", "support export std/<native> in exportModule and native module resolution in skImport",
"""# `export M [except a, b]`: M must already be imported by the current module (as an alias, a short name or a path).
# Nothing runs at execution time: the module's statements were executed by its `import`.
proc exportModule(tc: TypeChecker, item: ImportItem, line: int) =
  let key = item.path
  var targets: seq[ModuleInfo]
  let plain = '/' notin key and not key.endsWith(".nash") and not key.endsWith(".nsh")
  if plain and key in tc.curModule.moduleAliases:
    targets = tc.curModule.moduleAliases[key]
  else:
    let absPath = tc.resolveImportPath(key, line)
    for b in tc.curModule.activeImports:
      if b.modInfo.absPath == absPath: targets.add(b.modInfo)
""",
"""# `export M [except a, b]`: M must already be imported by the current module (as an alias, a short name or a path).
# Nothing runs at execution time: the module's statements were executed by its `import`.
proc exportModule(tc: TypeChecker, item: ImportItem, line: int) =
  let key = item.path
  var targets: seq[ModuleInfo]
  let plain = '/' notin key and not key.endsWith(".nash") and not key.endsWith(".nsh")
  let natName = resolveNativeModuleName(key)
  if plain and key in tc.curModule.moduleAliases:
    targets = tc.curModule.moduleAliases[key]
  elif natName.len > 0:
    let natKey = "native:" & natName
    for b in tc.curModule.activeImports:
      if b.modInfo.absPath == natKey: targets.add(b.modInfo)
  else:
    let absPath = tc.resolveImportPath(key, line)
    for b in tc.curModule.activeImports:
      if b.modInfo.absPath == absPath: targets.add(b.modInfo)
""")

p.edit("src/11_typechecker_stmt.nim", "resolve native modules before files in skImport",
"""      if item.kind == 5:
        tc.exportModule(item, s.line)
        continue
      let absPath = tc.resolveImportPath(raw, s.line)
""",
"""      if item.kind == 5:
        tc.exportModule(item, s.line)
        continue
      let natName = resolveNativeModuleName(raw)
      if natName.len > 0:
        let nm = tc.getOrCreateNativeModule(natName)
        tc.bindImportItem(nm, item, s.line)
        continue
      let absPath = tc.resolveImportPath(raw, s.line)
""")

p.edit("tools/check_sync.py", "add check 7 for src/08b_std_modules.nim native module registry",
"""  5. HTML wiring      : every BuiltinDocs row of category "HTML" is in NashBuiltinFuncs (src/16), and every row whose first
                        parameter is an HtmlNode is in HtmlMethods (src/19), whose first parameter is a seq[HtmlNode] in HtmlSeqMethods
  6. manual           : ManualSource (src/22_pager_manual.nim) keeps lines <= 78 columns (the pager counts lines),
                        numbered headings `## 1.` .. `## N.` in order, exactly one @@KEYWORDS@@ and one @@BUILTINS@@
                        line, balanced ``` code fences
Exit code 0 = everything in sync.
""",
"""  5. HTML wiring      : every BuiltinDocs row of category "HTML" is in NashBuiltinFuncs (src/16), and every row whose first
                        parameter is an HtmlNode is in HtmlMethods (src/19), whose first parameter is a seq[HtmlNode] in HtmlSeqMethods
  6. manual           : ManualSource (src/22_pager_manual.nim) keeps lines <= 78 columns (the pager counts lines),
                        numbered headings `## 1.` .. `## N.` in order, exactly one @@KEYWORDS@@ and one @@BUILTINS@@
                        line, balanced ``` code fences
  7. stdlib modules   : every BuiltinDocs row of category "HTML", "Date/Time", "JSON" is in the corresponding table in
                        src/08b_std_modules.nim, and those tables list only documented builtins of that category
Exit code 0 = everything in sync.
""")

p.edit("tools/check_sync.py", "run check 7 in main()",
r"""    problems += manual_problems(read("src/22_pager_manual.nim"))

    if problems:
""",
r"""    problems += manual_problems(read("src/22_pager_manual.nim"))

    std_mod = read("src/08b_std_modules.nim")
    cat_to_const = {
        "HTML": ("html", "NativeHtmlBuiltins"),
        "Date/Time": ("times", "NativeTimesBuiltins"),
        "JSON": ("json", "NativeJsonBuiltins"),
    }
    doc_by_cat = {}
    for n, _, cat in re.findall(r'BuiltinDoc\(name: "([^"]+)", sig: "((?:[^"\\]|\\.)*)", category: "([^"]*)"', docs):
        doc_by_cat.setdefault(cat, set()).add(n)
    for cat, (mod_name, const_name) in cat_to_const.items():
        listed = name_list(std_mod, r"\b" + const_name + r" = \[(.*?)\]")
        if listed is None:
            problems.append("%s not found in src/08b_std_modules.nim" % const_name)
            continue
        expected = doc_by_cat.get(cat, set())
        for n in sorted(expected - listed):
            problems.append("BuiltinDocs '%s' (category %s) is missing from %s (08b)" % (n, cat, const_name))
        for n in sorted(listed - expected):
            problems.append("%s (08b) lists '%s' which is not in BuiltinDocs category %s" % (const_name, n, cat))

    if problems:
""")

p.edit("ARCHITECTURE.md", "bump revision to 60 and record mod-import1",
"""**Revision 59** (2026-12-04). History: rev 1 = architecture + first collaboration rules;""",
"""**Revision 60** (2026-12-04). History: rev 1 = architecture + first collaboration rules;""")

p.edit("ARCHITECTURE.md", "add rev 60 history entry and update Last verified state to 232 tests",
"""rev 59 = docs only: section 19.6 round 10 marked done (231 tests green); maintainer decisions A-E recorded in section 20 (`times`, `json`, `html` require import; `re`, `unicode`, `os`, `osproc`, `sets` remain always-available core; no permanent CLI flag; native wins over local file unless `./name`; `times.now` zero-arg dot call supported); explicit per-round file lists added to 20.4 and 20.6.
> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
> (Gemini or others only if the maintainer brings them back).
> Work happens in **chat conversations**: the assistants cannot run code, see the repository, or run git;
> the maintainer applies changes, builds, tests and merges. Read sections 0 and 14 before proposing code.
> Keep this file up to date (rule R8).

Last verified state: all 185 tests in `tests/` pass (`python3 run_tests.py --nash <binary>`).""",
"""rev 59 = docs only: section 19.6 round 10 marked done (231 tests green); maintainer decisions A-E recorded in section 20 (`times`, `json`, `html` require import; `re`, `unicode`, `os`, `osproc`, `sets` remain always-available core; no permanent CLI flag; native wins over local file unless `./name`; `times.now` zero-arg dot call supported); explicit per-round file lists added to 20.4 and 20.6.
rev 60 = native stdlib modules round 1 `mod-import1`: `src/08b_std_modules.nim` (`html`, `times`, `json` builtin tables and lookup helpers), `ModuleInfo.isNative` / `nativeName` (08), native module resolution in `skImport` / `bindImportItem` / `exportModule` (11), qualified native builtin calls `m.fn(...)` (`m.fromJson(s, T)` included) and zero-arg dot calls `times.now` (07, 10), check 7 in `tools/check_sync.py`, tests n310–n315 + n313b (expected: 239 tests = 232 + 7 new; `check_sync.py` in sync).
> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
> (Gemini or others only if the maintainer brings them back).
> Work happens in **chat conversations**: the assistants cannot run code, see the repository, or run git;
> the maintainer applies changes, builds, tests and merges. Read sections 0 and 14 before proposing code.
> Keep this file up to date (rule R8).

Last verified state: all 232 tests in `tests/` pass (`python3 run_tests.py --nash <binary>`), plus 2 REPL transcript tests (`python3 tools/run_repl_tests.py --nash <binary>`).""")

p.edit("ARCHITECTURE.md", "update work board in 14.9 for mod-import1",
"""| Native standard-library modules: `import times/json/html`, gated builtins, qualified calls & zero-arg `times.now` (patches `mod-import1` … `mod-import5`, plan in section 20) | Claude / Gemini | dev-import_namespace | 04, 07, 08, 08b (new), 09, 10, 11, 15, 16, 21 (+ 17, 19, 22, 24 in round 4) | in progress (rev 59): decisions A-E answered in 20.3; ready for round 1 |""",
"""| Native standard-library modules: `import times/json/html`, gated builtins, qualified calls & zero-arg `times.now` (patches `mod-import1` … `mod-import5`, plan in section 20) | Claude / Gemini | dev-native_builtin_mod_namespace | 04, 07, 08, 08b (new), 09, 10, 11, 15, 16, 21 (+ 17, 19, 22, 24 in round 4) | round 1 `mod-import1` delivered (rev 60); next: round 2 `mod-import2` |""")

p.edit("ARCHITECTURE.md", "clean up formatting in 19.6 status board so all 10 rounds are cleanly formatted",
"""| 3 | `mod-3-qualified-type` | done(by Claude) (rev 49, base `d0c2100`) — (196 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows
, green) | n275–n277, n277b | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; `TypeNode.tnModule`, `ModuleInfo.types`/`genericTypes`/`mixinFrom`, `resolveQualifiedType`, `enterHome`/`leaveHome` (see notes below) |
| 4 | `mod-4-export-star` | done(by ChatGPT) (rev 50, base `d0c2100`; 200 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows
, green) | n278–n281 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; opt-in strict exports, filtered module scopes/type tables, private object fields |""",
"""| 3 | `mod-3-qualified-type` | done (by Claude) (rev 49, base `d0c2100`) — (196 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows, green) | n275–n277, n277b | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; `TypeNode.tnModule`, `ModuleInfo.types`/`genericTypes`/`mixinFrom`, `resolveQualifiedType`, `enterHome`/`leaveHome` (see notes below) |
| 4 | `mod-4-export-star` | done (by ChatGPT) (rev 50, base `d0c2100`) — (200 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows, green) | n278–n281 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; opt-in strict exports, filtered module scopes/type tables, private object fields |""")

p.edit("ARCHITECTURE.md", "update 20.6 status board for Round 1 (mod-import1) and add Round 1 notes",
"""| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-std-modules-plan` | done (rev 58/59) | — | decisions A-E recorded in 20.3; per-round file lists added to 20.4 |
| 1 | `mod-import1` | next | n310–n315 | send: `nash.nim, 07, 08, 09, 10, 11, 15, 16` |
| 2 | `mod-import2` | planned | n316–n325 | send: `04, 08, 08b, 09, 10, 21, 25, run_tests.py` |""",
"""| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-std-modules-plan` | done (rev 58/59) | — | decisions A-E recorded in 20.3; per-round file lists added to 20.4 |
| 1 | `mod-import1` | delivered (rev 60, base `20cfcd6`) — (expected: 239 tests = 232 + 7 new; `check_sync.py` in sync: 48 lexer words, 242 builtins typed, 248 documented rows) | n310–n315, n313b | Files: `nash.nim, 07, 08, 08b (new), 10, 11, tools/check_sync.py, ARCHITECTURE.md` (+ helper `tests/new/lib/json.nash`); `NativeHtmlBuiltins` / `NativeTimesBuiltins` / `NativeJsonBuiltins`, `resolveNativeModuleName`, `getOrCreateNativeModule`, `nativeModuleOwns` (08b); qualified `m.fn(...)`, `m.fromJson(s, T)`, and zero-arg `times.now` (07, 10); no new `TypeChecker` field (`TcSnapshot` unchanged) |
| 2 | `mod-import2` | next | n316–n325 | regenerate `interfaces.txt` first; send: `04, 08, 08b, 09, 10, 21, 25, run_tests.py, ARCHITECTURE.md` |""")

p.new_file("tests/new/n310_std_import_qualified.nash", "import times, json, html + qualified calls & zero-arg times.now",
"""import times, json, html

let doc = html.parseHtml("<div id='box'><p class='msg'>Hello</p><p class='msg'>World</p></div>")
let box = html.selectFirst(doc, "#box")
echo html.tag(box), ":", html.attr(box, "id")
let items = html.select(doc, "p.msg")
echo html.texts(items).join(", ")

type Item = object
  name: string
  qty: int

let raw = json.toJson((name: "apple", qty: 5))
echo raw
let parsed = json.parseJson(raw)
echo json.getStr(parsed["name"]), "=", json.getInt(parsed["qty"])
let typedItem = json.fromJson(raw, Item)
echo typedItem.name, ":", typedItem.qty

let z = times.utc
let dt = times.initDateTime(15, mMar, 2025, 10, 30, 0, 0, z)
echo times.format(dt, "yyyy-MM-dd HH:mm")
echo times.isLeapYear(2024), ",", times.isLeapYear(2025)

let cur = times.now
let curUtc = times.utcNow
let ep = times.epochTime
echo cur.year >= 2020, ",", curUtc.year >= 2020, ",", ep > 1000000.0
""")

p.new_file("tests/new/n310_std_import_qualified.expected", "expected output for n310",
"""div:box
Hello, World
{"name":"apple","qty":5}
apple=5
apple:5
2025-03-15 10:30
true,false
true,true,true
""")

p.new_file("tests/new/n311_std_import_forms.nash", "import as, except, from import, from import nil on native modules",
"""import html as h
import json except toJsonPretty
from times as t import initDuration, inSeconds
from html as hnil import nil

let doc = h.parseHtml("<ul><li>One</li><li>Two</li></ul>")
let lis = hnil.select(doc, "li")
echo h.texts(lis).join("/")

let d = initDuration(minutes = 2, seconds = 15)
echo inSeconds(d)
echo t.inMinutes(d)
let dt0 = t.fromUnix(0, t.utc)
echo t.format(dt0, "yyyy-MM-dd")

let j = json.parseJson('{"k": 42}')
echo json.getInt(j["k"])
""")

p.new_file("tests/new/n311_std_import_forms.expected", "expected output for n311",
"""One/Two
135
2
1970-01-01
42
""")

p.new_file("tests/new/n312_std_named_and_zeroarg.nash", "named arguments on qualified native calls and zero-arg dot calls",
"""import times, json, html

var frag = html.parseHtml("<div><a href='https://example.com'>link</a></div>")
let a = html.selectFirst(frag, "a")
echo html.attr(a, name = "href", fallback = "none")
echo html.attr(a, fallback = "missing", name = "title")
echo html.prettyHtml(frag, indent = 2).splitLines().len

echo json.toJson([1, 2], pretty = false)

let d = times.initDuration(hours = 1, minutes = 30)
echo times.inMinutes(d)

let dt = times.parse("2025-05-01", pattern = "yyyy-MM-dd", zone = times.utc)
echo times.format(dt, pattern = "yyyy/MM/dd")
""")

p.new_file("tests/new/n312_std_named_and_zeroarg.expected", "expected output for n312",
"""https://example.com
missing
3
[1,2]
90
2025/05/01
""")

p.new_file("tests/new/n313_std_error_unknown_sym.nash", "from html import nope raises ImportError",
"""# expect-error: Module 'html' has no exported symbol 'nope'
from html import parseHtml, nope
""")

p.new_file("tests/new/n313b_std_error_qualified_unknown.nash", "html.nope() raises TypeError Undeclared proc",
"""# expect-error: Undeclared proc 'nope' in module 'html'
import html
discard html.nope("<div></div>")
""")

p.new_file("tests/new/lib/json.nash", "local helper module named json.nash to test native precedence",
"""proc customLocalJson*(): string = "from-local-json-file"
proc toJson*(x: int): string = "local:" & $x
""")

p.new_file("tests/new/n314_std_path_and_local_override.nash", "import std/json and import json vs import ./lib/json",
"""import std/json
import std/times as st
import "./lib/json" as localJson

echo json.toJson([10, 20])
echo st.isLeapYear(2024)
echo localJson.customLocalJson()
echo localJson.toJson(99)
""")

p.new_file("tests/new/n314_std_path_and_local_override.expected", "expected output for n314",
"""[10,20]
true
from-local-json-file
local:99
""")

p.new_file("tests/new/n315_std_shadow_and_local_var.nash", "user proc shadowing and local variable shadowing module alias",
"""import html, json, times

proc parseHtml(s: string): string = "user:" & s

echo parseHtml("hello")
let node = html.parseHtml("<b>bold</b>")
echo html.text(node)

proc checkLocalShadow(): string =
  let html = "local-var"
  result = html & ":" & $html.len

echo checkLocalShadow()
""")

p.new_file("tests/new/n315_std_shadow_and_local_var.expected", "expected output for n315",
"""user:hello
bold
local-var:9
""")

p.run()
