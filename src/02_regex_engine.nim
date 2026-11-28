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

  RxOp = enum
    opMatch, opChar, opLit, opAny, opSet, opJmp, opSplit, opSave, opBackref,
    opBol, opEol, opWordB, opNotWordB, opStartText, opEndText, opEndTextNl,
    opRepeatAtom, opRepInit, opRepStep, opLook

  RxProg = ref object
    code: seq[RxInst]
    numCounters: int

  RxInst = object
    op: RxOp
    ch: char
    icase: bool
    flag: bool            # dotAll / multiline / lazy / neg
    a, b, c, d: int       # targets, group/counter indices, min/max counts, fixedLen
    lit: string
    node: RxNode          # rxSet / rxRepeat atom
    subProg: RxProg       # lookaround sub-program

  RxChoice = object
    pc: int               # >= 0: jump to pc at pos; -1: restore caps[pos]; -2: restore counters[pos]; -3: advance atom repeat
    pos: int
    val: int              # saved value or nextPc
    aux: int              # atom step (greedy: (minPos shl 1) or step1; lazy: -rem - 1)

  RegexObj = ref object
    root: RxNode
    prog: RxProg
    ngroups: int
    names: seq[tuple[name: string, idx: int]]
    pattern: string
    flags: string
    prefix: string
    reqLit: string        # case-sensitive literal required somewhere in every match
    firstBytes: set[char]
    hasFirstBytes: bool
    anchorStart: bool     # every match must start at index 0 (^ without m, or \A)
    anchorBolM: bool      # every match must start at a line boundary (^ with m)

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
    counters: seq[int]
    stack: seq[RxChoice]
    steps: int
    endPos: int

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

# ---- static analysis & bytecode compilation ------------------------------------

# Exact byte length of `n` when constant, or -1 when variable (used for O(1) lookbehind).
proc rxFixedLen(n: RxNode): int =
  case n.kind
  of rxEmpty, rxBol, rxEol, rxWordB, rxNotWordB, rxStartText, rxEndText, rxEndTextNl, rxLook:
    return 0
  of rxChar:
    return 1
  of rxLit:
    return n.lit.len
  of rxAny:
    return -1
  of rxSet:
    if n.uAll or n.uRanges.len > 0 or n.negate: return -1
    return 1
  of rxGroup:
    return rxFixedLen(n.gsub)
  of rxSeq:
    var tot = 0
    for k in n.kids:
      let sub = rxFixedLen(k)
      if sub < 0: return -1
      tot += sub
    return tot
  of rxAlt:
    if n.kids.len == 0: return 0
    let first = rxFixedLen(n.kids[0])
    if first < 0: return -1
    for i in 1 ..< n.kids.len:
      if rxFixedLen(n.kids[i]) != first: return -1
    return first
  of rxRepeat:
    if n.minRep == n.maxRep and n.minRep >= 0:
      let sub = rxFixedLen(n.sub)
      if sub >= 0: return sub * n.minRep
    return -1
  of rxBackref:
    return -1

# True when `n` can match the empty string (ignoring zero-width assertions).
proc rxNullable(n: RxNode): bool =
  case n.kind
  of rxEmpty, rxBol, rxEol, rxWordB, rxNotWordB, rxStartText, rxEndText, rxEndTextNl, rxLook:
    return true
  of rxChar, rxLit, rxAny, rxSet:
    return false
  of rxBackref:
    return true
  of rxGroup:
    return rxNullable(n.gsub)
  of rxSeq:
    for k in n.kids:
      if not rxNullable(k): return false
    return true
  of rxAlt:
    for k in n.kids:
      if rxNullable(k): return true
    return false
  of rxRepeat:
    return n.minRep == 0 or rxNullable(n.sub)

