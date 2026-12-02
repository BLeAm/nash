#!/usr/bin/env python3
"""
Round 5 of section 18: html-5-polish (docs, speed, completeness) + `loadHtml` from a URL + `fromHtmlTable` + `htmlToJson`.

Run from the repository root:   python3 tools/patch_html5_polish.py --dry-run   then without the flag.
Then:  nim c ... (build),  python3 tools/check_sync.py,  python3 run_tests.py --nash <binary>

Touches: 03b, 03c, 09, 13, 16, 19, 22, tools/check_sync.py, interfaces.txt, ARCHITECTURE.md, tests/new/n250-n256.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("html-5-polish",
          title="HTML round 5: entity table, selector speed, loadHtml(url), fromHtmlTable, htmlToJson, manual, sync check",
          requires=[])

# base commit seen by the author: ef9ec51 (branch dev-htmlparser, source pack header), ARCHITECTURE.md revision 38

p.edit('src/03b_html_dom.nim', 'entity table: the complete HTML 4 set, sorted',
r"""  htmlEntityNames = ["amp", "lt", "gt", "quot", "apos", "nbsp", "copy", "reg", "trade", "hellip",
                     "mdash", "ndash", "lsquo", "rsquo", "ldquo", "rdquo", "laquo", "raquo", "bull", "middot",
                     "times", "divide", "euro", "pound", "yen", "cent", "sect", "deg", "plusmn", "para",
                     "larr", "rarr", "uarr", "darr", "hearts"]
  htmlEntityCodes = [38, 60, 62, 34, 39, 160, 169, 174, 8482, 8230,
                     8212, 8211, 8216, 8217, 8220, 8221, 171, 187, 8226, 183,
                     215, 247, 8364, 163, 165, 162, 167, 176, 177, 182,
                     8592, 8594, 8593, 8595, 9829]

static:
  doAssert htmlEntityNames.len == htmlEntityCodes.len
""",
r"""  # HTML 4 named entities plus `apos`, sorted by name in byte order (the lookup is a binary search; the `static` block checks the order)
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
""")

p.edit('src/03b_html_dom.nim', 'entity lookup by binary search',
r"""# Decodes `&amp;`-style named entities (a small table), `&#65;` and `&#x41;`; anything else stays as written.
proc htmlDecode(s: string): string =
""",
r"""# Code point of the named entity `nm` (case-sensitive, without `&` and `;`), or 0 when it is not in the table.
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
""")

p.edit('src/03b_html_dom.nim', 'htmlDecode uses the lookup',
r"""        let nm = s[j ..< k]
        for q in 0 ..< htmlEntityNames.len:
          if htmlEntityNames[q] == nm:
            htmlAppendUtf8(result, htmlEntityCodes[q])
            i = k + 1
            consumed = true
            break
""",
r"""        let ecode = htmlEntityCode(s[j ..< k])
        if ecode > 0:
          htmlAppendUtf8(result, ecode)
          i = k + 1
          consumed = true
""")

p.edit('src/03b_html_dom.nim', 'htmlAttrIdx without allocation',
r"""proc htmlAttrIdx(n: HtmlNode, name: string): int =
  let ln = name.toLowerAscii()
  for i in 0 ..< n.attrs.len:
    if n.attrs[i].name == ln: return i
  -1
""",
r"""# NOTE(design): no allocation here (no lower-cased copy of `name`): the selector engine calls it for every element it tests. Stored names are lower-case.
proc htmlAttrIdx(n: HtmlNode, name: string): int =
  for i in 0 ..< n.attrs.len:
    if n.attrs[i].name == name or cmpIgnoreCase(n.attrs[i].name, name) == 0: return i
  -1
""")

p.edit('src/03b_html_dom.nim', 'htmlHasClass without allocation',
r"""proc htmlHasClass(n: HtmlNode, cls: string): bool =
  for c in htmlClasses(n):
    if c == cls: return true
  false
""",
r"""# NOTE(design): scans the class attribute in place (`htmlClasses` would allocate a seq for every `.class` test of a selector).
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
""")

p.edit('src/03b_html_dom.nim', 'table reader (fromHtmlTable engine)',
r"""proc htmlPretty(n: HtmlNode, step: int): string =
  var lines: seq[string]
  htmlPrettyLines(lines, n, 0, step)
  lines.join("\n")
""",
r"""proc htmlPretty(n: HtmlNode, step: int): string =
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
""")

p.edit('src/03c_css_select.nim', 'per-query sibling index cache; cssIndexIn uses it',
r"""# ---- matcher ----
# Index of `n` in the kids of its parent, -1 for a detached node.
proc cssIndexIn(n: HtmlNode): int =
  if n.parent.isNil: return -1
  for i in 0 ..< n.parent.kids.len:
    if n.parent.kids[i] == n: return i
  -1
""",
r"""# ---- matcher ----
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
""")

p.edit('src/03c_css_select.nim', 'cssPosition uses the cache',
r"""proc cssPosition(el: HtmlNode, ofType, fromEnd: bool): int =
  if el.parent.isNil: return 1
  let par = el.parent
  var pos = 0
""",
r"""proc cssPosition(el: HtmlNode, ofType, fromEnd: bool): int =
  if el.parent.isNil: return 1
  let par = el.parent
  if cssPosDepth > 0 and par.kids.len > cssPosMinKids:
    let info = cssPosOf(par)
    let at = info.idx.getOrDefault(cssNodeId(el), -1)
    if at >= 0:
      if ofType: return (if fromEnd: info.tposEnd[at] else: info.tpos[at])
      return (if fromEnd: info.posEnd[at] else: info.pos[at])
  var pos = 0
