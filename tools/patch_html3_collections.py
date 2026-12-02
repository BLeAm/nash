#!/usr/bin/env python3
"""
Round 3 of section 18 (html-3-collections): jQuery-style node lists, traversal helpers, positional and form pseudo-classes.
Run from the repository root:  python3 tools/patch_html3_collections.py --dry-run   then without the flag.
Revert with --revert.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("html-3-collections",
          title="HTML round 3: node lists, traversal helpers, positional and form pseudo-classes",
          requires=[])   # html-1-dom and html-2-select are part of the sources (rev 34)

# base commit seen by the author: not given (consolidated sources of ARCHITECTURE.md revision 34, 155 tests green)

C = "src/03c_css_select.nim"

# ----------------------------------------------------------------------------------------------------------------------
# 03c: selector engine
# ----------------------------------------------------------------------------------------------------------------------
p.edit(C, "03c header: positional pseudos are no longer 'planned'",
r"""# NOTE(design): unsupported on purpose: namespaces (`a|b`), pseudo-elements, `:hover`-style state classes, `:nth-child(.. of S)`,
# and the jQuery positional pseudos (`:eq :first :last ...`, planned for round 3).
""",
r"""# NOTE(design): unsupported on purpose: namespaces (`a|b`), pseudo-elements, `:hover`-style state classes, `:nth-child(.. of S)`.
# NOTE(design): the jQuery positional pseudos (`:eq :first :last :gt :lt :even :odd`) index a LIST, not an element: they are kept apart in
# `CssCompound.posPseudos` and applied by `cssPickFrom` / `cssApplyTail`; the right-to-left matcher never sees them (section 18.4).
""")

p.edit(C, "CssPseudoKind: positional and form pseudo-classes",
r"""    cpEmpty, cpRoot, cpNot, cpIs, cpHas, cpContains
""",
r"""    cpEmpty, cpRoot, cpNot, cpIs, cpHas, cpContains,
    cpEq, cpFirst, cpLast, cpGt, cpLt, cpEven, cpOdd,        # positional (jQuery): only in CssCompound.posPseudos
    cpHeader, cpInput, cpChecked, cpDisabled
""")

p.edit(C, "CssCompound: positional tail",
r"""    attrs: seq[CssAttrSel]
    pseudos: seq[CssPseudo]
""",
r"""    attrs: seq[CssAttrSel]
    pseudos: seq[CssPseudo]
    posPseudos: seq[CssPseudo]    # positional tail: the first :eq/:first/... and every pseudo written after it (last compound only)
    posAt: int                    # source offset of the first positional pseudo (error messages)
""")

p.edit(C, "CssSelObj: hasPos flag",
r"""    groups: seq[CssComplex]       # the comma separated alternatives
""",
r"""    groups: seq[CssComplex]       # the comma separated alternatives
    hasPos: bool                  # some group ends in a compound with a positional tail
""")

p.edit(C, "CssParser: depth of :not/:is/:has arguments",
r"""  CssParser = object
    src: string
    pos: int
""",
r"""  CssParser = object
    src: string
    pos: int
    noPos: int                    # > 0 while parsing the argument of :not / :is / :has (no positional pseudos there)
""")

p.edit(C, "cssIsPositional helper",
r"""proc cssHexVal(c: char): int =
""",
r"""proc cssIsPositional(k: CssPseudoKind): bool {.inline.} =
  k in {cpEq, cpFirst, cpLast, cpGt, cpLt, cpEven, cpOdd}

proc cssHexVal(c: char): int =
""")

p.edit(C, "cssParsePseudo: new pseudo-class names",
r"""  of "root": result.kind = cpRoot
""",
r"""  of "root": result.kind = cpRoot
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
""")

p.edit(C, "cssParsePseudo: :not/:is arguments take no positional pseudos",
r"""    result.kind = (if name == "not": cpNot else: cpIs)
    result.sub = p.cssParseGroup(true, false)
""",
r"""    result.kind = (if name == "not": cpNot else: cpIs)
    inc p.noPos
    result.sub = p.cssParseGroup(true, false)
    dec p.noPos
""")

p.edit(C, "cssParsePseudo: :has arguments take no positional pseudos",
r"""    result.kind = cpHas
    result.sub = p.cssParseGroup(true, true)
""",
r"""    result.kind = cpHas
    inc p.noPos
    result.sub = p.cssParseGroup(true, true)
    dec p.noPos
""")

p.edit(C, "cssParseCompound: nothing but pseudos may follow a positional pseudo",
r"""    let c = p.src[p.pos]
    if c == '#':
