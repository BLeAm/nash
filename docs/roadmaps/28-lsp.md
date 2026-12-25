# Nash — Roadmap 28: built-in language server (`lsp`) — roadmap and status

> Part of the Nash documentation set; the section map is in [../../ARCHITECTURE.md](../../ARCHITECTURE.md).
> Planned from master `30b22c7`. Design based on the documents and on PARTS of 01, 04–08, 08b, 10, 11, 16, 17, 19, 21, 25 and `nash.nim`.
> Not read: 02, 03*, 04b, 09, 12–15, 18, 20, 22–24. Nothing here has been built or measured.

## 28.1 Goal and non-goals

`nash --lsp` is a full language server over stdio, inside the one `nash` binary, used from VSCode, Neovim and ned.
It uses the lexer, parser and type checker of the interpreter; there is no second front end.

Not in this roadmap: debugger (DAP, a later roadmap of its own), macro support, type hierarchy, code lens,
publishing to an extension marketplace.

## 28.2 Decisions (maintainer, 2026-12-23)

* The formatter is included and comes last.
* DAP is a separate roadmap.
* Binary size: under 5 MB stays the intention but does not block. Every round reports the size; the assistant says so
  early when a design choice costs a lot or the limit is likely to be passed, and suggests options. The maintainer decides.

## 28.3 Findings that shape the design

| Finding | Consequence |
|---|---|
| `Token`, `Expr`, `Stmt` carry a line only | ranges first (L0) |
| `cfail` raises at the first error | recovery at top-level statements (L2) |
| The checker rewrites the AST in place (6.2) | a semantic index is recorded DURING checking (L3) |
| `srcTokens`, `genericSources`, `templateSources` grow with every parse | reset before each analysis (L2) |
| Imports are read with `readFile` (11) | an overlay for unsaved buffers (L2) |
| LSP counts UTF-16 code units by default, Nash counts bytes | convert at the protocol boundary |
| Bodies of uninstantiated generics and templates are not checked | syntax-level results only inside them |
| Completion (19) can start `bash` | the server sets `shellCompletionAllowed = false` |
| `run_tests.py` runs every `*.nash` under `tests/` except `lib/` and `bench/` | LSP fixtures are not `.nash` files |

## 28.4 Design

**Entry.** `main` (25) handles `--lsp` and ignores a following `--stdio` (some clients add it).

**Files** (included in `nash.nim` after 24, before 25, so they can use 19 and 21):

| File | Contents |
|---|---|
| `src/24b_lsp_rpc.nim` | `Content-Length` framing, JSON-RPC, lifecycle, dispatch |
| `src/24c_lsp_analysis.nim` | open documents, positions, running parse + check, the index |
| `src/24d_lsp_features.nim` | one handler per request |
| `src/24e_format.nim` | formatter |

**JSON.** Reuse `parseJsonFast` / `jsonNodeToStr` (05). No new dependency. A malformed message must not end the server.

**Rules.**
1. The server never runs user code: it parses and checks, and never creates a `VM`.
2. Stdout carries protocol messages only; logs go to stderr.
3. A failed request returns a JSON-RPC error and the server keeps running.
4. Without `--lsp`, behaviour and CLI error text stay the same (goldens and `expect-error` depend on the text).

**Analysis model.** One fresh `TypeChecker` per analysis of a whole document; global parser state is reset first.
No incremental checking unless measurements ask for it. From L2, queued `didChange` messages are merged before analysing.

**Positions.** 1-based line and byte column, stored as `int32` to keep `Expr` small; converted to the negotiated
encoding (`utf-8` if the client offers it, else `utf-16`). Interpolated `{expr}` needs a column offset as well as
`firstLine`. Nodes made by template expansion point at the call.

**Semantic index.** An optional object on `TypeChecker`, `nil` outside the server. It records
(range, declaration file and range, kind, type, doc) and the ranges of scopes. It is written only for the CHOSEN
overload (next to `bindIdent`), never while candidates are tried. A new `TypeChecker` field must be listed in `TcSnapshot`.

