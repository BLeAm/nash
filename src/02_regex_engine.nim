# ==============================================================================
# 1b. Regex engine (backtracking matcher, PCRE-flavoured, no external libraries)
# ==============================================================================
type
  RxKind = enum
    rxEmpty, rxChar, rxLit, rxAny, rxSet, rxSeq, rxAlt, rxRepeat, rxGroup, rxBackref,
    rxBol, rxEol, rxWordB, rxNotWordB, rxStartText, rxEndText, rxEndTextNl, rxLook

  RxNode = ref object
    case kind: RxKind
    of rxEmpty, rxWordB, rxNotWordB, rxStartText, rxEndText, rxEndTextNl:
      discard
    of rxChar:
      ch: char
      icase: bool
    of rxLit:
      lit: string
      litICase: bool
    of rxAny:
      dotAll: bool
    of rxSet:
      negate: bool
      bits: set[char]
      uAll: bool
      uRanges: seq[(int, int)]
    of rxSeq, rxAlt:
      kids: seq[RxNode]
    of rxRepeat:
      sub: RxNode
      minRep: int
      maxRep: int
      lazy: bool
    of rxGroup:
      gsub: RxNode
      gIndex: int
    of rxBackref:
      refIndex: int
      refICase: bool
    of rxBol, rxEol:
      multiline: bool
    of rxLook:
      lsub: RxNode
      ahead: bool
      neg: bool

  RegexObj = ref object
    root: RxNode
    ngroups: int
    names: seq[tuple[name: string, idx: int]]
    pattern: string
    flags: string
    prefix: string

  RxParser = object
    src: string
    pos: int
    ngroups: int
    maxRef: int
    names: seq[tuple[name: string, idx: int]]
    icase: bool
    multiline: bool
    dotAll: bool
    extended: bool

  RxMatcher = ref object
    s: string
    caps: seq[int]
    steps: int
    endPos: int

  RxCont = proc(pos: int): bool {.closure.}

const
  RxWordBits = {'a'..'z', 'A'..'Z', '0'..'9', '_'}
  RxSpaceBits = {' ', '\t', '\n', '\r', '\f', '\v'}
  RxDigitBits = {'0'..'9'}
  RxAscii = {'\x00'..'\x7f'}

proc rxFail(msg, pat: string) {.noreturn.} =
  rfail("Invalid regex '" & pat & "': " & msg)

proc rxDecode(s: string, i: int): (int, int) =
  let b = ord(s[i])
  if b < 0x80: return (b, 1)
  var n = 1
  var cp = b
  if b >= 0xF0:
    n = 4
    cp = b and 0x07
  elif b >= 0xE0:
    n = 3
    cp = b and 0x0F
  elif b >= 0xC0:
    n = 2
    cp = b and 0x1F
  else:
    return (b, 1)
  if i + n > s.len: return (b, 1)
  for k in 1 ..< n:
    cp = (cp shl 6) or (ord(s[i + k]) and 0x3F)
  (cp, n)

proc rxEncode(cp: int): string =
  if cp < 0x80:
    result = $char(cp)
  elif cp < 0x800:
    result = $char(0xC0 or (cp shr 6)) & $char(0x80 or (cp and 0x3F))
  elif cp < 0x10000:
    result = $char(0xE0 or (cp shr 12)) & $char(0x80 or ((cp shr 6) and 0x3F)) &
             $char(0x80 or (cp and 0x3F))
  else:
    result = $char(0xF0 or (cp shr 18)) & $char(0x80 or ((cp shr 12) and 0x3F)) &
             $char(0x80 or ((cp shr 6) and 0x3F)) & $char(0x80 or (cp and 0x3F))

proc rxCpNode(cp: int, icase: bool): RxNode =
  if cp < 0x80:
    let c = char(cp)
    return RxNode(kind: rxChar, ch: (if icase: toLowerAscii(c) else: c), icase: icase)
  var kids: seq[RxNode]
  for b in rxEncode(cp):
    kids.add(RxNode(kind: rxChar, ch: b, icase: false))
  RxNode(kind: rxSeq, kids: kids)

