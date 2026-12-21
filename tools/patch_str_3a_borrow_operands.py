#!/usr/bin/env python3
"""Roadmap 26 S3a (str-3a-borrow-operands): borrowed reads of string fields / elements and in read-only builtins."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-3a-borrow-operands",
          title="26 S3a: borrowed string operands (fields, elements, read-only builtins)",
          requires=[])

# base commit seen by the author: 1c8aa32 (branch perf-string-read)

p.edit('src/13_vm_builtins.nim', 'borrow helpers (moved from 14, plus field / element operands)',
r'''# Evaluates a builtin's argument; the receiver (first argument) may not be nil.
''',
r'''# ---- 26 S2 / S3a: borrowed reads of strings (roadmap 26, option A); used by 13 (builtins) and 14 (index, slice, len) ----
# INVARIANT 1: every other operand (index, bounds, needle) is evaluated BEFORE the borrow that is used. The fast paths only run when
#   those operands cannot run user code or assign a variable, so `s[f()]` keeps today's order via the general path (n674).
# INVARIANT 2: a borrowed pointer lives inside one evalExpr / evalBuiltin branch; nothing that can run user code, push a frame or
#   grow `vm.regs` / `vm.globals` / the owning seq or object happens while it is held.
# INVARIANT 3: a borrowed value is never stored or returned; the branches build a fresh `Val`.
# INVARIANT 4: anything else (captured variable, nested target, table, tuple, variant object, converter, call, non-string) goes
#   through `evalExpr`, which also reports every error of the operand.
proc strReadVar(e: Expr): bool {.inline.} =
  ## A plain local / global variable: reading it runs no user code and cannot fail.
  e.kind == ekIdent and e.vaKind in {vaLocal, vaGlobal}

proc strReadSlot(vm: VM, fp: int, e: Expr): ptr Val {.inline.} =
  ## Borrow the slot of a `strReadVar` expression without copying its `Val` (INVARIANT 2, 3).
  if e.vaKind == vaLocal: addr vm.regs[fp + e.vaSlot] else: addr vm.globals[e.vaSlot]

proc strReadPureInt(e: Expr): bool =
  ## An index / bound whose evaluation runs no user code and assigns nothing: int literal, variable, `len` of a string
  ## variable, built-in int arithmetic.
  case e.kind
  of ekInt: true
  of ekIdent: e.vaKind in {vaLocal, vaGlobal, vaOuterLocal}
  of ekDot:
    e.dotField == "len" and strReadVar(e.dotTarget) and not e.dotTarget.typ.isNil and e.dotTarget.typ.kind == tkStr
  of ekBinary:
    e.wrapBits == 0 and e.fastOp in {fboAddInt, fboSubInt, fboMulInt, fboDivInt, fboModInt} and
      strReadPureInt(e.binLeft) and strReadPureInt(e.binRight)
  else: false

proc strOperand(vm: VM, fp: int, curClosure: ProcRef, e: Expr): ptr Val =
  ## The string Val named by `s`, `obj.field` or `xs[i]` (`s`, `obj`, `xs` plain variables), read in place.
  ## nil = not borrowable: the caller takes its general path.
  if strReadVar(e):
    let p = vm.strReadSlot(fp, e)
    if p[].kind == vkStr: return p
  elif e.kind == ekDot and strReadVar(e.dotTarget):
    let o = vm.strReadSlot(fp, e.dotTarget)
    # variant objects keep the general path: it checks that the field is active
    if o[].kind == vkObject and o[].vObj.typ.discName.len == 0 and o[].vObj.fields.hasKey(e.dotField):
      let i = o[].vObj.fields.findField(e.dotField)
      if o[].vObj.fields.items[i].val.kind == vkStr: return addr o[].vObj.fields.items[i].val
  elif e.kind == ekIndex and strReadVar(e.idxTarget) and vm.strReadSlot(fp, e.idxTarget)[].kind == vkSeq and
       strReadPureInt(e.idxExpr):
    let k = vm.evalExpr(fp, curClosure, e.idxExpr).vInt
    let xs = vm.strReadSlot(fp, e.idxTarget)[].vSeq
    let i = if e.idxFromBack: sqLen(xs) - k else: k
    if not xs.isPacked and i >= 0 and i < xs.data.len and xs.data[i].kind == vkStr: return addr xs.data[i]
  return nil

proc strReadPair(vm: VM, fp: int, curClosure: ProcRef, args: seq[Expr]): tuple[hay: ptr Val, needle: Val] =
  ## Two-argument string builtins (`find`, `contains`, ...): borrowed receiver plus a string needle that is a literal or a
  ## variable. `hay == nil` = take the general path (regex, seq, call, ...).
  if args.len != 2 or not (args[1].kind == ekStr or strReadVar(args[1])): return
  if vm.strOperand(fp, curClosure, args[0]).isNil: return
  result.needle = vm.evalExpr(fp, curClosure, args[1])
  if result.needle.kind == vkStr:
    result.hay = vm.strOperand(fp, curClosure, args[0])     # borrowed AFTER the needle (INVARIANT 1)

# Evaluates a builtin's argument; the receiver (first argument) may not be nil.
''')

p.edit('src/13_vm_builtins.nim', 'borrowed len',
r'''    of "len":
      let v = av(0)
      let n = case v.kind
        of vkStr: v.vStr.len
''',
r'''    of "len":
      if args.len == 1:
        let p = vm.strOperand(fp, curClosure, args[0])
        if not p.isNil: return (true, Val(kind: vkInt, vInt: p[].vStr.len))
      let v = av(0)
      let n = case v.kind
        of vkStr: v.vStr.len
''')

p.edit('src/13_vm_builtins.nim', 'borrowed ord',
r'''    of "ord":
      let v = av(0)
      let n = case v.kind
        of vkEnum:''',
r'''    of "ord":
      if args.len == 1:
        let p = vm.strOperand(fp, curClosure, args[0])
        # empty string and non-ASCII keep the general path (error message, rune decoding)
        if not p.isNil and p[].vStr.len > 0 and ord(p[].vStr[0]) < 0x80:
          return (true, Val(kind: vkInt, vInt: ord(p[].vStr[0])))
      let v = av(0)
      let n = case v.kind
        of vkEnum:''')

p.edit('src/13_vm_builtins.nim', 'borrowed startsWith',
r'''    of "startsWith":
      let a = av(0).vStr; let b = av(1)
''',
r'''    of "startsWith":
      let (hay, needle) = vm.strReadPair(fp, curClosure, args)
      if not hay.isNil: return (true, Val(kind: vkBool, vBool: hay[].vStr.startsWith(needle.vStr)))
      let a = av(0).vStr; let b = av(1)
''')

p.edit('src/13_vm_builtins.nim', 'borrowed endsWith',
r'''    of "endsWith":
      let a = av(0).vStr; let b = av(1)
''',
r'''    of "endsWith":
      let (hay, needle) = vm.strReadPair(fp, curClosure, args)
      if not hay.isNil: return (true, Val(kind: vkBool, vBool: hay[].vStr.endsWith(needle.vStr)))
      let a = av(0).vStr; let b = av(1)
''')

p.edit('src/13_vm_builtins.nim', 'borrowed find',
r'''    of "find":
      let a = av(0); let b = av(1)
''',
r'''    of "find":
      let (hay, needle) = vm.strReadPair(fp, curClosure, args)
      if not hay.isNil: return (true, Val(kind: vkInt, vInt: hay[].vStr.find(needle.vStr)))
      let a = av(0); let b = av(1)
''')

p.edit('src/13_vm_builtins.nim', 'borrowed contains',
r'''    of "contains":
      let a = av(0); let b = av(1)
''',
r'''    of "contains":
      let (hay, needle) = vm.strReadPair(fp, curClosure, args)
      if not hay.isNil: return (true, Val(kind: vkBool, vBool: needle.vStr in hay[].vStr))
      let a = av(0); let b = av(1)
''')

p.edit('src/13_vm_builtins.nim', 'borrowed count',
r'''    of "count":
      let a = av(0); let b = av(1)
''',
r'''    of "count":
      let (hay, needle) = vm.strReadPair(fp, curClosure, args)
      if not hay.isNil: return (true, Val(kind: vkInt, vInt: hay[].vStr.count(needle.vStr)))
      let a = av(0); let b = av(1)
''')

p.edit('src/14_vm_eval.nim', 'remove the S2 helpers (now in 13)',
r'''# ---- 26 S2 (str-2-borrow-index): borrowed read of a string variable (roadmap 26, option A) ----
# INVARIANT 1: every other operand (index, bounds) is evaluated BEFORE the borrow. The fast paths only run when those operands
#   cannot run user code or assign a variable (`strReadPureInt`), so `s[f()]` keeps today's order via the general path (n674).
# INVARIANT 2: a borrow (`strReadSlot`) lives inside one evalExpr branch; nothing that can run user code, push a frame or grow
#   `vm.regs` / `vm.globals` happens while the pointer is held.
# INVARIANT 3: a borrowed value is never stored or returned; the branches build a fresh `Val` (one char, a slice, an int).
# INVARIANT 4: anything else (captured variable, field, element, converter, call, non-string slot) goes through `evalExpr` as before.
proc strReadVar(e: Expr): bool {.inline.} =
  ## A plain local / global variable: reading it runs no user code and cannot fail.
  e.kind == ekIdent and e.vaKind in {vaLocal, vaGlobal}

proc strReadSlot(vm: VM, fp: int, e: Expr): ptr Val {.inline.} =
  ## Borrow the slot of a `strReadVar` expression without copying its `Val` (INVARIANT 2, 3).
  if e.vaKind == vaLocal: addr vm.regs[fp + e.vaSlot] else: addr vm.globals[e.vaSlot]

proc strReadPureInt(e: Expr): bool =
  ## An index / bound whose evaluation runs no user code and assigns nothing: int literal, variable, built-in int arithmetic.
  case e.kind
  of ekInt: true
  of ekIdent: e.vaKind in {vaLocal, vaGlobal, vaOuterLocal}
  of ekBinary:
    e.wrapBits == 0 and e.fastOp in {fboAddInt, fboSubInt, fboMulInt, fboDivInt, fboModInt} and
      strReadPureInt(e.binLeft) and strReadPureInt(e.binRight)
  else: false

''',
r'''''')

p.edit('src/14_vm_eval.nim', 'index: variable, field and element operands',
r'''    # 26 S2: `s[i]` on a string variable with a pure index reads the slot in place (INVARIANT 1-4 above evalExpr).
    if strReadVar(e.idxTarget) and vm.strReadSlot(fp, e.idxTarget)[].kind == vkStr and strReadPureInt(e.idxExpr):
      let k = vm.evalExpr(fp, curClosure, e.idxExpr)
      let p = vm.strReadSlot(fp, e.idxTarget)      # borrowed AFTER the index (INVARIANT 1)
      let idx = if e.idxFromBack: p[].vStr.len - k.vInt else: k.vInt
      if idx < 0 or idx >= p[].vStr.len:
        rfail("String index " & $idx & " out of bounds", e.line, "IndexDefect")
      return Val(kind: vkStr, vStr: $p[].vStr[idx])
''',
r'''    # 26 S2 / S3a: `x[i]` with a borrowable string `x` and a pure index reads it in place (INVARIANT 1-4 in 13).
    if e.idxTarget.kind in {ekIdent, ekDot, ekIndex} and strReadPureInt(e.idxExpr) and
       not vm.strOperand(fp, curClosure, e.idxTarget).isNil:
      let k = vm.evalExpr(fp, curClosure, e.idxExpr)
      let p = vm.strOperand(fp, curClosure, e.idxTarget)    # borrowed AFTER the index (INVARIANT 1)
      let idx = if e.idxFromBack: p[].vStr.len - k.vInt else: k.vInt
      if idx < 0 or idx >= p[].vStr.len:
        rfail("String index " & $idx & " out of bounds", e.line, "IndexDefect")
      return Val(kind: vkStr, vStr: $p[].vStr[idx])
''')

p.edit('src/14_vm_eval.nim', 'slice: variable, field and element operands',
r'''    # 26 S2: `s[a .. b]` on a string variable with pure bounds copies only the slice (INVARIANT 1-4 above evalExpr).
    # Bounds logic is the same as the general path below.
    if strReadVar(e.slTarget) and vm.strReadSlot(fp, e.slTarget)[].kind == vkStr and
       strReadPureInt(e.slStart) and strReadPureInt(e.slEnd):
      let sRaw = vm.evalExpr(fp, curClosure, e.slStart).vInt
      let eRaw = vm.evalExpr(fp, curClosure, e.slEnd).vInt
      let p = vm.strReadSlot(fp, e.slTarget)       # borrowed AFTER the bounds (INVARIANT 1)
''',
r'''    # 26 S2 / S3a: `x[a .. b]` with a borrowable string `x` and pure bounds copies only the slice (INVARIANT 1-4 in 13).
    # Bounds logic is the same as the general path below.
    if e.slTarget.kind in {ekIdent, ekDot, ekIndex} and strReadPureInt(e.slStart) and strReadPureInt(e.slEnd) and
       not vm.strOperand(fp, curClosure, e.slTarget).isNil:
      let sRaw = vm.evalExpr(fp, curClosure, e.slStart).vInt
      let eRaw = vm.evalExpr(fp, curClosure, e.slEnd).vInt
      let p = vm.strOperand(fp, curClosure, e.slTarget)     # borrowed AFTER the bounds (INVARIANT 1)
''')

p.edit('src/14_vm_eval.nim', 'len: variable, field and element operands',
r'''    # 26 S2: `s.len` of a string variable reads the slot in place (same result as the `len` branch below; INVARIANT 2, 3).
    if e.dotField == "len" and strReadVar(e.dotTarget):
      let p = vm.strReadSlot(fp, e.dotTarget)
      if p[].kind == vkStr: return Val(kind: vkInt, vInt: p[].vStr.len)
''',
r'''    # 26 S2 / S3a: `x.len` of a borrowable string reads it in place (same result as the `len` branch below; INVARIANT 2, 3).
    if e.dotField == "len" and e.dotTarget.kind in {ekIdent, ekDot, ekIndex}:
      let p = vm.strOperand(fp, curClosure, e.dotTarget)
      if not p.isNil: return Val(kind: vkInt, vInt: p[].vStr.len)
''')

p.edit('docs/roadmaps/26-perf-string-read.md', '26.6: split S3',
r'''| S3 | `str-3-borrow-rest` | The other paths S1 proved: read-only string builtins, `for`, parameters, field / element operands. Split into 3a / 3b if too big. Tests n685-n689. | 05, 12, 13, 14, 15 (current); what S1 listed |
''',
r'''| S3a | `str-3a-borrow-operands` | Read-only string builtins; field / element operands; `len` of a string inside a pure index. Tests n685-n687. Details in 26.6.1. | 05, 13, 14 (current) |
| S3b | `str-3b-borrow-exec` | What needs 12 / 15: parameters, `for` guard, string reads in 15; then the gate. Tests n688-n689. Details in 26.6.2. | 12, 13, 14, 15 (current), S3a results |
''')

p.edit('docs/roadmaps/26-perf-string-read.md', '26.6.1 / 26.6.2',
r'''## 26.7 Status board''',
r'''### 26.6.1 S3a `str-3a-borrow-operands` (files 13, 14; base `1c8aa32`)

Scope:

* The borrow helpers move from 14 to 13 (13 is included first), with the same `INVARIANT` comments.
* `strOperand`: borrows `s`, `obj.field` and `xs[i]`, where `s` / `obj` / `xs` are local or global variables. Used by
  `x[i]`, `x[a .. b]`, `x.len` (14) and `len`, `ord`, `find`, `contains`, `count`, `startsWith`, `endsWith` (13).
* Two-argument builtins borrow only if the needle is a string literal or a variable.
* `strReadPureInt` accepts `s.len` of a string variable, so `s[s.len - 1]` is borrowed.

Not borrowed (general path, as before): deeper targets (`a.b.c`, `xs[i].text`, `obj.lines[i]`), tuple fields, table values,
variant objects, captured variables, regex needles, the `in` operator, builtins that produce O(n) output (`split`, `replace`, ...).

Done when: n685-n687 and all old tests pass; `str_field`, `str_elem`, `str_find` scale at most x2.5 with `--scale 40`
(if `str_find` stays at about x4, its bench case uses an operation that is not listed above: send `bench_kit/cases/str_find.*`).

### 26.6.2 S3b `str-3b-borrow-exec` (files 12, 13, 14, 15)

Start only after S3a is green. Send S3a's test result, the scaling and compare output, the sources after the merge and
`bench_kit/cases/str_param.*`, `str_for.*`.

1. Parameters (12 `callProc`): find where a by-value string argument is copied. A parameter slot lives while user code runs, so
   option A cannot borrow across the call (26.10). Report whether the copy can be avoided without changing value semantics;
   if it cannot, `str_param` stays quadratic and goes to the Q2 decision (S4). No option B in this round.
2. 15: `for` over a string is already linear: add a guard test only. Check the string reads of `assignLVal` targets and change
   one only if a measurement shows it grows with the string.
3. Gate: run 26.5 items 1-3. Explain or fix any `--compare` regression above 5% before 26 is closed (26.10).

Deliverables: `tools/patch_str_3b_borrow_exec.py`, tests n688-n689, status board and hand-off.
Maintainer's prompt: *"ทำ Round S3b (`str-3b-borrow-exec`) ของ Section 26 ตาม docs/roadmaps/26-perf-string-read.md"*

## 26.7 Status board''')

p.edit('docs/roadmaps/26-perf-string-read.md', '26.7 status',
r'''| S3 | open | n685-n689 | |
''',
r'''| S3a | delivered, NOT compiled or run | n685-n687 | 13: `strOperand` / `strReadPair`; 14 uses them |
| S3b | open (after S3a is green) | n688-n689 | 26.6.2 |
''')

p.edit('docs/roadmaps/26-perf-string-read.md', '26.10 notes',
r'''  lives, so a borrow (INVARIANT 2) cannot cover it; option A may only remove copies around the call, not the slot copy.
''',
r'''  lives, so a borrow (INVARIANT 2) cannot cover it; option A may only remove copies around the call, not the slot copy.
* (S2 results, `--compare baseline.json --runs 5`, sent with the S3 input) Gate 3 is NOT met: loop_math +36%, proc_calls +13%,
  seq_ops +14% against the saved baseline (limit 5%). Cause unknown; S2 added one check to `ekIndex` / `ekSlice` / `ekDot`,
  which does not obviously explain loop_math or proc_calls. Before blaming the code, build the commit before S2 with the same
  command as `nash_latest` and compare the two binaries on the same machine.
* (S2 results) `--scale 40`: string_read, str_index, str_slice, str_while_len x2.0-2.1 with 0.5-0.8 s runs (gate 1 met for them).
* (S3a) Field / element operands with a computed index evaluate that index up to three times (pure, so no visible effect).
''')

p.edit('ARCHITECTURE.md', 'revision',
r'''**Revision 179** (2026-12-21).''',
r'''**Revision 181** (2026-12-22).''')

p.edit('docs/HISTORY.md', 'history',
r'''  string_read / str_index / str_slice / str_while_len x4.5 -> x2.0; str_param / str_field / str_elem / str_find still x4 (S3).
''',
r'''  string_read / str_index / str_slice / str_while_len x4.5 -> x2.0; str_param / str_field / str_elem / str_find still x4 (S3).
- **Rev 181** (2026-12-22) `str-3a-borrow-operands` (roadmap 26 S3a; base `1c8aa32`; NOT yet run by the maintainer): borrowed
  reads for string fields / seq elements and for `len`, `ord`, `find`, `contains`, `count`, `startsWith`, `endsWith`; S3 split
  into S3a / S3b; tests n685-n687.
''')

p.edit('docs/TESTING.md', 'test index',
r'''  every slice bound form, the out-of-bounds message (n683, expect-error), seq targets on the general path, reads after `add`.
''',
r'''  every slice bound form, the out-of-bounds message (n683, expect-error), seq targets on the general path, reads after `add`.
* n685-n687 (roadmap 26 S3a): borrowed reads of string fields and seq elements, read-only builtins, a needle that reassigns the receiver, the out-of-bounds message on an element (n687, expect-error).
''')

p.new_file("tests/new/n685_str_borrow_field.nash", "test", r'''# roadmap 26 S3a: index / slice / len of a string field
type Rec = object
  text: string
var r = Rec(text: "hello world")
var i = 0
echo r.text[i]
echo r.text[^1]
echo r.text[0 .. 4]
echo r.text[^5 .. ^1]
echo $r.text.len
echo $len(r.text)
echo r.text[r.text.len - 1]
r.text &= "!"
echo r.text[^1]
''')

p.new_file("tests/new/n685_str_borrow_field.expected", "expected output", r'''h
d
hello
world
11
11
d
!
''')

p.new_file("tests/new/n686_str_borrow_elem_builtins.nash", "test", r'''# roadmap 26 S3a: element operands and read-only string builtins
var lines = @["alpha", "beta"]
var k = 0
echo lines[k][1]
echo lines[^1][0]
echo lines[0][1 ..< 3]
echo $lines[1].len
echo $lines[1].find("t")
var s = "hello world"
var w = "wor"
echo $len(s)
echo $s.find("o")
echo $s.find("q")
echo $s.contains(w)
echo $s.count("o")
echo $s.startsWith("he")
echo $s.endsWith("ld")
echo $ord(s)
echo s[s.len - 5 .. s.len - 1]
# a needle that runs user code: the receiver is read before the call
proc change(): string =
  s = "zzz"
  return "z"
echo $s.find(change())
echo s
''')

p.new_file("tests/new/n686_str_borrow_elem_builtins.expected", "expected output", r'''l
b
lp
4
2
11
4
-1
true
2
true
true
104
world
-1
zzz
''')

p.new_file("tests/new/n687_str_borrow_elem_oob.nash", "test", r'''# expect-error: String index 9 out of bounds
var lines = @["alpha"]
echo lines[0][9]
''')

p.run()
