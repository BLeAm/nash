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
  # HTML 4 named entities plus `apos`, sorted by name in byte order (the lookup is a binary search; the `static` block checks the order)
  htmlEntityNames = [
    "AElig", "Aacute", "Acirc", "Agrave", "Alpha", "Aring", "Atilde", "Auml", "Beta",
    "Ccedil", "Chi", "Dagger", "Delta", "ETH", "Eacute", "Ecirc", "Egrave", "Epsilon",
    "Eta", "Euml", "Gamma", "Iacute", "Icirc", "Igrave", "Iota", "Iuml", "Kappa",
    "Lambda", "Mu", "Ntilde", "Nu", "OElig", "Oacute", "Ocirc", "Ograve", "Omega",
    "Omicron", "Oslash", "Otilde", "Ouml", "Phi", "Pi", "Prime", "Psi", "Rho",
    "Scaron", "Sigma", "THORN", "Tau", "Theta", "Uacute", "Ucirc", "Ugrave", "Upsilon",
    "Uuml", "Xi", "Yacute", "Yuml", "Zeta", "aacute", "acirc", "acute", "aelig",
    "agrave", "alefsym", "alpha", "amp", "and", "ang", "apos", "aring", "asymp",
    "atilde", "auml", "bdquo", "beta", "brvbar", "bull", "cap", "ccedil", "cedil",
    "cent", "chi", "circ", "clubs", "cong", "copy", "crarr", "cup", "curren", "dArr",
    "dagger", "darr", "deg", "delta", "diams", "divide", "eacute", "ecirc", "egrave",
    "empty", "emsp", "ensp", "epsilon", "equiv", "eta", "eth", "euml", "euro", "exist",
    "fnof", "forall", "frac12", "frac14", "frac34", "frasl", "gamma", "ge", "gt",
    "hArr", "harr", "hearts", "hellip", "iacute", "icirc", "iexcl", "igrave", "image",
    "infin", "int", "iota", "iquest", "isin", "iuml", "kappa", "lArr", "lambda",
    "lang", "laquo", "larr", "lceil", "ldquo", "le", "lfloor", "lowast", "loz", "lrm",
    "lsaquo", "lsquo", "lt", "macr", "mdash", "micro", "middot", "minus", "mu",
    "nabla", "nbsp", "ndash", "ne", "ni", "not", "notin", "nsub", "ntilde", "nu",
    "oacute", "ocirc", "oelig", "ograve", "oline", "omega", "omicron", "oplus", "or",
    "ordf", "ordm", "oslash", "otilde", "otimes", "ouml", "para", "part", "permil",
    "perp", "phi", "pi", "piv", "plusmn", "pound", "prime", "prod", "prop", "psi",
    "quot", "rArr", "radic", "rang", "raquo", "rarr", "rceil", "rdquo", "real", "reg",
    "rfloor", "rho", "rlm", "rsaquo", "rsquo", "sbquo", "scaron", "sdot", "sect",
    "shy", "sigma", "sigmaf", "sim", "spades", "sub", "sube", "sum", "sup", "sup1",
    "sup2", "sup3", "supe", "szlig", "tau", "there4", "theta", "thetasym", "thinsp",
    "thorn", "tilde", "times", "trade", "uArr", "uacute", "uarr", "ucirc", "ugrave",
    "uml", "upsih", "upsilon", "uuml", "weierp", "xi", "yacute", "yen", "yuml", "zeta",
    "zwj", "zwnj"]
  htmlEntityCodes = [
    198, 193, 194, 192, 913, 197, 195, 196, 914, 199, 935, 8225, 916, 208, 201, 202,
    200, 917, 919, 203, 915, 205, 206, 204, 921, 207, 922, 923, 924, 209, 925, 338,
    211, 212, 210, 937, 927, 216, 213, 214, 934, 928, 8243, 936, 929, 352, 931, 222,
    932, 920, 218, 219, 217, 933, 220, 926, 221, 376, 918, 225, 226, 180, 230, 224,
    8501, 945, 38, 8743, 8736, 39, 229, 8776, 227, 228, 8222, 946, 166, 8226, 8745,
    231, 184, 162, 967, 710, 9827, 8773, 169, 8629, 8746, 164, 8659, 8224, 8595, 176,
    948, 9830, 247, 233, 234, 232, 8709, 8195, 8194, 949, 8801, 951, 240, 235, 8364,
    8707, 402, 8704, 189, 188, 190, 8260, 947, 8805, 62, 8660, 8596, 9829, 8230, 237,
    238, 161, 236, 8465, 8734, 8747, 953, 191, 8712, 239, 954, 8656, 955, 9001, 171,
    8592, 8968, 8220, 8804, 8970, 8727, 9674, 8206, 8249, 8216, 60, 175, 8212, 181,
    183, 8722, 956, 8711, 160, 8211, 8800, 8715, 172, 8713, 8836, 241, 957, 243, 244,
    339, 242, 8254, 969, 959, 8853, 8744, 170, 186, 248, 245, 8855, 246, 182, 8706,
    8240, 8869, 966, 960, 982, 177, 163, 8242, 8719, 8733, 968, 34, 8658, 8730, 9002,
    187, 8594, 8969, 8221, 8476, 174, 8971, 961, 8207, 8250, 8217, 8218, 353, 8901,
    167, 173, 963, 962, 8764, 9824, 8834, 8838, 8721, 8835, 185, 178, 179, 8839, 223,
    964, 8756, 952, 977, 8201, 254, 732, 215, 8482, 8657, 250, 8593, 251, 249, 168,
    978, 965, 252, 8472, 958, 253, 165, 255, 950, 8205, 8204]

static:
  doAssert htmlEntityNames.len == htmlEntityCodes.len
  for i in 1 ..< htmlEntityNames.len:
    doAssert htmlEntityNames[i - 1] < htmlEntityNames[i]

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