proc rxAddRange(node: RxNode, lo, hi: int) =
  var c = lo
  while c <= hi and c < 128:
    node.bits.incl(char(c))
    inc c
  if hi >= 128:
    node.uRanges.add((max(lo, 128), hi))

proc rxFoldSet(node: RxNode) =
  for c in 'a'..'z':
    if c in node.bits or toUpperAscii(c) in node.bits:
      node.bits.incl(c)
      node.bits.incl(toUpperAscii(c))

proc rxAddClassEscape(node: RxNode, c: char): bool =
  case c
  of 'd':
    node.bits = node.bits + RxDigitBits
  of 'D':
    node.bits = node.bits + (RxAscii - RxDigitBits)
    node.uAll = true
  of 'w':
    node.bits = node.bits + RxWordBits
    node.uAll = true
  of 'W':
    node.bits = node.bits + (RxAscii - RxWordBits)
  of 's':
    node.bits = node.bits + RxSpaceBits
  of 'S':
    node.bits = node.bits + (RxAscii - RxSpaceBits)
    node.uAll = true
  else:
    return false
  true

proc rxAddPosix(node: RxNode, name: string): bool =
  case name
  of "alpha": node.bits = node.bits + {'a'..'z', 'A'..'Z'}
  of "digit": node.bits = node.bits + RxDigitBits
  of "alnum": node.bits = node.bits + {'a'..'z', 'A'..'Z', '0'..'9'}
  of "upper": node.bits = node.bits + {'A'..'Z'}
  of "lower": node.bits = node.bits + {'a'..'z'}
  of "space": node.bits = node.bits + RxSpaceBits
  of "blank": node.bits = node.bits + {' ', '\t'}
  of "punct": node.bits = node.bits + {'!'..'/', ':'..'@', '['..'`', '{'..'~'}
  of "xdigit": node.bits = node.bits + {'0'..'9', 'a'..'f', 'A'..'F'}
  of "word": node.bits = node.bits + RxWordBits
  of "cntrl": node.bits = node.bits + {'\x00'..'\x1f', '\x7f'}
  of "print": node.bits = node.bits + {' '..'~'}
  of "graph": node.bits = node.bits + {'!'..'~'}
  else: return false
  true

proc rxSimpleEscape(c: char): int =
  case c
  of 'n': 10
  of 't': 9
  of 'r': 13
  of 'f': 12
  of 'v': 11
  of 'a': 7
  of 'e': 27
  of '0': 0
  else: -1

proc rxReadCp(p: var RxParser): int =
  let (cp, n) = rxDecode(p.src, p.pos)
  p.pos += n
  cp

proc rxParseHex(p: var RxParser): int =
  var digits = ""
  if p.pos < p.src.len and p.src[p.pos] == '{':
    inc p.pos
    while p.pos < p.src.len and p.src[p.pos] != '}':
      digits.add(p.src[p.pos])
      inc p.pos
    if p.pos >= p.src.len: rxFail("missing '}' in \\x{...}", p.src)
    inc p.pos
  else:
    while digits.len < 2 and p.pos < p.src.len and p.src[p.pos] in HexDigits:
      digits.add(p.src[p.pos])
      inc p.pos
  if digits.len == 0: return 0
  try:
    return parseHexInt(digits)
  except ValueError:
    rxFail("bad hex escape", p.src)

proc rxParseAlt(p: var RxParser): RxNode

