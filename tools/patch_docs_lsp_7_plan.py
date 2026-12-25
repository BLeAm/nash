#!/usr/bin/env python3
"""docs only. base: ec16d05 with lsp-6-extras, lsp-6b-symbols-nil, docs-lsp-6-close applied"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-lsp-7-plan", title="split L7 into L7a and L7b")

p.edit('docs/roadmaps/28-lsp.md', 'features table',
r'''| formatting, rangeFormatting, onTypeFormatting, `nash --fmt` | L7 |
''',
r'''| formatter core, `nash --fmt` | L7a |
| formatting, rangeFormatting, onTypeFormatting | L7b |
''')

p.edit('docs/roadmaps/28-lsp.md', 'rounds heading',
r'''## 28.9 Rounds (one fresh chat each, branch `feat/lsp`)''',
r'''## 28.9 Rounds (one fresh chat each, branch `dev-lsp`)''')

p.edit('docs/roadmaps/28-lsp.md', 'rounds table',
r'''| L7 `lsp-7-format` | formatter and requests (likely L7a, L7b) | 06, 07, 24d, 25 | every `tests/**/*.nash` that parses passes the safety and twice-equals-once checks |
''',
r'''| L7a `lsp-7a-format-core` | formatter, `nash --fmt`, corpus check (28.22) | 06, 07, 25, `nash.nim`, `tests/` | every `tests/**/*.nash` that parses is formatted with 0 refusals; formatting twice equals once |
| L7b `lsp-7b-format-lsp` | the three formatting requests (28.22); needs L7a green | 24b, 24d, 24e, `nash.nim`, `run_lsp_tests.py`, `tests/lsp/` | scenarios for the three requests pass |
''')

p.edit('docs/roadmaps/28-lsp.md', 'status board',
r'''| L7 – L8 | not started | | |
''',
r'''| L7a | not started | | 28.22 |
| L7b | not started (after L7a is green) | | 28.22 |
| L8 | not started | | |
''')

p.edit('docs/roadmaps/28-lsp.md', 'L7 protocol',
r'''## 28.11 Questions for the maintainer''',
r'''## 28.22 L7 work protocol (two rounds, one fresh chat each)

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

## 28.11 Questions for the maintainer''')

p.edit('docs/roadmaps/28-lsp.md', 'open questions',
r'''3. Diagnostics while typing or on save? (default: while typing, from L1)
''',
r'''3. Diagnostics while typing or on save? (default: while typing, from L1)
4. `nash --fmt <files>`: rewrite in place or print? (default: rewrite in place; `-` reads stdin and prints)
5. A way to only check formatting? (default: `nash --fmt-check`, exit 1 if a file would change; `--check` is taken)
''')

p.edit('docs/STATUS.md', 'work board',
r'''L7–L8 open''',
r'''L7a, L7b, L8 open (L7 protocol: 28.22)''')

p.edit('ARCHITECTURE.md', 'revision',
r'''**Revision 220** (2026-12-25).''',
r'''**Revision 221** (2026-12-25).''')

p.edit('docs/HISTORY.md', 'history',
r'''  34 REPL tests, 25 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync; binary 3523448 bytes.
''',
r'''  34 REPL tests, 25 LSP scenarios, `check_lsp_recovery.py` 0 failed, `check_sync.py` in sync; binary 3523448 bytes.
- **Rev 221** (2026-12-25) `docs-lsp-7-plan` (docs only): L7 split into L7a (formatter, `nash --fmt`) and L7b (LSP
  requests), with a work protocol (28.22).
''')

p.run()
