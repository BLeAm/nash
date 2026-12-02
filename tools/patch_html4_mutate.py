#!/usr/bin/env python3
"""
Round 4 of section 18 (html-4-mutate): DOM mutation and building: setAttr/removeAttr/addClass/removeClass/toggleClass/setText/setHtml/remove
(a node or a seq[HtmlNode]), append/prepend/before/after/replaceWith, newElement/newText/cloneNode/parseHtmlFragment, prettyHtml.
The mutators need a `var` receiver. Run from the repository root:  python3 tools/patch_html4_mutate.py --dry-run   then without the flag.
Revert with --revert.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("html-4-mutate",
          title="HTML round 4: DOM mutation and building, prettyHtml",
          requires=["html-3-collections", "docs-html3-green"])

# base commit seen by the author: not given (consolidated sources of ARCHITECTURE.md revision 36, 164 tests green, check_sync in sync)

D = "src/03b_html_dom.nim"
T = "src/09_typechecker_builtins.nim"
V = "src/13_vm_builtins.nim"
R = "src/16_runner_docs.nim"
K = "src/19_completion.nim"
A = "ARCHITECTURE.md"

# ----------------------------------------------------------------------------------------------------------------------
# 03b: DOM mutation, building, pretty printer (pure Nim)
# ----------------------------------------------------------------------------------------------------------------------

p.edit(D, '03b: mutation, building and pretty printer appended after htmlSummary',
r"""  of hkDoctype: "<HtmlNode doctype>"
""",
r"""  of hkDoctype: "<HtmlNode doctype>"

# ---- mutation and building (round 4, section 18) ----
# NOTE(design): every operation keeps the tree consistent: a node has at most one parent, `parent` and `kids` always agree, and an insert first
# DETACHES the node from its old place (inserting an attached node MOVES it). A call that fails changes nothing: all checks run before the first
# change. Failures are `HtmlError` (the VM turns them into a catchable ValueError); the DOM raises nothing else.
type
  HtmlError = object of CatchableError

proc htmlFail(msg: string) {.noreturn.} =
  raise newException(HtmlError, msg)

proc htmlIndexOf(parent, child: HtmlNode): int =
  for i in 0 ..< parent.kids.len:
    if parent.kids[i] == child: return i
  -1

# Takes `n` out of its parent (no-op for a node without one).
proc htmlDetach(n: HtmlNode) =
  if n.parent.isNil: return
  let i = htmlIndexOf(n.parent, n)
  if i >= 0: n.parent.kids.delete(i)
  n.parent = nil

# True when `a` is `b` or lies somewhere inside `b`.
proc htmlInside(a, b: HtmlNode): bool =
  var x = a
  while not x.isNil:
    if x == b: return true
    x = x.parent
  false

proc htmlCanHaveKids(n: HtmlNode): bool =
  n.kind == hkDocument or (n.kind == hkElement and not htmlIsVoid(n.tag))

proc htmlNeedElement(n: HtmlNode, what: string) =
  if n.kind != hkElement:
    htmlFail(what & ": the node is not an element (it is a " & htmlKindName(n) & " node)")

# Inserts `nodes` (in order) into `parent.kids` from position `idx` on, after taking each of them out of its old place. `idx` counts the CURRENT
# kids of `parent`; it is corrected for the nodes that leave `parent` in front of it.
proc htmlInsertAt(parent: HtmlNode, idx: int, nodes: seq[HtmlNode], what: string) =
  if not htmlCanHaveKids(parent):
    if parent.kind == hkElement:
      htmlFail(what & ": <" & parent.tag & "> is a void element and cannot have children")
    htmlFail(what & ": a " & htmlKindName(parent) & " node cannot have children")
  for x in nodes:
    if x.kind == hkDocument:
      htmlFail(what & ": a document node cannot be inserted into another node")
    if htmlInside(parent, x):
      htmlFail(what & ": a node cannot be inserted into itself or into one of its own descendants")
  var at = idx
  for x in nodes:
    if x.parent == parent:
      let old = htmlIndexOf(parent, x)
      if old >= 0 and old < at: dec at
    htmlDetach(x)
    parent.kids.insert(x, at)
    x.parent = parent
    inc at

# append (`front` = false) / prepend: the nodes become the last / first children of `parent`.
proc htmlAppendNodes(parent: HtmlNode, nodes: seq[HtmlNode], front: bool, what: string) =
  htmlInsertAt(parent, (if front: 0 else: parent.kids.len), nodes, what)

# before / after: the nodes become siblings of `n`.
proc htmlInsertNear(n: HtmlNode, nodes: seq[HtmlNode], after: bool, what: string) =
  if n.parent.isNil: htmlFail(what & ": the node has no parent")
  for x in nodes:
    if x == n: htmlFail(what & ": a node cannot be inserted next to itself")
  let p = n.parent
  htmlInsertAt(p, htmlIndexOf(p, n) + (if after: 1 else: 0), nodes, what)

# `n` leaves the tree, the nodes take its place.
proc htmlReplaceWith(n: HtmlNode, nodes: seq[HtmlNode]) =
  if n.parent.isNil: htmlFail("replaceWith: the node has no parent")
  for x in nodes:
    if x == n: htmlFail("replaceWith: a node cannot replace itself")
  let p = n.parent
  htmlInsertAt(p, htmlIndexOf(p, n), nodes, "replaceWith")
  htmlDetach(n)

proc htmlCheckAttrName(name: string) =
  if name.len == 0: htmlFail("setAttr: the attribute name must not be empty")
  for c in name:
    if htmlIsSpace(c) or c in {'=', '<', '>', '/', '"', '\''}:
      htmlFail("setAttr: invalid attribute name '" & name & "'")

# An existing attribute keeps its place, a new one goes last; the name is lower-cased.
proc htmlSetAttr(n: HtmlNode, name, value: string) =
  let ln = name.toLowerAscii()
  let i = htmlAttrIdx(n, ln)
  if i >= 0: n.attrs[i].value = value
  else: n.attrs.add((name: ln, value: value))

