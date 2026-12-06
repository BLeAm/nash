#!/usr/bin/env python3
"""
walkFiles patterns: brace expansion ({a,b}, {1..5}), extended glob (?(..) *(..) +(..) @(..) !(..)) and
globstar (**) for the builtin walkFiles, through a new pure-Nim engine (src/03d_glob.nim).

Run from the repository root:  python3 tools/patch_walkfiles_glob.py --dry-run   then without the flag.
Files: nash.nim, src/03d_glob.nim (new), src/13_vm_builtins.nim, src/16_runner_docs.nim,
       src/22_pager_manual.nim, ARCHITECTURE.md, tests/new/n358-n363.
Base: ARCHITECTURE.md revision 75 (git short hash: fill in from the pack header).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-walkfiles-glob",
          title="walkFiles: brace expansion, extglob, globstar via src/03d_glob.nim",
          requires=[])

p.new_file('src/03d_glob.nim', 'glob engine: brace expansion, extglob, globstar, file walker',
r'''# Glob engine of `walkFiles` (pure Nim, no dependency on Nash types; ARCHITECTURE.md section 21).
# NOTE(design): one portable matcher instead of the OS `glob()` call: same result on every platform and
# Bash/Zsh features Nim's `walkFiles` lacks (brace expansion, extglob, `**`). It needs only os, strutils,
# tables and algorithm, which nash.nim imports before the first include.

type
  GlobError* = object of CatchableError

const
  GlobMaxBrace* = 10000   # most patterns one brace expansion may produce

type
  GlobKind = enum gkLit, gkAny, gkStar, gkSet, gkExt
  GlobNode = object
    kind: GlobKind
    ch: char                  # gkLit
    neg: bool                 # gkSet: [!...] / [^...]
    lo, hi: seq[char]         # gkSet: ranges (a single char has lo == hi)
    classes: seq[string]      # gkSet: [:alpha:] ...
    mode: char                # gkExt: ? * + @ !
    alts: seq[seq[GlobNode]]  # gkExt: the alternatives a|b|c
  GlobSeg = object            # one path segment of a pattern
    nodes: seq[GlobNode]
    isLit: bool
    lit: string
    isGlobstar: bool

# ---------------------------------------------------------------- brace expansion

# Index of the `}` that closes the `{` at `open`, or -1.
proc braceClose(s: string, open: int): int =
  var depth = 0
  var i = open
  while i < s.len:
    case s[i]
    of '\\': inc i
    of '{': inc depth
    of '}':
      dec depth
      if depth == 0: return i
    else: discard
    inc i
  -1

# Splits `body` at the commas that are not nested in braces and not escaped.
proc braceSplit(body: string): seq[string] =
  var depth = 0
  var cur = ""
  var i = 0
  while i < body.len:
    let c = body[i]
    if c == '\\' and i + 1 < body.len:
      cur.add(c)
      cur.add(body[i + 1])
      i += 2
      continue
    if c == '{': inc depth
    elif c == '}': dec depth
    if c == ',' and depth == 0:
      result.add(cur)
      cur = ""
    else:
      cur.add(c)
    inc i
  result.add(cur)

# `-12` / `007`: value and zero-padding width (0 = no padding, like Bash: padded when an end has a leading zero).
proc braceInt(s: string, v: var int64, width: var int): bool =
  var i = 0
  var neg = false
  if s.len > 0 and s[0] == '-':
    neg = true
    i = 1
  if i >= s.len or s.len - i > 15: return false
  for j in i ..< s.len:
    if s[j] notin {'0' .. '9'}: return false
  v = parseBiggestInt(s[i .. ^1])
  if neg: v = -v
  width = if s[i] == '0' and s.len - i > 1: s.len else: 0
  true

proc bracePad(v: int64, width: int): string =
  let digits = $(if v < 0: -v else: v)
  var body = digits
  let room = if v < 0: width - 1 else: width
  if body.len < room: body = repeat('0', room - body.len) & body
  if v < 0: "-" & body else: body

# `x..y` and `x..y..step` (integers or single letters); empty when `body` is not a sequence.
proc braceSeq(body: string): seq[string] =
  let parts = body.split("..")
  if parts.len < 2 or parts.len > 3: return
  var step = 1'i64
  if parts.len == 3:
    var sv: int64
    var sw: int
    if not braceInt(parts[2], sv, sw): return
    step = abs(sv)
    if step == 0: step = 1
  var a, b: int64
  var wa, wb: int
  if braceInt(parts[0], a, wa) and braceInt(parts[1], b, wb):
    let width = max(wa, wb)
    let count = abs(b - a) div step + 1
    if count > GlobMaxBrace:
      raise newException(GlobError, "brace expansion produces more than " & $GlobMaxBrace & " patterns")
    var v = a
    for _ in 0 ..< int(count):
      result.add(bracePad(v, width))
      v += (if b >= a: step else: -step)
  elif parts[0].len == 1 and parts[1].len == 1 and parts[0][0] in {'a' .. 'z', 'A' .. 'Z'} and
       parts[1][0] in {'a' .. 'z', 'A' .. 'Z'}:
    let ca = int(parts[0][0])
    let cb = int(parts[1][0])
    let count = abs(cb - ca) div int(step) + 1
    var c = ca
    for _ in 0 ..< count:
      result.add($char(c))
      c += (if cb >= ca: int(step) else: -int(step))

# All patterns `s` stands for, in Bash order (alternative by alternative, left part varying slowest).
# A `{` that does not start a valid brace expression (no top-level comma, not a sequence, no closing
# brace) is an ordinary character.
proc braceExpand*(s: string): seq[string] =
  var i = 0
  while i < s.len:
    if s[i] == '\\':
      i += 2
      continue
    if s[i] == '{':
      let close = braceClose(s, i)
      if close > i:
        let body = s[i + 1 ..< close]
        var alts = braceSplit(body)
        if alts.len < 2: alts = braceSeq(body)
        if alts.len > 0:
          let pre = s[0 ..< i]
          let post = s[close + 1 .. ^1]
          for a in alts:
            for r in braceExpand(a & post):
              result.add(pre & r)
              if result.len > GlobMaxBrace:
                raise newException(GlobError, "brace expansion produces more than " & $GlobMaxBrace & " patterns")
          return
    inc i
  result = @[s]

# ---------------------------------------------------------------- segment compiler

# Index of the `)` that closes the `(` at `open`, or -1.
proc globParenClose(p: string, open: int): int =
  var depth = 0
  var i = open
  while i < p.len:
    case p[i]
    of '\\': inc i
    of '(': inc depth
    of ')':
      dec depth
      if depth == 0: return i
    else: discard
    inc i
  -1

# Splits an extglob body at the top-level `|`.
proc globSplitAlts(body: string): seq[string] =
  var depth = 0
  var cur = ""
  var i = 0
  while i < body.len:
    let c = body[i]
    if c == '\\' and i + 1 < body.len:
      cur.add(c)
      cur.add(body[i + 1])
      i += 2
      continue
    if c == '(': inc depth
    elif c == ')': dec depth
    if c == '|' and depth == 0:
      result.add(cur)
      cur = ""
    else:
      cur.add(c)
    inc i
  result.add(cur)

# Parses the bracket expression at p[open] == '['; returns the index after the closing `]`, or -1.
proc globParseSet(p: string, open: int, nd: var GlobNode): int =
  var i = open + 1
  nd = GlobNode(kind: gkSet)
  if i < p.len and p[i] in {'!', '^'}:
    nd.neg = true
    inc i
  var first = true
  while i < p.len:
    let c = p[i]
    if c == ']' and not first: return i + 1
    first = false
    if c == '[' and i + 1 < p.len and p[i + 1] == ':':
      let e = p.find(":]", i + 2)
      if e > 0:
        nd.classes.add(p[i + 2 ..< e])
        i = e + 2
        continue
    var lo = c
    if c == '\\' and i + 1 < p.len:
      inc i
      lo = p[i]
    inc i
    if i + 1 < p.len and p[i] == '-' and p[i + 1] != ']':
      var hi = p[i + 1]
      var adv = 2
      if hi == '\\' and i + 2 < p.len:
        hi = p[i + 2]
        adv = 3
      nd.lo.add(lo)
      nd.hi.add(hi)
      i += adv
    else:
      nd.lo.add(lo)
      nd.hi.add(lo)
  -1

proc globCompile(p: string): seq[GlobNode] =
  var i = 0
  while i < p.len:
    let c = p[i]
    if c in {'?', '*', '+', '@', '!'} and i + 1 < p.len and p[i + 1] == '(':
      let close = globParenClose(p, i + 1)
      if close > 0:
        var nd = GlobNode(kind: gkExt, mode: c)
        for a in globSplitAlts(p[i + 2 ..< close]): nd.alts.add(globCompile(a))
        result.add(nd)
        i = close + 1
        continue
    case c
    of '\\':
      if i + 1 < p.len: inc i
      result.add(GlobNode(kind: gkLit, ch: p[i]))
      inc i
    of '?':
      result.add(GlobNode(kind: gkAny))
      inc i
    of '*':
      if result.len == 0 or result[^1].kind != gkStar: result.add(GlobNode(kind: gkStar))
      inc i
    of '[':
      var nd: GlobNode
      let e = globParseSet(p, i, nd)
      if e > 0:
        result.add(nd)
        i = e
      else:
        result.add(GlobNode(kind: gkLit, ch: '['))
        inc i
    else:
      result.add(GlobNode(kind: gkLit, ch: c))
      inc i

# ---------------------------------------------------------------- segment matcher
# NOTE(design): a node maps a start position to the set of positions where it can end; a sequence
# applies its nodes in turn. That handles every extglob form (also `!(...)` followed by more pattern)
# without backtracking continuations; names are short, so the position sets stay tiny.

proc globMatchEnds(nodes: seq[GlobNode], s: string, start: int): seq[int]

proc globClassHas(cls: string, c: char): bool =
  result = case cls
    of "alpha": c in {'a' .. 'z', 'A' .. 'Z'}
    of "digit": c in {'0' .. '9'}
    of "alnum": c in {'a' .. 'z', 'A' .. 'Z', '0' .. '9'}
    of "upper": c in {'A' .. 'Z'}
    of "lower": c in {'a' .. 'z'}
    of "space": c in {' ', '\t', '\n', '\r', '\f', '\v'}
    of "blank": c in {' ', '\t'}
    of "punct": c in {'!' .. '/', ':' .. '@', '[' .. '`', '{' .. '~'}
    of "xdigit": c in {'0' .. '9', 'a' .. 'f', 'A' .. 'F'}
    of "cntrl": c < ' ' or c == '\x7f'
    of "graph": c in {'!' .. '~'}
    of "print": c in {' ' .. '~'}
    else: false

proc globSetHas(nd: GlobNode, c: char): bool =
  var hit = false
  for k in 0 ..< nd.lo.len:
    if c >= nd.lo[k] and c <= nd.hi[k]:
      hit = true
      break
  if not hit:
    for cls in nd.classes:
      if globClassHas(cls, c):
        hit = true
        break
  hit != nd.neg

proc globStep(nd: GlobNode, s: string, si: int): seq[int] =
  case nd.kind
  of gkLit:
    if si < s.len and s[si] == nd.ch: result.add(si + 1)
  of gkAny:
    if si < s.len: result.add(si + 1)
  of gkStar:
    for q in si .. s.len: result.add(q)
  of gkSet:
    if si < s.len and globSetHas(nd, s[si]): result.add(si + 1)
  of gkExt:
    var once: seq[int]
    var onceMark = newSeq[bool](s.len + 1)
    for alt in nd.alts:
      for q in globMatchEnds(alt, s, si):
        if not onceMark[q]:
          onceMark[q] = true
          once.add(q)
    case nd.mode
    of '@':
      result = once
    of '!':
      # NOTE(design): everything that is not a whole match of one alternative.
      for q in si .. s.len:
        if not onceMark[q]: result.add(q)
    of '?':
      result = once
      if not onceMark[si]: result.add(si)
    else:   # '*' and '+': repeat the alternatives
      var mark = newSeq[bool](s.len + 1)
      var frontier: seq[int]
      if nd.mode == '*':
        mark[si] = true
        result.add(si)
      for q in once:
        if not mark[q]:
          mark[q] = true
          result.add(q)
          frontier.add(q)
      while frontier.len > 0:
        var next: seq[int]
        for p in frontier:
          for alt in nd.alts:
            for q in globMatchEnds(alt, s, p):
              if not mark[q]:
                mark[q] = true
                result.add(q)
                next.add(q)
        frontier = next

proc globMatchEnds(nodes: seq[GlobNode], s: string, start: int): seq[int] =
  var cur = @[start]
  for nd in nodes:
    var mark = newSeq[bool](s.len + 1)
    var nxt: seq[int]
    for p in cur:
      for q in globStep(nd, s, p):
        if not mark[q]:
          mark[q] = true
          nxt.add(q)
    cur = nxt
    if cur.len == 0: break
  result = cur

# Does `name` (one path component) match the compiled segment? A leading `.` of the name needs a literal `.`.
proc globMatchName(nodes: seq[GlobNode], name: string): bool =
  if name.len > 0 and name[0] == '.' and
     not (nodes.len > 0 and nodes[0].kind == gkLit and nodes[0].ch == '.'):
    return false
  for q in globMatchEnds(nodes, name, 0):
    if q == name.len: return true
  false

# ---------------------------------------------------------------- walker

proc globJoin(base, name: string): string =
  if base.len == 0: name
  elif base[^1] == '/': base & name
  else: base & "/" & name

proc globIsFile(kind: PathComponent, path: string): bool =
  kind == pcFile or (kind == pcLinkToFile and fileExists(path))

proc globWalk(base: string, segs: seq[GlobSeg], idx: int, outp: var seq[string]) =
  let last = idx == segs.high
  let sg = segs[idx]
  let dir = if base.len == 0: "." else: base
  if sg.isGlobstar:
    # `**`: zero or more directories; hidden directories and symlinked directories are not entered
    if last:
      for kind, name in walkDir(dir, relative = true):
        if name[0] != '.' and globIsFile(kind, globJoin(base, name)): outp.add(globJoin(base, name))
    else:
      globWalk(base, segs, idx + 1, outp)
    for kind, name in walkDir(dir, relative = true):
      if name[0] != '.' and kind == pcDir: globWalk(globJoin(base, name), segs, idx, outp)
  elif sg.isLit:
    let path = globJoin(base, sg.lit)
    if last:
      if fileExists(path): outp.add(path)
    elif dirExists(path):
      globWalk(path, segs, idx + 1, outp)
  else:
    for kind, name in walkDir(dir, relative = true):
      if globMatchName(sg.nodes, name):
        let path = globJoin(base, name)
        if last:
          if globIsFile(kind, path): outp.add(path)
        elif kind == pcDir or kind == pcLinkToDir:
          globWalk(path, segs, idx + 1, outp)

# The files that one brace-free pattern matches (unsorted).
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

# `walkFiles`: brace expansion, then glob (with extglob and `**`) per expanded pattern. The files of one
# pattern are sorted by path; patterns keep the brace order; a file found twice is listed once.
# Raises GlobError when a brace expression is too large.
proc globFiles*(pattern: string): seq[string] =
  var pat = pattern
  when defined(windows): pat = pat.replace('\\', '/')
  var seen = initTable[string, bool]()
  for one in braceExpand(pat):
    var found: seq[string]
    globOne(one, found)
    found.sort()
    for f in found:
      if not seen.hasKey(f):
        seen[f] = true
        result.add(f)
''')

p.edit('nash.nim', 'include the glob engine before 04',
r'''include "src/03c_css_select.nim"
''',
r'''include "src/03c_css_select.nim"
include "src/03d_glob.nim"
''')

p.edit('src/13_vm_builtins.nim', 'walkFiles uses globFiles (03d); a too large brace expression is a ValueError',
r'''    of "walkFiles":
      var fs: seq[Val]
      for p in walkFiles(av(0).vStr): fs.add(Val(kind: vkStr, vStr: p))
''',
r'''    of "walkFiles":
      var fs: seq[Val]
      try:
        for p in globFiles(av(0).vStr): fs.add(Val(kind: vkStr, vStr: p))
      except GlobError as e:
        rfail("walkFiles: " & e.msg, line, "ValueError")
''')

p.edit('src/16_runner_docs.nim', 'walkFiles row: describe the pattern language',
r'''  BuiltinDoc(name: "walkFiles", sig: "walkFiles(pattern: string): seq[string]", category: "File I/O", desc: "Return all files matching a glob pattern (e.g. \"*.nash\")."),''',
r'''  BuiltinDoc(name: "walkFiles", sig: "walkFiles(pattern: string): seq[string]", category: "File I/O", desc: "Return the files that match a glob pattern, sorted. Wildcards: * ? [a-z] [!x] [[:digit:]]; ** = any directory depth; {a,b} and {1..9} brace expansion; extended patterns ?(a|b) *(a|b) +(a|b) @(a|b) !(a|b); a leading dot must be written; a backslash escapes. See :full_help section 10."),''')

p.edit('src/22_pager_manual.nim', 'manual section 10: walkFiles pattern guide',
r'''  arguments (section 6) except those listed there.
@@BUILTINS@@
''',
r'''  arguments (section 6) except those listed there.
### walkFiles: file patterns (glob)
  walkFiles(pattern) returns the FILES whose path matches `pattern`, as a
  seq[string] sorted by path. The pattern is a path: every part between
  slashes is matched against the entries of one directory. Paths keep the
  form of the pattern ("src/*.nash" gives "src/a.nash", "./x/*" gives
  "./x/a"). No match is an empty seq, not an error. Only files (and
  symbolic links to files) are listed, never directories. Nash has its own
  matcher, so a pattern means the same on every platform.
### 1. Wildcards (inside one path part, they never match a slash)
  *             any run of characters, also none: *.nash  a*  *test*
  ?             exactly one character: file?.txt (file1.txt, not file.txt)
  [abc]         one character of the set: [abc].txt
  [a-z]         one character of a range; mix freely: [a-cx-z0-9]
  [!abc]        one character NOT in the set ([^abc] works too)
  [[:digit:]]   one character of a class: alpha digit alnum upper lower
                space blank punct xdigit cntrl graph print
  A name that starts with a dot is hidden: it is not matched by * ? [..]
  or **, so "*.txt" skips ".notes.txt". Write the dot yourself to include
  hidden names: ".*.txt", ".config/*". The entries . and .. never match.
### 2. Alternatives and sequences: {..} (brace expansion)
  {a,b,c}       a or b or c: src/*.{nash,nsh}  {lib,tests}/*.nash
  {1..5}        a number sequence 1 2 3 4 5; {5..1} counts down
  {1..10..3}    with a step: 1 4 7 10
  {01..10}      zero padded when an end has a leading zero: 01 02 .. 10
  {a..e}        a letter sequence: a b c d e
  Braces nest ({a,b{1,2}}) and may be used several times in one pattern.
  The pattern is first expanded into plain patterns, in the order written,
  and each of them is searched: "{b,a}.txt" lists b.txt before a.txt. The
  files of one expanded pattern are sorted, a file found twice is listed
  once, and a name that does not exist simply gives nothing (the braces do
  not invent files). A { that opens no valid expression stays an ordinary
  character: "{x}" (no comma, no sequence), "{}" and "{a,b" are literal.
  One pattern may expand to at most 10000 patterns, else walkFiles raises
  ValueError ("brace expansion produces more than 10000 patterns").
### 3. Extended patterns: ?(..) *(..) +(..) @(..) !(..)
  Like Bash extglob (always on). The alternatives are separated by | and
  are patterns themselves: they may hold * ? [..] and other extended
  patterns.
  ?(a|b)        zero or one of the alternatives
  *(a|b)        zero or more of them, one after the other
  +(a|b)        one or more of them
  @(a|b)        exactly one of them
  !(a|b)        any text that is NOT a whole alternative
  Examples for the files foo.c foo.h bar.c bar.h readme:
```
*.@(c|h)         bar.c bar.h foo.c foo.h    # one of two endings
!(*.h)           bar.c foo.c readme         # everything but .h files
!(foo).c         bar.c                      # a stem other than foo
*.!(h)           bar.c foo.c                # an ending other than h
+([a-z]).h       bar.h foo.h                # letters only, 1 or more
ba?(r).c         bar.c                      # "ba" then optionally "r"
```
  A ( without a preceding ? * + @ ! is an ordinary character, so
  "f(1).txt" is the file f(1).txt. The five forms need a closing ): with
  none, the characters stay ordinary ("*(x" is * then "(x"). Note the
  change for old scripts: "*(1)" used to mean * followed by "(1)".
### 4. Any depth: **
  A path part that is exactly ** stands for zero or more directories.
  A ** at the end lists every file below. Hidden directories are not
  entered, and a symbolic link to a directory is not followed (so a link
  cannot make a loop). "a**b" is just * twice, not recursive.
```
**/*.nim              every .nim file below the current directory
src/**/*.{nash,nsh}   nash files of src and of every directory below it
tests/**/n3[0-9]*.nash
src/**                every file below src
```
### 5. Special characters in names
  A backslash makes the next character literal: "a\*b.txt" is the file
  a*b.txt, "x\{1,2\}" the file x{1,2}, "f\(1\).txt" the file f(1).txt,
  "\?(x)" a ? and then (x). A set works as well: "a[*]b.txt". On Windows
  a backslash is a path separator like /, so use sets ("a[*]b") there. In
  a Nash string write the backslash twice ("a\\*b.txt") or use r"a\*b.txt".
### 6. Using walkFiles
```
for f in walkFiles("src/**/*.nash"):
  echo f
let logs = walkFiles("logs/app-{2024,2025}-??.log")
if walkFiles("build/*.o").len == 0:
  echo "nothing built yet"
let rest = walkFiles("docs/!(*.md)")       # all files of docs but .md
```
  Differences from a shell: there is no ~ or $VAR expansion (use
  expandTilde and getEnv), only existing files come back (no directories,
  no pattern text left over when nothing matches), the matching is case
  sensitive, and the Zsh extras (qualifiers like *(.), (#i), <1-9>, ^pat,
  ***/) are not supported. A pattern that ends with / lists nothing.
  For directories use listDir, or walkDirRec(root, true) and filter.
@@BUILTINS@@
''')

p.edit('src/22_pager_manual.nim', 'manual section 13: walkFiles limits',
r'''  loadHtml(url) shells out to curl (no cookies, headers or POST).
''',
r'''  loadHtml(url) shells out to curl (no cookies, headers or POST).
  walkFiles: Nash matches the patterns itself (see section 10): no ~ or
  $VAR, no Zsh qualifiers or ***/; ** skips hidden and symlinked
  directories; matching is case sensitive; one pattern may expand to at
  most 10000 patterns; extended patterns are always on, so a literal (
  after ? * + @ ! needs a backslash.
''')

p.edit('ARCHITECTURE.md', 'revision line',
r'''**Revision 75** (2026-12-07).''',
r'''**Revision 76** (2026-12-07).''')

p.edit('ARCHITECTURE.md', 'history entry rev 76',
r'''is one orange token).
''',
r'''is one orange token).
rev 76 = `walkfiles-glob`: the builtin `walkFiles` no longer calls Nim's `walkFiles` (OS `glob()`); new pure-Nim engine `src/03d_glob.nim` (`braceExpand`, `globFiles`, `GlobError`, included after 03c) with Bash/Zsh brace expansion (`{a,b}`, nested, `{1..5}`, `{5..1}`, `{01..10..2}`, `{a..e}`), `[..]` sets (`!` / `^`, POSIX classes), extended glob (`?(..)` `*(..)` `+(..)` `@(..)` `!(..)`, always on), globstar `**` and `\` escapes; the files of one expanded pattern are sorted, patterns keep the brace order, duplicates are dropped; a brace expression above 10000 patterns is a `ValueError`; the `walkFiles` branch in 13, the `BuiltinDocs` row (16), `nash.nim` (include), the `:full_help` manual (22: new guide in section 10, limits in 13), section 9, section 17, tests n358-n363 (not yet run by the maintainer: expected previous count + 6 tests passed; `check_sync.py` unchanged: 48 lexer words, 245 builtins typed, 251 documented rows).
''')

p.edit('ARCHITECTURE.md', 'repository layout: 03d',
r'''src/03c_css_select.nim        # CSS selector compiler + matcher for HtmlNode (pure Nim, section 18)
''',
r'''src/03c_css_select.nim        # CSS selector compiler + matcher for HtmlNode (pure Nim, section 18)
src/03d_glob.nim              # glob engine of walkFiles: brace expansion, extglob, ** (pure Nim, section 9)
''')

p.edit('ARCHITECTURE.md', 'section 9: walkFiles patterns',
r'''**Unicode (13, ''',
r'''**walkFiles patterns (03d, 13):** `walkFiles(pattern)` runs `globFiles` (03d), a pure-Nim engine that needs no Nash types (like 03b/03c), instead of Nim's `walkFiles` (OS `glob()`). Steps: `braceExpand` (Bash order; a `{` that is not a valid brace expression is an ordinary character; more than `GlobMaxBrace` = 10000 patterns raises `GlobError`, which 13 turns into `ValueError`) → each expanded pattern is split at `/` into `GlobSeg`s (a literal, `**`, or a compiled `seq[GlobNode]`) → `globWalk` (a literal segment is tested with `fileExists` / `dirExists` without listing a directory; `**` enters real, non-hidden directories only, never a symlinked one) → the files of one pattern are sorted, patterns are concatenated in brace order, duplicates are dropped. A segment is matched with position sets (`globStep` / `globMatchEnds`: a node maps a start position to the set of end positions), which covers `?(..) *(..) +(..) @(..) !(..)` without continuation backtracking; `!(..)` yields every end position that is not a whole match of one alternative. A name that starts with `.` needs a literal `.` as the first node of the segment (`*`, `?`, `[..]`, `**` skip hidden names). Only files and links to files are returned; a pattern that ends with `/` returns nothing; on Windows `\` is turned into `/` (no escape character there; not tested by the maintainer). The signature is unchanged, so 09 and the `BuiltinDocs` sig did not change. The user-facing guide is in `ManualSource` section 10 (22).

**Unicode (13, ''')

p.edit('ARCHITECTURE.md', 'decision log: walkFiles matcher',
r'''the highlighter needs nothing because a native alias is a key of `moduleAliases` |
''',
r'''the highlighter needs nothing because a native alias is a key of `moduleAliases` |
| (rev 76, section 9) `walkFiles` uses its own matcher (`src/03d_glob.nim`) instead of Nim's `walkFiles` / OS `glob()`; extended glob is always on; `**` is a globstar that skips hidden and symlinked directories; results are sorted per expanded pattern and keep the brace order | one behaviour on every platform (Nim's call is `glob()` on POSIX and `FindFirstFile` on Windows, with no braces, `**` or extglob); extglob is always on because a literal `?(`, `*(`, `+(`, `@(` or `!(` in a file name is rare and can be escaped, and a switch would need a second parameter (09); the Zsh-only extras (qualifiers, `(#i)`, `<n-m>`, `***/`) are skipped like other features that only add size |
''')

p.edit('ARCHITECTURE.md', 'testing: n358-n363',
r'''* The runner executes each script with its directory as cwd; helper modules go in `lib/` (never run directly).
''',
r'''* The runner executes each script with its directory as cwd; helper modules go in `lib/` (never run directly).
* n358-n363 (`walkFiles` patterns: wildcards, braces, extglob, globstar, edge cases, brace limit): each script builds its own fixture directory (`g358` .. `g362`, next to the script) with `createDir` / `writeFile` and removes it at the end; n363 is an error test.
''')

p.new_file('tests/new/n358_walkfiles_wildcards.expected', 'test n358_walkfiles_wildcards.expected',
r'''star: g358/a1.txt g358/a2.txt g358/ab.txt g358/b1.txt g358/f10.txt g358/f2.txt
question: g358/a1.txt g358/a2.txt g358/ab.txt
set: g358/a1.txt g358/a2.txt
range: g358/a1.txt g358/b1.txt
not1: g358/b1.txt g358/f10.txt g358/f2.txt
not2: g358/b1.txt g358/f10.txt g358/f2.txt
class: g358/a1.txt g358/a2.txt g358/b1.txt g358/f2.txt
hidden: g358/.hidden.txt
middle: g358/sub/x.txt
literal: g358/c.md
missing:
dir:
slash:
sorted: g358/f10.txt g358/f2.txt
dotslash: ./g358/c.md
''')

p.new_file('tests/new/n358_walkfiles_wildcards.nash', 'test n358_walkfiles_wildcards.nash',
r'''# walkFiles patterns: walkfiles wildcards
proc touch(p: string) =
  createDir(parentDir(p))
  writeFile(p, "x")

proc show(label: string, xs: seq[string]) =
  echo label & ": " & join(xs, " ")

if dirExists("g358"):
  removeDir("g358")
touch("g358/a1.txt")
touch("g358/a2.txt")
touch("g358/ab.txt")
touch("g358/b1.txt")
touch("g358/.hidden.txt")
touch("g358/c.md")
touch("g358/f10.txt")
touch("g358/f2.txt")
touch("g358/sub/x.txt")

show("star", walkFiles("g358/*.txt"))
show("question", walkFiles("g358/a?.txt"))
show("set", walkFiles("g358/a[12].txt"))
show("range", walkFiles("g358/[a-b]1.txt"))
show("not1", walkFiles("g358/[!a]*.txt"))
show("not2", walkFiles("g358/[^a]*.txt"))
show("class", walkFiles("g358/[[:alpha:]][[:digit:]].txt"))
show("hidden", walkFiles("g358/.*.txt"))
show("middle", walkFiles("g358/*/x.txt"))
show("literal", walkFiles("g358/c.md"))
show("missing", walkFiles("g358/none.txt"))
show("dir", walkFiles("g358/su*"))
show("slash", walkFiles("g358/sub/"))
show("sorted", walkFiles("g358/f*.txt"))
show("dotslash", walkFiles("./g358/*.md"))

removeDir("g358")
''')

p.new_file('tests/new/n359_walkfiles_braces.expected', 'test n359_walkfiles_braces.expected',
r'''pair: g359/a.txt g359/b.txt
order: g359/b.txt g359/a.txt
ext: g359/a.txt g359/b.txt g359/f01.txt g359/f02.txt g359/f03.txt g359/f1.txt g359/f10.txt g359/f2.txt g359/c.md
seq: g359/f1.txt g359/f2.txt
down: g359/f2.txt g359/f1.txt
step: g359/f1.txt g359/f10.txt
pad: g359/f01.txt g359/f02.txt g359/f03.txt
letters: g359/a.txt g359/b.txt g359/c.md
nested: g359/a.txt g359/f1.txt g359/f2.txt
product: g359/a.txt g359/b.txt
dup: g359/a.txt
literal1:
literal2:
single: g359/a.txt
''')

p.new_file('tests/new/n359_walkfiles_braces.nash', 'test n359_walkfiles_braces.nash',
r'''# walkFiles patterns: walkfiles braces
proc touch(p: string) =
  createDir(parentDir(p))
  writeFile(p, "x")

proc show(label: string, xs: seq[string]) =
  echo label & ": " & join(xs, " ")

if dirExists("g359"):
  removeDir("g359")
touch("g359/a.txt")
touch("g359/b.txt")
touch("g359/c.md")
touch("g359/d.log")
touch("g359/f1.txt")
touch("g359/f2.txt")
touch("g359/f10.txt")
touch("g359/f01.txt")
touch("g359/f02.txt")
touch("g359/f03.txt")

show("pair", walkFiles("g359/{a,b}.txt"))
show("order", walkFiles("g359/{b,a}.txt"))
show("ext", walkFiles("g359/*.{txt,md}"))
show("seq", walkFiles("g359/f{1..3}.txt"))
show("down", walkFiles("g359/f{2..1}.txt"))
show("step", walkFiles("g359/f{1..10..9}.txt"))
show("pad", walkFiles("g359/f{01..03}.txt"))
show("letters", walkFiles("g359/{a..c}.*"))
show("nested", walkFiles("g359/{a,f{1,2}}.txt"))
show("product", walkFiles("g359/{a,b}{.txt,.md}"))
show("dup", walkFiles("g359/{a,a}.txt"))
show("literal1", walkFiles("g359/{a}.txt"))
show("literal2", walkFiles("g359/a{}.txt"))
show("single", walkFiles("g359/{a..a}.txt"))

removeDir("g359")
''')

p.new_file('tests/new/n360_walkfiles_extglob.expected', 'test n360_walkfiles_extglob.expected',
r'''optional: g360/ba.txt g360/baz.txt
zero-or-more: g360/ba.txt g360/baz.txt g360/bazz.txt
one-or-more: g360/baz.txt g360/bazz.txt
exactly-one: g360/barr.txt g360/baz.txt
not-h: g360b/bar.c g360b/foo.c g360b/readme
not-stem: g360b/bar.c
not-ext: g360b/bar.c g360b/foo.c
either: g360b/bar.c g360b/bar.h g360b/foo.c g360b/foo.h
with-braces: g360b/foo.c g360b/foo.h g360b/bar.c g360b/bar.h
repeat-groups: g360b/bar.c g360b/bar.h g360b/foo.c g360b/foo.h
not-two: g360b/bar.c g360b/bar.h g360b/foo.c g360b/foo.h g360b/readme
nested: g360b/bar.h g360b/foo.h
''')

p.new_file('tests/new/n360_walkfiles_extglob.nash', 'test n360_walkfiles_extglob.nash',
r'''# walkFiles patterns: walkfiles extglob
proc touch(p: string) =
  createDir(parentDir(p))
  writeFile(p, "x")

proc show(label: string, xs: seq[string]) =
  echo label & ": " & join(xs, " ")

if dirExists("g360"):
  removeDir("g360")
if dirExists("g360b"):
  removeDir("g360b")
touch("g360/ba.txt")
touch("g360/baz.txt")
touch("g360/bazz.txt")
touch("g360/barr.txt")
touch("g360b/foo.c")
touch("g360b/foo.h")
touch("g360b/bar.c")
touch("g360b/bar.h")
touch("g360b/readme")

show("optional", walkFiles("g360/ba?(z).txt"))
show("zero-or-more", walkFiles("g360/ba*(z).txt"))
show("one-or-more", walkFiles("g360/ba+(z).txt"))
show("exactly-one", walkFiles("g360/ba@(z|rr).txt"))
show("not-h", walkFiles("g360b/!(*.h)"))
show("not-stem", walkFiles("g360b/!(foo).c"))
show("not-ext", walkFiles("g360b/*.!(h)"))
show("either", walkFiles("g360b/@(*.c|*.h)"))
show("with-braces", walkFiles("g360b/{foo,bar}.@(c|h)"))
show("repeat-groups", walkFiles("g360b/+(f|b)@(oo|ar).?"))
show("not-two", walkFiles("g360b/!(foo|bar)*"))
show("nested", walkFiles("g360b/@(foo|b@(a|x)r).h"))

removeDir("g360")
removeDir("g360b")
''')

p.new_file('tests/new/n361_walkfiles_globstar.expected', 'test n361_walkfiles_globstar.expected',
r'''all-nash: g361/a.nash g361/lib/b.nash g361/lib/deep/c.nash
everything: g361/a.nash g361/lib/b.nash g361/lib/deep/c.nash g361/lib/deep/d.txt g361/other/f.txt
deep-braces: g361/lib/deep/c.nash g361/lib/deep/d.txt
one: g361/lib/deep/c.nash
below-lib: g361/lib/b.nash g361/lib/deep/c.nash
twice: g361/lib/deep/c.nash
hidden-dir: g361/.hid/e.nash
subdirs-only: g361/lib/b.nash g361/lib/deep/c.nash g361/lib/deep/d.txt g361/other/f.txt
none:
''')

p.new_file('tests/new/n361_walkfiles_globstar.nash', 'test n361_walkfiles_globstar.nash',
r'''# walkFiles patterns: walkfiles globstar
proc touch(p: string) =
  createDir(parentDir(p))
  writeFile(p, "x")

proc show(label: string, xs: seq[string]) =
  echo label & ": " & join(xs, " ")

if dirExists("g361"):
  removeDir("g361")
touch("g361/a.nash")
touch("g361/lib/b.nash")
touch("g361/lib/deep/c.nash")
touch("g361/lib/deep/d.txt")
touch("g361/.hid/e.nash")
touch("g361/other/f.txt")

show("all-nash", walkFiles("g361/**/*.nash"))
show("everything", walkFiles("g361/**"))
show("deep-braces", walkFiles("g361/**/deep/*.{nash,txt}"))
show("one", walkFiles("g361/**/c.nash"))
show("below-lib", walkFiles("g361/lib/**/*.nash"))
show("twice", walkFiles("g361/**/**/c.nash"))
show("hidden-dir", walkFiles("g361/.hid/**"))
show("subdirs-only", walkFiles("g361/*/**"))
show("none", walkFiles("g361/**/zzz"))

removeDir("g361")
''')

p.new_file('tests/new/n362_walkfiles_edge.expected', 'test n362_walkfiles_edge.expected',
r'''plain-paren: g362/x(y).dat
escaped-paren: g362/x(y).dat
escaped-brace: g362/x{y}.dat
space: g362/sp ace.txt
braces-literal:
unclosed-brace:
unclosed-set:
unclosed-ext:
empty:
named: g362/a1.txt
caught
''')

p.new_file('tests/new/n362_walkfiles_edge.nash', 'test n362_walkfiles_edge.nash',
r'''# walkFiles patterns: walkfiles edge
proc touch(p: string) =
  createDir(parentDir(p))
  writeFile(p, "x")

proc show(label: string, xs: seq[string]) =
  echo label & ": " & join(xs, " ")

if dirExists("g362"):
  removeDir("g362")
touch("g362/a1.txt")
touch("g362/x(y).dat")
touch("g362/x{y}.dat")
touch("g362/sp ace.txt")

show("plain-paren", walkFiles("g362/x(y).dat"))
show("escaped-paren", walkFiles("g362/x\\(y\\).dat"))
show("escaped-brace", walkFiles("g362/x\\{y\\}.dat"))
show("space", walkFiles("g362/sp ace.txt"))
show("braces-literal", walkFiles("g362/{a1}.txt"))
show("unclosed-brace", walkFiles("g362/{a1.txt"))
show("unclosed-set", walkFiles("g362/[a1.txt"))
show("unclosed-ext", walkFiles("g362/@(a1.txt"))
show("empty", walkFiles(""))
show("named", walkFiles(pattern = "g362/a1.*"))
try:
  echo walkFiles("{1..100}{1..100}{1..100}").len
except ValueError as e:
  if e.msg.contains("brace expansion"):
    echo "caught"

removeDir("g362")
''')

p.new_file('tests/new/n363_walkfiles_brace_limit.nash', 'test n363_walkfiles_brace_limit.nash',
r'''# expect-error: brace expansion produces more than
echo walkFiles("{1..100}{1..100}{1..100}").len
''')

p.run()
