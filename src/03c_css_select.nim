# ==============================================================================
# 3c. CSS selector engine for HtmlNode (pure Nim: depends only on 03b)
# ==============================================================================
# NOTE(design): a selector is compiled once into `CssSel` (cached by its text, like `rxGet` for regexes) and matched right-to-left.
# A query is evaluated like DOM `querySelectorAll`: it returns the DESCENDANTS of the receiver, but the ancestors that a combinator
# looks at may lie above the receiver. Results are in document order without duplicates.
# NOTE(contract): a bad selector raises `CssError` (a ValueError) whose message quotes the selector and the offending position;
# 13 turns it into a catchable Nash `ValueError`.
# NOTE(design): unsupported on purpose: namespaces (`a|b`), pseudo-elements, `:hover`-style state classes, `:nth-child(.. of S)`.
# NOTE(design): the jQuery positional pseudos (`:eq :first :last :gt :lt :even :odd`) index a LIST, not an element: they are kept apart in
# `CssCompound.posPseudos` and applied by `cssPickFrom` / `cssApplyTail`; the right-to-left matcher never sees them (section 18.4).

type
  CssError = object of ValueError

  CssAttrOp = enum
    caExists, caEq, caIncl, caDash, caPrefix, caSuffix, caSubstr, caNe

  CssAttrSel = object
    name: string                  # lower-case
    op: CssAttrOp
    value: string                 # lower-cased when `ci`
    ci: bool

  CssPseudoKind = enum
    cpFirstChild, cpLastChild, cpOnlyChild, cpNthChild, cpNthLastChild,
    cpFirstOfType, cpLastOfType, cpOnlyOfType, cpNthOfType, cpNthLastOfType,
    cpEmpty, cpRoot, cpNot, cpIs, cpHas, cpContains,
    cpEq, cpFirst, cpLast, cpGt, cpLt, cpEven, cpOdd,        # positional (jQuery): only in CssCompound.posPseudos
    cpHeader, cpInput, cpChecked, cpDisabled

  CssComb = enum
    ccDesc, ccChild, ccAdj, ccSib

  CssPseudo = object
    kind: CssPseudoKind
    a, b: int                     # an+b of the :nth-* family
    text: string                  # :contains(text)
    sub: seq[CssComplex]          # :not / :is / :has arguments

  CssCompound = object            # one run of simple selectors: tag#id.class[attr]:pseudo
    tag: string                   # "" or "*" = any element; otherwise lower-case
    ids: seq[string]
    classes: seq[string]
    attrs: seq[CssAttrSel]
    pseudos: seq[CssPseudo]
    posPseudos: seq[CssPseudo]    # positional tail: the first :eq/:first/... and every pseudo written after it (last compound only)
    posAt: int                    # source offset of the first positional pseudo (error messages)

  CssComplex = object             # compounds joined by combinators, left to right
    compounds: seq[CssCompound]
    combs: seq[CssComb]           # combs[i] joins compounds[i-1] and compounds[i]; combs[0] is unused
    lead: CssComb                 # relation to the scope element; only meaningful for the arguments of :has(...)

  CssSelObj = object
    groups: seq[CssComplex]       # the comma separated alternatives
    hasPos: bool                  # some group ends in a compound with a positional tail
  CssSel = ref CssSelObj

  CssParser = object
    src: string
    pos: int
    noPos: int                    # > 0 while parsing the argument of :not / :is / :has (no positional pseudos there)

var cssCache = initTable[string, CssSel]()

# ---- parser ----
proc cssFail(p: CssParser, msg: string, at = -1) {.noreturn.} =
  let shown = (if at >= 0: at else: p.pos)
  raise newException(CssError, "invalid CSS selector \"" & p.src & "\": " & msg & " at position " & $shown)

proc cssIsIdentStart(c: char): bool {.inline.} =
  (c >= 'a' and c <= 'z') or (c >= 'A' and c <= 'Z') or c == '_' or c == '-' or c == '\\' or ord(c) >= 128

proc cssIsIdentChar(c: char): bool {.inline.} =
  cssIsIdentStart(c) or (c >= '0' and c <= '9')

proc cssStartsCompound(c: char): bool {.inline.} =
  c == '*' or c == '#' or c == '.' or c == '[' or c == ':' or cssIsIdentStart(c)

proc cssIsPositional(k: CssPseudoKind): bool {.inline.} =
  k in {cpEq, cpFirst, cpLast, cpGt, cpLt, cpEven, cpOdd}

proc cssHexVal(c: char): int =
  if c >= '0' and c <= '9': return ord(c) - ord('0')
  if c >= 'a' and c <= 'f': return ord(c) - ord('a') + 10
  if c >= 'A' and c <= 'F': return ord(c) - ord('A') + 10
  -1

proc cssSkipWs(p: var CssParser) =
  while p.pos < p.src.len and htmlIsSpace(p.src[p.pos]): inc p.pos

