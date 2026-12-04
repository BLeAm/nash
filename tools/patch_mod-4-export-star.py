#!/usr/bin/env python3
"""
Round 4: export marker `*` and opt-in strict module visibility.
Base snapshot: dev-import_namespace @ d0c2100 (Architecture Revision 49).

Run from the repository root:
    python3 tools/patch_mod-4-export-star.py --dry-run
    python3 tools/patch_mod-4-export-star.py
    python3 tools/patch_mod-4-export-star.py --revert
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-4-export-star",
          title="Export marker * and opt-in strict module visibility",
          requires=[])

# Base commit seen by the author: d0c2100 (dev-import_namespace).

p.edit('src/04_types_ast.nim', 'object field visibility metadata',
    '    discTags: seq[string]\n    isElse: bool\n',
    '    discTags: seq[string]\n    isElse: bool\n    isPrivate: bool\n    ownerFile: string\n')

p.edit('src/04_types_ast.nim', 'branch field export flags',
    '    fields: seq[tuple[name: string, typ: TypeNode]]\n\n  TypeNode = ref object\n',
    '    fields: seq[tuple[name: string, typ: TypeNode]]\n    fieldsExported: seq[bool]\n\n  TypeNode = ref object\n')

p.edit('src/04_types_ast.nim', 'common object field export flags',
    '      tnCommonFields: seq[tuple[name: string, typ: TypeNode]]\n      tnDiscName: string\n',
    '      tnCommonFields: seq[tuple[name: string, typ: TypeNode]]\n      tnCommonExported: seq[bool]\n      tnDiscName: string\n')

p.edit('src/04_types_ast.nim', 'variable export flags',
    '      varNames: seq[string]\n      varIsGlobal: seq[bool]\n',
    '      varNames: seq[string]\n      varExported: seq[bool]\n      varIsGlobal: seq[bool]\n')

p.edit('src/04_types_ast.nim', 'type export flag',
    '      tdName: string\n      tdBody: TypeNode\n',
    '      tdName: string\n      tdExported: bool\n      tdBody: TypeNode\n')

p.edit('src/04_types_ast.nim', 'proc export flag',
    '      procName: string\n      procId: int\n',
    '      procName: string\n      procExported: bool\n      procId: int\n')

p.edit('src/07_parser.nim', 'parse export marker helper',
    'proc parseObjFieldList(p: var Parser): seq[tuple[name: string, typ: TypeNode]] =\n',
    'proc parseExportMarker(p: var Parser): bool =\n  if p.cur.kind == tokOp and p.cur.lexeme == "*":\n    discard p.advance()\n    return true\n  false\n\nproc parseObjFieldList(p: var Parser, exported: var seq[bool]): seq[tuple[name: string, typ: TypeNode]] =\n')

p.edit('src/07_parser.nim', 'object field list records per-name export markers',
    '    var names = @[p.expect(tokIdent, "Expected field name").lexeme]\n    while p.match(tokComma): names.add(p.expect(tokIdent).lexeme)\n    discard p.expect(tokColon)\n    let ft = p.parseTypeNode()\n    for n in names: result.add((n, ft))\n',
    '    var names = @[p.expect(tokIdent, "Expected field name").lexeme]\n    var marks = @[p.parseExportMarker()]\n    while p.match(tokComma):\n      names.add(p.expect(tokIdent).lexeme)\n      marks.add(p.parseExportMarker())\n    discard p.expect(tokColon)\n    let ft = p.parseTypeNode()\n    for i, n in names:\n      result.add((n, ft))\n      exported.add(marks[i])\n')

p.edit('src/07_parser.nim', 'type declaration reads export marker',
    '  let name = p.expect(tokIdent, "Expected type name").lexeme\n  lastTypeGenerics = @[]\n',
    '  let name = p.expect(tokIdent, "Expected type name").lexeme\n  let exported = p.parseExportMarker()\n  lastTypeGenerics = @[]\n')

p.edit('src/07_parser.nim', 'enum declaration retains export marker',
    '    return Stmt(line: ln, kind: skTypeDecl, tdName: name,\n                tdBody: TypeNode(line: ln, kind: tnEnum, tnEnumMembers: members,\n                                 tnEnumValues: (if explicit: values else: @[])))\n',
    '    return Stmt(line: ln, kind: skTypeDecl, tdName: name, tdExported: exported,\n                tdBody: TypeNode(line: ln, kind: tnEnum, tnEnumMembers: members,\n                                 tnEnumValues: (if explicit: values else: @[])))\n')

p.edit('src/07_parser.nim', 'object no-field declaration retains export marker',
    '        return Stmt(line: ln, kind: skTypeDecl, tdName: name,\n                    tdBody: TypeNode(line: ln, kind: tnObject, isRef: refDecl, tnParent: parentName,\n                                     tnCommonFields: @[], tnDiscName: "", tnDiscType: nil, tnBranches: @[]))\n',
    '        return Stmt(line: ln, kind: skTypeDecl, tdName: name, tdExported: exported,\n                    tdBody: TypeNode(line: ln, kind: tnObject, isRef: refDecl, tnParent: parentName,\n                                     tnCommonFields: @[], tnCommonExported: @[],\n                                     tnDiscName: "", tnDiscType: nil, tnBranches: @[]))\n')

p.edit('src/07_parser.nim', 'object common and branch field export parsing',
    '    var\n      common: seq[tuple[name: string, typ: TypeNode]]\n      discName = ""\n      discType: TypeNode = nil\n      branches: seq[ObjBranchSyntax]\n',
    '    var\n      common: seq[tuple[name: string, typ: TypeNode]]\n      commonExported: seq[bool]\n      discName = ""\n      discType: TypeNode = nil\n      branches: seq[ObjBranchSyntax]\n')

p.edit('src/07_parser.nim', 'branch object field export parsing',
    '            branches.add(ObjBranchSyntax(tags: tags, isElse: false, fields: p.parseObjFieldList()))\n',
    '            var branchExported: seq[bool]\n            let branchFields = p.parseObjFieldList(branchExported)\n            branches.add(ObjBranchSyntax(tags: tags, isElse: false, fields: branchFields,\n                                         fieldsExported: branchExported))\n')

p.edit('src/07_parser.nim', 'else object field export parsing',
    '            branches.add(ObjBranchSyntax(tags: @[], isElse: true, fields: p.parseObjFieldList()))\n',
    '            var branchExported: seq[bool]\n            let branchFields = p.parseObjFieldList(branchExported)\n            branches.add(ObjBranchSyntax(tags: @[], isElse: true, fields: branchFields,\n                                         fieldsExported: branchExported))\n')

p.edit('src/07_parser.nim', 'common object fields record export markers',
    '        var names = @[p.expect(tokIdent, "Expected field name").lexeme]\n        while p.match(tokComma): names.add(p.expect(tokIdent).lexeme)\n        discard p.expect(tokColon)\n        let ft = p.parseTypeNode()\n        for n in names: common.add((n, ft))\n',
    '        var names = @[p.expect(tokIdent, "Expected field name").lexeme]\n        var marks = @[p.parseExportMarker()]\n        while p.match(tokComma):\n          names.add(p.expect(tokIdent).lexeme)\n          marks.add(p.parseExportMarker())\n        discard p.expect(tokColon)\n        let ft = p.parseTypeNode()\n        for i, n in names:\n          common.add((n, ft))\n          commonExported.add(marks[i])\n')

p.edit('src/07_parser.nim', 'object type retains export metadata',
    '    return Stmt(line: ln, kind: skTypeDecl, tdName: name,\n                tdBody: TypeNode(line: ln, kind: tnObject, isRef: refDecl, tnParent: parentName, tnCommonFields: common,\n                                 tnDiscName: discName, tnDiscType: discType, tnBranches: branches))\n',
    '    return Stmt(line: ln, kind: skTypeDecl, tdName: name, tdExported: exported,\n                tdBody: TypeNode(line: ln, kind: tnObject, isRef: refDecl, tnParent: parentName,\n                                 tnCommonFields: common, tnCommonExported: commonExported,\n                                 tnDiscName: discName, tnDiscType: discType, tnBranches: branches))\n')

p.edit('src/07_parser.nim', 'type alias retains export marker',
    '  Stmt(line: ln, kind: skTypeDecl, tdName: name, tdBody: tn)\n',
    '  Stmt(line: ln, kind: skTypeDecl, tdName: name, tdExported: exported, tdBody: tn)\n')

p.edit('src/07_parser.nim', 'variable declaration parses export marker',
    '  names.add(p.expect(tokIdent, "Expected variable name").lexeme)\n  var tn: TypeNode = nil\n',
    '  names.add(p.expect(tokIdent, "Expected variable name").lexeme)\n  let exported = p.parseExportMarker()\n  var tn: TypeNode = nil\n')

p.edit('src/07_parser.nim', 'variable declaration stores export marker',
    '  Stmt(line: ln, kind: skVar, varIsLet: isLet, varNames: names, varType: tn, varInit: init)\n',
    '  Stmt(line: ln, kind: skVar, varIsLet: isLet, varNames: names, varExported: @[exported],\n       varType: tn, varInit: init)\n')

p.edit('src/07_parser.nim', 'proc declaration parses export marker',
    '    let name = (if p.cur.kind in {tokOp, tokDollar, tokCaret}: p.advance().lexeme\n                else: p.expect(tokIdent, (if isIterDecl: "Expected iterator name" else: "Expected proc name")).lexeme)\n    var gNames: seq[string]\n',
    '    let name = (if p.cur.kind in {tokOp, tokDollar, tokCaret}: p.advance().lexeme\n                else: p.expect(tokIdent, (if isIterDecl: "Expected iterator name" else: "Expected proc name")).lexeme)\n    let exported = p.parseExportMarker()\n    var gNames: seq[string]\n')

p.edit('src/07_parser.nim', 'proc declaration stores export marker',
    '    return Stmt(line: ln, kind: skProc, procName: name, procParams: params, procRet: ret, procBody: body,\n',
    '    return Stmt(line: ln, kind: skProc, procName: name, procExported: exported,\n                procParams: params, procRet: ret, procBody: body,\n')

p.edit('src/08_typechecker_core.nim', 'symbol export metadata',
    '    slot: int\n    ownerProcId: int\n',
    '    slot: int\n    ownerProcId: int\n    isExported: bool\n    ownerFile: string\n')

p.edit('src/08_typechecker_core.nim', 'unqualified imported symbol lookup respects exports',
    '      let ms = imps[i].modInfo.scope\n      if name in ms.syms and imps[i].importAllows(name): return (true, ms.syms[name])\n',
    '      let ms = imps[i].modInfo.exportScope()\n      if name in ms.syms and imps[i].importAllows(name): return (true, ms.syms[name])\n')

p.edit('src/10_typechecker_expr.nim', 'unqualified imported proc lookup respects exports',
    '    let ms = imps[i].modInfo.scope\n    var here: seq[SymInfo]\n',
    '    let ms = imps[i].modInfo.exportScope()\n    var here: seq[SymInfo]\n')

p.edit('src/10_typechecker_expr.nim', 'mixin imports use exported scope',
    '        result.addProcsFrom(src.activeImports[i].modInfo.scope, name)\n',
    '        result.addProcsFrom(src.activeImports[i].modInfo.exportScope(), name)\n')

p.edit('src/10_typechecker_expr.nim', 'reject private object field reads',
    '    elif tt.kind == tkObject:\n      for f in tt.objFields:\n        if f.name == e.dotField: hasField = true\n',
    '    elif tt.kind == tkObject:\n      for f in tt.objFields:\n        if f.name == e.dotField:\n          if f.isPrivate and tc.curFile != f.ownerFile:\n            cfail("TypeError", "Field \'" & e.dotField & "\' is private", e.line, tc.curFile)\n          hasField = true\n')

p.edit('src/10_typechecker_expr.nim', 'reject private fields in object construction',
    '            if fd.name == na.name:\n              found = true\n              let vt = tc.checkExpr(na.val)\n',
    '            if fd.name == na.name:\n              found = true\n              if fd.isPrivate and tc.curFile != fd.ownerFile:\n                cfail("TypeError", "Field \'" & na.name & "\' is private", e.line, tc.curFile)\n              let vt = tc.checkExpr(na.val)\n')

p.edit('src/11_typechecker_stmt.nim', 'module export collection helpers',
    'proc checkStmtInner(tc: TypeChecker, s: Stmt)\n\nproc checkStmt(tc: TypeChecker, s: Stmt) =\n',
    'proc checkStmtInner(tc: TypeChecker, s: Stmt)\n\nproc moduleHasStarExports(stmts: seq[Stmt]): bool =\n  for st in stmts:\n    case st.kind\n    of skGroup:\n      if moduleHasStarExports(st.grpStmts): return true\n    of skVar:\n      for flag in st.varExported:\n        if flag: return true\n    of skProc:\n      if st.procExported: return true\n    of skTypeDecl:\n      if st.tdExported: return true\n      if st.tdBody.kind == tnObject:\n        for flag in st.tdBody.tnCommonExported:\n          if flag: return true\n        for branch in st.tdBody.tnBranches:\n          for flag in branch.fieldsExported:\n            if flag: return true\n    else:\n      discard\n  false\n\nproc shouldExport(tc: TypeChecker, marked: bool): bool {.inline.} =\n  not tc.curModule.hasStarExports or marked\n\nproc markSymbolExported(tc: TypeChecker, name: string, exported: bool) =\n  if tc.curProcId != 0 or tc.scope != tc.globalScope: return\n  if name in tc.scope.syms:\n    var info = tc.scope.syms[name]\n    info.isExported = exported\n    info.ownerFile = tc.curFile\n    tc.scope.syms[name] = info\n    if name in tc.scope.overloads:\n      var overloads = tc.scope.overloads[name]\n      for i in 0 ..< overloads.len:\n        if overloads[i].slot == info.slot:\n          overloads[i].isExported = exported\n          overloads[i].ownerFile = tc.curFile\n      tc.scope.overloads[name] = overloads\n\nproc buildModuleExports(m: ModuleInfo) =\n  let ex = newScope()\n  for name, info in m.scope.syms:\n    if not m.hasStarExports or info.isExported:\n      ex.syms[name] = info\n  for name, items in m.scope.overloads:\n    var visible: seq[SymInfo]\n    for info in items:\n      if not m.hasStarExports or info.isExported:\n        visible.add(info)\n    if visible.len > 0:\n      ex.overloads[name] = visible\n      ex.syms[name] = visible[^1]\n  m.exports = ex\n\nproc checkStmt(tc: TypeChecker, s: Stmt) =\n')

p.edit('src/11_typechecker_stmt.nim', 'pre-scan module exports before type checking',
    '        let subStmts = parseProgram(readFile(absPath), absPath)\n        for st in subStmts: tc.checkStmt(st)\n        s.impCompiled.add((absPath, subStmts))\n',
    '        let subStmts = parseProgram(readFile(absPath), absPath)\n        m.hasStarExports = moduleHasStarExports(subStmts)\n        for st in subStmts: tc.checkStmt(st)\n        m.buildModuleExports()\n        s.impCompiled.add((absPath, subStmts))\n')

p.edit('src/11_typechecker_stmt.nim', 'generic type exports respect star marker',
    '    if s.tdGenericParams.len > 0:\n      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)\n      tc.curModule.genericTypes[s.tdName] = s\n      return\n',
    '    if s.tdGenericParams.len > 0:\n      tc.genericTypes[s.tdName] = s            # instantiated on demand (Box[int] ...)\n      if tc.shouldExport(s.tdExported):\n        tc.curModule.genericTypes[s.tdName] = s\n      return\n')

p.edit('src/11_typechecker_stmt.nim', 'enum members carry export metadata',
    '      for idx, m in et.enumMembers:\n        tc.scope.syms[m] = SymInfo(typ: et, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)\n',
    '      for idx, m in et.enumMembers:\n        tc.scope.syms[m] = SymInfo(typ: et, mutable: false, isGlobal: true, isEnumConst: true,\n                                   slot: idx, isExported: tc.shouldExport(s.tdExported), ownerFile: tc.curFile)\n')

p.edit('src/11_typechecker_stmt.nim', 'common object fields receive visibility metadata',
    '      for cf in s.tdBody.tnCommonFields:\n        if cf.name in seen: cfail("TypeError", "Duplicate field \'" & cf.name & "\'", s.line, tc.curFile)\n        seen[cf.name] = true\n        fields.add(ObjectFieldDef(name: cf.name, typ: tc.resolveType(cf.typ)))\n',
    '      for i, cf in s.tdBody.tnCommonFields:\n        if cf.name in seen: cfail("TypeError", "Duplicate field \'" & cf.name & "\'", s.line, tc.curFile)\n        seen[cf.name] = true\n        let marked = i < s.tdBody.tnCommonExported.len and s.tdBody.tnCommonExported[i]\n        fields.add(ObjectFieldDef(name: cf.name, typ: tc.resolveType(cf.typ),\n                                  isPrivate: tc.curModule.hasStarExports and not marked,\n                                  ownerFile: tc.curFile))\n')

p.edit('src/11_typechecker_stmt.nim', 'case object discriminator private metadata',
    '        fields.add(ObjectFieldDef(name: dName, typ: dType))\n',
    '        fields.add(ObjectFieldDef(name: dName, typ: dType,\n                                  isPrivate: tc.curModule.hasStarExports, ownerFile: tc.curFile))\n')

p.edit('src/11_typechecker_stmt.nim', 'branch object fields receive visibility metadata',
    '          for bf in br.fields:\n            if bf.name in seen:\n              cfail("TypeError", "Duplicate field \'" & bf.name & "\' in object \'" & s.tdName & "\'", s.line, tc.curFile)\n            seen[bf.name] = true\n            fields.add(ObjectFieldDef(name: bf.name, typ: tc.resolveType(bf.typ),\n                                      discField: dName, discTags: br.tags, isElse: br.isElse))\n',
    '          for bi, bf in br.fields:\n            if bf.name in seen:\n              cfail("TypeError", "Duplicate field \'" & bf.name & "\' in object \'" & s.tdName & "\'", s.line, tc.curFile)\n            seen[bf.name] = true\n            let marked = bi < br.fieldsExported.len and br.fieldsExported[bi]\n            fields.add(ObjectFieldDef(name: bf.name, typ: tc.resolveType(bf.typ),\n                                      discField: dName, discTags: br.tags, isElse: br.isElse,\n                                      isPrivate: tc.curModule.hasStarExports and not marked,\n                                      ownerFile: tc.curFile))\n')

p.edit('src/11_typechecker_stmt.nim', 'qualified type table contains only exported types',
    "    if tc.curProcId == 0 and tc.scope == tc.globalScope and '[' notin s.tdName:\n      tc.curModule.types[s.tdName] = tc.types[s.tdName]\n",
    "    if tc.curProcId == 0 and tc.scope == tc.globalScope and '[' notin s.tdName and tc.shouldExport(s.tdExported):\n      tc.curModule.types[s.tdName] = tc.types[s.tdName]\n")

p.edit('src/11_typechecker_stmt.nim', 'tuple destructuring symbols receive private default metadata',
    '        let (isG, sl) = tc.allocVarSlot(nm, it.tupFields[i].typ, not s.varIsLet)\n        s.varIsGlobal.add(isG)\n',
    '        let (isG, sl) = tc.allocVarSlot(nm, it.tupFields[i].typ, not s.varIsLet)\n        tc.markSymbolExported(nm, false)\n        s.varIsGlobal.add(isG)\n')

p.edit('src/11_typechecker_stmt.nim', 'single variable declaration records export metadata',
    '      let (isG, sl) = tc.allocVarSlot(nm, declT, not s.varIsLet)\n      s.varIsGlobal.add(isG)\n',
    '      let (isG, sl) = tc.allocVarSlot(nm, declT, not s.varIsLet)\n      let marked = s.varExported.len > 0 and s.varExported[0]\n      tc.markSymbolExported(nm, tc.shouldExport(marked))\n      s.varIsGlobal.add(isG)\n')

p.edit('src/11_typechecker_stmt.nim', 'generic proc export table respects marker',
    '      if not tc.curModule.isNil:\n        var mList = tc.curModule.genericProcs.getOrDefault(s.procName)\n        mList.add(s)\n        tc.curModule.genericProcs[s.procName] = mList\n',
    '      if not tc.curModule.isNil and tc.shouldExport(s.procExported):\n        var mList = tc.curModule.genericProcs.getOrDefault(s.procName)\n        mList.add(s)\n        tc.curModule.genericProcs[s.procName] = mList\n')

p.edit('src/11_typechecker_stmt.nim', 'regular proc symbol export metadata before converter registration',
    '    let (isG, pSlot) = tc.declareProcSym(s.procName, fnT)\n    s.procIsGlobal = isG\n    s.procSlot = pSlot\n    # INVARIANT: a converter is added to tc.convs only AFTER its body was checked (see the end of this\n',
    '    let (isG, pSlot) = tc.declareProcSym(s.procName, fnT)\n    s.procIsGlobal = isG\n    s.procSlot = pSlot\n    tc.markSymbolExported(s.procName, tc.shouldExport(s.procExported))\n    # INVARIANT: a converter is added to tc.convs only AFTER its body was checked (see the end of this\n')

p.edit('ARCHITECTURE.md', 'bump architecture revision',
    '**Revision 49** (2026-12-04).',
    '**Revision 50** (2026-12-04).')

p.edit('ARCHITECTURE.md', 'record Round 4 implementation in history',
    'rev 49 = modules round 3 `mod-3-qualified-type`: qualified types `mod.T` / `mod.Box[T]`, constructors `mod.Obj(...)`, `of mod.T`, `except mod.Err`, generic instantiation in the home module (04, 07, 08, 10, 11; 19.6); tests n275–n277b (196 tests all green).\n',
    'rev 49 = modules round 3 `mod-3-qualified-type`: qualified types `mod.T` / `mod.Box[T]`, constructors `mod.Obj(...)`, `of mod.T`, `except mod.Err`, generic instantiation in the home module (04, 07, 08, 10, 11; 19.6); tests n275–n277b (196 tests all green);\nrev 50 = modules round 4 `mod-4-export-star`: opt-in strict visibility from `*` declarations, module export scopes for qualified/unqualified symbols, exported type/generic tables, and private object-field checks (04, 07, 08, 10, 11; 19.6); tests n278–n281 added (not yet run by maintainer).\n')

p.edit('ARCHITECTURE.md', 'mark Round 4 delivered in status board',
    '| 4 | `mod-4-export-star` | planned | n278–n281 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md` |',
    '| 4 | `mod-4-export-star` | delivered (rev 50, base `d0c2100`; tests not yet run by maintainer) | n278–n281 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; opt-in strict exports, filtered module scopes/type tables, private object fields |')

p.edit('ARCHITECTURE.md', 'record Round 4 implementation notes and next handoff',
    '* No new `TypeChecker` / `TypeScope` fields, so `TcSnapshot` (21) is unchanged.\n* Next is Round 4 (`mod-4-export-star`): regenerate `interfaces.txt`, then provide `04, 07, 08, 10, 11, ARCHITECTURE.md`.\n',
    "* No new `TypeChecker` / `TypeScope` fields, so `TcSnapshot` (21) is unchanged.\n* Round 4 (`mod-4-export-star`) pre-scans a module's top-level AST for any `*` marker before type-checking it; this is necessary because a later marker makes earlier unmarked declarations private too. `ModuleInfo.exports` filters both symbol and overload tables; `ModuleInfo.types`, `genericTypes`, and `genericProcs` hold only exported qualified entries in strict modules. Local module scopes and the checker's global type registry retain private declarations for the defining module's own checks.\n* Object-field privacy is recorded on `ObjectFieldDef` with the defining file path. Both field reads and named-field construction reject private fields from another file. Discriminator fields are private in strict modules because the current syntax has no export marker on the discriminator declaration.\n* `lookupSym` and `collectProcCandidates` now consult `exportScope()` for unqualified imports; qualified type lookup already uses the module type tables, which Round 4 now filters. The global unqualified type registry remains as noted above and is still a Round 6 concern.\n* Next is Round 5 (`mod-5-import-syntax`): regenerate `interfaces.txt`, then provide `04, 06, 07, 08, 10, 11, ARCHITECTURE.md`.\n")

p.edit('src/08_typechecker_core.nim', 'document filtered module type tables',
    '    types: Table[string, NType]          # types declared by this module (for `mod.T`); tc.types stays global\n    genericTypes: Table[string, Stmt]    # generic types declared by this module; tc.genericTypes stays global\n    genericProcs: Table[string, seq[Stmt]]   # generic procs declared by this module\n',
    '    types: Table[string, NType]          # exported types declared by this module (for `mod.T`); tc.types stays global\n    genericTypes: Table[string, Stmt]    # exported generic types; tc.genericTypes stays global\n    genericProcs: Table[string, seq[Stmt]]   # exported generic procs\n')

p.edit('src/08_typechecker_core.nim', 'clarify qualified type export filtering',
    "# CONTRACT(mod-3->mod-4): qualified type lookup reads the module's own tables; `*` visibility filters here.\n",
    '# CONTRACT(mod-3->mod-4): qualified type lookup reads module tables populated with exported declarations only.\n')

p.new_file('tests/new/lib/mod4_public.nash', 'Round 4 test/helper: tests/new/lib/mod4_public.nash', 'proc publicProc*(x: int): int = x + 1\nproc privateProc(x: int): int = x + 2\n\nvar publicValue* = 40\nvar privateValue = 99\n\ntype\n  PublicRecord* = object\n    id*: int\n    secret: int\n  HiddenRecord = object\n    value: int\n')

p.new_file('tests/new/lib/mod4_legacy.nash', 'Round 4 test/helper: tests/new/lib/mod4_legacy.nash', 'proc legacyProc(x: int): int = x * 2\nvar legacyValue = 17\n\ntype LegacyRecord = object\n  value: int\n')

p.new_file('tests/new/n278_export_star.nash', 'Round 4 test/helper: tests/new/n278_export_star.nash', 'import lib/mod4_public\nimport lib/mod4_legacy\n\necho publicProc(4)\necho publicValue\nlet p: mod4_public.PublicRecord = mod4_public.PublicRecord(id: 7)\necho p.id\n\necho legacyProc(5)\necho legacyValue\nlet old: mod4_legacy.LegacyRecord = mod4_legacy.LegacyRecord(value: 9)\necho old.value\n')

p.new_file('tests/new/n278_export_star.expected', 'Round 4 test/helper: tests/new/n278_export_star.expected', '5\n40\n7\n10\n17\n9\n')

p.new_file('tests/new/n279_private_proc.nash', 'Round 4 test/helper: tests/new/n279_private_proc.nash', "# expect-error: Undeclared identifier 'privateProc'\nimport lib/mod4_public\necho privateProc(1)\n")

p.new_file('tests/new/n279_private_proc.expected', 'Round 4 test/helper: tests/new/n279_private_proc.expected', '')

p.new_file('tests/new/n280_private_var.nash', 'Round 4 test/helper: tests/new/n280_private_var.nash', "# expect-error: Undeclared identifier 'privateValue'\nimport lib/mod4_public\necho privateValue\n")

p.new_file('tests/new/n280_private_var.expected', 'Round 4 test/helper: tests/new/n280_private_var.expected', '')

p.new_file('tests/new/n281_private_field.nash', 'Round 4 test/helper: tests/new/n281_private_field.nash', "# expect-error: Field 'secret' is private\nimport lib/mod4_public\nlet p = mod4_public.PublicRecord(id: 1)\necho p.secret\n")

p.new_file('tests/new/n281_private_field.expected', 'Round 4 test/helper: tests/new/n281_private_field.expected', '')

p.run()
