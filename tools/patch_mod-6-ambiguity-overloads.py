#!/usr/bin/env python3
"""
Round 6 of the module system (ARCHITECTURE.md section 19): cross-module overload merging, ambiguity errors, UFCS.

Run from the repository root:
    python3 tools/patch_mod-6-ambiguity-overloads.py --dry-run
    python3 tools/patch_mod-6-ambiguity-overloads.py
    python3 tools/patch_mod-6-ambiguity-overloads.py --revert

What it changes (src/08, 10, 11 + tests + ARCHITECTURE.md):
  * procs of one name exported by several modules merge into one overload set; imported procs are no longer
    de-duplicated by signature (identity = global slot), so two modules with the SAME signature tie in
    `overloadScore` and give "ambiguous call to 'f'"; a local proc still shadows an imported one of the same signature;
  * an unqualified value that two imports provide (different non-proc symbols) is a TypeError "Ambiguous identifier";
  * an unqualified type name that two imports export is a TypeError "Ambiguous type" (a type declared by the
    current module shadows imported ones);
  * tests n287, n288, n289, n289b, n290, n290b (+ helper modules tests/new/lib/mod6_*.nash).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-6-ambiguity-overloads",
          title="module system round 6: cross-module overload merging, ambiguity errors, UFCS",
          requires=[])

# base commit seen by the author: 06718bb (branch dev-import_namespace)

# ----------------------------------------------------------------------------------------------------------------------
# src/08_typechecker_core.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/08_typechecker_core.nim", "ModuleInfo.ownTypeNames",
"""    hasStarExports: bool                 # mod-4
""",
"""    hasStarExports: bool                 # mod-4
    ownTypeNames: Table[string, bool]    # mod-6: every type (also generic / private) declared at this module's top level
""")

p.edit("src/08_typechecker_core.nim", "lookupSym comment",
"""# the chain's root scope (not transitive). Until mod-6 a later import wins over an earlier one (old behaviour).
""",
"""# the chain's root scope (not transitive). When several imports provide the name the LAST import is returned;
# unqualified uses report that conflict first (checkAmbiguousSym / checkAmbiguousType, mod-6).
""")

p.edit("src/08_typechecker_core.nim", "ambiguity helpers (values and types)",
"""proc sameType(a, b: NType): bool =
""",
"""# CONTRACT(mod-6): identity of an imported symbol. Global slots are unique in the whole compilation, so one
# declaration reached through two modules (diamond import, later re-export) is ONE symbol, never an ambiguity.
proc sameSymbolIdentity(a, b: SymInfo): bool =
  if a.isEnumConst or b.isEnumConst:
    return a.isEnumConst and b.isEnumConst and a.slot == b.slot and a.typ == b.typ
  a.isGlobal and b.isGlobal and a.slot == b.slot

proc symIsProc(i: SymInfo): bool =
  not i.typ.isNil and i.typ.kind == tkProc and not i.isEnumConst

# The distinct symbols called `name` that the direct imports of the module owning scope `s` provide (import filters
# applied, local declarations not considered), in import order, each with the alias to qualify it by.
proc importedSymMatches(s: TypeScope, name: string): seq[tuple[alias: string, info: SymInfo]] =
  var root = s
  while not root.isNil and not root.parent.isNil: root = root.parent
  if root.isNil or root.homeModule.isNil: return
  for b in root.homeModule.activeImports:
    if not b.importAllows(name): continue
    let ms = b.modInfo.exportScope()
    if name notin ms.syms: continue
    let info = ms.syms[name]
    var dup = false
    for o in result:
      if sameSymbolIdentity(o.info, info): dup = true
    if not dup: result.add((alias: b.alias, info: info))

proc ambiguityMsg(what, name, aliasA, aliasB: string): string =
  "Ambiguous " & what & " '" & name & "' (imported from both '" & aliasA & "' and '" & aliasB &
    "'); qualify it as '" & aliasA & "." & name & "' or '" & aliasB & "." & name & "'"

