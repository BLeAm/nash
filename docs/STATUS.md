# Nash — Status: verified state, completed features, work board

> Part of the Nash documentation set; the section map is in [../ARCHITECTURE.md](../ARCHITECTURE.md). Until rev 116 everything was one file, and the **section numbers are the original ones**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up in that map.

Last verified state (rev 116, reported by the maintainer; `python3 tools/run_symlink_tests.py` 5 ok at rev 112): `python3 run_tests.py --nash <binary>` reports 389 passed, 0 failed, 0 skipped (it includes `tests/repl/_start.nash` and `mtest.nash`); `python3 tools/check_sync.py` is in sync (48 lexer words, 322 builtins typed, 328 documented rows); `python3 tools/run_repl_tests.py` was last reported at rev 116 (15 tests, 0 failed, n420 and n470 included).

M1 `math-1-float` (rev 119): `run_tests.py` 405 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 355 builtins typed, 361 documented rows).

M2 `math-2-int` (rev 120) and F1a `fmt-1-float` (rev 121): `run_tests.py` 419 passed, 0 failed, 0 skipped. (The 20 failures reported for M2 came from testing a wrong binary.) Last reported `check_sync.py`, before F1a: in sync (48 lexer words, 365 builtins typed, 371 documented rows).

R1 `rand-1-xoshiro` (rev 123) and F1b `fmt-2-spec` (rev 124): `run_tests.py` 434 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 370 builtins typed, 376 documented rows).

S1 `stats-1-seq` (rev 126): `run_tests.py` 444 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 383 builtins typed, 389 documented rows); `run_repl_tests.py` 16 tests, 0 failed.

P1 `perf-1-range-in-case` (rev 130, test fix rev 131): `run_tests.py` 460 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows).

`lsp-8-polish` (rev 226, confirmed rev 227), latest verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 30 passed, 0 failed; `check_lsp_recovery.py` 0 failed; `check_fmt.py` OK; `check_lsp_polish.py` 9 cases, 0 failed; binary 3576768 bytes.\n\n`lsp-7b-format-lsp` (rev 224, confirmed rev 225), earlier verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 30 passed, 0 failed; `check_lsp_recovery.py` 0 failed; `check_fmt.py` OK.

`lsp-6b-symbols-nil` (rev 219, confirmed rev 220), earlier verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 25 passed, 0 failed; `check_lsp_recovery.py` 0 failed; binary 3523448 bytes.

`lsp-6-extras` (rev 218, confirmed rev 219), earlier verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 23 passed, 0 failed; `check_lsp_recovery.py` 0 failed; binary 3523448 bytes.

`lsp-5-references` + `lsp-5b-subst-keys` (rev 216, confirmed rev 217), earlier verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 18 passed, 0 failed; `check_lsp_recovery.py` 0 failed (RSS level at ~4.6 MB).

`lsp-4-completion` (rev 214, confirmed rev 215), earlier verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 15 passed, 0 failed; `check_lsp_recovery.py` 0 failed; binary 3347320 bytes. Completion and signature help are not reported as tried in an editor yet.

`lsp-3-navigate` (rev 212, confirmed rev 213), earlier verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 13 passed, 0 failed; `check_lsp_recovery.py` 0 failed. The language server works in VSCode and ned.

`lsp-2b-overlay-merge` (rev 210), earlier verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 9 passed, 0 failed; `check_lsp_recovery.py` 0 failed.

`lsp-1-server` (rev 208), earlier verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 7 passed, 0 failed.

`claude-tail-value` (rev 206, confirmed rev 207), earlier verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped (638 + n725-n729); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.

`lsp-0-positions` (rev 204, confirmed rev 205), earlier verified state: `run_tests.py` 638 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.

`perf-vm-7-int-sort` (rev 195, confirmed rev 198), earlier verified state: `run_tests.py` 636 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.

`perf-vm-6c-borrow-field` (rev 192, confirmed rev 193), earlier verified state: `run_tests.py` 635 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.

`perf-vm-5a-calls` + `perf-vm-5b-callee` (rev 190), earlier verified state: `run_tests.py` 632 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` not reported for this round.

`perf-vm-4-typed-eval` (rev 188, confirmed rev 189), earlier verified state: `run_tests.py` 629 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).

`str-3b-borrow-exec` (rev 183, confirmed rev 184; roadmap 26 closed), earlier verified state: `run_tests.py` 626 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` not reported for this round.

`str-3a-borrow-operands` (rev 181, confirmed rev 182), earlier verified state: `run_tests.py` 624 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.

