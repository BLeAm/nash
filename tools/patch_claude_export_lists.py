#!/usr/bin/env python3
"""
Patch claude-export-lists: ONE source of truth for the REPL (highlighting / completion / help).

  * 06: nashKeywords(), nashWordOperators(), nashContextualWords(), nashTypeNames()
  * 16: nashBuiltinNames(), nashBuiltinParams(name); BuiltinDocs gets the 35 builtins that had no row and its
        fixed size (array[90, ...]) is replaced by an inferred size, so adding a row never needs a count again.
  * Run  python3 tools/check_sync.py  to verify the lexer keywords and the builtin table stay in sync.

Base: master after patches r1..r6 (all 42 tests green).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-export-lists", title="export keyword/builtin lists for the REPL", requires=["r6"])

p.edit("src/06_lexer.nim", "keyword/type-name lists for the REPL",
r"""# A run of operator characters that forms ONE user-definable operator (`**`, `|>`, `<->` ...).
""",
r"""# CONTRACT(06->17,19): single source of truth for highlighting/completion. nashKeywordList must contain EXACTLY the
# words that `tokenize` (below) turns into a keyword/operator token; `python3 tools/check_sync.py` verifies it.
const nashKeywordList = ["var", "let", "const", "type", "enum", "tuple", "object", "case", "of", "if", "elif", "else", "while", "for", "in", "notin", "proc", "iterator", "func", "converter", "return", "yield", "break", "continue", "discard", "echo", "block", "nil", "defer", "try", "except", "finally", "raise", "import", "and", "or", "not", "div", "mod", "xor", "shl", "shr", "ashr", "true", "false"]
const nashWordOperatorList = ["and", "or", "not", "xor", "shl", "shr", "ashr", "div", "mod", "in", "notin", "of"]

