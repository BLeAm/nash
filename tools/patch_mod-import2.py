#!/usr/bin/env python3
"""
Round 2 of section 20 (`mod-import2` / `std-2-gate-strict`): the visibility gate for the builtins of the native
standard-library modules `times`, `json`, `html`.

  * `nativeVisible` / `nativeHint` (08b); `TypeChecker.strictStd` (08, mirrored in TcSnapshot, 21) initialised from the
    global `gStrictStd`, which the temporary leading CLI switch `--strict-std` sets (25). Default OFF: with the switch
    absent nothing changes (the 231+ existing tests stay green until round 5 migrates them).
  * The gate sits in `checkBuiltinCall` (09), behind a new parameter `viaModule` (qualified calls pass `true`).
  * `Expr.callStd` (ekCall) / `Expr.fjStd` (ekFromJson) (04): set by the qualified rewrite so that a re-check of the
    rewritten node (6.2) passes the gate even under `import html as h` / `from html import nil`.
  * 10: gate before the named-argument arrangement, hints in the final errors, `fromJson` gate.
  * run_tests.py: a first-lines header `# nash-flags: --strict-std` adds those flags to the command line of that test.
  * tests n316-n325 (+ helper tests/new/lib/m322_makenode.nash), ARCHITECTURE.md (rev 61).

Run from the repository root:  python3 tools/patch_mod-import2.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-import2",
          title="native stdlib modules round 2: visibility gate for times/json/html builtins (std-2-gate-strict)",
          requires=[])

# base commit seen by the author: 8821afc (pack header of code-round2_*.txt; round 1 `mod-import1` already applied)

# ----------------------------------------------------------------------------------------------------------------
# 04_types_ast.nim: two flags on existing variant branches (no new enum member, R9)
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/04_types_ast.nim", "Expr.callStd on ekCall",
"""      callUfcsArgs: seq[Expr]     # runtime cache of @[receiver] & callArgs for `x.f(...)` (filled by the VM on first run)
""",
"""      callUfcsArgs: seq[Expr]     # runtime cache of @[receiver] & callArgs for `x.f(...)` (filled by the VM on first run)
      callStd: bool               # section 20: rewritten from a qualified native call (`html.f(x)`, `times.now`); a re-check skips the import gate
""")

p.edit("src/04_types_ast.nim", "Expr.fjStd on ekFromJson",
"""      fjTargetType: NType
""",
"""      fjTargetType: NType
      fjStd: bool                 # section 20: written as `json.fromJson(s, T)`; skips the import gate
""")

# ----------------------------------------------------------------------------------------------------------------
# 08_typechecker_core.nim: TypeChecker.strictStd + the global transition switch
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "TypeChecker.strictStd field",
"""    curModule: ModuleInfo                # INVARIANT: never nil; curModule.scope == globalScope

proc newScope(""",
"""    curModule: ModuleInfo                # INVARIANT: never nil; curModule.scope == globalScope
    strictStd: bool                      # section 20: builtins of times/json/html need an import (CONTRACT(TcSnapshot): mirrored in 21)

proc newScope(""")

p.edit("src/08_typechecker_core.nim", "global transition switch before newTypeChecker",
"""proc newTypeChecker(baseDir = getCurrentDir()): TypeChecker =
  let g = newScope()""",
"""# NOTE(design): temporary transition switch of section 20 (rounds 2-4). main() (25) sets it from `--strict-std` before any
# TypeChecker exists (runScript / checkScript in 16 build their own checker); round 5 removes it and makes the gate permanent.
var gStrictStd = false

proc newTypeChecker(baseDir = getCurrentDir()): TypeChecker =
  let g = newScope()""")

p.edit("src/08_typechecker_core.nim", "newTypeChecker initialises strictStd",
"""    loadedModules: initTable[string, bool](),
    genericTypes: initTable[string, Stmt](),
    genericProcs: initTable[string, seq[Stmt]]()
  )""",
"""    loadedModules: initTable[string, bool](),
    genericTypes: initTable[string, Stmt](),
    genericProcs: initTable[string, seq[Stmt]](),
    strictStd: gStrictStd
  )""")

# ----------------------------------------------------------------------------------------------------------------
# 08b_std_modules.nim: the gate
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/08b_std_modules.nim", "nativeVisible / nativeHint",
"""proc nativeModuleOwns(mods: seq[ModuleInfo], name: string): bool =
  for m in mods:
    if m.isNative and nativeModuleOf(name) == m.nativeName:
      return true
  false