**Recovery.** Parser: on an error, record it and continue at the next line in column 0. Checker: catch per top-level
statement, reset the per-statement state, and declare the names of a failed declaration as `any` so that one error
does not cause many. Do not take a `TcSnapshot` per statement (it copies tables each time).

**Completion on unfinished code.** If the document does not parse, analyse a copy with the cursor line blanked,
keeping its indentation, and look up the scope at the cursor.

**Builtins** have no source file: hover, signature help and completion use `BuiltinDocs` and the module lists of 08b
(so `import` rules are respected); go to definition returns nothing.

**Formatter.** Token based, not an AST printer. The lexer optionally keeps comments. It fixes indentation (2 spaces),
spacing and blank lines, and keeps the author's line breaks. Safety: the formatted text must give the same tokens
(ignoring layout) and the same comments, else the input is returned unchanged. Formatting twice equals formatting once.

## 28.5 Features by round

| Feature | Round |
|---|---|
| `publishDiagnostics` (first error), document sync | L1 |
| all diagnostics, unsaved imports | L2 |
| hover, definition, declaration, typeDefinition, documentSymbol, documentLink | L3 |
| completion + resolve, signatureHelp | L4 |
| references, documentHighlight, prepareRename, rename, workspaceSymbol, callHierarchy | L5 |
| semanticTokens, foldingRange, selectionRange, inlayHint, codeAction | L6 |
| formatter core, `nash --fmt` | L7a |
| formatting, rangeFormatting, onTypeFormatting | L7b |

## 28.6 Editors (`editors/`)

* `vscode/`: `package.json`, `extension.js` (plain JavaScript, `vscode-languageclient`), TextMate grammar,
  language configuration, setting `nash.path`.
* `neovim/`: filetype detection, basic syntax, LSP start in Lua.
* `ned/nash.nims`: `language("nash", LangSpec(...))`, `languageServer("nash", @[nashBin, "--lsp"])`,
  `languageServerMissing` when `nash` is not found. Modelled on the `dart` plugin.

Which requests ned supports is not known here: check in L1 and record it in 28.10. The keyword lists of the three
clients are checked against `nashKeywordList` by a new `check_sync.py` check (L1).

## 28.7 Testing

`python3 tools/run_lsp_tests.py --nash <binary>` (new in L1) starts `nash --lsp`, plays the JSON scenarios in
`tests/lsp/` (source text inside the JSON) and compares the answers. Every round adds scenarios. `run_tests.py`,
`run_repl_tests.py` and `check_sync.py` stay green.

## 28.8 Size and speed (every round)

Report: size in bytes of the release binary (same build command each time, `tools/build_release.sh` if that is the
usual one), and for L0 also `tools/bench_kit/bench.py` against the base, because L0 makes `Expr` and `Stmt` larger.
The assistant raises it when a round adds more than 200 KB, or the binary passes 4.5 MB.

## 28.9 Rounds (one fresh chat each, branch `dev-lsp`)

Always send: `ARCHITECTURE.md`, `docs/COLLABORATION.md`, this file, `interfaces.txt`, `tools.txt`.
A round that does not fit in one chat is split (a, b) with a hand-off note (14.10).

