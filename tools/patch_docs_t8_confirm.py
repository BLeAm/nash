#!/usr/bin/env python3
"""
Docs-only confirmation patch `docs-t8-confirm` (rev 158):
  Records the green run of Round T8 (`tmpl-8-fmt-hygiene` + `tmpl-8b-fix-tests`) reported by the maintainer:
  555 passed, 0 failed, 0 skipped; 30 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-t8-confirm",
          title="Confirm Round T8 (tmpl-8-fmt-hygiene) green in docs (rev 158)",
          requires=[])

p.edit("ARCHITECTURE.md", "bump revision to 158",
r"""**Revision 157** (2026-12-20). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.""",
r"""**Revision 158** (2026-12-20). The history of every revision is in `docs/HISTORY.md`; this number and the last entry there must agree.""")

p.edit("docs/HISTORY.md", "append rev 158 confirmation entry",
r"""* **Rev 157** (2026-12-20), `tmpl-8-fmt-hygiene` (roadmap 25, round T8; base `8bf1b1c`; NOT yet run by the maintainer): hygiene renaming and parameter substitution inside `fmt"..."` / `&"..."` and shell (`$"..."`, `$$"..."`, `$$?"..."`, `!cmd`, `!?cmd`) `{...}` interpolations (`src/10_typechecker_expr.nim`: `tmplMergeInterpDecls`, `tmplTokensToSrc`, `tmplRenameInterpStr`, `tmplSubstInterpStr`), preserving `{{`, `}}`, `${bash}` and float format specs `{x:.Nf}` / `.Ne` / `.Ng`, and rejecting block arguments inside `{...}` with a clear TypeError; manual (22) sections 6 and 13; carry-over test n610 for an exported generic template (`template f*[T]`) across modules + tests n611-n618, n618b and REPL transcript n619 (expected: 545 + 10 = 555 passed in `run_tests.py`; 30 REPL tests).""",
r"""* **Rev 157** (2026-12-20), `tmpl-8-fmt-hygiene` (roadmap 25, round T8; base `8bf1b1c`; confirmed green at rev 158): hygiene renaming and parameter substitution inside `fmt"..."` / `&"..."` and shell (`$"..."`, `$$"..."`, `$$?"..."`, `!cmd`, `!?cmd`) `{...}` interpolations (`src/10_typechecker_expr.nim`: `tmplMergeInterpDecls`, `tmplTokensToSrc`, `tmplRenameInterpStr`, `tmplSubstInterpStr`), preserving `{{`, `}}`, `${bash}` and float format specs `{x:.Nf}` / `.Ne` / `.Ng`, and rejecting block arguments inside `{...}` with a clear TypeError; manual (22) sections 6 and 13; carry-over test n610 for an exported generic template (`template f*[T]`) across modules + tests n611-n618, n618b and REPL transcript n619.
* **Rev 158** (2026-12-20), `docs-t8-confirm` (docs only, after test-only fix `tmpl-8b-fix-tests`): round T8 confirmed green by the maintainer: `run_tests.py` 555 passed, 0 failed, 0 skipped (545 + n610-n618 and n618b); `run_repl_tests.py` 30 REPL tests, 0 failed (n619); `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`). `tmpl-8b-fix-tests` fixed test-script syntax in n611 (`$(k + base)` before `join`), n617 (trailing `:` block at statement level) and n619 (`echo badge(...)` in REPL); no engine change was needed.""")

p.edit("docs/STATUS.md", "record T8 as latest verified state and mark work board row green",
r"""T7 `tmpl-7-generic` (rev 153, confirmed rev 154), latest verified state: `run_tests.py` 545 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 29 tests, 0 failed.""",
r"""T8 `tmpl-8-fmt-hygiene` + `tmpl-8b-fix-tests` (rev 157, confirmed rev 158), latest verified state: `run_tests.py` 555 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 30 tests, 0 failed.

