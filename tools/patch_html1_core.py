#!/usr/bin/env python3
"""
HTML round 1: HtmlNode type, DOM + lenient parser (03b), accessors (parseHtml, loadHtml, tag, attr, text, outerHtml, children, parent, ...)
Run from the repository root:  python3 tools/patch_html1_core.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch('html-1-dom',
          title='HTML round 1: HtmlNode type, DOM + lenient parser (03b), accessors (parseHtml, loadHtml, tag, attr, text, outerHtml, children, parent, ...)',
          requires=['docs-html-plan'])

# base: ARCHITECTURE.md rev 28 sources (master, rev 30 (after claude-native-times and docs-html-plan))

p.new_file('src/03b_html_dom.nim', 'DOM nodes, lenient HTML parser, serialiser',
r"""# ==============================================================================
# 3b. HTML DOM + lenient HTML parser (pure Nim: no dependency on the Nash types)
# ==============================================================================
# NOTE(design): `HtmlNode` is a reference object (a DOM node with a parent link, like Nim's XmlNode). Nash wraps it in
# `Val(kind: vkHtml)`; the nil node is `Val(kind: vkVoid)` like every other `ref`. Parent <-> kids cycles rely on ORC (Nim 2 default).
# NOTE(design): the parser never fails. It builds a tree from any input (unclosed tags, stray end tags, bad attributes) with a few
# HTML5-like rules but it does NOT synthesise <html>/<head>/<body>/<tbody> and does not re-parent misnested formatting elements.

type
  HtmlKind = enum
    hkDocument, hkElement, hkText, hkComment, hkDoctype

  HtmlNode = ref HtmlNodeObj
  HtmlNodeObj = object
    kind: HtmlKind
    tag: string                                  # lower-case element name; "" for the other kinds
    text: string                                 # payload of text (entities decoded), comment and doctype nodes
    attrs: seq[tuple[name, value: string]]       # names lower-case, in source order, first duplicate wins
    kids: seq[HtmlNode]
    parent: HtmlNode

const
  htmlVoidTags = ["area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
                  "source", "track", "wbr"]
  htmlRawTags = ["script", "style", "textarea", "title"]
  htmlEntityNames = ["amp", "lt", "gt", "quot", "apos", "nbsp", "copy", "reg", "trade", "hellip",
                     "mdash", "ndash", "lsquo", "rsquo", "ldquo", "rdquo", "laquo", "raquo", "bull", "middot",
                     "times", "divide", "euro", "pound", "yen", "cent", "sect", "deg", "plusmn", "para",
                     "larr", "rarr", "uarr", "darr", "hearts"]
  htmlEntityCodes = [38, 60, 62, 34, 39, 160, 169, 174, 8482, 8230,
                     8212, 8211, 8216, 8217, 8220, 8221, 171, 187, 8226, 183,
                     215, 247, 8364, 163, 165, 162, 167, 176, 177, 182,
                     8592, 8594, 8593, 8595, 9829]

static:
  doAssert htmlEntityNames.len == htmlEntityCodes.len

proc newHtmlNode(kind: HtmlKind, tag = "", text = ""): HtmlNode =
  HtmlNode(kind: kind, tag: tag, text: text)

proc htmlAppend(parent, child: HtmlNode) =
  child.parent = parent
  parent.kids.add(child)

proc htmlIsSpace(c: char): bool {.inline.} =
  c in {' ', '\t', '\n', '\r', '\f'}

proc htmlAppendUtf8(buf: var string, cp: int) =
  if cp < 0x80:
    buf.add(char(cp))
  elif cp < 0x800:
    buf.add(char(0xC0 or (cp shr 6)))
    buf.add(char(0x80 or (cp and 0x3F)))
  elif cp < 0x10000:
    buf.add(char(0xE0 or (cp shr 12)))
    buf.add(char(0x80 or ((cp shr 6) and 0x3F)))
    buf.add(char(0x80 or (cp and 0x3F)))
  else:
    buf.add(char(0xF0 or (cp shr 18)))
    buf.add(char(0x80 or ((cp shr 12) and 0x3F)))
    buf.add(char(0x80 or ((cp shr 6) and 0x3F)))
    buf.add(char(0x80 or (cp and 0x3F)))

