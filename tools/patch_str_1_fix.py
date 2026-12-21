#!/usr/bin/env python3
"""Fix for str-1-measure: Nash has no add(string, string); write the same appends with `&`. No change in src/."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("str-1-fix", title="guard tests and bench case without string add (roadmap 26 S1)", requires=["str-1-measure"])


def fix(name, old, new):
    p.edit("tests/new/%s.nash" % name, "no string add in " + name, old, new)


fix("n670_str_copy", 'b.add("d")', 'b = b & "d"')
fix("n670_str_copy", 'a.add("x")', 'a = a & "x"')
fix("n670_str_copy", 's.add("!")', 's = s & "!"')
fix("n671_str_param", 'x.add("!")', 'x = x & "!"')
fix("n671_str_param", 'y.add("?")', 'y = y & "?"')
fix("n672_str_closure", 's.add("b")\n  echo f()', 's = s & "b"\n  echo f()')
fix("n672_str_closure", 's.add("b")\n  return f', 's = s & "b"\n  return f')
fix("n673_str_grow_in_loop", 's.add(s[i])', 's = s & $s[i]')
fix("n675_str_return", 'a.add("d")', 'a = a & "d"')
fix("n675_str_return", 'b.add("z")', 'b = b & "z"')
fix("n676_str_field_copy", 't.add("!")', 't = t & "!"')
fix("n677_str_elem_copy", 'y.add("d")', 'y = y & "d"')

p.edit("tools/bench_kit/cases/str_append.nash", "no string add in the bench case", "s.add(p)", "s = s & p")
p.edit("tools/bench_kit/bench.py", "str_append out of the default run until string add exists",
       '"str_field", "str_elem", "str_find", "str_append"]', '"str_field", "str_elem", "str_find"]')

RM = "docs/roadmaps/26-perf-string-read.md"
p.edit(RM, "F3", "builtins UNVERIFIED (13 not sent)", "builtins CONFIRMED by timing (`str_find`, x4.4)")
p.edit(RM, "F5", "`for` UNVERIFIED (15 not sent)", "`for` does not copy per step (`str_for`, x2.0)")
p.edit(RM, "status", "findings in 26.3; `for` and builtins still to verify |",
       "findings in 26.3; Nash has no `add(string, string)`, so `str_append` is out of the default run until it exists |")
p.edit("ARCHITECTURE.md", "revision", "**Revision 174** (2026-12-21).", "**Revision 175** (2026-12-21).")
last = "string bench cases, guard tests n670-n679, findings F1-F5. No change in `src/`."
p.edit("docs/HISTORY.md", "history", last, last + "\n* **Rev 175**, `str-1-fix`: n670-n677 and `str_append` used `add` on a string, which Nash does not have; rewritten with `&`. No change in `src/`.")

p.run()
