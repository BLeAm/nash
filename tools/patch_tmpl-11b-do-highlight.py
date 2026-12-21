#!/usr/bin/env python3
"""
Follow-up of round T11 (roadmap 25): the REPL highlighter colours the contextual word `do` right before `:` (src/17 only, one edit).
Apply from the repository root:  python3 tools/patch_tmpl-11b-do-highlight.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-11b-do-highlight",
          title="highlight `do` before `:` (contextual word of D18)",
          requires=["docs-t11-confirm"])

p.edit('src/17_repl_highlight.nim', 'highlighter: `do` in keyword colour right before `:`',
'''      if word in NashKeywords:
        result.add(CBold & CBlue & word & CReset)
''',
'''      var doMarker = false
      if word == "do":
        # Section 25, T11 (D18): `do` is a contextual word, so it gets the keyword colour only right before `:` (the block marker of
        # `f(x) do:`); anywhere else it is an ordinary name.
        var j = i
        while j < line.len and line[j] == ' ': inc j
        doMarker = j < line.len and line[j] == ':'
      if word in NashKeywords or doMarker:
        result.add(CBold & CBlue & word & CReset)
''')

p.edit('docs/LIMITATIONS.md', 'LIMITATIONS: highlight',
'''(it is not highlighted or offered by Tab)''',
'''(the REPL highlights it only right before `:`, rev 164; Tab does not offer it)''')

p.edit('docs/DECISIONS.md', 'DECISIONS D18: highlight',
'''`do` is not highlighted and Tab does not offer it;''',
'''`do` is highlighted only right before `:` (rev 164, 17) and Tab does not offer it;''')

p.edit('docs/roadmaps/25-templates.md', '25.9: T11 follow-up note',
'''* **T11 (rev 162, `tmpl-11-do-block`;''',
'''* **T11 follow-up (rev 164, `tmpl-11b-do-highlight`; NOT yet run).** 17 only (one edit in the identifier branch of the highlighter): the word `do` gets the keyword colour when only spaces and then `:` follow it on the line (`f(x) do:`, `twice do: echo 1`), and stays a plain name otherwise (`let do = 5`, `do + 1`). A `{do: 1}` table key is coloured too (the line is scanned, not parsed). `NashKeywords` (16) is NOT changed, so `check_sync.py` check 9 and the Tab pool (19) are unaffected: Tab still does not offer `do` (offering a contextual word for every prefix `d` would suggest it where it is not valid; if wanted, 19 must be sent). The ANSI colours are not covered by `tools/run_repl_tests.py` (the runner strips them): check by hand in an interactive REPL. The manual (22) is still open: send `src/22_pager_manual.nim` (the Templates part of section 6 and the limits of section 13; 78 columns, check 6).
* **T11 (rev 162, `tmpl-11-do-block`;''')

p.edit('docs/HISTORY.md', 'HISTORY: rev 164',
'''r offered by Tab (contextual word, D18).''',
'''r offered by Tab (contextual word, D18).
* **Rev 164** (2026-12-21), `tmpl-11b-do-highlight` (roadmap 25, follow-up of round T11; NOT yet run by the maintainer, nothing compiled in the session): the REPL highlighter (17) colours `do` as a keyword when only spaces and `:` follow it on the line; `NashKeywords` (16), the lexer, the parser and `check_sync.py` are unchanged. Docs: 25.9, DECISIONS (D18 row), LIMITATIONS. Manual (22) and Tab (19) still open (files not in the pack).''')

p.run()