proc rxParseClass(p: var RxParser): RxNode =
  # p.pos is just after '['
  let node = RxNode(kind: rxSet)
  if p.pos < p.src.len and p.src[p.pos] == '^':
    node.negate = true
    inc p.pos
  var first = true
  while true:
    if p.pos >= p.src.len: rxFail("missing ']'", p.src)
    let c = p.src[p.pos]
    if c == ']' and not first:
      inc p.pos
      break
    first = false
    var lo = -1
    if c == '[' and p.pos + 1 < p.src.len and p.src[p.pos + 1] == ':':
      let close = p.src.find(":]", p.pos + 2)
      if close > 0:
        let name = p.src[p.pos + 2 ..< close]
        if not node.rxAddPosix(name):
          rxFail("unknown POSIX class '" & name & "'", p.src)
        p.pos = close + 2
        continue
    if c == '\\':
      inc p.pos
      if p.pos >= p.src.len: rxFail("trailing backslash", p.src)
      let e = p.src[p.pos]
      inc p.pos
      if node.rxAddClassEscape(e): continue
      if e == 'b':
        lo = 8
      elif e == 'x':
        lo = rxParseHex(p)
      else:
        let sc = rxSimpleEscape(e)
        if sc >= 0:
          lo = sc
        else:
          dec p.pos
          lo = p.rxReadCp()
    else:
      lo = p.rxReadCp()
    if p.pos + 1 < p.src.len and p.src[p.pos] == '-' and p.src[p.pos + 1] != ']':
      inc p.pos
      var hi = lo
      if p.src[p.pos] == '\\':
        inc p.pos
        if p.pos >= p.src.len: rxFail("trailing backslash", p.src)
        let e = p.src[p.pos]
        inc p.pos
        if e == 'x':
          hi = rxParseHex(p)
        else:
          let sc = rxSimpleEscape(e)
          if sc >= 0:
            hi = sc
          else:
            dec p.pos
            hi = p.rxReadCp()
      else:
        hi = p.rxReadCp()
      if hi < lo: rxFail("range out of order in character class", p.src)
      node.rxAddRange(lo, hi)
    else:
      node.rxAddRange(lo, lo)
  if p.icase: node.rxFoldSet()
  node

proc rxParseEscape(p: var RxParser): RxNode =
  # p.pos is just after '\'
  if p.pos >= p.src.len: rxFail("trailing backslash", p.src)
  let c = p.src[p.pos]
  inc p.pos
  case c
  of 'd', 'D', 'w', 'W', 's', 'S':
    let node = RxNode(kind: rxSet)
    discard node.rxAddClassEscape(c)
    return node
  of 'b': return RxNode(kind: rxWordB)
  of 'B': return RxNode(kind: rxNotWordB)
  of 'A': return RxNode(kind: rxStartText)
  of 'z': return RxNode(kind: rxEndText)
  of 'Z': return RxNode(kind: rxEndTextNl)
  of 'x': return rxCpNode(rxParseHex(p), p.icase)
  of 'k':
    if p.pos >= p.src.len or p.src[p.pos] notin {'<', '{', '\''}:
      rxFail("\\k must be followed by <name>", p.src)
    let open = p.src[p.pos]
    let closeCh = (if open == '<': '>' elif open == '{': '}' else: '\'')
    inc p.pos
    var name = ""
    while p.pos < p.src.len and p.src[p.pos] != closeCh:
      name.add(p.src[p.pos])
      inc p.pos
    if p.pos >= p.src.len: rxFail("unterminated \\k<name>", p.src)
    inc p.pos
    for nm in p.names:
      if nm.name == name:
        p.maxRef = max(p.maxRef, nm.idx)
        return RxNode(kind: rxBackref, refIndex: nm.idx, refICase: p.icase)
    rxFail("unknown group name '" & name & "'", p.src)
  of '1'..'9':
    var num = $c
    while p.pos < p.src.len and p.src[p.pos] in {'0'..'9'} and
          parseInt(num & p.src[p.pos]) <= p.ngroups:
      num.add(p.src[p.pos])
      inc p.pos
    let g = parseInt(num)
    p.maxRef = max(p.maxRef, g)
    return RxNode(kind: rxBackref, refIndex: g, refICase: p.icase)
  of 'Q':
    var kids: seq[RxNode]
    while p.pos < p.src.len:
      if p.src[p.pos] == '\\' and p.pos + 1 < p.src.len and p.src[p.pos + 1] == 'E':
        p.pos += 2
        break
      let ch = p.src[p.pos]
      kids.add(RxNode(kind: rxChar, ch: (if p.icase: toLowerAscii(ch) else: ch), icase: p.icase))
      inc p.pos
    if kids.len == 0: return RxNode(kind: rxEmpty)
    return RxNode(kind: rxSeq, kids: kids)
  of 'p', 'P', 'R', 'X', 'G', 'C', 'K', 'h', 'H', 'N', 'u', 'U', 'L', 'l':
    rxFail("unsupported escape \\" & $c, p.src)
  else:
    let sc = rxSimpleEscape(c)
    if sc >= 0: return rxCpNode(sc, p.icase)
    dec p.pos
    return rxCpNode(p.rxReadCp(), p.icase)