""",
"""proc nativeModuleOwns(mods: seq[ModuleInfo], name: string): bool =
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
""")

# ----------------------------------------------------------------------------------------------------------------
# 09_typechecker_builtins.nim: the gate in front of the builtin typing
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/09_typechecker_builtins.nim", "checkBuiltinCall gets viaModule",
"""proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int): (bool, NType) =
""",
"""proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int, viaModule = false): (bool, NType) =
""")

p.edit("src/09_typechecker_builtins.nim", "the gate after the date/time operator names",
"""    if topRes.isNil: cfail("TypeError", "no '" & name & "' for these operand types", line, tc.curFile)
    return (true, topRes)
""",
"""    if topRes.isNil: cfail("TypeError", "no '" & name & "' for these operand types", line, tc.curFile)
    return (true, topRes)

  # INVARIANT(20.2 item 4): the import gate of the native stdlib builtins; `viaModule` = the call was written qualified
  # (`html.f(x)`, `times.now`), which is valid whatever the import filters say. A hidden name is simply "not a builtin" here.
  if not viaModule and not tc.nativeVisible(name): return (false, nil)
""")

# ----------------------------------------------------------------------------------------------------------------
# 10_typechecker_expr.nim
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/10_typechecker_expr.nim", "hint on an undeclared identifier",
"""      cfail("TypeError", "Undeclared identifier '" & e.identName & "'", e.line, tc.curFile)
    # mod-6: only the first visit""",
"""      cfail("TypeError", "Undeclared identifier '" & e.identName & "'" & tc.nativeHint(e.identName), e.line, tc.curFile)
    # mod-6: only the first visit""")

p.edit("src/10_typechecker_expr.nim", "fromJson gate",
"""  of ekFromJson:
    if not sameType(tc.checkExpr(e.fjExpr), tStr):""",
"""  of ekFromJson:
    # INVARIANT(20.2 item 4): `fromJson` is a builtin of module json; the qualified form `json.fromJson(s, T)` sets fjStd
    if not e.fjStd and not tc.nativeVisible("fromJson"):
      cfail("TypeError", "Unknown proc 'fromJson'" & tc.nativeHint("fromJson"), e.line, tc.curFile)
    if not sameType(tc.checkExpr(e.fjExpr), tStr):""")

p.edit("src/10_typechecker_expr.nim", "zero-arg qualified dot call passes the gate and marks callStd",
"""          let (bOk, bt) = tc.checkBuiltinCall(fname, @[], e.line)
          if bOk:
            tc.checkFuncBuiltin(fname, e.line)
            let callNode = Expr(line: e.line, kind: ekCall,
                                callTarget: Expr(line: e.line, kind: ekIdent, identName: fname),
                                callArgs: @[], callNamed: @[], typ: bt)""",
"""          let (bOk, bt) = tc.checkBuiltinCall(fname, @[], e.line, true)
          if bOk:
            tc.checkFuncBuiltin(fname, e.line)
            let callNode = Expr(line: e.line, kind: ekCall,
                                callTarget: Expr(line: e.line, kind: ekIdent, identName: fname),
                                callArgs: @[], callNamed: @[], callStd: true, typ: bt)""")

p.edit("src/10_typechecker_expr.nim", "hint when a field access on a non-object type fails",
"""      cfail("TypeError", "Cannot access field '" & e.dotField & "' on type '" & $tt & "'", e.line, tc.curFile)""",
"""      cfail("TypeError", "Cannot access field '" & e.dotField & "' on type '" & $tt & "'" & tc.nativeHint(e.dotField), e.line, tc.curFile)""")

p.edit("src/10_typechecker_expr.nim", "mark json.fromJson(s, T) before any candidate check",
"""          let modAlias = recv.identName
          let (userOk, userT) = tc.userProcAccepts(mname, e.callArgs, e.line, e.callNamed, mods)""",
"""          let modAlias = recv.identName
          if mname == "fromJson" and e.callArgs.len == 1 and e.callArgs[0].kind == ekFromJson and nativeModuleOwns(mods, mname):
            e.callArgs[0].fjStd = true     # INVARIANT: the qualified form never asks the import gate, re-checks included
          let (userOk, userT) = tc.userProcAccepts(mname, e.callArgs, e.line, e.callNamed, mods)""")