""",
r"""    let c = p.src[p.pos]
    if result.posPseudos.len > 0 and (c == '#' or c == '.' or c == '['):
      p.cssFail("a positional pseudo-class must be the last part of its compound selector (write li.x:first, not li:first.x)")
    if c == '#':
""")

p.edit(C, "cssParseCompound: collect the positional tail",
r"""    elif c == ':':
      result.pseudos.add(p.cssParsePseudo())
      seen = true
""",
r"""    elif c == ':':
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
""")

p.edit(C, "cssParseComplex: a positional tail only on the last compound",
r"""    result.compounds.add(p.cssParseCompound())
    result.combs.add(comb)
""",
r"""    result.compounds.add(p.cssParseCompound())
    result.combs.add(comb)
  for ci in 0 ..< result.compounds.high:
    if result.compounds[ci].posPseudos.len > 0:
      p.cssFail("a positional pseudo-class is only supported in the last part of a selector (chain instead: a.select('ul').select('li:first'))",
                result.compounds[ci].posAt)
""")

p.edit(C, "cssCompile: remember whether a group has a positional tail",
r"""  result = CssSel(groups: groups)
""",
r"""  result = CssSel(groups: groups)
  for g in groups:
    if g.compounds[g.compounds.high].posPseudos.len > 0: result.hasPos = true
""")

p.edit(C, "cssPseudoMatches: form pseudo-classes",
r"""  of cpContains: return ps.text.len == 0 or htmlTextOf(el).contains(ps.text)
""",
r"""  of cpContains: return ps.text.len == 0 or htmlTextOf(el).contains(ps.text)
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
""")

p.edit(C, "positional pseudo-classes: list filter (before the queries section)",
r"""# ---- queries ----
""",
r"""# ---- positional pseudo-classes (jQuery :eq :first :last :gt :lt :even :odd) ----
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
proc cssPickFrom(cands: seq[HtmlNode], sel: CssSel): seq[HtmlNode] =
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
""")

p.edit(C, "cssSelectAll: selectors with a positional tail",
r"""proc cssSelectAll(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
  var stack: seq[HtmlNode]
""",
r"""proc cssSelectAll(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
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
""")

p.edit(C, "cssMatches / cssClosest with a positional tail; node-list helpers appended",
r"""proc cssMatches(el: HtmlNode, sel: CssSel): bool =
  el.kind == hkElement and cssMatchesAny(sel.groups, el)

# `el` itself or its nearest ancestor that matches, or nil.
proc cssClosest(el: HtmlNode, sel: CssSel): HtmlNode =
  var x = el
  while not x.isNil:
    if x.kind == hkElement and cssMatchesAny(sel.groups, x): return x
    x = x.parent
  nil
""",
r"""# NOTE(design): with a positional pseudo the "list" is the node alone: `:first`, `:last`, `:eq(0)` and `:even` hold, the others do not.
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
""")

# ----------------------------------------------------------------------------------------------------------------------
# 09: typing
# ----------------------------------------------------------------------------------------------------------------------
T = "src/09_typechecker_builtins.nim"

p.edit(T, "isHtmlList helper in front of checkBuiltinCall",
r"""proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int): (bool, NType) =
""",
r"""# True for `seq[HtmlNode]`: the HTML builtins of round 3 accept a node list (jQuery-style chaining, section 18).
proc isHtmlList(t: NType): bool =
  (not t.isNil) and t.kind == tkSeq and (not t.seqElem.isNil) and t.seqElem.kind == tkHtml

proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int): (bool, NType) =
""")

p.edit(T, "select / selectFirst accept a node list",
r"""  of "select", "selectFirst", "matches", "closest":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(2, 2)
""",
r"""  of "select", "selectFirst", "matches", "closest":
    if args.len == 0: return (false, nil)
    let selT0 = argT(0)
    if selT0.kind != tkHtml and not (isHtmlList(selT0) and name in ["select", "selectFirst"]): return (false, nil)
    reqCount(2, 2)
""")

p.edit(T, "typing of the round 3 builtins",
r"""  # Reference types
  of "isNil":
""",
r"""  # HTML node lists and traversal (round 3, section 18)
  of "texts", "attrValues", "filterSel", "notSel":
    if args.len == 0 or not isHtmlList(argT(0)): return (false, nil)
    reqCount((if name == "texts": 1 else: 2), (if name == "texts": 1 else: 2))
    if name != "texts" and not sameType(argT(1), tStr):
      cfail("TypeError", "'" & name & "' requires (nodes: seq[HtmlNode], " & (if name == "attrValues": "name" else: "css") & ": string)", line, tc.curFile)
    if name == "texts" or name == "attrValues": return (true, NType(kind: tkSeq, seqElem: tStr))
    return (true, NType(kind: tkSeq, seqElem: tHtml))
  of "siblings", "parents", "nextAll", "prevAll", "descendants":
    if args.len == 0: return (false, nil)
    let travT0 = argT(0)
    if travT0.kind != tkHtml and not isHtmlList(travT0): return (false, nil)
    reqCount(1, 1)
    return (true, NType(kind: tkSeq, seqElem: tHtml))
  of "rootNode":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(1, 1)
    return (true, tHtml)
  of "indexInParent":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(1, 1)
    return (true, tInt)
  # Reference types
  of "isNil":
