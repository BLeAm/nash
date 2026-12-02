#!/usr/bin/env python3
"""
Bug fix: `discard expr` never evaluated `expr`.

The parser parsed the expression after `discard` and threw it away (`Stmt(kind: skDiscard)` had no payload), so the
type checker and the VM saw an empty statement: side effects (echo, assignments, exceptions) did not happen.
`skDiscard` now carries the expression (`discardExpr`, nil for a bare `discard`); 11 type-checks it and 15 evaluates it
and drops the value.

Run from the repository root:  python3 tools/patch_discard_eval.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-discard-eval",
          title="`discard expr` evaluates expr (was parsed and dropped)",
          requires=[])

# base commit seen by the author: 01322ca (branch dev-htmlparser, tree DIRTY)

p.edit("src/04_types_ast.nim", "skDiscard gets a payload: the discarded expression",
"""    of skContinue, skDiscard:
      discard
""",
"""    of skContinue:
      discard
    of skDiscard:
      discardExpr: Expr     # `discard expr`: evaluated for its effects, the value is dropped; nil for a bare `discard`
""")

p.edit("src/07_parser.nim", "keep the expression after `discard`",
"""    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      discard p.parseExprOrCommand()
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skDiscard)
""",
"""    var discardArg: Expr = nil
    if p.cur.kind notin {tokNewline, tokEof, tokDedent}:
      discardArg = p.parseExprOrCommand()
    discard p.match(tokNewline)
    return Stmt(line: ln, kind: skDiscard, discardExpr: discardArg)
""")

p.edit("src/11_typechecker_stmt.nim", "type-check the discarded expression",
"""  of skDiscard:
    discard
""",
"""  of skDiscard:
    if not s.discardExpr.isNil: discard tc.checkExpr(s.discardExpr)
""")

p.edit("src/15_vm_exec.nim", "evaluate the discarded expression and drop its value",
"""  of skTypeDecl, skDiscard:
    discard
""",
"""  of skTypeDecl:
    discard

  of skDiscard:
    if not s.discardExpr.isNil: discard vm.callUfcsOrExpr(fp, curClosure, s.discardExpr)
""")

p.edit("ARCHITECTURE.md", "revision line",
"""rev 40 = docs only: round `html-5-polish` confirmed green by the maintainer (184 tests, check_sync in sync: 242 builtins typed, 248 documented rows);
""",
"""rev 40 = docs only: round `html-5-polish` confirmed green by the maintainer (184 tests, check_sync in sync: 242 builtins typed, 248 documented rows);
rev 41 = bug fix: `discard expr` now evaluates `expr` (new AST field `Stmt.discardExpr`; 04, 07, 11, 15), test n260;
""")

p.edit("ARCHITECTURE.md", "decision log: discard semantics",
"""sorting makes the lookup O(log n) |
""",
"""sorting makes the lookup O(log n) |
| `discard expr` is a statement of its own kind (`skDiscard` with `discardExpr`), not an `skExpr`: the expression is type-checked and evaluated, the value is dropped; a bare `discard` has a nil `discardExpr` and does nothing | it is never a block-expression tail (`isValue`) or an implicit proc result, which an `skExpr` could become; an exception raised inside the discarded call propagates as in Nim |
""")

p.new_file("tests/new/n260_discard_evaluates.nash", "discard runs the expression (side effects, exceptions)",
"""var counter = 0

proc bump(): int =
  counter += 1
  echo "bump ", counter
  counter

proc raiseErr(): int =
  raise newException(ValueError, "bad")
  0

discard bump()
discard bump()
echo counter

try:
  discard raiseErr()
  echo "not reached"
except ValueError:
  echo "caught"

if true:
  discard
echo "done"
""")

p.new_file("tests/new/n260_discard_evaluates.expected", "expected output of n260",
"""bump 1
bump 2
2
caught
done
""")

p.run()
