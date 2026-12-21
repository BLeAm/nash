#!/usr/bin/env python3
"""
tmpl-4c-fix-n583b: test-only fix for n583b (`join` takes `seq[string]`, not `seq[int]`).
Run from the repository root (no rebuild needed):

    python3 tools/patch_tmpl_4c_fix_n583b.py --dry-run
    python3 tools/patch_tmpl_4c_fix_n583b.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("tmpl-4c-fix-n583b",
          title="test fix: use seq[string] for join in n583b",
          requires=["tmpl-4b-stmt-expand"])

p.edit("tests/new/n583b_template_tail_and_loop_ctl.nash", "kept: seq[string] with $n for join",
r"""var kept: seq[int] = @[]
for n in 1 .. 6:
  stepWrap:
    if n == 2:
      continue
    if n == 5:
      break
    kept.add(n)
echo kept.join(",")""",
r"""var kept: seq[string] = @[]
for n in 1 .. 6:
  stepWrap:
    if n == 2:
      continue
    if n == 5:
      break
    kept.add($n)
echo kept.join(",")""")

p.run()