p.edit("src/10_typechecker_expr.nim", "qualified builtin call passes the gate and marks callStd",
"""            let (isB, bt) = tc.checkBuiltinCall(mname, bArgs, e.line)
            if isB:
              tc.checkFuncBuiltin(mname, e.line)
              e.callTarget = Expr(line: e.line, kind: ekIdent, identName: mname)
              e.callArgs = bArgs
              e.callNamed = @[]
              e.typ = bt
              return e.typ""",
"""            let (isB, bt) = tc.checkBuiltinCall(mname, bArgs, e.line, true)
            if isB:
              tc.checkFuncBuiltin(mname, e.line)
              e.callTarget = Expr(line: e.line, kind: ekIdent, identName: mname)
              e.callArgs = bArgs
              e.callNamed = @[]
              e.callStd = true      # INVARIANT: a re-check of this plain call (6.2) must pass the gate too
              e.typ = bt
              return e.typ""")

p.edit("src/10_typechecker_expr.nim", "UFCS call: named arguments only for a visible builtin",
"""        if hasNamed and builtinAcceptsNamed(mname):
          let barr = tc.arrangeBuiltinNamed(mname, ufcsArgs, e.callNamed, e.line,""",
"""        if hasNamed and builtinAcceptsNamed(mname) and tc.nativeVisible(mname):
          let barr = tc.arrangeBuiltinNamed(mname, ufcsArgs, e.callNamed, e.line,""")

p.edit("src/10_typechecker_expr.nim", "hint on the UFCS named-argument error",
"""          cfail("TypeError", "No proc '" & mname & "' accepts these arguments (named arguments are only " &
                "supported for user-defined procs; check the parameter names and types)", e.line, tc.curFile)""",
"""          cfail("TypeError", "No proc '" & mname & "' accepts these arguments (named arguments are only " &
                "supported for user-defined procs; check the parameter names and types)" & tc.nativeHint(mname), e.line, tc.curFile)""")

p.edit("src/10_typechecker_expr.nim", "hint on the unknown UFCS method",
"""        cfail("TypeError", "Unknown method or proc '" & mname & "' for type '" & $recvT & "'", e.line, tc.curFile)""",
"""        cfail("TypeError", "Unknown method or proc '" & mname & "' for type '" & $recvT & "'" & tc.nativeHint(mname), e.line, tc.curFile)""")

p.edit("src/10_typechecker_expr.nim", "plain call: stdOk (callStd or visible)",
"""      let fnName = e.callTarget.identName
      let (userOk, userT) = tc.userProcAccepts(fnName, e.callArgs, e.line, e.callNamed)""",
"""      let fnName = e.callTarget.identName
      let stdOk = e.callStd or tc.nativeVisible(fnName)    # INVARIANT(20.2 item 3): callStd = rewritten qualified call
      let (userOk, userT) = tc.userProcAccepts(fnName, e.callArgs, e.line, e.callNamed)""")

p.edit("src/10_typechecker_expr.nim", "plain call: named arguments only for a visible builtin",
"""      if hasNamed and builtinAcceptsNamed(fnName):
        let barr = tc.arrangeBuiltinNamed(fnName, e.callArgs, e.callNamed, e.line,""",
"""      if hasNamed and stdOk and builtinAcceptsNamed(fnName):
        let barr = tc.arrangeBuiltinNamed(fnName, e.callArgs, e.callNamed, e.line,""")

p.edit("src/10_typechecker_expr.nim", "hint on the plain-call named-argument error",
"""        cfail("TypeError", "No proc '" & fnName & "' accepts these arguments (named arguments are only " &
              "supported for user-defined procs; check the parameter names and types)", e.line, tc.curFile)""",
"""        cfail("TypeError", "No proc '" & fnName & "' accepts these arguments (named arguments are only " &
              "supported for user-defined procs; check the parameter names and types)" & tc.nativeHint(fnName), e.line, tc.curFile)""")