# Unqualified use of a value `name`: an error when it is not declared locally and two direct imports provide different
# non-proc symbols of that name (procs merge into one overload set instead, see collectProcCandidates in 10).
proc checkAmbiguousSym(tc: TypeChecker, name: string, line: int) =
  if tc.scope.isLocalSym(name): return
  let ms = importedSymMatches(tc.scope, name)
  if ms.len < 2: return
  for x in ms:
    if x.info.symIsProc: return
  cfail("TypeError", ambiguityMsg("identifier", name, ms[0].alias, ms[1].alias), line, tc.curFile)

# Unqualified use of a type `name` (also a generic type): an error when the current module does not declare it itself
# and two direct imports export different types of that name. NOTE(design): tc.types stays ONE global registry, so
# this only detects the clash (19.6, round 6 notes).
proc checkAmbiguousType(tc: TypeChecker, name: string, line: int) =
  if tc.curModule.isNil or name in tc.curModule.ownTypeNames: return
  var seenT: seq[NType]
  var seenG: seq[Stmt]
  var aliases: seq[string]
  for b in tc.curModule.activeImports:
    if not b.importAllows(name): continue
    if name in b.modInfo.types:
      let t = b.modInfo.types[name]
      if t notin seenT:
        seenT.add(t)
        aliases.add(b.alias)
    elif name in b.modInfo.genericTypes:
      let g = b.modInfo.genericTypes[name]
      if g notin seenG:
        seenG.add(g)
        aliases.add(b.alias)
  if aliases.len >= 2:
    cfail("TypeError", ambiguityMsg("type", name, aliases[0], aliases[1]), line, tc.curFile)

proc sameType(a, b: NType): bool =
""")

p.edit("src/08_typechecker_core.nim", "resolveTypeBase: unqualified type names are checked for ambiguity",
"""    if tn.tnArgs.len > 0:
      var targs: seq[NType]
""",
"""    tc.checkAmbiguousType(tn.tnName, tn.line)
    if tn.tnArgs.len > 0:
      var targs: seq[NType]
""")

# ----------------------------------------------------------------------------------------------------------------------
# src/10_typechecker_expr.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/10_typechecker_expr.nim", "collectProcCandidates: imported procs keep every distinct declaration",
"""  if root.isNil or root.homeModule.isNil: return
  let imps = root.homeModule.activeImports
  for i in countdown(imps.high, 0):
    if not imps[i].importAllows(name): continue
    let ms = imps[i].modInfo.exportScope()
    var here: seq[SymInfo]
    if name in ms.overloads: here = ms.overloads[name]
    elif name in ms.syms: here = @[ms.syms[name]]
    for c in here:
      if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst: continue
      var dup = false
      for o in result:
        if sigKey(o.typ) == sigKey(c.typ): dup = true
      if not dup: result.add(c)
""",
"""  if root.isNil or root.homeModule.isNil: return
  # NOTE(design): an imported proc is dropped only when it is the same declaration (global slot) or when a LOCAL proc
  # has its signature; equal signatures from two modules both stay and tie in overloadScore ("ambiguous call").
  let nLocal = result.len
  let imps = root.homeModule.activeImports
  for i in countdown(imps.high, 0):
    if not imps[i].importAllows(name): continue
    let ms = imps[i].modInfo.exportScope()
    var here: seq[SymInfo]
    if name in ms.overloads: here = ms.overloads[name]
    elif name in ms.syms: here = @[ms.syms[name]]
    for c in here:
      if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst: continue
      var dup = false
      for oi, o in result:
        if o.isGlobal and c.isGlobal and o.slot == c.slot: dup = true
        elif oi < nLocal and sigKey(o.typ) == sigKey(c.typ): dup = true
      if not dup: result.add(c)
