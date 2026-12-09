#!/usr/bin/env python3
"""
bin-4-fix-n420: test-only fix. Completion lists are sorted, so `:complete "st.base"` prints base64Decode,
base64DecodeStr, base64Encode; the expected file of n420 had the last two in the wrong order
(`~` lines must match in order). No source change.

Run from the repository root:
    python3 tools/patch_bin4_fix_n420.py --dry-run
    python3 tools/patch_bin4_fix_n420.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("bin-4-fix-n420",
          title="Test fix: n420 expects the sorted order base64DecodeStr, base64Encode",
          requires=["bin-4-repl-manual"])

p.edit("tests/repl/n420_complete_binary.expected", "sorted order of the base64 completions",
r"""~base64Encode
~base64DecodeStr
""",
r"""~base64DecodeStr
~base64Encode
""")

p.run()
