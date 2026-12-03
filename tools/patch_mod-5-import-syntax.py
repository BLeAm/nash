from patch_engine import Patch

p = Patch("mod-5-import-syntax",
          title="Modules round 5: import M as A / import M except a, b / from M import a, b / from M import nil",
          requires=[])

# ---------------------------------------------------------------- 04: AST
p.edit("src/04_types_ast.nim", "ImportItem type (19.3)",
"""  StmtKind = enum
    skVar, skTypeDecl, skAssign, skExpr, skEcho,""",
"""  # CONTRACT(07->11): one entry per path of an import-family statement (19.3); kind 0 import, 1 import-except,
  # 2 from-import names, 3 from-import nil, 4 include, 5 export (4/5 reserved for mod-7).
  ImportItem = object
    path: string                         # raw path as written (`lib/math` or a string literal)
    alias: string                        # `as alias`, "" when absent
    kind: int
    names: seq[string]                   # the `except` list (1, 5) or the imported names (2)

  StmtKind = enum
    skVar, skTypeDecl, skAssign, skExpr, skEcho,""")

p.edit("src/04_types_ast.nim", "Stmt.impItems",
"""of skImport:
      impRawPaths: seq[string]""",
"""of skImport:
      impRawPaths: seq[string]
      impItems: seq[ImportItem]          # mod-5; impItems[i] describes impRawPaths[i]""")

# ---------------------------------------------------------------- 06: lexer
p.edit("src/06_lexer.nim", "lex from/include/export as tokImport (R9: no new enum member)",
"""of "import": tokImport""",
"""of "import", "from", "include", "export": tokImport""")

p.edit("src/06_lexer.nim", "nashKeywordList (check_sync)",
""""raise", "import", "and\"""",
""""raise", "import", "from", "include", "export", "and\"""")

# ---------------------------------------------------------------- 07: parser
p.edit("src/07_parser.nim", "parseImportPathAlias / parseImportNames",
"""result.add("/" & p.expect(tokIdent, "Expected module name after '/'").lexeme)""",
"""result.add("/" & p.expect(tokIdent, "Expected module name after '/'").lexeme)

# One `path [as alias]` of an import-family statement (19.3).
proc parseImportPathAlias(p: var Parser): ImportItem =
  result.path = p.parseImportItem()
  if p.cur.kind == tokIdent and p.cur.lexeme == "as":
    discard p.advance()
    result.alias = p.expect(tokIdent, "Expected module alias after 'as'").lexeme

proc parseImportNames(p: var Parser, after: string): seq[string] =
  result.add(p.expect(tokIdent, "Expected symbol name after '" & after & "'").lexeme)
  while p.match(tokComma):
    result.add(p.expect(tokIdent, "Expected symbol name after ','").lexeme)""")

p.edit("src/07_parser.nim", "tokImport branch: as / except / from ... import",
"""of tokImport:
    discard p.advance()
    var paths = @[p.parseImportItem()]
    while p.match(tokComma):
      paths.add(p.parseImportItem())
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skImport, impRawPaths: paths)""",
"""of tokImport:
    # NOTE(design): `from`/`include`/`export` share tokImport (R9); the lexeme tells them apart.
    let kw = p.advance().lexeme
    if kw == "include" or kw == "export":
      cfail("ParseError", "'" & kw & "' statements are not supported yet", ln, p.file)
    var items: seq[ImportItem]
    if kw == "from":
      var item = p.parseImportPathAlias()
      if p.cur.kind != tokImport or p.cur.lexeme != "import":
        cfail("ParseError", "Expected 'import' after 'from " & item.path & "'", p.cur.line, p.file)
      discard p.advance()
      if p.match(tokNil):
        item.kind = 3
      else:
        item.kind = 2
        item.names = p.parseImportNames("import")
      items.add(item)
    else:
      items.add(p.parseImportPathAlias())
      if p.match(tokExcept):
        items[0].kind = 1
        items[0].names = p.parseImportNames("except")
      else:
        while p.match(tokComma):
          items.add(p.parseImportPathAlias())
        if p.cur.kind == tokExcept:
          cfail("ParseError", "'except' after 'import' needs a single module", p.cur.line, p.file)
    discard p.match(tokNewline)
    var paths: seq[string]
    for it in items: paths.add(it.path)
    return Stmt(line: ln, kind: skImport, impRawPaths: paths, impItems: items)""")

