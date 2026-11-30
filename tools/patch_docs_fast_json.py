#!/usr/bin/env python3
"""
Docs patch: mark fast-json as done (rev 28, 132 tests green) in ARCHITECTURE.md.
Run from the repository root:
    python3 tools/patch_docs_fast_json.py --dry-run
    python3 tools/patch_docs_fast_json.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-fast-json",
          title="Update Last verified state (132 tests) and Work Board status for fast-json in ARCHITECTURE.md",
          requires=["fast-json"])

p.edit("ARCHITECTURE.md", "update Last verified state test count to 132",
r"""Last verified state: all 109 tests in `tests/` pass (`python3 run_tests.py --nash <binary>`).""",
r"""Last verified state: all 132 tests in `tests/` pass (`python3 run_tests.py --nash <binary>`).""")

p.edit("ARCHITECTURE.md", "mark fast-json as done (rev 28, 132 tests green) in the work board",
r"""| Direct single-buffer JSON encoder & single-pass decoder (patch `fast-json`) | Gemini | master | 05, 13, 14 | applied (rev 28, tests n166–n168) |""",
r"""| Direct single-buffer JSON encoder & single-pass decoder (patch `fast-json`) | Gemini | master | 05, 13, 14 | done (rev 28, 132 tests green) |""")

p.run()
