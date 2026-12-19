#!/usr/bin/env python3
"""
Docs only: records the maintainer's green run of round T7 (and removes the stale "NOT yet run" label of the T6 note in 25.9) (`tmpl-7-generic`), rev 154. Run from the repository root:
    python3 tools/patch_docs_t7_confirm.py --dry-run     then without the flag.

Result recorded: 545 passed, 0 failed, 0 skipped; 29 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed,
390 documented rows; the note lists only `false`, `true`).
No code change. `docs/STATUS.md` ("Last verified state") is NOT edited here: its text was not in the pack (R7).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-t7-confirm",
          title="docs: T7 (generic templates) confirmed green, rev 154",
          requires=["tmpl-7-generic"])

p.edit("ARCHITECTURE.md", "docs: revision 154",
'''**Revision 153** (2026-12-20). The history''',
'''**Revision 154** (2026-12-20). The history''')

p.edit("docs/HISTORY.md", "docs: rev 153 entry no longer 'not yet run'",
'''base `f0176d3` + T1..T6; NOT yet run by the maintainer)''',
'''base `f0176d3` + T1..T6; confirmed green at rev 154)''')

p.edit("docs/HISTORY.md", "docs: history entry rev 154",
'''Tests n600-n609. No VM change.''',
'''Tests n600-n609. No VM change.
* **Rev 154** (2026-12-20), `docs-t7-confirm` (docs only): round T7 confirmed green by the maintainer: 545 passed, 0 failed, 0 skipped (536 + n600-n607 and n609); 29 REPL tests, 0 failed (n608); check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows; the note lists only `false`, `true`). The first run showed 9 failures in `tests/new` and 1 in `tests/repl`, all with the old message `generic templates are not supported yet`: the binary was not rebuilt (the message is no longer anywhere in `src`). No code change was needed.''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.7: T7 row confirmed (state starts with done, green like T1..T5)",
'''delivered (rev 153, base `f0176d3` + T1..T6); NOT yet run by the maintainer |''',
'''done, green (rev 153, confirmed rev 154; base `f0176d3` + T1..T6): 545 passed, 0 failed, 0 skipped; 29 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows; the note lists only `false`, `true`) |''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.7: T6 row starts with done, green",
'''delivered (rev 150, base `f0176d3` + T1..T5); done, green (rev 150, fixed at rev 151''',
'''done, green (rev 150, base `f0176d3` + T1..T5; fixed at rev 151''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.9: T7 note confirmed",
'''* **T7 (rev 153; NOT yet run by the maintainer).** (1) Where:''',
'''* **T7 (rev 153, confirmed green at rev 154: 545 passed, 0 failed, 0 skipped; 29 REPL tests, 0 failed; check_sync 49 / 384 / 390).** First run, for the next session: 9 tests of `tests/new` and n608 failed with the OLD message `generic templates are not supported yet`; the cause was a binary that was not rebuilt, not the patch (the message is no longer in `src`). Before reading a failure as a bug, check that `run_tests.py` and `tools/run_repl_tests.py` get the SAME freshly built `--nash`. The assumptions of note (3) below held: n600-n603 and n607 pass, so 11 does not reject the parameter types of a template at its declaration and the bind / probe order in `matchTemplateCand` works. (1) Where:''')

p.edit("docs/roadmaps/25-templates.md", "docs 25.9: T6 note no longer 'not yet run'",
'''* **T6 (rev 150; NOT yet run by the maintainer).** (1) Where:''',
'''* **T6 (rev 150, confirmed green at rev 152: 536 passed, 0 failed, 0 skipped; 28 REPL tests, 0 failed; see the first-run note below).** (1) Where:''')

p.run()