# Decodes `&amp;`-style named entities (a small table), `&#65;` and `&#x41;`; anything else stays as written.
proc htmlDecode(s: string): string =
  if s.find('&') < 0: return s
  result = newStringOfCap(s.len)
  var i = 0
  while i < s.len:
    if s[i] != '&':
      result.add(s[i])
      inc i
      continue
    var consumed = false
    let j = i + 1
    if j < s.len and s[j] == '#':
      var k = j + 1
      var hex = false
      if k < s.len and (s[k] == 'x' or s[k] == 'X'):
        hex = true
        inc k
      let digitsStart = k
      var cp = 0
      while k < s.len and cp < 0x110000:
        let d = s[k]
        if d >= '0' and d <= '9': cp = cp * (if hex: 16 else: 10) + (ord(d) - ord('0'))
        elif hex and d >= 'a' and d <= 'f': cp = cp * 16 + (ord(d) - ord('a') + 10)
        elif hex and d >= 'A' and d <= 'F': cp = cp * 16 + (ord(d) - ord('A') + 10)
        else: break
        inc k
      if k > digitsStart and cp > 0 and cp < 0x110000:
        htmlAppendUtf8(result, cp)
        if k < s.len and s[k] == ';': inc k
        i = k
        consumed = true
    else:
      var k = j
      while k < s.len and k - j < 10 and (s[k] in {'a'..'z'} or s[k] in {'A'..'Z'} or s[k] in {'0'..'9'}): inc k
      if k > j and k < s.len and s[k] == ';':
        let nm = s[j ..< k]
        for q in 0 ..< htmlEntityNames.len:
          if htmlEntityNames[q] == nm:
            htmlAppendUtf8(result, htmlEntityCodes[q])
            i = k + 1
            consumed = true
            break
    if not consumed:
      result.add('&')
      inc i

proc htmlIsVoid(tag: string): bool =
  for t in htmlVoidTags:
    if t == tag: return true
  false

proc htmlIsRaw(tag: string): bool =
  for t in htmlRawTags:
    if t == tag: return true
  false

# Pops the open elements that the start tag `tag` closes implicitly (`<li>` closes an open `<li>`, `<td>` an open `<td>`, ...).
# Scans down the stack until a closer is found (everything above it is closed too) or a barrier is met.
proc htmlPopTo(stack: var seq[HtmlNode], closers, barriers: openArray[string]) =
  var i = stack.high
  while i > 0:
    let t = stack[i].tag
    for c in closers:
      if c == t:
        stack.setLen(i)
        return
    for b in barriers:
      if b == t: return
    dec i

proc htmlImpliedClose(stack: var seq[HtmlNode], tag: string) =
  case tag
  of "li": htmlPopTo(stack, ["li"], ["ul", "ol"])
  of "dt", "dd": htmlPopTo(stack, ["dt", "dd"], ["dl"])
  of "tr": htmlPopTo(stack, ["tr"], ["table"])
  of "td", "th": htmlPopTo(stack, ["td", "th"], ["tr", "table"])
  of "thead", "tbody", "tfoot": htmlPopTo(stack, ["thead", "tbody", "tfoot"], ["table"])
  of "option": htmlPopTo(stack, ["option"], ["select", "datalist"])
  of "optgroup": htmlPopTo(stack, ["optgroup", "option"], ["select"])
  of "address", "article", "aside", "blockquote", "div", "dl", "fieldset", "figure", "footer", "form",
     "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "main", "nav", "ol", "p", "pre", "section", "table", "ul":
    # only an immediately open <p> is closed (the full HTML5 "button scope" rule is not implemented)
    if stack.len > 1 and stack[stack.high].tag == "p": stack.setLen(stack.high)
  else: discard

# Index of the first `</tag` (case-insensitive) at or after `from`, or -1.
proc htmlFindRawEnd(src, tag: string, start: int): int =
  var j = start
  while j < src.len:
    let p = src.find('<', j)
    if p < 0 or p + 1 >= src.len: return -1
    if src[p + 1] == '/' and p + 2 + tag.len <= src.len:
      var same = true
      for q in 0 ..< tag.len:
        if toLowerAscii(src[p + 2 + q]) != tag[q]:
          same = false
          break
      if same: return p
    j = p + 1
  -1

