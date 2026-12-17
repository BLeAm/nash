#!/usr/bin/env python3
"""
Round P2 of section 24 (F6, D5): skip the `vm.types` lookups of `ekDot` / `ekCall` when they cannot succeed.

Run from the repository root:
    python3 tools/patch_perf-2-vm-types-guard.py --dry-run
    python3 tools/patch_perf-2-vm-types-guard.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("perf-2-vm-types-guard",
          title="guard the vm.types lookups of ekDot / ekCall (24, P2)",
          requires=["docs-perf-1-green"])

# base: aab25ed + perf-1-range-in-case + perf-1-fix-tests + docs-perf-1-green (rev 132)

# ---------------------------------------------------------------- src/14_vm_eval.nim

p.edit("src/14_vm_eval.nim", "F6: ekDot looks up a type name only for an unbound identifier",
"""  of ekDot:
    if e.dotTarget.kind == ekIdent and e.dotTarget.identName in vm.types:
""",
"""  of ekDot:
    # CONTRACT(10->14): the checker binds an identifier it reads as a value (`bindIdent` sets `vaKind`); a type name (`Color.red`)
    # stays vaUnresolved. So a bound target never needs the string lookup in `vm.types` (24.3 D5).
    if e.dotTarget.kind == ekIdent and e.dotTarget.vaKind == vaUnresolved and e.dotTarget.identName in vm.types:
""")

p.edit("src/14_vm_eval.nim", "F6: ekCall looks up a constructor only for a non-user call of an unbound identifier",
"""  of ekCall:
    if e.callTarget.kind == ekIdent and e.callTarget.identName in vm.types:
""",
"""  of ekCall:
    # A user proc call (`callUser`) and a call through a variable are never object constructors (24.3 D5).
    if not e.callUser and e.callTarget.kind == ekIdent and e.callTarget.vaKind == vaUnresolved and
       e.callTarget.identName in vm.types:
""")

# ---------------------------------------------------------------- tests (hand-computed)

p.new_file("tests/new/n538_enum_type_access.nash", "Type.member of an enum",
"""# n538: `Color.red` still resolves after the vm.types guard
type Color = enum
  red, green, blue
let c = Color.green
echo c == Color.green
echo c == Color.red
proc pick(n: int): Color =
  if n == 0:
    return Color.red
  return Color.blue
proc name(x: Color): string =
  case x
  of red:
    return "R"
  of green:
    return "G"
  else:
    return "B"
echo name(pick(0)), name(c), name(pick(1))
var hits = 0
for i in 0 ..< 5:
  if pick(i) == Color.blue:
    hits += 1
echo hits
""")
p.new_file("tests/new/n538_enum_type_access.expected", "expected output of n538",
"""true
false
RGB
4
""")

p.new_file("tests/new/n539_object_constructors.nash", "object and variant constructors",
"""# n539: object constructors still resolve after the vm.types guard
type Point = object
  x: int
  y: int
type Kind = enum
  kNum, kText
type Node = object
  case kind: Kind
  of kNum:
    num: int
  of kText:
    text: string
let p = Point(x: 1, y: 2)
echo p.x, " ", p.y
proc mk(n: int): Point =
  return Point(x: n, y: n * 2)
var sum = 0
for i in 0 ..< 4:
  let q = mk(i)
  sum += q.x + q.y
echo sum
let a = Node(kind: Kind.kNum, num: 7)
let b = Node(kind: kText, text: "hi")
echo a.num, " ", b.text
""")
p.new_file("tests/new/n539_object_constructors.expected", "expected output of n539",
"""1 2
18
7 hi
""")

p.new_file("tests/new/n540_var_named_like_type.nash", "a local variable with the name of an object type",
"""# n540: a local variable named like an object type is read as the variable
type Point = object
  x: int
  y: int
proc f(): int =
  let Point = (x: 40, y: 2)
  return Point.x + Point.y
echo f()
let p = Point(x: 1, y: 2)
echo p.x + p.y
""")
p.new_file("tests/new/n540_var_named_like_type.expected", "expected output of n540",
"""42
3
""")

p.new_file("tests/new/n541_calls_and_fields.nash", "calls and field reads in loops",
"""# n541: user calls, builtin calls, calls through a variable and field reads
proc add2(a: int, b: int): int =
  return a + b
proc fib(n: int): int =
  if n < 2:
    return n
  return fib(n - 1) + fib(n - 2)
let xs = @[1, 2, 3]
let t = (a: 5, b: 6)
let tab = {"k": 1, "m": 2}
let g = add2
var total = 0
for i in 0 ..< 3:
  total = add2(total, len(xs))
  total += xs.len + t.a + t.b + tab.len
  total += int(float(i))
  total += g(i, 1)
echo total
echo fib(10)
""")
p.new_file("tests/new/n541_calls_and_fields.expected", "expected output of n541",
"""66
55
""")

# ---------------------------------------------------------------- benches

p.new_file("tests/bench/call_user.nash", "bench: recursive user calls",
"""import times
proc fib(n: int): int =
  if n < 2:
    return n
  return fib(n - 1) + fib(n - 2)
let t0 = epochTime()
echo fib(27)
echo "seconds: ", epochTime() - t0
""")

p.new_file("tests/bench/dot_len.nash", "bench: field reads in a loop",
"""import times
type Point = object
  x: int
  y: int
let xs = @[1, 2, 3]
let p = Point(x: 1, y: 2)
let t0 = epochTime()
var total = 0
var i = 0
while i < 1000000:
  total += xs.len + p.x + p.y
  i += 1
echo total
echo "seconds: ", epochTime() - t0
""")

# ---------------------------------------------------------------- docs (R8)

p.edit("ARCHITECTURE.md", "revision line",
"""**Revision 132** (2026-12-18).""",
"""**Revision 133** (2026-12-18).""")

p.edit("docs/HISTORY.md", "history entry rev 133",
"""Bench `range_in` not reported.""",
"""Bench `range_in` not reported.
* **Rev 133** (2026-12-18), `perf-2-vm-types-guard` (round P2): `ekDot` looks in `vm.types` only for a `vaUnresolved` target; `ekCall` only when `callUser` is false and the target is `vaUnresolved` (14). Tests n538-n541, benches `call_user`, `dot_len`. Not built by the author.""")

p.edit("docs/STATUS.md", "work board row for the perf tune",
"""P1 done (rev 131, confirmed green; bench not reported); P2 open;""",
"""P1 done (rev 131, confirmed green); P2 patch delivered (rev 133, not yet built or run);""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.7 status board: P2",
"""| P2 | `perf-2-vm-types-guard` | open |""",
"""| P2 | `perf-2-vm-types-guard` | patch delivered (rev 133); not built or run by the author |""")

p.edit("docs/roadmaps/24-perf-tune.md", "24.9 notes of P2 and the P1 bench",
"""gate H needs them.""",
"""gate H needs them.
* **`range_in` measured by the maintainer (after P1):** 1000 hits, 0.159 s, max RSS 4896 KB. There is no "before" number: `nash_latest` was already the P1 binary.
* **P2 (rev 133).** Guards of D5 only. A builtin call such as `float(i)` still does the lookup (its target is `vaUnresolved` and `callUser` is false). Assumption, from the `bindIdent` contract and NOT from reading all of 10: the checker never binds an identifier that it reads as a type name (n538, n539 fail if it does). Behaviour (R5): a variable that the checker binds now wins at run time over a type of the same name. Keep the P1 binary as `nash_latest` before building P2.""")

p.run()
