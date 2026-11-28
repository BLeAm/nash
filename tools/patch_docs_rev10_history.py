#!/usr/bin/env python3
"""Doc-only: the rev 10 history line also lists the interned field names."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-rev10-history", title="rev 10 history mentions interned field names",
          requires=["perf-intern-field-names"])
p.edit("ARCHITECTURE.md", "history entry",
r"""callProc frame-first arguments (5,""",
r"""callProc frame-first arguments, interned field names (5,""")
p.run()