| Round | Contents | Also send | Done when |
|---|---|---|---|
| L0 `lsp-0-positions` | columns and end positions in 04, 06, 07; `col` in `NashCompileError` | 01, 04, 06, 07; current binary size | all tests green unchanged; size and bench reported |
| L1 `lsp-1-server` | RPC, lifecycle, sync, first diagnostic, three clients, test runner | `nash.nim`, 05, 16, 25, `check_sync.py`, the ned `dart` plugin | an error is underlined at the right place in all three editors, including after Thai text |
| L2 `lsp-2-recovery` | several errors, overlay, state reset, message merging | 07, 08, 11, 21, 24c | two independent errors give two diagnostics; memory is stable after 1,000 changes |
| L3 `lsp-3-navigate` | index, hover, definition, outline | 04, 08, 10, 11, 16, 24b, 24c, 24d (new) | works for locals, globals, procs, overloads, types, fields, modules |
| L4 `lsp-4-completion` | completion, signature help | 04, 08, 08b, 09, 10, 16, 19, 24b, 24c, 24d, `run_lsp_tests.py`, `tests/lsp/` | `x.`, `module.`, `import `, named arguments |
| L5 `lsp-5-references` | references, highlight, rename, workspace symbols | 11, 24c, 24d | rename across two files keeps the program valid |
| L6 `lsp-6-extras` | semantic tokens, folding, selection, hints, code actions | 06, 17, 24c, 24d | code actions include adding a missing `import` |
| L7a `lsp-7a-format-core` | formatter, `nash --fmt`, corpus check (28.22) | 06, 07, 25, `nash.nim`, `tests/` | every `tests/**/*.nash` that parses is formatted with 0 refusals; formatting twice equals once |
| L7b `lsp-7b-format-lsp` | the three formatting requests (28.22); needs L7a green | 24b, 24d, 24e, `nash.nim`, `run_lsp_tests.py`, `tests/lsp/` | scenarios for the three requests pass |
| L8 `lsp-8-polish` | gaps, manual, docs, latency | 22, 24b–24e, `check_sync.py` | manual and documents describe the server |

After L1 the server is used daily; bugs found that way go to the next round.

**Keeping it in step later:** a change that adds syntax or a builtin also updates the index hooks, the client keyword
lists and the formatter, with an LSP scenario. Add this to the recipes (section 11) in L8.

## 28.10 Status board and notes

| Round | State | Binary size (bytes) | Notes |
|---|---|---|---|
| L0 | done (rev 204, confirmed rev 205) | 3138336 | 28.12; baseline in 28.13 |
| L1 | tests green (rev 208); works in VSCode and ned (rev 213); Neovim not reported | 3175200 | 28.14 |
| L2 | done (rev 210, confirmed rev 211) | not reported | 28.15, 28.16 |
| L3 | done (rev 212, confirmed rev 213) | 3273592 | 28.17, 28.18 |
| L4 | done (rev 214, confirmed rev 215) | 3347320 | 28.19; editors not reported |
| L5 | done (rev 216, confirmed rev 217) | not reported | 28.20 |
| L6 | done (rev 218, confirmed rev 219) | 3523448 | 28.21 |
| L7a | done (rev 222, confirmed rev 223) | 3552192 | 28.22, 28.23 |
| L7b | done (rev 224, confirmed rev 225) | not reported | 28.24 |
| L8 | done (rev 226, confirmed rev 227) | 3576768 | 28.25, 28.26 |

## 28.12 L0 notes: positions

* `Span` (01) = `sLine, sCol, eLine, eCol: int32`; 1-based, byte columns, exclusive end; `sLine == 0` = unknown.
  It is a field of `Token`, `Expr`, `Stmt`, `TypeNode`, `ParamDecl`; `Stmt.nameSpan` covers the declared name of a proc,
  type or single variable; `NashCompileError.span` replaces the planned `col`. `line` keeps its old meaning and
  error message text is unchanged.
* Spans count real source lines. `line` can differ after a multi-line `r"..."` (the lexer does not count its
  line breaks; not changed here).
* Errors with a span: every LexerError, `expect`, unexpected token, pragma name, `ptr` / `array`. Other parser
  errors have `line` only.
* Template body tokens have no span, so nodes made from them have none; L3 (10) gives them the span of the call.
  Also for 10 / 11: a node replaced by `e[] = other[]` takes `other`'s span, and template defaults re-tokenized from
  `defaultSrc` get positions relative to that text.