# ---------------------------------------------------------------- 08: bindings
p.edit("src/08_typechecker_core.nim", "addImportBinding with ImportItem filters + merge",
"""# Registers `m` as a direct import of the module being checked (idempotent; diamond imports share one ModuleInfo).
proc addImportBinding(tc: TypeChecker, m: ModuleInfo) =
  if tc.curModule.isNil or m == tc.curModule: return
  for b in tc.curModule.activeImports:
    if b.modInfo == m: return
  tc.curModule.activeImports.add(ImportBinding(modInfo: m, alias: m.shortName))
  tc.curModule.moduleAliases.mgetOrPut(m.shortName, @[]).add(m)""",
"""# Unions the unqualified visibility of a repeated import of one module into its existing binding (Nim semantics).
proc mergeImportFilter(b: var ImportBinding, nb: ImportBinding) =
  if nb.isNilImport: return
  if b.isNilImport:
    b.isNilImport = false
    b.isFrom = nb.isFrom
    b.allowed = nb.allowed
    b.excluded = nb.excluded
    return
  let oldSel = b.allowed.len > 0
  let newSel = nb.allowed.len > 0
  if oldSel and newSel:
    for n in nb.allowed:
      if n notin b.allowed: b.allowed.add(n)
  elif oldSel:
    var ex: seq[string]
    for n in nb.excluded:
      if n notin b.allowed: ex.add(n)
    b.allowed = @[]
    b.excluded = ex
    b.isFrom = false
  elif newSel:
    var ex: seq[string]
    for n in b.excluded:
      if n notin nb.allowed: ex.add(n)
    b.excluded = ex
  else:
    var ex: seq[string]
    for n in b.excluded:
      if n in nb.excluded: ex.add(n)
    b.excluded = ex

# Registers `m` as a direct import of the module being checked (one binding per module; diamond imports share one ModuleInfo).
# NOTE(design): `import M as A` registers only `A` for qualified access (Nim); filters come from the ImportItem kind (19.3).
proc addImportBinding(tc: TypeChecker, m: ModuleInfo, item = ImportItem()) =
  if tc.curModule.isNil or m == tc.curModule: return
  let alias = if item.alias.len > 0: item.alias else: m.shortName
  var nb = ImportBinding(modInfo: m, alias: alias)
  case item.kind
  of 1:
    nb.excluded = item.names
  of 2:
    nb.isFrom = true
    nb.allowed = item.names
  of 3:
    nb.isFrom = true
    nb.isNilImport = true
  else:
    discard
  if m notin tc.curModule.moduleAliases.getOrDefault(alias):
    tc.curModule.moduleAliases.mgetOrPut(alias, @[]).add(m)
  for i in 0 ..< tc.curModule.activeImports.len:
    if tc.curModule.activeImports[i].modInfo == m:
      mergeImportFilter(tc.curModule.activeImports[i], nb)
      return
  tc.curModule.activeImports.add(nb)""")

# ---------------------------------------------------------------- 11: statement checker
p.edit("src/11_typechecker_stmt.nim", "bindImportItem (validates from-import names)",
"""proc resolveImportPath(tc: TypeChecker, raw: string, line: int): string =""",
"""# Binds module `m` for one ImportItem; every name of `from M import a, b` must be exported by M.
proc bindImportItem(tc: TypeChecker, m: ModuleInfo, item: ImportItem, line: int) =
  if item.kind == 2:
    let es = m.exportScope()
    for name in item.names:
      if name notin es.syms and name notin es.overloads and name notin m.types and
          name notin m.genericTypes and name notin m.genericProcs:
        cfail("ImportError", "Module '" & m.shortName & "' has no exported symbol '" & name & "'", line, tc.curFile)
  tc.addImportBinding(m, item)

proc resolveImportPath(tc: TypeChecker, raw: string, line: int): string =""")

p.edit("src/11_typechecker_stmt.nim", "skImport: iterate with ImportItem",
"""for raw in s.impRawPaths:
      let absPath = tc.resolveImportPath(raw, s.line)""",
"""for idx, raw in s.impRawPaths:
      # CONTRACT(07->11): statements built outside the parser may omit impItems (plain import then).
      let item = if idx < s.impItems.len: s.impItems[idx] else: ImportItem(path: raw)
      let absPath = tc.resolveImportPath(raw, s.line)""")

p.edit("src/11_typechecker_stmt.nim", "skImport: cached module binds with item",
"""tc.addImportBinding(tc.modules[absPath])""",
"""tc.bindImportItem(tc.modules[absPath], item, s.line)""")