p.edit("src/10_typechecker_expr.nim", "plain call: gate and callStd on the builtin typing",
"""      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line)
      if isB:
        tc.checkFuncBuiltin(fnName, e.line)
        e.typ = bt; return e.typ""",
"""      let (isB, bt) = tc.checkBuiltinCall(fnName, e.callArgs, e.line, e.callStd)
      if isB:
        tc.checkFuncBuiltin(fnName, e.line)
        e.typ = bt; return e.typ""")

p.edit("src/10_typechecker_expr.nim", "plain call: precise error for a hidden native builtin",
"""        cfail("TypeError", "No overload of '" & fnName & "' accepts these arguments; candidates: " &
              sigs.join(", "), e.line, tc.curFile)

    let fnT = tc.checkExpr(e.callTarget)""",
"""        cfail("TypeError", "No overload of '" & fnName & "' accepts these arguments; candidates: " &
              sigs.join(", "), e.line, tc.curFile)
      # a native builtin that is hidden (no import) and no user symbol of that name: say which import is missing
      if not stdOk and overloadSet.len == 0 and not tc.scope.lookupSym(fnName)[0]:
        cfail("TypeError", "Unknown proc '" & fnName & "'" & tc.nativeHint(fnName), e.line, tc.curFile)

    let fnT = tc.checkExpr(e.callTarget)""")

# ----------------------------------------------------------------------------------------------------------------
# 21_repl_engine.nim: TcSnapshot mirrors the new TypeChecker field
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/21_repl_engine.nim", "TcSnapshot field",
"""    curReexports: seq[ReExport] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq

proc snapshot(tc: TypeChecker): TcSnapshot =""",
"""    curReexports: seq[ReExport] # CONTRACT(TcSnapshot->ModuleInfo): copy of curModule's mutable seq
    strictStd: bool # CONTRACT(TcSnapshot->TypeChecker): must mirror TypeChecker field

proc snapshot(tc: TypeChecker): TcSnapshot =""")

p.edit("src/21_repl_engine.nim", "snapshot() captures strictStd",
"""    curReexports: tc.curModule.reexports # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
  )""",
"""    curReexports: tc.curModule.reexports, # CONTRACT(TcSnapshot->ModuleInfo): copy curModule's mutable seq
    strictStd: tc.strictStd # CONTRACT(TcSnapshot->TypeChecker): capture TypeChecker state
  )""")

p.edit("src/21_repl_engine.nim", "restore() restores strictStd",
"""proc restore(tc: TypeChecker, s: TcSnapshot) =
  tc.scope = s.scope""",
"""proc restore(tc: TypeChecker, s: TcSnapshot) =
  tc.scope = s.scope
  tc.strictStd = s.strictStd # CONTRACT(TcSnapshot->TypeChecker): restore TypeChecker state""")

# ----------------------------------------------------------------------------------------------------------------
# 25_cli_main.nim: the temporary leading switch
# ----------------------------------------------------------------------------------------------------------------
p.edit("src/25_cli_main.nim", "leading --strict-std switch",
"""proc main() =
  let argv = commandLineParams()
  if argv.len == 0:""",
"""proc main() =
  var argv = commandLineParams()
  # TODO(maint): temporary transition switch of section 20 (see gStrictStd in 08); removed by round 5
  while argv.len > 0 and argv[0] == "--strict-std":
    gStrictStd = true
    argv.delete(0)
  if argv.len == 0:""")

# ----------------------------------------------------------------------------------------------------------------
# run_tests.py: `# nash-flags:` header
# ----------------------------------------------------------------------------------------------------------------
p.edit("run_tests.py", "document the nash-flags header",
"""  tests/**/lib/           helper modules for import tests (never run directly)
""",
"""  tests/**/lib/           helper modules for import tests (never run directly)

A test may carry a header line  # nash-flags: --strict-std  among its first 5 lines (after an optional
# expect-error: line); those flags are inserted right after the binary: `nash --strict-std file.nash`.
""")

p.edit("run_tests.py", "run_one passes the flags",
"""def run_one(cmd_tpl, nash, path, timeout):
    cmd = shlex.split(cmd_tpl.format(nash=nash, file=os.path.basename(path)))""",
"""def run_one(cmd_tpl, nash, path, timeout, flags=""):
    if "{flags}" not in cmd_tpl:
        cmd_tpl = cmd_tpl.replace("{nash}", "{nash} {flags}", 1)
    cmd = shlex.split(cmd_tpl.format(nash=nash, file=os.path.basename(path), flags=flags))""")