proc htmlRemoveAttr(n: HtmlNode, name: string) =
  let i = htmlAttrIdx(n, name)
  if i >= 0: n.attrs.delete(i)

proc htmlSeqIndex(xs: seq[string], s: string): int =
  for i in 0 ..< xs.len:
    if xs[i] == s: return i
  -1

# addClass / removeClass / toggleClass: `spec` holds one or more class names separated by white space. An untouched class attribute is not
# rewritten; one that ends up empty is removed.
proc htmlClassOp(n: HtmlNode, op, spec: string) =
  var cur = htmlClasses(n)
  var changed = false
  for t in spec.splitWhitespace():
    let at = htmlSeqIndex(cur, t)
    case op
    of "addClass":
      if at < 0:
        cur.add(t)
        changed = true
    of "removeClass":
      var k = 0
      while k < cur.len:
        if cur[k] == t:
          cur.delete(k)
          changed = true
        else:
          inc k
    else:
      if at < 0: cur.add(t)
      else: cur.delete(at)
      changed = true
  if changed:
    if cur.len == 0: htmlRemoveAttr(n, "class")
    else: htmlSetAttr(n, "class", cur.join(" "))

proc htmlClearKids(n: HtmlNode) =
  for k in n.kids: k.parent = nil
  n.kids.setLen(0)

# An element / document gets ONE text node (none for an empty string); a text, comment or doctype node gets a new payload.
proc htmlSetText(n: HtmlNode, s: string) =
  if n.kind in {hkText, hkComment, hkDoctype}:
    n.text = s
    return
  htmlClearKids(n)
  if s.len > 0: htmlAppend(n, newHtmlNode(hkText, "", s))

# The content is parsed like the body of parseHtml; the raw text elements (script style textarea title) take the string as one text node.
proc htmlSetHtml(n: HtmlNode, s: string) =
  htmlClearKids(n)
  if n.kind == hkElement and htmlIsRaw(n.tag):
    if s.len > 0:
      htmlAppend(n, newHtmlNode(hkText, "", (if n.tag == "script" or n.tag == "style": s else: htmlDecode(s))))
    return
  let tmp = parseHtmlDoc(s)
  for k in tmp.kids:
    k.parent = n
    n.kids.add(k)

# One of the list capable mutators (setAttr removeAttr addClass removeClass toggleClass setText setHtml remove) over `nodes`; `a` and `b` are
# the string arguments. Every node is validated before the first one changes.
proc htmlMutate(what: string, nodes: seq[HtmlNode], a, b: string) =
  if what == "setAttr": htmlCheckAttrName(a)
  for n in nodes:
    case what
    of "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass":
      htmlNeedElement(n, what)
    of "setText":
      if n.kind in {hkElement, hkDocument} and not htmlCanHaveKids(n):
        htmlFail("setText: <" & n.tag & "> is a void element and cannot have content")
    of "setHtml":
      if n.kind notin {hkElement, hkDocument}:
        htmlFail("setHtml: the node is not an element or a document (it is a " & htmlKindName(n) & " node)")
      if not htmlCanHaveKids(n):
        htmlFail("setHtml: <" & n.tag & "> is a void element and cannot have content")
    else: discard
  for n in nodes:
    case what
    of "setAttr": htmlSetAttr(n, a, b)
    of "removeAttr": htmlRemoveAttr(n, a)
    of "addClass", "removeClass", "toggleClass": htmlClassOp(n, what, a)
    of "setText": htmlSetText(n, a)
    of "setHtml": htmlSetHtml(n, a)
    else: htmlDetach(n)

# A new detached element: letters, digits and `-`, starting with a letter (lower-cased).
proc htmlNewElement(tag: string): HtmlNode =
  let t = tag.toLowerAscii()
  var ok = t.len > 0 and t[0] in {'a' .. 'z'}
  for c in t:
    if not (c in {'a' .. 'z', '0' .. '9', '-'}): ok = false
  if not ok: htmlFail("newElement: invalid tag name '" & tag & "'")
  newHtmlNode(hkElement, t)

# A detached copy (parent nil); `deep` copies the whole subtree, otherwise the node keeps no children.
proc htmlClone(n: HtmlNode, deep: bool): HtmlNode =
  result = HtmlNode(kind: n.kind, tag: n.tag, text: n.text, attrs: n.attrs)
  if deep:
    for k in n.kids: htmlAppend(result, htmlClone(k, true))

# The top-level nodes of `src` parsed like parseHtml, detached (parent nil) so that append and friends can take them.
proc htmlParseFragment(src: string): seq[HtmlNode] =
  let d = parseHtmlDoc(src)
  for k in d.kids:
    k.parent = nil
    result.add(k)

# ---- pretty printer ----
proc htmlOpenTag(buf: var string, n: HtmlNode) =
  buf.add('<')
  buf.add(n.tag)
  for a in n.attrs:
    buf.add(' ')
    buf.add(a.name)
    buf.add('=')
    buf.add('"')
    htmlEscAttr(buf, a.value)
    buf.add('"')
  buf.add('>')

# Trimmed, every run of white space reduced to one space.
proc htmlCollapseWs(s: string): string =
  result = ""
  var pending = false
  for c in s:
    if htmlIsSpace(c):
      pending = true
    else:
      if pending and result.len > 0: result.add(' ')
      pending = false
      result.add(c)