# Populates `bytes` with all possible starting bytes of a non-empty match of `n`.
# Returns false if any byte (or unknown backref) can start `n`.
proc rxCollectFirstBytes(n: RxNode, bytes: var set[char]): bool =
  case n.kind
  of rxEmpty, rxBol, rxEol, rxWordB, rxNotWordB, rxStartText, rxEndText, rxEndTextNl, rxLook:
    return true
  of rxChar:
    bytes.incl(n.ch)
    if n.icase:
      bytes.incl(toLowerAscii(n.ch))
      bytes.incl(toUpperAscii(n.ch))
    return true
  of rxLit:
    if n.lit.len == 0: return true
    let c = n.lit[0]
    bytes.incl(c)
    if n.litICase:
      bytes.incl(toLowerAscii(c))
      bytes.incl(toUpperAscii(c))
    return true
  of rxAny:
    return false
  of rxSet:
    if not n.negate and not n.uAll and n.uRanges.len == 0:
      bytes = bytes + n.bits
      return true
    if n.negate and n.uAll and n.uRanges.len == 0:
      # e.g. \D, \W, \S: ASCII complement only, no non-ASCII bytes match
      bytes = bytes + (RxAscii - n.bits)
      return true
    return false
  of rxGroup:
    return rxCollectFirstBytes(n.gsub, bytes)
  of rxSeq:
    for k in n.kids:
      if not rxCollectFirstBytes(k, bytes): return false
      if not rxNullable(k): return true
    return true
  of rxAlt:
    for k in n.kids:
      if not rxCollectFirstBytes(k, bytes): return false
    return true
  of rxRepeat:
    return rxCollectFirstBytes(n.sub, bytes)
  of rxBackref:
    return false

# Case-sensitive literal every match must start with (empty when unknown): lets the search skip ahead.
proc rxPrefixOf(n: RxNode): string =
  case n.kind
  of rxLit:
    return (if n.litICase: "" else: n.lit)
  of rxChar:
    return (if n.icase: "" else: $n.ch)
  of rxSeq:
    for k in n.kids:
      if k.kind in {rxEmpty, rxBol, rxStartText, rxWordB, rxNotWordB}: continue
      let p = rxPrefixOf(k)
      if p.len > 0: result.add(p)
      if k.kind notin {rxChar, rxLit} or (k.kind == rxChar and k.icase) or (k.kind == rxLit and k.litICase):
        break
  of rxGroup:
    return rxPrefixOf(n.gsub)
  of rxRepeat:
    if n.minRep >= 1: return rxPrefixOf(n.sub)
  else:
    discard

# Longest case-sensitive literal required somewhere along every match path.
proc rxReqLitOf(n: RxNode): string =
  case n.kind
  of rxLit:
    return (if n.litICase: "" else: n.lit)
  of rxChar:
    return (if n.icase: "" else: $n.ch)
  of rxGroup:
    return rxReqLitOf(n.gsub)
  of rxRepeat:
    if n.minRep >= 1: return rxReqLitOf(n.sub)
  of rxSeq:
    var cur = ""
    for k in n.kids:
      if k.kind == rxLit and not k.litICase:
        cur.add(k.lit)
      elif k.kind == rxChar and not k.icase:
        cur.add(k.ch)
      else:
        if cur.len > result.len: result = cur
        cur = ""
        let sub = rxReqLitOf(k)
        if sub.len > result.len: result = sub
    if cur.len > result.len: result = cur
  else:
    discard

proc rxLeadingAnchor(n: RxNode): (bool, bool) =
  # Returns (anchorStart, anchorBolM)
  case n.kind
  of rxStartText: return (true, false)
  of rxBol: return (not n.multiline, n.multiline)
  of rxGroup: return rxLeadingAnchor(n.gsub)
  of rxSeq:
    for k in n.kids:
      if k.kind == rxEmpty: continue
      return rxLeadingAnchor(k)
    return (false, false)
  else: return (false, false)

