#!/usr/bin/env python3
"""
docs-int-wrap: docs only. States that plain 64-bit `int` wraps on overflow too (so `int8` / `byte` wrapping is
consistent with the rest of the language) and that this differs from Nim's default (`OverflowDefect`).
Manual section 13 (22), section 15 and decision log of ARCHITECTURE.md; revision 94 -> 95. No behaviour change.

Run from the repository root:
    python3 tools/patch_docs_int_wrap.py --dry-run
    python3 tools/patch_docs_int_wrap.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-int-wrap",
          title="Docs: int wraps on overflow like the sized types (differs from Nim's default)",
          requires=["bin-4-repl-manual", "docs-bin4-confirm"])

# base commit seen by the author: ef865ea + bin-4-repl-manual + bin-4-fix-n420 + docs-bin4-confirm (rev 94)
# Maintainer's REPL check (rev 94): `var i = 9_223_372_036_854_775_807` then `i + 1` prints -9223372036854775808.

p.edit("src/22_pager_manual.nim", "manual 13: plain int wraps too",
r"""  (there is no overflow error), cost one extra call per operation and
""",
r"""  (there is no overflow error; plain int wraps too: the largest int + 1
  is the smallest), cost one extra call per operation and
""")

A = "ARCHITECTURE.md"

p.edit(A, "revision line", r"""**Revision 94** (2026-12-09).""", r"""**Revision 95** (2026-12-09).""")

p.edit(A, "history entry rev 95",
r"""Section 21 is finished; no source change.""",
r"""Section 21 is finished; no source change.
rev 95 = docs only, `docs-int-wrap`: the maintainer checked in the REPL that plain 64-bit `int` wraps (`9223372036854775807 + 1` is `-9223372036854775808`, no `OverflowDefect`), so `byte` / `int8` wrapping is consistent with `int`; the manual (13), the known limitations (15) and the decision log (17) now say so, and that it differs from Nim's default overflow check. No source change.""")

p.edit(A, "section 15: int wraps too",
r"""there is no overflow error) and costs one extra builtin call""",
r"""there is no overflow error; plain 64-bit `int` wraps the same way, `9223372036854775807 + 1` is `-9223372036854775808`, which differs from Nim's default where it raises `OverflowDefect`) and costs one extra builtin call""")

p.edit(A, "decision log rev 95",
r"""the `FileStream` list is the one that can drift when a stream builtin is added |""",
r"""the `FileStream` list is the one that can drift when a stream builtin is added |
| (rev 95, section 21) Overflow wraps for every integer type, sized or not; no `OverflowDefect` is raised by `+ - *` | the plain `int` already wrapped before section 21 (checked in the REPL), so raising for sized types only would make `int8` stricter than `int`; raising everywhere would touch every test and the hot path | Known difference from Nim (default overflow checks); revisit only as its own project, not inside the binary work |""")

p.run()