# NOTE(design): one node per line, children indented by `step` spaces. Whitespace-only text nodes are dropped, other text is trimmed and its white
# space collapsed (the output is for reading: it is NOT guaranteed to render like the input). An element whose only content is one text node stays
# on one line; void elements and the elements whose white space matters (script style textarea title pre) are written unchanged.
proc htmlPrettyLines(lines: var seq[string], n: HtmlNode, depth, step: int) =
  let pad = repeat(' ', depth * step)
  case n.kind
  of hkDocument:
    for k in n.kids: htmlPrettyLines(lines, k, depth, step)
  of hkText:
    var t = ""
    htmlEscText(t, htmlCollapseWs(n.text))
    if t.len > 0: lines.add(pad & t)
  of hkComment: lines.add(pad & "<!--" & n.text & "-->")
  of hkDoctype: lines.add(pad & "<!" & n.text & ">")
  of hkElement:
    if htmlIsVoid(n.tag) or htmlIsRaw(n.tag) or n.tag == "pre":
      lines.add(pad & htmlOuter(n))
      return
    var openTag = ""
    htmlOpenTag(openTag, n)
    let closeTag = "</" & n.tag & ">"
    var sig: seq[HtmlNode]
    for k in n.kids:
      if k.kind == hkText and htmlCollapseWs(k.text).len == 0: continue
      sig.add(k)
    if sig.len == 0:
      lines.add(pad & openTag & closeTag)
    elif sig.len == 1 and sig[0].kind == hkText:
      var t = ""
      htmlEscText(t, htmlCollapseWs(sig[0].text))
      lines.add(pad & openTag & t & closeTag)
    else:
      lines.add(pad & openTag)
      for k in sig: htmlPrettyLines(lines, k, depth + 1, step)
      lines.add(pad & closeTag)

proc htmlPretty(n: HtmlNode, step: int): string =
  var lines: seq[string]
  htmlPrettyLines(lines, n, 0, step)
  lines.join("\n")
""")

# ----------------------------------------------------------------------------------------------------------------------
# 09: typing
# ----------------------------------------------------------------------------------------------------------------------

p.edit(T, '09: htmlRecvMutable (a mutator receiver must be a var variable)',
r"""proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int): (bool, NType) =
""",
r"""# NOTE(design): the receiver of an HTML mutator (setText, append, remove, ...) must be a `var` variable, or an element / field of one. A call result
# or a property-style accessor (`n.parent`, `n.children[0]`) is NOT a variable: `isMutableLVal` would accept `n.parent` because an HtmlNode is a ref,
# so the dot and index cases are walked here instead.
proc htmlRecvMutable(tc: TypeChecker, e: Expr): bool =
  case e.kind
  of ekIdent: tc.isMutableLVal(e)
  of ekIndex:
    let idxT = tc.checkExpr(e.idxTarget)
    if idxT.isRef and idxT.kind != tkHtml: true
    else: htmlRecvMutable(tc, e.idxTarget)
  of ekDot:
    let dt = tc.checkExpr(e.dotTarget)
    if dt.kind == tkHtml: false
    elif dt.isRef: true
    else: htmlRecvMutable(tc, e.dotTarget)
  else: false

proc checkBuiltinCall(tc: TypeChecker, name: string, args: seq[Expr], line: int): (bool, NType) =
""")

p.edit(T, '09: typing of the round 4 builtins',
r"""  # Reference types
  of "isNil":
""",
r"""  # HTML mutation and building (round 4, section 18). A mutator needs a `var` receiver: `let doc = ...; doc.setText("x")` is a TypeError.
  of "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove":
    if args.len == 0: return (false, nil)
    let mutT0 = argT(0)
    if mutT0.kind != tkHtml and not isHtmlList(mutT0): return (false, nil)
    case name
    of "remove": reqCount(1, 1)
    of "setAttr": reqCount(3, 3)
    else: reqCount(2, 2)
    for mi in 1 ..< args.len:
      if not sameType(argT(mi), tStr):
        cfail("TypeError", "'" & name & "' requires string arguments after the node", line, tc.curFile)
    if not tc.htmlRecvMutable(args[0]):
      cfail("TypeError", "Cannot call '" & name & "' on an immutable " & (if mutT0.kind == tkHtml: "HtmlNode" else: "node list") &
            "; declare with 'var'", line, tc.curFile)
    return (true, tVoid)
  of "append", "prepend", "before", "after", "replaceWith":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(2, 2)
    let insT1 = argT(1)
    if insT1.kind != tkHtml and not isHtmlList(insT1):
      cfail("TypeError", "'" & name & "' requires (node: HtmlNode, what: HtmlNode or seq[HtmlNode])", line, tc.curFile)
    if not tc.htmlRecvMutable(args[0]):
      cfail("TypeError", "Cannot call '" & name & "' on an immutable HtmlNode; declare with 'var'", line, tc.curFile)
    return (true, tVoid)
  of "newElement", "newText", "parseHtmlFragment":
    reqCount(1, 1)
    if not sameType(argT(0), tStr):
      cfail("TypeError", "'" & name & "' requires a string", line, tc.curFile)
    if name == "parseHtmlFragment": return (true, NType(kind: tkSeq, seqElem: tHtml))
    return (true, tHtml)
  of "cloneNode":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(1, 2)
    if args.len == 2 and not sameType(argT(1), tBool):
      cfail("TypeError", "'cloneNode' requires (node: HtmlNode, deep: bool = true)", line, tc.curFile)
    return (true, tHtml)
  of "prettyHtml":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(1, 2)
    if args.len == 2 and not sameType(argT(1), tInt):
      cfail("TypeError", "'prettyHtml' requires (node: HtmlNode, indent: int = 2)", line, tc.curFile)
    return (true, tStr)
  # Reference types
  of "isNil":
""")

# ----------------------------------------------------------------------------------------------------------------------
# 13: VM
# ----------------------------------------------------------------------------------------------------------------------

p.edit(V, '13: evaluation of the round 4 builtins',
r"""    # ---- Reference types ----
    of "isNil":