""")

# ----------------------------------------------------------------------------------------------------------------------
# 13: runtime
# ----------------------------------------------------------------------------------------------------------------------
V = "src/13_vm_builtins.nim"

p.edit(V, "node-list helpers next to htmlVal",
r"""proc htmlVal(n: HtmlNode): Val {.inline.} =
  if n.isNil: Val(kind: vkVoid) else: Val(kind: vkHtml, vHtml: n)
""",
r"""proc htmlVal(n: HtmlNode): Val {.inline.} =
  if n.isNil: Val(kind: vkVoid) else: Val(kind: vkHtml, vHtml: n)

# A `seq[HtmlNode]` value.
proc htmlSeqVal(nodes: seq[HtmlNode]): Val =
  var vals: seq[Val]
  for x in nodes: vals.add(Val(kind: vkHtml, vHtml: x))
  Val(kind: vkSeq, vSeq: SeqRef(data: vals))

# The nodes of a node value or of a `seq[HtmlNode]` value; a nil entry is skipped (like jQuery skips null).
proc htmlNodesOf(v: Val): seq[HtmlNode] =
  if v.kind == vkHtml: return @[v.vHtml]
  if v.kind == vkSeq:
    for x in v.vSeq.data:
      if x.kind == vkHtml: result.add(x.vHtml)
""")

p.edit(V, "select / selectFirst over a node list",
r"""      let sv0 = av(0)
      if sv0.kind != vkHtml: return (false, Val(kind: vkVoid))
      let sNode = sv0.vHtml
      var sSel: CssSel
      try:
        sSel = cssCompile(av(1).vStr)
      except CssError as ce:
        rfail(ce.msg, line, "ValueError")
""",
r"""      let sv0 = av(0)
      let sIsList = sv0.kind == vkSeq and (name == "select" or name == "selectFirst")
      if sv0.kind != vkHtml and not sIsList: return (false, Val(kind: vkVoid))
      var sSel: CssSel
      try:
        sSel = cssCompile(av(1).vStr)
      except CssError as ce:
        rfail(ce.msg, line, "ValueError")
      if sIsList:
        let lHits = cssSelectMany(htmlNodesOf(sv0), sSel, name == "selectFirst")
        if name == "select": return (true, htmlSeqVal(lHits))
        return (true, (if lHits.len > 0: htmlVal(lHits[0]) else: Val(kind: vkVoid)))
      let sNode = sv0.vHtml
""")

p.edit(V, "runtime of the round 3 builtins",
r"""    # ---- Reference types ----
    of "isNil":
""",
r"""    # ---- HTML node lists and traversal (round 3, section 18) ----
    of "texts", "attrValues", "filterSel", "notSel":
      let lv = av(0)
      if lv.kind != vkSeq: return (false, Val(kind: vkVoid))
      let lNodes = htmlNodesOf(lv)
      case name
      of "texts":
        var tvals: seq[Val]
        for x in lNodes: tvals.add(Val(kind: vkStr, vStr: htmlTextOf(x)))
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: tvals)))
      of "attrValues":
        let wantAttr = av(1).vStr
        var avals: seq[Val]
        for x in lNodes:
          let ai = htmlAttrIdx(x, wantAttr)
          if ai >= 0: avals.add(Val(kind: vkStr, vStr: x.attrs[ai].value))
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: avals)))
      else:
        var fSel: CssSel
        try:
          fSel = cssCompile(av(1).vStr)
        except CssError as ce:
          rfail(ce.msg, line, "ValueError")
        return (true, htmlSeqVal(cssFilterNodes(lNodes, fSel, name == "filterSel")))
    of "siblings", "parents", "nextAll", "prevAll", "descendants":
      let tv0 = av(0)
      if tv0.kind != vkHtml and tv0.kind != vkSeq: return (false, Val(kind: vkVoid))
      return (true, htmlSeqVal(travApply(name, htmlNodesOf(tv0))))
    of "rootNode":
      let rv = av(0)
      if rv.kind != vkHtml: return (false, Val(kind: vkVoid))
      return (true, htmlVal(travRoot(rv.vHtml)))
    of "indexInParent":
      let iv = av(0)
      if iv.kind != vkHtml: return (false, Val(kind: vkVoid))
      return (true, Val(kind: vkInt, vInt: travIndexInParent(iv.vHtml)))
    # ---- Reference types ----
    of "isNil":