# Reads the escape that starts at the backslash `p.src[p.pos]`: `\31 ` (1-6 hex digits and one optional space) or `\:` (the character itself).
proc cssReadEscape(p: var CssParser, buf: var string) =
  inc p.pos
  if p.pos >= p.src.len: p.cssFail("dangling backslash")
  var n = 0
  var cp = 0
  while p.pos < p.src.len and n < 6 and cssHexVal(p.src[p.pos]) >= 0:
    cp = cp * 16 + cssHexVal(p.src[p.pos])
    inc p.pos
    inc n
  if n > 0:
    if p.pos < p.src.len and htmlIsSpace(p.src[p.pos]): inc p.pos
    if cp == 0 or cp >= 0x110000: cp = 0xFFFD
    htmlAppendUtf8(buf, cp)
  else:
    buf.add(p.src[p.pos])
    inc p.pos

# `lenient` (ids and classes) accepts a leading digit, which HTML5 allows although CSS does not: `#1st`, `.3col`.
proc cssReadIdent(p: var CssParser, what: string, lenient = false): string =
  if p.pos >= p.src.len or not cssIsIdentChar(p.src[p.pos]): p.cssFail("expected " & what)
  if not lenient:
    if p.src[p.pos] >= '0' and p.src[p.pos] <= '9': p.cssFail("expected " & what)
    if p.src[p.pos] == '-' and p.pos + 1 < p.src.len and p.src[p.pos + 1] >= '0' and p.src[p.pos + 1] <= '9':
      p.cssFail("expected " & what)
  result = ""
  while p.pos < p.src.len and cssIsIdentChar(p.src[p.pos]):
    if p.src[p.pos] == '\\':
      p.cssReadEscape(result)
    else:
      result.add(p.src[p.pos])
      inc p.pos

proc cssReadString(p: var CssParser): string =
  let q = p.src[p.pos]
  let startAt = p.pos
  inc p.pos
  result = ""
  while true:
    if p.pos >= p.src.len: p.cssFail("unterminated string", startAt)
    let c = p.src[p.pos]
    if c == q:
      inc p.pos
      break
    elif c == '\\':
      p.cssReadEscape(result)
    else:
      result.add(c)
      inc p.pos

# `[name]`, `[name=v]`, `[name~=v]`, `[name|=v]`, `[name^=v]`, `[name$=v]`, `[name*=v]`, `[name!=v]` (jQuery), optional ` i` / ` s` flag.
proc cssParseAttr(p: var CssParser): CssAttrSel =
  let startAt = p.pos
  inc p.pos
  p.cssSkipWs()
  result.name = p.cssReadIdent("an attribute name").toLowerAscii()
  p.cssSkipWs()
  if p.pos >= p.src.len: p.cssFail("unterminated attribute selector", startAt)
  let c = p.src[p.pos]
  if c == ']':
    result.op = caExists
    inc p.pos
    return
  if c == '=':
    result.op = caEq
    inc p.pos
  elif (c == '~' or c == '|' or c == '^' or c == '$' or c == '*' or c == '!') and p.pos + 1 < p.src.len and p.src[p.pos + 1] == '=':
    case c
    of '~': result.op = caIncl
    of '|': result.op = caDash
    of '^': result.op = caPrefix
    of '$': result.op = caSuffix
    of '*': result.op = caSubstr
    else: result.op = caNe
    p.pos += 2
  else:
    p.cssFail("unexpected character '" & $c & "' in an attribute selector")
  p.cssSkipWs()
  if p.pos >= p.src.len: p.cssFail("unterminated attribute selector", startAt)
  if p.src[p.pos] == '"' or p.src[p.pos] == '\'':
    result.value = p.cssReadString()
  else:
    var v = ""
    while p.pos < p.src.len and not htmlIsSpace(p.src[p.pos]) and p.src[p.pos] != ']':
      if p.src[p.pos] == '\\':
        p.cssReadEscape(v)
      else:
        v.add(p.src[p.pos])
        inc p.pos
    if v.len == 0: p.cssFail("expected an attribute value")
    result.value = v
  p.cssSkipWs()
  if p.pos < p.src.len and (p.src[p.pos] == 'i' or p.src[p.pos] == 'I' or p.src[p.pos] == 's' or p.src[p.pos] == 'S'):
    result.ci = (p.src[p.pos] == 'i' or p.src[p.pos] == 'I')
    inc p.pos
    p.cssSkipWs()
  if p.pos >= p.src.len: p.cssFail("unterminated attribute selector", startAt)
  if p.src[p.pos] != ']': p.cssFail("expected ']'")
  inc p.pos
  if result.ci: result.value = result.value.toLowerAscii()

# The argument of `(...)` as text: a quoted string or everything up to the next ')'. `p.src[p.pos]` is the '('.
proc cssReadArg(p: var CssParser, argAt: var int): string =
  let startAt = p.pos
  inc p.pos
  p.cssSkipWs()
  argAt = p.pos
  if p.pos < p.src.len and (p.src[p.pos] == '"' or p.src[p.pos] == '\''):
    result = p.cssReadString()
    p.cssSkipWs()
    if p.pos >= p.src.len or p.src[p.pos] != ')': p.cssFail("expected ')'")
    inc p.pos
  else:
    let e = p.src.find(')', p.pos)
    if e < 0: p.cssFail("unterminated '('", startAt)
    result = p.src[p.pos ..< e].strip()
    p.pos = e + 1

