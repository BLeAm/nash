#!/usr/bin/env python3
"""
Fix for round mod-9-repl: `:modules` column widths grow with the longest cell (a Notes text of 24+ characters ran into the Path column).
Run from the repository root:  python3 tools/patch_mod-9-fix-table.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("mod-9-fix-table", title=":modules table: dynamic column widths", requires=[])

# base: d47e179 + patch mod-9-repl

p.edit("src/21_repl_engine.nim", "printModulesTable: widths follow the content",
r"""    echo CBold & alignLeft("Module", 14) & alignLeft("Imported as", 16) & alignLeft("Exports", 9) &
         alignLeft("Notes", 24) & "Path" & CReset
    echo CDim & "-".repeat(76) & CReset
    for r in rows:
      echo CBold & alignLeft(r.name, 14) & CReset & CMagenta & alignLeft(r.alias, 16) & CReset &
           alignLeft(r.count, 9) & CDim & alignLeft(r.notes, 24) & CReset & r.path
""",
r"""    var wName = 14
    var wAlias = 16
    var wNotes = 24
    for r in rows:
      wName = max(wName, r.name.len + 2)
      wAlias = max(wAlias, r.alias.len + 2)
      wNotes = max(wNotes, r.notes.len + 2)
    echo CBold & alignLeft("Module", wName) & alignLeft("Imported as", wAlias) & alignLeft("Exports", 9) &
         alignLeft("Notes", wNotes) & "Path" & CReset
    echo CDim & "-".repeat(wName + wAlias + 9 + wNotes + 4) & CReset
    for r in rows:
      echo CBold & alignLeft(r.name, wName) & CReset & CMagenta & alignLeft(r.alias, wAlias) & CReset &
           alignLeft(r.count, 9) & CDim & alignLeft(r.notes, wNotes) & CReset & r.path
""")

p.run()