# All reserved words (including the word operators and true/false).
proc nashKeywords(): seq[string] = @nashKeywordList
# Operators spelled as words.
proc nashWordOperators(): seq[string] = @nashWordOperatorList
# Words that are identifiers to the lexer but have a meaning in the parser.
proc nashContextualWords(): seq[string] = @["as", "ref"]
# Built-in type names (user types, exception types and generic instances live in `tc.types`).
proc nashTypeNames(): seq[string] =
  @["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "seq", "Table", "ref"]

# A run of operator characters that forms ONE user-definable operator (`**`, `|>`, `<->` ...).
""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs: inferred size",
r"""const BuiltinDocs: array[90, BuiltinDoc] = [
""",
r"""const BuiltinDocs = [
""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs: missing rows + name/parameter helpers",
r"""  BuiltinDoc(name: "items", sig: "items(x: seq[T] | string): seq[T]", category: "Iteration", desc: "The elements of a seq or the characters of a string.")
]
""",
r"""  BuiltinDoc(name: "items", sig: "items(x: seq[T] | string): seq[T]", category: "Iteration", desc: "The elements of a seq or the characters of a string."),
  BuiltinDoc(name: "int", sig: "int(x: int | float | bool | string): int", category: "Conversion", desc: "Convert to int (floats are truncated, strings are parsed)."),
  BuiltinDoc(name: "float", sig: "float(x: int | float | string): float", category: "Conversion", desc: "Convert to float (strings are parsed)."),
  BuiltinDoc(name: "bool", sig: "bool(x: bool | int | string): bool", category: "Conversion", desc: "Convert to bool (an int is true when non-zero, strings are parsed)."),
  BuiltinDoc(name: "parseInt", sig: "parseInt(s: string): int", category: "Conversion", desc: "Parse a string as int (raises ValueError when it is not a number)."),
  BuiltinDoc(name: "parseFloat", sig: "parseFloat(s: string): float", category: "Conversion", desc: "Parse a string as float (raises ValueError when it is not a number)."),
  BuiltinDoc(name: "parseBool", sig: "parseBool(s: string): bool", category: "Conversion", desc: "Parse \"true\"/\"false\"/\"yes\"/\"no\"/\"1\"/\"0\"... as bool (raises ValueError otherwise)."),
  BuiltinDoc(name: "chr", sig: "chr(code: int): string", category: "Conversion", desc: "The one-character string for a byte value 0..255."),
  BuiltinDoc(name: "ord", sig: "ord(x: enum | int | bool | string): int", category: "Conversion", desc: "Ordinal value of an enum, bool, int, or the first byte of a non-empty string."),
  BuiltinDoc(name: "startsWith", sig: "startsWith(s: string, prefix: string | Regex): bool", category: "String", desc: "True when `s` begins with `prefix`."),
  BuiltinDoc(name: "endsWith", sig: "endsWith(s: string, suffix: string | Regex): bool", category: "String", desc: "True when `s` ends with `suffix`."),
  BuiltinDoc(name: "toLower", sig: "toLower(s: string): string", category: "String", desc: "Lower-case copy of `s`."),
  BuiltinDoc(name: "toLowerAscii", sig: "toLowerAscii(s: string): string", category: "String", desc: "Lower-case copy of `s` (ASCII letters only)."),
  BuiltinDoc(name: "toUpper", sig: "toUpper(s: string): string", category: "String", desc: "Upper-case copy of `s`."),
  BuiltinDoc(name: "toUpperAscii", sig: "toUpperAscii(s: string): string", category: "String", desc: "Upper-case copy of `s` (ASCII letters only)."),
  BuiltinDoc(name: "isEmptyOrWhitespace", sig: "isEmptyOrWhitespace(s: string): bool", category: "String", desc: "True when `s` is empty or contains only whitespace."),
  BuiltinDoc(name: "splitLines", sig: "splitLines(s: string): seq[string]", category: "String", desc: "Split `s` into lines."),
  BuiltinDoc(name: "splitWhitespace", sig: "splitWhitespace(s: string): seq[string]", category: "String", desc: "Split `s` at runs of whitespace."),
  BuiltinDoc(name: "repeat", sig: "repeat(s: string, n: int): string", category: "String", desc: "`s` repeated `n` times (empty when n <= 0)."),
  BuiltinDoc(name: "find", sig: "find(x: string | seq[T], item: string | Regex | T, start: int = 0): int", category: "String/Seq", desc: "Index of the first match, or -1. `start` is only allowed with a Regex."),
  BuiltinDoc(name: "contains", sig: "contains(x: string | seq[T], item: string | Regex | T): bool", category: "String/Seq", desc: "True when `item` occurs in `x`. A user-defined `contains` makes `item in x` work for your own types."),
  BuiltinDoc(name: "count", sig: "count(x: string | seq[T], item: string | Regex | T): int", category: "String/Seq", desc: "Number of occurrences of `item` in `x`."),
  BuiltinDoc(name: "concat", sig: "concat(a: seq[T], b: seq[T]): seq[T]", category: "Seq", desc: "A new seq with the elements of `a` followed by those of `b`."),
  BuiltinDoc(name: "reversed", sig: "reversed(xs: seq[T]): seq[T]", category: "Seq", desc: "A reversed copy of `xs`."),
  BuiltinDoc(name: "deduplicate", sig: "deduplicate(xs: seq[T]): seq[T]", category: "Seq", desc: "A copy of `xs` without repeated elements."),
  BuiltinDoc(name: "delete", sig: "delete(s: var seq[T], i: int)", category: "Seq", desc: "Remove the element at index `i` (raises IndexDefect when out of range)."),
  BuiltinDoc(name: "any", sig: "any(xs: seq[T], pred: proc(x: T): bool): bool", category: "Seq/Functional", desc: "True when `pred` holds for at least one element."),
  BuiltinDoc(name: "all", sig: "all(xs: seq[T], pred: proc(x: T): bool): bool", category: "Seq/Functional", desc: "True when `pred` holds for every element."),
  BuiltinDoc(name: "getOrDefault", sig: "getOrDefault(t: Table[K,V], key: K, default: V): V", category: "Table/JSON", desc: "The value for `key`, or `default` when the key is missing."),
  BuiltinDoc(name: "del", sig: "del(t: var Table[K,V] | JsonNode, key: K | string)", category: "Table/JSON", desc: "Remove `key` from a Table or a JSON object."),
  BuiltinDoc(name: "clear", sig: "clear(t: var Table[K,V])", category: "Table/JSON", desc: "Remove every entry of a Table."),
  BuiltinDoc(name: "getStr", sig: "getStr(n: JsonNode, default: string = \"\"): string", category: "JSON", desc: "The string value of a JSON node, or `default`."),
  BuiltinDoc(name: "getInt", sig: "getInt(n: JsonNode, default: int = 0): int", category: "JSON", desc: "The int value of a JSON node, or `default`."),
  BuiltinDoc(name: "getFloat", sig: "getFloat(n: JsonNode, default: float = 0.0): float", category: "JSON", desc: "The float value of a JSON node, or `default`."),
  BuiltinDoc(name: "getBool", sig: "getBool(n: JsonNode, default: bool = false): bool", category: "JSON", desc: "The bool value of a JSON node, or `default`."),
  BuiltinDoc(name: "toJsonNode", sig: "toJsonNode(x: any): JsonNode", category: "JSON", desc: "Convert any Nash value to a JsonNode.")
]

# CONTRACT(16->17,19,22): the REPL reads builtin names/parameters from here instead of keeping its own lists.
proc nashBuiltinNames(): seq[string] =
  for d in BuiltinDocs:
    if d.name notin result: result.add(d.name)

# Parameter names of a builtin read from its signature text:
#   "countup(a: int, b: int, step: int = 1)" -> @["a", "b", "step"]
proc nashBuiltinParams(name: string): seq[string] =
  for d in BuiltinDocs:
    if d.name != name: continue
    let open = d.sig.find('(')
    if open < 0: return
    var depth = 0
    var inStr = false
    var cur = ""
    var i = open + 1
    while i < d.sig.len:
      let c = d.sig[i]
      if inStr:
        cur.add(c)
        if c == '"': inStr = false
      elif c == '"':
        cur.add(c)
        inStr = true
      elif c in {'(', '[', '{'}:
        inc depth
        cur.add(c)
      elif c in {')', ']', '}'}:
        if depth == 0: break
        dec depth
        cur.add(c)
      elif c == ',' and depth == 0:
        let nm = cur.strip().split({':', '=', ' '})[0]
        if nm.len > 0: result.add(nm)
        cur = ""
      else:
        cur.add(c)
      inc i
    let lastNm = cur.strip().split({':', '=', ' '})[0]
    if lastNm.len > 0: result.add(lastNm)
    return
""")

p.run()