proc rxParseGroup(p: var RxParser): RxNode =
  # p.pos is just after '('
  var capIndex = 0
  var look = 0          # 0 = normal group, 1 = lookahead, 2 = lookbehind
  var neg = false
  let sI = p.icase
  let sM = p.multiline
  let sS = p.dotAll
  let sX = p.extended
  if p.pos < p.src.len and p.src[p.pos] == '?':
    inc p.pos
    if p.pos >= p.src.len: rxFail("unterminated group", p.src)
    let c = p.src[p.pos]
    if c == ':' or c == '>':
      inc p.pos
    elif c == '=':
      inc p.pos
      look = 1
    elif c == '!':
      inc p.pos
      look = 1
      neg = true
    elif c == '#':
      while p.pos < p.src.len and p.src[p.pos] != ')': inc p.pos
      if p.pos < p.src.len: inc p.pos
      return nil
    elif c == '<' and p.pos + 1 < p.src.len and p.src[p.pos + 1] in {'=', '!'}:
      look = 2
      neg = p.src[p.pos + 1] == '!'
      p.pos += 2
    elif c == '<' or c == '\'' or (c == 'P' and p.pos + 1 < p.src.len and p.src[p.pos + 1] == '<'):
      var j = p.pos
      if c == 'P': inc j
      let open = p.src[j]
      let closeCh = (if open == '<': '>' else: '\'')
      inc j
      var name = ""
      while j < p.src.len and p.src[j] != closeCh:
        name.add(p.src[j])
        inc j
      if j >= p.src.len or name.len == 0: rxFail("bad group name", p.src)
      p.pos = j + 1
      inc p.ngroups
      capIndex = p.ngroups
      p.names.add((name, capIndex))
    else:
      var on = true
      var fi = p.icase
      var fm = p.multiline
      var fs = p.dotAll
      var fx = p.extended
      while p.pos < p.src.len and p.src[p.pos] notin {')', ':'}:
        case p.src[p.pos]
        of '-': on = false
        of 'i': fi = on
        of 'm': fm = on
        of 's': fs = on
        of 'x': fx = on
        else: rxFail("unknown group syntax '(?" & p.src[p.pos] & "'", p.src)
        inc p.pos
      if p.pos >= p.src.len: rxFail("unterminated group", p.src)
      if p.src[p.pos] == ')':
        inc p.pos
        p.icase = fi
        p.multiline = fm
        p.dotAll = fs
        p.extended = fx
        return nil
      inc p.pos
      p.icase = fi
      p.multiline = fm
      p.dotAll = fs
      p.extended = fx
  else:
    inc p.ngroups
    capIndex = p.ngroups
  let inner = p.rxParseAlt()
  if p.pos >= p.src.len or p.src[p.pos] != ')': rxFail("missing ')'", p.src)
  inc p.pos
  p.icase = sI
  p.multiline = sM
  p.dotAll = sS
  p.extended = sX
  if look == 0:
    return RxNode(kind: rxGroup, gsub: inner, gIndex: capIndex)
  RxNode(kind: rxLook, lsub: inner, ahead: look == 1, neg: neg)

