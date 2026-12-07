#!/usr/bin/env python3
"""
claude-glob-deep: a new path part `***` = globstar that ALSO enters hidden directories and (as the last
part) lists hidden files, for walkFiles / globMatch / globFilter.   `**` keeps its meaning (skips hidden).

  walkFiles("./tests/***")          every file below ./tests, hidden or not, at any depth
  globMatch(path, "./tests/***")    the same on text
  "./tests/***/*.gcda"              `***` only changes how directories are crossed; the part after it still needs
                                    a literal dot to match a hidden NAME (write "./tests/***/.*" for those)

Files: src/03d_glob.nim (engine), src/16_runner_docs.nim (BuiltinDocs rows), src/22_pager_manual.nim (manual),
ARCHITECTURE.md (rev 80), tests n369 / n370.   No signature changes (09, 13, 19 untouched).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-glob-deep",
          title="`***` part: globstar that also crosses hidden directories (walkFiles / globMatch / globFilter)",
          requires=[])

# base commit seen by the author: e217db9 (+ rev 79 docs: files 03d, 16, 22, ARCHITECTURE.md as uploaded)

# ------------------------------------------------------------------ 03d_glob.nim
p.edit("src/03d_glob.nim", "GlobSeg gets a `deep` flag",
"""    isLit: bool
    lit: string
    isGlobstar: bool
""",
"""    isLit: bool
    lit: string
    isGlobstar: bool          # `**` or `***`
    deep: bool                # `***`: hidden directories / hidden names are crossed too
""")

p.edit("src/03d_glob.nim", "helper globStarOk",
"""proc globIsFile(kind: PathComponent, path: string): bool =
  kind == pcFile or (kind == pcLinkToFile and fileExists(path))
""",
"""proc globIsFile(kind: PathComponent, path: string): bool =
  kind == pcFile or (kind == pcLinkToFile and fileExists(path))

# May the globstar `sg` take the path component `name`? `**` skips hidden names, `***` (deep) takes them;
# `.` and `..` are never taken (walkDir does not list them either, so words and disk agree).
proc globStarOk(sg: GlobSeg, name: string): bool =
  name.len > 0 and name != "." and name != ".." and (sg.deep or name[0] != '.')
""")

p.edit("src/03d_glob.nim", "walker: globstar uses globStarOk",
"""    # `**`: zero or more directories; hidden directories and symlinked directories are not entered
    if last:
      for kind, name in walkDir(dir, relative = true):
        if name[0] != '.' and globIsFile(kind, globJoin(base, name)): outp.add(globJoin(base, name))
    else:
      globWalk(base, segs, idx + 1, outp)
    for kind, name in walkDir(dir, relative = true):
      if name[0] != '.' and kind == pcDir: globWalk(globJoin(base, name), segs, idx, outp)
""",
"""    # `**`: zero or more directories; hidden directories and symlinked directories are not entered.
    # `***` (sg.deep): the same, but hidden directories are entered and hidden files are listed.
    if last:
      for kind, name in walkDir(dir, relative = true):
        if globStarOk(sg, name) and globIsFile(kind, globJoin(base, name)): outp.add(globJoin(base, name))
    else:
      globWalk(base, segs, idx + 1, outp)
    for kind, name in walkDir(dir, relative = true):
      if globStarOk(sg, name) and kind == pcDir: globWalk(globJoin(base, name), segs, idx, outp)
""")

p.edit("src/03d_glob.nim", "globSegs: recognise `***`",
"""    if part == "**":
      sg.isGlobstar = true
    else:
""",
"""    if part == "**" or part == "***":
      sg.isGlobstar = true
      sg.deep = part == "***"    # NOTE(design): not Zsh's `***/` (follow symlinks); symlinked dirs are still never entered
    else:
""")

p.edit("src/03d_glob.nim", "globMatchSegs: globstar uses globStarOk",
"""      for k in wi ..< parts.len:
        if parts[k][0] == '.': return false
      return true
    var k = wi
    while true:
      if globMatchSegs(segs, si + 1, parts, k): return true
      if k >= parts.len or parts[k][0] == '.': return false
      inc k
""",
"""      for k in wi ..< parts.len:
        if not globStarOk(sg, parts[k]): return false
      return true
    var k = wi
    while true:
      if globMatchSegs(segs, si + 1, parts, k): return true
      if k >= parts.len or not globStarOk(sg, parts[k]): return false
      inc k
