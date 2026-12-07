#!/usr/bin/env python3
"""
claude-glob-fix-unpack: fixes my own bug in claude-glob-skip-unreadable. `for kind, name in aSeq` iterates
with `pairs` (index, element), so `name` was the whole tuple. A seq of tuples is unpacked with
`for (kind, name) in aSeq`. File: src/03d_glob.nim.  Needs claude-glob-skip-unreadable.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-glob-fix-unpack",
          title="03d_glob: unpack the (kind, name) tuples of globList with for (kind, name) in ...",
          requires=["claude-glob-skip-unreadable"])

p.edit("src/03d_glob.nim", "globstar branch: unpack tuples",
"""    if last:
      for kind, name in entries:
""",
"""    if last:
      for (kind, name) in entries:
""")

p.edit("src/03d_glob.nim", "globstar recursion: unpack tuples",
"""    for kind, name in entries:
      if globStarOk(sg, name) and kind == pcDir""",
"""    for (kind, name) in entries:
      if globStarOk(sg, name) and kind == pcDir""")

p.edit("src/03d_glob.nim", "plain segment: unpack tuples",
"""    for kind, name in globList(dir):
""",
"""    for (kind, name) in globList(dir):
""")

p.run()