p.edit("run_tests.py", "file_flags helper",
"""def norm(s):""",
"""def file_flags(path):
    \"\"\"Flags of a `# nash-flags: ...` header among the first 5 lines ("" when there is none).\"\"\"
    with open(path, encoding="utf-8") as f:
        for _ in range(5):
            m = re.match(r"#\\s*nash-flags:\\s*(.+)", f.readline())
            if m:
                return m.group(1).strip()
    return ""


def norm(s):""")

p.edit("run_tests.py", "pass the flags of each test",
"""        out, err, code = run_one(a.cmd, a.nash, f, a.timeout)""",
"""        out, err, code = run_one(a.cmd, a.nash, f, a.timeout, file_flags(f))""")

# ----------------------------------------------------------------------------------------------------------------
# Tests n316-n325 (all run with `# nash-flags: --strict-std`)
# ----------------------------------------------------------------------------------------------------------------
p.new_file("tests/new/n316_gate_error_hint.nash", "no import: the builtin is hidden and the error names the import",
"""# expect-error: builtin of module 'html': add 'import html'
# nash-flags: --strict-std
let doc = parseHtml("<p>hi</p>")
echo doc.text
""")

p.new_file("tests/new/n317_gate_ok_after_import.nash", "after import html, json, times the builtins work unqualified (named arguments too)",
"""# nash-flags: --strict-std
import html, json, times
let doc = parseHtml('<p class="a">hi</p>')
echo select(doc, "p").len
echo selectFirst(doc, "p").tag
echo selectFirst(doc, "p").text
echo toJson(42)
echo getInt(parseJson("7"))
echo isLeapYear(2024)
echo getDaysInYear(2023)
echo inMinutes(initDuration(hours = 2))
""")
p.new_file("tests/new/n317_gate_ok_after_import.expected", "expected output of n317",
"""1
p
hi
42
7
true
365
120
""")

p.new_file("tests/new/n318_gate_alias_qualified.nash", "import html as h: the qualified forms work (also nested in each other)",
"""# nash-flags: --strict-std
import html as h
let doc = h.parseHtml('<b>x</b>')
echo h.tag(h.selectFirst(doc, "b"))
echo h.select(doc, "b").len
""")
p.new_file("tests/new/n318_gate_alias_qualified.expected", "expected output of n318",
"""b
1
""")

p.new_file("tests/new/n319_gate_alias_hides_unqualified.nash", "import html as h: the bare name is hidden again",
"""# expect-error: add 'import html'
# nash-flags: --strict-std
import html as h
let doc = h.parseHtml('<b>x</b>')
let other = parseHtml('<i>y</i>')
""")

p.new_file("tests/new/n320_gate_from_import_hides_fromjson.nash", "from json import toJson hides fromJson",
"""# expect-error: Unknown proc 'fromJson'
# nash-flags: --strict-std
from json import toJson
type Item = object
  id: int
echo toJson(5)
let item = fromJson('{"id": 1}', Item)
""")

p.new_file("tests/new/n321_gate_from_import_and_qualified.nash", "from json import toJson / from times import nil: qualified calls and times.now always work",
"""# nash-flags: --strict-std
from json import toJson
from times import nil
type Item = object
  id: int
echo toJson(5)
let item = json.fromJson('{"id": 3}', Item)
echo item.id
let t = times.now
echo times.toUnix(t) > 0
""")
p.new_file("tests/new/n321_gate_from_import_and_qualified.expected", "expected output of n321",
"""5
3
true
""")

p.new_file("tests/new/lib/m322_makenode.nash", "helper: a module that imports html itself and hands out an HtmlNode",
"""import html
proc makeNode*(): HtmlNode =
  parseHtml("<p>q</p>")
""")

p.new_file("tests/new/n322_gate_ufcs_hidden.nash", "n.text on an HtmlNode needs import html in the CURRENT module",
"""# expect-error: add 'import html'
# nash-flags: --strict-std
import "./lib/m322_makenode"
let n = makeNode()
echo n.text
""")