proc parseHtmlDoc(src: string): HtmlNode =
  result = newHtmlNode(hkDocument)
  var stack: seq[HtmlNode] = @[result]
  let n = src.len
  var i = 0
  var textStart = 0

  template flushText(upTo: int) =
    if upTo > textStart:
      htmlAppend(stack[stack.high], newHtmlNode(hkText, "", htmlDecode(src[textStart ..< upTo])))
    textStart = upTo

  while i < n:
    let ltPos = src.find('<', i)
    if ltPos < 0 or ltPos + 1 >= n:
      i = n
      break
    i = ltPos
    let c1 = src[i + 1]
    if c1 == '!' and src.continuesWith("<!--", i):
      flushText(i)
      let e = src.find("-->", i + 4)
      let stop = if e < 0: n else: e
      htmlAppend(stack[stack.high], newHtmlNode(hkComment, "", src[i + 4 ..< stop]))
      i = (if e < 0: n else: e + 3)
      textStart = i
    elif c1 == '!' or c1 == '?':
      flushText(i)
      let e = src.find('>', i + 2)
      let stop = if e < 0: n else: e
      let body = src[i + 2 ..< stop]
      if c1 == '!' and body.len >= 7 and body[0 ..< 7].toLowerAscii() == "doctype":
        htmlAppend(stack[stack.high], newHtmlNode(hkDoctype, "", body.strip()))
      else:
        htmlAppend(stack[stack.high], newHtmlNode(hkComment, "", body))
      i = (if e < 0: n else: e + 1)
      textStart = i
    elif c1 == '/':
      if i + 2 < n and ((src[i + 2] >= 'a' and src[i + 2] <= 'z') or (src[i + 2] >= 'A' and src[i + 2] <= 'Z')):
        flushText(i)
        var j = i + 2
        while j < n and not htmlIsSpace(src[j]) and src[j] != '>' and src[j] != '/': inc j
        let name = src[i + 2 ..< j].toLowerAscii()
        let e = src.find('>', j)
        i = (if e < 0: n else: e + 1)
        textStart = i
        var k = stack.high
        while k > 0 and stack[k].tag != name: dec k
        if k > 0: stack.setLen(k)        # an end tag without an open element is ignored
      else:
        inc i
    elif (c1 >= 'a' and c1 <= 'z') or (c1 >= 'A' and c1 <= 'Z'):
      flushText(i)
      var j = i + 1
      while j < n and not htmlIsSpace(src[j]) and src[j] != '>' and src[j] != '/': inc j
      let tagName = src[i + 1 ..< j].toLowerAscii()
      var attrs: seq[tuple[name, value: string]]
      var selfClose = false
      while j < n:
        while j < n and htmlIsSpace(src[j]): inc j
        if j >= n: break
        if src[j] == '>':
          inc j
          break
        if src[j] == '/':
          if j + 1 < n and src[j + 1] == '>':
            selfClose = true
            j += 2
            break
          inc j
          continue
        let nameStart = j
        while j < n and not htmlIsSpace(src[j]) and src[j] != '=' and src[j] != '>' and src[j] != '/': inc j
        if j == nameStart:
          inc j                          # a stray '=': skip it
          continue
        let an = src[nameStart ..< j].toLowerAscii()
        while j < n and htmlIsSpace(src[j]): inc j
        var av = ""
        if j < n and src[j] == '=':
          inc j
          while j < n and htmlIsSpace(src[j]): inc j
          if j < n and (src[j] == '"' or src[j] == '\''):
            let q = src[j]
            inc j
            let vs = j
            while j < n and src[j] != q: inc j
            av = htmlDecode(src[vs ..< j])
            if j < n: inc j
          else:
            let vs = j
            while j < n and not htmlIsSpace(src[j]) and src[j] != '>': inc j
            av = htmlDecode(src[vs ..< j])
        var dup = false
        for a in attrs:
          if a.name == an:
            dup = true
            break
        if not dup: attrs.add((name: an, value: av))
      i = j
      textStart = i
      htmlImpliedClose(stack, tagName)
      let el = newHtmlNode(hkElement, tagName)
      el.attrs = attrs
      htmlAppend(stack[stack.high], el)
      if selfClose or htmlIsVoid(tagName):
        discard
      elif htmlIsRaw(tagName):
        let e = htmlFindRawEnd(src, tagName, i)
        let stop = if e < 0: n else: e
        if stop > i:
          let raw = src[i ..< stop]
          htmlAppend(el, newHtmlNode(hkText, "", (if tagName == "script" or tagName == "style": raw else: htmlDecode(raw))))
        if e < 0:
          i = n
        else:
          let gtPos = src.find('>', e)
          i = (if gtPos < 0: n else: gtPos + 1)
        textStart = i
      else:
        stack.add(el)
    else:
      inc i
  flushText(n)

# ---- serialisation and text ----
proc htmlEscText(buf: var string, s: string) =
  for c in s:
    case c
    of '&': buf.add("&amp;")
    of '<': buf.add("&lt;")
    of '>': buf.add("&gt;")
    else: buf.add(c)

proc htmlEscAttr(buf: var string, s: string) =
  for c in s:
    case c
    of '&': buf.add("&amp;")
    of '"': buf.add("&quot;")
    else: buf.add(c)

proc htmlWrite(buf: var string, n: HtmlNode) =
  case n.kind
  of hkDocument:
    for k in n.kids: htmlWrite(buf, k)
  of hkText:
    if not n.parent.isNil and n.parent.kind == hkElement and (n.parent.tag == "script" or n.parent.tag == "style"):
      buf.add(n.text)
    else:
      htmlEscText(buf, n.text)
  of hkComment:
    buf.add("<!--")
    buf.add(n.text)
    buf.add("-->")
  of hkDoctype:
    buf.add("<!")
    buf.add(n.text)
    buf.add(">")
  of hkElement:
    buf.add('<')
    buf.add(n.tag)
    for a in n.attrs:
      buf.add(' ')
      buf.add(a.name)
      buf.add("=\"")
      htmlEscAttr(buf, a.value)
      buf.add('"')
    buf.add('>')
    if not htmlIsVoid(n.tag):
      for k in n.kids: htmlWrite(buf, k)
      buf.add("</")
      buf.add(n.tag)
      buf.add('>')

proc htmlOuter(n: HtmlNode): string =
  result = ""
  htmlWrite(result, n)

