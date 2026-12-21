#!/usr/bin/env python3
"""
Roadmap 25, round T6 follow-up: `tmpl-6b-fix-n596-manual`. Run from the repository root:
    python3 tools/patch_tmpl-6b-fix-n596-manual.py --dry-run     then without the flag.

Two fixes after the first run of T6 (536 passed; REPL 26 of 27 ok):
  1. tools/check_sync.py check 6: the manual line `let tmp = x   # hygienic: ...` was 83 columns (limit 78).
  2. tests/repl/n596_tmpl_repl_complete: the last `:complete` line had an open `{` (`{.di`), so the piped REPL took it
     as the start of a multi-line input, joined the next line to it and ran `:complete ...` as Nash code
     (ParseError ':'). The argument is now quoted, the documented form of `:complete` (ARCHITECTURE.md 13). No source change.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-6b-fix-n596-manual",
          title="T6 follow-up: manual line width (check 6), n596 quotes the :complete argument, docs",
          requires=["tmpl-6-repl-manual"])

# ----------------------------------------------------------------------------------------------------------------------
# 1. manual: the comment of `let tmp = x` made the line 83 columns; the new one gives 74
# ----------------------------------------------------------------------------------------------------------------------
p.edit("src/22_pager_manual.nim", "22: shorter comment, the line fits 78 columns",
'''# hygienic: the caller never sees tmp''',
'''# hygienic: tmp stays hidden''')

# ----------------------------------------------------------------------------------------------------------------------
# 2. n596: quote the argument so that the open `{` does not start a multi-line input
# ----------------------------------------------------------------------------------------------------------------------
p.edit("tests/repl/n596_tmpl_repl_complete.repl", "n596: quoted :complete argument with an open {.",
''':complete template tag(x: untyped) {.di
''',
''':complete "template tag(x: untyped) {.di"
''')

# ----------------------------------------------------------------------------------------------------------------------
# docs
# ----------------------------------------------------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "docs: revision 151",
'''**Revision 150** (2026-12-20).''',
'''**Revision 151** (2026-12-20).''')

p.edit("docs/HISTORY.md", "docs: history entry rev 151",
'''Tests n595-n599 (REPL transcripts, 7 files). No language, checker or VM change.''',
'''Tests n595-n599 (REPL transcripts, 7 files). No language, checker or VM change.
* **Rev 151** (2026-12-20), `tmpl-6b-fix-n596-manual` (follow-up of T6): the first run of T6 gave 536 passed, 0 failed, REPL 26 of 27 ok. Fixed: the manual line `let tmp = x ...` was 83 columns (check 6 of `tools/check_sync.py`, limit 78), and the REPL test n596 quotes its last `:complete` argument. No source change.''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.7: T6 row after the first run",
'''delivered (rev 150, base `f0176d3` + T1..T5); NOT yet run by the maintainer''',
'''delivered (rev 150, base `f0176d3` + T1..T5); first run: 536 passed, 0 failed, 0 skipped, REPL 26 of 27 ok; fixed at rev 151 (`tmpl-6b-fix-n596-manual`: manual line width, n596); run of rev 151 pending''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.9: T6 first run",
'''and compares `NashPragmaNames` with `supportedPragmas` of 07 when that constant is found.''',
'''and compares `NashPragmaNames` with `supportedPragmas` of 07 when that constant is found.
* **T6 first run (maintainer) and rev 151.** 536 passed, 0 failed; check_sync printed one problem and one note; REPL tests 26 of 27 ok. (1) Check 6: the line `let tmp = x ... # hygienic: ...` of the Templates part of the manual was 83 columns; the comment is shorter now. Check 9 found `supportedPragmas` (no "not found" note) and printed the note `10 lexer words are not in NashKeywords`: ashr, converter, false, func, iterator, shl, shr, true, xor, yield (not enforced, see D-row of rev 150 in docs/DECISIONS.md). (2) n596 failed only in the test: a line that starts with `:` but has an open bracket (`{.di`) is taken by the piped REPL as the start of a multi-line input, so the next line was joined to it and the whole text ran as Nash code (`ParseError: Unexpected token ':'`, and `== end` never printed). The first two `:complete` lines had already worked (`gr` offers greet and grumble, `template gre` offers greet from column 9). The test now quotes the argument, the documented form of `:complete`. (3) The assumptions of note (2) of the T6 entry are confirmed by n595, n595b, n596b, n597, n598 and n599: `ModuleInfo.templates` holds only the exported templates (the private `hid` is not listed), `visibleTemplates` works with `curModule` set, `?name` lists overloads in declaration order, a failed expansion rolls back.''')

p.edit("docs/TESTING.md", "docs 12: n596 quotes its argument",
'''n596 `:complete` (identifier pool, after `template `, after `{.`)''',
'''n596 `:complete` (identifier pool, after `template `, after `{.`; the last argument is quoted because an open `{` would start a multi-line input in a piped REPL)''')

p.run()
