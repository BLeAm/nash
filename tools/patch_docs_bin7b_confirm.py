#!/usr/bin/env python3
"""
`docs-bin7b-confirm`: records the green run and the memory result of 21.8 round C2; adds test n445. No source change.
Written against ARCHITECTURE.md rev 104 as left by tools/patch_bin7b_packed_bytes.py.
Run from the repository root:  python3 tools/patch_docs_bin7b_confirm.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-bin7b-confirm",
          title="record the green run and memory result of C2; add test n445",
          requires=["bin-7b-packed-bytes"])

DOC = "ARCHITECTURE.md"

p.edit(DOC, "revision number", "**Revision 104** (2026-12-11).", "**Revision 105** (2026-12-11).")
p.edit(DOC, "history: rev 105",
"the memory result is measured by the maintainer (`mem_after.txt`, 21.8.5).\n",
"the memory result is measured by the maintainer (`mem_after.txt`, 21.8.5).\n"
"rev 105 = docs and one test, `docs-bin7b-confirm`: `bin-7b-packed-bytes` (rev 104) confirmed green by the maintainer (366 passed, 0 failed, "
"0 skipped; `check_sync.py` in sync: 48 lexer words, 322 builtins typed, 328 documented rows); memory after C2 recorded in 21.8.5; test n445 "
"(not yet run). No source change.\n")
p.edit(DOC, "last verified state",
"Last verified state (rev 103, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 362 passed",
"Last verified state (rev 104, reported by the maintainer): `python3 run_tests.py --nash <binary>` reports 366 passed")
p.edit(DOC, "test list: n445",
"* n440 (21.8 round C1, rev 103):",
"* n445 (rev 105): edge cases of a packed `seq[byte]`: `zip`, insert at the start / end / into an empty seq, delete first / last, self-append,\n"
"  writes during a `for` loop, pop to empty, nested `seq[seq[byte]]` copies, an empty literal `@[]`.\n"
"* n440 (21.8 round C1, rev 103):")
p.edit(DOC, "21.8.5: memory result",
"* **Memory measurement (maintainer).** Repeat the baseline command of C1 on the new build and save it as `mem_after.txt`; the expected maximum RSS is about 10 MB for the data plus the interpreter baseline plus one transient copy while the file is read (`readFile`-style string, then `newBytesVal` moves it).\n",
"* **Confirmed green** (maintainer): 366 passed, 0 failed, 0 skipped.\n"
"* **Memory after C2** (maintainer, same script and command as the baseline): maximum RSS 24360 KB (baseline 260232 KB, 10.7 times less), "
"user 0.00 s, system 0.01 s, elapsed 0.01 s (baseline 0.08 / 0.11 / 0.19), 5320 minor page faults (baseline 64202). The RSS includes the "
"interpreter, so it is not the cost per element. The difference, 235872 KB for 10240 KiB of input, is about 23 bytes per element, which "
"fits 24 -> 1 (inferred; `sizeof(Val)` itself was never printed).\n")
p.edit(DOC, "21.8.7: C2 done",
"| C2 | `bin-7b-packed-bytes` | delivered (rev 104, base `988d8f5` + C1), NOT yet run (expected 366 passed) | n441, n442, n443, n444 | 21.8.5 (\"C2 as delivered\"); invariants I1-I5 (D8); memory result pending (`mem_after.txt`) |",
"| C2 | `bin-7b-packed-bytes` | done (rev 104, base `988d8f5` + C1), confirmed green: 366 passed, 0 failed, 0 skipped; check_sync 322 typed / 328 rows; max RSS 260232 -> 24360 KB | n441, n442, n443, n444; n445 (rev 105) | 21.8.5 (\"C2 as delivered\"); invariants I1-I5 (D8) |")
p.edit(DOC, "14.9 work board", "C2 delivered (rev 104), NOT yet run;", "C2 done (rev 104, confirmed green);")

p.new_file("tests/new/n445_packed_edges.nash", "packed seq[byte] edge cases",
r'''# 21.8 round C2: edge cases of a packed seq[byte]
let p = fromHex("010203")
var a = p
let z = zip(a, p)
echo z.len
echo a == p
a.insert(0, 0)
a.insert(9, 4)
echo a
a.delete(4)
a.delete(0)
echo a
a.add(a)
echo toHex(a)
var q = p
var seen = 0
for x in q:
  if x == 1:
    q[2] = 7
    q.add(8)
  seen = seen * 10 + int(x)
echo seen
echo q
var e = p
echo e.pop()
echo e.pop()
echo e.pop()
echo e
var nothing: seq[byte]
echo e == nothing
e.insert(5, 0)
e.insert(6, 1)
echo e
var rows: seq[seq[byte]] = @[]
rows.add(p)
var rows2 = rows
rows2[0][0] = 99
echo rows[0]
echo rows2[0]
var l: seq[byte] = @[]
l.add(1)
echo l == p[0 .. 0]
echo p
''')
p.new_file("tests/new/n445_packed_edges.expected", "expected output",
"""3
true
@[0, 1, 2, 3, 9]
@[1, 2, 3]
010203010203
127
@[1, 2, 7, 8]
3
2
1
@[]
true
@[5, 6]
@[1, 2, 3]
@[99, 2, 3]
true
@[1, 2, 3]
""")

p.run()