p.new_file("tests/new/n323_gate_named_args_hidden.nash", "named arguments of a hidden builtin: the missing import is reported",
"""# expect-error: add 'import html'
# nash-flags: --strict-std
import "./lib/m322_makenode"
let n = makeNode()
echo prettyHtml(n, indent = 4)
""")

p.new_file("tests/new/n324_gate_callstd_survives_recheck.nash", "a rewritten qualified call is checked again (overload resolution) and still passes the gate",
"""# nash-flags: --strict-std
import html as h
proc show(s: string) =
  echo "s:" & s
proc show(n: int) =
  echo "n:" & $n
let doc = h.parseHtml('<p>a</p><p>b</p>')
show(h.select(doc, "p").len)
show(h.tag(h.selectFirst(doc, "p")))
""")
p.new_file("tests/new/n324_gate_callstd_survives_recheck.expected", "expected output of n324",
"""n:2
s:p
""")

p.new_file("tests/new/n325_gate_core_and_shadow.nash", "core builtins, DateTime operators and a user proc named like a native builtin need no import",
"""# nash-flags: --strict-std
import times
proc parseHtml(s: string): string =
  "mine:" & s
echo parseHtml("x")
let a = initDateTime(1, mJan, 2024)
let b = a + initDuration(days = 2)
echo format(b, "yyyy-MM-dd")
echo toUpper("ab")
echo runeLen("héllo")
echo getCurrentDir().len > 0
""")
p.new_file("tests/new/n325_gate_core_and_shadow.expected", "expected output of n325",
"""mine:x
2024-01-03
AB
5
true
""")

# ----------------------------------------------------------------------------------------------------------------
# ARCHITECTURE.md (R8)
# ----------------------------------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "revision line", "**Revision 60** (2026-12-04).", "**Revision 61** (2026-12-05).")

p.edit("ARCHITECTURE.md", "history entry rev 61",
"""tests n310–n315 + n313b (expected: 239 tests = 232 + 7 new; `check_sync.py` in sync).
> Audience:""",
"""tests n310–n315 + n313b (expected: 239 tests = 232 + 7 new; `check_sync.py` in sync).
rev 61 = native stdlib modules round 2 `mod-import2`: the visibility gate (`nativeVisible` / `nativeHint` in 08b, `TypeChecker.strictStd` in 08 and `TcSnapshot` in 21, gate in `checkBuiltinCall` (09) behind the new parameter `viaModule`, `Expr.callStd` / `Expr.fjStd` (04), hints and the `fromJson` gate (10)); OFF by default, switched on by the temporary leading CLI switch `--strict-std` (25, global `gStrictStd` in 08) and, in tests, by a header line `# nash-flags: --strict-std` that `run_tests.py` turns into that switch; tests n316–n325 (+ helper `lib/m322_makenode.nash`); not yet run by the maintainer (expected: the total of the green round-1 run + 10; `check_sync.py` unchanged).
> Audience:""")

p.edit("ARCHITECTURE.md", "testing section: nash-flags header and the new tests in the index",
"""* The runner executes each script with its directory as cwd; helper modules go in `lib/` (never run directly).""",
"""* The runner executes each script with its directory as cwd; helper modules go in `lib/` (never run directly).
* A test may carry the header line `# nash-flags: --strict-std` among its first 5 lines (after the optional `# expect-error:` first line): `run_tests.py` inserts those flags after the binary (`nash --strict-std file.nash`). Temporary: round 5 removes the switch together with the header lines.""")

p.edit("ARCHITECTURE.md", "testing index: n310-n325",
""", a re-raise as another type). Helper modules of a test""",
""", a re-raise as another type), n310–n315 + n313b native stdlib modules (import forms, qualified calls, zero-arg `times.now`), n316–n325 the import gate of `times`/`json`/`html` builtins (all run with `# nash-flags: --strict-std`; n316, n319, n320, n322, n323 are error tests; n322–n323 share `lib/m322_makenode.nash`). Helper modules of a test""")

p.edit("ARCHITECTURE.md", "work board row",
"round 1 `mod-import1` delivered (rev 60); next: round 2 `mod-import2` |",
"rounds 1-2 delivered (`mod-import1` rev 60, `mod-import2` rev 61); next: round 3 `mod-import3` |")