""")

p.edit("src/10_typechecker_expr.nim", "collectModuleProcCandidates: same identity rule for modules sharing an alias",
"""    let es = mods[i].exportScope()
    var here: seq[SymInfo]
    if name in es.overloads: here = es.overloads[name]
    elif name in es.syms: here = @[es.syms[name]]
    for c in here:
      if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst: continue
      var dup = false
      for o in result:
        if sigKey(o.typ) == sigKey(c.typ): dup = true
""",
"""    let es = mods[i].exportScope()
    var here: seq[SymInfo]
    if name in es.overloads: here = es.overloads[name]
    elif name in es.syms: here = @[es.syms[name]]
    for c in here:
      if c.typ.isNil or c.typ.kind != tkProc or c.isEnumConst: continue
      var dup = false
      for o in result:
        if o.isGlobal and c.isGlobal and o.slot == c.slot: dup = true
""")

p.edit("src/10_typechecker_expr.nim", "checkExpr ekIdent: ambiguous unqualified value",
"""      cfail("TypeError", "Undeclared identifier '" & e.identName & "'", e.line, tc.curFile)
    tc.bindIdent(e, info)
""",
"""      cfail("TypeError", "Undeclared identifier '" & e.identName & "'", e.line, tc.curFile)
    # mod-6: only the first visit reports a conflict between imports; a node rewritten from `m.x` is already bound
    # (typ set) and a re-check must not raise for it.
    if e.typ.isNil: tc.checkAmbiguousSym(e.identName, e.line)
    tc.bindIdent(e, info)
""")

# ----------------------------------------------------------------------------------------------------------------------
# src/11_typechecker_stmt.nim
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/11_typechecker_stmt.nim", "skTypeDecl: remember the types a module declares itself",
"""  of skTypeDecl:
    if s.tdGenericParams.len > 0:
      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
""",
"""  of skTypeDecl:
    if tc.curProcId == 0 and tc.scope == tc.globalScope and '[' notin s.tdName:
      tc.curModule.ownTypeNames[s.tdName] = true     # a type of this module shadows imported types of that name
    if s.tdGenericParams.len > 0:
      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)
""")

# ----------------------------------------------------------------------------------------------------------------------
# tests (helper modules live in tests/new/lib/ and are never run directly)
# ----------------------------------------------------------------------------------------------------------------------
p.new_file("tests/new/lib/mod6_geo.nash", "helper: Vec with overloads and an operator",
"""type
  Vec = object
    x: int
    y: int

proc areaOf(v: Vec): int = v.x * v.y

proc labelOf(v: Vec): string = "vec " & $(v.x) & "," & $(v.y)

proc `+`(a: Vec, b: Vec): Vec = Vec(x: a.x + b.x, y: a.y + b.y)
""")

p.new_file("tests/new/lib/mod6_money.nash", "helper: Money; areaOf/labelOf/+ share names with mod6_geo",
"""type
  Money = object
    cents: int

proc areaOf(r: int): int = r * r

proc labelOf(m: Money): string = "money " & $(m.cents)

proc `+`(a: Money, b: Money): Money = Money(cents: a.cents + b.cents)
""")

p.new_file("tests/new/n287_mod_overload_merge.nash", "n287: cross-module overload merging, UFCS, operators, local shadow",
"""# procs with one name from two modules form ONE overload set (calls, UFCS, operators);
# a local proc of the same signature shadows the imported one; qualified calls still reach one module
import lib/mod6_geo
import lib/mod6_money

let v = Vec(x: 2, y: 3)
let m = Money(cents: 250)

echo areaOf(v)
echo areaOf(4)
echo labelOf(v)
echo labelOf(m)

echo v.labelOf()
echo m.labelOf()
echo v.areaOf()

let w = v + v
echo labelOf(w)
let total = m + Money(cents: 50)
echo labelOf(total)

let qg = mod6_geo.labelOf(v)
echo qg
let qm = mod6_money.areaOf(5)
echo qm