proc cssSignedInt(t: string, ok: var bool): int =
  ok = false
  var i = 0
  var neg = false
  if t.len > 0 and (t[0] == '+' or t[0] == '-'):
    neg = (t[0] == '-')
    i = 1
  if i >= t.len or t.len - i > 9: return 0
  var v = 0
  while i < t.len:
    if t[i] < '0' or t[i] > '9': return 0
    v = v * 10 + (ord(t[i]) - ord('0'))
    inc i
  ok = true
  result = (if neg: -v else: v)

# `odd`, `even`, `5`, `n`, `2n+1`, `-n+3`, `+3n-1` ...  ->  (a, b) of an+b
proc cssParseNth(p: CssParser, argAt: int, arg: string): (int, int) =
  var s = ""
  for c in arg:
    if not htmlIsSpace(c): s.add(toLowerAscii(c))
  if s == "odd": return (2, 1)
  if s == "even": return (2, 0)
  var ok = s.len > 0
  var a = 0
  var b = 0
  if ok:
    let nPos = s.find('n')
    if nPos < 0:
      b = cssSignedInt(s, ok)
    else:
      let aPart = s[0 ..< nPos]
      let bPart = s[nPos + 1 .. ^1]
      if aPart == "" or aPart == "+":
        a = 1
      elif aPart == "-":
        a = -1
      else:
        a = cssSignedInt(aPart, ok)
      if ok and bPart.len > 0:
        if bPart[0] != '+' and bPart[0] != '-':
          ok = false
        else:
          b = cssSignedInt(bPart, ok)
  if not ok: p.cssFail("invalid an+b expression '" & arg.strip() & "'", argAt)
  result = (a, b)

proc cssParseGroup(p: var CssParser, inParen, relative: bool): seq[CssComplex]

proc cssParsePseudo(p: var CssParser): CssPseudo =
  let startAt = p.pos
  inc p.pos
  if p.pos < p.src.len and p.src[p.pos] == ':':
    p.cssFail("pseudo-elements ('::') are not supported", startAt)
  let name = p.cssReadIdent("a pseudo-class name").toLowerAscii()
  let hasArg = p.pos < p.src.len and p.src[p.pos] == '('
  var noArg = true
  case name
  of "first-child": result.kind = cpFirstChild
  of "last-child": result.kind = cpLastChild
  of "only-child": result.kind = cpOnlyChild
  of "first-of-type": result.kind = cpFirstOfType
  of "last-of-type": result.kind = cpLastOfType
  of "only-of-type": result.kind = cpOnlyOfType
  of "empty": result.kind = cpEmpty
  of "root": result.kind = cpRoot
  of "first": result.kind = cpFirst
  of "last": result.kind = cpLast
  of "even": result.kind = cpEven
  of "odd": result.kind = cpOdd
  of "header": result.kind = cpHeader
  of "input": result.kind = cpInput
  of "checked": result.kind = cpChecked
  of "disabled": result.kind = cpDisabled
  of "eq", "gt", "lt":
    noArg = false
    if not hasArg: p.cssFail("':" & name & "' needs an integer argument such as (2)", startAt)
    var argAt = 0
    let arg = p.cssReadArg(argAt)
    var ok = false
    result.a = cssSignedInt(arg, ok)
    if not ok: p.cssFail("':" & name & "' needs an integer argument, got '" & arg & "'", argAt)
    result.kind = (if name == "eq": cpEq elif name == "gt": cpGt else: cpLt)
  of "nth-child", "nth-last-child", "nth-of-type", "nth-last-of-type":
    noArg = false
    if not hasArg: p.cssFail("':" & name & "' needs an argument such as (2n+1)", startAt)
    var argAt = 0
    let arg = p.cssReadArg(argAt)
    let ab = p.cssParseNth(argAt, arg)
    result.a = ab[0]
    result.b = ab[1]
    if name == "nth-child": result.kind = cpNthChild
    elif name == "nth-last-child": result.kind = cpNthLastChild
    elif name == "nth-of-type": result.kind = cpNthOfType
    else: result.kind = cpNthLastOfType
  of "contains":
    noArg = false
    if not hasArg: p.cssFail("':contains' needs an argument such as (text)", startAt)
    var argAt = 0
    result.kind = cpContains
    result.text = p.cssReadArg(argAt)
  of "not", "is", "where", "matches":
    noArg = false
    if not hasArg: p.cssFail("':" & name & "' needs a selector in parentheses", startAt)
    inc p.pos
    result.kind = (if name == "not": cpNot else: cpIs)
    inc p.noPos
    result.sub = p.cssParseGroup(true, false)
    dec p.noPos
    if p.pos >= p.src.len or p.src[p.pos] != ')': p.cssFail("expected ')'")
    inc p.pos
  of "has":
    noArg = false
    if not hasArg: p.cssFail("':has' needs a selector in parentheses", startAt)
    inc p.pos
    result.kind = cpHas
    inc p.noPos
    result.sub = p.cssParseGroup(true, true)
    dec p.noPos
    if p.pos >= p.src.len or p.src[p.pos] != ')': p.cssFail("expected ')'")
    inc p.pos
  else:
    p.cssFail("unsupported pseudo-class ':" & name & "'", startAt)
  if noArg and hasArg: p.cssFail("':" & name & "' takes no argument", startAt)

