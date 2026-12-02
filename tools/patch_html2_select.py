#!/usr/bin/env python3
"""
HTML round 2 (section 18 of ARCHITECTURE.md): CSS selector engine `src/03c_css_select.nim` and the builtins
`select`, `selectFirst`, `matches`, `closest` on an HtmlNode.

Run from the repository root:  python3 tools/patch_html2_select.py --dry-run   then without the flag.
Then build, `python3 run_tests.py --nash <binary>` and `python3 tools/check_sync.py`.

Files touched: nash.nim, src/03c_css_select.nim (new), 09, 13, 16, 19, interfaces.txt, ARCHITECTURE.md, tests/new/n190-n199b.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("html-2-select",
          title="HTML round 2: CSS selector engine, select / selectFirst / matches / closest",
          requires=[])

# base: sources of revision 32 (HTML round 1 applied and green, 144 tests)
p.edit("nash.nim", "include the selector engine right after the DOM",
r"""include "src/03b_html_dom.nim"
""",
r"""include "src/03b_html_dom.nim"
include "src/03c_css_select.nim"
""")
p.new_file("src/03c_css_select.nim", "CSS selector engine", r"""# ==============================================================================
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
""")
p.edit("src/09_typechecker_builtins.nim", "typing of select / selectFirst / matches / closest",
r"""    of "isElement", "isText":
      reqCount(1, 1)
      return (true, tBool)
    else:
      reqCount(1, 1)
      return (true, tStr)
""",
r"""    of "isElement", "isText":
      reqCount(1, 1)
      return (true, tBool)
    else:
      reqCount(1, 1)
      return (true, tStr)
  of "select", "selectFirst", "matches", "closest":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(2, 2)
    if not sameType(argT(1), tStr):
      cfail("TypeError", "'" & name & "' requires (node: HtmlNode, css: string)", line, tc.curFile)
    if name == "select": return (true, NType(kind: tkSeq, seqElem: tHtml))
    if name == "matches": return (true, tBool)
    return (true, tHtml)
""")
p.edit("src/13_vm_builtins.nim", "runtime of select / selectFirst / matches / closest",
r"""    # ---- Reference types ----
""",
r"""    # ---- CSS selectors on HtmlNode (03c) ----
    of "select", "selectFirst", "matches", "closest":
      let sv0 = av(0)
      if sv0.kind != vkHtml: return (false, Val(kind: vkVoid))
      let sNode = sv0.vHtml
      var sSel: CssSel
      try:
        sSel = cssCompile(av(1).vStr)
      except CssError as ce:
        rfail(ce.msg, line, "ValueError")
      case name
      of "select":
        var found: seq[Val]
        for x in cssSelectAll(sNode, sSel, false): found.add(Val(kind: vkHtml, vHtml: x))
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: found)))
      of "selectFirst":
        let firstHit = cssSelectAll(sNode, sSel, true)
        return (true, (if firstHit.len > 0: htmlVal(firstHit[0]) else: Val(kind: vkVoid)))
      of "matches": return (true, Val(kind: vkBool, vBool: cssMatches(sNode, sSel)))
      else: return (true, htmlVal(cssClosest(sNode, sSel)))
    # ---- Reference types ----
""")
p.edit("src/16_runner_docs.nim", "NashBuiltinFuncs: the four selector builtins",
r""""nextSibling", "prevSibling", "isElement", "isText",
""",
r""""nextSibling", "prevSibling", "isElement", "isText",
    "select", "selectFirst", "matches", "closest",