proc rxCompileProg(root: RxNode): RxProg =
  var prog = RxProg(code: @[], numCounters: 0)

  proc emit(inst: RxInst): int =
    result = prog.code.len
    prog.code.add(inst)

  proc gen(n: RxNode) =
    case n.kind
    of rxEmpty:
      discard
    of rxChar:
      discard emit(RxInst(op: opChar, ch: n.ch, icase: n.icase))
    of rxLit:
      discard emit(RxInst(op: opLit, lit: n.lit, icase: n.litICase))
    of rxAny:
      discard emit(RxInst(op: opAny, flag: n.dotAll))
    of rxSet:
      discard emit(RxInst(op: opSet, node: n))
    of rxSeq:
      for k in n.kids: gen(k)
    of rxAlt:
      if n.kids.len == 0: return
      if n.kids.len == 1:
        gen(n.kids[0])
        return
      var endJumps: seq[int]
      for i in 0 ..< n.kids.len - 1:
        let sp = emit(RxInst(op: opSplit, a: 0, b: 0))
        prog.code[sp].a = prog.code.len
        gen(n.kids[i])
        endJumps.add(emit(RxInst(op: opJmp, a: 0)))
        prog.code[sp].b = prog.code.len
      gen(n.kids[^1])
      let endPc = prog.code.len
      for jp in endJumps: prog.code[jp].a = endPc
    of rxGroup:
      if n.gIndex == 0:
        gen(n.gsub)
      else:
        discard emit(RxInst(op: opSave, a: 2 * n.gIndex))
        gen(n.gsub)
        discard emit(RxInst(op: opSave, a: 2 * n.gIndex + 1))
    of rxBackref:
      discard emit(RxInst(op: opBackref, a: n.refIndex, icase: n.refICase))
    of rxBol:
      discard emit(RxInst(op: opBol, flag: n.multiline))
    of rxEol:
      discard emit(RxInst(op: opEol, flag: n.multiline))
    of rxWordB:
      discard emit(RxInst(op: opWordB))
    of rxNotWordB:
      discard emit(RxInst(op: opNotWordB))
    of rxStartText:
      discard emit(RxInst(op: opStartText))
    of rxEndText:
      discard emit(RxInst(op: opEndText))
    of rxEndTextNl:
      discard emit(RxInst(op: opEndTextNl))
    of rxLook:
      let subP = rxCompileProg(n.lsub)
      let flen = (if n.ahead: 0 else: rxFixedLen(n.lsub))
      discard emit(RxInst(op: opLook, flag: n.neg, a: (if n.ahead: 1 else: 0), b: flen, subProg: subP))
    of rxRepeat:
      if n.maxRep == 0: return
      if n.sub.kind in {rxChar, rxAny, rxSet}:
        # d = 1 when the atom always advances by exactly 1 byte (enables zero-allocation stepping)
        let step1 = (if n.sub.kind == rxChar: 1
                     elif n.sub.kind == rxSet and not n.sub.uAll and n.sub.uRanges.len == 0 and not n.sub.negate: 1
                     else: 0)
        discard emit(RxInst(op: opRepeatAtom, node: n.sub, a: n.minRep, b: n.maxRep, flag: n.lazy, d: step1))
        return
      let cid = prog.numCounters
      inc prog.numCounters
      discard emit(RxInst(op: opRepInit, a: cid))
      let stepPc = emit(RxInst(op: opRepStep, a: cid, b: n.minRep, c: n.maxRep, flag: n.lazy))
      gen(n.sub)
      discard emit(RxInst(op: opJmp, a: stepPc))
      prog.code[stepPc].d = prog.code.len

  gen(root)
  discard emit(RxInst(op: opMatch))
  prog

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
  let pfx = rxPrefixOf(root)
  let req = rxReqLitOf(root)
  let (aStart, aBolM) = rxLeadingAnchor(root)
  var fb: set[char]
  let hasFb = not rxNullable(root) and rxCollectFirstBytes(root, fb)
  RegexObj(root: root, prog: rxCompileProg(root), ngroups: p.ngroups, names: p.names,
           pattern: pattern, flags: flags, prefix: pfx,
           reqLit: (if req.len > pfx.len: req else: ""),
           firstBytes: fb, hasFirstBytes: hasFb,
           anchorStart: aStart, anchorBolM: aBolM)

var rxCache = initTable[string, RegexObj]()

proc rxGet(pattern, flags: string): RegexObj =
  let key = flags & "/" & pattern
  if key in rxCache: return rxCache[key]
  result = rxCompile(pattern, flags)
  if rxCache.len > 512: rxCache.clear()
  rxCache[key] = result

# ---- bytecode VM matcher (explicit stack, zero closure allocations) ------------
proc rxIsWordAt(s: string, i: int): bool {.inline.} =
  if i < 0 or i >= s.len: return false
  let c = s[i]
  c in RxWordBits or ord(c) >= 0x80

proc rxSetAdv(n: RxNode, s: string, i: int): int {.inline.} =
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

proc rxSingleAdv(n: RxNode, s: string, i: int): int {.inline.} =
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

proc prevUtf8CharStart(s: string, i: int): int {.inline.} =
  result = i - 1
  while result > 0 and (ord(s[result]) and 0xC0) == 0x80: dec result