proc cssParseCompound(p: var CssParser): CssCompound =
  var seen = false
  if p.pos < p.src.len:
    if p.src[p.pos] == '*':
      result.tag = "*"
      inc p.pos
      seen = true
    elif cssIsIdentStart(p.src[p.pos]):
      result.tag = p.cssReadIdent("a tag name").toLowerAscii()
      seen = true
  while p.pos < p.src.len:
    let c = p.src[p.pos]
    if result.posPseudos.len > 0 and (c == '#' or c == '.' or c == '['):
      p.cssFail("a positional pseudo-class must be the last part of its compound selector (write li.x:first, not li:first.x)")
    if c == '#':
      inc p.pos
      result.ids.add(p.cssReadIdent("an id after '#'", true))
      seen = true
    elif c == '.':
      inc p.pos
      result.classes.add(p.cssReadIdent("a class name after '.'", true))
      seen = true
    elif c == '[':
      result.attrs.add(p.cssParseAttr())
      seen = true
    elif c == ':':
      let psAt = p.pos
      let ps = p.cssParsePseudo()
      if result.posPseudos.len == 0 and not cssIsPositional(ps.kind):
        result.pseudos.add(ps)
      else:
        if p.noPos > 0:
          p.cssFail("positional pseudo-classes (:eq :first :last :gt :lt :even :odd) are not supported inside :not(), :is() or :has()", psAt)
        if result.posPseudos.len == 0: result.posAt = psAt
        result.posPseudos.add(ps)
      seen = true
    else:
      break
  if not seen: p.cssFail("expected a selector")

# `relative`: the argument of :has(...), which may start with a combinator (`> a`, `+ b`, `~ c`).
proc cssParseComplex(p: var CssParser, relative: bool): CssComplex =
  p.cssSkipWs()
  result.lead = ccDesc
  if relative and p.pos < p.src.len and (p.src[p.pos] == '>' or p.src[p.pos] == '+' or p.src[p.pos] == '~'):
    if p.src[p.pos] == '>': result.lead = ccChild
    elif p.src[p.pos] == '+': result.lead = ccAdj
    else: result.lead = ccSib
    inc p.pos
    p.cssSkipWs()
  result.compounds.add(p.cssParseCompound())
  result.combs.add(ccDesc)
  while true:
    let before = p.pos
    p.cssSkipWs()
    let sawWs = p.pos > before
    if p.pos >= p.src.len: break
    let c = p.src[p.pos]
    var comb = ccDesc
    if c == '>' or c == '+' or c == '~':
      if c == '>': comb = ccChild
      elif c == '+': comb = ccAdj
      else: comb = ccSib
      inc p.pos
      p.cssSkipWs()
      if p.pos >= p.src.len or not cssStartsCompound(p.src[p.pos]):
        p.cssFail("expected a selector after '" & $c & "'")
    elif sawWs and cssStartsCompound(c):
      comb = ccDesc
    else:
      break
    result.compounds.add(p.cssParseCompound())
    result.combs.add(comb)
  for ci in 0 ..< result.compounds.high:
    if result.compounds[ci].posPseudos.len > 0:
      p.cssFail("a positional pseudo-class is only supported in the last part of a selector (chain instead: a.select('ul').select('li:first'))",
                result.compounds[ci].posAt)

# Comma separated complex selectors. Inside parentheses it stops in front of the closing ')' (the caller consumes it).
proc cssParseGroup(p: var CssParser, inParen, relative: bool): seq[CssComplex] =
  while true:
    p.cssSkipWs()
    result.add(p.cssParseComplex(relative))
    p.cssSkipWs()
    if p.pos >= p.src.len: break
    let c = p.src[p.pos]
    if c == ',':
      inc p.pos
      continue
    if c == ')' and inParen: break
    p.cssFail("unexpected character '" & $c & "'")

# Compiles (and caches) a selector; raises CssError.
proc cssCompile(sel: string): CssSel =
  if cssCache.hasKey(sel): return cssCache[sel]
  var p = CssParser(src: sel, pos: 0)
  let groups = p.cssParseGroup(false, false)
  result = CssSel(groups: groups)
  for g in groups:
    if g.compounds[g.compounds.high].posPseudos.len > 0: result.hasPos = true
  if cssCache.len >= 512: cssCache.clear()
  cssCache[sel] = result

# ---- matcher ----
# ---- per-query sibling index (round 5) ----
# NOTE(design): `:nth-*`, `:first-child`, `+` and `~` find an element's place by scanning its siblings, which is quadratic over a parent with many
# children. While a query runs (`cssQueryBegin` / `cssQueryEnd`) the places of the kids of a parent with more than `cssPosMinKids` kids are computed
# once and kept. INVARIANT: the cache exists only while a query runs (the DOM cannot change then) and is emptied when the outermost query ends.
const cssPosMinKids = 16

