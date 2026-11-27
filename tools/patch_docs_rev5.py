#!/usr/bin/env python3
"""
ARCHITECTURE.md rev 5 (documentation only):
  * the whole code base is Claude's to read and change (R3, 14.2): no area boundary any more;
  * section 13 refreshed to the real REPL state: TcSnapshot is fixed, the Tab candidate menu exists;
    the `!` completion and the complete :full_help manual are still open.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-rev5",
          title="ARCHITECTURE.md rev 5: no area boundary, section 13 matches the real REPL state",
          requires=["claude-docs-rev4"])

# base commit seen by the author: unknown (ARCHITECTURE.md revision 4)

p.edit("ARCHITECTURE.md", "revision header", "**Revision 4** (2026-11-27).", "**Revision 5** (2026-11-27).")

p.edit("ARCHITECTURE.md", "revision history",
"(6.4, 7, 8, 10).",
"(6.4, 7, 8, 10);\nrev 5 = Claude works on the whole code base (R3, 14.2), section 13 refreshed to the real REPL state.")

p.edit("ARCHITECTURE.md", "R3: no area boundary",
"""**R3. Stay in your task's area (soft boundary).** Each assistant has a *primary area* (14.2), but may edit any
file when the task needs it. Cross-area edits must be minimal, tagged with a comment (14.7), and listed in the
hand-off note. Files marked as *hotspots* in 14.2 must not be edited by two in-flight tasks at once.
""",
"""**R3. The whole code base is in scope.** Claude reads, fixes and extends any file (language core, REPL, libraries,
CLI, tests, docs) when the task needs it; there is no area boundary. Keep every change focused on the task (R4) and
list the files touched in the hand-off note. Files marked as *hotspots* in 14.2 must not be edited by two
in-flight tasks at once.
""")

p.edit("ARCHITECTURE.md", "14.1: correct the 'verified in practice' claim",
"""(Verified
  in practice: a fresh Gemini chat completed the `TcSnapshot` fix and the Tab-completion menu from the code and
  revision 1 of this document alone.)""",
"""(A
  fresh Gemini chat did NOT manage the `TcSnapshot` fix: it kept repeating the same wrong edits, so that fix was
  done separately.)""")

p.edit("ARCHITECTURE.md", "14.2: areas are a map, not a boundary",
"""### 14.2 Areas (soft) and hotspots

| Area | Files | Primary | Rule for the other assistant |
|---|---|---|---|
| Language core | 01, 04–16 | Claude | may edit when needed: minimal, tagged, in the hand-off note |
| Interactive shell | 17–24 | Gemini | same |
| Libraries / CLI | 02, 03, 25 | whoever the maintainer assigns | — |
| Tests | `tests/`, `run_tests.py` | anyone | every change adds/updates tests |
| Docs | `ARCHITECTURE.md` | anyone | rule R8 |
""",
"""### 14.2 Areas and hotspots

The areas are only a map of the code base, not a boundary (R3): Claude maintains all of them.

| Area | Files | Maintainer | Rule |
|---|---|---|---|
| Language core | 01, 04–16 | Claude | — |
| Interactive shell | 17–24 | Claude | — |
| Libraries / CLI | 02, 03, 25 | Claude | — |
| Tests | `tests/`, `run_tests.py` | Claude | every change adds/updates tests |
| Docs | `ARCHITECTURE.md` | Claude | rule R8 |
""")

p.edit("ARCHITECTURE.md", "13: intro",
"""Files 17–25 were written independently of the language features added later and have **not** been
reviewed in detail by the language-side maintainer. Contracts between the REPL and the core:""",
"""Files 17–25 were written independently of the language features added later and have been reviewed
less than the core (they are maintained like the rest of the code, R3). Contracts between the REPL and the core:""")

p.edit("ARCHITECTURE.md", "13: TcSnapshot is fixed",
"""* **`TcSnapshot` (21) copies a fixed list of `TypeChecker` fields.** Fields added since it was written are NOT
  yet covered: `curIsIter`, `curIsFunc`, `iterCallOk`, `iterCallSeen`, `convs`, `genericTypes`,
  `genericProcs`, `pendingInst`, `stmtDepth`, `explicitName`, `explicitTypeArgs`, and the per-scope
  `overloads` table. **Known bug to fix first:** after an error inside a `func`/iterator body, `curIsFunc` /
  `curIsIter` can stay set, making later lines fail with misleading errors. Rule: whenever `TypeChecker`,
  `TypeScope` or `VM` gets a field, extend `TcSnapshot`/`snapshot`/`restore` in the same change.
  **Recommended design** so this never drifts again: make the snapshot a whole-object copy
  (`let saved = tc[]` … `tc[] = saved`; tables, seqs and scalar fields are copied by value, refs are shared)
  and additionally copy the two tables of the global `TypeScope` (`syms`, `overloads`), because scopes are
  `ref` objects that are mutated in place. Same idea for the VM fields the REPL needs to roll back.
