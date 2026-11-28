#!/usr/bin/env python3
"""
n76 expected that builtins reject named arguments. They accept them now (patch claude-builtin-named-args), so the test
checks the new error for an unknown parameter name of a builtin instead. Only the `# expect-error:` header changes;
the test body is untouched. INTENDED behaviour change: needs the maintainer's approval (rule R1).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-fix-n76", title="n76: builtin named-argument error text", requires=["claude-builtin-named-args"])

p.edit("tests/new/n76_named_builtin_error.nash", "expect the new error text",
"# expect-error: named arguments are only supported for user-defined procs",
"# expect-error: 'len' has no parameter named 's'")

p.run()