type
  CssPosObj = object
    idx: Table[int, int]                    # address of a kid -> its index in parent.kids
    pos, posEnd, tpos, tposEnd: seq[int]    # by kid index: 1-based place among the element kids (tpos: among those of the same tag), 0 for other kids
  CssPosInfo = ref CssPosObj

var cssPosDepth = 0
var cssPosCache = initTable[int, CssPosInfo]()

proc cssNodeId(n: HtmlNode): int {.inline.} = cast[int](n)

proc cssQueryBegin() =
  inc cssPosDepth

proc cssQueryEnd() =
  dec cssPosDepth
  if cssPosDepth <= 0:
    cssPosDepth = 0
    cssPosCache.clear()

proc cssPosOf(par: HtmlNode): CssPosInfo =
  let key = cssNodeId(par)
  if cssPosCache.hasKey(key): return cssPosCache[key]
  let n = par.kids.len
  result = CssPosInfo(idx: initTable[int, int](), pos: newSeq[int](n), posEnd: newSeq[int](n), tpos: newSeq[int](n), tposEnd: newSeq[int](n))
  var cnt = 0
  var seen = initTable[string, int]()
  for i in 0 ..< n:
    result.idx[cssNodeId(par.kids[i])] = i
    if par.kids[i].kind == hkElement:
      inc cnt
      result.pos[i] = cnt
      let t = seen.getOrDefault(par.kids[i].tag, 0) + 1
      seen[par.kids[i].tag] = t
      result.tpos[i] = t
  cnt = 0
  seen = initTable[string, int]()
  var j = n - 1
  while j >= 0:
    if par.kids[j].kind == hkElement:
      inc cnt
      result.posEnd[j] = cnt
      let t = seen.getOrDefault(par.kids[j].tag, 0) + 1
      seen[par.kids[j].tag] = t
      result.tposEnd[j] = t
    dec j
  cssPosCache[key] = result

# Index of `n` in the kids of its parent, -1 for a detached node.
proc cssIndexIn(n: HtmlNode): int =
  if n.parent.isNil: return -1
  if cssPosDepth > 0 and n.parent.kids.len > cssPosMinKids:
    return cssPosOf(n.parent).idx.getOrDefault(cssNodeId(n), -1)
  for i in 0 ..< n.parent.kids.len:
    if n.parent.kids[i] == n: return i
  -1

# The previous sibling that is an element, or nil.
proc cssPrevElem(el: HtmlNode): HtmlNode =
  if el.parent.isNil: return nil
  var j = cssIndexIn(el) - 1
  while j >= 0:
    if el.parent.kids[j].kind == hkElement: return el.parent.kids[j]
    dec j
  nil

# 1-based position of `el` among the element children of its parent (only those with the same tag when `ofType`), counted from the end when `fromEnd`.
proc cssPosition(el: HtmlNode, ofType, fromEnd: bool): int =
  if el.parent.isNil: return 1
  let par = el.parent
  if cssPosDepth > 0 and par.kids.len > cssPosMinKids:
    let info = cssPosOf(par)
    let at = info.idx.getOrDefault(cssNodeId(el), -1)
    if at >= 0:
      if ofType: return (if fromEnd: info.tposEnd[at] else: info.tpos[at])
      return (if fromEnd: info.posEnd[at] else: info.pos[at])
  var pos = 0
  if not fromEnd:
    for i in 0 ..< par.kids.len:
      let k = par.kids[i]
      if k.kind == hkElement and (not ofType or k.tag == el.tag):
        inc pos
        if k == el: return pos
  else:
    var i = par.kids.high
    while i >= 0:
      let k = par.kids[i]
      if k.kind == hkElement and (not ofType or k.tag == el.tag):
        inc pos
        if k == el: return pos
      dec i
  result = pos

# True when `pos` = a*n + b for some n >= 0.
proc cssNthMatch(pos, a, b: int): bool =
  if a == 0: return pos == b
  let d = pos - b
  result = (d mod a == 0) and (d div a >= 0)

proc cssMatchAt(c: CssComplex, i: int, el, scope: HtmlNode): bool
proc cssHas(sub: seq[CssComplex], el: HtmlNode): bool

proc cssMatchesAny(groups: seq[CssComplex], el: HtmlNode): bool =
  for gi in 0 ..< groups.len:
    if cssMatchAt(groups[gi], groups[gi].compounds.high, el, nil): return true
  false

proc cssAttrMatches(a: CssAttrSel, el: HtmlNode): bool =
  let idx = htmlAttrIdx(el, a.name)
  if idx < 0: return a.op == caNe          # jQuery: [a!=v] also matches elements without the attribute
  if a.op == caExists: return true
  var v = el.attrs[idx].value
  if a.ci: v = v.toLowerAscii()
  let want = a.value
  case a.op
  of caExists: return true
  of caEq: return v == want
  of caNe: return v != want
  of caIncl:
    if want.len == 0: return false
    for tok in v.splitWhitespace():
      if tok == want: return true
    return false
  of caDash: return v == want or v.startsWith(want & "-")
  of caPrefix: return want.len > 0 and v.startsWith(want)
  of caSuffix: return want.len > 0 and v.endsWith(want)
  of caSubstr: return want.len > 0 and v.contains(want)