proc htmlInner(n: HtmlNode): string =
  result = ""
  for k in n.kids: htmlWrite(result, k)

proc htmlCollectText(buf: var string, n: HtmlNode) =
  case n.kind
  of hkText: buf.add(n.text)
  of hkElement, hkDocument:
    for k in n.kids: htmlCollectText(buf, k)
  else: discard

# jQuery `.text()`: the text of all descendant text nodes; a text/comment/doctype node gives its own payload.
proc htmlTextOf(n: HtmlNode): string =
  if n.kind in {hkText, hkComment, hkDoctype}: return n.text
  result = ""
  htmlCollectText(result, n)

proc htmlAttrIdx(n: HtmlNode, name: string): int =
  let ln = name.toLowerAscii()
  for i in 0 ..< n.attrs.len:
    if n.attrs[i].name == ln: return i
  -1

proc htmlClasses(n: HtmlNode): seq[string] =
  let i = htmlAttrIdx(n, "class")
  if i < 0: return @[]
  n.attrs[i].value.splitWhitespace()

proc htmlHasClass(n: HtmlNode, cls: string): bool =
  for c in htmlClasses(n):
    if c == cls: return true
  false

proc htmlElementKids(n: HtmlNode): seq[HtmlNode] =
  for k in n.kids:
    if k.kind == hkElement: result.add(k)

# The next (step = 1) or previous (step = -1) sibling that is an element, or nil.
proc htmlSibling(n: HtmlNode, step: int): HtmlNode =
  if n.parent.isNil: return nil
  let sibs = n.parent.kids
  var idx = -1
  for i in 0 ..< sibs.len:
    if sibs[i] == n:
      idx = i
      break
  if idx < 0: return nil
  var j = idx + step
  while j >= 0 and j < sibs.len:
    if sibs[j].kind == hkElement: return sibs[j]
    j += step
  nil

proc htmlKindName(n: HtmlNode): string =
  case n.kind
  of hkDocument: "document"
  of hkElement: "element"
  of hkText: "text"
  of hkComment: "comment"
  of hkDoctype: "doctype"

# Short description for the REPL: `<HtmlNode a#id.cls (2 children)>`.
proc htmlSummary(n: HtmlNode): string =
  case n.kind
  of hkDocument: "<HtmlNode document (" & $n.kids.len & " children)>"
  of hkElement:
    var s = "<HtmlNode " & n.tag
    let ii = htmlAttrIdx(n, "id")
    if ii >= 0 and n.attrs[ii].value.len > 0: s.add("#" & n.attrs[ii].value)
    for c in htmlClasses(n): s.add("." & c)
    s.add(" (" & $n.kids.len & " children)>")
    s
  of hkText:
    var t = n.text
    if t.len > 40: t = t[0 ..< 40] & "..."
    "<HtmlNode text \"" & t & "\">"
  of hkComment: "<HtmlNode comment>"
  of hkDoctype: "<HtmlNode doctype>"
""")

p.edit('nash.nim', 'include the DOM file before 04',
r"""include "src/03_process_handles.nim"
""",
r"""include "src/03_process_handles.nim"
include "src/03b_html_dom.nim"
""")

p.edit('src/04_types_ast.nim', 'TypeKind: tkHtml (appended last)',
r"""tkProc, tkRegex, tkProcess, tkNil
""",
r"""tkProc, tkRegex, tkProcess, tkNil, tkHtml
""")

p.edit('src/04_types_ast.nim', 'NType variant: tkHtml has no payload',
r"""of tkAny, tkVoid, tkInt, tkFloat, tkBool, tkStr, tkJson, tkRegex, tkProcess, tkNil:
      discard""",
r"""of tkAny, tkVoid, tkInt, tkFloat, tkBool, tkStr, tkJson, tkRegex, tkProcess, tkNil, tkHtml:
      discard""")

p.edit('src/04_types_ast.nim', 'ValKind: vkHtml (last, so releaseFrame still clears it)',
r"""vkProc, vkRegex, vkProcess
""",
r"""vkProc, vkRegex, vkProcess, vkHtml
""")

p.edit('src/04_types_ast.nim', 'Val: vHtml field',
r"""    of vkProcess: vHandle: ProcHandle
""",
r"""    of vkProcess: vHandle: ProcHandle
    of vkHtml: vHtml: HtmlNode
""")

p.edit('src/04_types_ast.nim', 'tHtml type constant (a ref: nil allowed)',
r"""  tProcess = NType(kind: tkProcess)
""",
r"""  tProcess = NType(kind: tkProcess)
  tHtml = NType(kind: tkHtml, isRef: true)   # a reference: `n == nil`, `isNil(n)` work; nil is Val(vkVoid)
""")

p.edit('src/04_types_ast.nim', 'type name for messages',
r"""  of tkProcess: result = "Process"
""",
r"""  of tkProcess: result = "Process"
  of tkHtml: result = "HtmlNode"
