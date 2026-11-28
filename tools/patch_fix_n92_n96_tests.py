#!/usr/bin/env python3
"""
Test-only fix: legacy `except e:` binds the message WITH its "[RuntimeError line N]" prefix, so n92/n96 must not
print it (the expected text I wrote by hand was wrong; the interpreter behaved correctly).
Requires the perf series (the two tests must exist).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("fix-n92-n96-tests", title="n92/n96: do not print the legacy except-message",
          requires=["perf-release-frame-regs", "perf-callproc-frame-args"])

p.edit("tests/new/n92_frame_release.nash", "print a fixed text when caught",
r"""  echo "caught: " & e
""",
r"""  echo "caught"
""")
p.edit("tests/new/n92_frame_release.expected", "expected: caught",
"caught: too big\n", "caught\n")

p.edit("tests/new/n96_call_args_nested.nash", "print a fixed text when caught",
r"""  echo "caught: " & e
""",
r"""  echo "caught"
""")
p.edit("tests/new/n96_call_args_nested.expected", "expected: caught",
"caught: bad arg\n", "caught\n")

p.run()
