#!/usr/bin/env python3
"""
Docs patch: ARCHITECTURE.md revision 70. Bumps the Revision line, adds the history entry (pager search, inline if / elif,
command-call conditions, unnamed tuple types, line numbers in {expr}, insert docs, tests n344-n350) and updates the three
places that described what changed (TypeNode, command-call positions, the decision-table row).
Run from the repository root:  python3 tools/patch_docs_rev70.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-rev70",
          title="ARCHITECTURE.md rev 70",
          requires=[])

p.edit("ARCHITECTURE.md", 'header: revision 70',
r"""**Revision 69** (2026-12-05).""",
r"""**Revision 70** (2026-12-06).""")

p.edit("ARCHITECTURE.md", 'history entry rev 70 (inserted before the Audience line)',
r"""> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
""",
r"""rev 70 = `pager-search-parser-fixes`: `:full_help` pager search (`/text`, `?text`, `n`, `N`, Esc clears; `pgStripAnsi`, `pgHighlight`, `pgJump`, `pgReadPattern`, 22); inline `if` expression with an `elif` chain and with `elif` / `else:` on the following lines, at the same indentation or indented (`skipToElifElse`, 07); a command call as the condition of `if` / `elif` / `while` and of the inline `if` (`parseExprOrCommand`, 07); unnamed tuple types `(string, int)`, `tuple[string, int]`, `(name: string, age: int)` (`tupleFieldIsNamed`, `parseTupleFieldList`, 07); `tokenize(src, file, firstLine)` so a parse, type or run time error inside `{expr}` of an interpolated string names the real line (06, 07); `insert` in the string completion list (19) and its `BuiltinDocs` row (16); n344, n344b, n345-n350 (confirmed green: 275 passed, `check_sync` in sync).
> Audience: the human maintainer and AI chat assistants working on Nash: Claude, in many independent sessions
""")

p.edit("ARCHITECTURE.md", 'section 5: TypeNode note',
r"""  `tnObject`, `tnEnum`).
""",
r"""  `tnObject`, `tnEnum`). `tnTuple` is written `tuple[a: int, b: string]`, `tuple[string, int]` or without the keyword `(string, int)` /
  `(a: int, b: string)`; unnamed fields have the name "" and `(T)` is just `T` (`parseTupleFieldList`, 07).
""")

p.edit("ARCHITECTURE.md", 'section 7: where a command call is recognised',
r"""  `if c: foo a`) and (2) as the right-hand side of `=`, `var`/`let`, `return`/`yield` and `discard` (`parseExprOrCommand`, 07); never
""",
r"""  `if c: foo a`), (2) as the right-hand side of `=`, `var`/`let`, `return`/`yield` and `discard` and (3) as the condition of `if` / `elif` /
  `while` and of the inline `if` expression (`if word.endsWith ".py": a else: b`; `parseExprOrCommand`, 07); never
""")

p.edit("ARCHITECTURE.md", 'decision table: command calls',
r"""| Command calls are parsed only at statement level and as the right-hand side of `=`/var/let/return/discard, and need""",
r"""| Command calls are parsed only at statement level, as the right-hand side of `=`/var/let/return/discard and as the condition of `if`/`elif`/`while` (rev 70), and need""")

p.run()