""")

p.edit('src/04_types_ast.nim', 'no "ref " prefix for HtmlNode',
r"""  if t.isRef: result = "ref " & result
""",
r"""  if t.isRef and t.kind != tkHtml: result = "ref " & result
""")

p.edit('src/05_values_json.nim', 'Val equality: identity',
r"""  of vkProcess: system.`==`(cast[pointer](a.vHandle), cast[pointer](b.vHandle))
""",
r"""  of vkProcess: system.`==`(cast[pointer](a.vHandle), cast[pointer](b.vHandle))
  of vkHtml: system.`==`(cast[pointer](a.vHtml), cast[pointer](b.vHtml))
""")

p.edit('src/05_values_json.nim', 'defaultVal',
r"""  of tkProcess: Val(kind: vkProcess, vHandle: nil)
""",
r"""  of tkProcess: Val(kind: vkProcess, vHandle: nil)
  of tkHtml: Val(kind: vkVoid)
""")

p.edit('src/05_values_json.nim', 'valToStr: outer HTML',
r"""  of vkProcess: (if v.vHandle.isNil: "<process>" else: "<process " & v.vHandle.cmd & ">")
""",
r"""  of vkProcess: (if v.vHandle.isNil: "<process>" else: "<process " & v.vHandle.cmd & ">")
  of vkHtml: htmlOuter(v.vHtml)
""")

p.edit('src/05_values_json.nim', 'JSON writer',
r"""  of vkProcess: buf.add("\"<process>\"")
""",
r"""  of vkProcess: buf.add("\"<process>\"")
  of vkHtml: writeEscapedJsonStr(buf, htmlOuter(v.vHtml))
""")

p.edit('src/05_values_json.nim', 'JSON node',
r"""  of vkProcess:
    result = newJString("<process>")
""",
r"""  of vkProcess:
    result = newJString("<process>")
  of vkHtml:
    result = newJString(htmlOuter(v.vHtml))
""")

p.edit('src/08_typechecker_core.nim', 'register the type name',
r"""  result.types["Process"] = tProcess
""",
r"""  result.types["Process"] = tProcess
  result.types["HtmlNode"] = tHtml
""")

p.edit('src/08_typechecker_core.nim', 'sameType: tkHtml',
r"""tkJson, tkRegex, tkProcess, tkNil: true""",
r"""tkJson, tkRegex, tkProcess, tkNil, tkHtml: true""")

p.edit('src/06_lexer.nim', 'type name list',
r""""Regex", "Process", "seq", "Table", "ref",""",
r""""Regex", "Process", "HtmlNode", "seq", "Table", "ref",""")

p.edit('src/24_repl_loop.nim', 'builtin type names in the REPL',
r""""JsonNode", "Regex", "Process", "Rune", "DateTime", "Duration",""",
r""""JsonNode", "Regex", "Process", "HtmlNode", "Rune", "DateTime", "Duration",""")

p.edit('src/16_runner_docs.nim', 'NashBuiltinTypes',
r""""JsonNode", "Regex", "Process", "HashSet", "OrderedSet", "set", "Rune",
""",
r""""JsonNode", "Regex", "Process", "HashSet", "OrderedSet", "set", "Rune", "HtmlNode",
""")

p.edit('src/16_runner_docs.nim', 'NashBuiltinFuncs',
r""""isTitle", "isWhiteSpace", "isCombining", "validateUtf8",
""",
r""""isTitle", "isWhiteSpace", "isCombining", "validateUtf8",
    "parseHtml", "loadHtml", "tag", "nodeKind", "attr", "hasAttr", "attrs", "classes", "hasClass", "text", "innerHtml", "outerHtml", "children", "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText",