proc labelOf(a: Vec): string = "local vec"
echo labelOf(v)
echo labelOf(m)
let qg2 = mod6_geo.labelOf(v)
echo qg2
""")
p.new_file("tests/new/n287_mod_overload_merge.expected", "n287 expected output",
"""6
16
vec 2,3
money 250
vec 2,3
money 250
6
vec 4,6
money 300
vec 2,3
25
local vec
money 250
vec 2,3
""")

p.new_file("tests/new/lib/mod6_conf_a.nash", "helper: exports `shared` (10)",
"""let shared = 10
let onlyA = 1
""")
p.new_file("tests/new/lib/mod6_conf_b.nash", "helper: exports `shared` (20)",
"""let shared = 20
let onlyB = 2
""")
p.new_file("tests/new/lib/mod6_conf_c.nash", "helper: exports `shared` (30)",
"""let shared = 30
let onlyC = 3
""")

p.new_file("tests/new/n288_mod_conflict_resolved.nash", "n288: a name clash is fine until used unqualified",
"""# `shared` is exported by three modules: `except`, `from .. import`, qualification and a local declaration
# each resolve the conflict
import lib/mod6_conf_a
import lib/mod6_conf_b except shared
from lib/mod6_conf_c import onlyC

echo shared
echo onlyC
let qb = mod6_conf_b.shared
echo qb
let qc = mod6_conf_c.shared
echo qc

let shared = 99
echo shared
let qa = mod6_conf_a.shared
echo qa
""")
p.new_file("tests/new/n288_mod_conflict_resolved.expected", "n288 expected output",
"""10
3
20
30
99
10
""")

p.new_file("tests/new/n289_mod_ambiguous_var.nash", "n289: error, two imports export the same variable",
"""# expect-error: Ambiguous identifier 'shared'
import lib/mod6_conf_a
import lib/mod6_conf_b

let y = shared
echo y
""")

p.new_file("tests/new/lib/mod6_ty_a.nash", "helper: exports type Item (id)",
"""type
  Item = object
    id: int
""")
p.new_file("tests/new/lib/mod6_ty_b.nash", "helper: exports type Item (name)",
"""type
  Item = object
    name: string
""")
p.new_file("tests/new/n289b_mod_ambiguous_type.nash", "n289b: error, two imports export the same type name",
"""# expect-error: Ambiguous type 'Item'
import lib/mod6_ty_a
import lib/mod6_ty_b

proc itemKind(i: Item): int = 1
echo 1
""")

p.new_file("tests/new/lib/mod6_sig_a.nash", "helper: twiceOf(int)",
"""proc twiceOf(x: int): int = x * 2
""")
p.new_file("tests/new/lib/mod6_sig_b.nash", "helper: twiceOf(int) with the same signature",
"""proc twiceOf(x: int): int = x + x
""")
p.new_file("tests/new/n290_mod_ambiguous_proc.nash", "n290: error, identical signatures from two modules",
"""# expect-error: ambiguous call to 'twiceOf'
import lib/mod6_sig_a
import lib/mod6_sig_b

let r = twiceOf(4)
echo r
""")

p.new_file("tests/new/lib/mod6_dia_base.nash", "helper: diamond base with shared state",
"""var hits = 0

proc bump(): int =
  hits += 1
  result = hits
""")
p.new_file("tests/new/lib/mod6_dia_mid.nash", "helper: diamond middle, imports the base too",
"""import mod6_dia_base

proc bumpTwice(): int =
  let a = bump()
  result = a + bump()
""")
p.new_file("tests/new/n290b_mod_diamond.nash", "n290b: diamond import, one module instance, no ambiguity",
"""# the base module is imported directly AND through mod6_dia_mid: one ModuleInfo, one set of globals, no ambiguity
import lib/mod6_dia_base
import lib/mod6_dia_mid