""")

# ----------------------------------------------------------------------------------------------------------------------
# 16: docs rows and the REPL name list
# ----------------------------------------------------------------------------------------------------------------------
D = "src/16_runner_docs.nim"

p.edit(D, "NashBuiltinFuncs: round 3 names",
r"""    "select", "selectFirst", "matches", "closest",
""",
r"""    "select", "selectFirst", "matches", "closest",
    "texts", "attrValues", "filterSel", "notSel", "siblings", "parents", "nextAll", "prevAll", "descendants", "rootNode", "indexInParent",
""")

p.edit(D, "BuiltinDocs: select accepts a node list and the new pseudo-classes",
r"""BuiltinDoc(name: "select", sig: "select(n: HtmlNode, css: string): seq[HtmlNode]", category: "HTML", desc: "All descendants of `n` that match the CSS selector, in document order (like querySelectorAll). Supports""",
r"""BuiltinDoc(name: "select", sig: "select(n: HtmlNode | seq[HtmlNode], css: string): seq[HtmlNode]", category: "HTML", desc: "All descendants of `n` (of every node of a list: merged, in document order, without repeats) that match the CSS selector, in document order (like querySelectorAll). Supports""")

p.edit(D, "BuiltinDocs: select lists the new pseudo-classes",
r""":has() :contains(). A bad selector raises ValueError."),
""",
r""":has() :contains(), the jQuery list pseudo-classes :eq(n) :first :last :gt(n) :lt(n) :even :odd (only in the last part of the selector; they index the matches of that part, per receiver) and :header :input :checked :disabled. A bad selector raises ValueError."),
""")

p.edit(D, "BuiltinDocs: selectFirst accepts a node list",
r"""BuiltinDoc(name: "selectFirst", sig: "selectFirst(n: HtmlNode, css: string): HtmlNode", category: "HTML", desc: "The first descendant of `n` that matches the CSS selector, or nil (see select)."),
""",
r"""BuiltinDoc(name: "selectFirst", sig: "selectFirst(n: HtmlNode | seq[HtmlNode], css: string): HtmlNode", category: "HTML", desc: "The first descendant of `n` (for a list: the first match in document order) that matches the CSS selector, or nil (see select)."),
""")

p.edit(D, "BuiltinDocs: rows of the round 3 builtins",
r"""BuiltinDoc(name: "closest", sig: "closest(n: HtmlNode, css: string): HtmlNode", category: "HTML", desc: "The nearest element that matches the CSS selector, starting with `n` itself and walking up through its ancestors; nil when none does."),
""",
r"""BuiltinDoc(name: "closest", sig: "closest(n: HtmlNode, css: string): HtmlNode", category: "HTML", desc: "The nearest element that matches the CSS selector, starting with `n` itself and walking up through its ancestors; nil when none does."),
  BuiltinDoc(name: "texts", sig: "texts(xs: seq[HtmlNode]): seq[string]", category: "HTML", desc: "The text of every node of the list (see text), in list order."),
  BuiltinDoc(name: "attrValues", sig: "attrValues(xs: seq[HtmlNode], name: string): seq[string]", category: "HTML", desc: "The value of the attribute `name` for every node of the list that has it; nodes without it are skipped."),
  BuiltinDoc(name: "filterSel", sig: "filterSel(xs: seq[HtmlNode], css: string): seq[HtmlNode]", category: "HTML", desc: "The nodes of the list that match the CSS selector, in list order (jQuery .filter). A positional pseudo-class such as :first or :even counts within the list."),
  BuiltinDoc(name: "notSel", sig: "notSel(xs: seq[HtmlNode], css: string): seq[HtmlNode]", category: "HTML", desc: "The nodes of the list that do NOT match the CSS selector, in list order (jQuery .not); nodes that are not elements are kept."),
  BuiltinDoc(name: "siblings", sig: "siblings(n: HtmlNode | seq[HtmlNode]): seq[HtmlNode]", category: "HTML", desc: "The sibling ELEMENTS of `n`, without `n` itself, in document order. For a list: the siblings of every node, merged without repeats."),
  BuiltinDoc(name: "parents", sig: "parents(n: HtmlNode | seq[HtmlNode]): seq[HtmlNode]", category: "HTML", desc: "The ancestor ELEMENTS of `n`, nearest first (the document node is not included). For a list: all ancestors without repeats, in reverse document order (like jQuery)."),
  BuiltinDoc(name: "nextAll", sig: "nextAll(n: HtmlNode | seq[HtmlNode]): seq[HtmlNode]", category: "HTML", desc: "The following sibling ELEMENTS of `n` in document order. For a list: merged without repeats."),
  BuiltinDoc(name: "prevAll", sig: "prevAll(n: HtmlNode | seq[HtmlNode]): seq[HtmlNode]", category: "HTML", desc: "The preceding sibling ELEMENTS of `n`, nearest first. For a list: merged without repeats, in reverse document order (like jQuery)."),
  BuiltinDoc(name: "descendants", sig: "descendants(n: HtmlNode | seq[HtmlNode]): seq[HtmlNode]", category: "HTML", desc: "All descendant ELEMENTS of `n` in document order (`n` itself excluded). For a list: merged without repeats."),
  BuiltinDoc(name: "rootNode", sig: "rootNode(n: HtmlNode): HtmlNode", category: "HTML", desc: "The top of the tree that contains `n`: the document node of a parsed page, or `n` itself when it has no parent."),
  BuiltinDoc(name: "indexInParent", sig: "indexInParent(n: HtmlNode): int", category: "HTML", desc: "0-based position of the element `n` among the ELEMENT children of its parent; -1 for a node that is not an element or has no parent."),
""")

