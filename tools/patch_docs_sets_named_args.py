#!/usr/bin/env python3
"""
Documentation only (no build needed): ARCHITECTURE.md after the merge of the patches `named-args`, `hashset` and
`hashset-seqlike` (71 tests green, reported by the maintainer). Revision 8 -> 9.

  * revision line + history, "Last verified state" (71), features completed, test index
  * 6.3 (named arguments in the call funnel), 8 (sets: seq-like operations; named arguments: `:` form),
    10 (gotchas 11-12), 11 (builtin recipe: the hand-written REPL lists in 16), 17 (decision log)
  * 15: backlog of known looseness; roadmap order; 14.9 work board

Run from the repository root:  python3 tools/patch_docs_sets_named_args.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-sets-named-args",
          title="ARCHITECTURE.md rev 9: sets, named arguments, backlog, test index",
          requires=[])

# base: ARCHITECTURE.md revision 8 (2026-11-27) with the Sets and Named arguments notes of the merged patches

A = "ARCHITECTURE.md"

p.edit(A, "revision line",
"""**Revision 8** (2026-11-27). History:""",
"""**Revision 9** (2026-11-28). History:""")

p.edit(A, "revision history entry",
"""rev 8 = this file is updated by patch (R8, 14.4). If you were given""",
"""rev 8 = this file is updated by patch (R8, 14.4);
rev 9 = sets and named arguments (6.3, 8, 10, 11, 17), backlog of known looseness (15), test index. If you were given""")

p.edit(A, "last verified state (maintainer reported 71 passed, 0 failed)",
"""all 53 tests in `tests/` pass""",
"""all 71 tests in `tests/` pass""")

p.edit(A, "features completed",
"""operator overloading and custom operators, user-defined generics.""",
"""operator overloading and custom operators, user-defined generics, named arguments for procs, sets (`HashSet[T]`).""")

p.edit(A, "6.3: signature of the funnel",
"""`userProcAccepts(name, args, line)` (10):""",
"""`userProcAccepts(name, args, line[, named])` (10):""")

p.edit(A, "6.3: named arguments per candidate",
"""3. each candidate is tried with `checkProcCallSig` (arity, defaults, argument types, converters).""",
"""3. each candidate is tried with `checkProcCallSig` (arity, defaults, argument types, converters); for a call with
   named arguments the arguments are first arranged into that candidate's parameter order (`arrangeNamedArgs`).""")

p.edit(A, "6.3: lastCandArgs",
"""then `lastCandInfo` holds the chosen `SymInfo`.""",
"""then `lastCandInfo` holds the chosen `SymInfo` and `lastCandArgs` its arguments in parameter order.""")

p.edit(A, "6.3: callers take the arranged arguments",
"""Callers then call `bindIdent(callee, lastCandInfo)`.""",
"""Callers then call `bindIdent(callee, lastCandInfo)` (a call with named arguments first takes
`e.callArgs = lastCandArgs` and clears `e.callNamed`).""")

p.edit(A, "8: sets, seq-like operations",
"""Because a set is a table, `keys`, `hasKey`, `values`, `pairs` still typecheck on a set (harmless).""",
"""`toSeq(s)` (and `items(s)`) return a COPY as a seq: a snapshot, not a view; sets are changed only through
  `incl`/`excl`/`add`/`del`/`pop`/`clear`. `add` = `incl`, `pop` removes the newest element, `map`/`filter`
  return a NEW set, `any`/`all`/`foldl` work on sets (helpers `isSeqLike`/`elemOf` in 08, `elemsOf` in 05).
  Known looseness of sets: see 15.""")

p.edit(A, "8: named arguments, the `:` form",
"""`callNamed`, so the VM only ever sees positional calls. Not supported: builtins (clear error).""",
"""`callNamed`, so the VM only ever sees positional calls (it still reads `callNamed` for object construction).
  Not supported: builtins (clear error). The parser accepts both `name = value` and `name: value` in every call.""")

p.edit(A, "10: gotchas for sets and named arguments",
"""can wrap the body into a call of the converter itself (infinite recursion at run time).
---""",
"""can wrap the body into a call of the converter itself (infinite recursion at run time).
11. A set literal is an `ekTableLit` whose `tabPairs[i].v` is nil: code that walks `tabPairs` must handle nil values.
   `initHashSet[T]()` keeps its `ekIndex` callee so that a re-check still sees the type argument; the VM (14)
   recognises it by shape. Do not normalise it into a plain identifier call.
12. A call with named arguments is rewritten only after a candidate was chosen (the arranged list is built per
   candidate and published in `lastCandArgs`). After type checking `callNamed` is empty for proc calls; the
   VM never sees named arguments except for object construction.
---""")

