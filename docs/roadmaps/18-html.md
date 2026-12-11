# Nash — Roadmap 18: HTML parser and jQuery-like queries

> Part of the Nash documentation set; the section map is in [../../ARCHITECTURE.md](../../ARCHITECTURE.md). Until rev 116 everything was one file, and the **section numbers are the original ones**, so a reference such as `14.4`, `section 10` or `22.7` is found by looking the number up in that map.
> Session pack for a round of this roadmap: `ARCHITECTURE.md` + `docs/COLLABORATION.md` + this file (+ `interfaces.txt`, `tools.txt` and the sources the round lists). The hand-off lists below that say `ARCHITECTURE.md` mean this pack, and "section N of ARCHITECTURE.md" means this file.

## 18. HTML parser + jQuery-like queries (`HtmlNode`) — roadmap and status

**Read this section first when you continue the HTML work in a fresh chat.** It is the shared memory of the whole workstream
(rule R8: every round's patch updates the status board in 18.6 and anything else that changed here).

### 18.1 Goal

Builtin, dependency-free HTML parsing and CSS-selector queries in the spirit of jQuery / BeautifulSoup:

```nim
let doc = parseHtml(readFile("page.html"))          # or loadHtml("page.html")
for a in doc.select("ul.menu > li a[href^='http']"):   # CSS selector -> seq[HtmlNode]  (round 2)
  echo a.text.strip(), " -> ", a.attr("href")
let title = doc.selectFirst("h1")                    # nil when nothing matches
if title != nil: echo title.text
```

### 18.2 Design decisions (do not "fix" these, section 10 style)

1. **One new opaque type `HtmlNode`** (`tkHtml` / `vkHtml`, handle-style like `Process`/`Regex`, appended LAST in the enums). It is a **reference**
   (`tHtml.isRef = true`), so `n == nil`, `isNil(n)`, `var n: HtmlNode = nil` work and the nil node is `Val(kind: vkVoid)` like every `ref`.
   A node of ANY kind (document, element, text, comment, doctype) is an `HtmlNode`; `nodeKind(n)` tells them apart. The type is called
   `HtmlNode` (not `Node`) so user programs may still declare their own `Node`. DOM nodes are shared, never copied by assignment (like Nim's `XmlNode`).
2. **A query result is a plain `seq[HtmlNode]`**, not a special "selection" type: everything Nash already does on seqs (`map`, `filter`, `for`,
   `len`, indexing, `[0]`, `[^1]`) works on it. jQuery-style chaining is provided by builtins that ACCEPT either one node or a `seq[HtmlNode]`
   (round 3), e.g. `doc.select("ul").select("li")`.
3. **Pure Nim engine, no dependency on Nash types**: `src/03b_html_dom.nim` (DOM + lenient parser + serialiser, included before 04 so `Val` can hold
   it) and `src/03c_css_select.nim` (selector parser + matcher, round 2). Both can be compiled and tested standalone.
4. **The parser never fails** (browser-like leniency) but is not a full HTML5 tree builder: no synthesised `<html>/<head>/<body>/<tbody>`, no
   re-parenting of misnested formatting tags. Implemented: void tags, raw-text tags (`script style textarea title`), comments, doctype, implied
   end tags (`li dt dd tr td th thead tbody tfoot option optgroup p`), stray end tags ignored, `<x/>` honoured as self-closing for any element,
   attribute names lower-cased, entities (the HTML 4 named table plus `&apos;`, each needing its `;`, and numeric).
5. **Builtins are named for Nash, not for jQuery** (`$` is Nim's stringify and `.find` is taken): `select`, `selectFirst`, `attr`, `text`,
   `innerHtml`, `outerHtml`, `children`, `parent` ... All are UFCS-able and also work without parentheses (`n.text`).
6. Selectors follow CSS3 + the jQuery extensions listed in 18.4. Parsed selectors are cached (like `rxGet` for regexes).
7. Serialisation: `outerHtml`/`innerHtml` re-escape text (`& < >`) and attribute values (`& "`); `script`/`style` text is written raw; void tags get no end tag.
8. `echo node` prints the outer HTML; the REPL shows a short summary (`<HtmlNode a#id.cls (2 children)>`, `htmlSummary` in 03b).
9. **Mutation (round 4): `var` receivers, one parent per node.** The mutators need a `var` receiver: `let doc = ...; doc.setText("x")` is a TypeError, so write
   `var li = doc.selectFirst("li"); li.setText("x")` and loop with `for li in mitems(items)` (a plain loop variable is not a `var`, 7.3). `doc.selectFirst("li").setText("x")`
   and `n.parent.setText("x")` are errors too (a call result and an accessor are not variables). Inserting an attached node MOVES it; a failing call changes nothing.
   `select` results stay snapshots (plain seqs), so removing nodes while looping over one is safe.
10. **`loadHtml(src, timeout = 30)` takes a file path OR an `http://`/`https://` URL** (round 5). A URL is fetched by `curl` (no HTTP stack in Nash) into a temporary file; failure is an
    `IOError` that quotes curl's message, a timeout outside 1..3600 a `ValueError`. Cookies, headers and POST are not supported: use `shOut("curl ...")` and `parseHtml` for those.
11. **`fromHtmlTable(n, expandSpans = true)` returns `seq[seq[string]]`** (round 5): one inner seq per `tr` of THAT table (a nested table is not part of the rows, its text is part of its cell), cell
    text = `text` with white space collapsed. Header cells are ordinary cells (`rows[0]` is the header row when the page has one). With `expandSpans` a colspan/rowspan cell fills every position it covers (capped at 1000 per
    attribute; `0` and garbage count as 1); a table that would expand to more than 2,000,000 cells is a ValueError.
12. **`htmlToJson(n)` exports a tree as `JsonNode`** (round 5): `{"type": "element", "tag": "a", "attrs": {"href": "x"}, "children": [...]}`, text/comment/doctype nodes `{"type", "text"}`, a document
    `{"type": "document", "children": [...]}`; a `seq[HtmlNode]` gives a JSON array. Attribute order is the source order.

### 18.3 API by round (builtin name — signature — round)

| Name | Signature | Round |
|---|---|---|
| `parseHtml` | `(s: string): HtmlNode` (a `document` node) | 1 |
| `loadHtml` | `(path: string, timeout: int = 30): HtmlNode` (impure: reads a file, or fetches an `http(s)://` URL with `curl`; `timeout` only applies to a URL) | 1 / 5 |
| `tag` / `nodeKind` | `(n): string` (`""` for non-elements / `document element text comment doctype`) | 1 |
| `attr` / `hasAttr` / `attrs` | `attr(n, name, fallback = ""): string`, `hasAttr(n, name): bool`, `attrs(n): Table[string, string]` | 1 |
| `classes` / `hasClass` | `(n): seq[string]`, `(n, cls): bool` | 1 |
| `text` / `innerHtml` / `outerHtml` | `(n): string` (`text` = jQuery `.text()`, includes script/style text) | 1 |
| `children` / `childNodes` | `(n): seq[HtmlNode]` (elements only / all nodes) | 1 |
| `parent` / `nextSibling` / `prevSibling` | `(n): HtmlNode` (nil at the ends; siblings are ELEMENT siblings) | 1 |
| `isElement` / `isText` | `(n): bool` | 1 |
| `select` / `selectFirst` | `(n, css: string): seq[HtmlNode]` / `HtmlNode` (nil if none); `n` is a node or, from round 3, a `seq[HtmlNode]` (per-node results merged in document order, no repeats) | 2 / 3 |
| `matches` / `closest` | `(n, css): bool` / `(n, css): HtmlNode` | 2 |
| `texts`, `attrValues` | `(xs: seq[HtmlNode]): seq[string]`, `(xs, name: string): seq[string]` (nodes without the attribute are skipped) | 3 |
| `filterSel`, `notSel` | `(xs: seq[HtmlNode], css: string): seq[HtmlNode]`, list order kept, jQuery `.filter` / `.not` (`notSel` keeps non-elements) | 3 |
| `siblings`, `parents`, `nextAll`, `prevAll`, `descendants` | `(n: HtmlNode or seq[HtmlNode]): seq[HtmlNode]`, ELEMENTS only; document order except `parents`/`prevAll` (nearest first, i.e. reverse document order); a list is merged without repeats | 3 |
| `rootNode`, `indexInParent` | `(n): HtmlNode` (the document node of a parsed page), `(n): int` (0-based among the element children of the parent, -1 for a non-element or a parentless node) | 3 |
| `setAttr`, `removeAttr` | `(n, name: string, value: string)`, `(n, name: string)` on a `var` node or `var seq[HtmlNode]`; the name is lower-cased and validated, a new attribute goes last | 4 |
| `addClass`, `removeClass`, `toggleClass` | `(n, cls: string)`, `cls` may hold several names; an empty class attribute is removed | 4 |
| `setText`, `setHtml` | `(n, text: string)` (ONE text node, no parsing), `(n, html: string)` (parsed like `parseHtml`); on a `var` node or `var seq[HtmlNode]` | 4 |
| `remove` | `(n)`: detach a node or every node of a `var` list; a parentless node is left alone | 4 |
| `append`, `prepend`, `before`, `after`, `replaceWith` | `(n: var HtmlNode, what: HtmlNode or seq[HtmlNode])`; an attached node is moved; ValueError for a cycle, a document node, a void/text/comment receiver, a parentless `before/after/replaceWith` | 4 |
| `newElement`, `newText`, `parseHtmlFragment` | `(tag: string): HtmlNode`, `(text: string): HtmlNode`, `(html: string): seq[HtmlNode]`; the results are detached | 4 |
| `cloneNode` | `(n, deep: bool = true): HtmlNode`, detached | 4 |
| `prettyHtml` | `(n, indent: int = 2): string` | 4 |
| `fromHtmlTable` | `(n: HtmlNode, expandSpans: bool = true): seq[seq[string]]`; `n` must be a `<table>` element (ValueError otherwise) | 5 |
| `htmlToJson` | `(n: HtmlNode or seq[HtmlNode]): JsonNode` (a list gives an array) | 5 |

### 18.4 Selector grammar (round 2 implemented it, round 3 added the jQuery positional pseudos and the form pseudos)

Type / `*` / `#id` / `.class` / `[attr]`, `[a=v]`, `[a~=v]`, `[a|=v]`, `[a^=v]`, `[a$=v]`, `[a*=v]`, `[a!=v]` (jQuery), optional ` i` flag;
combinators descendant, `>`, `+`, `~`; groups `a, b`; pseudo-classes `:first-child :last-child :only-child :nth-child(an+b|odd|even)
:nth-last-child :first-of-type :last-of-type :only-of-type :nth-of-type :empty :root :not(sel) :is(sel) :has(sel) :contains(text)`;
round 3: `:eq(n) :first :last :gt(n) :lt(n) :even :odd :header :input :checked :disabled`. Unsupported selectors raise a catchable `ValueError`
that quotes the selector and the offending position. Matching is right-to-left; the result order is document order.

Round 2 implementation notes (`src/03c_css_select.nim`):

* A selector is compiled once (`cssCompile`, cache of 512 entries, cleared when full) into `CssSel`: comma groups of `CssComplex` (compounds + combinators). `select`/`selectFirst` walk the
  descendants of the receiver iteratively (no recursion on DOM depth) and test each element right-to-left with backtracking (`cssMatchAt`).
* Scope: like DOM `querySelectorAll`, a query returns only DESCENDANTS of the receiver, but ancestors/siblings that a combinator inspects may lie outside it (`ul.select("body li")` works).
  `matches` is false for non-elements; `closest` starts at the node itself.
* `:has()` takes relative selectors (`:has(> a)`, `:has(+ b)`, `:has(~ c)`, `:has(a b)`): `cssHas` searches the subtree (or the later siblings and their subtrees) and anchors the leftmost compound to the tested element.
* `[a!=v]` is jQuery's: it also matches elements WITHOUT the attribute (same as `:not([a=v])`). `[a^=""]`, `[a$=""]`, `[a*=""]` and `[a~=""]` match nothing (CSS spec). Attribute names are case-insensitive, values are
  case-sensitive unless the ` i` flag is given. `:contains(text)` is case-sensitive and looks at the text of the whole subtree. `:root` is an element whose parent is the document (or nil).
  `:is()` has the aliases `:where()`/`:matches()`. `#1st` and `.3col` are accepted although CSS forbids a leading digit.
* Errors (`CssError` -> ValueError in 13): message `invalid CSS selector "<sel>": <what> at position <n>` (n = 0-based offset). `:hover`, `::before` and namespaces are "unsupported pseudo-class" errors.
* Cost: `:nth-*`, `+` and `~` find the element's place by scanning its siblings; round 5 made that O(1) for a parent with more than 16 kids (the per-query sibling index, see the round 5 notes).
* Verified outside Nash: a faithful Python port of the matcher agreed with soupsieve on 60,000 random selector/document pairs (types, classes, ids, all attribute operators, combinators, all structural pseudos, `:not/:is/:has/:contains`).

Round 3 implementation notes (`src/03c_css_select.nim`, `13`):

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

Round 4 implementation notes (`src/03b_html_dom.nim`, `09`, `13`):

* All tree surgery lives in 03b and is pure Nim: `htmlInsertAt` is the only place that inserts (it checks first, then detaches each node from its old place and fixes the index
  for nodes that leave the same parent in front of it), `htmlDetach` is the only place that removes; failures are `HtmlError`, which 13 turns into a ValueError at the call's line.
  `htmlMutate` runs the list-capable mutators: it validates EVERY node before the first one changes.
* Typing (09): `htmlRecvMutable` walks the receiver expression: an identifier must be `var`, an index into a `var` list is fine, a dot on an HtmlNode (an accessor such as `n.parent`) and any
  call are not variables. The node passed as `what` is not checked. The builtins fall through (`(false, nil)`) for any other receiver type so user procs named `remove`/`append`/... keep working.
* `addClass`/`removeClass`/`toggleClass` rewrite the class attribute only when something changed (names joined by one space) and drop it when it ends up empty. `setAttr` keeps the position of an
  existing attribute. `setText` on a text/comment/doctype node replaces its payload (a comment containing `-->` would serialise badly: not checked).
* `prettyHtml` (`htmlPretty`) is for reading: whitespace-only text is dropped, other text trimmed and collapsed, void and raw-text elements and `pre` are written unchanged. It is not a round-trip format.
* `cloneNode` and `htmlPrettyLines` recurse on tree depth like `htmlWrite`; only the selector engine (03c) is iterative.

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

### 18.5 Work plan: rounds (one patch + one fresh chat each)

Every round: patch `tools/patch_html<N>_<topic>.py` (R6) + tests `tests/new/n<range>_*` (R2) + hand-off note (14.5). Touch points of a new builtin: 09 (typing),
13 (runtime), `BuiltinDocs` + `NashBuiltinFuncs` (16), `HtmlMethods` (19), impure list (10) if it does I/O, `tools/check_sync.py`, `interfaces.txt`.

* **Round 1 — `html-1-dom`: type + DOM + parser + accessors.** New `src/03b_html_dom.nim`; `tkHtml`/`vkHtml` wired through 04, 05, 08, 17, 19; builtins of
  18.3 marked round 1; tests n180–n184. Risk: first user of a new `TypeKind`/`ValKind` since `Process` (compile errors in exhaustive `case`).
* **Round 2 — `html-2-select`: CSS selector engine.** New `src/03c_css_select.nim` (compile selector -> `CssSel` structure, cache, right-to-left matcher, document-order
  collection); `select`, `selectFirst`, `matches`, `closest` on a node; tests n190–n19x (each selector feature, errors for bad selectors, order, `:not/:has/:nth-*`).
* **Round 3 — `html-3-collections`: jQuery-style chaining.** Builtins accept `seq[HtmlNode]` as well (typing in 09: `argT(0)` is `HtmlNode` or `seq[HtmlNode]`);
  `texts`, `attrValues`, `filterSel`, `notSel`, traversal helpers, the jQuery positional pseudos (`:eq :first :last :gt :lt :even :odd`), `:header :input :checked :disabled`; tests n210–n21x.
* **Round 4 — `html-4-mutate`: DOM mutation and building.** `setAttr` ... `parseHtmlFragment`, `prettyHtml`, reparenting rules (a node has one parent; `append` of an attached node moves it), `cloneNode`;
  tests n230–n23x.
* **Round 5 — `html-5-polish`: docs, speed, completeness.** `:full_help` section in 22 (rule of section 13), `HtmlMethods` completion check, selector fast paths (id/class/tag pre-filter
  like the regex pre-filters), complete named-entity table, optional `for n in doc.descendants`, `toJson`-style export of a node tree, decision-log entries, final test index and revision; tests n250–n25x.
  The maintainer also asked for two candidates, which are part of the round: `loadHtml` from a URL (via `curl`, no HTTP stack in Nash) and `fromHtmlTable` (a `<table>` as `seq[seq[string]]`).
  Delivered as: `:full_help` section, `HtmlMethods` check in `check_sync.py`, non-allocating attribute/class tests and the per-query sibling index (instead of an id/class/tag pre-filter: `cssMatchCompound` already tests the
  tag first), the HTML 4 entity table, `htmlToJson`, `loadHtml(url)`, `fromHtmlTable`; `for n in doc.descendants` needed no change (`descendants` is a plain seq), n256 covers it.

### 18.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-html-plan` | delivered (rev 30) | — | this section |
| 1 | `html-1-dom` | done (rev 32, 144 tests green, check_sync in sync) | n180–n184 | next: round 2 (`html-2-select`, new `src/03c_css_select.nim`); regenerate `interfaces.txt` before starting it |
| 2 | `html-2-select` | done (rev 34, 155 tests green, check_sync in sync) | n190–n199b | next: round 3 (`html-3-collections`); regenerate `interfaces.txt` first |
| 3 | `html-3-collections` | done (rev 36, 164 tests green, check_sync in sync) | n210–n218 | next: round 4 (`html-4-mutate`); regenerate `interfaces.txt` first |
| 4 | `html-4-mutate` | done (rev 38, 177 tests green, check_sync in sync) | n230–n239d | next: round 5 (`html-5-polish`); regenerate `interfaces.txt` first |
| 5 | `html-5-polish` | done (rev 40, 184 tests green, check_sync in sync) with a docs-only patch; ideas left: `curl` options (headers, POST); HTML 5 entity names without `;` and `:nth-child(an+b of S)` were considered and deliberately skipped (rev 44, 15 and 18.2) |

### 18.7 How to continue in a fresh chat

Give the new chat: this file, the files the round touches (`tools/pack.py` output or the listed `src/*.nim`), `interfaces.txt`, `tools/patch_engine.py`,
`tools/patch_template.py`, and the one-line task "continue the HTML work: do round N of section 18". The chat must (1) read sections 0, 14 and 18, (2) ask for any file it
needs that is missing (R7/R10), (3) deliver the round's patch (+ the update of 18.6 inside the same patch), (4) end with a hand-off note whose "Next session" line names round N+1.
If the status board says a round is `delivered` but the maintainer has not reported a green run, ask for the test output before starting the next one.

---
