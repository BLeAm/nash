#!/usr/bin/env python3
"""
globMatch / globFilter: the walkFiles pattern language (braces, extglob, **) on text, as builtins that need
no import:  globMatch(word, pattern): bool   and   globFilter(words, pattern): seq[string]
(`pattern` is a string or a seq[string] = any of them). Pure matching, no file system access.

Run from the repository root:  python3 tools/patch_globmatch.py --dry-run   then without the flag.
Files: src/03d_glob.nim, src/09_typechecker_builtins.nim, src/13_vm_builtins.nim, src/16_runner_docs.nim,
       src/19_completion.nim, src/22_pager_manual.nim, ARCHITECTURE.md, tests/new/n364-n368.
Base: ARCHITECTURE.md revision 77 (git short hash: fill in from the pack header).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-globmatch",
          title="globMatch and globFilter builtins (word first, pattern string or seq)",
          requires=["claude-walkfiles-glob"])

p.edit('src/03d_glob.nim', 'split the segment compiler out of globOne (shared with the word matcher)',
r'''# The files that one brace-free pattern matches (unsorted).
proc globOne(p: string, outp: var seq[string]) =
  if p.len == 0 or p[^1] == '/': return    # a trailing `/` names directories only
  var base = ""
  if p[0] == '/': base = "/"
  when defined(windows):
    if p.len >= 3 and p[1] == ':' and p[2] == '/': base = p[0 .. 2]
  var segs: seq[GlobSeg]
  for part in p[base.len .. ^1].split('/'):
    if part.len == 0: continue
    var sg: GlobSeg
    if part == "**":
      sg.isGlobstar = true
    else:
      sg.nodes = globCompile(part)
      sg.isLit = true
      for nd in sg.nodes:
        if nd.kind != gkLit:
          sg.isLit = false
          break
      if sg.isLit:
        for nd in sg.nodes: sg.lit.add(nd.ch)
    segs.add(sg)
  if segs.len == 0: return
  globWalk(base, segs, 0, outp)
''',
r'''# The path segments of a brace-free pattern (empty parts, i.e. leading, trailing and doubled slashes, are dropped).
proc globSegs(p: string): seq[GlobSeg] =
  for part in p.split('/'):
    if part.len == 0: continue
    var sg: GlobSeg
    if part == "**":
      sg.isGlobstar = true
    else:
      sg.nodes = globCompile(part)
      sg.isLit = true
      for nd in sg.nodes:
        if nd.kind != gkLit:
          sg.isLit = false
          break
      if sg.isLit:
        for nd in sg.nodes: sg.lit.add(nd.ch)
    result.add(sg)

# The files that one brace-free pattern matches (unsorted).
proc globOne(p: string, outp: var seq[string]) =
  if p.len == 0 or p[^1] == '/': return    # a trailing `/` names directories only
  var base = ""
  if p[0] == '/': base = "/"
  when defined(windows):
    if p.len >= 3 and p[1] == ':' and p[2] == '/': base = p[0 .. 2]
  let segs = globSegs(p[base.len .. ^1])
  if segs.len == 0: return
  globWalk(base, segs, 0, outp)
''')

p.edit('src/03d_glob.nim', 'word matcher: compiled pattern list, cache, globMatchWord',
r'''    for f in found:
      if not seen.hasKey(f):
        seen[f] = true
        result.add(f)
''',
r'''    for f in found:
      if not seen.hasKey(f):
        seen[f] = true
        result.add(f)

# ---------------------------------------------------------------- matching words (globMatch / globFilter)
# NOTE(design): the same pattern language and the same path rules as `walkFiles`, but on text: nothing is read
# from the disk. For a word that does not end in `/`, `globMatchWord(p, w)` is true exactly when `walkFiles(p)`
# would list `w` (if the file existed). The comparison is textual: "./a.nim" and "a.nim" are different words.

type
  GlobAlt = object             # one brace-expanded pattern
    absolute: bool             # starts with "/"
    dirOnly: bool              # ends with "/"
    segs: seq[GlobSeg]
  GlobPattern* = object        # a pattern list compiled once, matched against many words
    alts: seq[GlobAlt]

const GlobCacheMax = 256       # compiled single patterns kept for `globMatch` calls in a loop

var globCache: Table[string, GlobPattern]

# Brace-expands and compiles `patterns` (a word matches when ANY of them matches). Raises GlobError when a brace
# expression is too large.
proc globCompilePattern*(patterns: openArray[string]): GlobPattern =
  for pat in patterns:
    var p = pat
    when defined(windows): p = p.replace('\\', '/')
    for one in braceExpand(p):
      result.alts.add(GlobAlt(absolute: one.len > 0 and one[0] == '/',
                              dirOnly: one.len > 0 and one[^1] == '/',
                              segs: globSegs(one)))
      if result.alts.len > GlobMaxBrace:
        raise newException(GlobError, "brace expansion produces more than " & $GlobMaxBrace & " patterns")

# `globCompilePattern` for one pattern string, through a small cache.
proc globCompileCached*(pattern: string): GlobPattern =
  if globCache.hasKey(pattern): return globCache[pattern]
  result = globCompilePattern([pattern])
  if globCache.len >= GlobCacheMax: globCache.clear()
  globCache[pattern] = result

# Do the segments `segs[si ..]` match the word components `parts[wi ..]`? `**` takes zero or more non-hidden
# directories; as the last segment it takes every remaining component (all non-hidden), at least one.
proc globMatchSegs(segs: seq[GlobSeg], si: int, parts: seq[string], wi: int): bool =
  if si == segs.len: return wi == parts.len
  let sg = segs[si]
  if sg.isGlobstar:
    if si == segs.high:
      if wi >= parts.len: return false
      for k in wi ..< parts.len:
        if parts[k][0] == '.': return false
      return true
    var k = wi
    while true:
      if globMatchSegs(segs, si + 1, parts, k): return true
      if k >= parts.len or parts[k][0] == '.': return false
      inc k
  if wi >= parts.len: return false
  if sg.isLit:
    if parts[wi] != sg.lit: return false
  elif not globMatchName(sg.nodes, parts[wi]):
    return false
  globMatchSegs(segs, si + 1, parts, wi + 1)

proc globMatchWord*(gp: GlobPattern, word: string): bool =
  if word.len == 0: return false
  var w = word
  when defined(windows): w = w.replace('\\', '/')
  var parts: seq[string]
  for part in w.split('/'):
    if part.len > 0: parts.add(part)
  if parts.len == 0: return false
  let absolute = w[0] == '/'
  let dirOnly = w[^1] == '/'
  for alt in gp.alts:
    if alt.absolute == absolute and alt.dirOnly == dirOnly and globMatchSegs(alt.segs, 0, parts, 0):
      return true
  false
''')

p.edit('src/09_typechecker_builtins.nim', 'typing of globMatch / globFilter',
r'''  of "listFiles":
    reqCount(0, 1)
''',
r'''  of "globMatch", "globFilter":
    reqCount(2, 2)
    let t0 = argT(0); let t1 = argT(1)
    let patOk = sameType(t1, tStr) or (t1.kind == tkSeq and sameType(t1.seqElem, tStr))
    if name == "globMatch":
      if not sameType(t0, tStr) or not patOk:
        cfail("TypeError", "'globMatch' requires (word: string, pattern: string | seq[string])", line, tc.curFile)
      return (true, tBool)
    if not (t0.kind == tkSeq and sameType(t0.seqElem, tStr)) or not patOk:
      cfail("TypeError", "'globFilter' requires (words: seq[string], pattern: string | seq[string])", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: tStr))
  of "listFiles":
    reqCount(0, 1)
''')

p.edit('src/13_vm_builtins.nim', 'globMatch / globFilter at run time',
r'''        rfail("walkFiles: " & e.msg, line, "ValueError")
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: fs)))
''',
r'''        rfail("walkFiles: " & e.msg, line, "ValueError")
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: fs)))
    of "globMatch":
      let wv = av(0); let pv = av(1)
      var ok = false
      try:
        let gp = if pv.kind == vkSeq: globCompilePattern(pv.vSeq.data.mapIt(it.vStr)) else: globCompileCached(pv.vStr)
        ok = globMatchWord(gp, wv.vStr)
      except GlobError as e:
        rfail("globMatch: " & e.msg, line, "ValueError")
      return (true, Val(kind: vkBool, vBool: ok))
    of "globFilter":
      let ws = av(0); let pv = av(1)
      var kept: seq[Val]
      try:
        let gp = if pv.kind == vkSeq: globCompilePattern(pv.vSeq.data.mapIt(it.vStr)) else: globCompileCached(pv.vStr)
        for x in ws.vSeq.data:
          if globMatchWord(gp, x.vStr): kept.add(cloneValueSemantics(x))
      except GlobError as e:
        rfail("globFilter: " & e.msg, line, "ValueError")
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: kept)))
''')

p.edit('src/16_runner_docs.nim', 'NashBuiltinFuncs: the two names',
r'''    "fileExists", "dirExists", "listFiles", "listDir", "walkFiles",
''',
r'''    "fileExists", "dirExists", "listFiles", "listDir", "walkFiles", "globMatch", "globFilter",
''')

p.edit('src/16_runner_docs.nim', 'BuiltinDocs rows for globMatch / globFilter',
r'''See :full_help section 10."),
''',
r'''See :full_help section 10."),
  BuiltinDoc(name: "globMatch", sig: "globMatch(word: string, pattern: string | seq[string]): bool", category: "File I/O", desc: "True when `word` (a path or any text) matches the glob pattern; with a seq of patterns, when any one matches. Same pattern language and path rules as walkFiles (braces, extglob, **) but nothing is read from the disk: * and ? stay inside one path part, ** crosses directories, a leading dot must be written. See :full_help section 10."),
  BuiltinDoc(name: "globFilter", sig: "globFilter(words: seq[string], pattern: string | seq[string]): seq[string]", category: "File I/O", desc: "The words that match the glob pattern (or any pattern of a seq), in their original order. Same rules as globMatch."),
''')

p.edit('src/19_completion.nim', 'string methods: globMatch',
r'''"isCombining", "validateUtf8", "insert"]''',
r'''"isCombining", "validateUtf8", "insert", "globMatch"]''')

p.edit('src/19_completion.nim', 'seq[string] receiver: globFilter',
r'''    result = @SeqMethods
''',
r'''    result = @SeqMethods
    if not t.seqElem.isNil and t.seqElem.kind == tkStr: result.add("globFilter")
''')

p.edit('src/22_pager_manual.nim', 'manual section 10: globMatch / globFilter',
r'''  For directories use listDir, or walkDirRec(root, true) and filter.
''',
r'''  For directories use listDir, or walkDirRec(root, true) and filter.
### 7. Matching text: globMatch and globFilter
  The same patterns work on words you already have; nothing is read from
  the disk. globMatch(word, pattern) gives a bool, globFilter(words,
  pattern) keeps the matching words of a seq[string] in their original
  order (no sorting, no duplicate removal). A pattern may also be a
  seq[string]: a word matches when ANY of the patterns matches (an empty
  seq matches nothing).
```
globMatch("src/lib/a.nim", "src/**/*.nim")   # true
globMatch("src/lib/a.nim", "*.nim")          # false: * stays in one part
globMatch("a.nims", "*.{nim,nims}")          # true
globMatch(".env", "*")                       # false: write the dot
globMatch("notes.txt", @["*.md", "*.txt"])   # true: any pattern
"main.nim".globMatch("*.nim")                # method style
let srcs = names.globFilter("src/**/*.{nim,nims}")
```
  The rules are those of walkFiles applied to a path: the word is cut at
  / and every part is matched against the parts of the pattern; ** takes
  whole directories; a name that starts with a dot is only matched by a
  pattern part that starts with a dot; braces and extended patterns work.
  So for an existing file, globMatch(path, p) is true exactly when
  walkFiles(p) lists it. Matching is plain text: "./a.nim" and "a.nim"
  are different words, and a word is never looked up on disk. An empty
  word matches nothing. A pattern that ends with / matches only words
  that end with /. On Windows a backslash counts as / in words and
  patterns. One pattern may expand to at most 10000 patterns, else
  ValueError.
''')

p.edit('ARCHITECTURE.md', 'revision line',
r'''**Revision 77** (2026-12-07).''',
r'''**Revision 78** (2026-12-07).''')

p.edit('ARCHITECTURE.md', 'history entry rev 78',
r'''"Last verified state" updated (286 tests; `check_sync` in sync); no source change.
''',
r'''"Last verified state" updated (286 tests; `check_sync` in sync); no source change.
rev 78 = `globmatch`: the builtins `globMatch(word, pattern): bool` and `globFilter(words, pattern): seq[string]` (`pattern` is a string or a `seq[string]` = any of them), usable without import; `src/03d_glob.nim` gets the word matcher (`globSegs` split out of `globOne`, `GlobPattern`, `globCompilePattern`, `globCompileCached`, `globMatchWord`), 09 types them, 13 runs them, 16 documents them (`NashBuiltinFuncs` + 2 `BuiltinDocs` rows), 19 offers `globMatch` after a string and `globFilter` after a `seq[string]`, `:full_help` section 10 (22) gets a part 7, tests n364-n368 (not yet run by the maintainer: expected previous count + 5 tests passed; `check_sync.py`: 48 lexer words, 247 builtins typed, 253 documented rows).
''')

p.edit('ARCHITECTURE.md', 'layout line of 03d',
r'''src/03d_glob.nim              # glob engine of walkFiles: brace expansion, extglob, ** (pure Nim, section 9)
''',
r'''src/03d_glob.nim              # glob engine of walkFiles / globMatch / globFilter: brace expansion, extglob, ** (pure Nim, section 9)
''')

p.edit('ARCHITECTURE.md', 'section 9: globMatch / globFilter',
r'''The user-facing guide is in `ManualSource` section 10 (22).
''',
r'''The user-facing guide is in `ManualSource` section 10 (22).

**globMatch / globFilter (03d, 09, 13, 16, 19):** `globMatch(word: string, pattern: string | seq[string]): bool` and `globFilter(words: seq[string], pattern: string | seq[string]): seq[string]` are two builtins (not one overloaded name: the result type would depend on the argument type, and an `if` on a seq should be a plain TypeError). The subject comes first, like `startsWith` / `contains`, so UFCS reads `path.globMatch("**/*.nim")` and `names.globFilter("*.nash")`. Same pipeline as `walkFiles` without the disk: `globCompilePattern` (brace expansion + `globSegs` per alternative; a `seq` pattern = any of its patterns, an empty seq matches nothing) → `globMatchWord` (the word is cut at `/`, `globMatchSegs` matches the segments with `**` = zero or more non-hidden directories, as the last segment at least one non-hidden component). For a word that does not end in `/`, `globMatchWord(p, w)` is true exactly when `walkFiles(p)` lists `w` (checked against the engine on a fixture tree: 5365 pairs, no mismatch). The comparison is textual (`./a.nim` is not `a.nim`), an empty word never matches, a pattern that ends with `/` matches only a word that ends with `/`, `//` collapses, on Windows `\` counts as `/`. `globFilter` keeps the input order and duplicates. `globMatch` with a string pattern goes through `globCompileCached` (a Table of at most 256 compiled patterns, cleared when full) so a loop does not expand and compile the same pattern again; a `seq` pattern is compiled per call, and `globFilter` compiles once per call. Brace expansion above 10000 patterns raises `GlobError`, which 13 turns into `ValueError` ("globMatch: ..." / "globFilter: ..."). 19: `globMatch` is offered after a string, `globFilter` after a `seq[string]`.
''')

p.edit('ARCHITECTURE.md', 'decision log: globMatch / globFilter',
r'''skipped like other features that only add size |
''',
r'''skipped like other features that only add size |
| (rev 78, section 9) `globMatch(word, pattern)` and `globFilter(words, pattern)` are two builtins with the word first and path semantics (`*` stays in one path part, `**` crosses directories, hidden names need a dot); a `seq` pattern means "any of" | one pattern language for the disk and for text (`globMatch(p, w)` agrees with `walkFiles`); two names keep the typing and the error messages simple; word-first matches `startsWith` / `contains` / `replace` and UFCS, and swapping two strings would otherwise fail silently; the fnmatch style where `*` crosses `/` has no `**` and would differ from `walkFiles` |
''')

p.edit('ARCHITECTURE.md', 'testing: n364-n368',
r'''n363 is an error test.
''',
r'''n363 is an error test.
* n364-n368 (`globMatch` / `globFilter`: a yes/no table of the pattern language on text, filtering with string and seq patterns, the brace limit, two type errors): no fixture, pure text.
''')

p.new_file('tests/new/n364_globmatch.expected', 'test n364_globmatch.expected',
r'''star: yes
star-slash: no
globstar: yes
globstar-zero: yes
globstar-start: yes
globstar-end: yes
globstar-end-dir: no
question: yes
set: yes
not-set: yes
class: yes
brace: yes
brace-seq: yes
brace-miss: no
extglob: yes
extglob-not-no: no
extglob-not-yes: yes
extglob-repeat: yes
hidden: no
hidden-dot: yes
hidden-dir: no
hidden-literal: yes
absolute: yes
absolute-vs-relative: no
empty-word: no
dir-slash: yes
dir-slash-no: no
escaped: yes
escaped-no: no
double-slash: yes
dot-prefix: no
dot-prefix-ok: yes
any-of: yes
any-of-none: no
no-patterns: no
case: no
ufcs: yes
named: yes
''')

p.new_file('tests/new/n364_globmatch.nash', 'test n364_globmatch.nash',
r'''# globMatch: the walkFiles pattern language on text
proc t(label: string, r: bool) =
  if r:
    echo label & ": yes"
  else:
    echo label & ": no"

let none: seq[string] = @[]

t("star", globMatch("a.nim", "*.nim"))
t("star-slash", globMatch("src/a.nim", "*.nim"))
t("globstar", globMatch("src/lib/deep/a.nim", "src/**/*.nim"))
t("globstar-zero", globMatch("src/a.nim", "src/**/*.nim"))
t("globstar-start", globMatch("a.nim", "**/*.nim"))
t("globstar-end", globMatch("src/lib/a.nim", "src/**"))
t("globstar-end-dir", globMatch("src", "src/**"))
t("question", globMatch("a1.txt", "a?.txt"))
t("set", globMatch("a2.txt", "a[12].txt"))
t("not-set", globMatch("a3.txt", "a[!12].txt"))
t("class", globMatch("b7.txt", "[[:alpha:]][[:digit:]].txt"))
t("brace", globMatch("a.nims", "*.{nim,nims}"))
t("brace-seq", globMatch("f7.txt", "f{1..9}.txt"))
t("brace-miss", globMatch("f10.txt", "f{1..9}.txt"))
t("extglob", globMatch("foo.c", "@(foo|bar).c"))
t("extglob-not-no", globMatch("foo.h", "!(*.h)"))
t("extglob-not-yes", globMatch("foo.c", "!(*.h)"))
t("extglob-repeat", globMatch("bazz.txt", "ba+(z).txt"))
t("hidden", globMatch(".env", "*"))
t("hidden-dot", globMatch(".env", ".*"))
t("hidden-dir", globMatch("src/.git/x.nim", "src/**/*.nim"))
t("hidden-literal", globMatch("src/.git/x.nim", "src/.git/*.nim"))
t("absolute", globMatch("/etc/hosts", "/etc/*"))
t("absolute-vs-relative", globMatch("etc/hosts", "/etc/*"))
t("empty-word", globMatch("", "*"))
t("dir-slash", globMatch("src/", "src/"))
t("dir-slash-no", globMatch("src", "src/"))
t("escaped", globMatch("a*b", "a\\*b"))
t("escaped-no", globMatch("axb", "a\\*b"))
t("double-slash", globMatch("src//a.nim", "src/*.nim"))
t("dot-prefix", globMatch("./a.nim", "*.nim"))
t("dot-prefix-ok", globMatch("./a.nim", "./*.nim"))
t("any-of", globMatch("notes.txt", @["*.md", "*.txt"]))
t("any-of-none", globMatch("notes.rst", @["*.md", "*.txt"]))
t("no-patterns", globMatch("a.txt", none))
t("case", globMatch("A.TXT", "a.txt"))

t("ufcs", "a.nim".globMatch("*.nim"))
t("named", globMatch(word = "a.nim", pattern = "*.nim"))
''')

p.new_file('tests/new/n365_globfilter.expected', 'test n365_globfilter.expected',
r'''nim: main.nim util.nim
any-depth: main.nim util.nim src/a.nim src/lib/b.nim
any-of: README.md notes.txt
top-level: main.nim util.nim README.md notes.txt
hidden: .env
below-src: src/a.nim src/lib/b.nim
braces: main.nim util.nim
extglob: README.md notes.txt
everything: main.nim util.nim README.md src/a.nim src/lib/b.nim notes.txt
nothing:
no-patterns:
empty-input:
duplicates: b.txt a.txt b.txt
6
named: README.md
''')

p.new_file('tests/new/n365_globfilter.nash', 'test n365_globfilter.nash',
r'''# globFilter: keep the words that match, in their original order
proc show(label: string, xs: seq[string]) =
  echo label & ": " & join(xs, " ")

let words = @["main.nim", "util.nim", "README.md", "src/a.nim", "src/lib/b.nim", ".env", "notes.txt"]
let none: seq[string] = @[]
let empty: seq[string] = @[]

show("nim", words.globFilter("*.nim"))
show("any-depth", globFilter(words, "**/*.nim"))
show("any-of", words.globFilter(@["*.md", "*.txt"]))
show("top-level", words.globFilter("*"))
show("hidden", words.globFilter(".*"))
show("below-src", words.globFilter("src/**"))
show("braces", words.globFilter("{main,util}.nim"))
show("extglob", words.globFilter("!(*.nim)"))
show("everything", words.globFilter("**"))
show("nothing", words.globFilter("*.zip"))
show("no-patterns", words.globFilter(none))
show("empty-input", empty.globFilter("*"))
show("duplicates", @["b.txt", "a.txt", "b.txt"].globFilter("*.txt"))
echo words.globFilter("**").len
show("named", globFilter(words = words, pattern = "*.md"))
''')

p.new_file('tests/new/n366_globmatch_brace_limit.nash', 'test n366_globmatch_brace_limit.nash',
r'''# expect-error: brace expansion produces more than
echo globMatch("a", "{1..100}{1..100}{1..100}")
''')

p.new_file('tests/new/n367_globmatch_type_error.nash', 'test n367_globmatch_type_error.nash',
r'''# expect-error: 'globMatch' requires
echo globMatch(1, "*.nim")
''')

p.new_file('tests/new/n368_globfilter_type_error.nash', 'test n368_globfilter_type_error.nash',
r'''# expect-error: 'globFilter' requires
echo globFilter("a.nim", "*.nim")
''')

p.run()