* No span: the hidden loop variable of `for (a, b)`. No `nameSpan`: loop variables, object fields, enum members,
  tuple unpacking (find them in `srcTokens` or add them in L3).
* Measured by the assistant (Nim 2.2.16, lexer and parser only, 25,600 generated lines): tokenize 12 -> 26 ms,
  `parseProgram` 33 -> 54 ms, `Token` 40 -> 64 bytes, `Expr` 144 -> 160, `Stmt` 280 -> 312.

## 28.13 Baseline after L0 (maintainer, rev 205)

`nash_latest` with L0 applied: 3138336 bytes. Compare later rounds with these figures, built the same way.
L0 itself has no before / after comparison: the binary before it was a PGO build.

`python3 tools/bench_kit/bench.py --nash <binary> --c` (seconds, max RSS):

| Case | Time | RSS | Case | Time | RSS |
|---|---|---|---|---|---|
| startup | 0.001 | 16MB | str_slice | 0.021 | 17MB |
| loop_math | 0.130 | 16MB | str_while_len | 0.013 | 17MB |
| proc_calls | 0.045 | 16MB | str_for | 0.020 | 17MB |
| seq_ops | 0.118 | 30MB | str_param | 0.086 | 17MB |
| seq_pass | 0.012 | 16MB | str_field | 0.021 | 17MB |
| string_read | 0.019 | 17MB | str_elem | 0.021 | 17MB |
| text_words | 0.059 | 17MB | str_find | 0.022 | 17MB |
| objects | 0.202 | 49MB | str_append | 0.015 | 17MB |
| str_index | 0.020 | 17MB | | | |

## 28.14 L1 notes: server

* 24b: framing, lifecycle, full document sync. 24c: checks a document as `checkScript` does (16). On POSIX fd 1 is
  redirected to stderr and the protocol uses a private copy of it.
* One diagnostic: the first error. An error in an imported file is shown on the `import` line. An error without a
  span (most type errors) marks its whole line.
* `editors/vscode`, `editors/neovim`; keyword lists come from `tools/gen_editor_keywords.py` (check 10 of
  `check_sync.py`). Tests: `tools/run_lsp_tests.py`, `tests/lsp/*.json`.
* `editors/ned/nash.nims`, modelled on ned's `dart` plugin, which names completion, hover, go to definition and
  problems for its server; what else ned asks for is not known. Not run in ned yet.
* Rev 208: `run_tests.py` 643, REPL 34, LSP 7, all passed; `check_sync.py` in sync. Binary 3175200 bytes
  (+36864 over the L0 baseline).
* Editors (rev 213): the server works in VSCode and ned (28.18). Open: Neovim; the underline after Thai text.
  `shellCompletionAllowed` is not set yet (no completion before L4).

## 28.15 L2a notes: recovery

* `parseProgramRecover` (07) resumes at the next line that starts in column 1. A lexer error still ends the
  analysis. `parseProgram` is unchanged.
* 24c checks each top-level statement on its own: one error per statement, so two errors inside one proc show
  one at a time. `defer` at top level puts the statements after it into one `try`, hence one error for them.
* A failed declaration is not declared as `any` (28.4). Instead later `Undeclared identifier` / `Unknown type`
  errors for its name are dropped.
* `srcTokens`, `genericSources`, `templateSources` are cut back before each analysis.
* L2b: overlay for unsaved imports and merging of `didChange` (both touch 24b).

## 28.16 L2b notes: unsaved imports, merging

* `sourceOverlay` (11) holds open documents; a change also re-analyses the open documents that read that file.
  A file that does not exist on disk yet is still `Module not found`.
* 24b analyses when `poll` shows no waiting input (POSIX; elsewhere after every message). stdin is unbuffered.
* Memory: without a collect, RSS went from 5504 to 12304 KB over 1000 changes (rev 209). With `GC_fullCollect`
  after each analysis it stays level (about 4.3 MB over 2000 changes of each kind of document): the growth was
  garbage waiting for the cycle collector. The cost of the collect on a large document is not measured.