proc rxParseAtom(p: var RxParser): RxNode =
  let c = p.src[p.pos]
  inc p.pos
  case c
  of '.': return RxNode(kind: rxAny, dotAll: p.dotAll)
  of '^': return RxNode(kind: rxBol, multiline: p.multiline)
  of '$': return RxNode(kind: rxEol, multiline: p.multiline)
  of '[': return p.rxParseClass()
  of '(': return p.rxParseGroup()
  of '\\': return p.rxParseEscape()
  of '*', '+', '?': rxFail("nothing to repeat", p.src)
  else:
    dec p.pos
    return rxCpNode(p.rxReadCp(), p.icase)

proc rxParseQuant(p: var RxParser, atom: RxNode): RxNode =
  if p.pos >= p.src.len: return atom
  var mn = 0
  var mx = -1
  let c = p.src[p.pos]
  if c == '*':
    inc p.pos
  elif c == '+':
    mn = 1
    inc p.pos
  elif c == '?':
    mx = 1
    inc p.pos
  elif c == '{':
    var j = p.pos + 1
    var a = ""
    while j < p.src.len and p.src[j] in {'0'..'9'}:
      a.add(p.src[j])
      inc j
    if a.len == 0: return atom
    if j < p.src.len and p.src[j] == '}':
      mn = parseInt(a)
      mx = mn
      p.pos = j + 1
    elif j < p.src.len and p.src[j] == ',':
      inc j
      var b = ""
      while j < p.src.len and p.src[j] in {'0'..'9'}:
        b.add(p.src[j])
        inc j
      if j < p.src.len and p.src[j] == '}':
        mn = parseInt(a)
        mx = (if b.len > 0: parseInt(b) else: -1)
        p.pos = j + 1
      else:
        return atom
    else:
      return atom
  else:
    return atom
  var lazy = false
  if p.pos < p.src.len and p.src[p.pos] == '?':
    lazy = true
    inc p.pos
  elif p.pos < p.src.len and p.src[p.pos] == '+':
    inc p.pos      # possessive: treated as greedy
  if mx >= 0 and mx < mn: rxFail("numbers out of order in {} quantifier", p.src)
  RxNode(kind: rxRepeat, sub: atom, minRep: mn, maxRep: mx, lazy: lazy)

proc rxMergeLiterals(items: seq[RxNode]): seq[RxNode] =
  var i = 0
  while i < items.len:
    if items[i].kind == rxChar:
      let ic = items[i].icase
      var j = i
      var lit = ""
      while j < items.len and items[j].kind == rxChar and items[j].icase == ic:
        lit.add(items[j].ch)
        inc j
      if j - i >= 2:
        result.add(RxNode(kind: rxLit, lit: lit, litICase: ic))
      else:
        result.add(items[i])
      i = j
    else:
      result.add(items[i])
      inc i

proc rxParseSeq(p: var RxParser): RxNode =
  var items: seq[RxNode]
  while p.pos < p.src.len:
    let c = p.src[p.pos]
    if c == '|' or c == ')': break
    if p.extended:
      if c in {' ', '\t', '\n', '\r'}:
        inc p.pos
        continue
      if c == '#':
        while p.pos < p.src.len and p.src[p.pos] != '\n': inc p.pos
        continue
    var atom = p.rxParseAtom()
    if atom.isNil: continue
    atom = p.rxParseQuant(atom)
    items.add(atom)
  items = rxMergeLiterals(items)
  if items.len == 0: return RxNode(kind: rxEmpty)
  if items.len == 1: return items[0]
  RxNode(kind: rxSeq, kids: items)

proc rxParseAlt(p: var RxParser): RxNode =
  var alts = @[p.rxParseSeq()]
  while p.pos < p.src.len and p.src[p.pos] == '|':
    inc p.pos
    alts.add(p.rxParseSeq())
  if alts.len == 1: return alts[0]
  RxNode(kind: rxAlt, kids: alts)

# Case-sensitive literal every match must start with (empty when unknown): lets the search skip ahead.
proc rxPrefixOf(n: RxNode): string =
  case n.kind
  of rxLit:
    if n.litICase: "" else: n.lit
  of rxChar:
    if n.icase: "" else: $n.ch
  of rxSeq:
    if n.kids.len > 0: rxPrefixOf(n.kids[0]) else: ""
  of rxGroup:
    rxPrefixOf(n.gsub)
  else:
    ""

