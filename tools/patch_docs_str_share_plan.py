#!/usr/bin/env python3
"""docs-str-share-plan: docs only. Roadmap 28: string copies at proc calls (measurements and plan)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-str-share-plan", title="roadmap 28: string copies at calls", requires=["docs-perf-vm-close"])

p.new_file("docs/roadmaps/28-str-share.md", "roadmap 28",
"""# 28 str-share: string copies at proc calls

Status: PLANNED. No source change yet. Reopens 26 S4 and Q2 of 27.

## 28.1 Measured (maintainer, zig cc / static musl, 20 000 calls of a proc that returns one character)

| string length | value param | `var` param | read of a global |
|---|---|---|---|
| 131072 | 0.048 s | 0.192 s | 0.006 s |
| 262144 | 0.100 s | 0.391 s | 0.006 s |
| 524288 | 0.210 s | 0.834 s | 0.007 s |

Both parameter forms are linear in the length; `var` costs about 4 times more. Workaround today: read a global.

## 28.2 Causes

* Value param: reading a local or global `string` to pass it returns a `Val` with a copy of the whole string
  (14, `ekIdent`; 26 S3b removed the second copy).
* `var` param: NOT read yet. Several copies per call are the likely cause.

## 28.3 Steps

| Step | Work | Go on when |
|---|---|---|
| S0 | Read the `var` argument path (12-15) and fix its extra copies, one patch | always |
| S1 | Prototype outside the VM: a boxed, copy-on-write string in a `Val`-like object. Measure creation of many small strings, append in a loop, pass to a proc | after S0 |
| S2 | Choose: shared storage for all strings, only long ones, or lending the string to the callee for local arguments | S1 numbers |
| S3 | Implement, one patch per step, all uses of `vStr` | maintainer's yes |

## 28.4 Risks and unknowns

* In-place append (`add`, `&=`, `str_append`) must stay linear: a box that is copied on every write breaks it, so the
  owner must know whether it is unique. Whether Nim 2.4 offers a usable test for that is NOT verified (S1).
* One more allocation per string can slow `text_words`. No case may get more than 5% slower.
* Lending: `f(s, s)`, a closure that captures the caller's local and exceptions must see the right value.

## 28.5 Gate and handoff

Target: `str_param` time does not grow with the length. Keep rules of 27.4.
A new chat needs: this file, `ARCHITECTURE.md`, `docs/COLLABORATION.md`, `interfaces.txt`, `tools.txt`, ALL of `src/`
(pack with the commit hash). First message: "Do roadmap 28, start at S0."
""")

p.edit("ARCHITECTURE.md", "revision", "**Revision 199** (2026-12-23).", "**Revision 200** (2026-12-23).")

p.edit("docs/HISTORY.md", "rev 200",
"""  roadmap 27 closed (27.19).
""",
"""  roadmap 27 closed (27.19).
- **Rev 200** (2026-12-23) `docs-str-share-plan` (docs only): roadmap 28, string copies at proc calls (measured, planned).
""")

p.run()
