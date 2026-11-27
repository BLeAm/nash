#!/usr/bin/env python3
"""
ARCHITECTURE.md rev 4: documents claude-proc-typecheck-fixes and claude-tail-recursion-semicolon
(R8: keep docs in sync). Documentation only; no source file is touched.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-docs-rev4",
          title="ARCHITECTURE.md rev 4: return-type rule, converter registration, ';', recursion limit",
          requires=["claude-proc-typecheck-fixes", "claude-tail-recursion-semicolon"])

# base commit seen by the author: unknown (ARCHITECTURE.md revision 3)

p.edit("ARCHITECTURE.md", "revision header",
"**Revision 3** (2026-11-26).",
"**Revision 4** (2026-11-27).")

p.edit("ARCHITECTURE.md", "revision history",
"rev 3 = exported keyword/builtin lists, `tools/check_sync.py`, fresh-chat rule, work board.",
"rev 3 = exported keyword/builtin lists, `tools/check_sync.py`, fresh-chat rule, work board;\nrev 4 = return-type rule, converter registration order, `;` separator, recursion limit (6.4, 7, 8, 10).")

p.edit("ARCHITECTURE.md", "verified state",
"Last verified state: all 42 tests in `tests/` pass (`python3 run_tests.py --nash <binary>`).",
"Last verified state: all 53 tests in `tests/` pass (`python3 run_tests.py --nash <binary>`).")

p.edit("ARCHITECTURE.md", "6.4: return-type rule and converter registration",
"""`curIsFunc` set. Generic procs (`procGenericNames`) are only stored as templates. `skTypeDecl` handles enum /
""",
"""`curIsFunc` set. Generic procs (`procGenericNames`) are only stored as templates. The value of the body must
fit the declared return type: an implicit last expression (or the value leaves of a trailing complete `if` /
exhaustive `case` / `try`, see `tailMismatch` in 10) of any other non-void type is a `TypeError`
("Return type mismatch"); a void last expression is allowed when `result` was assigned earlier. A converter is
added to `tc.convs` only after its body has been checked (section 10, item 10). `skTypeDecl` handles enum /
""")

p.edit("ARCHITECTURE.md", "7: recursion limit",
"""  parameters, runs the body, writes back `var` parameters.
""",
"""  parameters, runs the body, writes back `var` parameters. Before building a frame it calls
  `checkStackDepth` (12): Nash recursion uses the native Nim stack, so once the measured stack use exceeds
  `maxNativeStackBytes` (6 MB, assuming an 8 MB main-thread stack) it raises the catchable runtime error
  `ResourceExhaustedError` ("recursion too deep") instead of crashing with SIGSEGV.
""")

p.edit("ARCHITECTURE.md", "8: semicolon",
"""  `x=@[..]` and `y=$\"cmd\"` still work. `!cmd` at statement level is a shell escape.
""",
"""  `x=@[..]` and `y=$\"cmd\"` still work. `!cmd` at statement level is a shell escape. `;` outside brackets
  is lexed exactly like a line break (`echo 1; echo 2`), so after an inline body (`if c: a; b`) `b` belongs
  to the enclosing block, unlike Nim; `;` inside `()`/`[]`/`{}` is still a lexer error. A one-line proc body
  (`proc f() = echo 1`) is parsed with `parseStmt`, so it may be any single statement.
""")

p.edit("ARCHITECTURE.md", "10: invariant 10",
"""   present these deliberately.
""",
"""   present these deliberately.
10. A converter must be registered in `tc.convs` only AFTER its own body was checked. Registering it earlier lets
   `coerceTo` wrap the body into a call of the converter itself (infinite recursion at run time).
""")

p.edit("ARCHITECTURE.md", "12: test index",
"overloading/func/converter, n40–n43 operators, n50–n54 generics.",
"overloading/func/converter, n40–n43 operators, n50–n54 generics, n60–n64 return-type/converter/one-line\n  body, n65–n66 tail `if/case/try` types, n67–n68 `;`, n69–n70 recursion limit.")

p.run()