proc rxCompile(pattern, flags: string): RegexObj =
  var p = RxParser(src: pattern, pos: 0)
  for f in flags:
    case f
    of 'i': p.icase = true
    of 'm': p.multiline = true
    of 's': p.dotAll = true
    of 'x': p.extended = true
    else: rfail("Unknown regex flag '" & $f & "' (use i, m, s, x)")
  let root = p.rxParseAlt()
  if p.pos < p.src.len: rxFail("unmatched ')'", pattern)
  if p.maxRef > p.ngroups: rxFail("reference to non-existent group " & $p.maxRef, pattern)
  RegexObj(root: root, ngroups: p.ngroups, names: p.names, pattern: pattern, flags: flags,
           prefix: rxPrefixOf(root))

var rxCache = initTable[string, RegexObj]()

proc rxGet(pattern, flags: string): RegexObj =
  let key = flags & "/" & pattern
  if key in rxCache: return rxCache[key]
  result = rxCompile(pattern, flags)
  if rxCache.len > 512: rxCache.clear()
  rxCache[key] = result

# ---- matcher --------------------------------------------------------------------
proc rxIsWordAt(s: string, i: int): bool =
  if i < 0 or i >= s.len: return false
  let c = s[i]
  c in RxWordBits or ord(c) >= 0x80

proc rxSetAdv(n: RxNode, s: string, i: int): int =
  let b = s[i]
  if ord(b) < 0x80:
    if (b in n.bits) != n.negate: return 1
    return -1
  let (cp, len) = rxDecode(s, i)
  var inSet = n.uAll
  if not inSet:
    for r in n.uRanges:
      if cp >= r[0] and cp <= r[1]:
        inSet = true
        break
  if inSet != n.negate: return len
  -1

proc rxSingleAdv(n: RxNode, s: string, i: int): int =
  if i >= s.len: return -1
  case n.kind
  of rxChar:
    let c = s[i]
    if (if n.icase: toLowerAscii(c) else: c) == n.ch: return 1
    return -1
  of rxAny:
    if s[i] == '\n' and not n.dotAll: return -1
    let (_, len) = rxDecode(s, i)
    return len
  of rxSet:
    return rxSetAdv(n, s, i)
  else:
    return -1

proc rxMatch(m: RxMatcher, n: RxNode, i: int, k: RxCont): bool
proc rxRepeatGeneral(m: RxMatcher, n: RxNode, count: int, i: int, k: RxCont): bool

proc rxMatchSeq(m: RxMatcher, kids: seq[RxNode], idx: int, i: int, k: RxCont): bool =
  if idx >= kids.len: return k(i)
  if idx == kids.len - 1: return rxMatch(m, kids[idx], i, k)
  proc cont(j: int): bool = rxMatchSeq(m, kids, idx + 1, j, k)
  rxMatch(m, kids[idx], i, cont)

proc rxRepeatGeneral(m: RxMatcher, n: RxNode, count: int, i: int, k: RxCont): bool =
  let canMore = n.maxRep < 0 or count < n.maxRep
  proc again(j: int): bool =
    if j == i and count >= n.minRep: return false
    rxRepeatGeneral(m, n, count + 1, j, k)
  if n.lazy:
    if count >= n.minRep and k(i): return true
    if canMore: return rxMatch(m, n.sub, i, again)
    return false
  if canMore and rxMatch(m, n.sub, i, again): return true
  if count >= n.minRep: return k(i)
  false

