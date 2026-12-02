#!/usr/bin/env python3
"""
Docs-only patch: records two deliberately skipped HTML features as known deviations of Nash, with the reason
(binary size / speed), so that a fresh chat does not propose them again. No source file and no test is touched.
Run from the repository root:  python3 tools/patch_docs_html_deviations.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("docs-html-deviations",
          title="ARCHITECTURE.md: HTML 5 entities without ';' and :nth-child(an+b of S) are deliberately not implemented",
          requires=[])

# base: ARCHITECTURE.md as of rev 43 (latest revision line: "enum members with explicit integer values")

p.edit("ARCHITECTURE.md", "revision log: rev 44",
"""tests n261-n262 (187 tests green);
""",
"""tests n261-n262 (187 tests green);
rev 44 = docs only: HTML 5 entity names without `;` and `:nth-child(an+b of S)` recorded as deliberately NOT implemented (15, 18.2, 18.6); no source change;
""")

p.edit("ARCHITECTURE.md", "section 15: known looseness bullet",
"""`chr` still only covers 0..255 (use `Rune(code)`).

* Sets:""",
"""`chr` still only covers 0..255 (use `Rune(code)`).

* HTML (deliberate, section 18.2): entity names without the closing `;` (`&copy`, `&nbsp`) are not decoded (a `&` that is not part of a complete `&name;` or numeric
  entity stays as written); the named table is the HTML 4 set; `:nth-child(an+b of S)` / `:nth-last-child(an+b of S)` (CSS Level 4) are an \"unsupported\" selector error
  (`:nth-child(an+b)` itself works, and `select(\"tr.active\")[1]` or `:eq(1)` covers the usual need).

* Sets:""")

p.edit("ARCHITECTURE.md", "section 18.2: decision row after the entity-table row",
"""sorting makes the lookup O(log n) |
""",
"""sorting makes the lookup O(log n) |
| Entity names without `;` (the 106 legacy HTML 5 names such as `&copy`) and `:nth-child(an+b of S)` are NOT implemented, and `:nth-*` stays on the per-query sibling index | the maintainer wants the finished binary under 5 MB (10 MB at most) and Nash is an interpreter first, not a complete HTML parser: both features are rare in scraping, the entity rule needs context-dependent handling (in an attribute `?a=1&copy=2` must stay as written) where a mistake silently alters URLs, and `of S` would need a per-selector sibling count that the index of round 5 does not have (back to O(n^2) on long lists). Do not propose them again unless a real page needs them |
""")

p.edit("ARCHITECTURE.md", "section 18.6: status board row of round 5",
"ideas left: HTML 5 entity names without `;`, `:nth-child(an+b of S)`, `curl` options (headers, POST) |",
"ideas left: `curl` options (headers, POST); HTML 5 entity names without `;` and `:nth-child(an+b of S)` were considered and deliberately skipped (rev 44, 15 and 18.2) |")

p.run()
