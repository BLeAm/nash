#!/usr/bin/env python3
"""
STATUS / HISTORY / TESTING / LIMITATIONS: confirm rev 176-179 (616 green) and S2 (621 green).
v3: removed STATUS work board row edit which caused the anchor mismatch.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-str-confirm",
          title="docs: str-add / in place / S2 confirmed green, S2 history, known costs",
          requires=["docs-str-2-results"])

# ---------------------------------------------------------------- HISTORY
p.edit("docs/HISTORY.md", "Rev 180: S2 + confirmations",
"""`&=` on a string appends in place through `appendStrLVal`; test n704.
""",
"""`&=` on a string appends in place through `appendStrLVal`; test n704.
- **Rev 180** (2026-12-21) `str-2-borrow-index` + `docs-str-2-results` + `docs-str-confirm`: maintainer ran rev 176-179
  (616 green, `str_append` x2.0). S2 (roadmap 26): `s[i]`, `s[a .. b]`, `s.len` of a local / global string with pure
  operands read the slot in place (14: `strReadVar` / `strReadSlot` / `strReadPureInt`); tests n680-n684; 621 green.
  string_read / str_index / str_slice / str_while_len x4.5 -> x2.0; str_param / str_field / str_elem / str_find still x4 (S3).
""")

# ---------------------------------------------------------------- TESTING
p.edit("docs/TESTING.md", "n670-n679 green",
"""(roadmap 26 S1; expected output written by hand, not yet run)""",
"""(roadmap 26 S1; green at 611)""")

p.edit("docs/TESTING.md", "n680-n684 added, n700-n702 green",
"""* n700-n702 (`str-add`; expected output written by hand, not yet run)""",
"""* n680-n684 (roadmap 26 S2; green at 621): borrowed `s[i]` / `s[a .. b]` / `s.len` on local, parameter and global strings,
  every slice bound form, the out-of-bounds message (n683, expect-error), seq targets on the general path, reads after `add`.
* n700-n702 (`str-add`; green at 616)""")

p.edit("docs/TESTING.md", "n703 green",
"""(`str-add-inplace`; expected output written by hand, not yet run)""",
"""(`str-add-inplace`; green at 616)""")

p.edit("docs/TESTING.md", "n704 green",
"""(`str-concat-inplace`; expected output written by hand, not yet run)""",
"""(`str-concat-inplace`; green at 616)""")

# ---------------------------------------------------------------- LIMITATIONS
p.edit("docs/LIMITATIONS.md", "string copy cost narrowed by S2",
"""string literals are copied on each evaluation);""",
"""string literals are copied on each evaluation; since roadmap 26 S2, `s[i]`, `s[a .. b]` and `s.len` of a local / global
string with pure operands read in place, and `add` / `&=` append in place; parameters, `len(s)`, other builtins and
field / element strings still copy, see roadmap 26);""")

p.run()