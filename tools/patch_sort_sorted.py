#!/usr/bin/env python3
"""
Patch `sort-sorted`: the core builtins `sort` / `sorted` for seq[T] and HashSet[T] (no import needed).

    sort(s: var seq[T] | var HashSet[T])                 in place, ascending, stable
    sort(s, cmp: proc(a: T, b: T): int)                  in place, own order
    sorted(xs: seq[T] | HashSet[T] [, cmp]): seq[T]      a new sorted seq

Files: 05 (cmpVals), 09 (sortableType + typing), 13 (runtime), 16 (BuiltinDocs + NashBuiltinFuncs),
       19 (SeqMethods / SetMethods), 22 (manual), ARCHITECTURE.md, tests n371-n379.
Base: the sources of branch bugfix_timesComplete_getPaths, hash e83f76d (rev 82).

Run from the repository root:  python3 tools/patch_sort_sorted.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("sort-sorted",
          title="core builtins sort / sorted for seq and HashSet",
          requires=[])

# ---------------------------------------------------------------- 05: default order of Val
p.edit("src/05_values_json.nim", "cmpVals: the default order of sort / sorted",
r"""proc isStaticFieldActive(objType: NType, activeTag: string, f: ObjectFieldDef): bool =
""",
r"""# CONTRACT(05->13): the default order of `sort` / `sorted`. 09 (`sortableType`) admits exactly the element types this proc orders:
# int, float, string (byte order, like Nim's cmp), bool (false < true), enum (member index = declaration order) and tuples of those
# (field by field). Any other kind is never reached; it compares equal.
proc cmpVals(a, b: Val): int =
  if a.kind != b.kind: return cmp(ord(a.kind), ord(b.kind))
  case a.kind
  of vkInt: result = cmp(a.vInt, b.vInt)
  of vkFloat: result = cmp(a.vFloat, b.vFloat)
  of vkStr: result = cmp(a.vStr, b.vStr)
  of vkBool: result = cmp(ord(a.vBool), ord(b.vBool))
  of vkEnum: result = cmp(a.vEnumOrd, b.vEnumOrd)
  of vkTuple:
    let n = min(a.vTup.fields.len, b.vTup.fields.len)
    for i in 0 ..< n:
      let c = cmpVals(a.vTup.fields[i].val, b.vTup.fields[i].val)
      if c != 0: return c
    result = cmp(a.vTup.fields.len, b.vTup.fields.len)
  else: result = 0

proc isStaticFieldActive(objType: NType, activeTag: string, f: ObjectFieldDef): bool =
""")

# ---------------------------------------------------------------- 09: typing
p.edit("src/09_typechecker_builtins.nim", "sortableType helper before checkBuiltinCall",
r"""proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int, viaModule = false): (bool, NType) =
""",
r"""# CONTRACT(09->05): true when `cmpVals` (05) defines the default order of `t`: int, float, string, bool, enum, tuples of those.
proc sortableType(t: NType): bool =
  if t.isNil: return false
  case t.kind
  of tkInt, tkFloat, tkStr, tkBool, tkEnum: result = true
  of tkTuple:
    result = true
    for f in t.tupFields:
      if not sortableType(f.typ): return false
  else: result = false

proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int, viaModule = false): (bool, NType) =
""")

p.edit("src/09_typechecker_builtins.nim", "typing rule of sort / sorted (after foldl)",
r"""  # Table & JsonNode operations
  of "hasKey":