## 28.17 L3 notes: navigation

* The index is `var semIndex` (08), not a `TypeChecker` field, so `TcSnapshot` is unchanged. It is nil outside `--lsp`.
* Hooks: `allocVarSlot`, `resolveTypeBase` (08); `bindIdent`, template expansion (10); `checkExpr` (now a wrapper in 11
  around `checkExprRaw`), `checkStmt`, proc / template / import branches (11). Requests are answered by 24d.
* A position is stored only when the source text there is that name, so template expansions record nothing.
* Not covered: names inside template bodies; bodies of generic procs that are never instantiated; `case` object branch
  tags; type names in `except`; the alias of `import m as a` on the import line; `mod.T` in a type position links the
  type name only. Scenarios 10-13.

Rev 213: `run_tests.py` 643, REPL 34, LSP 13, all passed; recovery check 0 failed, RSS level (about 4.4 MB);
`check_sync.py` in sync. Binary 3273592 bytes (+98392 over L1; L2 was not reported).

## 28.18 Editors in practice (rev 213)

* ned asks before a plugin may run programs (permission "shell"): the server, `--check` and F5 all need it. The plugin
  says why with `permission("shell", "runs nash: the language server, --check and F5")`, on one line at top level.
* **Install `plugin.nims` as a regular file, not a symlink** (`~/.config/ned/plugins/nash/plugin.nims`). ned (seen in
  source commit `b7473a0`) loads a symlinked file, but its permission scan walks the folder with `walkDirRec`, which
  does not yield symlinked files: nothing is asked, nash is missing from *Plugins: permissions…*, and the plugin log
  says `refused its language server`.
* Trying a development build without installing it: a symlink named `nash` in a directory of its own, put first on
  PATH for that editor process only; or the plugin setting `plugins.nash.path` (ned), `nash.path` (VSCode).
  On Linux, `readlink /proc/<pid>/exe` of the `nash --lsp` process shows which binary is running.

## 28.19 L4 notes: completion and signature help (rev 214)

* Each completion / signatureHelp request checks a copy of the document with the cursor line replaced (`discard`,
  `if true:`, `else:`, or `import M` for `from M import`), so half-typed code does not matter. Cost: one analysis per
  request. 24c hands the checker over through `lspWantTc` / `lspTcOut`; `completionItem/resolve` needs no analysis.
* General names come from `getCompletions` (19); `shellCompletionAllowed` is now false in the server.
* Locals are gone after a check: they come from the semantic index and are scoped by indentation (`lspVisible`).
* Member completion follows `a.b`, `f(x).`, `xs[0].` and `"text".`; a builtin call in the chain gives nothing.
* Gaps: the body of a generic proc is not checked without an instance, so its locals are missing; `result` is not
  offered as a local; a multi-line string around the cursor is not detected; templates have no signature help.

## 28.20 L5 notes: references, rename, workspace symbols, call hierarchy (rev 216)

* `initialize` (24b) records workspace root directories from `workspaceFolders`, `rootUri` or `rootPath` (fallback:
  `getCurrentDir()`). Cross-file operations walk `.nash` files under those roots (`globList`, skipping hidden and
  symlinked directories) and combine them with open documents (`srv.docs` / `sourceOverlay`).
* `SemIndex` (08) now records `SemRef`s for every file checked in an analysis (`file`, `isWrite`, `inProc`), while
  `lspRefAt` and `documentHighlight` filter to `index.file`. Speculative overload and template probes (10) temporarily
  suspend `semIndex` so failed candidates never pollute references, and `instantiateGenericProc` suspends it so an
  instantiated copy does not overwrite the generic template's declaration.
* Cross-file symbol identity matches by canonical declaration `(file, span)` (`LspSymId`) because global slot numbers
  differ across independent `TypeChecker` runs.
