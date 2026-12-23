#!/usr/bin/env python3
"""
str-share-s0-var-copies (roadmap 28, S0): a `var string` argument is copied once per call instead of about four times.
Only `callProc` (12) changes; no behaviour change.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-share-s0-var-copies", title="fewer string copies for var arguments", requires=["docs-str-share-plan"])

# base commit seen by the author: e36d711 (branch perf-vm)

p.edit("src/12_vm_core.nim", "keep `orig` only where it is compared",
"""        writeBacks.add((paramOffset + i, argExprs[i], argVal))
""",
"""        # `orig` is only compared by `sameInstance`, which is false for every other kind: do not copy a string for it
        writeBacks.add((paramOffset + i, argExprs[i],
                        if argVal.kind in {vkSeq, vkTable, vkTuple, vkObject}: argVal else: Val(kind: vkVoid)))
""")

p.edit("src/12_vm_core.nim", "move the value out of the callee slot",
"""        let curVal = vm.regs[newFp + writeBacks[wi].paramSlot]
        if not sameInstance(curVal, writeBacks[wi].orig):
          wbIdx.add(wi)
          wbVals.add(curVal)
""",
"""        let slot = newFp + writeBacks[wi].paramSlot
        if not sameInstance(vm.regs[slot], writeBacks[wi].orig):
          wbIdx.add(wi)
          wbVals.add(move(vm.regs[slot]))     # the frame is released below
""")

p.edit("src/12_vm_core.nim", "move a string into a plain variable",
"""      vm.assignLVal(callerFp, callerClosure, writeBacks[wbIdx[j]].targetExpr, "=", wbVals[j], line)
""",
"""      let target = writeBacks[wbIdx[j]].targetExpr
      # a string into a local or global: what `assignLVal` with "=" does, without its copy
      if wbVals[j].kind == vkStr and target.kind == ekIdent and target.vaKind == vaLocal:
        vm.regs[callerFp + target.vaSlot] = move(wbVals[j])
      elif wbVals[j].kind == vkStr and target.kind == ekIdent and target.vaKind == vaGlobal:
        vm.globals[target.vaSlot] = move(wbVals[j])
      else:
        vm.assignLVal(callerFp, callerClosure, target, "=", wbVals[j], line)
""")

p.new_file("tests/new/n723_var_string.nash", "var string arguments: write-back, aliases, exceptions",
"""var g = "x"
var xs: seq[string] = @["a"]

proc up(t: var string) =
  t &= "!"

proc two(a: var string, b: var string) =
  a &= "1"
  b &= "2"

proc peek(a: var string, b: string) =
  a = "new"
  echo b, " ", g

proc bad(t: var string) =
  t = "changed"
  raise newException(ValueError, "boom")

up(g)
echo g
up(xs[0])
echo xs[0]
two(g, g)
echo g
peek(g, g)
echo g

proc run() =
  var s = "loc"
  up(s)
  up(s)
  echo s
  try:
    bad(s)
  except ValueError:
    echo s

run()
""")

p.new_file("tests/new/n723_var_string.expected", "expected output",
"""x!
a!
x!2
x!2 x!2
new
loc!!
changed
""")

p.edit("ARCHITECTURE.md", "revision", "**Revision 200** (2026-12-23).", "**Revision 201** (2026-12-23).")

p.edit("docs/roadmaps/28-str-share.md", "cause of the var cost",
"""* `var` param: NOT read yet. Several copies per call are the likely cause.
""",
"""* `var` param (read in 12, `callProc`): about four copies per call: the argument, `writeBacks.orig`, the value taken
  from the callee slot, and `assignLVal`. S0 (`str-share-s0-var-copies`, delivered, not measured) leaves the first
  one for a plain local or global; other targets (field, element) still copy in `assignLVal`. Test n723.
""")

p.edit("docs/HISTORY.md", "rev 201",
"""- **Rev 200** (2026-12-23) `docs-str-share-plan` (docs only): roadmap 28, string copies at proc calls (measured, planned).
""",
"""- **Rev 200** (2026-12-23) `docs-str-share-plan` (docs only): roadmap 28, string copies at proc calls (measured, planned).
- **Rev 201** (2026-12-23) `str-share-s0-var-copies` (base `e36d711`; NOT yet run by the maintainer): fewer copies of a
  `var string` argument (12); test n723. No behaviour change.
""")

p.run()