""",
r"""    # ---- HTML mutation and building (round 4, section 18) ----
    of "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove":
      let mutRecv = av(0)
      if mutRecv.kind != vkHtml and mutRecv.kind != vkSeq: return (false, Val(kind: vkVoid))
      let mutA = (if args.len > 1: av(1).vStr else: "")
      let mutB = (if args.len > 2: av(2).vStr else: "")
      try:
        htmlMutate(name, htmlNodesOf(mutRecv), mutA, mutB)
      except HtmlError as he:
        rfail(he.msg, line, "ValueError")
      return (true, Val(kind: vkVoid))
    of "append", "prepend", "before", "after", "replaceWith":
      let insRecv = av(0)
      if insRecv.kind != vkHtml: return (false, Val(kind: vkVoid))
      let insWhat = av(1)
      if insWhat.kind == vkVoid: rfail(name & ": the node to insert is nil", line, "ValueError")
      try:
        let insNodes = htmlNodesOf(insWhat)
        case name
        of "append": htmlAppendNodes(insRecv.vHtml, insNodes, false, name)
        of "prepend": htmlAppendNodes(insRecv.vHtml, insNodes, true, name)
        of "before": htmlInsertNear(insRecv.vHtml, insNodes, false, name)
        of "after": htmlInsertNear(insRecv.vHtml, insNodes, true, name)
        else: htmlReplaceWith(insRecv.vHtml, insNodes)
      except HtmlError as he:
        rfail(he.msg, line, "ValueError")
      return (true, Val(kind: vkVoid))
    of "newElement", "newText", "parseHtmlFragment":
      let ctorArg = av(0).vStr
      var ctorRes: Val
      try:
        case name
        of "newElement": ctorRes = Val(kind: vkHtml, vHtml: htmlNewElement(ctorArg))
        of "newText": ctorRes = Val(kind: vkHtml, vHtml: newHtmlNode(hkText, "", ctorArg))
        else: ctorRes = htmlSeqVal(htmlParseFragment(ctorArg))
      except HtmlError as he:
        rfail(he.msg, line, "ValueError")
      return (true, ctorRes)
    of "cloneNode":
      let cloneRecv = av(0)
      if cloneRecv.kind != vkHtml: return (false, Val(kind: vkVoid))
      let cloneDeepFlag = (if args.len == 2: av(1).vBool else: true)
      return (true, Val(kind: vkHtml, vHtml: htmlClone(cloneRecv.vHtml, cloneDeepFlag)))
    of "prettyHtml":
      let prettyRecv = av(0)
      if prettyRecv.kind != vkHtml: return (false, Val(kind: vkVoid))
      let prettyStep = (if args.len == 2: av(1).vInt else: 2)
      if prettyStep < 0: rfail("prettyHtml: indent must not be negative, got " & $prettyStep, line, "ValueError")
      return (true, Val(kind: vkStr, vStr: htmlPretty(prettyRecv.vHtml, prettyStep)))
    # ---- Reference types ----
    of "isNil":
""")

# ----------------------------------------------------------------------------------------------------------------------
# 16: builtin names and documentation rows
# ----------------------------------------------------------------------------------------------------------------------

p.edit(R, '16: NashBuiltinFuncs',
r"""    "texts", "attrValues", "filterSel", "notSel", "siblings", "parents", "nextAll", "prevAll", "descendants", "rootNode", "indexInParent",
""",
r"""    "texts", "attrValues", "filterSel", "notSel", "siblings", "parents", "nextAll", "prevAll", "descendants", "rootNode", "indexInParent",
    "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove",
    "append", "prepend", "before", "after", "replaceWith", "newElement", "newText", "cloneNode", "parseHtmlFragment", "prettyHtml",
