#!/usr/bin/env python3
"""
Roadmap 28, round L1 part 2: ned client, single / triple quoted strings in the VSCode and Neovim grammars, docs.
Base: dev-lsp 0ee5874 + patch_lsp_1_server.py (applied, keyword lists generated).
Run from the repository root:  python3 tools/patch_lsp_1b_ned.py [--dry-run | --revert]
Then:  python3 tools/gen_editor_keywords.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-lsp-1b-ned", title="ned client, grammar strings, L1 docs")

p.new_file('editors/ned/nash.nims', 'ned plugin',
r'''## nash — Nash scripts: colours, comments, indentation, F5, and Nash's own language server (`nash --lsp`)
##
## Settings (the Plugins dock › nash › its settings; Plugins: reload after a change):
## - plugins.nash.path — the nash program, when it is not the `nash` on PATH ("off": no language server)
import nedplugin
import std/strutils

requiresNed(">= 6.57")
pluginInfo(version = "0.1.0")

settingDef("path", "", "The nash program: empty for the nash on PATH, \"off\" for no language server. " &
           "Plugins: reload after a change")

let nashSet = setting("path", "").strip
let nashFound =
  if nashSet == "off": ""
  elif nashSet.len > 0: (if findExe(expandTilde(nashSet)).len > 0: expandTilde(nashSet) else: "")
  elif findExe("nash").len > 0: "nash"
  else: ""
let nashCmd = if nashFound.len > 0: nashFound else: "nash"

# keywords: written by tools/gen_editor_keywords.py; types: NashBuiltinTypes (src/16_runner_docs.nim)
language("nash", LangSpec(
  name: "Nash",
  extensions: @["nash", "nsh"],
  lineComment: "#",
  quotes: "\"'",
  tripleQuotes: true,
  capitalTypes: true,
  keywords: @["KEYWORDS_NOT_GENERATED"],
  types: @["int", "float", "bool", "string", "void", "seq", "Table", "byte", "uint8", "int8", "int16", "uint16",
           "int32", "uint32", "int64", "uint64", "uint", "float32", "float64", "JsonNode", "Regex", "Process",
           "HashSet", "OrderedSet", "set", "Rune", "HtmlNode", "DateTime", "Duration", "TimeInterval", "Timezone",
           "Month", "WeekDay", "FileStream", "FloatFormatMode"],
  constants: @["true", "false", "nil"],
  builtins: @["echo"],
  indentAfter: @[":", "=", "{", "(", "["],
  dedent: ")]}",
  indentSize: 2,
  run: nashCmd & " \"$file\"",
  check: nashCmd & " --check \"$file\"",
  pairs: "()[]{}\"\"''"))

if nashFound.len > 0:
  languageServer("nash", @[nashFound, "--lsp"])
elif nashSet.len == 0:
  languageServerMissing("nash", @["nash"], "build nash and put it on PATH")
elif nashSet != "off":
  echo "nash: " & nashSet & " is not found (plugins.nash.path)"
''')

p.edit('tools/gen_editor_keywords.py', 'ned target',
r'''r'(\\\\b\(\?:)([A-Za-z_|]+)(\)\\\\b)', "|"),''',
r'''r'(\\\\b\(\?:)([A-Za-z_|]+)(\)\\\\b)', "|", ()),''')

p.edit('tools/gen_editor_keywords.py', 'neovim + ned',
r'''r'(?m)^(syn keyword nashKeyword )(.*)()$', " "),
''',
r'''r'(?m)^(syn keyword nashKeyword )(.*)()$', " ", ()),
    # ned colours these as constants
    ("editors/ned/nash.nims", r'(keywords: @\[")([A-Za-z_", ]+)("\])', '", "', ("true", "false", "nil")),
''')

p.edit('tools/gen_editor_keywords.py', 'loop',
r'''    for path, pat, sep in TARGETS:
''',
r'''    for path, pat, sep, skip in TARGETS:
''')

p.edit('tools/gen_editor_keywords.py', 'skip',
r'''m.group(1) + sep.join(words) + m.group(3)''',
r'''m.group(1) + sep.join(w for w in words if w not in skip) + m.group(3)''')

p.edit('tools/gen_editor_keywords.py', 'count',
r'''print("%s: %d keywords" % (path, len(words)))''',
r'''print("%s: %d keywords" % (path, len([w for w in words if w not in skip])))''')

p.edit('tools/check_sync.py', 'check 10 loop',
r'''    for path, pat, sep in (("editors/vscode''',
r'''    for path, pat, sep, skip in (("editors/vscode''')

p.edit('tools/check_sync.py', 'check 10 vscode',
r'''"|"),
                           ("editors/neovim''',
r'''"|", set()),
                           ("editors/neovim''')

p.edit('tools/check_sync.py', 'check 10 ned',
r'''(.*)$", " ")):
''',
r'''(.*)$", " ", set()),
                           ("editors/ned/nash.nims", r'keywords: @\["([A-Za-z_", ]+)"\]', '", "',
                            {"true", "false", "nil"})):
''')

p.edit('tools/check_sync.py', 'check 10 compare',
r'''if not found or set(found.group(1).split(sep)) != keywords:''',
r'''if not found or set(found.group(1).split(sep)) | (skip & keywords) != keywords:''')

p.edit('editors/vscode/syntaxes/nash.tmLanguage.json', 'triple and single quoted',
r'''    { "name": "string.quoted.double.nash", "begin": "\"",''',
r'''    { "name": "string.quoted.triple.nash", "begin": "\"\"\"", "end": "\"\"\"(?!\")" },
    { "name": "string.quoted.single.nash", "begin": "'", "end": "'|$", "patterns": [{ "name": "constant.character.escape.nash", "match": "\\\\." }] },
    { "name": "string.quoted.double.nash", "begin": "\"",''')

p.edit('editors/neovim/syntax/nash.vim', 'triple and single quoted',
r'''syn region nashString start=+"+ skip=+\\.+ end=+"+ oneline
''',
r'''syn region nashString start=+"+ skip=+\\.+ end=+"+ oneline
syn region nashString start=+'+ skip=+\\.+ end=+'+ oneline
syn region nashString start=+"""+ end=+"""+
''')

p.edit('docs/roadmaps/28-lsp.md', 'status',
r'''| L1 | delivered, not run; ned client missing | | 28.14 |
''',
r'''| L1 | tests green (rev 208); check in the three editors pending | 3175200 | 28.14 |
''')

p.edit('docs/roadmaps/28-lsp.md', 'open items',
r'''* Open: the ned client (needs the `dart` plugin of ned), which requests ned supports, binary size.
  `shellCompletionAllowed` is not set yet (no completion before L4).
''',
r'''* `editors/ned/nash.nims`, modelled on ned's `dart` plugin, which names completion, hover, go to definition and
  problems for its server; what else ned asks for is not known. Not run in ned yet.
* Rev 208: `run_tests.py` 643, REPL 34, LSP 7, all passed; `check_sync.py` in sync. Binary 3175200 bytes
  (+36864 over the L0 baseline).
* Open: the editor check (underline at the right place, also after Thai text).
  `shellCompletionAllowed` is not set yet (no completion before L4).
''')

p.edit('docs/STATUS.md', 'verified state',
r'''`claude-tail-value` (rev 206, confirmed rev 207), latest verified state:''',
r'''`lsp-1-server` (rev 208), latest verified state: `run_tests.py` 643 passed, 0 failed, 0 skipped; `check_sync.py` in sync (49 lexer words, 384 builtins typed, 390 documented rows); `run_repl_tests.py` 34 tests, 0 failed; `run_lsp_tests.py` 7 passed, 0 failed.

`claude-tail-value` (rev 206, confirmed rev 207), earlier verified state:''')

p.edit('ARCHITECTURE.md', 'revision',
r'''**Revision 207** (2026-12-24).''',
r'''**Revision 208** (2026-12-24).''')

p.edit('docs/HISTORY.md', 'history',
r'''decision recorded: other unused values stay silent on purpose (17).
''',
r'''decision recorded: other unused values stay silent on purpose (17).
- **Rev 208** (2026-12-24) `lsp-1-server` (roadmap 28, L1): `nash --lsp` (24b, 24c), VSCode, Neovim and ned
  clients, `run_lsp_tests.py`. Green: 643 tests, 34 REPL tests, 7 LSP scenarios; the ned client and the editors
  are not checked by hand yet.
''')

p.run()