T7 `tmpl-7-generic` (rev 153, confirmed rev 154), earlier verified state: `run_tests.py` 545 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 29 tests, 0 failed.""")

p.edit("docs/STATUS.md", "update T8 work board status to confirmed green",
r"""| Nim-style templates: pragma syntax, `template` declaration and expansion, hygiene (`{.inject.}` `{.gensym.}` `{.dirty.}`), block arguments, declaration templates, REPL, generic templates (patches `tmpl-1-pragma-syntax` ... `tmpl-8-fmt-hygiene`; plan in section 25) | Claude / Gemini | dev-template (base `f0176d3`) | T1: 04 (hotspot), 06, 07; T2a: 04, 07, 08 (`TypeChecker`), 11, 15, 16, 21 (`TcSnapshot`); T2b: 10, 11; T3: 10, 19, 21; T4: 04, 07, 10, 11; T5: 08, 10, 11, 21; T6: 16, 17, 19, 21, 22, tools; T7: 04, 07, 10, 21, 22; T8: 10, 22 | plan delivered (rev 138); T1–T7 done (rev 139–154, 545 tests, 29 REPL tests); T8 `tmpl-8-fmt-hygiene` delivered (rev 157, awaiting test run); state per round: 25.7 |""",
r"""| Nim-style templates: pragma syntax, `template` declaration and expansion, hygiene (`{.inject.}` `{.gensym.}` `{.dirty.}`), block arguments, declaration templates, REPL, generic templates (patches `tmpl-1-pragma-syntax` ... `tmpl-8-fmt-hygiene`; plan in section 25) | Claude / Gemini | dev-template (base `f0176d3`) | T1: 04 (hotspot), 06, 07; T2a: 04, 07, 08 (`TypeChecker`), 11, 15, 16, 21 (`TcSnapshot`); T2b: 10, 11; T3: 10, 19, 21; T4: 04, 07, 10, 11; T5: 08, 10, 11, 21; T6: 16, 17, 19, 21, 22, tools; T7: 04, 07, 10, 21, 22; T8: 10, 22 | plan delivered (rev 138); T1–T7 done (rev 139–154, 545 tests, 29 REPL tests); T8 `tmpl-8-fmt-hygiene` done (rev 157, confirmed green at rev 158: 555 tests, 30 REPL tests; check_sync in sync: 49 lexer words, 384 builtins typed, 390 documented rows); next: T9–T12; state per round: 25.7 |""")

p.edit("docs/roadmaps/25-templates.md", "mark T8 done and green in status board 25.7",
r"""| T8 | `tmpl-8-fmt-hygiene` | delivered (rev 157, base `8bf1b1c`; awaiting maintainer test run) | n610-n618, n618b (tests/new), n619 (REPL transcript) | 10 (`tmplRenameInterpStr`, `tmplSubstInterpStr`, `tmplTokensToSrc`), 22, docs; hand-off: 25.9 |""",
r"""| T8 | `tmpl-8-fmt-hygiene` + `tmpl-8b-fix-tests` | done, green (rev 157, confirmed rev 158; base `8bf1b1c`): 555 passed, 0 failed, 0 skipped; 30 REPL tests, 0 failed; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows; note lists only `false`, `true`) | n610-n618, n618b (tests/new), n619 (REPL transcript) | 10 (`tmplRenameInterpStr`, `tmplSubstInterpStr`, `tmplTokensToSrc`), 22, docs; hand-off: 25.9 |""")

p.edit("docs/roadmaps/25-templates.md", "mark T8 note confirmed green in 25.9",
r"""* **T8 (rev 157, `tmpl-8-fmt-hygiene`, base `8bf1b1c`; awaiting maintainer run).**""",
r"""* **T8 (rev 157, `tmpl-8-fmt-hygiene` + `tmpl-8b-fix-tests`, confirmed green at rev 158: 555 passed, 0 failed, 0 skipped; 30 REPL tests, 0 failed; check_sync 49 / 384 / 390).**""")

p.run()
