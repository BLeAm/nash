#!/usr/bin/env python3
"""
docs-tmpl-5-green (rev 149): documentation only, no source change.
Records round T5 (tmpl-5-decl-modules, rev 148) and its two follow-ups (tmpl-5b-probe-fix-tests, tmpl-5c-repl-tests) as confirmed green:
Revision line, history entry, "Last verified state" and work board (docs/STATUS.md), status board 25.7 and notes 25.9 of roadmap 25.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch(
    "docs-tmpl-5-green",
    title="Docs: T5 (declaration templates, overloading, module visibility) confirmed green, with follow-ups",
    requires=[],
)

# ---------------------------------------------------------------------------
# 1. ARCHITECTURE.md: revision line
# ---------------------------------------------------------------------------
p.edit("ARCHITECTURE.md", "bump revision to 149",
"""**Revision 148** (2026-12-19).""",
"""**Revision 149** (2026-12-20).""")

# ---------------------------------------------------------------------------
# 2. docs/HISTORY.md: new entry at the END
# ---------------------------------------------------------------------------
p.edit("docs/HISTORY.md", "append Rev 149 history entry",
"""Tests n588-n594 + error variants n589b, n590b, n592b, n592c, n593b, n594b (13 new tests: expected 509 + 13 = 522 passed).""",
"""Tests n588-n594 + error variants n589b, n590b, n592b, n592c, n593b, n594b (13 new tests: expected 509 + 13 = 522 passed).
* **Rev 149** (2026-12-20), `docs-tmpl-5-green`: docs only. T5 (`tmpl-5-decl-modules`, rev 148) is green, with two follow-ups, reported by the maintainer: `run_tests.py` 536 passed, 0 failed, 0 skipped (509 + 13 of T5 + 14 of `tmpl-5b-probe-fix-tests`); `tools/run_repl_tests.py` 20 tests, 0 failed (includes the 3 of `tmpl-5c-repl-tests`); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows). What changed after the first delivery of T5: (1) the patch script had a Python syntax error (a string ending in `")` right before its closing triple quote, two places) and was repaired; (2) two tests of the first version were wrong, not the code: n592c expected `Unknown proc 'skipped'` (the real message is `Undeclared identifier 'skipped'`) and n593 expected a template to see a private template of its own module from the call site, which D9 does not allow; (3) a review found a real bug: the two speculative probes of T5 (`callWinsAsProc`, `matchTemplateCand`, 10) cut `tc.pendingInst` back after probing, so a generic proc instance made during a probe stayed declared but its statement was dropped, and the program failed at run time; the probes now leave `pendingInst` alone (`tmpl-5b-probe-fix-tests`, regression tests n591b and n590e); (4) tests added for the parts of T5 that had none: n588c-n588f, n590c-n590f, n592d-n592g, n593c, and the REPL transcripts n594c-n594e (`tmpl-5c-repl-tests`). T5 is the base of T6.""")

# ---------------------------------------------------------------------------
# 3. docs/STATUS.md: last verified state and work board
# ---------------------------------------------------------------------------
p.edit("docs/STATUS.md", "last verified state after T5",
"""T4 `tmpl-4-block-args` (rev 146, confirmed rev 147), latest verified state:""",
"""T5 `tmpl-5-decl-modules` (rev 148, with `tmpl-5b-probe-fix-tests` and `tmpl-5c-repl-tests`, confirmed rev 149), latest verified state: `run_tests.py` 536 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 20 tests, 0 failed.

T4 `tmpl-4-block-args` (rev 146, confirmed rev 147), earlier verified state:""")

p.edit("docs/STATUS.md", "work board row of the templates project: T5 done",
"""T5 `tmpl-5-decl-modules` delivered (rev 148, not yet run); state per round: 25.7""",
"""T5 `tmpl-5-decl-modules` done (rev 148, with follow-ups `tmpl-5b-probe-fix-tests` and `tmpl-5c-repl-tests`, confirmed green at rev 149: 536 tests, 20 REPL tests); state per round: 25.7""")

# ---------------------------------------------------------------------------
# 4. docs/roadmaps/25-templates.md: 25.7 status board and 25.9 notes
# ---------------------------------------------------------------------------
p.edit("docs/roadmaps/25-templates.md", "25.7: T5 row",
"""delivered (rev 148; base `f0176d3` + T1..T4; not yet run) | n588-n594, n589b, n590b, n592b, n592c, n593b, n594b |""",
"""done, green (rev 148, follow-ups and confirmation rev 149; base `f0176d3` + T1..T4): 536 passed, 0 failed, 0 skipped; 20 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows) | n588-n594 and their variants n588c-f, n589b, n590b-f, n591b, n592b-g, n593b-c, n594b, REPL n594c-e |""")

p.edit("docs/roadmaps/25-templates.md", "25.9: T5 heading line",
"""* **T5 (rev 148, not yet run; expected 509 + 13 = 522 passed).**""",
"""* **T5 (rev 148, green at rev 149: 522 passed after the first delivery, 536 with the follow-ups below).**""")

p.edit("docs/roadmaps/25-templates.md", "25.9: T5 follow-up notes",
"""when adding template support to `19_completion.nim` (`moduleMemberNames`, `fromImportNames`, identifier completion) and `21_repl_engine.nim` (`inspectModule`, `inspectModuleMember`, `inspectSymbol`, `:procs`).""",
"""when adding template support to `19_completion.nim` (`moduleMemberNames`, `fromImportNames`, identifier completion) and `21_repl_engine.nim` (`inspectModule`, `inspectModuleMember`, `inspectSymbol`, `:procs`).
* **T5 follow-ups (rev 149).** (1) BUG fixed (`tmpl-5b-probe-fix-tests`): `callWinsAsProc` and `matchTemplateCand` (10) used to cut `tc.pendingInst` back after probing. A generic proc instance made during a probe (`userProcAccepts` -> `instantiateGenericProc`) is already declared (global slot, `procInst`) and `userProcAccepts` lets an existing instance win without queueing it again, so the instance was never defined and the run failed. INVARIANT: a speculative check must never drop `pendingInst`; the probes restore only `snapshotChecker` (and `lastCand*`, `explicitName`, `explicitTypeArgs`). `checkTemplateArg` (T2b) never did. Regression tests n591b (a generic proc and a template of one name) and n590e (a generic call as the argument of an overloaded template). (2) D9 consequence, found by n593: the expansion is checked at the CALL site, so a template that calls another template or proc of its own module works from `from M import t` only if that name is visible there too (not filtered out, and exported); n593 now uses a self-contained `incPub` and tests the private template through a proc of the included file (`incCheck`). (3) Tests added after the first delivery: n588c / n588d (a template of module A declares an exported proc in module B that has no `*` of its own; the proc declared before it stays private), n588e / n588f (a module with an explicit `*` plus a template-made `*`), n590c (defaults and numeric scoring), n590d (no overload accepts the arguments), n590e, n590f (UFCS of overloaded templates), n591b, n592d / n592e (`import M except`), n592f / n592g (`from M import nil`), n593c (`include` in the main script sees the private templates of the included file), and the REPL transcripts n594c (redefinition and overload), n594d (a failed line rolls back its template: this is what `TcSnapshot` mirroring `curModule.ownTemplates` / `templates` guarantees), n594e (a template-made `*` in the REPL module, `promoteStarExports`). (4) Not covered, left to T6 or later: completion, highlighting, `?name`, `:procs` and `:modules` for templates; the test index in `docs/TESTING.md` (section 12) does not list n588-n594 yet; an overloaded template checks its typed arguments once per candidate and once more in the expansion (compile time only).""")

p.run()
