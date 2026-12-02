#!/usr/bin/env python3
"""
ARCHITECTURE.md: section 18 = roadmap of the HtmlNode / HTML parser / CSS selector workstream (docs only)
Run from the repository root:  python3 tools/patch_docs_html_plan.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch('docs-html-plan',
          title='ARCHITECTURE.md: section 18 = roadmap of the HtmlNode / HTML parser / CSS selector workstream (docs only)',
          requires=[])

# base: ARCHITECTURE.md rev 28 sources (master, rev 29 (after claude-native-times))

p.edit('ARCHITECTURE.md', 'revision header',
r"""**Revision 29** (2026-11-30).""",
r"""**Revision 30** (2026-12-01).""")

p.edit('ARCHITECTURE.md', 'history entry',
r"""tests n170-n176. If you were given an older revision""",
r"""tests n170-n176;
rev 30 = docs only: roadmap of the HTML parser / `HtmlNode` / CSS selector work (18). If you were given an older revision""")

p.edit('ARCHITECTURE.md', 'work board row',
r"""| Native date/time (patch `claude-native-times`) | Claude | master | 04b (new), nash, 05, 08, 09, 10, 13, 16, 22, 24 | delivered, not compiled yet |
""",
r"""| Native date/time (patch `claude-native-times`) | Claude | master | 04b (new), nash, 05, 08, 09, 10, 13, 16, 22, 24 | delivered, not compiled yet |
| HTML parser, `HtmlNode`, CSS selectors (patches `html-1-dom` … `html-5-polish`, plan in section 18) | Claude | master | 04, 05, 08, 09, 13, 16, 17, 19 (+ new 03b, 03c) | planned (rounds and status: 18.6) |
""")

p.edit('ARCHITECTURE.md', 'decision log row + section 18',
r"""the import/search path is not settled and a prelude would cost startup time |
""",
r"""the import/search path is not settled and a prelude would cost startup time |
| HTML support is ONE opaque reference type `HtmlNode` (`tkHtml`/`vkHtml`, `isRef`, nil = `vkVoid`) whose engine is pure Nim in `03b`/`03c`; a query result is a plain `seq[HtmlNode]` | follows the `Process`/`Regex` handle pattern, reuses every seq builtin, keeps the engine testable without Nash; no new syntax and no per-kind node types (R9) |

---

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
   attribute names lower-cased, entities (small named table + numeric).
5. **Builtins are named for Nash, not for jQuery** (`$` is Nim's stringify and `.find` is taken): `select`, `selectFirst`, `attr`, `text`,
   `innerHtml`, `outerHtml`, `children`, `parent` ... All are UFCS-able and also work without parentheses (`n.text`).
6. Selectors follow CSS3 + the jQuery extensions listed in 18.4. Parsed selectors are cached (like `rxGet` for regexes).
7. Serialisation: `outerHtml`/`innerHtml` re-escape text (`& < >`) and attribute values (`& "`); `script`/`style` text is written raw; void tags get no end tag.
8. `echo node` prints the outer HTML; the REPL shows a short summary (`<HtmlNode a#id.cls (2 children)>`, `htmlSummary` in 03b).

### 18.3 API by round (builtin name — signature — round)

| Name | Signature | Round |
|---|---|---|
| `parseHtml` | `(s: string): HtmlNode` (a `document` node) | 1 |
| `loadHtml` | `(path: string): HtmlNode` (impure: reads a file) | 1 |
| `tag` / `nodeKind` | `(n): string` (`""` for non-elements / `document element text comment doctype`) | 1 |
| `attr` / `hasAttr` / `attrs` | `attr(n, name, fallback = ""): string`, `hasAttr(n, name): bool`, `attrs(n): Table[string, string]` | 1 |
| `classes` / `hasClass` | `(n): seq[string]`, `(n, cls): bool` | 1 |
| `text` / `innerHtml` / `outerHtml` | `(n): string` (`text` = jQuery `.text()`, includes script/style text) | 1 |
| `children` / `childNodes` | `(n): seq[HtmlNode]` (elements only / all nodes) | 1 |
| `parent` / `nextSibling` / `prevSibling` | `(n): HtmlNode` (nil at the ends; siblings are ELEMENT siblings) | 1 |
| `isElement` / `isText` | `(n): bool` | 1 |
| `select` / `selectFirst` | `(n, css: string): seq[HtmlNode]` / `HtmlNode` (nil if none) | 2 |
| `matches` / `closest` | `(n, css): bool` / `(n, css): HtmlNode` | 2 |
| `select`, `selectFirst`, `texts`, `attrValues`, `filterSel`, `notSel` on `seq[HtmlNode]` | chaining over a node list, results in document order, no duplicates | 3 |
| `siblings`, `parents`, `nextAll`, `prevAll`, `descendants`, `rootNode`, `indexInParent` | traversal helpers | 3 |
| `setAttr`, `removeAttr`, `addClass`, `removeClass`, `toggleClass`, `setText`, `setHtml` | mutation (return nothing) | 4 |
| `newElement`, `newText`, `append`, `prepend`, `before`, `after`, `remove`, `replaceWith`, `cloneNode`, `parseHtmlFragment` | tree building | 4 |
| `prettyHtml` | `(n, indent = 2): string` | 4 |

### 18.4 Selector grammar (round 2 implements it, round 3 adds the jQuery positional pseudos)

Type / `*` / `#id` / `.class` / `[attr]`, `[a=v]`, `[a~=v]`, `[a|=v]`, `[a^=v]`, `[a$=v]`, `[a*=v]`, `[a!=v]` (jQuery), optional ` i` flag;
combinators descendant, `>`, `+`, `~`; groups `a, b`; pseudo-classes `:first-child :last-child :only-child :nth-child(an+b|odd|even)
:nth-last-child :first-of-type :last-of-type :only-of-type :nth-of-type :empty :root :not(sel) :is(sel) :has(sel) :contains(text)`;
round 3: `:eq(n) :first :last :gt(n) :lt(n) :even :odd :header :input :checked :disabled`. Unsupported selectors raise a catchable `ValueError`
that quotes the selector and the offending position. Matching is right-to-left; the result order is document order.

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
  Candidates only if the maintainer wants them: `loadHtml` from a URL (via `curl` with `shOut`, no HTTP stack in Nash), `fromHtmlTable` helper that turns a `<table>` into `seq[seq[string]]`.

### 18.6 Status board (update it in the patch of every round)

| Round | Patch id | State | Tests | Notes |
|---|---|---|---|---|
| plan | `docs-html-plan` | delivered (rev 30) | — | this section |
| 1 | `html-1-dom` | planned | n180–n184 | |
| 2 | `html-2-select` | planned | n190– | |
| 3 | `html-3-collections` | planned | n210– | |
| 4 | `html-4-mutate` | planned | n230– | |
| 5 | `html-5-polish` | planned | n250– | |

### 18.7 How to continue in a fresh chat

Give the new chat: this file, the files the round touches (`tools/pack.py` output or the listed `src/*.nim`), `interfaces.txt`, `tools/patch_engine.py`,
`tools/patch_template.py`, and the one-line task "continue the HTML work: do round N of section 18". The chat must (1) read sections 0, 14 and 18, (2) ask for any file it
needs that is missing (R7/R10), (3) deliver the round's patch (+ the update of 18.6 inside the same patch), (4) end with a hand-off note whose "Next session" line names round N+1.
If the status board says a round is `delivered` but the maintainer has not reported a green run, ask for the test output before starting the next one.
""")

p.run()
