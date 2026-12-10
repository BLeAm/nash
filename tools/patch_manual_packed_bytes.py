#!/usr/bin/env python3
"""
`manual-packed-bytes`: corrects two outdated statements of the manual (sized arithmetic cost, seq[byte] memory), adds test n446
(a callback that grows the seq it is mapped over) and updates the pre-merge checklist.
Run from the repository root:  python3 tools/patch_manual_packed_bytes.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("manual-packed-bytes",
          title="manual: sized arithmetic and packed seq[byte]; test n446",
          requires=["docs-bin-branch-status"])

MAN = "src/22_pager_manual.nim"
DOC = "ARCHITECTURE.md"

p.edit(MAN, "sized arithmetic: no extra call (rev 100)",
"""  is the smallest), cost one extra call per operation and
  never convert implicitly except literals (write int(b)). uint64 lives in
""",
"""  is the smallest), are a little slower than int, and
  never convert implicitly except literals (write int(b)). uint64 lives in
""")

p.edit(MAN, "seq[byte] memory (rev 104)",
"""  A seq[byte] costs one value per byte: read big
  files in chunks with a FileStream. A FileStream that is never closed
""",
"""  A seq[byte] from toBytes, readBytes, stream reads, fromHex, base64Decode
  or pack* takes one byte per element, and so do its slices and copies. One
  built by map, filter, sorted, reversed, zip, deduplicate or typed JSON
  takes one value (several bytes) per element. Read very big files in
  chunks with a FileStream. A FileStream that is never closed
""")

p.edit(DOC, "revision number", "**Revision 106** (2026-12-11).", "**Revision 107** (2026-12-11).")
p.edit(DOC, "history: rev 107",
"pre-merge checklist in 21.8.7. No source change.\n",
"pre-merge checklist in 21.8.7. No source change.\n"
"rev 107 = `manual-packed-bytes` (NOT yet run by the maintainer): manual (22) no longer says that sized arithmetic costs an extra call or that "
"every `seq[byte]` costs one value per byte; test n446, from a REPL check by the maintainer (`map` over a seq that the callback grows).\n")
p.edit(DOC, "checklist: manual and callback done",
"""* The manual (22): correct any statement that a `seq[byte]` costs one `Val` per byte.
* A callback that grows the seq it is mapped over (`xs.map(f)` where `f` calls `xs.add`) is not covered by a test.
""",
"""* Done (rev 107): the manual (22); a callback that grows the seq it is mapped over (checked in the REPL, now n446).
""")
p.edit(DOC, "test list: n446",
"* n445 (rev 105):",
"* n446 (rev 107): `xs.map(f)` where `f` appends to `xs`: the result has the length `xs` had at the start.\n"
"* n445 (rev 105):")

p.new_file("tests/new/n446_map_grows_source.nash", "callback grows the mapped seq",
"""# `map` walks the length the seq had at the start, also when the callback appends to it
var xs: seq[byte] = @[1, 2, 3]
proc f(x: byte): byte =
  for i in 0 ..< 1000:
    xs.add(x)
  x
echo xs.map(f)
echo xs.len
""")
p.new_file("tests/new/n446_map_grows_source.expected", "expected output",
"""@[1, 2, 3]
3003
""")

p.run()