proc rxMatch(m: RxMatcher, n: RxNode, i: int, k: RxCont): bool =
  inc m.steps
  if m.steps > 50_000_000:
    rfail("Regex backtracking limit exceeded (pattern too complex for this input)")
  let s = m.s
  case n.kind
  of rxEmpty:
    return k(i)
  of rxChar, rxAny, rxSet:
    let adv = rxSingleAdv(n, s, i)
    if adv < 0: return false
    return k(i + adv)
  of rxLit:
    let ln = n.lit.len
    if i + ln > s.len: return false
    for t in 0 ..< ln:
      let c = s[i + t]
      if (if n.litICase: toLowerAscii(c) else: c) != n.lit[t]: return false
    return k(i + ln)
  of rxSeq:
    return rxMatchSeq(m, n.kids, 0, i, k)
  of rxAlt:
    for kid in n.kids:
      if rxMatch(m, kid, i, k): return true
    return false
  of rxGroup:
    if n.gIndex == 0: return rxMatch(m, n.gsub, i, k)
    let gi = n.gIndex
    proc afterGroup(j: int): bool =
      let ps = m.caps[2 * gi]
      let pe = m.caps[2 * gi + 1]
      m.caps[2 * gi] = i
      m.caps[2 * gi + 1] = j
      if k(j): return true
      m.caps[2 * gi] = ps
      m.caps[2 * gi + 1] = pe
      return false
    return rxMatch(m, n.gsub, i, afterGroup)
  of rxBackref:
    let g = n.refIndex
    let a = m.caps[2 * g]
    let b = m.caps[2 * g + 1]
    if a < 0 or b < 0: return false
    let ln = b - a
    if i + ln > s.len: return false
    for t in 0 ..< ln:
      let c1 = s[a + t]
      let c2 = s[i + t]
      if n.refICase:
        if toLowerAscii(c1) != toLowerAscii(c2): return false
      elif c1 != c2:
        return false
    return k(i + ln)
  of rxBol:
    if i == 0 or (n.multiline and s[i - 1] == '\n'): return k(i)
    return false
  of rxEol:
    if i == s.len or (n.multiline and s[i] == '\n') or
       (not n.multiline and i == s.len - 1 and s[i] == '\n'):
      return k(i)
    return false
  of rxStartText:
    if i == 0: return k(i)
    return false
  of rxEndText:
    if i == s.len: return k(i)
    return false
  of rxEndTextNl:
    if i == s.len or (i == s.len - 1 and s[i] == '\n'): return k(i)
    return false
  of rxWordB:
    if rxIsWordAt(s, i - 1) != rxIsWordAt(s, i): return k(i)
    return false
  of rxNotWordB:
    if rxIsWordAt(s, i - 1) == rxIsWordAt(s, i): return k(i)
    return false
  of rxLook:
    let saved = m.caps
    var ok = false
    proc accept(j: int): bool = true
    proc endsHere(e: int): bool = e == i
    if n.ahead:
      ok = rxMatch(m, n.lsub, i, accept)
    else:
      var j = i
      while j >= 0:
        if rxMatch(m, n.lsub, j, endsHere):
          ok = true
          break
        dec j
    if n.neg:
      m.caps = saved
      if ok: return false
      return k(i)
    if not ok:
      m.caps = saved
      return false
    return k(i)
  of rxRepeat:
    if n.sub.kind in {rxChar, rxAny, rxSet}:
      var positions = @[i]
      var curPos = i
      var count = 0
      while n.maxRep < 0 or count < n.maxRep:
        let adv = rxSingleAdv(n.sub, s, curPos)
        if adv < 0: break
        curPos += adv
        inc count
        positions.add(curPos)
      if count < n.minRep: return false
      if n.lazy:
        for ci in n.minRep .. count:
          if k(positions[ci]): return true
        return false
      var ci = count
      while ci >= n.minRep:
        if k(positions[ci]): return true
        dec ci
      return false
    return rxRepeatGeneral(m, n, 0, i, k)

proc rxNewMatcher(re: RegexObj, s: string): RxMatcher =
  RxMatcher(s: s, caps: newSeq[int](2 * (re.ngroups + 1)), steps: 0, endPos: -1)

proc rxTryAt(re: RegexObj, m: RxMatcher, pos: int): bool =
  for t in 0 ..< m.caps.len: m.caps[t] = -1
  proc fin(j: int): bool =
    m.endPos = j
    true
  if rxMatch(m, re.root, pos, fin):
    m.caps[0] = pos
    m.caps[1] = m.endPos
    return true
  false

