#!/usr/bin/env python3
"""
Template for a Nash patch script. Copy to tools/patch_<topic>.py and fill in.
Run from the repository root:  python3 tools/patch_<topic>.py --dry-run   then without the flag.

Guidelines for the author (human or AI):
  * `old` must be copied EXACTLY (whitespace included) from the current source and occur once in the file;
    include a neighbouring line when the snippet alone is not unique.
  * Keep each edit small. Prefer many small edits over one huge block.
  * Put the base commit you worked from in the description below.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("topic-id",                       # unique id, e.g. "claude-named-args" / "gemini-snapshot-fix"
          title="what this patch does",
          requires=[])                      # ids of patches that must be applied first

# base commit seen by the author: <git short hash>

p.edit("src/XX_example.nim", "what this edit does",
"""old text copied exactly
""",
"""new text
""")

# p.new_file("tests/new/n99_example.nash", "test for the change", "echo 1\n")

p.run()