""")

p.edit(R, '16: BuiltinDocs rows',
r"""  BuiltinDoc(name: "indexInParent", sig: "indexInParent(n: HtmlNode): int", category: "HTML", desc: "0-based position of the element `n` among the ELEMENT children of its parent; -1 for a node that is not an element or has no parent."),
""",
r"""  BuiltinDoc(name: "indexInParent", sig: "indexInParent(n: HtmlNode): int", category: "HTML", desc: "0-based position of the element `n` among the ELEMENT children of its parent; -1 for a node that is not an element or has no parent."),
  BuiltinDoc(name: "setAttr", sig: "setAttr(n: var HtmlNode | var seq[HtmlNode], name: string, value: string)", category: "HTML", desc: "Set the attribute `name` (lower-cased) of an element, or of every element of a list, to `value`: an existing attribute keeps its place, a new one goes last. Needs a `var` receiver. A node that is not an element, or a name that is empty or holds white space, `=`, `<`, `>`, `/` or a quote, raises ValueError."),
  BuiltinDoc(name: "removeAttr", sig: "removeAttr(n: var HtmlNode | var seq[HtmlNode], name: string)", category: "HTML", desc: "Remove the attribute `name` of an element or of every element of a list; nothing happens when it is absent. Needs a `var` receiver."),
  BuiltinDoc(name: "addClass", sig: "addClass(n: var HtmlNode | var seq[HtmlNode], cls: string)", category: "HTML", desc: "Add the class names of `cls` (separated by white space) that the element does not have yet, at the end of its class attribute (created when missing). Needs a `var` receiver."),
  BuiltinDoc(name: "removeClass", sig: "removeClass(n: var HtmlNode | var seq[HtmlNode], cls: string)", category: "HTML", desc: "Remove the class names of `cls`; the class attribute disappears when no class is left. Needs a `var` receiver."),
  BuiltinDoc(name: "toggleClass", sig: "toggleClass(n: var HtmlNode | var seq[HtmlNode], cls: string)", category: "HTML", desc: "Toggle every class name of `cls`: remove it when the element has it, add it otherwise. Needs a `var` receiver."),
  BuiltinDoc(name: "setText", sig: "setText(n: var HtmlNode | var seq[HtmlNode], text: string)", category: "HTML", desc: "Replace the content of an element or document node by ONE text node holding `text` (no child for an empty string); the text is escaped on output, never parsed as HTML. For a text, comment or doctype node it replaces the payload. A void element raises ValueError. Needs a `var` receiver."),
  BuiltinDoc(name: "setHtml", sig: "setHtml(n: var HtmlNode | var seq[HtmlNode], html: string)", category: "HTML", desc: "Replace the content of an element (or document) by the nodes parsed from `html` (the parser of parseHtml); script, style, textarea and title take the string as one text node. A text or comment node and a void element raise ValueError. Needs a `var` receiver."),
  BuiltinDoc(name: "remove", sig: "remove(n: var HtmlNode | var seq[HtmlNode])", category: "HTML", desc: "Take the node (every node of a list) out of its parent; it keeps its content and can be inserted again, a node without parent is left alone. Needs a `var` receiver."),
  BuiltinDoc(name: "append", sig: "append(n: var HtmlNode, what: HtmlNode | seq[HtmlNode])", category: "HTML", desc: "Insert `what` as the LAST child(ren) of the element or document `n`. A node that already has a parent is MOVED. ValueError when `what` is `n` or one of its ancestors, is a document node, or when `n` is a void, text or comment node; a failing call changes nothing. Needs a `var` receiver."),
  BuiltinDoc(name: "prepend", sig: "prepend(n: var HtmlNode, what: HtmlNode | seq[HtmlNode])", category: "HTML", desc: "Insert `what` as the FIRST child(ren) of `n`; same rules as append."),
  BuiltinDoc(name: "before", sig: "before(n: var HtmlNode, what: HtmlNode | seq[HtmlNode])", category: "HTML", desc: "Insert `what` as sibling(s) right before `n` (ValueError when `n` has no parent or `what` is `n` itself); same moving and cycle rules as append."),
  BuiltinDoc(name: "after", sig: "after(n: var HtmlNode, what: HtmlNode | seq[HtmlNode])", category: "HTML", desc: "Insert `what` as sibling(s) right after `n`; same rules as before."),
  BuiltinDoc(name: "replaceWith", sig: "replaceWith(n: var HtmlNode, what: HtmlNode | seq[HtmlNode])", category: "HTML", desc: "Put `what` in the place of `n` in its parent and detach `n` (ValueError when `n` has no parent or `what` is `n` itself); same moving and cycle rules as append."),
  BuiltinDoc(name: "newElement", sig: "newElement(tag: string): HtmlNode", category: "HTML", desc: "A new DETACHED element (no parent, no children). The tag is lower-cased and must be letters, digits and `-`, starting with a letter, else ValueError."),
  BuiltinDoc(name: "newText", sig: "newText(text: string): HtmlNode", category: "HTML", desc: "A new detached text node holding `text` (escaped on output)."),
  BuiltinDoc(name: "cloneNode", sig: "cloneNode(n: HtmlNode, deep: bool = true): HtmlNode", category: "HTML", desc: "A detached copy of `n` (no parent): with `deep` (default) the whole subtree is copied, otherwise only the node and its attributes."),
  BuiltinDoc(name: "parseHtmlFragment", sig: "parseHtmlFragment(html: string): seq[HtmlNode]", category: "HTML", desc: "Parse `html` like parseHtml and return its top-level nodes, DETACHED (parent nil), ready for append, prepend, before, after and replaceWith."),
  BuiltinDoc(name: "prettyHtml", sig: "prettyHtml(n: HtmlNode, indent: int = 2): string", category: "HTML", desc: "Indented HTML for reading: one node per line, children indented by `indent` spaces (negative: ValueError). White-space-only text is dropped, other text trimmed and collapsed; void elements, script, style, textarea, title and pre are written unchanged. It may render differently from the input."),
""")

# ----------------------------------------------------------------------------------------------------------------------
# 19: completion
# ----------------------------------------------------------------------------------------------------------------------

p.edit(K, '19: HtmlMethods + HtmlSeqMethods',
r"""                 "siblings", "parents", "nextAll", "prevAll", "descendants", "rootNode", "indexInParent"]
  # offered after a `seq[HtmlNode]` receiver, in addition to SeqMethods
  HtmlSeqMethods = ["select", "selectFirst", "texts", "attrValues", "filterSel", "notSel",
                    "siblings", "parents", "nextAll", "prevAll", "descendants"]
""",
r"""                 "siblings", "parents", "nextAll", "prevAll", "descendants", "rootNode", "indexInParent",
                 "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove",
                 "append", "prepend", "before", "after", "replaceWith", "cloneNode", "prettyHtml"]
  # offered after a `seq[HtmlNode]` receiver, in addition to SeqMethods
  HtmlSeqMethods = ["select", "selectFirst", "texts", "attrValues", "filterSel", "notSel",
                    "siblings", "parents", "nextAll", "prevAll", "descendants",
                    "setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove"]