# Executes `prog` from `startPos` using `m`'s explicit backtracking stack.
# When `reqEnd >= 0`, a match is only accepted if it ends at `reqEnd`.
proc rxExecProg(m: RxMatcher, prog: RxProg, startPos: int, reqEnd: int): bool =
  let s = m.s
  let slen = s.len
  let stackBase = m.stack.len
  let countBase = m.counters.len
  if prog.numCounters > 0:
    m.counters.setLen(countBase + 2 * prog.numCounters)
  var pc = 0
  var i = startPos

  template backtrack() =
    var foundChoice = false
    while m.stack.len > stackBase:
      let ch = m.stack.pop()
      if ch.pc == -1:
        m.caps[ch.pos] = ch.val
      elif ch.pc == -2:
        m.counters[ch.pos] = ch.val
      elif ch.pc == -3:
        # Lazy or greedy single-atom quantifier continuation without allocating a positions seq
        let nextPc = ch.val
        let subNode = prog.code[nextPc - 1].node
        if ch.aux >= 0:
          # Greedy: step backwards from ch.pos down to minPos (encoded in ch.aux shr 1)
          let minPos = ch.aux shr 1
          let prevPos = (if (ch.aux and 1) == 1: ch.pos - 1 else: prevUtf8CharStart(s, ch.pos))
          if prevPos > minPos:
            m.stack.add(RxChoice(pc: -3, pos: prevPos, val: nextPc, aux: ch.aux))
          pc = nextPc
          i = prevPos
          foundChoice = true
          break
        else:
          # Lazy: advance one more atom from ch.pos if within maxRep (remaining count = -ch.aux - 1)
          let rem = -ch.aux - 1
          let adv = rxSingleAdv(subNode, s, ch.pos)
          if adv > 0:
            let npos = ch.pos + adv
            if rem != 1:
              let nextRem = (if rem < 0: -1 else: rem - 1)
              m.stack.add(RxChoice(pc: -3, pos: npos, val: nextPc, aux: -nextRem - 1))
            pc = nextPc
            i = npos
            foundChoice = true
            break
      else:
        pc = ch.pc
        i = ch.pos
        foundChoice = true
        break
    if not foundChoice:
      if prog.numCounters > 0: m.counters.setLen(countBase)
      return false

  while true:
    inc m.steps
    if m.steps > 50_000_000:
      rfail("Regex backtracking limit exceeded (pattern too complex for this input)")
    let inst = prog.code[pc]
    case inst.op
    of opMatch:
      if reqEnd < 0 or i == reqEnd:
        m.endPos = i
        m.stack.setLen(stackBase)
        if prog.numCounters > 0: m.counters.setLen(countBase)
        return true
      backtrack()

    of opChar:
      if i < slen and (if inst.icase: toLowerAscii(s[i]) else: s[i]) == inst.ch:
        inc i
        inc pc
      else:
        backtrack()

    of opLit:
      let ln = inst.lit.len
      if i + ln <= slen:
        var ok = true
        if inst.icase:
          for t in 0 ..< ln:
            if toLowerAscii(s[i + t]) != inst.lit[t]:
              ok = false
              break
        else:
          for t in 0 ..< ln:
            if s[i + t] != inst.lit[t]:
              ok = false
              break
        if ok:
          i += ln
          inc pc
        else:
          backtrack()
      else:
        backtrack()

    of opAny:
      if i < slen and (s[i] != '\n' or inst.flag):
        let b = ord(s[i])
        i += (if b < 0x80: 1 else: rxDecode(s, i)[1])
        inc pc
      else:
        backtrack()

    of opSet:
      if i < slen:
        let adv = rxSetAdv(inst.node, s, i)
        if adv >= 0:
          i += adv
          inc pc
        else:
          backtrack()
      else:
        backtrack()

    of opJmp:
      pc = inst.a

    of opSplit:
      m.stack.add(RxChoice(pc: inst.b, pos: i))
      pc = inst.a

    of opSave:
      let slot = inst.a
      m.stack.add(RxChoice(pc: -1, pos: slot, val: m.caps[slot]))
      m.caps[slot] = i
      inc pc

    of opBackref:
      let g = inst.a
      let a = m.caps[2 * g]
      let b = m.caps[2 * g + 1]
      if a >= 0 and b >= 0:
        let ln = b - a
        if i + ln <= slen:
          var ok = true
          for t in 0 ..< ln:
            let c1 = s[a + t]
            let c2 = s[i + t]
            if inst.icase:
              if toLowerAscii(c1) != toLowerAscii(c2):
                ok = false
                break
            elif c1 != c2:
              ok = false
              break
          if ok:
            i += ln
            inc pc
          else:
            backtrack()
        else:
          backtrack()
      else:
        backtrack()

    of opBol:
      if i == 0 or (inst.flag and s[i - 1] == '\n'): inc pc
      else: backtrack()

    of opEol:
      if i == slen or (inst.flag and s[i] == '\n') or (not inst.flag and i == slen - 1 and s[i] == '\n'):
        inc pc
      else:
        backtrack()

    of opStartText:
      if i == 0: inc pc else: backtrack()

    of opEndText:
      if i == slen: inc pc else: backtrack()

    of opEndTextNl:
      if i == slen or (i == slen - 1 and s[i] == '\n'): inc pc else: backtrack()

    of opWordB:
      if rxIsWordAt(s, i - 1) != rxIsWordAt(s, i): inc pc else: backtrack()

    of opNotWordB:
      if rxIsWordAt(s, i - 1) == rxIsWordAt(s, i): inc pc else: backtrack()

    of opRepeatAtom:
      let mn = inst.a
      let mx = inst.b
      let nextPc = pc + 1
      var curPos = i
      var count = 0
      if inst.flag:
        # Lazy: advance exactly `mn` times first, then push an on-demand stepper
        while count < mn:
          let adv = rxSingleAdv(inst.node, s, curPos)
          if adv < 0: break
          curPos += adv
          inc count
        if count < mn:
          backtrack()
        else:
          let rem = (if mx < 0: -1 else: mx - count)
          if rem != 0:
            m.stack.add(RxChoice(pc: -3, pos: curPos, val: nextPc, aux: -rem - 1))
          i = curPos
          pc = nextPc
      else:
        # Greedy: advance up to `mx` times while recording `minPos` at `count == mn`
        var minPos = i
        while mx < 0 or count < mx:
          let adv = rxSingleAdv(inst.node, s, curPos)
          if adv < 0: break
          curPos += adv
          inc count
          if count == mn: minPos = curPos
        if count < mn:
          backtrack()
        else:
          if curPos > minPos:
            m.stack.add(RxChoice(pc: -3, pos: curPos, val: nextPc, aux: (minPos shl 1) or inst.d))
          i = curPos
          pc = nextPc

    of opRepInit:
      let cSlot = countBase + 2 * inst.a
      m.stack.add(RxChoice(pc: -2, pos: cSlot, val: m.counters[cSlot]))
      m.stack.add(RxChoice(pc: -2, pos: cSlot + 1, val: m.counters[cSlot + 1]))
      m.counters[cSlot] = 0
      m.counters[cSlot + 1] = -1
      inc pc

    of opRepStep:
      let cSlot = countBase + 2 * inst.a
      let cnt = m.counters[cSlot]
      let lastPos = m.counters[cSlot + 1]
      let mn = inst.b
      let mx = inst.c
      let exitPc = inst.d
      if cnt > 0 and i == lastPos and cnt >= mn:
        # Zero-width iteration after meeting minimum count: do not loop forever
        pc = exitPc
      else:
        let canMore = mx < 0 or cnt < mx
        if inst.flag:
          # Lazy: prefer exiting at `exitPc` when `cnt >= mn`, push body as fallback
          if cnt >= mn:
            if canMore:
              m.stack.add(RxChoice(pc: -2, pos: cSlot, val: cnt))
              m.stack.add(RxChoice(pc: -2, pos: cSlot + 1, val: lastPos))
              m.counters[cSlot] = cnt + 1
              m.counters[cSlot + 1] = i
              m.stack.add(RxChoice(pc: pc + 1, pos: i))
              m.stack.add(RxChoice(pc: -2, pos: cSlot, val: cnt + 1))
              m.stack.add(RxChoice(pc: -2, pos: cSlot + 1, val: i))
              m.counters[cSlot] = cnt
              m.counters[cSlot + 1] = lastPos
            pc = exitPc
          elif canMore:
            m.stack.add(RxChoice(pc: -2, pos: cSlot, val: cnt))
            m.stack.add(RxChoice(pc: -2, pos: cSlot + 1, val: lastPos))
            m.counters[cSlot] = cnt + 1
            m.counters[cSlot + 1] = i
            inc pc
          else:
            backtrack()
        else:
          # Greedy: prefer entering body at `pc + 1`, push `exitPc` when `cnt >= mn`
          if canMore:
            if cnt >= mn:
              m.stack.add(RxChoice(pc: exitPc, pos: i))
            m.stack.add(RxChoice(pc: -2, pos: cSlot, val: cnt))
            m.stack.add(RxChoice(pc: -2, pos: cSlot + 1, val: lastPos))
            m.counters[cSlot] = cnt + 1
            m.counters[cSlot + 1] = i
            inc pc
          elif cnt >= mn:
            pc = exitPc
          else:
            backtrack()

    of opLook:
      let savedEnd = m.endPos
      let capMark = m.stack.len
      # Save current captures on stack when negated or when lookaround fails
      for ci in 0 ..< m.caps.len:
        m.stack.add(RxChoice(pc: -1, pos: ci, val: m.caps[ci]))
      var ok = false
      if inst.a == 1:
        ok = rxExecProg(m, inst.subProg, i, -1)
      elif inst.b >= 0:
        if i >= inst.b:
          ok = rxExecProg(m, inst.subProg, i - inst.b, i)
      else:
        var j = i
        while j >= 0:
          if rxExecProg(m, inst.subProg, j, i):
            ok = true
            break
          dec j
      m.endPos = savedEnd
      if inst.flag or not ok:
        # Restore captures saved at capMark
        while m.stack.len > capMark:
          let ch = m.stack.pop()
          m.caps[ch.pos] = ch.val
      if inst.flag:
        if ok: backtrack() else: inc pc
      else:
        if ok: inc pc else: backtrack()