# ----------------------------------------------------------------------------------------------------------------------
# 19: completion
# ----------------------------------------------------------------------------------------------------------------------
K = "src/19_completion.nim"

p.edit(K, "HtmlMethods + HtmlSeqMethods",
r"""                 "select", "selectFirst", "matches", "closest"]
""",
r"""                 "select", "selectFirst", "matches", "closest",
                 "siblings", "parents", "nextAll", "prevAll", "descendants", "rootNode", "indexInParent"]
  # offered after a `seq[HtmlNode]` receiver, in addition to SeqMethods
  HtmlSeqMethods = ["select", "selectFirst", "texts", "attrValues", "filterSel", "notSel",
                    "siblings", "parents", "nextAll", "prevAll", "descendants"]
""")

p.edit(K, "methodsForType: seq[HtmlNode] gets the node-list methods",
r"""  of tkSeq: result = @SeqMethods
""",
r"""  of tkSeq:
    result = @SeqMethods
    if not t.seqElem.isNil and t.seqElem.kind == tkHtml:
      for m in HtmlSeqMethods: result.add(m)
""")

# ----------------------------------------------------------------------------------------------------------------------
# ARCHITECTURE.md (R8)
# ----------------------------------------------------------------------------------------------------------------------
A = "ARCHITECTURE.md"

p.edit(A, "revision line", r"""**Revision 34** (2026-12-01).""", r"""**Revision 35** (2026-12-01).""")

p.edit(A, "history entry rev 35",
r"""217 documented rows). If you were given an older revision, ask the maintainer for the latest.""",
r"""217 documented rows);
rev 35 = HTML round 3: node lists (`select`/`selectFirst` accept a `seq[HtmlNode]`, `texts`, `attrValues`, `filterSel`, `notSel`), traversal helpers (`siblings`, `parents`, `nextAll`, `prevAll`, `descendants`, `rootNode`, `indexInParent`), jQuery positional pseudo-classes `:eq :first :last :gt :lt :even :odd` and `:header :input :checked :disabled` (2, 9, 12, 17, 18), tests n210-n218. If you were given an older revision, ask the maintainer for the latest.""")

p.edit(A, "test index",
r"""n190–n199b CSS selectors (n196–n199 are error tests, n199b catches the error).""",
r"""n190–n199b CSS selectors (n196–n199 are error tests, n199b catches the error), n210–n218 node lists, traversal helpers, positional and form pseudo-classes (n214–n216 and n218 are error tests).""")

p.edit(A, "work board row",
r"""rounds 1-2 done (rev 34, 155 tests green), rounds 3-5 planned (status: 18.6)""",
r"""rounds 1-2 done (rev 34, 155 tests green), round 3 delivered (rev 35, awaiting a green run), rounds 4-5 planned (status: 18.6)""")

p.edit(A, "decision log rows",
r"""pure Nim so it can be tested without Nash, the error message names the selector and position |
""",
r"""pure Nim so it can be tested without Nash, the error message names the selector and position |
| The round 3 HTML builtins take a node OR a `seq[HtmlNode]`; per-node results are merged in document order without repeats (`travDocOrder`, 03c); `parents` and `prevAll` return that set in REVERSE document order (nearest first for one node, like jQuery) | no new type (18.2), a plain seq keeps `map`/`filter`/`for` working; ancestors nearest-first is what jQuery users expect |
| The jQuery positional pseudo-classes are a LIST filter on the last compound of a top-level selector (`CssCompound.posPseudos`, `cssPickFrom`/`cssApplyTail`), never a per-element test; they are errors inside `:not/:is/:has`, before the last compound, and before a `.class`/`#id`/`[attr]` of the same compound | they index a result list, which the right-to-left per-element matcher cannot express; the restriction leaves that matcher untouched, and chaining (`doc.select("ul").select("li:first")`) covers the rest |
""")