* Supported requests: `textDocument/documentHighlight` (Read=2, Write=3 for declarations, assignment targets, `mitems`
  containers and `var` call arguments), `textDocument/references` (`includeDeclaration`), `textDocument/prepareRename`
  and `textDocument/rename` (rejects builtins, modules, tuple fields, keywords and invalid identifiers),
  `workspace/symbol` (case-insensitive subsequence match without type-checking unopened files), and
  `textDocument/prepareCallHierarchy` / `callHierarchy/incomingCalls` / `callHierarchy/outgoingCalls`.
* Gaps: uninstantiated generic bodies and template bodies have no semantic references; top-level calls outside any proc
  have no caller item in `incomingCalls`; renaming a module file itself is not supported. Scenarios 16-18
  (`lsp-5b-subst-keys` also updated `tools/run_lsp_tests.py` to substitute `${DIR}` in dict keys for `WorkspaceEdit`).

Rev 217: `run_tests.py` 643, REPL 34, LSP 18, all passed; `check_lsp_recovery.py` 0 failed, RSS level (~4.6 MB);
`check_sync.py` in sync (49 / 384 / 390).

## 28.21 L6 notes: extras (rev 218)

* Requests: `semanticTokens/full` and `/range` (names only, from the semantic index), `foldingRange` and
  `selectionRange` (from the text, so they work on a file with errors), `inlayHint` (inferred types of `var` / `let` /
  `const`; parameter names before literal arguments), `codeAction` (quick fix that adds a missing `import`).
* The code action reads the diagnostics the client sends back: `add 'import X'` for a native module, else an
  `Undeclared identifier` / `Unknown type` name is looked up among the modules under the workspace roots (parsed,
  not checked; export rule of `*` applied).
* Gaps: no tokens or hints inside template bodies or uninstantiated generics; no hints for builtins, templates,
  loop variables or tuple unpacking; an error from a method call of an unimported proc may have another message and
  then gets no quick fix; re-exported names are not followed. Scenarios 19-23.

Rev 219 (maintainer, rev 218 built): `run_tests.py` 643, REPL 34, LSP 23, all passed; `check_lsp_recovery.py` 0 failed,
RSS level (~4.4 MB); `check_sync.py` in sync (49 / 384 / 390). Binary 3523448 bytes (+176128 over L4; L5 was not
reported). The L6 requests have not been reported as tried in an editor.

Rev 219 also fixes a nil `semIndex` in `lspSymbols` for files that are parsed but not checked (`workspace/symbol`,
call hierarchy); scenarios 24-25.

Rev 220 (maintainer): scenarios 24-25 against the rev 218 binary ended in SIGSEGV; with rev 219 built: `run_tests.py`
643, REPL 34, LSP 25, all passed; recovery check 0 failed, RSS level (~4.3 MB); `check_sync.py` in sync (49 / 384 /
390). Binary 3523448 bytes (unchanged).

## 28.22 L7 work protocol (two rounds, one fresh chat each)

L7b starts only after L7a is reported green. Each chat follows `docs/COLLABORATION.md` (0 and 14) and this section.

**Every L7 round**

* Start: state branch and base hash (R10); read 28.4, 28.11 and this section; if the sources disagree with them,
  stop and ask.
* Send: `ARCHITECTURE.md`, `docs/COLLABORATION.md`, `docs/STATUS.md`, `docs/HISTORY.md`, this file, a fresh
  `interfaces.txt`, `tools.txt`, plus the files of the round (28.9).
* Deliver: `tools/patch_<round id>.py` (code, tests, docs) and the hand-off note of 14.5. Say what was not built or
  run.
* Close: after the maintainer's green report, a docs-only patch records the results and binary size (28.10,
  `docs/STATUS.md`, `docs/HISTORY.md`, revision line).
