# ==============================================================================
# 3c. CSS selector engine for HtmlNode (pure Nim: depends only on 03b)
# ==============================================================================
# NOTE(design): a selector is compiled once into `CssSel` (cached by its text, like `rxGet` for regexes) and matched right-to-left.
# A query is evaluated like DOM `querySelectorAll`: it returns the DESCENDANTS of the receiver, but the ancestors that a combinator
# looks at may lie above the receiver. Results are in document order without duplicates.
# NOTE(contract): a bad selector raises `CssError` (a ValueError) whose message quotes the selector and the offending position;
# 13 turns it into a catchable Nash `ValueError`.
# NOTE(design): unsupported on purpose: namespaces (`a|b`), pseudo-elements, `:hover`-style state classes, `:nth-child(.. of S)`,
# and the jQuery positional pseudos (`:eq :first :last ...`, planned for round 3).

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
    cpEmpty, cpRoot, cpNot, cpIs, cpHas, cpContains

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

  CssComplex = object             # compounds joined by combinators, left to right
    compounds: seq[CssCompound]
    combs: seq[CssComb]           # combs[i] joins compounds[i-1] and compounds[i]; combs[0] is unused
    lead: CssComb                 # relation to the scope element; only meaningful for the arguments of :has(...)

  CssSelObj = object
    groups: seq[CssComplex]       # the comma separated alternatives
  CssSel = ref CssSelObj

  CssParser = object
    src: string
    pos: int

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
    result.sub = p.cssParseGroup(true, false)
    if p.pos >= p.src.len or p.src[p.pos] != ')': p.cssFail("expected ')'")
    inc p.pos
  of "has":
    noArg = false
    if not hasArg: p.cssFail("':has' needs a selector in parentheses", startAt)
    inc p.pos
    result.kind = cpHas
    result.sub = p.cssParseGroup(true, true)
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
      result.pseudos.add(p.cssParsePseudo())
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
  if cssCache.len >= 512: cssCache.clear()
  cssCache[sel] = result

# ---- matcher ----
# Index of `n` in the kids of its parent, -1 for a detached node.
proc cssIndexIn(n: HtmlNode): int =
  if n.parent.isNil: return -1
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

# ---- queries ----
# The descendants of `root` (not `root` itself) that match, in document order; only the first one when `firstOnly`.
proc cssSelectAll(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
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

proc cssMatches(el: HtmlNode, sel: CssSel): bool =
  el.kind == hkElement and cssMatchesAny(sel.groups, el)

# `el` itself or its nearest ancestor that matches, or nil.
proc cssClosest(el: HtmlNode, sel: CssSel): HtmlNode =
  var x = el
  while not x.isNil:
    if x.kind == hkElement and cssMatchesAny(sel.groups, x): return x
    x = x.parent
  nil