p.edit(A, "18.3 select row (list receiver)",
r"""| `select` / `selectFirst` | `(n, css: string): seq[HtmlNode]` / `HtmlNode` (nil if none) | 2 |""",
r"""| `select` / `selectFirst` | `(n, css: string): seq[HtmlNode]` / `HtmlNode` (nil if none); `n` is a node or, from round 3, a `seq[HtmlNode]` (per-node results merged in document order, no repeats) | 2 / 3 |""")

p.edit(A, "18.3 round 3 rows",
r"""| `select`, `selectFirst`, `texts`, `attrValues`, `filterSel`, `notSel` on `seq[HtmlNode]` | chaining over a node list, results in document order, no duplicates | 3 |
| `siblings`, `parents`, `nextAll`, `prevAll`, `descendants`, `rootNode`, `indexInParent` | traversal helpers | 3 |""",
r"""| `texts`, `attrValues` | `(xs: seq[HtmlNode]): seq[string]`, `(xs, name: string): seq[string]` (nodes without the attribute are skipped) | 3 |
| `filterSel`, `notSel` | `(xs: seq[HtmlNode], css: string): seq[HtmlNode]`, list order kept, jQuery `.filter` / `.not` (`notSel` keeps non-elements) | 3 |
| `siblings`, `parents`, `nextAll`, `prevAll`, `descendants` | `(n: HtmlNode or seq[HtmlNode]): seq[HtmlNode]`, ELEMENTS only; document order except `parents`/`prevAll` (nearest first, i.e. reverse document order); a list is merged without repeats | 3 |
| `rootNode`, `indexInParent` | `(n): HtmlNode` (the document node of a parsed page), `(n): int` (0-based among the element children of the parent, -1 for a non-element or a parentless node) | 3 |""")

p.edit(A, "18.4 header",
r"""### 18.4 Selector grammar (round 2 implements it, round 3 adds the jQuery positional pseudos)""",
r"""### 18.4 Selector grammar (round 2 implemented it, round 3 added the jQuery positional pseudos and the form pseudos)""")

p.edit(A, "18.4 errors bullet",
r"""`:hover`, `::before`, namespaces and the jQuery positional pseudos (round 3) are "unsupported pseudo-class" errors.""",
r"""`:hover`, `::before` and namespaces are "unsupported pseudo-class" errors.""")

p.edit(A, "18.4 round 3 notes",
r"""### 18.5 Work plan: rounds (one patch + one fresh chat each)
""",
r"""Round 3 implementation notes (`src/03c_css_select.nim`, `13`):

* The positional pseudo-classes `:eq(n) :first :last :gt(n) :lt(n) :even :odd` index a LIST, like jQuery, not an element's position: `li:first` is the first `li` of the whole result
  (use `li:first-child` for the first of each parent). `:eq/:gt/:lt` take a negative index counted from the end; `:even`/`:odd` are 0-based (`:even` = first, third, ...).
  They are allowed only in the LAST compound of a top-level selector: an error inside `:not/:is/:has`, before the last compound (`ul:first li`), or when a `.class`/`#id`/`[attr]` follows
  one in the same compound (write `li.x:first`). The parser puts the first positional pseudo and every pseudo after it into `CssCompound.posPseudos`, so the right-to-left matcher
  (`cssMatchAt`) never sees them. `cssPickFrom(cands, sel)` keeps the candidates that match the rest of each comma group, then `cssApplyTail` applies the tail in textual order
  (a positional pseudo selects from the current list, any other pseudo filters it), so `li:not(.x):eq(1)` and `li:eq(1):not(.x)` differ, as in jQuery.
* The list is: the descendants of the receiver for `select`/`selectFirst`; for a `seq[HtmlNode]` receiver the query runs per node and the results are merged (`cssSelectMany`), so
  `uls.select("li:first")` is the first `li` of EACH `ul` (jQuery `.find`); the argument list for `filterSel`/`notSel` (jQuery `.filter(":first")`); the node alone for `matches`/`closest`
  (`:first :last :eq(0) :even` hold, the others do not).
* `:header` (h1-h6), `:input` (input select textarea button), `:checked` (an `input` of type checkbox/radio with a `checked` attribute, or an `option` with `selected`), `:disabled` (a form
  control: button fieldset input optgroup option select textarea, with a `disabled` attribute; inheritance from a disabled fieldset is not modelled) are ordinary per-element pseudo-classes
  that read the static HTML attributes.
* Node lists: `travDocOrder` (03c) removes repeats and sorts into document order by walking each tree once (`travApply` uses it; a single node skips it). Nil entries of a list are skipped (13, `htmlNodesOf`).
  Traversal helpers return ELEMENTS only; `descendants` does not include text nodes (use `childNodes`). Typing: `isHtmlList` (09) accepts exactly `seq[HtmlNode]`; any other receiver returns `(false, nil)` so user procs
  of the same name still work.

### 18.5 Work plan: rounds (one patch + one fresh chat each)
""")

