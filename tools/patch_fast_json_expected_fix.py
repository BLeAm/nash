#!/usr/bin/env python3
"""
Fix hand-counted byte length in tests/new/n166_fast_json.expected (21 bytes for "hello \"world\"\nline2\t\x01").
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("fast-json-expected-fix",
          title="Fix byte length 21 in tests/new/n166_fast_json.expected",
          requires=["fast-json"])

p.edit("tests/new/n166_fast_json.expected", "fix byte count of it1.title (21 bytes)",
r"""2
1 20 true
ไทย / unicode 🚀""",
r"""2
1 21 true
ไทย / unicode 🚀""")

p.run()
