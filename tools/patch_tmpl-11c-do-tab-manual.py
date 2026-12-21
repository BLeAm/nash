#!/usr/bin/env python3
"""
Follow-up of round T11 (roadmap 25): Tab offers the contextual word `do` after a call (src/19), and the manual (src/22) describes `do:`.
Apply from the repository root:  python3 tools/patch_tmpl-11c-do-tab-manual.py --dry-run   then without the flag.
Afterwards run `python3 tools/check_sync.py` (check 6: manual lines <= 78 columns) and the two test runners.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-11c-do-tab-manual",
          title="Tab offers `do` after a call; the manual describes `do:`",
          requires=["tmpl-11b-do-highlight"])

p.edit('src/19_completion.nim', 'Tab: offer `do` after something that can end a call',
'''  var matches: seq[string]
  for item in pool:
    if item.startsWith(wordPrefix) and item notin matches:
''',
'''  # Section 25, T11 (D18): `do` is a contextual word (not in NashKeywords), so it is offered only where it can start a trailing block:
  # after something that can end a call (`f(x) d<Tab>`, `f x d<Tab>`, `twice d<Tab>`), never at the start of a line.
  let beforeWord = line[0 ..< tokStart].strip(leading = false, trailing = true)
  if beforeWord.len > 0 and beforeWord[^1] in {'a'..'z', 'A'..'Z', '0'..'9', '_', ')', ']', '"'}:
    pool.add("do")

  var matches: seq[string]
  for item in pool:
    if item.startsWith(wordPrefix) and item notin matches:
''')

p.edit('src/22_pager_manual.nim', 'manual: the do: spelling in the example',
'''twice: echo "hi"                              # block argument (`:` form)
''',
'''twice: echo "hi"                              # block argument (`:` form)
twice do: echo "hi"                           # the same with `do:`
''')

p.edit('src/22_pager_manual.nim', 'manual: calls paragraph',
'''  parameter receives (statement position only, no `do:`).
''',
'''  parameter receives (statement position only). `do:` is the same block
  spelled the Nim way: `t(a) do:`, `t a do:`, `x.t do:`, `t do:`. No
  parameters follow `do` (`do (a, b):` is an error); `do` is an ordinary
  name everywhere else.
''')

p.edit('src/22_pager_manual.nim', 'manual: Tab line',
'''  template <Tab>    the template names (to redefine or overload one)
''',
'''  template <Tab>    the template names (to redefine or overload one)
  f(x) d<Tab>       `do` after a call (the block marker of `f(x) do:`)
''')

p.edit('src/22_pager_manual.nim', 'manual: limits',
'''  parsed in statement position only (not in `let x = t:`). Free names of a
''',
'''  parsed in statement position only (not in `let x = t:` or `let x = t do:`),
  once per call (no `do (a, b):`, no `t x, do:`). Free names of a
''')

p.edit('docs/LIMITATIONS.md', 'LIMITATIONS: Tab',
'''the REPL highlights it only right before `:`, rev 164; Tab does not offer it)''',
'''the REPL highlights it only right before `:` (rev 164) and Tab offers it only after something that can end a call (rev 165))''')

p.edit('docs/DECISIONS.md', 'DECISIONS D18: Tab',
'''and Tab does not offer it;''',
'''and Tab offers it only after something that can end a call (rev 165, 19);''')

p.edit('docs/roadmaps/25-templates.md', '25.9: T11 manual and Tab note',
'''* **T11 follow-up (rev 164, `tmpl-11b-do-highlight`; NOT yet run).**''',
'''* **T11 follow-up 2 (rev 165, `tmpl-11c-do-tab-manual`; NOT yet run).** 19: step 4 of `getCompletions` adds `do` to the pool when the text before the word (trailing spaces cut) is not empty and ends with a letter, digit, `_`, `)`, `]` or `"`, so `twice d<Tab>`, `f(x) d<Tab>` and `f x d<Tab>` offer it and a line that starts with `d<Tab>` does not; the check is a heuristic (it also offers `do` after `let`, `var` and similar, where it is only a legal variable name). `NashKeywords` stays unchanged. 22: the Templates part has the `do:` spelling (one example line and the Calls paragraph), the Tab list a `f(x) d<Tab>` row, the limits of section 13 name `let x = t do:`, `do (a, b):` and `t x, do:`. No test: the format of the `:complete` output and a `.repl` example were not in the pack, so a REPL transcript (for example n649b) is left until `tests/repl/n596c*` is sent; run `:complete "twice d"` by hand. Check 6 of `check_sync.py` (78 columns) must be run.
* **T11 follow-up (rev 164, `tmpl-11b-do-highlight`; NOT yet run).**''')

p.edit('docs/HISTORY.md', 'HISTORY: rev 165',
'''(19) still open (files not in the pack).''',
'''(19) still open (files not in the pack).
* **Rev 165** (2026-12-21), `tmpl-11c-do-tab-manual` (roadmap 25, follow-up of round T11; NOT yet run by the maintainer, nothing compiled in the session): Tab (19) offers `do` after something that can end a call; the manual (22) describes the `do:` spelling (Templates part, Tab list, limits). `NashKeywords`, the lexer, the parser and `check_sync.py` are unchanged. Docs: 25.9, DECISIONS (D18 row), LIMITATIONS. No REPL transcript yet (see 25.9).''')

p.run()