`tmpl-13-for-inject-value-block` (rev 170, confirmed rev 171), earlier verified state: `run_tests.py` 601 passed, 0 failed, 0 skipped (597 + n665-n668); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`); `run_repl_tests.py` 34 tests, 0 failed.

T12 + T12b + T12c (`tmpl-12-typedesc`, `tmpl-12b-type-conv`, `tmpl-12c-fix-generic-explicit`, confirmed rev 169), earlier verified state: `run_tests.py` 597 passed, 0 failed, 0 skipped (592 + n660, n661, n661b, n662, n663); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`); `run_repl_tests.py` 34 tests, 0 failed (32 + n659b, n664).

T12 `tmpl-12-typedesc` (rev 167, confirmed rev 168), earlier verified state: `run_tests.py` 592 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 32 tests, 0 failed.

T11 `tmpl-11-do-block` + follow-ups (`tmpl-11b-do-highlight`, `tmpl-11c-do-tab-manual`, confirmed rev 163/166), earlier verified state: `run_tests.py` 582 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 32 tests, 0 failed.

T10 `tmpl-10-varargs` (rev 161), earlier verified state: `run_tests.py` 572 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 32 tests, 0 failed.

T9 `tmpl-9-constraint` (rev 159, confirmed rev 160), earlier verified state: `run_tests.py` 563 passed, 0 failed, 0 skipped (555 + n620-n626 and n624b; n606 is rewritten); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 31 tests, 0 failed (30 + n627); the note of `check_sync.py` lists only `false`, `true`.

T8 `tmpl-8-fmt-hygiene` + `tmpl-8b-fix-tests` (rev 157, confirmed rev 158), earlier verified state: `run_tests.py` 555 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 30 tests, 0 failed.

T7 `tmpl-7-generic` (rev 153, confirmed rev 154), earlier verified state: `run_tests.py` 545 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 29 tests, 0 failed.

T6 `tmpl-6-repl-manual` (rev 150, with `tmpl-6b-fix-n596-manual` and `tmpl-6c-keywords-confirm`, confirmed rev 152), earlier verified state: `run_tests.py` 536 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 28 tests, 0 failed.

T5 `tmpl-5-decl-modules` (rev 148, with `tmpl-5b-probe-fix-tests` and `tmpl-5c-repl-tests`, confirmed rev 149), earlier verified state: `run_tests.py` 536 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 20 tests, 0 failed.

T4 `tmpl-4-block-args` (rev 146, confirmed rev 147), earlier verified state: `run_tests.py` 509 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).

T3 `tmpl-3-hygiene` (rev 145, confirmed rev 146), earlier verified state: `run_tests.py` 500 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).

T2b `tmpl-2b-expand` (rev 143, confirmed rev 144), earlier verified state: `run_tests.py` 491 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).

T2a `tmpl-2a-declare-capture` (rev 141, confirmed rev 142), earlier verified state: `run_tests.py` 481 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).

T1 `tmpl-1-pragma-syntax` (rev 139), earlier verified state: `run_tests.py` 477 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows).

P5 `perf-5-builtin-env` (rev 136), earlier verified state: `run_tests.py` 466 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows).

P2 `perf-2-vm-types-guard` (rev 133): `run_tests.py` 464 passed, 0 failed, 0 skipped; `check_sync.py` in sync (48 lexer words, 384 builtins typed, 390 documented rows).


Language features completed so far: bitwise operators, hex/bin/oct literals, `case`/`if`/`try` as values
and implicit proc results, exceptions with a type hierarchy, iterators/`yield`, full `for`, proc overloading,
`func`, `converter`, operator overloading and custom operators, user-defined generics, named arguments for procs, sets (`HashSet[T]`),
untyped lambdas, `mitems`/`mpairs`/`mvalues`, command-call syntax (`foo a, b`), multi-name declarations (`var a, b: int`), unnamed `break` that leaves loops only, `when isMainModule:`, Nim-style templates (`template`, `{.inject.}` / `{.gensym.}` / `{.dirty.}`, `:` and `do:` block arguments, generic templates `[T]` with constraints, `varargs[untyped]`, `typedesc` parameters, `F(x)` / `T(x)` type-name conversions).

## Work board

