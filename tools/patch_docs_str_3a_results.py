#!/usr/bin/env python3
"""Docs only: verified results of roadmap 26 S3a."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-str-3a-results", title="26 S3a results", requires=["str-3a-borrow-operands"])

# base: 1c8aa32 + str-3a-borrow-operands
RM = "docs/roadmaps/26-perf-string-read.md"
p.edit(RM, "status S3a",
"| S3a | delivered, NOT compiled or run |",
"| S3a | green (624 tests) |")
p.edit(RM, "status S3b",
"| S3b | open (after S3a is green) |",
"| S3b | open |")
p.edit(RM, "results",
"""* (S3a) Field / element operands with a computed index evaluate that index up to three times (pure, so no visible effect).
""",
"""* (S3a) Field / element operands with a computed index evaluate that index up to three times (pure, so no visible effect).
* (S3a result) 624 passed, 34 REPL tests, check_sync in sync (49 / 384 / 390). `--scale 40`: str_field, str_elem, str_find x2.0.
  Gate 2 met. Gate 1 met except `str_param` (S3b).
* (S3a result) The baseline matches the Zig / musl build (`nash_zig`, startup +0%): compare that binary only. With it every
  case is within 3% except loop_math +13% (limit 5%); the larger figures above came from the other build config.
  Open: build the commit before S2 with the Zig command and compare it with the same baseline, to see if loop_math is from S2.
""")
p.edit("docs/STATUS.md", "verified state",
"`tmpl-13-for-inject-value-block` (rev 170, confirmed rev 171), latest verified state:",
"""`str-3a-borrow-operands` (rev 181, confirmed rev 182), latest verified state: `run_tests.py` 624 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed.

`tmpl-13-for-inject-value-block` (rev 170, confirmed rev 171), earlier verified state:""")
p.edit("ARCHITECTURE.md", "revision", "**Revision 181** (2026-12-22).", "**Revision 182** (2026-12-22).")
p.edit("docs/HISTORY.md", "history",
"""  into S3a / S3b; tests n685-n687.
""",
"""  into S3a / S3b; tests n685-n687.
- **Rev 182** (2026-12-22) `docs-str-3a-results`: maintainer ran rev 181 (624 green, 34 REPL tests); str_field / str_elem /
  str_find x2.0. Baseline comparisons use the Zig / musl build; loop_math +13% is open.
""")
p.run()