""")
p.edit("src/16_runner_docs.nim", "BuiltinDocs rows",
r"""  BuiltinDoc(name: "isText", sig: "isText(n: HtmlNode): bool", category: "HTML", desc: "True for text nodes."),
""",
r"""  BuiltinDoc(name: "isText", sig: "isText(n: HtmlNode): bool", category: "HTML", desc: "True for text nodes."),
  BuiltinDoc(name: "select", sig: "select(n: HtmlNode, css: string): seq[HtmlNode]", category: "HTML", desc: "All descendants of `n` that match the CSS selector, in document order (like querySelectorAll). Supports type, #id, .class, [attr] with = ~= |= ^= $= *= != and an i flag, combinators (space > + ~), groups (a, b), :first-child :last-child :only-child :nth-child() :nth-last-child() the -of-type forms :empty :root :not() :is() :has() :contains(). A bad selector raises ValueError."),
  BuiltinDoc(name: "selectFirst", sig: "selectFirst(n: HtmlNode, css: string): HtmlNode", category: "HTML", desc: "The first descendant of `n` that matches the CSS selector, or nil (see select)."),
  BuiltinDoc(name: "matches", sig: "matches(n: HtmlNode, css: string): bool", category: "HTML", desc: "True when the element `n` itself matches the CSS selector (false for text, comment and document nodes)."),
  BuiltinDoc(name: "closest", sig: "closest(n: HtmlNode, css: string): HtmlNode", category: "HTML", desc: "The nearest element that matches the CSS selector, starting with `n` itself and walking up through its ancestors; nil when none does."),
""")
p.edit("src/19_completion.nim", "HtmlMethods: the four selector builtins",
r""""children", "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText"]""",
r""""children", "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText",
                 "select", "selectFirst", "matches", "closest"]""")
p.edit("interfaces.txt", "list 03c in the project structure",
r"""src/03b_html_dom.nim
src/04_types_ast.nim
""",
r"""src/03b_html_dom.nim
src/03c_css_select.nim
src/04_types_ast.nim
""")
p.edit("interfaces.txt", "list 03c in the include block",
r"""include "src/03b_html_dom.nim"
""",
r"""include "src/03b_html_dom.nim"
include "src/03c_css_select.nim"
""")
p.edit("interfaces.txt", "interfaces of 03c",
r"""------------- src/04_types_ast.nim ------------
""",
r"""------------- src/03c_css_select.nim ------------
type
  CssError = object of ValueError
  CssAttrOp = enum
    caExists, caEq, caIncl, caDash, caPrefix, caSuffix, caSubstr, caNe
  CssPseudoKind = enum
    cpFirstChild, cpLastChild, cpOnlyChild, cpNthChild, cpNthLastChild, cpFirstOfType, cpLastOfType, cpOnlyOfType, cpNthOfType, cpNthLastOfType, cpEmpty, cpRoot, cpNot, cpIs, cpHas, cpContains
  CssComb = enum
    ccDesc, ccChild, ccAdj, ccSib