p.edit("src/11_typechecker_stmt.nim", "skImport: fresh module binds with item",
"""      discard tc.loadingStack.pop()
      tc.addImportBinding(m)""",
"""      discard tc.loadingStack.pop()
      tc.bindImportItem(m, item, s.line)""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/lib/msyn.nash", "helper module for n282-n286", """# Helper module for tests n282-n286 (import syntax); not run directly.
let baseVal = 10
let hidden = 42

proc twice(x: int): int =
  return x * 2

proc thrice(x: int): int =
  return x * 3
""")

p.new_file("tests/new/n282_import_as.nash", "import M as A", """import lib/msyn as mm
echo mm.baseVal
echo mm.twice(4)
echo twice(5)
echo baseVal
""")
p.new_file("tests/new/n282_import_as.expected", "expected", "10\n8\n10\n10\n")

p.new_file("tests/new/n282b_import_as_hides_name.nash", "alias replaces module name", """# expect-error: Undeclared identifier 'msyn'
import lib/msyn as mm
echo msyn.baseVal
""")

p.new_file("tests/new/n283_import_except.nash", "import M except a, b", """import lib/msyn except hidden, thrice
echo twice(3)
echo baseVal
echo msyn.hidden
echo msyn.thrice(2)
let hidden = 7
echo hidden
""")
p.new_file("tests/new/n283_import_except.expected", "expected", "6\n10\n42\n6\n7\n")

p.new_file("tests/new/n284_from_import.nash", "from M import a, b", """from lib/msyn import twice, baseVal
echo twice(21)
echo baseVal
echo msyn.thrice(3)
echo msyn.hidden
""")
p.new_file("tests/new/n284_from_import.expected", "expected", "42\n10\n9\n42\n")

p.new_file("tests/new/n285_from_import_nil.nash", "from M as A import nil + merged re-import", """from lib/msyn as ms import nil
echo ms.baseVal
echo ms.twice(6)
from lib/msyn import thrice
echo thrice(5)
echo msyn.hidden
echo ms.hidden
""")
p.new_file("tests/new/n285_from_import_nil.expected", "expected", "10\n12\n15\n42\n42\n")

p.new_file("tests/new/n286_excluded_unqualified.nash", "excluded symbol unqualified", """# expect-error: Undeclared identifier 'hidden'
import lib/msyn except hidden
echo hidden
""")

p.new_file("tests/new/n286b_from_unimported.nash", "un-imported symbol unqualified", """# expect-error: Undeclared identifier 'baseVal'
from lib/msyn import twice
echo baseVal
""")

p.new_file("tests/new/n286c_from_unknown_name.nash", "from M import <unknown>", """# expect-error: has no exported symbol 'nosuch'
from lib/msyn import nosuch
echo 1
""")

p.new_file("tests/new/n286d_nil_import_unqualified.nash", "nil import gives no unqualified access", """# expect-error: Undeclared identifier 'baseVal'
from lib/msyn import nil
echo baseVal
""")

# ---------------------------------------------------------------- ARCHITECTURE.md (R8)
p.edit("ARCHITECTURE.md", "revision bump",
"""**Revision 50** (2026-12-04).""",
"""**Revision 51** (2026-12-04).""")

p.edit("ARCHITECTURE.md", "history entry rev 51",
"""248 documented rows).""",
"""248 documented rows);
rev 51 = modules round 5 mod-5-import-syntax: `import M as A`, `import M except a, b`, `from M [as A] import a, b`, `from M [as A] import nil`; `from`/`include`/`export` lexed as `tokImport` (`include`/`export` are a ParseError until mod-7); `ImportItem` + `Stmt.impItems`; filtered and merged `ImportBinding`s (04, 06, 07, 08, 11; 19.6); tests n282–n286d delivered, not yet run.""")

p.edit("ARCHITECTURE.md", "19.6 status row 5",
"""| 5 | `mod-5-import-syntax` | planned | n282–n286 | Files: `04, 06, 07, 08, 10, 11, ARCHITECTURE.md` (run `check_sync.py`) |""",
"""| 5 | `mod-5-import-syntax` | delivered (rev 51, base `06718bb`), awaiting test run | n282–n286, n282b, n286b–n286d | Files: `04, 06, 07, 08, 11, ARCHITECTURE.md` (10 unchanged: unqualified lookups already go through `importAllows`); `ImportItem` (19.3) + `Stmt.impItems` (parallel to `impRawPaths`), `parseImportPathAlias`/`parseImportNames`, `addImportBinding(tc, m, item = ImportItem())` + `mergeImportFilter` (a repeated import of one module unions its unqualified visibility), `bindImportItem` (unknown name in `from M import` → ImportError); `import M as A` registers only `A` for qualified access; `from`/`include`/`export` are keywords now (`include`/`export` → ParseError until mod-7); known gap: unqualified *types* and generic procs are not filtered yet (`tc.types`/`tc.genericProcs` stay global) |""")

p.run()