""")

# ------------------------------------------------------------------ 16_runner_docs.nim (one-line rows!)
p.edit("src/16_runner_docs.nim", "walkFiles row mentions ***",
"""** = any directory depth; {a,b} and {1..9} brace expansion;""",
"""** = any directory depth (skips hidden directories); *** = any depth including hidden directories and files; {a,b} and {1..9} brace expansion;""")

p.edit("src/16_runner_docs.nim", "globMatch row mentions ***",
"""Same pattern language and path rules as walkFiles (braces, extglob, **) but nothing is read from the disk: * and ? stay inside one path part, ** crosses directories, a leading dot must be written.""",
"""Same pattern language and path rules as walkFiles (braces, extglob, **, ***) but nothing is read from the disk: * and ? stay inside one path part, ** crosses directories (not hidden ones), *** crosses hidden ones too, a leading dot must be written otherwise.""")

# ------------------------------------------------------------------ 22_pager_manual.nim (lines <= 78 columns)
p.edit("src/22_pager_manual.nim", "manual section 4: explain ***",
"""  entered, and a symbolic link to a directory is not followed (so a link
  cannot make a loop). "a**b" is just * twice, not recursive.
```
**/*.nim              every .nim file below the current directory
src/**/*.{nash,nsh}   nash files of src and of every directory below it
tests/**/n3[0-9]*.nash
src/**                every file below src
```
""",
"""  entered, and a symbolic link to a directory is not followed (so a link
  cannot make a loop). "a**b" is just * twice, not recursive.
  A path part that is exactly *** works like ** but ALSO goes into hidden
  directories, and at the end it lists hidden files too: "tests/***" is
  every file below tests, whatever its name and however deep. Symbolic
  links to directories are still not followed. "a***b" is just * twice.
  In the middle of a pattern *** only changes which directories are
  crossed: the part after it still needs a literal dot to match a hidden
  name ("tests/***/*.gcda" finds x.gcda inside tests/.cache/, but a file
  named .x.gcda needs "tests/***/.*.gcda").