proc cssPseudoMatches(ps: CssPseudo, el: HtmlNode): bool =
  case ps.kind
  of cpFirstChild: return cssPosition(el, false, false) == 1
  of cpLastChild: return cssPosition(el, false, true) == 1
  of cpOnlyChild: return cssPosition(el, false, false) == 1 and cssPosition(el, false, true) == 1
  of cpNthChild: return cssNthMatch(cssPosition(el, false, false), ps.a, ps.b)
  of cpNthLastChild: return cssNthMatch(cssPosition(el, false, true), ps.a, ps.b)
  of cpFirstOfType: return cssPosition(el, true, false) == 1
  of cpLastOfType: return cssPosition(el, true, true) == 1
  of cpOnlyOfType: return cssPosition(el, true, false) == 1 and cssPosition(el, true, true) == 1
  of cpNthOfType: return cssNthMatch(cssPosition(el, true, false), ps.a, ps.b)
  of cpNthLastOfType: return cssNthMatch(cssPosition(el, true, true), ps.a, ps.b)
  of cpEmpty:
    for k in el.kids:
      if k.kind == hkElement or (k.kind == hkText and k.text.len > 0): return false
    return true
  of cpRoot: return el.parent.isNil or el.parent.kind == hkDocument
  of cpNot: return not cssMatchesAny(ps.sub, el)
  of cpIs: return cssMatchesAny(ps.sub, el)
  of cpHas: return cssHas(ps.sub, el)
  of cpContains: return ps.text.len == 0 or htmlTextOf(el).contains(ps.text)
  of cpHeader: return el.tag.len == 2 and el.tag[0] == 'h' and el.tag[1] >= '1' and el.tag[1] <= '6'
  of cpInput: return el.tag in ["input", "select", "textarea", "button"]
  of cpChecked:
    if el.tag == "option": return htmlAttrIdx(el, "selected") >= 0
    if el.tag != "input" or htmlAttrIdx(el, "checked") < 0: return false
    let ti = htmlAttrIdx(el, "type")
    if ti < 0: return false
    let ty = el.attrs[ti].value.toLowerAscii()
    return ty == "checkbox" or ty == "radio"
  of cpDisabled:
    return htmlAttrIdx(el, "disabled") >= 0 and el.tag in ["button", "fieldset", "input", "optgroup", "option", "select", "textarea"]
  of cpEq, cpFirst, cpLast, cpGt, cpLt, cpEven, cpOdd: return false   # applied to a list by cssApplyTail, never to one element

proc cssMatchCompound(c: CssCompound, el: HtmlNode): bool =
  if el.kind != hkElement: return false
  if c.tag.len > 0 and c.tag != "*" and c.tag != el.tag: return false
  for id in c.ids:
    let ii = htmlAttrIdx(el, "id")
    if ii < 0 or el.attrs[ii].value != id: return false
  for cl in c.classes:
    if not htmlHasClass(el, cl): return false
  for ai in 0 ..< c.attrs.len:
    if not cssAttrMatches(c.attrs[ai], el): return false
  for pk in 0 ..< c.pseudos.len:
    if not cssPseudoMatches(c.pseudos[pk], el): return false
  true

# Relation of `el` to the scope element of a :has(...) argument that starts with the combinator `lead`.
proc cssRelated(lead: CssComb, scope, el: HtmlNode): bool =
  case lead
  of ccChild: return el.parent == scope
  of ccDesc:
    var p = el.parent
    while not p.isNil:
      if p == scope: return true
      p = p.parent
    return false
  of ccAdj: return cssPrevElem(el) == scope
  of ccSib:
    if el.parent.isNil: return false
    var j = cssIndexIn(el) - 1
    while j >= 0:
      if el.parent.kids[j] == scope: return true
      dec j
    return false

# Does compounds[0..i] of `c` match with compounds[i] on `el`? Right-to-left with backtracking.
# `scope` is nil for an ordinary selector; inside :has it is the element being tested (the leftmost compound must then relate to it).
proc cssMatchAt(c: CssComplex, i: int, el, scope: HtmlNode): bool =
  if not cssMatchCompound(c.compounds[i], el): return false
  if i == 0:
    if scope.isNil: return true
    return cssRelated(c.lead, scope, el)
  case c.combs[i]
  of ccChild:
    let p = el.parent
    return (not p.isNil) and p.kind == hkElement and cssMatchAt(c, i - 1, p, scope)
  of ccDesc:
    var p = el.parent
    while not p.isNil and p.kind == hkElement:
      if cssMatchAt(c, i - 1, p, scope): return true
      p = p.parent
    return false
  of ccAdj:
    let s = cssPrevElem(el)
    return (not s.isNil) and cssMatchAt(c, i - 1, s, scope)
  of ccSib:
    if el.parent.isNil: return false
    var j = cssIndexIn(el) - 1
    while j >= 0:
      let s = el.parent.kids[j]
      if s.kind == hkElement and cssMatchAt(c, i - 1, s, scope): return true
      dec j
    return false