""")

p.edit('src/03c_css_select.nim', 'cssPickFrom: raw proc',
r"""proc cssPickFrom(cands: seq[HtmlNode], sel: CssSel): seq[HtmlNode] =
""",
r"""proc cssPickFromRaw(cands: seq[HtmlNode], sel: CssSel): seq[HtmlNode] =
""")

p.edit('src/03c_css_select.nim', 'cssPickFrom: wrapper that opens the index cache',
r"""# filterSel (`keepMatches`) / notSel: the nodes of `xs`, in list order, that `sel` selects / does not select. Only elements can match, so
""",
r"""proc cssPickFrom(cands: seq[HtmlNode], sel: CssSel): seq[HtmlNode] =
  cssQueryBegin()
  try:
    result = cssPickFromRaw(cands, sel)
  finally:
    cssQueryEnd()

# filterSel (`keepMatches`) / notSel: the nodes of `xs`, in list order, that `sel` selects / does not select. Only elements can match, so
""")

p.edit('src/03c_css_select.nim', 'cssSelectAll: raw proc',
r"""proc cssSelectAll(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
""",
r"""proc cssSelectAllRaw(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
""")

p.edit('src/03c_css_select.nim', 'cssSelectAll: wrapper that opens the index cache',
r"""# NOTE(design): with a positional pseudo the "list" is the node alone:""",
r"""proc cssSelectAll(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
  cssQueryBegin()
  try:
    result = cssSelectAllRaw(root, sel, firstOnly)
  finally:
    cssQueryEnd()

# NOTE(design): with a positional pseudo the "list" is the node alone:""")

p.edit('src/09_typechecker_builtins.nim', 'loadHtml takes an optional timeout',
r"""  of "parseHtml", "loadHtml":
    reqCount(1, 1)
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires a string", line, tc.curFile)
    return (true, tHtml)
""",
r"""  of "parseHtml", "loadHtml":
    reqCount(1, (if name == "loadHtml": 2 else: 1))
    if not sameType(argT(0), tStr): cfail("TypeError", "'" & name & "' requires a string", line, tc.curFile)
    if args.len == 2 and not sameType(argT(1), tInt):
      cfail("TypeError", "'loadHtml' requires (path: string, timeout: int = 30)", line, tc.curFile)
    return (true, tHtml)
""")

p.edit('src/09_typechecker_builtins.nim', 'typing of fromHtmlTable and htmlToJson',
r"""      cfail("TypeError", "'prettyHtml' requires (node: HtmlNode, indent: int = 2)", line, tc.curFile)
    return (true, tStr)
  # Reference types
""",
r"""      cfail("TypeError", "'prettyHtml' requires (node: HtmlNode, indent: int = 2)", line, tc.curFile)
    return (true, tStr)
  # HTML tables and JSON export (round 5, section 18)
  of "fromHtmlTable":
    if args.len == 0 or argT(0).kind != tkHtml: return (false, nil)
    reqCount(1, 2)
    if args.len == 2 and not sameType(argT(1), tBool):
      cfail("TypeError", "'fromHtmlTable' requires (table: HtmlNode, expandSpans: bool = true)", line, tc.curFile)
    return (true, NType(kind: tkSeq, seqElem: NType(kind: tkSeq, seqElem: tStr)))
  of "htmlToJson":
    if args.len == 0: return (false, nil)
    let jsonT0 = argT(0)
    if jsonT0.kind != tkHtml and not isHtmlList(jsonT0): return (false, nil)
    reqCount(1, 1)
    return (true, tJson)
  # Reference types
""")

p.edit('src/13_vm_builtins.nim', 'htmlToJson helper and URL fetch helper',
r"""# ---- unicode helpers (std/unicode is imported qualified: `from std/unicode import nil`) ----
""",
r"""# `htmlToJson`: a node as JsonNode: {"type": "element", "tag", "attrs": {name: value}, "children": [...]}, {"type": "text" | "comment" | "doctype", "text"},
# {"type": "document", "children": [...]}. Recurses on tree depth like `htmlWrite`.
proc htmlJsonOf(n: HtmlNode): JsonNode =
  result = newJObject()
  result["type"] = newJString(htmlKindName(n))
  case n.kind
  of hkText, hkComment, hkDoctype:
    result["text"] = newJString(n.text)
  of hkElement, hkDocument:
    if n.kind == hkElement:
      result["tag"] = newJString(n.tag)
      let attrObj = newJObject()
      for a in n.attrs: attrObj[a.name] = newJString(a.value)
      result["attrs"] = attrObj
    let kidArr = newJArray()
    for k in n.kids: kidArr.add(htmlJsonOf(k))
    result["children"] = kidArr

var htmlFetchCount = 0

# `loadHtml("http://...")`: the page is fetched by `curl` into a temporary file, so curl's own messages (it is silent except for errors) never mix
# with the page and the body is binary safe.
# NOTE(design): Nash has no HTTP client. Only http and https are accepted, also for redirects (`--proto`), the URL comes after `--` so it can never be an
# option, and the size is capped at 50 MB.
proc htmlFetchUrl(url: string, timeout: int, line: int): string =
  if timeout < 1 or timeout > 3600:
    rfail("loadHtml: timeout must be between 1 and 3600 seconds, got " & $timeout, line, "ValueError")
  if findExe("curl").len == 0:
    rfail("loadHtml: curl was not found on PATH (it is needed to load a URL)", line, "IOError")
  inc htmlFetchCount
  let tmpPath = getTempDir() / ("nash_html_" & $getCurrentProcessId() & "_" & $htmlFetchCount & ".tmp")
  let cmd = "curl -sS -f -L --max-redirs 10 --max-filesize 52428800 --proto '=http,https' --proto-redir '=http,https' --max-time " & $timeout &
            " -A 'Mozilla/5.0 (compatible; nash)' -o " & quoteShell(tmpPath) & " -- " & quoteShell(url)
  let (curlOut, curlCode) = runShellBoth(cmd)
  if curlCode != 0:
    if fileExists(tmpPath): removeFile(tmpPath)
    rfail("loadHtml: curl failed (exit " & $curlCode & "): " & curlOut.strip(), line, "IOError")
  try:
    result = readFile(tmpPath)
  finally:
    if fileExists(tmpPath): removeFile(tmpPath)

# ---- unicode helpers (std/unicode is imported qualified: `from std/unicode import nil`) ----
""")

p.edit('src/13_vm_builtins.nim', 'loadHtml: URL or file',
r"""    of "loadHtml":
      return (true, Val(kind: vkHtml, vHtml: parseHtmlDoc(readFile(av(0).vStr))))
""",
r"""    of "loadHtml":
      let loadSrc = av(0).vStr
      let loadTimeout = (if args.len == 2: av(1).vInt else: 30)
      if loadSrc.startsWith("http://") or loadSrc.startsWith("https://"):
        return (true, Val(kind: vkHtml, vHtml: parseHtmlDoc(htmlFetchUrl(loadSrc, loadTimeout, line))))
      return (true, Val(kind: vkHtml, vHtml: parseHtmlDoc(readFile(loadSrc))))
""")

p.edit('src/13_vm_builtins.nim', 'runtime of fromHtmlTable and htmlToJson',
r"""      return (true, Val(kind: vkStr, vStr: htmlPretty(prettyRecv.vHtml, prettyStep)))
    # ---- Reference types ----
""",
r"""      return (true, Val(kind: vkStr, vStr: htmlPretty(prettyRecv.vHtml, prettyStep)))
    of "fromHtmlTable":
      let tblRecv = av(0)
      if tblRecv.kind != vkHtml: return (false, Val(kind: vkVoid))
      let tblSpans = (if args.len == 2: av(1).vBool else: true)
      let tblNode = tblRecv.vHtml
      if tblNode.kind != hkElement or tblNode.tag != "table":
        rfail("fromHtmlTable: expected a <table> element, got " & htmlSummary(tblNode), line, "ValueError")
      var tblRows: seq[Val]
      try:
        for row in htmlTableRows(tblNode, tblSpans):
          var cellVals: seq[Val]
          for c in row: cellVals.add(Val(kind: vkStr, vStr: c))
          tblRows.add(Val(kind: vkSeq, vSeq: SeqRef(data: cellVals)))
      except HtmlError as he:
        rfail(he.msg, line, "ValueError")
      return (true, Val(kind: vkSeq, vSeq: SeqRef(data: tblRows)))
    of "htmlToJson":
      let jsonRecv = av(0)
      if jsonRecv.kind == vkHtml:
        return (true, Val(kind: vkJson, vJson: htmlJsonOf(jsonRecv.vHtml)))
      if jsonRecv.kind != vkSeq: return (false, Val(kind: vkVoid))
      let jsonList = newJArray()
      for x in htmlNodesOf(jsonRecv): jsonList.add(htmlJsonOf(x))
      return (true, Val(kind: vkJson, vJson: jsonList))
    # ---- Reference types ----
""")

p.edit('src/16_runner_docs.nim', 'NashBuiltinFuncs: new HTML builtins',
r""""cloneNode", "parseHtmlFragment", "prettyHtml",
""",
r""""cloneNode", "parseHtmlFragment", "prettyHtml", "fromHtmlTable", "htmlToJson",
""")

p.edit('src/16_runner_docs.nim', 'loadHtml row',
r"""  BuiltinDoc(name: "loadHtml", sig: "loadHtml(path: string): HtmlNode", category: "HTML", desc: "Read an HTML file and parse it (see parseHtml)."),
""",
r"""  BuiltinDoc(name: "loadHtml", sig: "loadHtml(path: string, timeout: int = 30): HtmlNode", category: "HTML", desc: "Read an HTML file and parse it (see parseHtml). A path that starts with http:// or https:// is fetched with `curl` instead (redirects followed, at most `timeout` seconds, 50 MB, only http/https): a failed download is an IOError, a timeout outside 1..3600 a ValueError. curl must be on PATH."),
""")

p.edit('src/16_runner_docs.nim', 'BuiltinDocs rows for fromHtmlTable and htmlToJson',
r"""  BuiltinDoc(name: "isNil", sig: "isNil(r: ref T): bool", category: "Ref",""",
r"""  BuiltinDoc(name: "fromHtmlTable", sig: "fromHtmlTable(n: HtmlNode, expandSpans: bool = true): seq[seq[string]]", category: "HTML", desc: "Read a <table> element as rows of cell texts (text of each td/th, white space collapsed): the rows are its tr elements (also inside thead/tbody/tfoot; a nested table is part of its cell, not of the rows), header cells are ordinary cells of the first row. With expandSpans (default) a cell with colspan/rowspan fills every position it covers, like pandas.read_html; with false every cell gives exactly one entry. Any other node is a ValueError."),
  BuiltinDoc(name: "htmlToJson", sig: "htmlToJson(n: HtmlNode | seq[HtmlNode]): JsonNode", category: "HTML", desc: "The tree below `n` as JSON: an element is {\"type\": \"element\", \"tag\", \"attrs\": {name: value}, \"children\": [...]}, text, comment and doctype nodes are {\"type\", \"text\"}, a document is {\"type\": \"document\", \"children\"}. A list gives a JSON array."),
  BuiltinDoc(name: "isNil", sig: "isNil(r: ref T): bool", category: "Ref",""")

p.edit('src/19_completion.nim', 'HtmlMethods: new builtins',
r""""append", "prepend", "before", "after", "replaceWith", "cloneNode", "prettyHtml"]
  # offered after a `seq[HtmlNode]` receiver, in addition to SeqMethods""",
r""""append", "prepend", "before", "after", "replaceWith", "cloneNode", "prettyHtml", "fromHtmlTable", "htmlToJson"]
  # offered after a `seq[HtmlNode]` receiver, in addition to SeqMethods""")

p.edit('src/19_completion.nim', 'HtmlSeqMethods: htmlToJson',
r""""setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove"]

proc methodsForType""",
r""""setAttr", "removeAttr", "addClass", "removeClass", "toggleClass", "setText", "setHtml", "remove", "htmlToJson"]

proc methodsForType""")

p.edit('src/22_pager_manual.nim', 'manual: HtmlNode in the type list',
r"""  Regex | Process. User types: `type Name = ...` (also generic, see 6).
""",
r"""  Regex | Process | HtmlNode. User types: `type Name = ...` (also generic,
  see 6).
""")

p.edit('src/22_pager_manual.nim', 'manual: HTML subsection of data types',
r"""  .utcOffset (seconds WEST, as in Nim) .zone. echo dt prints ISO 8601.

## 8. ERRORS AND EXCEPTIONS""",
r"""  .utcOffset (seconds WEST, as in Nim) .zone. echo dt prints ISO 8601.

### HTML (HtmlNode)
```
let doc = parseHtml("<ul id=a><li class=x>One</li><li>Two</li></ul>")
for li in doc.select("#a > li"): echo li.text         # CSS selector
echo doc.selectFirst("li.x").attr("class")            # x
var ul = doc.selectFirst("ul")
ul.append(newElement("li"))                           # mutators need `var`
let page = loadHtml("page.html")                      # a file ...
let web = loadHtml("https://example.com", 10)         # ... or a URL (curl)
let rows = fromHtmlTable(page.selectFirst("table"))   # seq[seq[string]]
echo doc.htmlToJson                                   # the tree as JsonNode
```
  One reference type for every node (document, element, text, comment,
  doctype); nil is allowed. parseHtml never fails (lenient, not the HTML5
  algorithm). A query gives a plain seq[HtmlNode]: select selectFirst
  matches closest filterSel notSel texts attrValues; traversal: children
  parent siblings nextAll prevAll parents descendants. Selectors: type
  #id .class [a=v] (also ^= $= *= ~= |= !=) and the combinators ` ` > + ~,
  groups `a, b`, :not :is :has :contains :nth-child ... and the jQuery
  :first :last :eq(n) :gt(n) :lt(n) :even :odd :header :input :checked
  :disabled; a bad selector is a ValueError. Changing: setAttr removeAttr
  addClass removeClass toggleClass setText setHtml remove append prepend
  before after replaceWith cloneNode (a `var` receiver; an attached node
  is moved). Building: newElement newText parseHtmlFragment. prettyHtml
  is for reading. Table cells: colspan/rowspan fill every covered position
  (fromHtmlTable(t, false): one entry per cell). A URL needs `curl`.

## 8. ERRORS AND EXCEPTIONS""")

p.edit('src/22_pager_manual.nim', 'manual: HTML limits',
r"""  assigning to a DateTime field does not update the derived fields.
""",
r"""  assigning to a DateTime field does not update the derived fields.
  HTML: no <html>/<head>/<body>/<tbody> is invented and misnested
  formatting tags are not re-parented; entities are the HTML 4 names (and
  &apos;) and need their `;`; `:hover` and pseudo-elements are errors;
  loadHtml(url) shells out to curl (no cookies, headers or POST).
""")

p.edit('tools/check_sync.py', 'check_sync docstring',
r"""  4. duplicate labels : no `of "name":` label appears twice inside checkBuiltinCall / evalBuiltin
                        (the Nim compiler also rejects it, but this names the culprit)
""",
r"""  4. duplicate labels : no `of "name":` label appears twice inside checkBuiltinCall / evalBuiltin
                        (the Nim compiler also rejects it, but this names the culprit)
  5. HTML wiring      : every BuiltinDocs row of category "HTML" is in NashBuiltinFuncs (src/16), and every row whose first
                        parameter is an HtmlNode is in HtmlMethods (src/19), whose first parameter is a seq[HtmlNode] in HtmlSeqMethods
""")

p.edit('tools/check_sync.py', 'check_sync: HTML wiring check',
r"""    if problems:
        print("OUT OF SYNC:")
""",
r"""    comp = read("src/19_completion.nim")

    def name_list(text, pattern):
        mm = re.search(pattern, text, re.S)
        return set(re.findall(r'"([^"]+)"', mm.group(1))) if mm else None

    html_methods = name_list(comp, r"\bHtmlMethods = \[(.*?)\]")
    html_seq_methods = name_list(comp, r"\bHtmlSeqMethods = \[(.*?)\]")
    nash_funcs = name_list(docs, r"NashBuiltinFuncs = \[(.*?)\n  \]")
    for what, found in (("HtmlMethods", html_methods), ("HtmlSeqMethods", html_seq_methods), ("NashBuiltinFuncs", nash_funcs)):
        if found is None:
            problems.append("%s not found (src/19_completion.nim / src/16_runner_docs.nim)" % what)
    for n, sig, cat in re.findall(r'BuiltinDoc\(name: "([^"]+)", sig: "((?:[^"\\]|\\.)*)", category: "([^"]*)"', docs):
        if cat != "HTML":
            continue
        if nash_funcs is not None and n not in nash_funcs:
            problems.append("HTML builtin '%s' is missing from NashBuiltinFuncs (16)" % n)
        fm = re.match(r"^[^(]+\(\w+: (?:var )?([^,)]+)", sig)
        first = fm.group(1).strip() if fm else ""
        if (first == "HtmlNode" or first.startswith("HtmlNode |")) and html_methods is not None and n not in html_methods:
            problems.append("'%s' takes an HtmlNode but is missing from HtmlMethods (19)" % n)
        if first == "seq[HtmlNode]" and html_seq_methods is not None and n not in html_seq_methods:
            problems.append("'%s' takes a seq[HtmlNode] but is missing from HtmlSeqMethods (19)" % n)

    if problems:
        print("OUT OF SYNC:")
""")

p.edit('interfaces.txt', 'interfaces: 03b entity lookup',
r"""proc htmlAppendUtf8(buf: var string, cp: int) =
proc htmlDecode(s: string): string =
""",
r"""proc htmlAppendUtf8(buf: var string, cp: int) =
proc htmlEntityCode(nm: string): int =
proc htmlDecode(s: string): string =
""")

p.edit('interfaces.txt', 'interfaces: 03b table reader',
r"""proc htmlPretty(n: HtmlNode, step: int): string =
""",
r"""proc htmlPretty(n: HtmlNode, step: int): string =
proc htmlTableRowNodes(t: HtmlNode, rows: var seq[HtmlNode]) =
proc htmlSpanOf(c: HtmlNode, name: string): int =
proc htmlTableRows(t: HtmlNode, spans: bool): seq[seq[string]] =
""")

p.edit('interfaces.txt', 'interfaces: 03c sibling index cache',
r"""proc cssIndexIn(n: HtmlNode): int =
""",
r"""type
  CssPosObj = object
  CssPosInfo = ref CssPosObj
proc cssNodeId(n: HtmlNode): int {.inline.} =
proc cssQueryBegin() =
proc cssQueryEnd() =
proc cssPosOf(par: HtmlNode): CssPosInfo =
proc cssIndexIn(n: HtmlNode): int =
""")

p.edit('interfaces.txt', 'interfaces: 03c raw/wrapper pairs (pick)',
r"""proc cssPickFrom(cands: seq[HtmlNode], sel: CssSel): seq[HtmlNode] =
""",
r"""proc cssPickFromRaw(cands: seq[HtmlNode], sel: CssSel): seq[HtmlNode] =
proc cssPickFrom(cands: seq[HtmlNode], sel: CssSel): seq[HtmlNode] =
""")

p.edit('interfaces.txt', 'interfaces: 03c raw/wrapper pairs (select)',
r"""proc cssSelectAll(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
""",
r"""proc cssSelectAllRaw(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
proc cssSelectAll(root: HtmlNode, sel: CssSel, firstOnly: bool): seq[HtmlNode] =
""")

p.edit('interfaces.txt', 'interfaces: 13 htmlJsonOf and htmlFetchUrl',
r"""proc htmlNodesOf(v: Val): seq[HtmlNode] =
""",
r"""proc htmlNodesOf(v: Val): seq[HtmlNode] =
proc htmlJsonOf(n: HtmlNode): JsonNode =
proc htmlFetchUrl(url: string, timeout: int, line: int): string =
""")

p.edit('ARCHITECTURE.md', 'ARCH: revision line',
r"""**Revision 38** (2026-12-01).""",
r"""**Revision 39** (2026-12-02).""")

p.edit('ARCHITECTURE.md', 'ARCH: history entry rev 39',
r"""(177 tests, check_sync in sync: 240 builtins typed, 246 documented rows). If you were given an older revision, ask the maintainer for the latest.""",
r"""(177 tests, check_sync in sync: 240 builtins typed, 246 documented rows);
rev 39 = HTML round 5: polish: the complete HTML 4 named-entity table (binary search), non-allocating attribute/class tests and a per-query sibling index for `:nth-*`/`+`/`~` (03b, 03c), `loadHtml` from an http(s) URL via `curl`, `fromHtmlTable`, `htmlToJson`, the HTML section of the `:full_help` manual (22), the HTML wiring check in `tools/check_sync.py`, tests n250-n256 (not yet run by the maintainer). If you were given an older revision, ask the maintainer for the latest.""")

p.edit('ARCHITECTURE.md', 'ARCH: test index',
r"""n230–n239d DOM mutation, building and prettyHtml (n237 catches the errors, n238–n239d are error tests).""",
r"""n230–n239d DOM mutation, building and prettyHtml (n237 catches the errors, n238–n239d are error tests), n250–n256 HTML polish: entity table, class/attribute tests, sibling index cache, `fromHtmlTable`, `htmlToJson`, `loadHtml` (n255 needs no network: it only checks the error paths and a file).""")

p.edit('ARCHITECTURE.md', 'ARCH 18.2: entities',
r"""attribute names lower-cased, entities (small named table + numeric).""",
r"""attribute names lower-cased, entities (the HTML 4 named table plus `&apos;`, each needing its `;`, and numeric).""")

p.edit('ARCHITECTURE.md', 'ARCH 18.2: items 10 and 11',
r"""   `select` results stay snapshots (plain seqs), so removing nodes while looping over one is safe.
""",
r"""   `select` results stay snapshots (plain seqs), so removing nodes while looping over one is safe.
10. **`loadHtml(src, timeout = 30)` takes a file path OR an `http://`/`https://` URL** (round 5). A URL is fetched by `curl` (no HTTP stack in Nash) into a temporary file; failure is an
    `IOError` that quotes curl's message, a timeout outside 1..3600 a `ValueError`. Cookies, headers and POST are not supported: use `shOut("curl ...")` and `parseHtml` for those.
11. **`fromHtmlTable(n, expandSpans = true)` returns `seq[seq[string]]`** (round 5): one inner seq per `tr` of THAT table (a nested table is not part of the rows, its text is part of its cell), cell
    text = `text` with white space collapsed. Header cells are ordinary cells (`rows[0]` is the header row when the page has one). With `expandSpans` a colspan/rowspan cell fills every position it covers (capped at 1000 per
    attribute; `0` and garbage count as 1); a table that would expand to more than 2,000,000 cells is a ValueError.
12. **`htmlToJson(n)` exports a tree as `JsonNode`** (round 5): `{"type": "element", "tag": "a", "attrs": {"href": "x"}, "children": [...]}`, text/comment/doctype nodes `{"type", "text"}`, a document
    `{"type": "document", "children": [...]}`; a `seq[HtmlNode]` gives a JSON array. Attribute order is the source order.
""")

p.edit('ARCHITECTURE.md', 'ARCH 18.3: loadHtml row',
r"""| `loadHtml` | `(path: string): HtmlNode` (impure: reads a file) | 1 |""",
r"""| `loadHtml` | `(path: string, timeout: int = 30): HtmlNode` (impure: reads a file, or fetches an `http(s)://` URL with `curl`; `timeout` only applies to a URL) | 1 / 5 |""")

p.edit('ARCHITECTURE.md', 'ARCH 18.3: new rows',
r"""| `prettyHtml` | `(n, indent: int = 2): string` | 4 |
""",
r"""| `prettyHtml` | `(n, indent: int = 2): string` | 4 |
| `fromHtmlTable` | `(n: HtmlNode, expandSpans: bool = true): seq[seq[string]]`; `n` must be a `<table>` element (ValueError otherwise) | 5 |
| `htmlToJson` | `(n: HtmlNode or seq[HtmlNode]): JsonNode` (a list gives an array) | 5 |
""")

p.edit('ARCHITECTURE.md', 'ARCH 18.4: index cache note',
r"""* Known cost: `:nth-*`, `+` and `~` find the element's index by scanning its siblings (O(n) each), so a selector with them over one parent with many thousand children is quadratic. Round 5 may add an index cache.
""",
r"""* Cost: `:nth-*`, `+` and `~` find the element's place by scanning its siblings; round 5 made that O(1) for a parent with more than 16 kids (the per-query sibling index, see the round 5 notes).
""")

p.edit('ARCHITECTURE.md', 'ARCH 18.4: round 5 notes',
r"""* `cloneNode` and `htmlPrettyLines` recurse on tree depth like `htmlWrite`; only the selector engine (03c) is iterative.
""",
r"""* `cloneNode` and `htmlPrettyLines` recurse on tree depth like `htmlWrite`; only the selector engine (03c) is iterative.

Round 5 implementation notes (`03b`, `03c`, `09`, `13`, `16`, `19`, `22`, `tools/check_sync.py`):

* Speed (found by reading, NOT profiled: measure with `:timeit` before and after if it matters): `htmlAttrIdx` no longer builds a lower-cased copy of the name and `htmlHasClass` scans the class attribute in place
  (every `.class`, `#id` and `[attr]` test of a selector went through them and allocated). `:nth-*`, `:first-child` style pseudos, `+` and `~` used to scan the siblings of every tested element; `cssSelectAll` and `cssPickFrom`
  now run inside `cssQueryBegin`/`cssQueryEnd`, and while a query runs `cssPosOf` computes once, per parent with more than `cssPosMinKids` (16) kids, each kid's index and its place among the element kids
  (also per tag, also from the end). INVARIANT: the cache is emptied when the outermost query ends, so a DOM change between two queries is always seen. `matches`/`closest` (one element) do not use it.
* Entities: `htmlEntityNames`/`htmlEntityCodes` hold the 252 HTML 4 names plus `apos`, sorted by byte order; `htmlEntityCode` is a binary search and a `static` block fails the build when the order is broken.
  HTML 5 names that are not HTML 4 (and the multi-code-point ones) stay as written, as does a name without `;`.
* `fromHtmlTable` (`htmlTableRows`, 03b) walks the rows with `htmlTableRowNodes` (never into a `tr` or a nested `table`); the span grid is a small `carry` list of cells of earlier rows. `htmlToJson` is `htmlJsonOf` (13).
* `loadHtml(url)` is `htmlFetchUrl` (13): `curl -sS -f -L --max-redirs 10 --max-filesize 52428800 --proto '=http,https' --proto-redir '=http,https' --max-time N -A ... -o <tmp> -- <url>`, run with `runShellBoth`; the
  temporary file is removed in every case. Tests cannot use the network: n255 checks the error paths and a file only.
* Completion/docs: `HtmlMethods` (19) and the `:full_help` manual (22, section 7 and 13) know the HTML API; `tools/check_sync.py` check 5 keeps `NashBuiltinFuncs` and the two completion lists in step with the HTML rows of `BuiltinDocs`.
""")

p.edit('ARCHITECTURE.md', 'ARCH 18.5: round 5 text',
r"""  Candidates only if the maintainer wants them: `loadHtml` from a URL (via `curl` with `shOut`, no HTTP stack in Nash), `fromHtmlTable` helper that turns a `<table>` into `seq[seq[string]]`.
""",
r"""  The maintainer also asked for two candidates, which are part of the round: `loadHtml` from a URL (via `curl`, no HTTP stack in Nash) and `fromHtmlTable` (a `<table>` as `seq[seq[string]]`).
  Delivered as: `:full_help` section, `HtmlMethods` check in `check_sync.py`, non-allocating attribute/class tests and the per-query sibling index (instead of an id/class/tag pre-filter: `cssMatchCompound` already tests the
  tag first), the HTML 4 entity table, `htmlToJson`, `loadHtml(url)`, `fromHtmlTable`; `for n in doc.descendants` needed no change (`descendants` is a plain seq), n256 covers it.
""")

p.edit('ARCHITECTURE.md', 'ARCH 18.6: status board',
r"""| 5 | `html-5-polish` | planned | n250– | |""",
r"""| 5 | `html-5-polish` | delivered (rev 39; waiting for the maintainer's green run) | n250–n256 | the HTML work is complete; after a green run turn this row into `done (rev 40, N tests green, check_sync in sync)` with a docs-only patch; ideas left: HTML 5 entity names without `;`, `:nth-child(an+b of S)`, `curl` options (headers, POST) |""")

p.edit('ARCHITECTURE.md', 'ARCH 17: decision log',
r"""| `setText` and `newText` store the string as ONE text node (escaped on output); only `setHtml` and `parseHtmlFragment` parse HTML | no injection surprises when a scraped string is written back; the two meanings stay explicit |
""",
r"""| `setText` and `newText` store the string as ONE text node (escaped on output); only `setHtml` and `parseHtmlFragment` parse HTML | no injection surprises when a scraped string is written back; the two meanings stay explicit |
| The HTML selector engine keeps a per-query sibling index (`cssQueryBegin`/`cssQueryEnd`, `cssPosOf`) instead of a per-element cache or an id/class pre-filter | the only super-linear cost found by reading was the sibling scan of `:nth-*`, `+` and `~`; the index lives only while a query runs so DOM changes between queries can never leave it stale |
| `loadHtml(url)` shells out to `curl` into a temporary file (http/https only, `--` before the URL, 50 MB cap); no HTTP client in Nash | the maintainer wants URLs without an HTTP stack; the temporary file keeps curl's messages out of the page and gives a clean exit code |
| `fromHtmlTable` expands colspan/rowspan by default (`expandSpans = false` gives one entry per cell); `htmlToJson` has a fixed shape (`type`, `tag`, `attrs`, `children`, `text`) | a grid with aligned columns is what table users expect (pandas does the same); the fixed JSON shape is easy to index and to feed back to `fromJson` |
| The named-entity table is the HTML 4 set (252 names plus `apos`), sorted, with a binary search and a `static` order check | complete for real pages without shipping the 2231 HTML 5 names (many have several code points or no `;`); sorting makes the lookup O(log n) |
""")

p.new_file('tests/new/n250_html_entities.nash', 'test',
r"""# the complete HTML 4 entity table (sorted, binary search); unknown names and names without `;` stay as written
let d = parseHtml("<p>&Aacute;&eacute; &alpha;&beta; &frac12; &hearts; &copy; &apos;x&apos; &bogus; &amp;lt;</p>")
echo d.selectFirst("p").text
echo parseHtml("&AElig;&Zeta;&zwnj;").text.len
let ta = parseHtml("&Alpha;").text
let tb = parseHtml("&alpha;").text
echo(ta == tb)
echo parseHtml("a &amp b").text
""")

p.new_file('tests/new/n250_html_entities.expected', 'expected output',
r"""Áé αβ ½ ♥ © 'x' &bogus; &lt;
7
false
a &amp b
""")

p.new_file('tests/new/n251_html_class_attr.nash', 'test',
r"""# the non-allocating class and attribute tests behave as before
let d = parseHtml('<div id=a class=" x  y z " DATA-X=Q><p class=xy>1</p><p class=y>2</p></div>')
echo d.select(".y").len
echo d.select(".xy").len
echo d.select(".x").len
echo d.selectFirst("div").attr("Data-X")
let dv = d.selectFirst("div")
echo dv.hasClass("y")
echo dv.hasClass("")
echo dv.hasClass("xy")
echo d.select("[data-x=Q]").len
""")

p.new_file('tests/new/n251_html_class_attr.expected', 'expected output',
r"""2
1
1
Q
true
false
false
1
""")

p.new_file('tests/new/n252_html_sibling_index.nash', 'test',
r"""# parents with more than 16 kids use the per-query sibling index: results must equal the plain scan, and a DOM change between queries must be seen
var h = "<ul>"
for i in 1..40:
  if i mod 5 == 0:
    h &= "<b>b" & $i & "</b>"
  else:
    h &= "<li>" & $i & "</li>"
h &= "</ul>"
let doc = parseHtml(h)
var ul = doc.selectFirst("ul")
echo ul.select("li:nth-child(7)").texts.join(",")
echo ul.select("li:nth-last-child(1)").len
echo ul.select("b:nth-last-child(1)").texts.join(",")
echo ul.select("li:nth-of-type(10)").texts.join(",")
echo ul.select("li:nth-last-of-type(1)").texts.join(",")
echo ul.select("li:nth-child(odd)").len
echo ul.select("li + b").len
echo ul.select("b ~ li").len
echo ul.select("li:first-child").texts.join(",")
echo ul.select("b:last-of-type").texts.join(",")
ul.prepend(newElement("li"))
echo ul.select("li:nth-child(1)").len
echo ul.select("li:nth-child(8)").texts.join(",")
var big = "<ul>"
for i in 1..3000:
  big &= "<li>" & $i & "</li>"
big &= "</ul>"
let bd = parseHtml(big)
echo bd.select("li:nth-child(1500)").texts.join(",")
echo bd.select("li:nth-last-child(1)").texts.join(",")
echo bd.select("li:nth-child(3n)").len
echo bd.select("li + li").len
""")

p.new_file('tests/new/n252_html_sibling_index.expected', 'expected output',
r"""7
0
b40
12
39
16
8
28
1
b40
1
7
1500
3000
1000
2999
""")

p.new_file('tests/new/n253_html_table.nash', 'test',
r"""# fromHtmlTable
let doc = parseHtml('<table id=t><thead><tr><th>Name</th><th>Qty</th></tr></thead><tbody><tr><td>Apple</td><td> 3 </td></tr><tr><td>Pear <b>x</b></td><td>12</td></tr></tbody></table>')
let rows = fromHtmlTable(doc.selectFirst("table"))
echo rows.len
echo rows[0].join("|")
echo rows[1].join("|")
echo rows[2].join("|")
let sp = parseHtml('<table><tr><th colspan=2>H</th><th>X</th></tr><tr><td rowspan=2>a</td><td>b</td><td>c</td></tr><tr><td>d</td><td>e</td></tr></table>')
let t2 = sp.selectFirst("table")
for r in fromHtmlTable(t2): echo r.join(",")
echo "--"
for r in fromHtmlTable(t2, false): echo r.join(",")
let nt = parseHtml('<table><tr><td>out<table><tr><td>in</td></tr></table></td><td>z</td></tr></table>')
let nrows = fromHtmlTable(nt.selectFirst("table"))
echo nrows.len
echo nrows[0].join("|")
let loose = parseHtml('<table><tr><td>1<td>2<tr><td>3</table>')
let lrows = fromHtmlTable(loose.selectFirst("table"))
echo lrows.len
echo lrows[0].join("|"), "/", lrows[1].join("|")
try:
  discard fromHtmlTable(parseHtml("<div></div>").selectFirst("div"))
except ValueError as e:
  echo e.msg
""")

p.new_file('tests/new/n253_html_table.expected', 'expected output',
r"""3
Name|Qty
Apple|3
Pear x|12
H,H,X
a,b,c
a,d,e
--
H,X
a,b,c
d,e
1
outin|z
2
1|2/3
fromHtmlTable: expected a <table> element, got <HtmlNode div (0 children)>
""")

p.new_file('tests/new/n254_html_to_json.nash', 'test',
r"""# htmlToJson
let d = parseHtml('<!--c--><p id=a class="x y">Hi <b>there</b></p>')
let j = d.htmlToJson
echo j["type"].getStr
echo j["children"].len
echo j["children"][0]["type"].getStr
let p = j["children"][1]
echo p["tag"].getStr
echo p["attrs"]["id"].getStr
echo p["attrs"]["class"].getStr
echo p["children"].len
echo p["children"][0]["type"].getStr
echo p["children"][0]["text"].getStr & "|"
echo p["children"][1]["tag"].getStr
echo p["children"][1]["children"][0]["text"].getStr
echo d.select("b").htmlToJson.len
echo d.select("b").htmlToJson[0]["attrs"].len
""")

p.new_file('tests/new/n254_html_to_json.expected', 'expected output',
r"""document
2
comment
p
a
x y
2
text
Hi |
b
there
1
0
""")

p.new_file('tests/new/n255_html_loadhtml.nash', 'test',
r"""# loadHtml: error paths of a URL (no network needed) and a file
try:
  discard loadHtml("http://127.0.0.1:1/", 2)
except IOError as e:
  echo e.msg.startsWith("loadHtml: curl")
try:
  discard loadHtml("https://example.com", 0)
except ValueError as e:
  echo e.msg
writeFile("n255_tmp.html", "<p>file</p>")
echo loadHtml("n255_tmp.html").selectFirst("p").text
echo loadHtml("n255_tmp.html", 5).selectFirst("p").text
removeFile("n255_tmp.html")
""")

p.new_file('tests/new/n255_html_loadhtml.expected', 'expected output',
r"""true
loadHtml: timeout must be between 1 and 3600 seconds, got 0
file
file
""")

p.new_file('tests/new/n256_html_descendants_loop.nash', 'test',
r"""# `for n in doc.descendants` works because descendants is a plain seq
let doc = parseHtml("<div><p>a</p><p>b<i>c</i></p></div>")
for n in doc.descendants:
  echo n.tag
var count = 0
for n in doc.selectFirst("div").descendants:
  if n.tag == "p": count += 1
echo count
""")

p.new_file('tests/new/n256_html_descendants_loop.expected', 'expected output',
r"""div
p
p
i
2
""")

p.run()