""")

p.edit('src/16_runner_docs.nim', 'BuiltinDocs rows',
r"""  BuiltinDoc(name: "isNil", """,
r"""  BuiltinDoc(name: "parseHtml", sig: "parseHtml(s: string): HtmlNode", category: "HTML", desc: "Parse HTML text into a document node. Never fails: unclosed tags, stray end tags and bad attributes are tolerated."),
  BuiltinDoc(name: "loadHtml", sig: "loadHtml(path: string): HtmlNode", category: "HTML", desc: "Read an HTML file and parse it (see parseHtml)."),
  BuiltinDoc(name: "tag", sig: "tag(n: HtmlNode): string", category: "HTML", desc: "Lower-case element name; empty string for text, comment, doctype and document nodes."),
  BuiltinDoc(name: "nodeKind", sig: "nodeKind(n: HtmlNode): string", category: "HTML", desc: "One of \"document\", \"element\", \"text\", \"comment\", \"doctype\"."),
  BuiltinDoc(name: "attr", sig: "attr(n: HtmlNode, name: string, fallback: string = \"\"): string", category: "HTML", desc: "Attribute value (name is case-insensitive); `fallback` when the attribute is missing."),
  BuiltinDoc(name: "hasAttr", sig: "hasAttr(n: HtmlNode, name: string): bool", category: "HTML", desc: "True when the element has the attribute (also for valueless attributes such as `hidden`)."),
  BuiltinDoc(name: "attrs", sig: "attrs(n: HtmlNode): Table[string, string]", category: "HTML", desc: "Copy of all attributes in source order (names lower-case)."),
  BuiltinDoc(name: "classes", sig: "classes(n: HtmlNode): seq[string]", category: "HTML", desc: "The whitespace-separated tokens of the class attribute."),
  BuiltinDoc(name: "hasClass", sig: "hasClass(n: HtmlNode, cls: string): bool", category: "HTML", desc: "True when the class attribute contains the token `cls`."),
  BuiltinDoc(name: "text", sig: "text(n: HtmlNode): string", category: "HTML", desc: "Text of all descendant text nodes (like jQuery .text()); a text or comment node gives its own content."),
  BuiltinDoc(name: "innerHtml", sig: "innerHtml(n: HtmlNode): string", category: "HTML", desc: "HTML of the children of `n`."),
  BuiltinDoc(name: "outerHtml", sig: "outerHtml(n: HtmlNode): string", category: "HTML", desc: "HTML of `n` itself (also what echo and $ print). Text and attribute values are re-escaped."),
  BuiltinDoc(name: "children", sig: "children(n: HtmlNode): seq[HtmlNode]", category: "HTML", desc: "Child ELEMENTS of `n` in document order."),
  BuiltinDoc(name: "childNodes", sig: "childNodes(n: HtmlNode): seq[HtmlNode]", category: "HTML", desc: "All child nodes of `n` (elements, text, comments)."),
  BuiltinDoc(name: "parent", sig: "parent(n: HtmlNode): HtmlNode", category: "HTML", desc: "Parent node, nil for the document node or a detached node."),
  BuiltinDoc(name: "nextSibling", sig: "nextSibling(n: HtmlNode): HtmlNode", category: "HTML", desc: "Next sibling ELEMENT, or nil."),
  BuiltinDoc(name: "prevSibling", sig: "prevSibling(n: HtmlNode): HtmlNode", category: "HTML", desc: "Previous sibling ELEMENT, or nil."),
  BuiltinDoc(name: "isElement", sig: "isElement(n: HtmlNode): bool", category: "HTML", desc: "True for element nodes."),
  BuiltinDoc(name: "isText", sig: "isText(n: HtmlNode): bool", category: "HTML", desc: "True for text nodes."),
  BuiltinDoc(name: "isNil", """)

p.edit('src/10_typechecker_expr.nim', 'loadHtml reads a file: impure',
r""""writeStdin", "closeStdin", "kill", "terminate", "close"]""",
r""""writeStdin", "closeStdin", "kill", "terminate", "close", "loadHtml"]""")

p.edit('src/09_typechecker_builtins.nim', 'typing of the HTML builtins',
r"""  # Reference types
  of "isNil":
""",
r"""  # HTML DOM (HtmlNode, see 03b / ARCHITECTURE.md section 18)
  of "parseHtml", "loadHtml":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires a string", line, tc.curFile)
    return (true, tHtml)
  of "tag", "nodeKind", "attr", "hasAttr", "attrs", "classes", "hasClass", "text", "innerHtml", "outerHtml",
     "children", "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    case name
    of "attr":
      reqCount(2, 3)
      if not sameType(argT(1), tStr) or (args.len == 3 and not sameType(argT(2), tStr)):
        cfail("TypeError", "'attr' requires (node: HtmlNode, name: string, fallback: string = \"\")", line, tc.curFile)
      return (true, tStr)
    of "hasAttr", "hasClass":
      reqCount(2, 2)
      if not sameType(argT(1), tStr): cfail("TypeError", "'" & name & "' requires a string", line, tc.curFile)
      return (true, tBool)
    of "attrs":
      reqCount(1, 1)
      return (true, NType(kind: tkTable, tabKey: tStr, tabVal: tStr))
    of "classes":
      reqCount(1, 1)
      return (true, NType(kind: tkSeq, seqElem: tStr))
    of "children", "childNodes":
      reqCount(1, 1)
      return (true, NType(kind: tkSeq, seqElem: tHtml))
    of "parent", "nextSibling", "prevSibling":
      reqCount(1, 1)
      return (true, tHtml)
    of "isElement", "isText":
      reqCount(1, 1)
      return (true, tBool)
    else:
      reqCount(1, 1)
      return (true, tStr)
  # Reference types
  of "isNil":
""")

p.edit('src/13_vm_builtins.nim', 'helper htmlVal',
r"""# ---- unicode helpers (std/unicode is imported qualified: `from std/unicode import nil`) ----
""",
r"""# The nil node is Val(vkVoid), like every other nil `ref`.
proc htmlVal(n: HtmlNode): Val {.inline.} =
  if n.isNil: Val(kind: vkVoid) else: Val(kind: vkHtml, vHtml: n)

# ---- unicode helpers (std/unicode is imported qualified: `from std/unicode import nil`) ----
""")

p.edit('src/13_vm_builtins.nim', 'runtime of the HTML builtins',
r"""    # ---- Reference types ----
    of "isNil":
