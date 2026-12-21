#!/usr/bin/env python3
"""
Docs only: `docs-t6-confirm`. Records the green run of rev 152 (T6 is finished). Run from the repository root:
    python3 tools/patch_docs_t6-confirm.py --dry-run     then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-t6-confirm",
          title="docs: T6 confirmed green at rev 152 (536 tests, 28 REPL tests)",
          requires=["tmpl-6c-keywords-confirm"])

p.edit("docs/roadmaps/25-templates.md", "docs 25.7: T6 rev 152 confirmed",
'''rev 152 (`tmpl-6c-keywords-confirm`: NashKeywords gap closed, n596c) run pending''',
'''rev 152 (`tmpl-6c-keywords-confirm`: NashKeywords gap closed, n596c) confirmed green: 536 passed, 0 failed, 0 skipped; 28 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows; the note lists only `false`, `true`)''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.9: by-hand checks done",
'''Still by hand only: the colour of `{. .}` and of a template name, the `Docstring:` line of a template, and typing `twice:` + an indented block in an interactive REPL.''',
'''Checked by hand by the maintainer at rev 152 (screenshot of an interactive REPL): `{.dirty.}` and `{.inject.}` are one colour each, a template name is coloured like a proc once it is declared (not inside the cell that declares it), `untyped` is coloured like a type, and `template twice` followed by `twice:` and an indented block works with the continuation prompt and prints twice. Still by hand only: the `Docstring:` line of `?name` for a template.''')

p.edit("docs/STATUS.md", "docs: last verified state, rev 152",
'''confirmed green at rev 151: 536 tests, 27 REPL tests;''',
'''confirmed green at rev 152: 536 tests, 28 REPL tests;''')

p.edit("docs/STATUS.md", "docs: rev 152 is done",
'''(NashKeywords gap, n596c) not yet run;''',
'''(NashKeywords gap, n596c) done;''')

p.run()