# Capture offsets of the first match starting at or after `start` (empty seq = none)
proc rxSearch(re: RegexObj, s: string, start: int): seq[int] =
  let m = rxNewMatcher(re, s)
  var pos = max(0, start)
  while pos <= s.len:
    if re.prefix.len > 0:
      let np = s.find(re.prefix, pos)
      if np < 0: return @[]
      pos = np
    if rxTryAt(re, m, pos): return m.caps
    inc pos
    while pos < s.len and (ord(s[pos]) and 0xC0) == 0x80: inc pos
  @[]

# Same, but the match has to begin exactly at `start`
proc rxMatchAt(re: RegexObj, s: string, start: int): seq[int] =
  if start < 0 or start > s.len: return @[]
  let m = rxNewMatcher(re, s)
  if rxTryAt(re, m, start): return m.caps
  @[]

proc rxEndsWith(re: RegexObj, s: string): bool =
  let m = rxNewMatcher(re, s)
  proc atEnd(j: int): bool = j == s.len
  var pos = 0
  while pos <= s.len:
    for t in 0 ..< m.caps.len: m.caps[t] = -1
    if rxMatch(m, re.root, pos, atEnd): return true
    inc pos
    while pos < s.len and (ord(s[pos]) and 0xC0) == 0x80: inc pos
  false

proc rxGroupText(s: string, caps: seq[int], g: int): string =
  if 2 * g + 1 >= caps.len or caps[2 * g] < 0: return ""
  s[caps[2 * g] ..< caps[2 * g + 1]]

proc rxFindAllCaps(re: RegexObj, s: string): seq[seq[int]] =
  var pos = 0
  while pos <= s.len:
    let caps = rxSearch(re, s, pos)
    if caps.len == 0: break
    result.add(caps)
    if caps[1] > caps[0]:
      pos = caps[1]
    else:
      pos = caps[1] + 1
      while pos < s.len and (ord(s[pos]) and 0xC0) == 0x80: inc pos

proc rxExpandTemplate(re: RegexObj, by, s: string, caps: seq[int]): string =
  var i = 0
  while i < by.len:
    let c = by[i]
    if c == '$' and i + 1 < by.len:
      let d = by[i + 1]
      if d == '$':
        result.add('$')
        i += 2
        continue
      if d in {'0'..'9'}:
        var num = $d
        var j = i + 2
        if j < by.len and by[j] in {'0'..'9'} and parseInt(num & by[j]) <= re.ngroups:
          num.add(by[j])
          inc j
        let g = parseInt(num)
        if g <= re.ngroups: result.add(rxGroupText(s, caps, g))
        i = j
        continue
      if d == '{':
        let close = by.find('}', i + 2)
        if close > 0:
          let key = by[i + 2 ..< close]
          var g = -1
          var allDigits = key.len > 0
          for ch in key:
            if ch notin {'0'..'9'}: allDigits = false
          if allDigits:
            g = parseInt(key)
          else:
            for nm in re.names:
              if nm.name == key: g = nm.idx
          if g >= 0 and g <= re.ngroups: result.add(rxGroupText(s, caps, g))
          i = close + 1
          continue
    result.add(c)
    inc i

proc rxReplace(re: RegexObj, s, by: string): string =
  var last = 0
  for caps in rxFindAllCaps(re, s):
    result.add(s[last ..< caps[0]])
    result.add(rxExpandTemplate(re, by, s, caps))
    last = caps[1]
  result.add(s[last .. ^1])

proc rxSplit(re: RegexObj, s: string): seq[string] =
  var last = 0
  for caps in rxFindAllCaps(re, s):
    if caps[1] == caps[0]: continue
    result.add(s[last ..< caps[0]])
    last = caps[1]
  result.add(s[last .. ^1])

proc rxEscape(s: string): string =
  for c in s:
    if c in {'\\', '.', '+', '*', '?', '(', ')', '[', ']', '{', '}', '|', '^', '$', '#', '-', ' '}:
      result.add('\\')
    result.add(c)

