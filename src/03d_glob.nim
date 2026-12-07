# Glob engine of `walkFiles` (pure Nim, no dependency on Nash types; ARCHITECTURE.md section 21).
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
    isGlobstar: bool          # `**` or `***`
    deep: bool                # `***`: hidden directories / hidden names are crossed too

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

# May the globstar `sg` take the path component `name`? `**` skips hidden names, `***` (deep) takes them;
# `.` and `..` are never taken (walkDir does not list them either, so words and disk agree).
proc globStarOk(sg: GlobSeg, name: string): bool =
  name.len > 0 and name != "." and name != ".." and (sg.deep or name[0] != '.')

# The entries of `dir` as (kind, name). A directory that cannot be listed (no permission, removed while we
# walk) gives no entries, like in a shell glob; entries read before an error are kept.
proc globList(dir: string): seq[(PathComponent, string)] =
  try:
    for kind, name in walkDir(dir, relative = true):
      result.add((kind, name))
  except OSError:
    discard

proc globWalk(base: string, segs: seq[GlobSeg], idx: int, outp: var seq[string]) =
  let last = idx == segs.high
  let sg = segs[idx]
  let dir = if base.len == 0: "." else: base
  if sg.isGlobstar:
    # `**`: zero or more directories; hidden directories and symlinked directories are not entered.
    # `***` (sg.deep): the same, but hidden directories are entered and hidden files are listed.
    let entries = globList(dir)
    if last:
      for (kind, name) in entries:
        if globStarOk(sg, name) and globIsFile(kind, globJoin(base, name)): outp.add(globJoin(base, name))
    else:
      globWalk(base, segs, idx + 1, outp)
    for (kind, name) in entries:
      if globStarOk(sg, name) and kind == pcDir: globWalk(globJoin(base, name), segs, idx, outp)
  elif sg.isLit:
    let path = globJoin(base, sg.lit)
    if last:
      if fileExists(path): outp.add(path)
    elif dirExists(path):
      globWalk(path, segs, idx + 1, outp)
  else:
    for (kind, name) in globList(dir):
      if globMatchName(sg.nodes, name):
        let path = globJoin(base, name)
        if last:
          if globIsFile(kind, path): outp.add(path)
        elif kind == pcDir or kind == pcLinkToDir:
          globWalk(path, segs, idx + 1, outp)

# The path segments of a brace-free pattern (empty parts, i.e. leading, trailing and doubled slashes, are dropped).
proc globSegs(p: string): seq[GlobSeg] =
  for part in p.split('/'):
    if part.len == 0: continue
    var sg: GlobSeg
    if part == "**" or part == "***":
      sg.isGlobstar = true
      sg.deep = part == "***"    # NOTE(design): not Zsh's `***/` (follow symlinks); symlinked dirs are still never entered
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
        if not globStarOk(sg, parts[k]): return false
      return true
    var k = wi
    while true:
      if globMatchSegs(segs, si + 1, parts, k): return true
      if k >= parts.len or not globStarOk(sg, parts[k]): return false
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
