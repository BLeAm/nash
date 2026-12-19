#!/usr/bin/env python3
"""
Roadmap 25, round T6 follow-up 2: `tmpl-6c-keywords-confirm`. Run from the repository root:
    python3 tools/patch_tmpl-6c-keywords-confirm.py --dry-run     then without the flag.

1. Closes the gap that check 9 of tools/check_sync.py printed as a note: func, iterator, yield, converter, shl, shr, ashr, xor
   join NashKeywords (src/16_runner_docs.nim) and are now ENFORCED by check 9 (REPL_KEYWORDS_REQUIRED). `true` / `false` stay
   out: the highlighter (17) treats them as literals on their own. Effect: these words are coloured as keywords and Tab offers them.
2. Test n596c (REPL transcript): `:complete` offers yield and ashr.
3. Docs: records the green run of rev 151 (536 tests, 27 REPL tests, check_sync in sync) and this change.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-6c-keywords-confirm",
          title="T6 follow-up 2: NashKeywords gets func/iterator/yield/converter/shl/shr/ashr/xor, check 9 enforces them, n596c, docs",
          requires=["tmpl-6b-fix-n596-manual"])

p.edit("src/16_runner_docs.nim", "16: the lexer words that NashKeywords lacked",
'''"and", "or", "not", "div", "mod", "fromJson", "from", "include", "export", "template"
  ]''',
'''"and", "or", "not", "div", "mod", "fromJson", "from", "include", "export", "template",
    "func", "iterator", "yield", "converter", "shl", "shr", "ashr", "xor"
  ]''')

p.edit("tools/check_sync.py", "check_sync: check 9 enforces every lexer word except true / false",
'''# Words that must be in NashKeywords (16) so that the highlighter and Tab know them. "Every lexer word" would fail today (func,
# iterator, yield ... are lexed but not listed), so only this set is enforced; the rest of the gap is printed as a note.
REPL_KEYWORDS_REQUIRED = {"template"}''',
'''# Words that must be in NashKeywords (16) so that the highlighter and Tab know them: every lexer word except `true` / `false`,
# which the highlighter (17) colours as literals on its own. Any other lexer word that the list lacks is a problem.
REPL_KEYWORDS_REQUIRED = {"template", "func", "iterator", "yield", "converter", "shl", "shr", "ashr", "xor"}''')

p.new_file("tests/repl/n596c_tmpl_repl_keywords.repl", "n596c: Tab offers the lexer words that NashKeywords gained",
'''echo "== keywords"
:complete "yie"
:complete "ash"
echo "== end"
''')
p.new_file("tests/repl/n596c_tmpl_repl_keywords.expected", "n596c expected",
'''~== keywords
~yield
~ashr
~== end
''')

p.edit("ARCHITECTURE.md", "docs: revision 152",
'''**Revision 151** (2026-12-20).''',
'''**Revision 152** (2026-12-20).''')

p.edit("docs/HISTORY.md", "docs: history entry rev 152",
'''and the REPL test n596 quotes its last `:complete` argument. No source change.''',
'''and the REPL test n596 quotes its last `:complete` argument. No source change.
* **Rev 152** (2026-12-20), `tmpl-6c-keywords-confirm` (follow-up 2 of T6): rev 151 confirmed green by the maintainer (536 passed, 0 failed, 0 skipped; 27 REPL tests, 0 failed; check_sync in sync: 49 lexer words, 384 builtins typed, 390 documented rows). `func`, `iterator`, `yield`, `converter`, `shl`, `shr`, `ashr`, `xor` are added to `NashKeywords` (16), so the highlighter colours them as keywords and Tab offers them; check 9 of `tools/check_sync.py` now enforces every lexer word except `true` / `false` (literals, coloured by 17 on their own). Test n596c.''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.7: T6 done",
'''first run: 536 passed, 0 failed, 0 skipped, REPL 26 of 27 ok; fixed at rev 151 (`tmpl-6b-fix-n596-manual`: manual line width, n596); run of rev 151 pending''',
'''done, green (rev 150, fixed at rev 151 by `tmpl-6b-fix-n596-manual`, confirmed rev 152): 536 passed, 0 failed, 0 skipped; 27 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows); rev 152 (`tmpl-6c-keywords-confirm`: NashKeywords gap closed, n596c) run pending''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.9: keyword gap closed",
'''(the private `hid` is not listed), `visibleTemplates` works with `curModule` set, `?name` lists overloads in declaration order, a failed expansion rolls back.''',
'''(the private `hid` is not listed), `visibleTemplates` works with `curModule` set, `?name` lists overloads in declaration order, a failed expansion rolls back. (4) Checked in the sources by the maintainer's grep: `fromImportNames` (19) and `printModulesTable` (21) both call `moduleMemberNames`, so `from M import <Tab>` and the export count of `:modules` include the exported templates. (5) Rev 152: the 10 lexer words of the note were looked at: `true` / `false` are literals that 17 colours on its own and stay out; the other eight (`func`, `iterator`, `yield`, `converter`, `shl`, `shr`, `ashr`, `xor`) were added to `NashKeywords` and check 9 enforces them now (supersedes note (6) of the T6 entry: it enforces more than `template`). Visible effect: they are coloured as keywords and Tab offers them (n596c). Still by hand only: the colour of `{. .}` and of a template name, the `Docstring:` line of a template, and typing `twice:` + an indented block in an interactive REPL.''')

p.edit("docs/DECISIONS.md", "docs 17: the keyword gap is closed",
'''| the other lexer words that the REPL list lacks stay a printed note until a task closes the gap |''',
'''| the other lexer words that the REPL list lacks stay a printed note until a task closes the gap (closed in rev 152: `func`, `iterator`, `yield`, `converter`, `shl`, `shr`, `ashr`, `xor` are in `NashKeywords` and check 9 enforces them; `true` / `false` stay out, 17 colours them as literals) |''')

p.edit("docs/LIMITATIONS.md", "docs 15: check 9 enforces more",
'''and `tools/check_sync.py` enforces only `template` in `NashKeywords` (other lexer words such as `func` and `iterator` are missing there; a note lists them).''',
'''and `tools/check_sync.py` check 9 keeps every lexer word except `true` / `false` in `NashKeywords`.''')

p.edit("docs/TESTING.md", "docs 12: n596c",
'''would start a multi-line input in a piped REPL)''',
'''would start a multi-line input in a piped REPL), n596c `:complete` offers `yield` and `ashr` (words that `NashKeywords` gained in rev 152)''')

p.edit("docs/STATUS.md", "docs: work board, T6 confirmed",
'''confirmed green at rev 149: 536 tests, 20 REPL tests); T6 `tmpl-6-repl-manual` delivered (rev 150, REPL / manual / check_sync / docs, tests n595-n599 in `tests/repl/`, not yet run); state per round: 25.7 |''',
'''confirmed green at rev 151: 536 tests, 27 REPL tests; check_sync in sync: 49 lexer words, 384 builtins typed, 390 documented rows); T6 `tmpl-6-repl-manual` done (rev 150, fixed at rev 151, REPL / manual / check_sync / docs, tests n595-n599 in `tests/repl/`); rev 152 `tmpl-6c-keywords-confirm` (NashKeywords gap, n596c) not yet run; state per round: 25.7 |''')

p.run()
