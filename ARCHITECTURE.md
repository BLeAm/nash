# Nash — Architecture & Collaboration Guide

**Revision 116** (2026-12-12). History: rev 1 = architecture + first collaboration rules; rev 2 = chat-based workflow, tools/, comment conventions; rev 3 = exported keyword/builtin lists, `tools/check_sync.py`, fresh-chat rule, work board;
rev 4 = return-type rule, converter registration order, `;` separator, recursion limit (6.4, 7, 8, 10);
rev 5 = Claude works on the whole code base (R3, 14.2), section 13 refreshed to the real REPL state;
rev 6 = collaboration protocol for several Claude sessions and feature branches (R10, section 14);
rev 7 = sessions are mostly sequential (14.1, 14.10 simplified);
rev 8 = this file is updated by patch (R8, 14.4);
rev 9 = sets and named arguments (6.3, 8, 10, 11, 17), backlog of known looseness (15), test index;
rev 10 = performance round: frame release, compact object fields, UFCS argument cache, live seq loops, callProc frame-first arguments, interned field names (5, 7, 10, 15, 17);
rev 11 = perf round 2 from a real profile: no per-execution copies in `skIf` / `callProc` (17);
rev 12 = untyped lambdas (8, 10, 15, 17);
rev 13 = `mitems`/`mpairs`/`mvalues` (7.3, 8, 15, 17);
rev 14 = command-call syntax (8, 10, 15, 17);
rev 15 = docs only: verified state after revs 12-14 (97 tests);
rev 16 = command call with a parenthesised lambda (`xs.filter (x) => x > 4`, 8), 98 tests;
rev 17 = named arguments for builtins (6.3, 8, 9, 15, 17), tests n130-n135;
rev 18 = `!cmd` Tab completion (13, 15, 17);
rev 19 = complete `:full_help` manual (13, 15);
rev 20 = docs only: verified state after revs 17-19 (104 tests; n76 now expects the unknown-parameter error of a builtin);
rev 21 = single-quoted strings (8, 12, 17), tests n140-n142;
rev 22 = docs only: verified state after rev 21 (107 tests);
rev 23 = regex bytecode VM and pre-filters (2, 12, 17), tests n143-n144;
rev 24 = int literal converts to float (8), command call on any method chain (8), `insert` for seq (11), tests n145-n150;
rev 25 = `/` accepts any int/float mix (8), `insert` on a string variable (6.3, 13), tests n151-n152 (n146 now checks `+`);
rev 26 = statement-list expressions `( stmt; stmt; value )` (6.2, 8, 10, 17), tests n153-n158;
rev 27 = Unicode runes: `Rune` (= string of one code point), `toRunes`/`runes`/`runeLen`/`runeAt`/`runeAtPos`/`runeSubStr`/`Rune(c)`/`isAlpha`…/`validateUtf8`, Unicode `toUpper`/`toLower`/`reversed`, `ord` of a non-ASCII character (9, 17), tests n160-n165;
rev 28 = direct single-buffer JSON encoder (`valToJsonStr`) and single-pass cursor decoder (`parseJsonFast`, `fromJsonFast` in 05/13/14), tests n166-n168;
rev 29 = native date/time: `src/04b_times.nim`, DateTime/Duration/TimeInterval/Timezone/Month/WeekDay + 34 builtins (3, 8, 15, 17), tests n170-n176;
rev 30 = docs only: roadmap of the HTML parser / `HtmlNode` / CSS selector work (18);
rev 31 = HTML round 1: `HtmlNode` type, DOM + lenient parser (03b), accessors (2, 9, 18), tests n180-n184;
rev 32 = docs only: rounds `claude-native-times` and `html-1-dom` confirmed green by the maintainer (144 tests, check_sync in sync: 207 builtins typed, 213 documented rows);
rev 33 = HTML round 2: CSS selector engine `src/03c_css_select.nim`, `select`/`selectFirst`/`matches`/`closest` on an `HtmlNode` (2, 9, 18), tests n190-n199b;
rev 34 = docs only: round `html-2-select` confirmed green by the maintainer (155 tests, check_sync in sync: 211 builtins typed, 217 documented rows);
rev 35 = HTML round 3: node lists (`select`/`selectFirst` accept a `seq[HtmlNode]`, `texts`, `attrValues`, `filterSel`, `notSel`), traversal helpers (`siblings`, `parents`, `nextAll`, `prevAll`, `descendants`, `rootNode`, `indexInParent`), jQuery positional pseudo-classes `:eq :first :last :gt :lt :even :odd` and `:header :input :checked :disabled` (2, 9, 12, 17, 18), tests n210-n218;
rev 36 = docs only: round `html-3-collections` confirmed green by the maintainer (164 tests, check_sync in sync: 222 builtins typed, 228 documented rows);
rev 37 = HTML round 4: DOM mutation and building: `setAttr`, `removeAttr`, `addClass`, `removeClass`, `toggleClass`, `setText`, `setHtml`, `remove` (a node or a `seq[HtmlNode]`), `append`, `prepend`, `before`, `after`, `replaceWith`, `newElement`, `newText`, `cloneNode`, `parseHtmlFragment`, `prettyHtml`; the mutators need a `var` receiver (18), tests n230-n239d;
rev 38 = docs only: round `html-4-mutate` confirmed green by the maintainer (177 tests, check_sync in sync: 240 builtins typed, 246 documented rows);
rev 39 = HTML round 5: polish: the complete HTML 4 named-entity table (binary search), non-allocating attribute/class tests and a per-query sibling index for `:nth-*`/`+`/`~` (03b, 03c), `loadHtml` from an http(s) URL via `curl`, `fromHtmlTable`, `htmlToJson`, the HTML section of the `:full_help` manual (22), the HTML wiring check in `tools/check_sync.py`, tests n250-n256 (not yet run by the maintainer). If you were given an older revision, ask the maintainer for the latest.
rev 40 = docs only: round `html-5-polish` confirmed green by the maintainer (184 tests, check_sync in sync: 242 builtins typed, 248 documented rows);
rev 41 = bug fix: `discard expr` now evaluates `expr` (new AST field `Stmt.discardExpr`; 04, 07, 11, 15), test n260;
rev 42 = docs only: ... confirmed green (185 tests, check_sync in sync: 242 builtins typed, 248 documented rows)
rev 43 = enum members with explicit integer values (`tnCat = 3`): `TypeNode.tnEnumValues`, `NType.enumValues`, `enumOrdinal` / `enumIndexOfOrdinal` (05), `ord` / `int` / JSON integers use the value (04, 05, 07, 11, 13), tests n261-n262 (187 tests green);
rev 44 = docs only: HTML 5 entity names without `;` and `:nth-child(an+b of S)` recorded as deliberately NOT implemented (15, 18.2, 18.6); no source change;
rev 45 = REPL line & block editors track physical wrapped rows across soft-wrapped input lines (with VT100 delayed-wrap resolution) and clip ghost hints to the remaining columns of the current row (18, 20, 23; section 13); (187 tests passed - green;in sync: 45 lexer words, 242 builtins typed, 248);
rev 46 = docs only: roadmap and 10-round patch plan for the Nim-grade module / import / namespace / export system (14.9, 15, 19); no source change;
rev 47 = modules round 1 `mod-1-isolation`: every imported file is type-checked in its own `ModuleInfo` scope; `lookupSym` / `collectProcCandidates` search the local scope chain first, then the direct `activeImports`; `TcSnapshot` mirrors `globalScope`, `modules`, `curModule` and the main module's imports (08, 10, 11, 16, 21; 19.6); tests n270–n271 (189 tests green);
rev 48 = modules round 2 `mod-2-qualified-exp`: qualified module access `mod.sym`, `mod.proc(args)`, `mod.generic[T](args)`, `mod.EnumType.member`, and `mod.var` assignment/mutation lowered in place to bound `ekIdent`/`ekCall` nodes (08, 10, 11; 19.6); tests n272–n274 (all green);
rev 49 = modules round 3 `mod-3-qualified-type`: qualified types `mod.T` / `mod.Box[T]`, constructors `mod.Obj(...)`, `of mod.T`, `except mod.Err`, generic instantiation in the home module (04, 07, 08, 10, 11; 19.6); tests n275–n277b (196 tests all green);
rev 50 = modules round 4 `mod-4-export-star`: opt-in strict visibility from `*` declarations, module export scopes for qualified/unqualified symbols, exported type/generic tables, and private object-field checks (04, 07, 08, 10, 11; 19.6); tests n278–n281 added (200 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows);
rev 51 = modules round 5 mod-5-import-syntax: `import M as A`, `import M except a, b`, `from M [as A] import a, b`, `from M [as A] import nil`; `from`/`include`/`export` lexed as `tokImport` (`include`/`export` are a ParseError until mod-7); `ImportItem` + `Stmt.impItems`; filtered and merged `ImportBinding`s (04, 06, 07, 08, 11; 19.6); tests n282–n286 done, (209 tests passed, in sync: 48 lexer words, 242 builtins typed, 248 documented rows).
rev 52 = modules round 6 `mod-6-ambiguity-overloads`: imported procs of one name merge across modules (identity = global slot, equal signatures from two modules are `ambiguous call`), an unqualified value or type that two imports provide is a TypeError `Ambiguous identifier` / `Ambiguous type`, `ModuleInfo.ownTypeNames` (08, 10, 11; 19.6); tests n287–n290b added (215 tests passed, in sync: 48 lexer words, 242 builtins typed, 248 documented rows).
rev 53 = modules round 7 `mod-7-include-export`: `include a, "b/c"` (textual inclusion in the current scope and module, cycle check via `loadingStack`) and `export M [except a, b]` / `export M, N` (re-export of imported modules: `ModuleInfo.reexports` merged into `exports` and the qualified type tables by `buildModuleExports`); both reuse `skImport` + `ImportItem.kind` 4 / 5 (no AST change, `include`/`export` are no longer a ParseError); the VM runs `include` statements in place every time (07, 08, 11, 15; 19.6); tests n291–n294b added (222 passed, green: expected 222 tests, in sync: 48 lexer words, 242 builtins typed, 248 documented rows).
rev 54 = modules round 8 `mod-8-search-paths`: `resolveImportPath` (11) searches the importing file's directory, its `lib/`, the working directory, the `NASH_PATH` entries, then `std/` and `lib/` next to the binary; `./x` / `../x` are strictly relative to the importing file, an absolute path is used as is, `import pkg` finds `pkg/pkg.nash` when `pkg` is a directory, resolved paths are normalised (`..` no longer creates a second `tc.modules` key), `Module not found` lists the searched directories; `include`, `export` and the `*` pre-scan share the resolver (11; 19.4-19.6); tests n295-n297b added (expected: 227 tests = 222 + 5 new, 227 tests passed, green; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows).
rev 55 = modules round 9 `mod-9-repl`: REPL integration of the module system: `alias.<Tab>` completes the exported names of an imported module, `import` / `include` / `from` / `export` complete module files and directories (`completeModuleName`, 19), module aliases and imported names join the identifier completion (19), module aliases are highlighted (17), `?alias` / `?alias.member` inspect a module and its members, `:modules` lists the loaded modules, new `:complete <line>` prints the completions of a line (21, 24), `TcSnapshot` also restores `curModule.reexports`, a failed `:load` rolls the checker back, `from` / `include` / `export` and the two commands join the REPL word lists (16); new runner `tools/run_repl_tests.py` and REPL transcript tests n298-n299 in `tests/repl/` (12, 13, 19.6) (confirmed green in rev 56).
rev 56 = docs only: round `mod-9-repl` confirmed green by the maintainer (228 tests passed, 0 failed, 0 skipped in `run_tests.py`; `tools/run_repl_tests.py`: n298, n299 ok; check_sync in sync: 48 lexer words, 242 builtins typed, 248 documented rows). `run_tests.py` reports 228 = 227 + `tests/repl/_start.nash`: the empty start script of the REPL transcript tests (`nash -i _start.nash`) is run as an ordinary test and passes (`python3 run_tests.py --nash <binary> repl`: 1 passed); the expected count after round 9 is therefore 228.
rev 57 = modules round 10 `mod-10-polish`: the `:full_help` manual (22) describes the module system (manual section 9 rewritten), `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules`, `:complete` and the module limits (manual sections 12-13); `tools/check_sync.py` check 6 (`manual_problems`: 78 columns, numbered headings, placeholders, fences); end-to-end tests n300-n302 (3-level module chains: converters, generic procs, closures, iterators, exceptions, legacy and strict modules); sections 6 (6.3, new 6.5), 8, 12, 13, 15, 17 and 19 (19.2, 19.5, 19.6, Round 10 notes) describe the finished module system (not yet run by the maintainer: expected 231 tests = 228 + 3 new; `check_sync.py` output unchanged: 48 lexer words, 242 builtins typed, 248 documented rows).
rev 58 = docs only: roadmap and 5-round patch plan for native standard-library modules (`import times` / `json` / `html` / `re`: builtins become visible only after an import, qualified `html.parseHtml(..)` and unqualified `parseHtml(..)` both work); no source change (14.9, 15, 17, 20).
rev 59 = docs only: section 19.6 round 10 marked done (231 tests green); maintainer decisions A-E recorded in section 20 (`times`, `json`, `html` require import; `re`, `unicode`, `os`, `osproc`, `sets` remain always-available core; no permanent CLI flag; native wins over local file unless `./name`; `times.now` zero-arg dot call supported); explicit per-round file lists added to 20.4 and 20.6.
rev 60 = native stdlib modules round 1 `mod-import1`: `src/08b_std_modules.nim` (`html`, `times`, `json` builtin tables and lookup helpers), `ModuleInfo.isNative` / `nativeName` (08), native module resolution in `skImport` / `bindImportItem` / `exportModule` (11), qualified native builtin calls `m.fn(...)` (`m.fromJson(s, T)` included) and zero-arg dot calls `times.now` (07, 10), check 7 in `tools/check_sync.py`, tests n310–n315 + n313b (expected: 239 tests = 232 + 7 new; `check_sync.py` in sync).
rev 61 = native stdlib modules round 2 `mod-import2`: the visibility gate (`nativeVisible` / `nativeHint` in 08b, `TypeChecker.strictStd` in 08 and `TcSnapshot` in 21, gate in `checkBuiltinCall` (09) behind the new parameter `viaModule`, `Expr.callStd` / `Expr.fjStd` (04), hints and the `fromJson` gate (10)); OFF by default, switched on by the temporary leading CLI switch `--strict-std` (25, global `gStrictStd` in 08) and, in tests, by a header line `# nash-flags: --strict-std` that `run_tests.py` turns into that switch; tests n316–n325 (+ helper `lib/m322_makenode.nash`); confirmed green by the maintainer (249 tests passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 242 builtins typed, 248 documented rows).
rev 62 = native stdlib modules round 3 `mod-import3`: native types and enum constants: registry `NativeHtmlTypes` / `NativeJsonTypes` / `NativeTimesTypes` (08b); a native `ModuleInfo` carries its `types` and the `times` enum constants, so `html.HtmlNode`, `times.Month`, `times.mJan`, `times.Month.mJan` use the ordinary qualified lookup; unqualified type names and `mJan..dSun` are gated by `requireNativeType` / `checkNativeConst` (08, 08b, 10) under `--strict-std`; tests n326–n335, n326b, n326c, n328b (+ helpers `lib/m333_mk.nash`, `lib/m334_noimport.nash`, `lib/m335_generic.nash`); not yet run by the maintainer (expected: 249 + 13 = 262; `check_sync.py` unchanged).
rev 63 = native stdlib modules round 4 `mod-import4`: REPL and manual: a native module is completed, inspected and listed like a file module (`moduleMemberNames` / `completeModuleName` in 19, `moduleBindingNotes` / `printModulesTable` / `inspectModule` / `inspectModuleMember` in 21); `alias.<Tab>` offers the builtins, types and enum constants of `times` / `json` / `html` from the 08b registry; `import <Tab>` offers `times`, `json`, `html`, `std/...` (not after `include`); `:modules` has native rows with the note `native` and the path `(built in)`; under `--strict-std` the identifier completion hides the native names whose module is not imported (`nativeNameShown`, `nativeTypeShown`, `nativeConstShown`, 19); `ManualSource` (22) sections 9, 12, 13; no change in 16, 17, 24 and `TcSnapshot`; round `mod-import3` confirmed green by the maintainer (262 passed, 0 failed, 0 skipped); the assumptions of round 3 that the maintainer has not confirmed are recorded in 20.2 item 6; tests n336–n337 in `tests/repl/` plus n337b, the strict-mode completion (a `.repl` file may carry the header line `# nash-flags: --strict-std` among its first 5 lines, which `tools/run_repl_tests.py` turns into a leading switch of the binary and removes from the input); not yet run: expected `run_tests.py` unchanged at 262, `tools/run_repl_tests.py`: n298, n299, n336, n337, n337b ok; `check_sync.py` unchanged.
rev 64 = native stdlib modules round 5 `mod-import5`: `import times` / `json` / `html` is required everywhere, `--strict-std` and `# nash-flags:` are removed, `export` of a native module forwards its names through the gate (also through a chain and `from lib import name`), tests migrated, n338, n338b, n339 added (not yet run).
rev 65 = docs only (`mod-import5-docs`): manual (22) and section 20 describe the permanent gate; round 5 confirmed green.
rev 66 = `mod-import6-inspect`: `?name` of a `times` / `json` / `html` name that is not imported also prints which import it needs (21); REPL tests n340, n340b (not yet run).
rev 67 = `mod-import7-cleanup`: `from M import <Tab>` completes native and already loaded modules (19); `TypeChecker.strictStd` removed (08, 08b, 19, 21); work board and verified state updated; REPL tests n341, n341b (confirmed green).
rev 68 = `script-paths`: core builtins `getScriptPath()` (main script directory; start directory for REPL / `-e` / stdin; global `nashScriptDir` in 12, set by 25) and `getNashBinPath()` (binary directory); n342, n342b (confirmed green).
rev 69 = `script-lib-path`: core builtin `getScrLibPath()` (directory of the file containing the call; rewritten to a literal by the checker (10), a VM builtin only for file-less code); n343, n343b (not yet run).
rev 70 = `pager-search-parser-fixes`: `:full_help` pager search (`/text`, `?text`, `n`, `N`, Esc clears; `pgStripAnsi`, `pgHighlight`, `pgJump`, `pgReadPattern`, 22); inline `if` expression with an `elif` chain and with `elif` / `else:` on the following lines, at the same indentation or indented (`skipToElifElse`, 07); a command call as the condition of `if` / `elif` / `while` and of the inline `if` (`parseExprOrCommand`, 07); unnamed tuple types `(string, int)`, `tuple[string, int]`, `(name: string, age: int)` (`tupleFieldIsNamed`, `parseTupleFieldList`, 07); `tokenize(src, file, firstLine)` so a parse, type or run time error inside `{expr}` of an interpolated string names the real line (06, 07); `insert` in the string completion list (19) and its `BuiltinDocs` row (16); n344, n344b, n345-n350 (confirmed green: 275 passed, `check_sync` in sync).
rev 71 = `proc-docstring`: doc strings of procs (a plain string literal alone on the first line of a block body, followed by more statements or in a void proc: `Stmt.procDoc`, `NType.procDoc`, `cleanDocString`, 04/07/11); `?name`, `?alias.name` and `:procs` print parameter names, `var`, default values (`ParamDecl.defaultSrc`, `ProcParamType.defaultSrc`, `exprToSrc`) and the doc string for every overload and for generic templates (`procSigStr`, `genericProcSigStr`, `printUserProcOverloads`, 21; 24); manual sections 6 and 12 (22); tests n351 (confirmed green: 276 passed, 0 failed, 0 skipped) and n352 (REPL transcript `tests/repl/n352_inspect_proc_doc.repl`, helper `tests/repl/lib/m352_docs.nash`; not yet run).
rev 72 = `import-inspect-doc`: `?name` of a proc, generic proc or variable that the current module reaches only through an import (`import m`, `from m import x`; not in `globalScope.syms`) prints the same Signature / Docstring blocks as a local proc (`inspectSymbol`, 21: `collectProcCandidates`, `collectModuleGenericProcs`, `lookupSym`); n353 (REPL transcript, helper `tests/repl/lib/m353_imp.nash`;276 passed, 0 failed, 0 skipped;13 REPL test(s), 0 failed ).
rev 73 = `command-call-operands`: Nim's generalized raw string call `mirror"test"` == `mirror(r"test")` (lexer, 06); a command call as the right operand of a binary operator, after a prefix operator and as the iterable of `for` (`if 2 == plusOne 1:`, `echo 1 + plusOne 1`, `if not w.endsWith "x":`, `for m in mirror "ab":`; `isCommandCallStart(inOperand)`, 07); manual (22); n354-n355 (confirmed green: 278 passed, 0 failed, 0 skipped; `check_sync` in sync).
rev 74 = docs only: rev 73 confirmed green by the maintainer, "Last verified state" updated (278 tests; REPL checked by hand: `mirror"test"`, `if "test" == mirror"test": ...`, `for m in mirror "test": ...`, `if 2 == plusOne 1: ...`); no source change.
rev 75 = `command-call-rest`: confirmed green by the maintainer, "Lastest verified state" updated (280 tests; REPL checked by hand) a command call as an argument of `echo` (`echo plusOne 1`; `parseEchoArg`, 07); triple-quoted generalized raw string `f"""text"""` (`readGenRawStr`, 06); the REPL highlighter (17) colours `name"text"` / `name'text'` / `name"""text"""` as one raw-string token; manual (22); n356-n357 (confirmed green; the highlighter has no automatic test: check by hand that `mirror"test"` is one orange token).
rev 76 = `walkfiles-glob`: the builtin `walkFiles` no longer calls Nim's `walkFiles` (OS `glob()`); new pure-Nim engine `src/03d_glob.nim` (`braceExpand`, `globFiles`, `GlobError`, included after 03c) with Bash/Zsh brace expansion (`{a,b}`, nested, `{1..5}`, `{5..1}`, `{01..10..2}`, `{a..e}`), `[..]` sets (`!` / `^`, POSIX classes), extended glob (`?(..)` `*(..)` `+(..)` `@(..)` `!(..)`, always on), globstar `**` and `\` escapes; the files of one expanded pattern are sorted, patterns keep the brace order, duplicates are dropped; a brace expression above 10000 patterns is a `ValueError`; the `walkFiles` branch in 13, the `BuiltinDocs` row (16), `nash.nim` (include), the `:full_help` manual (22: new guide in section 10, limits in 13), section 9, section 17, tests n358-n363 (confirmed green by the maintainer: 286 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 245 builtins typed, 251 documented rows).
rev 77 = docs only: round `walkfiles-glob` (rev 76) confirmed green by the maintainer, "Last verified state" updated (286 tests; `check_sync` in sync); no source change.
rev 78 = `globmatch`: the builtins `globMatch(word, pattern): bool` and `globFilter(words, pattern): seq[string]` (`pattern` is a string or a `seq[string]` = any of them), usable without import; `src/03d_glob.nim` gets the word matcher (`globSegs` split out of `globOne`, `GlobPattern`, `globCompilePattern`, `globCompileCached`, `globMatchWord`), 09 types them, 13 runs them, 16 documents them (`NashBuiltinFuncs` + 2 `BuiltinDocs` rows), 19 offers `globMatch` after a string and `globFilter` after a `seq[string]`, `:full_help` section 10 (22) gets a part 7, tests n364-n368 (confirmed green by the maintainer: 291 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 247 builtins typed, 253 documented rows).
rev 79 = docs only: round `globmatch` (rev 78) confirmed green by the maintainer, "Last verified state" updated (291 tests; `check_sync` in sync); no source change.
rev 80 = `claude-glob-deep`: a path part that is exactly `***` is a globstar that also enters hidden directories and (as the last part) lists hidden files, in `walkFiles`, `globMatch` and `globFilter` (`GlobSeg.deep`, `globStarOk` in `src/03d_glob.nim`; `**` is unchanged and still skips hidden names; before this rev `***` was just `*`); `BuiltinDocs` rows of `walkFiles` / `globMatch` (16), `:full_help` section 10 parts 4, 6, 7 and the limits (22), tests n369-n370 (confirmed green by the maintainer: 293 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 247 builtins typed, 253 documented rows).
rev 81 = docs only: round `claude-glob-deep` (rev 80) confirmed green by the maintainer, "Last verified state" updated (293 tests; `check_sync` in sync); checked by hand (with a `./nash_latest` build) that `walkFiles("/tmp/gt/***")` skips a directory that cannot be read (permission denied) without an error and still lists the other files (Nim's `walkDir` has `checkDir = false`); no source change in this rev.
rev 82 = `claude-glob-skip-unreadable` + `claude-glob-fix-unpack` (confirmed green by the maintainer: 293 passed, 0 failed, 0 skipped): `src/03d_glob.nim` gets `globList(dir)`, which lists a directory once, catches `OSError` and returns an empty (or partial) listing, so `walkFiles` can never fail on an unreadable or vanished directory whatever `walkDir` does; the three `walkDir` loops of `globWalk` use it (the `**` / `***` branch no longer lists a directory twice) and unpack the entries with `for (kind, name) in ...`, because `for kind, name in aSeq` is `pairs` (index, element), which was a compile error in the first version of the patch; `:full_help` section 10 part 6 (22) says that an unreadable directory is skipped; no new test (`chmod 000` has no effect when the tests run as root); `interfaces.txt` lacks the new `globStarOk` / `globList` lines and the `deep` field of `GlobSeg` until the maintainer regenerates it;
rev 83 = `sort-sorted`: the core builtins `sort` (in place) and `sorted` (a new seq) for `seq[T]` and `HashSet[T]`, no import needed; default order for int, float, string, bool, enum and tuples of those, or a compare proc `proc(a: T, b: T): int`; `cmpVals` (05), `sortableType` + typing (09), runtime (13), `BuiltinDocs` rows + `NashBuiltinFuncs` (16), `SeqMethods` / `SetMethods` (19), manual section 7 (22), tests n371-n379 (9 tests, confirmed green in rev 84: `run_tests.py` 293 + 9 = 302 passed; `check_sync.py` expected in sync: 48 lexer words, 247 + 2 = 249 builtins typed, 253 + 2 = 255 documented rows);
rev 84 = docs only: round `sort-sorted` (rev 83) confirmed green by the maintainer (302 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 249 builtins typed, 255 documented rows; `sort` / `sorted` also appear in the REPL completion of seqs and sets), \"Last verified state\" updated; `interfaces.txt` still lacks `cmpVals` (05) and `sortableType` (09) until the maintainer regenerates it; no source change in this rev.
rev 85 = `claude-multi-var`: Nim-style declarations of several names, `var a, b, c: int`, `var a, b, c: int = 0`, `var a, b = 0`, the same with `let` / `const`, with export markers (`var a*, b*: int`) and in the indented `var` block; `parseSingleVar` (07) re-parses the `: type` / `= value` tail once per name and returns one single-name `skVar` per name (several of them as one `skGroup`), so 08-15 are unchanged; manual section 4 (22); tests n390-n395 (confirmed green in rev 86: 308 passed, 0 failed, 0 skipped; `check_sync.py` unchanged).
rev 86 = docs only: round `claude-multi-var` (rev 85) confirmed green by the maintainer (308 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 249 builtins typed, 255 documented rows), "Last verified state", the list of completed language features and the test index (12) updated; no source change.
rev 87 = docs only: roadmap and 4-round patch plan for `byte`/`uint8`, sized integer/float types (`int8..uint64`, `float32..float64`), hex escapes & literal suffixes, binary packing/encoding helpers (`toBytes`, `fromBytes`, `toHex`, `base64*`, `pack*`/`unpack*`), and buffered `FileStream` I/O (14.9, 15, 17, 21); no source change.
rev 88 = binary round 1 `bin-1-types-literals`: `NType.intBits` / `isUnsigned`, the types `byte`/`uint8`/`int8`/`int16`/`uint16`/`int32`/`uint32`/`uint64`/`uint`/`float32` (`int64` = `int`, `float64` = `float`), `sameType` compares the sub-kind (04, 08), `\xHH` string escapes and the literal suffixes `'u8` .. `'f64` (the lexer emits `<type> ( <number> )`, 06), the conversion builtins `byte(x)` .. `float64(x)` (09, 13, 16), int/float literal coercion to a sized type (`litToSized`, 10, 11), arithmetic on sized types wraps around (`wrapSized`, 10), tests n400-n405c (not yet run by the maintainer: expected 308 + 9 = 317 tests; `check_sync.py`: 249 + 12 = 261 builtins typed, 255 + 12 = 267 documented rows, 48 lexer words).
rev 89 = docs only: round `bin-1-types-literals` (rev 88) confirmed green by the maintainer (317 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 261 builtins typed, 267 documented rows), "Last verified state", the work board (14.9), the status board (21.6) and the test index (12) updated; no source change.
rev 90 = binary round 2 `bin-2-bytes-pack`: new pure-Nim engine `src/03e_binary.nim` (hex, Base64, byte swap / rotation, endian pack / unpack; `BinError` carries the Nash exception name), the builtins `toBytes` / `fromBytes` / `toHex` / `fromHex` / `base64Encode` / `base64Decode` / `base64DecodeStr` / `bitnot` / `bswap16|32|64` / `rotl32` / `rotr32` and the 16 `pack*` + 16 `unpack*` (09 types them, 13 runs them, 16 documents them, category `Binary`); `add(seq[T], seq[T])` appends the items, and `add` / `insert` / `contains` / `find` / `count` convert an int literal for a seq of a sized type, `chr` takes any integer type (09, 13); tests n406-n411e (not yet run by the maintainer: expected 317 + 11 = 328 tests; `check_sync.py`: 261 + 45 = 306 builtins typed, 267 + 45 = 312 documented rows, 48 lexer words).
rev 91 = docs only: round `bin-2-bytes-pack` (rev 90) confirmed green by the maintainer (327 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 306 builtins typed, 312 documented rows); the expected count in rev 90 (328) was a miscount: the round adds 10 tests (n406, n407, n408, n409, n410, n411, n411b, n411c, n411d, n411e), so 317 + 10 = 327; "Last verified state", the work board (14.9) and the status board (21.6) updated; no source change.
rev 92 = binary round 3 `bin-3-file-streams`, confirmed green by the maintainer (333 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows): the builtin type `FileStream` (a `tkObject`, `isRef = true`, fields `id` / `path` / `mode` / `closed`; `tFileStream` + `isFileStreamType` in 08, registered in `newTypeChecker`), a handle table in `src/03e_binary.nim` (`BinStream`, `binStreamOpen` / `Get` / `Close` / `Read` / `ReadAll` / `ReadLine` / `Write` / `SetPos` / `Pos` / `Size` / `AtEnd` / `Flush`, plus `binReadFileSlice`), the 16 builtins `readBytes` / `writeBytes` / `appendBytes` / `openStream` / `flush` / `atEnd` / `getPosition` / `setPosition` / `seek` / `streamSize` / `readStreamBytes` / `readStreamStr` / `readStreamLine` / `readStreamAllBytes` / `writeStreamBytes` / `writeStreamStr` (09 types them, 13 runs them via `fileStreamToVal` / `isFileStreamVal`, 16 documents them in the category `File I/O` and lists them in `NashBuiltinFuncs`; `FileStream` is also in `NashBuiltinTypes`), all of them in `impureBuiltins` (10), and `close` now takes a `Process` or a `FileStream` (the existing `of "close"` branch in 09 and 13 and its single `BuiltinDocs` row are extended, so there is no duplicate label); tests n412-n417 (6 tests: 327 + 6 = 333). The first version of the patch aborted its dry run on the `NashBuiltinTypes` anchor of `16` (a raw string ended in `\"` and kept the backslash); the fixed patch is the one that was applied. "Last verified state", the work board (14.9), the test index (12), the known limitations (15), the decision log (17) and the status board (21.6) updated.
rev 93 = binary round 4 `bin-4-repl-manual`: REPL completion, highlighter, `:types` and the `:full_help` manual for the binary work: `FileStreamMethods`, `BinStrMethods`, `BinSeqMethods`, `BinUnpackMethods` and `isByteType` (19), `hlNumSuffixLen` (17: `0xFF'u8` / `1.5'f32` are one number token), `:types` hides the built-in sized types and `FileStream` (24), `ManualSource` sections 1, 3, 4, 7 (new parts `Binary data` and `Files as bytes and FileStream`) and 13 (the stale no-sized-integers limit replaced) (22), `tools/check_sync.py` check 8 (`FileStreamMethods` vs the `FileStream` rows of `BuiltinDocs`), tests n418 (a binary container built, parsed and patched through a `FileStream`), n419 (the cases round 3 left out: `defer: close(s)`, `var s: FileStream = nil`, `Process.close`, missing files), n419b (error: `openStream` in a `func`) and n420 (REPL transcript: `:complete` after a `FileStream`, a `seq[byte]`, a `string`, a `seq[int]`, and `:types`) (not yet run by the maintainer: expected `run_tests.py` 333 + 3 = 336 passed; `tools/run_repl_tests.py` one more test (n420); `check_sync.py` unchanged: 48 lexer words, 322 builtins typed, 328 documented rows).
rev 94 = docs only, `docs-bin4-confirm`: `bin-4-repl-manual` confirmed green by the maintainer (`run_tests.py`: 336 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows; `run_repl_tests.py`: 14 tests, 0 failed, after the test-only fix `bin-4-fix-n420`: the expected file of n420 listed the sorted base64 completions in the wrong order). The two assumptions of rev 93 held (n419b's `openStream` substring, `readBytes` of a missing file raising IOError). Section 21 is finished; no source change.
rev 95 = docs only, `docs-int-wrap`: the maintainer checked in the REPL that plain 64-bit `int` wraps (`9223372036854775807 + 1` is `-9223372036854775808`, no `OverflowDefect`), so `byte` / `int8` wrapping is consistent with `int`; the manual (13), the known limitations (15) and the decision log (17) now say so, and that it differs from Nim's default overflow check. No source change.
rev 96 = `uint64-unsigned`: a uint64 above 2^63-1 behaves as unsigned (04, 05, 06, 10, 13; 15, 17): `Val.vUns` (a flag in the `vkInt` branch, set only by uint64 results) is read by `valToStr` / `writeValJson` / `cmpVals` / `float(x)`; `< <= > >=` on uint64 are rewritten in 10 to a signed compare of `x xor low(int)`; `div` / `mod` / `/` to the internal builtins `u64div` / `u64mod` / `u64float` (13); `uint64(x)` parses strings with `parseBiggestUInt`, converts floats above `high(int)` and sets the flag, `int(x)` clears it; the decimal literal `18446744073709551615'u64` is accepted (above 2^64-1 is a LexerError); tests n421, n421b, n421c (not yet run by the maintainer: expected 336 + 3 = 339 tests; `check_sync.py` unchanged because the internal builtins are not typed in 09).
rev 97 = docs only, `docs-bin-hardening-plan`: review of the binary / sized-integer work against the sources at `95df045` and the plan for three follow-up rounds (A `bin-5-hardening`, B `bin-6-inline-wrap`, C `bin-7a-seq-accessors` + `bin-7b-packed-bytes`) in the new subsection 21.8 (findings, decisions D1-D9, files to send per round, reserved tests, status board); work board 14.9 and decision log 17 updated. The header said revision 95 although rev 96 was already in the history: now 97. No source change.
rev 98 = `bin-5-hardening` (21.8 round A, built from `95df045`, NOT yet run by the maintainer): typed JSON integers are range-checked per sized type and `uint64` reads 0 .. 2^64-1 (05: `jsonIntVal`, `jsonIsIntToken`, `jsonIntKey`), `defaultVal` flags a uint64 (05), `unpackU64LE` / `unpackU64BE` return `uint64` (09, 13), `shr` on a signed sized type is a logical shift of its own width (10), a suffixed literal out of range is a LexerError (06: `litMagnitude`, `suffixedLitFits`, `litNegated`), float -> integer conversions are defined for every input (13: `floatToIntSlot`), `toHex(x)` of a sized int takes its width from the static type (10); `BuiltinDocs` (16), manual (22), 15, 17, 21.8 updated; tests n422-n428 (not yet run).
rev 99 = `bin-6a-bench-baseline` (21.8 round B, step 1 of 2, base `988d8f5`): round A (rev 98, with the tests of rev 96) confirmed green by the maintainer (357 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); added `tests/bench/`, `tools/run_bench.py`, the reference test n430; `run_tests.py` skips `tests/bench/`. No source change.
rev 100 = `bin-6-inline-wrap` (21.8 round B, NOT yet run by the maintainer): sized arithmetic keeps its `ekUnary` / `ekBinary` node with `Expr.wrapBits` / `wrapUns` (04), `wrapSized` (10) sets them, `evalWrapped` (14) applies the wrap; no behaviour change; tests n430b, n430c.
rev 101 = docs only, `docs-bin6-confirm`: `bin-6-inline-wrap` (rev 100) confirmed green by the maintainer (360 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows), benchmark recorded in 21.8.4. No source change.
rev 102 = `bin-6c-recheck-lowered` (NOT yet run by the maintainer): `Expr.lowered` (04) stops checkExpr (10) from checking a rewritten node twice; fixes `s[int(x shr 1)] += 1` with `x: int8` (TypeError, confirmed by the maintainer) and the same pattern for uint64 `<` `<=` `>` `>=` `div` `mod` `/` and the time operators (found by reading); test n431.
rev 103 = `bin-7a-seq-accessors` (21.8 round C1, NOT yet run by the maintainer): rev 102 confirmed green by the maintainer (361 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); `SeqRef.data` is now reached only through the accessors of 05 (templates `sq*`, iterator `sqItems`, `newSeqVal`, `sqBytes`, `sqSliceVal`, `sqConcatVal`) in 05, 13, 14, 15, 17; no behaviour change; `-d:nashSizeofVal` prints `sizeof(Val)`; memory baseline in 21.8.5; test n440.
rev 104 = `bin-7b-packed-bytes` (21.8 round C2, NOT yet run by the maintainer): rev 103 (C1) confirmed green by the maintainer (362 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); `SeqRef` gets a packed mode (`isPacked`, `buf: string`; D8, invariants I1-I5): `seq[byte]` values made by `bytesToVal` (so `toBytes`, `readBytes`, `readStreamBytes`, `readStreamAllBytes`, `fromHex`, `base64Decode`, `pack*`), by `defaultVal` and by a `seq[byte]` literal keep one byte per element; every other producer (`map`, `filter`, typed JSON, ...) still builds an ordinary seq and is only slower, never different; the `sq*` accessors of C1 are procs now (not templates), `sqItems` is replaced by the template `sqEach`, new `sqCopyElems`, `sqAppend`, `sqUnpack`, `sqPackable`, `sqIsPacked`, `newBytesVal`, `newBytesFromVals`, `isBytesSeqType`, `sqConcatRaw` (05); `valToBytes` copies the buffer; tests n441-n444 (expected 366 = 362 + 4); the memory result is measured by the maintainer (`mem_after.txt`, 21.8.5).
rev 105 = docs and one test, `docs-bin7b-confirm`: `bin-7b-packed-bytes` (rev 104) confirmed green by the maintainer (366 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); memory after C2 recorded in 21.8.5; test n445 (not yet run). No source change.
rev 106 = docs only, `docs-bin-branch-status`: n445 confirmed green by the maintainer (367 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); the plan of 21.8 is complete; pre-merge checklist in 21.8.7. No source change.
rev 107 = `manual-packed-bytes` ((368 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows): manual (22) no longer says that sized arithmetic costs an extra call or that every `seq[byte]` costs one value per byte; test n446, from a REPL check by the maintainer (`map` over a seq that the callback grows).
rev 108 = `bin-7c-bytes-sink` (NOT yet run by the maintainer): `bytesToVal` (13) takes its string as `sink string`; before, the non-`sink` parameter made `newBytesVal` copy the bytes that `readBytes` had just read, so the peak held the data twice (measured on a 200 MB string in a stand-alone Nim 2.4.3 program: 392160 KB with the plain parameter, 196960 KB with `sink`); no behaviour change, no new test; expected `mem_after` for the 10 MB script: about 14 MB instead of 24360 KB (not measured).
rev 109 = docs only, `docs-bin7c-confirm`: `bin-7c-bytes-sink` (rev 108) confirmed green by the maintainer (368 passed, 0 failed, 0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); the 10 MB `readBytes` script now needs a maximum RSS of 14024 KB (see 21.8.5). No source change.
rev 110 = `import-symlink` (`run_tests.py`: 368 passed, 0 failed, 0 skipped; symlink tests and `check_sync.py` not yet reported): `import` / `include` search next to the real file when the script or module was reached through a symbolic link; one file is one module however it is linked (19.4); `tools/run_symlink_tests.py`.
rev 111 = docs only, `docs-import-symlink-manual`: the manual (22, sections 9 and 13) describes imports through symbolic links. No behaviour change.
rev 112 = docs only, `docs-import-symlink-confirm`: `import-symlink` (rev 110) confirmed green by the maintainer (`run_tests.py`: 368 passed, 0 failed, 0 skipped; `run_symlink_tests.py`: 5 ok; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows). No source change.
rev 113 = docs only, `docs-break-when-plan`: roadmap and 2-round patch plan (new section 22, work board 14.9) for the Nimony-style unnamed `break` (it leaves the innermost loop only; leaving a `block` needs `break <name>`) and for the special form `when isMainModule:`; new helper `tools/scan_break_in_block.py` (lists the scripts whose behaviour the `break` change alters); nothing compiled or run, no source change.
rev 114 = `break-1-loop-only` (section 22 round 1, NOT yet run by the maintainer; answers Q1-Q5 = the defaults): an unlabelled `break` leaves the innermost loop only; `skBlock` (15) and `ekBlock` (14) stop only a `break` whose label equals their own name; the checker (11) rejects an unlabelled `break` without a loop (``break` without a label only leaves a loop; ...`` when a block is around, `'break' only allowed inside a loop` otherwise) and one that would leave a block expression; a proc / lambda body starts with `loopDepth` / `blockDepth` / `blockLabels` cleared (11, 10); tests n450-n457b (13 tests: expected 368 + 13 = 381 passed).
rev 115 = `when-1-main-module` (section 22 round 2, NOT yet run by the maintainer; the pack was base `9c80e06` with round 1 (rev 114) applied, round 1 itself is not confirmed green yet): the special form `when isMainModule:` (the exact tokens `when` `isMainModule` `:` at the start of a statement; any other use of `when` is unchanged): the parser (07) builds an `skGroup` flagged `Stmt.whenMain` (04), `checkStmtInner` (11) empties it unless `tc.curModule.isMain` (new `ModuleInfo.isMain` flag, 08, set by `newTypeChecker` on the root module that every start mode uses, so 16 / 21 / 24 / 25 and `TcSnapshot` are unchanged), the `*` pre-scan of an imported module skips the body (11), the VM is unchanged; manual sections 9 and 13 (22); sections 6.5, 8, 12, 14.9, 15, 17, 22 describe it; tests n460-n465 (8 tests incl. n461b, n462b: expected 381 + 8 = 389 passed) and the REPL transcript n470 (not counted by `run_tests.py`).
rev 116 = docs only, `docs-when-confirm`: rounds `break-1-loop-only` (rev 114) and `when-1-main-module` (rev 115) confirmed green by the maintainer in one run (`run_tests.py`: 389 passed, 0 failed, 0 skipped = 368 + 13 + 8, as expected; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); "Last verified state", the test index (12), the work board (14.9), 22.7 and 22.9 updated; section 22 is finished. `tools/run_repl_tests.py` (n470) was not part of the report. No source change.
> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
> (Gemini or others only if the maintainer brings them back).
> Work happens in **chat conversations**: the assistants cannot run code, see the repository, or run git;
> the maintainer applies changes, builds, tests and merges. Read sections 0 and 14 before proposing code.
> Keep this file up to date (rule R8).

Last verified state (rev 116, reported by the maintainer; `python3 tools/run_symlink_tests.py` 5 ok at rev 112): `python3 run_tests.py --nash <binary>` reports 389 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 322 builtins typed, 328 documented rows); `python3 tools/run_repl_tests.py` was last reported at rev 93 (14 tests, 0 failed, n420 included).
Language features completed so far: bitwise operators, hex/bin/oct literals, `case`/`if`/`try` as values
and implicit proc results, exceptions with a type hierarchy, iterators/`yield`, full `for`, proc overloading,
`func`, `converter`, operator overloading and custom operators, user-defined generics, named arguments for procs, sets (`HashSet[T]`),
untyped lambdas, `mitems`/`mpairs`/`mvalues`, command-call syntax (`foo a, b`), multi-name declarations (`var a, b: int`), unnamed `break` that leaves loops only, `when isMainModule:`.

---

## 0. Rules for AI assistants (read first)

**R1. Tests are the contract — and only the maintainer can run them.** Never claim that tests pass
unless the maintainer pasted the result. Deliver the change together with its tests and the pre-flight checklist
(14.6). The pasted output of `python3 run_tests.py --nash <binary>` is the only source of truth. Never edit
`.golden` / `.expected` files to make a failing test pass unless the *intended behaviour* changed and the
maintainer approved it.

**R2. Add a test for every change.** New behaviour → a `tests/new/nXX_*.nash` file with a hand-computed
`.expected` file (or a `# expect-error: <text>` header for compile/runtime errors). Bug fix → a test that
fails before and passes after.

**R3. The whole code base is in scope.** Claude reads, fixes and extends any file (language core, REPL, libraries,
CLI, tests, docs) when the task needs it; there is no area boundary. Keep every change focused on the task (R4) and
list the files touched in the hand-off note. Files marked as *hotspots* in 14.2 must not be edited by two
in-flight tasks at once.

**R4. No drive-by refactors.** Do not rename, reorder, reformat, or "clean up" code you were not asked to
change. Several designs here look odd on purpose (section 10). If something looks wrong, report it instead of
rewriting it.

**R5. Never remove a feature or change documented behaviour silently.** If a change alters existing
behaviour, list it explicitly under "Behaviour changes" in your hand-off note.

**R6. Deliver changes as patch scripts.** Use `tools/patch_engine.py` (template: `tools/patch_template.py`):
small anchor-based edits that apply all-or-nothing, with `--dry-run` and `--revert`. Do not send line-number
based diffs from chat (they drift). For a brand-new file, use `new_file(...)` or send the whole file.

**R7. Do not invent APIs.** All procs/fields mentioned here exist; if you need information that is not in
this file, ask the maintainer to paste the relevant source file instead of guessing.

**R8. Keep docs in sync.** If you change an invariant, a cross-file contract, or add a keyword/AST field that
other code depends on, update the relevant section of this file in the same change. Do it with a patch (`p.edit("ARCHITECTURE.md", ...)`),
never by sending the whole file (14.4).

**R9. Compile-risk awareness.** The code base is one compilation unit built from `include`d files (section 3).
Nim `case` statements without `else` over enums fail to compile when you add an enum member. Prefer a new
flag/field over a new enum member (section 10).

**R10. State your base.** Every task starts from a snapshot of the sources; the maintainer tells you the
branch and its git short hash (the first line of a `tools/pack.py` file shows the hash). Mention it in your hand-off. If the sources you
see contradict this document or your earlier work, stop and ask — do not patch against guesses.

**R11. Use the comment conventions** of 14.7 when you leave information for another session or for a future
reader; do not leave chatty or stale comments.

---

## 1. What Nash is

Nash is a scripting interpreter whose language is meant to be **as close to Nim as possible**, written in Nim.
It has:

* a script runner (`nash file.nash`, `nash -e 'echo 1'`, `--check`),
* an IPython-style interactive REPL (history, syntax highlighting, completion, multi-line blocks, `:help`),
* static type checking with inference, then a tree-walking VM over the annotated AST,
* shell integration (`$"cmd"`, `$$"cmd"`, `!cmd`), regex, processes, JSON, file/OS helpers.

Design goals: Nim-compatible syntax and semantics where possible; faster than NimScript/Python for typical
scripts; **value semantics** for seq/Table/tuple/object (copy on assignment) with an opt-in way to get
reference semantics (`ref object`, `newRef`); no feature removed when fixing bugs.

Build (Nim 2):

```
nim c -d:release -o:<writable output path> nash.nim
```

---

## 2. Repository layout

```
nash.nim                      # only `include`s the files below, in order
src/01_diagnostics.nim        # NashCompileError / NashRuntimeError, cfail / rfail
src/02_regex_engine.nim       # PCRE-flavoured regex engine (AST -> flat bytecode VM + pre-filters)
src/03_process_handles.nim    # background processes / pipes           (not reviewed in detail)
src/03b_html_dom.nim          # HtmlNode DOM + lenient HTML parser + serialiser (pure Nim, section 18)
src/03c_css_select.nim        # CSS selector compiler + matcher for HtmlNode (pure Nim, section 18)
src/03d_glob.nim              # glob engine of walkFiles / globMatch / globFilter: brace expansion, extglob, ** (pure Nim, section 9)
src/03e_binary.nim            # hex, Base64, byte order, endian pack / unpack, FileStream handle table (pure Nim, section 21)
src/04_types_ast.nim          # NType, TypeNode, Expr, Stmt, Val        — the shared vocabulary
src/04b_times.nim             # native date/time: types, calendar algorithms, builtin runtime (DateTime, Duration, ...)
src/05_values_json.nim        # value helpers, valToStr, cloning, JSON
src/06_lexer.nim              # tokenizer
src/07_parser.nim             # parser (tokens -> AST)
src/08_typechecker_core.nim   # TypeChecker object, scopes, resolveType, sameType
src/09_typechecker_builtins.nim  # type signatures of builtin functions (checkBuiltinCall)
src/10_typechecker_expr.nim   # checkExpr + call/overload/generic/converter machinery
src/11_typechecker_stmt.nim   # checkStmt (statements, proc/type declarations)
src/12_vm_core.nim            # VM object, frames, callProc, exceptions-as-values
src/13_vm_builtins.nim        # evalBuiltin: runtime of builtin functions
src/14_vm_eval.nim            # evalExpr
src/15_vm_exec.nim            # execStmt, iterators (runIterator), try/except
src/16_runner_docs.nim        # runInto / runScript / checkScript, reportError, BuiltinDocs table
src/17_repl_highlight.nim     # syntax highlighting + value colouring   (REPL)
src/18_terminal_raw.nim       # raw terminal + key events               (REPL)
src/19_completion.nim         # Tab completion                          (REPL)
src/20_line_editor.nim        # line editor, history, ghost text, menu  (REPL)
src/21_repl_engine.nim        # REPL evaluation, TcSnapshot/rollback    (REPL)
src/22_pager_manual.nim       # pager and :full_help manual             (REPL)
src/23_block_editor.nim       # multi-line block editor                 (REPL)
src/24_repl_loop.nim          # main REPL loop                          (REPL)
src/25_cli_main.nim           # command line entry point
interfaces.txt                # proc signatures of every file (regenerate after API changes)
tests/baseline/               # regression snapshots (.golden, recorded from the pre-change binary)
tests/new/                    # feature tests (.expected or `# expect-error:` header)
run_tests.py                  # test runner
tools/patch_engine.py         # shared patch engine (all patch scripts use it)
tools/patch_template.py       # template for a patch script
tools/pack.py                 # packs source files into one pasteable file (with commit hash header)
tools/check_sync.py           # checks lexer keywords vs nashKeywordList, builtins vs BuiltinDocs, duplicate labels
ARCHITECTURE.md               # this file
```

---

## 3. Compilation model

`nash.nim` textually `include`s `src/01 … 25` in numeric order. Consequences:

* Everything lives in **one namespace**; there is no `import` between the parts. A proc must be defined
  before use or **forward-declared**. Existing forward declarations: `resolveType`, `instantiateGenericType`
  (in 08), `checkExpr`/`checkStmt` (08), `evalExpr`/`execStmt` (12).
* File order is a dependency order. Typechecker files (08–11) come before the VM (12–15), so VM code can call
  typechecker helpers but not the reverse.
* Adding a proc that an earlier file needs means moving it earlier or adding a forward declaration.

---

## 4. Pipeline

```
source text
  └─ tokenize()            06  → seq[Token]            (kind, lexeme, line)
  └─ parseProgram()        07  → seq[Stmt]             (syntax only)
  └─ tc.checkStmt(st)      08–11  annotates the AST IN PLACE: types, resolved slots, fast operators,
                                  call targets, rewritten nodes (UFCS, operators, converters, tail returns)
  └─ vm.syncWithTypeChecker(tc)   12   copies type tables into the VM
  └─ vm.execTop(stmts)     16/15  executes the annotated AST
```

`runInto(tc, vm, src, path)` (16) = parse, check **all** statements, sync, execute. Imports re-enter this
pipeline for the module file. The REPL (21) checks and executes one input at a time and uses `TcSnapshot`
(`snapshot`/`restore`) to roll back the type checker when a line fails.

Errors: compile-time `cfail(kind, msg, line, file)` raises `NashCompileError`; runtime
`rfail(msg, line = 0, exc = "")` raises `NashRuntimeError` (carries `excType`, `bareMsg`). Both are
`CatchableError`s; `reportError` (16) prints them.

---

## 5. Core data structures (04, 05)

* `NType` (variant on `kind: tkInt, tkFloat, tkStr, tkBool, tkSeq, tkTable, tkTuple, tkObject, tkEnum, tkProc,
  tkJson, tkAny, tkNil, tkVoid …`). Objects are **nominal** (`sameType` compares `objName` and `isRef`);
  `tkAny` matches everything. `tkObject` has `objFields`, `objParent` (inheritance), `objGenName/objGenArgs`
  (generic instantiation). `tkProc` has `procParams`, `procRet`, `procIsIter`, `procIsPure` (func).
* `TypeNode`: type syntax (`tnNamed` incl. generic args `tnArgs`, `tnSeq`, `tnTable`, `tnTuple`, `tnProc`,
  `tnObject`, `tnEnum`). `tnTuple` is written `tuple[a: int, b: string]`, `tuple[string, int]` or without the keyword `(string, int)` /
  `(a: int, b: string)`; unnamed fields have the name "" and `(T)` is just `T` (`parseTupleFieldList`, 07).
* `Expr` (kind `ek*`) and `Stmt` (kind `sk*`) are `ref object` variants. The typechecker writes results into
  them (`typ`, `vaKind/vaSlot/vaOwnerProc`, `fastOp`, `callUser`, `forSlots`, …).
* `Val` (kind `vk*`): ints/floats/strings/bools plus ref wrappers (`SeqRef`, `TabRef`, `TupRef`, `ObjRef`, …).
  The elements of a `SeqRef` are reached only through the accessors of 05 (`sqLen`, `sqGet`, `sqSet`, `sqEach`, `sqCopyElems`, ...); build a seq value with
  `newSeqVal(items)` (or `newBytesVal(s)` for a `seq[byte]`), never with `SeqRef(data: ...)` (section 10, item 17). A `seq[byte]` may be PACKED (`isPacked`: the bytes
  live in `SeqRef.buf`, `data` is empty); it is a representation, not a type (21.8, D8).
  **Value semantics** are implemented by cloning on assignment/argument passing (`cloneValueSemantics`,
  `cloneFor(expr, val)` in 05/14); reference semantics only through `ref object`/`newRef`.
* Object fields (`ObjRef.fields`) are a `FieldMap` (04): an insertion-ordered list of (name, value) entries with the table-like API
  the code already used (`[]`, `[]=`, `hasKey`, `in`, `del`, `getOrDefault`, `pairs`, `len`) and a linear lookup. It replaced an
  `OrderedTable`, which cost kilobytes per instance. Order = declaration order; case objects add/delete entries when the
  discriminant changes. Create one with `initFieldMap(capacity)`, never with `initOrderedTable`. Entry keys are interned (`internField`, 04): one shared,
  never-freed copy per distinct field name, so an entry holds a pointer instead of its own string; the API still takes/yields `string`,
  `rawPairs`/`findRaw` work on the interned pointers (equality, clone). Every key must come from `internField` (`[]=` does it).
* `Token` (06): `kind`, `lexeme`, `line`. `Parser` (07): `toks`, `pos`, `prevLine`, `file`; helpers `cur`,
  `advance`, `match`, `expect`, `peek`.

---

## 6. Static semantics (08–11)

### 6.1 Scopes, symbols, slots

* `TypeScope { syms, overloads, parent }`. `SymInfo { typ, slot, isGlobal, ownerProcId, mutable, isEnumConst }`.
* `tc.allocVarSlot(name, typ, mutable)` allocates a **global** slot at top level or a **local** slot inside a
  proc and registers the symbol in the current scope.
* Identifier resolution is done once, by `tc.bindIdent(expr, info)` (10): it sets `vaKind`
  (`vaLocal | vaOuterLocal | vaGlobal | vaEnumConst`), `vaSlot`, `vaOwnerProc`, and marks enclosing procs as
  capturing closures (`fnStack[..].usesUp`). The VM never looks names up.
* Procs are **values** stored in slots; executing an `skProc` statement creates a `ProcRef` and stores it
  (`procRegistry[name]` is a legacy fallback for UFCS lookup by name).

### 6.2 In-place AST rewriting (important)

Many features are implemented by **rewriting the node being checked** so the VM needs no special support:

| Feature | Rewrite |
|---|---|
| UFCS `x.f(a)` (user proc) | becomes `f(x, a)` bound to the chosen overload |
| user operator `a + b`, unary, `a[i]`, `$x` | becomes a call node of the proc named `+`, `[]`, `$` … |
| `a != b`, `a > b`, `x in s` | derived from user `==`, `<`, `contains` |
| `a[i] = v`, `a op= b` on user types | statement becomes a call of `[]=` / `op=`, or `a = a op b` |
| converter | argument/initialiser wrapped in a call of the converter (`wrapConversion`) |
| `if/case/try` at the end of a proc | leaf expressions become `return` statements (`convertTailValue`) |
| `for (a, b) in xs` | parser adds hidden `let (a, b) = _for_tN` at the top of the body |
| generic instantiation | statement wrapped in `skGroup [instances…, original]` |

The in-place technique is `e[] = other[]` (whole-object assignment on a `ref` variant). When the new node must
contain the old one, copy it first (`let orig = Expr(); orig[] = e[]`) — otherwise you create a cycle.
Because candidates are tried speculatively (`userProcAccepts`), **argument expressions may be checked several
times**: `checkExpr` must stay idempotent, and rewrites must only happen after a candidate has been *chosen*.

### 6.3 Calls: one funnel

All user-proc calls go through `userProcAccepts(name, args, line[, named])` (10):

1. `collectProcCandidates(name)` — every proc of that name visible in the scope chain
   (`scope.overloads`) plus the procs of the direct imports that pass the import filters (`exportScope`, `importAllows`). A LOCAL proc hides an imported
   one with the same signature; imported procs are de-duplicated by global slot (the same declaration reached twice), not by signature key, so two modules
   exporting one signature tie in `overloadScore` and give `ambiguous call` (19.6, Round 6 notes).
2. generic templates of that name (`tc.genericProcs`) → `inferGenericCall` (type inference + signature).
3. each candidate is tried with `checkProcCallSig` (arity, defaults, argument types, converters); for a call with
   named arguments the arguments are first arranged into that candidate's parameter order (`arrangeNamedArgs`).
4. best match by `overloadScore` (exact > `any`/nil, fewer defaults used; generic loses ties); a tie is an error.
5. purity (`func`) and iterator-only-in-`for` checks; then `lastCandInfo` holds the chosen `SymInfo` and `lastCandArgs` its arguments in parameter order.

Callers then call `bindIdent(callee, lastCandInfo)` (a call with named arguments first takes
`e.callArgs = lastCandArgs` and clears `e.callNamed`). Builtins are tried **after** user procs
(`checkBuiltinCall` in 09), so user procs shadow builtins of the same name when types fit. A call with named arguments that no user
proc accepts is arranged for the builtin (`arrangeBuiltinNamed`, 10; names/defaults from `nashBuiltinParamInfo`, 16) before `checkBuiltinCall` runs.

### 6.4 Declarations

`skProc` check (11): resolves parameter types, builds `fnT`, registers via `declareProcSym` (new overload, or
replaces an identical signature — REPL redefinition), then checks the body with `curRet`, `curIsIter`,
`curIsFunc` set. Generic procs (`procGenericNames`) are only stored as templates. The value of the body must
fit the declared return type: an implicit last expression (or the value leaves of a trailing complete `if` /
exhaustive `case` / `try`, see `tailMismatch` in 10) of any other non-void type is a `TypeError`
("Return type mismatch"); a void last expression is allowed when `result` was assigned earlier. A converter is
added to `tc.convs` only after its body has been checked (section 10, item 10). `skTypeDecl` handles enum /
object (with `object of Parent`, inherited fields flattened) / aliases; generic types are stored as templates.
Enum members may carry explicit integer values (`tnCat = 3`; later members continue from the previous value, values
must ascend, checked in the parser): `TypeNode.tnEnumValues` -> `NType.enumValues` (empty = ordinal is the index).
`var` / `let` / `const` may declare several names at once (`var a, b: int = 0`, `let x, y = f()`): the parser (07) turns
that into one single-name `skVar` per name (a `skGroup` when there are several), re-parsing the type and the value for
every name, so each name has its own AST and the value is evaluated once per name (as in Nim). `skVar` with
`varNames.len > 1` therefore still means only tuple unpacking `var (a, b) = t`.
`Val.vEnumOrd` always stays the member *index*; only `ord`, `int` and JSON integers use `enumOrdinal` / `enumIndexOfOrdinal` (05).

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
  and `tc.loadingStack`. Symbolic links are followed (19.4).
* `when isMainModule:` (section 22) is parsed as an `skGroup` flagged `Stmt.whenMain`; `checkStmtInner` (11) empties it in every module whose `ModuleInfo.isMain` is false
  (only the root module made by `newTypeChecker` is main), so an imported module never checks or runs the body, and `include` follows the includer (it keeps `tc.curModule`).
* Still global (known gap, 15): `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`. A new per-module field of `TypeChecker` / `TypeScope` must be
  mirrored in `TcSnapshot` (21, section 13).

---

## 7. Runtime (12–15)

* `VM`: register file `vm.regs` with frame base `fp` and stack pointer `vm.sp`; `vm.frames`
  (`ActiveFrame`, used for closure capture); `vm.types`; `vm.excStack`; `vm.yieldStack`; `vm.lastTail`.
* `callProc` (12) reserves the callee frame at `vm.sp` first, then evaluates each argument in the caller
  frame straight into it (a nested call inside an argument builds its frame above the reserved one, so no temporary argument list is
  needed), runs the body, writes back `var` parameters. Before building a frame it calls
  `checkStackDepth` (12): Nash recursion uses the native Nim stack, so once the measured stack use exceeds
  `maxNativeStackBytes` (6 MB, assuming an 8 MB main-thread stack) it raises the catchable runtime error
  `ResourceExhaustedError` ("recursion too deep") instead of crashing with SIGSEGV.
* `evalExpr` (14) switches on `Expr.kind`; binary operators use precomputed `FastBinOp` (`fbo*`) chosen by the
  typechecker, falling back to string dispatch (`fboGeneric`). A method-style call `x.f(a)` that stays an `ekDot` call (builtins) keeps its
  receiver-first argument list in `Expr.callUfcsArgs`, built on first execution (the AST is immutable after checking).
* `execStmt` (15) returns an `ExecSig` (`sigNone | sigBreak | sigContinue | sigReturn`, with `label`, value).
  Loops, blocks, `try` propagate non-`sigNone` signals. `for x in <seq>` walks the live seq by index with the length
  fixed at loop start (no copy; items appended by the body are not visited); tables are still iterated over a snapshot of their entries.
* Builtins: typed in 09 (`checkBuiltinCall`), executed in 13 (`evalBuiltin`, a big `case name`).

### 7.1 Exceptions

Nash exceptions are `Val` objects whose type derives from `Exception` (types registered lazily by
`ensureExcTypes`, called at the top of `checkStmt`). A raised exception travels as the Nim exception
`NashThrown{val}`. `rfail` errors carry an `excType` name (`DivByZeroDefect`, `IndexDefect`, `KeyError`,
`ValueError`, `IOError`, …). `excToVal` converts any caught Nim exception to a Nash exception object;
`excMatches` walks `objParent` links; `runExceptBody` binds the variable and keeps `vm.excStack` (for bare
`raise` and `getCurrentException*`). Legacy forms are preserved: `raise "msg"` raises `CatchableError`, and
`except e:` (lowercase, no type) binds `e` as the message **string**.

### 7.2 Iterators (inline, Nim-style)

`iterator f(...)` is a proc with `procIsIter`; `yield v` is an `skReturn` with `retIsYield`.
`for x in f(args)` calls `runIterator`: the iterator body runs in its own frame and each `yield` runs the loop
body **in the caller's frame** through `vm.yieldStack` (`YieldCtx`). `break/return/labelled break` in the loop
body are stored in `YieldCtx.outSig` and unwind the iterator body (so `finally` blocks run). While the loop body
runs, the iterator's own context is popped, so a `yield` inside it belongs to the enclosing iterator.

---

### 7.3 Mutable iteration (`mitems` / `mpairs` / `mvalues`)

There are no `var` references, so mutable iteration is a copy-back loop: the checker (11) lowers `for x in mitems(xs)` (also
`xs.mitems`, `xs.mitems()`) to `Stmt.forMut` (1 `mitems`, 2 `mpairs`, 3 `mvalues`) + the plain container expression and allocates the
LAST loop variable as mutable. `execMutFor` (15) stores it into the container after every iteration, in a `finally`, so a `break`,
`return`, `continue` or an exception keeps the changes made so far. The container must satisfy `isMutableLVal` (a `var`, a `var`
parameter, a field or element of one). A seq is walked live (length fixed at loop start), a Table over a snapshot of its keys.
A user proc named `mitems`/`mpairs`/`mvalues` takes precedence. Outside a `for` the names are a TypeError (09).

## 8. Feature notes

* **Lexer tricks (06):** `iterator`, `func`, `converter` are lexed as `tokProc`; `yield` as `tokReturn`; the
  parser tells them apart by `lexeme`. `xor shl shr ashr` are `tokOp` words. Backticks make identifiers
  (`` `+` ``, `` `[]=` ``). Operator characters are lexed as maximal runs only when the run is a *custom*
  operator (`isCustomOpRun`); `*-`, `=-`, `==&`, `=@`, `=$` keep the old splitting so `a*-1`, `x=-1`,
  `x=@[..]` and `y=$"cmd"` still work. `!cmd` at statement level is a shell escape. `'...'` is a string like `"..."` (same escapes, `readEscapedStr(.., q)`), also `&'..'`, `r'..'`,
  `re'..'`; there is no char type, so `'a'` is the string "a" and `'''` is no longer a char literal. `$'..'` is NOT a shell string. A name DIRECTLY followed by a quote (no whitespace) is Nim's generalized raw string call (rev 73): `f"x"` / `f'x'` is lexed as the tokens `f ( "x" )` with the argument read by `readRawStr` (no escapes, a doubled quote is one quote), like `re"..."`; `f"""x"""` is a triple-quoted raw string (rev 75, `readGenRawStr`, 06: a newline right after the opening quotes is dropped, the last three quotes of a run close it, so `f""""x""""` holds `"x"`); a plain `r"""..."""` is NOT changed (still `readRawStr`); the highlighter (17) treats the whole `name"..."` as one token; `f "x"` (with a space) stays a command call with an ordinary string. `;` outside brackets
  is lexed exactly like a line break (`echo 1; echo 2`), so after an inline body (`if c: a; b`) `b` belongs
  to the enclosing block, unlike Nim; `;` inside `[]`/`{}` is still a lexer error (inside `()` it separates the statements of a statement-list expression, below). A one-line proc body
  (`proc f() = echo 1`) is parsed with `parseStmt`, so it may be any single statement.
* **Operator precedence (07):** `customOpPrec` decides by first character: `$ ^`=8, `* / %`=7, `+ - ~ |`=6,
  `&`=5, `= < >`=3, `@ ?`=1; operators ending in `=` are assignment-like (1). Nash's own levels: `or xor`=1,
  `and`=2, comparison/`in`/`of`=3, `..`=4, `&`=5, `+ -`=6, `* / div mod shl shr ashr`=7.
* **Integers:** only 64-bit `int`; `shl`/`shr` logical, `ashr` arithmetic, counts ≥ 64 saturate.
* **Int literal → float:** as in Nim, an int LITERAL converts where a float is expected (`100 / 2 / 2`, `x * 2`, `3 < 3.5`, `t += 1`, also `-3`).
  `intLitToFloat` (10) rewrites the literal node into a float literal in place; `checkExpr` does it for `+ - * / < <= > >= == !=` AFTER `tryUserBinary`
  (user operators still see the written types) and `checkStmt` (11) for `+= -= *=`. A non-literal int never converts for the other operators (`f + n` is a TypeError). `/` is the exception: any mix of int and float is accepted
  and gives a float (`fboDivFloat` converts int operands at run time); two ints give float division, as before.
* **`case`/`if` as values:** `ekBlock` wraps a statement; flagged tail expressions set `vm.lastTail`;
  non-enum `case` used as a value must have `else`.
* **func:** `curIsFunc` + checks in `bindIdent` (no mutable globals/captures), `checkFuncBuiltin`
  (`impureBuiltins` list), calls only to funcs, no `echo`/shell.
* **Generics (monomorphization):** templates in `tc.genericTypes` / `tc.genericProcs`. Instantiating binds the
  parameter names as ordinary type names inside `tc.types` (`bindTypeParams`) and type-checks a **fresh copy**
  of the declaration: types by copying the `Stmt` with a mangled name (`Box[int]`), procs by re-parsing the
  saved token slice (`genericSources`, `reparseGeneric`). Instances are checked in the global context
  (`enterGlobalContext`), declared as normal global procs, queued in `tc.pendingInst`, and the outermost
  `checkStmt` wraps the current top-level statement in an `skGroup` that defines them first.
  Type arguments are inferred by `unifyTypeNode`; explicit ones via `f[int](x)` / `Box[int](...)`.
* **Sets:** `HashSet[T]`, `OrderedSet[T]` and `set[T]` are ONE type: a `tkTable` with `NType.tabIsSet` (the value
  type is `tBool`, unused) at run time a `TabRef` with `isSet`. Elements are the table keys, so everything that
  works on tables (`len`, `in`, `for x in s`, `clear`, `del`, copy on assignment) works on sets; `s[k]` and
  `for k, v in s` are rejected. Element types: int, string, bool, enum, float, tuple (`hash(Val)` covers tuples).
  A set literal is an `ekTableLit` whose `tabPairs[i].v` is nil (`{1, 2}`; `{}` is still an empty Table);
  `initHashSet[T]()` keeps its `ekIndex` callee and is recognised by shape in 10 and 14. The operators
  `+ - * < <= > >=` on two sets are lowered by the type checker to calls of `union`, `difference`,
  `intersection`, `isStrictSubset`, `isSubset` (swapped for `>`/`>=`); `==`, `in` need no change. Builtins live in 09/13
  (`incl excl containsOrIncl missingOrExcl card toHashSet toOrderedSet union intersection difference
  symmetricDifference disjoint isSubset isStrictSubset`); `symmetricDifference` has no operator (`-+-` is not lexed
  as one token). `toSeq(s)` (and `items(s)`) return a COPY as a seq: a snapshot, not a view; sets are changed only through
  `incl`/`excl`/`add`/`del`/`pop`/`clear`. `add` = `incl`, `pop` removes the newest element, `map`/`filter`
  return a NEW set, `any`/`all`/`foldl` work on sets (helpers `isSeqLike`/`elemOf` in 08, `elemsOf` in 05).
  Known looseness of sets: see 15.
* **Named arguments:** object construction (`Point(x: 1)`) and proc calls (`f(a, key = value)`, also `x.f(key = v)`, generic procs,
  lambdas with named parameters). The parser puts `name = value` (and `name: value`) into `Expr.callNamed`; the type
  checker (10, `arrangeNamedArgs` + `userProcAccepts`) arranges the arguments per overload candidate into parameter
  order (skipped parameters get the callee's default expression), publishes them in `lastCandArgs` and clears
  `callNamed`, so the VM only ever sees positional calls (it still reads `callNamed` for object construction).
  Builtins: `split(s, sep = ",")`, `xs.add(item = 3)`, `for i in countup(1, 9, step = 2)`. The parameter names and the default texts are
  read from the `sig` text of the builtin's `BuiltinDocs` row (`nashBuiltinParamInfo`, 16; the default text is parsed as a Nash
  expression); `arrangeBuiltinNamed` (10) arranges them like `arrangeNamedArgs`, so 09/13 still see positional calls. Excluded:
  `newException`, `getCurrentException*`, `fromJson`, `initHashSet`/`initOrderedSet`, `mitems`/`mpairs`/`mvalues` (`builtinNoNamed`, 10).
  The parser accepts both `name = value` and `name: value` in every call.
* **Command-call syntax:** `foo a, b` is parsed as `foo(a, b)`; the callee may be a dotted name (`xs.add 5`) and `name = value`
  arguments are accepted (`say "x", level = 2`). It is recognised only (1) at the start of a statement (also an inline body such as
  `if c: foo a`), (2) as the right-hand side of `=`, `var`/`let`, `return`/`yield` and `discard` and (3) as the condition of `if` / `elif` /
  `while` and of the inline `if` expression (`if word.endsWith ".py": a else: b`; `parseExprOrCommand`, 07); (4) (rev 73, as in Nim)
  as the RIGHT operand of a binary operator or the operand of a prefix operator (`2 == plusOne 1`, `echo 1 + plusOne 1`, `not w.endsWith "x"`) and as the
  iterable of `for` (`for m in mirror "ab":`) and as an argument of `echo` (rev 75: `echo plusOne 1`, `echo w.startsWith "a"`; `parseEchoArg`, 07); there the first argument may not start with `[` (so `5 + xs [1]` still indexes) and the arguments run to the
  end of the expression (`1 + foo 2 + 3` is `1 + foo(2 + 3)`); the left operand never becomes a command call (`foo a == b` is `foo(a == b)`); there is no trailing-block form (`foo x:`). `isCommandCallStart`
  needs a dotted name, WHITESPACE (`Token.spBefore`, set by the lexer: whitespace or a line break directly before the token), then a
  token of the same line that can only start an argument: identifier, int/float/string/bool/nil literal, `not`, `@`, `[`, `{`, `$x`
  or a shell literal, or `(` when the matching `)` is followed by `=>` (`xs.filter (x) => x > 4`). Unchanged on purpose: `foo (x)` is an ordinary call already, and `foo -x` / `foo +x` stay binary operators
  (write `foo(-x)`; `add xs, -1` is fine, only the FIRST argument is affected). The argument list ends at the end of the line (no
  continuation after a trailing comma). The node is the same `ekCall` as `foo(a, b)`, so nothing after the parser knows the difference.
  A callee that is not a plain dotted name (`"a.bak".endsWith ".bak"`, `walkDirRec(d).filter (e) => ...`, `xs[0].add 5`) is recognised after the fact:
  `parseExprOrCommand` parses an ordinary expression and, when the result is an `ekDot` and the next token passes `startsCommandArg`, turns it into the
  call (`parseCommandArgs`). For that, the postfix loop of `parsePrimary` does not take a `(` as call arguments when whitespace precedes it and its
  matching `)` is followed by `=>` (`parenIsLambdaHead`).
* **Untyped lambdas:** `(x) => x * 2`, `x => x * 2`, `(a, b) => a + b`, mixed `(acc: int, x) => ...`. The parser leaves
  `ParamDecl.typ` nil for an untyped parameter (`parseParamList(allowUntyped = true)`, arrow lambdas only; `proc(x) = ...` still needs
  types). The type checker never infers parameter types from the body: `hintLambda` / `hintLambdaTypes` (08) store the expected
  parameter types in `Expr.lamHint` BEFORE the lambda is checked, and the `ekLambda` branch of `checkExpr` (10) reads them (error
  "Cannot infer the type of lambda parameter" without a hint). Hint sources: `checkProcCallSig` (every user-proc call, overloads and
  named arguments included), `inferGenericCall` (untyped lambdas are checked AFTER the other arguments bound the type parameters;
  the lambda's type then binds the rest, e.g. `R` of `proc(a: T): R`), builtins `map filter any all foldl` (09), a declared `var`/`let`
  type, an assignment target, `return` and the last expression of a proc body (11). Not hinted (annotate the parameters there): seq/table
  literals, object-construction fields, `case`/`if` branches, lambdas nested as the body of another lambda.
* **Statement-list expressions:** `( stmt; stmt; value )` and the same over several lines (`var a = (` / `var b = 1` / `b + 2` / `)`). The value is the
  last expression and, as in Nim, the parentheses open NO scope: `b` stays visible after the declaration of `a`. Line breaks inside `(` are
  normally dropped, so `tokenize` emits them there as "soft" `tokNewline` tokens (lexeme `s<column of the next line>`, or `s;` for a `;`) and
  `resolveParenBlocks` (06) keeps them, turned into real `tokNewline`/`tokIndent`/`tokDedent` from the columns (an `if` with an indented body
  works inside), only in a `(` that holds statements, and deletes them everywhere else. A `(` holds statements when its first token is one of
  `var let const discard echo while for return break continue raise defer import type`, or when a `;` or a line break between the end of one
  expression and the start of the next stands at its top level; every other `(` (calls, tuples, parameter lists, lambdas) keeps the old token
  stream. The `(` of a statement list gets the lexeme `(;`; `parsePrimary` (07) builds an `ekBlock` with `blkNoScope = true` from `parseStmt`
  calls (`defer` is rejected). The checker (10) skips the scope push and checks it only once; the VM (14) runs it like any block expression.
  Not supported: `;` between parameters (`proc f(a: int; b: int)`), a statement list as the argument list of a call, a tab-indented one
  (columns count spaces), typing a multi-line one in the REPL (21/23 were not checked).
* **Date and time (`04b_times.nim`):** no new `TypeKind`/`ValKind` (R9). `DateTime`, `Duration`, `TimeInterval`, `Timezone` are `tkObject` types with a FIXED field
  layout (the code reads fields by index: DateTime = year, month, monthday, hour, minute, second, nanosecond, weekday, yearday, isDst, utcOffset, zone), `Month`/`WeekDay` are `tkEnum`
  types; all are registered in `newTypeChecker` (08), the enum members as global enum constants. The builtins (`now`, `initDateTime`, `format`, `parse`, ...) are typed in 09 from the
  `tmSigOf` table (type codes in 04b) and run in 13 through `evalTimeBuiltin`; types are compared by pointer identity, so a user type named `DateTime` does not confuse them. The
  operators `+ - * < <= == > >= !=` are lowered in 10 to the internal builtins `timeAdd/timeSub/timeMul/timeNeg/timeLt/timeLe/timeEq` (like the set operators; `>`/`>=` swap, `!=` is `not timeEq`;
  user overloads still win). `valToStr` (05) prints them (ISO 8601; Month/WeekDay print their full name) through `timeObjToStr`/`timeEnumToStr`. Calendar math is our own (proleptic
  Gregorian, any int year, Hinnant's algorithm); Nim's `std/times` supplies only the clock and the UTC offset/DST of the machine's local zone at an instant. A DateTime denotes an instant
  and keeps its zone (UTC, local, or a fixed offset); `dt + Duration` is exact time, `dt + TimeInterval` moves the calendar (months clamp, days keep the wall clock). Deviations from Nim:
  `ord(mMar)` is 2 (use `monthNumber`), `fromUnix` returns a DateTime, `Duration`/`TimeInterval` fields are visible, no named zones, assigning a DateTime field does not refresh the derived fields.
  The algorithms were checked against Python's `datetime` (every day of 0001-9999, ISO weeks, zones, month arithmetic, format round trips); the Nim code itself has not been compiled by its author (R1).
* **Modules (04, 06, 07, 08, 10, 11, 15; design and rounds in 19):** `from`, `include` and `export` are lexed as `tokImport` (the lexeme tells them apart, like
  `func`/`iterator` with `tokProc`) and are listed in `nashKeywordList`. All six forms are ONE statement kind, `skImport`: `ImportItem.kind` is 0 `import M`,
  1 `import M except ...`, 2 `from M import a, b`, 3 `from M import nil`, 4 `include`, 5 `export` (`impRawPaths` stays parallel to `impItems`); the VM executes a
  plain import once and an `include` in place at every execution. `*` after a name is parsed into `varExported` / `procExported` / `tdExported` /
  `tnCommonExported` / `fieldsExported`; export is opt-in per module (one `*` makes the whole module strict, a module without `*` exports everything), so the
  helper modules written before `*` existed keep working. Qualified types are `TypeNode.tnModule`. Behaviour changes to remember when you read an old script:
  before mod-1 all imported names were merged into one scope and the later definition silently won; now an unqualified value or type that two imports provide
  is a TypeError (qualify it, or use `except` / `from ... import`), procs of one name merge into one overload set, and the `lib/` directory next to the
  importing file is searched before the working directory.
* **Doc strings of procs (rev 71, 07 `tokProc` branch).** `proc f(x: int): int =` followed on the next lines by a plain string literal (`"..."`, `'...'`, a triple-quoted string, `r"..."`; NOT `fmt"..."` / `&"..."`, which are `tokFmtStr`, so a `{` inside a plain string means nothing) that is the whole first statement of the block body. It is the doc when more statements follow, or when the proc returns void; with more statements it is removed from `procBody` (nothing runs at call time), as the only statement of a void proc it stays as a no-op (an empty body is never produced). It is NOT a doc when it is the only statement of a value-returning proc (`proc f(): string =` + `"hello"`: the result), or when the body is on the `=` line (`proc f() = "x"`). The text goes through `cleanDocString` (04, like Python's `inspect.cleandoc`: the common indentation of lines 2.. is removed, blank edge lines dropped) into `Stmt.procDoc` and, at declaration, `NType.procDoc` (11). Generic procs keep it on the template `Stmt` (printed from `tc.genericProcs`). `procDoc` and `defaultSrc` are display only: `sameType` / `sigKey` / `$` of a proc type do not look at them (error messages keep the form `proc(string, int): string`). Not done: docs of types, fields, modules and local procs (a local proc has a doc but cannot be reached by `?`).
* **`break` and `block` (rev 114, section 22 round 1).** An unlabelled `break` leaves the innermost loop (`while`, `for`, a loop over an inline iterator, a `mitems` loop) and nothing else: it passes through `block`, `if`, `case`, `try`. To leave a block, name it and write `break <name>`; the name may be used from inside loops nested in the block. A `block` without a name only scopes. An unlabelled `break` that has a block but no loop around it is a TypeError (the message says that a `break` without a label only leaves a loop and that a `block` must be named), as in Nimony; Nim 2.4 leaves the block instead. `continue` always targets the innermost loop. A proc, iterator or lambda body does not inherit the loops and blocks around its declaration. In a block expression only `break <own name>` works and yields the type's default value (n457b).
* **`when isMainModule:` (rev 115, section 22 round 2).** The statement that starts with the tokens `when` `isMainModule` `:` (a block, or one statement after the colon, in any statement position: top level, a block, a proc body, an `if` branch) runs its body only in the program that was started: a script file, `-e` / `-c` code, stdin, `-i script`, every REPL line and the file that `:load` runs (they all use the root module of the checker). In an imported module the body is parsed (a syntax error is still an error) but not checked and not run, so it may use names that only the main program has; an `include`d file belongs to the module that includes it. The body opens no scope: its declarations stay visible after it. `when` is not a keyword (`var when = 1` still works), there is no `elif` / `else`, `isMainModule` is not a value, and a `defer:` inside the body ends with the body (`parseBlock` applies `defer` per block). Tests n460-n465, n470.

---

## 9. Builtins and docs

A builtin lives in three places: type rule in **09** (`checkBuiltinCall`: `reqCount`, `argT`), runtime in **13**
(`evalBuiltin`: `of "name":`), and a row in **`BuiltinDocs`** (16; its size is inferred, so adding a row needs no
count). Every builtin typed in 09 must have a row — `python3 tools/check_sync.py` verifies this and reports
duplicate `case` labels (a compile error) by name.
The `sig` text is also parsed for named arguments (`nashBuiltinParamInfo`, 16): list parameters as `name: type` or `name: type = default`
with a default that parses as a Nash expression, and keep the order the builtin's typing rule in 09 expects.

**Exported lists for the REPL (single source of truth, do not hard-code copies):** `nashKeywords()`,
`nashWordOperators()`, `nashContextualWords()`, `nashTypeNames()` (06) and `nashBuiltinNames()`,
`nashBuiltinParams(name)` (16; parameter names parsed from the `sig` text). When you add a keyword to the
`case word` of `tokenize`, add it to `nashKeywordList` in the same change (check_sync enforces it).
Shell forms: `$"cmd"` = `sh` (exit code), `$$"cmd"` = `shOut` (stdout), `$$?"cmd"` = `shExec`
(tuple `(output, code)`). `$(expr)` is Nim's string conversion, **not** a shell call.

**walkFiles patterns (03d, 13):** `walkFiles(pattern)` runs `globFiles` (03d), a pure-Nim engine that needs no Nash types (like 03b/03c), instead of Nim's `walkFiles` (OS `glob()`). Steps: `braceExpand` (Bash order; a `{` that is not a valid brace expression is an ordinary character; more than `GlobMaxBrace` = 10000 patterns raises `GlobError`, which 13 turns into `ValueError`) → each expanded pattern is split at `/` into `GlobSeg`s (a literal, `**`, or a compiled `seq[GlobNode]`) → `globWalk` (a literal segment is tested with `fileExists` / `dirExists` without listing a directory; `**` enters real, non-hidden directories only, never a symlinked one) → the files of one pattern are sorted, patterns are concatenated in brace order, duplicates are dropped. A segment is matched with position sets (`globStep` / `globMatchEnds`: a node maps a start position to the set of end positions), which covers `?(..) *(..) +(..) @(..) !(..)` without continuation backtracking; `!(..)` yields every end position that is not a whole match of one alternative. A name that starts with `.` needs a literal `.` as the first node of the segment (`*`, `?`, `[..]`, `**` skip hidden names). Only files and links to files are returned; a pattern that ends with `/` returns nothing; on Windows `\` is turned into `/` (no escape character there; not tested by the maintainer). The signature is unchanged, so 09 and the `BuiltinDocs` sig did not change. `***` (a whole path part, rev 80) is `**` with `GlobSeg.deep` set: `globStarOk(sg, name)` lets it take hidden names, so `./tests/***` lists every file below `./tests` and `globMatchWord` agrees (`.` and `..` are never taken, symlinked directories are still not entered; the part after `***` keeps the leading-dot rule, so `./tests/***/*.gcda` skips a file named `.x.gcda`, `./tests/***/.*` lists the hidden names). A directory that cannot be listed (permission denied, or removed while the walk runs) is skipped without an error: `globList` (rev 82) lists every directory once, catches `OSError` and returns an empty or partial listing, and `globWalk` loops over it with `for (kind, name) in entries` (a plain `for kind, name in aSeq` is `pairs`: index and tuple). Nim's `walkDir` already does not raise with its default `checkDir = false` (checked by hand at rev 81), so the `try` is a safety net. The user-facing guide is in `ManualSource` section 10 (22).

**globMatch / globFilter (03d, 09, 13, 16, 19):** `globMatch(word: string, pattern: string | seq[string]): bool` and `globFilter(words: seq[string], pattern: string | seq[string]): seq[string]` are two builtins (not one overloaded name: the result type would depend on the argument type, and an `if` on a seq should be a plain TypeError). The subject comes first, like `startsWith` / `contains`, so UFCS reads `path.globMatch("**/*.nim")` and `names.globFilter("*.nash")`. Same pipeline as `walkFiles` without the disk: `globCompilePattern` (brace expansion + `globSegs` per alternative; a `seq` pattern = any of its patterns, an empty seq matches nothing) → `globMatchWord` (the word is cut at `/`, `globMatchSegs` matches the segments with `**` = zero or more non-hidden directories, as the last segment at least one non-hidden component). For a word that does not end in `/`, `globMatchWord(p, w)` is true exactly when `walkFiles(p)` lists `w` (checked against the engine on a fixture tree: 5365 pairs, no mismatch). The comparison is textual (`./a.nim` is not `a.nim`), an empty word never matches, a pattern that ends with `/` matches only a word that ends with `/`, `//` collapses, on Windows `\` counts as `/`. `globFilter` keeps the input order and duplicates. `globMatch` with a string pattern goes through `globCompileCached` (a Table of at most 256 compiled patterns, cleared when full) so a loop does not expand and compile the same pattern again; a `seq` pattern is compiled per call, and `globFilter` compiles once per call. Brace expansion above 10000 patterns raises `GlobError`, which 13 turns into `ValueError` ("globMatch: ..." / "globFilter: ..."). 19: `globMatch` is offered after a string, `globFilter` after a `seq[string]`.

**sort / sorted (05, 09, 13, 16, 19):** `sort(s, cmp)` sorts a `var seq[T]` or `var HashSet[T]` in place (a void builtin, receiver must satisfy `isMutableLVal` like `add`), `sorted(xs, cmp)` returns a NEW `seq[T]` (also from a set; `xs` is never changed), UFCS and `xs.sorted` without parentheses work as for every builtin. `cmp` is optional. Without it `sortableType` (09) accepts only int, float, string, bool, enum and tuples whose fields are all sortable, and `cmpVals` (05) orders them (strings by bytes like Nim's `cmp`, enums by member index = declaration order, tuples field by field); any other element type (objects, seqs, tables, JSON) is a TypeError `needs a compare proc` (a `Rune` is a string, so it sorts). With `cmp` the lambda gets its parameter types from `hintLambdaTypes(args[1], @[T, T])`, so `xs.sort((a, b) => b - a)` works; the proc must return `int` (negative, 0, positive). The sort is Nim's stable merge sort (`algorithm.sort`). INVARIANT (13): the container is only written AFTER the sort finished (the copy is sorted, then stored), so a compare proc that raises leaves it unchanged. A set is sorted by clearing it and re-inserting the sorted elements: its insertion order (the only order a Nash set has) becomes the sorted order, later `incl` calls append. NOT done on purpose: Nim's `order = Descending` / `SortOrder` (a new enum would be registered in `newTypeChecker`, 08; use `sorted(xs).reversed` or a compare lambda) and a `cmp` builtin; a user-defined `<` on an object is NOT used by the default order (pass a compare proc). The names are core (not in the 08b registry).

**Unicode (13, `from std/unicode import nil` in `nash.nim`, always called as `unicode.xxx` to avoid clashes with Nash's own names):** strings are
UTF-8 bytes; `len`, indexing, slicing and `find` on a string count BYTES like Nim. There is no char type, so a `Rune` is a **string that holds exactly
one code point**: `Rune` is just another name of `tStr` (`tc.types["Rune"]`, set in 08; no new `TypeKind`/`ValKind`, R9), and `seq[Rune]` is `seq[string]`.
`toRunes(s)` and `runes(s)` (an ordinary eager seq, not an iterator) split a string, so `for r in s.runes`, `xs.find(r)`, `==`, `&`, `join`, `echo` work
unchanged. `runeAt` takes a BYTE index, `runeAtPos` a code point position (`runeSubStr` follows Nim, a negative `pos` counts from the end);
`Rune(code)` builds one; `ord(r)` decodes the code point when the first byte is >= 0x80 (ASCII still gives the byte); `len(r)` is the byte size (Nim's `r.size`).
`isAlpha`/`isUpper`/`isLower`/`isTitle`/`isWhiteSpace`/`isCombining` accept a Rune or a string (all code points must match; an empty string gives false).
`toUpper`/`toLower` are Unicode aware (ASCII-only strings take a fast path), `toUpperAscii`/`toLowerAscii` are not; `reversed` also reverses a string by code points.

**Binary helpers (03e, 09, 13, 16; section 21):** `03e_binary.nim` works on Nim strings used as byte buffers and knows no Nash type (`binToHex`, `binIntToHex`, `binFromHex`, `binBase64Encode/Decode`, `binBswap16/32/64`, `binRotl32/Rotr32`, `binPackInt`, `binUnpackInt`, `binPackFloat`, `binUnpackFloat`); an error is a `BinError` whose `excName` (`ValueError`, `RangeDefect`, `IndexDefect`) 13 turns into the Nash exception (last `except` of `evalBuiltin`). A `seq[byte]` is an ordinary `vkSeq` of `vkInt` 0..255; `bytesToVal` / `valToBytes` / `binWindow` (13) convert, and `unpack*` copies only the window it reads. Arguments of type `seq[byte]` also accept a literal seq of ints (`fromBytes(@[72, 105])`, via `isBytesArg` -> `litToSized`, 09 / 10; `litToSized` is forward-declared in 09). `pack*` raises `RangeDefect` for a value outside the field (8-byte fields take any int as a bit pattern), never truncates silently; `unpack*` returns `int` (`float` for F32 / F64) and an `unpackU64*` value above 2^63-1 is negative. `toHex` is lower case; for an int and `len = 0` it gives the shortest even number of digits of the 64-bit pattern (Nim's `toHex(x)` is full width and upper case). `add(xs, ys)` with `ys: seq[T]` appends the items (Nim's `add(seq, openArray)`), `rows.add(ys)` on a `seq[seq[T]]` still pushes one element: 13 tells them apart with `args[i].typ` (`addAppends`).

**FileStream and whole-file bytes (03e, 08, 09, 10, 13, 16; section 21 round 3):** `FileStream` is a builtin ref object type (`tFileStream`, a `tkObject` with `isRef = true`, no new `TypeKind` / `ValKind`, R9) with the fields `id`, `path`, `mode`, `closed`; `isFileStreamType` (08) compares by name (`objName == "FileStream"`), so a copied `NType` still matches. The value carries only the `id`; the open `File` lives in the handle table of `03e` (`var binStreams`, element type `BinStream`: the Nim name is not `FileStream` because `nash.nim` imports `std/streams`, which exports that name). Ids are never reused (slot 0 is never valid, a closed slot becomes `nil`), so a stale or forged id fails with an IOError instead of reaching another file; the object is shared, so every alias sees `closed`. `fileStreamToVal` / `isFileStreamVal` (13) build and recognise the value. Modes: `r`/`rb`, `w`/`wb`, `a`/`ab`, `r+`/`rb+` (file must exist), `w+`/`wb+`; an unknown mode is a ValueError raised before the file is opened, a failed open is an IOError. A read/write stream (`r+`, `w+`) switches direction with a `setFilePos` (`binStreamSwitch`), as C stdio requires. `readStreamBytes` / `readStreamStr` return up to `count` bytes (fewer near the end, empty at the end, no error); `readStreamLine` returns a line without its line ending and raises IOError at the end of the file; `setPosition` / `seek` accept a position past the end and raise IndexDefect for a negative one; `readBytes(path, offset = 0, count = -1)` raises IndexDefect for an offset past the end and returns what is there for a count past the end. The stream builtins (`flush`, `atEnd`, `seek`, ...) are claimed only when the first argument is a `FileStream` (09 and 13 return "not a builtin" otherwise, like the `Process` branch), so user procs with those names keep working; `close` is the same `of "close"` branch as for `Process`. `writeBytes` / `appendBytes` use Nim's `writeFile` / `open(fmAppend)` (IOError on failure). All 16 builtins are impure (`impureBuiltins`, 10): calling one in a `func` is an error.

---

## 10. Invariants and gotchas (do not "fix" these)

1. Adding a member to `TypeKind`, `ExprKind`, `StmtKind`, `FastBinOp`, `TokKind` can break exhaustive `case`
   statements elsewhere. The code base deliberately uses flags (`retIsYield`, `procIsIter`, `tnArgs`, …).
2. `iterator`/`func`/`converter`/`yield` reuse `tokProc`/`tokReturn` on purpose (adding token kinds touches the
   highlighter and completion).
3. `userProcAccepts` is the single choke point for user-proc resolution; do not resolve procs by name elsewhere.
4. Rewrites of nodes must happen after a candidate is chosen, never inside a speculative `checkProcCallSig`.
5. `checkStmt` is a wrapper around `checkStmtInner`; the wrapper flushes `pendingInst`. Call `checkStmt`, not
   `checkStmtInner`.
6. Legacy behaviours kept for compatibility: `except e:` binds a string; `raise "msg"`; for-loops over a Table
   with one variable yield keys; `+=` etc. only builtin for int/float/string/seq/JSON unless a user type is involved.
7. Builtin case labels, `BuiltinDocs` rows and `nashKeywordList` must stay consistent (`tools/check_sync.py`, section 9).
8. Instances of generic procs are defined as global procs with the **same name** as the template; overload
   resolution relies on `sigKey` to avoid duplicates.
9. Loop-destructuring creates hidden variables named `_for_tN`; instantiated generic types appear in
   `tc.types` as `Name[args]`; exception types (`Exception`, `ValueError`, …) are registered in `tc.types`
   on the first `checkStmt`. Tools that list symbols/types (completion, `:whos`, `:types`) should hide or
   present these deliberately.
10. A converter must be registered in `tc.convs` only AFTER its own body was checked. Registering it earlier lets
   `coerceTo` wrap the body into a call of the converter itself (infinite recursion at run time).
10. A converter is registered in tc.convs only after its own body has been checked; otherwise coerceTo can wrap the body into a call of the converter itself (infinite recursion at run time).
11. A set literal is an `ekTableLit` whose `tabPairs[i].v` is nil: code that walks `tabPairs` must handle nil values.
   `initHashSet[T]()` keeps its `ekIndex` callee so that a re-check still sees the type argument; the VM (14)
   recognises it by shape. Do not normalise it into a plain identifier call.
12. A call with named arguments is rewritten only after a candidate was chosen (the arranged list is built per
   candidate and published in `lastCandArgs`). After type checking `callNamed` is empty for proc calls; the
   VM never sees named arguments except for object construction.
13. A finished call releases its register frame (`releaseFrame`, 12): `callProc`, `callProcVals` and `runIterator` clear the
   managed slots of their frame when they end (also on exceptions). Any new way to run a body in a fresh frame must do the same,
   otherwise the values of the finished call stay reachable from `vm.regs` and the memory is never freed.
14. An untyped lambda can only be checked after `hintLambda` gave it its parameter types. A new place that checks an expression against
   a known proc type (a new kind of call, an initialiser, a field) must call `hintLambda(e, expectedType)` before `checkExpr(e)`.
15. `Token.spBefore` is filled in by the loop head of `tokenize` (06) for the first token of the previous iteration; a token
   built by hand (e.g. `Token(kind: tokEof, ...)`) simply has it false. Do not use it for anything but command-call detection.
16. A statement-list expression (`ekBlock` with `blkNoScope`) declares into the enclosing scope and is checked once (`checkExpr` returns the stored
   type on a second visit); keep both when touching the `ekBlock` branch of `checkExpr` (10). `resolveParenBlocks` (06) must leave the tokens of
   every `(` that does not hold statements exactly as they were.
17. `SeqRef.data`, `.buf` and `.isPacked` are touched only by the accessor blocks of 05 (21.8, rounds C1 and C2). New runtime code that reads `.data` of a seq directly
   reads nothing from a packed `seq[byte]`. Use `sqEach` (loops), `sqGet` / `sqLen`, `sqBytes` (windows) and `sqCopyElems` (a fresh `seq[Val]`); `sqElems` (no copy) converts a
   packed seq to the ordinary mode in place, so use it only where the seq cannot be a `seq[byte]` (a `seq[string]` argument). A new producer that knows the static type
   `seq[byte]` may call `newBytesVal`; one that does not simply builds an ordinary seq (correct, only slower, I3). Every element written into a packed seq is checked to be
   0..255 (`sqSet`, `sqAdd`, `sqInsert`, `sqAppend`); anything else converts the seq to the ordinary mode.
---

## 11. Recipes

**Add a builtin function:** (1) typing branch in 09 (`of "name":`), (2) runtime branch in 13, (3) row in
`BuiltinDocs` (16, the `sig` text must start with `name(` and list the parameter names), (3b) add the name to `NashBuiltinFuncs` (and a new type name to
`NashBuiltinTypes`) in 16 — the highlighter and the completion (17/19) still use those hand-written lists
until the open task 'use the exported lists' is done; a builtin missing there works but is not highlighted or
completed in the REPL, (4) a test in
`tests/new`, (5) run `python3 tools/check_sync.py`, (6) update `interfaces.txt` if a proc was added.

**Add syntax:** lexer token or contextual `lexeme` check (06) → parser (07) → AST field (04) → typechecker
(10/11) → VM (14/15) → highlighter/completion keyword lists (17/19) → tests → this document.
Prefer lowering to existing nodes during type checking.

**Add a runtime error type:** pass the type name as the third argument of `rfail`
(`rfail("msg", line, "KeyError")`); the name must exist in `builtinExcDefs` (10).

**Add a compile error:** `cfail("TypeError", msg, line, tc.curFile)`; add an `# expect-error:` test whose
text appears in the message.

---

## 12. Testing

```
python3 run_tests.py --nash <binary>            # all tests
python3 run_tests.py --nash <binary> new        # only paths containing "new"
python3 run_tests.py --nash <binary> --record   # (re)create .golden snapshots — ask before using
```

* `tests/baseline/*.nash` + `.golden`: snapshots of pre-existing behaviour.
* `tests/new/*.nash` + `.expected` (stdout, exit 0) or first line `# expect-error: <substring>`.
* Index: n01–n06 bitwise/case-expr, n10–n16 exceptions/inheritance, n20–n25 for/iterators, n30–n36
  overloading/func/converter, n40–n43 operators, n50–n54 generics, n60–n64 return-type/converter/one-line
  body, n65–n66 tail `if/case/try` types, n67–n68 `;`, n69–n70 recursion limit, n71–n76 named arguments (n73–n76 are error tests), n80–n91 sets (n85–n89 and
  n91 are error tests), n92 frame release, n93 object fields, n94 builtin method-call cache, n95 seq loops, n96 nested call arguments, n97 object field names, n98 if branches / parameters, n100–n105 untyped lambdas (n103–n104 are error tests), n110–n117 mitems/mpairs/mvalues (n115–n117 are error tests), n120–n125 command-call syntax (n354 raw-string call `f"x"`, n355 command call as an operand and in `for`, n356 `echo` with a command call, n357 triple-quoted raw call), n130–n135 named arguments for builtins (n133–n135 are error tests), n140–n142 single-quoted strings (n142 is an error test), n143–n144 regex bytecode VM and pre-filters, n145–n146 int literal to float (n146 is an error test), n147 command call on a method chain, n148–n150 `insert` (n149–n150 are error tests), n151 `/` with int/float variables, n152 `insert` on a string (written back with `assignLVal`, 13), n153–n158 statement-list expressions (n156 is an error test), n160–n165 Unicode runes (n164–n165 are error tests), n166–n168 fast JSON encoder/decoder (n167–n168 are error tests), n170–n176 date/time (n174–n175 are error tests, n176 reads the clock), n180–n184 `HtmlNode`/`parseHtml` and accessors (n182 is an error test), n190–n199b CSS selectors (n196–n199 are error tests, n199b catches the error), n210–n218 node lists, traversal helpers, positional and form pseudo-classes (n214–n216 and n218 are error tests), n230–n239d DOM mutation, building and prettyHtml (n237 catches the errors, n238–n239d are error tests), n250–n256 HTML polish: entity table, class/attribute tests, sibling index cache, `fromHtmlTable`, `htmlToJson`, `loadHtml` (n255 needs no network: it only checks the error paths and a file), n270–n297b the module system round by round (19.6), n298–n299 REPL transcripts in `tests/repl/` (below), n300–n302 end-to-end module chains of three levels (n300: converter, generic procs and an object type through `export`, no `*`; n301: strict modules, an iterator over an imported iterator, closure factories, a qualified iterator call; n302: strict modules, exception types with a parent, a diamond import, a qualified `except`, a re-raise as another type), n310–n315 + n313b native stdlib modules (import forms, qualified calls, zero-arg `times.now`), n316–n325 the import gate of `times`/`json`/`html` builtins (all run with `# nash-flags: --strict-std`; n316, n319, n320, n322, n323 are error tests; n322–n323 share `lib/m322_makenode.nash`), n326–n335 + n326b, n326c, n328b the gate of native TYPES and enum constants (`HtmlNode`, `DateTime`, `Month`, `mJan` ...; run with `--strict-std` except n328b; n326, n329, n330, n332, n334 are error tests; helpers `lib/m333_mk.nash`, `lib/m334_noimport.nash`, `lib/m335_generic.nash`). Helper modules of a test `nXXX` live in `tests/new/lib/` and are named `mXXX_*.nash` where a name clash would be possible.
* The runner executes each script with its directory as cwd; helper modules go in `lib/` (never run directly).
* n358-n363 (`walkFiles` patterns: wildcards, braces, extglob, globstar, edge cases, brace limit): each script builds its own fixture directory (`g358` .. `g362`, next to the script) with `createDir` / `writeFile` and removes it at the end; n363 is an error test.
* n364-n368 (`globMatch` / `globFilter`: a yes/no table of the pattern language on text, filtering with string and seq patterns, the brace limit, two type errors): no fixture, pure text.
* n369-n370 (`***`: `walkFiles` on a fixture with hidden directories and files (`g369`, removed at the end), and `globMatch` / `globFilter` on text incl. a deep `.cache` path): compare with `**`, `.` / `..`, the part after `***`.
* n371-n379 (`sort` / `sorted`): n371 default order of every sortable type, value semantics, empty / single element, a `var` parameter; n372 compare lambdas (descending, stability by length, named argument `cmp =`, named tuples, objects); n373 a named proc as the compare proc (`words.sort(byLen)`); n374 sets (`sorted(set)` leaves the set alone, `sort(set)` rewrites its insertion order); n375 a compare proc that raises leaves the seq unchanged; n376-n379 are error tests (`let` receiver, objects without a compare proc, a compare proc that returns bool, `sorted` of a string).
* n390-n395 (`var` / `let` / `const` with several names): n390 type and/or value, `let`, `const`, seq; n391 inside a proc, indented `var` block, tuple unpacking unchanged, `*` markers; n392 every name has its own value (seq copies, the value expression runs once per name); n393-n395 are error tests (no type and no value, type mismatch, assignment to a `let` name).
* n400-n405c (sized numeric types, section 21 round 1): n400 `byte` / `uint8` declarations, same type, `seq[byte]` from an int literal seq; n401 wrap-around arithmetic (`+=`, `-`, `and`, `not`, `shl`), explicit conversions masking to the width, `float32` rounding; n402 `\xHH` escapes in double-quoted, single-quoted and `&"..."` strings; n402b `\x` without two hex digits is an error; n403 literal suffixes with and without the apostrophe (`0xFF'u8`, `0xFFu8`, `-5'i8`, `1.5'f32`, `3'f64`, `0b1010'u16`); n404 overloads on `int` / `byte` / `int16` / `float32` / `float`, literal arguments, default values, object fields; n405 / n405b / n405c errors: literal out of range, `byte + int`, `int` assigned to `byte`.
* n406-n411e (binary helpers, section 21 round 2): n406 `toBytes` / `fromBytes`, `add` / `insert` / `contains` / `find` / `count` with int literals on a `seq[byte]`, `add(seq, seq)` (also a self-append, a `seq[seq[byte]]` push, a `seq[int]`); n407 `toHex` / `fromHex` (strings, bytes, ints with and without width, named `len =`, ValueError); n408 Base64 (RFC 4648 vectors, all 256 byte values, unpadded and spaced input, ValueError); n409 `bitnot`, `bswap*`, `rotl32` / `rotr32`; n410 the 16 `pack*` and 16 `unpack*` (strings and `seq[byte]`, offsets, floats, a header built and parsed); n411 / n411b / n411c / n411d / n411e errors: unpack past the end, `packU16BE(65536)`, invalid hex, `fromBytes` of a string, `xs.add(300)` on a `seq[byte]`.
* n412-n417 (FileStream and whole-file bytes, section 21 round 3): n412 `writeBytes` / `appendBytes` / `readBytes` with offset and count (count past the end, offset equal to the size gives an empty seq); n413 a `wb` stream written with `writeStreamBytes` / `writeStreamStr` / `packU32LE`, `getPosition`, `close` twice and `closed`, reopened with the default mode `rb`: `streamSize`, `readStreamBytes`, `setPosition`, `readStreamStr`, `unpackU32LE`, `atEnd`, `seek`, `readStreamAllBytes`, a read at the end gives an empty seq; n414 `readStreamLine` loop with `atEnd`, `r+` overwrite then read back, `a` append; n415 use after `close` (`# expect-error: closed`); n416 unknown mode `rwx` (`# expect-error: unknown mode`); n417 `writeStreamBytes(s, "abc")` (`# expect-error: requires seq[byte]`).
* n418-n420 (section 21 round 4): n418 builds a binary container (magic, u16 BE version, u32 LE count, f64 LE, length-prefixed name) with `pack*`, writes it with `writeBytes`, parses it back through a `FileStream` (`readStreamStr` / `readStreamBytes` / `unpack*`) and patches it in place with an `r+` stream (`setPosition`, `writeStreamBytes`, `writeStreamStr`, `flush`); n419 the cases round 3 left out (`defer: close(s)` in a proc, `var s: FileStream = nil` with `== nil` / `isNil`, the `closed` field after two `close` calls, `Process.close` next to `FileStream.close`, a missing file is an IOError for `openStream` and `readBytes`); n419b (`# expect-error: openStream`: a `func` may not open a stream; the substring is a guess at the impure-builtin message, adjust the test if the real text differs); n420 is a REPL transcript in `tests/repl/` (`tools/run_repl_tests.py`): `:complete` after a `FileStream`, a `seq[byte]`, a `string` and a `seq[int]`, and `:types` does not list the built-in types.
* n441-n444 (21.8 round C2, rev 104; expected output written by hand, nothing could be run): n441 a packed (`toBytes`) and an unpacked (`filter`) `seq[byte]` with the same data: `==`, index, slice, `&`, `contains`, `find`, `count`, `add`, `for`, `echo`, a `seq[byte]` literal; n442 100000 bytes built with `add`, written and read back with `writeBytes` / `readBytes` (`n442.tmp`, removed), changed in place, slice of the tail; n443 `sort`, `reversed`, `mitems`, `add(seq, seq)` on a packed seq; n444 a `seq[byte]` from `map` / `filter` compared with, concatenated to and copied like a packed one.
* n450-n457b (section 22 round 1, rev 114; expected output written by hand, confirmed green in rev 116): n450 the maintainer's example (an unnamed `break` in `block flag:` inside a `for` ends the loop: `in block` once); n450b the same with `break flag` (`in block` / `i` four times); n450c nested loops, an unnamed block in the inner one; n451 (error) an unnamed `break` in a block without a loop; n451b (error) `break` outside loop and block; n452 `break` through `case` / `try` in a block; n453 `continue` in a block (unchanged); n454 `while`, an inline iterator and a `mitems` loop with a block and an unnamed `break`; n455 `break outer` from loops inside a named block; n456 / n456b (error) `break` / `break b` in a proc declared inside a loop / a block; n457 (error) an unlabelled `break` in a block expression; n457b `break b` in a block expression yields 0, no break yields 7.
* n460-n470 (section 22 round 2, rev 115; expected output written by hand; n460-n465 confirmed green in rev 116, the REPL transcript n470 not reported yet): n460 run as main (the body runs, a var and a proc declared in it are visible after it, the one-line form); n461 + `lib/m461_lib.nash` an imported module's body does not run, the importer's does; n461b + `lib/m461b_lib.nash` a type error and unknown names in the bodies (top level and in a proc) of an imported module are never reported; n462 + `lib/m462_inc.nash` `include` from the main program runs the body; n462b + `lib/m462b_outer.nash` the same file included by an imported module does not; n463 the form in a proc body, a block (no scope: `var inBlock` is visible after it) and an `if` branch; n464 (error) + `lib/m464_lib.nash` a syntax error inside the body of an imported module is still reported (`Expected ':' after 'if' condition`); n465 `var when = 1` / `when = 2` still work; n470 (REPL transcript in `tests/repl/`, helpers `lib/m470_lib.nash`, `lib/m470_load.nash`; one-line forms only) the form at the prompt, an imported module's body skipped, `:load` runs the body.
* n446 (rev 107): `xs.map(f)` where `f` appends to `xs`: the result has the length `xs` had at the start.
* n445 (rev 105): edge cases of a packed `seq[byte]`: `zip`, insert at the start / end / into an empty seq, delete first / last, self-append,
  writes during a `for` loop, pop to empty, nested `seq[seq[byte]]` copies, an empty literal `@[]`.
* n440 (21.8 round C1, rev 103): seq operations behind the storage accessors (empty seq, slice past the end, add / insert / pop /
  delete, `mitems`, sort / map / filter / concat, self-append, JSON, a `seq[byte]`).
* n431 (rev 102): the checker's rewritten nodes (signed `shr`, uint64 comparisons / `div` / `mod` / `/`, time operators) inside the target of a compound assignment.
* n430 (21.8 round B, rev 99): table of `+ - * and or xor not shl shr ashr`, unary `-` and compound assignment on sized types; its `.golden` is recorded with `run_tests.py n430 --record` on the build BEFORE the inline wrap; n430b `div` / `mod` and wrap edges, n430c (error) division by zero on a `byte`; confirmed green (rev 101). `tests/bench/` holds timing scripts, not tests (`tools/run_bench.py`).
* n422-n428 (21.8 round A, rev 98, confirmed green): n422 typed JSON of sized ints in range (n422b `300` as byte, n422c `-1` in a `seq[uint16]`, n422d a Table key 256 as byte: RangeDefect); n423 uint64 over the whole JSON range (decode and `toJson`); n424 a default `uint64`, `unpackU64LE` / `unpackU64BE` print and compare as unsigned; n425 `shr` on `int8` / `int16` / `int32` (logical shift of the width); n426 suffixed literals at their edges (`-128'i8`, `0xFF'i8`, `255'u8`, the uint64 maximum), n426b-f one error each (`300'u8`, `128'i8`, `-129'i8`, `5'i8 - 128'i8`, `0x1FF'u8`); n427 float -> integer conversions (truncation, `uint64(-1.0)`, the edges of the int range), n427b-d NaN, infinity, `int(1e30)`; n428 `toHex` of sized ints, with and without `len`, and `x.toHex()`.
* A test that uses `times`, `json` or `html` imports it, as any script does (rev 64 removed the `--strict-std` switch).
* REPL tests: `python3 tools/run_repl_tests.py --nash <binary>` feeds each `tests/repl/<name>.repl` to the REPL on stdin (cwd = `tests/repl`, helper modules in `tests/repl/lib/`) and checks the cleaned stdout against `<name>.expected` (lines IN ORDER: exact, `~a && b` substring parts, `NOT: text`) and optionally `<name>.stderr` (substrings). `run_tests.py` does not run them. n298 (`?mod`, `?mod.sym`, `:complete`, `:modules`), n299 (a failed import in the REPL and a failed `:load` leave no module, alias or re-export behind; `:reset`). Tab itself needs a terminal, so completion is tested through `:complete <line>`. n336 (a native module in the REPL: `:modules`, `alias.<Tab>` for `times` / `html` / `json`, `import <Tab>`, `?times`, `?times.epochTime`, `?times.Month`, `?times.mJan`, an unknown member), n337 (`import json as j`, `from times import nil`, `from html import parseHtml`: `:modules` notes, completion through the aliases, `?j`); both run without `--strict-std`. n337b (header `# nash-flags: --strict-std`, same rule as in `tests/new`: among the first 5 lines; the runner puts the flags before `-i _start.nash` and drops the line from the input): the identifier completion under the gate.

---

## 13. REPL side

Files 17–25 were written independently of the language features added later and have been reviewed
less than the core (they are maintained like the rest of the code, R3). Contracts between the REPL and the core:

* Core calls the REPL depends on: `tokenize`, `TypeChecker`, `VM`, `tc.checkStmt`, `vm.syncWithTypeChecker`,
  `vm.execTop`/`execStmt`, `valToStr`, `reportError`, `BuiltinDocs`, `highlightNashLine(line, tc)`,
  `getCompletions(line, cursor, tc)`.
* **`TcSnapshot` (21) copies an explicit list of `TypeChecker` fields** (`snapshot` / `restore`), including
  `curIsIter`, `curIsFunc`, `iterCallOk`, `iterCallSeen`, `convs`, `genericTypes`, `genericProcs`, `pendingInst`,
  `stmtDepth`, `explicitName`, `explicitTypeArgs`, and the `syms` / `overloads` tables of the global
  `TypeScope` (copied separately because scopes are `ref` objects mutated in place). Each line carries a
  `CONTRACT(TcSnapshot->TypeChecker)` or `CONTRACT(TcSnapshot->TypeScope)` comment (grep for it). The old bug
  (`curIsFunc` / `curIsIter` staying set after an error in a `func`/iterator body) is fixed, and a failed
  declaration rolls back its overload (checked in the REPL with `proc f(x: string): string = 5`). Rule: whenever
  `TypeChecker` or `TypeScope` gets a field, extend `TcSnapshot`/`snapshot`/`restore` in the same change. The
  list is still explicit, so this is where drift can recur; a whole-object copy (`let saved = tc[]` …
  `tc[] = saved`) plus copying the global scope's two tables was considered but not adopted.
* Keyword/builtin lists: 17 and 19 still keep their own copies. Replace them with the exported lists
  (`nashKeywords()`, `nashWordOperators()`, `nashContextualWords()`, `nashTypeNames()`, `nashBuiltinNames()`,
  `nashBuiltinParams(name)` — section 9). The old copies lack: `iterator`, `yield`, `func`, `converter`,
  `xor`, `shl`, `shr`, `ashr`, the `of` operator, custom operators and backtick names.
* Completion for exception/generic types should skip hidden names (`_for_tN`) and probably mangled
  instances (`Box[int]`).
* Done: Tab shows the candidate list (menu rows are fitted to the terminal width/height, see the NOTE in 20).
* Done: Long input lines and ghost hints in `renderEditorLine` (20) and `redrawBlockEditor` (23): ghost hints are clipped to the remaining columns on the cursor's current physical row (`clipToDisplayCols`, 18) so a ghost hint never triggers a terminal soft-wrap; typed text that exceeds `terminalSize()` soft-wraps naturally and both editors track physical wrapped rows and `(row, col)` cursor coordinates (`wrappedCursorPos`, 18, including VT100 `xenl` right-margin wrap resolution).
* Done: `!cmd` / `!?cmd` completion at the start of a line (`completeShellEscape`, 19): command names (first word, after `| ; & (` and after
  `sudo`/`env`/`xargs`/...) from `bash -c 'compgen -c -- <prefix>'`, `$VAR` from `compgen -v`, file names natively (`completeFilePath`, escaped
  for the shell). The ghost hint never starts bash (`shellCompletionAllowed`, 19/20). Not done: per-command programmable completion
  (git subcommands, `--options`), and `!` inside an expression (`var x = !ls<Tab>`). It cannot be covered by `run_tests.py`; check by hand:
  `!gi<Tab>`, `!ls ~/<Tab>`, `!echo $HO<Tab>`, `!ls | gre<Tab>`, `!cat my\ f<Tab>`.
* Done (mod-9): module support in the REPL. `alias.<Tab>` offers `moduleMemberNames` (19: exports, types, generic types and procs, without `_for_tN` and the built-in Month/WeekDay constants); a local variable of the same name wins (`lookupModuleAlias`). `import` / `include` / `from` / `export <Tab>` call `completeModuleName` (19), which lists `.nash` / `.nsh` files (no extension) and directories (`/`) of the `importSearchDirs` (11) directories; it only applies to the module position of the line (not after `as`, `except`, `import`). The identifier completion also offers the aliases and the unqualified names the current module imports (`importAllows`), the highlighter underlines aliases. `?alias` prints file, import filters and the grouped exports, `?alias.member` the member (procedure signatures, variable value from `vm.globals`, type, generic type/proc). `:modules` lists `tc.modules` except the REPL's own module (aliases, export count, notes `strict (*)`, `qualified only`, `from:`, `except:`, `re-exports`, `indirect` = loaded by another module only). `:complete <line>` prints `getCompletions` for a line (cursor at the end; wrap the line in double quotes to keep trailing spaces). `TcSnapshot` restores `curModule.reexports`; `:load` restores the snapshot after a `NashCompileError` (the checker is ahead of the VM when parsing/checking fails half-way). `ManualSource` (22) was brought up to date in mod-10: manual section 9 describes the module system, section 12 `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules` and `:complete`, section 13 the module limits.
* Done (bin-4): REPL and manual for the binary work. `FileStreamMethods` (19) are offered after a `FileStream` receiver (together with its four fields); a `string` offers `BinStrMethods` (`toBytes toHex fromHex base64Encode base64Decode base64DecodeStr`) and the 16 `unpack*` (`BinUnpackMethods`), a `seq[byte]` (`isByteType`: `intBits == 8 and isUnsigned`) offers `BinSeqMethods` (`fromBytes toHex base64Encode`) and the 16 `unpack*`; `extraMethodsForType` already finds most of them for a `seq[byte]` through `BuiltinDocs`, but skips strings, so the lists make the string case work. The highlighter (17) colours `0xFF'u8` / `0b1010u16` / `1.5'f32` as one number (`hlNumSuffixLen`, no automatic test: check by hand that `0xFF'u8` is one yellow token and that `x = 'a'` still colours the string); `:types` (24) hides the built-in sized types and `FileStream`; `ManualSource` (22) sections 1, 3, 4, 7, 13; `tools/check_sync.py` check 8 keeps `FileStreamMethods` in step with the `FileStream` rows of `BuiltinDocs`. n420 (REPL transcript) checks the completion through `:complete`.
* Done (mod-import4): native stdlib modules in the REPL: `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name` and `:modules` treat `times` / `json` / `html` like a file module (names from the 08b registry, `:modules` note `native`, path `(built in)`); under `--strict-std` the identifier completion offers a native name only when its module is imported; `ManualSource` sections 9, 12 and 13 describe it. Details and the by-hand check of the strict completion: 20.2 item 11.
* Done: the `:full_help` manual (22) is the markup text `ManualSource` rendered by `renderManual`; the builtin reference and the reserved
  words are generated from `BuiltinDocs` / `nashKeywords()`. RULE: a change that adds or alters syntax, a REPL command or a key binding
  updates `ManualSource` in the same patch. Keep its lines within 78 columns (the pager counts lines, not wrapped rows). `python3 tools/check_sync.py` enforces
  this since mod-10 (check 6): lines <= 78 columns (TRIPLEQ expanded), headings `## N. TITLE` numbered 1..N, one `@@KEYWORDS@@` and one `@@BUILTINS@@` line, closed code fences.
  Pager search (rev 70, `displayWithPager`, 22): `/text` Enter searches forward, `?text` backward, `n` / `N` repeat in the same / the opposite
  direction (wraps around), Esc clears the highlight (a second Esc leaves), smartcase. The search runs on the ANSI-stripped text (`pgStripAnsi`),
  the hits are mapped back onto the coloured line (`pgHighlight`); search units are lines. A new key binding goes into `ManualSource` (sections 1, 12).
* Done (rev 71): `?name` / `?alias.name` of a user proc print `proc name(a: int, b: string = "x"): int` (parameter names, `var`, defaults as written, no `: void`) for every overload (`printUserProcOverloads`, `sigKey` removes duplicates) followed by `Docstring:` (21); `?genericName` lists the templates (`genericProcSigStr`); `:procs` uses the same signature and the first doc line (24). Test: n352 (`tools/run_repl_tests.py --only n352`): defaults, `var` parameter, multi-line doc (continuation lines are indented under the first), no doc, overloads, generic template, `:procs`.

---

## 14. Collaboration protocol (chat-based: Claude sessions ↔ maintainer)

### 14.1 Working model

* **Sessions do not share memory.** Claude is used in many chats, sessions and accounts (another assistant, e.g.
  Gemini, may be brought back later), and none of them sees the others' chats. This document, the code,
  `interfaces.txt`, the hand-off notes and the work board (14.9) are the only shared memory.
* **One task = one fresh chat on one feature branch is the recommended pattern.** A new chat that is given this
  document, a `tools/pack.py` file and a task brief must be able to do the task without any earlier conversation.
  If a task cannot be done that way, the document is missing something — fix the document. (A fresh Gemini chat
  did NOT manage the `TcSnapshot` fix: it kept repeating the same wrong edits, so that fix was done separately.
  When a session loops on the same failure, stop it and start a fresh chat with the exact error text.)
* **Start of a session (assistant):** (1) read sections 0 and 14, (2) read the work board (14.9) and the task
  brief, (3) confirm the branch and base hash (R10), (4) if the sources contradict this document, stop and ask.
* The maintainer is the integrator: applies patches, builds, runs tests, resolves conflicts, merges, tags.
* Git: **`master`** is always green; every task has its own branch (14.3).
* Sessions normally run one after another: when a quota or the context runs out, the work continues in another
  account or a fresh chat. Parallel work on several branches is possible but the exception (14.10).

### 14.2 Areas and hotspots

The areas are only a map of the code base, not a boundary (R3): Claude maintains all of them.

| Area | Files | Maintainer | Rule |
|---|---|---|---|
| Language core | 01, 04–16 | Claude | — |
| Interactive shell | 17–24 | Claude | — |
| Libraries / CLI | 02, 03, 25 | Claude | — |
| Tests | `tests/`, `run_tests.py` | Claude | every change adds/updates tests |
| Docs | `ARCHITECTURE.md` | Claude | rule R8 |

**Hotspots** (changes ripple everywhere — at most one unmerged branch may touch each, tracked in 14.9):
`04_types_ast.nim` (Expr/Stmt/NType/Val definitions), the `TypeChecker`/`TypeScope` definitions (08), the `VM`
definition (12), `BuiltinDocs` and `runInto` (16), `TcSnapshot` (21), the keyword/operator tables of the lexer/
parser (06/07) and of the highlighter/completion (17/19), `interfaces.txt`, this file.

### 14.3 Branch and merge procedure (maintainer)

`master` is always green. Every task (feature, fix, docs) runs on its own short-lived branch.

1. **Start:** `git checkout master && git checkout -b <type>/<topic>` (e.g. `feat/named-args`, `fix/tail-types`);
   build; run all tests (must be green). Give the session this branch name and the short hash (R10).
2. **Work:** apply the session's patch (`python3 tools/patch_<name>.py --dry-run`, then for real), build, run
   tests and `python3 tools/check_sync.py`, fix, commit on the branch. A red state may only be a WIP commit on the
   branch, never merged (`git restore .` or the patch's `--revert` discards a bad attempt).
3. **Sync before merging:** `git merge master` into the branch, so conflicts show up on the branch and not on
   `master`; rebuild; run all tests and `check_sync.py` again. Do this for every branch that lived while `master`
   moved — the longer a branch drifts, the more later patches will hit anchor mismatches (14.4).
4. **Merge:** `git checkout master && git merge --no-ff <branch>`; build; run all tests. If red: fix on the
   branch and merge again, or undo with `git reset --hard ORIG_HEAD` (before pushing).
5. **Tag every green merge:** `git tag green-YYYYMMDD-N`. A tag is a known-good point to fall back to.
6. **Clean up:** delete the merged branch; update the shared parts of this file (work board, revision line, test
   count) and regenerate `interfaces.txt` if signatures changed.
7. **Conflicts:** the maintainer resolves textual conflicts; for semantic ones, give the conflicted region and
   both versions to a session that has the newer change in context (or a fresh session given both) and re-run all
   tests afterwards.

### 14.4 Patch format and failure handling

* Every change is delivered as `tools/patch_<topic>.py` built on `tools/patch_engine.py`: anchors that must occur
  exactly once, all-or-nothing, `--dry-run`, `--revert`, patch ids and `requires`.
* **This file is updated the same way**, with `p.edit("ARCHITECTURE.md", ...)`, never by sending it whole. A code
  change that needs a doc change (R8) puts both in ONE patch script; a doc-only change gets its own
  `tools/patch_docs_<topic>.py` (documentation only: no build needed, but `--dry-run` first). Anchors are copied from
  the current file, and a docs patch bumps the `Revision` line and adds one history entry. The test count in
  "Last verified state" changes only after the maintainer has reported a green run.
* **An anchor mismatch is a signal, not an error to work around:** the file differs from what the author saw
  (stale snapshot, or `master` was merged into the branch after the author's base). The maintainer sends the
  author the **current** file;
  the author issues a corrected patch.
* The author of a patch owns follow-up fixes for compile errors or test failures it causes: the maintainer
  pastes the exact error text back to that same session (or, if it is gone, to a fresh one that is given the
  patch and the error).

### 14.5 Task brief (maintainer → assistant) and hand-off (assistant → maintainer)

```
TASK BRIEF
Goal:            <one sentence>
Branch / base:   <feature branch>, created from master at <short hash>   (from the pack header)
Primary files:   <list>        Read-only context: <list>
Behaviour:       <syntax/semantics with examples>
Constraints:     rules R1–R11 of ARCHITECTURE.md; no refactors outside the task
Deliver:         tools/patch_<topic>.py + tests (tests/new/nXX_*.nash with .expected) + hand-off note
```

```
HAND-OFF NOTE
Summary:            what was done and why
Branch / base:      <feature branch>, <short hash you worked from>
Files changed:      list
Behaviour changes:  anything that differs from before (or "none")
Tests:              files added/changed (you cannot run them — say what you expect to see)
New/changed APIs:   signatures, new TypeChecker/VM fields (⇒ TcSnapshot!), keywords, AST fields
Doc updates:        sections of ARCHITECTURE.md that must change (or the edited text)
Risks / not done:   known gaps, assumptions, things the maintainer should verify
Next session:       what a fresh session needs to continue (open questions, planned next steps)
```

### 14.6 Pre-flight checklist (because you cannot compile)

Before handing over, verify by reading the provided sources, and say so in the note:

1. Every proc, field, enum member and type you use appears in the sources you were given (quote the file).
2. Definition order: file order in 3 / forward declarations; no use-before-define.
3. No new `case` on an enum without an `else` unless every member is handled; no new enum members (R9).
4. No duplicate `of "name":` labels (grep the whole file); a new builtin has its `BuiltinDocs` row and the
   maintainer is asked to run `python3 tools/check_sync.py`.
5. Indentation of Nim code in the patch matches the surrounding code; string anchors are copied verbatim.
6. Each new behaviour has a test with a **hand-computed** expected output; error tests quote text that
   appears in the message you wrote.
7. Cross-file contracts (section 13, hotspots) were checked: callers of changed signatures, `TcSnapshot`,
   keyword lists.

### 14.7 Comment conventions (to communicate across sessions and over time)

Comments are written in English, one or two lines, explain **why / constraint / contract**, not what the code
does, and carry no names, dates or conversation history. Allowed tags (grep-friendly):

| Tag | Meaning | Lifetime |
|---|---|---|
| `# INVARIANT: …` | must not be broken; see ARCHITECTURE section if long | permanent |
| `# CONTRACT(a→b): …` | dependency between files/areas (e.g. "TcSnapshot must mirror TypeChecker fields") | permanent, update when the contract changes |
| `# NOTE(design): …` | non-obvious design decision | permanent |
| `# HACK: …` / `# WORKAROUND: …` | deliberate ugliness and why | until removed |
| `# TODO(claude\|gemini\|maint): …` | a request to a specific party | **delete when done** |
| `# QUESTION(from→to): …` | transient question (answer it in the hand-off) | **delete after answering** |

Rules: never delete or weaken an existing `INVARIANT`/`CONTRACT` comment without the maintainer's
approval; long explanations belong in this document or the decision log (section 17), not in comments; keep
comments short because every pasted source costs tokens; a comment that inside a region touched by two
patches changes anchors — keep tags on their own lines.

### 14.8 Choosing tasks that can run in parallel

Good pairs (disjoint files): language feature in 07/09/10/13/14 ↔ REPL work in 17–24; documentation ↔ anything.
Bad pairs: two tasks that both add a builtin (both touch `BuiltinDocs`, 09, 13); a language change that adds
`TypeChecker`/`VM` fields ↔ any task editing `TcSnapshot`; a task that adds syntax ↔ a task editing highlighter/
completion keyword lists (sequence them: language first, then update the REPL lists).
Rule of thumb: if two tasks share a hotspot file, run them one after the other.

### 14.9 Context packs, notebook sources and the work board

* Build the packs with `tools/pack.py` and give each assistant only what the task needs: this document + the
  affected files (+ `interfaces.txt`). The first line of every pack carries the commit hash (R10).
* For a notebook/project with fixed sources: **re-upload the sources after every merge** and delete the old
  versions — stale sources are the main source of hallucinated APIs. Name uploaded files with the short hash.
* Regenerate `interfaces.txt` after any signature change (maintainer).
* **Work board** (the maintainer edits this table; assistants read it first):

| Task | Session / assistant | Branch | Hotspots touched | State |
|---|---|---|---|---|
| `claude-export-lists` (nashKeywords/nashBuiltinNames/nashBuiltinParams, 35 missing BuiltinDocs rows, check_sync) | Claude | master | 06, 16 | applied (the exported lists exist in 06/16) |
| `TcSnapshot` fix (explicit field list + overload tables) + Tab candidate menu | done outside this workflow (Gemini's attempt at `TcSnapshot` failed) | master | 21, 19, 20 | done; `TcSnapshot` rollback checked in the REPL |
| Use the exported lists in highlight/completion (replace the copies in 17/19) | Claude | master | 17, 19 | open (17/19 still use their own `NashKeywords` / `NashBuiltinFuncs` copies) |
| Named arguments for procs; `HashSet[T]`/`set[T]`/`OrderedSet[T]` (patches `named-args`, `hashset`, `hashset-seqlike`) | Claude | merged to master | 04–11, 13, 14, 16, 17, 19 | done (71 tests green, rev 9) |
| Untyped lambdas (patch `claude-untyped-lambda`) | Claude | master | 04, 07–11 | done (rev 12, 97 tests green) |
| `mitems`/`mpairs`/`mvalues` (patch `claude-mitems`, requires the row above) | Claude | master | 04, 09, 11, 15, 16 | done (rev 13, 97 tests green) |
| Command-call syntax (patch `claude-command-call`, requires both rows above) | Claude | master | 06, 07 | done (rev 14, 97 tests green) |
| Regex bytecode VM & pre-filters (patch `regex-bytecode-vm`) | Gemini | master | 02 | done (rev 23, 109 tests green) |
| Direct single-buffer JSON encoder & single-pass decoder (patch `fast-json`) | Gemini | master | 05, 13, 14 | done (rev 28, 132 tests green) |
| Native date/time (patch `claude-native-times`) | Claude | master | 04b (new), nash, 05, 08, 09, 10, 13, 16, 22, 24 | done (rev 32, 144 tests green) |
| HTML parser, `HtmlNode`, CSS selectors (patches `html-1-dom` … `html-5-polish`, plan in section 18) | Claude | master | 04, 05, 08, 09, 13, 16, 17, 19 (+ new 03b, 03c) | done (rev 40, 184 tests green, status: 18.6) |
| Nim-grade modules, `import`/`from`/`include`/`export` & namespaces (patches `mod-1-isolation` … `mod-10-polish`, plan in section 19) | Claude / Gemini | master | 04, 06, 07, 08, 10, 11, 14, 15, 16, 17, 19, 21, 22, 24 | done (rev 57/59, 231 tests green; status: 19.6) |
| Native standard-library modules: `import times/json/html`, gated builtins, qualified calls & zero-arg `times.now` (patches `mod-import1` … `mod-import5`, plan in section 20) | Claude / Gemini | dev-native_builtin_mod_namespace | 04, 07, 08, 08b (new), 09, 10, 11, 15, 16, 19, 21, 22 | done: rounds 1-5 and follow-ups confirmed at rev 66 (265 tests, 7 REPL tests); rev 67 `mod-import7-cleanup` confirmed green |
| `byte`/`uint8`, sized numerics (`int8..uint64`, `float32`), binary packing/encoding & `FileStream` I/O (patches `bin-1-types-literals` … `bin-4-repl-manual`, plan in section 21) | Claude / Gemini / ChatGPT | feat/binary-streams | 03e (new), 04, 06, 08, 09, 10, 13, 16, 17, 19, 22, 24 | round 1 `bin-1-types-literals` done (rev 89, 317 tests green); round 2 `bin-2-bytes-pack` done (rev 91, 327 tests green); round 3 `bin-3-file-streams` done (rev 92, 333 tests green); round 4 `bin-4-repl-manual` done (rev 94, 336 tests green); section 21 finished |
| Binary follow-up: hardening of sized ints / JSON / uint64 (A `bin-5-hardening`), inline wrap of sized arithmetic (B `bin-6-inline-wrap`), packed `seq[byte]` storage (C `bin-7a-seq-accessors`, `bin-7b-packed-bytes`); plan in 21.8 | Claude (planned; any assistant) | dev-byte_uint8 | A: 04, 05, 06, 09, 10, 13, 16; B: 04, 10, 11, 13, 14, 15; C: every file that touches `vSeq` (04, 05, 13, 14, 15, 17 + others found by grep) | A done (rev 98, confirmed green); B done (rev 100, confirmed green); C1 done (rev 103, confirmed green); C2 done (rev 104, confirmed green); state per round: 21.8.7 |
| Nimony-style unnamed `break` (loops only) and `when isMainModule:` (patches `break-1-loop-only`, `when-1-main-module`; plan in section 22) | Claude (planned; any assistant) | fixBlockBehave_whenIsMain (base `9c80e06`) | R1: 11, 15 (+ 07, 10, 14 if the verification asks for it), 22 manual; R2: 04 (hotspot: one `Stmt` flag), 07, 08 (`ModuleInfo.isMain`), 11, 22 manual (16, 21, 24, 25 unchanged: every start mode goes through `newTypeChecker`) | done: plan (rev 113); R1 `break-1-loop-only` (rev 114) and R2 `when-1-main-module` (rev 115, built on top of R1) confirmed green in one run (rev 116, 389 tests; the REPL transcript n470 not reported); section 22 finished; state per round: 22.7 |
### 14.10 Switching sessions, and occasional parallel work

Sessions mostly run one after another. What makes the switch seamless is the hand-off:

* **Ask for a hand-off note before a session ends** (14.5), even in the middle of a task: branch, base hash, which
  patch scripts were delivered and applied, what is committed and what is not, and the next step. The next session
  gets this note, the current files (R10) and the failing output, if there is any.
* **Patch bookkeeping:** `.nash_patches_applied` and `.patch_backup/` describe one working tree and are
  git-ignored. `requires=[...]` is checked against the patches applied in the current working tree only; after a
  branch is merged its patches are part of the sources and are not applied again.
* **If two branches ever do run at the same time** (not the normal case): give each a different range of test
  numbers in its task brief, and do not let both edit the shared header lines of this file (revision line, "Last
  verified state", work board). Hotspots (14.2) stay at one unmerged branch each.

## 15. Known limitations / roadmap

Not implemented: closure iterators (`.next`), generic type aliases and default type
arguments, generic procs nested in procs, user `++`/`--`, upcasting of
`ref` objects (a `ref ValueError` where `ref Exception` is expected), per-module
type and converter registries (modules have namespaces since section 19, but types, generic types and converters are still global; see the module list below), `$("cmd")` as a shell call (intentionally not supported — it is string conversion).

Known looseness (accepted for now; revisit when convenient):

* Sized numeric types (section 21, rev 88): arithmetic WRAPS around (`byte(200) + byte(100)` is 44, Nim's `-d:danger` behaviour; there is no overflow error; plain 64-bit `int` wraps the same way, `9223372036854775807 + 1` is `-9223372036854775808`, which differs from Nim's default where it raises `OverflowDefect`) and is a little slower than `int` arithmetic (the wrap is done in the VM node, rev 100); `uint64` lives in a signed 64-bit slot and its results carry the flag `Val.vUns` (rev 96), so `<` `<=` `>` `>=`, `div`, `mod`, `/`, `$` / `echo` (also inside a seq, tuple or object), `float(x)`, `sort` and JSON output read a value above 2^63-1 as unsigned (`shr` was always a logical shift); a value that lost the flag (a slot rebuilt by another builtin from `vInt`, or changed in place from an unflagged zero) shows as a signed number again, and `int(x)` of a value above 2^63-1 gives the negative bit pattern; an unsuffixed int literal above `high(int)` is still an error, while `18446744073709551615'u64` and `0xFFFFFFFFFFFFFFFF'u64` are accepted (a decimal literal above 2^64-1 is a LexerError); `shr` on a signed sized type is a logical shift of the type's own width (`int8(-1) shr 1` is 127, rev 98); a suffixed literal that does not fit its type is a LexerError (`300'u8`, `0x1FF'u8`, `128'i8`; `-128'i8` and `0xFF'i8`, the bit pattern -1 as in Nim, are accepted; `-9223372036854775808'i64` is not; an explicit `byte(300)` still wraps as designed); a float converted to an integer type is cut toward zero first, and NaN, an infinity or a value outside the 64-bit range is a RangeDefect (rev 98); `float32` values are rounded to single precision but stored and printed as 64-bit floats (`0.1'f32` prints `0.10000000149011612`); sized values never convert implicitly except literals (no `byte` -> `int` widening: write `int(b)`); since rev 90 `add` / `insert` / `contains` / `find` / `count` convert an int literal for a seq of a sized type and `chr` takes any integer type, but other builtins that take an `int` (indexing with a `byte`, `repeat`, ...) still do not accept sized values (write `int(b)`); `\x` was a plain `x` before rev 88 and `\x` without two hex digits is now a LexerError.
* Binary helpers (section 21, rev 90): a `seq[byte]` made by `toBytes` / `readBytes` / `readStreamBytes` / `readStreamAllBytes` / `fromHex` / `base64Decode` / `pack*`, a `seq[byte]` literal or a `var x: seq[byte]` is packed since rev 104 (one byte per element); one made by another path (`map`, `filter`, `sorted`, `reversed`, `deduplicate`, `zip`, typed JSON, a slice of a non-packed seq) is an ordinary seq of about 24 bytes per element, which is correct and only larger (use the chunked `FileStream` for very big files); `unpackU64*` returns a `uint64` since rev 98 (write `int(...)` for an int); typed JSON integers are range-checked since rev 98 (`fromJson("300", byte)` is a RangeDefect), but a JSON integer above `high(int)` is read as `uint64` only by the typed text path (`fromJson(text, T)`), not from an already parsed `json` value; `pack*` is strict (RangeDefect, no silent truncation) while sized arithmetic wraps; `toHex` of a sized int takes its width from the static type since rev 98 (`toHex(int8(-1))` is `ff`, `toHex(uint64(255))` has 16 digits; a plain `int` keeps the shortest even form; pass `len` for another width); `toHex(x, len)` accepts `len` for ints only; Base64 has no URL-safe alphabet; `add(seq[T], seq[T])` now appends where it used to be a TypeError.
* FileStream (section 21, rev 92): there is no finalizer, a stream that is never closed keeps its file open (use `defer: close(s)`); the handle table only grows (an id is never reused, a closed slot is just `nil`); `closed` is set only by `close` on that object, not by the table; `readBytes` / `readStreamAllBytes` build a `seq[byte]` of the whole range (one `Val` per byte), so read big files in chunks with `readStreamBytes`; since rev 93 n419 / n419b cover `defer: close(s)`, `Process.close` next to `FileStream.close`, `var s: FileStream = nil`, a missing file and a call inside a `func`.
* Unicode: `Rune` is an alias of `string`, so any string is accepted where a `Rune` is expected (no check that it holds one code point), `runes` builds
  the whole seq at once, and there are no grapheme-cluster functions, `unicode.split`/`strip`/`align` variants or `lastRune`; `chr` still only covers 0..255 (use `Rune(code)`).

* HTML (deliberate, section 18.2): entity names without the closing `;` (`&copy`, `&nbsp`) are not decoded (a `&` that is not part of a complete `&name;` or numeric
  entity stays as written); the named table is the HTML 4 set; `:nth-child(an+b of S)` / `:nth-last-child(an+b of S)` (CSS Level 4) are an "unsupported" selector error
  (`:nth-child(an+b)` itself works, and `select("tr.active")[1]` or `:eq(1)` covers the usual need).

* Sets: `keys`, `hasKey`, `values`, `pairs`, `getOrDefault` still typecheck on a set (it is a table underneath);
  `{}` is an empty Table, an empty set needs `initHashSet[T]()`; elements are int, string, bool, enum, float or
  tuple only (no objects/seqs); `fromJson` into a set is not supported; `pop` removes the newest element and
  `filter` returns a set (Nim: arbitrary element / a seq); there is no operator for `symmetricDifference`
  (`-+-` is not lexed as one token); `set[T]`, `OrderedSet[T]` and `HashSet[T]` are the same type and always
  print as `HashSet[T]`; `insert`/`delete` are not provided for sets (`delete` on a seq means an index).
* `sort` / `sorted`: no `order` / `SortOrder` argument and no `cmp` builtin (descending = `sorted(xs).reversed` or a compare lambda; for strings write `(a, b) => (if a < b: 1 elif a > b: -1 else: 0)`); the default order ignores a user-defined `<` (objects need a compare proc); NaN floats compare inconsistently (as with Nim's `cmp`); `sorted` of a set returns a seq, not a set.
* Named arguments: for builtins the names and defaults come from the `sig` text, so a wrong sig breaks the named call of that builtin
  (the positional call still works); `f(x: 1)` and `Point(x = 1)` are accepted although Nim rejects them (tightening needs
  `callNamed` to remember which form was written); a skipped parameter is filled with the callee's own default
  `Expr`, evaluated in the caller's frame, so defaults should be constants or globals (as before).
* The REPL keeps hand-written lists of builtin names (`NashBuiltinFuncs`, `NashBuiltinTypes` in 16): every new
  builtin must be added there too (recipe in 11) until the work-board task for the exported lists is done.
* Modules (section 19; the full list with the rounds that found each gap is in the Round 10 notes of 19.6): `tc.types`, `tc.genericTypes`, `tc.genericProcs` and
  `tc.convs` are global, so two modules must not declare types of the same name (only the clash of two IMPORTED unqualified names is reported), an unqualified
  type ignores `from M import` / `except`, and a converter applies everywhere once its module is loaded; `export` forwards whole modules only; `object of m.Parent`
  is not parsed; `import a as m` + `import b as m` lets the last module win for qualified variables; generic procs of two modules with equal instance signatures
  resolve to the first; `NASH_PATH`, the application's `std/` and absolute paths have no automatic test; in the REPL `from M import <Tab>` does not complete names.
* `when` exists only as `when isMainModule:` (section 22): no other condition, no `elif` / `else`, `isMainModule` is not a value, the REPL highlighter and completion do not know it (D10); a `defer:` in its body ends with the body; the body of a generic proc is kept or dropped by the module that defines the generic (`HomeContext`, 10; not tested).

Known performance costs (found by reading the code, NOT profiled; profile before changing them): every read of a `string` variable
copies the buffer (`Val` holds a Nim `string`, string literals are copied on each evaluation); `return <local>` deep-copies the value
(`cloneFor`); `execStmt` returns an `ExecSig` (about 48 bytes, with a `string` and a `Val`) for every statement; builtins are dispatched
by `case name` at run time; `captureActiveFrames` copies the slots of every active frame when a closure is created; a local declared
inside a block keeps its slot until the proc ends (only the end of a call releases it, section 10 item 13); object fields are found by
NAME (linear `FieldMap` lookup), a typechecker-assigned slot index would remove the lookup but has to cope with case objects,
inheritance and the optional `msg` of exceptions.

`mitems` / `mpairs` / `mvalues` work on a seq or a Table only (not on strings or sets); the iterator-call form is recognised only as the
iterable of a `for` (a user iterator of the same name wins); a closure that captures the mutable loop variable and assigns to it is not
written back.

Planned order (language side): next is the native standard-library modules project (`import times/json/html/re`, 5 rounds, section 20; planned, not started); the Nim-grade import/namespace system is done (10 rounds, section 19; its open gaps are listed above and in the Round 10 notes);
named arguments for procs and builtins, and `set[T]`/`HashSet[T]`, are done too. REPL side: fix `TcSnapshot`, keyword lists, Tab menu
(the `:full_help` manual is done: keep it in sync, section 13).

---

## 16. Glossary of key identifiers

`cfail`, `rfail` (01) · `NType`, `Expr`, `Stmt`, `Val` (04) · `valToStr`, `cloneValueSemantics` (05) ·
`tokenize` (06) · `parseProgram`, `parseStmt`, `parseTypeNode`, `reparseGeneric` (07) · `TypeChecker`,
`resolveType`, `sameType`, `allocVarSlot`, `lookupSym` (08) · `checkBuiltinCall` (09) · `checkExpr`,
`userProcAccepts`, `collectProcCandidates`, `declareProcSym`, `bindIdent`, `coerceTo`, `tryUserBinary`,
`inferGenericCall`, `instantiateGenericProc`, `instantiateGenericType` (10) · `checkStmt`, `checkStmtInner`,
`checkExcBranch` (11) · `VM`, `callProc`, `excToVal`, `excMatches`, `YieldCtx` (12) · `evalBuiltin` (13) ·
`evalExpr` (14) · `execStmt`, `runIterator`, `runExceptBody` (15) · `runInto`, `runScript`, `BuiltinDocs`,
`reportError` (16) · `highlightNashLine` (17) · `getCompletions` (19) · `TcSnapshot`, `evalReplInput` (21) ·
`getFullHelpManual` (22) · `replLoop` (24) · `main` (25).

---

## 17. Decision log (append-only; newest last)

| Decision | Reason |
|---|---|
| Nash targets Nim compatibility; value semantics for seq/Table/tuple/object, references only via `ref object`/`newRef` | match Nim; predictable copies |
| User procs shadow builtins of the same name when types fit | scripts can extend/replace helpers |
| New language features lower to existing AST nodes during type checking (UFCS, operators, converters, generics) | keeps the VM small and fast |
| Flags/fields instead of new enum members; `iterator`/`func`/`converter`/`yield` reuse `tokProc`/`tokReturn` | avoids exhaustive-`case` breakage in files not at hand (highlighter, completion) |
| Legacy `except e:` binds a string; `raise "msg"` stays valid (as `CatchableError`) | do not break existing scripts/tests |
| Iterators are inline (Nim default); closure iterators and `mitems` aliasing deferred | needs coroutines / aliasing; low value for scripts |
| `$"cmd"` runs a command, `$(expr)` is string conversion; `$("cmd")` is **not** a shell call | `$(expr)` is used everywhere; use `sh("cmd")` when parentheses are wanted |
| Custom operators: precedence by first character; `*-`, `=-`, `==&`, `=@`, `=$` keep old lexing | keep `a*-1`, `x=-1`, `x=@[..]`, `y=$"cmd"` working |
| Generics by monomorphization with token re-parse per instance; non-generic overload wins ties | simplest correct design on a tree-walking VM |
| Collaboration: independent Claude sessions (mostly one after another, e.g. when a quota runs out), one feature branch per task merged into an always-green `master`; patch scripts; tagged green merges (Gemini paused, may return) | chat-only workflow; sessions share only this file, the code and the hand-offs |
| Sets are a flagged Table (`NType.tabIsSet`, `TabRef.isSet`): one type for `HashSet`/`OrderedSet`/`set`, insertion order, `{a, b}` literal = `ekTableLit` with nil values | R9 (no new enum members), reuses all table code, deterministic output |
| Set operators (`+ - * < <= > >=`) are lowered to calls of the set builtins during type checking | the VM needs no set operator code |
| Named arguments are arranged per overload candidate inside `userProcAccepts` and lowered to a positional call; builtins deferred | VM unchanged; overload resolution stays the single choke point |
| A call releases its register frame when it ends (`releaseFrame`) | values of finished calls stayed reachable from `vm.regs`, so memory was never returned |
| Object fields are a `FieldMap` (ordered list), not an `OrderedTable` | a table allocated ~1-2 KB per instance (plus a temporary one per constructor call); objects have few fields |
| `x.builtin(a)` keeps its `ekDot` form; the receiver-first argument list is cached in `Expr.callUfcsArgs` | rewriting builtins to plain calls would touch every builtin's typing rule; a per-site cache removes the per-call allocation |
| `for x in <seq>` iterates the live seq (length fixed at start) instead of a copy; tables keep the snapshot | copying a big seq (strings deep) before every loop was costly; Nim forbids changing a seq while iterating it |
| `callProc` reserves the callee frame before evaluating the arguments and stores them straight into it | a nested call in an argument then builds its frame above it; removes the per-call `argVals` allocation |
| `FieldMap` keys are interned (shared) names | every object instance used to own a heap copy of each of its field names |
| In hot VM paths never bind a heap-owning element of an AST seq/field with `for x in ...` or `let x = seq[i]` (use index access) | perf on `fib(35)`: the copy of `s.ifBranches` entries and of `ProcParamType` showed up as allocation, `rememberCycle` and `eqcopy_`/`eqdestroy_` time; first profile top: `evalExpr` 25%, `callProc` 11%, `=destroy(Val)` 11%, `execStmt` 11% |
| Untyped lambda parameters are never inferred from the body; the expected proc type is pushed down (`hintLambda`, `Expr.lamHint`) before the lambda is checked | Nim-like (`sugar`) lambdas without a bidirectional inference engine; generic calls check lambdas last so that `T` is already bound |
| `mitems`/`mpairs`/`mvalues` are a copy-back `for` loop (`Stmt.forMut`, `execMutFor`), not aliasing references | value semantics without `var` references; the write-back in a `finally` keeps partial changes on `break`/`return`/exceptions like Nim's aliasing would |
| Command calls are parsed at statement level, as the right-hand side of `=`/var/let/return/discard, as the condition of `if`/`elif`/`while` (rev 70), and (rev 73) as the right operand of a binary operator, after a prefix operator and as the iterable of `for`, and (rev 75) as an argument of `echo`; they need whitespace + an unambiguous argument start (`Token.spBefore`); `foo -x` stays binary, and in operand position `[` does not start an argument | the maintainer checked with Nim 2.4.3 that `1 + foo a`, `b == foo a`, `if 2 == plusOne 1:` and `echo 1 + plusOne 1` are valid (this replaces the earlier decision that a command call never appears inside a larger expression); the extra positions were parse errors before, and the `[` rule keeps `5 + xs [1]` an index |
| `name"text"` / `name'text'` with no whitespace is a call `name(r"text")`, made by the lexer (rev 73) | Nim's generalized raw string literal; the token stream is the same as for `re"..."`, so the parser, checker and VM need no change |
| Named arguments of builtins are arranged in the type checker from the `BuiltinDocs` `sig` text (parameter names, parsed default expressions); 09/13 stay positional | one source of truth for builtin signatures, no per-builtin change; same lowering as user procs |
| `!cmd` completion takes command/variable names from `bash -c 'compgen ...'` and file names from the native `completeFilePath`; the ghost hint skips bash | the user's shell knows its commands; a process per key press would make typing lag |
| The `:full_help` manual is a markup text rendered at run time, with builtins and keywords generated from the tables | the hand-written builtin list of the old manual had already fallen behind; generated parts cannot |
| `'...'` is an ordinary string literal (no char type); `&'..'`, `r'..'`, `re'..'` follow, `$'..'` does not | the maintainer will not add a char type, so `'` can spare escaping `"`; `$'a'` already means `$` applied to a string |
| Regex AST compiles to a flat bytecode program (`RxProg` / `RxInst`) run by an explicit-stack VM with `firstBytes` bitmap, anchor (`^`/`\A`) and required-literal pre-filters | removes per-step `RxCont` heap closures and quantifier `positions` seq allocations while keeping the parser and external regex API unchanged |
| A `(` that holds statements is lexed with soft line-break tokens that a post-pass keeps only for that paren (marker lexeme `(;`, flag `ekBlock.blkNoScope`); no new token or expression kind | Nim's `(var b = 1; b)` shares the enclosing scope; the post-pass leaves every other bracket's token stream unchanged, and a flag avoids new enum members (R9) |
| `Rune` is an alias of `string` (a string of exactly one code point) and the `std/unicode` calls are qualified (`from std/unicode import nil`) | the maintainer will not add a char type; an alias needs no new `TypeKind`/`ValKind` (R9) and makes `seq[Rune]`, `find`, `==`, `&`, `join`, `echo` work with no other change; qualified calls cannot clash with Nash's own identifiers |
| `toJson`/`toJsonPretty` serialize `Val` directly into a single string buffer (`valToJsonStr`) and `fromJson`/`parseJson` use a single-pass cursor parser (`fromJsonFast`/`parseJsonFast`) with zero-allocation skipping of unknown fields | avoids allocating and destroying an intermediate `JsonNode` tree on every `toJson` and `fromJson` call and avoids `std/streams` lexer overhead |
| Date/time are native object/enum values with a fixed field layout, operators lowered to internal builtins | no new TypeKind/ValKind (R9); Nim's std/times only for the clock and the local UTC offset, so DST is right and the calendar math is ours (checked against Python); an embedded or `.nash` library was rejected: the import/search path is not settled and a prelude would cost startup time |
| HTML support is ONE opaque reference type `HtmlNode` (`tkHtml`/`vkHtml`, `isRef`, nil = `vkVoid`) whose engine is pure Nim in `03b`/`03c`; a query result is a plain `seq[HtmlNode]` | follows the `Process`/`Regex` handle pattern, reuses every seq builtin, keeps the engine testable without Nash; no new syntax and no per-kind node types (R9) |
| CSS selectors are compiled to a small structure and matched right-to-left by our own engine (03c), with `:has` relative selectors and jQuery `[a!=v]`; a bad selector is a catchable `ValueError` | no regex-based or string-splitting shortcuts (they break on combinators, quotes and `:not()`), pure Nim so it can be tested without Nash, the error message names the selector and position |
| The round 3 HTML builtins take a node OR a `seq[HtmlNode]`; per-node results are merged in document order without repeats (`travDocOrder`, 03c); `parents` and `prevAll` return that set in REVERSE document order (nearest first for one node, like jQuery) | no new type (18.2), a plain seq keeps `map`/`filter`/`for` working; ancestors nearest-first is what jQuery users expect |
| The jQuery positional pseudo-classes are a LIST filter on the last compound of a top-level selector (`CssCompound.posPseudos`, `cssPickFrom`/`cssApplyTail`), never a per-element test; they are errors inside `:not/:is/:has`, before the last compound, and before a `.class`/`#id`/`[attr]` of the same compound | they index a result list, which the right-to-left per-element matcher cannot express; the restriction leaves that matcher untouched, and chaining (`doc.select("ul").select("li:first")`) covers the rest |
| The HTML mutators (`setAttr removeAttr addClass removeClass toggleClass setText setHtml remove append prepend before after replaceWith`) need a `var` receiver: a variable declared `var` or an element/field of one (`htmlRecvMutable`, 09); a `let`, a call result and a property-style accessor such as `n.parent` are a TypeError. The node that is INSERTED is not checked | the maintainer wants `let` to mean read-only; `isMutableLVal` alone accepts `n.parent` because an HtmlNode is a ref, so it would let `let n` mutate through an accessor; moving a node out of its old tree is an effect of the insert, not a second mutation to declare. Loop variables are not `var` (7.3): use `for x in mitems(xs)` over a `var` list |
| A node has at most one parent: inserting an attached node MOVES it; inserting a node into itself or a descendant, a document node, or anything into a void/text/comment node is a ValueError (`HtmlError` in 03b), and a failing call changes nothing (all checks run before the first change) | keeps `parent` and `kids` consistent so the iterative engines (03c) never see a cycle; a half-applied multi-node insert would be impossible to reason about |
| `setText` and `newText` store the string as ONE text node (escaped on output); only `setHtml` and `parseHtmlFragment` parse HTML | no injection surprises when a scraped string is written back; the two meanings stay explicit |
| The HTML selector engine keeps a per-query sibling index (`cssQueryBegin`/`cssQueryEnd`, `cssPosOf`) instead of a per-element cache or an id/class pre-filter | the only super-linear cost found by reading was the sibling scan of `:nth-*`, `+` and `~`; the index lives only while a query runs so DOM changes between queries can never leave it stale |
| `loadHtml(url)` shells out to `curl` into a temporary file (http/https only, `--` before the URL, 50 MB cap); no HTTP client in Nash | the maintainer wants URLs without an HTTP stack; the temporary file keeps curl's messages out of the page and gives a clean exit code |
| `fromHtmlTable` expands colspan/rowspan by default (`expandSpans = false` gives one entry per cell); `htmlToJson` has a fixed shape (`type`, `tag`, `attrs`, `children`, `text`) | a grid with aligned columns is what table users expect (pandas does the same); the fixed JSON shape is easy to index and to feed back to `fromJson` |
| The named-entity table is the HTML 4 set (252 names plus `apos`), sorted, with a binary search and a `static` order check | complete for real pages without shipping the 2231 HTML 5 names (many have several code points or no `;`); sorting makes the lookup O(log n) |
| Entity names without `;` (the 106 legacy HTML 5 names such as `&copy`) and `:nth-child(an+b of S)` are NOT implemented, and `:nth-*` stays on the per-query sibling index | the maintainer wants the finished binary under 5 MB (10 MB at most) and Nash is an interpreter first, not a complete HTML parser: both features are rare in scraping, the entity rule needs context-dependent handling (in an attribute `?a=1&copy=2` must stay as written) where a mistake silently alters URLs, and `of S` would need a per-selector sibling count that the index of round 5 does not have (back to O(n^2) on long lists). Do not propose them again unless a real page needs them |
| `discard expr` is a statement of its own kind (`skDiscard` with `discardExpr`), not an `skExpr`: the expression is type-checked and evaluated, the value is dropped; a bare `discard` has a nil `discardExpr` and does nothing | it is never a block-expression tail (`isValue`) or an implicit proc result, which an `skExpr` could become; an exception raised inside the discarded call propagates as in Nim |
| The module system is compile-time only: every file gets a `ModuleInfo`, `m.x` / `m.f(a)` / `m.T` are rewritten in place to bound `ekIdent` / `ekCall` / plain type names, and all module globals live in the one `vm.globals` | R9 (no `tkModule` / `vkModule`), zero run-time cost; the VM changed in one place only (`include` runs in place) during the ten rounds |
| `*` export is opt-in per module: ONE `*` makes the module strict (only starred names, and the enum members of a starred enum, are exported), a module without any `*` exports everything; the main script is never strict | the helper modules written before `*` existed (and their tests) keep working unchanged while a module that wants Nim's rule gets it; a pre-scan is needed because a later `*` also makes the earlier declarations private |
| `from`, `include` and `export` are keywords lexed as `tokImport`; all forms share `skImport` and `ImportItem.kind` (0-5) | R9: no new `TokKind` / `StmtKind`, so the highlighter, completion and every exhaustive `case` stayed untouched |
| `include` checks the file in the includer's scope and does NOT switch `tc.curFile` | private object fields and `SymInfo.ownerFile` compare with `curFile`; an included declaration belongs to the including module, as in Nim. Cost: an error inside an included file names the includer's file with the included file's line |
| `export M` forwards a whole module (`ReExport` merged by `buildModuleExports`), not single symbols | one table merge reuses every qualified lookup unchanged; `export m.sin` would need per-symbol tables and a decision on `from M import a` + `export M`. Do not propose it without a real need |
| `resolveImportPath` (11) is the only module resolver; its normalised absolute path is the key of `tc.modules` / `tc.loadedModules` / `tc.loadingStack`; order: file directory, its `lib/`, working directory, `NASH_PATH`, application `std/` and `lib/` | one module = one key however it was reached (`../`, two directories); the project's own `lib/` must win over a stray file in the working directory |
| Types, generic types, generic procs and converters stay in one global registry (`tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`); only the clash of two imported unqualified names is reported (`Ambiguous type`) | a per-module registry would need unique internal type names (`sameType` compares names, generic instances are cached by `Name[args]`, a qualified constructor is rewritten to the plain name) and touch every `NType` consumer; deferred, see the Round 10 notes. Do not propose a quick fix |
| `ManualSource` (22) is checked by `tools/check_sync.py` (check 6): 78 columns, numbered headings, one `@@KEYWORDS@@` and one `@@BUILTINS@@`, closed code fences | the pager counts lines, so a long line breaks the layout; the width rule of section 13 was only a convention and had already been broken once |
| (plan, section 20) A native standard-library module is a `ModuleInfo` with a flag and a name list, no file and no scope entries; `import html` binds it through the normal `ImportBinding` filters, `html.f(x)` is rewritten to the plain builtin call, the VM never sees it | reuses the finished module machinery (`as`, `except`, `from ... import`); zero run-time cost; R9 (no new enum member) |
| (plan, section 20) Which builtins belong to which module is ONE table in a new file `src/08b_std_modules.nim`, checked against the `category` of `BuiltinDocs` by `tools/check_sync.py` | `BuiltinDocs` (16) comes after the type checker in the include order, so the checker cannot read it; a checked table cannot drift, like the keyword lists |
| (section 20, rev 64) Requiring `import` for `times`, `json`, `html` is the single default with no CLI flags; `re`, `unicode`, `os`, `osproc`, `sets` stay always-available core; qualified zero-arg `times.now` works without `()`; `export` of a native module forwards its names | matches maintainer decisions A-E in 20.3 |
| (rev 61, section 20) (the transition switch `gStrictStd` / `--strict-std` was removed in rev 64) The gate is `nativeVisible` (08b) called from `checkBuiltinCall` (09), qualified calls bypass it with `viaModule` / `Expr.callStd` / `Expr.fjStd` | `runScript` / `checkScript` (16) build their own checker, so a global avoids touching 16; a re-check of a rewritten `html.f(x)` (6.2) must pass the gate under `import html as h`, which only a flag on the node can guarantee; `import html as h` hides the bare names like Nim |
| (rev 62, section 20) Native types are gated by NAME only (`requireNativeType`), native enum constants by `checkNativeConst` on the first visit of an identifier; a native module carries its types and enum constants so qualified use needs no new code; the import filters apply to type and constant names like builtin names (`from times import now` does not offer `DateTime`) | a value of a native type needs no import (a module can hand a `Month` to a script); `tc.types` stays ONE global registry (19.2), so the gate must read the current module's bindings, not `tc.types`; same filter meaning as Nim's `from M import a` |
| (rev 63, section 20) The REPL shows a native module through the tables of a file module and reads the names without a scope entry (builtins, the `times` constants) from the 08b registry; the identifier completion filters native names with the predicates of the type checker (`nativeVisible`, `nativeOwnerVisible`) | one source of truth (08b): completion, inspection and the gate cannot drift; no new `TypeChecker` field, so `TcSnapshot` is untouched; the highlighter needs nothing because a native alias is a key of `moduleAliases` |
| (rev 76, section 9) `walkFiles` uses its own matcher (`src/03d_glob.nim`) instead of Nim's `walkFiles` / OS `glob()`; extended glob is always on; `**` is a globstar that skips hidden and symlinked directories; results are sorted per expanded pattern and keep the brace order | one behaviour on every platform (Nim's call is `glob()` on POSIX and `FindFirstFile` on Windows, with no braces, `**` or extglob); extglob is always on because a literal `?(`, `*(`, `+(`, `@(` or `!(` in a file name is rare and can be escaped, and a switch would need a second parameter (09); the Zsh-only extras (qualifiers, `(#i)`, `<n-m>`, Zsh's `***/`) are skipped like other features that only add size; `***` (rev 80) is our own spelling of "`**` including hidden directories" (a switch like `dotglob` would need a second parameter in 09) |
| (rev 78, section 9) `globMatch(word, pattern)` and `globFilter(words, pattern)` are two builtins with the word first and path semantics (`*` stays in one path part, `**` crosses directories, hidden names need a dot); a `seq` pattern means "any of" | one pattern language for the disk and for text (`globMatch(p, w)` agrees with `walkFiles`); two names keep the typing and the error messages simple; word-first matches `startsWith` / `contains` / `replace` and UFCS, and swapping two strings would otherwise fail silently; the fnmatch style where `*` crosses `/` has no `**` and would differ from `walkFiles` |
| (rev 83, section 9) `sort` / `sorted` are core builtins (no import) for seq AND set; the default order exists only for int, float, string, bool, enum and tuples of those (`sortableType` / `cmpVals`), everything else needs a compare proc; `sorted` returns a seq, `sort` of a set rewrites its insertion order; the sort runs on a copy and the container is written afterwards | Nim's `sort` / `sorted` are core `algorithm` procs, so no gate (20.2 item 9 keeps `re` / `sets` / `os` core too); a set has only its insertion order, so sorting it in place is the one meaningful reading, and a seq result of `sorted` is what Nim's `sorted(toSeq(s))` gives; no `<` lookup for user types because it would need the `tryUserBinary` machinery inside the builtin typing rule (09) and a VM call per comparison; the copy keeps a raising compare proc from leaving a half-merged seq |
| (rev 88, section 21) Arithmetic and unary `-` / `not` on a sized type compute with the ordinary fast op and the node is wrapped in a call of the conversion builtin (`byte(a + b)`, `wrapSized` in 10); compound assignment on a sized variable is rewritten to `a = a op b`; mixing two different int types, or float32 with float, is a TypeError; an int/float literal converts to the type of its operand / target (`litToSized`, range-checked), also for a seq literal and for a literal argument of the chosen overload (matching uses the pure `litFitsDeep`) | wrap-around with zero VM change (R9, `14` untouched); the literal rules are the ones Nim has and keep `describe(5)` choosing the `int` overload; the explicit-conversion rule avoids silent widening bugs |
| (rev 88, section 21) A literal suffix is lexed into `<type> ( <number> )` (like `f"x"`), the six `ekCall` builtins `byte` .. `float64` do the masking at run time | no new token / AST kind (R9); the cost is that an out-of-range suffixed literal wraps instead of being a compile error |
| (plan, section 21) `byte`/`uint8` and sized numerics (`int8..uint64`, `float32..float64`) use `NType` subkind fields (`intBits`, `isUnsigned`) on `tkInt`/`tkFloat` and stay unboxed in `vkInt`/`vkFloat` at runtime; `FileStream` is a handle-backed `tkObject` (`isRef = true`) | obeys R9 (zero new `TypeKind`/`ValKind` enum members); keeps `evalExpr` `FastBinOp` dispatch untouched with zero branch-misprediction overhead on 64-bit CPUs while enabling Nim type compatibility, overload distinction, binary packing, and streaming I/O |
| (rev 90, section 21) `pack*` raises RangeDefect for a value outside its field instead of truncating; `unpack*` returns `int` / `float` (not sized types); `toHex` is lower case and, for an int without `len`, gives the shortest even number of digits; an unpack past the end is an IndexDefect | binary formats are where silent truncation corrupts data; plain `int` results mix with ordinary arithmetic without `int(...)` and without wrap-around surprises; the lower-case bytes form is the one the plan documents |
| (rev 90, section 21) `add(seq[T], seq[T])` appends the items, decided at run time from the static types of the arguments (`addAppends`, 13); `litToSized` is forward-declared in 09 so builtins can convert literals | the plan's own example `packet.add(packU16BE(...))` needs it and Nim has it; no new builtin name, no AST rewrite, `14` / `15` untouched |
| (rev 92, section 21) A `FileStream` value holds only an `id`; the open `File` is in the handle table of `03e` (`BinStream`), ids are never reused and a closed slot is `nil` | every copy of the value is the same stream; a stale or forged id fails cleanly instead of reaching another file; `03e` stays free of Nash types and can be compiled on its own (the Nim type is not called `FileStream` because `std/streams` exports that name) |
| (rev 92, section 21) The stream builtins (`flush`, `atEnd`, `seek`, `getPosition`, ...) are claimed only when the first argument is a `FileStream`, and `close` extends the existing `Process` branch in 09 and 13 instead of adding a second label | those names are common and a user proc may use them; `check_sync.py` reports duplicate `case` labels (a compile error) |
| (rev 92, section 21) A short read near the end of a file is not an error (`readStreamBytes` / `readStreamStr` give what is there, empty at the end), but `readStreamLine` at the end is an IOError; a position past the end is allowed, a negative one is an IndexDefect; an unknown mode is a ValueError raised before the open | follows Nim's `readBuffer` / `readLine` / `setFilePos`, so a chunked loop `while not atEnd(s)` needs no error handling |
| (rev 93, section 21) The `unpack*`, hex and Base64 names are offered after a `string` and after a `seq[byte]` only, from small constant lists in 19 (`BinStrMethods`, `BinSeqMethods`, `BinUnpackMethods`, `FileStreamMethods`); `check_sync.py` check 8 covers the `FileStream` list | `extraMethodsForType` skips string receivers (it would flood `s.<Tab>`) and a seq[int] must not offer `unpack*`; the byte test is the type (`intBits == 8 and isUnsigned`), not a name; the `FileStream` list is the one that can drift when a stream builtin is added |
| (rev 95, section 21) Overflow wraps for every integer type, sized or not; no `OverflowDefect` is raised by `+ - *` | the plain `int` already wrapped before section 21 (checked in the REPL), so raising for sized types only would make `int8` stricter than `int`; raising everywhere would touch every test and the hot path | Known difference from Nim (default overflow checks); revisit only as its own project, not inside the binary work |
| (rev 96, section 21) A uint64 result carries the flag `Val.vUns` (a bool in the `vkInt` branch, no new `ValKind`, R9); only the uint64 conversion and `u64div` / `u64mod` set it, and `valToStr`, `writeValJson`, `cmpVals` (so `sort`) and `float` / `float32` / `float64` read a flagged negative slot as unsigned; `int(x)` returns a new unflagged `Val`. `<` `<=` `>` `>=` on uint64 are rewritten in 10 to a signed compare of `x xor low(int)` (existing fast ops); `div` / `mod` / `/` to the internal builtins `u64div` / `u64mod` / `u64float`, which are not typed in 09 (like `timeAdd`), so they need no `BuiltinDocs` row | `Val` has no type at run time, so printing a `seq[uint64]`, a tuple or an object field cannot be fixed by the checker alone, and `echo` / `$` / interpolation all end in `valToStr`; the flag sits next to `vInt` in a branch that is not the largest one (`vkEnum` / `vkStr` are 16 bytes), so `Val` should not grow (check `sizeof(Val)`); the compare and division rewrites need no VM change and cost nothing for `int` | A value that loses the flag (another builtin that rebuilds an int from `vInt`, an in-place change of an unflagged zero) prints as signed again, as before this rev; `float32` printing (`0.1'f32` shows 64-bit digits) could use the same mechanism |
| (rev 97, section 21.8) `Val.vUns` stays advisory: `==` and `hash` on `Val` do NOT read it | the flag can be lost (see the row above), so an equality that depends on it would make equal numbers unequal; the static types already keep `Table[int, _]` and `Table[uint64, _]` apart | If a future `any`-typed container appears, compare by static type, not by the flag |
| (rev 100, section 21.8) Sized arithmetic is no longer wrapped in a call of the conversion builtin (replaces that clause of the rev 88 row): the node carries `Expr.wrapBits` / `wrapUns` and `evalWrapped` (14) applies the wrap | the builtin dispatch made a sized loop about 2.6 times slower than the `int` loop | A new operator on sized types needs a branch in `evalWrapped`; a pass that rebuilds a checked node must copy both fields |
| (rev 98, section 21.8) `unpackU64LE` / `unpackU64BE` return `uint64` (flag set); this replaces the `unpack*` returns `int` clause of the rev 90 row for these two builtins only; the other `unpack*` stay `int` / `float` | a value above 2^63-1 printed negative unless the script wrapped it in `uint64(...)`; the type now says what the data is | Scripts that assign the result to an `int` write `int(x)` (a compile-time TypeError otherwise) |
| (rev 98, section 21.8) `toHex(x)` of a sized int takes the width of its static type, a plain `int` keeps the shortest even form (`toHex(255)` is `ff`, `toHex(-1)` has 16 digits) | D7 of 21.8.2 said 16 digits for `int` too, but `toHex(255)` is `ff` in the manual, in `BuiltinDocs` and in n407 (rev 90), and nothing showed that this was meant to change; a sized int has a width worth printing | The width is added by the checker as the `len` argument (a literal), so a call through any path that skips the checker keeps the old form |
| (rev 98, section 21.8) A hex / binary / octal literal with a suffix may use all the bits of its type (`0xFF'i8` is -1), a decimal literal must fit the range (a decimal literal of a signed type may be one larger after a unary minus: `-128'i8`); `int64` decimal literals stop at `high(int)` | D3 asked for a LexerError beyond the range and listed `0x1FF'u8`, `-129'i8`; Nim reads a hex literal with a signed suffix as a bit pattern, and rejecting `0xFF'i8` would break scripts that follow that habit | The unary minus is recognised from the previous token (`litNegated`, 06): `x - 128'i8` is an error, `x = -128'i8` is valid |
| (rev 103, section 21.8) The seq accessors of round C1 are templates that expand to the plain `data` access | a refactor must not change behaviour, copies or speed; C2 replaces the bodies | Do not read C1 as the final API shape: C2 turns the templates that differ per mode into procs |
| (rev 104, section 21.8) `sqItems` (an iterator) is replaced by the template `sqEach(seq, x): body` | an iterator that yields `lent Val` cannot yield the temporary `Val` of a packed byte (compile error: the local escapes its frame); one that yields `Val` copies every string element of an unpacked seq (measured on Nim 2.4.3: 0.26 s against 0.027 s for 20 passes over 1000000 strings) | The body is expanded twice (once per mode), so keep bodies short; `break`, `continue` and `return` work as in a `for` |
| (rev 104, section 21.8) Read-only builtins that need a `seq[Val]` (`elemsOf`, `reversed`, `zip`, `deduplicate`) call `sqCopyElems`, which never changes the mode; only `sqElems` converts a packed seq in place (D8 I5 fallback) and it is used only for `seq[string]` arguments | `foldl`, `any`, `all`, `sort` of a 10 MB buffer would otherwise turn it into 240 MB for good; `sort` writes back with `sqAssign`, which packs again when every value is a byte | `sqCopyElems` of a packed seq still allocates the expanded `seq[Val]` for the duration of the call |
| (rev 110, section 19.4) Imports are searched next to the real file of a symbolic link; module paths stay as reached and `knownPath` (11) maps another link to the same file onto the first path | a linked script must find its own modules; keeping the reached path leaves `curFile`, `ownerFile` and `getScrLibPath(false)` as they were and needs no new `TypeChecker` field (no `TcSnapshot` change) |
| (rev 98, section 21.8) Typed JSON: an integer outside the range of its target type is a RangeDefect (`'300' is out of range for byte`), also for Table keys and for plain `int` beyond the int64 range; `uint64` reads 0 .. 2^64-1 from text | silent wrong values (`fromJson("999999", byte)`) are worse than an error | An integer above `high(int)` inside an already parsed `json` value is a float there, so `uint64` cannot be read exactly from it |
| (rev 97, section 21.8; done in rev 98) A suffixed literal out of range (`300'u8`) is a LexerError, `shr` on a signed sized type is a logical shift of its own width, float -> integer conversions are defined for every input (RangeDefect outside the 64-bit range), `toHex` takes its width from the static type, `unpackU64LE/BE` return `uint64` (round A) | these were known limitations (15) or reviewer findings verified in the sources; each follows Nim or removes a silent wrong value | `300'u8` and `shr` change documented behaviour: tests n401 / n403 may need edits; `byte(300)` (explicit conversion) keeps wrapping by design |
| (rev 97, section 21.8) Planned: packed storage for `seq[byte]` is a representation optimisation of `SeqRef` (a mode flag + a `string`), NOT a type: every reader accepts both modes, only the producers decide; no new `ValKind` / `TypeKind` (R9); done in two patches, first all accesses through accessor procs with no behaviour change (C1), then the new representation (C2) | `vSeq` is touched in about 130 places in six files (some files not yet seen), so changing the representation and the access sites in one patch cannot be reviewed without a compiler | C1 is the safety net: if C2 fails, C1 stays and costs nothing |
| (rev 114, section 22) An unlabelled `break` leaves the innermost loop only; a `block` is left with `break <name>`; a proc / lambda body starts with no loops and blocks around it; Q1-Q5 answered with the defaults (no compatibility flag, `isMainModule` not a plain bool, no `else:`, REPL / `-e` / stdin / `:load` are main, no scope) | the Nimony rule is the coming standard and Nash is young; Nim 2.4 behaviour is the one that is dropped | Scripts that used a bare `break` to leave a block change silently when a loop is around it (`tools/scan_break_in_block.py` lists them), and fail to compile otherwise; D11 / D12 are small fixes found while reading the checker |
| (rev 115, section 22) `when isMainModule:` is recognised by `parseStmt` (07) as an `skGroup` flagged `Stmt.whenMain`; the checker (11) empties the body unless `tc.curModule.isMain`, a flag on the root `ModuleInfo` set once in `newTypeChecker` (08); the VM is unchanged | every start mode (script, `-e`, stdin, `-i`, REPL, `:load`, `:reset`) already builds its checker with `newTypeChecker` and runs the main program in the root module, so no start mode needed work; deciding in the checker (not the parser) needs no parse parameter at the call sites and works in any statement position; a flag on the shared `ModuleInfo` object needs no `TcSnapshot` field | a new field on `Stmt` (04) and on `ModuleInfo` (08), both hotspots; a `defer:` in the body ends with the body; no highlighting or completion for `when` |


---

## 18. HTML parser + jQuery-like queries (`HtmlNode`) — roadmap and status

**Read this section first when you continue the HTML work in a fresh chat.** It is the shared memory of the whole workstream
(rule R8: every round's patch updates the status board in 18.6 and anything else that changed here).

### 18.1 Goal

Builtin, dependency-free HTML parsing and CSS-selector queries in the spirit of jQuery / BeautifulSoup:

```nim
let doc = parseHtml(readFile("page.html"))          # or loadHtml("page.html")
for a in doc.select("ul.menu > li a[href^='http']"):   # CSS selector -> seq[HtmlNode]  (round 2)
  echo a.text.strip(), " -> ", a.attr("href")
let title = doc.selectFirst("h1")                    # nil when nothing matches
if title != nil: echo title.text
```

### 18.2 Design decisions (do not "fix" these, section 10 style)

1. **One new opaque type `HtmlNode`** (`tkHtml` / `vkHtml`, handle-style like `Process`/`Regex`, appended LAST in the enums). It is a **reference**
   (`tHtml.isRef = true`), so `n == nil`, `isNil(n)`, `var n: HtmlNode = nil` work and the nil node is `Val(kind: vkVoid)` like every `ref`.
   A node of ANY kind (document, element, text, comment, doctype) is an `HtmlNode`; `nodeKind(n)` tells them apart. The type is called
   `HtmlNode` (not `Node`) so user programs may still declare their own `Node`. DOM nodes are shared, never copied by assignment (like Nim's `XmlNode`).
2. **A query result is a plain `seq[HtmlNode]`**, not a special "selection" type: everything Nash already does on seqs (`map`, `filter`, `for`,
   `len`, indexing, `[0]`, `[^1]`) works on it. jQuery-style chaining is provided by builtins that ACCEPT either one node or a `seq[HtmlNode]`
   (round 3), e.g. `doc.select("ul").select("li")`.
3. **Pure Nim engine, no dependency on Nash types**: `src/03b_html_dom.nim` (DOM + lenient parser + serialiser, included before 04 so `Val` can hold
   it) and `src/03c_css_select.nim` (selector parser + matcher, round 2). Both can be compiled and tested standalone.
4. **The parser never fails** (browser-like leniency) but is not a full HTML5 tree builder: no synthesised `<html>/<head>/<body>/<tbody>`, no
   re-parenting of misnested formatting tags. Implemented: void tags, raw-text tags (`script style textarea title`), comments, doctype, implied
   end tags (`li dt dd tr td th thead tbody tfoot option optgroup p`), stray end tags ignored, `<x/>` honoured as self-closing for any element,
   attribute names lower-cased, entities (the HTML 4 named table plus `&apos;`, each needing its `;`, and numeric).
5. **Builtins are named for Nash, not for jQuery** (`$` is Nim's stringify and `.find` is taken): `select`, `selectFirst`, `attr`, `text`,
   `innerHtml`, `outerHtml`, `children`, `parent` ... All are UFCS-able and also work without parentheses (`n.text`).
6. Selectors follow CSS3 + the jQuery extensions listed in 18.4. Parsed selectors are cached (like `rxGet` for regexes).
7. Serialisation: `outerHtml`/`innerHtml` re-escape text (`& < >`) and attribute values (`& "`); `script`/`style` text is written raw; void tags get no end tag.
8. `echo node` prints the outer HTML; the REPL shows a short summary (`<HtmlNode a#id.cls (2 children)>`, `htmlSummary` in 03b).
9. **Mutation (round 4): `var` receivers, one parent per node.** The mutators need a `var` receiver: `let doc = ...; doc.setText("x")` is a TypeError, so write
   `var li = doc.selectFirst("li"); li.setText("x")` and loop with `for li in mitems(items)` (a plain loop variable is not a `var`, 7.3). `doc.selectFirst("li").setText("x")`
   and `n.parent.setText("x")` are errors too (a call result and an accessor are not variables). Inserting an attached node MOVES it; a failing call changes nothing.
   `select` results stay snapshots (plain seqs), so removing nodes while looping over one is safe.
10. **`loadHtml(src, timeout = 30)` takes a file path OR an `http://`/`https://` URL** (round 5). A URL is fetched by `curl` (no HTTP stack in Nash) into a temporary file; failure is an
    `IOError` that quotes curl's message, a timeout outside 1..3600 a `ValueError`. Cookies, headers and POST are not supported: use `shOut("curl ...")` and `parseHtml` for those.
11. **`fromHtmlTable(n, expandSpans = true)` returns `seq[seq[string]]`** (round 5): one inner seq per `tr` of THAT table (a nested table is not part of the rows, its text is part of its cell), cell
    text = `text` with white space collapsed. Header cells are ordinary cells (`rows[0]` is the header row when the page has one). With `expandSpans` a colspan/rowspan cell fills every position it covers (capped at 1000 per
    attribute; `0` and garbage count as 1); a table that would expand to more than 2,000,000 cells is a ValueError.
12. **`htmlToJson(n)` exports a tree as `JsonNode`** (round 5): `{"type": "element", "tag": "a", "attrs": {"href": "x"}, "children": [...]}`, text/comment/doctype nodes `{"type", "text"}`, a document
    `{"type": "document", "children": [...]}`; a `seq[HtmlNode]` gives a JSON array. Attribute order is the source order.

### 18.3 API by round (builtin name — signature — round)

| Name | Signature | Round |
|---|---|---|
| `parseHtml` | `(s: string): HtmlNode` (a `document` node) | 1 |
| `loadHtml` | `(path: string, timeout: int = 30): HtmlNode` (impure: reads a file, or fetches an `http(s)://` URL with `curl`; `timeout` only applies to a URL) | 1 / 5 |
| `tag` / `nodeKind` | `(n): string` (`""` for non-elements / `document element text comment doctype`) | 1 |
| `attr` / `hasAttr` / `attrs` | `attr(n, name, fallback = ""): string`, `hasAttr(n, name): bool`, `attrs(n): Table[string, string]` | 1 |
| `classes` / `hasClass` | `(n): seq[string]`, `(n, cls): bool` | 1 |
| `text` / `innerHtml` / `outerHtml` | `(n): string` (`text` = jQuery `.text()`, includes script/style text) | 1 |
| `children` / `childNodes` | `(n): seq[HtmlNode]` (elements only / all nodes) | 1 |
| `parent` / `nextSibling` / `prevSibling` | `(n): HtmlNode` (nil at the ends; siblings are ELEMENT siblings) | 1 |
| `isElement` / `isText` | `(n): bool` | 1 |
| `select` / `selectFirst` | `(n, css: string): seq[HtmlNode]` / `HtmlNode` (nil if none); `n` is a node or, from round 3, a `seq[HtmlNode]` (per-node results merged in document order, no repeats) | 2 / 3 |
| `matches` / `closest` | `(n, css): bool` / `(n, css): HtmlNode` | 2 |
| `texts`, `attrValues` | `(xs: seq[HtmlNode]): seq[string]`, `(xs, name: string): seq[string]` (nodes without the attribute are skipped) | 3 |
| `filterSel`, `notSel` | `(xs: seq[HtmlNode], css: string): seq[HtmlNode]`, list order kept, jQuery `.filter` / `.not` (`notSel` keeps non-elements) | 3 |
| `siblings`, `parents`, `nextAll`, `prevAll`, `descendants` | `(n: HtmlNode or seq[HtmlNode]): seq[HtmlNode]`, ELEMENTS only; document order except `parents`/`prevAll` (nearest first, i.e. reverse document order); a list is merged without repeats | 3 |
| `rootNode`, `indexInParent` | `(n): HtmlNode` (the document node of a parsed page), `(n): int` (0-based among the element children of the parent, -1 for a non-element or a parentless node) | 3 |
| `setAttr`, `removeAttr` | `(n, name: string, value: string)`, `(n, name: string)` on a `var` node or `var seq[HtmlNode]`; the name is lower-cased and validated, a new attribute goes last | 4 |
| `addClass`, `removeClass`, `toggleClass` | `(n, cls: string)`, `cls` may hold several names; an empty class attribute is removed | 4 |
| `setText`, `setHtml` | `(n, text: string)` (ONE text node, no parsing), `(n, html: string)` (parsed like `parseHtml`); on a `var` node or `var seq[HtmlNode]` | 4 |
| `remove` | `(n)`: detach a node or every node of a `var` list; a parentless node is left alone | 4 |
| `append`, `prepend`, `before`, `after`, `replaceWith` | `(n: var HtmlNode, what: HtmlNode or seq[HtmlNode])`; an attached node is moved; ValueError for a cycle, a document node, a void/text/comment receiver, a parentless `before/after/replaceWith` | 4 |
| `newElement`, `newText`, `parseHtmlFragment` | `(tag: string): HtmlNode`, `(text: string): HtmlNode`, `(html: string): seq[HtmlNode]`; the results are detached | 4 |
| `cloneNode` | `(n, deep: bool = true): HtmlNode`, detached | 4 |
| `prettyHtml` | `(n, indent: int = 2): string` | 4 |
| `fromHtmlTable` | `(n: HtmlNode, expandSpans: bool = true): seq[seq[string]]`; `n` must be a `<table>` element (ValueError otherwise) | 5 |
| `htmlToJson` | `(n: HtmlNode or seq[HtmlNode]): JsonNode` (a list gives an array) | 5 |

### 18.4 Selector grammar (round 2 implemented it, round 3 added the jQuery positional pseudos and the form pseudos)

Type / `*` / `#id` / `.class` / `[attr]`, `[a=v]`, `[a~=v]`, `[a|=v]`, `[a^=v]`, `[a$=v]`, `[a*=v]`, `[a!=v]` (jQuery), optional ` i` flag;
combinators descendant, `>`, `+`, `~`; groups `a, b`; pseudo-classes `:first-child :last-child :only-child :nth-child(an+b|odd|even)
:nth-last-child :first-of-type :last-of-type :only-of-type :nth-of-type :empty :root :not(sel) :is(sel) :has(sel) :contains(text)`;
round 3: `:eq(n) :first :last :gt(n) :lt(n) :even :odd :header :input :checked :disabled`. Unsupported selectors raise a catchable `ValueError`
that quotes the selector and the offending position. Matching is right-to-left; the result order is document order.

Round 2 implementation notes (`src/03c_css_select.nim`):

* A selector is compiled once (`cssCompile`, cache of 512 entries, cleared when full) into `CssSel`: comma groups of `CssComplex` (compounds + combinators). `select`/`selectFirst` walk the
  descendants of the receiver iteratively (no recursion on DOM depth) and test each element right-to-left with backtracking (`cssMatchAt`).
* Scope: like DOM `querySelectorAll`, a query returns only DESCENDANTS of the receiver, but ancestors/siblings that a combinator inspects may lie outside it (`ul.select("body li")` works).
  `matches` is false for non-elements; `closest` starts at the node itself.
* `:has()` takes relative selectors (`:has(> a)`, `:has(+ b)`, `:has(~ c)`, `:has(a b)`): `cssHas` searches the subtree (or the later siblings and their subtrees) and anchors the leftmost compound to the tested element.
* `[a!=v]` is jQuery's: it also matches elements WITHOUT the attribute (same as `:not([a=v])`). `[a^=""]`, `[a$=""]`, `[a*=""]` and `[a~=""]` match nothing (CSS spec). Attribute names are case-insensitive, values are
  case-sensitive unless the ` i` flag is given. `:contains(text)` is case-sensitive and looks at the text of the whole subtree. `:root` is an element whose parent is the document (or nil).
  `:is()` has the aliases `:where()`/`:matches()`. `#1st` and `.3col` are accepted although CSS forbids a leading digit.
* Errors (`CssError` -> ValueError in 13): message `invalid CSS selector "<sel>": <what> at position <n>` (n = 0-based offset). `:hover`, `::before` and namespaces are "unsupported pseudo-class" errors.
* Cost: `:nth-*`, `+` and `~` find the element's place by scanning its siblings; round 5 made that O(1) for a parent with more than 16 kids (the per-query sibling index, see the round 5 notes).
* Verified outside Nash: a faithful Python port of the matcher agreed with soupsieve on 60,000 random selector/document pairs (types, classes, ids, all attribute operators, combinators, all structural pseudos, `:not/:is/:has/:contains`).

Round 3 implementation notes (`src/03c_css_select.nim`, `13`):

* The positional pseudo-classes `:eq(n) :first :last :gt(n) :lt(n) :even :odd` index a LIST, like jQuery, not an element's position: `li:first` is the first `li` of the whole result
  (use `li:first-child` for the first of each parent). `:eq/:gt/:lt` take a negative index counted from the end; `:even`/`:odd` are 0-based (`:even` = first, third, ...).
  They are allowed only in the LAST compound of a top-level selector: an error inside `:not/:is/:has`, before the last compound (`ul:first li`), or when a `.class`/`#id`/`[attr]` follows
  one in the same compound (write `li.x:first`). The parser puts the first positional pseudo and every pseudo after it into `CssCompound.posPseudos`, so the right-to-left matcher
  (`cssMatchAt`) never sees them. `cssPickFrom(cands, sel)` keeps the candidates that match the rest of each comma group, then `cssApplyTail` applies the tail in textual order
  (a positional pseudo selects from the current list, any other pseudo filters it), so `li:not(.x):eq(1)` and `li:eq(1):not(.x)` differ, as in jQuery.
* The list is: the descendants of the receiver for `select`/`selectFirst`; for a `seq[HtmlNode]` receiver the query runs per node and the results are merged (`cssSelectMany`), so
  `uls.select("li:first")` is the first `li` of EACH `ul` (jQuery `.find`); the argument list for `filterSel`/`notSel` (jQuery `.filter(":first")`); the node alone for `matches`/`closest`
  (`:first :last :eq(0) :even` hold, the others do not).
* `:header` (h1-h6), `:input` (input select textarea button), `:checked` (an `input` of type checkbox/radio with a `checked` attribute, or an `option` with `selected`), `:disabled` (a form
  control: button fieldset input optgroup option select textarea, with a `disabled` attribute; inheritance from a disabled fieldset is not modelled) are ordinary per-element pseudo-classes
  that read the static HTML attributes.
* Node lists: `travDocOrder` (03c) removes repeats and sorts into document order by walking each tree once (`travApply` uses it; a single node skips it). Nil entries of a list are skipped (13, `htmlNodesOf`).
  Traversal helpers return ELEMENTS only; `descendants` does not include text nodes (use `childNodes`). Typing: `isHtmlList` (09) accepts exactly `seq[HtmlNode]`; any other receiver returns `(false, nil)` so user procs
  of the same name still work.

Round 4 implementation notes (`src/03b_html_dom.nim`, `09`, `13`):

* All tree surgery lives in 03b and is pure Nim: `htmlInsertAt` is the only place that inserts (it checks first, then detaches each node from its old place and fixes the index
  for nodes that leave the same parent in front of it), `htmlDetach` is the only place that removes; failures are `HtmlError`, which 13 turns into a ValueError at the call's line.
  `htmlMutate` runs the list-capable mutators: it validates EVERY node before the first one changes.
* Typing (09): `htmlRecvMutable` walks the receiver expression: an identifier must be `var`, an index into a `var` list is fine, a dot on an HtmlNode (an accessor such as `n.parent`) and any
  call are not variables. The node passed as `what` is not checked. The builtins fall through (`(false, nil)`) for any other receiver type so user procs named `remove`/`append`/... keep working.
* `addClass`/`removeClass`/`toggleClass` rewrite the class attribute only when something changed (names joined by one space) and drop it when it ends up empty. `setAttr` keeps the position of an
  existing attribute. `setText` on a text/comment/doctype node replaces its payload (a comment containing `-->` would serialise badly: not checked).
* `prettyHtml` (`htmlPretty`) is for reading: whitespace-only text is dropped, other text trimmed and collapsed, void and raw-text elements and `pre` are written unchanged. It is not a round-trip format.
* `cloneNode` and `htmlPrettyLines` recurse on tree depth like `htmlWrite`; only the selector engine (03c) is iterative.

Round 5 implementation notes (`03b`, `03c`, `09`, `13`, `16`, `19`, `22`, `tools/check_sync.py`):

* Speed (found by reading, NOT profiled: measure with `:timeit` before and after if it matters): `htmlAttrIdx` no longer builds a lower-cased copy of the name and `htmlHasClass` scans the class attribute in place
  (every `.class`, `#id` and `[attr]` test of a selector went through them and allocated). `:nth-*`, `:first-child` style pseudos, `+` and `~` used to scan the siblings of every tested element; `cssSelectAll` and `cssPickFrom`
  now run inside `cssQueryBegin`/`cssQueryEnd`, and while a query runs `cssPosOf` computes once, per parent with more than `cssPosMinKids` (16) kids, each kid's index and its place among the element kids
  (also per tag, also from the end). INVARIANT: the cache is emptied when the outermost query ends, so a DOM change between two queries is always seen. `matches`/`closest` (one element) do not use it.
* Entities: `htmlEntityNames`/`htmlEntityCodes` hold the 252 HTML 4 names plus `apos`, sorted by byte order; `htmlEntityCode` is a binary search and a `static` block fails the build when the order is broken.
  HTML 5 names that are not HTML 4 (and the multi-code-point ones) stay as written, as does a name without `;`.
* `fromHtmlTable` (`htmlTableRows`, 03b) walks the rows with `htmlTableRowNodes` (never into a `tr` or a nested `table`); the span grid is a small `carry` list of cells of earlier rows. `htmlToJson` is `htmlJsonOf` (13).
* `loadHtml(url)` is `htmlFetchUrl` (13): `curl -sS -f -L --max-redirs 10 --max-filesize 52428800 --proto '=http,https' --proto-redir '=http,https' --max-time N -A ... -o <tmp> -- <url>`, run with `runShellBoth`; the
  temporary file is removed in every case. Tests cannot use the network: n255 checks the error paths and a file only.
* Completion/docs: `HtmlMethods` (19) and the `:full_help` manual (22, section 7 and 13) know the HTML API; `tools/check_sync.py` check 5 keeps `NashBuiltinFuncs` and the two completion lists in step with the HTML rows of `BuiltinDocs`.

### 18.5 Work plan: rounds (one patch + one fresh chat each)

Every round: patch `tools/patch_html<N>_<topic>.py` (R6) + tests `tests/new/n<range>_*` (R2) + hand-off note (14.5). Touch points of a new builtin: 09 (typing),
13 (runtime), `BuiltinDocs` + `NashBuiltinFuncs` (16), `HtmlMethods` (19), impure list (10) if it does I/O, `tools/check_sync.py`, `interfaces.txt`.

* **Round 1 — `html-1-dom`: type + DOM + parser + accessors.** New `src/03b_html_dom.nim`; `tkHtml`/`vkHtml` wired through 04, 05, 08, 17, 19; builtins of
  18.3 marked round 1; tests n180–n184. Risk: first user of a new `TypeKind`/`ValKind` since `Process` (compile errors in exhaustive `case`).
* **Round 2 — `html-2-select`: CSS selector engine.** New `src/03c_css_select.nim` (compile selector -> `CssSel` structure, cache, right-to-left matcher, document-order
  collection); `select`, `selectFirst`, `matches`, `closest` on a node; tests n190–n19x (each selector feature, errors for bad selectors, order, `:not/:has/:nth-*`).
* **Round 3 — `html-3-collections`: jQuery-style chaining.** Builtins accept `seq[HtmlNode]` as well (typing in 09: `argT(0)` is `HtmlNode` or `seq[HtmlNode]`);
  `texts`, `attrValues`, `filterSel`, `notSel`, traversal helpers, the jQuery positional pseudos (`:eq :first :last :gt :lt :even :odd`), `:header :input :checked :disabled`; tests n210–n21x.
* **Round 4 — `html-4-mutate`: DOM mutation and building.** `setAttr` ... `parseHtmlFragment`, `prettyHtml`, reparenting rules (a node has one parent; `append` of an attached node moves it), `cloneNode`;
  tests n230–n23x.
* **Round 5 — `html-5-polish`: docs, speed, completeness.** `:full_help` section in 22 (rule of section 13), `HtmlMethods` completion check, selector fast paths (id/class/tag pre-filter
  like the regex pre-filters), complete named-entity table, optional `for n in doc.descendants`, `toJson`-style export of a node tree, decision-log entries, final test index and revision; tests n250–n25x.
  The maintainer also asked for two candidates, which are part of the round: `loadHtml` from a URL (via `curl`, no HTTP stack in Nash) and `fromHtmlTable` (a `<table>` as `seq[seq[string]]`).
  Delivered as: `:full_help` section, `HtmlMethods` check in `check_sync.py`, non-allocating attribute/class tests and the per-query sibling index (instead of an id/class/tag pre-filter: `cssMatchCompound` already tests the
  tag first), the HTML 4 entity table, `htmlToJson`, `loadHtml(url)`, `fromHtmlTable`; `for n in doc.descendants` needed no change (`descendants` is a plain seq), n256 covers it.

### 18.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-html-plan` | delivered (rev 30) | — | this section |
| 1 | `html-1-dom` | done (rev 32, 144 tests green, check_sync in sync) | n180–n184 | next: round 2 (`html-2-select`, new `src/03c_css_select.nim`); regenerate `interfaces.txt` before starting it |
| 2 | `html-2-select` | done (rev 34, 155 tests green, check_sync in sync) | n190–n199b | next: round 3 (`html-3-collections`); regenerate `interfaces.txt` first |
| 3 | `html-3-collections` | done (rev 36, 164 tests green, check_sync in sync) | n210–n218 | next: round 4 (`html-4-mutate`); regenerate `interfaces.txt` first |
| 4 | `html-4-mutate` | done (rev 38, 177 tests green, check_sync in sync) | n230–n239d | next: round 5 (`html-5-polish`); regenerate `interfaces.txt` first |
| 5 | `html-5-polish` | done (rev 40, 184 tests green, check_sync in sync) with a docs-only patch; ideas left: `curl` options (headers, POST); HTML 5 entity names without `;` and `:nth-child(an+b of S)` were considered and deliberately skipped (rev 44, 15 and 18.2) |

### 18.7 How to continue in a fresh chat

Give the new chat: this file, the files the round touches (`tools/pack.py` output or the listed `src/*.nim`), `interfaces.txt`, `tools/patch_engine.py`,
`tools/patch_template.py`, and the one-line task "continue the HTML work: do round N of section 18". The chat must (1) read sections 0, 14 and 18, (2) ask for any file it
needs that is missing (R7/R10), (3) deliver the round's patch (+ the update of 18.6 inside the same patch), (4) end with a hand-off note whose "Next session" line names round N+1.
If the status board says a round is `delivered` but the maintainer has not reported a green run, ask for the test output before starting the next one.

---

## 19. Nim-grade module, import, export & namespace system — roadmap and status

**Read this section first when you start or continue the module/namespace work in a fresh chat.** It is the shared memory and contract of the whole workstream
(rule R8: every round's patch MUST update the status board in 19.6 and any design details in 19.2–19.5 that changed in that round).

### 19.1 Goal

Replace the current flat-merging `import` placeholder with a complete, Nim-compatible module and namespace system:

    # 1. Per-module isolated scope + module export tables
    import utils                        # unqualified access + qualified `utils.foo`, `utils.MyType`
    import lib/math as m                # alias: unqualified access + `m.sin(x)`
    import utils except helper, TmpType # import all exported symbols except listed ones
    from lib/math import sin, cos       # selective import: `math.xxx` always works, only `sin`/`cos` unqualified
    from lib/math as m import nil       # qualified-only import: only `m.sin(x)` is allowed

    # 2. Textual inclusion (shares current scope, like C #include / Nim include)
    include "snippets/header.nash"

    # 3. Export marker `*` & re-exporting (`export`)
    proc pubFunc*(x: int): int = x + 1  # exported
    proc privHelper(x: int): int = x    # module-private when the module uses `*`
    type
      Widget* = object                  # exported type
        id*: int                        # exported field (readable/constructible outside)
        secret: string                  # private field (accessible only inside defining module)
    export math                         # re-export another module's symbols (or `export math except ...`)

    # 4. Cross-module overload sets & ambiguity detection
    # If module A and module B both export `var x`, unqualified `x` is an ambiguity error (`A.x` or `B.x` works).
    # If module A and module B both export `proc calc(...)`, their overloads MERGE into one overload set!

### 19.2 Architectural design & invariants (do not violate these, section 10 style)

1. **Zero runtime overhead — compile-time resolution into flat `vm.globals` (R9):**
   There is **NO** `tkModule` in `TypeKind` and **NO** `vkModule` in `ValKind` (R9: no new enum members that break exhaustive `case` statements).
   All module top-level variables and procs continue to allocate slots from the single `tc.nextGlobalSlot` counter and live in `vm.globals` at runtime.
   Every module access (`m.x`, `m.f(a)`, `m.Color.red`) is resolved by the TypeChecker at compile time and **rewritten in place** (6.2) into an `ekIdent` or `ekCall` bound to the target `SymInfo` (`vaGlobal` / `vaEnumConst`). The VM never looks up modules at runtime.
2. **Per-module isolation during compilation (`ModuleInfo`):**
   Currently `skImport` checks a module's AST directly inside `tc.globalScope`. Instead, each compiled file gets its own `ModuleInfo` ref object stored in `tc.modules: Table[string, ModuleInfo]` (keyed by `absPath`):
   * `absPath: string`, `shortName: string` (e.g. `splitFile(absPath).name`)
   * `scope: TypeScope` (the module's own top-level `TypeScope` used as `tc.globalScope` and `tc.scope` while checking that module; its `syms` and `overloads` hold everything declared in that module, seeded with built-in enum constants `mJan..dSun`)
   * `exports: TypeScope` (symbols, overloads, types, generics, converters exported by this module)
   * `types: Table[string, NType]`, `genericTypes: Table[string, Stmt]`, `genericProcs: Table[string, seq[Stmt]]`
   * `convs: seq[tuple[name: string, info: SymInfo]]`
   * `hasStarExports: bool` (true if ANY declaration in the module file was marked with `*`).
  * `reexports: seq[ReExport]` (mod-7: one `ReExport(modInfo, excluded)` per `export M [except ...]`; `buildModuleExports` merges them into `exports`, `types`, `genericTypes`, `genericProcs`).
   When checking a module `M`, the TypeChecker swaps `tc.globalScope`, `tc.scope`, `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`, and `tc.curFile` to `M`'s tables (with built-in types pre-populated), and restores the importer's tables in a `finally` block. `tc.nextGlobalSlot` and `tc.nextProcId` remain global across the whole compilation.
   DEVIATION (final state, see the Round 3 and Round 10 notes): `tc.types`, `tc.genericTypes`, `tc.genericProcs` and `tc.convs` are NOT swapped; they stay global, and the `ModuleInfo.types` / `genericTypes` / `genericProcs` tables are only used for qualified lookup and for the ambiguity check.
3. **Backward-compatible `*` visibility rule ("Opt-in Strict Visibility"):**
   Existing 187 tests have helper modules in `tests/*/lib/*.nash` that do not write `*` on their declarations. To avoid breaking any existing test while supporting Nim's `*` export rule:
   * If a module has **at least one** `*` export marker (`M.hasStarExports == true`), **strict Nim visibility** applies: ONLY declarations marked with `*` (and enum members of an exported `enum*`) are placed into `M.exports`. Unmarked declarations stay private to `M.scope`.
   * If a module has **zero** `*` markers (`M.hasStarExports == false`, legacy/script module), **all** top-level declarations in `M` are exported into `M.exports` automatically.
   * For object fields: if an object declaration in a module with `hasStarExports == true` marks at least one field with `*` (or the module has `hasStarExports`), unmarked fields get `ObjectFieldDef.isPrivate = true` and `ownerFile = tc.curFile`; accessing or constructing a private field when `tc.curFile != fd.ownerFile` is a `TypeError`.
4. **How `ImportBinding` and unqualified lookup work (ambiguity vs overload merging):**
   Each module/REPL context keeps `activeImports: seq[ImportBinding]` (and `moduleAliases: Table[string, seq[ModuleInfo]]` for `alias.sym` lookup; multiple modules can share an alias as in Nim):
   * `ImportBinding`: `modInfo: ModuleInfo`, `alias: string`, `isFrom: bool`, `allowed: seq[string]` (for `from M import a, b`), `excluded: seq[string]` (for `import M except a, b`), `isNilImport: bool` (for `from M import nil`).
   * **Local shadowing:** A symbol declared in the current file's own `scope` chain ALWAYS shadows imported symbols of the same name without error (just like Nim).
   * **Unqualified imported lookup (variables / constants / types):** If a name is not found in the local `scope` chain, the checker scans `activeImports` (where the symbol passes `isNilImport`/`allowed`/`excluded` filters). If found in **1** module, it returns that `SymInfo`/`NType`. If found in **2 or more** distinct modules (same symbol identity de-duplicated for diamond imports: the global slot, for enum constants slot + enum type), it raises `TypeError`: `"Ambiguous identifier 'x' (imported from both 'a' and 'b'); qualify it as 'a.x' or 'b.x'"`.
   * **Unqualified proc & operator overloads (`collectProcCandidates`):** Procs from all active imports (passing filters) are **merged** into the candidate list alongside local procs, de-duplicated by `(isGlobal, slot)`. If two imported modules define procs with the **exact same signature** and neither is shadowed, `overloadScore` ties and already raises `"ambiguous call to 'f'"`!
5. **Qualified access (`modAlias.sym`, `modAlias.Type`, `modAlias.proc(args)`, `x.modAlias.proc`):**
   * In `checkExpr` (`ekDot`): if `e.dotTarget` is an `ekIdent` whose `identName` is in `tc.moduleAliases` (and not shadowed by a local variable):
     * Look up `e.dotField` in the matching `ModuleInfo.exports`.
     * If it is a variable/const/proc/enum-const: rewrite `e` in place (`e[] = ...`) to an `ekIdent` bound via `bindIdent(e, info)`.
     * If `e.dotTarget` is `modAlias.EnumType` and `e.dotField` is an enum member: resolve to `vaEnumConst`.
   * In `checkExpr` (`ekCall` with `e.callTarget.kind == ekDot`): if `e.callTarget.dotTarget` is a module alias `m`, resolve `m.fn(args)` (and generic `m.fn[T](args)`) against `m`'s exported overloads/generics/types (including object construction `m.Point(x: 1)`), rewriting `e.callTarget` to a bound `ekIdent` so the VM executes a normal `callUser` or object constructor!
   * In `resolveTypeBase` (08) and `parseTypeNode` (07): support qualified types `m.MyType` and `m.Box[int]` (`TypeNode.tnModule: string`, empty for unqualified).
6. **Generics across modules:**
   When a generic type or proc declared in module `M` is instantiated from module `N`, `instantiateGenericType` / `instantiateGenericProc` must switch the checker context to `M`'s module scope (so private helpers/types of `M` used by the generic body are visible) while resolving the caller's type arguments beforehand.
7. **`TcSnapshot` (21) contract:**
   Every new field added to `TypeChecker` or `TypeScope` (`modules`, `activeImports`, `moduleAliases`, etc.) MUST be mirrored in `TcSnapshot`, `snapshot()`, and `restore()` in the same patch with a `# CONTRACT(TcSnapshot->TypeChecker)` comment (section 13).

### 19.3 Syntax & AST summary (no new `StmtKind` / `ExprKind` / `TypeKind` — R9)

To obey **R9**, we reuse existing enum kinds and add fields/flags:

* **Keywords (06):**
  * `from`, `include`, `export`, `except` — note: `except` is ALREADY `tokExcept` in `06_lexer.nim`!
  * Lex `from`, `include`, `export` as `tokImport` (just like `iterator`/`func`/`converter` reuse `tokProc`!) and add them to `nashKeywordList` in `06_lexer.nim` so `python3 tools/check_sync.py` passes and NO exhaustive `case` on `TokKind` breaks (`as` is already in `nashContextualWords()`).
* **AST extensions in `04_types_ast.nim`:**
  * `ImportItem = object`:
    * `path: string` (raw path, e.g. `"lib/math"`)
    * `alias: string` (`""` if no `as alias`)
    * `kind: int` (`0` = plain `import M`, `1` = `import M except ...`, `2` = `from M import a, b`, `3` = `from M import nil`, `4` = `include M`, `5` = `export M`)
    * `names: seq[string]` (the `except` list for kind 1/5, or the imported symbol list for kind 2)
  * On `Stmt` (`skImport` branch): add `impItems: seq[ImportItem]` (keeping `impRawPaths` or populating both for backward compatibility until round 2).
  * On `Stmt`:
    * `skVar`: `varExported: seq[bool]` (one bool per name in `varNames`)
    * `skProc`: `procExported: bool`
    * `skTypeDecl`: `tdExported: bool`
  * On `TypeNode`:
    * `tnModule: string` (for `m.TypeName` / `m.Box[T]`)
    * `tnCommonFields`: add parallel `tnCommonExported: seq[bool]` (and in `ObjBranchSyntax`: `fieldsExported: seq[bool]`) so `field*: T` is recorded without breaking existing field tuple unpacking.
  * On `ObjectFieldDef`: `isPrivate: bool`, `ownerFile: string`.
  * On `SymInfo`: `isExported: bool`, `ownerFile: string`.

### 19.4 Search path resolution (`resolveImportPath`, 11)

Module lookup order for `import foo/bar` (when not an explicit relative `./` or `../` or absolute path). `import`, `include`, `export` and the `*` pre-scan all use `resolveImportPath` (11):
1. Directory of the current file (`tc.dirStack[^1]`; the working directory when there is no current file, e.g. in the REPL)
2. `lib/` subdirectory next to the current file (`tc.dirStack[^1] / "lib"`)
3. Current working directory (`getCurrentDir()`)
4. Directories in environment variable `NASH_PATH` (if set; separated by `PathSep`, empty entries skipped)
5. Standard library directories next to the `nash` binary (`getAppDir() / "std"` and `getAppDir() / "lib"`, if they exist)
Extensions tried in each directory: `.nash`, `.nsh` (unless already ending in `.nash`/`.nsh`). If `foo/bar` is a directory, `foo/bar/bar.nash` / `.nsh` is tried after the plain file names of the same directory (package form).
`./x` and `../x` are looked up only in the directory of the current file; an absolute path is used as is. The result is normalised (19.6, Round 8 notes).

**Symbolic links (rev 110).**
* "Directory of the current file" is the directory of the REAL file (`realFileOf`, 11). A script linked into `~/bin` finds the modules next to its target; the directory of the link and its `lib/` are no longer searched (the working directory, `NASH_PATH` and the application directories are unchanged). The same holds for a linked module and for `include`.
* One file is one module. `knownPath` (11) returns the path a file was first loaded by, so a second link to it does not run it again. Each `import` still binds the name written in the statement (`import two` is `two.x`, even if `two.nash` links to an already imported `one.nash`).
* Module paths themselves are not rewritten: error messages and `getScrLibPath(false)` keep the path through which the file was reached. `getScriptPath()` and `getScrLibPath()` resolve links by default as before.
* Tests: `python3 tools/run_symlink_tests.py --nash <binary>` (POSIX; `run_tests.py` does not run it). On Windows `expandFilename` does not follow links (not tested).

### 19.5 Work plan: 10 rounds (one patch + one fresh chat each)

Each round is sized so an AI assistant can read the needed files, write the patch (`tools/patch_mod<N>_<topic>.py`), write 2–4 focused tests (`tests/new/n<range>_*.nash`), and update `19.6` in a single response without hitting output or context limits.

* **Round 1 — `mod-1-isolation`: Per-module `ModuleInfo` isolation & unqualified lookup funnel.**
  * **What it does:** Introduce `ModuleInfo` and `ImportBinding` in `08_typechecker_core.nim`. Change `skImport` in `11_typechecker_stmt.nim` so each imported file is type-checked in its own isolated `ModuleInfo` scope (instead of dumping directly into `tc.globalScope`), then registered in the importer's `activeImports` and `moduleAliases`. Update `lookupSym` (08) and `collectProcCandidates` (10) to search the local scope chain first, then `activeImports`. Mirror new `TypeChecker` fields in `TcSnapshot` (21). All 187 existing tests must continue to pass unchanged.
  * **Files needed:** `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `src/16_runner_docs.nim`, `src/21_repl_engine.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n270`–`n271` (module top-level isolation, local declaration shadowing an imported symbol without clobbering the module's own proc reading its global).

* **Round 2 — `mod-2-qualified-expr`: Qualified module access `mod.sym` & `mod.proc(args)`.**
  * **What it does:** In `10_typechecker_expr.nim`, teach `checkExpr` (`ekDot` and `ekCall` where `callTarget` is `ekDot`) and `11_typechecker_stmt.nim` (`skAssign` to `mod.varName`) to recognize when the left-hand target is a module name in `tc.moduleAliases`. Support reading/writing exported module variables (`utils.counter += 1`), calling module procs (`utils.add(1, 2)`), generic module procs (`utils.first[int](xs)`), and `mod.EnumType.member`. Rewrite resolved nodes in place to bound `ekIdent`/`ekCall` so the VM (14/15) needs zero changes.
  * **Files needed:** `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n272`–`n274` (qualified variable read/write, qualified proc/overload/generic calls, error on unknown symbol in module).

* **Round 3 — `mod-3-qualified-types`: Qualified types `mod.Type`, `mod.Box[T]` & constructors `mod.Obj(f: v)`.**
  * **What it does:** Add `tnModule: string` to `TypeNode` (`04_types_ast.nim`). In `07_parser.nim` (`parseTypeNode`), if an identifier is followed by `.` and another identifier (`m.MyType`, `m.Box[int]`), parse it into `TypeNode(kind: tnNamed, tnModule: m, tnName: name, tnArgs: ...)`. In `08_typechecker_core.nim` (`resolveTypeBase`) and `10_typechecker_expr.nim` (`exprToType`, object construction `m.Point(x: 1)`, and `x of m.MyErr` / `except m.MyErr:`), resolve `tnModule` via `tc.moduleAliases`. Ensure cross-module generic type instantiation (`m.Box[int]`) runs in `m`'s module context.
  * **Files needed:** `src/04_types_ast.nim`, `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n275`–`n277` (qualified types in var/proc signatures, `m.Point(x: 1)` construction, `m.Box[int]` generic type, `except m.CustomError`).

* **Round 4 — `mod-4-export-star`: Export marker `*` & opt-in strict visibility.**
  * **What it does:** Add export flags to `04_types_ast.nim` (`varExported`, `procExported`, `tdExported`, `tnCommonExported`, `fieldsExported`, `ObjectFieldDef.isPrivate`/`ownerFile`, `SymInfo.isExported`/`ownerFile`). In `07_parser.nim`, allow optional `*` (`p.cur.kind == tokOp and p.cur.lexeme == "*"`) after proc/iterator/func/converter names, var/let/const names, type names, and object field names. In `11_typechecker_stmt.nim` and `10_typechecker_expr.nim`, populate `M.hasStarExports` and `M.exports` (if `hasStarExports` is true, only `*` symbols go into `M.exports`; if false, all top-level symbols go into `M.exports`). Enforce private object field checks when `tc.curFile != fd.ownerFile`.
  * **Files needed:** `src/04_types_ast.nim`, `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n278`–`n281` (exported `*` vs private proc/var/type, private object fields rejected outside module, legacy module without `*` still exports everything).

* **Round 5 — `mod-5-import-syntax`: `import M as A`, `import M except a, b`, `from M import a, b`, `from M import nil`.**
  * **What it does:** In `06_lexer.nim`, lex `from`, `include`, `export` as `tokImport` and add them to `nashKeywordList` (passes `check_sync.py`, obeys R9). Extend `parseStmt` (`tokImport` branch in `07_parser.nim`) to parse `import a as b`, `import a except x, y`, `from a [as b] import x, y`, and `from a [as b] import nil` into `Stmt.impItems` (`04_types_ast.nim`). Wire the `ImportBinding` filters (`alias`, `isFrom`, `allowed`, `excluded`, `isNilImport`) in `11_typechecker_stmt.nim` and `08`/`10`.
  * **Files needed:** `src/04_types_ast.nim`, `src/06_lexer.nim`, `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n282`–`n286` (`import as`, `import except`, `from import`, `from import nil`, error when using excluded or un-imported symbol unqualified).

* **Round 6 — `mod-6-ambiguity-overloads`: Cross-module overload merging, ambiguity errors & UFCS.**
  * **What it does:** Refine unqualified symbol/type lookup (`08_typechecker_core.nim`, `10_typechecker_expr.nim`) so that if two imported modules export the same non-proc identifier or type name (with different `(ownerFile, slot)`), referencing it unqualified is a compile-time `TypeError` (`"Ambiguous identifier ..."`), whereas qualifying `a.x` or shadowing with a local `let x = ...` succeeds. Ensure `collectProcCandidates` (10) merges procs of the same name from multiple modules (for regular calls, UFCS `x.f()`, operators `a + b`, and generic procs) and reports ambiguity only when two candidates tie in `overloadScore`.
  * **Files needed:** `src/08_typechecker_core.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n287`–`n290` (n287 overload merging + UFCS + operators + local shadow, n288 clash resolved by `except` / `from import` / qualification / local declaration, n289 and n289b ambiguity error for a variable and for a type, n290 ambiguity error on identical proc signatures, n290b diamond import).

* **Round 7 — `mod-7-include-export`: `include` statement & `export` (re-exporting modules/symbols).**
  * **What it does:** Implement `include path` and `export mod` (and `export mod except a, b`) in `07_parser.nim` (using `tokImport` lexeme `"include"` / `"export"`, already added in Round 5) and `11_typechecker_stmt.nim`.
    * `include`: parses the target file and type-checks/executes its statements **directly in the current module's scope** (sharing private symbols; `dirStack` is pushed so nested relative includes/imports resolve against the included file, `curFile` deliberately stays the including module's file because private-field ownership is compared with it; circular `include` detection via `loadingStack`).
    * `export`: forwards another module's `exports` (or specific exported symbols) into the current module's `exports` table so importers of the current module receive them automatically (Nim's `export` semantics).
  * **Files needed:** `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/11_typechecker_stmt.nim`, `src/15_vm_exec.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n291`–`n294` (`include` sharing local/private scope, `export` forwarding a submodule's API, `export except`, circular include error). Delivered as n291 (include shares globals/procs/lets), n291b (nested relative include inside a strict module), n292 (export forwarding, unqualified and qualified), n293 / n293b (`export except`, excluded name is an error), n294 (circular include), n294b (export of a module that is not imported).

* **Round 8 — `mod-8-search-paths`: Search paths (`NASH_PATH`, `lib/`, app `std/`) & relative imports.**
  * **What it does:** Upgrade `resolveImportPath` in `11_typechecker_stmt.nim` to support:
    1. Explicit relative paths (`./foo`, `../bar`) resolved strictly against `tc.dirStack[^1]`.
    2. Standard search order: current file's dir -> `tc.dirStack[^1] / "lib"` -> cwd -> `NASH_PATH` entries -> `getAppDir() / "std"` & `getAppDir() / "lib"`.
    3. Directory package shorthand: `import pkg` resolves `pkg/pkg.nash` if `pkg` is a directory.
    4. Clear error messages listing the searched locations when a module is not found.
  * **Files needed:** `src/11_typechecker_stmt.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n295`–`n297` (`lib/` lookup, directory package `pkg/pkg.nash`, relative `../` import, `NASH_PATH` via `putEnv` or test layout). Delivered as n295 (`lib/` next to the importing file, own directory before `lib/`), n295b (`include` through `lib/`), n296 (`import pkg` -> `pkg/pkg.nash`, the package imports a sibling), n297 (`"../x"` and `"./x"`), n297b (`Module not found` lists the searched directories); `NASH_PATH` has no automatic test (Nash has no `putEnv`, see the Round 8 notes).

* **Round 9 — `mod-9-repl`: REPL integration (`mod.<Tab>`, `?mod`, `?mod.sym`, `:modules`, `TcSnapshot`).**
  * **What it does:** Update REPL completion (`19_completion.nim`), highlighting (`17_repl_highlight.nim`), and introspection (`21_repl_engine.nim`, `24_repl_loop.nim`):
    * Typing `modAlias.<Tab>` offers all exported symbols, procs, and types of `modAlias`.
    * Typing `import <Tab>` or `include <Tab>` completes `.nash` files/directories.
    * `?modAlias` shows the module's file path and exported symbols; `?modAlias.sym` inspects the specific symbol/proc/type in that module.
    * `:modules` (or `%modules`) lists loaded modules and their aliases.
    * Verify `TcSnapshot` rollback when an `import` in the REPL fails partway through.
  * **Files needed:** `src/16_runner_docs.nim`, `src/17_repl_highlight.nim`, `src/19_completion.nim`, `src/21_repl_engine.nim`, `src/24_repl_loop.nim`, `ARCHITECTURE.md`.
  * **Tests:** `n298`–`n299` (scripted tests or `--check` verification; REPL rollback & inspection). Delivered as REPL transcripts in `tests/repl/` run by `tools/run_repl_tests.py` (see section 12): n298 (`?mm`, `?mm.sym`, `:complete`, `:modules`), n299 (failed import chain and failed `:load` roll back; `:reset` still works). Also delivered, beyond the plan text: the `:complete <line>` command (needed to test Tab completion without a terminal) and the `:load` rollback.

* **Round 10 — `mod-10-polish`: `:full_help` manual, `check_sync.py`, `interfaces.txt` & final polish.**
  * **What it does:** Update `ManualSource` in `src/22_pager_manual.nim` (Section 9 "MODULES" and Section 13 "KNOWN LIMITS", keeping lines <= 78 cols per Section 13 rule). Update Section 6, Section 8, Section 15, and Section 17 (Decision Log) of `ARCHITECTURE.md` to reflect the completed module system. Add edge-case tests (generics + closures + converters across 3-level module chains).
  * **Files needed:** `src/22_pager_manual.nim`, `tools/check_sync.py`, `ARCHITECTURE.md`.
  * **Tests:** `n300`–`n302` (end-to-end multi-module stress test: converters, generic procs, closures, iterators, and exceptions across modules). Delivered as n300 (3-level chain without `*`: a converter, generic procs and an object type forwarded by `export`, a qualified call through the re-export), n301 (strict modules: an iterator over an imported iterator, closure factories and `compose`, a private helper used by an exported proc, a qualified iterator call), n302 (strict modules: exception types with a parent, a diamond import, a qualified `except`, a re-raise as another type, `finally`); helper modules `tests/new/lib/m300_*`, `m301_*`, `m302_*`. Also delivered, beyond the plan text: check 6 of `tools/check_sync.py` (the manual's structure and the 78-column rule); `interfaces.txt` needs no regeneration (no signature changed).

### 19.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-modules-plan` | delivered (rev 46) | — | this section (architecture + 10-round plan) |
| 1 | `mod-1-isolation` | done (rev 47, base `d6bb966`) — (189 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows, green) | n270–n271 | Files: `08, 10, 11, 16, 21, ARCHITECTURE.md`; `ModuleInfo`/`ImportBinding`, `TypeScope.homeModule`, `tc.modules`/`tc.curModule`; lookup = local chain → direct imports (see notes below) |
| 2 | `mod-2-qualified-exp` | done (rev 48, base `d6bb966`) — (192 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows, green) | n272–n274 | Files: `08, 10, 11, ARCHITECTURE.md`; `exportScope`, `isLocalSym`, `lookupModuleAlias`, `lookupQualifiedSym`, `collectModuleProcCandidates`, `collectModuleGenericProcs`; `mod.sym` / `mod.proc(...)` / `mod.fn[T](...)` / `mod.Enum.member` / `mod.var = ...` rewritten in place (see notes below) |
| 3 | `mod-3-qualified-type` | done (by Claude) (rev 49, base `d0c2100`) — (196 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows, green) | n275–n277, n277b | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; `TypeNode.tnModule`, `ModuleInfo.types`/`genericTypes`/`mixinFrom`, `resolveQualifiedType`, `enterHome`/`leaveHome` (see notes below) |
| 4 | `mod-4-export-star` | done (by ChatGPT) (rev 50, base `d0c2100`) — (200 tests passed, in sync: 45 lexer words, 242 builtins typed, 248 documented rows, green) | n278–n281 | Files: `04, 07, 08, 10, 11, ARCHITECTURE.md`; opt-in strict exports, filtered module scopes/type tables, private object fields |
| 5 | `mod-5-import-syntax` | done (rev 51, base `06718bb`), (209 tests passed, in sync: 48 lexer words, 242 builtins typed, 248 documented rows) | n282–n286, n282b, n286b–n286d | Files: `04, 06, 07, 08, 11, ARCHITECTURE.md` (10 unchanged: unqualified lookups already go through `importAllows`); `ImportItem` (19.3) + `Stmt.impItems` (parallel to `impRawPaths`), `parseImportPathAlias`/`parseImportNames`, `addImportBinding(tc, m, item = ImportItem())` + `mergeImportFilter` (a repeated import of one module unions its unqualified visibility), `bindImportItem` (unknown name in `from M import` → ImportError); `import M as A` registers only `A` for qualified access; `from`/`include`/`export` are keywords now (`include`/`export` → ParseError until mod-7); known gap: unqualified *types* and generic procs are not filtered yet (`tc.types`/`tc.genericProcs` stay global) |
| 6 | `mod-6-ambiguity-overloads` | done (rev 52, base `06718bb`) — (215 tests passed,in sync: 48 lexer words, 242 builtins typed, 248 documented rows) (expected: 215 tests = 209 + 6 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n287–n290, n289b, n290b | Files: `08, 10, 11, ARCHITECTURE.md`; `sameSymbolIdentity` / `symIsProc` / `importedSymMatches` / `ambiguityMsg` / `checkAmbiguousSym` / `checkAmbiguousType` (08), `ModuleInfo.ownTypeNames` (filled by `skTypeDecl`, 11); `collectProcCandidates` / `collectModuleProcCandidates` de-duplicate imported procs by global slot (not `sigKey`), `ekIdent` calls `checkAmbiguousSym` on its first visit (see notes below); no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps: per-module type registry, generic procs with equal instances, shared alias (see notes below) |
| 7 | `mod-7-include-export` | done (rev 53, base `70b442f`) — (222 tests passed, green)(expected: 222 tests = 215 + 7 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n291–n294, n291b, n293b, n294b | Files: `07, 08, 11, 15, ARCHITECTURE.md`; `ImportItem.kind` 4 = `include`, 5 = `export` (parsed in 07, no AST change), `ReExport` + `ModuleInfo.reexports` (08), `includeFile` / `exportModule` / `includedHasStarExports` and the re-export merge in `buildModuleExports` (11), `skImport` runs an include in place (15); no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps: see the Round 7 notes below |
| 8 | `mod-8-search-paths` | done (rev 54, base `d47e179`) — (227 tests passed, green) (expected: 227 tests = 222 + 5 new; `check_sync.py` unchanged: 48 lexer words, 242 builtins typed, 248 documented rows) | n295–n297, n295b, n297b | Files: `11, ARCHITECTURE.md` (+ helper modules in `tests/new/lib/`); `resolveImportPath` rewritten, new helpers `importCandidatesIn` / `addSearchDir` / `importSearchDirs` (11); order: file dir → its `lib/` → cwd → `NASH_PATH` → app `std/`, `lib/`; `./` `../` strict, absolute paths, `pkg/pkg.nash`, normalised result, searched-list error; no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps: see the Round 8 notes below |
| 9 | `mod-9-repl` | done (rev 55, base `d47e179`) — (228 passed, 0 failed, 0 skipped; `tools/run_repl_tests.py`: 2 REPL tests ok; in sync: 48 lexer words, 242 builtins typed, 248 documented rows; green) (`run_tests.py`: 228 = 227 + `tests/repl/_start.nash`, the empty start script of the REPL tests, which `run_tests.py` counts as a test) | n298–n299 (`tests/repl/`) | Files: `16, 17, 19, 21, 24, ARCHITECTURE.md` (+ new `tools/run_repl_tests.py`, `tests/repl/`); `moduleMemberNames` / `completeModuleName` (19), `inspectModule` / `inspectModuleMember` / `printModulesTable` / `moduleAliasNames` / `moduleBindingNotes` / `printTypeInfo` (21), commands `:modules` and `:complete` (24); `TcSnapshot.curReexports` (21, mirrors `ModuleInfo.reexports`); `:load` rollback (24); `from` / `include` / `export` in `NashKeywords` (16); no new `TypeChecker` / `TypeScope` field; known gaps: see the Round 9 notes below |
| 10 | `mod-10-polish` | done (rev 57, base `f95b58f`) — (231 tests passed, `tools/run_repl_tests.py`: n298, n299 ok; in sync: 48 lexer words, 242 builtins typed, 248 documented rows; green) | n300–n302 | Files: `22, tools/check_sync.py, ARCHITECTURE.md` (+ helper modules `tests/new/lib/m300_*`, `m301_*`, `m302_*`); `ManualSource` (22): manual section 9 MODULES rewritten, section 12 gets `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules`, `:complete`, section 13 gets the module limits; `manual_problems` (check 6 of `check_sync.py`: 78 columns, numbered headings, one `@@KEYWORDS@@` and one `@@BUILTINS@@`, closed fences); no compiler source change and no new `TypeChecker` / `TypeScope` field, so `TcSnapshot` (21) is unchanged; known gaps of the whole workstream: Round 10 notes below |

**Round 1 notes (rev 47).**
* The root scope of every scope chain carries `homeModule: ModuleInfo`; `lookupSym(s, name)` keeps its signature, walks the chain and then the root module's `activeImports` — no call site changed.
* Imports are **direct only** (not transitive); re-export comes with `mod-7`. Since `mod-6` an unqualified value or type provided by two imports is an error (`lookupSym` itself still returns the last import; the check is `checkAmbiguousSym` / `checkAmbiguousType`).
* All top-level symbols of a module are visible to its importers until `mod-4` (`*` export). `importAllows` already honours `allowed` / `excluded` / `isNilImport` (filled by `mod-5`).
* Still global until `mod-3`: `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs`. A generic proc is instantiated in the *calling* module's global context (`enterGlobalContext`), so its body sees the caller's imports, not necessarily its home module's private helpers — to be fixed with `ModuleInfo.genericProcs` in `mod-3`.
* REPL: `whos` lists only the REPL module's own globals (imported symbols are no longer copied into it); full REPL handling is `mod-9`.

**Round 2 notes (rev 48).**
* `exportScope(m)` (08) returns `m.exports` when non-nil and falls back to `m.scope`, so `mod-4` only needs to populate `m.exports` and all qualified lookups automatically respect `*` visibility.
* `lookupModuleAlias(tc, alias)` checks `isLocalSym(tc.scope, alias)` first: a local variable or parameter with the same name as an imported module shadows the module alias inside that scope, whereas another imported symbol of the same name does not.
* `ModuleInfo.genericProcs` is now populated alongside `tc.genericProcs` in `skProc` (11), and `collectModuleGenericProcs(mods, name)` (10) selects generic proc templates belonging to `mods` for `mod.fn(...)` and `mod.fn[T](...)`.
* Qualified variable reads/writes (`mod.x`, `mod.x = v`, `mod.x += 1`, `for x in mod.xs.mitems`), enum members (`mod.member` and `mod.EnumType.member`, including in `case` pattern tags via `staticLiteralTag`), proc/overload/iterator calls (`mod.f(a, k = v)`), and explicit generic calls (`mod.f[T](x)`) are all rewritten in place into bound `ekIdent`/`ekCall` nodes — the VM needed no changes.
* Next is Round 3 (`mod-3-qualified-types`): regenerate `interfaces.txt` first (new helpers in `08` and `10`), then provide `04, 07, 08, 10, 11, ARCHITECTURE.md`.

**Round 3 notes (rev 49).**
* `mod.T` reads `ModuleInfo.types` / `genericTypes`, filled by `skTypeDecl` (11). `mod-4` must apply `*` visibility in `lookupModuleType` / `lookupModuleGenericType` (08), which do not use `exportScope`.
* `tc.types`, `tc.genericTypes`, `tc.genericProcs`, `tc.convs` are still global: unqualified type names are visible across modules, and two modules must not declare types of the same name (`sameType` compares names; generic instances are cached by `Name[args]`). This deviates from 19.2 item 2; `mod-6` only detects the clash of unqualified type names (see the Round 6 notes), the registry itself is still global.
* A generic type or proc of another module is checked in that module's context (`enterHome` / `leaveHome`, 10). Its body may still call procs and operators of the instantiating module (`ModuleInfo.mixinFrom`, `collectProcCandidates`), but not its variables or constants. Generic proc instances are declared in the home module's scope.
* Qualified forms are rewritten to plain type names (constructor, `of`, `newException`, `except`): the VM is unchanged.
* Not done: `object of mod.Parent` (the parser still expects a plain parent name).
* No new `TypeChecker` / `TypeScope` fields, so `TcSnapshot` (21) is unchanged.
* Round 4 (`mod-4-export-star`) pre-scans a module's top-level AST for any `*` marker before type-checking it; this is necessary because a later marker makes earlier unmarked declarations private too. `ModuleInfo.exports` filters both symbol and overload tables; `ModuleInfo.types`, `genericTypes`, and `genericProcs` hold only exported qualified entries in strict modules. Local module scopes and the checker's global type registry retain private declarations for the defining module's own checks.
* Object-field privacy is recorded on `ObjectFieldDef` with the defining file path. Both field reads and named-field construction reject private fields from another file. Discriminator fields are private in strict modules because the current syntax has no export marker on the discriminator declaration.
* `lookupSym` and `collectProcCandidates` now consult `exportScope()` for unqualified imports; qualified type lookup already uses the module type tables, which Round 4 now filters. The global unqualified type registry remains as noted above; Round 6 reports ambiguous unqualified type names but does not make it per-module.
* Next is Round 5 (`mod-5-import-syntax`): regenerate `interfaces.txt`, then provide `04, 06, 07, 08, 10, 11, ARCHITECTURE.md`.

**Round 6 notes (rev 52).**
* Procs: `collectProcCandidates` and `collectModuleProcCandidates` (10) no longer de-duplicate imported procs by `sigKey`. An imported proc is dropped only when it is the same declaration (same global slot: diamond import, later re-export) or when a LOCAL proc has its signature (local shadows imported). Two modules exporting `f(int)` therefore both stay candidates, tie in `overloadScore` and give `ambiguous call to 'f'` (message unchanged, `userProcAccepts` untouched). Regular calls, UFCS `x.f()`, operators and `x.f` without parentheses all use that funnel, so they merge across modules alike.
* Values: `checkAmbiguousSym` (08) runs on the first visit of an `ekIdent` (10, `e.typ.isNil`). It is silent when the name is bound in the local scope chain, when only one import provides it (import filters `importAllows` applied) or when any provider is a proc; otherwise `TypeError: Ambiguous identifier 'x' (imported from both 'a' and 'b'); qualify it as 'a.x' or 'b.x'` (aliases of the bindings are used). Symbol identity: the global slot; enum constants compare slot and enum type (the built-in `mJan`..`dSun` are one symbol). A proc mixed with a non-proc of the same name is not reported (the old rule, last import, still applies).
* Types: `ModuleInfo.ownTypeNames` (filled by `skTypeDecl`, 11) lists the types a module declares itself; `checkAmbiguousType` (08) is called for every unqualified type name in `resolveTypeBase` and reports `Ambiguous type 'T' ...` when the module does not declare `T` itself and two direct imports export different types or generic types named `T` (`ModuleInfo.types` / `genericTypes`, filters applied; the same `NType` reached twice is one type).
* Still global (not solved by this round): `tc.types`, `tc.genericTypes`, `tc.genericProcs`. Two modules that declare a type of the same name still overwrite one another in `tc.types`, `sameType` compares objects by name, and a qualified constructor `a.T(...)` is rewritten to the plain name `T`; a per-module type registry (e.g. internal unique names) is future work, so the ambiguity error is the only supported way to use such modules together (or import only one of them). Unqualified types are also still visible without regard to `from M import` filters.
* Known gaps: generic procs from two modules whose instances have the same signature still resolve to the first (the `dupe` rule of `userProcAccepts`); `import a as m` + `import b as m` (one alias for two modules) still lets the last module win for qualified VARIABLES (qualified PROCS merge and tie like unqualified ones); a qualified read `m.x` is rewritten to an `ekIdent` named `x`, and when such an argument is checked twice (6.2) it is re-resolved by the unqualified name, which can bind another module's `x` when the name is ambiguous or not imported unqualified (pre-existing, fix = remember the bound symbol on the node); an ambiguity raised while an argument of a user proc call is checked speculatively is swallowed by `userProcAccepts` and shows up as that call's "No overload ... accepts" error.
* Existing helper modules that export the same non-proc name or the same proc signature AND are imported together AND used unqualified now fail with the new errors (before, the later import silently won): qualify, use `except` / `from M import`, or mark exports with `*`.
* Next is Round 7 (`mod-7-include-export`): regenerate `interfaces.txt` (new helpers in `08`), then provide `07, 08, 11, 15, ARCHITECTURE.md`.

**Round 7 notes (rev 53).**
* Syntax (07): `include a, "b/c"` (one `ImportItem` of kind 4 per file, no `as`), `export M`, `export M, N`, `export M except a, b` (kind 5; `except` needs a single module, no `as`). Both statements are top-level only (the `'import' is only allowed at top level` check of `skImport` covers them) and reuse `skImport`, so `impRawPaths` / `impItems` stay parallel and the VM dispatches on `impItems[0].kind`.
* `include` (11, `includeFile`): the file is resolved with `resolveImportPath` (mod-8 will change the search order for include as well), parsed and checked with `tc.checkStmt` directly in the CURRENT scope and `curModule`: it shares private symbols, may declare globals/procs/types and sees the includer's earlier declarations. `loadingStack` holds every module being imported and every file being included, so a cycle (`a` includes `b` includes `a`, a module including itself, an included file importing its includer) is `ImportError: Circular include detected: <path>` (or the existing `Circular import detected` when an import closes the cycle). The statements are stored in `s.impCompiled`; the VM (15) executes them in place at every execution of the statement (no once-per-file filter, unlike imports).
* `tc.curFile` is NOT switched to the included file (this replaces the earlier plan text): `ownerFile` of private object fields and `SymInfo.ownerFile` are compared with `curFile`, and an included declaration belongs to the including module. Consequence: a TypeError raised inside an included file names the including module's file with the line of the included file.
* Strictness: `includedHasStarExports` (11) pre-scans the `include`d files (recursively, one extra parse per file) so that a `*` marker inside an included file makes the including IMPORTED module strict from its first declaration (mod-4 decides privacy of fields while declaring). The main script has no strict mode, as before.
* `export M` (11, `exportModule`): `M` must already be imported by the current module, named by its alias, short name or a path (alias first when the name has no `/` or extension); otherwise `ImportError: Cannot export 'M': the module is not imported here`. It records `ReExport(modInfo, excluded)` in `curModule.reexports`; `buildModuleExports` merges, after the module's own symbols: the forwarded `exports.syms` / `exports.overloads` (the exporter's own symbol wins over a forwarded value, procs of one name merge de-duplicated by `(isGlobal, slot)`) and `types` / `genericTypes` / `genericProcs` (so `importer.T` works for a forwarded type). Chains work (`export` of a module that itself re-exports). Re-exports do not make a module strict and are not filtered by `*`. A repeated `export` of one module keeps only the names excluded by both statements. Nothing runs at execution time for an export: the module's statements ran with its `import`.
* Known gaps: `export` of single symbols (`export math.sin`) and of types by name is not supported (modules only); `from M import a` followed by `export M` forwards ALL of M's exports, not only `a`; an `export` in the main script / REPL is accepted and has no effect (nobody imports it); `export M except nope` does not check that `nope` exists; a failed REPL import does not roll back `ModuleInfo.reexports` (a field of a `ref` object that `TcSnapshot` copies by reference) — mod-9 verifies the rollback; `include` inside a top-level block (`if` ...) is accepted and checked in that block's scope.
* Next is Round 8 (`mod-8-search-paths`): regenerate `interfaces.txt` (new `ReExport` type in `08`, `includedHasStarExports` / `includeFile` / `exportModule` in `11`), then provide `11, ARCHITECTURE.md`. `resolveImportPath` is now also used by `include` and `export` (and by the star pre-scan), so its new search order and error text apply to all three.

**Round 8 notes (rev 54).**
* Order (11, `importSearchDirs`): directory of the importing file (`tc.dirStack[^1]`; the working directory when `dirStack` is empty), its `lib/`, the working directory, the `NASH_PATH` entries (`PathSep`-separated, empty entries skipped, relative entries are relative to the working directory), `getAppDir() / "std"` and `getAppDir() / "lib"` (only when they exist). A directory named twice is searched once. 19.4 used to put the working directory second; it now follows the Round 8 plan above (the project's own `lib/` wins over a stray file in the working directory). Behaviour change: before, the candidates alternated `dir/x.nash`, `cwd/x.nash`, `dir/x.nsh`, `cwd/x.nsh`; now every directory is tried completely (`.nash`, `.nsh`, package form) before the next one.
* Inside one directory (`importCandidatesIn`): `raw.nash`, `raw.nsh`, then, only when `raw` has no `.nash` / `.nsh` extension and `dir/raw` is a directory, `dir/raw/<last component of raw>.nash` / `.nsh` (`import pkg` -> `pkg/pkg.nash`, `import lib/pkg` -> `lib/pkg/pkg.nash`). A plain file wins over a package of the same name in the same directory.
* `./x` and `../x` are searched only in the importing file's directory (working directory without a current file); a path that `isAbsolute` is used as is (nothing is searched). These two forms are what `"../x"` / `"./x"` mean in `import "../x"` / `include "./x"`.
* CONTRACT: the returned path is `normalizedPath(absolutePath(file))`. The path is the key of `tc.modules`, `tc.loadedModules` and `tc.loadingStack`, so `lib/a` imported from two directories (or through `../`) is one module, and the circular-import text shows a clean path.
* Error: `ImportError: Module not found: 'x' (searched: <dir>, <dir>, ...)` lists every searched directory (an absolute path says `absolute path`); for a plain name it ends with `; NASH_PATH is not set` when the variable is empty. The text still starts with the old `Module not found: 'x'`.
* `include`, `export M` (when `M` is a path) and the star pre-scan of `include`d files (`includedHasStarExports`) call the same `resolveImportPath`, so they follow the new order.
* Not tested automatically: `NASH_PATH`, the application's `std/` / `lib/` and absolute paths (Nash has no `putEnv`/`getEnv` builtin and the runner cannot set the environment; absolute paths depend on the machine). Manual check for `NASH_PATH`: put `proc np297(): int = 1` into `/tmp/np/np297.nash`, then run a script with `import np297` and `echo np297()` as `NASH_PATH=/tmp/np <nash> script.nash`.
* Known gaps: only `/` separators are recognised for `./` and `../`; the parser's handling of `./` and `../` paths (07, `parseImportItem`, not changed here) is only exercised with quoted paths (n297); a `:`-separated `NASH_PATH` is split with `PathSep` of the build platform; the REPL has no current file, so it searches the working directory, its `lib/`, `NASH_PATH` and the application directories (completion of module names is Round 9).
* Next is Round 9 (`mod-9-repl`): regenerate `interfaces.txt` (new `importCandidatesIn` / `addSearchDir` / `importSearchDirs` in `11`), then provide `16, 17, 19, 21, 24, ARCHITECTURE.md`. `import <Tab>` completion can reuse `importSearchDirs(tc)` (11 comes before 19 in the include order).

**Round 9 notes (rev 55).**
* Completion (19): `alias.<Tab>` uses `lookupModuleAlias` first (a local variable of that name shadows the alias), then enum types, then the receiver's methods, as before. `moduleMemberNames(mods)` is the single list of exported names (`exportScope(m)` syms and overloads, `m.types`, `m.genericTypes`, `m.genericProcs`); `?alias` and `:modules` (21) use the same tables. `completeModuleName` follows `resolveImportPath`: `./x` / `../x` only the importing file's directory (the working directory in the REPL), an absolute prefix is listed as typed, anything else searches every `importSearchDirs(tc)` directory. Quoted paths (`import "lib/x`) still use the file completion of strings.
* The ghost hint (20) calls `getCompletions` on every key press, so `import ` + nothing typed offers the first module of the search path as a hint; `completeModuleName` only reads directories (no process).
* Introspection (21): `?alias.member` looks at proc candidates first (`collectModuleProcCandidates`), then `lookupQualifiedSym`, then module types, generic types and generic procs; private object fields (`ObjectFieldDef.isPrivate`) are hidden. A name that is not exported prints `Module 'm' does not export 'x'.` on stderr and does not fall through to the expression check.
* Rollback: `TcSnapshot` now copies `curModule.reexports` (the known gap of the Round 7 notes). The other `ModuleInfo` tables of the REPL's own module (`types`, `genericTypes`, `genericProcs`, `exports`, `ownTypeNames`) are NOT rolled back: nobody imports the REPL module, so they are only visible through `?` of itself. A module created by a failed import lives only in the copy of `tc.modules` that the snapshot holds, so it disappears with the restore; `tc.loadedModules` / `loadingStack` are restored as before. `:load` now restores after a `NashCompileError` (parse, type check, import errors); a runtime error of the loaded file does not roll back (the VM state is consistent with the checker then).
* Tests: n298 / n299 run through `tools/run_repl_tests.py` because they need stdin. A plain `nash` with a piped stdin runs stdin as a script (25), so the runner starts `nash -i _start.nash` (an empty script, `tests/repl/_start.nash`); it assumes `replLoop` and the line reader (20, 23) also work without a terminal (non-tty branch of `evalReplInput`). With `-i` the REPL's `dirStack` is the directory of `_start.nash`, i.e. `tests/repl`. Their expected files list lines in order (exact, `~` substring, `NOT:`) so unrelated output does not break them.
* Known gaps: `from M import <Tab>` / `import M except <Tab>` do not complete the names of `M`; `export <Tab>` completes files, not the imported aliases; `ManualSource` (22) was not updated yet (done in mod-10); a module whose body fails at RUN time stays registered in `tc.loadedModules` (the VM already ran part of it), so a second `import` of it in the REPL is a no-op; `:modules` does not show which names an `except` / `from` filter hides, only the filter text.
* Next is Round 10 (`mod-10-polish`): regenerate `interfaces.txt` (new procs in `19` and `21`), then provide `22, tools/check_sync.py, ARCHITECTURE.md`; the manual must also describe `:modules`, `?mod`, `?mod.sym` and `:complete`.

**Round 10 notes (rev 57).**
* Manual (22): `ManualSource` section 9 (MODULES) now covers the five import forms, `include` / `export`, qualified use, `*` visibility, name clashes, the search order and the top-level rules; section 12 lists `alias.<Tab>`, `import <Tab>`, `?alias`, `?alias.name`, `:modules`, `:complete` and that a failed import / `:load` is rolled back; section 13 lists the module limits. The lines of the manual are checked by check 6 of `tools/check_sync.py` (`manual_problems`).
* Tests: n300 (legacy modules), n301 and n302 (strict modules) are written to work with the GLOBAL type and converter registry: n300 relies on a converter of `m300_base` applying in `main` although `main` only imports `m300_mid`; n302 never reads `e.msg` of a type declared in a strict module (it uses `getCurrentExceptionMsg()`), because an inherited `msg` field of such a type might be flagged private by the Round 4 rule. If one of them fails, first check whether the failure is one of the gaps below before changing the test.
* Final state of the module system (what is true after round 10): per-module scopes with `ModuleInfo` (1); qualified values, procs, generics, enum members and assignment (2); qualified types, constructors, `of`, `except` (3); opt-in strict `*` visibility and private object fields (4); `import as` / `except`, `from import`, `from import nil` (5); overload merging and ambiguity errors (6); `include` and `export` (7); search paths and packages (8); REPL completion, `?alias`, `:modules`, `:complete`, rollback (9); manual and checks (10). The VM changed in one place (`include`).
* Consolidated known gaps (each was found in the round named; none is a regression): (a) types, generic types, generic procs and converters are global (rounds 1, 3, 6): same-named types of two modules overwrite each other in `tc.types`, a qualified constructor is rewritten to the plain name, unqualified types ignore `from M import` / `except`, a converter of a loaded module applies in every module; (b) generic procs of two modules whose instances have one signature resolve to the first, and `import a as m` + `import b as m` lets the last module win for qualified variables (6); (c) a qualified read `m.x` is rewritten to an `ekIdent` named `x`, so a second check of the same argument re-resolves it by the unqualified name; an ambiguity raised while an argument is checked speculatively shows up as that call's "No overload ... accepts" error (6); (d) `object of m.Parent` is not parsed (3); (e) `export` forwards whole modules only, `from M import a` + `export M` forwards all of M, `export` in the main script / REPL has no effect, `export M except nope` does not check `nope`, `include` inside a top-level block is accepted (7); (f) `./` and `../` need `/`, symbolic links are not resolved, `NASH_PATH` / absolute paths / the application's `std/` have no automatic test (8); (g) REPL: `from M import <Tab>` and `export <Tab>` do not complete names, a module that fails at run time stays in `tc.loadedModules`, `:modules` does not list the names a filter hides, the other `ModuleInfo` tables of the REPL's own module are not rolled back (9).
* A per-module type registry (gap a) is the natural next project: give every declared type a unique internal name (module path + name), keep the printed name, and make `resolveTypeBase` / `sameType` / the generic caches use it. It touches 04, 05, 08, 10, 11 and every place that compares `NType.name`; plan it as its own roadmap section, not as a quick fix.
* `interfaces.txt` needs no regeneration for this round (no Nim signature changed). The work board row in 14.9 still says "round 9/10 delivered": the maintainer updates it after the green run (14.3 step 6), together with the "Last verified state" test count.

### 19.7 How to continue in a fresh chat (AI Hand-off Protocol)

When starting a fresh chat for Round `N`:
1. **Maintainer gives the AI:** `ARCHITECTURE.md`, `interfaces.txt`, `tools/patch_engine.py`, `tools/patch_template.py`, and the exact `src/*.nim` files listed for Round `N` in 19.5/19.6 (packed via `tools/pack.py` or uploaded directly), with the prompt: *"ทำ Round N (`mod-N-...`) ของ Section 19 ใน ARCHITECTURE.md"*.
2. **AI must:**
   * Read Sections 0, 10, 14, and 19 of `ARCHITECTURE.md` first.
   * Verify the base commit hash and check that all required files for Round `N` are present (if any file is missing, stop and ask the maintainer — rule R7/R10).
   * Implement ONLY Round `N`'s scope (rule R4). Follow the R9 rule strictly (no new `TypeKind`, `ValKind`, `ExprKind`, `StmtKind`, or `TokKind` enum members).
   * Deliver one self-contained patch script `tools/patch_mod<N>_<topic>.py` that includes:
     1. The code edits in `src/*.nim`
     2. New test files `tests/new/n2XX_*.nash` + `.expected` (and helper modules in `tests/new/lib/`) via `p.new_file(...)`
     3. An edit to `ARCHITECTURE.md` updating the revision line, history, Section 19.6 status board (marking Round `N` as `delivered` and recording any implementation notes for Round `N+1`).
   * Conclude with the standard **HAND-OFF NOTE** (14.5) stating the files changed, tests added, `check_sync.py` / `interfaces.txt` reminders, and what Round `N+1` needs next.

---

## 20. Native standard-library modules (`import times`, `json`, `html`) — roadmap and status

**Read this section first when you start or continue this workstream in a fresh chat.** It is the shared memory and contract of the whole
workstream (rule R8: every round's patch MUST update the status board in 20.6 and any design detail in 20.2-20.5 that changed in that round).
Section 19 (the module system) must be read first: this project reuses its machinery and does not change it.

### 20.1 Goal

Today every builtin function and builtin type is visible everywhere (section 9; the date/time types are "always visible", `NOTE(design)` in `newTypeChecker`, 08). The maintainer wants the
Nim way: a script says which library it uses, and a library of the language itself is a module like any other.

```nim
import times, json, html            # native modules: no file is looked up
var res = html.parseHtml(src)        # qualified use
var res2 = parseHtml(src)            # unqualified use (the module is imported)
var t = times.now                    # qualified zero-arg call without () works too!
import html as h                     # h.parseHtml(src); parseHtml alone is then an error
from json import toJson              # only toJson unqualified, json.xxx always works
import json except toJsonPretty
from times import nil                # qualified only
```

Without the import a builtin of such a module is an error (20.2 item 4): `Unknown proc 'parseHtml' (builtin of module 'html': add 'import html')`.
Only **`times`**, **`json`**, and **`html`** require an explicit `import`; **`re`**, **`unicode`**, **`os`**, **`osproc`**, and **`sets`** remain always-available core builtins without importing.

### 20.2 Design and invariants (do not violate these, section 10 style)

1. **A native module is a `ModuleInfo`, not a file.** New fields on `ModuleInfo` (08, a ref object, NOT a `TypeChecker` field): `isNative: bool`, `nativeName: string`. It has no `scope` entries, no slots, no
   statements (`impCompiled` stays empty for it). `import html` calls the same `addImportBinding` / `bindImportItem` as a file import, so `as`, `except`, `from M import a, b`, `from M import nil`,
   `include`-free repeated imports (`mergeImportFilter`) and `export html` (a native module may be re-exported like any other) need no new code. R9: no `tkModule` / `vkModule`, no new enum member.
2. **The registry is ONE table**, in a new file `src/08b_std_modules.nim` (included after 08, before 09): module name (`"times"`, `"json"`, `"html"`) -> builtin names, and later (round 3) type names and enum constants. Helpers:
   `nativeModuleOf(name: string): string` (owner of a builtin name, `""` = core), `nativeModuleNames()`, `nativeMembers(module)`. It cannot read `BuiltinDocs` (16 comes after 08-11), so
   `tools/check_sync.py` gets a check 7: every `BuiltinDocs` row whose category is mapped (`HTML` -> `html`, `Date/Time` -> `times`, `JSON` -> `json`) is in the table
   and the table names only documented builtins. Categories that mix modules and core (`Table/JSON`, 6 rows) are classified name by name in the table, with a comment per name.
   `Regex`, `Unicode`, `OS`, `Process`, and `Set` stay in core (`""`). A name belongs to a native module only when NO core builtin shares it: the author greps the `of "name":` labels of 09 and 13 for every name he moves; a shared name stays core.
3. **Qualified calls (`html.parseHtml(x)`) AND zero-arg dot calls (`times.now`) reuse the module branches of `checkExpr` (10).**
   * In the `ekCall` branch where `lookupModuleAlias` returns modules: when one of them is native and owns `mname`, the call is rewritten in place to the plain `ekIdent` call `mname(args)` and checked by `checkBuiltinCall` (09), so named arguments, UFCS-style argument order and the VM are unchanged.
   * In the `ekDot` branch where `lookupModuleAlias` returns modules (per Decision E): when one of them is native and owns `e.dotField`, rewrite `e` in place into a 0-arg `ekCall` (`mname()`) and check it via `checkBuiltinCall(tc, mname, @[], e.line)` so `times.now`, `times.utc`, `times.local`, `times.getTime`, `times.epochTime` work without parentheses!
   * A qualified call always works whatever `from M import` / `except` filters say (as for file modules, 19.1). An unknown name gives `Undeclared proc 'x' in module 'html'` (or `'Undeclared identifier'`).
   * INVARIANT (6.2: argument expressions may be checked several times): from round 2 on, the rewritten `ekCall` carries `Expr.callStd: bool` (set by the rewrite, read by the gate) so re-checking an argument passes the gate even under `import html as h` or `from html import nil`.
4. **Visibility = one gate, in front of the builtin typing.** `nativeVisible(tc, name)` (08b): true when `name` is core, or when the current module (`tc.curModule.activeImports`)
   has a binding of the owning native module that passes `importAllows(binding, name)`. It is called at the top of `checkBuiltinCall` (09), which returns `(false, nil)` when the name is not visible, so
   the three call sites in 10 (receiver without parentheses `n.text`, method style `x.f(a)`, plain `f(a)`) need no change and user procs of the same name keep working (user procs are tried first, 6.3).
   `builtinAcceptsNamed` / `arrangeBuiltinNamed` (10) are name based and run BEFORE `checkBuiltinCall`: they must test `nativeVisible` too. The final "Unknown method or proc" / "Undeclared" errors add
   the hint `(builtin of module 'html': add 'import html')` through `nativeHint(name)` (08b). The internal builtins the operators are lowered to (`tmOpNames`: `timeAdd` ...) are NOT in the registry and
   stay ungated: an operator on a `DateTime` works wherever a `DateTime` value exists.
5. **No permanent CLI flags — requiring `import times, json, html` becomes the standard default behaviour (Decision B).**
   Rev 67 removed the transition field `TypeChecker.strictStd`; the gate has no switch.
6. **Types and enum constants (round 3, implemented in rev 62):** `HtmlNode` (html), `JsonNode` (json), `DateTime`, `Duration`, `TimeInterval`, `Timezone`, `Month`, `WeekDay` (times) and the enum constants `mJan..mDec`, `dMon..dSun` (times; read from `tMonth` / `tWeekDay`, never listed twice) are gated; `Regex`, `Rune`, `Process`, `HashSet` stay core.
   * Registry (08b): `NativeHtmlTypes` / `NativeJsonTypes` / `NativeTimesTypes`, `nativeTypeNames(module)`, `nativeTypeOwner(name)`, `nativeTypeValue(name)` (the canonical `NType`, never `tc.types[name]`, which a user type of the same name may have replaced).
   * `getOrCreateNativeModule` (08b) fills `ModuleInfo.types` and, for `times`, the enum constants into the native scope, so `html.HtmlNode`, `times.Month`, `times.mJan` and `times.Month.mJan` use the ordinary qualified lookup of section 19 (`lookupModuleType`, `lookupQualifiedSym`; no new code in 10). `from times import Month, mJan` passes `bindImportItem` (11) for the same reason.
   * Gate for a type NAME: `requireNativeType` (08b, forward-declared in 08) is called for an UNQUALIFIED name in `resolveTypeBase` (08), `exprToType` (10), `Month.mJan` (10) and an object constructor `DateTime(...)` (10). It passes when `strictStd` is off, when the current module declares a type of that name (`ownTypeNames`), or when `nativeOwnerVisible` finds a binding by the rule of `nativeVisible` (a `from` binding or the module bound under its own name, and `importAllows(binding, TYPE name)`): `from times import now` does NOT offer `DateTime`, and `import times as t` offers only `t.DateTime`.
   * Gate for a constant: `checkNativeConst` (08b) runs on the FIRST visit of an `ekIdent` (10, `e.typ.isNil`, like `checkAmbiguousSym`) and tests the identity of the enum type (`tMonth` / `tWeekDay`), so a user enum with a member `mJan` is untouched; a node rewritten from `times.mJan` is already bound and never asks again. A qualified constructor `times.DateTime(...)` is rewritten to the plain constructor and marked `callStd` (the field is reused) so that a re-check (6.2) passes.
   * Errors: `Unknown type 'DateTime' (type of module 'times': add 'import times')`, `Undeclared identifier 'mJan' (constant of module 'times': add 'import times')`.
   * Only type NAMES are gated, not values: a `Month` returned by a module that imported `times` is usable by a script that never writes the name. A generic of module M is checked in the context of M (`enterHome`, 08), so `Month` inside it needs M's import, not the instantiating script's (n335).
   * NOT gated, on purpose: `x of T` (native types have no inheritance and the rewritten node cannot be told apart on a re-check), `tc.types` lookups by internal code, generic parameter names.
   * Confirmed green by the maintainer (rev 62: 262 passed, 0 failed, 0 skipped).
   * Confirmed by the maintainer (rev 64): (1) the import filters apply to type names, so `from times import now` hides `DateTime`; (2) `x of DateTime` is not checked for the import; (3) a value of a native type that comes through a lib is usable without the import as long as its type name is not written; (4) names forwarded by `export` pass the gate.
7. **The VM changes at most in one place.** A native import has nothing to execute; the `skImport` executor (15) skips an item without compiled statements.
8. **Search order of `import name` (Decision C):** a bare name (`import json`) or `std/name` (`import std/json`) that is in the registry ALWAYS resolves to the native module, even when a file `json.nash` exists in a search directory; `import "./json"`, `import "../json"` or a name with an extension (`json.nash`) forces the file. `resolveImportPath` (11) stays the only file resolver; the native lookup runs before it, in the `skImport` branch.
9. **Not gated, on purpose (Decisions A & D):** syntax-level forms (`$"cmd"`, `$$"cmd"`, `re"..."` / `r"..."` literals, `!cmd`), `re`, `unicode`, `os`, `osproc`, `sets`, and all other core builtins.
10. **What the gate looks at (`nativeOwnerVisible`, 08b):** only the bindings of `tc.curModule` (each file has its own imports). A native binding counts when `importAllows` passes AND it is a `from` binding or the module is bound under its own name; so `import html as h` offers `h.x` but not `x` (Nim). A file module counts when `importAllows` passes and it re-exports the native module, also through a chain, without excluding the name (`forwardsNative`). A hidden name is "not a builtin" in `checkBuiltinCall(..., viaModule = false)`; qualified calls pass `viaModule = true`, and the rewritten nodes carry `Expr.callStd` (ekCall) / `Expr.fjStd` (ekFromJson). Errors carry the suffix of `nativeHint`. Tests: n338, n338b, n339.
11. **REPL and manual (round 4, implemented in rev 63).** A native module is shown by the REPL through the tables a file module uses (`moduleAliases`, `activeImports`, `ModuleInfo.types`); the names that have no scope entry are read from the registry of 08b, so completion, inspection and the checker cannot drift.
    * `moduleMemberNames` (19): for `m.isNative` the names are `nativeMembers(m.nativeName)`, `nativeTypeNames` and the members of the enum types (`mJan..dSun`; the file-module code hides them because every scope is seeded with them). `alias.<Tab>`, the count of `?alias` and of `:modules` all use it.
    * `completeModuleName` (19) takes `withNative` (false after `include`): bare `ti` -> `times`, `std/js` -> `std/json`; a file module of the same name is not listed twice.
    * Identifier completion (19): the pools of builtin types, builtin functions, `tc.globalScope.syms` (the seeded constants) and `tc.types` pass `nativeNameShown` / `nativeConstShown` / `nativeTypeShown`, which call the gate predicates of 08b (`nativeVisible`, `nativeOwnerVisible`); a user type or enum that replaced a native name is recognised by reference identity and stays visible. A native binding is skipped in the loop over `activeImports` because those pools already cover it.
    * `:modules` (21): native rows (`ModuleInfo.nativeName`, note `native`, path `(built in)`), also found through `curModule.moduleAliases` when the module is not a key of `tc.modules`; rows are ordered by path, then by name (the native rows share one path). `?alias` prints `(built in, native module)`; `?alias.name` of a builtin prints its `BuiltinDocs` row (`nativeModuleOwns`).
    * `?name` (21, rev 66): a builtin, type or `times` constant that is not visible is still described, followed by `Module: <m> (not imported: add 'import <m>')` (`printNeedsImport`).
    * `from M import <Tab>` (19, rev 67, `fromImportNames`): names of a native module, or of a file module already in `tc.modules` (including names it forwards from a native module). Tab never loads a module.
    * Not changed: 16, 17 (a native alias is a key of `curModule.moduleAliases`, which the highlighter reads: check by hand that `times` is underlined after `import times`), 24, `TcSnapshot`.
    * REPL tests: n336–n337 run without `--strict-std`; n337b (`# nash-flags: --strict-std`) covers the gate of the identifier completion: hidden before the import, `DateTime` / `mJan` after `import times`, nothing unqualified after `import html as h` (only `h.parseHtml`), `from json import toJson` offers `toJson` and not `toJsonPretty`. Still by hand: the highlighter (`times` underlined after `import times`).

### 20.3 Maintainer decisions (answered before Round 1)

| # | Question | Maintainer's Decision |
|---|---|---|
| A | Which modules require `import`? | **Only `times`, `json`, `html` require `import`.** `re`, `unicode`, `os`, `osproc`, `sets` do NOT require `import` and remain immediately usable as before. |
| B | Strict mode & flags? | **Requiring `import` for `times`, `json`, `html` is the final default behaviour everywhere (scripts & REPL), with NO CLI flags.** (Any transition switch in rounds 2-4 is purely temporary so existing tests stay green until migrated in round 5.) |
| C | Local `json.nash` vs `import json`? | **Native wins** for `import json` / `import std/json`. Writing `import "./json"` forces the local file. |
| D | Does `re"..."` need `import re`? | **No** — since `re` remains ungated (Decision A), all regex literals, types, and functions work without import. |
| E | `times.now` without parentheses `()`? | **Yes — supported right from Round 1!** Qualified access to a 0-arg native builtin (`times.now`, `times.utc`, `times.local`, etc.) via `ekDot` rewrites in place to a 0-arg call. |
| F | `import times, json` on one line? | Supported (`impItems` is already a list). |

### 20.4 Work plan & exact files to send per round

Every round: patch `tools/patch_mod-import<N>.py` (R6) + tests in the reserved range `n310`-`n339` (R2; helper files in `tests/new/lib/` named `m3NN_*.nash`) + the update of 20.6 inside the same patch + hand-off note (14.5).

* **Round 1 — `mod-import1` (`std-1-registry-import`): registry (`times`, `json`, `html`), native `ModuleInfo`, `import`, qualified calls `m.fn(...)` & zero-arg `times.now`. Purely additive.**
  * **What it does:** Create `src/08b_std_modules.nim` with `html`, `times`, `json` and their builtin names; `ModuleInfo.isNative` / `nativeName` (08); native branch in `skImport` (11): bare name or `std/name` in the registry -> native `ModuleInfo` created once under `"native:" & name`, bound through `bindImportItem`; unknown names in `from html import x` raise `ImportError`; qualified call rewrite in `10_typechecker_expr.nim` for both `ekCall` (`html.parseHtml(x)`) and zero-arg `ekDot` (`times.now`); `check_sync.py` check 7.
  * **Files maintainer MUST send for Round 1:**
    1. `nash.nim`
    2. `src/07_parser.nim`
    3. `src/08_typechecker_core.nim`
    4. `src/09_typechecker_builtins.nim`
    5. `src/10_typechecker_expr.nim`
    6. `src/11_typechecker_stmt.nim`
    7. `src/15_vm_exec.nim`
    8. `src/16_runner_docs.nim`
    *(plus `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`)*
  * **Tests:** `n310`-`n315` (import + qualified call of `times`, `json`, `html`, zero-arg `times.now`, `as`, `except`, `from import`, `from import nil` + qualified call, unknown name in `from html import nope` error, `import std/json`, local `json.nash` overridden by native `import json` while `import "./json"` loads the file, user proc shadowing).

* **Round 2 — `mod-import2` (`std-2-gate-strict`): the visibility gate for functions (`times`, `json`, `html`).**
  * **What it does:** Add `nativeVisible` / `nativeHint` (08b); gate at the top of `checkBuiltinCall` (09) and in `builtinAcceptsNamed` / `arrangeBuiltinNamed` (10); `Expr.callStd` (04) set by qualified `ekCall`/`ekDot` rewrite so re-checking an argument passes the gate; helpful error hint `(builtin of module 'html': add 'import html')` (10). To keep the 231 existing tests green before Round 5 migration, enable the gate via a temporary `# nash-flags: --strict-std` test header in `run_tests.py` (or temporary flag in `25_cli_main.nim` removed in Round 5).
  * **Files maintainer MUST send for Round 2:**
    1. `src/04_types_ast.nim`
    2. `src/08_typechecker_core.nim`
    3. `src/08b_std_modules.nim`
    4. `src/09_typechecker_builtins.nim`
    5. `src/10_typechecker_expr.nim`
    6. `src/21_repl_engine.nim`
    7. `src/25_cli_main.nim`
    8. `run_tests.py`
    9. `ARCHITECTURE.md`
  * **Tests:** `n316`-`n325` (error without import incl. hint, works after `import`, `import html as h` makes only `h.parseHtml` valid, `from json import toJson` hides `fromJson`, `times.now` works with `from times import nil`, UFCS `n.text` gated, named arguments gated, `callStd` survives second check, operators on `DateTime` work, `re`/`unicode`/`os`/`sets` still work without import).

* **Round 3 — `mod-import3` (`std-3-types`): types and enum constants (`HtmlNode`, `JsonNode`, `DateTime`, `Month`, etc.).**
  * **What it does:** Register native types (`HtmlNode`, `JsonNode`, `DateTime`, `Duration`, `TimeInterval`, `Timezone`, `Month`, `WeekDay`) and enum constants (`mJan..dSun`) in `08b_std_modules.nim`; gate unqualified type names and `mJan..dSun` on `nativeVisible`; support qualified types `html.HtmlNode`, `times.DateTime`, `times.Month.mJan` and `times.mJan`. (`Regex`, `Rune`, `Process`, `HashSet` remain ungated core types.)
  * **Files maintainer MUST send for Round 3:**
    1. `src/08_typechecker_core.nim`
    2. `src/08b_std_modules.nim`
    3. `src/10_typechecker_expr.nim`
    4. `src/11_typechecker_stmt.nim`
    5. `ARCHITECTURE.md`
  * **Tests:** `n326`-`n335` (type in `var`, proc signature, field without import is an error with hint; with import ok; qualified type `html.HtmlNode` and enum member `times.mJan` / `times.Month.mJan`; value returned by a user module is usable without import in the main script when the type name is not written).

* **Round 4 — `mod-import4` (`std-4-repl-docs`): REPL completion/inspection, `:full_help` manual & `check_sync.py`.**
  * **What it does:** `alias.<Tab>` and `?alias` / `?alias.name` for a native module (`19_completion.nim`, `21_repl_engine.nim`), `:modules` lists imported native modules with note `native`, `import <Tab>` offers `times`, `json`, `html`, highlighter underlines native aliases (`17_repl_highlight.nim`), unqualified completion respects whether `times`/`json`/`html` are imported, update `ManualSource` (`22_pager_manual.nim`) sections 9, 12, 13.
  * **Files maintainer MUST send for Round 4:**
    1. `src/16_runner_docs.nim`
    2. `src/17_repl_highlight.nim`
    3. `src/19_completion.nim`
    4. `src/21_repl_engine.nim`
    5. `src/22_pager_manual.nim`
    6. `src/24_repl_loop.nim`
    7. `tools/check_sync.py`
    8. `ARCHITECTURE.md`
  * **Tests:** `n336`-`n337` as REPL transcripts in `tests/repl/` (`tools/run_repl_tests.py`).
  * **Delivered in rev 63:** changes in 19, 21, 22 only (details: 20.2 item 11); 16, 17, 24 and `tools/check_sync.py` were sent and needed no edit.

* **Round 5 — `mod-import5` (`std-5-migrate-flip`): migrate existing tests and make gated `times`/`json`/`html` the permanent default (no CLI flags).**
  * **What it does:** Add `import times`, `import json`, `import html` to the existing test files in `tests/baseline/*.nash` and `tests/new/*.nash` that call those builtins; make gated visibility the permanent default in `08_typechecker_core.nim` and remove any temporary transition flag from `25_cli_main.nim` / `run_tests.py`.
  * **Files maintainer MUST send for Round 5:**
    1. `src/08_typechecker_core.nim`
    2. `src/08b_std_modules.nim`
    3. `src/25_cli_main.nim`
    4. `run_tests.py`
    5. The list/pack of existing `.nash` test files that fail when the gate is turned on by default (can be found by flipping `strictStd = true` locally and running `run_tests.py`).
    6. `ARCHITECTURE.md`
  * **Tests:** `n338`-`n339` (verifying permanent default behaviour without any flags) + all existing tests passing.

### 20.5 Effort and risk (an estimate from reading the code, not from compiling it)

| Round | New / changed files | Hotspots | Size | Main risk |
|---|---|---|---|---|
| 1 | 1 new + 6 changed (+ 2 to verify) | 08 (`ModuleInfo`) | small-medium | the mixed `Table/JSON` rows and shared builtin names; zero-arg `ekDot` rewrite (`times.now`) |
| 2 | 8-9 changed | 04, 08, 21 | medium | re-checking a rewritten qualified call (`callStd`); name-based paths before `checkBuiltinCall` |
| 3 | 4-5 changed | 08 | medium | `tc.types` / enum seeding (`mJan..dSun`); gate must not break `JsonNode` literals, `%` or `DateTime` operators |
| 4 | 6-7 changed | 17, 19, 21, 22, 24 | small-medium | REPL word lists vs imported native modules; 78-column rule of the manual |
| 5 | test scripts + 3 source files | none | small in code, medium in test migration | adding `import times/json/html` to existing test scripts cleanly |

### 20.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-std-modules-plan` | done (rev 58/59) | — | decisions A-E recorded in 20.3; per-round file lists added to 20.4 |
| 1 | `mod-import1` | delivered (rev 60, base `20cfcd6`) — (expected: 239 tests = 232 + 7 new; `check_sync.py` in sync: 48 lexer words, 242 builtins typed, 248 documented rows) | n310–n315, n313b | Files: `nash.nim, 07, 08, 08b (new), 10, 11, tools/check_sync.py, ARCHITECTURE.md` (+ helper `tests/new/lib/json.nash`); `NativeHtmlBuiltins` / `NativeTimesBuiltins` / `NativeJsonBuiltins`, `resolveNativeModuleName`, `getOrCreateNativeModule`, `nativeModuleOwns` (08b); qualified `m.fn(...)`, `m.fromJson(s, T)`, and zero-arg `times.now` (07, 10); no new `TypeChecker` field (`TcSnapshot` unchanged) |
| 2 | `mod-import2` | delivered (rev 61, base `8821afc`) — expected: the green total of round 1 + 10 new tests (`check_sync.py` unchanged) | n316–n325 | Files: `04 (callStd, fjStd), 08 (strictStd, gStrictStd), 08b (nativeVisible, nativeHint), 09 (viaModule gate), 10, 21 (TcSnapshot), 25 (--strict-std), run_tests.py (# nash-flags:), ARCHITECTURE.md` (+ helper `tests/new/lib/m322_makenode.nash`); the gate is OFF unless `--strict-std` / `# nash-flags: --strict-std`; details in 20.2 items 5 and 10 |
| 3 | `mod-import3` | confirmed green (rev 62, base `cb2cb38`; reported at rev 63: 262 passed, 0 failed, 0 skipped) | n326–n335, n326b, n326c, n328b | Files: `08 (forward declaration, gate in resolveTypeBase), 08b (type registry, native types and constants in getOrCreateNativeModule, requireNativeType, checkNativeConst), 10 (ekIdent, exprToType, Month.mJan, constructor), ARCHITECTURE.md` (+ helpers `tests/new/lib/m333_mk.nash`, `m334_noimport.nash`, `m335_generic.nash`); `11` needed no edit; details in 20.2 item 6; all but n328b run with `# nash-flags: --strict-std` |
| 4 | `mod-import4` | delivered (rev 63, base `b3902fa`) — expected: `run_tests.py` unchanged (262), `tools/run_repl_tests.py`: n298, n299, n336, n337, n337b ok, `check_sync.py` unchanged (manual lines <= 78 columns, check 6) | n336–n337, n337b (`tests/repl/`) | Files: `19 (moduleMemberNames, completeModuleName, nativeNameShown / nativeTypeShown / nativeConstShown, identifier pool), 21 (moduleBindingNotes, printModulesTable, inspectModule, inspectModuleMember), 22 (ManualSource sections 9, 12, 13), tools/run_repl_tests.py (header `# nash-flags:`), ARCHITECTURE.md`; 16, 17, 24 and `tools/check_sync.py` need no edit; no new `TypeChecker` field; details in 20.2 item 11. n337b runs with the header `# nash-flags: --strict-std`; `tools/run_repl_tests.py` also changed (header support) |
| 5 | `mod-import5` | confirmed green (rev 64, base `d0e0c64`: 265 passed, 5 REPL tests ok, `check_sync.py` in sync) | n338, n338b, n339 | docs follow-up: `mod-import5-docs` (rev 65) |

### 20.7 How to continue in a fresh chat (AI Hand-off Protocol)

When starting a fresh chat for Round `N`:
1. **Maintainer gives the AI:** `ARCHITECTURE.md`, `interfaces.txt`, `tools/patch_engine.py`, `tools/patch_template.py`, `tools/check_sync.py` and the exact files listed for Round `N` in 20.4 (packed with `tools/pack.py` or uploaded), plus the answers to the open decisions of 20.3,
   with the prompt: *"ทำ Round N (`std-N-...`) ของ Section 20 ใน ARCHITECTURE.md"*.
2. **The AI must:** read sections 0, 10, 14, 19 and 20 first; verify the base hash and that every file of the round is present (a missing file: stop and ask, R7 / R10); implement ONLY round `N` (R4) and obey R9 (no new `TypeKind` / `ValKind` / `ExprKind` / `StmtKind` / `TokKind` member);
   run the pre-flight checklist of 14.6 (quote the definitions it relies on, definition order with the new `08b` file, `TcSnapshot` for every new `TypeChecker` field).
3. **Deliver** one self-contained patch `tools/patch_std<N>_<topic>.py` with the code edits, the new tests (+ helper modules) via `p.new_file(...)` and the edit of `ARCHITECTURE.md` (revision line, history, 20.6, notes for round `N+1`), and end with the HAND-OFF NOTE (14.5):
   files changed, tests added, expected counts (`run_tests.py` total, `check_sync.py` output), `interfaces.txt` reminder, and what round `N+1` needs.

---

## 21. `byte`/`uint8`, Sized Numerics, Binary Packing & `FileStream` I/O — roadmap and status

**Read this section first when you start or continue the binary/stream work in a fresh chat.** It is the shared memory and contract of the whole workstream (rule R8: every round's patch MUST update the status board in 21.6 and any design details in 21.2–21.5 that changed in that round).

### 21.1 Goal & Rationale

Provide complete, Nim-compatible support for `byte`/`uint8`, fixed-width integer and float types, binary buffer manipulation, binary struct packing/unpacking, and random-access/chunked `FileStream` I/O:

```nim
# 1. byte / sized numeric types, hex escapes & literal suffixes
var b: byte = 0xFF'u8                         # byte == uint8; suffixes 'u8 'i8 'i16 'u16 'i32 'u32 'i64 'u64 'f32 'f64
let magic = "\x89PNG\r\n\x1a\n"               # \xHH hex byte escape in strings
var buf: seq[byte] = magic.toBytes()          # string <-> seq[byte]

# 2. Binary packing, hex & base64 utilities
var packet: seq[byte] = @[]
packet.add(packU16BE(0x1234))                 # 2 bytes: @[0x12'u8, 0x34'u8]
packet.add(packI32LE(-42))                    # 4 bytes little-endian
let port = packet.unpackU16BE(0)              # 0x1234
echo packet.toHex()                           # "1234d6ffffff"
echo base64Encode(packet)                     # Base64 string (accepts string or seq[byte])

# 3. Random-access & chunked FileStream I/O (constant memory for large files)
var fs = openStream("archive.bin", "rb")
defer: fs.close()
let header = fs.readStreamBytes(16)           # seq[byte] of up to 16 bytes
fs.setPosition(1024)                          # seek to byte offset 1024
while not fs.atEnd():
  let chunk = fs.readStreamBytes(4096)
  # process chunk...
```

**Why this architecture (Performance & R9 rationale):**
* **Why not add `vkInt8..vkUInt64`, `vkFloat32` to `ValKind`?**
  In Nash's register VM (`04_types_ast.nim`, `12_vm_core.nim`), `vm.regs` is a `seq[Val]` where each `Val` slot is already aligned to 16–24 bytes on a 64-bit CPU. On modern 64-bit hardware, 64-bit integer (`int`) and 64-bit float (`float`) arithmetic execute in 1 cycle — identical to 8/16/32-bit operations. Adding 10 new enum members to `TypeKind` and `ValKind` would violate **R9** (breaking exhaustive `case` statements across the codebase) and **slow down** `evalExpr` (`14_vm_eval.nim`) by bloating `FastBinOp` dispatch and causing CPU branch mispredictions.
* **Subkind fields on `NType` + unboxed `vkInt`/`vkFloat` at runtime:**
  By keeping `kind: tkInt` / `tkFloat` and adding `intBits: int` (`0` = default 64-bit, or `8, 16, 32, 64`) and `isUnsigned: bool` on `NType`, all values remain `vkInt` / `vkFloat` in registers and reuse `fboAddInt` / `fboAddFloat` at full speed! Meanwhile, the type checker distinguishes `byte` (`uint8`), `int8`, `int16`, `uint16`, `int32`, `uint32`, `float32` for proc overloading, type checking, and explicit conversions (`byte(x)`, `uint8(x)`, `int16(x)`, etc.).

### 21.2 Architectural design & invariants (do not violate these, section 10 style)

1. **No new `TypeKind`, `ValKind`, `ExprKind`, `StmtKind`, or `TokKind` enum members (R9):**
   * On `NType` (`04_types_ast.nim`): add `intBits: int` and `isUnsigned: bool` (top-level fields on `NType`, like `isRef: bool`).
     * Canonical `tInt` has `intBits = 0, isUnsigned = false`. `int64` aliases `tInt`; `float64` aliases `tFloat`.
     * Sized integer types registered in `newTypeChecker` (`08_typechecker_core.nim`):
       * `int8` (`intBits: 8, isUnsigned: false`)
       * `uint8` (`intBits: 8, isUnsigned: true`), and `byte` is an exact alias of `tUInt8` (`tc.types["byte"] = tUInt8`, `$` prints `"byte"` or `"uint8"` consistently — see item 2)
       * `int16` (`16, false`), `uint16` (`16, true`)
       * `int32` (`32, false`), `uint32` (`32, true`)
       * `uint64` (`64, true`), and `uint` aliases `tUInt64`
     * Sized float type: `float32` (`kind: tkFloat, intBits: 32`).
2. **Type identity, `$` formatting, and ergonomic compatibility with `int` / `float`:**
   * `$` on `NType` (`04_types_ast.nim`):
     * For `tkInt`: if `intBits == 0`: `"int"`; if `isUnsigned and intBits == 8`: `"byte"`; elif `isUnsigned`: `"uint" & $intBits`; else: `"int" & $intBits`.
     * For `tkFloat`: if `intBits == 32`: `"float32"`; else: `"float"`.
   * `sameType(a, b)` (`08_typechecker_core.nim`): compares `a.intBits == b.intBits and a.isUnsigned == b.isUnsigned` when both are `tkInt` or both are `tkFloat`. Thus `byte` and `uint8` are the exact same `NType`, while `byte`, `int16`, `int32`, and `int` are distinct types (so `seq[byte]` is distinct from `seq[int]`, and procs can overload on `byte` vs `int`).
   * **Ergonomic literal & arithmetic rules (so sized types are pleasant to use):**
     * **Integer literal coercion (`intLitToSized`, 10):** Just as `intLitToFloat` converts an `ekInt` literal (and `-ekInt`) where a `float` is expected, an `ekInt` literal converts in place where a sized integer (`byte`, `int16`, `int32`, etc.) is expected (`var b: byte = 255`, `var xs: seq[byte] = @[1, 2, 3]`, `b == 0xFF`, `b + 1`), raising a compile-time `TypeError` ("out of range for <type>") if the literal value is outside that type's range (e.g. `var b: byte = 300`).
     * **Arithmetic & bitwise operators on sized integers (`10_typechecker_expr.nim`):** `+ - * div mod and or xor shl shr ashr == != < <= > >=` accept two operands of the SAME sized integer type (or one sized integer and an `int` literal, via `intLitToSized`) and yield that sized type (using the existing `fboAddInt` etc.).
     * **Explicit conversion builtins (`09`, `13`):** `byte(x)`, `uint8(x)`, `int8(x)`, `int16(x)`, `uint16(x)`, `int32(x)`, `uint32(x)`, `int64(x)`, `uint64(x)`, `uint(x)`, `float32(x)`, `float64(x)`:
       * Converting from any integer/float/bool/enum/string masks or truncates to the target width using two's complement bit representation for unsigned/signed wrapping (`toU8(n) = n and 0xFF`, `toI8(n) = int(cast[int8](n and 0xFF))`, `toI16(n) = int(cast[int16](n and 0xFFFF))`, `toU16(n) = n and 0xFFFF`, `toI32(n) = int(cast[int32](n and 0xFFFFFFFF'i64))`, `toU32(n) = n and 0xFFFFFFFF'i64`, `toF32(f) = float(float32(f))`), and `int(x)` / `float(x)` accept any sized integer/float.
     * **Generic constraints (`satisfiesConstraint`, 10):** `SomeInteger`, `SomeNumber`, and `Ordinal` already check `t.kind == tkInt`, so all sized integers automatically satisfy them! `sortableType` (09) and Table/Set keys also check `tkInt`/`tkFloat` and work automatically.
3. **Hex string escapes `\xHH` and numeric literal suffixes (`06_lexer.nim`):**
   * In `readEscapedStr` (`06_lexer.nim`): add `of \'x\', \'X\':` that reads exactly 2 hex digits (`0..9, a..f, A..F`) and appends `chr(val)` (raises `SyntaxError` if not followed by 2 hex digits). This makes `"\x00\xFF"` work in double- and single-quoted strings and interpolated strings.
   * In number tokenization (`06_lexer.nim`): after reading an integer or float literal (`42`, `0xFF`, `3.14`), if the cursor is at `'` (optional) followed immediately by a type suffix `u8`, `i8`, `u16`, `i16`, `u32`, `i32`, `u64`, `i64`, `f32`, `f64` (e.g. `0xFF'u8`, `0xFFu8`, `100'i32`, `1.5'f32`), consume the suffix and emit it as a call or tagged literal (cleanest zero-AST-change trick: the lexer emits the 4 tokens `<type>(<number>)`, e.g. `uint8 ( 0xFF )`, just as `f"x"` emits `f ( "x" )`! That way the parser, type checker, and VM handle `0xFF'u8` and `1.5'f32` with zero new `TokKind` or `ExprKind`!).
4. **Pure-Nim binary & stream engine (`src/03e_binary.nim`):**
   * Included in `nash.nim` right after `03d_glob.nim` (before `04_types_ast.nim`).
   * Holds pure-Nim implementations of:
     * Hex & Base64: `binToHex`, `binFromHex`, `binBase64Encode`, `binBase64Decode`.
     * Endian pack/unpack: `binPackInt(val: int, bytes: int, le: bool): array/seq`, `binUnpackInt(buf: string, offset: int, bytes: int, le: bool, signed: bool): int`, `binPackFloat32/64`, `binUnpackFloat32/64`.
     * `FileStream` handle registry: a `FileStreamObj` wrapping Nim's `File` (opened with `fmRead`, `fmWrite`, `fmReadWrite`, `fmReadWriteExisting`, `fmAppend`), managed in a table/seq by integer handle ID (`streamOpen`, `streamClose`, `streamReadBytes`, `streamReadStr`, `streamReadLine`, `streamWriteBytes`, `streamWriteStr`, `streamFlush`, `streamSeek`, `streamTell`, `streamAtEnd`, `streamSize`).
5. **`FileStream` type representation (like `DateTime` in `04b_times.nim`):**
   * Registered in `newTypeChecker` (`08`) as `tFileStream = NType(kind: tkObject, objName: "FileStream", isRef: true, objFields: @[ObjectFieldDef(name: "id", typ: tInt), ObjectFieldDef(name: "path", typ: tStr), ObjectFieldDef(name: "mode", typ: tStr), ObjectFieldDef(name: "closed", typ: tBool)])`.
   * Because `isRef == true`, `var fs: FileStream = nil`, `fs == nil`, and `isNil(fs)` work out of the box!
   * All `FileStream` builtins and binary builtins are **core** builtins (always available without `import`, matching `readFile`/`writeFile` and Decision A of Section 20). All file/stream I/O builtins are added to `impureBuiltins` (`10_typechecker_expr.nim`) so `func` purity is enforced.

6. **Packed `seq[byte]` (21.8 round C2, rev 104):** a `SeqRef` is in one of two modes: ordinary (`data: seq[Val]`) or packed (`isPacked`, the elements are the chars of `buf`, `data` is empty). The mode is a representation, not a type: `Val`, `ValKind` and the checker do not know it, every reader accepts both modes, and a packed seq that is given a value that is not 0..255 is converted to the ordinary mode in place (`sqUnpack`). Packed values are created only by code that knows the static type `seq[byte]` (`newBytesVal` from `bytesToVal`, `defaultVal`, the `ekSeqLit` branch of `evalExpr`, and `sqSliceVal` / `sqConcatNew` / `cloneDeep` / `sqAssign` which keep a packed source packed). `Val ==` compares a packed seq with an ordinary one element by element.

### 21.3 Complete API Summary by Round

| Category | Builtin / Feature | Signature & Behaviour | Round |
|---|---|---|---|
| **Types** | `byte`, `uint8`, `int8`, `int16`, `uint16`, `int32`, `uint32`, `int64`, `uint64`, `uint`, `float32`, `float64` | Built-in types (`byte` = `uint8`, `int64` = `int`, `float64` = `float`, `uint` = `uint64`) | 1 |
| **Literals** | `"\xHH"`, `0xFF\'u8`, `42\'i32`, `1.5\'f32` | 2-digit hex escape in strings; Nim numeric type suffixes (`\'u8`, `\'i8`, `\'u16`, `\'i16`, `\'u32`, `\'i32`, `\'u64`, `\'i64`, `\'f32`, `\'f64`, with or without `\'`) | 1 |
| **Conversions** | `byte(x)`, `uint8(x)`, `int8(x)`, `int16(x)`, `uint16(x)`, `int32(x)`, `uint32(x)`, `int64(x)`, `uint64(x)`, `uint(x)`, `float32(x)`, `float64(x)` | Convert int/float/bool/enum/string to the target sized type (integers mask/wrap to bit width; strings parse and range-check) | 1 |
| **Byte / String** | `toBytes(s: string): seq[byte]` / `fromBytes(bs: seq[byte]): string` | Convert raw string bytes to `seq[byte]` and back (0..255 masked) | 2 |
| **Hex & Base64** | `toHex(x: string \| seq[byte] \| int, len: int = 0): string`, `fromHex(s: string): seq[byte]`, `base64Encode(x: string \| seq[byte]): string`, `base64Decode(s: string): seq[byte]`, `base64DecodeStr(s: string): string` | Hex and Base64 encoding/decoding (`fromHex` / `base64Decode*` raise `ValueError` on invalid input) | 2 |
| **Bitwise Utils** | `bitnot(x: int): int`, `bswap16(x: int): int`, `bswap32(x: int): int`, `bswap64(x: int): int`, `rotl32(x, n: int): int`, `rotr32(x, n: int): int` | Bitwise byte-swap and 32-bit bit rotation helpers | 2 |
| **Binary Pack** | `packU16LE`, `packU16BE`, `packI16LE`, `packI16BE`, `packU32LE`, `packU32BE`, `packI32LE`, `packI32BE`, `packU64LE`, `packU64BE`, `packI64LE`, `packI64BE`, `packF32LE`, `packF32BE`, `packF64LE`, `packF64BE` | `(v: int \| float): seq[byte]` — serialize number into 2, 4, or 8 bytes in Little- or Big-Endian order | 2 |
| **Binary Unpack** | `unpackU16LE`, `unpackU16BE`, `unpackI16LE`, `unpackI16BE`, `unpackU32LE`, `unpackU32BE`, `unpackI32LE`, `unpackI32BE`, `unpackU64LE`, `unpackU64BE`, `unpackI64LE`, `unpackI64BE`, `unpackF32LE`, `unpackF32BE`, `unpackF64LE`, `unpackF64BE` | `(buf: seq[byte] \| string, offset: int = 0): int \| float` (`unpackU64LE` / `unpackU64BE`: `uint64`, rev 98) — read 2, 4, or 8 bytes at `offset` (raises `IndexDefect` if out of bounds) | 2 |
| **Whole-File Bytes** | `readBytes(path: string, offset: int = 0, count: int = -1): seq[byte]`, `writeBytes(path: string, data: seq[byte])`, `appendBytes(path: string, data: seq[byte])` | Read whole file (or slice from `offset` of `count` bytes) as `seq[byte]`; write/append `seq[byte]` to file | 3 |
| **FileStream** | `openStream(path: string, mode: string = "rb"): FileStream`, `close(fs: FileStream)`, `flush(fs: FileStream)`, `atEnd(fs: FileStream): bool`, `getPosition(fs: FileStream): int`, `setPosition(fs: FileStream, pos: int)` (alias `seek`), `streamSize(fs: FileStream): int` | Open file stream (`"r"`, `"rb"`, `"w"`, `"wb"`, `"a"`, `"ab"`, `"r+"`, `"rb+"`, `"w+"`, `"wb+"`); seek/tell/EOF/close (`IOError` on failure or closed stream) | 3 |
| **Stream R/W** | `readStreamBytes(fs: FileStream, count: int): seq[byte]`, `readStreamStr(fs: FileStream, count: int): string`, `readStreamLine(fs: FileStream): string`, `readStreamAllBytes(fs: FileStream): seq[byte]`, `writeStreamBytes(fs: FileStream, data: seq[byte])`, `writeStreamStr(fs: FileStream, s: string)` | Chunked binary and text reading/writing on an open `FileStream` | 3 |

### 21.4 Work Plan: 4 Rounds (sized for single free-tier AI chat sessions)

Each round is scoped to touch a small set of files and generate ~180–260 lines of patch code so any assistant (Claude, ChatGPT, Gemini) can complete the entire patch + tests + `ARCHITECTURE.md` update in one response without hitting output token limits.

* **Round 1 — `bin-1-types-literals`: `byte`/`uint8` & sized numeric types, `\xHH` string escapes, literal suffixes (`'u8` etc.) & conversion builtins.**
  * **What it does:**
    1. In `04_types_ast.nim`: add `intBits: int` and `isUnsigned: bool` to `NType`; define `tInt8`, `tUInt8` (`byte`), `tInt16`, `tUInt16`, `tInt32`, `tUInt32`, `tUInt64`, `tFloat32`; update `$` on `NType`.
    2. In `06_lexer.nim`: add `\xHH` hex escape to `readEscapedStr`; in number lexing, recognize `'u8`, `'i8`, `'u16`, `'i16`, `'u32`, `'i32`, `'u64`, `'i64`, `'f32`, `'f64` (and without `'`, e.g. `0xFFu8`) and emit `<typeName> ( <numberToken> )`; add the new type names to `nashTypeNames()`.
    3. In `08_typechecker_core.nim`: register `byte`, `uint8`, `int8`, `int16`, `uint16`, `int32`, `uint32`, `int64`, `uint64`, `uint`, `float32`, `float64` in `newTypeChecker`; update `sameType` to compare `intBits` and `isUnsigned`.
    4. In `09_typechecker_builtins.nim`, `10_typechecker_expr.nim`, `13_vm_builtins.nim`, `16_runner_docs.nim`: add `intLitToSized` coercion in `10` (for binary ops, `var`/`let` init, assignments, seq literals, comparisons, `case` patterns); add conversion builtins `byte`, `uint8`, `int8`, `int16`, `uint16`, `int32`, `uint32`, `int64`, `uint64`, `uint`, `float32`, `float64` in `09`, `13`, and `16` (`NashBuiltinTypes`, `NashBuiltinFuncs`, `BuiltinDocs`).
  * **Files maintainer MUST send for Round 1:**
    1. `src/04_types_ast.nim`
    2. `src/06_lexer.nim`
    3. `src/08_typechecker_core.nim`
    4. `src/09_typechecker_builtins.nim`
    5. `src/10_typechecker_expr.nim`
    6. `src/11_typechecker_stmt.nim`
    7. `src/13_vm_builtins.nim`
    8. `src/16_runner_docs.nim`
    *(plus `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`)*
  * **Tests:** `n400`–`n405` (`byte`/`uint8` & sized types, `\xHH` escapes, `'u8`/`'i32`/`'f32` suffixes, wrapping/conversion functions, `seq[byte]`, overloading on `byte` vs `int`, range error on out-of-bounds literal `var b: byte = 300`).

* **Round 2 — `bin-2-bytes-pack`: `src/03e_binary.nim`, `toBytes`/`fromBytes`, Hex, Base64, Bitwise helpers & Endian Pack/Unpack.**
  * **What it does:**
    1. Create `src/03e_binary.nim` and include it in `nash.nim` after `03d_glob.nim`.
    2. Implement `toBytes`, `fromBytes`, `toHex`, `fromHex`, `base64Encode`, `base64Decode`, `base64DecodeStr`, `bitnot`, `bswap16`, `bswap32`, `bswap64`, `rotl32`, `rotr32`, and the `pack*` / `unpack*` family (`U16`, `I16`, `U32`, `I32`, `U64`, `I64`, `F32`, `F64` in `LE` and `BE`).
    3. Wire typing in `09_typechecker_builtins.nim`, runtime in `13_vm_builtins.nim`, and docs in `16_runner_docs.nim`.
  * **Files maintainer MUST send for Round 2:**
    1. `nash.nim`
    2. `src/04_types_ast.nim`
    3. `src/09_typechecker_builtins.nim`
    4. `src/13_vm_builtins.nim`
    5. `src/16_runner_docs.nim`
    *(plus `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`)*
  * **Tests:** `n406`–`n411` (`toBytes`/`fromBytes` round-trip with binary data, `toHex`/`fromHex`, `base64Encode`/`base64Decode`, `bswap*`/`rotl32`/`rotr32`, `pack*`/`unpack*` LE/BE on both `seq[byte]` and `string`, error tests on invalid hex/base64 and unpack out-of-bounds).

* **Round 3 — `bin-3-file-streams`: `readBytes`/`writeBytes`/`appendBytes` & `FileStream` random-access/chunked I/O.**
  * **What it does:**
    1. Extend `src/03e_binary.nim` with the `FileStream` handle table and stream operations (`openStream`, `close`, `flush`, `atEnd`, `getPosition`, `setPosition`, `seek`, `streamSize`, `readStreamBytes`, `readStreamStr`, `readStreamLine`, `readStreamAllBytes`, `writeStreamBytes`, `writeStreamStr`).
    2. Register `FileStream` (`tFileStream`, `tkObject` with `isRef = true`) in `08_typechecker_core.nim` (`newTypeChecker`).
    3. Wire `readBytes`, `writeBytes`, `appendBytes`, and all `FileStream` builtins in `09_typechecker_builtins.nim` (Note: `close` is already a builtin for `Process`; extend its `of "close":` branch in `09` and `13` to accept `Process` OR `FileStream`!), `10_typechecker_expr.nim` (`impureBuiltins`), `13_vm_builtins.nim`, and `16_runner_docs.nim`.
  * **Files maintainer MUST send for Round 3:**
    1. `src/03e_binary.nim`
    2. `src/08_typechecker_core.nim`
    3. `src/09_typechecker_builtins.nim`
    4. `src/10_typechecker_expr.nim`
    5. `src/13_vm_builtins.nim`
    6. `src/16_runner_docs.nim`
    *(plus `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`)*
  * **Tests:** `n412`–`n417` (`readBytes`/`writeBytes`/`appendBytes` with partial offset/count, `openStream` read/write/seek/tell/atEnd, chunked reading loop, `defer: fs.close()`, `Process.close` still works alongside `FileStream.close`, error tests on missing file / reading closed stream / calling in `func`).
  * **Status:** done in rev 92 (333 tests green). The delivered tests n412-n417 cover the whole-file bytes, a write / reopen / random-access round trip, `readStreamLine`, the `r+` and `a` modes, use after `close`, an unknown mode and a type error; `defer: close(s)`, `Process.close` next to `FileStream.close`, `var s: FileStream = nil`, a missing file and a call inside a `func` are not covered yet (see section 15).

* **Round 4 — `bin-4-repl-manual`: REPL completion, highlighting, `:full_help` manual & end-to-end binary tests.**
  * **What it does:**
    1. In `19_completion.nim`: add `FileStreamMethods` for `FileStream`, add binary/hex/base64/unpack methods to `StrMethods` and `SeqMethods` (when `seqElem` is `byte`), and verify UFCS completion.
    2. In `24_repl_loop.nim`: hide built-in types (`byte`, `uint8..uint64`, `float32..float64`, `FileStream`) from `:types` listing (which lists only user-defined types).
    3. In `22_pager_manual.nim`: update `ManualSource` (Sections 3, 4, 7, 10, 13) to document `\xHH`, numeric suffixes, `byte`/sized types, binary packing, and `FileStream` I/O (keeping every line <= 78 cols per `check_sync.py` check 6).
    4. Add end-to-end binary format tests (parsing a real binary header + in-place binary patching via `FileStream`).
  * **Files maintainer MUST send for Round 4:**
    1. `src/16_runner_docs.nim`
    2. `src/17_repl_highlight.nim`
    3. `src/19_completion.nim`
    4. `src/22_pager_manual.nim`
    5. `src/24_repl_loop.nim`
    6. `tools/check_sync.py`
    *(plus `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`)*
  * **Tests:** `n418`–`n420` (end-to-end binary header builder/parser & stream patching + REPL completion check).
  * **Status:** done (rev 93 source, confirmed green in rev 94: 336 passed, 0 failed, 0 skipped; check_sync in sync). Tests: n418, n419, n419b in `tests/new`, n420 in `tests/repl`. `16` and `17` needed only the highlighter edit (17); `16` was sent and needed no change.

### 21.5 Effort and risk summary

| Round | New / changed files | Hotspots | Size | Main risk & mitigation |
|---|---|---|---|---|
| 1 | 8 changed | 04, 06, 08, 10, 16 | medium | Numeric suffix lexing (`0xFF'u8`) and `intLitToSized` coercion: emitting `<type>(<lit>)` in the lexer avoids any parser/AST change; keep `sameType` strict for non-literals so overloading works |
| 2 | 1 new (`03e`) + 4 changed | 09, 13, 16 | medium | Endian sign-extension for 16/32-bit signed unpack: use `cast[int16]` / `cast[int32]` in `03e_binary.nim` and test negative values thoroughly |
| 3 | 6 changed | 08, 09, 10, 13, 16 | medium | `close` builtin name is shared with `Process`: extend the existing `of "close":` branch in `09` and `13` (and update the single `BuiltinDocs` row in `16` to `close(h: Process \| FileStream)`) so `check_sync.py` sees no duplicate label |
| 4 | 5 changed | 19, 22, 24 | small | `ManualSource` 78-column limit: verify every edited manual line length <= 78 characters |

### 21.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-binary-plan` | delivered (rev 87, base `cae66d0`) | — | Section 21 architecture, rationale & 4-round plan |
| 1 | `bin-1-types-literals` | done (rev 88 source, confirmed green in rev 89: 317 passed, check_sync in sync; base `cae66d0`) | n400, n401, n402, n402b, n403, n404, n405, n405b, n405c | Send: `04, 06, 08, 09, 10, 11, 13, 16, ARCHITECTURE.md, interfaces.txt, tools.txt`. Notes for round 2: the helpers `wrapToBits` (13), `litToSized` / `litFitsDeep` / `wrapSized` (10) and `isSizedInt` / `isSizedNum` (04) exist; `toBytes` / `pack*` should return `seq[byte]` (type `byte`); `unpack*` take `seq[byte]` or `string`; `add`, `chr`, `toHex` do not coerce literals yet (see section 15) |
| 2 | `bin-2-bytes-pack` | done (rev 90 source, confirmed green in rev 91: 327 passed, check_sync in sync with 306 typed / 312 rows; base `8818ca2`, branch `dev-byte_uint8`) | n406, n407, n408, n409, n410, n411, n411b, n411c, n411d, n411e | Done: see rev 90 and section 9 (binary helpers). Notes for round 3: `bytesToVal` / `valToBytes` / `binWindow` (13) are the seq[byte] <-> string glue to reuse for `readBytes` / `writeBytes` / `readStreamBytes`; `isBytesArg` (09) accepts `seq[byte]` or a literal seq; `BinError.excName` is the way to raise a Nash exception from 03e; `BuiltinDocs` category `Binary` is new (round 4: check that `:help` / the manual list it); round 3 should send `03e, 08, 09, 10, 13, 16` plus `nash.nim` is NOT needed (03e is already included) |
| 3 | `bin-3-file-streams` | done (rev 92 docs, confirmed green: 333 passed, check_sync in sync with 322 typed / 328 rows; base `8818ca2`, branch `dev-byte_uint8`) | n412, n413, n414, n415, n416, n417 | Done: see rev 92 and section 9 (FileStream). Notes for round 4: `BuiltinDocs` category `File I/O` now holds the 16 new rows (the manual and `:help` should list them); `FileStream` is in `NashBuiltinTypes` (16); `06` was not part of round 3, so check whether `nashTypeNames()` needs it too; completion has no `FileStreamMethods` yet: add it in 19 (methods: `close`, `flush`, `atEnd`, `getPosition`, `setPosition`, `seek`, `streamSize`, `readStreamBytes`, `readStreamStr`, `readStreamLine`, `readStreamAllBytes`, `writeStreamBytes`, `writeStreamStr`; fields `id`, `path`, `mode`, `closed`) and hide `FileStream` from `:types` (24); `interfaces.txt` lacks the new procs of 03e (`binStream*`, `binReadFileSlice`), 08 (`isFileStreamType`) and 13 (`fileStreamToVal`, `isFileStreamVal`) until the maintainer regenerates it; round 4 should add the tests that round 3 left out (see section 15). Send: `16, 17, 19, 22, 24, tools/check_sync.py, ARCHITECTURE.md, interfaces.txt` |
| 4 | `bin-4-repl-manual` | done (rev 93 source, confirmed green in rev 94: 336 passed, 0 failed, 0 skipped; check_sync in sync with 322 typed / 328 rows; base `ef865ea`, branch `dev-byte_uint8`) | n418, n419, n419b, n420 | Files: `17 (hlNumSuffixLen, hex / suffix numbers), 19 (BinStrMethods, BinSeqMethods, BinUnpackMethods, FileStreamMethods, isByteType), 22 (ManualSource 1, 3, 4, 7, 13), 24 (:types), tools/check_sync.py (check 8), ARCHITECTURE.md`; `16` needed no edit; `interfaces.txt` needs regeneration (new `isByteType` in 19, `hlNumSuffixLen` in 17). Assumptions (n419b's substring `openStream`; `readBytes` of a missing file is an IOError) held in the green run. Section 21 is finished |

### 21.7 How to continue in a fresh chat (AI Hand-off Protocol)

When starting a fresh chat for Round `N`:
1. **Maintainer gives the AI:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt` (`patch_engine.py`, `patch_template.py`, `check_sync.py`), and the exact files listed for Round `N` in 21.4/21.6, with the prompt: *"ทำ Round N (`bin-N-...`) ของ Section 21 ใน ARCHITECTURE.md"*.
2. **The AI must:**
   * Read Sections 0, 10, 14, and 21 of `ARCHITECTURE.md` first.
   * Verify the base commit hash and check that all required files for Round `N` are present (if any file is missing, stop and ask — rule R7/R10).
   * Implement ONLY Round `N`'s scope (rule R4) and obey R9 strictly (no new `TypeKind`, `ValKind`, `ExprKind`, `StmtKind`, or `TokKind` enum members).
   * Run the pre-flight checklist of 14.6 (verify no duplicate `of "name":` labels in `09`/`13` and every new builtin has a well-formed one-line `BuiltinDocs` row in `16` and is in `NashBuiltinFuncs`).
3. **Deliver** one self-contained patch script `tools/patch_bin<N>_<topic>.py` containing the code edits, new tests (`tests/new/n4XX_*.nash` + `.expected`) via `p.new_file(...)`, and the update to `ARCHITECTURE.md` (revision line, history, 21.6 status board, and notes for Round `N+1`), followed by the standard **HAND-OFF NOTE** (14.5).


### 21.8 Hardening and performance follow-up: rounds A, B, C — review, decisions, plan and status

**Read this subsection first when you start or continue any of the rounds below in a fresh chat.** It is the shared memory of this follow-up (rule R8: every round's patch MUST update 21.8.7 and any finding or decision here that changed). Section 21 rounds 1-4 and rev 96 are finished; this is new work on top of them.

**Origin and trust level.** After rev 96 the maintainer had an independent review (by Gemini) of `03e, 04, 05, 06, 08, 09, 10, 13, 16` and this file. The author of this subsection re-read the relevant code at base `95df045` (branch `dev-byte_uint8`). **Nothing was compiled or run**: statuses below say what was read in the source (VERIFIED), what the file already lists as a known limitation (DOCUMENTED) and what is only a claim (UNVERIFIED). The author of each round re-verifies the findings of his round before coding (R7).

#### 21.8.1 Findings

| # | Finding | Status | Round |
|---|---|---|---|
| 1 | Typed JSON decoding has no range check for sized integers: the `tkInt` branch of `jsonNodeToTypedVal` and of `fjpParseTypedVal` (05) builds `Val(vInt: int(...))` without looking at `intBits` / `isUnsigned`, so `fromJson("999999", byte)` yields a byte that is 999999; Table keys use `parseInt(k)` the same way | VERIFIED | A |
| 2 | A JSON integer above `high(int)` cannot be read as `uint64` (reviewer: `fjpParseNumberToken` reports it as a float, so the error is "JSON expected int"); no `vUns` is set on the typed path | typed path VERIFIED, `fjpParseNumberToken` behaviour UNVERIFIED (the author of A reads it) | A |
| 3 | `defaultVal` (05) returns `Val(kind: vkInt, vInt: 0)` for every `tkInt`, so `var u: uint64` starts without `vUns` | VERIFIED | A |
| 4 | `unpackU64LE` / `unpackU64BE` return a plain `int` (flagless), so a value above 2^63-1 prints negative until it is wrapped in `uint64(...)` | design of round 2 (DOCUMENTED); the effect is the reviewer's claim | A (D4) |
| 5 | `shr` on a signed sized type: `nashShr` (14) shifts the sign-extended 64-bit slot, then `wrapSized` cuts to the width again, so `int8(-1) shr 1` is `-1` (Nim: `127`) | VERIFIED and DOCUMENTED (15: "`shr` on a signed sized type shifts the sign-extended value") | A (D5) |
| 6 | The lexer rewrites `300'u8` to `uint8(300)`, which wraps to `44` silently, while `var b: byte = 300` is a compile-time TypeError | VERIFIED and DOCUMENTED (15) | A (D3) |
| 7 | Float -> integer in the conversion builtins (`of "byte", ... "uint64"` and `of "int", "parseInt"` in 13) uses `int(v.vFloat)`: undefined for NaN, infinities and values outside the 64-bit range; `uint64(1e20)` raises RangeDefect but `uint64(-1.0)` wraps: not symmetric | VERIFIED | A (D6) |
| 8 | `toHex(int8(-1))` prints 16 digits: the type is erased at run time | DOCUMENTED (15) | A (D7) |
| 9 | Hex literal above `high(int)` with a `'u64` suffix goes through `parseHexInt` (06), whose behaviour depends on the Nim version | UNVERIFIED; rev 96 claims `0xFFFFFFFFFFFFFFFF'u64` is accepted (n421b): verify with the maintainer's Nim, change only if a test fails | A (check) |
| 10 | `==` / `hash` on `Val` ignore `vUns` | VERIFIED, but NOT a bug: see D2 | none |
| 11 | Arithmetic on a sized type is `wrapSized`: the node becomes an `ekCall` of the conversion builtin, so every `+ - *` on a `byte` goes through `evalBuiltin` and its string `case` | VERIFIED; the reviewer's "3-5 times slower than int" is UNVERIFIED (measure first, see B) | B |
| 12 | `seq[byte]` is a `SeqRef` with `data: seq[Val]`; `bytesToVal` (13) builds one `Val` per byte. `Val` is a variant object whose widest branch (`vkEnum`: an int and an `NType` reference) is 16 bytes, so the expected `sizeof(Val)` is 24 bytes per element (24 times the data); NOT measured: C1 prints `sizeof(Val)` first | VERIFIED by reading, size not measured; fixed by C2 for the producers of I4 (rev 104, memory to be measured) | C |
| 13 | Occurrences of `vSeq` in the files of the pack seen by the author: 04 (1), 05 (22), 13 (79), 14 (15), 15 (13), 17 (3); the files `07`, `12`, `18` and later were not seen | VERIFIED counts (they include places that only build a seq) | C |

**Re-verification by the author of round A (rev 98, base `95df045`, read in the sources, not compiled):** findings 1, 3, 5, 6, 7 and 8 are as described. Finding 2: `fjpParseNumberToken` falls through to `parseFloat` for an integer token above `high(int64)` (it returns `isFlt = true`), so the typed int path reported "JSON expected int"; round A reads such a token from the text. Finding 4 and the D4 consequences: only n410 uses `unpackU64*` among the tests the maintainer grepped. Finding 9: not touched (`parseHexInt` is only used for the literal that follows the suffix check; the range check of the suffix uses its own digit loop `litMagnitude`, so it does not depend on the Nim version); run n421 / n421b and the new n426 on the maintainer's Nim 2.4.

#### 21.8.2 Design decisions (do not "fix" these, section 10 style)

* **D1 — R9 holds.** New fields on `Expr` (B) and on `SeqRef` (C) are allowed; no new `TypeKind`, `ValKind`, `ExprKind`, `StmtKind`, `TokKind` or `FastBinOp` member.
* **D2 — `vUns` stays advisory.** `==` and `hash` on `Val` do not read it. It can be lost (rev 96, 15), so an equality that depends on it would make equal numbers unequal; the static types already keep `Table[int, _]` and `Table[uint64, _]` apart. Round A makes the flag appear in more places (`defaultVal`, `unpackU64*`, JSON); it never makes the flag part of a value's identity.
* **D3 — A suffixed literal out of range is a compile error.** `300'u8` (and `256u8`, `0x1FF'u8`, `-129'i8`, `32768'i16`, ...) is a LexerError in 06; the explicit conversion `byte(300)` keeps wrapping, as designed. Signed edge: `-128'i8` is valid, so the check must know about the unary minus in front (the lexer emits `-` and `int8(128)` as separate tokens): accept the magnitude `2^(bits-1)` only directly after a unary minus. `-5'i8` of n403 must keep passing.
* **D4 — `unpackU64LE` / `unpackU64BE` return `uint64`** (flag set). This is a breaking change for scripts that assign the result to an `int` (write `int(...)`); `unpackU8/I8/U16/I16/U32/I32` stay `int`. Check tests and docs for uses.
* **D5 — `shr` on a signed sized integer is a logical shift of the value's own width** (`int8(-1) shr 1 == 127`, like Nim); `ashr` is unchanged; unsigned sized types and `uint64` are already right. Implementation: mask to the width before the shift, then the normal wrap (rewrite in 10; no VM change). This changes the behaviour written in 15 and in the manual: update both.
* **D6 — Float -> integer conversions are defined for every input.** Truncate toward zero, then follow the integer path (so `byte(300.7)` wraps like `byte(300)`, `uint64(-1.0)` equals `uint64(-1)`); NaN, infinities and values outside the 64-bit range (`-2^63 .. 2^63-1`, for `uint64` `-2^63 .. 2^64-1`) raise `RangeDefect`, for the sized types, `int`, `parseInt`-from-float alike.
* **D7 — `toHex(x)` without `len` takes the width from the static type** (2 digits for 8 bits, 4, 8, and 16 for `uint64`; refined in rev 98: a plain `int` keeps the shortest even form, so `toHex(255)` stays `ff`, see the decision log). The checker supplies it (like `u64div` it is an internal rewrite; no new `ExprKind`); an explicit `len` is unchanged. Runtime stays type-erased.
* **D8 — Packed `seq[byte]` is a representation, not a type.** `SeqRef` gets a mode flag and a `string` buffer. Invariants for C2: (I1) in packed mode `data` is empty and the bytes are in the buffer; (I2) the elements are `0..255` (so no `vUns`); (I3) the flag is an optimisation: EVERY reader accepts both modes, so a producer that forgets to set it is only slower, never wrong; (I4) only code that knows the static type `seq[byte]` creates packed values (`toBytes`, `readBytes`, `readStreamBytes`, `readStreamAllBytes`, `fromHex`, `base64Decode`, `pack*`, `defaultVal` and literals of type `seq[byte]`); (I5) the common operations (length, index read / write, slice, `&`, `add`, `for`, `valToBytes`, printing, JSON, `==`, clone) work on the buffer; rare operations (`sort`, `reversed`, `mitems`, generic callbacks) may first convert the SeqRef to the normal mode IN PLACE (it is a shared reference, so this is safe) — a documented fallback, never the path of the common operations. Only 8-bit elements are packed; `seq[int]`, `seq[uint16]` and friends keep 24 bytes per element.
* **D9 — Order and size.** A, then B, then C; one patch and one fresh chat per round (14.5, 21.7); C is two patches (C1 refactor without behaviour change, C2 the representation); B and C both touch `14`, so they are never open at the same time. Each round must leave `run_tests.py` and `check_sync.py` green.

#### 21.8.3 Round A — `bin-5-hardening` (correctness; small, low risk, the most valuable)

* **Scope:**
  1. (finding 1, 2) 05: range-check sized integers in the typed JSON decoders (`jsonNodeToTypedVal`, `fjpParseTypedVal`) and in Table-key parsing: `RangeDefect` with the same wording style as the string conversions ("... is out of range for byte"); read `uint64` over the full `0 .. 2^64-1` and set `vUns`; a negative value for an unsigned type is an error; `float32` rounds to single precision.
  2. (3) 05: `defaultVal` sets `vUns` for `uint64` (`tkInt`, `isUnsigned`, `intBits >= 64`).
  3. (4, D4) 09 / 13: `unpackU64LE` / `unpackU64BE` typed `uint64` and flagged; fix the tests and docs that assumed `int`.
  4. (5, D5) 10: `shr` on a signed sized type masks to the width first.
  5. (6, D3) 06: LexerError for a suffixed literal out of range (decimal, hex, binary, octal); keep `-5'i8`, `0xFF'u8`, `18446744073709551615'u64` and `0xFFFFFFFFFFFFFFFF'u64` valid.
  6. (7, D6) 13: defined float -> integer conversion (the `of "byte", ...` branch and `of "int", "parseInt"`).
  7. (8, D7) 09 / 10 / 13: `toHex` width from the static type.
  8. (9) check only: run n421b on the maintainer's Nim; change `parseHexInt` only if it fails (use an unsigned parse that works on that version).
  9. Docs (R8): `BuiltinDocs` rows (16) for `unpackU64LE` / `unpackU64BE` / `toHex`; the manual (22, keep lines <= 78 columns) where it describes `shr`, literal suffixes or `toHex`; known limitations (15) and the sized-numeric bullet (15), decision log (17), 21.8.7, revision and history. `Val ==` / `hash` are NOT changed (D2).
* **Files the maintainer sends:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`, and `src/04_types_ast.nim`, `src/05_values_json.nim`, `src/06_lexer.nim`, `src/09_typechecker_builtins.nim`, `src/10_typechecker_expr.nim`, `src/13_vm_builtins.nim`, `src/16_runner_docs.nim`, `src/22_pager_manual.nim` (only if the author asks for it), plus the output of `grep -rln -e "300'u8" -e " shr " -e "toHex(" -e "unpackU64" -e "fromJson(" tests/` and the content of those test files (they are the ones the round can break: n401, n403, n405*, n406-n411, n421* are the first candidates). The version of the maintainer's Nim (`nim --version`).
* **Tests reserved:** `n422` fromJson range (one `# expect-error:` file per failing case: `n422b`, `n422c`), `n423` uint64 JSON round trip over the full range, `n424` default and unpacked uint64 print as unsigned, `n425` signed `shr`, `n426` suffixed literal out of range (`n426b`, `n426c`, `n426d`: one error per file), `n427` float conversions (including NaN / infinity errors), `n428` `toHex` widths.
* **Implementation notes (rev 98, for the next sessions):** 05 `jsonIntVal(neg, mag, t, what, line)` is the one range check of the typed JSON decoders (`jsonNodeToTypedVal`, `fjpParseTypedVal`, `jsonIntKey` for Table keys); `fjpParseTypedVal` reads a uint64 token above `high(int)` from the text because `fjpParseNumberToken` reports it as a float. 06 `litMagnitude` / `suffixedLitFits` / `litNegated`: the check runs when the suffix is read, before the token is emitted. 10: the signed `shr` rewrite wraps `binLeft` in an `ekBinary` `and` node (mask of the width) before `wrapSized`; the `toHex` width is appended to `e.callArgs` in the plain call path and in the method-call path (`x.toHex()`, also `x.toHex` through the dot rewrite). 13 `floatToIntSlot` is the float -> integer step of `byte`..`uint64`, `int`. Not done on purpose: `Val ==` / `hash` (D2); `parseHexInt` (finding 9) is untouched.
* **Risk and mitigation:** D4 and D5 change behaviour that tests may pin: the author lists every test he edits in the HAND-OFF NOTE; the lexer signed edge (D3) is the delicate part, so n426 includes `-128'i8` (valid) and `128'i8` (error).

#### 21.8.4 Round B — `bin-6-inline-wrap` (speed of sized arithmetic; no behaviour change)

* **Scope:** `wrapSized` (10) stops wrapping the node in an `ekCall` of the conversion builtin; instead the arithmetic node (`ekBinary`, `ekUnary`) carries two small fields on `Expr` (04): `wrapBits: int8` (0 none; 8, 16, 32 the width; 64 only the `uint64` flag; a negative marker such as `-32` for `float32`) and `wrapUns: bool`. `evalExpr` (14) applies the same two's-complement wrap as `wrapToBits` (13) once after the fast op (one comparison with 0 on the path of plain `int` / `float`), sets `vUns` for `uint64`, rounds for `float32`. `b += 1` is already `b = b + 1` (10), so it is covered. Results must be bit-for-bit identical to the old path: this round changes speed only.
* **Baseline (before the change, maintainer, `-d:danger`, best of the runs, seconds, 3000000 iterations):** int 0.638, byte 1.688, uint32 1.662, uint64 1.684, float 0.635, float32 1.609.
* **After (rev 100, same conditions):** int 0.648, byte 0.845, uint32 0.845, uint64 0.844, float 0.647, float32 0.795. The sized integer loops take about half the time (2.6-2.7 times the `int` loop before, 1.3 times now), `float32` went from 2.5 to 1.2 times `float`; `int` / `float` differ by under 2 percent.
* **Implementation notes (rev 100):** `evalExpr` (14) tests `e.wrapBits != 0` at the entry of the `ekUnary` / `ekBinary` cases and hands the node to `evalWrapped`; the plain fast ops are unchanged. checkExpr (10) clears `wrapBits` before it checks a node again. A compound assignment checks its target more than once: a checker rewrite that adds a literal or calls an internal builtin must set `Expr.lowered` (rev 102).
* **Note from round A (rev 98):** the signed `shr` of 10 now builds an `and` node (mask of the width) around `binLeft` before `wrapSized`; when the wrap moves into the node, keep that mask (it is part of the value, not of the wrap), and `toHex` of a sized int gets its width from the checker (`e.callArgs`), so it does not depend on `wrapSized`.
* **Method:** (1) FIRST add `tests/bench/` scripts (an `int` loop and the same loop on `byte`, `uint32`, `uint64`) and give the maintainer the timings before and after; the 3-5 times figure of the review is a guess. (2) The fast-op branches of `evalExpr` return directly, so the wrap goes at the entry of the `ekBinary` / `ekUnary` cases (a small inner proc), not at the end of each branch. (3) grep every other place that builds or recognises the old call (`wrapSized`, `sizedConvName`, constant folding, `ekCall` pattern matches) and keep them working.
* **Files the maintainer sends:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`, `src/04_types_ast.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `src/13_vm_builtins.nim`, `src/14_vm_eval.nim`, `src/15_vm_exec.nim`, and the output of `grep -rn -e wrapSized -e sizedConvName -e fastOp src/ nash.nim` (for the files not sent), the numbers of a bench run on the current build.
* **Tests reserved:** all existing tests unchanged and green (n400-n428); `n430` a table of sized expressions (`+ - * and or xor not shl shr` on `byte`, `int16`, `uint32`, `uint64`, `float32`) whose expected output is produced by the OLD build before the patch.
* **Acceptance:** same output on every test; the bench shows the speed-up (target: a sized loop close to the `int` loop; report the numbers, do not promise them); the `int` loop is not slower by more than the measurement noise.

#### 21.8.5 Round C — packed `seq[byte]` (memory and bulk speed; two patches)

* **C1 — `bin-7a-seq-accessors` (refactor only, zero behaviour change).** Add accessor procs for `SeqRef` (length, get, set, add, slice, append, to / from a `seq[Val]`, clone) in 05 and route EVERY use of `.vSeq.data` / `SeqRef(data: ...)` outside the accessors through them (about 70 places that are not plain construction, plus the constructions that should become `newSeqVal(items)`). `echo sizeof(Val)` once and report it (finding 12). Acceptance: all tests green, no new behaviour, bench / memory numbers of `readBytes` of a 10 MB file recorded as the baseline (`/usr/bin/time -v`).
  * **Files:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`, `src/04_types_ast.nim`, `src/05_values_json.nim`, `src/13_vm_builtins.nim`, `src/14_vm_eval.nim`, `src/15_vm_exec.nim`, `src/17_repl_highlight.nim`, and EVERY other file listed by `grep -rl vSeq src/ nash.nim` (the author must ask for them if one is missing: R7, R10).
  * **Tests reserved:** none new (a pure refactor); `n440` only if the author adds an accessor edge case (empty seq, slice past the end).
* **C2 — `bin-7b-packed-bytes` (the representation, D8).** `SeqRef` gets the packed mode; switch the producers of I4; teach the common operations of I5 (the accessors of C1 make most of this local); implement the in-place conversion fallback and use it for the rare operations; `valToBytes` returns the buffer without a loop; `bytesToVal` is a single assignment. Update 21.2 (the seq representation), 15 (memory bullet) and the manual.
  * **Files:** the same set as C1 (after C1 is merged, so the maintainer sends the post-C1 versions) and the `grep -rl vSeq` list again.
  * **Tests reserved:** `n441` packed / unpacked equivalence (index, slice, `&`, `add`, `for`, `==`, `$`, JSON) on the same data, `n442` a `seq[byte]` of 100000 elements built by `readBytes` + modified in place, `n443` fallback operations (`sort`, `reversed`, `mitems`) on a packed seq, `n444` a `seq[byte]` produced by a generic path that does not set the flag (`map`, `filter`) behaves the same.
  * **Acceptance:** all tests green; the 10 MB `readBytes` measurement of C1 repeated: the element storage drops from about 24 to 1 byte per element (target: about 24 times less; report the real numbers).

**C1 as delivered (rev 103).** Accessor block before `func ==` in 05: templates `sqLen`, `sqGet`, `sqSet`, `sqAdd`, `sqAddAll`, `sqPop`, `sqDelete`, `sqInsert`, `sqHas`, `sqSame`, `sqElems`, `sqAssign`; iterator `sqItems`; `newSeqVal`; `sqBytes` (used by `valToBytes` and `binWindow`). After `cloneElems`: `sqSliceVal`, `sqConcatVal`. No `.vSeq.data` / `SeqRef(data: ...)` is left outside these blocks in 04, 05, 13, 14, 15, 17; the maintainer's `grep -rnE "vSeq|SeqRef" src/ nash.nim` showed no other file. `vSeq.shared` and reference comparison of `vSeq` stay direct (they do not read elements).

**Baseline before C1** (maintainer, `-d:danger`, `/usr/bin/time -v`; script `let b = readBytes("/tmp/big.bin")` + `echo b.len`, file of 10485760 random bytes): maximum RSS 260232 KB (about 25 bytes per input byte), user 0.08 s, system 0.11 s, elapsed 0.19 s, 64202 minor page faults. `sizeof(Val)`: not yet reported (`nim c -d:danger -d:nashSizeofVal ...`, then run any script).

**Notes for C2.**
* `sqGet` is a template over `data[i]`; in packed mode it has to build a `Val`, so it becomes an inline proc. `sqItems` then has to yield a built value: check that `lent Val` still compiles, or return `Val`.
* I5 lists `&` and `add` as common operations, but two sites still go through `sqElems` (which would unpack): `&=` in `applyAssignOp` (15) and the append branch of `add(seq, seq)` (13, together with `sqAddAll`). Give them their own accessors.
* `sqSliceVal`, `sqConcatVal`, `sqSame`, `sqHas` need a packed path and must also work when only one side is packed. `cloneDeep` (05) builds its copy with `newSeqVal`: keep a packed source packed.
* `bytesToVal` (13) is still the one-`Val`-per-byte producer.

**C2 as delivered (rev 104).** The accessor block of 05 now holds procs (not templates): `sqLen`, `sqGet`, `sqSet`, `sqAdd`, `sqPop`, `sqDelete`, `sqInsert`, `sqHas`, `sqSame`, `sqAppend` (replaces `sqAddAll`), `sqCopyElems`, `sqElems` (returns `lent seq[Val]`, converts a packed seq in place), `sqAssign`, `sqBytes`, `sqUnpack`, `sqPackable`, `sqIsPacked`; the template `sqEach` (replaces the iterator `sqItems`); `newSeqVal`, `newBytesVal`, `newBytesFromVals`, `byteVal`, `isByteInt`, `isBytesSeqType`; a forward declaration of `==` on `Val` (the seq procs compare `seq[Val]`). After `cloneElems`: `sqSliceVal`, `sqConcatNew` (`clone` true for `sqConcatVal`, false for `sqConcatRaw`, which keeps the old `&=` behaviour of sharing nested elements). `SeqRef` (04) gets `buf: string` and `isPacked: bool` (D1: fields only; about 24 bytes more per `SeqRef`, which matters only for programs with millions of tiny seqs). Producers that make a packed seq: `bytesToVal` (13: `toBytes`, `readBytes`, `readStreamBytes`, `readStreamAllBytes`, `fromHex`, `base64Decode`, `pack*`), `defaultVal` for `seq[byte]` (05), `ekSeqLit` with `isBytesSeqType(e.typ)` and byte elements (14). Operations that keep the mode: index read and write, `add`, `insert`, `pop`, `delete`, `add(seq, seq)`, `&`, `&=`, slice, `cloneDeep` / value copies, `sort` (through `sqAssign`), `in`, `==`, `for`, printing, JSON output, `valToBytes` / `binWindow` (a buffer copy). Everything else (`map`, `filter`, `sorted`, `reversed`, `deduplicate`, `zip`, typed JSON, `..` ranges) builds an ordinary seq (I3).
* **What was verified (without the whole code base).** The real text of the accessor block and of `sqSliceVal` / `sqConcatNew` was compiled on Nim 2.4.3 in a harness with stub `Val` / `SeqRef` / `NType` types and run against a `seq[int]` model: 3000 random sequences, 75000 operations (add / insert / delete / pop / set with bytes and non-bytes, `in`, append of packed / ordinary / the seq itself, slice, `&` in every mode combination, sort through `sqCopyElems` + `sqAssign`, `sqElems`, mixed equality, `sqBytes` windows, `sqEach`), in debug, in `-d:danger` and under AddressSanitizer: no difference. The edits to 13, 14, 15 and 17 and the four tests were NOT compiled or run: nothing of 04 / 05 / 13 / 14 / 15 / 17 was built together.
* **Confirmed green** (maintainer): 366 passed, 0 failed, 0 skipped.
* **Memory after C2** (maintainer, same script and command as the baseline): maximum RSS 24360 KB (baseline 260232 KB, 10.7 times less), user 0.00 s, system 0.01 s, elapsed 0.01 s (baseline 0.08 / 0.11 / 0.19), 5320 minor page faults (baseline 64202). The RSS includes the interpreter, so it is not the cost per element. The difference, 235872 KB for 10240 KiB of input, is about 23 bytes per element, which fits 24 -> 1 (inferred; `sizeof(Val)` itself was never printed). The 24360 KB still held the 10 MB of input twice for a moment: `bytesToVal` took a plain `string`, so `newBytesVal` copied what `binReadFileSlice` had returned (rev 108 makes the parameter `sink`). If a later measurement still shows about twice the input plus the interpreter, the next place to look is `binReadFileSlice` in `03e_binary.nim` (not sent so far).
* **Memory after `bin-7c-bytes-sink`** (maintainer, same script and command): maximum RSS 14024 KB (baseline 260232 KB, 18.6 times less; C2 alone 24360 KB), minor page faults 2760 (baseline 64202), elapsed 0.01 s. 14024 KB is the 10240 KiB of input once plus about 3.8 MB for the interpreter, so the transient second copy is gone and `binReadFileSlice` does not add one. The prediction of rev 108 (about 14 MB) held.
* **Not done in C2 (left for the maintainer's decision).** The manual (22) was not sent: if it says that a `seq[byte]` costs 24 bytes per element, change it as in the known-limitations bullet (15); `interfaces.txt` needs regeneration (the C1 templates became procs, new procs were added).

#### 21.8.6 What the three rounds do and do not give (expectations, not measurements)

* **Memory:** `seq[byte]` element storage 24 -> 1 byte (about 24 times less, plus a fixed header per sequence); a 10 MB file read with `readBytes` needs about 10 MB instead of about 240 MB (plus a transient copy while converting). `seq[int]`, `seq[uint16]`, `seq[Val]` of other types are NOT changed.
* **Speed:** A has none (correctness). B removes the builtin dispatch from sized arithmetic. C makes `toBytes` / `readBytes` / `fromHex` / `base64Decode` / `pack*` a single allocation and a buffer copy, and `valToBytes` free; an index read still builds a `Val` (a plain int, no heap), so per-element loops stay at interpreter speed.
* **Feature completeness (binary scripting):** after A-C Nash has sized integers with Nim semantics, literal suffixes, endian pack / unpack, hex / Base64, random-access `FileStream`, and compact byte buffers: comparable in function to Python's `bytes` / `bytearray` + `struct` for protocol work, file headers and small to medium binary files.
* **Not covered (possible later rounds, not planned):** native `crc32` / `sha256` / `md5` (needed for fast checksums and crypto: a script loop over bytes stays interpreter-slow), a `b"..."` bytes literal, zero-copy slice views (`memoryview`), packed `seq[uint16]` / `seq[int32]`, destructor-style auto-close of `FileStream` (needs `defer`), per-module type registries (section 15).

#### 21.8.7 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-bin-hardening-plan` | delivered (rev 97, base `95df045`) | — | This subsection; nothing compiled or run |
| A | `bin-5-hardening` | done (rev 98, base `95df045`), confirmed green: 357 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows | n422, n422b-d, n423, n424, n425, n426, n426b-f, n427, n427b-d, n428 | Files and scope: 21.8.3; decisions D2-D7 (D7 refined, see the decision log); the maintainer's green run decides the test count; then a docs-only patch records it |
| B | `bin-6-inline-wrap` | done (rev 100), confirmed green: 360 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows; step 1 = `bin-6a-bench-baseline` (rev 99) | n430, n430b, n430c | 21.8.4; benchmark numbers before and after are part of the hand-off |
| C1 | `bin-7a-seq-accessors` | done (rev 103, base `988d8f5` + `bin-6c-recheck-lowered`), confirmed green: 362 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows | n440 | 21.8.5 (notes and baseline) |
| C2 | `bin-7b-packed-bytes` | done (rev 104, base `988d8f5` + C1), confirmed green: 366 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows; max RSS 260232 -> 24360 KB | n441, n442, n443, n444; n445 (rev 105) | 21.8.5 ("C2 as delivered"); invariants I1-I5 (D8) |

**Branch status (rev 106).** Rounds A, B, C1 and C2 are done and confirmed green (367 passed). The work of section 21 and of 21.8 is complete
for its planned scope; branch `dev-byte_uint8` is NOT yet recorded as merged. Check before the merge to `master`:

* `python3 tools/run_repl_tests.py` (last reported at rev 93).
* `python3 tools/run_bench.py`, compared with 21.8.4 (the seq accessors changed after the last measurement).
* Regenerate `interfaces.txt` (C2 turned accessor templates into procs and added procs).
* Done (rev 107): the manual (22); a callback that grows the seq it is mapped over (checked in the REPL, now n446).
* After the merge: build and run all tests again on `master`.

Not in scope (possible later work, 21.8.6): native `crc32` / `sha256` / `md5`, a `b"..."` literal, slice views, packed wider integer seqs,
automatic closing of a `FileStream`.

#### 21.8.8 How to continue in a fresh chat (hand-off for rounds A, B, C1, C2)

1. **Maintainer gives the AI:** the files listed for the round in 21.8.3 / 21.8.4 / 21.8.5 (ALWAYS including `ARCHITECTURE.md`, `interfaces.txt` and `tools.txt`: `patch_engine.py`, `patch_template.py`, `check_sync.py`, `run_tests.py`), the commit hash of the pack, and the prompt: *"ทำ Round A (`bin-5-hardening`) ของ Section 21.8 ใน ARCHITECTURE.md"* (likewise Round B `bin-6-inline-wrap`, Round C1 `bin-7a-seq-accessors`, Round C2 `bin-7b-packed-bytes`).
2. **The AI must:** read sections 0, 10, 14 and 21 (especially 21.2 and 21.8) first; check the base hash and that every listed file is present (if one is missing: stop and ask, R7 / R10); re-verify the findings of the round in the files before coding (the statuses of 21.8.1 are only as good as the reading that produced them); implement ONLY that round (R4) and obey R9 and D1-D9; run the pre-flight checklist of 14.6; keep the patch within what one answer can hold (if a round does not fit, split it and update 21.8.7 first).
3. **Deliver** `tools/patch_bin<N>_<topic>.py` with the code edits, the new tests (`tests/new/n4XX_*.nash` + `.expected`, or `# expect-error:` files) via `p.new_file(...)`, and the update of `ARCHITECTURE.md` (revision line, history, 21.8.7, notes for the next round, and every finding / decision that changed), then the standard HAND-OFF NOTE (14.5) that lists every existing test the patch edits and anything the AI could not verify without a compiler.
4. **After the maintainer's green run** a docs-only patch `tools/patch_docs_<topic>.py` records the result: the test count in "Last verified state" and the state in 21.8.7 change only then (14.4).

---

## 22. Unnamed `break` leaves loops only, and `when isMainModule:` — roadmap and status

**Read this section first when you start or continue either round below in a fresh chat.** It is the shared memory of this work (rule R8: every round's patch MUST update 22.7 and any finding or decision here that changed). Branch `fixBlockBehave_whenIsMain`, base `9c80e06` at the time of the plan.

### 22.1 Goal

1. **Unnamed `break` follows the Nimony rule.** Today (Nim 2.4 behaviour, reported by the maintainer) an unnamed `break` inside a `block` leaves that block. Nimony, and the spec that is becoming the standard, say: a `break` without a name leaves the innermost LOOP (`for` / `while`) and never a `block`; to leave a block the block must have a name and the statement is `break <name>`. Nash should follow. Example, from the maintainer:

```
proc runner() =
  for i in 0..3:
    block flag:
      echo "in block"
      break
    echo i
runner()
```
Nim 2.4 prints `in block`, `0`, `in block`, `1`, `in block`, `2`, `in block`, `3`; Nimony (and Nash after round 1) prints `in block` once and the loop ends. An unnamed `break` with a `block` around it but no loop is a compile error: ``Error: `break` without a label only leaves a loop; to leave a `block`, name it and use `break <name>` ``.

2. **`when isMainModule:` as a special form.** The body runs only when the file is the main program (like Python's `if __name__ == "__main__":`); when the file is imported it does not run. Nash has no `when` and does not get one: only this exact form is recognised, nothing else.

### 22.2 Origin, trust level and findings

This plan was written from `ARCHITECTURE.md` (rev 112) and `interfaces.txt` only; the sources of 07, 10, 11, 14, 15 were NOT seen and nothing was compiled or run. Statuses: REPORTED = said by the maintainer, not re-run; SEEN = visible in `interfaces.txt` / this file; UNVERIFIED = a guess that the author of the round must check in the sources (R7, R10) before coding.

| # | Finding | Status | Round |
|---|---|---|---|
| 1 | Nim 2.4: an unnamed `break` leaves the innermost `block`; Nimony: loops only; the error text above | REPORTED | 1 |
| 2 | Nash today: does an unnamed `break` inside a block leave the block (like Nim 2.4) or the loop? The checker has `loopDepth`, `blockDepth`, `blockLabels`, `exprBlockStack` (11, `CheckerSnapshot`, `TcSnapshot`), the VM has `ExecSig` with `sigBreak` and a `label` (12, 15). If Nash already leaves the loop, round 1 shrinks to the error message, tests and docs | UNVERIFIED | 1 |
| 3 | Other places that run a body and must treat `break` the same way: loops over inline iterators in the caller's frame (7.2), `mitems` / `mpairs` / `mvalues` loops (`execMutFor`, 7.3), block expressions (`ekBlock`, `exprBlockStack`), `defer` / `try` / `finally` on the way out | UNVERIFIED | 1 |
| 4 | Existing scripts that rely on the old behaviour (tests, `lib/`, `src/ncolor.nash`, the maintainer's own scripts): not scanned yet. `tools/scan_break_in_block.py` (new, rev 113) lists them: CHANGES = silent change of behaviour, ERROR = becomes a compile error. It is a text scan by indentation, so each hit is checked by eye | the tool was run on a small sample only (blocks, one-liners, strings, comments); NOT yet run on the repository | 1 (before) |
| 5 | `when` is not one of the 48 lexer words, so it is an ordinary identifier today (`var when = 1` is legal) | REPORTED ("Nash has no `when`") + SEEN (no `tokWhen` in `interfaces.txt`); rev 115: `parseStmt` (07) has no `when` branch, but the lexer (06) was not sent, so that `when` is lexed as `tokIdent` is still an assumption that n465 pins | 2 |
| 6 | `registerMainModule(tc, absPath)` exists in 08 and `tc.curModule` is the module being checked; who calls the former (25? 16? the REPL?) and what it records is not known | VERIFIED in rev 115: only `runScript` and `checkScript` (16) call it, with the script's absolute path; it only names the root module (`absPath`, `shortName`, `tc.modules[absPath]`) and returns early for an empty path (`-e`, stdin); it marks nothing as main | 2 |
| 7 | How the main program is started in each mode: script file, `-e`, stdin, REPL line, `:load`, `include` (`includeFile`, 11), `import` (`skImport`, 11) | VERIFIED in rev 115: every mode builds its checker with `newTypeChecker` (`runScript` and `checkScript` in 16; `-i`, no argument and `:reset` in 25 / 24; `-e`, `-c`, `-` and stdin call `runScript` with an empty path) and runs the program in the root module `tc.curModule` made there; `:load` is `runInto` on the REPL's own checker (root module again); `skImport` makes a new `ModuleInfo` and switches `tc.curModule` for the file, `includeFile` keeps it | 2 |
| 8 | The pre-scan of `*` declarations (19.4 / 19.6) reads the file text, so a `var x*` written inside a `when isMainModule:` body is seen even when the body is dropped | VERIFIED in rev 115, and NOT harmless: `moduleHasStarExports` / `includedHasStarExports` (11) walk the parsed statements (not the text), run for imported modules only, and recursed into `skGroup`, so a `*` inside the body would have made the module strict; both skip `whenMain` groups now (D16) | 2 |

### 22.3 Design decisions (Q1-Q5 below were answered with the defaults when round 1 was ordered, rev 114: D1-D10 are rules now, "do not fix" section 10 style)

* **D1 — R9 holds.** No new `TypeKind`, `ExprKind`, `StmtKind`, `TokKind` or `ValKind` member. A new field or flag is allowed (round 2 needs at most one flag on `Stmt`, 04). Prefer no new `TypeChecker` / `VM` field, so `TcSnapshot` (21) stays unchanged; if one is unavoidable, mirror it there (14.6 item 7).
* **D2 — An unnamed `break` leaves the innermost loop, never a block.** Decided statically in 11 (so the error is a compile error) and at run time: a `block` stops only a `break` whose label equals its own name; an unlabelled `break` passes through every `block`, `if`, `case`, `try` / `finally` up to the loop.
* **D3 — Error text** for an unnamed `break` with a block but no loop around it (inside the same proc): ``` `break` without a label only leaves a loop; to leave a `block`, name it and use `break <name>` ```, same error kind as the existing "break outside a loop" error. With neither a loop nor a block the message is `'break' only allowed inside a loop` (rev 114: the old text said "or a block", which is not true any more).
* **D4 — Everything else about blocks is unchanged.** `block:` without a name is still valid (it only scopes); `break <name>` leaves that block (also from inside a loop inside it); `continue` always targets the innermost loop.
* **D5 — No compatibility switch** (consistent with decision A-E in 20.3: no permanent CLI flag). The migration aid is the scanner of finding 4.
* **D6 — `when isMainModule:` is a special form, not a feature.** It is recognised only for the token sequence `when` `isMainModule` `:` at the start of a statement; every other use of the word `when` is exactly as before (so `var when = 1` and `when = 2` keep working). No `elif`, no `else`, no `not isMainModule`, no other condition (Q3). `isMainModule` is not an expression (Q2).
* **D7 — What "main" means.** The program the user started is the main module: the script file, `-e` code, stdin, every line of the REPL, and what `:load` runs in the REPL's own module. An `import`ed module is never main. An `include`d file belongs to the module that includes it (textual inclusion), so it is main exactly when the includer is.
* **D8 — A non-main module drops the body.** The body is parsed (a syntax error is still an error, like Nim) but NOT type-checked and NOT run: the checker replaces the statement in place by an empty group (6.2 technique). So a main-only body may use names that only the main program has, and cannot slow down or break an import.
* **D9 — No new scope.** The body is checked and run like a `skGroup` (as in `var a, b: int`): declarations inside stay visible after it, as in Nim, where `when` opens no scope.
* **D10 — No REPL cosmetics** in round 2: `when` is not added to the highlighter / completion word lists (17, 19; hotspots), and not to the 48 lexer words, so `check_sync.py` is unaffected.
* **D11 — A proc, iterator or lambda body is a fresh `break` / `continue` context (found in round 1, rev 114).** Before, only `exprBlockStack` was cleared when a body was checked, so `loopDepth`, `blockDepth` and `blockLabels` of the surrounding code leaked into a proc declared inside a loop or a block: `break` and `break label` in it were accepted by the checker. Now skProc (11) and ekLambda (10) save and clear the three fields and restore them at the end. A proc declared in a loop that contains a `break` is now a TypeError (it never made sense: the signal escaped the call).
* **D12 — Block expressions.** An unlabelled `break` in a block expression is an error ("cannot leave a block expression") when the loop is outside the expression, and the no-loop message otherwise. `break <name>` of the expression's own label still leaves it and yields the default value of its type (n457b). Before, an unlabelled `break` in a block expression (also in a statement-list expression `( stmt; stmt )`) was swallowed by that expression.
* **D13 — Runtime.** Only a `block` (15) or block expression (14) whose label is non-empty and equal to the `break` label stops it; loops are unchanged (they already stopped an unlabelled `break` and passed a labelled one on); a labelled `break` that reaches a loop keeps travelling to its block.
* **D14 — "main" is a property of the module (found in round 2, rev 115).** `ModuleInfo.isMain` (08) is set once, in `newTypeChecker`, on the root module; an imported module (`newModuleInfo(absPath)` in `skImport`, 11) and a native module are never main. Every start mode builds its checker with `newTypeChecker` (finding 7), so nothing in 16 / 21 / 24 / 25 changed. The flag lives on the shared `ModuleInfo` object and is never changed afterwards, so `TcSnapshot` (21) needs no field (D1; `:reset` makes a new checker, hence a new main module). `HomeContext` (10) switches `tc.curModule` to the home module while a generic of another module is instantiated, so the body of a generic proc is kept or dropped by the module that DEFINES the generic (not tested).
* **D15 — Representation (recommended implementation A of round 2, done).** `parseStmt` (07) turns `when` `isMainModule` `:` + a block (or one statement) into `Stmt(kind: skGroup, grpStmts: body, whenMain: true)`; `Stmt.whenMain` (04) is the one new field. In `checkStmtInner` (11) a `skGroup` with `whenMain` in a module that is not main gets `grpStmts = @[]` and nothing is checked; otherwise it is an ordinary group. The VM (15) is unchanged: it runs a group, and an empty group does nothing. The decision is taken when the STATEMENT is checked, so the form works in any statement position and `include` follows its includer without extra work (`includeFile` keeps `tc.curModule`). `parseBlock` applies `defer` to the body alone, so a `defer:` in the body ends with the body.
* **D16 — The `*` pre-scan skips the body.** `moduleHasStarExports` and `includedHasStarExports` (11) ignore `whenMain` groups: they only run for imported modules, where the body is dropped, so a `*` marker inside it must not make the module strict.
* **Recommended implementation of round 2 (the author may choose another after reading the sources).** A: the parser turns the form into an `skGroup` of the body statements with a flag on `Stmt` (e.g. `whenMain`); `checkStmtInner` (11) keeps the group when the module being checked is the main one and replaces it by an empty group otherwise. B (fallback): the parser is told whether the file it parses is the main program and drops the body itself; it needs a parameter or global at every parse call site (script, `import`, `include`, REPL, `-e`, stdin) and is the one to avoid unless A cannot work.

**Questions for the maintainer** (answer in the task brief of the round; an unanswered question takes the default):

| Q | Question | Default |
|---|---|---|
| Q1 | Unnamed `break` change without a compatibility flag? | yes, no flag (D5) |
| Q2 | Should `isMainModule` also be usable as a plain bool (`if isMainModule:`)? | no (D6); cheap to add later |
| Q3 | Should `when isMainModule:` accept an `else:` branch? | no (D6) |
| Q4 | REPL, `-e`, stdin and `:load` count as main? | yes (D7) |
| Q5 | The body of `when isMainModule:` opens no scope (declarations leak, like Nim)? | yes, no scope (D9) |

### 22.4 Round 1 — `break-1-loop-only` (small to medium; behaviour change, so it goes first and alone)

* **Before the round (maintainer):** run `python3 tools/scan_break_in_block.py tests lib src` (and on the maintainer's own scripts) and paste the output. Every CHANGES / ERROR hit in the repository is fixed IN the patch (a named block: `block flag:` ... `break flag`) and listed in the hand-off note; hits in outside scripts are reported to the maintainer.
* **Scope:**
  1. Re-verify finding 2 and 3 in the sources first; say what Nash does today for: a block in a loop, a block without a loop, a loop in a block, nested loops, a loop over an inline iterator, a `mitems` loop, a block expression.
  2. 11: static check of an unlabelled `break` (D2, D3) using the existing loop / block bookkeeping; a labelled `break` keeps its check.
  3. 15 (and 14 for block expressions, 07 / 10 only if the verification shows a need): a `block` catches a `sigBreak` only when `label` equals its own name; an unlabelled one passes through; the loop forms catch the unlabelled one (also the iterator and `mitems` forms).
  4. Docs (R8): the manual (22, keep lines <= 78 columns, the part about `block` / `break`), sections 6 / 7 / 8 where `break` is described, 15 and 17 (decision log row), 22.7 and 22.9, revision and history.
* **Files the maintainer sends:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`, `src/04_types_ast.nim`, `src/07_parser.nim`, `src/10_typechecker_expr.nim`, `src/11_typechecker_stmt.nim`, `src/14_vm_eval.nim`, `src/15_vm_exec.nim`; the output of `grep -rn -E "sigBreak|tokBreak|skBreak|skBlock|blockLabels|blockDepth|loopDepth|exprBlockStack" src/ nash.nim` (to see the files not sent: if 21 / 12 matter, the author asks); the scanner output; the version of Nim (`nim --version`); `src/22_pager_manual.nim` only if the author asks for it.
* **Tests reserved (`tests/new/`, hand-computed expected output):** `n450` the maintainer's example (block named `flag` in a `for`, unnamed `break`): output `in block` once; `n450b` the same with `break flag`: `in block`, `0`, `in block`, `1`, `in block`, `2`, `in block`, `3`; `n450c` nested loops with an unnamed block inside the inner loop: only the inner loop ends; `n451` error: unnamed `break` in a block with no loop (`# expect-error: only leaves a loop`); `n451b` error: unnamed `break` with neither (existing text, the author reads it); `n452` unnamed `break` under `if` / `case` / `try` / `finally` inside a block inside a loop; `n453` `continue` inside a block inside a loop (unchanged); `n454` `while` and a loop over an inline iterator and a `mitems` loop, each with a block and an unnamed `break`; `n455` `break outer` from a loop inside a named block. `n456` / `n456b` (rev 114) an unlabelled `break` / a `break <name>` in a proc declared inside a loop / a block (D11); `n457` / `n457b` (rev 114) a block expression (D12).
* **Behaviour changes to list in the hand-off:** an unnamed `break` inside a `block` that is inside a loop now leaves the loop (silent); with no loop it is an error; plus every test or lib the scanner found.
* **Risk and mitigation:** low code risk, medium migration risk: scripts that used `break` to leave a block change silently, so the scanner comes first. The VM change must not touch the plain loop case (speed: one string comparison only when a `break` passes a `block`).

### 22.5 Round 2 — `when-1-main-module` (medium; after round 1 is confirmed green)

* **Scope:**
  1. Re-verify findings 5-8: how each start mode registers the main module, what `curModule` is during `include`, how `:load` runs a file.
  2. 07: recognise the exact sequence `when` `isMainModule` `:` at the start of a statement (block body, or one line after the colon) and build the body as in D6 / D9 (recommended: `skGroup` plus a flag on `Stmt`, 04). Any other statement starting with the identifier `when` is parsed exactly as before.
  3. 11 (and 08 for the "is this module main" test): D7 / D8: keep the group in the main module, replace it in place by an empty group in every other module; `include` follows the includer.
  4. 16 / 21 / 24 / 25: only where the verification shows that a start mode does not register a main module (REPL line, `-e`, stdin, `:load`).
  5. Docs (R8): the manual (22) gets a short part on `when isMainModule:` in the module section; section 6.5 / 8, 15 (limits: `when` is only this form; no `else`; not an expression; no highlighting), 17 (decision log), 22.7, revision and history.
* **Files the maintainer sends:** `ARCHITECTURE.md`, `interfaces.txt`, `tools.txt`, `src/04_types_ast.nim`, `src/07_parser.nim`, `src/08_typechecker_core.nim`, `src/11_typechecker_stmt.nim`, `src/16_runner_docs.nim`, `src/21_repl_engine.nim`, `src/24_repl_loop.nim`, `src/25_cli_main.nim`, `src/15_vm_exec.nim` (only to confirm how a group runs; the author may ask for it later); the output of `grep -rn -E "registerMainModule|curModule|includeFile" src/ nash.nim`; the listing of `tests/new/lib` and `tests/repl`; the Nim version; `src/06_lexer.nim` and `src/22_pager_manual.nim` only if the author asks.
* **Tests reserved:** `n460` run as main: `when isMainModule:` runs, its declarations are visible after it; `n461` + helper `tests/new/lib/m461_lib.nash`: the imported module's `when isMainModule:` does not run, the importer's output is unchanged; `n461b` the body of a non-main module contains a type error and the import still works (D8); `n462` `include` of a file with the form: runs from a main includer; `n463` the form inside a proc body and inside a block (any statement position); `n464` error: a syntax error inside the body of a non-main module is still reported; `n465` `var when = 1` / `when = 2` still work (D6); `n470` REPL transcript (`tests/repl/`): `when isMainModule:` typed at the prompt runs (Q4).
* **Behaviour changes to list in the hand-off:** a statement that starts with `when isMainModule:` used to be an error; nothing else changes.
* **Risk and mitigation:** low to medium. The uncertain part is which start modes already register a main module (finding 6, 7); `Stmt` is a hotspot (14.2), so no other unmerged branch may touch 04 meanwhile.

### 22.6 Effort and fit for one free-tier chat (an estimate from reading the docs, not from the code)

| Round | Size | Estimate | Fits one free session? |
|---|---|---|---|
| R1 `break-1-loop-only` | small to medium | 4-6 code edits in 2-4 files, 8 tests, the manual part, the scanner (done) | yes, if the sent sources stay about the size of a normal round (9 files) |
| R2 `when-1-main-module` | medium | 8-12 edits in 6-8 files (the main-module plumbing is the unknown), 8 tests, the manual part | probably yes; if the verification shows that several start modes need work, the author stops, splits the round (R2a parser + checker, R2b start modes + REPL) and updates 22.7 first |
| docs confirm | tiny | one docs-only patch after each green run | yes |

Both together in one session are NOT recommended: both edit 11 and both change behaviour that tests may pin, so a failure would be hard to bisect, and `ARCHITECTURE.md` alone is about 337 KB. If the free quota is tight, the maintainer may send only an excerpt of `ARCHITECTURE.md` (the title and revision line, the last two history entries, sections 0, 10, 14.9, 15, the end of 17, and 22): the patch dry-run rejects a stale or missing anchor without changing anything (14.4), and the author says which extra section he needs.

### 22.7 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-break-when-plan` | delivered (rev 113, base `9c80e06`) | — | This section and `tools/scan_break_in_block.py`; nothing compiled or run |
| R1 | `break-1-loop-only` | done (rev 114, base `9c80e06`), confirmed green in rev 116 (run together with R2) | n450, n450b, n450c, n451, n451b, n452, n453, n454, n455, n456, n456b, n457, n457b | 22.4, notes in 22.9; `run_tests.py`: 389 passed, 0 failed, 0 skipped |
| R2 | `when-1-main-module` | done (rev 115, base `9c80e06` + R1), confirmed green in rev 116 | n460, n461, n461b, n462, n462b, n463, n464, n465 (+ REPL transcript n470, not reported) | 22.5, notes in 22.9; `run_tests.py`: 389 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 322 builtins typed, 328 documented rows) |
| docs | `docs-when-confirm` | delivered (rev 116) | — | Records the green run in "Last verified state", 12, 14.9, 22.7 and 22.9; section 22 is finished |

### 22.8 How to continue in a fresh chat (hand-off for rounds 1 and 2)

1. **Maintainer gives the AI:** the files listed in 22.4 / 22.5 (ALWAYS including `ARCHITECTURE.md`, `interfaces.txt` and `tools.txt`: `patch_engine.py`, `patch_template.py`, `check_sync.py`, `run_tests.py`), the commit hash of the pack, the answers to Q1-Q5 if they differ from the defaults, and the prompt: *"ทำ Round 1 (`break-1-loop-only`) ของ Section 22 ใน ARCHITECTURE.md"* (likewise Round 2 `when-1-main-module`).
2. **The AI must:** read sections 0, 10, 14 and 22 first; check the base hash and that every listed file is present (if one is missing: stop and ask, R7 / R10); re-verify the findings of its round in the files before coding (the statuses of 22.2 are guesses until then); implement ONLY that round (R4) and obey R9 and D1-D10; run the pre-flight checklist of 14.6; keep the patch within what one answer can hold (if the round does not fit, split it and update 22.7 first).
3. **Deliver** `tools/patch_<id>.py` with the code edits, the new tests (`tests/new/n4XX_*.nash` + `.expected`, or `# expect-error:` files) via `p.new_file(...)`, and the update of `ARCHITECTURE.md` (revision line, history, 14.9 row, 22.7, notes for the next round, every finding / decision that changed), then the standard HAND-OFF NOTE (14.5) listing every existing test the patch edits and anything that could not be verified without a compiler.
4. **After the maintainer's green run** a docs-only patch `tools/patch_docs_<topic>.py` records the result: the test count in "Last verified state" and the state in 22.7 / 14.9 change only then (14.4).

### 22.9 Notes for the next sessions (rounds fill this in)

* **Round 1 (rev 114), read in the sources of base `9c80e06` (nothing compiled).** Before: the checker (`skBreak`, 11) rejected an unlabelled `break` only when `loopDepth == 0 and blockDepth == 0`; the VM stopped it in the innermost `skBlock` (15) or `ekBlock` (14) (`sig.label.len == 0 or sig.label == blockLabel`); the loop forms in 15 already ended the loop on an unlabelled `break` and returned a labelled one (`if sig.label.len > 0`), `runIterator` consumes an unlabelled one (the yield path hands the signal to the loop that owns the body), `execMutFor` ends the loop and still writes back. So the VM change is three comparisons; the loops, the inline iterators and `mitems` needed nothing. Parser (07) and AST (04) are unchanged (`Stmt.breakLabel` / `blockLabel` already existed); `TcSnapshot` / `CheckerSnapshot` already mirror `loopDepth`, `blockDepth`, `blockLabels`, so no new field.
* **Round 1 — not verified, for the maintainer.** (a) `python3 tools/scan_break_in_block.py tests lib src` on the repository (the output was not available when the patch was written): every CHANGES / ERROR hit in `tests/`, `lib/`, `src/ncolor.nash` has to be fixed with a named block, or the run will show it. (b) An older test may expect the old message `'break' only allowed inside a loop or a block`: `grep -rn "or a block" tests/`. (c) A statement-list expression with a `break` in it (`(x = 1; break)`) was swallowed by the expression before and is an error now (D12): `grep -rnE "\(.*;.*\bbreak\b" tests/ lib/`. (d) The text of the manual (22) about `block` / `break` was not seen; if it says that `break` leaves a block, change it (send `grep -n -i "break" src/22_pager_manual.nim`). (e) Expected `run_tests.py` count: 368 + 13 = 381 passed (n450, n450b, n450c, n451, n451b, n452, n453, n454, n455, n456, n456b, n457, n457b); `check_sync.py` unchanged.
* **Round 2 (rev 115), read in the sources of base `9c80e06` with round 1 applied (nothing compiled).** How each start mode gets its main module: all of them make the checker with `newTypeChecker` (08), whose root `ModuleInfo` (absPath "") is `tc.curModule` when the program runs: script file = `runScript` (16: `registerMainModule(absPath)` names the root module and enters it in `tc.modules`); `--check` = `checkScript` (16, the same, so the body is type-checked); `-e` / `-c`, `-` and stdin = `runScript` with an empty path (no name, not in `tc.modules`); `-i script` = `runInto` in 25 (no `registerMainModule`, no name) and then `replLoop`; REPL = `newTypeChecker` in 25, `:reset` = a new one (24); `:load` = `runInto` on the REPL's checker. So the plan's step 4 (16 / 21 / 24 / 25) was not needed: the one flag `ModuleInfo.isMain` is set in `newTypeChecker` (D14). Edits: 04 (`Stmt.whenMain`), 07 (`parseStmt`), 08 (`ModuleInfo.isMain`, `newTypeChecker`), 11 (`checkStmtInner`, the two star pre-scans), 22 (manual 9 and 13), the tests, this file.
* **Round 2 — not verified, for the maintainer.** (a) The files that were not sent may walk `grpStmts` before the checker runs (10, 13, 14, 17): `grep -rn "grpStmts" src/` and look for a walker that would reject or mis-handle a body that is dropped later. (b) The lexer (06) must give `tokIdent` for `when` (n465). (c) Expected `run_tests.py`: round 1's 381 + 8 new (n460, n461, n461b, n462, n462b, n463, n464, n465) = 389 passed; `python3 tools/run_repl_tests.py --nash <binary>`: one more test (n470, helpers in `tests/repl/lib/`); `check_sync.py` unchanged (48 lexer words, 322 builtins typed, 328 documented rows), its check 6 covers the new manual lines. (d) n464 expects the existing parse error text `Expected ':' after 'if' condition` (07, the `if` branch of `parseStmt`). (e) n470 uses one-line forms only: the block-continuation rule of `readInteractiveBlock` (not sent) was not seen. (f) Not tested: the form inside a generic proc of an imported module, a `defer:` in the body, `elif` / `else` after the form (the generic parse error of a stray `else`).
* **Green run (rev 116, `docs-when-confirm`).** One run of both rounds on the maintainer's build: `run_tests.py` 389 passed, 0 failed, 0 skipped (368 + 13 + 8, as expected above); `check_sync.py` in sync (48 lexer words, 322 builtins typed, 328 documented rows). That settles the counts (round 1 (e), round 2 (c)), round 1 (b) (no older test expects the old message: the 368 older tests pass), round 2 (b) (`when` lexes as `tokIdent`: n465 passes) and round 2 (d) (the error text of n464). Still open, because the report did not cover them: `tools/run_repl_tests.py` (n470; round 2 (e)), the `grpStmts` walker grep (round 2 (a)), the scanner and the other checks of round 1 (a), (c), (d) on scripts outside the tests, and the untested cases of round 2 (f). Section 22 is finished. A later extension, if wanted: `isMainModule` as a plain bool (Q2) and highlighting / completion of `when` (D10).
