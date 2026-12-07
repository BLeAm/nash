#!/usr/bin/env python3
"""
claude-glob-skip-unreadable: walkFiles skips a directory that cannot be listed (permission denied, removed
meanwhile) instead of aborting the whole walk (and losing the files found so far), like a shell glob.

One helper `globList(dir)` (03d) wraps walkDir in try/except OSError and returns the entries; the three
`walkDir` loops of `globWalk` use it (the `**` / `***` branch now lists a directory once instead of twice).

Files: src/03d_glob.nim, src/22_pager_manual.nim (one sentence).  Needs claude-glob-deep.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-glob-skip-unreadable",
          title="walkFiles: skip directories that cannot be read instead of failing",
          requires=["claude-glob-deep"])

p.edit("src/03d_glob.nim", "helper globList",
"""proc globStarOk(sg: GlobSeg, name: string): bool =
  name.len > 0 and name != "." and name != ".." and (sg.deep or name[0] != '.')
""",
"""proc globStarOk(sg: GlobSeg, name: string): bool =
  name.len > 0 and name != "." and name != ".." and (sg.deep or name[0] != '.')

# The entries of `dir` as (kind, name). A directory that cannot be listed (no permission, removed while we
# walk) gives no entries, like in a shell glob; entries read before an error are kept.
proc globList(dir: string): seq[(PathComponent, string)] =
  try:
    for kind, name in walkDir(dir, relative = true):
      result.add((kind, name))
  except OSError:
    discard
""")

p.edit("src/03d_glob.nim", "globstar branch lists once through globList",
"""    if last:
      for kind, name in walkDir(dir, relative = true):
        if globStarOk(sg, name) and globIsFile(kind, globJoin(base, name)): outp.add(globJoin(base, name))
    else:
      globWalk(base, segs, idx + 1, outp)
    for kind, name in walkDir(dir, relative = true):
      if globStarOk(sg, name) and kind == pcDir: globWalk(globJoin(base, name), segs, idx, outp)
""",
"""    let entries = globList(dir)
    if last:
      for kind, name in entries:
        if globStarOk(sg, name) and globIsFile(kind, globJoin(base, name)): outp.add(globJoin(base, name))
    else:
      globWalk(base, segs, idx + 1, outp)
    for kind, name in entries:
      if globStarOk(sg, name) and kind == pcDir: globWalk(globJoin(base, name), segs, idx, outp)
""")

p.edit("src/03d_glob.nim", "plain segment lists through globList",
"""    for kind, name in walkDir(dir, relative = true):
      if globMatchName(sg.nodes, name):
""",
"""    for kind, name in globList(dir):
      if globMatchName(sg.nodes, name):
""")

p.edit("src/22_pager_manual.nim", "manual section 6: unreadable directories",
"""  links. A pattern that ends with / lists nothing.
""",
"""  links. A pattern that ends with / lists nothing. A directory that
  cannot be read (no permission) is skipped without an error, like in a
  shell.
""")

p.run()
