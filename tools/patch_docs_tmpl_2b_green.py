#!/usr/bin/env python3
"""
docs-tmpl-2b-green: docs only (rev 144). Records the green run of roadmap 25, round T2b (`tmpl-2b-expand`, rev 143), reported by the
maintainer: run_tests.py 491 passed, 0 failed, 0 skipped; check_sync.py in sync (49 lexer words, 384 builtins typed, 390 documented rows).
No source change, no build needed. Run from the repository root:

    python3 tools/patch_docs_tmpl_2b_green.py --dry-run
    python3 tools/patch_docs_tmpl_2b_green.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-tmpl-2b-green",
          title="docs only: T2b (rev 143) confirmed green",
          requires=["tmpl-2b-expand"])

# base: dev-template, f0176d3 + T1 + T2a + T2b (rev 143)
p.edit("ARCHITECTURE.md", "revision number 143 -> 144",
r"""**Revision 143** (2026-12-19).""",
r"""**Revision 144** (2026-12-19).""")

p.edit("docs/HISTORY.md", "rev 144 entry",
r"""Tests n564-n573 (expected: 481 + 10 = 491 passed).""",
r"""Tests n564-n573 (expected: 481 + 10 = 491 passed).
* **Rev 144** (2026-12-19), `docs-tmpl-2b-green`: docs only. T2b (rev 143) is green, reported by the maintainer: 491 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows). 491 = 481 + 10 as expected, so none of the three risks named in 25.9 (n573, n565, n570) came true. The numbers of the D12 benches (`tests/bench/parse_calls.nash`, `tools/gen_template_bench.py`) are still to be written into 25.9 by the maintainer. T2b is the base of T3.""")

p.edit("docs/STATUS.md", "verified state: T2b",
r"""T2a `tmpl-2a-declare-capture` (rev 141, confirmed rev 142), latest verified state:""",
r"""T2b `tmpl-2b-expand` (rev 143, confirmed rev 144), latest verified state: `run_tests.py` 491 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows).

T2a `tmpl-2a-declare-capture` (rev 141, confirmed rev 142), earlier verified state:""")

p.edit("docs/STATUS.md", "work board: T2b done",
r"""T2b `tmpl-2b-expand` delivered (rev 143, not yet run); state per round: 25.7""",
r"""T2b `tmpl-2b-expand` done (rev 143, confirmed green at rev 144); state per round: 25.7""")

p.edit("docs/roadmaps/25-templates.md", "25.7 row T2b",
r"""delivered (rev 143, base `f0176d3` + T1 + T2a), NOT yet run; expected 491 tests""",
r"""done, green (rev 143, confirmed rev 144; base `f0176d3` + T1 + T2a): 491 passed, 0 failed, 0 skipped; check_sync in sync (49 lexer words, 384 builtins typed, 390 documented rows)""")

p.edit("docs/roadmaps/25-templates.md", "25.9 T2b note title",
r"""* **T2b (rev 143, NOT yet run).**""",
r"""* **T2b (rev 143, confirmed green at rev 144: 491 passed).**""")

p.run()