p.edit(A, "11: builtin recipe mentions the hand-written REPL lists",
"""and list the parameter names), (4) a test in""",
"""and list the parameter names), (3b) add the name to `NashBuiltinFuncs` (and a new type name to
`NashBuiltinTypes`) in 16 — the highlighter and the completion (17/19) still use those hand-written lists
until the open task 'use the exported lists' is done; a builtin missing there works but is not highlighted or
completed in the REPL, (4) a test in""")

p.edit(A, "15: backlog of known looseness + roadmap order",
"""Planned order (language side): untyped lambdas, named arguments, `mitems`/`mpairs`,
command-call syntax, import/namespaces (`set[T]`/`HashSet[T]` are done).""",
"""Known looseness (accepted for now; revisit when convenient):

* Sets: `keys`, `hasKey`, `values`, `pairs`, `getOrDefault` still typecheck on a set (it is a table underneath);
  `{}` is an empty Table, an empty set needs `initHashSet[T]()`; elements are int, string, bool, enum, float or
  tuple only (no objects/seqs); `fromJson` into a set is not supported; `pop` removes the newest element and
  `filter` returns a set (Nim: arbitrary element / a seq); there is no operator for `symmetricDifference`
  (`-+-` is not lexed as one token); `set[T]`, `OrderedSet[T]` and `HashSet[T]` are the same type and always
  print as `HashSet[T]`; `insert`/`delete` are not provided for sets (`delete` on a seq means an index).
* Named arguments: builtins are not supported (idea: parameter names from `BuiltinDocs`, default texts would
  have to be parsed); `f(x: 1)` and `Point(x = 1)` are accepted although Nim rejects them (tightening needs
  `callNamed` to remember which form was written); a skipped parameter is filled with the callee's own default
  `Expr`, evaluated in the caller's frame, so defaults should be constants or globals (as before).
* The REPL keeps hand-written lists of builtin names (`NashBuiltinFuncs`, `NashBuiltinTypes` in 16): every new
  builtin must be added there too (recipe in 11) until the work-board task for the exported lists is done.

Planned order (language side): untyped lambdas, `mitems`/`mpairs`,
command-call syntax, import/namespaces, named arguments for builtins (named arguments for procs and
`set[T]`/`HashSet[T]` are done).""")

p.edit(A, "12: test index",
"""n67–n68 `;`, n69–n70 recursion limit.""",
"""n67–n68 `;`, n69–n70 recursion limit, n71–n76 named arguments (n73–n76 are error tests), n80–n91 sets (n85–n89 and
  n91 are error tests).""")

p.edit(A, "14.9: work board",
"""| Untyped lambdas, named arguments | Claude | master | 07, 09, 10, 13 | ready (touches different files than the row above, so it need not wait) |""",
"""| Named arguments for procs; `HashSet[T]`/`set[T]`/`OrderedSet[T]` (patches `named-args`, `hashset`, `hashset-seqlike`) | Claude | merged to master | 04–11, 13, 14, 16, 17, 19 | done (71 tests green, rev 9) |
| Untyped lambdas | Claude | master | 07, 09, 10, 13 | ready (touches different files than the row above, so it need not wait) |""")

p.edit(A, "17: decision log",
"""tagged green merges (Gemini paused, may return) | chat-only workflow; sessions share only this file, the code and the hand-offs |""",
"""tagged green merges (Gemini paused, may return) | chat-only workflow; sessions share only this file, the code and the hand-offs |
| Sets are a flagged Table (`NType.tabIsSet`, `TabRef.isSet`): one type for `HashSet`/`OrderedSet`/`set`, insertion order, `{a, b}` literal = `ekTableLit` with nil values | R9 (no new enum members), reuses all table code, deterministic output |
| Set operators (`+ - * < <= > >=`) are lowered to calls of the set builtins during type checking | the VM needs no set operator code |
| Named arguments are arranged per overload candidate inside `userProcAccepts` and lowered to a positional call; builtins deferred | VM unchanged; overload resolution stays the single choke point |""")

p.run()