""",
r"""  of "sort", "sorted":
    reqCount(1, 2)
    let t0 = argT(0)
    if not isSeqLike(t0):
      cfail("TypeError", "'" & name & "' requires seq[T] or HashSet[T], got '" & $t0 & "'", line, tc.curFile)
    if name == "sort" and not tc.isMutableLVal(args[0]):
      cfail("TypeError", "Cannot call 'sort' on immutable " & (if t0.kind == tkTable: "set" else: "seq") &
            "; declare with 'var' (or use 'sorted')", line, tc.curFile)
    let sortElem = elemOf(t0)
    if args.len == 2:
      hintLambdaTypes(args[1], @[sortElem, sortElem])
      let fn = argT(1)
      if fn.kind != tkProc or fn.procParams.len != 2 or not sameType(sortElem, fn.procParams[0].typ) or
         not sameType(sortElem, fn.procParams[1].typ) or not sameType(fn.procRet, tInt):
        cfail("TypeError", "'" & name & "' requires a compare proc(a: T, b: T): int for T = '" & $sortElem & "', got '" & $fn & "'",
              line, tc.curFile)
    elif not sortableType(sortElem):
      cfail("TypeError", "'" & name & "' needs a compare proc for elements of type '" & $sortElem &
            "' (without one, T must be int, float, string, bool, enum or a tuple of those)", line, tc.curFile)
    if name == "sort": return (true, tVoid)
    return (true, NType(kind: tkSeq, seqElem: sortElem))
  # Table & JsonNode operations
  of "hasKey":
""")

# ---------------------------------------------------------------- 13: runtime
p.edit("src/13_vm_builtins.nim", "runtime of sort / sorted (before concat)",
r"""    of "concat":
""",
r"""    of "sort", "sorted":
      # INVARIANT: the container is only changed AFTER the sort finished, so a compare proc that raises leaves it untouched.
      # NOTE(design): Nim's `sort` is a stable merge sort; a set is sorted by rebuilding its insertion order.
      let sortSrc = av(0)
      var sortItems = elemsOf(sortSrc)
      if args.len == 2:
        let sortFn = av(1).vProc
        sortItems.sort(proc (x, y: Val): int = vm.callProcVals(sortFn, @[x, y]).vInt)
      else:
        sortItems.sort(cmpVals)
      if name == "sorted":
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cloneElems(sortItems))))
      if sortSrc.kind == vkTable:
        sortSrc.vTab.data.clear()
        for x in sortItems: sortSrc.vTab.data[x] = Val(kind: vkBool, vBool: true)
      else:
        sortSrc.vSeq.data = sortItems
      return (true, Val(kind: vkVoid))
    of "concat":
""")

# ---------------------------------------------------------------- 16: docs + REPL list
p.edit("src/16_runner_docs.nim", "BuiltinDocs rows of sort / sorted",
r"""  BuiltinDoc(name: "deduplicate", sig: "deduplicate(xs: seq[T]): seq[T]", category: "Seq", desc: "A copy of `xs` without repeated elements."),
""",
r"""  BuiltinDoc(name: "deduplicate", sig: "deduplicate(xs: seq[T]): seq[T]", category: "Seq", desc: "A copy of `xs` without repeated elements."),
  BuiltinDoc(name: "sort", sig: "sort(s: var seq[T] | var HashSet[T], cmp: proc(a: T, b: T): int)", category: "Seq", desc: "Sort a seq or a set in place, ascending and stable. Without `cmp`, T must be int, float, string, bool, enum or a tuple of those (strings compare by bytes, tuples field by field); with `cmp` (negative, 0 or positive) any T works. A sorted set keeps that order as its insertion order. Descending: xs.sort((a, b) => b - a), or sorted(xs).reversed. If `cmp` raises, `s` is unchanged."),
  BuiltinDoc(name: "sorted", sig: "sorted(xs: seq[T] | HashSet[T], cmp: proc(a: T, b: T): int): seq[T]", category: "Seq", desc: "A new sorted seq (also from a set); `xs` is not changed. Same order rules as `sort`."),
