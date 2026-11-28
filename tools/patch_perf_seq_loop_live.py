#!/usr/bin/env python3
"""
`for x in someSeq:` no longer copies the whole seq before the first iteration.

Before: `let seqSnapshot = it.vSeq.data` copied the seq (every element, string elements deep) so that the body could
change the seq without disturbing the loop. Now the loop walks the live seq by index with the length fixed at loop start.

Behaviour change (R5): items APPENDED by the body are still not visited (same as before), but an element that the
body overwrites at a LATER index is now seen with its new value, and a seq shrunk by the body ends the loop early
(it used to iterate the old snapshot). Nim itself rejects modifying a seq while iterating it.
Tables are still iterated over a snapshot of their entries (a table cannot be walked safely while it changes).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-seq-loop-live",
          title="for-in over a seq: no snapshot copy",
          requires=["perf-ufcs-args-cache"])

p.edit("src/15_vm_exec.nim", "seq loop walks the live seq by index",
r"""      let seqSnapshot = it.vSeq.data
      for idx, item in seqSnapshot:
""",
r"""      # NOTE(design): walks the live seq by index, length fixed at loop start (no copy of the whole seq).
      let seqRef = it.vSeq
      let seqLen = seqRef.data.len
      var idx = -1
      while true:
        inc idx
        if idx >= seqLen or idx >= seqRef.data.len: break
        let item = seqRef.data[idx]
""")

p.new_file("tests/new/n95_seq_loop_live.nash", "seq loops: append in body, string items, index loop",
r"""var xs = @[1, 2, 3]
var n = 0
for x in xs:
  xs.add(x * 10)
  n += 1
echo n
echo xs
var words = @["a", "bb", "ccc"]
var total = 0
for w in words:
  total += w.len
echo total
for i, w in words:
  echo i, w
""")

p.new_file("tests/new/n95_seq_loop_live.expected", "expected output of n95 (hand computed)",
"""3
@[1, 2, 3, 10, 20, 30]
6
0a
1bb
2ccc
""")

p.edit("ARCHITECTURE.md", "section 7: seq loops",
r"""Loops, blocks, `try` propagate non-`sigNone` signals.""",
r"""Loops, blocks, `try` propagate non-`sigNone` signals. `for x in <seq>` walks the live seq by index with the length
  fixed at loop start (no copy; items appended by the body are not visited); tables are still iterated over a snapshot of their entries.""")

p.edit("ARCHITECTURE.md", "decision log row",
r"""a per-site cache removes the per-call allocation |
""",
r"""a per-site cache removes the per-call allocation |
| `for x in <seq>` iterates the live seq (length fixed at start) instead of a copy; tables keep the snapshot | copying a big seq (strings deep) before every loop was costly; Nim forbids changing a seq while iterating it |
""")

p.edit("ARCHITECTURE.md", "test index",
r"""n94 builtin method-call cache.""",
r"""n94 builtin method-call cache, n95 seq loops.""")

p.run()