""")

# ----------------------------------------------------------------------------------------------------------------------
# ARCHITECTURE.md (R8)
# ----------------------------------------------------------------------------------------------------------------------

p.edit(A, 'revision line',
r"""**Revision 36** (2026-12-01).""",
r"""**Revision 37** (2026-12-01).""")

p.edit(A, 'history entry rev 37',
r"""228 documented rows). If you were given an older revision, ask the maintainer for the latest.""",
r"""228 documented rows);
rev 37 = HTML round 4: DOM mutation and building: `setAttr`, `removeAttr`, `addClass`, `removeClass`, `toggleClass`, `setText`, `setHtml`, `remove` (a node or a `seq[HtmlNode]`), `append`, `prepend`, `before`, `after`, `replaceWith`, `newElement`, `newText`, `cloneNode`, `parseHtmlFragment`, `prettyHtml`; the mutators need a `var` receiver (18), tests n230-n239d. If you were given an older revision, ask the maintainer for the latest.""")

p.edit(A, 'test index',
r"""n210–n218 node lists, traversal helpers, positional and form pseudo-classes (n214–n216 and n218 are error tests).""",
r"""n210–n218 node lists, traversal helpers, positional and form pseudo-classes (n214–n216 and n218 are error tests), n230–n239d DOM mutation, building and prettyHtml (n237 catches the errors, n238–n239d are error tests).""")

p.edit(A, 'work board row',
r"""rounds 1-3 done (rev 36, 164 tests green), rounds 4-5 planned (status: 18.6)""",
r"""rounds 1-3 done (rev 36, 164 tests green), round 4 delivered (rev 37, awaiting a green run), round 5 planned (status: 18.6)""")

p.edit(A, 'decision log rows',
r"""and chaining (`doc.select("ul").select("li:first")`) covers the rest |
""",
r"""and chaining (`doc.select("ul").select("li:first")`) covers the rest |
| The HTML mutators (`setAttr removeAttr addClass removeClass toggleClass setText setHtml remove append prepend before after replaceWith`) need a `var` receiver: a variable declared `var` or an element/field of one (`htmlRecvMutable`, 09); a `let`, a call result and a property-style accessor such as `n.parent` are a TypeError. The node that is INSERTED is not checked | the maintainer wants `let` to mean read-only; `isMutableLVal` alone accepts `n.parent` because an HtmlNode is a ref, so it would let `let n` mutate through an accessor; moving a node out of its old tree is an effect of the insert, not a second mutation to declare. Loop variables are not `var` (7.3): use `for x in mitems(xs)` over a `var` list |
| A node has at most one parent: inserting an attached node MOVES it; inserting a node into itself or a descendant, a document node, or anything into a void/text/comment node is a ValueError (`HtmlError` in 03b), and a failing call changes nothing (all checks run before the first change) | keeps `parent` and `kids` consistent so the iterative engines (03c) never see a cycle; a half-applied multi-node insert would be impossible to reason about |
| `setText` and `newText` store the string as ONE text node (escaped on output); only `setHtml` and `parseHtmlFragment` parse HTML | no injection surprises when a scraped string is written back; the two meanings stay explicit |
""")

p.edit(A, '18.2 mutation decision',
r"""8. `echo node` prints the outer HTML; the REPL shows a short summary (`<HtmlNode a#id.cls (2 children)>`, `htmlSummary` in 03b).
""",
r"""8. `echo node` prints the outer HTML; the REPL shows a short summary (`<HtmlNode a#id.cls (2 children)>`, `htmlSummary` in 03b).
9. **Mutation (round 4): `var` receivers, one parent per node.** The mutators need a `var` receiver: `let doc = ...; doc.setText("x")` is a TypeError, so write
   `var li = doc.selectFirst("li"); li.setText("x")` and loop with `for li in mitems(items)` (a plain loop variable is not a `var`, 7.3). `doc.selectFirst("li").setText("x")`
   and `n.parent.setText("x")` are errors too (a call result and an accessor are not variables). Inserting an attached node MOVES it; a failing call changes nothing.
   `select` results stay snapshots (plain seqs), so removing nodes while looping over one is safe.
""")

p.edit(A, '18.3 round 4 rows',
r"""| `setAttr`, `removeAttr`, `addClass`, `removeClass`, `toggleClass`, `setText`, `setHtml` | mutation (return nothing) | 4 |
| `newElement`, `newText`, `append`, `prepend`, `before`, `after`, `remove`, `replaceWith`, `cloneNode`, `parseHtmlFragment` | tree building | 4 |
| `prettyHtml` | `(n, indent = 2): string` | 4 |
""",
r"""| `setAttr`, `removeAttr` | `(n, name: string, value: string)`, `(n, name: string)` on a `var` node or `var seq[HtmlNode]`; the name is lower-cased and validated, a new attribute goes last | 4 |
| `addClass`, `removeClass`, `toggleClass` | `(n, cls: string)`, `cls` may hold several names; an empty class attribute is removed | 4 |
| `setText`, `setHtml` | `(n, text: string)` (ONE text node, no parsing), `(n, html: string)` (parsed like `parseHtml`); on a `var` node or `var seq[HtmlNode]` | 4 |
| `remove` | `(n)`: detach a node or every node of a `var` list; a parentless node is left alone | 4 |
| `append`, `prepend`, `before`, `after`, `replaceWith` | `(n: var HtmlNode, what: HtmlNode or seq[HtmlNode])`; an attached node is moved; ValueError for a cycle, a document node, a void/text/comment receiver, a parentless `before/after/replaceWith` | 4 |
| `newElement`, `newText`, `parseHtmlFragment` | `(tag: string): HtmlNode`, `(text: string): HtmlNode`, `(html: string): seq[HtmlNode]`; the results are detached | 4 |
| `cloneNode` | `(n, deep: bool = true): HtmlNode`, detached | 4 |
| `prettyHtml` | `(n, indent: int = 2): string` | 4 |
""")

p.edit(A, '18.4 round 4 notes',
r"""### 18.5 Work plan: rounds (one patch + one fresh chat each)
""",
r"""Round 4 implementation notes (`src/03b_html_dom.nim`, `09`, `13`):

* All tree surgery lives in 03b and is pure Nim: `htmlInsertAt` is the only place that inserts (it checks first, then detaches each node from its old place and fixes the index
  for nodes that leave the same parent in front of it), `htmlDetach` is the only place that removes; failures are `HtmlError`, which 13 turns into a ValueError at the call's line.
  `htmlMutate` runs the list-capable mutators: it validates EVERY node before the first one changes.
* Typing (09): `htmlRecvMutable` walks the receiver expression: an identifier must be `var`, an index into a `var` list is fine, a dot on an HtmlNode (an accessor such as `n.parent`) and any
  call are not variables. The node passed as `what` is not checked. The builtins fall through (`(false, nil)`) for any other receiver type so user procs named `remove`/`append`/... keep working.
* `addClass`/`removeClass`/`toggleClass` rewrite the class attribute only when something changed (names joined by one space) and drop it when it ends up empty. `setAttr` keeps the position of an
  existing attribute. `setText` on a text/comment/doctype node replaces its payload (a comment containing `-->` would serialise badly: not checked).