* If one chat is not enough, stop at a state that builds and write the hand-off note (14.10).
* Run: `run_tests.py`, `run_repl_tests.py`, `run_lsp_tests.py` (25 scenarios at the start of L7a),
  `check_lsp_recovery.py`, `check_sync.py`.

**L7a `lsp-7a-format-core`**

In scope: `src/24e_format.nim` (new) with one entry point, text in, text or a reason for refusal out; a lexer option
that keeps comments (off by default, so the interpreter is unchanged); `nash --fmt` (25); the include in `nash.nim`;
`tools/check_fmt.py`; tests.
Out of scope: anything in 24b / 24d, line wrapping, reordering of code.

Rules of the formatter are in 28.4 (2 spaces, spacing, blank lines, the author's line breaks stay). Facts of the lexer
(06) that the design has to respect:

* Copy each token's SOURCE TEXT through its `span`; never print `lexeme`. String lexemes are decoded, hex literals
  become decimal, `_` is dropped from numbers.
* Some spellings become several tokens with one shared span (`255'u8`, `re"..."`, `f"..."` raw calls): emit that
  text once. `;` lexes like a line break and must stay `;`.
* Spacing can change the meaning: `spBefore` drives command-call syntax. Read every use of `spBefore` in 07 first.
* Inside statement-list parentheses a soft newline's lexeme holds a column; the token comparison must allow for that.
* Never re-indent the inside of a multi-line string.

Safety check: the output must lex to the same tokens (layout aside, `spBefore` kept wherever 07 reads it) with the
same comments, else the input is returned unchanged with the reason.

Done when: `check_fmt.py --nash <binary>` formats copies of every `tests/**/*.nash` that parses with **0 refusals**
(a formatter that refuses everything must not pass) and a second run changes nothing; hand-written input / expected
pairs cover each rule, comments, multi-line strings, command calls and `;`; the other test tools stay green.

**L7b `lsp-7b-format-lsp`**

In scope: `textDocument/formatting`, `rangeFormatting`, `onTypeFormatting` (trigger: line break) and their
capabilities in 24b; handlers in 24d calling the L7a entry point (24e is included after 24d, so it needs a forward
declaration or an earlier include).
Out of scope: changes to formatting rules; a formatter bug found here gets its own L7a fix with a test.

Behaviour: indentation is 2 spaces whatever `tabSize` says; positions use the negotiated encoding; a document that
cannot be formatted gives an empty edit list, not an error; range formatting changes only the lines in the range;
on-type formatting changes only the line just finished and the indentation of the new one.

Done when: scenarios from `tests/lsp/26_*.json` on cover the three requests, Thai text, CRLF, a file with a syntax
error and an already formatted file; all test tools green; editors reported or listed as not tried.

## 28.23 L7a notes: formatter core (rev 222)

* Entry point: `nfmFormat(src, file)` in 24e returns `ok`, `text` (the input when refused) and `reason`.
* No lexer option (differs from 28.22): comments are read from the text between token spans, so 06 is unchanged.
* Indentation is 2 spaces for blocks, also inside statement-list parentheses. Continuation lines inside other brackets
  keep their offset from the statement's first line; a `.name` line gets one level.
* At most one blank line in a row, none at the start or end; CRLF files stay CRLF.
* Kept as the author wrote it: spacing after a name before a possible argument or `(`, around `..` / `..<` and binary
  `^` `@` `$`, inside `import` lines, and before a trailing comment (at least one space).
* Tests: `python3 tools/check_fmt.py --nash <binary>` (pairs in `tests/fmt/`, then a copy of `tests/`).
* Answers to 28.11 questions 2, 4, 5 are the defaults.

Rev 223 (maintainer, rev 222 built): `run_tests.py` 643, REPL 34, LSP 25, all passed; `check_lsp_recovery.py` 0 failed,
RSS level (~4.6 MB); `check_sync.py` in sync (49 / 384 / 390); `check_fmt.py` OK (7 pairs; 745 corpus files, 736
formatted of which 7 changed, 9 refused because they do not parse). Binary 3552192 bytes (+28744 over L6).

## 28.24 L7b notes: formatting requests (rev 224)

* `textDocument/formatting`, `rangeFormatting`, `onTypeFormatting` (trigger `\n`); handlers at the end of 24d. 24e is
  included before 24b. `tabSize` / `insertSpaces` are ignored.
* Edits replace or delete whole lines and keep their line ends. A document that `nfmFormat` refuses, or that is not
  open, gives `[]`. `nfmFormat` only lexes, so a file with a parse error that lexes is still formatted.
* Range and on-type formatting check the partial result with `nfmDifference`. If the new indentation of some lines of a
  block would change the tokens (a 4-space file), those lines keep their indentation and only their spacing changes.
  Formatting the whole document or a whole block converts it to 2 spaces.
* On-type: the finished line (both halves when Enter splits a line), then the indentation of an empty new line: one
  level deeper after `:`, `=`, `=>`, `enum`, `object`, `do`, a section word or an open bracket; else the level of the
  line before, or the earlier block the editor went back to. Blank lines are never removed while typing.
* Scenarios 26-30. Editors: not tried (VSCode needs `editor.formatOnType` for on-type formatting).

Rev 225 (maintainer, rev 224 built): `run_tests.py` 643, REPL 34, LSP 30, all passed; `check_lsp_recovery.py` 0 failed,
RSS level (~4.3 MB); `check_sync.py` in sync (49 / 384 / 390); `check_fmt.py` OK (7 pairs; 745 corpus files, 736
formatted of which 7 changed, 9 refused because they do not parse). Binary size not reported.

## 28.25 L8 notes: polish (rev 226)

* Gaps closed: completion offers `result` inside a `proc` / `func` that returns a value; no completion inside a
  triple-quoted string.
* Manual: section 14 and the command line lines in 22. Recipe for new syntax and builtins in section 11.
* Latency: `python3 tools/bench_lsp.py --nash <binary>` measures it. No figures yet, and no optimisation made.
* Tests: `python3 tools/check_lsp_polish.py --nash <binary>` (not part of `tests/lsp/`).
* Still open: templates have no signature help; bodies of templates and uninstantiated generics are not indexed; a
  one-line `proc f(): int = res` does not offer `result`; editors not tried for L4, L6 and L7b features.

## 28.26 L8 results (rev 227)

`run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 30 passed, 0 failed; `check_lsp_recovery.py` 0 failed; `check_fmt.py` OK; `check_lsp_polish.py` 9 cases, 0 failed; binary 3576768 bytes.

`bench_lsp.py`, median ms:

| Case | 303 lines | 1203 lines | 4803 lines |
|---|---|---|---|
| change -> diagnostics | 1.5 | 12.8 | 177.7 |
| change + completion | 3.0 | 26.2 | 373.2 |
| completion | 1.6 | 13.1 | 193.4 |
| hover | 0.1 | 0.1 | 0.3 |
| semanticTokens/full | 0.3 | 0.8 | 4.0 |
| formatting | 0.5 | 1.9 | 8.2 |

* Analysis grows faster than the file: 4 times the lines take about 14 times as long. Cause not profiled.
* A change followed at once by completion costs two analyses.
* Open: Neovim not reported; underline after Thai text not reported; L4, L6 and L7b features not reported as tried in
  an editor.

## 28.11 Questions for the maintainer (unanswered = default)

1. Windows? (default: build and test on the current system first; keep POSIX-only code behind `when defined(posix)`)
2. Formatter line wrapping? (default: none, line breaks are the author's)
3. Diagnostics while typing or on save? (default: while typing, from L1)
4. `nash --fmt <files>`: rewrite in place or print? (default: rewrite in place; `-` reads stdin and prints)
5. A way to only check formatting? (default: `nash --fmt-check`, exit 1 if a file would change; `--check` is taken)