p.edit("ARCHITECTURE.md", "20.2 item 5: how the flag is wired",
"`TypeChecker.strictStd` (mirrored in `TcSnapshot`, 21) starts as `false` in rounds 1-4 (enabled in tests via `# nash-flags:` or internal test hook)",
"`TypeChecker.strictStd` (mirrored in `TcSnapshot`, 21; initialised from the global `gStrictStd` of 08, which the temporary leading CLI switch `--strict-std` sets in `main()`, 25) starts as `false` in rounds 1-4 (tests turn it on with the header line `# nash-flags: --strict-std`, which `run_tests.py` passes as that switch)")

p.edit("ARCHITECTURE.md", "20.2 item 10: what the gate looks at",
"`sets`, and all other core builtins.\n",
"""`sets`, and all other core builtins.
10. **What the gate looks at (round 2, `nativeVisible` in 08b):** only the bindings of `tc.curModule` (each file has its own imports: a lib that calls `parseHtml` needs its own `import html`, and a node it hands out can be used by an importer that does not import `html` as long as no html builtin is written there). A binding of the native module counts when `importAllows` passes AND it is a `from` binding or the module is bound under its own name; so `import html as h` offers `h.x` but not `x` (Nim). A hidden name is "not a builtin" in `checkBuiltinCall(..., viaModule = false)`; qualified calls pass `viaModule = true`, and the rewritten nodes carry `Expr.callStd` (ekCall) / `Expr.fjStd` (ekFromJson, also set BEFORE the candidate check of `json.fromJson(s, T)`). The named-argument arrangement for a builtin (10) is skipped for a hidden name. Errors carry the suffix of `nativeHint`: `Unknown proc 'parseHtml' (builtin of module 'html': add 'import html')` (plain call), and the same suffix on `Unknown method or proc`, `Undeclared identifier`, `Cannot access field` and the named-argument error. Known gaps (not verified by a compiler): `export html` in a lib does not give its importer the names (round 1 does not resolve it either); mixed forms of one native module in one file (`import html as h` + `import html`) use the union of both bindings.
""")

p.edit("ARCHITECTURE.md", "20.6 status board: round 2",
"""| 2 | `mod-import2` | next | n316–n325 | regenerate `interfaces.txt` first; send: `04, 08, 08b, 09, 10, 21, 25, run_tests.py, ARCHITECTURE.md` |""",
"""| 2 | `mod-import2` | delivered (rev 61, base `8821afc`) — expected: the green total of round 1 + 10 new tests (`check_sync.py` unchanged) | n316–n325 | Files: `04 (callStd, fjStd), 08 (strictStd, gStrictStd), 08b (nativeVisible, nativeHint), 09 (viaModule gate), 10, 21 (TcSnapshot), 25 (--strict-std), run_tests.py (# nash-flags:), ARCHITECTURE.md` (+ helper `tests/new/lib/m322_makenode.nash`); the gate is OFF unless `--strict-std` / `# nash-flags: --strict-std`; details in 20.2 items 5 and 10 |""")

p.edit("ARCHITECTURE.md", "20.6: round 3 note",
"""| 3 | `mod-import3` | planned | n326–n335 | send: `08, 08b, 10, 11` |""",
"""| 3 | `mod-import3` | planned | n326–n335 | send: `08, 08b, 10, 11`; reuse `nativeVisible` / `nativeHint` (08b) and `callStd`-style marking for qualified types; tests keep the header `# nash-flags: --strict-std` |""")

p.edit("ARCHITECTURE.md", "decision log: how the transition switch is wired",
"""

---

## 18. HTML parser + jQuery-like queries (`HtmlNode`) — roadmap and status""",
"""
| (rev 61, section 20) The transition switch is the global `gStrictStd` (08), set by a leading `--strict-std` in `main()` (25) and copied into `TypeChecker.strictStd` by `newTypeChecker`; the gate is `nativeVisible` (08b) called from `checkBuiltinCall` (09), qualified calls bypass it with `viaModule` / `Expr.callStd` / `Expr.fjStd` | `runScript` / `checkScript` (16) build their own checker, so a global avoids touching 16; a re-check of a rewritten `html.f(x)` (6.2) must pass the gate under `import html as h`, which only a flag on the node can guarantee; `import html as h` hides the bare names like Nim |


---

## 18. HTML parser + jQuery-like queries (`HtmlNode`) — roadmap and status""")

p.run()