""",
"""* **`TcSnapshot` (21) copies an explicit list of `TypeChecker` fields** (`snapshot` / `restore`), including
  `curIsIter`, `curIsFunc`, `iterCallOk`, `iterCallSeen`, `convs`, `genericTypes`, `genericProcs`, `pendingInst`,
  `stmtDepth`, `explicitName`, `explicitTypeArgs`, and the `syms` / `overloads` tables of the global
  `TypeScope` (copied separately because scopes are `ref` objects mutated in place). Each line carries a
  `CONTRACT(TcSnapshot->TypeChecker)` or `CONTRACT(TcSnapshot->TypeScope)` comment (grep for it). The old bug
  (`curIsFunc` / `curIsIter` staying set after an error in a `func`/iterator body) is fixed, and a failed
  declaration rolls back its overload (checked in the REPL with `proc f(x: string): string = 5`). Rule: whenever
  `TypeChecker` or `TypeScope` gets a field, extend `TcSnapshot`/`snapshot`/`restore` in the same change. The
  list is still explicit, so this is where drift can recur; a whole-object copy (`let saved = tc[]` …
  `tc[] = saved`) plus copying the global scope's two tables was considered but not adopted.
""")

p.edit("ARCHITECTURE.md", "13: wishlist",
"""* Wishlist for this side: Tab shows the candidate list (IPython-like; the earlier attempt pushed the prompt
  onto a new line — redraw after printing the menu and account for terminal width/rows), `!` completion
  from bash (`bash -c 'compgen -c -- <prefix>'`, `compgen -f` for paths), and a complete `:full_help` manual.
""",
"""* Done: Tab shows the candidate list (menu rows are fitted to the terminal width/height, see the NOTE in 20).
* Wishlist for this side (not done, or not working yet): `!` completion from bash
  (`bash -c 'compgen -c -- <prefix>'`, `compgen -f` for paths), and a complete `:full_help` manual.
""")

p.edit("ARCHITECTURE.md", "hand-off template: no 'primary area'",
"Files changed:      list (mark any outside your primary area)",
"Files changed:      list")

p.edit("ARCHITECTURE.md", "work board: export-lists row is applied",
"| delivered, **not yet applied** |",
"| applied (the exported lists exist in 06/16) |")

p.edit("ARCHITECTURE.md", "work board: TcSnapshot row",
"| `TcSnapshot` whole-object copy + Tab candidate menu | Gemini (fresh chat) | dev-Gemini | 21, 19, 20 (+?) | done by Gemini, committed, **needs review + merge** |",
"| `TcSnapshot` fix (explicit field list + overload tables) + Tab candidate menu | done outside this workflow (Gemini's attempt at `TcSnapshot` failed) | master | 21, 19, 20 | done; `TcSnapshot` rollback checked in the REPL |")

p.edit("ARCHITECTURE.md", "work board: highlight/completion lists row",
"| Use the exported lists in highlight/completion (replace the copies in 17/19) | Gemini | dev-Gemini | 17, 19 | waits for `claude-export-lists` |",
"| Use the exported lists in highlight/completion (replace the copies in 17/19) | Claude | master | 17, 19 | open (17/19 still use their own `NashKeywords` / `NashBuiltinFuncs` copies) |")

p.edit("ARCHITECTURE.md", "decision log: collaboration row",
"| Collaboration: master (Claude) + dev-Gemini, soft areas, patch scripts, tagged green merges | chat-only workflow, parallel topics |",
"| Collaboration: Claude maintains the whole code base; patch scripts, tagged green merges (a Gemini trial on `dev-Gemini` did not work out) | chat-only workflow |")

p.run()