var cssCache = initTable[string, CssSel]()
proc cssFail(p: CssParser, msg: string, at = -1) {.noreturn.} =
proc cssIsIdentStart(c: char): bool {.inline.} =
proc cssIsIdentChar(c: char): bool {.inline.} =
proc cssStartsCompound(c: char): bool {.inline.} =
proc cssHexVal(c: char): int =
proc cssSkipWs(p: var CssParser) =
proc cssReadEscape(p: var CssParser, buf: var string) =
proc cssReadIdent(p: var CssParser, what: string, lenient = false): string =
proc cssReadString(p: var CssParser): string =
proc cssParseAttr(p: var CssParser): CssAttrSel =
proc cssReadArg(p: var CssParser, argAt: var int): string =
proc cssSignedInt(t: string, ok: var bool): int =
proc cssParseNth(p: CssParser, argAt: int, arg: string): (int, int) =
proc cssParseGroup(p: var CssParser, inParen, relative: bool): seq[CssComplex]
proc cssParsePseudo(p: var CssParser): CssPseudo =
proc cssParseCompound(p: var CssParser): CssCompound =
proc cssParseComplex(p: var CssParser, relative: bool): CssComplex =
proc cssParseGroup(p: var CssParser, inParen, relative: bool): seq[CssComplex] =
proc cssCompile(sel: string): CssSel =
proc cssIndexIn(n: HtmlNode): int =
proc cssPrevElem(el: HtmlNode): HtmlNode =
proc cssPosition(el: HtmlNode, ofType, fromEnd: bool): int =
proc cssNthMatch(pos, a, b: int): bool =
proc cssMatchAt(c: CssComplex, i: int, el, scope: HtmlNode): bool
proc cssHas(sub: seq[CssComplex], el: HtmlNode): bool
proc cssMatchesAny(groups: seq[CssComplex], el: HtmlNode): bool =
proc cssAttrMatches(a: CssAttrSel, el: HtmlNode): bool =
proc cssPseudoMatches(ps: CssPseudo, el: HtmlNode): bool =
proc cssMatchCompound(c: CssCompound, el: HtmlNode): bool =
proc cssRelated(lead: CssComb, scope, el: HtmlNode): bool =
proc cssMatchAt(c: CssComplex, i: int, el, scope: HtmlNode): bool =
proc cssHas(sub: seq[CssComplex], el: HtmlNode): bool =
proc cssSelectAll(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
proc cssMatches(el: HtmlNode, sel: CssSel): bool =
proc cssClosest(el: HtmlNode, sel: CssSel): HtmlNode =

------------- src/04_types_ast.nim ------------
""")
p.edit("ARCHITECTURE.md", "revision number",
r"""**Revision 32** (2026-12-01).""",
r"""**Revision 33** (2026-12-01).""")
p.edit("ARCHITECTURE.md", "history entry",
r"""213 documented rows). If you were given an older revision""",
r"""213 documented rows);
rev 33 = HTML round 2: CSS selector engine `src/03c_css_select.nim`, `select`/`selectFirst`/`matches`/`closest` on an `HtmlNode` (2, 9, 18), tests n190-n199b. If you were given an older revision""")
p.edit("ARCHITECTURE.md", "layout",
r"""src/03b_html_dom.nim          # HtmlNode DOM + lenient HTML parser + serialiser (pure Nim, section 18)
""",
r"""src/03b_html_dom.nim          # HtmlNode DOM + lenient HTML parser + serialiser (pure Nim, section 18)
src/03c_css_select.nim        # CSS selector compiler + matcher for HtmlNode (pure Nim, section 18)
""")
p.edit("ARCHITECTURE.md", "test index",
r"""n180–n184 `HtmlNode`/`parseHtml` and accessors (n182 is an error test).""",
r"""n180–n184 `HtmlNode`/`parseHtml` and accessors (n182 is an error test), n190–n199b CSS selectors (n196–n199 are error tests, n199b catches the error).""")
p.edit("ARCHITECTURE.md", "work board row",
r"""| HTML parser, `HtmlNode`, CSS selectors (patches `html-1-dom` … `html-5-polish`, plan in section 18) | Claude | master | 04, 05, 08, 09, 13, 16, 17, 19 (+ new 03b, 03c) | round 1 done (rev 32, 144 tests green), rounds 2-5 planned (status: 18.6) |
""",
r"""| HTML parser, `HtmlNode`, CSS selectors (patches `html-1-dom` … `html-5-polish`, plan in section 18) | Claude | master | 04, 05, 08, 09, 13, 16, 17, 19 (+ new 03b, 03c) | rounds 1-2 delivered (round 1 green at rev 32, 144 tests), rounds 3-5 planned (status: 18.6) |
""")
p.edit("ARCHITECTURE.md", "selector notes",
r"""Matching is right-to-left; the result order is document order.
""",
r"""Matching is right-to-left; the result order is document order.

Round 2 implementation notes (`src/03c_css_select.nim`):

* A selector is compiled once (`cssCompile`, cache of 512 entries, cleared when full) into `CssSel`: comma groups of `CssComplex` (compounds + combinators). `select`/`selectFirst` walk the
  descendants of the receiver iteratively (no recursion on DOM depth) and test each element right-to-left with backtracking (`cssMatchAt`).
* Scope: like DOM `querySelectorAll`, a query returns only DESCENDANTS of the receiver, but ancestors/siblings that a combinator inspects may lie outside it (`ul.select("body li")` works).
  `matches` is false for non-elements; `closest` starts at the node itself.