""",
r"""    # ---- HTML DOM (HtmlNode, 03b) ----
    of "parseHtml":
      return (true, Val(kind: vkHtml, vHtml: parseHtmlDoc(av(0).vStr)))
    of "loadHtml":
      return (true, Val(kind: vkHtml, vHtml: parseHtmlDoc(readFile(av(0).vStr))))
    of "tag", "nodeKind", "attr", "hasAttr", "attrs", "classes", "hasClass", "text", "innerHtml", "outerHtml",
       "children", "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText":
      let hv = av(0)
      if hv.kind != vkHtml: return (false, Val(kind: vkVoid))
      let hn = hv.vHtml
      case name
      of "tag": return (true, Val(kind: vkStr, vStr: hn.tag))
      of "nodeKind": return (true, Val(kind: vkStr, vStr: htmlKindName(hn)))
      of "attr":
        let ai = htmlAttrIdx(hn, av(1).vStr)
        if ai >= 0: return (true, Val(kind: vkStr, vStr: hn.attrs[ai].value))
        return (true, Val(kind: vkStr, vStr: (if args.len == 3: av(2).vStr else: "")))
      of "hasAttr": return (true, Val(kind: vkBool, vBool: htmlAttrIdx(hn, av(1).vStr) >= 0))
      of "attrs":
        var atab = initOrderedTable[Val, Val]()
        for a in hn.attrs:
          atab[Val(kind: vkStr, vStr: a.name)] = Val(kind: vkStr, vStr: a.value)
        return (true, Val(kind: vkTable, vTab: TabRef(data: atab)))
      of "classes":
        var cl: seq[Val]
        for c in htmlClasses(hn): cl.add(Val(kind: vkStr, vStr: c))
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: cl)))
      of "hasClass": return (true, Val(kind: vkBool, vBool: htmlHasClass(hn, av(1).vStr)))
      of "text": return (true, Val(kind: vkStr, vStr: htmlTextOf(hn)))
      of "innerHtml": return (true, Val(kind: vkStr, vStr: htmlInner(hn)))
      of "outerHtml": return (true, Val(kind: vkStr, vStr: htmlOuter(hn)))
      of "children", "childNodes":
        var kidVals: seq[Val]
        for k in hn.kids:
          if name == "childNodes" or k.kind == hkElement: kidVals.add(Val(kind: vkHtml, vHtml: k))
        return (true, Val(kind: vkSeq, vSeq: SeqRef(data: kidVals)))
      of "parent": return (true, htmlVal(hn.parent))
      of "nextSibling": return (true, htmlVal(htmlSibling(hn, 1)))
      of "prevSibling": return (true, htmlVal(htmlSibling(hn, -1)))
      of "isElement": return (true, Val(kind: vkBool, vBool: hn.kind == hkElement))
      of "isText": return (true, Val(kind: vkBool, vBool: hn.kind == hkText))
      else: return (false, Val(kind: vkVoid))
    # ---- Reference types ----
    of "isNil":
""")

p.edit('src/17_repl_highlight.nim', 'REPL colouring of a node',
r"""    else: CMagenta & "<process " & v.vHandle.cmd & ">" & CReset
""",
r"""    else: CMagenta & "<process " & v.vHandle.cmd & ">" & CReset
  of vkHtml:
    CMagenta & htmlSummary(v.vHtml) & CReset
""")

p.edit('src/19_completion.nim', 'HtmlMethods list',
r""""readStdoutAll", "readStderrAll", "writeStdin", "closeStdin", "kill", "terminate", "close"]
""",
r""""readStdoutAll", "readStderrAll", "writeStdin", "closeStdin", "kill", "terminate", "close"]
  HtmlMethods = ["tag", "nodeKind", "attr", "hasAttr", "attrs", "classes", "hasClass", "text", "innerHtml", "outerHtml",
                 "children", "childNodes", "parent", "nextSibling", "prevSibling", "isElement", "isText"]
""")

p.edit('src/19_completion.nim', 'methods of tkHtml',
r"""  of tkProcess: result = @ProcHandleMethods
""",
r"""  of tkProcess: result = @ProcHandleMethods
  of tkHtml: result = @HtmlMethods