```
**/*.nim              every .nim file below the current directory
src/**/*.{nash,nsh}   nash files of src and of every directory below it
tests/**/n3[0-9]*.nash
src/**                every file below src
tests/***             every file below tests, hidden ones too
tests/***/*.gcda      .gcda files at any depth, also in hidden directories
```
""")

p.edit("src/22_pager_manual.nim", "manual section 6: *** is not Zsh's ***/",
"""  sensitive, and the Zsh extras (qualifiers like *(.), (#i), <1-9>, ^pat,
  ***/) are not supported. A pattern that ends with / lists nothing.
""",
"""  sensitive, and the Zsh extras (qualifiers like *(.), (#i), <1-9>, ^pat)
  are not supported. Our *** (see 4) is not Zsh's ***/, which follows
  links. A pattern that ends with / lists nothing.
""")

p.edit("src/22_pager_manual.nim", "manual section 7: *** on text",
"""  / and every part is matched against the parts of the pattern; ** takes
  whole directories; a name that starts with a dot is only matched by a
  pattern part that starts with a dot; braces and extended patterns work.
""",
"""  / and every part is matched against the parts of the pattern; ** takes
  whole directories; a name that starts with a dot is only matched by a
  pattern part that starts with a dot (*** is the exception: it takes
  hidden parts too); braces and extended patterns work.
""")

p.edit("src/22_pager_manual.nim", "manual limits: walkFiles line",
"""  $VAR, no Zsh qualifiers or ***/; ** skips hidden and symlinked
  directories; matching is case sensitive; one pattern may expand to at
  most 10000 patterns; extended patterns are always on, so a literal (
""",
"""  $VAR, no Zsh qualifiers; ** skips hidden and symlinked directories, ***
  skips only the symlinked ones; matching is case sensitive; one pattern
  may expand to at most 10000 patterns; extended patterns are always on,
  so a literal (
""")

# ------------------------------------------------------------------ ARCHITECTURE.md
p.edit("ARCHITECTURE.md", "rev 80 line",
"""(291 tests; `check_sync` in sync); no source change.
""",
"""(291 tests; `check_sync` in sync); no source change.
rev 80 = `claude-glob-deep`: a path part that is exactly `***` is a globstar that also enters hidden directories and (as the last part) lists hidden files, in `walkFiles`, `globMatch` and `globFilter` (`GlobSeg.deep`, `globStarOk` in `src/03d_glob.nim`; `**` is unchanged and still skips hidden names; before this rev `***` was just `*`); `BuiltinDocs` rows of `walkFiles` / `globMatch` (16), `:full_help` section 10 parts 4, 6, 7 and the limits (22), tests n369-n370 (not yet run by the maintainer).
""")

p.edit("ARCHITECTURE.md", "section 9: describe ***",
"""The user-facing guide is in `ManualSource` section 10 (22).""",
"""`***` (a whole path part, rev 80) is `**` with `GlobSeg.deep` set: `globStarOk(sg, name)` lets it take hidden names, so `./tests/***` lists every file below `./tests` and `globMatchWord` agrees (`.` and `..` are never taken, symlinked directories are still not entered; the part after `***` keeps the leading-dot rule, so `./tests/***/*.gcda` skips a file named `.x.gcda`, `./tests/***/.*` lists the hidden names). The user-facing guide is in `ManualSource` section 10 (22).""")

p.edit("ARCHITECTURE.md", "section 17: tests n369-n370",
"""two type errors): no fixture, pure text.
""",
"""two type errors): no fixture, pure text.
* n369-n370 (`***`: `walkFiles` on a fixture with hidden directories and files (`g369`, removed at the end), and `globMatch` / `globFilter` on text incl. a deep `.cache` path): compare with `**`, `.` / `..`, the part after `***`.
""")

p.edit("ARCHITECTURE.md", "decision table: ***",
"""`<n-m>`, `***/`) are skipped like other features that only add size |""",
"""`<n-m>`, Zsh's `***/`) are skipped like other features that only add size; `***` (rev 80) is our own spelling of "`**` including hidden directories" (a switch like `dotglob` would need a second parameter in 09) |""")

# ------------------------------------------------------------------ tests
p.new_file("tests/new/n369_glob_deep_walk.nash", "walkFiles with ** and ***",
'''# `***` = `**` that also enters hidden directories and lists hidden files
if dirExists("g369"): removeDir("g369")
createDir("g369/d1/d2")
createDir("g369/.cache/x")
writeFile("g369/a.txt", "a")
writeFile("g369/.hid.txt", "h")
writeFile("g369/d1/b.txt", "b")
writeFile("g369/d1/.c.txt", "c")
writeFile("g369/d1/d2/@pt.nim.c.gcda", "p")
writeFile("g369/.cache/.z", "z")
writeFile("g369/.cache/x/y.gcda", "y")

echo "-- **"
for f in walkFiles("g369/**"):
  echo f
echo "-- ***"
for f in walkFiles("g369/***"):
  echo f
echo "-- **/*.gcda"
for f in walkFiles("g369/**/*.gcda"):
  echo f
echo "-- ***/*.gcda"
for f in walkFiles("g369/***/*.gcda"):
  echo f
echo "-- ***/.*"
for f in walkFiles("g369/***/.*"):
  echo f
echo "-- ./g369/***"
echo walkFiles("./g369/***").len
echo walkFiles("./g369/**").len
removeDir("g369")
''')

p.new_file("tests/new/n369_glob_deep_walk.expected", "expected output of n369",
"""-- **
g369/a.txt
g369/d1/b.txt
g369/d1/d2/@pt.nim.c.gcda
-- ***
g369/.cache/.z
g369/.cache/x/y.gcda
g369/.hid.txt
g369/a.txt
g369/d1/.c.txt
g369/d1/b.txt
g369/d1/d2/@pt.nim.c.gcda
-- **/*.gcda
g369/d1/d2/@pt.nim.c.gcda
-- ***/*.gcda
g369/.cache/x/y.gcda
g369/d1/d2/@pt.nim.c.gcda
-- ***/.*
g369/.cache/.z
g369/.hid.txt
g369/d1/.c.txt
-- ./g369/***
7
3
""")

p.new_file("tests/new/n370_glob_deep_match.nash", "globMatch / globFilter with ***",
'''# text matching: `***` takes hidden parts, `**` does not; `.` and `..` are never taken
let w = "./tests/new/pgo_data/home/bleamz/.cache/nim/nash_d/@ptimes.nim.c.gcda"
echo globMatch(w, "./tests/***")
echo globMatch(w, "./tests/**")
echo globMatch(w, "./tests/***/*.gcda")
echo globMatch(w, "./tests/**/*.gcda")
echo globMatch("./tests/a", "./tests/***")
echo globMatch("./tests/.a", "./tests/***")
echo globMatch("./tests/.a", "./tests/**")
echo globMatch("./tests", "./tests/***")
echo globMatch("./tests/", "./tests/***")
echo globMatch("./tests/..", "./tests/***")
echo globMatch("./tests/x/.git/config", "./tests/***/config")
echo globMatch("./tests/x/.git/config", "./tests/**/config")
echo globMatch("./tests/x/.git/.config", "./tests/***/config")
echo globMatch("./tests/x/.git/.config", "./tests/***/.config")
echo globMatch("tests/x/.git/y", @["src/**", "tests/***"])
let words = @["./tests/a", "./tests/.b/c", "./other/d"]
for x in words.globFilter("./tests/***"):
  echo x
''')

p.new_file("tests/new/n370_glob_deep_match.expected", "expected output of n370",
"""true
false
true
false
true
true
false
false
false
false
true
false
false
true
true
./tests/a
./tests/.b/c
""")

p.run()