p.edit(A, "18.6 status board",
r"""| 3 | `html-3-collections` | planned | n210– | |""",
r"""| 3 | `html-3-collections` | delivered (rev 35), awaiting the maintainer's green run | n210–n218 | patch `tools/patch_html3_collections.py`; next: round 4 (`html-4-mutate`) after a green run; regenerate `interfaces.txt` first |""")

# ----------------------------------------------------------------------------------------------------------------------
# tests
# ----------------------------------------------------------------------------------------------------------------------
DOC = """let doc = parseHtml('<div id="a"><ul class="m"><li class="x">one</li><li>two</li><li class="x">three</li><li>four</li></ul><ul class="n"><li>five</li><li class="x">six</li></ul></div><p id="b">para</p>')
"""

p.new_file("tests/new/n210_html_list_select.nash", "select / selectFirst over a node list",
"# select / selectFirst over a node list: merged in document order, no repeats\n" + DOC + """let uls = doc.select("ul")
echo uls.len
let lis = uls.select("li")
echo lis.len
echo texts(lis).join(",")
let swapped = @[uls[1], uls[0]]
echo texts(swapped.select("li")).join(",")
let nested = @[doc.selectFirst("div"), doc.selectFirst("ul")]
echo nested.select("li").len
echo uls.selectFirst("li.x").text
echo swapped.selectFirst("li.x").text
let nothing = doc.select("table")
echo nothing.select("li").len
echo isNil(nothing.selectFirst("li"))
let links = parseHtml('<a href="/x">X</a><a>none</a><a href="/y">Y</a>').select("a")
echo texts(links).join("|")
echo attrValues(links, "href").join("|")
echo attrValues(links, "title").len
""")
p.new_file("tests/new/n210_html_list_select.expected", "expected output of n210",
"""2
6
one,two,three,four,five,six
one,two,three,four,five,six
6
one
one
0
true
X|none|Y
/x|/y
0
""")

p.new_file("tests/new/n211_html_filter_not.nash", "filterSel / notSel",
"# filterSel / notSel keep the order of the list\n" + DOC + """let lis = doc.select("li")
echo texts(filterSel(lis, ".x")).join(",")
echo texts(notSel(lis, ".x")).join(",")
echo lis.filterSel("ul.n > li").len
echo lis.notSel("li").len
echo lis.filterSel("p").len
echo texts(filterSel(lis, "ul.m li, ul.n li:last-child")).join(",")
echo texts(filterSel(lis, ":nth-child(2n)")).join(",")
let kids = childNodes(doc.selectFirst("li"))
echo notSel(kids, "li").len
echo filterSel(kids, "li").len
""")
p.new_file("tests/new/n211_html_filter_not.expected", "expected output of n211",
"""one,three,six
two,four,five
2
0
0
one,two,three,four,six
two,four,six
1
0
""")

p.new_file("tests/new/n212_html_traversal.nash", "traversal helpers",
"# siblings, parents, nextAll, prevAll, descendants, rootNode, indexInParent\n" + DOC + """let two = doc.select("li")[1]
echo texts(siblings(two)).join(",")
echo texts(nextAll(two)).join(",")
echo texts(prevAll(two)).join(",")
let four = doc.select("li")[3]
echo texts(prevAll(four)).join(",")
echo texts(four.siblings()).join(",")
var ps: seq[string] = @[]
for a in parents(two):
  ps.add(a.tag)
echo ps.join(",")
var qs: seq[string] = @[]
for a in doc.select("li").parents():
  qs.add(a.tag & "." & a.attr("class"))
echo qs.join(",")
echo descendants(doc.selectFirst("ul")).len
echo descendants(doc).len
echo descendants(@[doc.selectFirst("div"), doc.selectFirst("p")]).len
echo siblings(doc).len
echo nodeKind(rootNode(two))
echo rootNode(two) == doc
echo indexInParent(two)
echo indexInParent(doc.selectFirst("p"))
echo indexInParent(doc)
echo indexInParent(childNodes(two)[0])
""")
p.new_file("tests/new/n212_html_traversal.expected", "expected output of n212",
"""one,three,four
three,four
one
three,two,one
one,two,three
ul,div
ul.n,ul.m,div.
4
10
8
0
document
true
1
1
-1
-1
""")