* `prettyHtml` (`htmlPretty`) is for reading: whitespace-only text is dropped, other text trimmed and collapsed, void and raw-text elements and `pre` are written unchanged. It is not a round-trip format.
* `cloneNode` and `htmlPrettyLines` recurse on tree depth like `htmlWrite`; only the selector engine (03c) is iterative.

### 18.5 Work plan: rounds (one patch + one fresh chat each)
""")

p.edit(A, '18.6 status board',
r"""| 4 | `html-4-mutate` | planned | n230– | |""",
r"""| 4 | `html-4-mutate` | delivered (rev 37), awaiting the maintainer's green run | n230–n239d | patch `tools/patch_html4_mutate.py`; next: round 5 (`html-5-polish`) after a green run |""")

# ----------------------------------------------------------------------------------------------------------------------
# tests
# ----------------------------------------------------------------------------------------------------------------------

p.new_file('tests/new/n230_html_attrs_text.nash', 'setAttr / removeAttr / classes / setText / setHtml on a node',
r"""# setAttr / removeAttr / addClass / removeClass / toggleClass / setText / setHtml on one node (a `var` receiver is required)
var doc = parseHtml('<ul id="m"><li class="a b">one</li><li>two</li></ul>')
var ul = doc.selectFirst("ul")
var li1 = doc.select("li")[0]
var li2 = doc.select("li")[1]
li1.setAttr("data-x", "1")
echo outerHtml(li1)
li1.setAttr("DATA-X", "2")
echo li1.attr("data-x")
li1.removeAttr("data-x")
li1.removeAttr("nope")
echo outerHtml(li1)
li1.addClass("c b")
echo li1.attr("class")
li1.removeClass("a")
echo li1.attr("class")
li1.toggleClass("b d")
echo li1.attr("class")
li1.removeClass("c d")
echo li1.hasAttr("class")
li2.addClass("x")
echo outerHtml(li2)
li2.setText("a < b & c")
echo outerHtml(li2)
echo li2.text
ul.setText("")
echo outerHtml(ul)
echo len(children(ul))
echo isNil(li1.parent)
ul.setHtml('<li>x</li><li class="y">y &amp; z</li>')
echo outerHtml(ul)
echo texts(ul.select("li")).join(",")
""")

p.new_file('tests/new/n230_html_attrs_text.expected', 'expected output of n230',
r"""<li class="a b" data-x="1">one</li>
2
<li class="a b">one</li>
a b c
b c
c d
false
<li class="x">two</li>
<li class="x">a &lt; b &amp; c</li>
a < b & c
<ul id="m"></ul>
0
true
<ul id="m"><li>x</li><li class="y">y &amp; z</li></ul>
x,y & z
""")

p.new_file('tests/new/n231_html_list_mutators.nash', 'mutators over a seq[HtmlNode]',
r"""# the attribute / class / text mutators and remove also take a `seq[HtmlNode]` (a `var` list); the list is a snapshot
var doc = parseHtml('<ul><li>a</li><li class="k">b</li><li>c</li></ul>')
var lis = doc.select("li")
lis.addClass("n")
echo doc
lis.toggleClass("k")
echo texts(doc.select("li.k")).join(",")
lis.setAttr("title", "t")
echo attrValues(lis, "title").join("")
lis.removeAttr("title")
echo attrValues(lis, "title").len
lis.setText("z")
echo texts(lis).join(",")
var sel = doc.select("li.k")
sel.remove()
echo doc
echo len(lis)
echo isNil(lis[0].parent)
echo doc.select("li").len
""")

p.new_file('tests/new/n231_html_list_mutators.expected', 'expected output of n231',
r"""<ul><li class="n">a</li><li class="k n">b</li><li class="n">c</li></ul>
a,c
ttt
0
z,z,z
<ul><li class="n">z</li></ul>
3
true
1
""")

p.new_file('tests/new/n232_html_insert_remove.nash', 'append prepend before after replaceWith remove',
r"""# append / prepend / before / after / replaceWith / remove with newElement and newText
var doc = parseHtml('<ul><li>b</li></ul>')
var ul = doc.selectFirst("ul")
var lb = doc.selectFirst("li")
var la = newElement("li")
la.setText("a")
ul.prepend(la)
var lc = newElement("LI")
lc.setText("c")
ul.append(lc)
echo doc
var ld = newElement("li")
ld.setText("d")
lb.after(ld)
echo doc
var le = newElement("li")
le.setText("e")
lb.before(le)
echo doc
var lf = newElement("li")
lf.setText("f")
ld.replaceWith(lf)
echo doc
echo isNil(ld.parent)
le.remove()
le.remove()
echo doc
echo ul.children().len
ul.append(newText("<!>"))
echo doc
echo ul.childNodes().len
""")

p.new_file('tests/new/n232_html_insert_remove.expected', 'expected output of n232',
r"""<ul><li>a</li><li>b</li><li>c</li></ul>
<ul><li>a</li><li>b</li><li>d</li><li>c</li></ul>
<ul><li>a</li><li>e</li><li>b</li><li>d</li><li>c</li></ul>
<ul><li>a</li><li>e</li><li>b</li><li>f</li><li>c</li></ul>
true
<ul><li>a</li><li>b</li><li>f</li><li>c</li></ul>
4
<ul><li>a</li><li>b</li><li>f</li><li>c</li>&lt;!&gt;</ul>
5
""")

p.new_file('tests/new/n233_html_move_fragment.nash', 'moving nodes and parseHtmlFragment',
r"""# a node has one parent: inserting an attached node MOVES it; parseHtmlFragment gives detached nodes
var doc = parseHtml('<div id="a"><p>one</p><p>two</p></div><div id="b"></div>')
var a = doc.selectFirst("#a")
var b = doc.selectFirst("#b")
var p1 = doc.select("p")[0]
b.append(p1)
echo doc
echo p1.parent == b
echo a.children().len
var frag = parseHtmlFragment('<i>x</i>text<b>y</b>')
echo frag.len
echo isNil(frag[0].parent)
b.prepend(frag)
echo doc
echo b.childNodes().len
a.replaceWith(frag)
echo doc
echo outerHtml(a)
echo isNil(a.parent)
""")

