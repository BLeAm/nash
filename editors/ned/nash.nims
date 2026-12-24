## nash — Nash scripts: colours, comments, indentation, F5, and Nash's own language server (`nash --lsp`)
##
## Settings (the Plugins dock › nash › its settings; Plugins: reload after a change):
## - plugins.nash.path — the nash program, when it is not the `nash` on PATH ("off": no language server)
import nedplugin
import std/strutils

requiresNed(">= 6.57")
pluginInfo(version = "0.1.0")
permission("shell", "runs nash: the language server, --check and F5")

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
  keywords: @["var", "let", "const", "type", "enum", "tuple", "object", "case", "of", "if", "elif", "else", "while", "for", "in", "notin", "proc", "iterator", "func", "converter", "template", "return", "yield", "break", "continue", "discard", "echo", "block", "defer", "try", "except", "finally", "raise", "import", "from", "include", "export", "and", "or", "not", "div", "mod", "xor", "shl", "shr", "ashr"],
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