# :has(sub): is there an element in the region that each argument looks at (the subtree of `el`, or the later siblings and their subtrees
# for an argument that starts with `+` or `~`) that the argument matches relative to `el`?
proc cssHas(sub: seq[CssComplex], el: HtmlNode): bool =
  for gi in 0 ..< sub.len:
    var stack: seq[HtmlNode]
    if sub[gi].lead == ccAdj or sub[gi].lead == ccSib:
      if el.parent.isNil: continue
      var j = el.parent.kids.high
      let idx = cssIndexIn(el)
      while j > idx:
        stack.add(el.parent.kids[j])
        dec j
    else:
      for k in el.kids: stack.add(k)
    while stack.len > 0:
      let x = stack.pop()
      if x.kind == hkElement and cssMatchAt(sub[gi], sub[gi].compounds.high, x, el): return true
      for k in x.kids: stack.add(k)
  false

# ---- positional pseudo-classes (jQuery :eq :first :last :gt :lt :even :odd) ----
# NOTE(design): they pick by index in a LIST of candidates (document order), so `li:first` is the first `li` of the whole result and not of
# each parent. Only the last compound of a top-level selector may hold them. `cssPickFrom` keeps the candidates that match the rest of a group,
# then `cssApplyTail` runs the tail in textual order: a positional pseudo selects from the current list, any other pseudo filters it.
proc cssKey(n: HtmlNode): int {.inline.} = cast[int](n)

proc cssApplyTail(tail: seq[CssPseudo], xs: seq[HtmlNode]): seq[HtmlNode] =
  result = xs
  for ti in 0 ..< tail.len:
    let ps = tail[ti]
    let n = result.len
    var lim = ps.a                      # :eq/:gt/:lt: a negative index counts from the end
    if lim < 0: lim += n
    var next: seq[HtmlNode]
    for i in 0 ..< n:
      let keep = case ps.kind
        of cpFirst: i == 0
        of cpLast: i == n - 1
        of cpEq: i == lim
        of cpGt: i > lim
        of cpLt: i < lim
        of cpEven: i mod 2 == 0
        of cpOdd: i mod 2 == 1
        else: cssPseudoMatches(ps, result[i])
      if keep: next.add(result[i])
    result = next

# The members of `cands` (elements only, their order kept, no repeats) that `sel` selects.
proc cssPickFromRaw(cands: seq[HtmlNode], sel: CssSel): seq[HtmlNode] =
  var chosen = initTable[int, bool]()
  for gi in 0 ..< sel.groups.len:
    let g = sel.groups[gi]
    let last = g.compounds.high
    var hits: seq[HtmlNode]
    for x in cands:
      if x.kind == hkElement and cssMatchAt(g, last, x, nil): hits.add(x)
    if g.compounds[last].posPseudos.len > 0:
      hits = cssApplyTail(g.compounds[last].posPseudos, hits)
    for x in hits: chosen[cssKey(x)] = true
  for x in cands:
    if chosen.getOrDefault(cssKey(x), false):
      result.add(x)
      chosen[cssKey(x)] = false

proc cssPickFrom(cands: seq[HtmlNode], sel: CssSel): seq[HtmlNode] =
  cssQueryBegin()
  try:
    result = cssPickFromRaw(cands, sel)
  finally:
    cssQueryEnd()

# filterSel (`keepMatches`) / notSel: the nodes of `xs`, in list order, that `sel` selects / does not select. Only elements can match, so
# notSel keeps the other nodes.
proc cssFilterNodes(xs: seq[HtmlNode], sel: CssSel, keepMatches: bool): seq[HtmlNode] =
  let picked = cssPickFrom(xs, sel)
  if keepMatches: return picked
  var inPicked = initTable[int, bool]()
  for x in picked: inPicked[cssKey(x)] = true
  var emitted = initTable[int, bool]()
  for x in xs:
    let k = cssKey(x)
    if not inPicked.hasKey(k) and not emitted.hasKey(k):
      emitted[k] = true
      result.add(x)