The maintainer edits this table; assistants read it first (it was in 14.9).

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
| Nimony-style unnamed `break` (loops only) and `when isMainModule:` (patches `break-1-loop-only`, `when-1-main-module`; plan in section 22) | Claude (planned; any assistant) | fixBlockBehave_whenIsMain (base `9c80e06`) | R1: 11, 15 (+ 07, 10, 14 if the verification asks for it), 22 manual; R2: 04 (hotspot: one `Stmt` flag), 07, 08 (`ModuleInfo.isMain`), 11, 22 manual (16, 21, 24, 25 unchanged: every start mode goes through `newTypeChecker`) | done: plan (rev 113); R1 `break-1-loop-only` (rev 114) and R2 `when-1-main-module` (rev 115, built on top of R1) confirmed green in one run (rev 116, 389 tests, 15 REPL tests); section 22 finished; state per round: 22.7 |
| Performance tune: range boundaries, O(1) `in` range, `skCase` loop, `vm.types` guards, gated dispatch / `ExecSig` work (patches `perf-1-range-in-case`, `perf-2-vm-types-guard`, gate H, `perf-3-call-dispatch`, `perf-4-slim-execsig`; plan in section 24) | Claude (planned; any assistant) | perf-tune-17122026 (base `aab25ed`) | P1: 14, 15; P2: 14 (+ 04 read-only); P3: 04 (hotspot: one `Expr` field), 10, 13, 14; P4: 12, 14, 15 (+ 16, 21 callers) | plan delivered (rev 129); P1 done (rev 131, confirmed green); P2 done (rev 133, confirmed green); gate H: P3 and P4 dropped (rev 135); P5 done (rev 136, confirmed green), section finished; state per round: 24.7 |
| Native `math`, `random`, `stats` modules & float formatting (patches `math-1-float` … `rand-2-gauss`; plan in section 23) | Claude | math_random_stat | 03f, 03g, 05b (new), 05, 06, 07, 08, 08b, 09, 10, 13, 16, 19, 21, 22 | done: M1, M2, F1a, F1b, R1, S1, R2 confirmed green (rev 127/132, 452 tests); gate G dropped P1/P2; state per round: 23.7 |
| Nim-style templates: pragma syntax, `template` declaration and expansion, hygiene (`{.inject.}` `{.gensym.}` `{.dirty.}`), block arguments, declaration templates, REPL, generic templates (patches `tmpl-1-pragma-syntax` ... `tmpl-8-fmt-hygiene`; plan in section 25) | Claude / Gemini | dev-template (base `f0176d3`) | T1: 04 (hotspot), 06, 07; T2a: 04, 07, 08 (`TypeChecker`), 11, 15, 16, 21 (`TcSnapshot`); T2b: 10, 11; T3: 10, 19, 21; T4: 04, 07, 10, 11; T5: 08, 10, 11, 21; T6: 16, 17, 19, 21, 22, tools; T7: 04, 07, 10, 21, 22; T8: 10, 22; T12: 10, 22 | plan delivered (rev 138); T1–T7 done (rev 139–154, 545 tests, 29 REPL tests); T8 `tmpl-8-fmt-hygiene` done (rev 157, confirmed green at rev 158: 555 tests, 30 REPL tests; check_sync in sync: 49 lexer words, 384 builtins typed, 390 documented rows); T9 `tmpl-9-constraint` done (rev 159, confirmed green at rev 160: 563 tests, 31 REPL tests); T10 `tmpl-10-varargs` done (rev 161); T11 `tmpl-11-do-block` done (rev 162, confirmed green at rev 163: 582 tests, 32 REPL tests, check_sync 49/384/390; 07 only); T12 `tmpl-12-typedesc` done (rev 167, confirmed green at rev 168: 592 tests, 32 REPL tests); T12b `tmpl-12b-type-conv` (D20: `F(x)` / `T(x)` conversions) + T12c `tmpl-12c-fix-generic-explicit` done and confirmed green at rev 169 (597 tests, 34 REPL tests, check_sync 49/384/390; 10 and 22); section 25 finished; state per round: 25.7 |
| VM speed and memory (plan in section 27) | Claude (planned; any assistant) | perf-vm | per round, 27.5 | R0, R1 closed (rev 187); R4 closed (rev 189); R5 closed (rev 190); R6 closed (rev 193, R6c kept); roadmap closed (rev 199, 27.19) |
| Built-in language server (`nash --lsp`), editor clients, formatter (plan in section 28) | Claude / Gemini | dev-lsp | L0: 01, 04, 06, 07; L1–L5: 08, 10, 11, 16, 19, 24b–24d, 25 | L0–L4 done (revs 204–215); L5 `lsp-5-references` done and confirmed green (rev 217: 643 tests, 34 REPL tests, 18 LSP scenarios, recovery 0 failed); L6 `lsp-6-extras` done and confirmed green (rev 220: 25 LSP scenarios); L7a `lsp-7a-format-core` done and confirmed green (rev 223: 643 tests, 34 REPL tests, 25 LSP scenarios, `check_fmt.py` OK); L7b `lsp-7b-format-lsp` done and confirmed green (rev 225: 30 LSP scenarios); L8 `lsp-8-polish` done and confirmed green (rev 227); all rounds done; open: editor checks, latency (28.26); state per round: 28.10 |
