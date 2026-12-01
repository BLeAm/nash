# ==============================================================================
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