p.new_file('tests/new/n233_html_move_fragment.expected', 'expected output of n233',
r"""<div id="a"><p>two</p></div><div id="b"><p>one</p></div>
true
1
3
true
<div id="a"><p>two</p></div><div id="b"><i>x</i>text<b>y</b><p>one</p></div>
4
<i>x</i>text<b>y</b><div id="b"><p>one</p></div>
<div id="a"><p>two</p></div>
true
""")

p.new_file('tests/new/n234_html_clone.nash', 'cloneNode',
r"""# cloneNode: a detached copy, deep by default
var src = parseHtml('<ul class="m"><li>x</li></ul>')
var orig = src.selectFirst("ul")
var copy = orig.cloneNode()
var shallow = cloneNode(orig, deep = false)
echo isNil(copy.parent)
echo copy
echo shallow
copy.setAttr("class", "n")
var li = copy.selectFirst("li")
li.setText("y")
echo orig
echo copy
echo copy == orig
""")

p.new_file('tests/new/n234_html_clone.expected', 'expected output of n234',
r"""true
<ul class="m"><li>x</li></ul>
<ul class="m"></ul>
<ul class="m"><li>x</li></ul>
<ul class="n"><li>y</li></ul>
false
""")

p.new_file('tests/new/n235_html_pretty.nash', 'prettyHtml',
r"""# prettyHtml: one node per line, indented; void, raw text and pre elements are kept as they are
var doc = parseHtml('<!DOCTYPE html><div class="a"><p>Hello   <b>big</b> world</p><ul><li>one</li><li>  two  </li></ul><br><!-- c --><pre>a  b</pre><span></span></div>')
echo prettyHtml(doc)
var ul = doc.selectFirst("ul")
echo prettyHtml(ul, indent = 4)
echo prettyHtml(ul, 0)
""")

p.new_file('tests/new/n235_html_pretty.expected', 'expected output of n235',
r"""<!DOCTYPE html>
<div class="a">
  <p>
    Hello
    <b>big</b>
    world
  </p>
  <ul>
    <li>one</li>
    <li>two</li>
  </ul>
  <br>
  <!-- c -->
  <pre>a  b</pre>
  <span></span>
</div>
<ul>
    <li>one</li>
    <li>two</li>
</ul>
<ul>
<li>one</li>
<li>two</li>
</ul>
""")

p.new_file('tests/new/n236_html_mitems_remove.nash', 'mutating through mitems, snapshot lists',
r"""# a loop variable is not a `var`: mutate through `mitems` of a `var` list; the list is a snapshot, removing from the tree does not shorten it
var doc = parseHtml('<ul><li>a</li><li>b</li><li>c</li></ul>')
var items = doc.select("li")
for li in mitems(items):
  li.addClass("seen")
  if li.text == "b":
    li.remove()
echo doc
echo items.len
echo isNil(items[1].parent)
""")

p.new_file('tests/new/n236_html_mitems_remove.expected', 'expected output of n236',
r"""<ul><li class="seen">a</li><li class="seen">c</li></ul>
3
true
""")

p.new_file('tests/new/n237_html_mutate_errors.nash', 'ValueError cases are catchable and change nothing',
r"""# every failing mutation raises a catchable ValueError and changes nothing
var doc = parseHtml('<div><p>x</p></div>')
var d = doc.selectFirst("div")
var p = doc.selectFirst("p")
try:
  p.append(d)
except e:
  echo e.contains("own descendants")
try:
  d.append(d)
except e:
  echo "self"
echo doc
var br = newElement("br")
try:
  br.append(newElement("i"))
except e:
  echo e.contains("void element")
try:
  d.before(d)
except e:
  echo e.contains("next to itself")
var lone = newElement("p")
try:
  lone.after(newElement("b"))
except e:
  echo e.contains("no parent")
try:
  d.append(doc)
except e:
  echo e.contains("document node")
try:
  d.setAttr("bad name", "x")
except e:
  echo e.contains("invalid attribute name")
var t = newText("x")
try:
  t.setAttr("a", "b")
except e:
  echo e.contains("not an element")
try:
  br.setText("x")
except e:
  echo e.contains("void element")
try:
  t.setHtml("<b>x</b>")
except e:
  echo e.contains("not an element or a document")
try:
  var z = newElement("1x")
except e:
  echo e.contains("invalid tag name")
echo doc
""")

p.new_file('tests/new/n237_html_mutate_errors.expected', 'expected output of n237',
r"""true
self
<div><p>x</p></div>
true
true
true
true
true
true
true
true
true
<div><p>x</p></div>
""")

p.new_file('tests/new/n238_html_err_let_node.nash', 'a let node cannot be mutated',
r"""# expect-error: on an immutable HtmlNode
let doc = parseHtml('<p>x</p>')
doc.setText("y")
""")

p.new_file('tests/new/n239_html_err_let_list.nash', 'a let list cannot be mutated',
r"""# expect-error: on an immutable node list
let lis = parseHtml('<p>x</p>').select("p")
lis.addClass("c")
""")

p.new_file('tests/new/n239b_html_err_call_receiver.nash', 'a call result is not a var',
r"""# expect-error: on an immutable HtmlNode
var doc = parseHtml('<p>x</p>')
doc.selectFirst("p").setText("y")
""")

p.new_file('tests/new/n239c_html_err_property_receiver.nash', 'an accessor result is not a var',
r"""# expect-error: on an immutable HtmlNode
var doc = parseHtml('<div><p>x</p></div>')
var p = doc.selectFirst("p")
p.parent.setText("y")
""")

p.new_file('tests/new/n239d_html_err_pretty_negative.nash', 'negative indent is an error',
r"""# expect-error: indent must not be negative
var doc = parseHtml('<p>x</p>')
echo prettyHtml(doc, -1)
""")


p.run()