""")

p.edit("src/16_runner_docs.nim", "sort / sorted in NashBuiltinFuncs",
r"""    "add", "pop", "delete", "insert", "deduplicate", "reversed", "concat", "zip",
""",
r"""    "add", "pop", "delete", "insert", "deduplicate", "reversed", "sort", "sorted", "concat", "zip",
""")

# ---------------------------------------------------------------- 19: completion after a seq / set
p.edit("src/19_completion.nim", "SeqMethods",
r"""  SeqMethods = ["len", "add", "pop", "delete", "insert", "deduplicate", "reversed", "concat", "zip",
""",
r"""  SeqMethods = ["len", "add", "pop", "delete", "insert", "deduplicate", "reversed", "sort", "sorted", "concat", "zip",
""")

p.edit("src/19_completion.nim", "SetMethods",
r"""                "items", "toSeq", "add", "pop", "del", "map", "filter", "any", "all", "foldl", "clear", "toJson",
""",
r"""                "items", "toSeq", "sort", "sorted", "add", "pop", "del", "map", "filter", "any", "all", "foldl", "clear", "toJson",
""")

# ---------------------------------------------------------------- 22: manual (lines stay <= 78 columns, check 6)
p.edit("src/22_pager_manual.nim", "manual section 7: seq line",
r"""  reversed deduplicate concat find contains count map
  filter, any, all, foldl, zip, join, len. Strings: strip split join replace
""",
r"""  reversed deduplicate concat find contains count map sort sorted
  filter, any, all, foldl, zip, join, len (sort and sorted also take a
  set: sort(xs), xs.sort((a, b) => b - a), sorted(xs)). Strings: strip
  split join replace
""")

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n371_sort_basic.nash", "sort / sorted: default order of every sortable type",
r"""# sort / sorted: default order, value semantics, empty and single element, var parameter
var a = @[5, 3, 9, 1, 3]
a.sort()
echo a
var s = @["pear", "apple", "fig", "Apple"]
s.sort()
echo s
var f = @[2.5, -1.0, 0.5]
f.sort()
echo f
var b = @[true, false, true, false]
b.sort()
echo b
type Color = enum red, green, blue
var cs = @[blue, red, green, red]
cs.sort()
echo cs
var ts = @[(2, "b"), (1, "z"), (2, "a"), (1, "a")]
ts.sort()
echo ts
let orig = @[3, 1, 2]
let copy = orig.sorted()
echo orig
echo copy
echo sorted(orig)[0]
echo sorted(@[9, 8])
var e: seq[int] = @[]
e.sort()
echo e.len
echo sorted(e).len
var one = @["x"]
one.sort()
echo one
var p = @[3, 1, 2]
var q = p
q.sort()
echo p
echo q
proc sortIt(xs: var seq[int]) =
  xs.sort()
var w = @[2, 1]
sortIt(w)
echo w
""")
p.new_file("tests/new/n371_sort_basic.expected", "expected output of n371",
r"""@[1, 3, 3, 5, 9]
@["Apple", "apple", "fig", "pear"]
@[-1.0, 0.5, 2.5]
@[false, false, true, true]
@[red, red, green, blue]
@[(1, "a"), (1, "z"), (2, "a"), (2, "b")]
@[3, 1, 2]
@[1, 2, 3]
1
@[8, 9]
0
0
@["x"]
@[3, 1, 2]
@[1, 2, 3]
@[1, 2]
""")

p.new_file("tests/new/n372_sort_cmp.nash", "sort / sorted with a compare lambda",
r"""# sort / sorted with a compare proc: descending, stability, named argument, tuples and objects
var xs = @[4, 1, 3, 2]
xs.sort((a, b) => b - a)
echo xs
xs.sort((a: int, b: int) => a - b)
echo xs
var words = @["pear", "fig", "apple", "kiwi", "plum"]
words.sort((a, b) => a.len - b.len)
echo words
let names = @["bob", "alice", "carol"]
echo sorted(names, (a, b) => (if a < b: 1 elif a > b: -1 else: 0))
echo sorted(names, cmp = (a, b) => a.len - b.len)
echo names
echo sorted(names).reversed
var people = @[(name: "bo", age: 30), (name: "al", age: 25), (name: "cy", age: 30)]
people.sort((x, y) => y.age - x.age)
for x in people: echo x.name
type Item = object
  n: int
var items = @[Item(n: 3), Item(n: 1), Item(n: 2)]
items.sort((a, b) => a.n - b.n)
for x in items: echo x.n
echo sorted(items, (a, b) => b.n - a.n)[0].n
""")
p.new_file("tests/new/n372_sort_cmp.expected", "expected output of n372",
r"""@[4, 3, 2, 1]
@[1, 2, 3, 4]
@["fig", "pear", "kiwi", "plum", "apple"]
@["carol", "bob", "alice"]
@["bob", "alice", "carol"]
@["bob", "alice", "carol"]
@["carol", "bob", "alice"]
bo
cy
al
1
2
3
3
""")

p.new_file("tests/new/n373_sort_proc_name.nash", "sort with a named proc as the compare proc",
r"""proc byLen(a, b: string): int = a.len - b.len
var words = @["ccc", "a", "bb"]
words.sort(byLen)
echo words
echo sorted(@["xx", "y"], byLen)
""")
p.new_file("tests/new/n373_sort_proc_name.expected", "expected output of n373",
r"""@["a", "bb", "ccc"]
@["y", "xx"]
""")

p.new_file("tests/new/n374_sort_set.nash", "sort / sorted on sets",
r"""var s = toHashSet(@[5, 2, 9, 2, 1])
echo s
echo sorted(s)
echo s
s.sort()
echo s
s.incl(3)
echo s
s.sort((a, b) => b - a)
echo s
echo toSeq(s)
var names = {"b", "c", "a"}
echo sorted(names)
let pairs = toHashSet(@[(2, 1), (1, 5), (1, 2)])
echo sorted(pairs)
""")
p.new_file("tests/new/n374_sort_set.expected", "expected output of n374",
r"""{5, 2, 9, 1}
@[1, 2, 5, 9]
{5, 2, 9, 1}
{1, 2, 5, 9}
{1, 2, 5, 9, 3}
{9, 5, 3, 2, 1}
@[9, 5, 3, 2, 1]
@["a", "b", "c"]
@[(1, 2), (1, 5), (2, 1)]
""")

p.new_file("tests/new/n375_sort_exception.nash", "a compare proc that raises leaves the seq unchanged",
r"""proc boom(a, b: int): int =
  if a == 2 or b == 2: raise newException(ValueError, "boom")
  a - b
var xs = @[3, 1, 2, 5]
try:
  xs.sort((a, b) => boom(a, b))
  echo "not reached"
except ValueError:
  echo "caught"
echo xs
xs.sort()
echo xs
""")
p.new_file("tests/new/n375_sort_exception.expected", "expected output of n375",
r"""caught
@[3, 1, 2, 5]
@[1, 2, 3, 5]
""")

p.new_file("tests/new/n376_sort_let_error.nash", "error: sort on a let seq",
r"""# expect-error: Cannot call 'sort' on immutable seq
let xs = @[3, 1, 2]
xs.sort()
""")
p.new_file("tests/new/n377_sort_object_error.nash", "error: no default order for objects",
r"""# expect-error: needs a compare proc
type P = object
  x: int
var ps = @[P(x: 2), P(x: 1)]
ps.sort()
""")
p.new_file("tests/new/n378_sort_cmp_type_error.nash", "error: compare proc must return int",
r"""# expect-error: requires a compare proc
var xs = @[3, 1, 2]
xs.sort((a, b) => a > b)
""")
p.new_file("tests/new/n379_sorted_string_error.nash", "error: sorted needs a seq or a set",
r"""# expect-error: requires seq[T] or HashSet[T]
echo sorted("abc")
""")

# ---------------------------------------------------------------- ARCHITECTURE.md (rule R8)
p.edit("ARCHITECTURE.md", "revision line",
r"""**Revision 79** (2026-12-07). History:""",
r"""**Revision 83** (2026-12-08). History:""")

p.edit("ARCHITECTURE.md", "history entry rev 83",
r"""until the maintainer regenerates it.
> Audience:""",
r"""until the maintainer regenerates it;
rev 83 = `sort-sorted`: the core builtins `sort` (in place) and `sorted` (a new seq) for `seq[T]` and `HashSet[T]`, no import needed; default order for int, float, string, bool, enum and tuples of those, or a compare proc `proc(a: T, b: T): int`; `cmpVals` (05), `sortableType` + typing (09), runtime (13), `BuiltinDocs` rows + `NashBuiltinFuncs` (16), `SeqMethods` / `SetMethods` (19), manual section 7 (22), tests n371-n379 (9 tests, not yet run by the maintainer: expected `run_tests.py` 293 + 9 = 302 passed; `check_sync.py` expected in sync: 48 lexer words, 247 + 2 = 249 builtins typed, 253 + 2 = 255 documented rows).
> Audience:""")

p.edit("ARCHITECTURE.md", "section 9: sort / sorted paragraph",
r"""**Unicode (13, `from std/unicode import nil` in `nash.nim`""",
r"""**sort / sorted (05, 09, 13, 16, 19):** `sort(s, cmp)` sorts a `var seq[T]` or `var HashSet[T]` in place (a void builtin, receiver must satisfy `isMutableLVal` like `add`), `sorted(xs, cmp)` returns a NEW `seq[T]` (also from a set; `xs` is never changed), UFCS and `xs.sorted` without parentheses work as for every builtin. `cmp` is optional. Without it `sortableType` (09) accepts only int, float, string, bool, enum and tuples whose fields are all sortable, and `cmpVals` (05) orders them (strings by bytes like Nim's `cmp`, enums by member index = declaration order, tuples field by field); any other element type (objects, seqs, tables, JSON) is a TypeError `needs a compare proc` (a `Rune` is a string, so it sorts). With `cmp` the lambda gets its parameter types from `hintLambdaTypes(args[1], @[T, T])`, so `xs.sort((a, b) => b - a)` works; the proc must return `int` (negative, 0, positive). The sort is Nim's stable merge sort (`algorithm.sort`). INVARIANT (13): the container is only written AFTER the sort finished (the copy is sorted, then stored), so a compare proc that raises leaves it unchanged. A set is sorted by clearing it and re-inserting the sorted elements: its insertion order (the only order a Nash set has) becomes the sorted order, later `incl` calls append. NOT done on purpose: Nim's `order = Descending` / `SortOrder` (a new enum would be registered in `newTypeChecker`, 08; use `sorted(xs).reversed` or a compare lambda) and a `cmp` builtin; a user-defined `<` on an object is NOT used by the default order (pass a compare proc). The names are core (not in the 08b registry).

**Unicode (13, `from std/unicode import nil` in `nash.nim`""")

p.edit("ARCHITECTURE.md", "section 12: test index",
r"""the part after `***`.
* A test that uses `times`""",
r"""the part after `***`.
* n371-n379 (`sort` / `sorted`): n371 default order of every sortable type, value semantics, empty / single element, a `var` parameter; n372 compare lambdas (descending, stability by length, named argument `cmp =`, named tuples, objects); n373 a named proc as the compare proc (`words.sort(byLen)`); n374 sets (`sorted(set)` leaves the set alone, `sort(set)` rewrites its insertion order); n375 a compare proc that raises leaves the seq unchanged; n376-n379 are error tests (`let` receiver, objects without a compare proc, a compare proc that returns bool, `sorted` of a string).
* A test that uses `times`""")

p.edit("ARCHITECTURE.md", "section 15: known looseness of sort",
r"""* Named arguments: for builtins the names and defaults come from""",
r"""* `sort` / `sorted`: no `order` / `SortOrder` argument and no `cmp` builtin (descending = `sorted(xs).reversed` or a compare lambda; for strings write `(a, b) => (if a < b: 1 elif a > b: -1 else: 0)`); the default order ignores a user-defined `<` (objects need a compare proc); NaN floats compare inconsistently (as with Nim's `cmp`); `sorted` of a set returns a seq, not a set.
* Named arguments: for builtins the names and defaults come from""")

p.edit("ARCHITECTURE.md", "section 17: decision log row",
r"""would differ from `walkFiles` |
""",
r"""would differ from `walkFiles` |
| (rev 83, section 9) `sort` / `sorted` are core builtins (no import) for seq AND set; the default order exists only for int, float, string, bool, enum and tuples of those (`sortableType` / `cmpVals`), everything else needs a compare proc; `sorted` returns a seq, `sort` of a set rewrites its insertion order; the sort runs on a copy and the container is written afterwards | Nim's `sort` / `sorted` are core `algorithm` procs, so no gate (20.2 item 9 keeps `re` / `sets` / `os` core too); a set has only its insertion order, so sorting it in place is the one meaningful reading, and a seq result of `sorted` is what Nim's `sorted(toSeq(s))` gives; no `<` lookup for user types because it would need the `tryUserBinary` machinery inside the builtin typing rule (09) and a VM call per comparison; the copy keeps a raising compare proc from leaving a half-merged seq |
""")

p.run()