# Code point of the named entity `nm` (case-sensitive, without `&` and `;`), or 0 when it is not in the table.
proc htmlEntityCode(nm: string): int =
  var lo = 0
  var hi = htmlEntityNames.high
  while lo <= hi:
    let mid = (lo + hi) div 2
    let c = cmp(htmlEntityNames[mid], nm)
    if c == 0: return htmlEntityCodes[mid]
    if c < 0: lo = mid + 1
    else: hi = mid - 1
  0

# Decodes `&amp;`-style named entities (the HTML 4 table, each needs its `;`), `&#65;` and `&#x41;`; anything else stays as written.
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
        let ecode = htmlEntityCode(s[j ..< k])
        if ecode > 0:
          htmlAppendUtf8(result, ecode)
          i = k + 1
          consumed = true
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

# NOTE(design): no allocation here (no lower-cased copy of `name`): the selector engine calls it for every element it tests. Stored names are lower-case.
proc htmlAttrIdx(n: HtmlNode, name: string): int =
  for i in 0 ..< n.attrs.len:
    if n.attrs[i].name == name or cmpIgnoreCase(n.attrs[i].name, name) == 0: return i
  -1

proc htmlClasses(n: HtmlNode): seq[string] =
  let i = htmlAttrIdx(n, "class")
  if i < 0: return @[]
  n.attrs[i].value.splitWhitespace()

# NOTE(design): scans the class attribute in place (`htmlClasses` would allocate a seq for every `.class` test of a selector).
proc htmlHasClass(n: HtmlNode, cls: string): bool =
  let ci = htmlAttrIdx(n, "class")
  if ci < 0 or cls.len == 0: return false
  let total = n.attrs[ci].value.len
  var p = 0
  while p < total:
    while p < total and n.attrs[ci].value[p] in Whitespace: inc p
    let s = p
    while p < total and not (n.attrs[ci].value[p] in Whitespace): inc p
    if p - s == cls.len and n.attrs[ci].value.continuesWith(cls, s): return true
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

# ---- tables (round 5, section 18) ----
# The `tr` elements that belong to table `t`, in document order: directly below it or inside thead/tbody/tfoot (or any other wrapper);
# the rows of a nested table are not included (a row's own children are never searched).
proc htmlTableRowNodes(t: HtmlNode, rows: var seq[HtmlNode]) =
  for k in t.kids:
    if k.kind != hkElement: continue
    if k.tag == "tr": rows.add(k)
    elif k.tag != "table": htmlTableRowNodes(k, rows)

# Value of a colspan/rowspan attribute: leading digits, at least 1 (0 and garbage count as 1), at most 1000.
proc htmlSpanOf(c: HtmlNode, name: string): int =
  let i = htmlAttrIdx(c, name)
  if i < 0: return 1
  var v = 0
  var seen = false
  for ch in c.attrs[i].value.strip():
    if ch >= '0' and ch <= '9' and v < 100000:
      v = v * 10 + (ord(ch) - ord('0'))
      seen = true
    else:
      break
  if not seen or v < 1: return 1
  min(v, 1000)

# NOTE(design): reads ONE <table>: a row is a `tr`, a cell a `td`/`th` child of it, its text `text` with white space collapsed. With `spans` a cell with
# colspan/rowspan puts its text at every grid position it covers (like pandas.read_html; a cell that lands on a position already covered by a
# rowspan of an earlier row wins and the older one is dropped there); without it every cell element gives exactly one entry.
# `carry` holds the cells of earlier rows that still reach into the next ones: `last` is the row that used it last.
proc htmlTableRows(t: HtmlNode, spans: bool): seq[seq[string]] =
  var trs: seq[HtmlNode]
  htmlTableRowNodes(t, trs)
  var carry: seq[tuple[col, left, last: int, text: string]]
  var total = 0
  for r in 0 ..< trs.len:
    var cells: seq[HtmlNode]
    for k in trs[r].kids:
      if k.kind == hkElement and (k.tag == "td" or k.tag == "th"): cells.add(k)
    var row: seq[string]
    if not spans:
      for c in cells: row.add(htmlCollapseWs(htmlTextOf(c)))
      result.add(row)
      continue
    var ci = 0
    while true:
      var again = true
      while again:
        again = false
        for q in 0 ..< carry.len:
          if carry[q].left > 0 and carry[q].col == row.len:
            row.add(carry[q].text)
            dec carry[q].left
            carry[q].last = r
            again = true
            break
      if ci >= cells.len: break
      let txt = htmlCollapseWs(htmlTextOf(cells[ci]))
      let cs = htmlSpanOf(cells[ci], "colspan")
      let rs = htmlSpanOf(cells[ci], "rowspan")
      inc ci
      for _ in 0 ..< cs:
        if rs > 1: carry.add((col: row.len, left: rs - 1, last: r, text: txt))
        row.add(txt)
    var rest = true
    while rest:
      rest = false
      var best = -1
      for q in 0 ..< carry.len:
        if carry[q].left > 0 and carry[q].col >= row.len and (best < 0 or carry[q].col < carry[best].col): best = q
      if best >= 0:
        while row.len < carry[best].col: row.add("")
        row.add(carry[best].text)
        dec carry[best].left
        carry[best].last = r
        rest = true
    var live: seq[tuple[col, left, last: int, text: string]]
    for q in 0 ..< carry.len:
      var e = carry[q]
      if e.left > 0 and e.last != r: dec e.left
      if e.left > 0: live.add(e)
    carry = live
    total += row.len
    if total > 2000000:
      htmlFail("fromHtmlTable: the table is too large (more than 2000000 cells after expanding colspan/rowspan)")
    result.add(row)
