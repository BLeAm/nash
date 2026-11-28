#!/usr/bin/env python3
"""
Compile regex ASTs into a flat bytecode array (RxInst) executed by a zero-allocation
explicit backtracking VM with pre-filtering (anchored ^, first-byte bitmap, required literal).
Run from the repository root:
    python3 tools/patch_regex_vm.py --dry-run
    python3 tools/patch_regex_vm.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("regex-bytecode-vm",
          title="Flat bytecode VM and fast pre-filters for the regex engine (src/02_regex_engine.nim)",
          requires=[])

# base: Revision 22 (107 tests)

p.edit("src/02_regex_engine.nim", "add RxOp, RxInst, RxProg, RxChoice and prefilter fields on RegexObj/RxMatcher",
r"""  RegexObj = ref object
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

  RxCont = proc(pos: int): bool {.closure.}""",
r"""  RxOp = enum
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
    endPos: int""")

p.edit("src/02_regex_engine.nim", "replace AST-walking CPS matcher with bytecode compiler, pre-filters and explicit-stack VM",
r"""# Case-sensitive literal every match must start with (empty when unknown): lets the search skip ahead.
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
""",
r"""# ---- static analysis & bytecode compilation ------------------------------------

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
  false""")

p.edit("ARCHITECTURE.md", "bump revision to 23 and record regex bytecode VM in history",
r"""rev 21 = single-quoted strings (8, 12, 17), tests n140-n142;
rev 22 = docs only: verified state after rev 21 (107 tests). If you were given an older revision, ask the maintainer for the latest.""",
r"""rev 21 = single-quoted strings (8, 12, 17), tests n140-n142;
rev 22 = docs only: verified state after rev 21 (107 tests);
rev 23 = regex bytecode VM and pre-filters (2, 12, 17), tests n143-n144. If you were given an older revision, ask the maintainer for the latest.""")

p.edit("ARCHITECTURE.md", "update src/02_regex_engine.nim description in section 2",
r"""src/02_regex_engine.nim       # PCRE-flavoured regex engine            (not reviewed in detail)""",
r"""src/02_regex_engine.nim       # PCRE-flavoured regex engine (AST -> flat bytecode VM + pre-filters)""")

p.edit("ARCHITECTURE.md", "update test index in section 12",
r"""n130–n135 named arguments for builtins (n133–n135 are error tests), n140–n142 single-quoted strings (n142 is an error test).""",
r"""n130–n135 named arguments for builtins (n133–n135 are error tests), n140–n142 single-quoted strings (n142 is an error test), n143–n144 regex bytecode VM and pre-filters.""")

p.edit("ARCHITECTURE.md", "append regex bytecode VM entry to decision log (section 17)",
r"""| `'...'` is an ordinary string literal (no char type); `&'..'`, `r'..'`, `re'..'` follow, `$'..'` does not | the maintainer will not add a char type, so `'` can spare escaping `"`; `$'a'` already means `$` applied to a string |""",
r"""| `'...'` is an ordinary string literal (no char type); `&'..'`, `r'..'`, `re'..'` follow, `$'..'` does not | the maintainer will not add a char type, so `'` can spare escaping `"`; `$'a'` already means `$` applied to a string |
| Regex AST compiles to a flat bytecode program (`RxProg` / `RxInst`) run by an explicit-stack VM with `firstBytes` bitmap, anchor (`^`/`\A`) and required-literal pre-filters | removes per-step `RxCont` heap closures and quantifier `positions` seq allocations while keeping the parser and external regex API unchanged |""")

p.new_file("tests/new/n143_regex_vm.nash", "comprehensive test for the bytecode regex VM and pre-filters",
r"""# Bytecode regex VM: quantifiers, lazy/greedy, groups, backrefs, lookaround, anchors, UTF-8
let s = "id=42 name=alice id=99 name=bob"
echo findAll(s, re"id=(\d+)")
let m = search(s, re"id=(?<num>\d+)\s+name=(\w+)")
echo m.found, " ", m.text, " ", m.groups, " ", m.named["num"]

# Lazy vs greedy quantifiers
echo findAll("<a><b><c>", re"<.+>")
echo findAll("<a><b><c>", re"<.+?>")
echo findAll("aaaa", re"a{2,3}")
echo findAll("aaaa", re"a{2,3}?")

# Backreferences (case-sensitive and case-insensitive)
echo findAll("cat=cat dog=cat x=x", re"(\w+)=\1")
echo match("AbC-aBc", re"(?i)^([a-z]+)-\1$")

# Lookahead and lookbehind (fixed-length and variable-length)
echo findAll("100px 200em 300px", re"\d+(?=px)")
echo findAll("100px 200em 300px", re"\d+(?!px|\d)")
echo findAll("$10 €20 $30", re"(?<=\$)\d+")
echo findAll("foo123 bar456 baz789", re"(?<=foo|bar)\d+")
echo findAll("foo123 bar456 baz789", re"(?<!foo)\d{3}")

# Multiline ^ and $ fast-path skipping
let lines = "alpha: 1\nbeta: 2\ngamma: 3"
echo findAll(lines, re("^[a-z]+", "m"))
echo findAll(lines, re("^[a-z]+", ""))

# Zero-width repeat guard & endsWith
echo match("aaac", re"(a*)*b")
echo "hello_world.nash".endsWith(re"\.nash$")
echo "hello_world.nash".replace(re"(\w+)\.(\w+)", "$2:$1")
echo "a, b ,  c,d".split(re"\s*,\s*")
""")

p.new_file("tests/new/n143_regex_vm.expected", "expected output for n143_regex_vm.nash",
r"""@["id=42", "id=99"]
true id=42 name=alice @["42", "alice"] 42
@["<a><b><c>"]
@["<a>", "<b>", "<c>"]
@["aaa"]
@["aa", "aa"]
@["cat=cat", "x=x"]
true
@["100", "300"]
@["200"]
@["10", "30"]
@["123", "456"]
@["456", "789"]
@["alpha", "beta", "gamma"]
@["alpha"]
false
true
nash:hello_world
@["a", "b", "c", "d"]
""")

p.new_file("tests/new/n144_regex_prefilter.nash", "test firstBytes, reqLit, anchorStart and UTF-8 classes in bytecode VM",
r"""# Pre-filter edge cases: character classes, negated classes, alternation, UTF-8
let text = "   ---   ERROR: disk full (code 503)   ---   WARN: low mem (code 200)"
echo search(text, re"\s*ERROR:\s+([a-z ]+)\s+\(code (\d+)\)").groups
echo findAll(text, re"\b[A-Z]{4,5}:")
echo find(text, re"\(code \d+\)")
echo find(text, re"^WARN:")

# Alternation & nested groups with quantifier
echo findAll("abababx cdcdy", re"(?:(ab){2,3}x|(cd)+y)")
""")

p.new_file("tests/new/n144_regex_prefilter.expected", "expected output for n144_regex_prefilter.nash",
r"""@["disk full", "503"]
@["ERROR:", "WARN:"]
26
-1
@["abababx", "cdcdy"]
""")

p.run()