""")

p.edit('ARCHITECTURE.md', 'revision header',
r"""**Revision 30** (2026-12-01).""",
r"""**Revision 31** (2026-12-01).""")

p.edit('ARCHITECTURE.md', 'history entry',
r"""rev 30 = docs only: roadmap of the HTML parser / `HtmlNode` / CSS selector work (18).""",
r"""rev 30 = docs only: roadmap of the HTML parser / `HtmlNode` / CSS selector work (18);
rev 31 = HTML round 1: `HtmlNode` type, DOM + lenient parser (03b), accessors (2, 9, 18), tests n180-n184.""")

p.edit('ARCHITECTURE.md', 'repo layout',
r"""src/03_process_handles.nim    # background processes / pipes           (not reviewed in detail)
""",
r"""src/03_process_handles.nim    # background processes / pipes           (not reviewed in detail)
src/03b_html_dom.nim          # HtmlNode DOM + lenient HTML parser + serialiser (pure Nim, section 18)
""")

p.edit('ARCHITECTURE.md', 'test index',
r"""n170–n176 date/time (n174–n175 are error tests, n176 reads the clock).""",
r"""n170–n176 date/time (n174–n175 are error tests, n176 reads the clock), n180–n184 `HtmlNode`/`parseHtml` and accessors (n182 is an error test).""")

p.edit('ARCHITECTURE.md', 'status board row',
r"""| 1 | `html-1-dom` | planned | n180–n184 | |""",
r"""| 1 | `html-1-dom` | delivered (rev 31), waiting for the maintainer's build + test report | n180–n184 | needs `python3 tools/check_sync.py`; `interfaces.txt` must be regenerated (new file 03b, new builtins) |""")

p.edit('ARCHITECTURE.md', 'work board row state',
r"""| planned (rounds and status: 18.6) |""",
r"""| round 1 delivered, rounds 2-5 planned (status: 18.6) |""")

p.new_file('tests/new/n180_html_basic.nash', 'test n180_html_basic',
r"""let doc = parseHtml('<div id="a" class="x y">Hello <b>World</b>!</div><p>one<p>two')
echo doc.children.len
let d = doc.children[0]
echo d.tag
echo d.attr("id")
echo d.attr("href", "none")
echo d.hasAttr("class")
echo d.classes.join(",")
echo d.hasClass("y")
echo d.hasClass("z")
echo d.text
echo d.innerHtml
echo d.outerHtml
echo doc.children[2].text
echo doc.children[1].nextSibling.text
echo isNil(d.parent)
echo isNil(doc.parent)
echo d.parent == doc
echo doc.nodeKind
echo d.nodeKind
echo d.childNodes.len
echo d.childNodes[0].nodeKind
echo d.childNodes[0].text
echo d.children[0].isElement()
echo d.childNodes[0].isText()
""")

p.new_file('tests/new/n180_html_basic.expected', 'expected output of n180_html_basic',
r"""3
div
a
none
true
x,y
true
false
Hello World!
Hello <b>World</b>!
<div id="a" class="x y">Hello <b>World</b>!</div>
two
two
false
true
true
document
element
3
text
Hello 
true
true
""")

p.new_file('tests/new/n181_html_entities.nash', 'test n181_html_entities',
r"""let d = parseHtml('<p>a &amp; b &lt; c &#65;&#x42; &copy; &unknown;<br>x<img src=a.png alt="q&quot;r"></p><script>if (a<b && c) {}</script>')
echo d.children[0].text
echo d.children[0].outerHtml
echo d.children[1].tag
echo d.children[1].text
echo d.children[1].outerHtml
""")

p.new_file('tests/new/n181_html_entities.expected', 'expected output of n181_html_entities',
r"""a & b < c AB © &unknown;x
<p>a &amp; b &lt; c AB © &amp;unknown;<br>x<img src="a.png" alt="q&quot;r"></p>
script
if (a<b && c) {}
<script>if (a<b && c) {}</script>
""")

p.new_file('tests/new/n182_html_error.nash', 'test n182_html_error',
r"""# expect-error: 'parseHtml' requires a string
let d = parseHtml(5)
""")

p.new_file('tests/new/n183_html_implied_close.nash', 'test n183_html_implied_close',
r"""let d = parseHtml('<ul><li>a<li>b<ul><li>c</ul><li>d</ul><table><tr><td>1<td>2<tr><td>3</table>')
let ul = d.children[0]
echo ul.children.len
echo ul.children[1].children.len
echo ul.children[1].text
let t = d.children[1]
echo t.children.len
echo t.children[0].children.len
echo t.children[1].text
""")

p.new_file('tests/new/n183_html_implied_close.expected', 'expected output of n183_html_implied_close',
r"""3
1
bc
2
2
3
""")

p.new_file('tests/new/n184_html_misc.nash', 'test n184_html_misc',
r"""let d = parseHtml('<!DOCTYPE html><!-- hi --><DIV ID=main Data-X="1" hidden>t</span></DIV><br/>after')
echo d.childNodes.len
echo d.childNodes[0].nodeKind
echo d.childNodes[1].nodeKind
let c = d.childNodes[1]
echo c.text.len
let v = d.children[0]
echo v.tag
echo v.attr("id")
echo v.attr("data-x")
echo v.hasAttr("hidden")
echo v.attr("hidden") == ""
echo v.text
echo d.children[1].tag
echo d.childNodes[4].text
echo d.outerHtml
""")

p.new_file('tests/new/n184_html_misc.expected', 'expected output of n184_html_misc',
r"""5
doctype
comment
4
div
main
1
true
true
t
br
after
<!DOCTYPE html><!-- hi --><div id="main" data-x="1" hidden="">t</div><br>after
""")

p.run()