proc rxNewMatcher(re: RegexObj, s: string): RxMatcher =
  RxMatcher(s: s, caps: newSeq[int](2 * (re.ngroups + 1)), counters: @[],
            stack: newSeqOfCap[RxChoice](64), steps: 0, endPos: -1)

proc rxTryAt(re: RegexObj, m: RxMatcher, pos: int): bool {.inline.} =
  for t in 0 ..< m.caps.len: m.caps[t] = -1
  m.stack.setLen(0)
  m.counters.setLen(0)
  if rxExecProg(m, re.prog, pos, -1):
    m.caps[0] = pos
    m.caps[1] = m.endPos
    return true
  false

# Capture offsets of the first match starting at or after `start` (empty seq = none)
proc rxSearch(re: RegexObj, s: string, start: int): seq[int] =
  var pos = max(0, start)
  if pos > s.len: return @[]
  if re.anchorStart:
    if pos > 0: return @[]
    let m = rxNewMatcher(re, s)
    if rxTryAt(re, m, 0): return m.caps
    return @[]
  var reqPos = -1
  if re.reqLit.len > 0:
    reqPos = s.find(re.reqLit, pos)
    if reqPos < 0: return @[]
  let m = rxNewMatcher(re, s)
  while pos <= s.len:
    if re.anchorBolM and pos > 0 and s[pos - 1] != '\n':
      let nl = s.find('\n', pos)
      if nl < 0: return @[]
      pos = nl + 1
      continue
    if re.prefix.len > 0:
      let np = s.find(re.prefix, pos)
      if np < 0: return @[]
      pos = np
    elif re.hasFirstBytes:
      while pos < s.len and s[pos] notin re.firstBytes:
        inc pos
      if pos >= s.len: return @[]
    if re.reqLit.len > 0:
      if pos > reqPos:
        reqPos = s.find(re.reqLit, pos)
        if reqPos < 0: return @[]
    if rxTryAt(re, m, pos): return m.caps
    inc pos
    while pos < s.len and (ord(s[pos]) and 0xC0) == 0x80: inc pos
  @[]

# Same, but the match has to begin exactly at `start`
proc rxMatchAt(re: RegexObj, s: string, start: int): seq[int] =
  if start < 0 or start > s.len: return @[]
  if re.anchorStart and start > 0: return @[]
  if re.hasFirstBytes and (start >= s.len or s[start] notin re.firstBytes): return @[]
  let m = rxNewMatcher(re, s)
  if rxTryAt(re, m, start): return m.caps
  @[]

proc rxEndsWith(re: RegexObj, s: string): bool =
  let m = rxNewMatcher(re, s)
  var pos = 0
  if re.anchorStart:
    return rxExecProg(m, re.prog, 0, s.len)
  while pos <= s.len:
    if re.hasFirstBytes and pos < s.len and s[pos] notin re.firstBytes:
      inc pos
      continue
    for t in 0 ..< m.caps.len: m.caps[t] = -1
    m.stack.setLen(0)
    m.counters.setLen(0)
    if rxExecProg(m, re.prog, pos, s.len): return true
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