p.new_file("tests/new/n213_html_positional.nash", "positional pseudo-classes",
"# :eq :first :last :gt :lt :even :odd index the list of matches; see ARCHITECTURE.md 18.4\n" + DOC + """proc names(xs: seq[HtmlNode]): string =
  var r: seq[string] = @[]
  for x in xs:
    r.add(x.text)
  return r.join(",")
echo names(doc.select("li:first"))
echo names(doc.select("li:last"))
echo names(doc.select("li:eq(2)"))
echo names(doc.select("li:eq(-1)"))
echo doc.select("li:eq(9)").len
echo names(doc.select("li:gt(3)"))
echo names(doc.select("li:lt(2)"))
echo names(doc.select("li:even"))
echo names(doc.select("li:odd"))
echo names(doc.select("li.x:first"))
echo names(doc.select("li.x:last"))
echo names(doc.select("li:not(.x):eq(1)"))
echo names(doc.select("li:eq(1):not(.x)"))
echo doc.select("li:eq(0):not(.x)").len
echo names(doc.select("li:gt(0):lt(2)"))
echo names(doc.select("ul.n li:first"))
echo names(doc.select("ul li:last"))
echo names(doc.select("li:first, li:last"))
echo names(doc.select("p, li:last"))
echo doc.select(":first")[0].tag
echo doc.selectFirst("li:last").text
echo doc.selectFirst("li:gt(1)").text
let uls = doc.select("ul")
echo names(uls.select("li:first"))
echo names(uls.select("li:last"))
echo names(uls.select("li:eq(1)"))
let lis = doc.select("li")
echo names(filterSel(lis, ":first"))
echo names(filterSel(lis, ":even"))
echo names(filterSel(lis, ".x:last"))
echo names(notSel(lis, ":even"))
let para = doc.selectFirst("p")
echo matches(para, ":first")
echo matches(para, ":eq(1)")
echo matches(para, "p:last")
echo para.closest("p:first").text
""")
p.new_file("tests/new/n213_html_positional.expected", "expected output of n213",
"""one
six
three
six
0
five,six
one,two
one,three,five
two,four,six
one
six
four
two
0
two,three
five
six
one,six
six,para
div
six
three
one,five
four,six
two,six
one
one,three,five
six
two,four,six
true
false
true
para
""")

p.new_file("tests/new/n214_html_pos_in_not.nash", "positional pseudo inside :not is an error",
"""# expect-error: not supported inside :not(), :is() or :has()
let doc = parseHtml('<ul><li>a</li><li>b</li></ul>')
echo doc.select("li:not(:first)").len
""")
p.new_file("tests/new/n215_html_pos_not_last.nash", "positional pseudo before the last compound is an error",
"""# expect-error: only supported in the last part of a selector
let doc = parseHtml('<ul><li>a</li></ul>')
echo doc.select("ul:first li").len
""")
p.new_file("tests/new/n216_html_pos_bad_arg.nash", "non-integer argument of :eq is an error",
"""# expect-error: needs an integer argument
let doc = parseHtml('<ul><li>a</li></ul>')
echo doc.select("li:eq(x)").len
""")
p.new_file("tests/new/n218_html_pos_compound_order.nash", "a class after a positional pseudo is an error",
"""# expect-error: must be the last part of its compound selector
let doc = parseHtml('<ul><li class="x">a</li></ul>')
echo doc.select("li:first.x").len
""")

p.new_file("tests/new/n217_html_form_pseudos.nash", ":header :input :checked :disabled",
"""# form pseudo-classes read the static attributes
let f = parseHtml('<h1>t</h1><h6>s</h6><h7>no</h7><form><input type="text" name="a"><input type="checkbox" checked><input type="radio" name="r"><input type="CHECKBOX" checked><select><option selected>o1</option><option>o2</option></select><textarea disabled>t</textarea><button disabled>b</button><p disabled>x</p></form>')
proc tagList(xs: seq[HtmlNode]): string =
  var r: seq[string] = @[]
  for x in xs:
    r.add(x.tag)
  return r.join(",")
echo tagList(f.select(":header"))
echo f.select(":input").len
echo tagList(f.select(":checked"))
echo tagList(f.select(":disabled"))
echo f.select("input:checked").len
echo f.select("option:checked")[0].text
echo tagList(f.select("form :input:not(:disabled)"))
""")
p.new_file("tests/new/n217_html_form_pseudos.expected", "expected output of n217",
"""h1,h6
7
input,input,option
textarea,button
2
o1
input,input,input,input,select
""")

p.run()