# ---- queries ----
# The descendants of `root` (not `root` itself) that match, in document order; only the first one when `firstOnly`.
proc cssSelectAllRaw(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
  if sel.hasPos:
    var cands: seq[HtmlNode]
    var pst: seq[HtmlNode]
    var pj = root.kids.high
    while pj >= 0:
      pst.add(root.kids[pj])
      dec pj
    while pst.len > 0:
      let px = pst.pop()
      if px.kind == hkElement: cands.add(px)
      var pq = px.kids.high
      while pq >= 0:
        pst.add(px.kids[pq])
        dec pq
    result = cssPickFrom(cands, sel)
    if firstOnly and result.len > 1: result.setLen(1)
    return
  var stack: seq[HtmlNode]
  var j = root.kids.high
  while j >= 0:
    stack.add(root.kids[j])
    dec j
  while stack.len > 0:
    let x = stack.pop()
    if x.kind == hkElement:
      if cssMatchesAny(sel.groups, x):
        result.add(x)
        if firstOnly: return
      var q = x.kids.high
      while q >= 0:
        stack.add(x.kids[q])
        dec q

proc cssSelectAll(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
  cssQueryBegin()
  try:
    result = cssSelectAllRaw(root, sel, firstOnly)
  finally:
    cssQueryEnd()

# NOTE(design): with a positional pseudo the "list" is the node alone: `:first`, `:last`, `:eq(0)` and `:even` hold, the others do not.
proc cssMatches(el: HtmlNode, sel: CssSel): bool =
  if el.kind != hkElement: return false
  if sel.hasPos: return cssPickFrom(@[el], sel).len > 0
  cssMatchesAny(sel.groups, el)

# `el` itself or its nearest ancestor that matches, or nil.
proc cssClosest(el: HtmlNode, sel: CssSel): HtmlNode =
  var x = el
  while not x.isNil:
    if cssMatches(x, sel): return x
    x = x.parent
  nil

# ---- node lists and traversal (round 3, section 18) ----
# `nodes` without repeats, in document order (nodes of different trees: the trees keep the order of their first appearance).
proc travDocOrder(nodes: seq[HtmlNode]): seq[HtmlNode] =
  if nodes.len < 2: return nodes
  var want = initTable[int, bool]()
  for n in nodes: want[cssKey(n)] = true
  var roots: seq[HtmlNode]
  var rootSeen = initTable[int, bool]()
  for n in nodes:
    var r = n
    while not r.parent.isNil: r = r.parent
    if not rootSeen.hasKey(cssKey(r)):
      rootSeen[cssKey(r)] = true
      roots.add(r)
  var left = want.len
  for r in roots:
    var stack: seq[HtmlNode] = @[r]
    while stack.len > 0 and left > 0:
      let x = stack.pop()
      if want.getOrDefault(cssKey(x), false):
        result.add(x)
        want[cssKey(x)] = false
        dec left
      var q = x.kids.high
      while q >= 0:
        stack.add(x.kids[q])
        dec q
    if left == 0: break

# select / selectFirst over a node list: what `cssSelectAll` finds under each node, merged in document order without repeats
# (jQuery `.find`). A positional pseudo counts per receiver: `uls.select("li:first")` is the first `li` of EACH `ul`.
proc cssSelectMany(roots: seq[HtmlNode], sel: CssSel, firstOnly: bool): seq[HtmlNode] =
  if roots.len == 1: return cssSelectAll(roots[0], sel, firstOnly)
  var acc: seq[HtmlNode]
  for r in roots:
    for x in cssSelectAll(r, sel, false): acc.add(x)
  result = travDocOrder(acc)
  if firstOnly and result.len > 1: result.setLen(1)

proc travRoot(n: HtmlNode): HtmlNode =
  result = n
  while not result.parent.isNil: result = result.parent

# 0-based position among the ELEMENT children of the parent; -1 for a node that is no element or has no parent.
proc travIndexInParent(n: HtmlNode): int =
  if n.kind != hkElement or n.parent.isNil: return -1
  var idx = 0
  for k in n.parent.kids:
    if k == n: return idx
    if k.kind == hkElement: inc idx
  -1

# One node's result for siblings / parents / nextAll / prevAll / descendants. `parents` and `prevAll` come nearest first; the others in
# document order. Elements only (the document node is never an ancestor in the result).
proc travOne(what: string, n: HtmlNode): seq[HtmlNode] =
  case what
  of "siblings":
    if n.parent.isNil: return
    for k in n.parent.kids:
      if k.kind == hkElement and k != n: result.add(k)
  of "nextAll":
    if n.parent.isNil: return
    var i = cssIndexIn(n) + 1
    while i < n.parent.kids.len:
      if n.parent.kids[i].kind == hkElement: result.add(n.parent.kids[i])
      inc i
  of "prevAll":
    if n.parent.isNil: return
    var i = cssIndexIn(n) - 1
    while i >= 0:
      if n.parent.kids[i].kind == hkElement: result.add(n.parent.kids[i])
      dec i
  of "parents":
    var a = n.parent
    while not a.isNil:
      if a.kind == hkElement: result.add(a)
      a = a.parent
  else:
    var stack: seq[HtmlNode]
    var j = n.kids.high
    while j >= 0:
      stack.add(n.kids[j])
      dec j
    while stack.len > 0:
      let x = stack.pop()
      if x.kind == hkElement:
        result.add(x)
        var q = x.kids.high
        while q >= 0:
          stack.add(x.kids[q])
          dec q

# NOTE(design): over a node list the per-node results are merged without repeats in document order, and for `parents` and `prevAll` the merged
# set is then reversed (nearest first for one node, like jQuery); a single node skips the merge.
proc travApply(what: string, nodes: seq[HtmlNode]): seq[HtmlNode] =
  if nodes.len == 1: return travOne(what, nodes[0])
  var acc: seq[HtmlNode]
  for n in nodes:
    for x in travOne(what, n): acc.add(x)
  result = travDocOrder(acc)
  if what == "parents" or what == "prevAll":
    var rev: seq[HtmlNode]
    var ri = result.high
    while ri >= 0:
      rev.add(result[ri])
      dec ri
    result = rev