echo bump()
echo bumpTwice()
echo hits
let q = mod6_dia_base.hits
echo q
""")
p.new_file("tests/new/n290b_mod_diamond.expected", "n290b expected output",
"""1
5
3
3
""")

# ----------------------------------------------------------------------------------------------------------------------
# ARCHITECTURE.md
# ----------------------------------------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "revision number",
"""**Revision 51** (2026-12-04).""",
"""**Revision 52** (2026-12-04).""")

p.edit("ARCHITECTURE.md", "revision history entry",
"""248 documented rows).
> Audience: the human maintainer""",
"""248 documented rows).
rev 52 = modules round 6 `mod-6-ambiguity-overloads`: imported procs of one name merge across modules (identity = global slot, equal signatures from two modules are `ambiguous call`), an unqualified value or type that two imports provide is a TypeError `Ambiguous identifier` / `Ambiguous type`, `ModuleInfo.ownTypeNames` (08, 10, 11; 19.6); tests n287–n290b added (not yet run by the maintainer; expected 215 tests = 209 + 6).
> Audience: the human maintainer""")

p.edit("ARCHITECTURE.md", "work board row",
"""in progress: round 3/10 delivered (rev 49; status: 19.6)""",
"""in progress: round 6/10 delivered (rev 52; status: 19.6)""")

p.edit("ARCHITECTURE.md", "19.2 item 4: symbol identity",
"""(same symbol identity `ownerFile + slot` de-duplicated for diamond imports)""",
"""(same symbol identity de-duplicated for diamond imports: the global slot, for enum constants slot + enum type)""")

p.edit("ARCHITECTURE.md", "19.5 round 6 tests line",
"""  * **Tests:** `n287`–`n290` (cross-module proc overload merging, cross-module UFCS, ambiguity error on conflicting vars/types, ambiguity error on identical proc signatures, diamond import deduplication).""",
"""  * **Tests:** `n287`–`n290` (n287 overload merging + UFCS + operators + local shadow, n288 clash resolved by `except` / `from import` / qualification / local declaration, n289 and n289b ambiguity error for a variable and for a type, n290 ambiguity error on identical proc signatures, n290b diamond import).""")

p.edit("ARCHITECTURE.md", "19.6 status board row 6",
"""| 6 | `mod-6-ambiguity-overloads` | planned | n287–n290 | Files: `08, 10, 11, ARCHITECTURE.md` |""",
"""| 6 | `mod-6-ambiguity-overloads` | delivered (rev 52, base `06718bb`) — not yet run by the maintainer (expected: 215 tests = 209 + 6 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n287–n290, n289b, n290b | Files: `08, 10, 11, ARCHITECTURE.md`; `sameSymbolIdentity` / `symIsProc` / `importedSymMatches` / `ambiguityMsg` / `checkAmbiguousSym` / `checkAmbiguousType` (08), `ModuleInfo.ownTypeNames` (filled by `skTypeDecl`, 11); `collectProcCandidates` / `collectModuleProcCandidates` de-duplicate imported procs by global slot (not `sigKey`), `ekIdent` calls `checkAmbiguousSym` on its first visit (see notes below); no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps: per-module type registry, generic procs with equal instances, shared alias (see notes below) |""")

p.edit("ARCHITECTURE.md", "round 1 note: later import wins",
"""Until `mod-6` a later import wins over an earlier one (no ambiguity error yet).""",
"""Since `mod-6` an unqualified value or type provided by two imports is an error (`lookupSym` itself still returns the last import; the check is `checkAmbiguousSym` / `checkAmbiguousType`).""")

p.edit("ARCHITECTURE.md", "round 3 note: type registry",
"""This deviates from 19.2 item 2; `mod-6` has to resolve it.""",
"""This deviates from 19.2 item 2; `mod-6` only detects the clash of unqualified type names (see the Round 6 notes), the registry itself is still global.""")

p.edit("ARCHITECTURE.md", "round 4 note: type registry",
"""The global unqualified type registry remains as noted above and is still a Round 6 concern.""",
"""The global unqualified type registry remains as noted above; Round 6 reports ambiguous unqualified type names but does not make it per-module.""")

p.edit("ARCHITECTURE.md", "round 6 notes",
"""* Next is Round 5 (`mod-5-import-syntax`): regenerate `interfaces.txt`, then provide `04, 06, 07, 08, 10, 11, ARCHITECTURE.md`.

### 19.7 How to continue""",
"""* Next is Round 5 (`mod-5-import-syntax`): regenerate `interfaces.txt`, then provide `04, 06, 07, 08, 10, 11, ARCHITECTURE.md`.

**Round 6 notes (rev 52).**
* Procs: `collectProcCandidates` and `collectModuleProcCandidates` (10) no longer de-duplicate imported procs by `sigKey`. An imported proc is dropped only when it is the same declaration (same global slot: diamond import, later re-export) or when a LOCAL proc has its signature (local shadows imported). Two modules exporting `f(int)` therefore both stay candidates, tie in `overloadScore` and give `ambiguous call to 'f'` (message unchanged, `userProcAccepts` untouched). Regular calls, UFCS `x.f()`, operators and `x.f` without parentheses all use that funnel, so they merge across modules alike.
* Values: `checkAmbiguousSym` (08) runs on the first visit of an `ekIdent` (10, `e.typ.isNil`). It is silent when the name is bound in the local scope chain, when only one import provides it (import filters `importAllows` applied) or when any provider is a proc; otherwise `TypeError: Ambiguous identifier 'x' (imported from both 'a' and 'b'); qualify it as 'a.x' or 'b.x'` (aliases of the bindings are used). Symbol identity: the global slot; enum constants compare slot and enum type (the built-in `mJan`..`dSun` are one symbol). A proc mixed with a non-proc of the same name is not reported (the old rule, last import, still applies).
* Types: `ModuleInfo.ownTypeNames` (filled by `skTypeDecl`, 11) lists the types a module declares itself; `checkAmbiguousType` (08) is called for every unqualified type name in `resolveTypeBase` and reports `Ambiguous type 'T' ...` when the module does not declare `T` itself and two direct imports export different types or generic types named `T` (`ModuleInfo.types` / `genericTypes`, filters applied; the same `NType` reached twice is one type).
* Still global (not solved by this round): `tc.types`, `tc.genericTypes`, `tc.genericProcs`. Two modules that declare a type of the same name still overwrite one another in `tc.types`, `sameType` compares objects by name, and a qualified constructor `a.T(...)` is rewritten to the plain name `T`; a per-module type registry (e.g. internal unique names) is future work, so the ambiguity error is the only supported way to use such modules together (or import only one of them). Unqualified types are also still visible without regard to `from M import` filters.
* Known gaps: generic procs from two modules whose instances have the same signature still resolve to the first (the `dupe` rule of `userProcAccepts`); `import a as m` + `import b as m` (one alias for two modules) still lets the last module win for qualified VARIABLES (qualified PROCS merge and tie like unqualified ones); a qualified read `m.x` is rewritten to an `ekIdent` named `x`, and when such an argument is checked twice (6.2) it is re-resolved by the unqualified name, which can bind another module's `x` when the name is ambiguous or not imported unqualified (pre-existing, fix = remember the bound symbol on the node); an ambiguity raised while an argument of a user proc call is checked speculatively is swallowed by `userProcAccepts` and shows up as that call's \"No overload ... accepts\" error.
* Existing helper modules that export the same non-proc name or the same proc signature AND are imported together AND used unqualified now fail with the new errors (before, the later import silently won): qualify, use `except` / `from M import`, or mark exports with `*`.
* Next is Round 7 (`mod-7-include-export`): regenerate `interfaces.txt` (new helpers in `08`), then provide `07, 08, 11, 15, ARCHITECTURE.md`.

### 19.7 How to continue""")

p.run()