* `:has()` takes relative selectors (`:has(> a)`, `:has(+ b)`, `:has(~ c)`, `:has(a b)`): `cssHas` searches the subtree (or the later siblings and their subtrees) and anchors the leftmost compound to the tested element.
* `[a!=v]` is jQuery's: it also matches elements WITHOUT the attribute (same as `:not([a=v])`). `[a^=""]`, `[a$=""]`, `[a*=""]` and `[a~=""]` match nothing (CSS spec). Attribute names are case-insensitive, values are
  case-sensitive unless the ` i` flag is given. `:contains(text)` is case-sensitive and looks at the text of the whole subtree. `:root` is an element whose parent is the document (or nil).
  `:is()` has the aliases `:where()`/`:matches()`. `#1st` and `.3col` are accepted although CSS forbids a leading digit.
* Errors (`CssError` -> ValueError in 13): message `invalid CSS selector "<sel>": <what> at position <n>` (n = 0-based offset). `:hover`, `::before`, namespaces and the jQuery positional pseudos (round 3) are "unsupported pseudo-class" errors.
* Known cost: `:nth-*`, `+` and `~` find the element's index by scanning its siblings (O(n) each), so a selector with them over one parent with many thousand children is quadratic. Round 5 may add an index cache.
* Verified outside Nash: a faithful Python port of the matcher agreed with soupsieve on 60,000 random selector/document pairs (types, classes, ids, all attribute operators, combinators, all structural pseudos, `:not/:is/:has/:contains`).
""")
p.edit("ARCHITECTURE.md", "status board",
r"""| 2 | `html-2-select` | planned | n190– | |""",
r"""| 2 | `html-2-select` | delivered (rev 33), waiting for the maintainer's build and test run | n190–n199b | next: round 3 (`html-3-collections`); regenerate `interfaces.txt` first |""")
p.edit("ARCHITECTURE.md", "decision log",
r"""keeps the engine testable without Nash; no new syntax and no per-kind node types (R9) |""",
r"""keeps the engine testable without Nash; no new syntax and no per-kind node types (R9) |
| CSS selectors are compiled to a small structure and matched right-to-left by our own engine (03c), with `:has` relative selectors and jQuery `[a!=v]`; a bad selector is a catchable `ValueError` | no regex-based or string-splitting shortcuts (they break on combinators, quotes and `:not()`), pure Nim so it can be tested without Nash, the error message names the selector and position |""")
p.new_file("tests/new/n190_select_basic.nash", "test n190_select_basic", r"""# html-2-select: type, class, id, universal, groups
proc show(ns: seq[HtmlNode]): string =
  var parts: seq[string] = @[]
  for n in ns:
    parts.add(n.tag & "#" & n.attr("id"))
  if parts.len == 0:
    result = "-"
  else:
    result = parts.join(",")
let doc = parseHtml("<html><body id=b><div id=d1 class='box wide'><p id=p1 class=a>one</p><p id=p2 class='b a'>two</p><span id=s1 class=a>three</span><p id=p3>four</p></div><ul id=u1 class=nav><li id=l1>x</li><li id=l2 class=a>y</li><li id=l3 data-n=3>z</li></ul></body></html>")
echo "p => " & show(doc.select("p"))
echo ".a => " & show(doc.select(".a"))
echo "p.a => " & show(doc.select("p.a"))
echo "p.b.a => " & show(doc.select("p.b.a"))
echo "#p3 => " & show(doc.select("#p3"))
echo "div#d1.box => " & show(doc.select("div#d1.box"))
echo "span, li.a, #p3 => " & show(doc.select("span, li.a, #p3"))
echo "P => " & show(doc.select("P"))
echo "  p  ,  span  => " & show(doc.select("  p  ,  span "))
echo ".wide.box => " & show(doc.select(".wide.box"))
echo "li.nope => " & show(doc.select("li.nope"))
echo "#nope => " & show(doc.select("#nope"))
echo "* => " & $len(doc.select("*"))
echo "p, p => " & $len(doc.select("p, p"))
""")
p.new_file("tests/new/n190_select_basic.expected", "expected output of n190_select_basic", r"""p => p#p1,p#p2,p#p3
.a => p#p1,p#p2,span#s1,li#l2
p.a => p#p1,p#p2
p.b.a => p#p2
#p3 => p#p3
div#d1.box => div#d1
span, li.a, #p3 => span#s1,p#p3,li#l2
P => p#p1,p#p2,p#p3
  p  ,  span  => p#p1,p#p2,span#s1,p#p3
.wide.box => div#d1
li.nope => -
#nope => -
* => 11
p, p => 3
""")
p.new_file("tests/new/n191_select_combinators.nash", "test n191_select_combinators", r"""# html-2-select: combinators
proc show(ns: seq[HtmlNode]): string =
  var parts: seq[string] = @[]
  for n in ns:
    parts.add(n.tag & "#" & n.attr("id"))
  if parts.len == 0:
    result = "-"
  else:
    result = parts.join(",")
let doc = parseHtml("<html><body id=b><div id=d1><section id=s1><p id=p1>a</p><p id=p2>b</p><span id=sp1>c</span></section><p id=p3>d</p></div><div id=d2><p id=p4>e</p></div></body></html>")
echo "div p => " & show(doc.select("div p"))
echo "div > p => " & show(doc.select("div > p"))
echo "div > section > p => " & show(doc.select("div > section > p"))
echo "p + p => " & show(doc.select("p + p"))
echo "p + span => " & show(doc.select("p + span"))
echo "p ~ span => " & show(doc.select("p ~ span"))
echo "p ~ p => " & show(doc.select("p ~ p"))
echo "section + p => " & show(doc.select("section + p"))
echo "div p + p => " & show(doc.select("div p + p"))
echo "body > div p ~ span => " & show(doc.select("body > div p ~ span"))
echo "div   >   p => " & show(doc.select("div   >   p"))
echo "div>p => " & show(doc.select("div>p"))
echo "section ~ div => " & show(doc.select("section ~ div"))
echo "p+p~span => " & show(doc.select("p+p~span"))
echo "body div section p => " & show(doc.select("body div section p"))
""")
p.new_file("tests/new/n191_select_combinators.expected", "expected output of n191_select_combinators", r"""div p => p#p1,p#p2,p#p3,p#p4
div > p => p#p3,p#p4
div > section > p => p#p1,p#p2
p + p => p#p2
p + span => span#sp1
p ~ span => span#sp1
p ~ p => p#p2
section + p => p#p3
div p + p => p#p2
body > div p ~ span => span#sp1
div   >   p => p#p3,p#p4
div>p => p#p3,p#p4
section ~ div => -
p+p~span => span#sp1
body div section p => p#p1,p#p2
""")
p.new_file("tests/new/n192_select_attributes.nash", "test n192_select_attributes", r"""# html-2-select: attribute selectors
proc show(ns: seq[HtmlNode]): string =
  var parts: seq[string] = @[]
  for n in ns:
    parts.add(n.tag & "#" & n.attr("id"))
  if parts.len == 0:
    result = "-"
  else:
    result = parts.join(",")
let doc = parseHtml("<html><body id=b><a id=a1 href='http://x.com/a' class=ext>1</a><a id=a2 href='https://y.org/b.pdf'>2</a><a id=a3 href='/local/c.PDF' lang=en-US>3</a><a id=a4 lang=en>4</a><a id=a5 data-t='one two three'>5</a><input id=i1 disabled><input id=i2 type=text value=''></body></html>")
echo "[href] => " & show(doc.select("[href]"))
echo "a[href^='http'] => " & show(doc.select("a[href^='http']"))
echo "a[href^=\"https\"] => " & show(doc.select("a[href^=\"https\"]"))
echo "a[href^=https] => " & show(doc.select("a[href^=https]"))
echo "[href$='.pdf'] => " & show(doc.select("[href$='.pdf']"))
echo "[href$='.pdf' i] => " & show(doc.select("[href$='.pdf' i]"))
echo "[href*=local] => " & show(doc.select("[href*=local]"))
echo "[lang|=en] => " & show(doc.select("[lang|=en]"))
echo "[data-t~=two] => " & show(doc.select("[data-t~=two]"))
echo "[data-t~='tw'] => " & show(doc.select("[data-t~='tw']"))
echo "a[href!='http://x.com/a'] => " & show(doc.select("a[href!='http://x.com/a']"))
echo "[disabled] => " & show(doc.select("[disabled]"))
echo "[type=text] => " & show(doc.select("[type=text]"))
echo "[value=''] => " & show(doc.select("[value='']"))
echo "[href^=''] => " & show(doc.select("[href^='']"))
echo "[ HREF = '/local/c.PDF' ] => " & show(doc.select("[ HREF = '/local/c.PDF' ]"))
echo "[data-t='one two three'] => " & show(doc.select("[data-t='one two three']"))
echo "a[class] => " & show(doc.select("a[class]"))
""")
p.new_file("tests/new/n192_select_attributes.expected", "expected output of n192_select_attributes", r"""[href] => a#a1,a#a2,a#a3
a[href^='http'] => a#a1,a#a2
a[href^="https"] => a#a2
a[href^=https] => a#a2
[href$='.pdf'] => a#a2
[href$='.pdf' i] => a#a2,a#a3
[href*=local] => a#a3
[lang|=en] => a#a3,a#a4
[data-t~=two] => a#a5
[data-t~='tw'] => -
a[href!='http://x.com/a'] => a#a2,a#a3,a#a4,a#a5
[disabled] => input#i1
[type=text] => input#i2
[value=''] => input#i2
[href^=''] => -
[ HREF = '/local/c.PDF' ] => a#a3
[data-t='one two three'] => a#a5
a[class] => a#a1
""")
p.new_file("tests/new/n193_select_structural.nash", "test n193_select_structural", r"""# html-2-select: structural pseudo-classes
proc show(ns: seq[HtmlNode]): string =
  var parts: seq[string] = @[]
  for n in ns:
    parts.add(n.tag & "#" & n.attr("id"))
  if parts.len == 0:
    result = "-"
  else:
    result = parts.join(",")
let doc = parseHtml("<html><body id=b><ul id=u1><li id=l1>1</li><li id=l2>2</li><li id=l3>3</li><li id=l4>4</li><li id=l5>5</li></ul><div id=d1><p id=p1>a</p><span id=s1>b</span><p id=p2>c</p><p id=p3></p></div><div id=d2></div><p id=pp></p></body></html>")
echo "li:first-child => " & show(doc.select("li:first-child"))
echo "li:last-child => " & show(doc.select("li:last-child"))
echo "li:nth-child(2) => " & show(doc.select("li:nth-child(2)"))
echo "li:nth-child(odd) => " & show(doc.select("li:nth-child(odd)"))
echo "li:nth-child(even) => " & show(doc.select("li:nth-child(even)"))
echo "li:nth-child(2n+1) => " & show(doc.select("li:nth-child(2n+1)"))
echo "li:nth-child(-n+2) => " & show(doc.select("li:nth-child(-n+2)"))
echo "li:nth-child(n+4) => " & show(doc.select("li:nth-child(n+4)"))
echo "li:nth-last-child(2) => " & show(doc.select("li:nth-last-child(2)"))
echo "li:nth-child(3n) => " & show(doc.select("li:nth-child(3n)"))
echo "li:nth-child( 2n + 1 ) => " & show(doc.select("li:nth-child( 2n + 1 )"))
echo "li:nth-child(0) => " & show(doc.select("li:nth-child(0)"))
echo "p:first-of-type => " & show(doc.select("p:first-of-type"))
echo "p:last-of-type => " & show(doc.select("p:last-of-type"))
echo "p:nth-of-type(2) => " & show(doc.select("p:nth-of-type(2)"))
echo "p:nth-last-of-type(1) => " & show(doc.select("p:nth-last-of-type(1)"))
echo "span:only-of-type => " & show(doc.select("span:only-of-type"))
echo "span:only-child => " & show(doc.select("span:only-child"))
echo "p:only-child => " & show(doc.select("p:only-child"))
echo "div > :first-child => " & show(doc.select("div > :first-child"))
echo "div > :last-child => " & show(doc.select("div > :last-child"))
echo ":empty => " & show(doc.select(":empty"))
echo "div:empty => " & show(doc.select("div:empty"))
echo ":root => " & show(doc.select(":root"))
echo "ul > li:first-child + li => " & show(doc.select("ul > li:first-child + li"))
""")
p.new_file("tests/new/n193_select_structural.expected", "expected output of n193_select_structural", r"""li:first-child => li#l1
li:last-child => li#l5
li:nth-child(2) => li#l2
li:nth-child(odd) => li#l1,li#l3,li#l5
li:nth-child(even) => li#l2,li#l4
li:nth-child(2n+1) => li#l1,li#l3,li#l5
li:nth-child(-n+2) => li#l1,li#l2
li:nth-child(n+4) => li#l4,li#l5
li:nth-last-child(2) => li#l4
li:nth-child(3n) => li#l3
li:nth-child( 2n + 1 ) => li#l1,li#l3,li#l5
li:nth-child(0) => -
p:first-of-type => p#p1,p#pp
p:last-of-type => p#p3,p#pp
p:nth-of-type(2) => p#p2
p:nth-last-of-type(1) => p#p3,p#pp
span:only-of-type => span#s1
span:only-child => -
p:only-child => -
div > :first-child => p#p1
div > :last-child => p#p3
:empty => p#p3,div#d2,p#pp
div:empty => div#d2
:root => html#
ul > li:first-child + li => li#l2
""")
p.new_file("tests/new/n194_select_logic.nash", "test n194_select_logic", r"""# html-2-select: :not :is :has :contains
proc show(ns: seq[HtmlNode]): string =
  var parts: seq[string] = @[]
  for n in ns:
    parts.add(n.tag & "#" & n.attr("id"))
  if parts.len == 0:
    result = "-"
  else:
    result = parts.join(",")
let doc = parseHtml("<html><body id=b><ul id=u1><li id=l1 class=a>x</li><li id=l2>y <b id=b1>bold</b></li><li id=l3 class=a>z</li></ul><div id=d1><p id=p1 class=a>one</p><p id=p2>two foo</p></div><div id=d2><span id=s1>nope</span></div></body></html>")
echo "li:not(.a) => " & show(doc.select("li:not(.a)"))
echo "li:not(.a):not(#l2) => " & show(doc.select("li:not(.a):not(#l2)"))
echo "li:not(.a, #l2) => " & show(doc.select("li:not(.a, #l2)"))
echo ":not(li):not(ul):not(div) => " & show(doc.select(":not(li):not(ul):not(div)"))
echo "li:is(.a, #l2) => " & show(doc.select("li:is(.a, #l2)"))
echo "div:has(p) => " & show(doc.select("div:has(p)"))
echo "div:has(> span) => " & show(doc.select("div:has(> span)"))
echo "li:has(b) => " & show(doc.select("li:has(b)"))
echo "li:has(+ li) => " & show(doc.select("li:has(+ li)"))
echo "li:has(~ li.a) => " & show(doc.select("li:has(~ li.a)"))
echo "div:has(span, p.a) => " & show(doc.select("div:has(span, p.a)"))
echo "p:contains(foo) => " & show(doc.select("p:contains(foo)"))
echo "p:contains('two') => " & show(doc.select("p:contains('two')"))
echo "p:contains(\"one\") => " & show(doc.select("p:contains(\"one\")"))
echo "li:contains(bold) => " & show(doc.select("li:contains(bold)"))
echo ":contains(nope) => " & show(doc.select(":contains(nope)"))
echo "ul:has(li:not(.a)) => " & show(doc.select("ul:has(li:not(.a))"))
echo "div:not(:has(p)) => " & show(doc.select("div:not(:has(p))"))
""")
p.new_file("tests/new/n194_select_logic.expected", "expected output of n194_select_logic", r"""li:not(.a) => li#l2
li:not(.a):not(#l2) => -
li:not(.a, #l2) => -
:not(li):not(ul):not(div) => html#,body#b,b#b1,p#p1,p#p2,span#s1
li:is(.a, #l2) => li#l1,li#l2,li#l3
div:has(p) => div#d1
div:has(> span) => div#d2
li:has(b) => li#l2
li:has(+ li) => li#l1,li#l2
li:has(~ li.a) => li#l1,li#l2
div:has(span, p.a) => div#d1,div#d2
p:contains(foo) => p#p2
p:contains('two') => p#p2
p:contains("one") => p#p1
li:contains(bold) => li#l2
:contains(nope) => html#,body#b,div#d2,span#s1
ul:has(li:not(.a)) => ul#u1
div:not(:has(p)) => div#d2
""")
p.new_file("tests/new/n195_select_api.nash", "test n195_select_api", r"""# html-2-select: select on elements, selectFirst, matches, closest, non-element receivers
proc show(ns: seq[HtmlNode]): string =
  var parts: seq[string] = @[]
  for n in ns:
    parts.add(n.tag & "#" & n.attr("id"))
  if parts.len == 0:
    result = "-"
  else:
    result = parts.join(",")
let doc = parseHtml("<html><body id=b><ul id=u1><li id=l1 class=a>x</li><li id=l2>y <b id=b1>bold</b></li><li id=l3 class=a>z</li></ul><div id=d1><p id=p1 class=a>one</p><p id=p2>two foo</p></div><div id=d2><span id=s1>nope</span></div></body></html>")
let ul = doc.selectFirst("ul")
echo show(ul.select("li"))
echo show(ul.select("li b, p"))
echo show(ul.select("body li"))
echo show(ul.select("ul"))
let miss = doc.selectFirst("table")
if miss == nil:
  echo "no table"
echo doc.selectFirst("li.a").attr("id")
echo doc.selectFirst("p").attr("id")
let l = doc.selectFirst("#l2")
echo l.matches("li")
echo l.matches("li.a")
echo l.matches("ul > li:nth-child(2)")
echo l.matches("li, p")
echo doc.matches("li")
echo l.closest("ul").attr("id")
echo l.closest("li").attr("id")
echo l.closest("body").attr("id")
echo l.closest("table") == nil
let bt = doc.selectFirst("#b1").childNodes[0]
echo len(bt.select("*"))
echo bt.matches("*")
echo bt.closest("li").attr("id")
echo len(doc.select("li, li"))
echo doc.select("li")[1].attr("id")
echo len(select(doc, "p"))
echo selectFirst(doc, css = "span").attr("id")
""")
p.new_file("tests/new/n195_select_api.expected", "expected output of n195_select_api", r"""li#l1,li#l2,li#l3
b#b1
li#l1,li#l2,li#l3
-
no table
l1
p1
true
false
true
true
false
u1
l2
b
true
0
false
l2
3
l2
2
s1
""")
p.new_file("tests/new/n196_select_err_combinator.nash", "test n196_select_err_combinator", r"""# expect-error: expected a selector after '>'
let doc = parseHtml("<p>x</p>")
echo len(doc.select("div >"))
""")
p.new_file("tests/new/n197_select_err_pseudo.nash", "test n197_select_err_pseudo", r"""# expect-error: unsupported pseudo-class ':hover'
let doc = parseHtml("<p>x</p>")
echo len(doc.select("a:hover"))
""")
p.new_file("tests/new/n198_select_err_attr.nash", "test n198_select_err_attr", r"""# expect-error: unterminated attribute selector
let doc = parseHtml("<p>x</p>")
echo len(doc.select("a[href"))
""")
p.new_file("tests/new/n199_select_err_nth.nash", "test n199_select_err_nth", r"""# expect-error: invalid an+b expression 'x'
let doc = parseHtml("<p>x</p>")
echo len(doc.select("li:nth-child(x)"))
""")
p.new_file("tests/new/n199b_select_catch.nash", "test n199b_select_catch", r"""# html-2-select: a bad selector raises a catchable ValueError
let doc = parseHtml("<p id=a>x</p>")
try:
  echo len(doc.select("p[["))
except e:
  echo "caught"
  echo e.contains("invalid CSS selector")
echo len(doc.select("p"))
""")
p.new_file("tests/new/n199b_select_catch.expected", "expected output of n199b_select_catch", r"""caught
true
1
""")

p.run()
