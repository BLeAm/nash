#!/usr/bin/env python3
"""
Patch tmpl-10-confirm (roadmap 25, round T10): doc-only. Records that tmpl-10-varargs was built and run by the maintainer
(572 tests, 32 REPL tests, check_sync 49/384/390, all green). No source change.
Run from the repository root:  python3 tools/patch_tmpl_10_confirm.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-10-confirm", title="T10 confirmed green (docs only)", requires=["tmpl-10-varargs"])

p.edit("docs/HISTORY.md", "rev 161: run by the maintainer",
"""base `8bf1b1c` + T8 + T9; NOT yet run by the maintainer)""",
"""base `8bf1b1c` + T8 + T9; run by the maintainer: 572 tests, 32 REPL tests, check_sync 49/384/390, 0 failed)""")

p.edit("docs/TESTING.md", "n630-n639 run",
"""expected output written by hand, not yet run)""",
"""expected output written by hand; all passed on the first run, 572 tests and 32 REPL tests green)""")

p.edit("docs/roadmaps/25-templates.md", "25.7 T10 row",
"""done (rev 161, NOT yet run by the maintainer; base `8bf1b1c` + T8 + T9)""",
"""done (rev 161, confirmed green by the maintainer: 572 tests, 32 REPL tests, check_sync 49/384/390; base `8bf1b1c` + T8 + T9)""")

p.edit("docs/roadmaps/25-templates.md", "25.9 T10 header",
"""**T10 (rev 161, `tmpl-10-varargs`, NOT yet run by the maintainer; D17 confirmed by the maintainer).**""",
"""**T10 (rev 161, `tmpl-10-varargs`, confirmed green by the maintainer: 572 tests, 32 REPL tests, check_sync 49/384/390; D17 confirmed).**""")

p.edit("docs/roadmaps/25-templates.md", "25.9 T10 assumptions",
"""(4) ASSUMPTIONS NOT verified (11 was not in the pack): """,
"""(4) Assumptions about 11 (it was not in the pack), all confirmed by the green run (the declaration does not resolve parameter types; `tmplSigKey` replaces a same-signature template; `echo` with no argument prints an empty line; `?f` shows `varargs[untyped]`; `join` on `seq[string]`; a float prints `1.5`): """)

p.run()
