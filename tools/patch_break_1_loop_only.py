#!/usr/bin/env python3
"""
Round 1 of ARCHITECTURE.md section 22: an unnamed `break` leaves the innermost LOOP only (Nimony rule).
A `block` needs a name and `break <name>`. Also: a proc / lambda body is a fresh break/continue context.
Base seen by the author: branch fixBlockBehave_whenIsMain, 9c80e06 (ARCHITECTURE.md rev 113).
Files: 10, 11, 14, 15 + ARCHITECTURE.md + tests n450-n457. Nothing was compiled or run (no compiler in the chat).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("break-1-loop-only",
          title="unnamed break leaves loops only (section 22 round 1)",
          requires=["docs-break-when-plan"])

# ---------------------------------------------------------------- 11: checker
p.edit("src/11_typechecker_stmt.nim", "skBreak: an unlabelled break needs a loop (D2, D3)",
'''    elif tc.loopDepth == 0 and tc.blockDepth == 0:
      cfail("TypeError", "'break' only allowed inside a loop or a block", s.line, tc.curFile)
''',
'''    elif tc.loopDepth == 0:
      # NOTE(design): an unlabelled `break` leaves the innermost LOOP only, never a block (section 22, D2)
      if tc.blockDepth > 0:
        cfail("TypeError", "`break` without a label only leaves a loop; to leave a `block`, name it and use `break <name>`", s.line, tc.curFile)
      cfail("TypeError", "'break' only allowed inside a loop", s.line, tc.curFile)
    elif tc.exprBlockStack.len > 0 and tc.loopDepth <= tc.exprBlockStack[^1].loopBase:
      cfail("TypeError", "'break' without a label cannot leave a block expression; it only leaves a loop (name the block and use `break <name>`)", s.line, tc.curFile)
''')

p.edit("src/11_typechecker_stmt.nim", "proc body: fresh break/continue context (enter)",
'''    let savedExprBlocks = tc.exprBlockStack
    tc.exprBlockStack = @[]
    tc.fnStack.add((newPid, false))
    s.procResultSlot = -1
''',
'''    let savedExprBlocks = tc.exprBlockStack
    tc.exprBlockStack = @[]
    # NOTE(design): a body is a fresh `break` / `continue` context; loops and blocks around the declaration do not count (section 22, D11)
    let savedLoopDepth = tc.loopDepth
    let savedBlockDepth = tc.blockDepth
    let savedBlockLabels = tc.blockLabels
    tc.loopDepth = 0
    tc.blockDepth = 0
    tc.blockLabels = @[]
    tc.fnStack.add((newPid, false))
    s.procResultSlot = -1
''')

p.edit("src/11_typechecker_stmt.nim", "proc body: fresh break/continue context (leave)",
'''    discard tc.fnStack.pop()
    tc.exprBlockStack = savedExprBlocks
    tc.scope = savedScope
    tc.curRet = savedRet
    tc.curIsIter = savedIter
    tc.curIsFunc = savedFunc
''',
'''    discard tc.fnStack.pop()
    tc.exprBlockStack = savedExprBlocks
    tc.loopDepth = savedLoopDepth
    tc.blockDepth = savedBlockDepth
    tc.blockLabels = savedBlockLabels
    tc.scope = savedScope
    tc.curRet = savedRet
    tc.curIsIter = savedIter
    tc.curIsFunc = savedFunc
''')

# ---------------------------------------------------------------- 10: lambda
p.edit("src/10_typechecker_expr.nim", "lambda body: fresh break/continue context (enter)",
'''    let savedExprBlocks = tc.exprBlockStack
    tc.exprBlockStack = @[]
    tc.fnStack.add((newPid, false))
    e.lamProcId = newPid
''',
'''    let savedExprBlocks = tc.exprBlockStack
    tc.exprBlockStack = @[]
    # NOTE(design): a body is a fresh `break` / `continue` context (see skProc in 11, section 22, D11)
    let savedLoopDepth = tc.loopDepth
    let savedBlockDepth = tc.blockDepth
    let savedBlockLabels = tc.blockLabels
    tc.loopDepth = 0
    tc.blockDepth = 0
    tc.blockLabels = @[]
    tc.fnStack.add((newPid, false))
    e.lamProcId = newPid
''')

p.edit("src/10_typechecker_expr.nim", "lambda body: fresh break/continue context (leave)",
'''    discard tc.fnStack.pop()
    tc.exprBlockStack = savedExprBlocks
    tc.scope = savedScope
    tc.curRet = savedRet
    tc.curIsIter = savedIterL
''',
'''    discard tc.fnStack.pop()
    tc.exprBlockStack = savedExprBlocks
    tc.loopDepth = savedLoopDepth
    tc.blockDepth = savedBlockDepth
    tc.blockLabels = savedBlockLabels
    tc.scope = savedScope
    tc.curRet = savedRet
    tc.curIsIter = savedIterL
''')

# ---------------------------------------------------------------- 14 / 15: VM
p.edit("src/14_vm_eval.nim", "block expression: only its own label stops a break (tail if/case/try)",
'''        if tsig.kind == sigBreak and (tsig.label.len == 0 or tsig.label == e.blkLabel):''',
'''        if tsig.kind == sigBreak and tsig.label.len > 0 and tsig.label == e.blkLabel:''')

p.edit("src/14_vm_eval.nim", "block expression: only its own label stops a break",
'''      if bsig.kind == sigBreak and (bsig.label.len == 0 or bsig.label == e.blkLabel):
        return defaultVal(e.typ)      # `break` inside a block expression yields the type's default value''',
'''      if bsig.kind == sigBreak and bsig.label.len > 0 and bsig.label == e.blkLabel:
        return defaultVal(e.typ)      # `break <name>` inside a block expression yields the type's default value''')

p.edit("src/15_vm_exec.nim", "block statement: only its own label stops a break",
'''      if sig.kind == sigBreak and (sig.label.len == 0 or sig.label == s.blockLabel):
        return ExecSig(kind: sigNone)''',
'''      if sig.kind == sigBreak and sig.label.len > 0 and sig.label == s.blockLabel:
        return ExecSig(kind: sigNone)''')

# ---------------------------------------------------------------- tests
p.new_file("tests/new/n450_break_block_in_loop.nash", "n450 the maintainer's example: unnamed break in a named block leaves the loop",
'''# an unnamed `break` leaves the loop, not the block (section 22)
proc runner() =
  for i in 0..3:
    block flag:
      echo "in block"
      break
    echo i

runner()
echo "done"
''')
p.new_file("tests/new/n450_break_block_in_loop.expected", "n450 expected",
'''in block
done
''')

p.new_file("tests/new/n450b_break_named_block.nash", "n450b break <name> leaves only the block",
'''proc runner() =
  for i in 0..3:
    block flag:
      echo "in block"
      break flag
    echo i

runner()
''')
p.new_file("tests/new/n450b_break_named_block.expected", "n450b expected",
'''in block
0
in block
1
in block
2
in block
3
''')

p.new_file("tests/new/n450c_break_nested_loops.nash", "n450c unnamed block in the inner loop: only the inner loop ends",
'''for i in 1..3:
  for j in 1..3:
    block:
      if j == 2: break
      echo $i & "-" & $j
  echo "end " & $i
''')
p.new_file("tests/new/n450c_break_nested_loops.expected", "n450c expected",
'''1-1
end 1
2-1
end 2
3-1
end 3
''')

p.new_file("tests/new/n451_break_block_no_loop.nash", "n451 error: unnamed break in a block without a loop",
'''# expect-error: only leaves a loop
block:
  break
  echo "in block"
''')

p.new_file("tests/new/n451b_break_nothing.nash", "n451b error: unnamed break outside loop and block",
'''# expect-error: only allowed inside a loop
echo "start"
break
''')

p.new_file("tests/new/n452_break_through_if_case_try.nash", "n452 break passes through case / try inside a block",
'''for i in 1..3:
  block:
    try:
      case i
      of 2: break
      else: echo "i=" & $i
    except ValueError:
      echo "never"
  echo "after " & $i
echo "end"
''')
p.new_file("tests/new/n452_break_through_if_case_try.expected", "n452 expected",
'''i=1
after 1
end
''')

p.new_file("tests/new/n453_continue_in_block.nash", "n453 continue inside a block continues the loop (unchanged)",
'''for i in 1..3:
  block:
    if i == 2: continue
    echo "i=" & $i
  echo "after " & $i
''')
p.new_file("tests/new/n453_continue_in_block.expected", "n453 expected",
'''i=1
after 1
i=3
after 3
''')

p.new_file("tests/new/n454_break_block_loop_forms.nash", "n454 while, inline iterator and mitems loops with a block and an unnamed break",
'''iterator count(n: int): int =
  var k = 0
  while k < n:
    yield k
    k += 1

var w = 0
while true:
  block:
    w += 1
    if w == 3: break
  echo "w=" & $w
echo "while done " & $w

for v in count(5):
  block:
    if v == 2: break
  echo "v=" & $v
echo "iter done"

var xs = @[1, 2, 3, 4]
for x in xs.mitems:
  block:
    if x == 3: break
  x = x * 10
for y in xs:
  echo y
''')
p.new_file("tests/new/n454_break_block_loop_forms.expected", "n454 expected",
'''w=1
w=2
while done 3
v=0
v=1
iter done
10
20
3
4
''')

p.new_file("tests/new/n455_break_outer_block.nash", "n455 break <name> from loops inside a named block",
'''block outer:
  for i in 1..3:
    for j in 1..3:
      if i == 2 and j == 2: break outer
      echo $i & $j
echo "out"
''')
p.new_file("tests/new/n455_break_outer_block.expected", "n455 expected",
'''11
12
13
21
out
''')

p.new_file("tests/new/n456_break_in_nested_proc.nash", "n456 error: a proc inside a loop does not inherit the loop",
'''# expect-error: only allowed inside a loop
for i in 1..2:
  proc f() =
    break
  f()
''')
p.new_file("tests/new/n456b_break_label_in_nested_proc.nash", "n456b error: a proc inside a block does not see the block's label",
'''# expect-error: no enclosing block with that label
block b:
  proc f() =
    break b
  f()
''')

p.new_file("tests/new/n457_break_block_expression.nash", "n457 error: an unlabelled break cannot leave a block expression",
'''# expect-error: cannot leave a block expression
for i in 1..2:
  let v = block:
    if i == 1: break
    5
  echo v
''')
p.new_file("tests/new/n457b_break_named_block_expression.nash", "n457b break <name> in a block expression yields the default value",
'''var n = 1
let a = block b:
  if n == 1: break b
  7
n = 2
let c = block b:
  if n == 1: break b
  7
echo a
echo c
''')
p.new_file("tests/new/n457b_break_named_block_expression.expected", "n457b expected",
'''0
7
''')

# ---------------------------------------------------------------- ARCHITECTURE.md
D = "ARCHITECTURE.md"
p.edit(D, "revision number", "**Revision 113** (2026-12-12).", "**Revision 114** (2026-12-12).")

p.edit(D, "history entry rev 114",
"""nothing compiled or run, no source change.
> Audience:""",
"""nothing compiled or run, no source change.
rev 114 = `break-1-loop-only` (section 22 round 1, NOT yet run by the maintainer; answers Q1-Q5 = the defaults): an unlabelled `break` leaves the innermost loop only; `skBlock` (15) and `ekBlock` (14) stop only a `break` whose label equals their own name; the checker (11) rejects an unlabelled `break` without a loop (``break` without a label only leaves a loop; ...`` when a block is around, `'break' only allowed inside a loop` otherwise) and one that would leave a block expression; a proc / lambda body starts with `loopDepth` / `blockDepth` / `blockLabels` cleared (11, 10); tests n450-n457b (13 tests: expected 368 + 13 = 381 passed).
> Audience:""")

p.edit(D, "work board state",
"plan delivered (rev 113); R1 and R2 open, R2 starts after R1 is confirmed green (both edit 11); state per round: 22.7 |",
"plan delivered (rev 113); R1 `break-1-loop-only` delivered (rev 114, not yet run); R2 open, starts after R1 is confirmed green (both edit 11); state per round: 22.7 |")

p.edit(D, "22.3 heading: Q1-Q5 confirmed",
'''### 22.3 Design decisions (PROPOSED: they become "do not fix" rules after the maintainer confirms Q1-Q5 below)''',
'''### 22.3 Design decisions (Q1-Q5 below were answered with the defaults when round 1 was ordered, rev 114: D1-D10 are rules now, "do not fix" section 10 style)''')

p.edit(D, "D3 wording: message of the no-loop-no-block case",
"With neither a loop nor a block, the existing message stays.",
"With neither a loop nor a block the message is `'break' only allowed inside a loop` (rev 114: the old text said \"or a block\", which is not true any more).")

p.edit(D, "22.3: new decisions D11-D13",
"* **Recommended implementation of round 2 (the author may choose another after reading the sources).**",
"""* **D11 — A proc, iterator or lambda body is a fresh `break` / `continue` context (found in round 1, rev 114).** Before, only `exprBlockStack` was cleared when a body was checked, so `loopDepth`, `blockDepth` and `blockLabels` of the surrounding code leaked into a proc declared inside a loop or a block: `break` and `break label` in it were accepted by the checker. Now skProc (11) and ekLambda (10) save and clear the three fields and restore them at the end. A proc declared in a loop that contains a `break` is now a TypeError (it never made sense: the signal escaped the call).
* **D12 — Block expressions.** An unlabelled `break` in a block expression is an error ("cannot leave a block expression") when the loop is outside the expression, and the no-loop message otherwise. `break <name>` of the expression's own label still leaves it and yields the default value of its type (n457b). Before, an unlabelled `break` in a block expression (also in a statement-list expression `( stmt; stmt )`) was swallowed by that expression.
* **D13 — Runtime.** Only a `block` (15) or block expression (14) whose label is non-empty and equal to the `break` label stops it; loops are unchanged (they already stopped an unlabelled `break` and passed a labelled one on); a labelled `break` that reaches a loop keeps travelling to its block.
* **Recommended implementation of round 2 (the author may choose another after reading the sources).**""")

p.edit(D, "22.4: reserved tests n456 / n457",
"`n456` is free for a block expression, if the verification finds a case worth pinning.",
"`n456` / `n456b` (rev 114) an unlabelled `break` / a `break <name>` in a proc declared inside a loop / a block (D11); `n457` / `n457b` (rev 114) a block expression (D12).")

p.edit(D, "22.7 status board R1",
"| R1 | `break-1-loop-only` | open | n450, n450b, n450c, n451, n451b, n452, n453, n454, n455 (n456 free) | 22.4; scanner output first |",
"| R1 | `break-1-loop-only` | delivered (rev 114, base `9c80e06`), NOT yet run by the maintainer | n450, n450b, n450c, n451, n451b, n452, n453, n454, n455, n456, n456b, n457, n457b | 22.4, notes in 22.9; then a docs-only patch records the green run (count in \"Last verified state\") |")

p.edit(D, "22.9 notes of round 1",
"* (empty: R1 records what Nash did before the change, where the checks live, and the scanner result; R2 records how each start mode registers the main module.)",
"""* **Round 1 (rev 114), read in the sources of base `9c80e06` (nothing compiled).** Before: the checker (`skBreak`, 11) rejected an unlabelled `break` only when `loopDepth == 0 and blockDepth == 0`; the VM stopped it in the innermost `skBlock` (15) or `ekBlock` (14) (`sig.label.len == 0 or sig.label == blockLabel`); the loop forms in 15 already ended the loop on an unlabelled `break` and returned a labelled one (`if sig.label.len > 0`), `runIterator` consumes an unlabelled one (the yield path hands the signal to the loop that owns the body), `execMutFor` ends the loop and still writes back. So the VM change is three comparisons; the loops, the inline iterators and `mitems` needed nothing. Parser (07) and AST (04) are unchanged (`Stmt.breakLabel` / `blockLabel` already existed); `TcSnapshot` / `CheckerSnapshot` already mirror `loopDepth`, `blockDepth`, `blockLabels`, so no new field.
* **Round 1 — not verified, for the maintainer.** (a) `python3 tools/scan_break_in_block.py tests lib src` on the repository (the output was not available when the patch was written): every CHANGES / ERROR hit in `tests/`, `lib/`, `src/ncolor.nash` has to be fixed with a named block, or the run will show it. (b) An older test may expect the old message `'break' only allowed inside a loop or a block`: `grep -rn "or a block" tests/`. (c) A statement-list expression with a `break` in it (`(x = 1; break)`) was swallowed by the expression before and is an error now (D12): `grep -rnE "\\(.*;.*\\bbreak\\b" tests/ lib/`. (d) The text of the manual (22) about `block` / `break` was not seen; if it says that `break` leaves a block, change it (send `grep -n -i "break" src/22_pager_manual.nim`). (e) Expected `run_tests.py` count: 368 + 13 = 381 passed (n450, n450b, n450c, n451, n451b, n452, n453, n454, n455, n456, n456b, n457, n457b); `check_sync.py` unchanged.
* **Round 2** records here how each start mode registers the main module.""")

p.edit(D, "section 8: feature note",
"""

---

## 9. Builtins and docs""",
"""
* **`break` and `block` (rev 114, section 22 round 1).** An unlabelled `break` leaves the innermost loop (`while`, `for`, a loop over an inline iterator, a `mitems` loop) and nothing else: it passes through `block`, `if`, `case`, `try`. To leave a block, name it and write `break <name>`; the name may be used from inside loops nested in the block. A `block` without a name only scopes. An unlabelled `break` that has a block but no loop around it is a TypeError (the message says that a `break` without a label only leaves a loop and that a `block` must be named), as in Nimony; Nim 2.4 leaves the block instead. `continue` always targets the innermost loop. A proc, iterator or lambda body does not inherit the loops and blocks around its declaration. In a block expression only `break <own name>` works and yields the type's default value (n457b).

---

## 9. Builtins and docs""")

p.edit(D, "decision log row",
"""C1 is the safety net: if C2 fails, C1 stays and costs nothing |
""",
"""C1 is the safety net: if C2 fails, C1 stays and costs nothing |
| (rev 114, section 22) An unlabelled `break` leaves the innermost loop only; a `block` is left with `break <name>`; a proc / lambda body starts with no loops and blocks around it; Q1-Q5 answered with the defaults (no compatibility flag, `isMainModule` not a plain bool, no `else:`, REPL / `-e` / stdin / `:load` are main, no scope) | the Nimony rule is the coming standard and Nash is young; Nim 2.4 behaviour is the one that is dropped | Scripts that used a bare `break` to leave a block change silently when a loop is around it (`tools/scan_break_in_block.py` lists them), and fail to compile otherwise; D11 / D12 are small fixes found while reading the checker |
""")

p.edit(D, "test index",
"* n446 (rev 107): `xs.map(f)` where `f` appends to `xs`",
"""* n450-n457b (section 22 round 1, rev 114; expected output written by hand, nothing could be run): n450 the maintainer's example (an unnamed `break` in `block flag:` inside a `for` ends the loop: `in block` once); n450b the same with `break flag` (`in block` / `i` four times); n450c nested loops, an unnamed block in the inner one; n451 (error) an unnamed `break` in a block without a loop; n451b (error) `break` outside loop and block; n452 `break` through `case` / `try` in a block; n453 `continue` in a block (unchanged); n454 `while`, an inline iterator and a `mitems` loop with a block and an unnamed `break`; n455 `break outer` from loops inside a named block; n456 / n456b (error) `break` / `break b` in a proc declared inside a loop / a block; n457 (error) an unlabelled `break` in a block expression; n457b `break b` in a block expression yields 0, no break yields 7.
* n446 (rev 107): `xs.map(f)` where `f` appends to `xs`""")

p.run()
